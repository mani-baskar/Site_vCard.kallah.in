"""Create a separate, self-contained Studio entry page with the optional QR shop."""
import argparse
import ast
import base64
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent


def source(name):
    manifest = dict(line.split("  ", 1)[::-1] for line in
                    (STUDIO / "release.sha256").read_text().splitlines())
    data = (STUDIO / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest[name]:
        raise ValueError("Expected the verified Studio source for " + name)
    return data.decode("utf8")


def prices():
    tree = ast.parse(source("api/vCard/model.py"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "PRICES":
            raw = ast.literal_eval(node.value)
            return {plan: {years: raw[plan][years]} for plan,years in
                    (("connect",2), ("showcase",1), ("business",1))}
    raise ValueError("Missing VCard prices")


def image(sku):
    data = (HERE / "images" / (sku + ".webp")).read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("Expected WebP for " + sku)
    return "data:image/webp;base64," + base64.b64encode(data).decode("ascii")


def validate(config):
    d = config["delivery"]
    if any(type(d[k]) != int or not 0 <= d[k] <= 1000000 for k in ("flatRupees", "freeFromRupees")):
        raise ValueError("Invalid delivery values")
    for group in ("categories", "items"):
        seen = set()
        for obj in config[group]:
            key = obj["id"]
            if (not re.fullmatch("[a-z][a-z0-9-]*", key) or key in seen
                    or key in ("all", "cover") or not obj["name"].strip()):
                raise ValueError("Invalid or duplicate catalogue entry " + key)
            seen.add(key)
        if not seen:
            raise ValueError("Empty catalogue")
    if {p["category"] for p in config["items"]} != {c["id"] for c in config["categories"]}:
        raise ValueError("Unmatched categories")
    for p in config["items"]:
        if (type(p["price"]) != int or not 0 < p["price"] <= 1000000
                or not p["finish"].strip() or not p["detail"].strip()):
            raise ValueError("Check item details and INR price")


def render():
    shell = source("api/vCard/web/index.html")
    config = json.loads((HERE / "catalog.json").read_text(encoding="utf8"))
    validate(config)
    config["plans"] = prices()
    # The two QR collections use session-gated mockups. Never embed the
    # retired samples, their options or the old hero showing those models.
    config["items"] = [p for p in config["items"] if p["category"] not in ("stands", "keys")]
    for p in config["items"]:
        p["image"] = image(p["id"])
    payload = json.dumps(config, separators=(",", ":"), sort_keys=True)
    for c in "<>&@":
        payload = payload.replace(c, "\\u%04x" % ord(c))
    css = (HERE / "shop.css").read_text(encoding="utf8")
    js = (HERE / "shop.js").read_text(encoding="utf8")
    if shell.count("</body>") != 1 or "</script" in js.lower() or "</style" in css.lower():
        raise ValueError("Check embed boundaries")
    module = ('<style id="ks-css">' + css + '</style>'
              '<script type="application/json" id="ks-data">' + payload + '</script>'
              '<script>' + js + '</script>')
    return shell.replace("</body>", module + "</body>").encode("utf8")


def overlay(dest):
    """Write a new, self-contained set of additions to the private vCard package."""
    base = source("api/vCard/__init__.py")
    old = "from .store import Store"
    if base.count(old) != 1:
        raise ValueError("Review the Studio store import before building")
    content = {
        "__init__.py": base.replace(old, "from .shop import ShopStore as Store").encode(),
        "web/index.html": render(),
        "shop/__init__.py": (HERE / "checkout.py").read_bytes(),
        "shop/catalog.json": (HERE / "catalog.json").read_bytes(),
        "shop/designs.json": (HERE / "designs.json").read_bytes(),
        "shop/operations.sql": (HERE / "operations.sql").read_bytes(),
        "shop/manager.py": (HERE / "manager.py").read_bytes(),
        "shop/orders.sql": (HERE / "orders.sql").read_bytes(),
    }
    for name in ("printing.py","artwork.py","printing.sql","print-requirements.txt"):
        content["shop/"+name]=(HERE/name).read_bytes()
    dest.mkdir()
    for filename, data in content.items():
        output = dest / filename
        output.parent.mkdir(exist_ok=True)
        output.write_bytes(data)
        print(hashlib.sha256(data).hexdigest(), filename)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--overlay", action="store_true", help="Generate the DEV package overlay in a fresh directory")
    args.add_argument("output", type=Path, help="New HTML file, e.g. shop-index.html")
    opts = args.parse_args()
    dest = opts.output
    if opts.overlay:
        overlay(dest)
        raise SystemExit(0)
    content = render()
    with dest.open("xb") as f:
        f.write(content)
    print(hashlib.sha256(content).hexdigest(), dest)

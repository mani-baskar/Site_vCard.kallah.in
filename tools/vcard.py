"""Manage fictional design records for the two v01 workflows."""
import argparse
from copy import deepcopy
import json
import re
import shutil
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
CATALOG = TEMPLATES / "catalog.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                   encoding="utf-8")
    tmp.replace(path)


MASTER = load(ROOT / "data/master.json")
JOBS = MASTER["professions"]
TYPES = MASTER["profile_types"]
SCHEMA = MASTER["public_card_schema"]
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


def norm(value):
    return re.sub(r"[-_\s]+", " ", unicodedata.normalize("NFKC", value).strip().lower())


def resolve(label, family=None):
    found = [key for key, job in JOBS.items()
             if (not family or job["profile_type"] == family)
             and norm(label) in map(norm, [key, *job["title"].values(), *job["aliases"]])]
    require(len(found) == 1, f"Use one specific profession ID for {label!r}. Matches: {found}")
    return found[0]


def unique(values):
    return list(dict.fromkeys(values))


def eligible(key):
    job = JOBS[key]
    return unique(job["ask"] + TYPES[job["profile_type"]]["ask"])


def project(key, tid):
    """Seed exactly one role. Actual customer data must never be filled from a seed."""
    seed = MASTER["preview_data"][key]
    job = JOBS[key]
    family = TYPES[job["profile_type"]]
    fields = [k for k in eligible(key) if k in seed["answers"]]
    require(set(fields) == set(seed["answers"]), f"Unexpected seed fields in {key}")
    role = dict(seed["role"], id="main", profile_type=job["profile_type"],
                profession_id=key, field_ids=fields,
                highlights=[k for k in job["highlight_first"] if k in fields],
                actions=unique(job["action_priority"] + family["actions"] + ["collection", "share"]),
                collection_label=job["primary_anchor"]["label"])
    card = dict(schema_version=MASTER["version"], template_id=tid, card_id="preview_" + tid,
                default_locale="en", common=seed["common"], roles=[role], primary_role_id="main",
                answers=seed["answers"], field_meta={k: MASTER["profession_fields"][k] for k in fields},
                categories=seed["categories"], items=seed["items"],
                custom_sections=seed.get("custom_sections", []),
                translations=[dict(locale=lang, path=path, text=text)
                              for lang, entries in seed.get("translation_texts", {}).items()
                              for path, text in entries.items()])
    return deepcopy(card)


def ids(rows):
    result = {row["id"] for row in rows}
    require(len(result) == len(rows), "Duplicate ID")
    return result


def validate(card):
    VALIDATOR.validate(card)
    roles = ids(card["roles"])
    require(card["primary_role_id"] in roles, "Unknown primary role")
    fields = set()
    shared = set()
    for r in card["roles"]:
        key = r["profession_id"]
        require(JOBS[key]["profile_type"] == r["profile_type"], "Invalid role family")
        local = set(r.get("overrides", {}))
        allowed = set(eligible(key))
        expected = allowed & (set(card["answers"]) | local)
        require(local <= expected == set(r["field_ids"]), f"Check {key} field_ids or overrides")
        require(set(r["highlights"]) <= expected, f"Invalid highlights in {key}")
        fields |= expected
        shared |= allowed - local
    require(set(card["answers"]) <= shared, "Unused shared answers")
    require(card["field_meta"] == {k: MASTER["profession_fields"][k] for k in fields},
            "field_meta must describe exactly the selected fields")
    items = ids(card["items"])
    for rows in (card["categories"], card["custom_sections"], card["common"].get("social_links", [])):
        ids(rows)
        for row in rows:
            require(set(row.get("role_ids", [])) <= roles, "Dangling role reference")
    linked = set()
    for group in card["categories"]:
        linked.update(group["item_ids"])
        if "featured_item_id" in group:
            require(group["featured_item_id"] in group["item_ids"], "Featured item outside group")
    require(linked == items, "Missing or unassigned items")
    for item in card["items"]:
        require(item.get("published_on", "") <= item.get("expires_on", "9999-12-31"), "Invalid dates")
    for tr in card.get("translations", []):
        target = card
        for key in tr["path"][1:].split("/"):
            key = key.replace("~1", "/").replace("~0", "~")
            if isinstance(target, list):
                require(key.isdigit(), "Invalid translation index")
                target = target[int(key)]
            else:
                target = target[key]
        require(isinstance(target, str) and not target.startswith("https://"), "Invalid translation")
    return next(role["profession_id"] for role in card["roles"] if role["id"] == card["primary_role_id"])


def image_info(path):
    with Image.open(path) as im:
        ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}.get(im.format)
        require(ext, f"Unsupported reference format: {path}")
        im.load()
        return ext, list(im.size)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.data = []
        self.sources = []
        self.in_data = False
        self.in_style = False
        self.styles = []
        self.markers = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "style":
            self.in_style = True
        if a.get("style"):
            self.styles.append(a["style"])
        if tag == "script":
            require("src" not in a, "Inline all scripts")
            self.in_data = a.get("id") == "vcard-data"
            if self.in_data:
                self.markers += 1
                require(a.get("type") == "application/json", "Wrong data type")
        if tag == "link":
            require(a.get("rel") not in ("stylesheet", "preconnect", "preload"), "No external CSS/fonts")
        if tag in ("img", "source"):
            if "src" in a:
                self.sources.append(a["src"])
            if "srcset" in a:
                self.sources.extend(x.strip().split()[0] for x in a["srcset"].split(","))

    def handle_data(self, data):
        if self.in_data:
            self.data.append(data)
        if self.in_style:
            self.styles.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_data = False
        if tag == "style":
            self.in_style = False


def check_html(folder, card):
    html = (folder / "index.html").read_text(encoding="utf-8")
    page = Page()
    page.feed(html)
    page.close()
    require(page.markers == 1 and json.loads("".join(page.data)) == card,
            f"{folder.name}: inline vcard-data must equal A.json")
    require(not re.search(r"reference\.(?:png|jpe?g|webp)|data:image/(?:jpeg|png|webp);base64", html, re.I),
            "Do not depend on a screenshot or inline bitmap")
    assets = set()
    images = folder / "src/images"
    for file in images.glob("**/*"):
        if file.is_file():
            rel = file.relative_to(folder).as_posix()
            require(re.fullmatch(r"src/images/[a-z0-9_-]+\.(png|jpg|jpeg|webp|svg)", rel), rel)
            if file.suffix == ".svg":
                require("<svg" in file.read_text(encoding="utf-8"), f"Invalid SVG: {file}")
            else:
                image_info(file)
            assets.add(rel)
    refs = set(re.findall(r"src/images/[a-zA-Z0-9_.-]+", html))
    css = "\n".join(page.styles)
    require(not re.search(r"@import\b", css, re.I), "Inline all CSS")
    for url in page.sources + re.findall(r"""url\(\s*['"]?([^'")\s]+)""", css, re.I):
        if url.startswith(("data:font/", "#")):
            continue
        require(url.removeprefix("./") in assets and not urlsplit(url).scheme,
                f"Missing or non-local asset: {url}")
    require(refs == assets, f"Missing or unused image paths: {refs ^ assets}")


def check_entry(entry):
    tid = entry["id"]
    require(re.fullmatch(r"t[0-9]{3,}", tid), "Invalid template ID")
    folder = TEMPLATES / tid
    require(entry["status"] in ("reference", "ready"), "Invalid status")
    require(entry["reference"] in ("reference.png", "reference.jpg", "reference.webp"), tid)
    ref = folder / entry["reference"]
    ext, size = image_info(ref)
    require(size == entry["size"] and ref.suffix == "." + ext, f"{tid}: reference mismatch")
    card = load(folder / "A.json")
    key = validate(card)
    require(card["template_id"] == tid and card["card_id"] == "preview_" + tid,
            f"{tid}: use synthetic design data only")
    require(entry["source"] == key and key in entry["matches"], f"{tid}: source missing")
    require(entry["matches"] == unique(entry["matches"]) and set(entry["matches"]) <= JOBS.keys(),
            f"{tid}: invalid matches")
    require(entry["style"].strip(), "Describe the composition")
    ready = entry["status"] == "ready"
    for path in folder.rglob("*"):
        rel = path.relative_to(folder).as_posix()
        require(not path.is_symlink(), f"Unexpected symlink: {path}")
        if path.is_file() and rel not in ("A.json", ref.name):
            require(ready and (rel == "index.html" or rel.startswith("src/images/")), f"Unexpected file {rel}")
    if ready:
        check_html(folder, card)


def check(catalog):
    Draft202012Validator.check_schema(SCHEMA)
    require(set(JOBS) == set(MASTER["preview_data"]), "Inconsistent presets")
    for key, j in JOBS.items():
        for alias in [key, *j["aliases"], *j["title"].values()]:
            resolve(alias, j["profile_type"])
        validate(project(key, "t001"))
    entries = catalog["entries"]
    require(ids(entries) == {x.name for x in TEMPLATES.iterdir() if x.is_dir()}, "Unregistered folder or ID")
    for entry in entries:
        check_entry(entry)
    print(f"OK: {len(JOBS)} presets, {len(entries)} designs, "
          f"{sum(e['status']=='ready' for e in entries)} ready")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True, dest="cmd")
    commands.add_parser("check")
    for name in ("draft", "match"):
        cmd = commands.add_parser(name)
        cmd.add_argument("category")
        cmd.add_argument("--type", choices=TYPES)
        if name == "draft":
            cmd.add_argument("output", type=Path)
        else:
            cmd.add_argument("--include-references", action="store_true")
    add = commands.add_parser("add")
    add.add_argument("card", type=Path)
    add.add_argument("image", type=Path)
    add.add_argument("--style", required=True)
    add.add_argument("--fits", action="append", default=[], help="Additional profession ID, repeatable")
    commands.add_parser("finish").add_argument("id")
    args = cli.parse_args()
    catalog = load(CATALOG)
    entries = catalog["entries"]
    tid = "t%03d" % (max((int(e["id"][1:]) for e in entries), default=0) + 1)
    if args.cmd == "draft":
        key = resolve(args.category, args.type)
        require(not args.output.exists(), "Use a new scratch filename")
        card = project(key, tid)
        validate(card)
        save(args.output, card)
        print(tid, key, args.output)
    elif args.cmd == "match":
        key = resolve(args.category, args.type)
        print(json.dumps([e for e in entries if key in e["matches"]
                          and (args.include_references or e["status"] == "ready")], ensure_ascii=False, indent=2))
    elif args.cmd == "add":
        card = load(args.card)
        key = validate(card)
        require(card["template_id"] == tid, f"Next ID is {tid}. Update template_id and card_id first.")
        ext, size = image_info(args.image)
        entry = dict(id=tid, status="reference", reference="reference."+ext, size=size,
                     source=key, style=args.style, matches=unique([key] + args.fits))
        folder = TEMPLATES / tid
        folder.mkdir()
        try:
            shutil.copyfile(args.image, folder / entry["reference"])
            save(folder / "A.json", card)
            entries.append(entry)
            check(catalog)
            save(CATALOG, catalog)
        except Exception:
            shutil.rmtree(folder)
            raise
    elif args.cmd == "finish":
        entry = next((e for e in entries if e["id"] == args.id), None)
        require(entry is not None, "Unknown template")
        entry["status"] = "ready"
        check(catalog)
        save(CATALOG, catalog)
    else:
        check(catalog)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, IndexError, ValueError, ValidationError) as exc:
        sys.exit(str(exc))

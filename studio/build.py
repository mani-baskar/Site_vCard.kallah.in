"""Rebuild the VCard DEV release into a new local directory, without credentials."""
import argparse
import hashlib
from pathlib import Path
import runpy
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
PACK_SHA256 = "76cff860b3b53a448b1042303f2474f8403231123334ba7ec3d6092ec3d6f97f"
RUNTIME = (
    "vCard/terms.py", "vCard/web/terms.html", "vCard/web/terms.json",
    "vCard/activity.py", "vCard/samples.py", "vCard/catalogue.py", "vCard/web/design.css", "vCard/web/builder.js",
    "app/__init__.py", "vCard/__init__.py", "vCard/metadata.py", "vCard/model.py", "vCard/appearance.py", "vCard/web/posts.js",
    "vCard/starter.py", "vCard/stock.py", "vCard/store.py", "vCard/web/gate.html",
    "vCard/web/index.html", "vCard/web/studio.css", "vCard/web/studio.js", "vCard/web/ui.js",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lf(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def assemble(api, output):
    packer = api / "vCard/pack.py"
    if sha(lf(packer)) != PACK_SHA256:
        raise SystemExit("The local studio/api/vCard/pack.py differs from this release.")
    pack = runpy.run_path(str(packer))["pack"]
    private = output / "private"
    assets = private / "assets"
    themes = HERE / "themes"
    pack(themes, HERE / "gallery", themes, assets)
    for name in ["bold.ttf", "regular.ttf", "OFL.txt"]:
        shutil.copyfile(HERE / "fonts" / name, assets / name)
    for p in [*assets.glob("*.html"), assets / "qr.js"]:
        p.write_bytes(lf(p))
    for name in RUNTIME:
        dst = output / "api" / name
        dst.parent.mkdir(exist_ok=True, parents=True)
        dst.write_bytes(lf(api / name))
    (private / "front.php").write_bytes(lf(api / "vCard/front.php"))
    (private / "stage").write_bytes(lf(HERE / "private/stage"))
    (output / "domain").mkdir()
    (output / "domain/index.php").write_bytes(lf(HERE / "domain/index.php"))


def verify(folder):
    expected = {}
    for row in (HERE / "release.sha256").read_text().splitlines():
        digest, name = row.split("  ", 1)
        expected[name] = digest
    actual = {p.relative_to(folder).as_posix(): sha(p.read_bytes())
              for p in folder.rglob("*") if p.is_file()}
    bad = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    if bad:
        raise SystemExit("Release mismatch. Check the source revision and Pillow/libwebp versions.\n"
                         + "\n".join(bad))
    print(f"Verified {len(expected)} files against release.sha256")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New, local output directory")
    args = parser.parse_args()
    dest = args.output.absolute()
    if dest.exists() or dest.is_symlink():
        parser.error("Choose a new output directory. Existing files will be preserved.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        stage = Path(scratch) / "verified"
        assemble(HERE / "api", stage)
        verify(stage)
        stage.rename(dest)


if __name__ == "__main__":
    main()

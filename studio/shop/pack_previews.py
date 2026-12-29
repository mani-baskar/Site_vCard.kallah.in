"""Offline export. Never execute, copy or deploy the private Studio document."""
import argparse
import base64
import json
import struct
from pathlib import Path
from zipfile import ZipFile, ZipInfo

PACK = "Kallah-Stand-Previews-v1.zip"


def webp(uri):
    prefix = "data:image/webp;base64,"
    if not uri.startswith(prefix):
        raise ValueError("Expected a WebP mockup")
    data = base64.b64decode(uri[len(prefix):], validate=True)
    if not (len(data) < 50000 and data[:4] == b"RIFF" and data[8:16] == b"WEBPVP8 "
            and struct.unpack_from("<I", data, 4)[0] == len(data)-8
            and 20 + struct.unpack_from("<I", data, 16)[0] in (len(data), len(data)-1)
            and data[23:26] == b"\x9d\x01\x2a"
            and struct.unpack_from("<HH", data, 26) == (306, 382)):
        raise ValueError("Expected a single 306 by 382 mockup frame")
    return data


def export(source, output):
    rows = json.loads(source.read_text(encoding="utf8").split("const records=", 1)[1]
                      .split(";\nconst plates=", 1)[0])
    if len(rows) != 132 or {r["label"] for r in rows} != {f"{i:03}" for i in range(1, 133)}:
        raise ValueError("Check stand numbers")
    output.mkdir(exist_ok=True)
    designs = []
    with ZipFile(output / PACK, "x") as z:
        for row in rows:
            code = row["label"]
            info = dict(id=code, name=row["name"], group=row["group"], search=" ".join(row["find"].split()))
            if any(len(s) > 240 or "data:" in s or "://" in s for s in info.values()):
                raise ValueError("Check metadata for " + code)
            designs.append(info)
            for light in ("L", "D"):
                z.writestr(ZipInfo(code + light + ".webp"), webp(row[light]))
    (output / "designs.json").write_text(json.dumps(designs, ensure_ascii=False, indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.source, args.output)

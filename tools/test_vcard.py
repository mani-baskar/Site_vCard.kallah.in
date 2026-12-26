"""Workflow checks use an isolated directory and a one-pixel test fixture."""
import base64
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import vcard as vc
from visual import layout_issues, WIDTHS

PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def fixture(folder):
    images = folder / "src/images"
    images.mkdir(parents=True, exist_ok=True)
    (images / "sample.png").write_bytes(PIXEL)
    data = (folder / "A.json").read_text(encoding="utf-8").replace("<", r"\u003c")
    page = ('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<style>body{background:url(./src/images/sample.png)}</style>'
            '<h1 data-vc="name"></h1><img alt="" src="src/images/sample.png">'
            f'<script type="application/json" id="vcard-data">{data}</script>'
            '<script>const data = JSON.parse(document.getElementById("vcard-data").textContent);'
            'document.querySelector("h1").textContent = data.common.name;'
            'function download(blob){return URL.createObjectURL(blob)}</script>')
    (folder / "index.html").write_text(page, encoding="utf-8")
    return page


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        designs = root / "templates"
        designs.mkdir()
        self.folder = designs / "t001"
        self.catalog = designs / "catalog.json"
        vc.save(self.catalog, {"entries": []})
        self.record = root / "draft.json"
        self.image = root / "test.png"
        self.image.write_bytes(PIXEL)
        paths = patch.multiple(vc, TEMPLATES=designs, CATALOG=self.catalog)
        paths.start()
        self.addCleanup(paths.stop)

    def cli(self, *args):
        output = io.StringIO()
        with patch("sys.argv", ["vcard.py", *map(str, args)]), redirect_stdout(output):
            vc.main()
        return output.getvalue()

    def register(self):
        self.cli("draft", "Political Supporter", self.record, "--type", "PUBLIC_PERSONALITY")
        self.cli("add", self.record, self.image, "--style", "Fixture", "--fits", "journalist")

    def test_match_by_stage(self):
        self.register()
        self.assertEqual(json.loads(self.cli("match", "Political Supporter")), [])
        entries = json.loads(self.cli("match", "journalist", "--include-references"))
        self.assertEqual(entries[0]["id"], "t001")
        self.assertEqual(entries[0]["status"], "reference")
        fixture(self.folder)
        self.cli("finish", "t001")
        for job in ("journalist", "கட்சி ஆதரவாளர்"):
            self.assertEqual(json.loads(self.cli("match", job))[0]["status"], "ready")
        self.assertEqual(json.loads(self.cli("match", "doctor")), [])
        self.assertIn("1 ready", self.cli("check"))

    def test_stale_draft_never_overwrites(self):
        self.register()
        before = self.catalog.read_bytes()
        with self.assertRaisesRegex(ValueError, "Next ID is t002"):
            self.cli("add", self.record, self.image, "--style", "Stale")
        self.assertEqual(self.catalog.read_bytes(), before)
        self.assertEqual((self.folder / "reference.png").read_bytes(), PIXEL)
        self.assertIn("t002 youtuber", self.cli("draft", "Travel Vlogger", self.image.with_suffix(".json")))

    def test_failed_registration_rolls_back(self):
        self.cli("draft", "மருத்துவர்", self.record)
        with self.assertRaisesRegex(ValueError, "invalid matches"):
            self.cli("add", self.record, self.image, "--style", "Fixture", "--fits", "bad_key")
        self.assertFalse(self.folder.exists())
        self.assertEqual(vc.load(self.catalog)["entries"], [])

    def test_broken_site_is_not_published(self):
        self.register()
        page = fixture(self.folder)
        for bad in (page.replace("preview_t001", "preview_t008"),
                    page.replace("sample.png", "missing.png"),
                    page.replace("./src/", "../src/"),
                    page.replace("./src/", "https://example.com/src/"),
                    page.replace("sample.png", "reference.png")):
            with self.subTest(page=bad[:200]):
                (self.folder / "index.html").write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.cli("finish", "t001")
                self.assertEqual(vc.load(self.catalog)["entries"][0]["status"], "reference")

    def test_multi_role_shared_items_and_overrides(self):
        card = vc.project("doctor", "t001")
        for job in ("youtuber", "influencer"):
            other = vc.project(job, "t001")
            role = dict(other["roles"][0], id=job)
            for field, value in other["answers"].items():
                if field in card["answers"]:
                    role.setdefault("overrides", {})[field] = value
                else:
                    card["answers"][field] = value
            card["roles"].append(role)
            card["field_meta"].update(other["field_meta"])
        card["categories"].append(dict(id="stories", role_ids=["youtuber", "influencer"],
                                       title="Stories", item_ids=[card["items"][0]["id"]]))
        self.assertEqual(vc.validate(card), "doctor")
        self.assertNotIn("topics", vc.project("doctor", "t002")["answers"])
        card["categories"][-1]["item_ids"].append("does_not_exist")
        with self.assertRaisesRegex(ValueError, "unassigned"):
            vc.validate(card)

    def test_contact_defaults_are_valid_only_when_added(self):
        card = vc.project("political_supporter", "t001")
        self.assertNotIn("phone", card["common"])
        card["common"].update(vc.MASTER["projection"]["preview_defaults"]["optional_contact_examples"])
        vc.validate(card)
        with self.assertRaises(ValueError):
            vc.resolve("Political Supporter", "BUSINESS")

    def test_responsive_thresholds(self):
        result = dict(broken=[], clipped=[], overflow=0, sizes={"name": 64, "body": 16})
        for width in WIDTHS:
            self.assertEqual(layout_issues(width, result), [])
        result["sizes"]["name"] = 76
        self.assertEqual(layout_issues(599, result), [])
        self.assertEqual(layout_issues(600, result), [[600, "name", 76]])
        self.assertEqual(layout_issues(1023, result), [[1023, "name", 76]])
        self.assertEqual(layout_issues(1024, result), [])
        result["sizes"]["name"] = 92
        self.assertEqual(layout_issues(1366, result), [[1366, "name", 92]])
        result.update(broken=["missing.png"], clipped=["role"], overflow=22)
        self.assertEqual(len(layout_issues(390, result)), 3)

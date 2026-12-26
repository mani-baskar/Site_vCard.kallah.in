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
        self.folder = designs / "t021"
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
        self.assertEqual(entries[0]["id"], "t021")
        self.assertEqual(entries[0]["status"], "reference")
        fixture(self.folder)
        self.cli("finish", "t021")
        for job in ("journalist", "கட்சி ஆதரவாளர்"):
            self.assertEqual(json.loads(self.cli("match", job))[0]["status"], "ready")
        self.assertEqual(json.loads(self.cli("match", "doctor")), [])
        self.assertIn("1 ready", self.cli("check"))

    def test_stale_draft_never_overwrites(self):
        self.register()
        before = self.catalog.read_bytes()
        with self.assertRaisesRegex(ValueError, "Next ID is t022"):
            self.cli("add", self.record, self.image, "--style", "Stale")
        self.assertEqual(self.catalog.read_bytes(), before)
        self.assertEqual((self.folder / "reference.png").read_bytes(), PIXEL)
        self.assertIn("t022 youtuber", self.cli("draft", "Travel Vlogger", self.image.with_suffix(".json")))

    def test_failed_registration_rolls_back(self):
        self.cli("draft", "மருத்துவர்", self.record)
        with self.assertRaisesRegex(ValueError, "invalid matches"):
            self.cli("add", self.record, self.image, "--style", "Fixture", "--fits", "bad_key")
        self.assertFalse(self.folder.exists())
        self.assertEqual(vc.load(self.catalog)["entries"], [])

    def test_broken_site_is_not_published(self):
        self.register()
        page = fixture(self.folder)
        for bad in (page.replace("preview_t021", "preview_t008"),
                    page.replace("sample.png", "missing.png"),
                    page.replace("./src/", "../src/"),
                    page.replace("./src/", "https://example.com/src/"),
                    page.replace("sample.png", "reference.png")):
            with self.subTest(page=bad[:200]):
                (self.folder / "index.html").write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.cli("finish", "t021")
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

    def test_plan_is_read_only_and_separate_from_matches(self):
        before = self.catalog.read_bytes()
        plan = json.loads(self.cli("plan"))
        self.assertEqual(len(plan), 20)
        self.assertEqual(plan[0]["id"], "t007")
        self.assertEqual(len(vc.MASTER["section_library"]), 18)
        self.assertEqual(len(vc.JOBS), 52)
        self.assertEqual(vc.resolve("Jewellery Shop"), "business_owner")
        self.assertEqual(vc.resolve("சேலைக் கடை"), "textile")
        for tid, design in vc.DESIGNS.items():
            brief = json.loads(self.cli("plan", tid))
            self.assertEqual(brief["status"], "planned")
            self.assertEqual(list(brief["ask"]), design["professions"])
            self.assertEqual(list(brief["sections"]), design["focus"])
        self.assertEqual(self.catalog.read_bytes(), before)
        self.assertEqual(json.loads(self.cli("match", "doctor", "--include-references")), [])

    def test_planned_ids_work_out_of_order_without_overwriting(self):
        for tid, key in [("t007", "doctor"), ("t014", "political_supporter"), ("t004", "restaurant")]:
            path = self.image.with_name(tid + ".json")
            self.cli("draft", key, path, "--plan", tid)
            card = vc.load(path)
            self.assertEqual(card["template_id"], tid)
            self.assertEqual([r["profession_id"] for r in card["roles"]], vc.DESIGNS[tid]["professions"])
            self.assertEqual(card["common"]["name"], vc.MASTER["preview_data"][key]["common"]["name"])
            if len(card["roles"]) > 1:
                self.assertTrue(all(c["role_ids"] == ["main"] for c in card["categories"]))
                self.assertEqual(card["items"], vc.MASTER["preview_data"][key]["items"])
            self.cli("add", path, self.image, "--plan", tid, "--style", "Fixture")
            self.assertEqual(json.loads(self.cli("plan", tid))["status"], "reference")
        before = self.catalog.read_bytes()
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.cli("draft", "doctor", self.record, "--plan", "t007")
        with self.assertRaisesRegex(ValueError, "primary profession"):
            self.cli("draft", "doctor", self.record, "--plan", "t018")
        self.cli("draft", "doctor", self.record, "--plan", "extra", "--also", "influencer")
        self.assertEqual(vc.load(self.record)["template_id"], "t021")
        self.assertEqual(self.catalog.read_bytes(), before)

    def test_ready_is_not_finished_twice(self):
        self.register()
        fixture(self.folder)
        self.cli("finish", "t021")
        before = self.catalog.read_bytes()
        with self.assertRaisesRegex(ValueError, "Already ready"):
            self.cli("finish", "t021")
        self.assertEqual(self.catalog.read_bytes(), before)

    def test_new_optional_fields_and_legacy_contract(self):
        card = vc.project("school", "t018")
        self.assertEqual(card["schema_version"], "2.2.0")
        card["schema_version"] = "2.1.0"
        vc.validate(card)
        card["common"].update(brand_color="#2244AA", review_url="https://school.example/review",
                              logo_url="https://school.example/logo.png", logo_alt="School emblem")
        with self.assertRaises(vc.ValidationError):
            vc.validate(card)
        card["schema_version"] = "2.2.0"
        card["roles"][0]["actions"].append("review")
        card["items"].append(dict(id="photo", title="Library", kind="photo", display="text",
                                  image_url="https://school.example/library.jpg", image_alt="Library shelves",
                                  description="New reading room", price=dict(amount=0, currency="INR")))
        card["categories"].append(dict(id="photos", title="Photos", section="gallery", item_ids=["photo"]))
        vc.validate(card)
        del card["items"][-1]["image_alt"]
        with self.assertRaises(vc.ValidationError):
            vc.validate(card)
        card["items"][-1]["image_alt"] = "Library shelves"
        card["common"]["brand_color"] = "url(unsafe)"
        with self.assertRaises(vc.ValidationError):
            vc.validate(card)

    def test_event_dates_and_type(self):
        card = vc.project("ngo", "t020")
        event = dict(starts_at="2027-01-01T15:00:00+05:30", ends_at="2027-01-01T10:00:00Z",
                     venue="Community hall")
        card["items"].append(dict(id="visit", kind="event", display="text", title="Visit",
                                  description="Visit the reading room", event=event))
        card["categories"][0]["item_ids"].append("visit")
        vc.validate(card)
        event["ends_at"] = "2027-01-01T09:00:00Z"
        with self.assertRaisesRegex(ValueError, "event time"):
            vc.validate(card)
        card["items"][-1]["kind"] = "product"
        with self.assertRaises(vc.ValidationError):
            vc.validate(card)

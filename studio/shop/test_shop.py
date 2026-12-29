"""Offline tests for the optional Studio shop."""
import json
import unittest
from unittest.mock import patch

from studio.shop import bundle


class ShopTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((bundle.HERE / "catalog.json").read_text(encoding="utf8"))

    def test_additive_build(self):
        shell = bundle.source("api/vCard/web/index.html")
        before, after = shell.split("</body>")
        result = bundle.render().decode()
        self.assertTrue(result.startswith(before))
        self.assertTrue(result.endswith("</body>" + after))
        self.assertEqual(result.count('id="ks-data"'), 1)
        config = json.loads(result.split('id="ks-data">')[1].split('</script>')[0])
        self.assertEqual([p['id'] for p in config['items']], ['pocket'])
        self.assertTrue(all(p['image'].startswith('data:image/webp;base64,') for p in config['items']))
        self.assertNotIn('cover', config)
        for old in ("Arch Stand","Onyx Stand","Violet Stand","Stand options","Stand model","Orbit Keychain","Coral Keychain"):
            self.assertNotIn(old, result)
        self.assertIn("#shop/keychains", result)
        self.assertEqual(config['plans'], json.loads(json.dumps(bundle.prices())))
        self.assertEqual(bundle.render().decode(), result)

    def test_invalid_product(self):
        entry = self.data["items"][0]
        for key, value in [('price', 0), ('price', True), ('category', 'missing'),
                           ('id', '../oops'), ('id', self.data["items"][1]["id"])]:
            with self.subTest(key=key, value=value), patch.dict(entry, {key: value}):
                with self.assertRaises(ValueError):
                    bundle.validate(self.data)

    def test_product_text_is_data(self):
        self.data['items'][3]['name'] = '</script>@@BASE@@'
        with patch.object(bundle.json, 'loads', return_value=self.data):
            result = bundle.render().decode()
        self.assertNotIn('</script>@@BASE@@', result)
        self.assertIn(r'\u003c/script\u003e\u0040\u0040BASE', result)

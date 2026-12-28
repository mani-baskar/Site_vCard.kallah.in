"""Run with VCARD_ASSETS pointing at the compiled private/assets folder."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

WEB = Path(__file__).resolve().parents[1] / 'web'
LANGUAGES = json.loads((WEB / 'languages.json').read_text(encoding='utf-8'))
CODES = 'ta en hi as bn brx doi gu kn ks kok mai ml mni mr ne or pa sa sat sd te ur'.split()


class CardLanguages(unittest.TestCase):
    def test_language_order_and_coverage(self):
        self.assertEqual([r['code'] for r in LANGUAGES], CODES)
        names = [r['english'] for r in LANGUAGES]
        self.assertEqual(names[:3], ['Tamil', 'English', 'Hindi'])
        self.assertEqual(names[3:], sorted(names[3:]))
        self.assertEqual(len(set(names)), 23)
        self.assertEqual({r['code'] for r in LANGUAGES if r['dir'] == 'rtl'}, {'ks', 'sd', 'ur'})
        keys = set(LANGUAGES[1]['labels'])
        self.assertTrue({'Language', 'Save Contact', 'Search', 'Share', 'Add to cart', 'Get quote'} <= keys)
        for row in LANGUAGES:
            with self.subTest(code=row['code']):
                self.assertTrue(row['native'].strip())
                self.assertEqual(set(row['labels']), keys)
                self.assertTrue(all(v.strip() for v in row['labels'].values()))

    @unittest.skipUnless(os.getenv('VCARD_ASSETS'), 'Build the theme assets first')
    def test_every_theme_uses_the_shared_picker(self):
        for i in range(1, 22):
            src = (Path(os.environ['VCARD_ASSETS']) / f't{i:03d}.html').read_text(encoding='utf-8')
            self.assertEqual(src.count('function language(){'), 1)
            self.assertEqual(json.loads(re.search(r'^const locales=(.*);$', src, re.M)[1]), LANGUAGES)
            self.assertIn('document.documentElement.dir=localeByCode.get(lang).dir', src)
            self.assertNotIn("options=['en','ta']", src)

    @unittest.skipUnless(shutil.which('node'), 'Node needed to run picker events')
    def test_picker_events(self):
        subprocess.run(['node', str(Path(__file__).with_name('languages.cjs'))], check=True)

"""Run with:  python3 -m unittest discover tests"""
import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import validate  # noqa: E402

GOOD = ('@menumarkup: 0.1\n@name: Test Diner\n@hours: Daily 08:00-16:00\n@address: 1 Main St\n@updated: 2026-12-01\n@source: photo\n\n'
        '## Mains\n- Burger ... 12\n')


def run(files):
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        for rel, text in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding='utf-8', newline='')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            count, report = validate.validate(root)
        return count, report, out.getvalue()


class ValidateTests(unittest.TestCase):
    def test_good_menu_passes(self):
        count, r, _ = run({'menus/us/ca/folsom/test-diner.menu': GOOD})
        self.assertEqual((count, r.errors, r.warnings), (1, 0, 0))

    def test_template_is_valid_once_copied(self):
        template = (ROOT / 'TEMPLATE.menu.txt').read_text(encoding='utf-8')
        _, r, out = run({'menus/us/ca/folsom/restaurant-name.menu': template})
        self.assertEqual(r.errors, 0, out)

    def test_bad_paths(self):
        cases = ['menus/usa/ca/folsom/x.menu', 'menus/us/ca/Folsom/x.menu', 'menus/us/ca/folsom/My Place.menu',
                 'menus/us/folsom/x.menu', 'elsewhere/us/ca/folsom/x.menu']
        for rel in cases:
            _, r, _ = run({rel: GOOD})
            self.assertGreater(r.errors, 0, rel)

    def test_parse_error_reports_line(self):
        _, r, out = run({'menus/us/ca/folsom/x.menu': GOOD + '- Burger ... twelve\n'})
        self.assertEqual(r.errors, 1)
        self.assertIn('x.menu:10', out)

    def test_required_fields(self):
        _, r, _ = run({'menus/us/ca/folsom/x.menu': GOOD.replace('@updated: 2026-12-01\n', '')})
        self.assertEqual(r.errors, 1)
        _, r, _ = run({'menus/us/ca/folsom/x.menu': GOOD.replace('2026-12-01', '2026-13-45')})
        self.assertEqual(r.errors, 1)
        _, r, _ = run({'menus/us/ca/folsom/x.menu': GOOD.replace('2026-12-01', '2099-01-01')})
        self.assertEqual(r.errors, 1)

    def test_hours_required_and_checked(self):
        _, r, out = run({'menus/us/ca/folsom/x.menu': GOOD.replace('@hours: Daily 08:00-16:00\n', '')})
        self.assertEqual(r.errors, 1)
        self.assertIn('@hours', out)
        _, r, out = run({'menus/us/ca/folsom/x.menu': GOOD.replace('Daily 08:00-16:00', '8am-4pm')})
        self.assertEqual(r.errors, 1)
        self.assertIn('x.menu:3', out)

    def test_empty_menu_is_an_error(self):
        _, r, _ = run({'menus/us/ca/folsom/x.menu': GOOD.replace('- Burger ... 12\n', '')})
        self.assertEqual(r.errors, 1)

    def test_warnings_do_not_fail(self):
        text = GOOD.replace('@source: photo\n', '').replace('\n', '\r\n')
        _, r, _ = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual((r.errors, r.warnings), (0, 2))

    def test_duplicate_name_in_same_city(self):
        _, r, out = run({'menus/us/ca/folsom/a.menu': GOOD, 'menus/us/ca/folsom/b.menu': GOOD})
        self.assertEqual(r.warnings, 1)
        self.assertIn('duplicate', out)

    def test_non_menu_files_rejected(self):
        for rel in ('menus/us/ca/the-folsom-cafe', 'menus/us/ca/folsom/cafe.menu.txt', 'menus/us/ca/folsom/notes.md'):
            _, r, out = run({rel: GOOD})
            self.assertEqual(r.errors, 1, rel)
            self.assertIn('only .menu files', out)
        _, r, _ = run({'menus/.gitkeep': '', 'menus/us/ca/folsom/x.menu': GOOD})
        self.assertEqual(r.errors, 0)

    def test_dashes_and_ellipsis_warn_but_pass(self):
        text = GOOD.replace('- Burger ... 12', '\u2013 Burger \u2026 12\n\u2014 Fries ... 4\n  + Cheese \u2026 1')
        _, r, out = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual((r.errors, r.warnings), (0, 4), out)
        self.assertIn('x.menu:9: item starts with an en dash', out)
        self.assertIn('x.menu:10: item starts with an em dash', out)
        self.assertIn('x.menu:11: use three dots', out)

    def test_dashes_in_descriptions_are_fine(self):
        text = GOOD.replace('- Burger ... 12', '- Burger ... 12\n  \u2013 house favorite \u2026 really')
        _, r, out = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual((r.errors, r.warnings), (0, 0), out)

    def test_indented_section_description_is_fine(self):
        text = GOOD.replace('## Mains\n', '## Mains\n  Served with fries.\n')
        _, r, out = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual((r.errors, r.warnings), (0, 0), out)

    def test_unindented_text_after_item_warns(self):
        text = GOOD.replace('- Burger ... 12\n', '- Burger ... 12\nBeef, cheddar, pickles.\n')
        _, r, out = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual((r.errors, r.warnings), (0, 1), out)
        self.assertIn('x.menu:10: this line is not indented, so it describes the section instead of "Burger"', out)
        # after a blank line it's a deliberate section note: no warning
        text = GOOD.replace('- Burger ... 12\n', '- Burger ... 12\n\nAll burgers come with fries.\n')
        _, r, out = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual(r.warnings, 0, out)

    def test_price_without_leader_warns(self):
        text = GOOD.replace('- Burger ... 12\n', '- Burger ... 12\n  + add chicken 3.95\n- Fries 4 | 6 [v]\n- Combo #2 ... 9\n')
        _, r, out = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual((r.errors, r.warnings), (0, 2), out)
        self.assertIn('x.menu:10: this looks like a price', out)
        self.assertIn('x.menu:11: this looks like a price', out)

    def test_dash_in_price_range_warns(self):
        text = GOOD.replace('- Burger ... 12\n', '- Burger ... 12\u201314\n- Pie \u2013 Apple ... 6\n')
        _, r, out = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual((r.errors, r.warnings), (0, 1), out)
        self.assertIn('x.menu:9: use a hyphen (-) in price ranges', out)

    def test_non_breaking_space_warns_but_parses(self):
        text = GOOD.replace('- Burger ... 12\n', '- Burger ... 12\n-\u00a0Fries ... 4\n')
        _, r, out = run({'menus/us/ca/folsom/x.menu': text})
        self.assertEqual((r.errors, r.warnings), (0, 1), out)
        self.assertIn('x.menu:10: contains a non-breaking space', out)

    def test_github_annotations(self):
        import os
        os.environ['GITHUB_ACTIONS'] = 'true'
        try:
            _, _, out = run({'menus/us/ca/folsom/x.menu': GOOD + '- Burger ... twelve\n'})
        finally:
            del os.environ['GITHUB_ACTIONS']
        self.assertIn('::error file=menus/us/ca/folsom/x.menu,line=10::', out)


if __name__ == '__main__':
    unittest.main()

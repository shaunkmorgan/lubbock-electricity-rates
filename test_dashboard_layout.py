import unittest
from pathlib import Path
from dashboard_layout import header, footer
from refresh_dashboard import refresh
from public_links import ENROLL, RENEWAL_FORM

class TestDashboardLayout(unittest.TestCase):
    def test_links_and_private_boundary(self):
        page = header() + footer()
        self.assertIn(ENROLL, page)
        self.assertIn('id="renewal"', page)
        self.assertEqual(RENEWAL_FORM, 'https://forms.gle/4vvztUZqpomGMFyh7')
        self.assertEqual(page.count(f'href="{RENEWAL_FORM}"'), 2)
        self.assertIn('Text or Call Shaun: 806-319-5429', page)
        self.assertIn('href="sms:+18063195429"', page)
        self.assertIn('href="tel:+18063195429"', page)
        self.assertNotIn('/br/energyego', page)
        self.assertNotIn('docs.google.com/spreadsheets', page)

    def test_refresh_preserves_snapshot(self):
        body = '<p class="card">Collection: sample</p>' + '<table><tr><td>12.9</td></tr></table>' * 3
        updated = refresh(header() + body + footer())
        self.assertIn(body, updated)
        self.assertEqual(refresh(updated), updated)
        with self.assertRaises(ValueError):
            refresh(header() + '<p class="card">Collection: sample</p>' + footer())

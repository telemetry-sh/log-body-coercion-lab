from __future__ import annotations

import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"


class MarkupParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.inline_scripts = 0
        self.inline_styles = 0
        self._in_script_without_src = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "script" and not values.get("src"):
            self.inline_scripts += 1
        if values.get("style"):
            self.inline_styles += 1


class StaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = (PUBLIC / "index.html").read_text()
        cls.css = (PUBLIC / "styles.css").read_text()
        cls.js = (PUBLIC / "app.js").read_text()
        cls.parser = MarkupParser()
        cls.parser.feed(cls.html)

    def test_required_assets_exist(self) -> None:
        for asset in ("index.html", "styles.css", "app.js"):
            self.assertTrue((PUBLIC / asset).is_file())

    def test_frontend_has_no_inline_code(self) -> None:
        self.assertEqual(self.parser.inline_scripts, 0)
        self.assertEqual(self.parser.inline_styles, 0)
        self.assertNotIn("innerHTML", self.js)

    def test_interactive_contract_ids_exist(self) -> None:
        required = {
            "logsPerMinute",
            "structuredPercent",
            "fieldsPerEvent",
            "pipeline",
            "coverageRadar",
            "queryList",
        }
        self.assertTrue(required.issubset(self.parser.ids))

    def test_responsive_and_accessible_contracts_exist(self) -> None:
        self.assertIn("@media (max-width: 760px)", self.css)
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.css)
        self.assertIn('aria-live="polite"', self.html)
        self.assertIn('aria-label="Pipeline mode"', self.html)

    def test_security_headers_are_configured(self) -> None:
        server = (ROOT / "service" / "server.py").read_text()
        for header in (
            "Content-Security-Policy",
            "X-Content-Type-Options",
            "Referrer-Policy",
            "X-Frame-Options",
        ):
            self.assertIn(header, server)


if __name__ == "__main__":
    unittest.main()

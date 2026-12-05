import unittest
from pathlib import Path


class SiteAccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = Path("site/index.html").read_text(encoding="utf-8")
        cls.css = Path("site/styles.css").read_text(encoding="utf-8")
        cls.javascript = Path("site/app.js").read_text(encoding="utf-8")
        cls.workflow = Path(".github/workflows/pages.yml").read_text(encoding="utf-8")

    def test_page_has_navigation_landmarks_skip_link_and_labelled_regions(self) -> None:
        self.assertIn('href="#overview">Skip to the answer', self.html)
        self.assertIn('<main id="overview">', self.html)
        self.assertIn('aria-label="Primary navigation"', self.html)
        self.assertIn("<caption", self.html)
        for element_id in (
            "answer-short",
            "answer-detail",
            "conditions",
            "daily-chart",
            "station-table",
            "weather-grid",
            "checks",
            "data-refresh",
        ):
            self.assertIn(f'id="{element_id}"', self.html)

    def test_every_chart_explains_why_it_exists_and_how_to_read_it(self) -> None:
        self.assertEqual(self.html.count("<b>Why this chart:</b>"), 3)
        self.assertEqual(self.html.count("<b>How to read it:</b>"), 3)

    def test_dashboard_refreshes_and_renders_live_sentences(self) -> None:
        self.assertIn('cache: "no-store"', self.javascript)
        self.assertIn("window.setInterval", self.javascript)
        self.assertIn("effect.answer.detail", self.javascript)
        self.assertIn("renderWeather(data.cities)", self.javascript)
        self.assertIn('role="img"', self.javascript)
        summary = Path("site/data/summary.json").read_text(encoding="utf-8")
        self.assertIn('"weatherEffect"', summary)

    def test_reduced_motion_is_honoured_in_css_and_javascript(self) -> None:
        self.assertIn("prefers-reduced-motion: reduce", self.css)
        self.assertIn('reduceMotion ? "auto" : "smooth"', self.javascript)

    def test_manual_collection_forces_both_sources_in_one_workflow(self) -> None:
        self.assertIn("default: true", self.workflow)
        self.assertIn("Collect synchronized DWD snapshot", self.workflow)
        self.assertIn("Collect synchronized DB snapshot", self.workflow)
        self.assertEqual(self.workflow.count("&& '--force' || ''"), 2)

    def test_mobile_layout_and_visible_keyboard_focus_exist(self) -> None:
        self.assertIn("@media (max-width: 760px)", self.css)
        self.assertIn(":focus-visible", self.css)


if __name__ == "__main__":
    unittest.main()

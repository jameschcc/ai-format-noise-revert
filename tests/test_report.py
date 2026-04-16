from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_format_noise_revert.cli import ProcessResult
from ai_format_noise_revert.report import render_html_report


class HtmlReportTests(unittest.TestCase):
    def test_render_html_report_contains_side_by_side_diff_markup(self) -> None:
        html = render_html_report(
            [
                ProcessResult(
                    file_path=Path("example.py"),
                    status="updated",
                    message="rewrote file using HEAD formatting",
                    original_text="def add(a, b):\n    return a + b\n",
                    updated_text="def add(a, b):\n    return a - b\n",
                )
            ]
        )

        self.assertIn("Before (HEAD)", html)
        self.assertIn("After (cleaned)", html)
        self.assertIn("example.py", html)
        self.assertIn("diff-add", html)
        self.assertIn("diff-remove", html)
        self.assertIn('href="#example-py-row-2"', html)
        self.assertIn('id="example-py-row-2"', html)
        self.assertIn("ai-fmt-revert", html)
        self.assertIn("Keep the logic, drop the churn.", html)
        self.assertIn("brand-mark", html)
        self.assertIn('href="#example-py-row-2"', html)
        self.assertIn('id="example-py-row-2"', html)


if __name__ == "__main__":
    unittest.main()
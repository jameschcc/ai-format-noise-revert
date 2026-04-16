import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_format_noise_revert.core import merge_original_formatting


class MergeOriginalFormattingTests(unittest.TestCase):
    def test_merge_restores_original_spacing_for_unchanged_code(self) -> None:
        original = "def add(a, b):\n    return a + b\n"
        current = "def add( a , b ) :\n  return a + b\n"

        self.assertEqual(merge_original_formatting(original, current), original)

    def test_merge_keeps_logic_change_with_original_style(self) -> None:
        original = "def add(a, b):\n    return a + b\n"
        current = "def add( a , b ) :\n  return a - b\n"

        self.assertEqual(
            merge_original_formatting(original, current),
            "def add(a, b):\n    return a - b\n",
        )

    def test_merge_handles_inserted_argument(self) -> None:
        original = "result = add(a, b)\n"
        current = "result = add( a , b , c )\n"

        self.assertEqual(
            merge_original_formatting(original, current),
            "result = add(a, b, c)\n",
        )


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_format_noise_revert.cli import process_file


def _run(command: list[str], cwd: Path) -> None:
    subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True)


class ProcessFileTests(unittest.TestCase):
    def test_process_file_rewrites_using_head_formatting(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = Path(temp_dir)
            file_path = repo / "example.py"
            file_path.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")

            _run(["git", "init"], repo)
            _run(["git", "config", "user.name", "Test User"], repo)
            _run(["git", "config", "user.email", "test@example.com"], repo)
            _run(["git", "add", "example.py"], repo)
            _run(["git", "commit", "-m", "initial"], repo)

            file_path.write_text("def add( a , b ) :\n  return a - b\n", encoding="utf-8")

            result = process_file(file_path)

            self.assertEqual(result.status, "updated")
            self.assertEqual(
                file_path.read_text(encoding="utf-8"),
                "def add(a, b):\n    return a - b\n",
            )


if __name__ == "__main__":
    unittest.main()

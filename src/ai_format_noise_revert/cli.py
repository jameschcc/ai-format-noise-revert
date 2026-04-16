from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import webbrowser

from .core import iter_supported_files, is_supported_file, merge_original_formatting
from .report import write_html_report


@dataclass(frozen=True)
class ProcessResult:
    file_path: Path
    status: str
    message: str
    original_text: str | None = None
    updated_text: str | None = None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-fmt-revert",
        description="Revert formatter noise while preserving logic edits using the Git HEAD version as style source.",
    )
    target_group = parser.add_mutually_exclusive_group(required=True)
    target_group.add_argument("-f", "--file", type=Path, help="Path to a single file to process")
    target_group.add_argument("-d", "--dir", type=Path, help="Path to a directory to process recursively")
    parser.add_argument("-b", "--backup", action="store_true", help="Create a .bak copy before rewriting a file")
    parser.add_argument(
        "--html-report",
        type=Path,
        help="Optional custom path for the single-page side-by-side HTML report",
    )
    parser.add_argument(
        "--open-report",
        action="store_true",
        help="Deprecated compatibility flag; reports are generated and opened automatically",
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Disable HTML report generation and browser opening for automation or wrapper CLIs",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")
    return parser


def _run_git(repo_root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def find_repo_root(path: Path) -> Path:
    search_root = path if path.is_dir() else path.parent
    result = subprocess.run(
        ["git", "-C", str(search_root), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"{path} is not inside a Git repository")
    return Path(result.stdout.strip())


def read_head_version(file_path: Path, repo_root: Path) -> str:
    relative_path = PurePosixPath(file_path.resolve().relative_to(repo_root.resolve()).as_posix())
    result = _run_git(repo_root, ["show", f"HEAD:{relative_path}"])
    if result.returncode != 0:
        stderr = result.stderr.strip() or "file is not available in HEAD"
        raise RuntimeError(stderr)
    return result.stdout


def process_file(file_path: Path, create_backup: bool = False) -> ProcessResult:
    if not file_path.exists():
        return ProcessResult(file_path, "error", "file does not exist")
    if not is_supported_file(file_path):
        return ProcessResult(file_path, "skipped", "unsupported file extension")

    try:
        repo_root = find_repo_root(file_path)
        original_text = read_head_version(file_path, repo_root)
    except RuntimeError as error:
        return ProcessResult(file_path, "error", str(error))

    current_text = file_path.read_text(encoding="utf-8")
    merged_text = merge_original_formatting(original_text, current_text)

    if merged_text == current_text:
        return ProcessResult(
            file_path,
            "unchanged",
            "no formatting noise detected",
            original_text=original_text,
            updated_text=merged_text,
        )

    if create_backup:
        backup_path = file_path.with_name(f"{file_path.name}.bak")
        shutil.copy2(file_path, backup_path)

    file_path.write_text(merged_text, encoding="utf-8", newline="")
    return ProcessResult(
        file_path,
        "updated",
        "rewrote file using HEAD formatting",
        original_text=original_text,
        updated_text=merged_text,
    )


def _collect_targets(file_path: Path | None, dir_path: Path | None) -> list[Path]:
    if file_path is not None:
        return [file_path]
    assert dir_path is not None
    return iter_supported_files(dir_path)


def _resolve_report_path(report_path: Path | None) -> Path:
    if report_path is not None:
        return report_path
    return Path.cwd() / "ai-fmt-revert-report.html"


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    targets = _collect_targets(args.file, args.dir)
    if not targets:
        parser.error("no supported files found")

    results = [process_file(path, create_backup=args.backup) for path in targets]

    if not args.no_report:
        report_path = _resolve_report_path(args.html_report)
        write_html_report(report_path, results)
        if args.verbose:
            print(f"[report] {report_path}: wrote HTML diff report")
        webbrowser.open(report_path.resolve().as_uri())

    updated = 0
    errors = 0
    for result in results:
        if result.status == "updated":
            updated += 1
        elif result.status == "error":
            errors += 1

        if args.verbose or result.status in {"updated", "error"}:
            print(f"[{result.status}] {result.file_path}: {result.message}")

    if not args.verbose:
        print(
            f"Processed {len(results)} file(s): {updated} updated, {errors} error(s), {len(results) - updated - errors} unchanged/skipped."
        )

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

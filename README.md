# ai-format-noise-revert

**AI changed the logic and reformatted the whole file?**
This tool removes formatting noise and keeps only the real code changes.

<img width="2719" height="966" alt="image" src="https://github.com/user-attachments/assets/818c95b1-f9fb-4d3f-93b7-067499be7a40" />

Example HTML review report generated after cleanup.

## Why this matters

<table>
	<tr>
		<td valign="top"><strong>Before cleanup</strong></td>
		<td valign="top"><strong>After cleanup</strong></td>
	</tr>
	<tr>
		<td valign="top">AI or formatters help turn a tiny edit into a giant noisy diff.</td>
		<td valign="top">Only the exact meaningful diff remains.</td>
	</tr>
	<tr>
		<td valign="top"><img width="85" height="804" alt="Before cleanup diff" src="https://github.com/user-attachments/assets/f76a2d9a-16e5-4a4c-affb-19d96b6bd011" /></td>
		<td valign="top"><img width="43" height="362" alt="After cleanup diff" src="https://github.com/user-attachments/assets/f1675b35-1345-4ff3-a97e-f667c148cae6" /></td>
	</tr>
</table>


**Revert AI-generated formatting noise. Keep the logic, drop the churn.**

AI agents often make real code edits and then run a formatter across the file.
This tool compares your working tree file against the version in Git `HEAD`, keeps the new logic, and restores the original formatting style for unchanged code.

## Why Use This?

- 🚫 **Eliminate junk diffs**: Collapse formatter-only changes back to the style already in your repo.
- 🛠 **Git-backed**: Uses the file in `HEAD` as the source of truth for formatting.
- ⚡ **Lightweight**: Pure Python, no `node_modules` or formatter-specific runtime required.
- 🎯 **Targeted**: Keeps token-level logic changes while reusing original spacing around unchanged code.

## How It Works

1. Read the current file from disk.
2. Read the same file from Git `HEAD`.
3. Tokenize both versions while ignoring whitespace-only differences.
4. Rebuild the file by reusing original formatting for unchanged token sequences and current text for changed token sequences.

This makes the tool useful after formatter noise from tools like `dart format`, `black`, `autopep8`, `prettier`, or `google-java-format`.

## Installation

### Install via pip (Recommended)
```bash
pip install ai-format-noise-revert
```

### Install from Source (for development)
```bash
git clone https://github.com/your-username/ai-format-noise-revert.git
cd ai-format-noise-revert
pip install .
```

### Development Setup
```bash
python -m unittest discover -s tests
```

## Usage

### Basic Usage
```bash
# Revert formatting noise in a single tracked file
ai-fmt-revert --file path/to/your/file.dart

# Revert every supported tracked file in a directory
ai-fmt-revert --dir path/to/your/src

# Keep a .bak copy before rewriting files
ai-fmt-revert --dir lib --backup --verbose

# Run cleanup, and a side-by-side HTML report will be generated and opened automatically
ai-fmt-revert --dir lib

# Use a custom report filename and it will still open automatically
ai-fmt-revert --dir lib --html-report diff-report.html

# Disable report generation and browser opening entirely
ai-fmt-revert --dir lib --no-report

# Legacy compatibility flag; no longer required
ai-fmt-revert --dir lib --open-report
```

### Options
| Option | Description |
| :--- | :--- |
| `-f, --file` | Path to a single file (required if `--dir` is not used) |
| `-d, --dir` | Path to a directory (processes all files recursively) |
| `-b, --backup` | Create a backup of the original file (e.g., `file.dart.bak`) |
| `--html-report` | Optional custom output path for the HTML diff report; the report is always opened automatically |
| `--open-report` | Compatibility flag only; reports are already generated and opened automatically |
| `--no-report` | Disable HTML report generation and browser opening entirely |
| `-v, --verbose` | Enable verbose output |
| `-h, --help` | Show help message |

## HTML Report

Every run writes a single self-contained HTML report and opens it automatically after generation.

If you pass `--no-report`, the tool skips report generation and does not open the browser.

- Left side: file content from Git `HEAD`
- Right side: cleaned output after formatting noise is reverted
- Top summary: changed files, added lines, removed lines
- Per-file overview bar: rough distribution of changes across the file, clickable to jump to the corresponding changed block
- Red highlights: removed code
- Green highlights: added code

This is useful when you want a quick visual review of the meaningful diff after cleanup.

## Requirements

- The target file must live inside a Git repository.
- The target file must already exist in `HEAD`.
- The current implementation processes these extensions: `.dart`, `.java`, `.js`, `.jsx`, `.mjs`, `.py`, `.ts`, `.tsx`.

## Example Workflow
1. Use AI Agent to modify code (logic changes + auto-formatting).
2. Run: `ai-fmt-revert --dir lib/ --backup`
3. Review diff — only **actual logic changes** remain.

## Supported Formats
- **Dart/Flutter**: `.dart`
- **Python**: `.py`
- **JavaScript/TypeScript**: `.js`, `.jsx`, `.mjs`, `.ts`, `.tsx`
- **Java**: `.java`

## Limitations

- This version relies on Git `HEAD`; it does not infer an original style from untracked files.
- It is best when the main noise is whitespace and line-wrapping churn around otherwise related code.
- Very large structural rewrites can still require manual review.

## License
GPL-3.0-only


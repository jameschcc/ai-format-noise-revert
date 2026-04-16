from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .cli import ProcessResult


@dataclass(frozen=True)
class DiffLine:
    left_html: str
    right_html: str
    left_class: str
    right_class: str
    left_number: str
    right_number: str


def _wrap_segments(text: str, tag: str, matcher: SequenceMatcher[str]) -> str:
    parts: list[str] = []
    for opcode, start, end, _, _ in matcher.get_opcodes():
        segment = escape(text[start:end])
        if not segment:
            continue
        if opcode in {"replace", tag}:
            class_name = "diff-remove" if tag == "delete" else "diff-add"
            parts.append(f'<span class="{class_name}">{segment}</span>')
        else:
            parts.append(segment)
    return "".join(parts)


def _highlight_pair(left: str, right: str) -> tuple[str, str]:
    matcher = SequenceMatcher(a=left, b=right, autojunk=False)
    left_html = []
    right_html = []

    for opcode, left_start, left_end, right_start, right_end in matcher.get_opcodes():
        left_segment = escape(left[left_start:left_end])
        right_segment = escape(right[right_start:right_end])

        if opcode == "equal":
            left_html.append(left_segment)
            right_html.append(right_segment)
        else:
            if left_segment:
                left_html.append(f'<span class="diff-remove">{left_segment}</span>')
            if right_segment:
                right_html.append(f'<span class="diff-add">{right_segment}</span>')

    return "".join(left_html), "".join(right_html)


def _line_rows(original_text: str, updated_text: str) -> list[DiffLine]:
    original_lines = original_text.splitlines()
    updated_lines = updated_text.splitlines()
    matcher = SequenceMatcher(a=original_lines, b=updated_lines, autojunk=False)

    rows: list[DiffLine] = []
    left_line_number = 1
    right_line_number = 1

    for opcode, left_start, left_end, right_start, right_end in matcher.get_opcodes():
        if opcode == "equal":
            for index in range(left_end - left_start):
                left_line = escape(original_lines[left_start + index])
                right_line = escape(updated_lines[right_start + index])
                rows.append(
                    DiffLine(
                        left_html=left_line or " ",
                        right_html=right_line or " ",
                        left_class="",
                        right_class="",
                        left_number=str(left_line_number),
                        right_number=str(right_line_number),
                    )
                )
                left_line_number += 1
                right_line_number += 1
            continue

        if opcode == "replace":
            paired_count = min(left_end - left_start, right_end - right_start)
            for index in range(paired_count):
                left_html, right_html = _highlight_pair(
                    original_lines[left_start + index],
                    updated_lines[right_start + index],
                )
                rows.append(
                    DiffLine(
                        left_html=left_html or " ",
                        right_html=right_html or " ",
                        left_class="line-remove",
                        right_class="line-add",
                        left_number=str(left_line_number),
                        right_number=str(right_line_number),
                    )
                )
                left_line_number += 1
                right_line_number += 1

            for index in range(left_start + paired_count, left_end):
                rows.append(
                    DiffLine(
                        left_html=f'<span class="diff-remove">{escape(original_lines[index]) or " "}</span>',
                        right_html=" ",
                        left_class="line-remove",
                        right_class="",
                        left_number=str(left_line_number),
                        right_number="",
                    )
                )
                left_line_number += 1

            for index in range(right_start + paired_count, right_end):
                rows.append(
                    DiffLine(
                        left_html=" ",
                        right_html=f'<span class="diff-add">{escape(updated_lines[index]) or " "}</span>',
                        left_class="",
                        right_class="line-add",
                        left_number="",
                        right_number=str(right_line_number),
                    )
                )
                right_line_number += 1
            continue

        if opcode == "delete":
            for index in range(left_start, left_end):
                rows.append(
                    DiffLine(
                        left_html=f'<span class="diff-remove">{escape(original_lines[index]) or " "}</span>',
                        right_html=" ",
                        left_class="line-remove",
                        right_class="",
                        left_number=str(left_line_number),
                        right_number="",
                    )
                )
                left_line_number += 1
            continue

        if opcode == "insert":
            for index in range(right_start, right_end):
                rows.append(
                    DiffLine(
                        left_html=" ",
                        right_html=f'<span class="diff-add">{escape(updated_lines[index]) or " "}</span>',
                        left_class="",
                        right_class="line-add",
                        left_number="",
                        right_number=str(right_line_number),
                    )
                )
                right_line_number += 1

    return rows


def _render_entry(file_path: Path, original_text: str, updated_text: str, status: str) -> str:
    rows = _line_rows(original_text, updated_text)
    if not rows:
        rows = [DiffLine(" ", " ", "", "", "", "")]

    row_html = "".join(
        "<tr>"
        f'<td class="line-number">{row.left_number}</td>'
        f'<td class="code-cell {row.left_class}"><pre>{row.left_html}</pre></td>'
        f'<td class="line-number">{row.right_number}</td>'
        f'<td class="code-cell {row.right_class}"><pre>{row.right_html}</pre></td>'
        "</tr>"
        for row in rows
    )

    return (
        '<section class="file-card">'
        f'<div class="file-header"><h2>{escape(str(file_path))}</h2><span class="status-pill">{escape(status)}</span></div>'
        '<div class="table-wrap">'
        '<table class="diff-table">'
      '<colgroup>'
      '<col class="col-line-number">'
      '<col class="col-code">'
      '<col class="col-line-number">'
      '<col class="col-code">'
      '</colgroup>'
        '<thead><tr><th colspan="2">Before (HEAD)</th><th colspan="2">After (cleaned)</th></tr></thead>'
        f"<tbody>{row_html}</tbody>"
        "</table>"
        "</div>"
        "</section>"
    )


def render_html_report(results: list[ProcessResult]) -> str:
    entries: list[str] = []
    changed_count = 0

    for result in results:
        if result.original_text is None or result.updated_text is None:
            continue
        if result.original_text != result.updated_text:
            changed_count += 1
        entries.append(
            _render_entry(result.file_path, result.original_text, result.updated_text, result.status)
        )

    if not entries:
        entries.append('<section class="empty-state">No comparable files were available for the report.</section>')

    return f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\">
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
  <title>ai-fmt-revert report</title>
  <style>
    :root {{
      --bg: #f4efe6;
      --surface: rgba(255, 252, 247, 0.92);
      --border: #d8cbb9;
      --text: #201a14;
      --muted: #6b6258;
      --add-bg: #e0f4dd;
      --add-fg: #1f5d2f;
      --remove-bg: #f8dfdf;
      --remove-fg: #8d2121;
      --shadow: 0 24px 60px rgba(62, 41, 18, 0.12);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--text);
      background:
        radial-gradient(circle at top left, rgba(146, 196, 125, 0.2), transparent 32%),
        radial-gradient(circle at top right, rgba(198, 109, 91, 0.16), transparent 26%),
        linear-gradient(180deg, #fbf7f0, var(--bg));
    }}
    .page {{
      max-width: 1400px;
      margin: 0 auto;
      padding: 48px 24px 64px;
    }}
    .hero {{
      display: grid;
      gap: 8px;
      margin-bottom: 28px;
    }}
    .hero h1 {{
      margin: 0;
      font-size: clamp(2rem, 4vw, 3.25rem);
      line-height: 1;
      letter-spacing: -0.03em;
    }}
    .hero p {{
      margin: 0;
      max-width: 72ch;
      color: var(--muted);
      font-size: 1rem;
    }}
    .summary {{
      display: inline-flex;
      width: fit-content;
      gap: 12px;
      padding: 10px 14px;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: rgba(255, 252, 247, 0.75);
      color: var(--muted);
    }}
    .file-card {{
      margin-top: 24px;
      padding: 18px;
      border: 1px solid var(--border);
      border-radius: 24px;
      background: var(--surface);
      box-shadow: var(--shadow);
      backdrop-filter: blur(14px);
    }}
    .file-header {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: center;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }}
    .file-header h2 {{
      margin: 0;
      font-size: 1.05rem;
      overflow-wrap: anywhere;
    }}
    .status-pill {{
      padding: 6px 10px;
      border-radius: 999px;
      border: 1px solid var(--border);
      color: var(--muted);
      font-size: 0.9rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }}
    .table-wrap {{ overflow-x: auto; }}
    .diff-table {{
      width: 100%;
      border-collapse: separate;
      border-spacing: 0;
      table-layout: fixed;
      font-family: Consolas, "SFMono-Regular", monospace;
      font-size: 13px;
    }}
    .diff-table col.col-line-number {{ width: 5em; }}
    .diff-table col.col-code {{ width: auto; }}
    .diff-table th {{
      position: sticky;
      top: 0;
      background: #f8f2e7;
      color: var(--muted);
      text-align: left;
      padding: 12px;
      border-bottom: 1px solid var(--border);
    }}
    .diff-table td {{
      vertical-align: top;
      border-bottom: 1px solid rgba(216, 203, 185, 0.45);
    }}
    .line-number {{
      padding: 10px 12px;
      text-align: right;
      white-space: nowrap;
      color: #998d7d;
      user-select: none;
      background: rgba(248, 242, 231, 0.7);
    }}
    .code-cell {{
      padding: 0;
      background: rgba(255, 255, 255, 0.58);
    }}
    .code-cell pre {{
      margin: 0;
      padding: 10px 12px;
      white-space: pre-wrap;
      word-break: break-word;
      min-height: 39px;
    }}
    .line-add {{ background: rgba(224, 244, 221, 0.62); }}
    .line-remove {{ background: rgba(248, 223, 223, 0.62); }}
    .diff-add {{
      background: var(--add-bg);
      color: var(--add-fg);
      outline: 1px solid rgba(31, 93, 47, 0.2);
      border-radius: 4px;
    }}
    .diff-remove {{
      background: var(--remove-bg);
      color: var(--remove-fg);
      outline: 1px solid rgba(141, 33, 33, 0.2);
      border-radius: 4px;
    }}
    .empty-state {{
      margin-top: 24px;
      padding: 32px;
      border: 1px dashed var(--border);
      border-radius: 24px;
      background: rgba(255, 252, 247, 0.72);
      color: var(--muted);
      text-align: center;
    }}
    @media (max-width: 900px) {{
      .page {{ padding: 28px 12px 40px; }}
      .file-card {{ padding: 12px; border-radius: 18px; }}
      .diff-table {{ font-size: 12px; }}
      .line-number {{ padding: 8px; }}
    }}
  </style>
</head>
<body>
  <main class=\"page\">
    <header class=\"hero\">
      <h1>What changed</h1>
      <p>Left is the file from Git HEAD. Right is the cleaned output after formatter-noise reversion. Removed code is highlighted in red and added code is highlighted in green.</p>
      <div class=\"summary\">{changed_count} file(s) with meaningful diffs</div>
    </header>
    {''.join(entries)}
  </main>
</body>
</html>
"""


def write_html_report(report_path: Path, results: list[ProcessResult]) -> Path:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_html_report(results), encoding="utf-8")
    return report_path
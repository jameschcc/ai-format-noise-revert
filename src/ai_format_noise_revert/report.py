from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from html import escape
from pathlib import Path
import re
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


@dataclass(frozen=True)
class OverviewSegment:
    kind: str
    start_row: int
    end_row: int


@dataclass(frozen=True)
class DiffStats:
    added_lines: int
    removed_lines: int
    total_rows: int
    segments: tuple[OverviewSegment, ...]


def _slugify(value: str) -> str:
  slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
  return slug or "file"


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


def _classify_row(row: DiffLine) -> str | None:
    if row.left_class and row.right_class:
        return "change"
    if row.right_class:
        return "add"
    if row.left_class:
        return "remove"
    return None


def _diff_stats(rows: list[DiffLine]) -> DiffStats:
    added_lines = 0
    removed_lines = 0
    segments: list[OverviewSegment] = []

    active_kind: str | None = None
    active_start = 0

    for index, row in enumerate(rows):
        if row.right_class == "line-add":
            added_lines += 1
        if row.left_class == "line-remove":
            removed_lines += 1

        kind = _classify_row(row)
        if kind == active_kind:
            continue
        if active_kind is not None:
            segments.append(OverviewSegment(active_kind, active_start, index))
        active_kind = kind
        active_start = index

    if active_kind is not None:
        segments.append(OverviewSegment(active_kind, active_start, len(rows)))

    return DiffStats(
        added_lines=added_lines,
        removed_lines=removed_lines,
        total_rows=max(len(rows), 1),
        segments=tuple(segments),
    )


def _render_overview(stats: DiffStats, entry_id: str) -> str:
  if not stats.segments:
    return '<div class="diff-overview"><span class="overview-empty"></span></div>'

  segment_html: list[str] = []
  for segment in stats.segments:
    left = segment.start_row / stats.total_rows * 100
    width = max((segment.end_row - segment.start_row) / stats.total_rows * 100, 0.8)
    target_id = f"{entry_id}-row-{segment.start_row + 1}"
    segment_html.append(
      f'<a class="overview-segment seg-{segment.kind}" href="#{target_id}" style="left: {left:.3f}%; width: {width:.3f}%" title="Jump to {segment.kind} block"></a>'
    )

  return f'<div class="diff-overview">{"".join(segment_html)}</div>'


def _render_entry(file_path: Path, original_text: str, updated_text: str, status: str) -> str:
  entry_id = _slugify(str(file_path))
  rows = _line_rows(original_text, updated_text)
  if not rows:
    rows = [DiffLine(" ", " ", "", "", "", "")]

  stats = _diff_stats(rows)
  row_html = "".join(
    "<tr>"
    f'<td id="{entry_id}-row-{index}" class="line-number">{row.left_number}</td>'
    f'<td class="code-cell {row.left_class}"><pre>{row.left_html}</pre></td>'
    f'<td class="line-number">{row.right_number}</td>'
    f'<td class="code-cell {row.right_class}"><pre>{row.right_html}</pre></td>'
    "</tr>"
    for index, row in enumerate(rows, start=1)
  )

  return (
    f'<section id="{entry_id}" class="file-card">'
    '<div class="file-header">'
    '<div class="file-header-main">'
    f'<h2>{escape(str(file_path))}</h2>'
    f'{_render_overview(stats, entry_id)}'
    '</div>'
    '<div class="file-header-meta">'
    f'<span class="diff-stat stat-added">+{stats.added_lines}</span>'
    f'<span class="diff-stat stat-removed">-{stats.removed_lines}</span>'
    f'<span class="status-pill status-{escape(status)}">{escape(status)}</span>'
    '</div>'
    '</div>'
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
  total_added = 0
  total_removed = 0

  for result in results:
    if result.original_text is None or result.updated_text is None:
      continue

    if result.original_text != result.updated_text:
      changed_count += 1

    stats = _diff_stats(_line_rows(result.original_text, result.updated_text))
    total_added += stats.added_lines
    total_removed += stats.removed_lines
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
      --page-bg: #e7feff;
      --surface: #ffffff;
      --surface-subtle: #f6f8fa;
      --surface-strong: #eef2f7;
      --border: #d0d7de;
      --border-muted: #00000015;
      --text: #1f2328;
      --muted: #59636e;
      --heading: #0f1720;
      --accent: #0969da;
      --add-bg: #e7f6ec;
      --add-line: #d8f0df;
      --add-fg: #116329;
      --remove-bg: #ffebe9;
      --remove-line: #ffd8d3;
      --remove-fg: #b42318;
      --change-line: #fff1bf;
      --change-fg: #9a6700;
      --shadow: 0 1px 2px rgba(16, 24, 40, 0.04), 0 8px 24px rgba(16, 24, 40, 0.06);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI Variable Text", "Segoe UI", "Helvetica Neue", Helvetica, Arial, sans-serif;
      color: var(--text);
      background: linear-gradient(180deg, #ffffff 0%, var(--page-bg) 180px);
    }}
    .page {{
      max-width: calc(max(90vw,1000px));
      margin: 0 auto;
      padding: 28px 20px 48px;
    }}
    .hero {{
      display: grid;
      gap: 14px;
      margin-bottom: 20px;
      padding: 18px 20px;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--surface);
      box-shadow: var(--shadow);
    }}
    .hero-top {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }}
    .brand {{
      display: inline-flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }}
    .brand-mark {{
      width: 32px;
      height: 32px;
      flex: 0 0 auto;
      color: var(--accent);
    }}
    .brand-copy {{
      display: grid;
      gap: 2px;
    }}
    .brand-name {{
      color: var(--heading);
      font-size: 0.95rem;
      font-weight: 700;
      line-height: 1.1;
      letter-spacing: -0.01em;
    }}
    .brand-slogan {{
      color: var(--muted);
      font-size: 0.82rem;
      line-height: 1.2;
    }}
    .hero h1 {{
      margin: 0;
      color: var(--heading);
      font-size: clamp(1.35rem, 2vw, 1.75rem);
      line-height: 1.2;
      font-weight: 650;
      letter-spacing: -0.02em;
    }}
    .hero p {{
      margin: 0;
      max-width: 86ch;
      color: var(--muted);
      font-size: 0.95rem;
      line-height: 1.55;
    }}
    .summary {{
      display: inline-flex;
      align-items: center;
      gap: 10px;
      padding: 8px 12px;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: var(--surface-subtle);
      color: var(--heading);
      font-size: 0.9rem;
      font-weight: 600;
    }}
    .summary strong {{ color: var(--heading); }}
    .summary-stats {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }}
    .legend {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }}
    .legend-item {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      color: var(--muted);
      font-size: 0.86rem;
    }}
    .legend-swatch {{
      width: 12px;
      height: 12px;
      border-radius: 999px;
      border: 1px solid var(--border);
    }}
    .legend-swatch.add {{
      background: var(--add-line);
      border-color: #a6d8b4;
    }}
    .legend-swatch.remove {{
      background: var(--remove-line);
      border-color: #e9b0a7;
    }}
    .file-card {{
      margin-top: 16px;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--surface);
      box-shadow: var(--shadow);
      overflow: hidden;
    }}
    .file-header {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: flex-start;
      flex-wrap: wrap;
      padding: 12px 16px;
      border-bottom: 1px solid var(--border);
      background: var(--surface-subtle);
    }}
    .file-header-main {{
      display: grid;
      gap: 10px;
      flex: 1 1 420px;
      min-width: 280px;
    }}
    .file-header-meta {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}
    .file-header h2 {{
      margin: 0;
      color: var(--heading);
      font-size: 0.98rem;
      font-weight: 600;
      overflow-wrap: anywhere;
    }}
    .status-pill {{
      padding: 4px 10px;
      border-radius: 999px;
      border: 1px solid var(--border);
      color: var(--muted);
      background: var(--surface);
      font-size: 0.75rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }}
    .diff-stat {{
      display: inline-flex;
      align-items: center;
      padding: 4px 10px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--surface);
      font-size: 0.8rem;
      font-weight: 700;
      line-height: 1;
    }}
    .stat-added {{
      color: var(--add-fg);
      border-color: #b7dfc1;
      background: #f1fbf4;
    }}
    .stat-removed {{
      color: var(--remove-fg);
      border-color: #f1b8ae;
      background: #fff5f4;
    }}
    .status-updated {{
      color: var(--add-fg);
      border-color: #b7dfc1;
      background: #f1fbf4;
    }}
    .status-unchanged {{
      color: #475467;
    }}
    .status-error {{
      color: var(--remove-fg);
      border-color: #f1b8ae;
      background: #fff5f4;
    }}
    .table-wrap {{ overflow-x: auto; background: var(--surface); }}
    .diff-overview {{
      position: relative;
      width: 100%;
      height: 10px;
      border-radius: 999px;
      overflow: hidden;
      background: #eaeef2;
      box-shadow: inset 0 0 0 1px rgba(208, 215, 222, 0.9);
    }}
    .overview-empty {{
      display: block;
      width: 100%;
      height: 100%;
      background: linear-gradient(90deg, #edf1f5 0%, #f7f9fb 100%);
    }}
    .overview-segment {{
      position: absolute;
      top: 0;
      bottom: 0;
      border-radius: 999px;
      display: block;
    }}
    .seg-add {{ background: #2da44e; }}
    .seg-remove {{ background: #cf222e; }}
    .seg-change {{ background: #bf8700; }}
    .diff-table {{
      width: 100%;
      border-collapse: separate;
      border-spacing: 0;
      table-layout: fixed;
      font-family: "Cascadia Code", Consolas, "SFMono-Regular", Menlo, monospace;
      font-size: 13px;
      line-height: 1.45;
    }}
    .diff-table col.col-line-number {{ width: 5em; }}
    .diff-table col.col-code {{ width: auto; }}
    .diff-table th {{
      position: sticky;
      top: 0;
      z-index: 1;
      background: var(--surface-subtle);
      color: var(--muted);
      text-align: left;
      padding: 10px 12px;
      font-size: 0.78rem;
      font-weight: 700;
      letter-spacing: 0.02em;
      text-transform: uppercase;
      border-bottom: 1px solid var(--border);
    }}
    .diff-table th:first-child {{ border-right: 1px solid var(--border); }}
    .diff-table td {{
      vertical-align: top;
      border-bottom: 1px solid var(--border-muted);
    }}
    .line-number {{
      padding: 8px 10px;
      text-align: right;
      white-space: nowrap;
      color: #8c959f;
      user-select: none;
      background: var(--surface-subtle);
      border-right: 1px solid var(--border-muted);
      scroll-margin-top: 84px;
    }}
    .code-cell {{
      padding: 0;
      background: var(--surface);
    }}
    .code-cell pre {{
      margin: 0;
      padding: 8px 12px;
      white-space: pre;
      overflow-x: auto;
      word-break: break-word;
      white-space: pre-wrap;
      min-height: 35px;
      font-family: consolas, "SFMono-Regular", Menlo, Courier;
    }}
    .line-add {{ background: var(--add-line); }}
    .line-remove {{ background: var(--remove-line); }}
    .diff-add {{
      /* background: var(--add-bg); */
      color: var(--add-fg);
      border-radius: 3px;
      /* box-shadow: inset 0 0 0 1px rgba(17, 99, 41, 0.16); */
    }}
    .diff-remove {{
      /* background: var(--remove-bg); */
      color: var(--remove-fg);
      border-radius: 3px;
      /* box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.16); */
    }}
    .empty-state {{
      margin-top: 16px;
      padding: 32px;
      border: 1px dashed var(--border);
      border-radius: 12px;
      background: var(--surface);
      color: var(--muted);
      text-align: center;
    }}
    @media (max-width: 900px) {{
      .page {{ padding: 16px 10px 32px; }}
      .hero {{ padding: 14px; }}
      .file-card {{ border-radius: 10px; }}
      .diff-table {{ font-size: 12px; }}
      .line-number {{ padding: 8px; }}
    }}
  </style>
</head>
<body>
  <main class=\"page\">
    <header class=\"hero\">
      <div class="hero-top">
        <div class="brand">
          <svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true" focusable="false">
            <rect x="8" y="10" width="48" height="44" rx="10" fill="currentColor" opacity="0.12"></rect>
            <path d="M18 23h28M18 32h18M18 41h12" stroke="currentColor" stroke-width="4" stroke-linecap="round"></path>
            <path d="M42 23l8 9-8 9" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"></path>
          </svg>
          <div class="brand-copy">
            <div class="brand-name">ai-fmt-revert</div>
            <div class="brand-slogan">Keep the logic, drop the churn.</div>
          </div>
        </div>
        <div class="summary-stats">
          <div class="summary"><strong>{changed_count}</strong> file(s) changed</div>
          <div class="summary stat-added">+{total_added} line(s)</div>
          <div class="summary stat-removed">-{total_removed} line(s)</div>
        </div>
      </div>
      <p>Left is the file from Git HEAD. Right is the cleaned output after formatter-noise reversion, using a side-by-side review layout similar to a code review diff.</p>
      <div class="legend">
        <span class="legend-item"><span class="legend-swatch remove"></span>Removed</span>
        <span class="legend-item"><span class="legend-swatch add"></span>Added</span>
        <span class="legend-item"><span class="legend-swatch change" style="background: var(--change-line); border-color: #f2cf5b;"></span>Changed block</span>
      </div>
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
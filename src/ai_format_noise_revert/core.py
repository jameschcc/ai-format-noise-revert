from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
import re


SUPPORTED_EXTENSIONS = {
    ".dart",
    ".java",
    ".js",
    ".jsx",
    ".mjs",
    ".py",
    ".ts",
    ".tsx",
}


TOKEN_PATTERN = re.compile(
    r"(?P<whitespace>\s+)"
    r"|(?P<triple_double>\"\"\"(?:.|\n)*?\"\"\")"
    r"|(?P<triple_single>'''(?:.|\n)*?''')"
    r"|(?P<backtick>`(?:\\.|[^`])*`)"
    r"|(?P<double_quote>\"(?:\\.|[^\"\\])*\")"
    r"|(?P<single_quote>'(?:\\.|[^'\\])*')"
    r"|(?P<block_comment>/\*(?:.|\n)*?\*/)"
    r"|(?P<slash_comment>//[^\n]*)"
    r"|(?P<hash_comment>\#[^\n]*)"
    r"|(?P<identifier>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<number>\d+(?:\.\d+)?)"
    r"|(?P<operator>===|!==|==|!=|<=|>=|=>|->|\+\+|--|&&|\|\||::|\.\.\.|\?\?|:=)"
    r"|(?P<symbol>\S)",
    re.MULTILINE,
)


@dataclass(frozen=True)
class Token:
    text: str
    start: int
    end: int
    leading_start: int


def is_supported_file(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS


def iter_supported_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if is_supported_file(path))


def tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    previous_end = 0
    for match in TOKEN_PATTERN.finditer(text):
        if match.lastgroup == "whitespace":
            continue

        start, end = match.span()
        tokens.append(
            Token(
                text=match.group(),
                start=start,
                end=end,
                leading_start=previous_end,
            )
        )
        previous_end = end

    return tokens


def merge_original_formatting(original_text: str, current_text: str) -> str:
    original_tokens = tokenize(original_text)
    current_tokens = tokenize(current_text)

    if not original_tokens and not current_tokens:
        return current_text
    if not original_tokens:
        return current_text
    if not current_tokens:
        return current_text

    matcher = SequenceMatcher(
        a=[token.text for token in original_tokens],
        b=[token.text for token in current_tokens],
        autojunk=False,
    )

    parts: list[str] = []
    opcodes = matcher.get_opcodes()

    for index, (tag, original_start, original_end, current_start, current_end) in enumerate(opcodes):
        next_opcode = opcodes[index + 1] if index + 1 < len(opcodes) else None

        if tag == "equal":
            slice_start = 0 if original_start == 0 else original_tokens[original_start].leading_start
            if next_opcode is None:
                slice_end = len(original_text)
            elif original_end < len(original_tokens):
                slice_end = original_tokens[original_end].start
            else:
                slice_end = len(original_text)

            parts.append(original_text[slice_start:slice_end])
        elif tag in {"replace", "insert"}:
            if current_start >= current_end:
                continue

            slice_start = 0 if current_start == 0 else current_tokens[current_start].start
            if next_opcode is None:
                slice_end = len(current_text)
            else:
                slice_end = current_tokens[current_end - 1].end

            parts.append(current_text[slice_start:slice_end])

    return "".join(parts)

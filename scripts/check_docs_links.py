#!/usr/bin/env python3
"""Zero-dependency Markdown internal link & asset checker for Omni-One docs.

Validates relative Markdown links `[text](path)` and image references
`![alt](path)` across root documentation, ADRs, Wiki, and reference docs.

Usage:
    python3 scripts/check_docs_links.py
    python3 scripts/check_docs_links.py --root /path/to/repo
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote

_SKIP_PREFIXES = (
    "http://",
    "https://",
    "mailto:",
    "file://",
    "tel:",
    "data:",
    "javascript:",
    "#",
)
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
_INLINE_CODE_RE = re.compile(r"(`+)(?:(?!\1).)*?\1")


def collect_target_files(root: Path) -> list[Path]:
    """Collect the curated set of Markdown documentation files to validate."""
    explicit = [
        root / "README.md",
        root / "CONTRIBUTING.md",
        root / "SECURITY.md",
        root / "CHANGELOG.md",
        root / "docs" / "BENCHMARKS.md",
        root / "docs" / "CLI.md",
        root / "docs" / "API.md",
    ]
    globs = [
        sorted((root / "docs" / "wiki").glob("*.md")),
        sorted((root / "docs" / "adr").glob("*.md")),
    ]

    files: list[Path] = []
    seen: set[Path] = set()
    for candidate in explicit + [p for group in globs for p in group]:
        if candidate.is_file():
            resolved = candidate.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(candidate)
    return files


def _strip_inline_code(line: str) -> str:
    """Replace inline code spans with spaces to avoid false-positive link matches."""
    return _INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)


def _extract_raw_target(raw: str) -> str:
    """Extract the URL/path portion from the inside of `(...)`, stripping titles/angles."""
    s = raw.strip()
    if not s:
        return ""
    if s.startswith("<") and ">" in s:
        return s[1 : s.index(">")].strip()
    # Strip optional Markdown link title: `path/to/file.md "Optional title"`
    parts = s.split(None, 1)
    return parts[0].strip()


def extract_markdown_links(line: str) -> list[str]:
    """Extract all Markdown link/image targets from a single non-code line.

    Handles nested badge links like `[![alt](img.svg)](target.md)` as well as
    balanced parentheses inside filenames/URLs.
    """
    cleaned = _strip_inline_code(line)
    targets: list[str] = []
    i = 0
    n = len(cleaned)
    while i < n - 1:
        if cleaned[i] == "]" and cleaned[i + 1] == "(" and "[" in cleaned[:i]:
            start = i + 2
            depth = 1
            j = start
            while j < n and depth > 0:
                ch = cleaned[j]
                if ch == "\\" and j + 1 < n:
                    j += 2
                    continue
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth == 0:
                target = _extract_raw_target(cleaned[start:j])
                if target:
                    targets.append(target)
                i = j + 1
                continue
        i += 1
    return targets


def _should_skip(target: str) -> bool:
    lowered = target.lower()
    return any(lowered.startswith(prefix) for prefix in _SKIP_PREFIXES)


def _resolve_target(md_file: Path, target: str, repo_root: Path) -> Path | None:
    """Resolve a relative Markdown link target against `md_file.parent`."""
    path_part = target.split("#", 1)[0].split("?", 1)[0].strip()
    if not path_part:
        return None
    unquoted = unquote(path_part)
    if unquoted.startswith("/"):
        return (repo_root / unquoted.lstrip("/")).resolve()
    return (md_file.parent / unquoted).resolve()


def check_docs_links(repo_root: Path) -> tuple[int, int, list[tuple[str, int, str, str]]]:
    """Validate relative links across all target Markdown files.

    Returns `(files_checked, links_checked, broken)` where each broken item is
    `(relative_md_path, line_number, raw_target, resolved_path_str)`.
    """
    files = collect_target_files(repo_root)
    links_checked = 0
    broken: list[tuple[str, int, str, str]] = []

    for md_file in files:
        try:
            rel_file = md_file.resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            rel_file = str(md_file)

        in_fence = False
        fence_char = ""
        fence_len = 0

        text = md_file.read_text(encoding="utf-8")
        for line_no, line in enumerate(text.splitlines(), start=1):
            fence_m = _FENCE_RE.match(line)
            if fence_m:
                marker = fence_m.group(1)
                if not in_fence:
                    in_fence = True
                    fence_char = marker[0]
                    fence_len = len(marker)
                elif marker[0] == fence_char and len(marker) >= fence_len:
                    in_fence = False
                continue
            if in_fence:
                continue

            for target in extract_markdown_links(line):
                if _should_skip(target):
                    continue
                resolved = _resolve_target(md_file, target, repo_root)
                if resolved is None:
                    continue
                links_checked += 1
                if not resolved.exists():
                    broken.append((rel_file, line_no, target, str(resolved)))

    return len(files), links_checked, broken


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate relative Markdown links and image assets across Omni-One docs."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory (default: parent of scripts/).",
    )
    args = parser.parse_args(argv)
    repo_root = args.root.resolve()

    files_checked, links_checked, broken = check_docs_links(repo_root)
    if broken:
        print(
            f"FAIL: found {len(broken)} broken link(s) across {files_checked} files "
            f"({links_checked} links checked):",
            file=sys.stderr,
        )
        for rel_file, line_no, target, _resolved in broken:
            print(f"  {rel_file}:{line_no}: broken link -> {target}", file=sys.stderr)
        return 1

    print(f"OK: verified {links_checked} relative links across {files_checked} Markdown files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

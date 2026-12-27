"""The markdown files of the skills, and every fenced python block in them."""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass
from pathlib import Path


__all__ = ["PAGES", "SKILLS", "Block", "blocks", "fenced", "prose"]


SKILLS = Path(__file__).resolve().parents[3] / "skills"

#: Every markdown file, by its path below ``skills/``.
PAGES = {p.relative_to(SKILLS).as_posix(): p for p in sorted(SKILLS.rglob("*.md"))}

_OPEN = re.compile(r"^(?P<indent>[ \t]*)(?P<fence>`{3,}|~{3,})(?P<info>.*)$")


@dataclass(frozen=True)
class Block:
    """One fenced python block: its file, the line of its opening fence, its words, its source."""

    file: str
    line: int
    words: tuple[str, ...]
    source: str

    @property
    def id(self) -> str:
        """``<file>:<line>``, 1 based."""
        return f"{self.file}:{self.line}"


def fenced(text: str) -> list[tuple[int, int, str, str]]:
    """``(first line, last line, info, source)`` of every fenced block, CommonMark style."""
    lines = text.splitlines()
    found = []
    i = 0
    while i < len(lines):
        opened = _OPEN.match(lines[i])
        if not opened or (opened["fence"][0] == "`" and "`" in opened["info"]):
            i += 1
            continue
        fence = opened["fence"]
        closing = re.compile(rf"^[ \t]*{re.escape(fence[0])}{{{len(fence)},}}[ \t]*$")
        start = i
        i += 1
        while i < len(lines) and not closing.match(lines[i]):
            i += 1
        source = "\n".join(lines[start + 1 : i])
        if opened["indent"]:
            source = textwrap.dedent(source)
        found.append((start + 1, i + 1, opened["info"].strip(), source + "\n"))
        i += 1
    return found


def prose(text: str) -> str:
    """``text`` without its fenced blocks, where ``#`` is a comment and ``](`` is code."""
    lines = text.splitlines()
    for first, last, _, _ in reversed(fenced(text)):
        del lines[first - 1 : last]
    return "\n".join(lines)


def blocks() -> list[Block]:
    """Every block whose info string starts with ``py``, so ``py`` and ``python3`` are seen too."""
    return [
        Block(name, first, tuple(info.split()), source)
        for name, page in PAGES.items()
        for first, _, info, source in fenced(page.read_text("utf-8"))
        if info.lower().startswith("py")
    ]

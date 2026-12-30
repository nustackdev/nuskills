"""The skills as files: frontmatter, links, scripts, and the plugins and package that ship them."""

from __future__ import annotations

import json
import re
import subprocess
import sys

import pytest
import yaml
from _support.blocks import PAGES, SKILLS, prose

import nustack_skills


ROOT = SKILLS.parent
NAMES = ["nu", "nuspace"]
SCRIPTS = sorted(SKILLS.glob("*/scripts/*.py"))
LINK = re.compile(r"\]\(([^)\s]+)\)")


def _json(name):
    return json.loads((ROOT / name).read_text("utf-8"))


def _anchors(text):
    """The anchors GitHub gives the headings of a markdown file."""
    found = []
    for heading in re.findall(r"^#{1,6} +(.+?) *#*$", prose(text), re.M):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        again = sum(1 for a in found if re.fullmatch(rf"{re.escape(slug)}(-\d+)?", a))
        found.append(f"{slug}-{again}" if again else slug)
    return found


def test_package():
    assert nustack_skills.skills() == NAMES
    for name in NAMES:
        assert nustack_skills.path(name) == SKILLS / name
        assert nustack_skills.read(name) == (SKILLS / name / "SKILL.md").read_text("utf-8")
    assert nustack_skills.read("nu", "reference/flows.md").startswith("# ")
    with pytest.raises(KeyError):
        nustack_skills.path("nope")


@pytest.mark.parametrize("name", NAMES)
def test_skill_md(name):
    text = (SKILLS / name / "SKILL.md").read_text("utf-8")
    assert len(text.splitlines()) < 500
    _, head, _ = re.split(r"^---$", text, maxsplit=2, flags=re.M)
    meta = yaml.safe_load(head)
    assert meta["name"] == name
    assert 0 < len(meta["description"]) <= 1024
    assert not set("<>") & set(meta["description"])


@pytest.mark.parametrize("page", PAGES)
def test_links(page):
    text = PAGES[page].read_text("utf-8")
    for link in LINK.findall(prose(text)):
        if re.match(r"[a-z]+:", link):
            continue
        file, _, anchor = link.partition("#")
        target = (PAGES[page].parent / file).resolve() if file else PAGES[page]
        assert target.exists(), f"{link}: no such file"
        assert target.is_relative_to(SKILLS / page.partition("/")[0]), f"{link}: leaves the skill"
        if anchor:
            assert anchor in _anchors(target.read_text("utf-8")), f"{link}: no such heading"


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda s: s.relative_to(SKILLS).as_posix())
def test_script_help(script):
    source = script.read_text("utf-8")
    compile(source, script.name, "exec")
    ran = subprocess.run(  # noqa: S603
        [sys.executable, script, "--help"], capture_output=True, text=True, timeout=50
    )
    assert f"  {script.name} " in ran.stdout + ran.stderr, ran.stderr
    assert "Traceback" not in ran.stderr


def test_manifests():
    claude, codex = _json(".claude-plugin/plugin.json"), _json(".codex-plugin/plugin.json")
    project = (ROOT / "pyproject.toml").read_text("utf-8")
    version = re.search(r'^version = "([^"]+)"', project, re.M)[1]
    assert claude["version"] == codex["version"] == version
    assert claude["name"] == codex["name"] == "skills"
    assert codex["skills"] == "./skills/"
    for market, source in (
        (".claude-plugin/marketplace.json", "./"),
        (".agents/plugins/marketplace.json", {"source": "local", "path": "./"}),
    ):
        (plugin,) = _json(market)["plugins"]
        assert (plugin["name"], plugin["source"]) == ("skills", source)

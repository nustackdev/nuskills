"""spacectl.py against a new space with nothing running."""

from __future__ import annotations

import json
import runpy
import subprocess
import sys

import pytest
from _support.blocks import SKILLS, fenced


SCRIPT = SKILLS / "nuspace" / "scripts" / "spacectl.py"


def _first_cell():
    """The working cell of the nuspace SKILL.md, the one its commands add."""
    text = (SKILLS / "nuspace" / "SKILL.md").read_text("utf-8")
    return next(source for _, _, info, source in fenced(text) if info == "python")


@pytest.fixture
def spacectl(tmp_path, monkeypatch, capsys):
    """Runs the script in this process: importing nuspace once, not once per command."""
    monkeypatch.chdir(tmp_path)
    subprocess.run(
        [sys.executable, "-m", "nuspace._cli", "init", "myspace"],
        check=True, capture_output=True, timeout=50,
    )  # fmt: skip

    def call(*args):
        monkeypatch.setattr(sys, "argv", ["spacectl.py", "myspace", *args])
        runpy.run_path(str(SCRIPT), run_name="__main__")
        return capsys.readouterr().out.strip()

    return call


def test_spacectl(spacectl, tmp_path):
    source = _first_cell()
    (tmp_path / "counter.py").write_text(source)
    (tmp_path / "broken.py").write_text("import nu\n\nout = nu.nope\n")

    plane = spacectl("add-plane", "/lab")
    cell = spacectl("add-cell", "/lab/counter", "counter.py")
    listed = spacectl("tree")
    assert f"lab  plane {plane} " in listed
    assert f"counter  cell {cell} " in listed
    assert spacectl("prog", "/lab/counter") == source.strip()

    with pytest.raises(SystemExit, match="nope"):
        spacectl("set-prog", "/lab/counter", "broken.py")
    assert spacectl("prog", "/lab/counter") == source.strip()

    assert json.loads(spacectl("state", "/lab/counter")) == {}
    assert spacectl("status", "/lab/counter") == "never run"
    run = spacectl("run", "/lab/counter")
    assert f"run {run} pending" in spacectl("status", "/lab/counter")
    assert spacectl("stop", "/lab/counter") == f"stopped {run}"

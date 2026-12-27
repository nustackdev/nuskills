"""Every fenced python block in skills/, one test each, id ``<file>:<line of the fence>``.

- ``python``: a whole program with an entry point ``out``. Loaded, built, validated.
- ``python run``: the same, then run, 10 seconds at most.
- ``python fragment``: only compiled by python.

In skills/nuspace a program is a cell's: it is stored in a space in memory and
loaded from there.
"""

from __future__ import annotations

import ast
import asyncio
import sys
import types

import pytest
from _support import space as sp
from _support.blocks import Block, blocks

import nu


RUN_SECONDS = 10
KINDS = {("python",), ("python", "run"), ("python", "fragment")}
BLOCKS = blocks()


async def _program(block: Block, run: bool) -> None:
    # A real module, so that what the block defines can be found by its name, eg by a worker.
    module = types.ModuleType("skill_block")
    sys.modules[module.__name__] = module
    try:
        exec(compile(block.source, block.id, "exec"), module.__dict__)  # noqa: S102
        out = getattr(module, "out", None)
        assert out is not None, "no `out`: a block that is not a whole program is a `fragment`"
        term = out() if callable(out) and not isinstance(out, nu.Nu) else out
        nu.validate(nu.compile(term))
        if run:
            await asyncio.wait_for(nu.arun(term), RUN_SECONDS)
    finally:
        del sys.modules[module.__name__]


async def _cell(block: Block, run: bool) -> None:
    async with sp.open_space() as ctx:
        plane, cell = await sp.add_cell(ctx, block.source)
        term = await sp.load_cell(ctx, plane, cell)
        nu.validate(nu.compile(term))
        if run:
            await asyncio.wait_for(sp.run_cell(ctx, term, cell), RUN_SECONDS)


@pytest.mark.parametrize("block", BLOCKS, ids=[b.id for b in BLOCKS])
def test_block(block, tmp_path, monkeypatch):
    assert block.words in KINDS, f"unknown fence {' '.join(block.words)!r}"
    monkeypatch.chdir(tmp_path)
    if "fragment" in block.words:
        compile(block.source, block.id, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        return
    check = _cell if block.file.startswith("nuspace/") else _program
    asyncio.run(check(block, "run" in block.words))


def test_there_are_programs():
    """Without this, a skill whose fences are not found passes by having no tests."""
    assert {b.file.partition("/")[0] for b in BLOCKS if "fragment" not in b.words} == {
        "nu",
        "nuspace",
    }

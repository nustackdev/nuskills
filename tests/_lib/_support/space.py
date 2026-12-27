"""A space in memory, and a cell's program loaded the way the kernel loads it.

The program is stored as a real cell on a real plane and read back through the
space, so ``out(plane, cell)`` gets real ids and state lands under that cell.
There is no kernel and no web, so there is no tab: a cell that draws can be
built here, not run.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import nu
import nuspace
import nustd.kv
from nu.lang import ScalarQuery
from nuspace.kernel import seed_live
from nuspace.kernel.here import inside
from nuspace.shapes import ROOT, Space, State, stores
from nuverse.plane import DocPlane


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable


__all__ = ["add_cell", "load_cell", "open_space", "run_cell"]


class _Made(nu.Shape):
    """Where an add writes the id it made."""

    id = nu.StrRef.slot()


class _Hold(ScalarQuery):
    """Hands the ctx it runs in to ``opened``, then waits for ``done``.

    Inside ``nu.With`` of both stores that ctx keeps them open until ``done``
    is set, so many terms can run against one space.
    """

    def __init__(self, opened: asyncio.Future, done: asyncio.Event) -> None:
        super().__init__()
        self._payload = {"opened": opened, "done": done}

    def _acompile(self, nid: int, children: tuple[Callable, ...]) -> Callable:
        opened, done = self._payload["opened"], self._payload["done"]

        async def athunk(rt: object) -> None:
            opened.set_result(rt.ctx)
            await done.wait()

        return athunk


@asynccontextmanager
async def open_space() -> AsyncIterator[nu.Context]:
    """A ctx with both stores of an empty space open."""
    opened, done = asyncio.get_running_loop().create_future(), asyncio.Event()
    navigators = (nustd.kv.memory_navigator(tags=(s,)) for s in (Space, State))
    held = asyncio.create_task(nu.arun(nu.With(*navigators, body=_Hold(opened, done))))
    await asyncio.wait({held, opened}, return_when=asyncio.FIRST_COMPLETED)
    if held.done():
        await held  # the stores did not open: raise what they raised
    ctx = opened.result().bind(dict, {}, _Made)
    try:
        await nu.arun(stores.init() >> nuspace.atomic(seed_live()), ctx)
        yield ctx
    finally:
        done.set()
        await held


async def add_cell(ctx: nu.Context, source: str) -> tuple[str, str]:
    """Store ``source`` as a cell on a new plane. The ids of the plane and the cell."""

    async def made(add: Callable, *args: object, **kwargs: object) -> str:
        await nu.arun(nuspace.atomic(add(*args, id_into=_Made.id, **kwargs)), ctx)
        return (await nu.arun(nu.str(_Made.id), ctx))[0]

    plane = await made(nuspace.plane.add, ROOT, DocPlane.SOURCE, name="lab", classes=["web"])
    cell = await made(nuspace.cell.add, plane, source, name="block", classes=["web"])
    return plane, cell


async def load_cell(ctx: nu.Context, plane: str, cell: str) -> nu.Nu:
    """The term the kernel would run, with ``plane`` and ``cell`` offered to ``out``."""
    prog = Space.nodes[cell].prog.construct(scope={"plane": plane, "cell": cell})
    return (await nu.arun(nuspace.atomic(prog), ctx))[0]


async def run_cell(ctx: nu.Context, term: nu.Nu, cell: str) -> None:
    """Run a loaded program as that cell, with ``nuspace.Here`` bound."""
    await nu.arun(inside(term, cell=nuspace.Cell.from_id(cell)), ctx)

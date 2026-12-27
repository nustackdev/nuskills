# Operations

Open this when you change the tree or control runs from a script or from a cell, beyond what `scripts/spacectl.py` does.

## Reach the space

A script runs a term with the space's stores open. It works the same with the space up or down, and takes no lock. While the space is up, the open pages follow each write at once.

```python fragment
import nu
import nuspace
from nuspace.space import local


class Out(nu.Shape):
    v = nu.ObjectRef.slot()


def do(space, term):
    got = {}
    nu.run_in_loop(local.open(space, body=term), nu.Context().bind(dict, got, Out))
    return got.get("v")


lab = do("myspace", Out.v.set(nuspace.atomic(nuspace.Cell.from_path("/lab").id)))
```

`local.open` gives nothing back, so set a ref you hold, as `do` does. `spacectl.py` has this `do`, and a `read(space, query)`, ready to import.

Inside a cell the stores are open already: the same ops go straight into the program.

## Change the tree

Ops are bare terms. Put `nuspace.atomic` around each, or around several that belong in one commit. Below, `cell` is a `nuspace.Cell`, and `id` and `plane_id` are ids: `cell.id` in the same `atomic`.

| To | Write |
| --- | --- |
| add a plane | `nuspace.plane.add(parent_id, DocPlane.SOURCE, name="lab", classes=["web"], id_into=ref)` |
| add a cell | `nuspace.cell.add(plane_id, source, name="x", classes=["web"], id_into=ref)` |
| replace a program | `nuspace.cell.set_prog(id, source)` |
| rename | `nuspace.cell.rename(cell, "new")` |
| reorder on its plane | `nuspace.cell.move(cell, before=other_id)`, or `after=`, or neither for the end. See the page's own order below |
| move to another plane | `nuspace.cell.transfer(cell, plane_id)` |
| show one cell on a second plane | `nuspace.cell.link(cell, plane_id)`: same program, same state |
| remove | `nuspace.cell.remove(cell)`: a plane takes everything below it along, a link leaves only that plane |
| restore | `nuspace.cell.restore(nuspace.Cell.from_id(id))` |
| wipe its state | `nuspace.cell.clear_state(id)` |
| list, ask | `nuspace.plane.children(plane_id)`, `nuspace.cell.exists(cell)`, `nuspace.cell.title(cell)` |

- `DocPlane` comes from `nuverse.plane`. The root's id is `nuspace.shapes.ROOT`.
- Names are letters, digits, `_`, `-` and `.`, unique on their plane. Ids are made for you: catch one with `id_into`.
- Without the class `web` on the plane it does not open as a page. Without it on the cell, drawing fails.
- A page that was opened once keeps its own order, and `move` does not change it. To make it follow the tree again, clear it: `nuspace.atomic(plane.state(LayoutState).layout.set([]))`, with `LayoutState` from `nuverse.plane.arrangement.layout`. Cells side by side go back to one per row.
- Cells side by side are one row of that list: `{"kind": "strip", "columns": [{"cells": [id1, id2], "share": 0.5}, {"cells": [id3], "share": 0.5}]}`. A single one is `{"kind": "cell", "cell": id}`. For a wide page use `BoardPlane` in place of `DocPlane`.
- A broken program is stored without an error. Use `spacectl.py add-cell` and `set-prog`, which check first.
- Removing keeps the program and its state. The path is gone, so restore needs the id, or `nuspace.Cell.from_entry(plane_id, id)` for a link. `nu.list(nuspace.Space.removed.keys())` lists what was removed, as `<plane id>/<id>`.
- Ops raise `Missing`, `Removed`, `Exists` or `Refused` from `nuspace.errors`, all `NuspaceError`, and that commit writes nothing.

A cell that adds pages next to itself:

```python
import nu
import nuspace
import nustd.ui
from nuverse.plane import DocPlane


class View(nustd.ui.Column):
    name = nustd.ui.InputRef.slot(label="New page")
    add = nustd.ui.ButtonRef.slot(label="Add", icon="plus")
    said = nustd.ui.TextRef.slot()


def out(plane):
    def add(typed):
        made = nuspace.plane.add(plane, DocPlane.SOURCE, name=nu.Str(typed), classes=["web"])
        return nu.TryCatch(
            nuspace.atomic(made) >> View.said.set("Added"),
            catch=lambda e: View.said.set(nu.str(e)),
        )

    return (
        View.name.init()
        >> View.add.init()
        >> nu.ReactEvery(View.add.on_click(), nu.let(add, typed=nu.Str(View.name).strip()))
    )
```

## A plane of your own

A plane's program decides how the page looks and behaves. Build one from a class line: `Plane`, one arrangement, and what else it should do.

```python
from nuverse.plane import Plane, arrangement, membership


class Board(Plane, arrangement.Layout, membership.Add, membership.Remove):
    width = "full"


out = Board.build()
```

Make the page with `spacectl.py add-plane /board board.py`. With the lanes as columns of one row, as above, this is a kanban board: people drag cells across.

- `arrangement.Layout` puts cells side by side, `arrangement.List` one after another. `membership.Add` and `Remove` let people add and remove cells: leave them out for a page to read.
- `viewport.Scroll`, `Screen`, `Virtualize` and `Follow` are for slides, layouts that follow the screen, long feeds and logs.
- `width` is `doc`, `board` or `full`. `frame = "bare"` drops the frame around cells.
- What the page does by itself goes in a classmethod `reactions(cls, ref)` that returns terms.

The docstring of `nuverse.plane` has the rest. The `nudemos` package has eight to read, in `nudemos/planes/presets.py`: a board, a feed, slides, a log.

## Runs

A run is one execution of a plane or a cell. Opening a plane in a tab makes one, and closing the tab ends it. For work that needs no tab:

| To | Write |
| --- | --- |
| run a cell or plane once | `nuspace.run.add(cell, by="agent", into=ref)`, or `spacectl.py run` |
| run a plane every time the space starts, and now | `init.boot(plane_id)`, with `from nuspace.kernel import init` |
| undo that | `init.unboot(plane_id)`: a run already going stays, so stop it too |
| live runs of a node | `nu.list(nuspace.run.live_of(id))` |
| stop a run | `nuspace.run.stop(run)` |
| wait for its end | `nuspace.bracketed(nuspace.run.wait(run))`, never in `atomic` |
| restart one cell in a run | `nuspace.execs.restart(run, id)` |
| stop one cell in a run | `nuspace.execs.stop(run, id)`: it stays stopped until a restart |

- A run asked for while the space is down stays pending and starts when the space does. To run without web: `nuspace run myspace --headless`.
- **Give a plane you boot `classes=[]`.** With `web`, a tab that opens it runs its cells a second time, and jobs are done twice. `spacectl.py add-job PATH` makes such a plane and boots it.
- Only a run made by a tab can draw. Keep cells that draw off a plane you boot.
- `set_prog` restarts the cell in every live run of its plane. A run of the cell alone, made with `run.add`, keeps the old program.

## Errors and output

`spacectl.py status` prints these. From a program, in `atomic`:

```python fragment
row = nuspace.Space.runs[run]                 # the run
row = nuspace.Space.execs[run].cells[id]      # one cell in a plane's run
row.exit, row.error, row.out.extract()        # out: the last 200 [time, stream, text]
```

`exit` is absent while it runs, then `ok`, `failed` (it raised), `interrupted` (stopped, or its tab closed), `killed`, `revoked` (stopped before it started) or `lost` (left over from a space that crashed). A plane's run is `failed` when any cell in it failed; the other cells go on.

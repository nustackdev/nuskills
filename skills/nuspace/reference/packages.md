# Packages

Open this to ship planes and cells in a Python package, or to share code between cells.

**For the code of one space** you need no specs: a package with your modules, installed in the environment the space runs in, in editable mode. Start the space again after the first install; from then on, reloading the tab is enough. A cell or a plane holds `from myspace.cells.map import out`. Add `.nuspace/` to `.gitignore`: it is data, not code.

**For others to install,** name the programs in specs. Four files, all of them here:

`pyproject.toml`

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "mypkg"
version = "0.1.0"
dependencies = ["nuspace", "nuverse"]

[project.entry-points."nuspace.extensions"]
mypkg = "mypkg:extension"

[tool.hatch.build.targets.wheel]
packages = ["src/mypkg"]
```

`src/mypkg/__init__.py`

```python fragment
def extension():
    from nuspace.specs import Extension

    from . import board, counter

    return Extension(planes=(board.PLANE,), cells=(counter.CELL,))
```

The imports sit inside the function so that a running cell, which imports `mypkg.counter`, does not load every spec with it.

`src/mypkg/counter.py`

```python
import nu
import nuspace
import nustd.kv
import nustd.ui
from nuspace.specs import CellSpec
from nuverse import installs


class Count(nu.Shape):
    n = nustd.kv.IntRef.slot()


class View(nustd.ui.Column):
    tile = nustd.ui.StatRef.slot(label="Count")
    add = nustd.ui.ButtonRef.slot(label="Add one", icon="plus")


def out():
    n = nuspace.Cell.from_entry(nuspace.Here.cell).state(Count).n
    return nuspace.bracketed(
        View.add.init()
        >> nu.ParallelAsync(
            nu.Reconcile(n.on_change(), View.tile.set_value(nu.str(n.fallback(0)))),
            nu.ReactEvery(View.add.on_click(), nuspace.atomic(n.set(n.fallback(0) + 1))),
        )
    )


SOURCE = f"from {__name__} import out\n"
CELL = CellSpec("counter", "Counter", group="Mine", icon="hash", install=installs.cell(SOURCE))
```

`src/mypkg/board.py`

```python fragment
from nuspace.specs import PlaneSpec
from nuverse import installs
from nuverse.plane import DocPlane

from .counter import SOURCE

PLANE = PlaneSpec(
    "board",
    "Board",
    icon="hash",
    install=installs.plane(DocPlane, name="Board", cells=[("counter", SOURCE)]),
)
```

In a `PlaneSpec` the second argument is the label people see. `installs.plane(name=)` is the name in the path: letters, digits, `_`, `-` and `.` only. A wrong one shows up only when the space starts.

A cell stores only `SOURCE`, one import line, so a new version of the package changes every cell made from it.

## Use it

Install it in the environment nuspace runs in, then start the space:

```bash
uv pip install -e ./mypkg
nuspace verse                              # lists the planes your package adds
nuspace run myspace --with mypkg.board     # makes the plane once, later runs reopen it
```

The name is `<entry point>.<spec>`. From a script, with `do` from [operations](operations.md):

```python fragment
from nuspace.specs import cell_spec

spec = cell_spec("mypkg.counter")
lab = do(space, Out.v.set(nuspace.atomic(nuspace.Cell.from_path("/lab").id)))
do(space, spec.install(spec, parent=lab, name="counter", id_into=Out.v))
```

An install makes its own commits, so don't put `atomic` around it. The cells of `nuverse` install the same way. `nuverse.text` is the editable text cell: it keeps its markdown in a `kv.StrRef` slot named `text`.

- A cell can also just import from the package: any module installed there works in any cell's program.
- A live run keeps the code it loaded. After editing a module, close and reopen the plane, or stop the run and start a new one. Restarting a cell is not enough. For a plane without a tab: `spacectl.py stop PATH`, then `run PATH`.

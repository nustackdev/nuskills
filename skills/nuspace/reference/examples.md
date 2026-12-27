# Examples

Open this for a whole working program to copy. Simplest first. More real cells are in the installed package: `nuverse/cells/examples/`, `nuverse/planes/quickstart.py`.

## Open a space from a script

Shows how a script makes a page with a cell and reads the space back, with the space running or not. Safe to run twice.

```python fragment
import sys

import nu
import nuspace
from nuspace.shapes import ROOT, Space
from nuspace.space import local
from nuverse.plane import DocPlane

HELLO = '''
import nustd.ui


def out():
    return nustd.ui.MarkdownRef("text").set("# Hello\\n\\nMade from a script.")
'''


def make(page):
    return nuspace.atomic(
        nuspace.plane.add(ROOT, DocPlane.SOURCE, name="hello", classes=["web"], id_into=page)
        >> nuspace.cell.add(nu.Str(page), HELLO, name="text", classes=["web"])
    )


def show(id):
    node = nu.Str(id)
    return nu.print(nuspace.cell.title(nuspace.Cell.from_id(node)), Space.nodes[node].kind, node)


hello = nuspace.Cell.from_path("/hello")
missing = nuspace.cell.exists(hello).not_()
listed = nuspace.atomic(nu.ForEachDo(nuspace.plane.children(hello.id), show))

if __name__ == "__main__":
    body = nu.IfDo(nuspace.atomic(missing), nu.let(make, page="")) >> listed
    nu.run_in_loop(local.open(sys.argv[1], body=body))
```

Run it with the space's directory: `python open.py myspace`. A running space serves the page at `/c/hello`.

## A counter that ticks once, however many tabs

Shows state that outlives the tab, and work on a timer. Every open tab runs the cell, so the time of the last tick is kept beside the count and holds all tabs to one tick a second.

```python
import nu
import nuspace
import nustd.kv
import nustd.time
import nustd.ui

EVERY = 1.0


class Counter(nu.Shape):
    value = nustd.kv.IntRef.slot()
    at = nustd.kv.FloatRef.slot()


count = nuspace.Cell.from_entry(nuspace.Here.cell).state(Counter)
tile = nustd.ui.StatRef("count")


def tick(now):
    due = nu.Float(now) - count.at.fallback(0.0) >= EVERY * 0.9
    step = count.value.set(count.value.fallback(0) + 1) >> count.at.set(now)
    return nuspace.atomic(nu.IfDo(due, step))


def out():
    ticks = nu.ForeverDo(nu.DelayedDo(EVERY, nu.let(tick, now=nustd.time.time())))
    shows = nu.Reconcile(count.value.on_change(), tile.set_value(nu.str(count.value.fallback(0))))
    return nuspace.bracketed(tile.set_label("Count") >> nu.ParallelAsync(ticks, shows))
```

## Dial and meter

Shows two cells that never mention each other. Both name one slot in the state of the plane they sit on: the dial writes it, the meter follows it.

The dial:

```python
import nu
import nuspace
import nustd.kv
import nustd.ui


class Page(nu.Shape):
    level = nustd.kv.FloatRef.slot()


page = nuspace.Cell.from_entry(nuspace.Here.cell).parent().state(Page)


class View(nustd.ui.Column):
    level = nustd.ui.SliderRef.slot(label="Level", min=0, max=100, step=1)


def out():
    keep = nu.let(lambda v: page.level.set(v), v=nu.float(View.level))
    rested = lambda p: nu.ReactEvery(View.level.on_change(), nu.Debounce(0.3, keep, pending=p))
    return nuspace.bracketed(
        nu.ParallelAsync(
            nu.let(rested, p=None),
            nu.Reconcile(page.level.on_change(), View.level.set(page.level.fallback(50.0))),
        )
    )
```

The meter:

```python
import nu
import nuspace
import nustd.kv
import nustd.ui

LIMIT = 70


class Page(nu.Shape):
    level = nustd.kv.FloatRef.slot()


page = nuspace.Cell.from_entry(nuspace.Here.cell).parent().state(Page)


class View(nustd.ui.Row):
    gauge = nustd.ui.GaugeRef.slot()
    note = nustd.ui.TextRef.slot()


def draw(level):
    level = nu.Float(level)
    over = level > LIMIT
    return View.gauge.set(level / 100, variant=nu.If(over, "warn", "neutral")) >> View.note.set(
        nu.Str(nu.If(over, "Over", "Under")) + f" the limit of {LIMIT}"
    )


def out():
    return nuspace.bracketed(
        nu.Reconcile(page.level.on_change(), nu.let(draw, level=page.level.fallback(50.0)))
    )
```

A script is a third party to the same slot. Run beside the open page, it moves both:

```python fragment
import sys

import nu
import nuspace
import nustd.kv
from nuspace.space import local


class Page(nu.Shape):
    level = nustd.kv.FloatRef.slot()


space, path, level = sys.argv[1:]
page = nuspace.Cell.from_path(path).state(Page)
nu.run_in_loop(local.open(space, body=nuspace.atomic(page.level.set(float(level)))))
```

## Password

Shows a small tool in one cell: a Python function in the program, options kept in state, and one commit for an option together with what follows from it.

```python
import secrets
import string

import nu
import nuspace
import nustd.kv
import nustd.ui


@nu.host
def Draw(alphabet, length):
    return "".join(secrets.choice(alphabet) for _ in range(int(length)))


class Pass(nu.Shape):
    length = nustd.kv.IntRef.slot()
    digits = nustd.kv.BoolRef.slot()
    symbols = nustd.kv.BoolRef.slot()
    password = nustd.kv.StrRef.slot()


class Options(nustd.ui.Row):
    digits = nustd.ui.ToggleRef.slot(label="0-9")
    symbols = nustd.ui.ToggleRef.slot(label="!@#")
    again = nustd.ui.ButtonRef.slot(label="Generate", icon="refresh-cw")


class View(nustd.ui.Column):
    password = nustd.ui.CodeRef.slot()
    length = nustd.ui.SliderRef.slot(label="Length", min=8, max=64)
    options = Options.slot(gap=2)


kept = nuspace.Cell.from_entry(nuspace.Here.cell).state(Pass)
length = kept.length.fallback(20)
digits = kept.digits.fallback(True)
symbols = kept.symbols.fallback(True)
alphabet = (
    nu.Str(string.ascii_letters)
    + nu.If(digits, string.digits, "")
    + nu.If(symbols, "!@#$%^&*-_=+?", "")
)
draw = kept.password.set(Draw(alphabet, length))


def keep(control, slot, convert):
    def write(value):
        return nuspace.atomic(slot.set(value) >> draw)

    return nu.ReactEvery(control.on_change(), nu.let(write, value=convert(control)))


def out():
    first = nuspace.atomic(nu.IfDo(kept.password.exists().not_(), draw))
    return nuspace.bracketed(
        first
        >> View.options.again.init()
        >> nu.ParallelAsync(
            nu.ReactEvery(View.options.again.on_click(), draw),
            keep(View.length, kept.length, nu.int),
            keep(View.options.digits, kept.digits, nu.bool),
            keep(View.options.symbols, kept.symbols, nu.bool),
            nu.Reconcile(kept.password.on_change(), View.password.set(nu.str(kept.password))),
            nu.Reconcile(kept.length.on_change(), View.length.set(length)),
            nu.Reconcile(kept.digits.on_change(), View.options.digits.set(digits)),
            nu.Reconcile(kept.symbols.on_change(), View.options.symbols.set(symbols)),
        )
    )
```

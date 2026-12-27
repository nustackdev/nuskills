---
name: nuspace
description: Build and change a nuspace, a space for knowledge work made of planes (pages) and cells (programs). Use when the task is about a space, a plane or a cell, when a directory has a .nuspace folder, or when code imports nuspace. Also use when someone asks what they could build with nuspace or wants a demo. Covers working on a space from the terminal, whether it is up or not. Use the nu skill together with this one, since every cell is a nu program.
---

# nuspace

**Your space for knowledge work.** Where humans and agents think and build together.

nuspace is a Python library for building the spaces where you and your agents do knowledge work. A space can hold any data, any logic and any UI, and its owner has all of it: one directory, pure Python.

Work becomes tools. What gets figured out turns into tools that act, not notes to reread. So when you work something out here, leave a cell that does it.

There is no fixed menu for you. You write a few lines of nu and the space changes.

`pip install nuspace`. This skill is written for 0.9.1.

## Three ideas

**1. Everything you touch is a Ref.** A stored number, a button, another cell's state: each is an address you use the same way. State and pages can be watched, and that is how cells connect: one changes, the other reacts.

**2. You build a program, then it runs.** A cell's program is a Python module with `out()`, which returns one nu term. Nothing happens while Python builds it.

**3. Programs live in a space, and the space is Refs too.** A space is a tree. Planes are its pages, cells are the programs on them, and everything has a path, like `/money/rules`. So a program can find, add and change the programs around it, and so can you. A space is a reflective system.

The language itself is in the **nu** skill. Load it before you write a cell.

## What you can build

Aim for what a document, a chat or a single app can't do: things that act, and that know about each other.

- **A tool out of one piece of work.** You sort a messy export once. The rules stay as a cell, the person corrects rows on its page, and next month the same tool does it.
- **A business that computes.** A supplier raises a price and you write it down once. Costs and margins follow, and the newsletter drops what no longer pays.
- **A research desk.** Sources weighed against claims, and evals that ask again on their own.
- **An ML lab.** A run trains in its own process, its page draws the curves, and a slider steers it while it trains.
- **An ops room.** Services, jobs, logs and deploys side by side, and a rule that rolls back a bad one.
- **A team of agents.** Claude Code or Codex sessions as cells, with a page that briefs, compares and steers them.

When someone asks what to build, start from their own work or data. The part to show is one thing reacting to another, and the person acting on it. A lone tracker or counter shows nothing new. Say which data is made up, and what is not connected yet.

Ready ones to look at: `pip install nudemos`, start the space again, then `+`, under Demos. Some need an extra, like `nudemos[data]`.

## Build it well

Principles, not rules. What the person wants and what the space already does come first.

- **A space is a project.** Give it its own virtual environment and a small package for its code. A cell then holds one line, `from myspace.cells.map import out`, so cells share code, and you edit and version it like any other. Keep the source in the cell when seeing or changing it there is the point, as in a demo.
- **Form follows content.** Text to read is markdown. Text people write is an editable text cell. Before you draw something yourself, look for a cell in `nuverse` or one of the hundred widgets in `nustd.ui`. When nothing fits, a raw chart or an HTML page draws whatever you can think of: the nu skill's `reference/widgets.md` has both.
- **A page is a program too.** Documents and dashboards are ready-made. A board, a feed, slides, or a layout nobody has made yet is [a plane of your own](reference/operations.md#a-plane-of-your-own), often one line.
- **Many pages, one space.** Give each subject its page and a way to reach it, and let pages share state, so a change on one shows on another.
- **Match the ask.** For a new space or a demo, show the range: several pages of different kinds, something to read, something to play with, something that acts. For a fix or an addition, do just that, in the style that is there.

## One working cell

It keeps a number, draws it, and handles a click.

```python
import nu
import nuspace
from nustd import kv, ui


class Count(nu.Shape):
    n = kv.IntRef.slot()


class View(ui.Column):
    tile = ui.StatRef.slot(label="Clicks")
    add = ui.ButtonRef.slot(label="Add one", icon="plus")


class Page(nu.Shape):
    view = View.slot(gap=3)


def out():
    n = nuspace.Cell.from_entry(nuspace.Here.cell).state(Count).n
    view = Page.view
    return nuspace.bracketed(
        view.init()
        >> nu.ParallelAsync(
            nu.Reconcile(n.on_change(), view.tile.set_value(nu.str(n.fallback(0)))),
            nu.ReactEvery(view.add.on_click(), nuspace.atomic(n.set(n.fallback(0) + 1))),
        )
    )
```

- **State** is a plain Shape, reached through the cell it belongs to. Another cell reads this one with `nuspace.Cell.from_path("/lab/counter").state(Count)`.
- **Each thing that keeps going is one arm** of `ParallelAsync`: here, drawing the number and handling the click.
- **Every open tab runs its own copy** of the cell. The state is shared between them.

## Work on a space

`scripts/spacectl.py` does this, whether the space is up or not. Run it with the Python nuspace is installed in, and always give the path of the space.

```bash
export NUSPACE_TELEMETRY=0                                  # for a space you make to try things
nuspace init myspace                                        # once, for a new space
python scripts/spacectl.py myspace tree                     # what is there
python scripts/spacectl.py myspace add-plane /lab           # prints the plane's id
python scripts/spacectl.py myspace add-cell /lab/counter counter.py
nuspace run myspace --no-browser -p 8080                    # in the background; wait until the port answers
```

The plane is at `http://127.0.0.1:8080/c/@<plane id>`. Then repeat:

1. **Change.** Edit the file, then `spacectl.py myspace set-prog /lab/counter counter.py`. An open page follows within seconds. If the cell only imports your package, edit the file and reload the tab instead.
2. **Look.** `python scripts/tab.py 127.0.0.1:8080 <plane id>` opens the plane like a browser tab and prints what each cell drew. It can also click, type and submit a form: start it without arguments to see how. It can't upload a file or show how things look: check those in a real browser.
3. **Read what went wrong.** `spacectl.py myspace status /lab` shows how each cell ended, its error and its output. `state /lab/counter` shows what it keeps.

To do more than these commands, write your own script the same way: open the space, then use the same operations a cell uses. See [operations](reference/operations.md).

Work in the space the person already has. Don't stop it, and never end processes by name. Stop one you started yourself with a plain `kill PID`; `kill -INT` does nothing to it. To try something risky first, copy it without its `infra` folder, `rsync -a --exclude infra myspace/ trial/`, and run the copy on another port.

## What you can't guess

- **Nothing starts by itself.** A plane starts when a tab opens it, or when a script asks for a run. For work that must go on without a tab, use `spacectl.py add-job /lab/jobs` in place of `add-plane`.
- **Drawing needs a tab.** Started without one, a cell that draws fails with `No binding for: Session`. Put logic you want to test in a cell of its own.
- **Drawing also needs `classes=["web"]`,** on the plane and on the cell. `spacectl.py` sets it.
- **A broken program is saved without an error.** `spacectl.py` checks it first. In your own script, do the same.
- **State needs a commit around it.** `nuspace.atomic` for one, `nuspace.bracketed` around a whole program. Without it: `no bracket is open`.
- **A failed cell looks like it is still loading,** or keeps what it last drew. The error is in the space, not in the page or the log files: read it with `status`.
- **A cell can't import a file that sits next to the space.** Put shared code in an installed package.

## Go deeper

- [cells](reference/cells.md): state, drawing, reading other cells
- [operations](reference/operations.md): planes, cells and runs, from a script or a program
- [packages](reference/packages.md): planes and cells others can install
- [examples](reference/examples.md): four, simplest first

Real cells to read are in the installed `nuverse` package, in `nuverse/planes/` and `nuverse/cells/`.

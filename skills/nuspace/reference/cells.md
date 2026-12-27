# Cells

Open this when you write or change a cell: its state, other cells, drawing, several tabs, testing.

The nu skill covers the language, storage refs and widgets. This file is only what a space adds.

## How a cell runs

- The program defines `out`, a term or a function. A function may take `plane` and `cell`, their ids.
- Python at the top of the file runs each time the program is loaded, and also when somebody saves it. Read clocks, files and the environment in the program, not there.
- All cells of an open plane share one process. A host function that blocks freezes the whole page, so make it `async def`.
- What a cell drew stays when `out` ends or fails. A cell that only shows something needs no loop.
- `nu.print` goes to the run's output, which `spacectl.py status` shows.
- A cell can import installed packages, not files lying in the space. To share code between cells, make a [package](packages.md).

## State

A plain Shape of `nustd.kv` refs, placed on a cell or a plane:

```python fragment
me = nuspace.Cell.from_entry(nuspace.Here.cell)

me.state(Tick)                                    # its own
me.parent().state(Page)                           # its plane's, the place for what the cells share
(me / "../rules").state(Rules)                    # the cell named rules on the same plane
nuspace.Cell.from_path("/money/rules").state(Rules)   # any cell or plane, by path
```

- State belongs to the node, not to a run or a tab. It survives edits, restarts, renames and moves.
- To read another cell's state, declare a Shape with the slots you need, same names and kinds as its owner has.
- Slots are found by name, so two Shapes on one node with a slot `n` share it. A plane keeps its arrangement in a slot named `layout`: don't use that name on a plane.
- A path is looked up when the program runs. If nothing is there it raises `Missing`, and a rename breaks it. `nuspace.Cell.from_id(id)` survives both renames and moves.

React to another cell the same way as to your own state. The writer does not know you exist:

```python fragment
rules = nuspace.Cell.from_path("/money/rules").state(Rules)
nuspace.bracketed(nu.Reconcile(rules.limit.on_change(), View.limit.set(rules.limit.fallback(100))))
```

`nu.Reconcile` runs its body once at the start and again after each change, so it also does the first drawing. `nu.ReactEvery` only runs on events: use it for clicks and edits.

## Commits

| Around | Use |
| --- | --- |
| a whole program with loops, waits or reactions | `nuspace.bracketed(term)`: each step gets its own commit |
| a read and the write that depends on it | `nuspace.atomic(term)`: one commit, also inside `bracketed` |

- Never put `atomic` around a wait, a reaction or a slow call. It holds the store the whole time.
- One `atomic` can write the state of many cells. State and the tree (`nuspace.cell.*`, `nuspace.plane.*`) are two stores: writing both in one `atomic` raises `BracketError`, so make two.

## Drawing

- Put the view in a slot, `class Page(nu.Shape): view = View.slot(gap=3)`, and begin with `Page.view.init()`. Used bare it has no space between widgets, and without `init` they appear in the order they are first written, not the order you declared.
- Widget names are private to the cell. Two cells can both have a `View.tile`.
- What a person types or drags lives in their tab until you store it. Give each input its own `nu.Reconcile`: drawing one again wipes what is being typed in it. For a slider or fast typing, store it once it rests, with `nu.Debounce`, or an older value is drawn back under the hand. Store it on change and draw from the store, as the dial in [examples](examples.md) does, and every tab and script agrees.
- Link to a plane with `nuspace.web.href(plane_id)`, a term. It survives renames.

## Several tabs

Every open tab runs the plane, so every tab runs every cell on it, also the ones that don't draw. A click runs once, in the tab where it happened. These run once per tab:

- **work at the start:** make it safe to repeat, with `ref.init(value)` or a check and a write in one `atomic`
- **a timer:** keep the time of the last tick in state, as the counter in [examples](examples.md) does
- **a write in answer to a state change:** move it into the commit that made the change, or it happens once per tab
- **anything that must happen exactly once, or with no tab open:** put it on a plane of its own that runs without a tab: `spacectl.py add-job PATH`, see [operations](operations.md)

## Logic apart from drawing

Write logic as functions that take the state and give back a term. The cell passes its own state, a test passes the bare Shape.

```python
import nu
import nuspace
import nustd.kv
import nustd.ui


class Budget(nu.Shape):
    spent = nustd.kv.IntRef.slot()


def spend(budget, amount, limit=100):
    total = budget.spent.fallback(0) + amount
    return nuspace.atomic(
        nu.Reject(total > limit, "over the limit of ", limit) >> budget.spent.set(total)
    )


class View(nustd.ui.Column):
    spent = nustd.ui.StatRef.slot(label="Spent")
    buy = nustd.ui.ButtonRef.slot(label="Spend 40")
    said = nustd.ui.TextRef.slot()


def out():
    mine = nuspace.Cell.from_entry(nuspace.Here.cell).state(Budget)
    done = spend(mine, 40) >> View.said.set("")
    buy = nu.TryCatch(done, catch=lambda e: View.said.set(nu.str(e)))
    shown = View.spent.set(nu.str(mine.spent.fallback(0)))
    return nuspace.bracketed(
        View.buy.init()
        >> nu.ParallelAsync(
            nu.Reconcile(mine.spent.on_change(), shown),
            nu.ReactEvery(View.buy.on_click(), buy),
        )
    )
```

With that file saved as `budget.py`, this tests the logic with a store in memory, no space and no tab:

```python fragment
import nu
import nustd.kv
from budget import Budget, spend

refused = nu.TryCatch(spend(Budget, 50), catch=lambda e: nu.print("refused:", e))
body = spend(Budget, 60) >> refused >> nu.print("spent", nustd.kv.atomic(Budget.spent))
nu.run_in_loop(nu.With(nustd.kv.memory_navigator(), body=body))
```

An uncaught error ends the cell, and it stays ended until it is restarted. Catch what a person can cause, as `buy` does here.

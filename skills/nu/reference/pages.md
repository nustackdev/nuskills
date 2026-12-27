# Pages

Open this when a program draws in a browser tab. `nustd.ui` needs `nustd[ui]`.

## The smallest page

```python
import asyncio
import nu
from nustd import ui

class Home(ui.Container):
    name = ui.InputRef.slot(label="Name")
    go = ui.ButtonRef.slot(label="Greet")
    said = ui.TextRef.slot()

class App(nu.Shape):
    home = Home.slot(max_width="panel")

home = App.home
program = ui.boot(home) >> nu.ReactEvery(
    home.go.on_click(), home.said.set("Hello, " + nu.Str(home.name))
)

def out():
    return ui.serve(program, port=8080, open_browser=False)

if __name__ == "__main__":
    asyncio.run(nu.arun(out()))
```

Without `port` it takes the first free one from 8080 and prints it. There is no login: keep the default host, `127.0.0.1`. Stop one that runs in the background with a plain `kill PID`: `kill -INT` can take the page down and leave the jobs beside `serve` running.

## Shape of the program

- `ui.boot(...)` first. It clears the tab and draws each Ref you give it, with all its slots.
- Then one arm per thing that keeps going, in one `nu.ParallelAsync`.
- The program runs once per open tab. A ticker or a job goes beside `serve`, or every tab adds one.
- What tabs share lives in a store: `kv.atomic_steps` around the page program, the store around `serve`.

## Events and inputs

- `ReactEvery` for what a person did, `Reconcile` for what is drawn from the store. More in [flows](flows.md).
- A click writes the store, not the page. The `Reconcile` arm of every tab then redraws.
- The body can be a lambda over the event: `lambda ev: todo.done.set(ev["value"])`.
- `on_change()` fires when a value is settled, `on_input()` on each key or drag step.
- Read an input by its type: `nu.Str(home.name)`, `nu.Float(home.size)`. This asks the browser. An empty number or date is NULL: `.fallback(0)`.
- For a file a person drops in, `ui.UploadFileRef`. For a table they can edit, `ui.DataTableRef` with `on_edit()`.
- Before you build a widget out of text, look for it in [widgets](widgets.md): there are about a hundred, and two that draw anything.
- Only inputs can be read. Keep the data behind a text or a table in a store.

## Forms

Put inputs in a `ui.Form` with a `ButtonRef.slot(submit=True)`. One `on_submit()` brings all values, nested by slot name: `ev["values"]["text"]`. The browser checks `required`, `min` and `max` first.

For a label, help and errors, wrap an input in a `ui.Field` with one slot. The field's name then stands for its input: `ev["values"]["title"]`, and `form.set_errors({"title": "Taken"})`. An error stays, also after `reset()`, until you set `{}`. A whole one is in [examples](examples.md#form).

## A list drawn from a store

One arm per row, so a change touches only its row.

```python
import nu
from nustd import kv, ui, uuid

class Todo(nu.Shape):
    text = kv.StrRef.slot()
    done = kv.BoolRef.slot()

class Store(nu.Shape):
    todos = kv.LogDictRef.slot(Todo)

class Entry(ui.Row):
    done = ui.CheckboxRef.slot()
    text = ui.TextRef.slot()
    drop = ui.ButtonRef.slot(icon="trash-2", tooltip="Delete", variant="ghost")

class AddForm(ui.Form):
    text = ui.InputRef.slot(placeholder="What needs doing?", required=True)
    add = ui.ButtonRef.slot(label="Add", submit=True)

class Home(ui.Container):
    form = AddForm.slot(clear_on_submit=True)
    rows = ui.Column.slot(Entry, gap=1)

class App(nu.Shape):
    home = Home.slot(max_width="panel")

home, todos = App.home, Store.todos

def add(ev):
    return todos[nu.str(uuid.uuid4())].set(nu.Dict.of(text=ev["values"]["text"], done=False))

def row(key):
    line, todo = home.rows[key], todos[key]
    draw = nu.IfDo(todo.exists(), line.done.set(todo.done) >> line.text.set(todo.text))
    return nu.TryCatch(
        line.init() >> nu.ParallelAsync(
            nu.Reconcile(todo.on_change(), draw),
            nu.ReactEvery(line.done.on_change(), lambda ev: todo.done.set(ev["value"])),
            nu.ReactEvery(line.drop.on_click(), todo.erase()),
        ),
        finally_=home.rows.remove(key),
    )

program = todos.init({}) >> ui.boot(home) >> nu.ParallelAsync(
    nu.ReactEvery(home.form.on_submit(), add),
    nu.ReconcileLatestEach(nu.list(todos.keys()), todos.on_children_change(), row),
)

def out():
    return nu.With(
        kv.sqlite_navigator("todos.db"),
        body=ui.serve(kv.atomic_steps(program), open_browser=False),
    )
```

When a key is gone its arm is cancelled, and `finally_` takes the row off the page. For a plain table over a store, use `nustd.ui.table.sync`.

## Layout

- `ui.Container` is the frame around everything. `max_width` is `form`, `prose`, `panel`, `main`, `dashboard` or `full`.
- Inside it `Column`, `Row`, `Grid` (equal cells) and `Card`. Subclass one, declare its children as slots, nest freely.
- `gap` and `padding` are steps of 4px, 0 to 16. `Row.slot(wrap=True)` or `stack_below=600` for phones. A row of several inputs already stacks when it is narrow: `stack_below=0` stops that.
- Size of a child is set on its parent, by slot name: `Split.slot(grow={"main": 2, "side": 1})`.
- `ref.hide()` and `ref.display()` hide a widget and bring it back. `ref.erase()` takes it off the page.
- Children made at run time go by key. `Column.slot(Entry)` makes `rows[key]` an `Entry`. With no such template, name the kind: `rows[key].to(ui.TextRef).set("x")`.

## Several routes

```python
import nu
from nustd import ui

class Nav(ui.NavList):
    home = ui.NavLinkRef.slot(label="Home", href="/")
    film = ui.NavLinkRef.slot(label="Film 7", href="/film?id=7")

class Home(ui.Column):
    note = ui.InputRef.slot(label="Note")

class Film(ui.Column):
    title = ui.HeadingRef.slot()

class Page(ui.Container):
    nav = Nav.slot(variant="horizontal")
    home = Home.slot()
    film = Film.slot()
    missing = ui.TextRef.slot(value="No such page")

class App(nu.Shape):
    history = ui.HistoryRef.slot()
    page = Page.slot(max_width="panel")

history, page = App.history, App.page
film_id = nu.Dict(history.query()).get_item("id", "?")
show_film = nu.Reconcile(history.on_change(), page.film.title.set("Film " + nu.Str(film_id)))
program = ui.boot(history, page.nav) >> ui.route(
    history,
    {"/": page.home.showing(keep=True), "/film": page.film.showing(show_film)},
    fallback=page.missing.showing(),
)

def out():
    return ui.serve(program, open_browser=False)
```

- Paths match exactly, so an id goes in the query. A change of only the query does not rerun a route: follow `history.on_change()`.
- `showing(work)` draws the page while its route is open and erases it after. `keep=True` hides it instead, so typed text stays.
- Boot the history and the parts that stay, not the frame: `ui.boot(page)` would draw every route at once.
- Move from the program with `history.push("/film?id=7")`.

## What fails silently

- **One error stops the whole tab's program.** The page stays up, still says "connected", and no button works. The only trace is a line on stdout, `ws session arm failed: ...`. Run with `python -u`, look there first, then reload the tab.
- The usual causes: a list or dict read before its first write, a value never written turned into text (`NULL has no string form`), a `TextRef` read back.
- To keep a tab alive, catch inside the reaction: `nu.ReactEvery(click, nu.TryCatch(work, catch=lambda e: home.said.set("Failed: " + e)))`.
- A page that stays on "Booting" has no `boot` in its program.
- A route that never switches has its `HistoryRef` missing from `boot`.
- A wrong prop name raises when you build. A wrong icon does not, and a wrong `variant` in `.set()` passes the check and then stops the program when it is drawn.
- `ui.serve` goes in `body=`. As another argument of `nu.With` it validates and drops the program under it.

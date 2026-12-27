---
name: nu
description: Write programs and apps in nu, a Python programming model where storage, web pages, files, APIs and workers are used the same way. Use when code imports nu or nustd, or the task asks for a nu program, a stored Shape, a nustd.ui page or a reaction to changing data. For building in a space (planes and cells), use the nuspace skill together with this one.
---

# nu

nu is a Python programming model for apps that span many systems. A database row, a button on a page, a file, a remote worker: each one is a Ref. What you do with Refs are Interactions, and you compose them into programs.

`pip install "nustd[all]"` brings `nu` (the language) and `nustd` (its standard library). This skill is written for 0.10.1.

## Two ideas

**1. Everything you touch is a Ref.** A Ref is an address. A program touches the world only through Refs. Stored state and pages can also be watched: when one changes, whatever watches it reacts.

**2. You build a program, then it runs.** Python only assembles a tree. Nothing happens until that tree runs. In the tree:

- some parts give a value: a Ref, a read, a calculation
- some parts change something: `ref.set(v)`, `nu.print(...)`, or several of them in order, `a >> b`
- where a value is expected, put something that gives one. Where a step is expected, put something that changes something. `x.set(1) >> x` is refused, because a read is not a step

## One working program

```python run
import asyncio

import nu
from nustd import kv


class Task(nu.Shape):
    title = kv.StrRef.slot()
    done = kv.BoolRef.slot()


class App(nu.Shape):
    starts = kv.IntRef.slot()
    tasks = kv.DictRef.slot(Task)


left = App.tasks.values().iter().filter(lambda t: t["done"].not_()).count()

program = (
    App.starts.init(0)
    >> App.tasks.init({})
    >> App.starts.inc()
    >> App.tasks["docs"].set({"title": "write docs", "done": False})
    >> nu.print("start", App.starts, "left", left)
    >> App.tasks["docs"].done.set(True)
    >> nu.print("left", left)
)


def out():
    return nu.With(kv.sqlite_navigator("app.db"), body=kv.atomic_steps(program))


if __name__ == "__main__":
    asyncio.run(nu.arun(out()))
```

It prints `start 1 left 1`, then `left 0`. Start it again and it says `start 2`: the state is in `app.db`.

`left` is not a number. It is the question, asked again each time it appears.

## For X use Y

| You want to | Use |
| --- | --- |
| read with a default | `ref.fallback(0)`, or `d.get_item(key, 0)` for a dict |
| write only if nothing is there | `ref.init(v)` |
| read once, use twice | `nu.let(lambda v: body, v=ref)` |
| check first, then write | `kv.atomic(nu.Ensure(n > 0, "none left") >> n.set(n - 1))`, one commit |
| choose a value, choose a step | `nu.If(cond, a, b)`, `nu.IfDo(cond, step, other)` |
| logic | `.and_()`, `.or_()`, `.not_()`, `.len()` |
| loop | `nu.ForEachDo(xs, lambda x: step)`, with an index over `nu.Enumerate(xs)` |
| a comprehension | `xs.iter().filter(f).map(g).to_list()`, or end in `.sum()`, `.count()`, `.any()` |
| sort by a field | `xs.iter().sort_by(lambda t: t["due"], reverse=True).to_list()`. `nu.sorted` takes no key |
| a dict or list holding terms, also inside `.set(...)` | `nu.Dict.of(a=x)`, `nu.List.of(x, y)` |
| text | `nu.Str("n is ") + nu.str(n)` |
| stop with an error | `nu.Reject(cond, "why ", x)`, `nu.Ensure(cond, "why")` |
| in order, at once, first wins | `a >> b`, `a \| b`, `a & b` |
| react to a change | `nu.Reconcile(ref.on_change(), step)` |
| wait a moment | `nu.Delay(0.5)`. `nustd.time.sleep` gives a value, so it can't be a step |
| call a Python function | `nu.host(fn)` |

## What you can't guess

- **State never written is not empty.** `keys()` or a loop on it raises, and `.fallback()` does not help. Start with `.init({})`.
- **Loop items have no type.** `x + 1` works, `x.upper()` fails with a confusing error. Write `nu.Str(x).upper()`. The result of `nu.If` has none either, and not even `+` works on it: `nu.Str(nu.If(c, a, b)) + x`.
- **`>>`, `|` and `&` always join steps,** also between numbers and sets.
- **Writes are not checked.** A string goes into an `IntRef` without a word.
- **In-memory Refs can't be watched.** `nu.IntRef` is scratch, `kv.IntRef` is state.
- **A page can fail quietly.** It draws, but a button does nothing. The error is in the server's output: use `python -u` to see it at once.

## Check, then run

```python fragment
nu.validate(nu.compile(out()))
```

This finds most mistakes without running anything. Do it before you save, serve or ship a program.

To look something up, ask the installed package:

```bash
python -c "import nu; help(nu.Ensure)"                    # one name: arguments, rules, an example
python -c "import nustd.fs as m; print(m.__doc__)"        # a module: what it has
```

## nustd

Before you write a helper, check whether it is here. Python's own functions and modules mostly have a nu twin with the same name.

| For                                  | Module                                         | Extra             |
| ------------------------------------ | ---------------------------------------------- | ----------------- |
| state that lasts and can be watched  | `nustd.kv`                                     | `kv`              |
| web pages                            | `nustd.ui`                                     | `ui`              |
| files                                | `nustd.fs`                                     |                   |
| large bytes                          | `nustd.blob`                                   | `blob`            |
| full text search                     | `nustd.fts`                                    |                   |
| HTTP APIs                            | `nustd.http`                                   | `http`            |
| language models                      | `nustd.llm`                                    | `llm`             |
| coding agents (Claude Code, Codex)   | `nustd.acp`                                    | `acp`             |
| any Python client as a service       | `nustd.service`                                |                   |
| work in threads, processes or on Ray | `nustd.pool`                                   | `cluster` for Ray |
| a private redis                      | `nustd.redis`                                  | `redis`           |
| time, ids, JSON, regex, dates        | `nustd.time`, `uuid`, `json`, `re`, `datetime` |                   |

## Go deeper

- [flows](reference/flows.md): order, loops, reactions, errors
- [storage](reference/storage.md): stores, commits, watching, collections
- [pages](reference/pages.md): serving, inputs, forms, lists
- [widgets](reference/widgets.md): what there is to draw with, and how to draw anything else
- [outside](reference/outside.md): your Python, files, HTTP, models, workers
- [examples](reference/examples.md): five whole programs

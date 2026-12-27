# Flows

Open this when things must happen in order, at once, on a change, or survive an error.

Run with `nu.arun`. `nu.run` refuses races, timeouts and every reaction.

## Order

- `a >> b` runs in order. It passes no value along: write to a Ref, or hold the value with `let`.
- `a | b` runs all and waits for all. `a & b` keeps the first to finish and cancels the rest.
- Arms yield nothing. Each one writes its result to a Ref.
- Two things that never end are two arms of `nu.ParallelAsync(a, b)`. In `a >> b` the second would never start.
- To bound something endless, race it: `nu.Race(watch, work)` ends when `work` does.

## Branches and loops

- `nu.If(cond, a, b)` and `nu.Switch` give a value. `nu.IfDo`, `nu.SwitchDo`, `nu.ForEachDo`, `nu.WhileDo` and `nu.ForeverDo` run steps.
- `Switch` without a match raises, unless you pass `default=`. `SwitchDo` does nothing.
- As a condition, a Ref with nothing stored counts as false. In `ref > 3` it raises: write `ref.fallback(0) > 3`.
- `ForEachDo` runs one item after another, `nu.ForEachParAsync` all at once.

## Hold a value

`let` evaluates a value once and hands it to a body. Use it when a read, an id or a slow call is needed twice, or must not change halfway.

```python run
import nu


def out():
    total = nu.let(
        lambda sum: nu.ForEachDo([3, 5, 9], lambda x: sum.set(sum + x)) >> nu.print("sum", sum),
        sum=0,
    )
    label = nu.let(lambda name: nu.print(nu.Str(name).upper(), "is", name), name=nu.Str("a") + "b")
    return total >> label
```

- What you get is a Ref, so `.set()` it for a counter. Put the `let` around the loop, not inside.
- Values in one `let` can't see each other. Nest a second one.
- A Ref with nothing stored is refused as a value: `name=ref.fallback("")`.
- For typed scratch state use a Shape of `nu.IntRef`, `nu.StrRef`: `nu.let(Scratch, body, count=0)`.

## React to a change

A watch comes from a stored Ref (`ref.on_change()`, see [storage](storage.md)) or a page (`button.on_click()`). `nu.IntRef` and the other in-memory Refs can't be watched.

First ask what the body needs: the event, or the state as it is now?

| You want | Use |
| --- | --- |
| every event handled, one by one | `nu.ReactEvery(change, lambda key: ...)` |
| the same, but keys don't wait for each other | `nu.ReactEach` |
| only the newest event, dropping the run it makes stale | `nu.ReactLatest`, per key `nu.ReactLatestEach` |
| something kept equal to the state: a list, a total, a label | `nu.Reconcile(change, body)` |
| one long-lived arm per item, gone when the item is | `nu.ReconcileLatestEach(ids, change, lambda id: ...)` |
| to go on once the state is right | `nu.WaitUntil(change, cond)` |

**Clicks and messages are events. Anything drawn or computed from stored state is `Reconcile`.** It runs once at the start, merges changes that land during a pass into one more, and its body takes no key.

- An event tells you where, not what. The body reads the state when it runs, so three quick writes can give three runs that all see the last value.
- One write can fire more than once, also when the value stays the same. If an event must count once, store it as work and drain that, as below.
- A `Reconcile` body that writes what it watches wakes itself. It must reach a pass with nothing to do.
- `ReconcileLatestEach` takes ids, not rows. When an item is erased, its arm can wake once more before it is cancelled: guard it with `nu.IfDo(row.exists(), ...)`.
- `nu.ReconcileEach` waits for all its arms in each pass. Never give it arms that watch.
- Several sources: `nu.OnAny(a.on_change(), b.on_change())`.
- Bursts: `nu.let(lambda p: nu.ReactEvery(change, nu.Debounce(0.3, save, pending=p)), p=None)`. `nu.Throttle` takes `last=` the same way.

An inbox that handles each item once and keeps going after a bad one:

```python run
import nu
from nustd import kv


class Work(nu.Shape):
    inbox = kv.LogDictRef.slot(int)
    doubled = kv.DictRef.slot(int)
    failed = kv.DictRef.slot(str)


def handle(job):
    n = Work.inbox[job]
    check = nu.Reject(n < 0, "negative: ", n, exc_cls=ValueError)
    return kv.atomic(check >> Work.doubled[job].set(n * 2) >> n.erase())


def give_up(job, err):
    return kv.atomic(Work.failed[job].set(nu.Str(err)) >> Work.inbox[job].erase())


def attempt(job):
    return nu.TryCatch(handle(job), catch=lambda err: give_up(job, err))


drain = nu.Reconcile(Work.inbox.on_change(), nu.ForEachDo(Work.inbox.keys(), attempt))
feed = Work.inbox["a"].set(2) >> Work.inbox["b"].set(-1) >> Work.inbox["c"].set(5)
empty = nu.WaitUntil(Work.inbox.on_change(), Work.inbox.len() == 0)
report = nu.print(Work.doubled.extract(), Work.failed.extract())


def out():
    program = Work.inbox.init({}) >> nu.Race(drain, feed >> empty >> report)
    return nu.With(kv.memory_navigator(), body=kv.atomic_steps(program))
```

## Errors

An error nobody catches ends the program. In a reaction it also ends the watch and the arms next to it, so put the `TryCatch` inside the body.

- Check first: `nu.Reject(cond, "why ", x)` or `nu.Ensure(cond, "why")`, then `>>` the write. Where a value goes: `nu.Require(cond, value, "why")`.
- `nu.TryCatch(body, catch=lambda err: ...)` runs `catch` instead. Around a value, `catch` is a value: `nu.TryCatch(nu.int(text), catch=0)`. Around steps it is a step, `nu.Noop()` to ignore.
- `err` is the message, `err.exception` the exception. `errors=ValueError` narrows what is caught. Without `catch` nothing is.
- `finally_=` also runs when the arm is cancelled.

**Put `TryCatch` and `Retry` outside `atomic`.**

| You write | After a failure |
| --- | --- |
| `TryCatch(kv.atomic(a >> b), ...)` | neither `a` nor `b` is stored |
| `TryCatch(a >> b, ...)` in `atomic_steps` | `a` stays, it was its own commit |
| `kv.atomic(TryCatch(a >> b, ...))` | `a` is stored, half done |
| `kv.atomic(... TryCatch(kv.atomic(a), ...))` | the whole outer `atomic` raises and nothing is stored |

- `Retry` runs its whole body again. `nu.Retry(kv.atomic(op), max_attempts=3, delay=0.5)` starts clean each time. Around loose steps, those that landed run twice.
- `nu.Timeout(5, body)` cancels and raises `TimeoutError`, or runs `on_timeout=`. An `atomic` cut off by it, or by `ReactLatest`, stores nothing. Steps done before stay.
- `Retry` is for work that failed. To wait for state use `WaitUntil`, never a loop with `Delay`.

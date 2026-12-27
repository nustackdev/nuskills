# Storage

Open this when the program keeps data: after it ends, or so that something can watch it.

## Declare

```python run
import nu
from nustd import kv, uuid


class Order(nu.Shape):
    item = kv.StrRef.slot()
    count = kv.IntRef.slot()
    sent = kv.BoolRef.slot()


class Shop(nu.Shape):
    stock = kv.DictRef.slot(int)
    orders = kv.LogDictRef.slot(Order)


def order(item, count):
    left = Shop.stock[item].fallback(0)
    check = nu.Reject(left < count, "only ", left, " of ", item)
    save = lambda id: Shop.orders[id].set(nu.Dict.of(item=item, count=count, sent=False))
    return kv.atomic(
        check
        >> Shop.stock[item].set(left - count)
        >> nu.let(save, id=nu.str(uuid.uuid4()))
    )


unsent = Shop.orders.values().iter().filter(lambda o: o["sent"].not_()).count()


def out():
    program = (
        Shop.stock.init({"pear": 5})
        >> Shop.orders.init({})
        >> order("pear", 2)
        >> order("pear", 1)
        >> nu.print(Shop.stock.extract(), unsent)
    )
    return nu.With(kv.memory_navigator(), body=kv.atomic_steps(program))
```

- Stored slots use the Refs of `nustd.kv`. `nu.IntRef` and friends live only as long as the run.
- A container can't hold a container Ref: put it in a Shape and hold the Shape.
- A slot can't be named like a method of a Ref: `items`, `keys`, `set`, `len`, `clear`.
- Types are not checked on write. A wrong type or an unknown field is stored as it is.

## Pick a store

| Store | When |
| --- | --- |
| `kv.sqlite_navigator("data/app.db")` | the default. One file, several processes may write |
| `kv.memory_navigator()` | tests and examples |
| `kv.sqlite_navigator_redis(path, redis_url=...)` | another process must react to the writes. Needs `nustd[redis]`, and `nustd.redis.server` can run the server |

- **A plain store wakes only watchers in its own process.** Without Redis, `nu.Reconcile(..., every=5)` looks again on a timer and does see the other process's writes.
- To give one Shape its own store, bind two: `nu.With(kv.memory_navigator(tags=(Cache,)), kv.sqlite_navigator("app.db"), body=...)`. The untagged one takes all other Shapes.

## Pick a collection

| Ref | For |
| --- | --- |
| `DictRef` | the default. Lists by key, and text keys sort as text: `"10"` before `"2"`. `slot(Task, key=int)` sorts by number |
| `LogDictRef` | the order things were added, read in pages |
| `OrderedDictRef` | an order the user changes: `move(id, before=other)` |
| `RingRef` | only the last N: `slot(str, capacity=100)` |
| `ListRef` | a short list by position. Positions shift, so use ids for anything you point at |
| `SetRef`, `ShapeRef` | unique values, one nested record |
| `PrimitiveListRef`, `PrimitiveDictRef` | a small collection always read and written whole. Takes no type: `slot()`. `set` it before the first `append` |

A page: `ref.keys(after=last, limit=20)`, newest first `ref.reversed_keys(limit=20)`.

## Read and write

- `row.set({...})` replaces the row, fields you leave out are gone. `row.update({...})` keeps them.
- `d[k].erase()` is fine when `k` is absent, `d.del_item(k)` raises.
- By Ref, a field is `Shop.orders[id].sent`. In a loop over `values()` or `items()` a row is a plain value: `o["sent"]`.
- A field added to a Shape later is missing in old rows. The Ref reads as nothing, `o["sent"]` raises: use `nu.Dict(o).get_item("sent", False)`.
- To print or pass on a whole container, take `ref.extract()`. The Ref itself prints as a view object.

**Nothing written yet**

- A single value or a missing key reads as nothing: `ref.fallback(0)`, `ref.exists()`. `inc()` on it raises.
- A container never written raises on `keys()`, `len()`, `iter()` and `contains()`, and `fallback` does not help. Start the program with `ref.init({})`, or read `nu.If(ref.exists(), ref.len(), 0)`.
- Writes don't need that: `Shop.stock["fig"].set(1)` and `append` create what is missing.
- Empty with `clear()`. After `erase()` it counts as never written.

## Commits

- **`kv.atomic_steps(program)`** goes once around the whole program. Each step commits by itself, waits and watches hold nothing.
- **`kv.atomic(op)`** makes one commit of several steps: all land or none. It runs again if another writer got in between.
- **Reading and then writing is two steps.** `n.set(n + 1)` is one, but `IfDo(n == 0, n.set(1))`, a `Reject` before a write, or a `let` around one need `atomic`, or another writer gets in between.
- Nest freely: `atomic` inside `atomic` is part of the outer commit. So let each op carry its own, and join them with another.
- **No waits, slow calls or watches inside `atomic`.** Every other writer stands still meanwhile. Call first, then write: `nu.let(lambda text: note.set(text), text=ask())`.
- One `atomic` writes one store. Two raise `BracketError`.
- Catching errors around a commit: [flows](flows.md#errors).

## Watch

Which flow to put on a watch: [flows](flows.md#react-to-a-change). What fires, on `tasks = kv.DictRef.slot(Task)`:

| Subscription | Row added or removed | Row replaced with `set` | One field written |
| --- | --- | --- | --- |
| `tasks.on_change()` | yes | yes | yes |
| `tasks.on_children_change()` | yes | no | no |
| `tasks.on_child_change(id)`, `tasks[id].on_change()` | that row | that row | in that row |
| `tasks.on_descendants_change("*", "done")` | yes | yes | only `done` |

- Take the narrowest that covers what the body reads: the list of ids needs `on_children_change()`, a total over all rows `on_change()`.
- With plain values, `kv.DictRef.slot(int)`, `on_children_change()` also fires when a value is replaced.
- The body gets the whole path, `("/", "tasks", "a")`. For the id pass `emit=lambda path: path[-1]`.

## Ids

- Mint inside the program: `nu.str(uuid.uuid4())` with `uuid` from `nustd`. Python's own `uuid.uuid4()` runs once, while building, and every add then writes the same key.
- An id used twice needs `nu.let`, or you get two ids.
- Random ids have no order. Keep them in a `LogDictRef` to list them as added.
- For 1, 2, 3 keep a counter and use it in one commit: `kv.atomic(App.last.set(App.last.fallback(0) + 1) >> App.tasks[nu.str(App.last)].set(task))`.

## Test

Hold the storage yourself and state stays between runs. Watches don't work this way: run those as a whole program on `kv.memory_navigator()`.

```python fragment
from virtuals import Navigator

with kv.memory_storage() as storage:
    ctx = nu.Context().bind(Navigator, Navigator(storage))
    nu.run(kv.atomic(Shop.stock.set({"pear": 5}) >> order("pear", 2)), ctx)
    assert nu.run(kv.atomic(Shop.stock["pear"]), ctx)[0] == 3
```

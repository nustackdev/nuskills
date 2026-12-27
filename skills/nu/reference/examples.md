# Examples

Open this to copy a whole program. Simplest first. Each has `out()`; run it with:

```python fragment
if __name__ == "__main__":
    asyncio.run(nu.arun(out()))
```

## Cart

State, a loop and a branch, in a plain dict that is gone after the run.

```python run
import nu

class Cart(nu.Shape):
    goods = nu.ListRef.slot(str)
    total = nu.IntRef.slot()
    size = nu.StrRef.slot()

prices = nu.Dict({"apple": 3, "pear": 5, "fig": 11})

def add(item):
    return Cart.goods.append(item) >> Cart.total.set(Cart.total + prices[item])

fill = Cart.goods.init([]) >> Cart.total.init(0) >> nu.ForEachDo(["apple", "pear", "fig"], add)
label = nu.IfDo(Cart.total > 10, Cart.size.set("big"), Cart.size.set("small"))

def out():
    return nu.Bind(dict, body=fill >> label >> nu.print(Cart.goods, Cart.total, Cart.size))
```

## Settle

Stored orders and an outside service. The charge happens outside the commit, and the receipt and the revenue land together. The program runs twice here and charges each order once.

```python run
import nu
from nustd import kv, service

class Gateway:
    def __init__(self):
        self.count = 0

    def charge(self, customer, cents):
        self.count += 1
        return f"receipt-{self.count}-{customer}"

class Pay(nu.Service):
    charge = service.ActionRef.method()

class Order(nu.Shape):
    customer = kv.StrRef.slot()
    cents = kv.IntRef.slot()
    receipt = kv.StrRef.slot()

class Book(nu.Shape):
    orders = kv.DictRef.slot(Order)
    revenue = kv.IntRef.slot()

seed = nu.IfDo(
    Book.revenue.exists().not_(),
    kv.atomic(
        Book.revenue.set(0)
        >> Book.orders["o1"].set({"customer": "ada", "cents": 1200})
        >> Book.orders["o2"].set({"customer": "bo", "cents": 450})
    ),
)

def settle(key):
    order = Book.orders[key]
    save = lambda receipt: kv.atomic(
        order.receipt.set(receipt) >> Book.revenue.set(Book.revenue + order.cents)
    )
    charge = Pay.charge(customer=order.customer, cents=order.cents)
    return nu.IfDo(order.receipt.exists().not_(), nu.let(save, receipt=charge))

settle_all = nu.ForEachDo(Book.orders.keys(), settle)
report = nu.print(Book.revenue, Book.orders.extract())

def out():
    return nu.With(
        kv.memory_navigator(),
        service.bind(Pay, target=Gateway()),
        body=kv.atomic_steps(seed >> settle_all >> settle_all >> report),
    )
```

## Counter

A store and a live page in one program. The ticker sits beside `serve`, so more tabs don't make it faster.

```python
import nu
from nustd import kv, ui

class Counter(nu.Shape):
    value = kv.IntRef.slot()

class Home(ui.Container):
    count = ui.StatRef.slot(label="Count")
    reset = ui.ButtonRef.slot(label="Reset")

class App(nu.Shape):
    home = Home.slot(max_width="panel")

home = App.home
page = ui.boot(home) >> nu.ParallelAsync(
    nu.Reconcile(Counter.value.on_change(), home.count.set_value(nu.str(Counter.value))),
    nu.ReactEvery(home.reset.on_click(), Counter.value.set(0)),
)
tick = nu.ForeverDo(nu.Delay(1) >> kv.atomic(Counter.value.inc()))

def out():
    program = Counter.value.init(0) >> nu.ParallelAsync(ui.serve(page, port=8080), tick)
    return nu.With(kv.sqlite_navigator("counter.db"), body=kv.atomic_steps(program))
```

## Form

One submit with every value in it. The browser checks what is required, the program checks the rest and answers with an error on the field.

```python
import nu
from nustd import kv, ui

class Store(nu.Shape):
    films = kv.DictRef.slot(int)

class TitleField(ui.Field):
    input = ui.InputRef.slot(placeholder="e.g. Arrival")

class YearField(ui.Field):
    input = ui.NumberInputRef.slot(min=1900, max=2100)

class Actions(ui.Row):
    cancel = ui.ButtonRef.slot(label="Cancel", variant="secondary")
    save = ui.ButtonRef.slot(label="Save", submit=True)

class AddForm(ui.Form):
    title = TitleField.slot(label="Title", required=True)
    year = YearField.slot(label="Year", required=True)
    actions = Actions.slot(justify="end")

class Home(ui.Container):
    form = AddForm.slot(title="Log a film")
    films = ui.ListRef.slot()

class App(nu.Shape):
    home = Home.slot(max_width="prose")

home, form = App.home, App.home.form

clear = form.set_errors({}) >> form.reset()

def save(ev):
    film = Store.films[ev["values"]["title"]]
    return nu.IfDo(
        film.exists(),
        form.set_errors({"title": "Already logged"}),
        film.set(nu.int(ev["values"]["year"])) >> clear,
    )

def line(film):
    return nu.Str(film[0]) + ", " + nu.str(film[1])

lines = Store.films.items().iter().map(line).to_list()
page = Store.films.init({}) >> ui.boot(home) >> nu.ParallelAsync(
    nu.ReactEvery(form.on_submit(), save),
    nu.ReactEvery(form.actions.cancel.on_click(), clear),
    nu.Reconcile(Store.films.on_change(), home.films.set(lines)),
)

def out():
    return nu.With(
        kv.sqlite_navigator("films.db"),
        body=ui.serve(kv.atomic_steps(page), port=8080),
    )
```

## Worker processes

Hold one worker and send it several runs. `ctx` is a bracket the worker keeps open, so its state outlives a run. A run sent to no worker gets a fresh process from the pool.

```python
import nu
from nustd.pool.pools import mp

class Ticks(nu.Shape):
    n = nu.IntRef.slot()

tick = Ticks.n.inc()
ticker = nu.WhileDo(mp.interrupted().not_(), nu.DelayedDo(0.05, tick))

def work(worker):
    background = lambda run: nu.Delay(0.3) >> mp.interrupt(run) >> nu.print(mp.wait(run, 5).exit)
    return (
        mp.teleport(tick, worker)
        >> mp.teleport(tick, worker)
        >> nu.print("kept", mp.teleport(Ticks.n, worker))
        >> nu.let(background, run=mp.dispatch(ticker, worker))
        >> nu.print("more", mp.teleport(Ticks.n > 2, worker))
        >> nu.print("elsewhere", mp.teleport(nu.Int(20) + 22))
    )

def out():
    pool = mp.pool(ctx=nu.let(Ticks, None, n=0), limit=2)
    return nu.With(pool, body=nu.let(work, worker=mp.launch()))
```

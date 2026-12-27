"""See and drive what a plane draws, without a browser. Tested with nuspace 0.9.1 and nustd 0.10.1.

  tab.py HOST:PORT PLANE_ID [SECONDS] [PATH=VALUE ...] [PATH!EVENT ...]

Opens the plane in a tab of its own for SECONDS (default 8), then prints one line per widget:
its path, its kind, what it holds. The space must be running with web. PLANE_ID is what
spacectl.py add-plane and tree print.

PATH is a widget's path as printed: <cell id>/<slot>/<slot>.
PATH=VALUE   what that input answers when the program reads it: JSON if it parses, else text.
PATH!EVENT   fires an event (click, change, submit), one a second, in the order given, each as soon
             as the program listens for it. It carries the VALUE given for that path. For a form
             give all its values: 'ID/form={"title": "Dune"}' ID/form!submit. For a table edit:
             'ID/table={"key": "a", "column": "price", "value": 3}' ID/table!edit.

It shows what was sent, not how it looks. With nothing drawn it says so and exits with code 1.
"""

import asyncio
import json
import sys

import websockets
from nustd.ui.core import Frame
from nustd.ui.core.protocol import decode, encode

SLOT = "s1"
UI = ("shell", "ui", SLOT)


class Tab:
    def __init__(self, ws, given, events):
        self.ws, self.given, self.events = ws, given, events
        self.nodes, self.watched, self.run = {}, set(), ""
        self.problem = ""

    async def send(self, op, ref, payload, id=None):
        await self.ws.send(encode(Frame(op, ref=ref, payload=payload, id=id)))

    async def listen(self, plane):
        opened = False
        async for raw in self.ws:
            f = decode(raw)
            if f.op == "watch" and f.ref == ("shell",) and not opened:
                opened = True
                slot = {"slot": SLOT, "plane": plane, "params": {}, "viewer": ""}
                await self.send("notify", ("shell",), {"event": "slots.open", "slots": [slot]})
            await self.hear(f)

    async def fire(self):
        while self.events:
            path, event = self.events[0]
            if not {(path, event), (path, "*")} & self.watched:
                await asyncio.sleep(0.1)
                continue
            self.events.pop(0)
            said = {"event": event}
            if path in self.given:
                sent = self.given[path]
                if event == "submit":
                    said["values"] = sent
                elif isinstance(sent, dict):
                    said.update(sent)
                else:
                    said["value"] = sent
            await self.send("notify", (*UI, self.run, *path.split("/")), said)
            await asyncio.sleep(1)

    async def hear(self, f):
        if f.ref == ("shell", "slots", SLOT) and isinstance(f.payload, dict):
            self.run = f.payload.get("run") or self.run
            if f.payload.get("reason"):
                self.problem = f"{f.payload['reason']} {f.payload.get('error') or ''}".strip()
        if f.ref[:3] != UI:
            return
        at = f.ref[4:]  # past the run's id
        path = "/".join(at)
        if f.op == "watch":
            self.watched.add((path, f.payload["event"]))
        elif f.op == "unwatch":
            self.watched.discard((path, f.payload["event"]))
        elif f.op == "read":
            drawn = self.nodes.get(at, ("", {}))[1].get("value")
            await self.send("read", f.ref, self.given.get(path, drawn), f.id)
        elif f.op == "remove":
            self.nodes = {p: v for p, v in self.nodes.items() if p[: len(at)] != at}
        else:
            for i, (_, kind, props) in enumerate(f.chain):
                if i >= 4 and kind:
                    self.nodes.setdefault(f.ref[4 : i + 1], (kind, dict(props)))
            held = self.nodes.get(at, ("", {}))[1]
            if f.op == "write":
                held.update(f.payload if isinstance(f.payload, dict) else {"value": f.payload})
            elif f.op in ("hide", "display"):
                held["hidden"] = f.op == "hide"
            elif f.op != "init":
                print("frame", f.op, path, json.dumps(f.payload, default=str)[:400])


async def look(at, plane, seconds, given, events):
    async with websockets.connect(f"ws://{at}/ws", max_size=None) as ws:
        tab = Tab(ws, given, events)
        firing = asyncio.create_task(tab.fire())
        try:
            await asyncio.wait_for(tab.listen(plane), seconds)
        except asyncio.TimeoutError:
            pass
        firing.cancel()
    drawn = {p: v for p, v in tab.nodes.items() if v[0] != "Plane"}
    for path, (kind, held) in drawn.items():
        print("/".join(path), kind, json.dumps(held, default=str)[:400])
    if events:
        print("not fired, nothing listens for the first of:", *(f"{p}!{e}" for p, e in events))
    if tab.problem or not drawn:
        sys.exit(f"no drawing: {tab.problem or 'no cell drew, see spacectl.py status'}")


def value(text):
    try:
        return json.loads(text)
    except ValueError:
        return text


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    at, plane, *rest = sys.argv[1:]
    seconds = float(rest.pop(0)) if rest and rest[0].replace(".", "", 1).isdigit() else 8
    given = {p: value(v) for p, _, v in (a.partition("=") for a in rest if "=" in a)}
    events = [(p, e) for p, _, e in (a.partition("!") for a in rest if "=" not in a)]
    try:
        asyncio.run(look(at, plane.lstrip("@"), seconds, given, events))
    except (OSError, websockets.WebSocketException) as e:
        sys.exit(f"no space answers at {at}: {e}")

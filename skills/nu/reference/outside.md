# Outside

Open this when a program needs something nu does not have: your own Python, files, an http API, a model, an agent, another process. Install an extra as `nustd[http]`.

## Your own function

No extra. For turning values into a value: parsing, hashing, formatting.

```python run
import nu

@nu.host
def slug(title: str) -> str:
    return title.lower().replace(" ", "-")

def out():
    return nu.ForEachDo(["Hello World", "Second Post"], lambda title: nu.print(slug(title)))
```

- It gets plain values, never Refs or terms, and runs again each time its term is evaluated. Hold a result you use twice with `nu.let`.
- A value never written arrives as NULL, not `None`. Give it a `.fallback(...)` first.
- A `None` it returns is a value, so `.fallback(...)` lets it through. Return a real default instead.
- Its result has no type: `nu.Str(slug(x)).upper()`.
- An `async def` works, under `nu.arun` only.
- Keep it at module level, so it can travel to a worker.
- It counts as a read. For something that changes the world, use a service.

## Your own client

No extra. Declare each method by its effect: `QueryRef` reads, `ActionRef` changes and yields, `CommandRef` changes and yields nothing. nu trusts the declaration.

```python run
import nu
from nustd import service

class Mailer:
    def __init__(self):
        self.sent = []

    def send(self, to, text):
        self.sent.append((to, text))
        return len(self.sent)

class Mail(nu.Service):
    send = service.ActionRef.method()

def out():
    return nu.With(
        service.bind(Mail, target=Mailer()),
        body=nu.print("sent", Mail.send(to="ada", text="hi")),
    )
```

Calls take keywords only. In a test, bind a fake as `target`.

When you only read from it, a host function can take the client by its Ref. `nu.Bind` builds it for the body, and enters and exits it if it is a context manager:

```python fragment
@nu.host
def how_many(mailer):
    return len(mailer.sent)

app = nu.Bind(Mailer, body=nu.print(how_many(nu.FabricRef(Mailer))))
```

## A command

No extra. For a script or a program you can't change. `StreamActionRef` is a method that changes something and yields as it goes, here the lines while they appear.

```python run
import asyncio
import sys

import nu
from nustd import service

class Commands:
    async def run(self, command):
        proc = await asyncio.create_subprocess_exec(
            *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
        )
        try:
            async for line in proc.stdout:
                yield line.decode().rstrip()
            if await proc.wait():
                raise RuntimeError(f"exit code {proc.returncode}")
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()

class Shell(nu.Service):
    run = service.StreamActionRef.method()

def out():
    lines = Shell.run(command=[sys.executable, "-u", "-c", "print('one'); print('two')"])
    return nu.With(
        service.bind(Shell, target=Commands()),
        body=nu.ForEachDo(lines, lambda line: nu.print("got", line)),
    )
```

The `finally` ends the process when the flow is cancelled, by a race or when the program stops. `-u` makes a Python script print at once.

## Files

No extra. Paths are relative to the mount and cannot leave it.

```python run
import nu
from nustd import fs, json

data = fs.FsRef("data")

def show(entry):
    path = nu.str(entry["path"])
    return nu.print(path, nu.Dict(json.loads(data.read_text(path)))["n"])

def out():
    return nu.With(
        fs.mount("./data", tag=data),
        body=data.write_text("a.json", json.dumps({"n": 1}))
        >> nu.ForEachDo(data.list(pattern="*.json"), show),
    )
```

`list` is a stream of dicts, and `path` in them is a `Path`: use `nu.str`. A missing file raises, unless you pass `read_text(path, default="")`.

## An http API

Extra `http`.

```python
import nu
from nustd import http

class GitHub(nu.Service):
    repo = http.GETRef.method("/repos/{owner}/{name}")
    issues = http.GETRef.method("/repos/{owner}/{name}/issues", per_page=5)

def out():
    repo = nu.Dict(GitHub.repo(owner="python", name="cpython"))
    return nu.With(
        http.bind(GitHub, base_url="https://api.github.com", timeout=10),
        body=nu.print(repo["stargazers_count"]),
    )
```

Names in the path are filled in. The rest goes to the query, or to the JSON body for `POSTRef`, `PUTRef` and `PATCHRef`. You get the parsed JSON, no status or headers. A reply that is not 2xx raises. Nothing retries by itself: wrap the call in `nu.Retry(..., max_attempts=3, delay=1)`.

## A language model

Extra `llm`. Any OpenAI-compatible endpoint: `llm.ollama(model=)`, `llm.openai(api_key=, model=)`, `llm.endpoint(url, api_key=, model=)`.

```python
import nu
from nustd import llm, os

model = llm.LLMRef()

def out():
    reply = nu.Dict(model.chat(prompt="One word: the colour of the sky?"))
    return nu.With(
        llm.openai(api_key=os.getenv("OPENAI_API_KEY"), model="gpt-4o-mini"),
        body=nu.print(reply["text"]),
    )
```

`messages=[...]` instead of `prompt` for a conversation. `chat_stream(...)` yields pieces of text. Run it with `nu.arun`. There is no retry here either.

## A coding agent

Extra `acp`. Claude Code, Codex, Gemini or OpenCode, with a session and tools. Needs the agent's login on the machine, Node for `claude`, and `nu.arun`.

```python
import nu
from nustd import acp

claude = acp.AgentRef("claude")

@nu.host
def text(items):
    said = [i for i in items if i.get("session_update") == "agent_message_chunk"]
    return "".join(i["content"].get("text", "") for i in said)

def out():
    return nu.With(
        acp.claude(claude, cwd="."),
        body=nu.let(
            lambda session: nu.print(text(nu.Collect(claude[session].prompt("What is in this folder?")))),
            session=nu.Dict(claude.new_session())["session_id"],
        ),
    )
```

By default every permission the agent asks for is refused. To let it act, bind with `permissions="allow_once"`. Keep the session id in a store to come back to it with `claude[id].resume()`.

## Another process

No extra. `mp` runs a body in a process on this machine, `threads` in a thread for blocking calls, `cluster` on Ray (extra `cluster`). All in `nustd.pool.pools`, with the same names.

```python
import nu
from nustd.pool.pools import mp

@nu.host
def heavy(n):
    return sum(i * i for i in range(n))

class Mem(nu.Shape):
    results = nu.DictRef.slot(int)

def out():
    work = nu.ForEachParAsync(
        [10, 100, 1000],
        lambda size: Mem.results[size].set(mp.teleport(lambda n: heavy(n), n=size)),
    )
    return nu.With(
        nu.Bind(dict),
        mp.pool(limit=2),
        body=Mem.results.init({}) >> work >> nu.print(Mem.results),
    )
```

- `teleport` waits for the value. `dispatch` returns a handle at once, for `mp.wait(handle)` or `mp.status(handle)`. An error in a dispatched run is only on its status.
- The body sees nothing that is bound here: no store, no scratch dict, no loop item (`LookupError: No binding for`). Pass values in by name, as `n=size` above, and write the result out here.
- Start it under `if __name__ == "__main__":`, or the workers fail to start with `CarrierGone`.
- State kept between runs is in [examples](examples.md#worker-processes).

"""Work on a nuspace space from a terminal, running or not. Tested with nuspace 0.9.1 and nuverse 0.4.0.

Run it with the python nuspace is installed in. SPACE is the directory holding .nuspace/.
PATH is a place in the space: /lab is a plane, /lab/counter a cell on it, /@<id> either one by id.

  spacectl.py SPACE tree [PATH]           the planes and cells below PATH, the whole space without it
  spacectl.py SPACE add-plane PATH [FILE] make a plane, print its id; FILE is a plane program of your own
  spacectl.py SPACE add-job PATH          make a plane that needs no tab and starts with the space
  spacectl.py SPACE add-cell PATH FILE    make a cell from a source file, print its id
  spacectl.py SPACE set-prog PATH FILE    replace a program; an open plane restarts just that cell
  spacectl.py SPACE prog PATH             print a program
  spacectl.py SPACE state PATH            what a cell or plane keeps, as JSON
  spacectl.py SPACE status PATH           its newest run: how it ended, error, output
  spacectl.py SPACE run PATH              ask for a run without a tab, print its id; drawing fails in it
  spacectl.py SPACE stop PATH             stop the runs asked for on PATH itself

A file that does not build is refused and nothing is stored. Any error is one line and exit code 1.
"""

import json
import re
import sys
from pathlib import Path

import nu
import nuspace
from nuspace.kernel import init
from nuspace.shapes import Space, State
from nuspace.space import local
from nuverse.plane import DocPlane


class Out(nu.Shape):
    v = nu.ObjectRef.slot()


def do(space, term):
    """Run term with the space's stores open; hand back what it set Out.v to, None if nothing."""
    got = {}
    nu.run_in_loop(local.open(space, body=term), nu.Context().bind(dict, got, Out))
    return got.get("v")


def read(space, query):
    """The value of query from one snapshot, None when nothing is stored there."""
    return do(space, Out.v.set(nu.Object(nuspace.atomic(query)).fallback(None)))


def checked(file):
    """The source in file, built and validated here: the store takes a broken one silently."""
    src = Path(file).read_text()
    built = nu.MSource(src).construct(scope={"plane": "p", "cell": "c"})
    nu.validate(nu.compile(nu.run(built)[0]))
    return src


def split(path):
    parent, _, name = path.rstrip("/").rpartition("/")
    return nuspace.Cell.from_path(parent or "/"), name


def tree(space, path="/", pad=""):
    def row(i):
        node = Space.nodes[nu.Str(i)]
        return nu.Dict.of(
            id=i,
            name=nuspace.cell.title(nuspace.Cell.from_id(nu.Str(i))),
            kind=node.kind,
            version=node.prog_version,
            classes=node.classes.fallback([]),
            fabrics=node.fabrics.fallback([]),
            system=node.system.fallback(False),
        )

    at = nuspace.Cell.from_path(path)
    if read(space, Space.nodes[at.id].kind) != "plane":
        raise ValueError(f"{path} is a cell, tree takes a plane")
    for r in read(space, nuspace.plane.children(at.id).iter().map(row).to_list()):
        if r["system"]:
            continue
        print(f"{pad}{r['name']}  {r['kind']} {r['id']} v{r['version']} classes={r['classes']} fabrics={r['fabrics']}")
        if r["kind"] == "plane":
            tree(space, "/@" + r["id"], pad + "  ")


def ended(row):
    if "exit" in row:
        return f"{row['exit']} {row.get('error', '')}".rstrip()
    return "running" if "started_at" in row else "pending, it starts when the space runs"


def status(space, path):
    """The newest run of the node or, for a cell, of its plane, and what each cell did in it."""
    at = nuspace.Cell.from_path(path)
    node, plane = read(space, nu.List.of(at.id, at.container))
    is_plane = read(space, Space.nodes[node].kind) == "plane"
    history = Space.run_indexes.history
    runs = []
    for home in [node] if is_plane else [node, plane]:
        runs += read(space, nu.If(history.contains(home), nu.list(history[home].ids.keys()), nu.Literal([])))
    if not runs:
        return print("never run")
    run = max(runs)  # run ids sort by time
    row = read(space, Space.runs[run].extract())
    cells = [c for c in read(space, Space.execs[run].cells.extract()).values() if is_plane or c["node"] == node]
    print("run", run, ended(row))
    lines(row)
    for c in cells:
        name = read(space, nuspace.cell.title(nuspace.Cell.from_id(c["node"])))
        print("cell", name, c["node"], f"v{c['version']}", ended(c))
        lines(c)
    if not is_plane and not cells and row["cell"][-1] != node:
        print("this cell has not started in it")


def lines(row):
    """Its last output, without the traceback frames inside nu and nuspace themselves."""
    kept, skip = [], True
    for _, stream, text in row.get("out", []):
        if stream == "stderr" and text.startswith("  File "):
            skip = bool(LIBRARY.search(text))
        elif stream != "stderr" or not text.startswith("    "):
            skip = False
        if not skip:
            kept.append(f"    {stream} {text}")
    print(*kept[-40:], sep="\n", end="\n" if kept else "")


def main(space, verb, path="/", file=None):
    cell = nuspace.Cell.from_path(path)
    if verb == "tree":
        tree(space, path)
    elif verb == "add-plane":
        parent, name = split(path)
        source = checked(file) if file else DocPlane.SOURCE
        made = nuspace.plane.add(parent.id, source, name=name, classes=["web"], id_into=Out.v)
        print(do(space, nuspace.atomic(made)))
    elif verb == "add-job":
        parent, name = split(path)
        made = nuspace.plane.add(parent.id, DocPlane.SOURCE, name=name, classes=[], id_into=Out.v)
        plane = do(space, nuspace.atomic(made))
        do(space, nuspace.atomic(init.boot(plane)))
        print(plane)
    elif verb == "add-cell":
        parent, name = split(path)
        made = nuspace.cell.add(parent.id, checked(file), name=name, classes=["web"], id_into=Out.v)
        print(do(space, nuspace.atomic(made)))
    elif verb == "set-prog":
        do(space, nuspace.atomic(nuspace.cell.set_prog(cell.id, checked(file))))
    elif verb == "prog":
        print(read(space, nu.str(cell.node().prog)))
    elif verb == "state":
        held = State.nodes[read(space, cell.id)]
        print(json.dumps(read(space, nu.If(held.exists(), held.extract(), nu.Literal({}))), indent=1, default=str))
    elif verb == "status":
        status(space, path)
    elif verb == "run":
        print(do(space, nuspace.atomic(nuspace.run.add(cell, by="agent", into=Out.v))))
    elif verb == "stop":
        live = read(space, nu.list(nuspace.run.live_of(cell.id)))
        for run in live:
            do(space, nuspace.atomic(nuspace.run.stop(run)))
        print("stopped", *live) if live else print("no live run of its own")


LIBRARY = re.compile(r"site-packages/(nu|nustd|nuspace|nuverse|virtuals)/")
ARGS = {"tree": (0, 1), "add-plane": (1, 2), "add-cell": (2,), "set-prog": (2,)}
VERBS = ("tree", "add-plane", "add-job", "add-cell", "set-prog", "prog", "state", "status", "run", "stop")

if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[2] not in VERBS:
        sys.exit(__doc__)
    if len(sys.argv) - 3 not in ARGS.get(sys.argv[2], (1,)):
        sys.exit("usage: " + next(line for line in map(str.strip, __doc__.splitlines()) if f" SPACE {sys.argv[2]} " in line))
    try:
        main(*sys.argv[1:])
    except Exception as e:
        sys.exit(f"{type(e).__name__}: {' '.join(str(e).split())}")

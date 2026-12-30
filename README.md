# skills

Skills that teach coding agents (Claude Code, Codex) to work with nu and nuspace. Every Python block in them is tested against the released packages.

| Skill | For |
| --- | --- |
| [nu](https://github.com/nustackdev/skills/blob/main/skills/nu/SKILL.md) | writing programs and apps in nu, a Python programming model, with nustd, its standard library |
| [nuspace](https://github.com/nustackdev/skills/blob/main/skills/nuspace/SKILL.md) | building in nuspace, your space for knowledge work: planes, cells, packages |

An agent reads `SKILL.md` first and opens the files in `reference/` when it needs them. The nuspace skill also has two scripts, to change a space and to see its pages from a terminal.

## Install

### Claude Code

```bash
claude plugin marketplace add nustackdev/skills
claude plugin install skills@nustack
```

This adds `/skills:nu` and `/skills:nuspace`. Claude also loads them by itself when a task fits. To try a checkout without installing it: `claude --plugin-dir path/to/skills`.

### Codex

```bash
codex plugin marketplace add nustackdev/skills
```

Then run `/plugins` in a session and pick `skills`. Codex loads a skill when a task fits, or when you name it: `$nu`, `$nuspace`.

Without the plugin, copy `skills/nu` and `skills/nuspace` into `~/.agents/skills`, or into `.agents/skills` in your repo.

### Python

`pip install nuskills` brings the same files, for tools that hand them to an agent. The package keeps its old name, since `skills` is taken on PyPI:

```python
import nuskills

nuskills.skills()  # ["nu", "nuspace"]
nuskills.read("nu")  # the text of its SKILL.md
nuskills.read("nu", "reference/flows.md")  # the text of another file
nuskills.path("nuspace")  # its directory
```

## Edit a skill

Edit the files in `skills/` by hand. They are the source, nothing is generated. Keep `SKILL.md` short, since it stays in the agent's context, and put details in `reference/`.

The words after the opening fence say how a Python block is checked:

| Fence | For | Check |
| --- | --- | --- |
| ```` ```python ```` | a whole program | loaded, built, validated |
| ```` ```python run ```` | a whole program that ends by itself | the same, then run, 10 seconds at most |
| ```` ```python fragment ```` | a piece of a program | only compiled |

- Any other word after `python` fails. Other languages are not checked.
- A whole program has an entry point `out`: a term, or a function that returns one.
- In `skills/nuspace` a program is a cell's program. It is stored in a space in memory and loaded from there, so `out` may take `plane` and `cell`. There is no tab, so don't mark a cell that draws as `run`.
- Blocks run in an empty temporary directory.

## Check

```bash
uv sync                                # once, Python 3.10
uv run pytest                          # everything
uv run pytest -k nu/reference/flows    # one file
uv run pytest -k flows.md:26           # one block, by the line of its fence
uv run ruff check
claude plugin validate .               # after a change to the manifests
```

The tests also check frontmatter, links, scripts and versions. All packages come from PyPI. CI runs the same tests on the latest releases, on every push and every night.

## Release

The skills have their own version, not tied to nu or nuspace. New plugin installs read `main`, so a push there is live for them at once.

1. Set `version` in `pyproject.toml`, `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`, then run `uv lock`.
2. Put the date in the changelog heading: `## X.Y.Z (YYYY-MM-DD)`.
3. Commit and push to `main`.
4. `git tag nuskills@X.Y.Z && git push origin nuskills@X.Y.Z`. CI publishes to PyPI and makes the GitHub release.

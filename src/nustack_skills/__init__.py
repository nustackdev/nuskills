"""nustack-skills: agent skills for nu and nuspace, as files.

A skill is a directory with a ``SKILL.md`` and the files it links to::

    import nustack_skills

    nustack_skills.skills()                             # ["nu", "nuspace"]
    nustack_skills.read("nu")                           # its SKILL.md
    nustack_skills.read("nu", "reference/flows.md")     # another file of it
    nustack_skills.path("nuspace")                      # its directory
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version
from pathlib import Path


try:
    __version__ = _version("nustack-skills")
except PackageNotFoundError:
    __version__ = "0.0.0+dev"
del _version, PackageNotFoundError


__all__ = ["__version__", "path", "read", "skills"]


# The wheel carries skills/ inside the package. In a checkout it is at the root of the repo.
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE / "skills" if (_HERE / "skills").is_dir() else _HERE.parents[1] / "skills"


def skills() -> list[str]:
    """The names of the skills, sorted."""
    return sorted(d.name for d in _ROOT.iterdir() if (d / "SKILL.md").is_file())


def path(skill: str) -> Path:
    """The directory of ``skill``, to copy or link where an agent looks for skills."""
    if skill not in skills():
        msg = f"no skill {skill!r}, there is: {', '.join(skills())}"
        raise KeyError(msg)
    return _ROOT / skill


def read(skill: str, file: str = "SKILL.md") -> str:
    """The text of one file of ``skill``.

    Args:
        skill: A name from :func:`skills`.
        file: The file, relative to the skill's directory.
    """
    return (path(skill) / file).read_text("utf-8")

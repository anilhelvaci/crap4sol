"""Module root discovery and grouping (spec §3, §6)."""

import os.path
from pathlib import Path

MARKER = "foundry.toml"


def module_root(file: Path, project_root: Path) -> Path:
    """Nearest ancestor dir of `file` (starting at its own dir) holding a `foundry.toml` file,
    never leaving the project root; fallback = project root."""
    root = project_root.resolve()
    d = file.resolve().parent
    while d.is_relative_to(root):
        if (d / MARKER).is_file():
            return d
        if d == root:
            break
        d = d.parent
    return root


def group_by_module(files: list[Path], project_root: Path) -> dict[Path, list[Path]]:
    """Files (resolved, deduped) grouped by module root; keys sorted, files sorted per group."""
    groups: dict[Path, set[Path]] = {}
    for f in files:
        groups.setdefault(module_root(f, project_root), set()).add(f.resolve())
    return {k: sorted(groups[k]) for k in sorted(groups)}


def module_relative(path: str, module_root: Path) -> str:
    """A source path (Slither's, or an LCOV SF) as a module-relative POSIX path; outside: unchanged."""
    p = Path(os.path.normpath(path))
    if p.is_absolute():
        root = Path(module_root)
        for candidate, base in ((p, root), (p.resolve(), root.resolve())):
            try:
                return candidate.relative_to(base).as_posix()
            except ValueError:
                pass
    return p.as_posix()

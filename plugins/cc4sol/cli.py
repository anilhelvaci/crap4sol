"""cc4sol's command: fail when a function's cyclomatic complexity is over the limit."""

import argparse
from pathlib import Path

from gatekit import cli, table
from gatekit.model import Callable

DEFAULT_MAX = 6

_HEADERS = ("Function", "Contract", "Kind", "CC", "Location")


def _limit(value: str) -> int:
    if not value.isdecimal() or int(value) < 1:
        raise argparse.ArgumentTypeError(f"not a whole number of 1 or more: {value!r}")
    return int(value)


def _parser() -> argparse.ArgumentParser:
    p = cli.make_parser("cc4sol", "Cyclomatic complexity limit for Foundry Solidity projects.")
    p.add_argument("--max", type=_limit, default=DEFAULT_MAX, metavar="N",
                   help=f"highest complexity that passes (default: {DEFAULT_MAX})")
    return p


def _breach(complexities: list[int], limit: int) -> str | None:
    over = [cc for cc in complexities if cc > limit]
    if not over:
        return None
    functions = "function" if len(over) == 1 else "functions"
    return f"Complexity limit exceeded: {len(over)} {functions} over {limit} (highest: {max(over)})"


def main(argv: list[str] | None = None, *, collect_callables: cli.CollectFn | None = None) -> int:
    def analyze(args: argparse.Namespace, modules: cli.Modules) -> cli.Report:
        collect = collect_callables or cli.collect_with_slither
        cwd = Path.cwd().resolve()
        found: list[tuple[Callable, str]] = []  # with its file, relative to cwd
        for module, files in modules.items():
            prefix = module.relative_to(cwd)
            found.extend((c, (prefix / c.file).as_posix()) for c in collect(module, files))
        found.sort(key=lambda f: (-f[0].cc, f[1], f[0].start_line))
        rows = [
            (c.signature, c.contract, c.kind.value, str(c.cc), f"{file}:{c.start_line}")
            for c, file in found
        ]
        return cli.Report(
            table.render(_HEADERS, rows, {"CC"}), _breach([c.cc for c, _ in found], args.max)
        )

    return cli.run(_parser(), argv, analyze)

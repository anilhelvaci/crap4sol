"""crap4sol's command (spec §4-§14); the shared flow is gatekit.cli."""

import argparse
from collections.abc import Callable as Fn
from functools import partial
from pathlib import Path

from crap4sol import forge, report
from crap4sol.coverage import attribute
from crap4sol.lcov import FileCoverage
from crap4sol.metrics import Metric
from gatekit import cli

BRANCH_MSG = "Branch coverage not implemented yet."

CoverageFn = Fn[[Path], dict[str, FileCoverage] | None]


def _parser() -> argparse.ArgumentParser:
    p = cli.make_parser("crap4sol", "CRAP quality gate for Foundry Solidity projects.")
    p.add_argument("--coverage", choices=("line", "branch"), default="line",
                   help="coverage measure (default: line)")
    p.add_argument("--clean", action="store_true",
                   help="run forge clean and forge build before forge coverage (wipes out/ and cache/)")
    return p


def main(
    argv: list[str] | None = None,
    *,
    run_coverage: CoverageFn | None = None,
    collect_callables: cli.CollectFn | None = None,
) -> int:
    def analyze(args: argparse.Namespace, modules: cli.Modules) -> cli.Report:
        """Per module: coverage, then callables; fail fast on the first error (spec §6, §7)."""
        coverage = run_coverage or partial(forge.run_coverage, clean=args.clean)
        collect = collect_callables or cli.collect_with_slither
        metrics: list[Metric] = []
        for module, files in modules.items():
            lcov = coverage(module)
            metrics.extend(attribute(c, lcov) for c in collect(module, files))
        return cli.Report(report.render(report.sort_metrics(metrics)), report.breach(metrics))

    return cli.run(
        _parser(), argv, analyze,
        reject=lambda args: BRANCH_MSG if args.coverage == "branch" else None,
    )

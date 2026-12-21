"""The command flow every plugin runs (spec §4, §5, §13): parse, select files, analyze per
module, print the report, exit 0-3."""

import argparse
import os
import sys
from collections.abc import Callable as Fn
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

from gatekit import selection
from gatekit.errors import (
    EXIT_ANALYSIS_FAILURE,
    EXIT_SUCCESS,
    EXIT_THRESHOLD_EXCEEDED,
    EXIT_USAGE,
    AnalysisError,
)
from gatekit.model import Callable
from gatekit.modules import group_by_module

EMPTY_MSG = "No Solidity files to analyze."


@dataclass(frozen=True)
class Report:
    text: str  # goes to stdout
    breach: str | None = None  # why the check fails (stderr, exit 2); None = it passes


Modules = dict[Path, list[Path]]  # module root -> its selected files
AnalyzeFn = Fn[[argparse.Namespace, Modules], Report]
CollectFn = Fn[[Path, list[Path]], list[Callable]]


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        """Usage errors exit 1 (spec §13), not argparse's default 2."""
        _err(self.format_usage().rstrip("\n"))
        _err(f"{self.prog}: error: {message}")
        sys.exit(EXIT_USAGE)

    def print_help(self, file=None) -> None:
        """argparse swallows help write errors; route stdout help through _emit so an
        undeliverable --help surfaces as _Unwritable."""
        if file is None:
            _emit(self.format_help())
        else:
            super().print_help(file)


def make_parser(prog: str, description: str) -> argparse.ArgumentParser:
    """A parser with the file selection arguments every plugin takes; add the plugin's own."""
    p = _Parser(prog=prog, description=description)
    p.add_argument("--changed", action="store_true",
                   help="analyze changed .sol files under src/ (git status)")
    p.add_argument("--base", metavar="REV",
                   help="with --changed, also files added/modified in REV...HEAD")
    p.add_argument("paths", nargs="*", metavar="path",
                   help="file to analyze, or directory whose src/ is scanned")
    return p


def _selection_error(args: argparse.Namespace) -> str | None:
    if args.changed and args.paths:
        return "--changed takes no paths"
    if args.base is not None and not args.changed:
        return "--base requires --changed"
    if args.base is not None and (not args.base or args.base.startswith("-")):
        return f"--base: invalid revision: {args.base!r}"
    return None


def _select(root: Path, args: argparse.Namespace) -> list[Path]:
    if args.changed:
        return selection.select_changed(root, args.base)
    if args.paths:
        return selection.select_paths(root, args.paths)
    return selection.select_default(root)


def collect_with_slither(module_root: Path, files: list[Path]) -> list[Callable]:
    # Imported lazily: Slither calls sys.stdout.isatty() at import, which crashes when
    # stdout is closed (`crap4sol >&-`); inside run()'s analysis try that is an exit 3.
    from gatekit.callables import collect_callables

    return collect_callables(module_root, files)


def _silence(stream) -> None:
    """Point the stream's fd at devnull so the interpreter's exit flush doesn't raise again
    (Python docs, signal module: note on SIGPIPE)."""
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):  # not backed by a real fd
        return
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, fd)
    finally:
        os.close(devnull)


class _Unwritable(Exception):
    """stdout could not take our output (closed fd, broken pipe, full disk)."""


def _emit(text: str) -> None:
    """Write to stdout and flush, so a write failure surfaces here rather than at exit."""
    if sys.stdout is None:  # fd 1 closed at startup (`crap4sol >&-`)
        raise _Unwritable("stdout is closed")
    try:
        sys.stdout.write(text)
        sys.stdout.flush()
    except (OSError, ValueError) as exc:  # ValueError: write to a closed file object
        _silence(sys.stdout)
        raise _Unwritable(str(exc)) from exc


class _Stderr:
    """stderr that never raises: a diagnostic that cannot be written must not change the
    exit code (e.g. `crap4sol 2>&1 | head -c0`)."""

    def write(self, text: str) -> int:
        if sys.stderr is None:  # fd 2 closed at startup (`crap4sol 2>&-`)
            return len(text)
        try:
            sys.stderr.write(text)
            sys.stderr.flush()
        except (OSError, ValueError):
            _silence(sys.stderr)
        return len(text)


def _err(message: str) -> None:
    _Stderr().write(f"{message}\n")


def run(
    parser: argparse.ArgumentParser,
    argv: list[str] | None,
    analyze: AnalyzeFn,
    reject: Fn[[argparse.Namespace], str | None] = lambda args: None,
) -> int:
    """Run a check and return its exit code. analyze is called only if files were selected;
    reject may refuse the parsed arguments with a message (exit 1)."""
    prog = parser.prog
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # --help (0) or usage error (1)
        return exc.code if isinstance(exc.code, int) else EXIT_USAGE
    except _Unwritable as exc:  # --help text not delivered: same rule as the report
        _err(f"{prog}: cannot write help: {exc}")
        return EXIT_ANALYSIS_FAILURE
    usage_error = _selection_error(args)
    if usage_error:
        _err(parser.format_usage().rstrip("\n"))
        _err(f"{prog}: error: {usage_error}")
        return EXIT_USAGE
    rejection = reject(args)
    if rejection:
        _err(rejection)
        return EXIT_USAGE

    if sys.stdout is None:  # report can never be delivered: don't run forge/Slither for it
        _err(f"{prog}: cannot write report: stdout is closed")
        return EXIT_ANALYSIS_FAILURE

    try:
        root = Path.cwd().resolve()
        files = _select(root, args)
        report = analyze(args, group_by_module(files, root)) if files else Report(EMPTY_MSG + "\n")
    except (AnalysisError, OSError) as exc:
        _err(f"{prog}: {exc}")
        return EXIT_ANALYSIS_FAILURE
    except Exception as exc:  # analyzer crash or unresolvable path: never exit 1 (usage)
        _err(f"{prog}: unexpected error: {type(exc).__name__}: {exc}")
        return EXIT_ANALYSIS_FAILURE

    try:
        _emit(report.text)
    except _Unwritable as exc:  # closed pipe, full disk: the output was not delivered
        _err(f"{prog}: cannot write report: {exc}")
        return EXIT_ANALYSIS_FAILURE

    if report.breach:
        _err(report.breach)
        return EXIT_THRESHOLD_EXCEEDED
    return EXIT_SUCCESS

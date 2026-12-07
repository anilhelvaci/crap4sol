"""T4.1-T4.5: CLI parsing, branch rejection, empty selection, orchestration, error mapping
(spec §4-§14).

API under test:
  crap4sol.cli.main(argv=None, *, run_coverage=None, collect_callables=None) -> int
    - project root = current working directory.
    - argv None -> sys.argv[1:].
    - returns the exit code (spec §13). A SystemExit carrying the code is also accepted
      by these tests (argparse --help), see `call()`.
    - run_coverage(module_root: Path) -> dict[str, FileCoverage] | None
        default: crap4sol.forge.run_coverage
    - collect_callables(module_root: Path, files: list[Path]) -> list[Callable]
        default: crap4sol.callables.collect_callables
    - table (report.render of report.sort_metrics) on stdout; warnings/errors on stderr.
"""

import os
from pathlib import Path

import pytest

from crap4sol.cli import main
from crap4sol.errors import AnalysisError
from crap4sol.lcov import FileCoverage
from crap4sol.metrics import Callable, Kind, Metric, crap
from crap4sol.report import render, sort_metrics

BRANCH_MSG = "Branch coverage not implemented yet."
EMPTY_MSG = "No Solidity files to analyze."


def call(argv, **kw) -> int:
    try:
        return main(argv, **kw)
    except SystemExit as e:  # argparse may exit directly
        return e.code if isinstance(e.code, int) else 1


class Recorder:
    """Fake adapters that log calls in order and return canned data per module root."""

    def __init__(self, reports=None, callables=None, cov_error=None, collect_error=None):
        self.reports = reports or {}
        self.callables = callables or {}
        self.cov_error = cov_error  # {module_root: exc}
        self.collect_error = collect_error
        self.log = []

    def run_coverage(self, module_root):
        root = Path(module_root).resolve()
        self.log.append(("coverage", root))
        if self.cov_error and root in self.cov_error:
            raise self.cov_error[root]
        return self.reports.get(root)

    def collect_callables(self, module_root, files):
        root = Path(module_root).resolve()
        self.log.append(("collect", root, sorted(Path(f).resolve() for f in files)))
        if self.collect_error and root in self.collect_error:
            raise self.collect_error[root]
        return self.callables.get(root, [])

    @property
    def kw(self):
        return {"run_coverage": self.run_coverage, "collect_callables": self.collect_callables}


def touch(p: Path, text="// SPDX-License-Identifier: MIT\n") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


@pytest.fixture
def project(tmp_path, monkeypatch):
    """Project root (cwd) that is itself a Foundry module with src/A.sol."""
    root = tmp_path / "proj"
    touch(root / "foundry.toml", "[profile.default]\n")
    touch(root / "src" / "A.sol")
    monkeypatch.chdir(root)
    return root.resolve()


@pytest.fixture
def empty_project(tmp_path, monkeypatch):
    root = tmp_path / "empty"
    touch(root / "foundry.toml", "[profile.default]\n")
    (root / "src").mkdir()
    monkeypatch.chdir(root)
    return root.resolve()


def fn(contract, sig, cc, file="src/A.sol", start=1, end=10, kind=Kind.FUNCTION):
    return Callable(contract, sig, kind, file, start, end, cc)


def cov(**lines):
    """FileCoverage from l<N>=hits keyword args."""
    return FileCoverage(lines={int(k[1:]): v for k, v in lines.items()})


# --- T4.1: argparse -------------------------------------------------------------------


def test_help_exits_zero(project):
    rec = Recorder()
    assert call(["--help"], **rec.kw) == 0


def test_help_prints_usage_to_stdout(project, capsys):
    call(["--help"], **Recorder().kw)
    assert "usage:" in capsys.readouterr().out.lower()


def test_help_runs_no_analysis(project):
    rec = Recorder()
    call(["--help"], **rec.kw)
    assert rec.log == []


def test_unknown_flag_exits_one(project):
    assert call(["--bogus"], **Recorder().kw) == 1


def test_unknown_flag_prints_usage_to_stderr(project, capsys):
    call(["--bogus"], **Recorder().kw)
    assert "usage:" in capsys.readouterr().err.lower()


def test_unknown_flag_runs_no_analysis(project):
    rec = Recorder()
    call(["--bogus"], **rec.kw)
    assert rec.log == []


def test_invalid_coverage_value_exits_one(project):
    assert call(["--coverage", "statement"], **Recorder().kw) == 1


def test_invalid_coverage_value_prints_usage_to_stderr(project, capsys):
    call(["--coverage", "statement"], **Recorder().kw)
    assert "usage:" in capsys.readouterr().err.lower()


def test_coverage_flag_without_value_exits_one(project):
    assert call(["--coverage"], **Recorder().kw) == 1


def test_changed_with_paths_is_usage_error(project, capsys):
    # spec §4 synopsis: --changed and <path...> are alternative forms
    rec = Recorder()
    assert call(["--changed", "src/A.sol"], **rec.kw) == 1
    assert "usage:" in capsys.readouterr().err.lower()
    assert rec.log == []


def test_coverage_line_is_accepted(project):
    rec = Recorder(callables={project: [fn("A", "f()", 1)]})
    assert call(["--coverage", "line"], **rec.kw) == 0
    assert ("coverage", project) in rec.log


def test_coverage_line_equals_form_is_accepted(project):
    rec = Recorder(callables={project: [fn("A", "f()", 1)]})
    assert call(["--coverage=line"], **rec.kw) == 0


def test_argv_none_reads_sys_argv(project, monkeypatch):
    monkeypatch.setattr("sys.argv", ["crap4sol", "--bogus"])
    assert call(None, **Recorder().kw) == 1


# --- T4.2: branch rejected in phase 1 -------------------------------------------------


def test_coverage_branch_exits_one(project):
    assert call(["--coverage", "branch"], **Recorder().kw) == 1


def test_coverage_branch_prints_not_implemented_to_stderr(project, capsys):
    call(["--coverage", "branch"], **Recorder().kw)
    out, err = capsys.readouterr()
    assert err.strip() == BRANCH_MSG
    assert out == ""


def test_coverage_branch_runs_no_analysis(project):
    rec = Recorder()
    call(["--coverage", "branch"], **rec.kw)
    assert rec.log == []


def test_coverage_branch_rejected_even_with_empty_selection(empty_project, capsys):
    assert call(["--coverage", "branch"], **Recorder().kw) == 1
    assert capsys.readouterr().err.strip() == BRANCH_MSG


# --- T4.3: empty selection ------------------------------------------------------------


def test_empty_selection_exits_zero(empty_project):
    assert call([], **Recorder().kw) == 0


def test_empty_selection_prints_message_to_stdout(empty_project, capsys):
    call([], **Recorder().kw)
    assert capsys.readouterr().out.strip() == EMPTY_MSG


def test_empty_selection_runs_no_analysis(empty_project):
    rec = Recorder()
    call([], **rec.kw)
    assert rec.log == []


def test_only_excluded_explicit_paths_is_empty_selection(project, capsys):
    touch(project / "src" / "A.t.sol")
    rec = Recorder()
    assert call(["src/A.t.sol"], **rec.kw) == 0
    assert capsys.readouterr().out.strip() == EMPTY_MSG
    assert rec.log == []


def test_nonexistent_explicit_path_warns_and_is_empty_selection(project, capsys):
    rec = Recorder()
    assert call(["src/Nope.sol"], **rec.kw) == 0
    out, err = capsys.readouterr()
    assert out.strip() == EMPTY_MSG
    assert "src/Nope.sol" in err
    assert rec.log == []


# --- T4.4: orchestration --------------------------------------------------------------


def test_default_selection_runs_coverage_then_collect_for_module(project):
    rec = Recorder(callables={project: [fn("A", "f()", 1)]})
    call([], **rec.kw)
    assert rec.log == [
        ("coverage", project),
        ("collect", project, [project / "src" / "A.sol"]),
    ]


def test_collect_receives_only_the_selected_files(project):
    touch(project / "src" / "B.sol")
    rec = Recorder()
    call(["src/B.sol"], **rec.kw)
    assert rec.log[-1] == ("collect", project, [project / "src" / "B.sol"])


@pytest.fixture
def two_modules(project):
    """project (root module, src/A.sol) + nested module pkg/ (pkg/src/B.sol)."""
    pkg = project / "pkg"
    touch(pkg / "foundry.toml", "[profile.default]\n")
    touch(pkg / "src" / "B.sol")
    return project, pkg.resolve()


def test_each_module_gets_one_coverage_and_one_collect(two_modules):
    root, pkg = two_modules
    rec = Recorder()
    call([".", "pkg"], **rec.kw)
    assert sorted(e for e in rec.log if e[0] == "coverage") == sorted(
        [("coverage", root), ("coverage", pkg)]
    )
    assert ("collect", root, [root / "src" / "A.sol"]) in rec.log
    assert ("collect", pkg, [pkg / "src" / "B.sol"]) in rec.log
    assert len(rec.log) == 4


def test_coverage_runs_before_collect_in_each_module(two_modules):
    rec = Recorder()
    call([".", "pkg"], **rec.kw)
    for mod in two_modules:
        steps = [e[0] for e in rec.log if e[1] == mod]
        assert steps == ["coverage", "collect"]


def test_report_merges_modules_sorted_worst_first(two_modules, capsys):
    root, pkg = two_modules
    a = fn("A", "low()", 1, file="src/A.sol", start=1, end=3)
    b = fn("B", "high()", 2, file="src/B.sol", start=1, end=3)
    rec = Recorder(
        reports={root: {"src/A.sol": cov(l2=1)}, pkg: {"src/B.sol": cov(l2=0)}},
        callables={root: [a], pkg: [b]},
    )
    call([".", "pkg"], **rec.kw)
    expected = render(sort_metrics([Metric(a, 1.0, crap(1, 1.0)), Metric(b, 0.0, crap(2, 0.0))]))
    assert capsys.readouterr().out == expected


def test_coverage_is_attributed_per_module_report(two_modules, capsys):
    # same module-relative file key in both modules: each callable must use its own module's LCOV
    root, pkg = two_modules
    a = fn("A", "f()", 1, file="src/X.sol", start=1, end=3)
    b = fn("B", "g()", 1, file="src/X.sol", start=1, end=3)
    rec = Recorder(
        reports={root: {"src/X.sol": cov(l2=1)}, pkg: {"src/X.sol": cov(l2=0)}},
        callables={root: [a], pkg: [b]},
    )
    call([".", "pkg"], **rec.kw)
    expected = render(sort_metrics([Metric(a, 1.0, crap(1, 1.0)), Metric(b, 0.0, crap(1, 0.0))]))
    assert capsys.readouterr().out == expected


def test_partial_line_coverage_flows_into_crap(project, capsys):
    c = fn("A", "f()", 2, start=1, end=4)
    rec = Recorder(reports={project: {"src/A.sol": cov(l2=3, l3=0)}}, callables={project: [c]})
    call([], **rec.kw)
    assert capsys.readouterr().out == render([Metric(c, 0.5, crap(2, 0.5))])


def test_no_lcov_report_gives_na_rows_and_exit_zero(project, capsys):
    c = fn("A", "branchy()", 20)
    rec = Recorder(reports={project: None}, callables={project: [c]})
    assert call([], **rec.kw) == 0
    assert capsys.readouterr().out == render([Metric(c, None, None)])


def test_threshold_exceeded_exits_two(project):
    c = fn("A", "f()", 3, start=1, end=3)
    rec = Recorder(reports={project: {"src/A.sol": cov(l2=0)}}, callables={project: [c]})
    assert call([], **rec.kw) == 2


def test_threshold_exceeded_message_on_stderr(project, capsys):
    c = fn("A", "f()", 3, start=1, end=3)  # CRAP = 9 + 3 = 12.0
    rec = Recorder(reports={project: {"src/A.sol": cov(l2=0)}}, callables={project: [c]})
    call([], **rec.kw)
    out, err = capsys.readouterr()
    assert err.strip() == "CRAP threshold exceeded: 12.0 > 8.0"
    assert out == render([Metric(c, 0.0, 12.0)])


def test_crap_exactly_at_threshold_exits_zero(project, capsys):
    c = fn("A", "f()", 8, start=1, end=3)  # covered: CRAP = CC = 8.0
    rec = Recorder(reports={project: {"src/A.sol": cov(l2=1)}}, callables={project: [c]})
    assert call([], **rec.kw) == 0
    assert capsys.readouterr().err == ""


def test_threshold_uses_max_across_modules(two_modules):
    root, pkg = two_modules
    ok = fn("A", "f()", 1, file="src/A.sol", start=1, end=3)
    bad = fn("B", "g()", 3, file="src/B.sol", start=1, end=3)
    rec = Recorder(
        reports={root: {"src/A.sol": cov(l2=1)}, pkg: {"src/B.sol": cov(l2=0)}},
        callables={root: [ok], pkg: [bad]},
    )
    assert call([".", "pkg"], **rec.kw) == 2


def test_no_callables_prints_header_only_table_exit_zero(project, capsys):
    rec = Recorder(callables={project: []})
    assert call([], **rec.kw) == 0
    assert capsys.readouterr().out == render([])


# --- T4.5: error mapping --------------------------------------------------------------


def test_coverage_analysis_error_exits_three(project):
    rec = Recorder(cov_error={project: AnalysisError("forge coverage failed: boom")})
    assert call([], **rec.kw) == 3


def test_coverage_analysis_error_message_on_stderr_no_table(project, capsys):
    rec = Recorder(cov_error={project: AnalysisError("forge coverage failed: boom")})
    call([], **rec.kw)
    out, err = capsys.readouterr()
    assert "forge coverage failed: boom" in err
    assert out == ""


def test_coverage_failure_skips_collect(project):
    # fail fast (spec §7, §14): no Slither run after forge failed
    rec = Recorder(cov_error={project: AnalysisError("boom")})
    call([], **rec.kw)
    assert [e[0] for e in rec.log] == ["coverage"]


def test_failure_in_first_module_stops_other_modules(two_modules):
    root, pkg = two_modules
    rec = Recorder(cov_error={root: AnalysisError("boom"), pkg: AnalysisError("boom")})
    assert call([".", "pkg"], **rec.kw) == 3
    assert len(rec.log) == 1


def test_collect_analysis_error_exits_three(project, capsys):
    rec = Recorder(collect_error={project: AnalysisError("Slither failed for module x")})
    assert call([], **rec.kw) == 3
    out, err = capsys.readouterr()
    assert "Slither failed for module x" in err
    assert out == ""


def test_oserror_exits_three(project, capsys):
    rec = Recorder(collect_error={project: PermissionError(13, "Permission denied", "src/A.sol")})
    assert call([], **rec.kw) == 3
    out, err = capsys.readouterr()
    assert "Permission denied" in err
    assert out == ""


def test_analysis_error_beats_threshold(two_modules, capsys):
    # a failure anywhere is exit 3 even if an earlier module already exceeded the threshold
    root, pkg = two_modules
    bad = fn("A", "f()", 3, file="src/A.sol", start=1, end=3)
    rec = Recorder(
        reports={root: {"src/A.sol": cov(l2=0)}},
        callables={root: [bad]},
        cov_error={pkg: AnalysisError("boom")},
    )
    assert call([".", "pkg"], **rec.kw) == 3
    assert "CRAP threshold exceeded" not in capsys.readouterr().err


def test_changed_outside_git_repo_exits_three(project, capsys, monkeypatch):
    # git status fails -> AnalysisError from selection -> exit 3, no traceback
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(project.parent))
    rec = Recorder()
    assert call(["--changed"], **rec.kw) == 3
    err = capsys.readouterr().err
    assert "git" in err
    assert "Traceback" not in err
    assert rec.log == []


# --- review follow-ups: exit codes without the call() helper, unexpected failures -------


def test_main_returns_one_for_bad_flag_without_raising(project):
    # console script does sys.exit(main()): main itself must return the code
    assert main(["--bogus"], **Recorder().kw) == 1


def test_main_returns_zero_for_help_without_raising(project):
    assert main(["--help"], **Recorder().kw) == 0


def test_explicit_symlink_loop_path_exits_three(project, capsys):
    # unreadable source path (spec §14): Path.resolve raises RuntimeError on py3.12
    (project / "src" / "Loop.sol").symlink_to("Loop.sol")
    rec = Recorder()
    assert call(["src/Loop.sol"], **rec.kw) == 3
    out, err = capsys.readouterr()
    assert "Loop.sol" in err
    assert "Traceback" not in err
    assert out == ""
    assert rec.log == []


def test_unexpected_collector_exception_exits_three(project, capsys):
    # an analyzer crash (e.g. IndexError on odd Slither source mapping) is an analysis failure,
    # never exit 1 (which means usage error)
    rec = Recorder(collect_error={project: IndexError("list index out of range")})
    assert call([], **rec.kw) == 3
    out, err = capsys.readouterr()
    assert "list index out of range" in err
    assert out == ""


def test_unexpected_coverage_exception_exits_three(project, capsys):
    rec = Recorder(cov_error={project: RuntimeError("weird forge state")})
    assert call([], **rec.kw) == 3
    out, err = capsys.readouterr()
    assert "weird forge state" in err
    assert out == ""


def test_unexpected_exception_still_fails_fast(two_modules):
    root, pkg = two_modules
    rec = Recorder(cov_error={root: RuntimeError("x"), pkg: RuntimeError("x")})
    call([".", "pkg"], **rec.kw)
    assert len(rec.log) == 1


# --- review follow-ups 2 ---------------------------------------------------------------


def test_deleted_cwd_exits_three(tmp_path, monkeypatch, capsys):
    # cwd removed under us: Path.cwd() raises FileNotFoundError -> I/O failure, not a traceback
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()
    rec = Recorder()
    assert call([], **rec.kw) == 3
    out, err = capsys.readouterr()
    assert err.startswith("crap4sol: ")
    assert "unexpected error" not in err  # an I/O failure, not an internal crash
    assert out == ""
    assert rec.log == []


def test_selection_runtime_error_exits_three(project, monkeypatch, capsys):
    # deterministic stand-in for py3.12's Path.resolve RuntimeError on a symlink loop
    def boom(root, paths):
        raise RuntimeError("Symlink loop from 'src/Loop.sol'")

    monkeypatch.setattr("crap4sol.selection.select_paths", boom)
    rec = Recorder()
    assert call(["src/Loop.sol"], **rec.kw) == 3
    out, err = capsys.readouterr()
    assert "Symlink loop from 'src/Loop.sol'" in err
    assert out == ""
    assert rec.log == []


def test_failure_in_second_module_prints_no_table(two_modules, capsys):
    # first module analyzed fine, second fails: no partial report
    root, pkg = two_modules
    ok = fn("A", "f()", 1, file="src/A.sol", start=1, end=3)
    rec = Recorder(
        reports={root: {"src/A.sol": cov(l2=1)}},
        callables={root: [ok]},
        cov_error={pkg: AnalysisError("forge coverage failed in pkg")},
    )
    assert call([".", "pkg"], **rec.kw) == 3
    # module order is sorted: root analyzed fully before pkg failed
    assert rec.log == [
        ("coverage", root),
        ("collect", root, [root / "src" / "A.sol"]),
        ("coverage", pkg),
    ]
    out, err = capsys.readouterr()
    assert out == ""
    assert "forge coverage failed in pkg" in err


# --- review follow-ups 3: failures while reporting ---------------------------------------


def test_render_crash_exits_three(project, monkeypatch, capsys):
    def boom(metrics):
        raise ValueError("bad cell")

    monkeypatch.setattr("crap4sol.report.render", boom)
    rec = Recorder(callables={project: [fn("A", "f()", 1)]})
    assert call([], **rec.kw) == 3
    out, err = capsys.readouterr()
    assert "bad cell" in err
    assert "Traceback" not in err
    assert out == ""


class _BrokenStdout:
    """stdout whose reader went away (`crap4sol | head -c0`)."""

    def write(self, s):
        raise BrokenPipeError(32, "Broken pipe")

    def flush(self):
        raise BrokenPipeError(32, "Broken pipe")


def test_broken_pipe_on_stdout_exits_three(project, monkeypatch, capsys):
    rec = Recorder(callables={project: [fn("A", "f()", 1)]})
    monkeypatch.setattr("sys.stdout", _BrokenStdout())
    assert call([], **rec.kw) == 3
    assert "cannot write report" in capsys.readouterr().err


def test_broken_pipe_beats_threshold_exit(project, monkeypatch):
    # report could not be written: analysis output failed, exit 3 not 2
    c = fn("A", "f()", 3, start=1, end=3)
    rec = Recorder(reports={project: {"src/A.sol": cov(l2=0)}}, callables={project: [c]})
    monkeypatch.setattr("sys.stdout", _BrokenStdout())
    assert call([], **rec.kw) == 3


# --- review round 4: broken-pipe handling scoped to report output ----------------------


def test_adapter_broken_pipe_is_not_reported_as_report_write_failure(project, capsys):
    # a BrokenPipe from forge/Slither plumbing is an analysis failure, not "cannot write report"
    rec = Recorder(collect_error={project: BrokenPipeError(32, "Broken pipe from slither")})
    assert call([], **rec.kw) == 3
    err = capsys.readouterr().err
    assert "Broken pipe from slither" in err
    assert "cannot write report" not in err


class _BrokenStderr(_BrokenStdout):
    """stderr on a pipe whose reader went away (`crap4sol 2>&1 | head -c0`)."""


def test_broken_stderr_on_analysis_error_still_exits_three(project, monkeypatch):
    rec = Recorder(cov_error={project: AnalysisError("boom")})
    monkeypatch.setattr("sys.stderr", _BrokenStderr())
    assert call([], **rec.kw) == 3


def test_broken_stderr_on_threshold_still_exits_two(project, monkeypatch):
    c = fn("A", "f()", 3, start=1, end=3)
    rec = Recorder(reports={project: {"src/A.sol": cov(l2=0)}}, callables={project: [c]})
    monkeypatch.setattr("sys.stderr", _BrokenStderr())
    assert call([], **rec.kw) == 2


def test_broken_stdout_and_stderr_exits_three(project, monkeypatch):
    rec = Recorder(callables={project: [fn("A", "f()", 1)]})
    monkeypatch.setattr("sys.stdout", _BrokenStdout())
    monkeypatch.setattr("sys.stderr", _BrokenStderr())
    assert call([], **rec.kw) == 3


# --- review round 5: closed fds (sys.stdout / sys.stderr is None) ----------------------


def test_stdout_none_exits_three(project, monkeypatch):
    # `crap4sol >&-`: Python sets sys.stdout to None
    rec = Recorder(callables={project: [fn("A", "f()", 1)]})
    monkeypatch.setattr("sys.stdout", None)
    assert call([], **rec.kw) == 3


def test_stdout_none_empty_selection_exits_three(empty_project, monkeypatch):
    monkeypatch.setattr("sys.stdout", None)
    assert call([], **Recorder().kw) == 3


def test_stderr_none_analysis_error_exits_three(project, monkeypatch):
    # `crap4sol 2>&-`
    rec = Recorder(cov_error={project: AnalysisError("boom")})
    monkeypatch.setattr("sys.stderr", None)
    assert call([], **rec.kw) == 3


def test_stderr_none_threshold_exits_two(project, monkeypatch):
    c = fn("A", "f()", 3, start=1, end=3)
    rec = Recorder(reports={project: {"src/A.sol": cov(l2=0)}}, callables={project: [c]})
    monkeypatch.setattr("sys.stderr", None)
    assert call([], **rec.kw) == 2


@pytest.mark.parametrize(
    "argv", [["--bogus"], ["--changed", "src/A.sol"], ["--coverage", "branch"]]
)
def test_usage_error_with_broken_stderr_exits_one(project, monkeypatch, argv):
    monkeypatch.setattr("sys.stderr", _BrokenStderr())
    assert call(argv, **Recorder().kw) == 1


@pytest.mark.parametrize(
    "argv", [["--bogus"], ["--changed", "src/A.sol"], ["--coverage", "branch"]]
)
def test_usage_error_with_stderr_none_exits_one(project, monkeypatch, argv):
    monkeypatch.setattr("sys.stderr", None)
    assert call(argv, **Recorder().kw) == 1


def test_help_with_broken_stdout_exits_three(project, monkeypatch):
    # help text could not be delivered: same rule as the report (stdout not writable -> 3)
    monkeypatch.setattr("sys.stdout", _BrokenStdout())
    assert call(["--help"], **Recorder().kw) == 3


# --- issue #8: --base, --clean, private out/ and cache/ ---------------------------------

_ARTIFACT_KEYS = (
    "FOUNDRY_OUT",
    "FOUNDRY_CACHE_PATH",
    "FOUNDRY_BUILD_INFO_PATH",
    "FOUNDRY_TEST_FAILURES_FILE",
    "FOUNDRY_FUZZ_FAILURE_PERSIST_DIR",
    "FOUNDRY_INVARIANT_FAILURE_PERSIST_DIR",
)


def test_base_without_changed_is_usage_error(project, capsys):
    rec = Recorder()
    assert call(["--base", "main"], **rec.kw) == 1
    err = capsys.readouterr().err
    assert "usage:" in err.lower()
    assert "--base requires --changed" in err
    assert rec.log == []


def test_base_without_value_is_usage_error(project):
    assert call(["--changed", "--base"], **Recorder().kw) == 1


@pytest.mark.parametrize("rev", ["", "-x", "--output=/tmp/x"])
def test_base_empty_or_option_like_is_usage_error(project, capsys, rev):
    rec = Recorder()
    assert call(["--changed", f"--base={rev}"], **rec.kw) == 1
    assert "--base: invalid revision" in capsys.readouterr().err
    assert rec.log == []


def test_changed_base_with_paths_is_usage_error(project):
    assert call(["--changed", "--base", "main", "src/A.sol"], **Recorder().kw) == 1


def test_changed_base_passes_rev_to_selection(project, monkeypatch):
    seen = []

    def fake_select(root, base=None):
        seen.append((root, base))
        return [project / "src" / "A.sol"]

    monkeypatch.setattr("crap4sol.selection.select_changed", fake_select)
    rec = Recorder()
    assert call(["--changed", "--base", "origin/main"], **rec.kw) == 0
    assert seen == [(project, "origin/main")]
    assert ("coverage", project) in rec.log


def test_changed_without_base_passes_none(project, monkeypatch):
    seen = []
    monkeypatch.setattr(
        "crap4sol.selection.select_changed", lambda root, base=None: seen.append(base) or []
    )
    assert call(["--changed"], **Recorder().kw) == 0
    assert seen == [None]


def test_bad_base_rev_exits_three(project, capsys):
    import subprocess

    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    assert call(["--changed", "--base", "no-such-rev"], **Recorder().kw) == 3
    err = capsys.readouterr().err
    assert "--base no-such-rev" in err


class EnvRecorder(Recorder):
    """Records the forge artifact env each adapter saw."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.env = []

    def _snap(self, step):
        self.env.append((step, {k: os.environ.get(k) for k in _ARTIFACT_KEYS}))

    def run_coverage(self, module_root):
        self._snap("coverage")
        return super().run_coverage(module_root)

    def collect_callables(self, module_root, files):
        self._snap("collect")
        return super().collect_callables(module_root, files)


@pytest.fixture
def no_artifact_env(monkeypatch):
    for key in _ARTIFACT_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_default_run_builds_into_private_temp_dir(project, no_artifact_env):
    rec = EnvRecorder()
    assert call([], **rec.kw) == 0
    (_, cov_env), (_, col_env) = rec.env
    out = Path(cov_env["FOUNDRY_OUT"])
    assert out.is_absolute() and not out.is_relative_to(project)
    assert not Path(cov_env["FOUNDRY_CACHE_PATH"]).is_relative_to(project)
    # Slither's compile follows the same private dirs as forge coverage
    assert col_env == cov_env
    assert not out.parent.exists()  # removed after the module
    assert all(k not in os.environ for k in _ARTIFACT_KEYS)


def test_each_module_gets_its_own_private_dir(two_modules, no_artifact_env):
    rec = EnvRecorder()
    call([".", "pkg"], **rec.kw)
    outs = {env["FOUNDRY_OUT"] for step, env in rec.env if step == "coverage"}
    assert len(outs) == 2


def test_clean_run_uses_project_out_and_cache(project, no_artifact_env):
    rec = EnvRecorder()
    assert call(["--clean"], **rec.kw) == 0
    assert all(v is None for _, env in rec.env for v in env.values())


def test_private_dir_removed_and_env_restored_on_analysis_error(project, monkeypatch):
    monkeypatch.setenv("FOUNDRY_OUT", "mine")
    rec = EnvRecorder(cov_error={project: AnalysisError("boom")})
    assert call([], **rec.kw) == 3
    assert not Path(rec.env[0][1]["FOUNDRY_OUT"]).parent.exists()
    assert os.environ["FOUNDRY_OUT"] == "mine"


def test_default_coverage_adapter_gets_clean_flag(project, monkeypatch):
    seen = []
    monkeypatch.setattr(
        "crap4sol.forge.run_coverage", lambda root, *, clean=False: seen.append(clean)
    )
    rec = Recorder()
    call([], collect_callables=rec.collect_callables)
    call(["--clean"], collect_callables=rec.collect_callables)
    assert seen == [False, True]


def test_help_documents_base_and_clean(project, capsys):
    call(["--help"])
    out = capsys.readouterr().out
    assert "--base" in out and "--clean" in out

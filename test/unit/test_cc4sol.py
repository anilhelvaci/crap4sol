"""cc4sol: fails when a function's cyclomatic complexity is over the limit."""

import pytest

from cc4sol.cli import main
from gatekit.errors import AnalysisError
from gatekit.model import Callable, Kind


def fn(signature, cc, contract="A", start=1, file="src/A.sol"):
    return Callable(contract, signature, Kind.FUNCTION, file, start, start + 5, cc)


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "foundry.toml").write_text("[profile.default]\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "A.sol").write_text("// x\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def check(argv, *callables):
    return main(argv, collect_callables=lambda module, files: list(callables))


def test_at_default_limit_of_six_passes(project, capsys):
    assert check([], fn("f()", 6)) == 0
    assert capsys.readouterr().err == ""


def test_over_default_limit_exits_two(project):
    assert check([], fn("f()", 7)) == 2


def test_failure_message_counts_functions_and_names_highest(project, capsys):
    check([], fn("f()", 7), fn("g()", 11), fn("h()", 6))
    assert capsys.readouterr().err == "Complexity limit exceeded: 2 functions over 6 (highest: 11)\n"


def test_failure_message_singular(project, capsys):
    check([], fn("f()", 7))
    assert capsys.readouterr().err == "Complexity limit exceeded: 1 function over 6 (highest: 7)\n"


def test_max_changes_the_limit(project):
    assert check(["--max", "7"], fn("f()", 7)) == 0
    assert check(["--max", "3"], fn("f()", 4)) == 2


@pytest.mark.parametrize("value", ["0", "-1", "six", "6.5", ""])
def test_max_must_be_a_positive_integer(project, capsys, value):
    assert check([f"--max={value}"], fn("f()", 1)) == 1
    assert "--max" in capsys.readouterr().err


def test_table_is_worst_first_with_location(project, capsys):
    check([], fn("low()", 1), fn("b()", 9, start=30), fn("a()", 9, start=20))
    lines = [line.split() for line in capsys.readouterr().out.splitlines()]
    assert lines[0] == ["Function", "Contract", "Kind", "CC", "Location"]
    assert lines[2:] == [
        ["a()", "A", "function", "9", "src/A.sol:20"],
        ["b()", "A", "function", "9", "src/A.sol:30"],
        ["low()", "A", "function", "1", "src/A.sol:1"],
    ]


def test_nested_module_location_is_relative_to_where_the_command_runs(project, capsys):
    (project / "pkg" / "src").mkdir(parents=True)
    (project / "pkg" / "foundry.toml").write_text("[profile.default]\n")
    (project / "pkg" / "src" / "A.sol").write_text("// x\n")
    assert check(["pkg"], fn("f()", 1)) == 0
    assert "pkg/src/A.sol:1" in capsys.readouterr().out


def test_empty_selection_passes_without_analyzing(project, capsys):
    (project / "src" / "A.sol").unlink()
    assert check([], fn("f()", 99)) == 0
    assert capsys.readouterr().out == "No Solidity files to analyze.\n"


def test_analysis_failure_exits_three_and_names_the_command(project, capsys):
    def fail(module, files):
        raise AnalysisError("boom")

    assert main([], collect_callables=fail) == 3
    assert capsys.readouterr().err == "cc4sol: boom\n"


def test_never_runs_forge_coverage(project, monkeypatch):
    monkeypatch.setattr("crap4sol.forge.run_coverage", lambda *a, **k: pytest.fail("ran coverage"))
    assert check([], fn("f()", 1)) == 0

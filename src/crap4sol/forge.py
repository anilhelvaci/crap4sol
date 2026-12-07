"""Forge coverage runner (spec §7)."""

import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from crap4sol.errors import AnalysisError
from crap4sol.lcov import FileCoverage, load_lcov, normalize_report

Runner = Callable[[Sequence[str], Path], subprocess.CompletedProcess]


def _subprocess_runner(argv: Sequence[str], cwd: Path) -> subprocess.CompletedProcess:
    """Run argv in cwd, capturing output so forge's chatter never reaches our stdout."""
    return subprocess.run(list(argv), cwd=cwd, capture_output=True, check=False)


def _text(out: str | bytes | None) -> str:
    if isinstance(out, bytes):
        return out.decode("utf-8", errors="replace")
    return out or ""


def _run_step(argv: Sequence[str], root: Path, runner: Runner) -> None:
    """Run one forge step in root; AnalysisError naming the step on failure."""
    step = " ".join(argv[:2])
    try:
        proc = runner(argv, root)
    except OSError as exc:
        raise AnalysisError(f"{step} failed in {root}: {exc}") from exc
    if proc.returncode != 0:
        # forge reports failing tests on stdout; stderr may hold only compiler noise
        out = (_text(proc.stderr).strip(), _text(proc.stdout).strip())
        err = "\n".join(part for part in out if part)
        raise AnalysisError(f"{step} failed in {root} (exit {proc.returncode}): {err}")


# forge config keys (env-overridable) for everything forge writes under out/ and cache/,
# relative to the private dir; Slither's own `forge build` inherits them too
_ARTIFACT_ENV = {
    "FOUNDRY_OUT": "out",
    "FOUNDRY_BUILD_INFO_PATH": os.path.join("out", "build-info"),
    "FOUNDRY_CACHE_PATH": "cache",
    "FOUNDRY_TEST_FAILURES_FILE": os.path.join("cache", "test-failures"),
    "FOUNDRY_FUZZ_FAILURE_PERSIST_DIR": os.path.join("cache", "fuzz"),
    "FOUNDRY_INVARIANT_FAILURE_PERSIST_DIR": os.path.join("cache", "invariant"),
}


@contextmanager
def private_artifacts() -> Iterator[Path]:
    """For the duration, point forge's artifacts, cache and failure records at a fresh temp
    dir (via env, so Slither's compile follows too): the caller's out/ and cache/ stay
    untouched and no stale artifact can leak into the build (issue #8)."""
    saved = {key: os.environ.get(key) for key in _ARTIFACT_ENV}
    with tempfile.TemporaryDirectory(prefix="crap4sol-") as tmp:
        for key, rel in _ARTIFACT_ENV.items():
            os.environ[key] = os.path.join(tmp, rel)
        try:
            yield Path(tmp)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def run_coverage(
    module_root: Path, runner: Runner | None = None, *, clean: bool = False
) -> dict[str, FileCoverage] | None:
    """Run `forge build`, then `forge coverage` in module_root (preceded by `forge clean` if
    clean) and return the LCOV report keyed by module-relative SF; None (with a stderr
    warning) if no report was produced."""
    # absolute so forge (run with cwd=root) writes the report where we read it
    root = Path(module_root).absolute()
    report_file = root / "lcov.info"
    try:
        report_file.unlink(missing_ok=True)
    except OSError as exc:
        raise AnalysisError(f"{report_file}: cannot delete stale LCOV: {exc}") from exc

    # build first so artifacts exist for tests that read them (issue #5); `forge clean` wipes
    # the shared out/ and cache/, so only on request (issue #8)
    coverage_argv = ["forge", "coverage", "--report", "lcov", "--report-file", str(report_file)]
    steps = [["forge", "build"], coverage_argv]
    if clean:
        steps.insert(0, ["forge", "clean"])
    for argv in steps:
        _run_step(argv, root, runner or _subprocess_runner)

    report = load_lcov(report_file)
    if not report:  # missing, empty, or no SF records
        print(
            f"Warning: {os.fspath(report_file)} missing or empty after forge coverage in "
            f"{root}; coverage N/A for this module",
            file=sys.stderr,
        )
        return None
    return normalize_report(report, root)

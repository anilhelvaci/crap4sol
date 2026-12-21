"""cc4sol's installed command on the foundry-sample fixture, with real Slither."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent.parent / "fixtures" / "foundry-sample"
CC4SOL = Path(sys.executable).parent / "cc4sol"

pytestmark = pytest.mark.slither


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    root = tmp_path_factory.mktemp("cc") / "sample"
    shutil.copytree(FIXTURE, root)
    # a failing test: cc4sol must not care, it never runs tests
    (root / "test" / "Fail.t.sol").write_text(
        "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n"
        'contract FailTest { function test_fails() public pure { require(false, "boom"); } }\n'
    )
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "init"]):
        subprocess.run([*git, *args], cwd=root, check=True)
    base = root / "src" / "Base.sol"
    base.write_text(base.read_text() + "\n// touched\n")
    subprocess.run([*git, "commit", "-qam", "touch Base"], cwd=root, check=True)
    return root


def cc4sol(root, *args):
    return subprocess.run([CC4SOL, *args], cwd=root, capture_output=True, text=True)


def test_default_limit_passes_the_fixture(sample):
    p = cc4sol(sample)
    assert p.returncode == 0, p.stderr
    assert p.stdout.splitlines()[2].split()[:4] == ["classify(uint256)", "Vault", "function", "5"]
    assert not (sample / "lcov.info").exists()


def test_lower_limit_fails_the_fixture(sample):
    p = cc4sol(sample, "--max", "4")
    assert p.returncode == 2
    assert "Complexity limit exceeded: 1 function over 4 (highest: 5)" in p.stderr


def test_changed_base_scores_only_the_changed_file(sample):
    p = cc4sol(sample, "--changed", "--base", "HEAD~1", "--max", "4")
    assert p.returncode == 0, p.stderr
    assert "src/Base.sol:" in p.stdout
    assert "Vault" not in p.stdout

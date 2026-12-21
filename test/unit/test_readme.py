"""T4.7: README documents install, usage, exit codes, CC limitations, via-IR (plan.md M4)."""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
README = REPO / "plugins" / "crap4sol" / "README.md"


@pytest.fixture(scope="module")
def text():
    return README.read_text(encoding="utf-8") if README.is_file() else ""


@pytest.fixture(scope="module")
def root_text():
    return (REPO / "README.md").read_text(encoding="utf-8")


def test_readme_exists():
    assert README.is_file()


def test_readme_has_install_section(text):
    assert "## Install" in text


def test_readme_has_usage_section(text):
    assert "## Usage" in text


@pytest.mark.parametrize(
    "form",
    [
        "crap4sol --changed",
        "crap4sol --changed --base",
        "crap4sol --clean",
        "crap4sol --coverage",
        "crap4sol --help",
    ],
)
def test_readme_shows_cli_forms(text, form):
    assert form in text


def test_readme_has_exit_codes_section(text):
    assert "## Exit codes" in text


@pytest.mark.parametrize("code", ["0", "1", "2", "3"])
def test_readme_lists_each_exit_code(text, code):
    section = text.split("## Exit codes", 1)[1].split("\n## ", 1)[0]
    assert f"| {code} " in section or f"`{code}`" in section


def test_readme_states_threshold(text):
    assert "8.0" in text


def test_readme_states_branch_coverage_not_implemented(text):
    assert "Branch coverage not implemented yet." in text


def _section(text, heading):
    return text.split(heading, 1)[1].split("\n## ", 1)[0] if heading in text else ""


def test_readme_documents_cc_limitations(text):
    # spec §8.1 known limitations, stated under the Limitations section
    section = _section(text, "## Limitations")
    for item in ("&&", "||", "require"):
        assert item in section


def test_readme_exit_three_covers_unexpected_internal_errors(text):
    # cli maps any unexpected exception to 3 (never 1, which means usage error)
    rows = [l for l in _section(text, "## Exit codes").splitlines() if l.startswith("| 3 ")]
    assert len(rows) == 1
    assert "unexpected" in rows[0].lower()


def test_readme_mentions_via_ir(text):
    assert "via-IR" in text or "via_ir" in text


def test_readme_notes_forge_clean_build_coverage_per_module(text):
    # issue #5, #8: --clean wipes out/ and cache/ and builds before coverage
    assert "forge clean && forge build && forge coverage" in text


def test_readme_warns_out_and_cache_are_wiped(text):
    assert "out/" in text and "cache/" in text


def test_readme_says_forge_clean_clears_build_cache(text):
    # forge clean clears the build cache (solidity-files-cache.json), not all of cache/
    assert "build cache" in text.lower()


# --- issue #6: clone + install.sh is the primary install path ---------------------------


def test_readme_install_shows_clone_and_install_script(root_text):
    section = _section(root_text, "## Install")
    assert "git clone" in section
    assert "./install.sh" in section


def test_readme_install_script_comes_before_uv_tool_install(root_text):
    # install.sh is primary; `uv tool install .` kept as the alternative
    section = _section(root_text, "## Install")
    assert "uv tool install ." in section
    assert section.index("./install.sh") < section.index("uv tool install .")


def test_readme_install_mentions_git_pull_upgrade(root_text):
    assert "git pull" in _section(root_text, "## Install")


def test_readme_install_mentions_uninstall_script(root_text):
    assert "./uninstall.sh" in _section(root_text, "## Install")


# --- issue #8: --base, no forge clean / build by default, --clean ---------------------------------------


def test_readme_documents_base_three_dot_diff(text):
    section = _section(text, "## Usage")
    assert "--base <rev>" in section
    assert "<rev>...HEAD" in section


def test_readme_documents_shallow_clone_caveat(text):
    assert "fetch-depth" in _section(text, "## Usage")


def test_readme_says_no_forge_clean_or_build_by_default(text):
    section = _section(text, "## Usage")
    assert "There is no `forge clean` and no\n  `forge build`" in section


def test_readme_says_forge_clean_only_with_clean_flag(text):
    section = _section(text, "## Usage")
    line = next(l for l in section.splitlines() if "forge clean && forge build" in l)
    assert line.startswith("- `--clean`")


def test_readme_exit_one_mentions_base_without_changed(text):
    rows = [l for l in _section(text, "## Exit codes").splitlines() if l.startswith("| 1 ")]
    assert "--base" in rows[0]


def test_readme_exit_three_mentions_bad_base(text):
    rows = [l for l in _section(text, "## Exit codes").splitlines() if l.startswith("| 3 ")]
    assert "--base" in rows[0]


def test_readme_documents_oz_upgrades_assumption(text):
    # issue #8 follow-up: validating Upgrades.* reads out/ directly; UnsafeUpgrades or --clean
    section = _section(text, "## Usage")
    assert "UnsafeUpgrades" in section
    line = next(l for l in section.splitlines() if "OpenZeppelin upgrades plugin" in l)
    assert line.startswith("- ")
    assert "--clean" in section.split("OpenZeppelin upgrades plugin", 1)[1].split("\n- ", 1)[0]


@pytest.mark.parametrize("plugin", sorted(p.name for p in (REPO / "plugins").iterdir() if p.is_dir()))
def test_every_plugin_is_wired_up(root_text, plugin):
    """Listed and linked in the root README, with its own README and a launcher."""
    assert f"[{plugin}](plugins/{plugin}/README.md)" in root_text
    assert (REPO / "plugins" / plugin / "README.md").is_file()
    launcher = REPO / "bin" / plugin
    assert launcher.read_bytes() == (REPO / "bin" / "crap4sol").read_bytes()
    assert launcher.stat().st_mode & 0o111

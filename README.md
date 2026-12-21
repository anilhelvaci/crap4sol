# crap4sol

CRAP (Change Risk Anti-Patterns) quality gate for Foundry Solidity projects. Modeled on
[crap4java](https://github.com/unclebob/crap4java). See [spec.md](spec.md) for the full contract.

For each callable (function, modifier, constructor, `receive`, `fallback`, free function) it
combines line coverage from `forge coverage` with cyclomatic complexity from
[Slither](https://github.com/crytic/slither):

```
CRAP = CC² × (1 − coverage)³ + CC
```

It prints a table sorted worst-first and fails when the maximum CRAP exceeds the threshold `8.0`.

## Install

Requirements: Python ≥ 3.12, [uv](https://docs.astral.sh/uv/), [Foundry](https://book.getfoundry.sh/) (`forge` on `PATH`).

Clone and run the install script:

```sh
git clone https://github.com/anilhelvaci/crap4sol.git
cd crap4sol
./install.sh                 # symlinks bin/crap4sol into ~/.local/bin (or ./install.sh <dir>)
crap4sol --help
```

`install.sh` runs `uv sync` and links `<dir>/crap4sol` to the checkout's `bin/crap4sol`
launcher, which runs `uv run --project <checkout> crap4sol` from your current directory. It
refuses to overwrite an existing non-symlink file, warns if `uv` or `forge` is missing, and
prints the `export PATH=...` line if the directory is not on `PATH`. Re-running it is safe.
To upgrade, `git pull` in the checkout; the symlink picks up the change.
To remove it, run `./uninstall.sh` (or `./uninstall.sh <dir>`); it deletes the link only if it
points to this checkout.

Alternatively, without the script:

```sh
uv tool install .            # puts `crap4sol` on PATH (re-run after `git pull`)
# or, without installing:
uv sync && uv run crap4sol --help
```

This installs `slither-analyzer` as a dependency.

## Usage

Run from the project root:

```sh
crap4sol                          # all .sol files under src/
crap4sol --changed                # changed/added/untracked .sol files under src/ (git status)
crap4sol --changed --base origin/main  # ...plus .sol files added/modified in origin/main...HEAD
crap4sol --clean                  # forge clean, then build in the project's own out/ and cache/
crap4sol src/Vault.sol pkg        # a file directly; a directory expands to <dir>/src/**/*.sol
crap4sol --coverage line          # coverage measure (default: line)
crap4sol --help
```

- Always excluded: anything under `lib/`, `test/`, `script/`, `node_modules/`, and `*.t.sol`,
  `*.s.sol` files.
- Files are grouped by module: the nearest ancestor holding `foundry.toml`, bounded by the
  project root. `forge coverage` and Slither run once per module.
- `--base <rev>` (needs `--changed`) adds the `.sol` files under `src/` that were added or
  modified in `git diff <rev>...HEAD` (changes since the merge base; a rename counts as added) to
  the working-tree changes. Made for gates and CI, which run on a clean, committed tree where
  plain `--changed` selects nothing. An unknown `<rev>`, or no merge base (e.g. a shallow
  clone: fetch enough history, `fetch-depth: 0` in GitHub Actions), exits `3`.
- Per module crap4sol runs `forge coverage`, then Slither. There is no `forge clean` and no
  `forge build`: `forge coverage` compiles on its own and doesn't need `out/`. A compile error
  fails at `forge coverage` (exit `3`). crap4sol also writes `<module>/lcov.info`. Slither
  compiles with `forge build --force`, so `out/` and `cache/` are rewritten either way.
- `--clean` runs `forge clean && forge build && forge coverage` instead, for tests that read
  artifacts from `out/` (see below). **`forge clean` wipes the module's configured artifacts
  directory (default `out/`) and clears forge's build cache in its cache directory (default
  `cache/`, `solidity-files-cache.json`).** Reports are identical with and without it.
- **OpenZeppelin upgrades plugin**: crap4sol assumes tests don't call the validating
  `Upgrades.*` functions (`openzeppelin-foundry-upgrades`). Those read artifacts and build-info
  from `out/` and need a fresh full build (OZ: "run `forge clean` before running your tests"),
  so without `--clean` they fail. Deploy proxies in tests with `UnsafeUpgrades` and
  an implementation you create yourself, as OZ recommends for `forge coverage`, and keep
  validation in deploy scripts or a separate test outside the measured profile. Otherwise,
  pass `--clean`.
- An empty selection prints `No Solidity files to analyze.` and exits `0`.
- `--coverage branch` is not implemented yet: it prints `Branch coverage not implemented yet.`
  to stderr and exits `1`.
- If `forge coverage` succeeds but writes no LCOV data, a warning is printed and that module's
  rows show `N/A` for coverage and CRAP.

Example output:

```
Function           Contract  Kind      CC    Cov%   CRAP
-----------------  --------  --------  --  ------  -----
classify(uint256)  Vault     function   5    0.0%  30.00
deposit(uint256)   Vault     function   1  100.0%   1.00
```

The table goes to stdout; warnings and errors go to stderr. Cov% rounds down and CRAP rounds up.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | success: empty selection, or max CRAP ≤ 8.0 (and the output was written) |
| 1 | usage error, including `--coverage branch`, `--base` without `--changed` |
| 2 | CRAP threshold exceeded (max CRAP > 8.0); stderr `CRAP threshold exceeded: <max> > 8.0` |
| 3 | analysis failure: `forge coverage` failed (incl. failing tests), Slither/compile error, I/O error, `--changed` outside a git repo, bad `--base` rev, unexpected internal error (e.g. analyzer crash), stdout not writable (closed pipe or fd, full disk), even for an empty selection, `--help` or a threshold breach |

The threshold is fixed at `8.0` and is not configurable.

## Limitations

- **Cyclomatic complexity** is 1 plus the extra ways out of each branch in Slither's
  control-flow graph. It counts `if/else`, loops, ternaries and `try/catch` clauses, also when a
  path leaves early (`return`, `break`, `continue`, or `revert` inside an `if`). It does
  **not** count short-circuit `&&` / `||`, `require` / `assert` / `revert` conditions, or modifier
  invocations at call sites. So a function guarded only by `require` scores CC 1.
- **via-IR**: `forge coverage` compiles without the optimizer and without via-IR. A project that
  only compiles with `via_ir = true` (e.g. "stack too deep" otherwise) makes `forge coverage`
  fail, and crap4sol exits `3`. crap4sol does not pass `--ir-minimum`.
- Line coverage only (branch coverage is planned for phase 2). No machine-readable output.

# Quality gates for Foundry Solidity projects

Each plugin is a command that checks one thing and answers with its exit code, so it fits CI,
pre-merge gates and agent workflows.

| Plugin | Fails when |
|--------|------------|
| [crap4sol](plugins/crap4sol/README.md) | a function is too complex for how well it's tested (CRAP > 8.0) |
| [cc4sol](plugins/cc4sol/README.md) | a function's cyclomatic complexity is over 6 (`--max` to change) |

## Install

Requirements: Python ≥ 3.12, [uv](https://docs.astral.sh/uv/), [Foundry](https://book.getfoundry.sh/) (`forge` on `PATH`).

Clone and run the install script:

```sh
git clone https://github.com/anilhelvaci/crap4sol.git
cd crap4sol
./install.sh                 # symlinks every plugin's command into ~/.local/bin (or ./install.sh <dir>)
crap4sol --help
```

`install.sh` runs `uv sync` and links `<dir>/<command>` to each launcher in the checkout's `bin/`,
which runs `uv run --project <checkout> <command>` from your current directory. It
refuses to overwrite an existing non-symlink file, warns if `uv` or `forge` is missing, and
prints the `export PATH=...` line if the directory is not on `PATH`. Re-running it is safe.
To upgrade, `git pull` in the checkout; the symlinks pick up the change. Rerun `./install.sh`
when a plugin was added.
To remove it, run `./uninstall.sh` (or `./uninstall.sh <dir>`); it deletes only
links that point to this checkout.

Alternatively, without the script:

```sh
uv tool install .            # puts every command on PATH (re-run after `git pull`)
# or, without installing:
uv sync && uv run crap4sol --help
```

This installs `slither-analyzer` as a dependency.

## What every plugin shares

- **Which files:** all of `src/` by default; `<path>...` for some; `--changed` for changed files;
  `--changed --base <rev>` to add what `<rev>...HEAD` changed.
- **Which functions:** Slither's view of the selected files, one row per function, modifier,
  constructor, `receive`, `fallback` and free function.
- **Exit codes:** `0` pass, `1` usage error, `2` the check found something, `3` the check couldn't run.
- The table goes to stdout, everything else to stderr.

## Layout

```
plugins/<name>/     one plugin: its command (cli.py), its rule, its README
shared/gatekit/     what plugins share: file selection, Slither, complexity, tables, command flow
bin/<name>          launcher, the same file for every plugin
test/               tests for all of it (uv run pytest)
```

## Adding a plugin

1. `plugins/<name>/cli.py`: build a parser with `gatekit.cli.make_parser`, add your own options, and
   call `gatekit.cli.run` with a function that turns the selected files into a `Report`.
2. `pyproject.toml`: add the command to `[project.scripts]` and the folder to the wheel `packages`.
3. Copy `bin/crap4sol` to `bin/<name>`. The install scripts pick it up.
4. Add a README, a row in the table above, and tests.

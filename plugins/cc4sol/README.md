# cc4sol

Fails when a function is too complex: cyclomatic complexity over `6` by default. It reads the code
with [Slither](https://github.com/crytic/slither) and never runs your tests, so it's quick.

Unlike [crap4sol](../crap4sol/README.md), which lets a well-tested function reach 8, it ignores
coverage: a function over the limit has to be split.

## Install

cc4sol is installed with the other plugins in this repo: see [Install](../../README.md#install).

## Usage

Run from the project root:

```sh
cc4sol                               # all .sol files under src/
cc4sol --max 8                       # allow up to 8
cc4sol --changed --base origin/main  # only files changed since origin/main, plus uncommitted changes
cc4sol src/Vault.sol                 # one file
```

Whole files are scored: an edit to a file fails if any function in it is over the limit. Files under
`lib/`, `test/` and `script/` are never scored; see
[crap4sol's usage](../crap4sol/README.md#usage) for the file selection rules, which are the same.

Example output:

```
Function           Contract  Kind      CC  Location
-----------------  --------  --------  --  ----------------
classify(uint256)  Vault     function   7  src/Vault.sol:37
deposit(uint256)   Vault     function   1  src/Vault.sol:32
```

with `Complexity limit exceeded: 1 function over 6 (highest: 7)` on stderr.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | every function is at or under the limit, or no files were selected |
| 1 | usage error |
| 2 | a function is over the limit |
| 3 | the check couldn't run: compile or Slither error, not a git repo, bad `--base` rev, output not writable |

## What counts

Complexity is 1 plus the extra ways out of each branch: `if/else`, loops, ternaries and `try/catch`
clauses. `&&`, `||`, `require` and modifiers used by a function don't add to it.

Slither compiles with `forge build --force`, so `out/` and `cache/` are rewritten.

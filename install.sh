#!/bin/sh
# Install every plugin's command: symlink each <repo>/bin/* into a directory on PATH.
# Usage: ./install.sh [target-dir]   (default: $HOME/.local/bin)
set -eu
unset CDPATH  # an exported CDPATH would redirect (and echo) relative cd

repo=$(cd -P "$(dirname "$0")" && pwd)
target=${1:-$HOME/.local/bin}
case $target in
    /*) ;;
    *) target=$(pwd)/$target ;;
esac
while [ "$target" != / ] && [ "${target%/}" != "$target" ]; do
    target=${target%/}  # so the PATH check matches "<dir>/" against "<dir>"
done

# check every link before touching any, so a refusal installs nothing
for launcher in "$repo"/bin/*; do
    link=$target/$(basename "$launcher")
    if [ -e "$link" ] && [ ! -L "$link" ]; then
        echo "install.sh: $link exists and is not a symlink; remove it or pick another directory" >&2
        exit 1
    fi
done

for tool in uv forge; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "install.sh: warning: $tool not found on PATH; the plugins need it to run" >&2
    fi
done

if command -v uv >/dev/null 2>&1; then
    uv sync --project "$repo"
fi

mkdir -p "$target"
for launcher in "$repo"/bin/*; do
    link=$target/$(basename "$launcher")
    rm -f "$link"
    ln -s "$launcher" "$link"
    echo "Installed $link -> $launcher"
done

case ":${PATH:-}:" in
    *":$target:"*) ;;
    *)
        echo "$target is not on PATH; add it, e.g. in your shell profile:"
        echo "  export PATH=\"$target:\$PATH\""
        ;;
esac
for launcher in "$repo"/bin/*; do
    echo "Try: $(basename "$launcher") --help"
done

#!/bin/sh
# Remove the symlinks installed by install.sh, only those that point to this checkout.
# Usage: ./uninstall.sh [target-dir]   (default: $HOME/.local/bin)
set -eu
unset CDPATH  # an exported CDPATH would redirect (and echo) relative cd

# print the physical path a (possibly symlinked) file resolves to; fail if it doesn't exist
resolve() {
    f=$1
    hops=0
    while [ -L "$f" ]; do
        hops=$((hops + 1))
        [ "$hops" -le 40 ] || return 1  # symlink cycle
        dir=$(cd -P "$(dirname "$f")" && pwd) || return 1
        l=$(readlink "$f")
        case $l in
            /*) f=$l ;;
            *) f=$dir/$l ;;
        esac
    done
    [ -e "$f" ] || return 1
    echo "$(cd -P "$(dirname "$f")" && pwd)/$(basename "$f")"
}

target=${1:-$HOME/.local/bin}
status=0
for file in "$(dirname "$0")"/bin/*; do
    launcher=$(resolve "$file") || {
        echo "uninstall.sh: cannot find this checkout's bin/ next to $0" >&2
        exit 1
    }
    link=$target/$(basename "$file")
    if [ ! -e "$link" ] && [ ! -L "$link" ]; then
        echo "Nothing to remove at $link"
    elif [ ! -L "$link" ]; then
        echo "uninstall.sh: $link is not a symlink; leaving it alone" >&2
        status=1
    elif [ "$(resolve "$link" || true)" != "$launcher" ]; then
        echo "uninstall.sh: $link does not point to $launcher; leaving it alone" >&2
        status=1
    else
        rm -f "$link"
        echo "Removed $link"
    fi
done
exit $status

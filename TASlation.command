#!/bin/bash
# TASlation's start by double-click on macOS - EXPERIMENTAL, as the whole port is (docs/DEVELOPMENT.md, "Other operating
# systems: where the port stands"). The Finder opens a .command file in Terminal, which runs it; it starts TASlation's
# window from the program files install.sh made in this folder (.venv/bin/taslation gui). It is written for the bash
# every Mac has (3.2, /bin/bash): nothing of bash 4.
#
# * It finds its own folder wherever it is opened from, also through a symbolic link to it (each link followed in
#   turn, as far as bash can; a Finder alias is no link, and the Finder opens the file it stands for), and it runs
#   nothing that is not in that folder.
# * Where the program files are missing (install.sh not run yet, or not to its end), or their Python no longer runs (a
#   Python replaced since, as a later `brew upgrade` can replace Homebrew's), it says so in two lines with what to run,
#   and waits for a key, so that Terminal's window does not vanish with the message.
# * It asks for no permission, opens no settings and runs no sudo: what TASlation's window lacks on this Mac (the two
#   permissions of Privacy & Security, which macOS gives to Terminal, the program TASlation runs in) is said by
#   TASlation's own line (`taslation gui`'s preflights), and Terminal's window stays readable then too: on any
#   failure it waits for a key as well.
# * Terminal's window stays open while TASlation runs: TASlation runs in it - Terminal is the program that holds the
#   two permissions, and closing its window (or quitting Terminal) quits TASlation. One line says so at the start.
# * It waits for a key only where a person can press one (a terminal on its input): run without one - a test, a
#   script - it never waits.
#
# TASLATION_LAUNCHER_DRY=1 is honoured by this launcher alone, for its own tests (tests/test_launcher.py, the macOS
# workflow): everything up to the start is done, then the command it would run is printed and nothing is started.
# Its exit status: TASlation's own; 1 where the program files are missing or do not run.

set -u
unset CDPATH # (a cd that printed the folder it went to would end up in ROOT)

# This file's own folder: each symbolic link on the way followed in turn (bash 3.2 has no `readlink -f`; at most 40,
# as the kernel follows at most so many), then the folder's real path.
here=${BASH_SOURCE[0]}
hops=0
while [ -L "$here" ] && [ "$hops" -lt 40 ]; do
    dir=$(cd -P "$(dirname "$here")" && pwd) || break
    link=$(readlink "$here") || break
    case "$link" in
        /*) here=$link ;;
        *) here=$dir/$link ;;
    esac
    hops=$((hops + 1))
done
ROOT=$(cd -P "$(dirname "$here")" && pwd) || {
    echo "TASlation.command cannot find its own folder ($here)." >&2
    exit 1
}
TASLATION="$ROOT/.venv/bin/taslation"
PYTHON="$ROOT/.venv/bin/python"

# A key pressed, where a person is there to press one: never a wait without a terminal on the input.
wait_for_a_key() {
    if [ -t 0 ]; then
        printf '%s' "Press any key to close this window."
        read -r -s -n 1 key || true
        echo
    fi
}

# What to run where the program files are missing or do not run: install.sh (*first* or *again*), in a terminal, in
# this folder; then the second line, the wait for a key, and the end.
run_install_sh() {
    local when=$1
    shift
    echo "$*" >&2
    echo "Run install.sh $when (in Terminal: cd \"$ROOT\" && ./install.sh), and open TASlation.command again" \
        "after it." >&2
    wait_for_a_key
    exit 1
}

[ -x "$TASLATION" ] && [ -x "$PYTHON" ] \
    || run_install_sh first "TASlation is not installed in this folder yet: .venv/bin/taslation is missing."
"$PYTHON" -c "" > /dev/null 2>&1 || run_install_sh again "TASlation's program files here do not run: the Python they" \
    "were made with is gone or was replaced."

echo "TASlation runs in this window: keep it open while you use TASlation - closing it quits TASlation."
if [ -n "${TASLATION_LAUNCHER_DRY:-}" ]; then
    echo "(TASLATION_LAUNCHER_DRY: nothing is started. The command: \"$TASLATION\" gui)"
    exit 0
fi
"$TASLATION" gui # (no arguments passed on: the Finder gives none, and bash 3.2's set -u refuses an empty "$@")
code=$?
if [ "$code" -ne 0 ]; then
    echo "TASlation ended with exit status $code (what it said is above)." >&2
    wait_for_a_key
fi
exit "$code"

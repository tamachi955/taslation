#!/bin/bash
# TASlation's start without a terminal on Linux and macOS - EXPERIMENTAL, as the whole port is (docs/DEVELOPMENT.md,
# "Other operating systems: where the port stands"). The desktop entry install.sh makes on Linux runs it, and so does
# TASlation.app's program on macOS (both: taslation/osys/start_entries.py); it starts TASlation's window from the
# program files install.sh made in this folder (.venv/bin/taslation gui). TASlation.command is the start in a Terminal window
# on macOS, and stays so. Written for the bash every Mac has (3.2, /bin/bash): nothing of bash 4.
#
# * It finds its own folder wherever it is started from, also through a symbolic link to it (each link followed in
#   turn), and runs nothing that is not in that folder but the box below.
# * Where the program files are missing or their Python no longer runs, and on Linux where there is no desktop session
#   (osys.display_session's rule; in a Wayland session what lacks there is the program's own to say), it says so in two
#   lines with what to do - on stderr, and where no terminal shows them, on Linux in a box of the desktop's (zenity,
#   kdialog or xmessage, the first one there; none there: stderr alone). On macOS nothing else is run for a box (no
#   osascript): there TASlation.command says the same in its Terminal window.
# * It asks for no permission, opens no settings and runs no sudo. TASlation starts in this same process (exec):
#   what its window lacks then (on macOS the two permissions of Privacy & Security, which macOS gives to the Python
#   that runs TASlation when TASlation.app started it) is said by `taslation gui`'s own preflights, in a box as well
#   (TASLATION_STARTED_BY tells it that no terminal may show its lines: `cli._complain`).
#
# TASLATION_LAUNCHER_DRY=1 is honoured by this launcher alone, for its own tests (tests/test_launcher.py, the Linux
# and macOS workflows): everything up to the start is done, then the command it would run is printed and nothing is
# started. Its exit status: TASlation's own; 1 where something lacks.

set -u
unset CDPATH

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
    echo "TASlation.sh cannot find its own folder ($here)." >&2
    exit 1
}
TASLATION="$ROOT/.venv/bin/taslation"
PYTHON="$ROOT/.venv/bin/python"
SYSTEM=$(uname -s 2> /dev/null || echo unknown)

# The two lines on stderr, and where no terminal shows them (Linux), in the first box of the desktop's that is there;
# then the end.
fail() {
    echo "$1" >&2
    echo "$2" >&2
    if [ ! -t 2 ] && [ "$SYSTEM" != Darwin ] && [ -z "${TASLATION_LAUNCHER_DRY:-}" ]; then
        if command -v zenity > /dev/null 2>&1; then
            zenity --error --title=TASlation --no-markup --text="$1
$2" > /dev/null 2>&1
        elif command -v kdialog > /dev/null 2>&1; then
            kdialog --title TASlation --error "$1
$2" > /dev/null 2>&1
        elif command -v xmessage > /dev/null 2>&1; then
            xmessage -center "$1
$2" > /dev/null 2>&1
        fi
    fi
    exit 1
}

[ -x "$TASLATION" ] && [ -x "$PYTHON" ] \
    || fail "TASlation is not installed in this folder yet: .venv/bin/taslation is missing." \
        "Run install.sh first (in a terminal: cd \"$ROOT\" && ./install.sh), then start TASlation again."
"$PYTHON" -c "" > /dev/null 2>&1 || fail "TASlation's program files here do not run: the Python they were made with" \
    "is gone or was replaced. Run install.sh again (in a terminal: cd \"$ROOT\" && ./install.sh)."

if [ "$SYSTEM" != Darwin ]; then
    # (osys.display_session: what the session says it is, else a Wayland compositor named, else an X display)
    session=$(printf '%s' "${XDG_SESSION_TYPE:-}" | tr '[:upper:]' '[:lower:]')
    if [ "$session" != x11 ] && [ "$session" != wayland ]; then
        session=""
        if [ -n "${WAYLAND_DISPLAY:-}" ]; then
            session=wayland
        elif [ -n "${DISPLAY:-}" ]; then
            session=x11
        fi
    fi
    # (a Wayland session: what the window's part needs there - XWayland, the desktop's portal, GStreamer's pieces -
    # is the program's own to look at and say, in the window's language: `cli.window_part_preflight`)
    case "$session" in
        x11 | wayland) ;;
        *) fail "TASlation needs a desktop session (X11, or Wayland with XWayland), and none was found here." \
            "Start TASlation from the desktop." ;;
    esac
fi

TASLATION_STARTED_BY=${TASLATION_STARTED_BY:-desktop}
export TASLATION_STARTED_BY
if [ -n "${TASLATION_LAUNCHER_DRY:-}" ]; then
    echo "(TASLATION_LAUNCHER_DRY: nothing is started. The command: \"$TASLATION\" gui," \
        "TASLATION_STARTED_BY=$TASLATION_STARTED_BY)"
    exit 0
fi
cd "$ROOT" || exit 1
exec "$TASLATION" gui

#!/bin/bash
# TASlation's update on Linux and macOS - EXPERIMENTAL, as the whole port is (docs/DEVELOPMENT.md, "Other operating
# systems: where the port stands"). Run it in a terminal in TASlation's folder (./update.sh); TASlation's Help > Check
# for updates... runs it the same way when you choose Update now. It runs update.py beside it with the program files'
# Python, in this same process (exec): the update copies a new update.sh over this one, and bash reads a script as it
# goes, so nothing of this file is read after that. Its options are update.py's (./update.sh --help): --from ZIP or
# FOLDER, --download [--version X.Y.Z], --back, --yes, --dry-run, --wait-for PID, --confirmed, --restart.
# Written for the bash every Mac has (3.2, /bin/bash): nothing of bash 4.

set -u
unset CDPATH

ROOT=$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd) || {
    echo "update.sh cannot find its own folder." >&2
    exit 1
}
if [ "$(uname -s)" = Darwin ] && [ "$(sysctl -n hw.optional.arm64 2> /dev/null || true)" != 1 ]; then
    # (before anything is downloaded: install.sh, setup_models.py and doctor say the same)
    echo "Intel Macs are no longer supported: TASlation runs on Macs with Apple silicon only." >&2
    exit 1
fi
PYTHON="$ROOT/.venv/bin/python"
if [ ! -x "$PYTHON" ] || ! "$PYTHON" -c "" > /dev/null 2>&1; then
    echo "TASlation's program files here are missing or do not run, so update.sh cannot run." >&2
    echo "Download the new version from GitHub, unpack it over this folder and run ./install.sh (in a terminal:" \
        "cd \"$ROOT\" && ./install.sh)." >&2
    exit 1
fi
[ -f "$ROOT/update.py" ] || {
    echo "update.py is not next to update.sh. Run update.sh in the TASlation folder." >&2
    exit 1
}
# (${1+"$@"}: the arguments as given, and none without an error under bash 3.2's set -u; -B: no __pycache__ of
# Python's beside the program - a dry run changes nothing in the folder)
exec "$PYTHON" -I -B "$ROOT/update.py" ${1+"$@"}

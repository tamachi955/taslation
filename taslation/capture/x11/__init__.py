"""The window part's services on X11 (stage 2 of the port, docs/DEVELOPMENT.md "Other operating systems: where the
port stands"): `desktop` (the windows, their places and states, the monitors, the foreground, a window's pixels),
through ctypes on the X libraries (`xlib`). The other services (`stream`, `layer`, `keys`) come one at a time as each
works on the Linux runner's X server; until then `taslation.capture` gives Windows' own there, which reach nothing of
the screen. Nothing outside `taslation.capture` imports this package (tests/test_capture_seam.py)."""

import sys

# whether this is a system whose window part is X11's: Linux and the BSDs (Tk draws through X there; a Wayland
# session runs it under XWayland). Windows has its own; macOS is not ported yet.
ON_X11 = sys.platform.startswith("linux") or "bsd" in sys.platform

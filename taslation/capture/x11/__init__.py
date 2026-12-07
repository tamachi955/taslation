"""The window part's services on X11 (stage 2 of the port, docs/DEVELOPMENT.md "Other operating systems: where the
port stands"), through ctypes on the X libraries (`xlib`): `desktop` (the windows, their places and states, the
monitors, the foreground, a window's pixels), `stream` (the viewer's frames as it draws), `layer` (the see-through
window over the viewer and the side panes, on `overlay`'s windows) and `keys` (the turn keys and the wheel, seen by
synchronous grabs before the viewer gets them). Nothing outside `taslation.capture` imports this package
(tests/test_capture_seam.py)."""

import sys

# whether this is a system whose window part is X11's: Linux and the BSDs (Tk draws through X there; a Wayland
# session runs it under XWayland). Windows has its own; macOS is not ported yet.
ON_X11 = sys.platform.startswith("linux") or "bsd" in sys.platform

"""The window part's services on macOS (stage 3b of the port, docs/DEVELOPMENT.md "Other operating systems: where the
port stands"): `quartz` (what the window server and the system tell of the windows and the displays, through ctypes on
CoreGraphics, the Accessibility API and AppKit's screens), `desktop` (the windows, their places and states, the
displays, the foreground, a window's pixels now - the `desktop` service) and `stream` (the viewer's frames as it draws,
from ScreenCaptureKit through pyobjc's bridge - the `stream` service). The see-through layer and the turn keys come in
later steps; until then the seam's `layer` and `keys` are Windows' modules here, which reach nothing of the screen.

Points and pixels. The window server places every window, display and the pointer in points, in one space whose origin
is the top left corner of the main display (the one with the menu bar), y downwards - the space Tk places its own
windows in on macOS. Every rectangle and position the desktop gives is in points of that space. Pixels are only in a
window's pictures: a frame or a capture of a window holds its backing store, the points of its area times the backing
scale of the display it is on (2 on a Retina display, 1 on others; `desktop.backing_scale`). Where a picture's pixels
are matched to the screen (the layer's lettering over the viewer, a later step) they are divided by that scale. Nothing
outside `taslation.capture` imports this package (tests/test_capture_seam.py)."""

import sys

# whether this is the system whose window part is macOS's own (Tk draws through Cocoa there: no X server)
ON_MACOS = sys.platform == "darwin"

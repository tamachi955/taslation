"""The window part's services in a Wayland session on Linux and the BSDs (docs/DEVELOPMENT.md "Other operating
systems: where the port stands", Wayland's stage 1), in pure Python and through ctypes - no toolkit, no binding of
GLib's or libwayland's, nothing a virtual environment cannot reach:

* `wire`: a Wayland client of TASlation's own on the compositor's socket - the globals it offers, its outputs;
* `shell`: the see-through layer's surfaces, of the one kind the session gives - layer-shell surfaces where the
  compositor offers the layer shell, else the X11 port's overlay under XWayland (`shell.overlay_kind`);
* `dbus`: a D-Bus client of its own on the session bus's socket, descriptors passed beside the messages;
* `portal`: the ScreenCast portal of xdg-desktop-portal - the person shares the viewer's window once, in the dialog
  of the desktop's own; a restore token kept in the state folder spares the dialog at the next start where the
  desktop allows it;
* `gst` and `stream`: the shared window's frames as it draws, from its PipeWire stream through GStreamer's own
  libraries (ctypes), on `capture.onesession` as X11's and macOS's.

TASlation tells exactly two things apart here, and never which desktop or compositor runs (tests/
test_no_desktop_names.py): the kind of session (`ON_WAYLAND`, `osys.display_session`) and, in a Wayland session,
whether the compositor offers the layer shell (`shell.overlay_kind`). Nothing outside `taslation.capture` imports
this package (tests/test_capture_seam.py)."""

from ... import osys

# whether this is a Wayland session on a system whose window part is X11's or Wayland's (Linux and the BSDs), taken
# once as the window's part is imported (`osys.display_session`, the one place of the rule)
ON_WAYLAND = osys.x11_system() and osys.display_session() == osys.WAYLAND

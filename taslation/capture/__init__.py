"""The window part's services of the system: the viewer's window and the others on the screen (`desktop`), its
pixels (`stream`), TASlation's see-through layer over it with the side panes (`layer`) and the reader's turn keys
taken first (`keys`). This package is the seam: a module outside it imports what it needs from here - the names
below, or the four modules by these names - and never one of the system's modules itself (tests/test_capture_seam.py
checks it), so that each system brings its own behind the same names.

Windows' modules are the code TASlation has always run, called unchanged: `windows` (the windows, their order and
places, the monitors, the foreground, the capture of a window's pixels by PrintWindow and BitBlt), `wgc` (the
frames as Windows Graphics Capture delivers them), `seethrough` (the layered, click-through window of the lettering
and the panes, its hot keys) and `turnkeys` (the low-level keyboard and mouse hooks: a turn key held until the page
is secured, then passed on). They are `desktop`, `stream`, `layer` and `keys` on Windows.

On X11 (stage 2 of the port, docs/DEVELOPMENT.md "Other operating systems: where the port stands") the same four come
from `capture.x11`, one service at a time as it works on the Linux runner's X server: `desktop`, `stream`, `layer` and
`keys` are `capture.x11.desktop`, `capture.x11.stream`, `capture.x11.layer` and `capture.x11.keys` there, and the
names the first two give (their `PROVIDES`) are their own here. On macOS (stage 3b) they come from `capture.macos` the
same way, as each works on the macOS runner: `desktop`, `stream`, `layer` and `keys` are `capture.macos.desktop`,
`capture.macos.stream`, `capture.macos.layer` and `capture.macos.keys` there. In a Wayland session on Linux and the
BSDs (Wayland's stage 1) they are `capture.wayland`'s: the window the person shares through the desktop's portal,
read full screen (`share_again`, `forget_share`: the sharing's two calls of the person's; `frames_anew`: the
person's Translate asks the shared window's frames anew).
Until a service comes, a name of it here is Windows' own, which on another system imports but reaches nothing of the
screen (its tests skip there, each with its reason). Code that is the same on every system lives in modules of its
own, which every system's modules import and Windows' hand on under their old names, the very same objects
(``windows.tab_title is windowinfo.tab_title``): `windowinfo` (a window and its rectangle, the errors of the window's
part, the viewers' ranking by title, a browser's tab title, the foreground's note), `frames` (a frame and its holding,
the client area in it, the listeners told of the frames, a black or a blank frame), `turns` (a turn input and its
queue to the Tk thread, a turn key's kind) and `layerinput` (whether a press on the layer wakes the viewer, where the
layer's windows take the pointer). Windows' way of counting the frames that came (`wgc._Session`, under X11's and
macOS's sessions through `onesession`) and the see-through window itself (`seethrough.SeeThrough`, whose subclasses
X11's and macOS's layers are) are still Windows' modules', and taken from there."""

from importlib import import_module
from types import ModuleType

from . import macos as _macos
from . import wayland as _wayland
from . import x11 as _x11

from .frames import is_black, is_blank  # noqa: F401
from .wgc import close as stop_capture  # noqa: F401
from .wgc import arrived as frame_arrived  # noqa: F401
from .wgc import count as frame_count  # noqa: F401
from .wgc import live as frames_come  # noqa: F401
from .wgc import route as capture_route  # noqa: F401
from .windowinfo import _is_browser_name as is_browser_name  # noqa: F401
from .windowinfo import (  # noqa: F401
    BROWSER_CLASSES,
    NOT_VIEWERS,
    PROFILE,
    VIEWER_WORDS,
    CaptureError,
    OtherTab,
    Rect,
    ViewerCovered,
    WindowInfo,
    browser_classes,
    browser_tab,
    covers,
    Fronted,
    front_owner,
    is_browser_class,
    looks_like_viewer,
    Raised,
    rects_overlap,
    same_book_window,
    screen_shows_own,
    still_the_book,
    tab_title,
    taskbar_title,
    viewer_candidates,
    viewer_rank,
)
from .windows import (  # noqa: F401
    IS_WINDOWS,
    WindowEvents,
    capture_screen_rect,
    caption_rows,
    capture_window,
    captured_frame,
    client_rect_on_screen,
    covered_by_opaque,
    dialog_over,
    enable_dpi_awareness,
    find_window,
    ForegroundNotes,
    frame_image,
    fresh_frame,
    fronted,
    fully_covered,
    foreground_owner,
    foreground_window,
    Enlarged,
    ask_repaint,
    is_fullscreen,
    behind_others,
    give_foreground,
    keep_viewer_under,
    last_input,
    list_windows,
    lower_window,
    map_without_focus,
    match_windows,
    monitor_rect,
    move_window,
    Placed,
    program_name,
    raise_window,
    restore_window,
    screen_dpi,
    stay_on_top,
    unminimise_window,
    visible_rect,
    window_at_pointer,
    window_class,
    window_exists,
    window_minimised,
    window_pid,
    window_rect,
    window_shown,
    window_title,
    windows_between,
    windows_over,
    work_area,
)

# the system's module of each service, by the name the seam gives it: imported when first asked for (`__getattr__`),
# so that importing the package costs what it did (the layer's module is the largest of them)
SERVICES: dict[str, str] = {"desktop": ".windows", "stream": ".wgc", "layer": ".seethrough", "keys": ".turnkeys"}

# Whether this system has the window's part: Windows, X11 on Linux and the BSDs (stage 2 of the port) and macOS
# (stage 3b), whose services reach its screen - an X server that answers is still asked of at the start (the layer's,
# `ui.seethrough`: where none does, the window says why and ends), and on macOS the desktop session and the two
# permissions the window needs are looked at before it starts (`cli.macos_window_part_missing`: what lacks is named
# in one line). What the window's part asks where the system does what Windows does (the windows listed, a viewer
# chosen and watched for: `ui.viewers`); `IS_WINDOWS` stays where only Windows does it.
WINDOW_PART = IS_WINDOWS or _x11.ON_X11 or _macos.ON_MACOS

# the permissions of the system's own the window's part may lack (`permissions_missing`): macOS's two of Privacy &
# Security - Screen Recording (another program's window listed, titled and captured) and Accessibility (the turn keys
# seen first, the program in front read, the viewer given the foreground)
SCREEN_RECORDING, ACCESSIBILITY = "screen recording", "accessibility"


def permissions_missing() -> tuple[str, ...]:
    """The permissions of the system's own that the window's part lacks here (`SCREEN_RECORDING`, `ACCESSIBILITY`;
    none: it has what it needs), for `cli` to name before the window starts. Only macOS has such permissions; none is
    missing elsewhere. Each is only looked at (``CGPreflightScreenCaptureAccess``, ``AXIsProcessTrusted``): no dialog
    of the system's is brought up and nothing is asked for. Here, in the seam, so that nothing outside the package
    imports a system's module (tests/test_capture_seam.py)."""
    if not _macos.ON_MACOS:
        return ()
    from .macos import quartz

    missing = []
    if quartz.screen_capture_allowed() is not True:
        missing.append(SCREEN_RECORDING)
    if quartz.accessibility_allowed() is not True:
        missing.append(ACCESSIBILITY)
    return tuple(missing)


def mac_letter_at(keycode: int) -> str | None:
    """The letter (small) of the key at the place *keycode* of a Mac's ANSI keyboard (a virtual key code, kVK_ANSI_A
    and the like: `capture.macos.keys.ANSI_LETTERS`), None for a place that is no letter's - for `ui.shortcuts`, which
    reads a key pressed with Option on a Mac by its place (Option makes another character of the letter). Here, in
    the seam, so that nothing outside the package imports a system's module (tests/test_capture_seam.py); a table
    alone, asked on any system (the tests stand a Mac in)."""
    from .macos.keys import ANSI_LETTERS

    return ANSI_LETTERS.get(int(keycode))


def share_again() -> None:
    """(the person chose the viewer in the window's list: `ui.viewers`) In a Wayland session the window to read is
    shared anew - the desktop's dialog asks which, whatever ended the share before (stopped, declined, refused) -
    (`capture.wayland.stream.share_again`), unless a window is shared or the dialog is up: the share in use is kept
    (another window is shared once the person has stopped this share). A window shared that is not on show - not full
    screen, no screen shared with it - has the screen it is on asked for as well, in a dialog of its own, where the
    portal can share one (`capture.wayland.stream.share_screen`: the viewer's place is then found on it). Nothing on
    another system, whose window part reads any window."""
    if _wayland.ON_WAYLAND:
        from .wayland import desktop, stream

        state = stream.sharing()[0]
        if state not in (stream.SHARING, stream.ASKING):
            stream.share_again()
        elif state == stream.SHARING and desktop.viewer_state(stream.SHARED_WINDOW) != "":
            stream.share_screen()


def frames_anew(hwnd: int) -> bool:
    """(the person's Translate: `ui.jobs.JobsMixin.translate_now`) In a Wayland session the window *hwnd* shared has
    its frames asked anew of a new pipeline on the share in use (`capture.wayland.stream.renew`), whose first frame the
    capture right after waits for as a session's first: the way out where a compositor sends a running stream no frame
    of a turned page (docs/DEVELOPMENT.md, the known limits) - the page as the viewer shows it now is read, and the
    lettering follows it. Whether it was asked (no share running: False). Nothing on another system (False), whose
    frames come at every draw."""
    if not _wayland.ON_WAYLAND:
        return False
    from .wayland import stream

    return stream.renew(hwnd)


def forget_share() -> bool:
    """(Wayland) The kept permissions to share the same window - and the screen beside it - again without the
    desktop's dialog dropped (`capture.wayland.stream.forget_share`): whether none is kept now. False on another
    system."""
    if not _wayland.ON_WAYLAND:
        return False
    from .wayland import stream

    return stream.forget_share()


def wayland_lacks() -> dict[str, object]:
    """(a Wayland session, before the window starts: `cli.window_part_preflight`) What the window's part lacks here,
    only looked at - no dialog: "portal" - why the desktop's ScreenCast portal cannot share a window ("" where it can;
    `wayland.portal.NO_PORTAL`, `NO_WINDOW_SOURCE`) -, "gstreamer" - GStreamer's pieces the frames need that are not
    on the system (`wayland.gst.missing`: the elements by name, or a sentence for its libraries)."""
    from .wayland import gst, portal, stream

    try:
        facts = portal.ScreenCast(stream._state_dir()).facts()
        why = "" if facts["sources"] & portal.SOURCE_WINDOW else portal.NO_WINDOW_SOURCE
    except portal.Refused as e:
        why = e.why
    except OSError:  # (no session bus to reach)
        why = portal.NO_PORTAL
    return {"portal": why, "gstreamer": gst.missing()}


def wayland_report() -> list[str]:
    """(a Wayland session: `taslation doctor`) The facts of the session worth a bug report, one line each, only
    looked at: the see-through surfaces' kind and the layer shell's version, XWayland's display, the portal's
    ScreenCast (its version, the sources and cursor modes it offers, whether a viewer that does not fill the screen
    can be found on a screen shared beside it, in the window's dialog or a dialog of its own), whether a permission
    to share again without the dialog is kept, the window's and the screen's, the format the last share's frames came
    in and whether it carries an alpha (`stream.kept_format`),
    GStreamer's pieces, the outputs with their scales. No desktop or compositor is named: none is asked."""
    import os

    from .wayland import gst, portal, shell, stream, wire

    lines = []
    try:
        offered = wire.offered()
        version = offered.get(shell.LAYER_SHELL_INTERFACE, 0)
        kind = shell.LAYER_SHELL if version else shell.XWAYLAND
        lines.append(f"see-through surfaces: {kind}" + (f" (layer shell version {version})" if version else
                                                         " (no layer shell offered)"))
    except OSError as e:
        lines.append(f"see-through surfaces: no compositor answers ({e})")
    display = os.environ.get("DISPLAY", "")
    lines.append(f"XWayland: {'DISPLAY=' + display if display else 'none (no DISPLAY)'}")
    try:
        facts = portal.ScreenCast(stream._state_dir()).facts()
        sources = [name for bit, name in ((portal.SOURCE_MONITOR, "monitor"), (portal.SOURCE_WINDOW, "window"),
                                          (4, "virtual")) if facts["sources"] & bit]
        lines.append(f"ScreenCast portal: version {facts['version']}, sources {', '.join(sources) or 'none'}, cursor "
                     f"modes {facts['cursors']}")
        if facts["sources"] & portal.SOURCE_MONITOR and facts["sources"] & portal.SOURCE_WINDOW:
            how = ("in the window's dialog" if facts["version"] >= portal.BOTH_FROM else "in a dialog of its own")
            lines.append(f"a viewer that does not fill the screen: found on the screen shared {how}")
        else:
            lines.append("a viewer that does not fill the screen: not read (no screen to share beside the window)")
    except portal.Refused as e:
        lines.append(f"ScreenCast portal: none ({e})")
    except OSError as e:
        lines.append(f"ScreenCast portal: no session bus ({e})")
    lines.append("sharing again without the dialog: " + ("kept" if portal.load_token(stream._state_dir()) else
                                                         "not kept"))
    lines.append("sharing the screen again without the dialog: " + (
        "kept" if portal.load_token(stream._state_dir(), portal.SCREEN_TOKEN_FILE) else "not kept"))
    kept = stream.kept_format()  # (what the last share's frames came in: the running program keeps it)
    lines.append(f"the last share's frames: {kept} - {stream.alpha_line(kept)}" if kept else
                 "the last share's frames: none yet (no window shared on this computer)")
    lacking = gst.missing()
    lines.append("GStreamer: " + (f"missing {', '.join(lacking)}" if lacking else
                                  f"{', '.join(gst.ELEMENTS)} found"))
    try:
        found = wire.outputs()
        lines.append("outputs: " + ("; ".join(f"{o.name} at ({o.x}, {o.y}) {o.width}x{o.height} logical, {o.pixels[0]}x"
                                              f"{o.pixels[1]} pixels, scale {o.scale}, transform {o.transform}"
                                              for o in found) or "none"))
    except OSError as e:
        lines.append(f"outputs: not read ({e})")
    return lines


# On Linux and the BSDs the session's kind decides (`osys.display_session`, read once): a Wayland session's four
# services are `capture.wayland`'s, an X11 session's `capture.x11`'s - and nothing else is told apart (no desktop, no
# compositor: tests/test_no_desktop_names.py)
if _wayland.ON_WAYLAND:
    from .wayland import desktop as _desktop
    from .wayland import stream as _stream

    SERVICES.update(desktop=".wayland.desktop", stream=".wayland.stream", layer=".wayland.layer",
                    keys=".wayland.keys")
    globals().update({name: getattr(_desktop, name) for name in _desktop.PROVIDES if name in globals()})
    globals().update({name: getattr(_stream, own) for name, own in _stream.PROVIDES.items()})
elif _x11.ON_X11:
    from .x11 import desktop as _desktop
    from .x11 import stream as _stream

    SERVICES.update(desktop=".x11.desktop", stream=".x11.stream", layer=".x11.layer", keys=".x11.keys")
    globals().update({name: getattr(_desktop, name) for name in _desktop.PROVIDES if name in globals()})
    globals().update({name: getattr(_stream, own) for name, own in _stream.PROVIDES.items()})
elif _macos.ON_MACOS:
    from .macos import desktop as _desktop
    from .macos import stream as _stream

    SERVICES.update(desktop=".macos.desktop", stream=".macos.stream", layer=".macos.layer", keys=".macos.keys")
    globals().update({name: getattr(_desktop, name) for name in _desktop.PROVIDES if name in globals()})
    globals().update({name: getattr(_stream, own) for name, own in _stream.PROVIDES.items()})


def __getattr__(name: str) -> ModuleType:
    """`desktop`, `stream`, `layer` or `keys`: the system's module of that service (`SERVICES`), the same module
    object at every ask (on Windows ``capture.layer is capture.seethrough``, so that a test's stand-in patched into
    the one is in the other)."""
    if name not in SERVICES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = import_module(SERVICES[name], __name__)
    globals()[name] = module
    return module

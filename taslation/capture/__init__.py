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
`capture.macos.stream`, `capture.macos.layer` and `capture.macos.keys` there.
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

if _x11.ON_X11:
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

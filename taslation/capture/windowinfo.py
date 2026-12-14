"""What a window of the desktop is, and which one is the viewer by its title - the same on every system: Windows'
desktop (`capture.windows`), X11's (`capture.x11.desktop`) and macOS's (`capture.macos.desktop`, with what the two
share, `capture.shareddesktop`) import these, and Windows' module hands them on under its names
(``windows.WindowInfo is windowinfo.WindowInfo``), as the seam does (`taslation.capture`).

* What goes wrong is a `CaptureError` whose ``.message`` is a `taslation.messages.Message` (``viewer.gone``,
  ``viewer.no_area``, ...); `ViewerCovered` (the viewer draws nothing behind a dialog of TASlation's) and `OtherTab`
  (the browser window shows another tab than the book's) are two of them.
* A window as the desktop lists it (`WindowInfo`), a rectangle of the screen (`Rect`) and what rectangles share
  (`rects_overlap`, `screen_shows_own`, `covers`).
* Which window is the viewer is decided on a browser window's *tab title* (`tab_title`: its title without
  " - Google Chrome" and the like; `taskbar_title`, what a list to choose from calls a window), by rules that never
  guess between windows: a window looks like a viewer when it was chosen as the viewer before, or a viewer's part
  learned or "book" is a word of its title, not part of a longer run of characters such as a chat page's title that
  runs the viewer's name into other words (`looks_like_viewer`, `viewer_rank`, `viewer_candidates`); a window picked
  for the book still shows it while its title says so (`still_the_book`, `same_book_window`). No store or viewer is
  named here: what of a title is the viewer's, and which window was the reader's viewer, is learned on the reader's
  computer (`taslation.viewerparts`). The windows a query names (`match_windows`) are each system's desktop's, over
  its own list of the windows.
* The window that came to the front as the log of the foreground notes it (`Fronted`, MAX_NOTES kept) and whose it is
  (`front_owner`), a window raised for a moment (`Raised`) and how far a full-screen window may stop short of its
  monitor (FULL_SCREEN_SLACK).

Nothing here asks the system anything."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import NamedTuple, Sequence

from .. import osys
from ..messages import Message, as_message


class CaptureError(RuntimeError):
    """Capturing or driving a window failed. ``.message`` is a Message (``viewer.*``); ``str(error)`` is its English
    text. Given a plain string, the message is ``viewer.error`` carrying that text."""

    message: Message

    def __init__(self, message: Message | str = ""):
        self.message = as_message(message, "viewer.error")
        super().__init__(self.message)


class ViewerCovered(CaptureError):
    """The viewer draws nothing (PrintWindow gives a blank frame) while a dialog of TASlation's own lies over its
    place on the screen: a copy of the screen there would be a picture of TASlation itself, so none is taken. Nothing
    is said of it (the last good frame stays: `ui.live`); its message is a ``viewer.error`` for the log."""

    def __init__(self, message: Message | str = ""):
        super().__init__(message or "the viewer draws nothing behind a dialog of TASlation")


class OtherTab(CaptureError):
    """The chosen browser window shows another tab than the book's (`ui.viewers.ViewerMixin._tab_now`): nothing of it
    is captured for reading. Nothing is said of it at each look (the right pane says it once: `ui.seethrough`); its
    message is a ``viewer.error`` for the log."""

    def __init__(self, message: Message | str = ""):
        super().__init__(message or "the browser window shows another tab")


Rect = tuple[int, int, int, int]  # left, top, right, bottom in screen pixels (right and bottom exclusive)


def rects_overlap(a: Rect, b: Rect) -> bool:
    """Whether two screen rectangles share at least one pixel."""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def screen_shows_own(viewer: Rect, own: Sequence[Rect]) -> bool:
    """Whether the screen at the viewer's place (*viewer*) shows part of one of this program's own windows (*own*;
    empty rectangles are left out): a copy of the screen there would read TASlation's pixels, not the viewer's."""
    return any(r[2] > r[0] and r[3] > r[1] and rects_overlap(viewer, r) for r in own)


def covers(own: Sequence[Rect], viewer: Rect) -> bool:
    """Whether the rectangles *own* together take in every pixel of *viewer* (an empty *viewer* is covered)."""
    x0, y0, x1, y1 = viewer
    if x1 <= x0 or y1 <= y0:
        return True
    boxes = [(max(r[0], x0), max(r[1], y0), min(r[2], x1), min(r[3], y1)) for r in own]
    boxes = [b for b in boxes if b[2] > b[0] and b[3] > b[1]]
    if not boxes:
        return False
    xs = sorted({x0, x1, *(b[0] for b in boxes), *(b[2] for b in boxes)})
    ys = sorted({y0, y1, *(b[1] for b in boxes), *(b[3] for b in boxes)})
    for xa, xb in zip(xs, xs[1:]):  # every cell of the grid the edges make must lie in one of the rectangles
        for ya, yb in zip(ys, ys[1:]):
            if not any(b[0] <= xa and xb <= b[2] and b[1] <= ya and yb <= b[3] for b in boxes):
                return False
    return True


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str
    class_name: str
    pid: int
    rect: tuple[int, int, int, int]  # left, top, right, bottom in screen pixels
    program: str = ""  # the file name of the window's program, lower case ("" when it cannot be told)

    @property
    def width(self) -> int:
        return self.rect[2] - self.rect[0]

    @property
    def height(self) -> int:
        return self.rect[3] - self.rect[1]

    @property
    def tab_title(self) -> str:
        """The title of the page a browser window shows (`tab_title`); other windows' whole title."""
        return tab_title(self.title, self.class_name)

    def label(self) -> str:
        return f"{self.title}  ({self.width}x{self.height})"


# ------------------------------------------------------------------ which window is the viewer
# Chrome, Edge and the other Chromium browsers; Firefox - on Windows by their two window classes alone, as ever; on X11
# by the second string of their WM_CLASS (`capture.x11.desktop`), on macOS by the program's name the window server
# gives (`capture.macos.desktop`; Safari there too, macOS's own). A Windows window whose class is one of the other
# systems' names ("Firefox", "Opera") is no browser's (`browser_classes`); off Windows every name counts - no X11 or
# macOS window has Windows' classes, and the rules' tests run on every system with them.
WINDOWS_BROWSER_CLASSES = ("Chrome_WidgetWin_1", "MozillaWindowClass")
X11_BROWSER_CLASSES = ("Google-chrome", "Google-chrome-beta", "Google-chrome-unstable", "Chromium", "Chromium-browser",
                       "chromium", "Microsoft-edge", "Microsoft-edge-beta", "Microsoft-edge-dev", "Brave-browser",
                       "Vivaldi-stable", "Opera", "firefox", "Firefox", "firefox-esr", "Firefox-esr")
MACOS_BROWSER_CLASSES = ("Google Chrome", "Google Chrome Beta", "Google Chrome Canary", "Microsoft Edge",
                         "Brave Browser", "Vivaldi", "Firefox Developer Edition", "Firefox Nightly", "Safari",
                         "Safari Technology Preview")  # (and X11's "Chromium", "Opera", "Firefox": the same names)
ALL_BROWSER_CLASSES = WINDOWS_BROWSER_CLASSES + X11_BROWSER_CLASSES + MACOS_BROWSER_CLASSES


def browser_classes() -> tuple[str, ...]:
    """The browsers' window classes on the system that runs (`osys.family`, read at each call): on Windows its two
    alone, elsewhere every system's (`ALL_BROWSER_CLASSES`)."""
    return WINDOWS_BROWSER_CLASSES if osys.family() == osys.WINDOWS else ALL_BROWSER_CLASSES


BROWSER_CLASSES = browser_classes()  # the system's, taken at import (the checks below ask `browser_classes`)
BROWSER_NAMES = ("google chrome", "microsoft edge", "mozilla firefox", "firefox", "chromium", "brave", "opera",
                 "vivaldi")
# The profile a browser names between the tab's title and its own name ("<tab> - 個人 - Microsoft Edge").
PROFILE = re.compile(r"(?:個人|personal|work|職場|仕事|guest|ゲスト|\[?inprivate\]?|(?:profile|person|プロファイル|ユーザー) ?\d+)",
                     re.IGNORECASE)
MORE_PAGES = re.compile(r"(?:\s+and \d+ more pages?|\s*(?:と|、)\s*他\s*\d+\s*(?:個の)?ページ)$", re.IGNORECASE)
SEPARATOR = re.compile(r"\s+[-–—]\s+")  # " - " (Chrome, Edge), " — " (Firefox)
INVISIBLE = dict.fromkeys(map(ord, "​‌‍‎‏﻿"))  # "Microsoft​ Edge" has a zero-width space

NOT_VIEWERS = ("facebook", "notebook", "bookmark", "booking", "macbook", "workbook", "onenote", "- excel")
# Words of a reading program that name none: a title with one of them as a word looks like a viewer's. No store or
# viewer is named anywhere in TASlation: which window is the reader's viewer is learned on the reader's computer
# (`taslation.viewerparts`).
VIEWER_WORDS = ("book", "books", "ebook", "ebooks", "電子書籍", "本棚")
# What ends a word or segment of a title: a word inside a longer run of characters (a viewer's name run into the
# Japanese words of a chat page's title, "Facebook", a store's name with "book" inside it) is not one.
EDGE = r"\s|｜:：()（）\[\]【】「」『』!！?？,，、。・☆★"
_WORDS: dict[str, re.Pattern[str]] = {}


def _word(name: str) -> re.Pattern[str]:
    """*name* as a word of a title (`EDGE`), compiled once."""
    found = _WORDS.get(name)
    if found is None:
        if len(_WORDS) > 512:
            _WORDS.clear()
        found = _WORDS[name] = re.compile(rf"(?<![^{EDGE}]){re.escape(name)}(?![^{EDGE}])", re.IGNORECASE)
    return found


def _plain(text: str) -> str:
    """*text* without zero-width characters, its spaces as single spaces, lower case: what titles are compared as."""
    return " ".join(text.translate(INVISIBLE).split()).lower()


def _is_browser_name(segment: str) -> bool:
    plain = _plain(segment)
    return any(plain == name or plain.startswith(name + " ") for name in BROWSER_NAMES)


def tab_title(title: str, class_name: str = "") -> str:
    """The title of the tab a browser window shows: the part of *title* before the browser's own name ("<tab> -
    Google Chrome", "<tab> — Mozilla Firefox"), without the profile Edge names before its own ("<tab> - 個人 -
    Microsoft Edge") or what follows it, nor Edge's "and 2 more pages". The whole *title* for a window of another
    *class_name* than a browser's (`BROWSER_CLASSES`), and for a browser window that names no browser (an app
    window, Electron)."""
    return browser_tab(title) if class_name in browser_classes() else title.strip()


def browser_tab(title: str) -> str:
    """`tab_title` of a title known to be a browser window's, or one whose window is not known: all of *title* when
    it names no browser."""
    parts = SEPARATOR.split(title.strip())
    at = next((i for i in range(len(parts) - 1, 0, -1) if _is_browser_name(parts[i])), None)
    if at is None:
        return title.strip()
    parts = parts[:at]
    if len(parts) > 1 and PROFILE.fullmatch(_plain(parts[-1])):
        parts = parts[:-1]
    return MORE_PAGES.sub("", " - ".join(parts)).strip()


def taskbar_title(window: "WindowInfo") -> str:
    """What a list to choose a window from calls *window*, as its taskbar button does: a browser window by the title of
    the tab it shows and the browser's name ("<tab> - Google Chrome": without the profile Edge names before its own,
    nor its "and 2 more pages": `browser_tab`), any other by its title; its spaces as single spaces, without
    zero-width characters."""
    title = " ".join(window.title.translate(INVISIBLE).split())
    if window.class_name not in browser_classes():
        return title
    parts, marks = SEPARATOR.split(title), SEPARATOR.findall(title)
    at = next((i for i in range(len(parts) - 1, 0, -1) if _is_browser_name(parts[i])), None)
    if at is None:
        return title
    tab = browser_tab(title)
    return f"{tab} {marks[at - 1].strip()} {parts[at]}" if tab else parts[at]


def _has_word(text: str, name: str) -> bool:
    return _word(name).search(text.translate(INVISIBLE)) is not None


def looks_like_viewer(window: "WindowInfo | str") -> bool:
    """The window to choose when none was named: a book viewer by what was learned on this computer
    (`viewerparts.remembered`: a viewer's part at the start or the end of its tab title, a window chosen as the
    viewer before), or a title (a browser window's: its tab's, `tab_title`) with a viewer's part or a reading word
    (`VIEWER_WORDS`: "book", ...) as a word, or that ends as a window chosen before did with another book before it
    (`viewerparts.shares_an_end`). Not where the word is part of a longer run of characters (a chat page whose title
    runs the viewer's name into other words), nor a Facebook page, a notebook, the browser's bookmarks or an Excel
    workbook such as "Book1 - Excel" (`NOT_VIEWERS`), unless it was learned."""
    from .. import viewerparts

    if viewerparts.remembered(window):
        return True
    title = window.tab_title if isinstance(window, WindowInfo) else window
    low = _plain(title)
    if any(word in low for word in NOT_VIEWERS):
        return False
    memory = viewerparts.current()
    return (any(_has_word(title, name) for name in (*VIEWER_WORDS, *memory.parts))
            or viewerparts.shares_an_end(" ".join(title.split()), memory))


def viewer_rank(window: WindowInfo) -> int | None:
    """How surely *window* is the viewer: 0 for one the viewer by what was learned on this computer
    (`viewerparts.remembered`: chosen before by its title or its program, or a viewer's part at the start or the end
    of its tab title), 1 for another window that looks like a viewer (`looks_like_viewer`), None for the rest."""
    from .. import viewerparts

    if viewerparts.remembered(window):
        return 0
    return 1 if looks_like_viewer(window) else None


def viewer_candidates(windows: Sequence[WindowInfo]) -> list[WindowInfo]:
    """The windows that look most surely like the viewer (`viewer_rank`), in the order given: one to choose, or
    several of equal rank that only the reader can tell apart (none: no viewer is open)."""
    ranked = [(viewer_rank(w), w) for w in windows]
    best = min((rank for rank, _w in ranked if rank is not None), default=None)
    return [w for rank, w in ranked if best is not None and rank == best]


def is_browser_class(class_name: str) -> bool:
    """Whether a window of the class *class_name* is a browser's, whose title is its active tab's
    (`BROWSER_CLASSES`). A class that is not known ("": a window picked by its title alone) counts as a browser's:
    its title is checked as before."""
    return not class_name or class_name in browser_classes()


def still_the_book(win: WindowInfo, current_title: str, query: str = "", shown: bool = True) -> bool:
    """Does the window *win* (as it was picked for the book) still show it, its title being *current_title* now?

    A browser window's title is its active tab's: it is the book while that title is (`same_book_window`). Any
    other window is the viewer itself, whose title may change with every page (an image viewer names the file it
    shows, a reader the page): it is the book as long as it is there and *shown* (`window_shown`: visible, not
    minimised), whatever its title says.
    """
    if not is_browser_class(win.class_name):
        return bool(shown)
    return same_book_window(current_title, win.title, query)


def same_book_window(current_title: str, expected_title: str, query: str = "") -> bool:
    """Does a browser window that was picked for a book still show it? (A window of any other kind: `still_the_book`.)

    A browser window's title is its active tab's, so the title changes when the
    reader's tab is switched away. The title it was picked by, the query it
    matched as a word or segment of the title (not inside a longer run: the
    tab switched from "<viewer>" to a chat page "<viewer>画面翻訳アプリ" is
    another page), or the same book name (page numbers in the title do not count, wherever they are:
    `viewerparts.unpaged`) all mean the book is still there.
    """
    from .. import viewerparts

    if not current_title or not expected_title:
        return False
    if current_title == expected_title:
        return True
    q = _plain(query)
    if q and re.search(rf"(?<![^{EDGE}]){re.escape(q)}(?![^{EDGE}])", _plain(current_title)):
        return True
    return (viewerparts.book_key_from_title(current_title) == viewerparts.book_key_from_title(expected_title)
            or viewerparts.unpaged(current_title) == viewerparts.unpaged(expected_title))


# ------------------------------------------------------------------ who is in front
class Fronted(NamedTuple):
    """A window that came to the front (`ForegroundNotes`): when (``time.monotonic``), the window, its process, its
    top-level window and the one that owns it (GA_ROOTOWNER), and - for a window of this process only - its class
    name ("" for any other program's: nothing of another program is kept but that it was another)."""

    at: float
    hwnd: int
    pid: int
    root: int
    owner: int
    own_class: str


def front_owner(pid: int, tops: Sequence[int], own_pid: int, viewer: int) -> str:
    """Whose window is in front, from that window's process *pid* and its top-level windows *tops* (itself, its root,
    its owner's root): "own" (a window of this program: the see-through window, a pane, a dialog, a message box),
    "viewer" (the viewer's window *viewer*, or a popup it owns), "other" (anything else, or nothing)."""
    if pid and pid == own_pid:
        return "own"
    if viewer and viewer in tops:
        return "viewer"
    return "other"


MAX_NOTES = 512  # notes kept until they are taken (a window dragged for long gives one "moved" a step)


# ------------------------------------------------------------------ a window raised for a moment, a full screen
@dataclass
class Raised:
    """A window raised for a moment (`raise_window`): its top-level window and the window that was above it."""

    hwnd: int
    above: int


FULL_SCREEN_SLACK = 2  # pixels a window may stop short of its monitor and still fill it

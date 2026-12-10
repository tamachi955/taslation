"""The viewer's window: the list of windows (rescanned as it opens), the one the person chose in the viewer chooser
(`see_menu.ViewerDialog`: TASlation never chooses one by itself; the windows that look like the viewer only come first
and one is preselected, `offered`) or named with --window (`named_window`, watched for until it is there), the one
chosen and whether it still shows the book, the capture area set by hand (the outer
bound of what is read, the page panel found inside it read of it: `live.LiveViewMixin._find_page`), the viewer's
window shown again when it is chosen minimised (`show_minimised`) and otherwise read as it is (never moved nor
resized: `_enlarge_first`), and the offline guard's warning once it has blocked something."""

from __future__ import annotations

import time
from typing import Any, Callable, Sequence

import numpy as np

from .. import bookpage, netguard, viewerparts
from ..cache import book_key_from_title
from ..capture import (
    WINDOW_PART,
    CaptureError,
    WindowInfo,
    is_browser_class,
    list_windows,
    looks_like_viewer,
    match_windows,
    same_book_window,
    share_again,
    still_the_book,
    stop_capture,
    taskbar_title,
    unminimise_window,
    viewer_candidates,
    viewer_rank,
    window_exists,
    window_shown,
    window_title,
)
from ..detect.page_area import panel_inside
from ..i18n import _
from ..recovery import put_back_enlarged
from ..systemtexts import for_system
from . import area
from .constants import (
    PICK_NOTHING_S,
    TAB_FOLLOW_MS,
    TAB_WATCH_MS,
    VIEWER_CLOSED,
    VIEWER_RESTORED,
    WINDOW_WATCH_MS,
)
from .dialogs import caches as boxes
from .dialogs.area import AreaDialog


def show_minimised(app: Any, win: WindowInfo) -> bool:
    """The chosen viewer's window, when it is minimised, shown again as it was before (its last size, or maximised)
    and put directly behind the window of *app* (`capture.unminimise_window`: not activated, no key pressed, the
    foreground stays TASlation's; on X11 a window manager that gives it the foreground as it shows it gives it back).
    Only as a viewer is chosen: a window minimised later is waited for (`live.LiveViewMixin._say_waiting`), not
    restored again. Returns whether it was restored (never where the system has no window part)."""
    if not WINDOW_PART:
        return False
    own = getattr(app, "_own_hwnd", None)
    try:
        return unminimise_window(win.hwnd, own() if own is not None else None)
    except Exception:  # a window that went meanwhile: nothing restored
        return False


def named_window(windows: Sequence[WindowInfo], query: str) -> WindowInfo | None:
    """The window the --window *query* names (`match_windows`); when it names several, the one of them that looks
    most surely like a viewer (`viewer_candidates`) when one alone does. None when it names none (yet) or several
    that only the person can tell apart - and without a query: TASlation chooses no viewer by itself, the person does
    in the viewer chooser (`offered`)."""
    if not query.strip():
        return None
    named = match_windows(query, windows)
    if len(named) == 1:
        return named[0]
    best = viewer_candidates(named)
    return best[0] if len(best) == 1 else None


def offered(windows: Sequence[WindowInfo], chosen: WindowInfo | None = None) -> tuple[list[WindowInfo],
                                                                                      WindowInfo | None]:
    """The windows as the viewer chooser lists them, and the one it preselects. First the ones the viewer by what was
    learned on this computer (`viewer_rank` 0: chosen before by their title or their program, or a viewer's part at
    an end of the tab title; the tab chosen last first), then the others that look like a viewer (`viewer_rank` 1: a
    viewer's part or a reading word in the title), then the rest, each group in the order given (`list_windows`: the
    largest first). Preselected: *chosen*, the viewer followed, when it is listed; else the first window when it
    ranks; else none (the person picks, OK waits for it). The ranking orders and preselects only: nothing is chosen
    before the person presses OK."""
    from .. import viewerparts

    titles = [viewerparts.plain(t) for t in viewerparts.current().titles]  # (the latest last)

    def latest(win: WindowInfo) -> int:
        tab = viewerparts.plain(" ".join(win.tab_title.split()))
        return max((i for i, t in enumerate(titles) if t == tab), default=-1)

    ranks = [viewer_rank(w) for w in windows]
    order = sorted(range(len(windows)), key=lambda i: (2 if ranks[i] is None else ranks[i],
                                                       -latest(windows[i]) if ranks[i] == 0 else 0, i))
    ordered = [windows[i] for i in order]
    keep = next((w for w in ordered if chosen is not None and w.hwnd == chosen.hwnd), None)
    if keep is None and order and ranks[order[0]] is not None:
        keep = ordered[0]
    return ordered, keep


def entry_titles(windows: Sequence[WindowInfo]) -> list[str]:
    """What the viewer chooser's list says of each of *windows*: its taskbar title (`taskbar_title`), the size of
    each window beside a title that two of them share."""
    titles = [taskbar_title(w) for w in windows]
    return [f"{t}  ({w.width}x{w.height})" if titles.count(t) > 1 else t for t, w in zip(titles, windows)]


def middle_cut(text: str, fits: Callable[[str], bool], mark: str = "…") -> str:
    """*text* as it is when it *fits*, else shortened in the middle (`panes.middle_cut`: the right pane's foot cuts
    the viewer's title so too)."""
    from ..panes import middle_cut as cut

    return cut(text, fits, mark)


def another_book(left: WindowInfo, chosen: WindowInfo, query: str = "") -> bool:
    """Whether the window *chosen* in place of *left* is another book's: another window, or a title that names another
    book; not a window that shows the book of *left*, closed, again (`same_book_window`)."""
    if left.hwnd == chosen.hwnd:
        return book_key_from_title(left.title) != book_key_from_title(chosen.title)
    return window_exists(left.hwnd) or not same_book_window(chosen.title, left.title, query)



class ViewerMixin:
    """The viewer list, the chosen viewer, its area and the offline guard. A part of `app.App` (no `__init__`: the
    state it uses is made by `App.__init__`; the other parts are reached through ``self``)."""

    # ------------------------------------------------------------------ the offline guard
    def _guard_blocked(self) -> int:
        """How many connection attempts the offline guard blocked in this session (0 when it is off; its state for a
        report is in Copy details: `errorlog.guard_line`)."""
        st = netguard.state()
        if st is None or not st.installed:
            return 0
        return len(st.blocked)

    def _sync_guard(self) -> None:
        """Once the offline guard has blocked a connection attempt, the status bar says so until the window closes."""
        blocked = self._guard_blocked()
        text = ""
        if blocked:
            text = _("TASlation blocked {blocked} attempt(s) to reach the internet. Nothing left this computer; you need do nothing.").format(
                blocked=blocked)
        if self.guard_var.get() != text:
            self.guard_var.set(text)
            if hasattr(self, "status_label"):  # the warning takes room from the status line
                self.after_idle(self._wrap_status)

    # ------------------------------------------------------------------ windows
    def refresh_windows(self, select: str | None = None) -> None:
        """The list of windows as they are now, the viewer followed kept; the window *select* names (--window, or
        the one the window was started with while it follows none: `named_window`) chosen. Nothing else is chosen:
        without a name the person chooses in the viewer chooser (`see_menu.ViewerDialog`). (On a system without the
        window's part, `capture.WINDOW_PART`, the status line says so.)"""
        if not WINDOW_PART:
            self.say("Window capture needs Windows; use `taslation translate IMAGE` on this OS.")
            return
        self.windows = list_windows()
        self.window_box["values"] = [w.label() for w in self.windows]
        target: WindowInfo | None = None
        if not select and self.selected:
            target = next((w for w in self.windows if w.hwnd == self.selected.hwnd), None)
        named = False
        query = select or ("" if self.selected is not None else getattr(self, "window_query", ""))
        if target is None and query:
            target = named_window(self.windows, query)
            named = target is not None
        if target is not None:
            self.window_box.current(self.windows.index(target))
            self._on_window_selected(named=named)

    def _rescan_windows(self) -> None:
        """The viewer list as it opens: the windows as they are now, the chosen one kept. When the chosen window was
        closed, a window showing its book again (reopened) is chosen in its place - only for a viewer named with
        --window: else the person chooses again in the viewer chooser, the new window preselected there."""
        if not WINDOW_PART:
            return
        try:
            new = list_windows()
        except Exception:  # the list stays as it was
            return
        if [(w.hwnd, w.label()) for w in new] == [(w.hwnd, w.label()) for w in self.windows]:
            return
        self.windows = new
        self.window_box["values"] = [w.label() for w in new]
        if self.selected is not None:
            index = next((i for i, w in enumerate(new) if w.hwnd == self.selected.hwnd), None)
            if index is None and getattr(self, "window_query", "") and not window_exists(self.selected.hwnd):
                index = next((i for i, w in enumerate(new)
                              if same_book_window(w.title, self.selected.title, self.window_query)), None)
                if index is not None:
                    self.window_box.current(index)
                    self._on_window_selected()
                return
            if index is not None:
                self.window_box.current(index)

    def _watch_windows(self) -> None:
        """With a viewer named (--window) and none followed: every 2 s, look for the window named and choose it
        (`named_window`), so that one opened after TASlation, or again after it was closed, is chosen. Without a name
        nothing is watched for: the viewer chooser is on the screen (`see_menu.chooser_tick`). The list is left alone
        while it is open or a dialog holds the window."""
        if not WINDOW_PART or self.selected is not None or not getattr(self, "window_query", ""):
            return
        try:
            if not self.tk.call("grab", "current") and named_window(list_windows(), self.window_query) is not None:
                self.refresh_windows(select=self.window_query)
        except Exception:  # a failed scan must not end the watch
            pass
        if self.selected is None:
            self.after(WINDOW_WATCH_MS, self._watch_windows)

    def _on_window_selected(self, picked: bool = False, named: bool = False, same_book: bool = False) -> None:
        """A viewer chosen in the Viewer list (*picked*: by the person, in the viewer chooser or the toolbar's list;
        *named*: by the --window the person gave; else the list shown again, the viewer kept; *same_book*: a window
        that shows the book of the one before, its tab dragged out of it, `_tab_moved_out`: the book's name stays):
        remembered for the next start (`_learn_viewer`, viewers.json; a browser window picked that is no viewer known
        here only once a frame under its tab was judged a page of a book: `_pick_trial`, `_pick_lets`,
        `_known_viewer`), its book (the name its title gives:
        `_title_book`) and area, its line on the status line (the right pane's foot names it all the time:
        `seethrough.right_rows`), its window shown
        again when it is minimised (`show_minimised`) and looked at once as it is (`_enlarge_first`), and the window
        followed; once it has settled whether it draws while covered is found out (`_learn_covered_soon`). A window
        chosen again keeps what it has."""
        idx = self.window_box.current()
        if idx < 0 or idx >= len(self.windows):
            return
        before, chosen = getattr(self, "selected", None), self.windows[idx]
        same = before is not None and before.hwnd == chosen.hwnd
        if same and getattr(self, "busy", False):
            self.selected = chosen  # (the list again, a language switch: the area of the job under way stays as it is)
            return
        left = before if before is not None else getattr(self, "_viewer_closed", None)
        self._viewer_closed = None
        if left is not None and not same_book and not getattr(self, "_book_given", False) and another_book(
                left, chosen, getattr(self, "window_query", "")):
            self._book_edited = False  # the name given to the book before does not go on to this one
        if before is not None and not same:
            self._viewer_left()
        self.selected = chosen
        if picked:  # (a Wayland session: the window to read shared anew, the desktop's dialog asking which)
            share_again()
        # a browser window the person picked is on trial until a frame under its tab is judged a page of a book
        # (`_pick_lets`): nothing of it is read or learned before; the trial goes on, nothing learned, as the window
        # shows another tab taken for the viewer's (`_tab_of`, followed: chosen again) or the book's tab is moved out
        # (*same_book*), and ends with another window chosen. A viewer known here (`_known_viewer`) is never on trial
        self._viewer_known = self._known_viewer(chosen) if is_browser_class(chosen.class_name) else ""
        trial = picked and is_browser_class(chosen.class_name) and not self._viewer_known
        going_on = (not picked and (same or same_book) and getattr(self, "_pick_trial", None) is not None
                    and not self._viewer_known)
        if trial or going_on:
            self._pick_trial = {"since": time.monotonic()}  # (the wait for a page under its tab begins again)
        else:
            self._pick_trial = None
        self._pick_nothing = False
        if trial:
            self._learn_viewer(chosen, True, trial=True)
        elif (picked or not same) and not going_on:
            self._learn_viewer(chosen, picked or named)
        self._seen_title = chosen.title
        restored = show_minimised(self, chosen) if picked or not same else False
        if not self._book_edited:
            self.book_var.set(self._title_book(self.selected))
        else:
            self._title_name = None  # the Book box holds the reader's name: what they type says nothing of this title
        # (an image viewer's by its window class: `profile_names`; the same window chosen again keeps the area in use)
        margins = self.profiles.margins_for(self.selected)
        self._manual_area = margins is not None  # the reader's area bounds what is read; else the page is looked for
        self._hand_area = margins  # (the page panel found inside it takes over with the next frame: `_find_page`)
        self.settings.margins = margins if margins is not None else self._found_margins()
        self._auto_last = None
        self._live_thumb = None  # the next tick shows this viewer
        title = self.selected.title
        if restored:
            self.status(lambda: _(for_system(VIEWER_RESTORED)).format(title=title))
        elif margins is not None and any(margins):
            self.status(lambda: _("Viewer: {title}  (area set)").format(title=title))
        else:
            self.say("Viewer: {title}", title=title)
        self._redisplay()  # the hint for no viewer goes; this viewer's picture comes with the next look at it
        self._warm_page_models()  # (once the pipeline is there too)
        self._enlarge_first()  # looked at once, as it is
        self._learn_covered_soon()
        self._follow_viewer()  # follow = "events": this viewer's window watched, and looked at at once

    def _show_chosen(self) -> None:
        """The viewer list shows the viewer chosen (none: nothing), whatever was picked in it."""
        win = self.selected
        index = next((i for i, w in enumerate(self.windows) if win is not None and w.hwnd == win.hwnd), -1)
        if index >= 0:
            self.window_box.current(index)
        else:
            self.window_box.set(win.label() if win is not None else "")

    def _viewer_gone(self) -> None:
        """The chosen viewer's window was closed: it is left as when another is chosen (`_viewer_left`), none is chosen
        any more (nothing is followed or shown: no lettering, no side pane), the status line says what to do, and the
        viewer chooser comes again (`see_menu.chooser_tick`, saying the viewer was closed) - or, for a viewer named
        with --window, the watch for it starts again (`_watch_windows`). Nothing while the window is still there."""
        win = self.selected
        if win is None or window_exists(win.hwnd):
            return
        self._viewer_left()
        self._viewer_closed = win  # what the next viewer's book is told from (`another_book`)
        self.selected = None
        self._pick_trial, self._pick_nothing = None, False  # (a pick on trial: nothing of it learned)
        self._auto_last = self._auto_candidate = None
        self._waiting = False
        self._show_chosen()
        self._follow_viewer()
        self.say(VIEWER_CLOSED)
        self._redisplay()
        self.after(WINDOW_WATCH_MS, self._watch_windows)

    def _book_in_front(self) -> bool:
        """The chosen window still shows the book: a browser window while its tab - its title is its active tab's - is
        the one chosen (`_tab_of`: "book"; what another tab brings, `_tab_seen`); any other window (an image viewer,
        whose title is the file it shows) while it is there, visible and not minimised, whatever its title
        (`capture.still_the_book`)."""
        if self.selected is None or not window_exists(self.selected.hwnd):
            return False
        hwnd = self.selected.hwnd
        title = window_title(hwnd)
        if not is_browser_class(self.selected.class_name):
            self._viewer_retitled(title)
            return still_the_book(self.selected, title, self.window_query, shown=window_shown(hwnd))
        kind = self._tab_of(title)
        self._tab_seen(kind)
        return kind == "book"

    # ------------------------------------------------------------------ the tab a browser window shows
    def _tab_of(self, title: str) -> str:
        """What the tab the chosen browser window shows, titled *title* now, is: "book" - the tab chosen (its title,
        the query, the same book's name: `capture.still_the_book`) -, "viewer" - a tab the rules learned on this
        computer take for the same viewer's (`viewerparts.viewer_tab`: a viewer's part at its start or its end, or the
        end of a window chosen before with another book before it): another book in the viewer, followed
        (`_follow_tab`) -, or "other": another tab, of which nothing is read. While the window is a pick on trial
        (`_pick_trial`: no frame under the tab it was picked with judged a page of a book) a tab that looks like a
        viewer's is "viewer" too (`capture.looks_like_viewer`: a viewer's part at an end, a title chosen before, a
        reading word): the tab picked may have been another one in front. Asked once per title."""
        win = self.selected
        query = getattr(self, "window_query", "")
        trial = getattr(self, "_pick_trial", None) is not None
        key = (win.hwnd, win.title, query, title, trial)
        memo = getattr(self, "_tab_memo", None)
        if memo is not None and memo[0] == key:
            return memo[1]
        if still_the_book(win, title, query):
            kind = "book"
        else:
            try:
                viewer = viewerparts.viewer_tab(title) or (trial and looks_like_viewer(viewerparts.tab_of(title)))
                kind = "viewer" if viewer else "other"
            except Exception:  # noqa: BLE001 - nothing known of the viewer: another tab
                kind = "other"
        self._tab_memo = (key, kind)
        return kind

    def _tab_now(self) -> str:
        """What the chosen window shows now (`_tab_of`; "book" for a window that is no browser's, none chosen or one
        gone: no tab to tell of), what follows from it done (`_tab_seen`). Asked at each tick of the see-through
        window (`seethrough.tick`) and before each capture (`live.LiveViewMixin._capture`)."""
        win = self.selected
        if win is None or not is_browser_class(win.class_name) or not window_exists(win.hwnd):
            kind = "book"
        else:
            kind = self._tab_of(window_title(win.hwnd))
        self._tab_seen(kind)
        return kind

    def _tab_seen(self, kind: str) -> None:
        """The chosen window's tab as it is now (*kind*, `_tab_of`). Another tab come ("other"): the follow under way
        ends (a page started early on a frame of it is dropped with it: `live.LiveViewMixin._end_follow`; with the
        following of the turns, its picture whose frame is not confirmed: `TurnFollowMixin._turns_away`), nothing of
        it is captured for reading (`OtherTab`), the lettering hides and takes no mouse (`SeeThrough.set_away`), the
        right pane says so in one line (`seethrough.right_rows`), nothing is learned of it, and every TAB_WATCH_MS a
        window of the same browser that shows the book's tab - the tab dragged out - is looked for (`_tab_moved_out`).
        A page job under way and the pages behind go on: their lines are the book's. The book's tab back: looked at at
        once. Another book of the same viewer ("viewer"): followed (`_follow_tab`). A pick on trial waits for a page
        (`_pick_wait`)."""
        self._pick_wait(kind)
        before = getattr(self, "_tab_kind", "book")
        self._tab_kind = kind
        self._tab_away = kind == "other"
        if kind != before:
            if before == "book":
                self._end_follow()
                away = getattr(self, "_turns_away", None)  # (the following of the turns' picture not confirmed)
                if away is not None:
                    away()
            elif kind == "book":
                self._look_soon()
            self._tab_watch_at = time.monotonic() + TAB_FOLLOW_MS / 1000  # (the window dragged out comes soon after)
        if kind == "viewer" and not getattr(self, "_tab_following", False):
            self._tab_following = True
            self.after(0, self._follow_tab)
        elif kind == "other" and time.monotonic() >= getattr(self, "_tab_watch_at", 0.0):
            self._tab_watch_at = time.monotonic() + TAB_WATCH_MS / 1000
            self.after(0, self._tab_moved_out)

    def _follow_tab(self) -> None:
        """The chosen browser window's tab shows another book of the same viewer (`_tab_of`: "viewer"): the window is
        chosen again as it is now (`_on_window_selected`: the book its title names, its area, a look at once; nothing
        is learned of it) - once no page job runs (the job of the book before is that book's, and ends first)."""
        self._tab_following = False
        win = self.selected
        if win is None or not window_exists(win.hwnd) or self._tab_of(window_title(win.hwnd)) != "viewer":
            return
        if getattr(self, "busy", False):
            self._tab_following = True
            self.after(TAB_FOLLOW_MS, self._follow_tab)
            return
        self._choose_listed(lambda w: w.hwnd == win.hwnd)

    def _tab_moved_out(self) -> None:
        """While the chosen browser window shows another tab: a window of the same browser (its program and class)
        whose tab is the book's (`capture.still_the_book` against the tab chosen) - the book's tab dragged out into a
        window of its own - becomes the viewer followed in its place (`_on_window_selected`), once no page job runs."""
        win = self.selected
        if win is None or not getattr(self, "_tab_away", False) or getattr(self, "busy", False):
            return
        query = getattr(self, "window_query", "")
        self._choose_listed(lambda w: w.hwnd != win.hwnd and w.class_name == win.class_name
                            and w.program == win.program and still_the_book(win, w.title, query), same_book=True)

    def _choose_listed(self, wanted: Callable[[WindowInfo], bool], same_book: bool = False) -> bool:
        """The windows listed again, and the first one *wanted* takes chosen as the viewer (`_on_window_selected`, as
        the list shown again does: not a pick of the reader's; *same_book*: it shows the book of the one before).
        Whether one was."""
        try:
            windows = list_windows()
        except Exception:  # noqa: BLE001 - looked for again later
            return False
        found = next((i for i, w in enumerate(windows) if wanted(w)), None)
        if found is None:
            return False
        self.windows = windows
        self.window_box["values"] = [w.label() for w in windows]
        self.window_box.current(found)
        self._on_window_selected(same_book=same_book)
        return True

    # ------------------------------------------------------------------ a browser window picked, on trial
    def _known_viewer(self, win: WindowInfo) -> str:
        """Whether the browser window *win* is a viewer known on this computer - then a pick of it is never on trial
        (`_on_window_selected`): "area" where an area was set by hand for it (File > Set the reading area by hand..., or
        the command line: its capture profile in profiles.json, under the viewer's name its title gives, holds margins:
        `pagekeys.Profiles.margins_for`); "read" where a book was read in it before by what viewers.json remembers
        (`viewerparts.remembered`: its tab title is one chosen before - a browser window picked is remembered only
        once lettering was read under its tab, `_pick_read` - or a segment at its start or end is a viewer's part
        learned there; `viewerparts.viewer_tab`: it ends as a title chosen before did, another book before it -
        another book of the same viewer); "" for none. Another tab later is never read for it (`_tab_of`)."""
        try:
            profiles = getattr(self, "profiles", None)
            if profiles is not None and profiles.margins_for(win) is not None:
                return "area"
            return "read" if viewerparts.remembered(win) or viewerparts.viewer_tab(win.title) else ""
        except Exception:  # noqa: BLE001 - nothing known of it: a pick of it is on trial
            return ""

    def _pick_lets(self, image: Any, asked: bool = False) -> bool:
        """Whether the viewer's frame *image* may be read (a page about to be taken: `live.LiveViewMixin._on_new_page`,
        `_early_allowed`; *asked*: Translate pressed, `jobs.JobsMixin.translate_now`). Always, but while the browser
        window the person picked is on trial (`_pick_trial`): then the layout of the frame's capture area is judged
        first (`bookpage.judge`, each frame once). "book" - a drawing in panels with lettering in bubbles - is read,
        and lettering read there ends the trial (`_pick_read`: the window as it is then learned as a pick is, under
        the tab it was chosen with). "not" - a blank tab, a page of text with no picture - reads nothing, and the right
        pane says at once that no page is found in this tab and how to choose the window again (`_pick_nothing`,
        PICK_NO_PAGE; where the tab shows no page for the panes to stand beside, they stand in the viewer's window:
        `seethrough.panes_tick`). "unsure" reads nothing and waits for the next page - a page turned, the same page
        drawn sharper -, judged in its turn (`_pick_wait`: PICK_NO_PAGE after PICK_NOTHING_S). Translate pressed
        reads the frame on show whatever it was judged (not judged then), and lettering read so ends the trial; a
        frame captured as another tab came is never read."""
        trial = getattr(self, "_pick_trial", None)
        if trial is None:
            return True
        win = getattr(self, "selected", None)
        if win is not None and not self._pick_tab_kept(win):
            return False  # (another tab came since the frame was asked for: `_tab_now` tells of it at its next look)
        if asked:
            trial["asked"], self._pick_nothing = True, False  # (the person asked: read; lettering ends the trial)
            return True
        try:
            rgb = np.asarray(image.convert("RGB"))
            left, top, right, bottom = self._area_box(image)
            if right - left >= 20 and bottom - top >= 20:
                rgb = rgb[top:bottom, left:right]
            key = bookpage.digest(rgb)
            if trial.get("key") != key:
                trial["key"], trial["verdict"] = key, bookpage.judge(rgb)
        except Exception:  # noqa: BLE001 - not judged: read, and a page with lettering ends the trial (`_pick_read`)
            trial["asked"] = True
            return True
        verdict = trial["verdict"]
        if verdict == "book":
            trial["asked"], self._pick_nothing = True, False
            return True
        self._pick_wait("book")  # (a frame is captured only with that tab in front: the right pane's line as it is now)
        return False

    def _pick_wait(self, kind: str) -> None:
        """(each look at the chosen window's tab: `_tab_seen`, *kind* what it shows) While the browser window the
        person picked is on trial (`_pick_trial`): the right pane says that no page with text is found in this tab
        and how to choose the window again (`seethrough.right_rows`: `_pick_nothing`, PICK_NO_PAGE) while that tab is
        in front with its last frame judged no page of a book (`_pick_lets`: "not"), or once it has been in front
        PICK_NOTHING_S with no page job under way (a frame "unsure", or none to judge). Another tab in front or a page
        job begins the wait again. Once it says so, the page box found in that tab's frames meanwhile is no book's: it
        is forgotten (`live.LiveViewMixin._forget_page_area`), and none is looked for while it says so (`_find_page`)."""
        trial = getattr(self, "_pick_trial", None)
        if trial is None:
            self._pick_nothing = False
            return
        now = time.monotonic()
        if kind != "book" or getattr(self, "busy", False):
            trial["since"] = now
        judged_not = trial.get("verdict") == "not"
        was = bool(getattr(self, "_pick_nothing", False))
        self._pick_nothing = kind == "book" and (judged_not or now - trial["since"] >= PICK_NOTHING_S)
        forget = getattr(self, "_forget_page_area", None)
        if self._pick_nothing and not was and forget is not None:
            forget()

    def _pick_read(self, result: Any) -> None:
        """A page job's page shown (*result*, `jobs`' "result") while the browser window the person picked is on trial
        (`_pick_trial`) - a page judged a book's, or "unsure" and read as Translate asked (`_pick_lets`: *asked*): one
        with lettering (a region) ends the trial while the window still shows the tab it was chosen with (`_tab_of`
        of its title now: "book"), the window as it is learned as a pick is (`_learn_viewer`); one without, or one
        read as another tab came (its title in front now: followed, `_tab_seen`, and the trial goes on), begins the
        wait for a page again (`_pick_wait`). (Learned on the frame's verdict alone, the first page of the book's tab
        brought to the front, captured before its title was seen, had the title of the tab picked with learned.)"""
        trial = getattr(self, "_pick_trial", None)
        if trial is None or not trial.get("asked"):
            return
        trial["asked"] = False
        self._pick_nothing = False
        win = getattr(self, "selected", None)
        if not getattr(result, "regions", None) or win is None or not self._pick_tab_kept(win):
            trial["since"] = time.monotonic()
            return
        self._pick_trial = None
        self._learn_viewer(win, True)

    def _pick_tab_kept(self, win: WindowInfo) -> bool:
        """Whether the browser window *win* shows now the tab it was chosen with (`_tab_of` of its title read again:
        "book")."""
        try:
            return self._tab_of(window_title(win.hwnd)) == "book"
        except Exception:  # noqa: BLE001 - (the window gone meanwhile) not the tab chosen
            return False

    # ------------------------------------------------------------------ what is learned of the viewer
    def _learn_viewer(self, win: WindowInfo, by_reader: bool, trial: bool = False) -> None:
        """*win* is the viewer now: remembered for the next start, and its title set beside the titles of the windows
        chosen before (`viewerparts.chosen`: what they end alike with is the viewer's). The reader choosing another
        window (*by_reader*) while the one chosen last has given no page yet says that one was not the viewer: it is
        not remembered, nor what its choice taught (`viewerparts.corrected`). *trial*: a browser window the person
        picked, of which nothing is learned until a frame under its tab is judged a page of a book (`_pick_lets`)."""
        unread = getattr(self, "_viewer_unread", None)
        learned: list[str] = []
        try:
            if by_reader and unread is not None and unread[0].hwnd != win.hwnd:
                viewerparts.corrected(*unread)
            if not trial:
                learned = viewerparts.chosen(win)
        except Exception:  # noqa: BLE001 - nothing learned: the viewer is read all the same
            pass
        if trial:
            if unread is not None and unread[0].hwnd != win.hwnd:
                self._viewer_unread = None  # (forgotten: what the trial teaches comes with its page)
            return
        if unread is not None and unread[0].hwnd == win.hwnd:  # the same window chosen again: what it taught stands
            learned = [*unread[1], *learned]
        self._viewer_unread = (win, learned)

    def _title_book(self, win: WindowInfo) -> str:
        """The book's name the window *win*'s title gives (`viewerparts.book_for_title`: the viewer's parts left out,
        and a book kept under a fuller name or under the name an earlier version gave it found again). A name that may
        be the viewer's own is held back until the reader says what the book is called (`viewerparts.unconfirmed`:
        the start asks once). What the reader types in the Book box afterwards is learned from (`_book_named`)."""
        try:
            name = viewerparts.book_for_title(win.title, getattr(self, "store", None))
            if viewerparts.unconfirmed(win.title, name):
                viewerparts.hold(name)
        except Exception:  # noqa: BLE001 - the title as it is
            name = book_key_from_title(win.title)
        self._title_name = name
        return name

    def _book_named(self, name: str) -> None:
        """The reader gave the book the name *name* (typed in the Book box, given at its start, the colophon's taken)
        while the Book box held the name the viewer's title gave: what that says of the title is learned
        (`viewerparts.named`: segments left out are the viewer's, one put back is the book's, a one-segment title
        replaced wholly names no book). Once: the Book box holds the reader's name from then on."""
        win, title_name = getattr(self, "selected", None), getattr(self, "_title_name", None)
        name = " ".join(str(name or "").split())
        if win is None or title_name is None or not name or getattr(self, "_book_given", False):
            return
        self._title_name = None
        try:
            viewerparts.named(win.title, name)
        except Exception:  # noqa: BLE001 - nothing learned
            pass

    def _book_typed(self) -> None:
        """The Book box left (or Enter in it) after the reader typed in it: a name other than the title's is learned
        from (`_book_named`)."""
        name = " ".join(self.book_var.get().split())
        title_name = getattr(self, "_title_name", None)
        if title_name is not None and name and name != title_name and getattr(self, "_book_edited", False):
            self._book_named(name)

    def _viewer_retitled(self, title: str) -> None:
        """The title of a viewer that is no browser's, as it is now (its window is the viewer whatever its title):
        a change of it is learned from (`viewerparts.retitled`: what the titles end alike with, another book before
        it, is the viewer's)."""
        seen = getattr(self, "_seen_title", None)
        if not title or title == seen:
            return
        self._seen_title = title
        if seen:
            try:
                viewerparts.retitled(seen, title)
            except Exception:  # noqa: BLE001 - nothing learned
                pass

    def _current_window(self) -> WindowInfo | None:
        if self.selected is None or not window_exists(self.selected.hwnd):
            self._viewer_gone()
            self.refresh_windows()
        if self.selected is None:
            boxes.tell(self, _("Pick the viewer window first (open your e-book viewer, then choose it in File > Viewer...)."), icon="info")
        return self.selected

    # ------------------------------------------------------------------ the area set by hand
    def set_area(self, then: Callable[[], None] | None = None) -> None:
        """File > Set the reading area by hand...: the area dialog over a fresh capture - the reader's own area, else
        the page found so far - with the page panel found inside the rectangle shown dashed (`page_area.panel_inside`:
        what is read of it); once an area is chosen or cleared (its Clear area: `clear_area`), *then()*."""
        win = self._current_window()
        if win is None:
            return
        if self._shows_other_tab(win.hwnd):
            self._say_waiting()  # (another tab on show: nothing of it to set the area on)
            return
        self._enlarge_first()
        try:
            image = self._capture(win.hwnd)
        except CaptureError as e:
            self._capture_failed(e)
            return

        def chosen(box: tuple[int, int, int, int], size: tuple[int, int]) -> None:
            self._area_chosen(box, size)
            if then is not None:
                self.after(150, then)  # once the dialog has gone

        def cleared() -> None:
            self.clear_area()
            if then is not None:
                self.after(150, then)

        hand = getattr(self, "_hand_area", None) if self._manual_area else None
        AreaDialog(self, image, chosen if then is not None else self._area_chosen,
                   tuple(hand) if hand is not None else self.settings.margins,
                   inner=lambda box: panel_inside(image, box), clear=cleared)

    def _area_chosen(self, box: tuple[int, int, int, int], size: tuple[int, int]) -> None:
        """The reader's own area for this viewer: kept, and never replaced by a page found in the frames - it bounds
        what is read: a page panel found inside it is read of it (`_find_page`); the status line says it in words."""
        if self.selected is None:
            return
        margins = area.box_to_margins(box, size)
        if not any(margins):  # the whole window
            self.clear_area()
            return
        self._manual_area = True
        self._hand_area = margins
        self.settings.margins = margins
        self.profiles.set_margins(self.selected, margins)
        if getattr(self, "_pick_trial", None) is not None:  # (an area set in the window picked: the person's own word)
            self._pick_trial, self._pick_nothing, self._viewer_known = None, False, "area"
            self._learn_viewer(self.selected, True)
        self._auto_last = None
        self.say("Area set. Only this part of the viewer is read.")
        self._look_soon()  # Auto reads the page again, with this area

    def clear_area(self) -> None:
        """No area of the reader's: the page is looked for in the viewer's frames again (the whole window when none
        is found)."""
        self._manual_area = False
        self._hand_area = None
        if self.selected is not None:
            self.profiles.set_margins(self.selected, None)
        self.settings.margins = self._found_margins()
        self._auto_last = None
        self.say("Area cleared: TASlation looks for the page in the viewer's window by itself again (the whole window when it finds none).")
        self._look_soon()

    # ------------------------------------------------------------------ the viewer's window, as it is
    def _enlarge_first(self) -> bool:
        """As a viewer is chosen (`_on_window_selected`; a read asks again while it was not had): its window looked at
        once, as it is - TASlation never moves nor resizes it -, so that what waits for that look (early start,
        `LiveViewMixin._early_allowed`, and with it the backlog's pages) goes on. A window minimised (one
        `show_minimised` could not show again) or hidden is looked at again at the next read. Always True: the viewer
        can be read now. (The name is the one the window had when it enlarged the viewer's window first.)"""
        win = self.selected
        if win is not None and getattr(self, "_enlarge_asked", None) != win.hwnd and window_shown(win.hwnd):
            self._enlarge_asked = win.hwnd
        return True

    def _learn_covered_soon(self) -> None:
        """settle_ms after the viewer chosen has settled: whether it draws while other windows hide it wholly, found
        out with no key (`live.LiveViewMixin._learn_covered`), for the viewer chosen then."""
        win = self.selected
        if win is None or not hasattr(self, "_learn_covered"):
            return
        hwnd = win.hwnd
        self.after(self.settings.settle_ms, lambda: self._learn_covered(hwnd))

    def _put_back_left_enlarged(self) -> None:
        """At the start: a viewer's window a session of an older version left enlarged - it ended without closing the
        window - put back (`recovery.put_back_enlarged`)."""
        try:
            put_back_enlarged(self.settings.state_dir)
        except OSError:
            pass

    def _viewer_left(self) -> None:
        """Another viewer is being chosen: the next viewer starts afresh."""
        self._black_watch = None
        self._enlarge_asked = None
        self._lower_viewer()
        stop_capture()

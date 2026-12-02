"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the windows GitHub's runner image leaves on the desktop, minimised
before a stand-in run (`standin_e2e.py`) begins its scenarios.

What the image leaves (measured 2026-12-02 on windows-2025 from a stand-in job's evidence, `runner_evidence`): a
Windows Terminal window (CASCADIA_HOSTING_WINDOW_CLASS, WindowsTerminal.exe, started with OpenConsole.exe beside the
runner's agent two minutes before the job's step), a console window, and the Performance Options dialog of
SystemPropertiesPerformance.exe (#32770). Depending on the machine the terminal is the window in front when the
scenarios begin, and it lies where the side panes of a viewer on the left half would be: the run's verdict on where
the keys are and on the panes would judge the image, not TASlation.

ON GITHUB'S RUNNERS ONLY. Nothing is looked at or touched unless both hold, looked at again before anything is
minimised: the environment's GITHUB_ACTIONS is "true" and the tool was given `SWITCH`, which only the workflow passes
(.github/workflows/gpu-checks.yml, the stand-in jobs). On a developer's computer every window is the person's own and
is never touched.

`before` notes the visible top-level windows as the run begins (before the stand-in browser and TASlation start);
`tidy`, once both are up and before the window in front is read for the run, minimises without activation
(SW_SHOWMINNOACTIVE: nothing closed, nothing ended) those of them that are still there - the same handle, process and
class -, not minimised yet, of neither the run's process tree nor the stand-in browser's, and of a kind in
`LEFT_BY_THE_IMAGE` alone. A window that comes later is never touched, so that the run still catches what TASlation or
the tool itself puts in front. What was minimised goes into the report (class, size, program's file name; no
title).

A window minimised without activation keeps the foreground when it had it (ci/see-30, 2026-12-03: the terminal, 160x28
on the taskbar, stayed the window in front until TASlation gave the viewer the foreground, after the keys' first look):
so when, after the minimising, the window in front is one of those the tidy minimised, the foreground is given to the
stand-in's window - the desktop's (the shell's window) when there is none -, as TASlation gives the viewer the
foreground and the tool's cover takes it (`hand_over`), and the report says to which ("foreground"). The run's watch
then tells such a window, in front while still minimised, apart from another program's ("tidied", not "other":
`tidied_windows`, `standin_seethrough.SeeWatch`); nothing else of the run's judgement changes."""

from __future__ import annotations

import ctypes
import os
from typing import Any, Callable

SWITCH = "--tidy-runner-desktop"
# what the runner image leaves on the desktop: (window class, the program's file name - None: any program's)
LEFT_BY_THE_IMAGE: tuple[tuple[str, str | None], ...] = (
    ("CASCADIA_HOSTING_WINDOW_CLASS", None),  # Windows Terminal
    ("ConsoleWindowClass", None),  # a console window
    ("#32770", "SystemPropertiesPerformance.exe"),  # the Performance Options dialog
)
SW_SHOWMINNOACTIVE = 7
_user32: Any = None
_tidied: set[int] = set()  # the handles of the windows the last `tidy` minimised (`tidied_windows`)


def _u() -> Any:
    global _user32
    if _user32 is None:
        from ctypes import wintypes

        _user32 = ctypes.WinDLL("user32", use_last_error=True)
        for name in ("IsIconic", "IsWindow", "IsWindowVisible", "BringWindowToTop", "SetForegroundWindow"):
            getattr(_user32, name).argtypes = [wintypes.HWND]
        _user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        _user32.GetForegroundWindow.restype = wintypes.HWND
        _user32.GetShellWindow.restype = wintypes.HWND
        _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        _user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        _user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    return _user32


def refusal(asked: bool) -> str | None:
    """Why nothing may be minimised (*asked*: the tool's `SWITCH` given), or None when it may: on one of GitHub's
    runners with the switch, both."""
    if not asked:
        return f"no {SWITCH}"
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return "not on GitHub's runners (GITHUB_ACTIONS is not \"true\"): this computer's windows are never touched"
    return None


def windows_now(table: list[tuple[int, int, str]] | None = None) -> list[dict[str, Any]]:
    """The visible top-level windows now, the top first: handle, process, class, the program's file name, size and
    whether minimised (no title)."""
    import runner_evidence
    import standin_seethrough as ss
    import standin_viewer

    table = standin_viewer.process_names() if table is None else table
    images = {pid: image for pid, _parent, image in table}
    out = []
    for hwnd in runner_evidence.top_windows():
        pid = ss.window_pid(hwnd)
        out.append({"hwnd": int(hwnd), "pid": pid, "class": ss._class_of(hwnd), "image": images.get(pid, ""),
                    "size": ss._size_of(hwnd), "minimised": bool(_u().IsIconic(hwnd))})
    return out


def minimise(hwnd: int) -> bool:
    """The window *hwnd* minimised without activation (nothing closed); whether it is minimised now."""
    _u().ShowWindow(int(hwnd), SW_SHOWMINNOACTIVE)
    return bool(_u().IsIconic(int(hwnd)))


def foreground() -> int:
    """The window in front now (0: none); nothing read of it."""
    return int(_u().GetForegroundWindow() or 0)


def shell_window() -> int:
    """The desktop's window (the shell's, 0: no shell running): where the foreground goes when there is no
    stand-in's window to give it to."""
    return int(_u().GetShellWindow() or 0)


def hand_over(hwnd: int) -> bool:
    """The foreground given to *hwnd*, a window on the screen and not minimised, as TASlation gives the viewer the
    foreground (`taslation.capture.windows.give_foreground`) and the tool's cover takes it (`standin_cover.take_front`):
    for a moment this thread shares its input with the thread of the window in front, which lets Windows hand the
    foreground over - no key, no click. Whether *hwnd* has it now. Called by `tidy` alone, on a runner."""
    u = _u()
    if not hwnd or not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
        return False
    front = foreground()
    if front == hwnd:
        return True
    me = ctypes.WinDLL("kernel32").GetCurrentThreadId()
    other = int(u.GetWindowThreadProcessId(front, None) or 0) if front else 0
    attached = bool(other) and other != me and bool(u.AttachThreadInput(me, other, True))
    try:
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
    finally:
        if attached:
            u.AttachThreadInput(me, other, False)
    return foreground() == hwnd


def tidied_windows() -> frozenset[int]:
    """The handles of the windows the last `tidy` minimised (none before one, or when it was refused): the run's watch
    tells one of them in front while it is minimised apart from another program's window ("tidied":
    `standin_seethrough.SeeWatch`)."""
    return frozenset(_tidied)


def give_away(tidied: set[int], standin: int) -> dict[str, Any] | None:
    """When the window in front is one of *tidied* (minimised by `tidy` just now: a window minimised without
    activation keeps the foreground it had), the foreground given to the stand-in's window *standin*, or to the
    desktop's when there is none or it would not take it (`hand_over`). None when the window in front is none of
    them (nothing done) and off GitHub's runners (nothing looked at: `refusal`); else what was tried, in its order,
    and which took it (None: neither)."""
    if refusal(True) is not None or not tidied or foreground() not in tidied:
        return None
    tried: list[str] = []
    for name, find in (("standin", lambda: int(standin or 0)), ("shell", shell_window)):
        hwnd = find()
        if not hwnd:
            continue
        tried.append(name)
        if hand_over(hwnd):
            return {"tried": tried, "given_to": name}
    return {"tried": tried, "given_to": None}


def left_by_the_image(window: dict[str, Any]) -> bool:
    """Whether *window* is of a kind the runner image leaves (`LEFT_BY_THE_IMAGE`: its class, and its program where
    the kind names one)."""
    return any(window.get("class") == kind and (image is None or str(window.get("image", "")).lower() == image.lower())
               for kind, image in LEFT_BY_THE_IMAGE)


def before(asked: bool) -> dict[str, Any] | None:
    """The windows as the run begins (`windows_now`), for `tidy`; None when not asked, ``{"refused": why}`` off the
    runners (nothing looked at)."""
    if not asked:
        return None
    refused = refusal(True)
    if refused is not None:
        return {"refused": refused}
    return {"refused": None, "windows": windows_now()}


def tidy(snapshot: dict[str, Any] | None, own_pid: int, browser: set[int], standin: int = 0,
         now: Callable[[], list[dict[str, Any]]] | None = None,
         table: list[tuple[int, int, str]] | None = None) -> dict[str, Any] | None:
    """The windows of *snapshot* (`before`) the image left, minimised (see the module's docstring): neither of the
    run's process *own_pid* and its descendants nor of the stand-in *browser*'s processes, still there with the same
    process and class, not minimised yet; then, when the window in front is one of those minimised, the foreground
    given away from it (`give_away`: to the stand-in's window *standin*, or the desktop's). The record for the
    report: why it was refused, or how many windows there were as the run began, each one minimised (class, size,
    program's file name, whether it is minimised now) and, when it was given away, to which window the foreground
    went ("foreground"). The handles of those minimised are kept for the run's watch (`tidied_windows`)."""
    import standin_viewer

    _tidied.clear()
    if snapshot is None:
        return None
    refused = snapshot.get("refused") or refusal(True)  # (looked at again: the environment may have changed)
    if refused:
        return {"refused": refused}
    table = standin_viewer.process_names() if table is None else table
    ours = standin_viewer.process_tree(own_pid, [(p, q) for p, q, _ in table]) | set(browser)
    there = {(w["hwnd"], w["pid"], w["class"]) for w in snapshot.get("windows") or []}
    done = []
    for w in (windows_now(table) if now is None else now()):
        if (w["hwnd"], w["pid"], w["class"]) not in there or w["pid"] in ours or w.get("minimised"):
            continue
        if not left_by_the_image(w):
            continue
        minimised = minimise(w["hwnd"])
        if minimised:
            _tidied.add(int(w["hwnd"]))
        done.append({"class": w["class"], "size": list(w["size"]), "image": w["image"], "minimised": minimised})
    record: dict[str, Any] = {"refused": None, "windows_before": len(snapshot.get("windows") or []),
                              "minimised": done}
    given = give_away(set(_tidied), standin)
    if given is not None:
        record["foreground"] = given
    return record

"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the browser-type stand-in viewer, its Python side.

`standin.html` beside this file is a page that draws sample pages as a browser-based e-book reader does (its
docstring says how); this module starts it in a throwaway browser window and talks to it, for
`tools/standin_e2e.py`:

* the script the page runs by itself (`Step`, `format_script`, `parse_script`): no key, no click, nothing sent to
  any window; among its steps a second tab of the browser window (`TAB_STEPS`: shown, the book's tab again, closed,
  the book's tab moved out into a window of its own - `StandinBrowser.open_held`, `show_held` -; `OTHER_TITLES`,
  `OTHER_PAGE`);
* the page's behaviour profiles (`PROFILES`, ``profile=dark|light``: two kinds of web viewer, their parts each
  switchable alone, `PROFILE_OPTIONS`, `parse_options`), off unless asked for;
* the page list and the control file, both written into a scratch folder given (`write_page_list`,
  `write_control`), never anywhere else: the list names the pictures by file URL where they are (a dataset read in
  place, or the repository's test fixtures), and no picture is copied or written;
* the browser: Chrome or Edge as found on this computer (`find_browser`), started on a scratch profile with its own
  window (`browser_command`, `StandinBrowser`) and its offer to translate the page off (`make_profile`), found
  again by the process tree it started AND the token in its title (`find_window`: a window of another process is
  never asked its title), closed with that process tree alone, and its profile deleted;
* what the page says (`parse_line`: its console lines, from the browser's log on standard error) and the cells it
  draws in its band (`decode`: which screen a captured frame shows, soft or sharp, with the spinner or black);
* the guard on what TASlation chose (`SelectionGuard`): anything but the stand-in's window stops the run;
* another TASlation running on this computer (`refuse_beside_running`: a person's own window, `pythonw.exe -m
  taslation gui`, or another run of a tool of `WINDOW_TOOLS`): the tools that open a window, take a key, start a
  translator or read on the GPU do not start beside it (exit code `REFUSED`, one line), unless told to (`BESIDE`).

Standard library, numpy and Pillow only."""

from __future__ import annotations

import ctypes
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence
from urllib.parse import quote, urlencode

HTML = Path(__file__).resolve().with_name("standin.html")
TITLE = "Stand-in reader"  # the page's title, the token after it
PAGE_LIST, CONTROL = "pages.js", "control.js"
REPLACE_TRIES_S = 2.0  # the control file's rename is tried again so long while the browser holds it open
# go, wait, next, previous, jump, flash, spinner, soft time, blur factor, mark, end, hold, keep, turn released, the
# bars shown for a while (a profile), the side arrows shown (a profile), the page slid with the pointer to the right
# and to the left (ms; to the window's edge, or "-D" CSS px), let go; another tab shown (N: 0 plain, 1 made-up
# Japanese; "-D": its title D ms late), the book's tab again (N: its title N ms before its page), the other tab
# closed, the book's tab moved out into a window of its own (`TAB_STEPS`)
OPS = "gwnpjfstbmehkuvarloxycz"
WITH_NUMBER = "gwjmh"  # steps that need a number
RANGED = "wrlx"  # steps that take a second number: a wait's range (low to high), a slide's distance, a title's lateness
TAB_STEPS = "xycz"
# the other tab (standin.html's "the tabs"): its cells' page, and its titles (a neutral one, a made-up Japanese one);
# no title holds the token, so that the window shows another tab by its title as a browser's does
OTHER_PAGE = 511
OTHER_TITLES = ("Notes", "週末の予定メモ")
CELL, CODE_X, CODE_Y = 6, 12, 12  # the page's code cells (CSS pixels from the content's top left), as standin.html
LEAD = (1, 0, 1, 0)
# the page's behaviour profiles (``profile=``) and the names of their parts, each switchable alone in the query (as
# PROFILES in standin.html, whose docstring says what each does)
PROFILES = ("dark", "light")
PROFILE_OPTIONS = ("ground", "cover", "bars", "bar_top", "bar_bottom", "bar_style", "bar_fade_ms", "bar_hide_ms",
                   "bar_key_hide", "arrows", "arrow_show", "arrow_hide_ms", "arrow_inset", "page_clicks",
                   "ground_clicks", "jump", "jump_ms", "jump_half", "half_ms", "preview", "preview_ms", "resize",
                   "resize_ms", "focus_black", "counter", "band_line_ms")
OPTION_VALUE = re.compile(r"[A-Za-z0-9_.\-]*")
DARK = 16  # a frame no brighter than this at every point looked at is black


# ---------------------------------------------------------------------------------------------------- the script
@dataclass(frozen=True)
class Step:
    """One step of the page's script: *op* one of `OPS`, *a* its number (ms, page, go, mark), *b* the end of a range
    of waits (``w6000-8000``) or a slide's distance in CSS px (``r700-120``: slid 120 px over 700 ms, not to the
    edge)."""

    op: str
    a: int | None = None
    b: int | None = None

    def __post_init__(self) -> None:
        if self.op not in OPS or len(self.op) != 1:
            raise ValueError(f"unknown step {self.op!r}")
        if self.op in WITH_NUMBER and self.a is None:
            raise ValueError(f"step {self.op!r} needs a number")
        if self.b is not None and (self.op not in RANGED or self.a is None or (self.op == "w" and self.b < self.a)):
            raise ValueError("a range is for a wait, low to high (or a slide's distance, a title's lateness)")
        if self.op in "xz" and self.a is not None and self.a >= len(OTHER_TITLES):
            raise ValueError(f"the other tab is 0 to {len(OTHER_TITLES) - 1}")
        for v in (self.a, self.b):
            if v is not None and (not isinstance(v, int) or v < 0):
                raise ValueError("numbers are whole and not negative")

    def text(self) -> str:
        return self.op + ("" if self.a is None else str(self.a)) + ("" if self.b is None else f"-{self.b}")


STEP = re.compile(r"([a-z])(\d+)?(?:-(\d+))?")


def format_script(steps: Iterable[Step]) -> str:
    return ",".join(s.text() for s in steps)


def parse_script(text: str) -> list[Step]:
    out = []
    for part in (p.strip() for p in text.split(",")):
        if not part:
            continue
        m = STEP.fullmatch(part)
        if m is None:
            raise ValueError(f"bad step {part!r}")
        out.append(Step(m.group(1), None if m.group(2) is None else int(m.group(2)),
                        None if m.group(3) is None else int(m.group(3))))
    return out


# ---------------------------------------------------------------------------------------------------- the files
def file_url(path: Path) -> str:
    """A file URL for *path* (absolute), its characters quoted as a browser wants them."""
    p = Path(path).resolve().as_posix()
    return "file:///" + quote(p.lstrip("/"), safe="/:")


def _inside(folder: Path, name: str) -> Path:
    folder = Path(folder).resolve()
    path = (folder / name).resolve()
    if path.parent != folder:
        raise ValueError("the stand-in writes into its scratch folder only")
    return path


def write_page_list(folder: Path, pictures: Sequence[Path | tuple[Path, str]]) -> Path:
    """The page list (`PAGE_LIST`) in the scratch *folder*, which must exist: a script that hands the page the file
    URLs of *pictures* (each a path, or a path and a flip, "h", "v" or "hv"), in reading order. Nothing else is
    written, no picture is copied."""
    files = []
    for item in pictures:
        path, flip = (item if isinstance(item, tuple) else (item, ""))
        files.append({"url": file_url(Path(path)), "flip": flip} if flip else {"url": file_url(Path(path))})
    target = _inside(folder, PAGE_LIST)
    target.write_text("standinPages(" + json.dumps({"files": files}) + ");\n", encoding="utf-8")
    return target


def write_control(folder: Path, go: int = 0, band: int | None = None, hold: int | None = None,
                  sharp: int | None = None, turns: int | None = None, tab: int | None = None,
                  out: tuple[int, int] | None = None) -> Path:
    """The control file (`CONTROL`) in the scratch *folder*: how far the page's script may go (*go*), the height
    of its band (CSS pixels; None: as it is), and, for a script that has them, how far its holds may go (*hold*,
    ``hN``), how many of its turns kept soft may be drawn sharp (*sharp*, ``kN``), the turns released so far
    for its ``u`` steps (*turns*), for a page started with ``tab=N``, the word to show that other tab (*tab* 1), and
    for the book's own window (``held=1``) the word to go on in it (*out*: the screen the first window showed and the
    step after its ``z``); None: not in the file. Written whole at once (a file beside it renamed over it);
    while the browser has the file open for a read, Windows refuses the rename, and it is tried again for up to
    REPLACE_TRIES_S (a run stopped on it at its first release once)."""
    target = _inside(folder, CONTROL)
    data: dict[str, int] = {"go": int(go)}
    if band is not None:
        data["band"] = int(band)
    if hold is not None:
        data["hold"] = int(hold)
    if sharp is not None:
        data["sharp"] = int(sharp)
    if turns is not None:
        data["turns"] = int(turns)
    if tab is not None:
        data["tab"] = int(tab)
    if out is not None:
        data.update({"out": 1, "at": int(out[0]), "to": int(out[1])})
    temporary = _inside(folder, CONTROL + ".new")
    temporary.write_text("standinControl(" + json.dumps(data) + ");\n", encoding="utf-8")
    end = time.monotonic() + REPLACE_TRIES_S
    while True:
        try:
            os.replace(temporary, target)
            return target
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(0.02)


def parse_options(texts: Iterable[str]) -> dict[str, str]:
    """``NAME=VALUE`` words (a profile's parts, `PROFILE_OPTIONS`) as a dict; a name not known or a value with other
    than letters, digits, ``_ . -`` refused."""
    out: dict[str, str] = {}
    for text in texts:
        name, sep, value = str(text).partition("=")
        name = name.strip()
        if not sep or name not in PROFILE_OPTIONS or not OPTION_VALUE.fullmatch(value.strip()):
            names = ", ".join(PROFILE_OPTIONS)
            raise ValueError(f"not a profile option: {text!r} (NAME=VALUE, NAME one of {names})")
        out[name] = value.strip()
    return out


def page_url(token: str, steps: Sequence[Step], folder: Path, seed: int = 1, band: int = 54,
             soft: tuple[int, int] = (150, 400), factor: int = 6, flash_ms: int = 800, layout: str = "auto",
             soft_first: bool | None = None, slider: int = 0, profile: str = "",
             options: dict[str, Any] | None = None, start_tab: int | None = None, held: bool = False,
             lead: int = 0, at: int = 0) -> str:
    """The stand-in page's URL: the page itself (`HTML`), its token, the page list and the control file in the
    scratch *folder*, its draws; the script in the hash. *soft_first* False (``soft_first=0`` in the query): the page
    draws every turn sharp at once and nothing after it; *slider* 1 or 2 (``slider=N``): the page slider under the
    page, 2 with the pages drawn as its knob is dragged (standin.html says how). *profile* "dark" or "light"
    (``profile=``): it behaves as that kind of web viewer, each of its parts in *options* (`PROFILE_OPTIONS`) given
    another value; a profile draws every turn sharp at once unless *soft_first* is True (``soft_first=1``).
    *start_tab* 0 or 1 (``tab=N``): the other tab on show from the start, once the control file's ``tab`` says so;
    *held* (``held=1``): the book's own window, opened at the start and waiting for the book's tab to be moved out
    into it (the script's ``z``, the control file's *out*); *lead* N ms (``lead=N``): each n and p of the script said
    first (``ev=lead``) and made N ms later, a key's notice for the driver to hand the window; *at* N (``at=N``): the
    page opens on the screen holding page N of its list (from 0), the pages before it there to turn back to. With none
    of them the URL is what it always was."""
    if lead < 0:
        raise ValueError("lead is 0 or more ms")
    if at < 0:
        raise ValueError("at is a page of the list, from 0")
    if slider not in (0, 1, 2):
        raise ValueError("slider is 0, 1 or 2")
    if start_tab is not None and start_tab not in range(len(OTHER_TITLES)):
        raise ValueError(f"the other tab is 0 to {len(OTHER_TITLES) - 1}")
    if (start_tab is not None or held) and profile:
        raise ValueError("the tabs are a stand-in's without a profile")
    if start_tab is not None and held:
        raise ValueError("the book's own window starts with the book's tab to come, not another tab")
    if profile not in ("", *PROFILES):
        raise ValueError(f"profile is one of {PROFILES} or none")
    options = dict(options or {})
    if options and not profile:
        raise ValueError("options are a profile's")
    parse_options(f"{k}={v}" for k, v in options.items())
    folder = Path(folder).resolve()
    if profile:
        first = {"soft_first": 1} if soft_first else {}
    else:
        first = {} if soft_first is None or soft_first else {"soft_first": 0}
    query = urlencode({"token": token, "pages": file_url(folder / PAGE_LIST), "control": file_url(folder / CONTROL),
                       "seed": seed, "band": band, "soft_min": soft[0], "soft_max": soft[1], "factor": factor,
                       "flash_ms": flash_ms, "layout": layout, **first,
                       **({"slider": slider} if slider else {}), **({"profile": profile} if profile else {}),
                       **{k: options[k] for k in PROFILE_OPTIONS if k in options},
                       **({"tab": start_tab} if start_tab is not None else {}),
                       **({"held": 1} if held else {}), **({"lead": int(lead)} if lead else {}),
                       **({"at": int(at)} if at else {})})
    return file_url(HTML) + "?" + query + "#s=" + format_script(steps)


# ---------------------------------------------------------------------------------------------------- the browser
BROWSERS = {
    "chrome": [r"Google\Chrome\Application\chrome.exe"],
    "edge": [r"Microsoft\Edge\Application\msedge.exe"],
}


def find_browser(prefer: str = "auto") -> tuple[str, Path] | None:
    """(name, program) of Chrome or Edge on this computer (*prefer* "chrome", "edge" or "auto": Chrome first, as the
    engine the browser-type readers are checked on), or None."""
    names = ["chrome", "edge"] if prefer == "auto" else [prefer]
    roots = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    for name in names:
        for root in (r for r in roots if r):
            for part in BROWSERS.get(name, []):
                path = Path(root) / part
                if path.is_file():
                    return name, path
    return None


# Flags: its own profile and window, no first-run prompt, no sync, nothing fetched in the background. The occlusion
# tracking and the timers stay as in any browser (a window wholly covered by opaque ones stops drawing, as the real
# readers' does). A flag the browser warns about in a bar over the page is left out: the bar would be in the frames.
FLAGS = ("--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-background-networking",
         "--disable-component-update", "--disable-default-apps", "--disable-extensions", "--disable-domain-reliability",
         "--disable-client-side-phishing-detection", "--metrics-recording-only", "--no-pings",
         "--disable-features=Translate,OptimizationHints,MediaRouter,AutofillServerCommunication,"
         "InterestFeedContentSuggestions,SidePanelPinning", "--proxy-server=127.0.0.1:9",
         "--enable-logging=stderr", "--v=0")


# ... and, for a run that must not depend on the windows of a person at the machine (`draws_covered`), the occlusion
# tracking off: the stand-in draws on under any window, as a viewer that draws while covered does. (The book's own
# window of a ``z`` always has it: `StandinBrowser.open_held`.)
DRAWS_COVERED = ("--disable-backgrounding-occluded-windows",)
OCCLUSION_FEATURE = "CalculateNativeWinOcclusion"

# The browser's offer to translate the page (its own bubble: a window of its own over the page's top corner, so never
# in a frame of the stand-in's window, but on the screen) is turned off at both ends: the page says it is not to be
# translated (standin.html: translate="no" and the "notranslate" meta), and the throwaway profile is made with the
# offer off (`make_profile`: "translate.enabled", the setting the browser's own settings page turns off). Each end
# alone keeps the offer away in Chrome 157 and Edge 158; neither has a switch for it ("--disable-features=Translate"
# in FLAGS leaves it on, and their programs hold no "--disable-translate" any more: checked on 2026-11-23).
PREFERENCES = {"translate": {"enabled": False}}


def make_profile(profile: Path) -> Path:
    """The throwaway *profile* made (it must not exist yet) with PREFERENCES in its default profile, and nothing else
    written: the browser makes the rest at its start."""
    profile = Path(profile)
    profile.mkdir(parents=True, exist_ok=False)
    (profile / "Default").mkdir()
    (profile / "Default" / "Preferences").write_text(json.dumps(PREFERENCES), encoding="utf-8")
    return profile


def browser_command(program: Path, url: str, profile: Path, rect: tuple[int, int, int, int],
                    scale: float = 1.0, draws_covered: bool = False, full_screen: bool = False) -> list[str]:
    """The command that opens *url* in a window of its own (``--app``) at *rect* (x, y, width, height) on the
    throwaway *profile*; *scale* other than 1: the browser draws as on a display of that scale
    (``--force-device-scale-factor``: its own window and the page's devicePixelRatio, no setting of the system's);
    *draws_covered*: it goes on drawing while other windows hide it wholly (DRAWS_COVERED, and the occlusion
    feature added to the one list of features turned off); *full_screen*: the window in the browser's full screen
    from its start (``--start-fullscreen``, as the reader's F11 has it)."""
    x, y, w, h = rect
    scaled = [f"--force-device-scale-factor={scale:g}"] if scale != 1.0 else []
    flags = list(FLAGS)
    if draws_covered:
        flags = [f + "," + OCCLUSION_FEATURE if f.startswith("--disable-features=") else f for f in flags]
        flags += DRAWS_COVERED
    full = ["--start-fullscreen"] if full_screen else []
    return [str(program), f"--user-data-dir={profile}", *flags, *scaled, *full, f"--window-position={x},{y}",
            f"--window-size={w},{h}", f"--app={url}"]


# a console line of the page, as the browser's log writes it: ... CONSOLE ... "STANDIN ev=... t=...", source: ...
LINE = re.compile(r'"STANDIN ([^"]*)"')


def parse_line(line: str) -> dict[str, str] | None:
    """What the page said on one line of the browser's log (its ``key=value`` words), or None for another line."""
    m = LINE.search(line)
    if m is None:
        return None
    out = {}
    for word in m.group(1).split():
        key, sep, value = word.partition("=")
        if sep:
            out[key] = value
    return out if "ev" in out and "t" in out else None


# a line of the browser's own log on standard error: [process:thread:date/time:SEVERITY:source(line)] message
LOG_LINE = re.compile(r"^\[[^\]:]*:[^\]:]*:[^\]:]*:([A-Z]+):([^\]]*)\]\s?(.*)$")
LOG_KEPT = 8  # the browser's last error lines kept for a start whose window did not come
VERSION_FOLDER = re.compile(r"\d+(?:\.\d+){3}")
# its window waited for past `wait_window`'s first stage while the browser got on so lately (s); the changes of its
# processes and windows kept for a start (`start_facts`' "timeline")
PROGRESS_S, TIMELINE_KEPT = 10.0, 40


def log_severity(line: str) -> tuple[str, str, str] | None:
    """(severity, source, message) of a line of the browser's own log, or None for another line."""
    m = LOG_LINE.match(line.strip())
    return (m.group(1), m.group(2), m.group(3)) if m else None


def masked(text: str, token: str = "", cut: int = 200) -> str:
    """*text* (a line of the browser's log, a title of one of its own windows) with the token and this computer's
    home folder left out (``<token>``, ``~``), cut to *cut* characters: what a report may keep of it."""
    home = str(Path.home())
    for old, new in ((token, "<token>"), (home, "~"), (home.replace("\\", "/"), "~")):
        if old and len(old) > 3:
            text = text.replace(old, new)
    return text[:cut]


def program_facts(program: Path) -> dict[str, Any]:
    """What the browser's own folder says of it: its version folders (two while an update of it waits to be put in
    place) and whether a new program waits beside it (``new_chrome.exe``, ``new_msedge.exe``: the update put in place
    at the browser's next start). Names only; nothing is read inside them."""
    folder = Path(program).parent
    try:
        versions = sorted((p.name for p in folder.iterdir() if p.is_dir() and VERSION_FOLDER.fullmatch(p.name)),
                          key=lambda v: tuple(int(n) for n in v.split(".")))
    except OSError:
        versions = []
    return {"versions": versions, "update_pending": (folder / f"new_{Path(program).name}").exists()}


if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.IsWindowVisible.argtypes = [wintypes.HWND]
    _user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    _user32.GetAncestor.restype = wintypes.HWND
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.IsIconic.argtypes = [wintypes.HWND]
    _user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, wintypes.UINT]
    _user32.LockSetForegroundWindow.argtypes = [wintypes.UINT]
    _kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    _kernel32.OpenProcess.restype = wintypes.HANDLE


class _ProcessEntry(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


def processes() -> list[tuple[int, int]]:
    """(process, parent) of every process now (`process_names` without the names)."""
    return [(pid, parent) for pid, parent, _image in process_names()]


def process_names() -> list[tuple[int, int, str]]:
    """(process, parent, the program's file name - its base name alone, as the system's list has it) of every process
    now (a snapshot of the system's list)."""
    snap = _kernel32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return []
    out = []
    try:
        entry = _ProcessEntry()
        entry.dwSize = ctypes.sizeof(_ProcessEntry)
        ok = _kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            out.append((int(entry.th32ProcessID), int(entry.th32ParentProcessID), Path(entry.szExeFile).name))
            ok = _kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        _kernel32.CloseHandle(snap)
    return out


def process_tree(root: int, table: Iterable[tuple[int, int]] | None = None) -> set[int]:
    """*root* and every process started under it, from *table* ((process, parent) pairs; now by default)."""
    pairs = list(processes() if table is None else table)
    tree, grown = {int(root)}, True
    while grown:
        grown = False
        for pid, parent in pairs:
            if parent in tree and pid not in tree and pid != parent:
                tree.add(pid)
                grown = True
    return tree


# ---------------------------------------------------------------------------------------------------- another run
BESIDE = "--beside-a-running-one"  # the tools' switch: started beside another TASlation all the same
REFUSED = 3  # a tool's exit code when it is not started beside another TASlation
# the tools of tools/ that run TASlation's window, take its keys, start a translator or read on the GPU
WINDOW_TOOLS = ("standin_e2e.py", "intro_video.py", "promo_video.py", "screens_read.py", "still_frames.py",
                "cpt_gpu_bench.py", "gpu_room_bench.py", "behind_replay.py")
_NO_WINDOW = 0x08000000  # (CREATE_NO_WINDOW: the look at the processes shows no console)


def command_lines() -> list[tuple[int, str]] | None:
    """(process, command line) of every process now whose command line Windows lets this one read (PowerShell's
    Win32_Process, with no window); None when they could not be read."""
    script = "Get-CimInstance Win32_Process | ForEach-Object { '' + $_.ProcessId + [char]9 + $_.CommandLine }"
    try:
        done = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                              capture_output=True, timeout=60, creationflags=_NO_WINDOW)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    out = []
    for line in done.stdout.decode("utf-8", "replace").splitlines():
        pid, _tab, command = line.partition("\t")
        if pid.strip().isdigit():
            out.append((int(pid.strip()), command.strip()))
    return out or None


def _file_name(token: str) -> str:
    return token.replace("\\", "/").rsplit("/", 1)[-1].lower()


def runs_taslation(command: str) -> bool:
    """Whether the command line *command* runs TASlation: the program (``python -m taslation ...``; the window is
    ``pythonw.exe -m taslation gui``), its ``taslation.exe`` launcher, or a tool of tools/ that runs its window or
    its readers (`WINDOW_TOOLS`)."""
    try:
        tokens = [t.strip("\"'") for t in shlex.split(command, posix=False)]
    except ValueError:
        tokens = command.split()
    if not tokens:
        return False
    first = _file_name(tokens[0])
    if first in ("taslation", "taslation.exe"):
        return True
    if not (first.startswith("python") or first in ("py", "py.exe", "pyw", "pyw.exe")):
        return False
    for i, token in enumerate(tokens[1:], 1):
        if token == "-m":
            module = tokens[i + 1].lower() if i + 1 < len(tokens) else ""
            return module == "taslation" or module.startswith("taslation.")
        if not token.startswith("-"):  # the script; what follows is its own
            return _file_name(token) in WINDOW_TOOLS
    return False


def ancestors(pid: int, table: Iterable[tuple[int, int]] | None = None) -> set[int]:
    """*pid* and the processes it was started under, from *table* ((process, parent) pairs; now by default)."""
    parent_of = dict(processes() if table is None else table)
    chain, at = {int(pid)}, parent_of.get(int(pid))
    while at and at not in chain:
        chain.add(at)
        at = parent_of.get(at)
    return chain


def others_running(lines: Sequence[tuple[int, str]] | None = None, table: Iterable[tuple[int, int]] | None = None,
                   me: int | None = None) -> list[int] | None:
    """The processes that run TASlation now (`runs_taslation`; *lines*: `command_lines` by default), but this one
    (*me*) and those it was started under; None when the command lines could not be read."""
    lines = command_lines() if lines is None else lines
    if lines is None:
        return None
    mine = ancestors(os.getpid() if me is None else me, table)
    return sorted(pid for pid, command in lines if pid not in mine and runs_taslation(command))


def refuse_beside_running(tool: str, beside: bool = False, lines: Sequence[tuple[int, str]] | None = None,
                          table: Iterable[tuple[int, int]] | None = None, me: int | None = None) -> int | None:
    """(a tool's start, before it opens a window, takes a key, starts a translator or reads on the GPU) None when it
    may start: no other TASlation runs on this computer (a person's own window above all - the viewer in front and
    the hotkey are theirs), or *beside* (`BESIDE`). Else one line on standard error and REFUSED, the exit code;
    so too when the processes could not be looked at."""
    if beside:
        return None
    others = others_running(lines, table, me)
    if others is None:
        print(f"{tool}: not started: the processes running could not be looked at ({BESIDE} starts it all the same)",
              file=sys.stderr)
        return REFUSED
    if others:
        print(f"{tool}: not started: another TASlation runs (process {', '.join(map(str, others))}); {BESIDE} "
              "starts it beside it", file=sys.stderr)
        return REFUSED
    return None


def top_windows() -> list[tuple[int, int]]:
    """(window, process) of every visible top-level window (no title is read here)."""
    found: list[tuple[int, int]] = []

    @_WNDENUMPROC
    def callback(hwnd, _lparam):  # type: ignore[no-untyped-def]
        if _user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD(0)
            _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            found.append((int(hwnd), int(pid.value)))
        return True

    _user32.EnumWindows(callback, 0)
    return found


def window_text(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(512)
    _user32.GetWindowTextW(hwnd, buffer, 512)
    return buffer.value


def window_class(hwnd: int) -> str:
    """The window's class name ("Chrome_WidgetWin_1" a browser window, "#32770" a dialog box); "" off Windows."""
    if sys.platform != "win32":
        return ""
    buffer = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(hwnd, buffer, 256)
    return buffer.value


def own_windows(pids: set[int], windows: Iterable[tuple[int, int]] | None = None) -> list[int]:
    """The visible top-level windows of the processes in *pids* (the tree the tool started), titled or not."""
    return [hwnd for hwnd, pid in (windows if windows is not None else top_windows()) if pid in pids]


SW_SHOWMINNOACTIVE, SW_SHOWNOACTIVATE = 7, 4
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
STARTF_USESHOWWINDOW = 0x00000001
LSFW_LOCK, LSFW_UNLOCK = 1, 2


def quiet_start() -> Any:
    """How the stand-in browser is started (Windows): its first window minimised and not activated (STARTUPINFO's
    SW_SHOWMINNOACTIVE, which a program's first ShowWindow takes in place of its own), so that it takes no foreground
    as it opens - `StandinBrowser.wait_window` then shows it without activation. None elsewhere. (Chrome does not take
    it - its first window is not the process's first ShowWindow -: `lock_foreground` keeps the foreground then.)"""
    if sys.platform != "win32":
        return None
    info = subprocess.STARTUPINFO()
    info.dwFlags |= STARTF_USESHOWWINDOW
    info.wShowWindow = SW_SHOWMINNOACTIVE
    return info


def lock_foreground(lock: bool) -> bool:
    """Windows' lock on changes of the window in front (`LockSetForegroundWindow`), set (*lock*) or lifted; whether
    the call was taken. While the stand-in browser opens, the lock keeps its window from taking the foreground from
    the person's window: a process may change the foreground only while the person has given no input for a while
    (the foreground lock time-out), and then the tool may set this lock as well. A key or click of the person's lifts
    it at once, and nothing of the person's is touched. False off Windows or when refused (the person was busy: the
    browser cannot take the foreground then either)."""
    if sys.platform != "win32":
        return False
    return bool(_user32.LockSetForegroundWindow(LSFW_LOCK if lock else LSFW_UNLOCK))


def foreground() -> tuple[int, int]:
    """(window, process) in front now ((0, 0): none, or not Windows); no title is read."""
    if sys.platform != "win32":
        return (0, 0)
    hwnd = int(_user32.GetForegroundWindow() or 0)
    pid = wintypes.DWORD(0)
    if hwnd:
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return (hwnd, int(pid.value))


def held_title(token: str) -> str:
    """The title of the book's own window while it waits (`StandinBrowser.open_held`): one word, the token's digits
    after "held" - not the token, as a word or inside it, so that neither the driver (`find_window`) nor TASlation
    (named by the token: `capture.match_windows`) takes it for the stand-in's window."""
    return "held" + token[1:]


def find_window(pids: set[int], token: str, windows: Iterable[tuple[int, int]] | None = None,
                title: Callable[[int], str] | None = None) -> int | None:
    """The stand-in's window: a window of a process in *pids* (the tree the tool started) whose title holds *token*
    as a word of its own, and only such a window's title is read; None when there is none, or more than one."""
    if not token:
        return None
    title = title or window_text
    found = [hwnd for hwnd, pid in (windows if windows is not None else top_windows())
             if pid in pids and token in title(hwnd).split()]
    return found[0] if len(found) == 1 else None


class StandinBrowser:
    """The throwaway browser that shows the stand-in page: started on *profile* (a scratch folder made here, its
    offer to translate off, `make_profile`, and deleted at `close`), its log on standard error read line by line into
    `events` (what the page said, with the time it came), its window found by `wait_window`. `close` asks the window
    to close, then ends what is left of the process tree it started, and of nothing else. A window that does not come
    is waited for longer while its browser gets on, then has the browser started once more (`wait_window`'s stages,
    `start_again`); how long it took, and what was there when it did not come, is kept in `start_facts`."""

    def __init__(self, program: Path, url: str, profile: Path, rect: tuple[int, int, int, int], token: str,
                 scale: float = 1.0, draws_covered: bool = False, full_screen: bool = False):
        self.token = token
        self.scale, self.draws_covered = scale, draws_covered  # (a second window's browser started alike: `open_held`)
        self._start_args = (program, url, rect, full_screen)  # (`start_again`: the same command, another profile)
        self.events: list[tuple[float, dict[str, str]]] = []
        self.lock = threading.Lock()
        self.hwnd: int | None = None
        self.more: list[int] = []  # (windows of the book's own it opened since: `open_held`) ...
        self.more_browsers: list[tuple[subprocess.Popen, Path]] = []  # ... each its browser and profile ...
        self.more_trees: list[set[int]] = []  # ... and the processes seen under it ...
        self.more_owned: list[OwnedTree | None] = []  # ... and those proven its, held (`OwnedTree`: ended at `close`)
        self.more_facts: dict[str, Any] = {}  # (how the last of them came: as `start_facts`)
        # (called on the log's thread with each line the page said, as it comes: the driver's own notice of a key,
        # ``ev=lead``; never raises into the reading)
        self.on_said: Callable[[dict[str, str]], None] | None = None
        self._start(profile)

    @staticmethod
    def _fresh_facts() -> dict[str, Any]:
        """How the window came (`wait_window`): minimised without activation, then shown without activation, the
        foreground locked meanwhile (`lock_foreground`); whether the browser took the foreground at any look (it must
        not: the person's window keeps it), and whether it was then minimised and shown again without activation."""
        return {"asked": "minimised, not activated", "foreground_locked": False, "came_minimised": None,
                "shown_without_activation": None, "took_the_foreground": False, "took_it_at": None,
                "minimised_again": False}

    def _start(self, profile: Path, facts: dict[str, Any] | None = None) -> None:
        """The browser started on the throwaway *profile* (made here: it must not exist yet), minimised and not
        activated, the foreground locked until its window is shown (`wait_window`); its log read into `events`.
        *facts*: what `start_facts` begins with (a new start's, `_fresh_facts`, by default)."""
        program, url, rect, full_screen = self._start_args
        self.profile = make_profile(profile)
        self.started_from = foreground()  # (the window in front before: whose it is, `start_facts`)
        self.start_facts: dict[str, Any] = facts if facts is not None else self._fresh_facts()
        self.start_facts["program"] = program_facts(program)
        # (the browser's own log lines of this start, counted by severity, its last errors kept: `_no_window_facts`)
        self.log: dict[str, Any] = {"lines": 0, "by_severity": {}, "errors": deque(maxlen=LOG_KEPT)}
        self._locked = self.start_facts["foreground_locked"] = lock_foreground(True)
        self._started_at = time.monotonic()
        try:
            self.proc = subprocess.Popen(browser_command(program, url, self.profile, rect, self.scale,
                                                         self.draws_covered, full_screen),
                                         stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                         encoding="utf-8", errors="replace",
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                         startupinfo=quiet_start())
        except BaseException:
            self._unlock()
            raise
        # (the processes seen under it, by parent numbers: its windows are looked for among them; the processes the
        # close ends are those proven its and held from the start on, `owned`)
        self.tree: set[int] = {self.proc.pid}
        self.owned = owned_tree(self.proc.pid, program)
        self._reader = threading.Thread(target=self._read, args=(self.proc, self.log), name="standin-log",
                                        daemon=True)
        self._reader.start()

    def start_again(self, why: str) -> None:
        """The browser closed as `close` closes it (what is left of its process tree ended, its profile deleted) and
        started once more, as at the start, on a profile of its own beside the first one's ("-again"): its window did
        not come (*why*: the error that said so). `start_facts` begins anew, with "started_again": why, the seconds
        since the first start ("after_s"), the first start's facts and how the first browser was closed."""
        first = dict(self.start_facts)
        after = round(time.monotonic() - getattr(self, "_started_at", time.monotonic()), 2)
        closed = self.close()
        self._reader.join(5.0)  # (its log ended with it: no line of it among the new one's)
        with self.lock:
            self.events = []
        self.hwnd = None
        facts = self._fresh_facts()
        facts["started_again"] = {"why": why, "after_s": after, "first": first, "first_closed": closed}
        self._start(self.profile.parent / f"{self.profile.name}-again", facts)

    def _read(self, proc: subprocess.Popen, log: dict[str, Any] | None = None) -> None:
        """What the page says (`events`); the browser's other lines counted into *log* (one start's: `_start`)."""
        for line in proc.stderr:  # type: ignore[union-attr]
            said = parse_line(line)
            if said is not None:
                with self.lock:
                    self.events.append((time.monotonic(), said))
                told = getattr(self, "on_said", None)
                if told is not None:
                    try:
                        told(said)
                    except Exception:  # noqa: BLE001 - the log is read on whatever the driver does with a line
                        pass
            elif log is not None:
                parts = log_severity(line)
                with self.lock:
                    log["lines"] += 1
                    if parts is not None:
                        log["by_severity"][parts[0]] = log["by_severity"].get(parts[0], 0) + 1
                        if parts[0] in ("ERROR", "FATAL"):
                            log["errors"].append(f"{parts[0]}:{parts[1]} {parts[2]}")

    def said(self, since: int = 0) -> list[tuple[float, dict[str, str]]]:
        with self.lock:
            return self.events[since:]

    def wait_window(self, seconds: float = 20.0, again: int = 1, longest: float = 45.0) -> int:
        """The stand-in's window once it is there: the browser was started minimised and not activated
        (`quiet_start`), and its window is now shown in its normal size and place without being activated
        (SW_SHOWNOACTIVATE) - a tool run never takes the foreground from the person's window; the lock on the foreground
        set at the start is lifted once it is shown (or the wait ends). What came is kept in `start_facts`: the
        seconds from the browser's start to its window ("window_s"), to the first window of its own, titled or not
        ("own_window_s"), its processes then, and each change of their number and of its windows' ("timeline").
        The stages: a window not there in *seconds* is waited for on, up to *longest* in all, while the browser got
        on in the last PROGRESS_S (a process or a window more or less: "waited_on"); one that has not come then (or a
        browser that ended at its start) has what was there kept ("no_window": `_no_window_facts`) and the browser
        started once more on a profile of its own (`start_again`), *again* times at the most, that start waited for
        *longest* whatever it does, before the wait gives up. (On the runners the window did not come in 20 s in
        6 stand-in jobs of 32 in four runs of 2026-11-27, d-e-x-f2 three times running, the browser still there
        with 2 or 5 processes and no window of the page's title - no crash, and its other windows were not looked
        at then. Those jobs' set-up step of the screen took 10 to 27 s, most others' 5 to 13 s: machines busier
        than most at their start, it seems.)"""
        try:
            return self._wait_window(seconds, longest)
        except RuntimeError as e:
            if again <= 0 or getattr(self, "_start_args", None) is None:
                raise
            self.start_again(str(e))
        return self.wait_window(max(seconds, longest), again - 1, longest)

    def _wait_window(self, seconds: float, longest: float) -> int:
        facts = getattr(self, "start_facts", None)
        facts = facts if facts is not None else {}
        start = time.monotonic()
        began = getattr(self, "_started_at", None) or start
        end, last = start + seconds, start + max(seconds, longest)
        timeline = facts.setdefault("timeline", [])
        shape: tuple[int, int] | None = None
        moved = start  # (the last look at which the browser had got on: a process or a window more or less)
        try:
            while True:
                now = time.monotonic()
                if self.proc.poll() is not None:
                    facts["ended_s"] = round(now - began, 2)
                    raise RuntimeError("the stand-in browser ended at its start")
                self.tree = process_tree(self.proc.pid)
                windows = own_windows(self.tree) if sys.platform == "win32" else []
                if (len(self.tree), len(windows)) != shape:
                    shape, moved = (len(self.tree), len(windows)), now
                    if len(timeline) < TIMELINE_KEPT:
                        timeline.append([round(now - began, 2), *shape])
                    if windows and facts.get("own_window_s") is None:
                        facts["own_window_s"] = round(now - began, 2)
                self._front_look()
                hwnd = find_window(self.tree, self.token)
                if hwnd is not None:
                    facts["window_s"], facts["processes_at_window"] = round(now - began, 2), len(self.tree)
                    self.hwnd = hwnd
                    self._show_quietly(hwnd)
                    return hwnd
                if now >= end:
                    if now < last and now - moved < PROGRESS_S:
                        end = min(last, now + 0.5)
                        facts["waited_on"] = True
                    else:
                        facts["no_window"] = self._no_window_facts(now - began, windows)
                        raise RuntimeError("the stand-in browser's window did not come")
                time.sleep(0.2)
        finally:
            self._unlock()

    def _no_window_facts(self, waited: float, windows: list[int]) -> dict[str, Any]:
        """What was there when the window had not come: the seconds waited since the browser's start, its processes,
        its own windows (class, title with the token and the home folder left out, minimised or not: a dialog box
        is "#32770") and its log of this start (lines by severity, the last errors, masked as the titles)."""
        token = getattr(self, "token", "")
        shown = []
        for hwnd in windows[:6]:
            iconic = bool(_user32.IsIconic(hwnd)) if sys.platform == "win32" else False
            shown.append({"class": window_class(hwnd), "title": masked(window_text(hwnd), token, 80),
                          "iconic": iconic})
        log = getattr(self, "log", None) or {}
        with self.lock:
            said = {"lines": log.get("lines", 0), "by_severity": dict(log.get("by_severity") or {}),
                    "errors": [masked(e, token) for e in log.get("errors") or ()]}
        return {"waited_s": round(waited, 2), "processes": len(self.tree), "windows": shown, "log": said}

    def _unlock(self) -> None:
        if getattr(self, "_locked", False):
            self._locked = False
            lock_foreground(False)

    def _front_look(self, at: str = "opening", facts: dict[str, Any] | None = None) -> None:
        """Whether the window in front is the browser's now (the window the person had keeps it, or it went to
        another window of theirs, but never to the stand-in); the first look that found it so is named (*at*:
        "opening", "shown", or the caller's word) in *facts* (`start_facts` by default)."""
        facts = self.start_facts if facts is None else facts
        front = foreground()
        if front[1] and front[1] in self.tree and front != self.started_from \
                and not facts.get("took_the_foreground"):
            facts["took_the_foreground"] = True
            facts["took_it_at"] = at

    def _show_quietly(self, hwnd: int, facts: dict[str, Any] | None = None) -> None:
        if sys.platform != "win32":
            return
        facts = self.start_facts if facts is None else facts
        iconic = bool(_user32.IsIconic(hwnd))
        facts["came_minimised"] = iconic
        if iconic:
            _user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            deadline = time.monotonic() + 2.0
            while _user32.IsIconic(hwnd) and time.monotonic() < deadline:
                time.sleep(0.02)
        facts["shown_without_activation"] = not bool(_user32.IsIconic(hwnd))
        time.sleep(0.3)  # (a browser that would activate itself as it is shown does so at once)
        self._front_look("shown", facts)
        if facts.get("took_the_foreground") and self._in_front(hwnd):
            # (it took it all the same - the lock refused, the person busy: minimised without activation, Windows gives
            # the foreground to the window behind, and shown again without activation; nothing of the person's touched)
            _user32.ShowWindow(hwnd, SW_SHOWMINNOACTIVE)
            time.sleep(0.1)
            _user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            facts["minimised_again"] = True

    def _in_front(self, hwnd: int) -> bool:
        front = foreground()
        return front[1] in self.tree and int(_user32.GetAncestor(front[0], 2) or 0) == hwnd  # GA_ROOT

    def wait_event(self, ev: str, seconds: float, since: int = 0) -> dict[str, str]:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for _t, said in self.said(since):
                if said.get("ev") == ev:
                    return said
            if self.proc.poll() is not None:
                raise RuntimeError("the stand-in browser ended")
            time.sleep(0.05)
        raise RuntimeError(f"the stand-in page said no {ev!r}")

    def alive(self) -> bool:
        return self.proc.poll() is None

    def refresh_tree(self) -> None:
        """The processes the browser started since (its renderers come and go), while it runs."""
        if self.alive():
            self.tree |= process_tree(self.proc.pid)

    def open_held(self, program: Path, url: str, rect: tuple[int, int, int, int], seconds: float = 20.0) -> int:
        """The book's own window for the page's ``z`` (the book's tab moved out into a window of its own), opened now,
        at the start, and kept behind the first one until `show_held`: *url* a ``held=1`` page (`page_url`), at *rect*
        (inside the first one's place: covered by it wholly) - no key, no click. A browser of its own on a throwaway
        profile beside the first one's (`make_profile`; deleted at `close`), started as the first one is (minimised,
        not activated: `quiet_start`; the foreground locked meanwhile), its window shown without activation once found
        (`_show_quietly`, the lock still on) and put right behind the first one. (Opened later in a run - on the first
        one's profile, which hands the page to the browser running, or on its own - the new window took the foreground
        both times on 2026-11-25, and a window kept minimised from the start took it as it was shown again: a browser's
        window restored from minimised activates itself once the person has given no input for a while. So it is never
        minimised here.) The program is the same and its window of the same class, so that TASlation sees what a tab
        dragged out gives: a window of that browser titled as the book's tab. Its browser draws while covered
        (`browser_command`'s *draws_covered*, whatever the first one's): a tab dragged out is a window in front from
        its start, and this one, hidden wholly from its start, was taken by its browser for a window out of sight:
        on the runners (2026-11-27, twice) its page went on only 110 and 360 s after the move, and raised without
        activation (`show_held`) it was still taken so - no frame of it came after TASlation followed it, and the
        animation frames of its next turn never ran. Its log is read into the same `events`; its window found by its
        own title (`held_title`) in its own process tree. How it came is kept in `more_facts` (as `start_facts`,
        "draws_covered", and "window_s": seconds from its browser's start); its handle, also in `more`."""
        profile = make_profile(self.profile.parent / f"{self.profile.name}-{len(self.more_browsers) + 2}")
        self.more_facts = {"asked": "minimised, not activated", "foreground_locked": False, "came_minimised": None,
                           "shown_without_activation": None, "took_the_foreground": False, "took_it_at": None,
                           "minimised_again": False, "draws_covered": True}
        self._locked = self.more_facts["foreground_locked"] = lock_foreground(True)
        began = time.monotonic()
        try:
            proc = subprocess.Popen(browser_command(program, url, profile, rect, self.scale, draws_covered=True),
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                    text=True, encoding="utf-8", errors="replace",
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), startupinfo=quiet_start())
            self.more_browsers.append((proc, profile))
            more_owned = getattr(self, "more_owned", None)
            if more_owned is not None:
                more_owned.append(owned_tree(proc.pid, program))
            own: set[int] = {proc.pid}
            self.more_trees.append(own)
            threading.Thread(target=self._read, args=(proc,), name="standin-log-2", daemon=True).start()
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                if proc.poll() is not None:
                    raise RuntimeError("the book's window of its own: its browser ended at its start")
                own |= process_tree(proc.pid)
                self.tree |= own
                self._front_look("held", self.more_facts)
                hwnd = find_window(own, held_title(self.token))
                if hwnd is not None and hwnd != self.hwnd:
                    self.more_facts["window_s"] = round(time.monotonic() - began, 2)
                    self.more.append(hwnd)
                    self._show_quietly(hwnd, self.more_facts)
                    if sys.platform == "win32":
                        x, y, w, h = rect
                        _user32.SetWindowPos(hwnd, self.hwnd or 0, x, y, w, h, SWP_NOACTIVATE)  # (behind the first)
                    time.sleep(0.3)
                    self._front_look("held", self.more_facts)
                    return hwnd
                time.sleep(0.1)
            raise RuntimeError("the book's window of its own did not come")
        finally:
            self._unlock()

    def show_held(self, hwnd: int) -> dict[str, Any]:
        """The book's own window (`open_held`, behind the first one) brought above the first one without activation
        (as the first one is put on top at the start: topmost, then not), the foreground locked meanwhile, now that the
        book's tab is moved out into it. What came, as flags: whether the lock was taken, whether the foreground went
        to a window of the browsers' by it ("took_the_foreground": one of theirs in front after it, another window
        before - the first one in front since TASlation gave it the foreground at its start is not taken by the raise),
        and whose window is in front after it ("in_front": "held" this one, "first" the first one, "" another's)."""
        facts: dict[str, Any] = {"locked": False, "took_the_foreground": False, "took_it_at": None, "in_front": ""}
        if sys.platform != "win32":
            return facts
        self._locked = facts["locked"] = lock_foreground(True)
        try:
            before = foreground()
            flags = SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE
            _user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, flags)
            _user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, flags)
            time.sleep(0.3)  # (a browser that would activate itself as it is raised does so at once)
            front = foreground()
            if front[1] in self.tree:
                facts["in_front"] = "held" if self._in_front(hwnd) else "first"
                if front != before:
                    facts["took_the_foreground"], facts["took_it_at"] = True, "raised"
        finally:
            self._unlock()
        return facts

    def close(self) -> dict[str, Any]:
        """The window closed (WM_CLOSE to it), the processes of the tree still there after a while ended - those
        proven the browser's alone, through the handles held since they were found (`OwnedTree`); the numbers the
        former way listed (the tree by parent numbers) are only said -, the profile deleted. What was done, numbers and
        flags only."""
        out: dict[str, Any] = {"closed_by_window": False, "processes_ended": 0, "profile_deleted": False}
        self._unlock()  # (a window that never came: the lock on the foreground lifted all the same)
        if self.more_browsers:  # (a window of the book's own, `open_held`: closed first, with its browser)
            out["more"] = [self._close_more(i, proc, profile) for i, (proc, profile) in enumerate(self.more_browsers)]
        if self.hwnd is not None and self.alive():
            _user32.PostMessageW(self.hwnd, 0x0010, 0, 0)  # WM_CLOSE
            try:
                self.proc.wait(10)
                out["closed_by_window"] = True
            except subprocess.TimeoutExpired:
                pass
        owned = getattr(self, "owned", None)
        if owned is not None:
            self.refresh_tree()
            legacy = process_tree(self.proc.pid) if self.alive() else self._descendants_left()
            out.update(tally(owned.end(legacy)))
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        # (those held still running, given up to 2 s to end; the browser itself counted once)
        out["processes_left"] = owned.left(2.0) if owned is not None else 0
        if owned is None or self.proc.pid not in owned.held:
            out["processes_left"] += 1 if self.alive() else 0
        if owned is not None:
            owned.release()
        for _attempt in range(20):
            shutil.rmtree(self.profile, ignore_errors=True)
            if not self.profile.exists():
                out["profile_deleted"] = True
                break
            time.sleep(0.5)
        return out

    def _close_more(self, index: int, proc: subprocess.Popen, profile: Path) -> dict[str, Any]:
        """A browser `open_held` started, as `close` closes the first: its window asked to close, what is left of
        its process tree that is proven its ended (`OwnedTree`), its profile deleted."""
        out: dict[str, Any] = {"closed_by_window": False, "processes_ended": 0, "profile_deleted": False}
        hwnd = self.more[index] if index < len(self.more) else None
        if hwnd and proc.poll() is None:
            _user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
            try:
                proc.wait(10)
                out["closed_by_window"] = True
            except subprocess.TimeoutExpired:
                pass
        more_owned = getattr(self, "more_owned", None) or []
        owned = more_owned[index] if index < len(more_owned) else None
        if owned is not None:
            table = processes()
            alive = {pid: parent for pid, parent in table}
            seen = self.more_trees[index] if index < len(self.more_trees) else {proc.pid}
            if proc.poll() is None:
                seen |= process_tree(proc.pid, table)
            legacy = {pid for pid in seen if pid in alive and (pid == proc.pid or alive[pid] in seen)}
            out.update(tally(owned.end(legacy - {self.proc.pid, os.getpid()})))
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
        if owned is not None:
            owned.release()
        for _attempt in range(20):
            shutil.rmtree(profile, ignore_errors=True)
            if not profile.exists():
                out["profile_deleted"] = True
                break
            time.sleep(0.5)
        return out

    def _descendants_left(self) -> set[int]:
        """The browser's process ended: the processes of the tree seen last that are still there and still its
        children's (a process number taken again by another program is not one: its parent is no longer in the tree)."""
        table = processes()
        alive = {pid: parent for pid, parent in table}
        return {pid for pid in self.tree if pid in alive and alive[pid] in self.tree and pid != self.proc.pid}


# ---------------------------------------------------------------------------------------------------- ending a tree
# A process is ended by a tool only when it is proven to be one the tool's own browser started (`OwnedTree`). Windows
# gives the number of a process that has ended to the next one, and a process list's parent number is the number the
# parent had when the child was made, never changed after: a process of the desktop whose parent ended long ago
# (winlogon.exe and csrss.exe, whose smss.exe ended at the session's start; explorer.exe, whose userinit.exe ended at
# sign-in) names a number that the browser, or one of its processes, may have been given since. A tree by parent
# numbers alone takes such a process into the browser's tree, and the processes it starts after it; a list of
# numbers taken at one moment and ended at another may end a process that took one of them in the meantime (on the
# runners the browser's close tried to end, every time, a number whose process had ended between the list and the
# ending: ci/linux-33, 2026-12-09). The stand-in browser's close and the headless check's both go through it.
PROCESS_TERMINATE, PROCESS_QUERY_LIMITED_INFORMATION, SYNCHRONIZE = 0x0001, 0x1000, 0x00100000
WAIT_TIMEOUT = 0x102
# (a tool's own way of hearing each process a close looked at, its facts as `OwnedTree.end` gives them: the stand-in
# e2e tool's --resource-probe sets it, `runner_resources.close_said`; None: what was left alone is printed, one line
# each, and nothing else)
CLOSE_SAID: Callable[[dict[str, Any]], None] | None = None


class WinProcesses:
    """The calls of Windows `OwnedTree` makes, each on a handle of its own (a stand-in of these in the tests): now's
    time, the system's process list, a process opened (to be ended, or only looked at) and closed again, when it was
    made, its program's file name, its session, whether it still runs, its ending."""

    def __init__(self) -> None:
        k = ctypes.WinDLL("kernel32", use_last_error=True)  # (an instance of its own: its signatures are set here)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                 ctypes.POINTER(wintypes.DWORD)]
        k.ProcessIdToSessionId.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k.GetSystemTimePreciseAsFileTime.argtypes = [ctypes.POINTER(wintypes.FILETIME)]
        self.k = k

    def now(self) -> int:
        """Now, as a FILETIME (100 ns since 1601), the unit of `created`."""
        t = wintypes.FILETIME()
        self.k.GetSystemTimePreciseAsFileTime(ctypes.byref(t))
        return (t.dwHighDateTime << 32) | t.dwLowDateTime

    def snapshot(self) -> list[tuple[int, int, str]]:
        return process_names()

    def open(self, pid: int, terminate: bool = False) -> Any:
        """A handle of process *pid* (to look at it; with *terminate* to end it as well); None when refused. While it
        is open, Windows gives that number to no other process, even once this one has ended."""
        access = PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE | (PROCESS_TERMINATE if terminate else 0)
        return self.k.OpenProcess(access, False, int(pid)) or None

    def created(self, handle: Any) -> int | None:
        times = [wintypes.FILETIME() for _ in range(4)]
        if not self.k.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
            return None
        return (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime

    def image(self, handle: Any) -> str:
        size = wintypes.DWORD(32768)
        name = ctypes.create_unicode_buffer(size.value)
        if not self.k.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
            return ""
        return Path(name.value).name

    def session(self, pid: int) -> int | None:
        sid = wintypes.DWORD(0)
        return int(sid.value) if self.k.ProcessIdToSessionId(int(pid), ctypes.byref(sid)) else None

    def running(self, handle: Any) -> bool:
        return self.k.WaitForSingleObject(handle, 0) == WAIT_TIMEOUT

    def wait(self, handle: Any, ms: int) -> bool:
        """Whether the process has ended, waited for up to *ms* (an ending takes a moment: TerminateProcess starts
        it)."""
        return self.k.WaitForSingleObject(handle, max(0, int(ms))) != WAIT_TIMEOUT

    def terminate(self, handle: Any) -> bool:
        return bool(self.k.TerminateProcess(handle, 1))

    def close(self, handle: Any) -> None:
        self.k.CloseHandle(handle)


@dataclass
class HeldProcess:
    """A process proven to be of the tree (`OwnedTree`), held open since it was found: its number, the handle, when it
    was made (a FILETIME), its program's file name, its parent's number, its session."""

    pid: int
    handle: Any
    created: int
    image: str
    parent: int
    session: int | None


class OwnedTree:
    """The processes a tool's browser is, and started, each proven to be one and held open from the moment it was
    found until `release`, so that the number of one that ends meanwhile cannot name another process at its ending.

    The root (*root_pid*: the process the tool started, its `subprocess.Popen` holding it as well) is held at once.
    `grow` takes the system's list and holds each process whose parent is held and that was made after that parent was
    (a process older than the parent its list names had another parent of that number, ended before: never taken),
    before the list was taken (made after it: a number given again between the list and the opening), whose program is
    the one the list names, in this tool's session. The handles held only look (no right to end). `end` ends those that
    still run, were made when they were found (the creation time read again: the same), run the browser's program
    (*program*'s file name) and are in this tool's session - the right to end one asked for at that moment, by a
    number its held handle keeps from naming any other process -; any other is left alone. It also says what it found
    of the numbers of the
    tool's former list (*legacy*: the tree by parent numbers alone), which it ends never: gone, or left alone and why.
    Each process looked at is told to `CLOSE_SAID` (or printed when it was left alone). *procs*: the calls of Windows
    (`WinProcesses`). With *any_program* (a test's own script, its programs many) the ending is not limited to
    *program*'s: each process is still proven by its held handle, its creation time and its session."""

    def __init__(self, root_pid: int, program: str | Path, procs: Any = None, any_program: bool = False):
        self.procs = procs if procs is not None else WinProcesses()
        self.root = int(root_pid)
        self.image = Path(str(program)).name.lower()
        self.any_program = bool(any_program)
        self.session = self.procs.session(os.getpid())
        self.held: dict[int, HeldProcess] = {}
        self.refused: dict[int, str] = {}  # (number -> why it was not taken, at the last look)
        self.table: list[tuple[int, int, str]] = []  # (the last list looked at)
        why = self._take(self.root, 0, None, None)
        if why is not None:
            self.refused[self.root] = why

    def _take(self, pid: int, parent: int, listed: str | None, now: int | None) -> str | None:
        """Process *pid* held when it is proven of the tree (the class's docstring), else why it is not."""
        handle = self.procs.open(pid)
        if handle is None:
            return "not opened"
        created, image, session = self.procs.created(handle), self.procs.image(handle), self.procs.session(pid)
        why = None
        if created is None:
            why = "no creation time"
        elif parent and created < self.held[parent].created:
            why = "made before the process its list names as its parent (that number was another's then)"
        elif now is not None and created > now:
            why = "made after the list was taken (a number given again)"
        elif listed is not None and image.lower() != listed.lower():
            why = "not the program the list names"
        elif session is None or session != self.session:
            why = "in another session" if session is not None else "its session unknown"
        if why is not None:
            self.procs.close(handle)
            return why
        self.held[pid] = HeldProcess(pid, handle, int(created), image, parent, session)
        return None

    def grow(self) -> set[int]:
        """The processes of the tree now held (the class's docstring); their numbers."""
        if not self.held:
            return set()
        now = self.procs.now()
        self.table = list(self.procs.snapshot())
        self.refused = {}
        grown = True
        while grown:
            grown = False
            for pid, parent, listed in self.table:
                if pid in self.held or pid == parent or parent not in self.held or pid in self.refused:
                    continue
                why = self._take(pid, parent, listed, now)
                if why is None:
                    grown = True
                else:
                    self.refused[pid] = why
        return set(self.held)

    def end(self, legacy: Iterable[int] = ()) -> list[dict[str, Any]]:
        """The tree ended (the class's docstring): those under the root first, the root last; then what the numbers
        of *legacy* that are not held were. The facts of each, as told to `CLOSE_SAID`."""
        legacy = set(int(p) for p in legacy)
        self.grow()
        order = sorted(p for p in self.held if p != self.root) + ([self.root] if self.root in self.held else [])
        out = [self._end_one(self.held[pid], pid in legacy) for pid in order]
        out += [self._describe(pid) for pid in sorted(legacy - set(self.held))]
        for facts in out:
            close_told(facts)
        return out

    def _end_one(self, h: HeldProcess, in_legacy: bool) -> dict[str, Any]:
        facts: dict[str, Any] = {"pid": h.pid, "image": h.image, "parent": h.parent, "session": h.session,
                                 "held": True, "old_list": in_legacy, "created_matched": None}
        if not self.procs.running(h.handle):
            facts["result"] = "already ended"
            return facts
        facts["created_matched"] = self.procs.created(h.handle) == h.created
        facts["session"] = self.procs.session(h.pid)
        if not facts["created_matched"]:
            facts["result"] = "left alone: its creation time is not the one it had when it was found"
        elif h.image.lower() != self.image and not self.any_program:
            facts["result"] = "left alone: not the browser's program"
        elif facts["session"] != self.session:
            facts["result"] = "left alone: not in this tool's session"
        else:
            facts["result"] = self._terminate(h)
        return facts

    def _terminate(self, h: HeldProcess) -> str:
        """The held process *h* ended: the right to end it asked for only now, by its number - which names no other
        process while the handle held is open -, its creation time read once more through the new handle."""
        killer = self.procs.open(h.pid, terminate=True)
        if killer is None:
            return "not ended (refused)"
        try:
            if self.procs.created(killer) != h.created:
                return "left alone: its creation time is not the one it had when it was found"
            return "ended" if self.procs.terminate(killer) else "not ended (refused)"
        finally:
            self.procs.close(killer)

    def _describe(self, pid: int) -> dict[str, Any]:
        """A number of the former list that is not held: what it is now, looked at only (never ended)."""
        listed = next(((parent, image) for p, parent, image in self.table if p == pid), None)
        facts: dict[str, Any] = {"pid": pid, "image": listed[1] if listed else "", "parent": listed[0] if listed else 0,
                                 "session": None, "held": False, "old_list": True, "created_matched": None}
        handle = self.procs.open(pid, terminate=False)
        if handle is None:
            facts["result"] = "gone" if listed is None else "left alone: not opened"
            return facts
        try:
            running = self.procs.running(handle)
            created = self.procs.created(handle)
            facts["session"] = self.procs.session(pid)
            facts["image"] = self.procs.image(handle) or facts["image"]
        finally:
            self.procs.close(handle)
        root = self.held.get(self.root)
        if root is not None and created is not None:
            facts["made"] = "before the browser" if created < root.created else "after the browser"
        if not running:
            facts["result"] = "gone"
        else:
            facts["result"] = "left alone: " + self.refused.get(pid, "not proven the browser's")
            facts["old_close_would_end"] = True
        return facts

    def left(self, wait_s: float = 0.0) -> int:
        """How many of those held still run, each waited for until *wait_s* from now has passed."""
        deadline = time.monotonic() + max(0.0, wait_s)
        return sum(1 for h in self.held.values()
                   if not self.procs.wait(h.handle, int(max(0.0, deadline - time.monotonic()) * 1000)))

    def release(self) -> None:
        """Every handle held closed (the numbers free again)."""
        for h in self.held.values():
            self.procs.close(h.handle)
        self.held = {}


def close_told(facts: dict[str, Any]) -> None:
    """A process a close looked at (`OwnedTree.end`), told to `CLOSE_SAID`; without it, printed when left alone."""
    told = CLOSE_SAID
    if told is not None:
        try:
            told(facts)
        except Exception:  # noqa: BLE001 - (a tool's own way of saying it: the close goes on)
            pass
        return
    if str(facts.get("result", "")).startswith("left alone"):
        print(f"stand-in browser: process {facts.get('pid')} {facts.get('image') or '?'} (session "
              f"{facts.get('session')}): {facts['result']}", flush=True)


def owned_tree(pid: int, program: str | Path) -> OwnedTree | None:
    """The register of a browser the tool just started (`OwnedTree`): Windows alone, None elsewhere or when it cannot
    be made (then nothing but the tool's own child is ended: its `subprocess.Popen`)."""
    if sys.platform != "win32":
        return None
    try:
        return OwnedTree(pid, program)
    except (OSError, AttributeError, ValueError):
        return None


def tally(facts: list[dict[str, Any]]) -> dict[str, int]:
    """A close's counts from the facts of `OwnedTree.end`: ended, already ended, left alone, gone (of the former
    list)."""
    results = [str(f.get("result", "")) for f in facts]
    return {"processes_ended": results.count("ended"),
            "processes_already_ended": results.count("already ended"),
            "processes_left_alone": sum(r.startswith("left alone") or r.startswith("not ended") for r in results),
            "old_list_gone": results.count("gone")}


# ---------------------------------------------------------------------------------------------------- the frames
@dataclass(frozen=True)
class Shown:
    """What a captured frame of the stand-in shows: the screen (its first *page*, a *spread* or a single page), the
    picture *soft* or sharp, the *spinner* over it (both: the page slid with the pointer, out of its place); or
    *black*; *known* False when the cells could not be read."""

    page: int = -1
    spread: bool = False
    soft: bool = False
    spinner: bool = False
    black: bool = False
    known: bool = False

    @property
    def screen(self) -> tuple[int, bool] | None:
        return (self.page, self.spread) if self.known and not self.black and not self.other_tab else None

    @property
    def other_tab(self) -> bool:
        """The frame shows the stand-in's other tab, no page of the book (`OTHER_PAGE`, single, sharp, no spinner)."""
        return (self.known and not self.black and self.page == OTHER_PAGE and not self.spread and not self.soft
                and not self.spinner)

    def state(self) -> str:
        if self.black:
            return "black"
        if not self.known:
            return "unknown"
        if self.other_tab:
            return "tab"
        if self.spinner and self.soft:
            return "slide"
        return "spinner" if self.spinner else "soft" if self.soft else "sharp"


def check_of(data: int) -> int:
    return ((data & 15) + ((data >> 4) & 15) * 3 + ((data >> 8) & 15) * 5 + 7) & 15


def cells_of(page: int, spread: bool, soft: bool, spinner: bool) -> list[int]:
    """The cells the page draws for a screen (as standin.html's ``code``)."""
    data = (page & 511) | (int(spread) << 9) | (int(soft) << 10) | (int(spinner) << 11)
    check = check_of(data)
    return [*LEAD, *((data >> k) & 1 for k in range(12)), *((check >> k) & 1 for k in range(4))]


def decode(image: Any, top: int, dpr: float = 1.0) -> Shown:
    """What the frame *image* (a capture of the stand-in's client area, RGB) shows: its cells read at their place,
    *top* the rows above the page's content (the browser's own title bar in the client area). A frame dark at every
    point looked at is black. Only some forty pixels are read."""
    if image is None:
        return Shown()
    width, height = image.size
    cell = max(1, round(CELL * dpr))
    x0, y0 = round(CODE_X * dpr), top + round(CODE_Y * dpr)
    points = [(x0 + k * cell + cell // 2, y0 + cell // 2) for k in range(20)]
    probes = [(x0 - max(2, cell // 2), y0 + cell // 2)]
    probes += [(width * i // 6, top + (height - top) * j // 6) for i in range(1, 6) for j in range(1, 6)]
    if not all(0 <= x < width and 0 <= y < height for x, y in points + probes):
        return Shown()
    pick = image.getpixel
    if all(max(pick(p)[:3]) <= DARK for p in probes):
        return Shown(black=True, known=True)
    bits = [1 if sum(pick(p)[:3]) > 3 * 128 else 0 for p in points]
    if tuple(bits[:4]) != LEAD:
        return Shown()
    data = sum(b << k for k, b in enumerate(bits[4:16]))
    check = sum(b << k for k, b in enumerate(bits[16:20]))
    if check != check_of(data):
        return Shown()
    return Shown(page=data & 511, spread=bool(data >> 9 & 1), soft=bool(data >> 10 & 1), spinner=bool(data >> 11 & 1),
                 known=True)


# ---------------------------------------------------------------------------------------------------- the guard
class SelectionGuard:
    """What TASlation chose, checked before anything else and at every step: nothing or the stand-in's window
    (*hwnd*); anything else stops the run (`check` says why: never a title, only that it happened)."""

    def __init__(self, hwnd: int):
        self.hwnd = int(hwnd)
        self.also: set[int] = set()  # (the stand-in's second window: the book's tab moved out, `open_window`)
        self.stopped = ""

    def check(self, selected: Any) -> str:
        if self.stopped:
            return self.stopped
        hwnd = getattr(selected, "hwnd", None) if selected is not None else None
        if selected is not None and hwnd != self.hwnd and hwnd not in self.also:
            self.stopped = "TASlation chose a window that is not the stand-in's"
        return self.stopped


__all__ = ["CONTROL", "HTML", "OPS", "OTHER_PAGE", "OTHER_TITLES", "PAGE_LIST", "PROFILES", "PROFILE_OPTIONS",
           "SelectionGuard", "Shown", "StandinBrowser", "Step", "TAB_STEPS", "TITLE",
           "browser_command", "cells_of", "decode", "file_url", "find_browser", "find_window", "format_script",
           "make_profile", "page_url", "parse_line", "parse_options", "parse_script", "process_tree", "write_control",
           "write_page_list"]

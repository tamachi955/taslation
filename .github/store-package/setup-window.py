"""The trial MSIX package's first-run window, used as a person uses it (.github/workflows/store-package.yml, its models
step): run by the package's own Python through the trial form's alias, it opens the package's own setup window
(`taslation.ui.dialogs.package_setup.SetupDialog`) on the runner's desktop with the program's own settings
(`config.Settings.load`), the window in English and English as the language to translate into, and

1. records what the window shows - its title, its texts, its size on the screen's work area, the ticks empty and the
   button waiting, both ticks inside the window beside the button and not on the page that scrolls (where each shows
   on the screen) - and keeps a picture of it (setup-window.png);
2. ticks the two licences' boxes (their invoke(), as a click does) ONLY when TASLATION_AGREE_OCR_LICENCE and
   TASLATION_AGREE_PLAMO_LICENCE hold install.ps1's exact sentences - setting them is the agreement of whoever set
   them (the workflow says whose) - and otherwise ticks nothing and downloads nothing;
3. presses the button: PLaMo's agreement must be recorded as given in the window, on that press;
4. presses Cancel once some tens of MB came, and checks that the window says it stopped, that what came stays (the
   ``.part`` files and folders) and that the window counts it;
5. presses Try again, watching the parts the stop left every 2 ms: none may start anew (a part seen smaller than at
   the stop was downloaded again), and the files that were whole then are not written again; a picture of the window
   is kept while it downloads (setup-window-downloading.png);
6. once the window closes by itself: done, nothing missing any more (`package_setup.needs`), every OCR model file, the
   translation model and its licence texts checked against their checksums, the fonts there, no ``.part`` left, and
   PLaMo's agreement recorded "window".

    <alias> -u setup-window.py --out SETUP.json --pictures DIR

Each part has its time limit (`LIMITS`); a part that does not get there names what the window said (its reason line,
its progress line, its buttons, how the download ended). SETUP.json: the facts and the checks (each with ok true,
false or null); the exit code 0 when every check held, else 1. Nothing of a book is read or shown: the window's own
texts and the models' files only.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import sys
import threading
import time
import traceback
from pathlib import Path

# install.ps1's sentences ($OcrConsentText, $PlamoConsentText): a licence counts as agreed only when its variable holds
# its sentence exactly. Setting the variable is the agreement of whoever set it - in the workflow the repository
# owner's, said in the comment above the models step's env - and without both nothing here is ticked or downloaded.
OCR_VARIABLE, OCR_SENTENCE = "TASLATION_AGREE_OCR_LICENCE", "I agree to CC BY-NC-SA 4.0"
PLAMO_VARIABLE, PLAMO_SENTENCE = "TASLATION_AGREE_PLAMO_LICENCE", "I agree to the PLaMo Community License"
LANGUAGE = "English"  # the window's language and the language to translate into
CANCEL_AFTER = 20_000_000  # bytes that come before Cancel is pressed (the first OCR model has 44 MB)
DURING_SHARE = 0.2  # the picture during the download: on Try again, once a fifth of the whole came
# seconds each part may take: the window on the screen, the bytes before Cancel, the stop, the rest of the download
LIMITS = {"shown": 60, "before_cancel": 300, "stopped": 120, "finished": 2100}
POLL_S = 0.02
WATCH_S = 0.002
PICTURE_BEFORE = "setup-window.png"
PICTURE_DURING = "setup-window-downloading.png"


class Stuck(Exception):
    """A part did not get where it should within its time limit (or the window ended it before)."""


def package_identity() -> str:
    if sys.platform != "win32":
        return ""
    get = ctypes.WinDLL("kernel32").GetCurrentPackageFullName
    length = ctypes.c_uint32(0)
    if get(ctypes.byref(length), None) != 122:  # ERROR_INSUFFICIENT_BUFFER: there is one
        return ""
    name = ctypes.create_unicode_buffer(length.value)
    return name.value if get(ctypes.byref(length), name) == 0 else ""


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def plain(text: object) -> str:
    """A text as one line (the window wraps its texts into lines)."""
    return " ".join(str(text).split())


def in_part(rel: str) -> bool:
    """Whether a file of the models folder (*rel*, with /) is what a stopped download left: a ``.part`` file or a file
    in a ``.part`` folder."""
    return any(piece.endswith(".part") for piece in rel.split("/"))


def final_place(rel: str) -> str:
    """Where a whole file of a ``.part`` folder lies once the folder is moved into place (``X.part/f`` -> ``X/f``)."""
    pieces = rel.split("/")
    return "/".join(piece[:-5] if piece.endswith(".part") and i < len(pieces) - 1 else piece
                    for i, piece in enumerate(pieces))


def within(inner, outer) -> bool:
    """Whether the rectangle *inner* (left, top, right, bottom) lies wholly in *outer*."""
    return outer[0] <= inner[0] and outer[1] <= inner[1] and inner[2] <= outer[2] and inner[3] <= outer[3]


def overlaps(a, b) -> bool:
    """Whether the rectangles *a* and *b* share any pixel."""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


SHOWN_WITH_THE_BUTTON = ("ocr_box", "plamo_box", "go_btn")


def out_of_sight(places: dict, held: dict) -> list[str]:
    """What keeps the two ticks from showing together with the button, before anything is pressed (nothing when
    they do). *places*: where each shows on the screen, as (left, top, right, bottom) in the screen's pixels, or None
    when it does not show - "window" (the window's inside), "work_area", "page" (the part of the page that scrolls
    which shows) and the ticks and the button (`SHOWN_WITH_THE_BUTTON`); *held*: of each tick, whether it is part of
    that page's content. Each must lie inside the window and the work area, and a tick neither on the page nor over
    the part of it that shows."""
    window, area, page = places.get("window"), places.get("work_area"), places.get("page")
    if window is None:
        return ["the window does not show"]
    wrong: list[str] = []
    for name in SHOWN_WITH_THE_BUTTON:
        place = places.get(name)
        if place is None:
            wrong.append(f"{name} does not show")
            continue
        if not within(place, window) or (area is not None and not within(place, area)):
            wrong.append(f"{name} at {list(place)} is not all inside the window {list(window)}"
                         + (f" and the work area {list(area)}" if area is not None else ""))
        if name == "go_btn":
            continue
        if held.get(name):
            wrong.append(f"{name} is on the page that scrolls")
        elif page is not None and overlaps(place, page):
            wrong.append(f"{name} at {list(place)} is over the page that scrolls {list(page)}")
    return wrong


def files_in(folder: Path) -> dict[str, tuple[int, int]]:
    """Every file under *folder*: its path there (with /) -> (size, modification time in ns)."""
    found: dict[str, tuple[int, int]] = {}
    if not folder.is_dir():
        return found
    for path in folder.rglob("*"):
        try:
            if path.is_file():
                st = path.stat()
                found[path.relative_to(folder).as_posix()] = (st.st_size, st.st_mtime_ns)
        except OSError:
            pass
    return found


class PartWatch(threading.Thread):
    """Every `WATCH_S`, the files a stop left in progress (path -> size then): the smallest size each is seen with. One
    seen smaller than at the stop began anew, and its bytes were downloaded again; one that is gone was moved into
    place whole."""

    def __init__(self, sizes: dict[Path, int]) -> None:
        super().__init__(daemon=True, name="part-watch")
        self.sizes = dict(sizes)
        self.smallest: dict[Path, int] = {}
        self.looks = 0
        self.halt = threading.Event()

    def run(self) -> None:
        while not self.halt.is_set():
            for path, size in self.sizes.items():
                try:
                    now = path.stat().st_size
                except OSError:
                    continue
                if now < self.smallest.get(path, size):
                    self.smallest[path] = now
            self.looks += 1
            time.sleep(WATCH_S)

    def shrunk(self) -> dict[str, list[int]]:
        return {str(p): [self.sizes[p], s] for p, s in self.smallest.items() if s < self.sizes[p]}


class Drive:
    def __init__(self, pictures: Path) -> None:
        self.pictures = pictures
        self.facts: dict = {"checks": [], "limits_s": LIMITS, "cancel_after_bytes": CANCEL_AFTER}
        self.root = None
        self.dialog = None
        self.run = None
        self.clock = time.monotonic()

    # ------------------------------------------------------------------ the record
    def check(self, what: str, ok: bool | None, detail: str = "") -> bool:
        self.facts["checks"].append({"what": what, "ok": None if ok is None else bool(ok), "detail": detail})
        print(f"{'ok' if ok else 'FAILED' if ok is False else 'not shown':10s} {what}" + (f" ({detail})" if detail else ""),
              flush=True)
        return bool(ok)

    def said(self) -> dict:
        """What the window says now: its reason line, its progress line, its totals, its buttons, how the download
        ended, the last lines of its progress and the last progress line of the download."""
        out: dict = {}
        d = self.dialog
        if d is None:
            return out
        for name, widget in (("reason", "reason"), ("progress", "progress"), ("totals", "totals"),
                             ("button", "go_btn"), ("quit", "quit_btn")):
            try:
                out[name] = plain(getattr(d, widget).cget("text"))
            except Exception:  # noqa: BLE001 - (the window is gone)
                out[name] = "(the window is closed)"
        try:
            out["button_state"] = str(d.go_btn.cget("state"))
        except Exception:  # noqa: BLE001
            pass
        out.update(running=bool(d.running), done=bool(d.done), lines=list(d.lines[-5:]),
                   outcome=[d.outcome.state, d.outcome.detail] if d.outcome is not None else None)
        run = d.run_now or self.run
        out["last_progress"] = dict(getattr(run, "last", {}) or {})
        return out

    def said_text(self) -> str:
        s = self.said()
        return "; ".join(f"{k}: {v}" for k, v in s.items() if v not in ("", None, [], {}))

    def pump(self, until, seconds: float, what: str, each=None) -> float:
        """The window's events until *until()* holds, for *seconds* at most (else `Stuck`, naming *what*); *each* runs
        on every turn. The seconds it took."""
        start = time.monotonic()
        while True:
            self.root.update()
            if each is not None:
                each()
            if until():
                return round(time.monotonic() - start, 2)
            if time.monotonic() - start > seconds:
                raise Stuck(f"{what}: not within {seconds} s")
            time.sleep(POLL_S)

    def settle(self, seconds: float) -> None:
        """The window's events for *seconds* (what it does next drawn)."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(POLL_S)

    def picture(self, name: str) -> str:
        """The window as the screen shows it, as *name* in the pictures folder ("" when it could not be taken)."""
        try:
            from PIL import ImageGrab

            self.dialog.lift()
            self.root.update()
            left, top, right, bottom = self.rect()
            ImageGrab.grab(bbox=(left, top, right, bottom), all_screens=True).save(self.pictures / name)
            return name
        except Exception as e:  # noqa: BLE001 - said in the check
            print(f"no picture {name}: {type(e).__name__}: {e}", flush=True)
            return ""

    def rect(self) -> tuple[int, int, int, int]:
        """The window's frame on the screen (its visible bounds, as DWM draws them)."""
        from ctypes import wintypes

        hwnd = int(self.dialog.wm_frame(), 16)
        r = wintypes.RECT()
        if ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(wintypes.HWND(hwnd), 9, ctypes.byref(r), ctypes.sizeof(r)):
            ctypes.WinDLL("user32").GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))  # (no DWM: the window's rect)
        return r.left, r.top, r.right, r.bottom

    @staticmethod
    def work_area() -> tuple[int, int, int, int]:
        from ctypes import wintypes

        r = wintypes.RECT()
        ctypes.WinDLL("user32").SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0)  # SPI_GETWORKAREA
        return r.left, r.top, r.right, r.bottom

    @staticmethod
    def where(widget) -> tuple[int, int, int, int] | None:
        """Where *widget* shows on the screen: (left, top, right, bottom) in the screen's pixels (for the window, its
        inside); None for one that does not show."""
        if widget is None or not widget.winfo_viewable():
            return None
        x, y = widget.winfo_rootx(), widget.winfo_rooty()
        return x, y, x + widget.winfo_width(), y + widget.winfo_height()

    def texts(self, widget=None) -> list[str]:
        """Every text the window shows, in its order (labels, ticks, buttons, the addresses' lines)."""
        import tkinter as tk
        from tkinter import ttk

        widget = widget or self.dialog
        found: list[str] = []
        for child in widget.winfo_children():
            try:
                text = str(child.get()) if isinstance(child, (tk.Entry, ttk.Entry)) else str(child.cget("text"))
            except tk.TclError:
                text = ""
            if plain(text):
                found.append(plain(text))
            found += self.texts(child)
        return found

    # ------------------------------------------------------------------ what the program's start does
    # (each a method of its own: tests/test_store_package.py runs the parts below off the screen, with a stand-in
    # download, through a subclass that leaves the process, the screen and the network alone)
    def prepare(self) -> None:
        """This process as the window's start makes it: another Tcl's variables left out (as ``python -m taslation``
        does first), per-monitor DPI awareness (as ``cli.cmd_gui`` sets it: sizes and pictures in the screen's own
        pixels)."""
        from taslation.capture import enable_dpi_awareness
        from taslation.packaged import leave_foreign_tcl

        leave_foreign_tcl()
        enable_dpi_awareness()

    def load_settings(self):
        from taslation.config import Settings

        return Settings.load()

    def make_root(self):
        """The program's hidden main window (``ui.app.App`` withdraws itself before the setup window)."""
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        return root

    def open_window(self, settings):
        from taslation.ui.dialogs import package_setup as dlg

        return dlg.SetupDialog(self.root, settings, LANGUAGE)

    def on_screen(self) -> bool:
        return bool(self.dialog.winfo_viewable())

    # ------------------------------------------------------------------ the parts
    def go(self) -> None:
        from taslation.packaged import package_data_dir, packaged

        self.prepare()
        import taslation
        from taslation import package_setup
        from taslation import translator_install as tinstall
        from taslation.config import OCR_MODELS
        from taslation.i18n import set_language
        from taslation.translate.models import PLAMO, model_path
        from taslation.ui.dialogs import package_setup as dlg

        set_language("en")
        settings = self.load_settings()
        models, state = Path(settings.models_dir), Path(settings.state_dir)
        self.facts.update(package=package_identity(), taslation=str(Path(taslation.__file__).resolve()),
                          packaged=packaged(), models_dir=str(models), state_dir=str(state),
                          package_data_dir=str(package_data_dir() or ""), python=sys.executable,
                          console_python=tinstall._console_python())
        self.check("the program's own settings name the package's data folder for the models",
                   package_data_dir() is not None and models == package_data_dir() / "models", str(models))

        # 1. the window as it opens
        self.root = self.make_root()
        self.dialog = d = self.open_window(settings)
        seconds = self.pump(self.on_screen, LIMITS["shown"], "the setup window on the screen")
        self.settle(1)
        left, top, right, bottom = self.rect()
        area = self.work_area()
        needs = d.needs
        first = {"title": d.title(), "texts": self.texts(), "seconds": seconds,
                 "rect": [left, top, right, bottom], "size": [right - left, bottom - top], "work_area": list(area),
                 "ocr_tick": bool(d.ocr_var.get()), "plamo_tick": bool(d.plamo_var.get()),
                 "ocr_asked": d.ocr_box is not None, "plamo_asked": d.plamo_box is not None,
                 "button": plain(d.go_btn.cget("text")), "button_state": str(d.go_btn.cget("state")),
                 "quit": plain(d.quit_btn.cget("text")), "totals": plain(d.totals.cget("text")),
                 "needs": {"ocr": [m.dirname for m in needs.ocr], "fonts": len(needs.fonts),
                           "model": needs.switch.needed.id if needs.switch else "", "plamo_licence": needs.plamo_licence,
                           "total_bytes": needs.total_bytes, "have": needs.have, "free_gb": needs.free_gb}}
        self.facts["window"] = first
        self.check(f"the setup window is on the screen, titled '{dlg.TITLE}'", first["title"] == dlg.TITLE,
                   f"'{first['title']}' after {seconds} s")
        fits = left >= area[0] and top >= area[1] and right <= area[2] and bottom <= area[3]
        self.check("all of it on the screen's work area", fits,
                   f"{right - left} x {bottom - top} at {left},{top}; work area {area[2] - area[0]} x {area[3] - area[1]}")
        self.check("it offers the three OCR models, the lettering fonts and PLaMo for English",
                   len(needs.ocr) == len(OCR_MODELS) and len(needs.fonts) == len(package_setup.FONT_FILES)
                   and needs.switch is not None and needs.switch.needed.id == PLAMO.id,
                   f"{first['needs']['ocr']}, {first['needs']['fonts']} fonts, {first['needs']['model']}, "
                   f"{needs.total_bytes / 1e9:.2f} GB")
        self.check("it asks for both licences, the OCR models' and PLaMo's (with their addresses)",
                   first["ocr_asked"] and first["plamo_asked"]
                   and any(package_setup.OCR_LICENCE_URL in t for t in first["texts"])
                   and all(any(url in t for t in first["texts"]) for url in tinstall.PLAMO_LICENCE_URLS))
        self.check("no tick is ticked and the button waits", not first["ocr_tick"] and not first["plamo_tick"]
                   and first["button_state"] == "disabled",
                   f"'{first['button']}' {first['button_state']}, ticks {first['ocr_tick']} {first['plamo_tick']}")
        places = {"window": self.where(d), "work_area": area, "page": self.where(d.page.canvas),
                  **{name: self.where(getattr(d, name)) for name in SHOWN_WITH_THE_BUTTON}}
        held = {name: d.page.holds(getattr(d, name)) for name in ("ocr_box", "plamo_box")}
        first["places"] = {name: list(place) if place is not None else None for name, place in places.items()}
        hidden = out_of_sight(places, held)
        self.check("both ticks show in the window with the button, not on the page that scrolls", not hidden,
                   "; ".join(hidden) or ", ".join(f"{name} {first['places'][name]}"
                                                  for name in ("page", *SHOWN_WITH_THE_BUTTON)))
        shot = self.picture(PICTURE_BEFORE)
        self.facts.setdefault("pictures", {})["before"] = shot
        self.check(f"a picture of it before the download is kept ({PICTURE_BEFORE})", bool(shot) or None)

        # 2. the ticks, only with the agreement
        agreed = {"ocr": os.environ.get(OCR_VARIABLE) == OCR_SENTENCE,
                  "plamo": os.environ.get(PLAMO_VARIABLE) == PLAMO_SENTENCE}
        self.facts["agreed"] = agreed
        self.check(f"the OCR models' licence is agreed through {OCR_VARIABLE} (install.ps1's sentence)", agreed["ocr"])
        self.check(f"PLaMo's licence is agreed through {PLAMO_VARIABLE} (install.ps1's sentence)", agreed["plamo"])
        if not (agreed["ocr"] and agreed["plamo"]):
            self.facts["ticked"] = "nothing: the licences are not agreed, nothing is downloaded"
            return
        for box in (d.ocr_box, d.plamo_box):
            if box is not None:
                box.invoke()
        self.settle(1)
        self.check("with both ticks the button can be pressed", str(d.go_btn.cget("state")) == "normal",
                   f"'{plain(d.go_btn.cget('text'))}' {d.go_btn.cget('state')}")

        # 3. the button
        d.go_btn.invoke()
        self.run = d.run_now
        command = list(self.run.command()) if self.run is not None else []
        self.facts["command"] = command
        record = tinstall.load_record(state)["agreed"].get(tinstall.PLAMO_LICENCE) or {}
        self.facts["agreement_on_the_press"] = record
        self.check("PLaMo's agreement is recorded as given in the window, on the button",
                   record.get("where") == "window" and tinstall.has_agreed(state), json.dumps(record)[:300])
        self.check("the download runs setup_models.py --package-setup with both agreements",
                   "--package-setup" in command and "--agreed" in command and "--plamo-agreed" in command
                   and command[command.index("--plamo-agreed") + 1] == "window", " ".join(command[-8:]))

        # 4. Cancel, some tens of MB in
        def came() -> int:
            last = getattr(self.run, "last", {}) or {}
            return int(last.get("done") or 0) if last.get("phase") == "download" else 0

        seconds = self.pump(lambda: came() >= CANCEL_AFTER or not d.running, LIMITS["before_cancel"],
                            f"{CANCEL_AFTER / 1e6:.0f} MB downloaded")
        if not d.running:
            raise Stuck(f"the download ended before {CANCEL_AFTER / 1e6:.0f} MB came, before Cancel")
        quit_said = plain(d.quit_btn.cget("text"))
        at_cancel = came()
        d.quit_btn.invoke()
        stop_seconds = self.pump(lambda: not d.running, LIMITS["stopped"], "the download stopped after Cancel")
        self.settle(0.5)
        on_disk = files_in(models)
        parts = {rel: size for rel, (size, _t) in on_disk.items() if in_part(rel)}
        stopped = {"seconds_to_cancel": seconds, "bytes_at_cancel": at_cancel, "seconds_to_stop": stop_seconds,
                   "quit_button_said": quit_said, "outcome": [d.outcome.state, d.outcome.detail] if d.outcome else None,
                   "reason": plain(d.reason.cget("text")), "button": plain(d.go_btn.cget("text")),
                   "button_state": str(d.go_btn.cget("state")), "parts": parts, "part_bytes": sum(parts.values()),
                   "have": d.needs.have, "left_bytes": max(0, d.needs.total_bytes - d.needs.have)}
        self.facts["stopped"] = stopped
        self.check("the button said Cancel while it downloaded, and Cancel stopped it",
                   quit_said == "Cancel" and stopped["outcome"] is not None and stopped["outcome"][0] == "cancelled",
                   f"at {at_cancel / 1e6:.1f} MB, stopped in {stop_seconds} s; {stopped['outcome']}")
        self.check("the window says it stopped and that what came is kept", stopped["reason"] == plain(dlg.STOPPED),
                   stopped["reason"])
        self.check("it stays open with Try again", d.winfo_exists() and stopped["button"] == "Try again"
                   and stopped["button_state"] == "normal", f"'{stopped['button']}' {stopped['button_state']}")
        self.check("what came stays on the disk (.part files and folders)", stopped["part_bytes"] > 0,
                   f"{len(parts)} files, {stopped['part_bytes'] / 1e6:.1f} MB")
        self.check("the window counts it: less is left to download", 0 < stopped["have"]
                   and stopped["left_bytes"] < first["needs"]["total_bytes"],
                   f"{stopped['have'] / 1e6:.1f} MB there, {stopped['left_bytes'] / 1e9:.2f} GB left")

        # 5. Try again, the parts watched
        watching = {models / rel: size for rel, size in parts.items() if rel.endswith(".part") and size > 0}
        kept_whole = {rel: was for rel, was in on_disk.items() if not rel.endswith(".part")}
        watch = PartWatch(watching)
        watch.start()
        during: dict = {}
        total = max(1, first["needs"]["total_bytes"])

        def look() -> None:
            if not during and d.running and came() >= DURING_SHARE * total:
                during["at_bytes"] = came()
                during["picture"] = self.picture(PICTURE_DURING)
                during["progress"] = plain(d.progress.cget("text"))

        d.go_btn.invoke()
        self.run = d.run_now
        self.facts["command_again"] = list(self.run.command()) if self.run is not None else []
        try:
            seconds = self.pump(lambda: not d.running and d.run_now is None, LIMITS["finished"],
                                "the download finished after Try again", each=look)
        finally:
            watch.halt.set()
            watch.join(timeout=5)
        self.facts.setdefault("pictures", {})["during"] = during.get("picture", "")
        after = files_in(models)
        rewritten = {rel: [list(was), list(after.get(final_place(rel)) or [])] for rel, was in kept_whole.items()
                     if after.get(final_place(rel)) != was}
        resumed = {"seconds": seconds, "watched": {str(p): s for p, s in watching.items()}, "looks": watch.looks,
                   "began_anew": watch.shrunk(), "kept_whole": sorted(kept_whole), "written_again": rewritten,
                   "picture_at_bytes": during.get("at_bytes"), "progress_said": during.get("progress", "")}
        self.facts["resumed"] = resumed
        self.check(f"a picture of it while it downloads is kept ({PICTURE_DURING})", bool(during.get("picture")) or None,
                   during.get("progress", ""))
        self.check("Try again went on from the parts: none began anew (their sizes every 2 ms)",
                   (not resumed["began_anew"] and watch.looks > 0) if watching else None,
                   f"{len(watching)} parts watched {watch.looks} times; began anew: {resumed['began_anew'] or 'none'}")
        self.check("the files that were whole at the stop were not written again (where they went)", not rewritten,
                   f"{len(kept_whole)} files; written again: {sorted(rewritten) or 'none'}")

        # 6. done
        outcome = [d.outcome.state, d.outcome.detail] if d.outcome is not None else None
        self.check("the download finished and the window closed by itself (done)",
                   d.done and outcome is not None and outcome[0] == "done" and not d.winfo_exists(),
                   f"after {seconds} s; {outcome}")
        left = package_setup.needs(settings, LANGUAGE)
        self.check("nothing translating into English needs is missing any more (package_setup.needs)", left.empty,
                   f"OCR {[m.dirname for m in left.ocr]}, fonts {len(left.fonts)}, model {bool(left.switch)}")
        self.facts["done"] = done = {"files": len(after), "mb": round(sum(s for s, _t in after.values()) / 1e6, 1)}
        done["parts_left"] = sorted(rel for rel in after if in_part(rel))
        self.check("no .part is left in the models folder", not done["parts_left"], ", ".join(done["parts_left"]))
        wrong: list[str] = []
        for model in OCR_MODELS:
            folder = models / model.dirname
            try:
                if model.sums:
                    sums = dict(model.sums)
                else:
                    if sha256_of(folder / "SHA256SUMS") != model.sums_sha256:
                        wrong.append(f"{model.dirname}/SHA256SUMS")
                        continue
                    lines = (folder / "SHA256SUMS").read_text("utf-8").splitlines()
                    sums = {name.lstrip("*"): digest for digest, name in (line.split() for line in lines if line.strip())}
                for name in (*model.required, *model.notices):
                    if sha256_of(folder / name) != sums.get(name):
                        wrong.append(f"{model.dirname}/{name}")
            except OSError as e:
                wrong.append(f"{model.dirname}: {type(e).__name__}")
        self.check("every OCR model's file matches its checksum", not wrong, ", ".join(wrong))
        gguf = model_path(PLAMO, models)
        size = gguf.stat().st_size if gguf.is_file() else -1
        self.check("PLaMo's file has its pinned size and SHA-256", size == PLAMO.size_bytes
                   and sha256_of(gguf) == PLAMO.sha256, f"{gguf.name}, {size:,d} bytes")
        licences = [name for _path, sha, name in tinstall.PLAMO_LICENCE_FILES
                    if not (gguf.parent / name).is_file() or sha256_of(gguf.parent / name) != sha]
        self.check("PLaMo's licence texts lie beside it with their SHA-256", not licences, ", ".join(licences))
        fonts = package_setup.fonts_dir(models)
        missing = package_setup.missing_fonts(models)
        self.check("the lettering fonts are there", not missing,
                   f"{len(package_setup.FONT_FILES) - len(missing)} files, "
                   f"{sum(p.stat().st_size for p in fonts.glob('*') if p.is_file()) / 1e6:.1f} MB"
                   if fonts.is_dir() else "no fonts folder")
        record = tinstall.load_record(state)["agreed"].get(tinstall.PLAMO_LICENCE) or {}
        self.facts["agreement"] = record
        self.check("PLaMo's agreement stays recorded as given in the window, for these licence texts",
                   record.get("where") == "window" and record.get("revision") == PLAMO.revision
                   and tinstall.has_agreed(state), json.dumps(record)[:300])

    def close(self) -> None:
        try:
            if self.dialog is not None and self.dialog.winfo_exists():
                if self.dialog.running:
                    self.dialog._cancel_download()
                    end = time.monotonic() + LIMITS["stopped"]
                    while self.dialog.running and time.monotonic() < end:
                        self.root.update()
                        time.sleep(POLL_S)
                self.dialog.destroy()
            if self.root is not None:
                self.root.destroy()
        except Exception:  # noqa: BLE001 - (closing only)
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description="the trial package's first-run window, used as a person uses it")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pictures", type=Path, required=True)
    args = ap.parse_args()
    args.pictures.mkdir(parents=True, exist_ok=True)
    drive = Drive(args.pictures)
    try:
        drive.go()
    except Stuck as e:
        drive.facts["failure"] = {"at": str(e), "the_window_said": drive.said()}
        drive.check(f"stuck: {e}", False, drive.said_text())
    except Exception as e:  # noqa: BLE001 - said, with where it was
        drive.facts["failure"] = {"at": f"{type(e).__name__}: {e}", "the_window_said": drive.said(),
                                  "traceback": traceback.format_exc()[-3000:]}
        drive.check(f"the drive stopped: {type(e).__name__}: {e}", False, drive.said_text())
    finally:
        drive.facts["seconds"] = round(time.monotonic() - drive.clock, 1)
        drive.close()
        args.out.write_text(json.dumps(drive.facts, indent=1, default=str), "utf-8")
    return 0 if all(c["ok"] is not False for c in drive.facts["checks"]) else 1


if __name__ == "__main__":
    sys.exit(main())

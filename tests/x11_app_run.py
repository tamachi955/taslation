"""(tests/test_x11_app.py's and tests/test_macos_app.py's own; not a test file) TASlation's window as ``taslation gui
--window QUERY --book BOOK`` opens it (`ui.app.App`, run as `ui.app.run_app` runs it), in a process of its own on an X
server or macOS's window server (nothing here is either's: the `taslation.capture` seam names the system's services),
its translations made by the canned engine (tools/canned_engine.py: "Line N." for each line; no model, no translation
program).

    python tests/x11_app_run.py QUERY BOOK

It says where the window has come on its output, one line of JSON each time that changes (`facts`): its see-through
layer up, the viewer chosen and where its frame lies on the screen, how the viewer is followed (the X server's events
or a poll, who is in front, the following of the turns by the keys and what it has seen), the models ready, the page
read (which page: `page_mark`) and its regions translated, the lettering on show (`SeeThrough.shown`, and the boxes
of the patches drawn, in the frame's pixels), the side panes placed, the status line, the boxes that would have asked
the person something (`Boxes`: told here instead, the answer always no, so that a box never holds the run). A line
"quit" on its input closes the window as its own Close does; the last line then says "closed", whether the
see-through windows went with it, and how often the canned engine was started and stopped. Where the layer cannot
start, a line says "failed" and why.

It sends no key and no click and reads no window but the one the query names - not for a person's desktop: the
state folder is the one TASLATION_STATE_DIR names, prepared here (the legal notice dismissed, English, the book in
the Reader role)."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
POLL_MS = 200  # how often the window's state is looked at


def say(line: dict[str, Any]) -> None:
    print(json.dumps(line, default=_plain, ensure_ascii=False), flush=True)


def _plain(value: Any) -> Any:
    """A value JSON has no word for, as one it has (NumPy's numbers, sets, anything else as its text)."""
    if hasattr(value, "item"):
        return value.item()
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    return str(value)


def prepare(state: Path, book: str) -> None:
    """The state folder as a person's is after the first start: the legal notice answered (Japan's, in English),
    the window in English, *book* in the Reader role (a new book opens for editing otherwise)."""
    from taslation import notice
    from taslation.i18n import save_ui_language
    from taslation.ui.translator import remember_role

    state.mkdir(parents=True, exist_ok=True)
    notice.save_country(state, "JP")
    notice.dismiss(state, "en")
    save_ui_language(state, "en")
    remember_role(state, book, "reader")


class Boxes:
    """The boxes that would ask the person (`ui.dialogs.caches.tell` and `ask`, wherever a module of TASlation holds
    them): what they would have said is kept (`said`), and an ask is answered no - a box left open would hold the
    run until its end."""

    def __init__(self) -> None:
        self.said: list[str] = []

    def tell(self, _parent: Any, text: str, *_args: Any, **_kwargs: Any) -> None:
        self.said.append(str(text))

    def ask(self, _parent: Any, text: str, *_args: Any, **_kwargs: Any) -> bool:
        self.said.append(str(text))
        return False

    def install(self) -> None:
        from taslation.ui.dialogs import caches

        for original, replacement in ((caches.tell, self.tell), (caches.ask, self.ask)):
            for name, module in list(sys.modules.items()):
                if module is None or not (name == "taslation" or name.startswith("taslation.")):
                    continue
                for attr, value in list(vars(module).items()):
                    if value is original:
                        setattr(module, attr, replacement)


def page_mark(result: Any) -> str:
    """Which page a result is of, without its text: the first twelve hex digits of SHA-1 of its regions' read text."""
    text = "\n".join(str(getattr(r, "source_text", "") or "") for r in result.regions)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def facts(app: Any, said: list[str]) -> dict[str, Any]:
    """What the window has come to (the module's docstring), read on its own (Tk's) thread."""
    over = getattr(app, "_see_through", None)
    win = getattr(app, "selected", None)
    out: dict[str, Any] = {"layer": over is not None, "chosen": int(win.hwnd) if win is not None else 0,
                           "title": win.title if win is not None else "", "ready": bool(getattr(app, "ready", False)),
                           "busy": bool(getattr(app, "busy", False)), "said": list(said)}
    status = getattr(app, "status_var", None)
    out["status"] = status.get() if status is not None else ""
    if win is not None:
        from taslation.capture import CaptureError, client_rect_on_screen

        try:
            out["origin"] = [int(v) for v in client_rect_on_screen(win.hwnd)]
        except CaptureError:
            out["origin"] = None
    following = getattr(app, "_following", None)  # (`ui.live.Following`: made at the first heartbeat)
    out["follow"] = str(getattr(following, "mode", "") or "")  # "events": the system's window events, "poll"
    out["front"] = str(getattr(following, "owner", "") or "") if following is not None else ""
    turns = getattr(app, "_turn_state", None)  # (`ui.turnfollow.TurnState`: the turns followed by the keys)
    if turns is not None:
        hooks = turns.hooks  # (the `keys` service's: why its tap or grabs are not on, where they are not)
        out["turns"] = {"on": bool(turns.on), "hooked": bool(getattr(hooks, "hooked", False)),
                        "seen": int(getattr(turns.keys, "turns", 0)), "inputs": int(turns.counts.get("inputs", 0)),
                        "by_key": int(turns.counts.get("by_key", 0)), "made": hooks is not None,
                        "installs": int(getattr(hooks, "installs", 0) or 0),
                        "refused": int(getattr(hooks, "refused", 0) or 0),
                        "notices": int(getattr(hooks, "notices", 0) or 0),
                        "disabled": dict(getattr(hooks, "disabled", None) or {})}  # (macOS's tap: its notices)
    result = getattr(app, "last_result", None)
    if result is not None:
        out["regions"] = len(result.regions)
        out["page"] = page_mark(result)
        out["translated"] = [r.translated_text for r in result.translated]
        out["error"] = str(getattr(result, "error", "") or "")
    if over is not None:
        shown = over.shown()
        out["shown"] = None if shown is None else [int(shown[0]), [int(i) for i in shown[1]],
                                                   [int(v) for v in shown[2]], [int(v) for v in shown[3]]]
        why = over.why_not_shown() or {}
        out["boxes"] = [[int(v) for v in box] for box in (why.get("boxes") or ())]
        out["hidden"] = str(why.get("hidden", ""))
        out["panes"] = {side: over.pane_shown(side) for side in ("left", "right")}
        out["own"] = sorted(int(w) for w in over.own_windows())
    return out


def watch(app: Any, boxes: Boxes, on_quit: Callable[[], None]) -> None:
    """The window's state said each time it changes (every POLL_MS), and a line "quit" on the input taken as the
    window's Close."""
    import tkinter as tk

    last: list[str] = [""]

    def look() -> None:
        try:
            line = json.dumps(facts(app, boxes.said), default=_plain, ensure_ascii=False, sort_keys=True)
        except Exception as e:  # noqa: BLE001 - said, and looked at again
            line = json.dumps({"stage": "unreadable", "why": f"{type(e).__name__}: {e}"})
        if line != last[0]:
            last[0] = line
            print(line, flush=True)
        try:
            app.after(POLL_MS, look)
        except tk.TclError:  # (the window has gone)
            pass

    def command(*_args: Any) -> None:
        if sys.stdin.readline().strip() in ("", "quit"):
            app.tk.deletefilehandler(sys.stdin)
            on_quit()

    app.tk.createfilehandler(sys.stdin, tk.READABLE, command)
    app.after(0, look)


def main(argv: list[str]) -> int:
    query, book = argv[1], argv[2]
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(asctime)s %(threadName)s %(name)s %(levelname)s %(message)s")
    state = Path(os.environ["TASLATION_STATE_DIR"])
    prepare(state, book)
    sys.path.insert(0, str(ROOT / "tools"))
    import canned_engine

    from taslation import frames, pipeline  # noqa: F401 (every module in place before the canned engine's stand-ins)
    from taslation.config import Settings
    from taslation.llama_server import finish_all
    from taslation.threads import keep_awake, release_awake
    from taslation.ui import app as app_mod
    from taslation.ui import jobs, live, model_switch, trouble, viewers  # noqa: F401
    from taslation.ui.dialogs import caches, start  # noqa: F401

    server = canned_engine.CannedServer(answer_ms=40)
    engine = canned_engine.CannedEngine(server, load_s=0.2)
    undo = canned_engine.use(engine)
    canned_engine.as_installed()
    boxes = Boxes()
    boxes.install()
    models = os.environ.get("TASLATION_MODELS_DIR")
    settings = Settings(state_dir=state, ui_language="en", target_language="English",
                        **({"models_dir": Path(models)} if models else {}))
    settings.validate()
    say({"stage": "making"})
    app = app_mod.App(settings, window_query=query, book=book, auto=True)
    if app.quit_before_start:  # (the see-through layer could not start: `ui.seethrough.could_not_start`)
        from taslation.capture import layer

        failure = getattr(layer, "start_failure", None)
        say({"stage": "failed", "why": failure() if callable(failure) else "", "said": boxes.said})
        app.destroy()
        return 1
    over = app._see_through
    watch(app, boxes, app._on_close)
    keep_awake(display=True)
    try:
        app.mainloop()
    finally:
        release_awake()
        finish_all()
        undo()
        engine.finish()
        server.stop()
    say({"stage": "closed", "layer_closed": over is None or (not over.hwnd and not over.panes),
         "starts": engine.starts, "stops": engine.stops, "said": boxes.said})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

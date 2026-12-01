"""The install check's look at the server TASlation starts (.github/workflows/install-check.yml): llama.cpp's server
started by the installed program's own engine for the translation model of the target language
(`taslation.translate.models.engine_for` and `launch_for`, as the window's and the commands' translators start it),
held while the workflow reads its process (its command line and its environment), asked once without the key it was
started with (it must refuse that), and then given back to the product, which stops it (`llama_server.finish_all`, as
a command does at its end).

    <the installed .venv's python> hold-engine.py --state STATE.json --release RELEASE

What it found goes to STATE.json in two steps: once the server answers (``"held": true``: the workflow then reads the
process, and makes the file RELEASE when it is done), and once the product has had its end (``"finish"``: the lines it
said, and whether the record of the servers TASlation started is still there). It waits for RELEASE for at most
`HOLD_S` seconds. Exit code 0 when the product started the server, wrote it down as its own, the server refused the
request without its key and the product stopped it at the end; else 1, and 2 when this python is not that of an
installed TASlation's .venv. Names and numbers only: no text of a book is anywhere near this (the request without the
key carries an empty prompt), and the key itself is never written anywhere.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOLD_S = 15 * 60  # how long the server is held for the workflow at most
ASK_TIMEOUT_S = 60  # the request without the key (refused at once; a server that took it computes one token)
REFUSED = 401  # what llama-server answers a request without the key it was started with ("Invalid API Key")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="the translation program started, held and stopped by the installed TASlation")
    ap.add_argument("--state", type=Path, required=True, help="where what was found goes (JSON)")
    ap.add_argument("--release", type=Path, required=True, help="the file whose appearance ends the hold")
    args = ap.parse_args()
    install_dir = Path(sys.prefix).parent
    if sys.prefix == sys.base_prefix or not (install_dir / "taslation" / "__main__.py").is_file():
        print(f"not run by the python of an installed TASlation's .venv: {sys.executable}")
        return 2
    sys.path.insert(0, str(install_dir))  # (the installed program; the workflow also runs this in its folder)
    from taslation import llama_server
    from taslation.config import Settings
    from taslation.translate import models

    settings = Settings.load()
    model = models.model_for_language(settings.target_language)
    engine = models.engine_for(settings)
    launch = models.launch_for(settings, model)
    state: dict = {"model": model.id, "exe": str(engine.exe) if engine.exe else None}
    began = time.monotonic()
    url = None
    try:
        url = engine.serve(launch)
        state["failure"] = None if url else "cancelled"
    except llama_server.EngineFailed as e:
        state["failure"] = f"{e.code}: {e.detail}"[:300]
    state.update(url=url, start_s=round(time.monotonic() - began, 1), pid=engine.own_pid)
    record = llama_server.record_path(settings.state_dir)
    state["record"] = _servers(record)
    if url:
        state["without_key"] = _status_without_key(url)
    state["held"] = True
    _write(args.state, state)
    print("held: " + json.dumps(state), flush=True)
    deadline = time.monotonic() + HOLD_S
    while not args.release.exists() and time.monotonic() < deadline:
        time.sleep(0.5)
    state["released"] = args.release.exists()
    began = time.monotonic()
    state["finish"] = llama_server.finish_all()
    state["finish_s"] = round(time.monotonic() - began, 1)
    state["record_after"] = record is not None and record.is_file()
    _write(args.state, state)
    print("finished: " + json.dumps({k: state[k] for k in ("finish", "finish_s", "record_after")}))
    named = [s for s in state["record"] or [] if s.get("pid") == state["pid"]]
    ok = (state["failure"] is None and state["pid"] is not None and len(named) == 1
          and state.get("without_key") == REFUSED and state["finish"] == [llama_server.STOPPED]
          and not state["record_after"])
    return 0 if ok else 1


def _servers(record: Path | None) -> list[dict] | None:
    """The servers the record of the ones TASlation started names: number, program, address and how many TASlation
    engines use each (never the key it keeps for them); None without a record."""
    try:
        data = json.loads(record.read_text("utf-8"))
    except (AttributeError, OSError, ValueError):
        return None
    return [{"pid": s.get("pid"), "exe": s.get("exe"), "url": s.get("url"), "users": len(s.get("users") or [])}
            for s in (data.get("servers") or []) if isinstance(s, dict)]


def _status_without_key(url: str) -> int | str:
    """The HTTP status the server answers a completion request without its key with (`REFUSED` when it reads its key
    from the environment as it should), or what went wrong. Nothing between: no proxy is asked for 127.0.0.1."""
    body = json.dumps({"prompt": "", "n_predict": 1}).encode()
    request = urllib.request.Request(f"{url}/completion", body, {"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=ASK_TIMEOUT_S) as answer:
            return answer.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError as e:
        return f"{type(e).__name__}: {e}"[:200]


def _write(path: Path, state: dict) -> None:
    path.write_text(json.dumps(state, indent=1), "utf-8")


if __name__ == "__main__":
    sys.exit(main())

"""macOS's own frameworks as the seam calls them (`taslation.osys.macos`, stage 3a of the port: docs/DEVELOPMENT.md),
for real, on macOS alone (GitHub's macOS runner: .github/workflows/macos-core.yml); elsewhere every test here skips,
and the code that calls these functions is tested with them stood in (tests/test_osys.py).

Each question to a framework runs in a child Python of the test's own (`_child`): a function declared with a wrong
type can end a process outright, and so ends only the child, the test saying how. What is checked: libproc names this
process, its parent and its start (`osys.procs`); a thread's quality of service is lowered and raised again by the
thread itself (`taslation.threads`); a power assertion is held under TASlation's name and let go of; a file goes to
the Trash as the Finder moves it, and comes back out of the test's way; the lettering has a font with the script's
letter that FreeType opens for every script it knows, CoreText's or a known path's (`render.fonts`), CoreText's at
least for Latin; CoreFoundation's tokenizer breaks a Thai line between words
alone, and where ICU's own iterator (the system's ``libicucore``, asked here as a reference only) breaks it; the
process's session is the window server's ("aqua") on a runner. The Keychain is tested by tests/test_osys.py, against
a keychain of the workflow's own (``TASLATION_TEST_KEYCHAIN=1``), never a person's.

Nothing here opens a window, sends input, or reaches the network."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS only: its own frameworks, asked for real")

ROOT = Path(__file__).resolve().parent.parent
THAI = "ฉันไม่รู้ว่าเขาจะมาหรือเปล่า"  # "I don't know whether he will come or not", word by word as in THAI_WORDS
THAI_WORDS = ("ฉัน", "ไม่", "รู้", "ว่า", "เขา", "จะ", "มา", "หรือ", "เปล่า")


def _child(code: str, timeout: float = 120) -> dict:
    """*code* run by a child Python of this checkout's (its last line of output: a JSON object), and that object; the
    test fails with the child's words where it ended otherwise (a signal: a function declared wrongly)."""
    env = {**os.environ, "PYTHONPATH": str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    done = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], capture_output=True, text=True,
                          timeout=timeout, env=env, cwd=str(ROOT))
    assert done.returncode == 0, (f"the child ended with {done.returncode}:\n{done.stdout[-3000:]}\n"
                                  f"{done.stderr[-3000:]}")
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    assert lines, done.stderr[-3000:]
    print("\n".join(lines[:-1]))
    return json.loads(lines[-1])


def test_libproc_names_this_process_its_parent_and_its_start():
    said = _child("""
        import ctypes, json, os, sys, time
        from taslation.osys import macos, procs
        me = macos.bsd_info(os.getpid())
        info = procs.info(os.getpid())
        print(json.dumps({"size": ctypes.sizeof(macos.BsdInfo), "pid": me.pbi_pid, "ppid": me.pbi_ppid,
                          "parent": os.getppid(), "started": info.started, "now": time.time(), "exe": info.exe,
                          "listed": os.getpid() in macos.pids(), "children": os.getpid() in procs.parents().get(
                          os.getppid(), []), "gone": procs.info(99999 + 7) is None}))
        """)
    assert said["size"] == 136  # (struct proc_bsdinfo, sys/proc_info.h)
    assert said["pid"] > 0 and said["ppid"] == said["parent"] and said["listed"] and said["children"] and said["gone"]
    assert 0 <= said["now"] - said["started"] / 1e6 < 60  # (microseconds since 1970: it started a moment ago)
    assert Path(said["exe"]).is_file() and Path(said["exe"]).name.lower().startswith("python"), said["exe"]


def test_a_thread_lowers_its_quality_of_service_and_raises_it_again():
    said = _child("""
        import json, threading
        from taslation import threads
        from taslation.osys import macos
        seen = {"main": macos.qos()}

        def run():
            seen["fresh"] = macos.qos()
            seen["before"] = threads.thread_priority()
            seen["lowered"] = threads.lower_priority()
            seen["below"] = (macos.qos(), threads.thread_priority())
            with threads.at_least_normal() as raised:
                seen["held"] = (raised, macos.qos(), threads.thread_priority())
            seen["after"] = (macos.qos(), threads.thread_priority())
            seen["normal"] = (threads.set_priority(threads.NORMAL), macos.qos(), threads.thread_priority())

        thread = threading.Thread(target=run)
        thread.start()
        thread.join(30)
        print(json.dumps(seen))
        """)
    below, normal = -1, 0
    assert said["before"] == normal, said  # (a fresh thread: whatever class it has, none at utility or below)
    assert said["below"] == [0x11, below] and said["after"] == [0x11, below], said
    assert said["held"][0] is True and said["held"][2] == normal and said["held"][1] > 0x11, said
    assert said["normal"][0] is True and said["normal"][2] == normal, said


def test_a_power_assertion_is_held_under_taslation_s_name_and_let_go_of():
    said = _child("""
        import json, subprocess
        from taslation import threads
        from taslation.osys import macos

        def listed():
            out = subprocess.run(["pmset", "-g", "assertions"], capture_output=True, text=True, timeout=30).stdout
            return [line.strip() for line in out.splitlines() if macos.ASSERTION_NAME in line]

        threads.keep_awake(True)
        first, display = macos.held_assertion(), listed()
        threads.keep_awake(False)
        second, system = macos.held_assertion(), listed()
        threads.release_awake()
        print(json.dumps({"first": first, "display": display, "second": second, "system": system,
                          "after": macos.held_assertion(), "left": listed()}))
        """)
    assert said["first"] and said["second"] and said["first"] != said["second"] and said["after"] is None, said
    assert any("PreventUserIdleDisplaySleep" in line for line in said["display"]), said
    assert said["system"] and all("PreventUserIdleSystemSleep" in line for line in said["system"]), said
    assert said["left"] == [], said


def test_a_file_goes_to_the_trash_as_the_finder_moves_it(tmp_path):
    """(the runner's own Trash; the file taken out of it again afterwards where macOS lets this process)"""
    kept = tmp_path / "taslation trash probe.json"
    kept.write_text("{}", encoding="utf-8")
    said = _child(f"""
        import json
        from pathlib import Path
        from taslation import recycle
        from taslation.osys import macos
        path = Path({str(kept)!r})
        can = macos.can_trash(path)
        moved = [str(p) for p in recycle.to_recycle_bin([path])] if can else []
        print(json.dumps({{"here": macos.can_trash_here(), "can": can, "available": recycle.available(),
                          "moved": moved, "left": path.exists()}}))
        """)
    assert said["here"] and said["available"] and said["can"], said
    assert said["moved"] == [str(kept)] and not said["left"] and not kept.exists(), said
    trashed = Path.home() / ".Trash" / kept.name
    try:
        if trashed.exists():
            trashed.unlink()
    except OSError as e:  # (the Trash may be closed to this process by macOS's privacy rules: it stays there)
        print(f"the probe file stays in the Trash: {e}")


def test_a_file_the_trash_does_not_take_stays_and_is_said(tmp_path):
    said = _child(f"""
        import json
        from taslation.osys import macos
        try:
            macos.trash({str(tmp_path / "not there.json")!r})
            print(json.dumps({{"raised": None}}))
        except OSError as e:
            print(json.dumps({{"raised": str(e)}}))
        """)
    assert said["raised"] and "the Trash did not take it" in said["raised"], said


def test_coretext_gives_each_script_a_face_with_its_letter():
    said = _child("""
        import json
        from taslation.render import fonts
        from taslation.osys import macos
        found = {}
        for script, (language, letter) in fonts._CORETEXT.items():
            asked = macos.font_for(letter, language)
            cascade = macos.fonts_for(letter, language)
            path = fonts._coretext_font(script)
            spec = fonts.find_font(text=letter * 3 if script != "lgc" else "Hello", language=language)
            found[script] = {"asked": asked, "cascade": len(cascade), "face": path,
                             "covers": bool(path) and fonts.covers(path, letter),
                             "opens": bool(path) and fonts._opens(path), "chosen": spec.path,
                             "chosen_covers": fonts.covers(spec.path, letter),
                             "chosen_opens": bool(spec.path) and fonts._opens(spec.path)}
        print(json.dumps(found))
        """)
    for script, facts in said.items():
        print(f"{script}: CoreText {facts['asked']} ({facts['cascade']} faces in all) -> {facts['face']}; "
              f"the lettering takes {facts['chosen']}")
    # (CoreText's own face for a script may be one FreeType has no reader for, and its cascade list may hold no other
    # for the script - Chinese on macOS 26 -: the known paths stand in then, said here; the lettering's font must have
    # the letter and open, whichever it is)
    lacking = sorted(script for script, facts in said.items()
                     if not (facts["face"] and facts["covers"] and facts["opens"]))
    print(f"no CoreText face with the script's letter that FreeType opens, the known paths taken: {lacking or 'none'}")
    assert "lgc" not in lacking, said  # (Helvetica Bold itself: CoreText asked at all)
    unchosen = sorted(script for script, facts in said.items()
                      if not (facts["chosen_covers"] and facts["chosen_opens"]))
    assert not unchosen, f"the lettering's font lacks the letter, or FreeType does not open it, for {unchosen}: {said}"


def test_the_tokenizer_breaks_a_thai_line_between_words_as_icu_does():
    said = _child(f"""
        import ctypes, json
        from taslation.osys import icu, macos
        from taslation.render import breaks
        text = {THAI!r}
        data = text.encode("utf-16-le")
        units = len(data) // 2
        mine = macos.line_breaks(data, units, "th")
        english = macos.line_breaks("Hello world, again".encode("utf-16-le"), 18, "en")
        # ICU's own iterator in the system's libicucore (no public interface of Apple's: asked here alone, as the
        # reference the tokenizer is held to)
        lib = ctypes.CDLL("/usr/lib/libicucore.A.dylib")
        lib.ubrk_open.restype = ctypes.c_void_p
        lib.ubrk_open.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int32,
                                  ctypes.POINTER(ctypes.c_int)]
        lib.ubrk_next.restype = ctypes.c_int32
        lib.ubrk_next.argtypes = [ctypes.c_void_p]
        lib.ubrk_first.argtypes = [ctypes.c_void_p]
        lib.ubrk_close.argtypes = [ctypes.c_void_p]
        buffer = ctypes.create_string_buffer(data, len(data) + 2)
        status = ctypes.c_int(0)
        it = lib.ubrk_open(2, b"th", buffer, units, ctypes.byref(status))
        reference = []
        lib.ubrk_first(it)
        while True:
            at = lib.ubrk_next(it)
            if at <= 0 or at >= units:
                break
            reference.append(at)
        lib.ubrk_close(it)
        print(json.dumps({{"mine": mine, "reference": reference, "english": english,
                          "loaded": getattr(icu.load(), "library", None), "cuts": list(breaks.thai_cuts(text))}}))
        """)
    words, at = set(), 0
    for word in THAI_WORDS[:-1]:
        at += len(word)
        words.add(at)
    assert said["english"] == [6, 13], said  # ("Hello " | "world, " | "again": a token starts where a line may)
    assert said["mine"] and set(said["mine"]) <= words, said
    assert said["mine"] == said["reference"], said
    assert "CFStringTokenizer" in (said["loaded"] or "") and said["cuts"] == said["mine"], said


def test_the_session_is_the_window_server_s():
    said = _child("""
        import json
        from taslation import osys
        from taslation.osys import macos
        print(json.dumps({"aqua": macos.aqua_session(), "session": osys.display_session()}))
        """)
    assert said["session"] == (osys_aqua() if said["aqua"] else ""), said
    if os.environ.get("GITHUB_ACTIONS") == "true":  # (a runner has a desktop session of its own: the port probe's)
        assert said["aqua"], said


def osys_aqua() -> str:
    from taslation import osys

    return osys.AQUA

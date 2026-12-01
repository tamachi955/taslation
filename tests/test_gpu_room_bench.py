"""tools/gpu_room_bench.py, the developer's measuring of a judgement of the GPU's memory by the card's capacity: its
rounds, the plans it settles, the per-process counters' parsing and roles, its figures, the translation program's
facts (the buffers its log names, its requests counted on a fake llama-server, its starts and stops by `--loads`,
one a round left running stopped), and what it refuses (beside another TASlation; the port of the Ollama it used
before 2.0.0, which is gone). No model, no GPU, no translation program started, no Ollama."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import gpu_room_bench as bench  # noqa: E402


def test_the_rounds_are_a_plan_a_filler_and_whether_it_computes():
    assert bench.parse_rounds("A, B,B@400,B@600c,") == [bench.Round("A"), bench.Round("B"), bench.Round("B", 400),
                                                        bench.Round("B", 600, True)]
    assert [r.name for r in bench.parse_rounds("A,B@0,B@200c,T@1200c")] == ["A", "B", "B@200c", "T@1200c"]
    assert bench.parse_rounds("") == []
    for bad in ("C", "B@", "B@-1", "Bc", "B@0c", "a"):
        with pytest.raises(ValueError):
            bench.parse_rounds(bad)


def test_the_plans_are_counted_on_the_cards_capacity():
    from taslation.ocr import place

    facts = place.GpuFacts(6144)
    wanted = [place.Need(place.TRANSLATOR, 2070), place.Need(place.READERS, 690, extra=270),
              place.Need(place.CPT, place.CPT_MIB), place.Need(place.LAMA, 680), place.Need(place.LAYOUT, 360)]
    a = bench.plan_of("A", facts, wanted)
    assert a.gpu == (place.TRANSLATOR, place.READERS, place.LAMA, place.LAYOUT) and a.cpu == (place.CPT,)
    assert a.left == 6144 - (2070 + 690 + 680 + 360) - place.CONTEXT_MIB and a.graphs and a.why == place.ROOM
    b = bench.plan_of("B", facts, wanted)
    assert b.gpu == tuple(n.part for n in wanted) and b.cpu == ()
    assert b.left == 6144 - (2070 + 690 + place.CPT_MIB + 680 + 360) - place.CONTEXT_MIB and b.graphs
    lama = bench.plan_of("L", facts, wanted)
    assert lama.cpu == (place.LAMA,) and lama.left == b.left + 680
    # (the judgement on the 6 GB card: everything on the GPU, the graphs too - plan B)
    today = place.judge(facts, wanted, "processor")
    assert today.cpu == () and today.graphs and set(today.gpu) == set(b.gpu)
    assert bench.plan_of("T", facts, wanted) == today
    smaller = place.GpuFacts(4096)  # (a 4 GB card: CPT and the readers go to the processor, unasked here)
    assert bench.plan_of("T", smaller, wanted) == place.judge(smaller, wanted, "processor")
    assert bench.plan_of("T", smaller, wanted).cpu == (place.CPT, place.READERS)
    with pytest.raises(ValueError):
        bench.plan_of("C", facts, wanted)


def test_a_process_there_before_the_tool_is_never_in_one_of_its_trees():
    # (the desktop's process 1592, whose parent 50 ended long ago, and its child 1600; the tool's server given the
    # number 50 later, with its runner 60: the server's tree is 50 and 60 alone)
    watch = bench.CardWatch(None, before=[1592, 1600, 4, bench.os.getpid()])
    table = [(1592, 50), (1600, 1592), (50, bench.os.getpid()), (60, 50), (4, 0)]
    assert watch.tree_of(50, table) == {50, 60}
    assert watch.tree_of(bench.os.getpid(), table) == {bench.os.getpid(), 50, 60}
    assert bench.os.getpid() not in watch.before


def test_the_counters_are_parsed_by_sample_and_summed_by_role():
    lines = ["noise\n", "S\t1700000000000\n", f"100\tdwm\t{746 * bench.MiB}\t{20 * bench.MiB}\n",
             f"200\tchrome\t{300 * bench.MiB}\t0\n", f"201\tchrome\t{31 * bench.MiB}\t{5 * bench.MiB}\n",
             f"300\tllama-server\t{2050 * bench.MiB}\t{3 * bench.MiB}\n", f"301\tollama\t{10 * bench.MiB}\t0\n",
             f"302\tllama-server\t{50 * bench.MiB}\t0\n", f"303\tollama app\t{4 * bench.MiB}\t0\n",
             f"400\tpython\t{900 * bench.MiB}\t0\n", f"401\tpython\t{450 * bench.MiB}\t0\n",
             f"402\tllama-server\t{100 * bench.MiB}\t{2 * bench.MiB}\n", f"600\tconhost\t{12 * bench.MiB}\t0\n",
             f"500\texplorer\t{155 * bench.MiB}\t0\n", "bad\tline\n", "S\t1700000001000\n",
             f"100\tdwm\t{700 * bench.MiB}\t{66 * bench.MiB}\n"]
    samples = bench.parse_counter_lines(lines)
    assert [t for t, _ in samples] == [1700000000.0, 1700000001.0]
    assert samples[0][1][100] == ("dwm", 746, 20) and samples[1][1] == {100: ("dwm", 700, 66)}
    # (300 the translation program under the tool, 402 one under a round's process: both the tool's; 302 a
    # llama-server of someone else's; 301 and 303 an Ollama of the person's own, counted and nothing more)
    roles = bench.by_role(samples[0][1], mine={300, 600}, child={400, 402}, filler={401})
    assert roles == {"dwm": (746, 20), "browser": (331, 5), "ours:engine": (2150, 5), "ollama": (14, 0),
                     "engine:other": (50, 0), "ours:python": (900, 0), "filler": (450, 0), "shell": (155, 0),
                     "ours:other": (12, 0)}
    assert set(roles) <= set(bench.ROLES)
    assert bench.role_of(9, "msedgewebview2", set(), set(), set()) == "others"
    assert bench.role_of(9, "LLAMA-SERVER", {9}, set(), set()) == "ours:engine"
    assert bench.role_of(9, "llama-server-helper", {9}, set(), set()) == "ours:other"  # (not the program's name)


def test_the_figures_are_median_p90_and_the_windows_by_time():
    found = bench.stats(float(v) for v in range(1, 11))
    assert found == {"n": 10, "median": 5.5, "p90": 9.0, "max": 10.0}
    assert bench.stats([]) is None and bench.said(None) == "-" and bench.said(found, 1) == "5.5/9.0 (10)"
    rows = [(1.0, "a"), (2.0, "b"), (3.5, "c")]
    assert bench.window(rows, 1.5, 3.5) == [(2.0, "b"), (3.5, "c")]
    assert bench.nearest(rows, 3.0) == (3.5, "c") and bench.nearest([], 1.0) is None
    spans = [(1.0, 2.0), (5.0, 6.0)]
    assert bench.beside(spans, 1.9, 2.5) and bench.beside(spans, 4.0, 7.0)
    assert not bench.beside(spans, 2.0, 5.0) and not bench.beside([], 0.0, 9.0)


def test_a_round_is_summed_up_from_its_numbers():
    got = {"plan": {"gpu": ["translator"], "cpu": ["cpt"], "left": 900}, "today": {"cpu": ["cpt"], "graphs": True,
                                                                              "short": 0},
           "phases": {"load": [2.0, 9.5], "pages": [10.0, 20.0]},
           "failed_requests": [{"phase": "pages", "why": "NoAnswer"}, {"phase": "pages", "why": "NoAnswer"}],
           "calls": [[11.0, "pages", "charspot", 15.0, "gpu", False], [12.0, "pages", "charspot", 25.0, "gpu", True],
                     [13.0, "pages", "cpt", 160.0, "cpu", True], [9.0, "load", "nar", 99.0, "gpu", False]],
           "requests": [{"t": 12.1, "phase": "pages", "kind": "completion", "first_ms": 200.0, "prompt_ms": 30.0,
                         "prompt_n": 40, "cached_n": 30, "computed_n": 10, "ms": 300.0, "eval_n": 20,
                         "eval_ms": 200.0}],
           "spreads": [{"ms": 5000.0, "first_ms": 900.0, "units": [{"unit": 0, "read_ms": 700.0, "crops": 9},
                                                                    {"unit": 1, "read_ms": 800.0, "crops": 8}]}],
           "engine": {"start_s": 3.2, "setup": {"model_id": "plamo-3-translate-2b", "ctx": 4096, "kv_cache": "q8_0",
                                                "full_window": True, "cache_ram_mib": 256, "gpu": True,
                                                "gpu_missing": False, "chat": False},
                      "gpu_unusable": None, "log_buffers_mib": {"compute": 300.5, "kv": 256.0, "model": 1585.2,
                                                                "total": 2141.7},
                      "stopped": ["The translation program TASlation started was stopped."]}}
    card = [(7.5, 1300, 4650, 1), (12.0, 4000, 1900, 90), (15.0, 4200, 1700, 95), (25.0, 4300, 1600, 0)]
    samples = [(6.0, {1: ("dwm", 746, 0)}), (15.2, {1: ("dwm", 700, 46), 2: ("llama-server", 2050, 0)})]
    r = bench.round_summary(bench.Round("A"), got, card, samples, mine={2}, child_pids=set(), filler_pids=set(),
                            before_t=8.0)
    assert r["before"] == {"used": 1300, "free": 4650} and r["before_roles"] == {"dwm": (746, 0)}
    assert r["pages"]["min_free"] == 1700 and r["pages"]["max_used"] == 4200
    assert r["pages"]["roles_at_peak"] == {"dwm": (700, 46), "ours:engine": (2050, 0)}
    assert r["engine"] == got["engine"]
    assert r["requests"]["pages"]["cached_n"]["median"] == 30 and r["requests"]["pages"]["computed_n"]["median"] == 10
    assert r["readers"]["pages:charspot"]["all"]["median"] == 20.0 and r["readers"]["pages:charspot"]["translating"] == 1
    # (the request ran from 11.8 to 12.1 s: the call ending at 12.0 met it, the one ending at 11.0 did not)
    assert r["readers"]["pages:charspot"]["beside"]["median"] == 25.0
    assert r["readers"]["pages:charspot"]["alone"]["median"] == 15.0
    assert r["readers"]["pages:cpt"]["devices"] == ["cpu"] and r["readers"]["pages:nar"]["all"] is None
    assert r["requests"]["pages"]["tok_s"]["median"] == 100.0
    assert r["spreads"]["first_ms"]["median"] == 900.0 and r["spreads"]["crops"] == 17
    assert r["phase_s"] == {"load": 7.5, "pages": 10.0} and r["failed_requests"] == {"pages": 2}
    said = bench.say_round(r)
    assert any("first lettered 900/900 (1)" in line for line in said)
    assert any("load 7.5" in line and "requests that failed: pages 2" in line for line in said)
    assert any("first event 200/200 (1)" in line and "computed 10/10 (1), from the cache 30/30 (1)" in line
               for line in said)
    program = [line for line in said if "translation program:" in line]
    assert len(program) == 1 and "started in 3.2 s, plamo-3-translate-2b on the GPU, context 4096, KV cache q8_0" \
        in program[0]
    assert "2141.7 MiB on the card by its log (compute 300.5, kv 256, model 1585.2)" in program[0]
    assert "at the end: The translation program TASlation started was stopped." in program[0]


def test_the_buffers_are_read_from_the_programs_log(tmp_path):
    log = "\n".join([
        "0.00.437.552 I load_tensors: offloaded 33/33 layers to GPU",
        "0.00.512.000 I load_tensors:        CUDA0 model buffer size =  1585.24 MiB",
        "load_tensors:   CPU_Mapped model buffer size =   157.50 MiB",
        "llama_kv_cache:      CUDA0 KV buffer size =   224.00 MiB",
        "llama_kv_cache:      CUDA0 KV buffer size =    32.00 MiB",  # (the window's layers' cache, of its own)
        "llama_context:      CUDA0 compute buffer size =   300.50 MiB",
        "llama_context:  CUDA_Host compute buffer size =    20.01 MiB",  # (the host's: not the card's)
        "llama_context:  CUDA_Host  output buffer size =     0.58 MiB",
        "srv  update_slots: all slots are idle"])
    found = bench.log_buffers(log)
    assert found == {"compute": 300.5, "kv": 256.0, "model": 1585.2, "total": 2141.7}
    assert bench.log_buffers("") is None and bench.log_buffers(None) is None
    assert bench.log_buffers("load_tensors:   CPU_Mapped model buffer size =   2048.00 MiB\nno usable GPU found") \
        is None  # (a start on the processor)
    assert bench.log_buffers("CUDA1 model buffer size = 10 MiB\nCUDA0 model buffer size = 5.5 MiB") == {
        "model": 15.5, "total": 15.5}  # (two cards: summed)
    assert bench.buffers_said(found) == "2141.7 MiB on the card by its log (compute 300.5, kv 256, model 1585.2)"
    assert bench.buffers_said(None) == "none named in its log"
    path = tmp_path / "engine.log"
    assert bench.engine_log_buffers(path) is None
    path.write_bytes(log.encode("utf-8") + b"\n\xff broken bytes\n")
    assert bench.engine_log_buffers(path) == found


def test_the_programs_facts_are_its_setup_its_start_and_its_logs_buffers(tmp_path):
    from taslation import llama_server

    (tmp_path / llama_server.LOG_FILE).write_text("CUDA0 model buffer size = 1000.00 MiB\n", encoding="utf-8")
    other = tmp_path / "engine-2.log"
    other.write_text("CUDA0 model buffer size = 1200.00 MiB\nCUDA0 KV buffer size = 64.00 MiB\n", encoding="utf-8")
    setup = llama_server.EngineSetup("plamo-3-translate-2b", 4096, "q8_0", True, 256, True, False, False)

    class Engine:
        started_s = 3.456
        _last_log = None

        def setup(self):
            return setup

    engine = Engine()
    facts = bench.engine_facts(SimpleNamespace(engine=engine), tmp_path)
    assert facts == {"start_s": 3.46, "setup": setup.to_record(), "gpu_unusable": None,
                     "log_buffers_mib": {"model": 1000.0, "total": 1000.0}}
    engine._last_log = other  # (the log the engine names: another, while another TASlation's server wrote the first)
    assert bench.engine_facts(SimpleNamespace(engine=engine), tmp_path)["log_buffers_mib"] == {
        "kv": 64.0, "model": 1200.0, "total": 1264.0}
    assert bench.engine_facts(SimpleNamespace(engine=None), tmp_path) == {
        "start_s": None, "setup": None, "gpu_unusable": None, "log_buffers_mib": None}
    line = bench.engine_said(dict(facts, stopped=[]))
    assert line.startswith("started in 3.46 s, plamo-3-translate-2b on the GPU, context 4096, KV cache q8_0; buffers "
                           "1000 MiB on the card by its log (model 1000)") and line.endswith("nothing to stop")
    assert "on the processor" in bench.engine_said({"setup": dict(setup.to_record(), gpu_missing=True)})


def test_the_requests_are_counted_on_the_client_first_event_and_the_servers_counters():
    from fake_llama_server import FakeLlamaServer

    from taslation.translate.llama_http import Client, TranslationError

    requests: list = []
    failed: list = []
    phase = ["pages"]
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        bench.count_requests(client, lambda: phase[0], requests, failed)
        fake.script.append("Hello there.")
        streamed = client.complete("A prompt of some length.", max_tokens=32, stream=True)
        assert streamed.text == "Hello there."
        warmed = client.warm("A prompt of some length. And more.", n_predict=1)
        phase[0] = "probe_requests"
        pieces: list = []
        fake.script.append('{"translations": []}')
        client.chat([{"role": "user", "content": "Lines."}], max_tokens=64, on_piece=pieces.append)
        fake.fail("error")
        with pytest.raises(TranslationError):
            client.complete("Another.", max_tokens=8)
    assert [(r["phase"], r["kind"]) for r in requests] == [("pages", "completion"), ("pages", "warm"),
                                                           ("probe_requests", "chat")]
    first, warm, chat = requests
    assert first["first_ms"] is not None and 0 <= first["first_ms"] <= first["ms"]
    assert chat["first_ms"] is not None and pieces  # (the chat's first event: its role, before any text)
    assert warm["first_ms"] is None  # (an answer in one piece)
    for row in requests:
        assert row["prompt_n"] and row["eval_n"] and row["eval_ms"] >= 0 and row["prompt_ms"] >= 0
        assert row["prompt_n"] == (row["cached_n"] or 0) + row["computed_n"]
        assert set(row) == {"t", "phase", "kind", "ms", "first_ms", "prompt_n", "prompt_ms", "eval_n", "eval_ms",
                            "cached_n", "computed_n"}  # (no load time: llama-server's answers carry none)
    assert warm["cached_n"] == warmed.cached > 0  # (the prompt before it, held by the server)
    assert len(failed) == 1 and failed[0]["kind"] == "completion" and failed[0]["why"] == "TranslationError"
    assert failed[0]["phase"] == "probe_requests" and failed[0]["ms"] >= 0


def test_loads_start_and_stop_the_program_and_read_its_log(monkeypatch, tmp_path):
    from taslation import llama_server

    monkeypatch.setattr(bench.time, "sleep", lambda _s: None)
    (tmp_path / llama_server.LOG_FILE).write_text("CUDA0 model buffer size = 1000.00 MiB\n", encoding="utf-8")
    said: list = []
    used = iter(range(1000, 100000, 7))

    class Card:
        def memory(self):
            return (6144, next(used), 0)

    class Engine:
        started_s = 2.5
        _last_log = None

        def setup(self):
            return None

    class Translator:
        engine = Engine()

        def release_now(self):
            said.append("stop")
            return []

        def warm_up(self):
            said.append("start")
            return 2.5

        def translate_page(self, lines):
            said.append("ask")
            return [""] * len(lines)

    rows = bench.measure_loads(Translator(), Card(), 2, tmp_path)
    assert said == ["stop", "start", "ask", "ask", "ask", "stop", "start", "ask", "ask", "ask", "stop"]
    assert len(rows) == 2
    for row in rows:
        assert row["after"] > row["base"] and row["peak"] >= row["base"] and row["rise"] == row["after"] - row["base"]
        assert row["engine_start_s"] == 2.5 and row["log_buffers_mib"] == {"model": 1000.0, "total": 1000.0}
        assert "ps_size_mib" not in row and "ps_vram_mib" not in row  # (Ollama's /api/ps: gone with Ollama)


def test_a_program_a_round_left_running_is_stopped_and_nothing_else(monkeypatch, tmp_path):
    from taslation import llama_server

    assert bench.stop_left(tmp_path) == 0  # (no record: nothing)
    record = tmp_path / llama_server.RECORD_FILE
    record.write_text(json.dumps({"servers": [
        {"pid": 10, "started": 123, "exe": r"C:\app\engine\llama-server.exe"},  # (left running by a round)
        {"pid": 11, "started": 456, "exe": r"C:\app\engine\llama-server.exe"},  # (ended: its number may be reused)
        {"pid": "x"}, "not an entry"]}), encoding="utf-8")
    looked: list = []
    stopped: list = []

    def same_process(pid, started, exe=None):
        looked.append((pid, started, exe))
        return pid == 10

    monkeypatch.setattr(llama_server, "same_process", same_process)
    monkeypatch.setattr(llama_server, "stop_server", lambda pid, started: stopped.append((pid, started)) or True)
    assert bench.stop_left(tmp_path) == 1
    assert stopped == [(10, 123)] and not record.exists()
    assert (10, 123, r"C:\app\engine\llama-server.exe") in looked


def test_the_program_is_found_before_any_round():
    exe = Path(bench.__file__)  # (a file that is there)
    launch = SimpleNamespace(model=exe, gpu=True, ctx=4096, kv_cache="q8_0", full_window=True, cache_ram_mib=256)
    ready = bench.program_of(SimpleNamespace(engine=SimpleNamespace(exe=exe), launch=launch, model="plamo"))
    assert ready == {"model": "plamo", "gpu": True, "ctx": 4096, "kv_cache": "q8_0", "full_window": True,
                     "cache_ram_mib": 256, "missing": ""}
    none = bench.program_of(SimpleNamespace(engine=SimpleNamespace(exe=None), launch=launch, model="plamo"))
    assert none["missing"] == bench.NO_PROGRAM
    gone = SimpleNamespace(model=exe.parent / "no-such-model.gguf", gpu=False, ctx=4096, kv_cache="f16",
                           full_window=True, cache_ram_mib=256)
    assert "plamo is not installed" in bench.program_of(SimpleNamespace(engine=SimpleNamespace(exe=exe), launch=gone,
                                                                        model="plamo"))["missing"]


def test_it_refuses_beside_another_taslation_and_has_no_port_now(monkeypatch, capsys):
    import standin_viewer as sv

    with pytest.raises(SystemExit):  # (the Ollama the tool started before 2.0.0 took a port: no such switch now)
        bench.main(["--port", "11437"])
    with pytest.raises(SystemExit):
        bench.main(["--rounds", ""])  # (nothing to do)
    monkeypatch.setattr(sv, "command_lines", lambda: [(4242, "pythonw.exe -m taslation gui")])  # (a person's window)
    monkeypatch.setattr(sv, "processes", lambda: [])
    monkeypatch.setattr(bench, "run", lambda *a: 1 / 0)  # (nothing measured)
    assert bench.main(["--rounds", "A"]) == sv.REFUSED and "4242" in capsys.readouterr().err
    source = Path(bench.__file__).read_text(encoding="utf-8")
    for gone in ("ollama_start", "start_ollama_for", "ollama_url", "/api/generate", "OLLAMA_HOST", "11434", "--port",
                 "keep_alive\": 0"):
        assert gone not in source  # (/api/ps is named once more, in what can no longer be compared)


def test_other_tools_do_not_start_beside_it():
    import standin_viewer as sv

    assert sv.runs_taslation(r"C:\venv\Scripts\python.exe tools\gpu_room_bench.py --rounds A,B")

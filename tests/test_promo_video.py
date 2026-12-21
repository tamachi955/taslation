"""The promotional video tool (tools/promo_video.py) without a window, a model or a manga page: made-up recordings
of drawn rectangles and text, the pages' times taken from the window's page events, the video at real speed (a long
pause cut and said, a page's time never), two sides started together, the cards, the credit on every frame, the
H.264 MP4 read back from its boxes, the GIF made smaller until it fits, and where files may go; recordings from the
start; the 2.0.0 introduction video - the opening (the four steps of a page turned, TASlation's layers), its speed
from a recording timed as the README's figures, the feature run cut from copies of the stand-in's window with the
see-through layer over it, the background beat, the end card - from made-up pictures (``--sample``); every text
against the sentence of the README, the manual or the legal notes it follows; the recorders' command lines, plans and
notes (numbers and ids only)."""

from __future__ import annotations

import json
import re
import struct
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import WINDOWS_FONTS, windows_part
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import promo_video as pv  # noqa: E402
import standin_e2e  # noqa: E402
import standin_viewer as sv  # noqa: E402

from taslation import panes as pn  # noqa: E402

SMALL = (200, 250)


def made_up(tmp_path: Path, name: str, pages, pauses=2000.0, fps: float = 10.0) -> pv.Recording:
    return pv.Recording(pv.made_up(tmp_path / f"{name}.zip", name, pages, pauses, size=SMALL, fps=fps))


def no_cards(**kw) -> pv.Options:
    return pv.Options(title_ms=0, end_ms=0, **kw)


# ---------------------------------------------------------------------------------------------------- the pages' times
def test_page_times_from_the_windows_page_events():
    turns = [{"k": 1, "t": 1000.0, "screen": [1, 0]}, {"k": 2, "t": 9000.0, "screen": [2, 0]},
             {"k": 3, "t": 20000.0, "screen": [3, 0]}]
    displays = [
        {"t": 1050, "screen": [0, 0], "kind": "translated", "lettered": 5},  # the page before, drawn after the turn
        {"t": 1100, "screen": [1, 0], "kind": "live", "lettered": 0},
        {"t": 2000, "screen": [1, 0], "kind": "filling", "lettered": 1},
        {"t": 3000, "screen": [1, 0], "kind": "filling", "lettered": 2},
        {"t": 3500, "screen": [1, 0], "kind": "filling", "lettered": 3},
        {"t": 3600, "screen": [1, 0], "kind": "translated", "lettered": 3},
        {"t": 9100, "screen": [2, 0], "kind": "live", "lettered": 0},  # page 2: no text at all
        {"t": 9800, "screen": [2, 0], "kind": "translated", "lettered": 0},
        {"t": 20100, "screen": [3, 0], "kind": "filling", "lettered": 1},  # page 3: never finished
    ]
    results = [{"t": 3610, "screen": [1, 0], "bubbles": 3}, {"t": 9810, "screen": [2, 0], "bubbles": 0}]
    p1, p2, p3 = pv.page_times(turns, displays, results, end=30000.0)
    assert (p1["first_ms"], p1["page_ms"], p1["result_ms"], p1["bubbles"], p1["finished"]) == (1000, 2500, 2610, 3,
                                                                                              True)
    assert p1["until"] == 9000.0
    assert (p2["first_ms"], p2["page_ms"], p2["bubbles"]) == (None, 810, 0)  # nothing to letter: the page done
    assert (p3["first_ms"], p3["page_ms"], p3["finished"], p3["until"]) == (100, None, False, 30000.0)


def test_pictures_without_a_readable_code_count_from_the_viewers_own_picture():
    turns = [{"k": 1, "t": 1000.0, "screen": [1, 0]}]
    displays = [{"t": 1050, "screen": None, "kind": "translated", "lettered": 5},  # the page before: left out
                {"t": 1100, "screen": None, "kind": "live", "lettered": 0},
                {"t": 1900, "screen": None, "kind": "filling", "lettered": 1},
                {"t": 2400, "screen": None, "kind": "filling", "lettered": 2}]
    (page,) = pv.page_times(turns, displays, [{"t": 2500, "screen": None, "bubbles": 2}], end=5000.0)
    assert (page["first_ms"], page["page_ms"], page["bubbles"]) == (900, 1400, 2)


def test_the_bubbles_lettered_as_the_page_showed_them(tmp_path):
    rec = made_up(tmp_path, "a", [(3000, 4)])
    page = rec.pages[0]
    a = page["t"]
    assert page["page_ms"] == 3000 and page["bubbles"] == 4 and page["first_ms"] == 3000 * 0.45
    assert rec.lettered(0, a + 100) == 0
    assert rec.lettered(0, a + 1360) == 1
    assert rec.lettered(0, a + 2990) == 3
    assert rec.lettered(0, a + 3001) == 4 and rec.lettered(0, a + 9000) == 4
    rec.close()


def test_a_recording_keeps_a_picture_the_same_as_the_last_once(tmp_path):
    writer = pv.RecordingWriter(tmp_path / "r.zip")
    red, blue = Image.new("RGB", (40, 30), (200, 0, 0)), Image.new("RGB", (40, 30), (0, 0, 200))
    assert writer.add(1000.0, red) and not writer.add(1066.0, red.copy()) and writer.add(1133.0, blue)
    writer.finish({"turns": [], "displays": [], "results": [], "end_t": 1200.0})
    rec = pv.Recording(tmp_path / "r.zip")
    assert len(rec.frames) == 3 and len({name for _t, name in rec.frames}) == 2 and rec.size == (40, 30)
    assert rec.picture(rec.at(1100.0)).getpixel((0, 0)) == pytest.approx((200, 0, 0), abs=3)
    assert rec.picture(rec.at(1133.0)).getpixel((0, 0)) == pytest.approx((0, 0, 200), abs=3)
    assert rec.at(0.0) == rec.frames[0][1]  # before the first: the first
    rec.close()


# ---------------------------------------------------------------------------------------------------- the video
def test_one_recording_at_real_speed(tmp_path):
    rec = made_up(tmp_path, "a", [(3400, 6), (2900, 5), (4100, 8)])
    video = pv.Video([rec], no_cards(), fps=30)
    pages = [s for s in video.segments if s.kind == "page"]
    assert [s.body for s in pages] == [3400, 2900, 4100]
    assert pages[0].lead == 0  # the page before the first is the start-up's
    for seg, start in zip(video.segments, video.starts):
        page = rec.pages[seg.index]
        for u in (0.0, 500.0, seg.body - 1, seg.body, seg.body + 300):
            side = pv.side_state(rec, seg.index, u)
            assert side.source_t == pytest.approx(page["t"] + u)  # one ms of the video is one ms of the run
        assert pv.side_state(rec, seg.index, seg.body - 1).watch == "running"
        stopped = pv.side_state(rec, seg.index, seg.body + 200)
        assert stopped.watch == "stopped" and stopped.watch_ms == page["page_ms"]
        assert stopped.lettered == page["bubbles"]
    # the pauses (2 s after a page finished, as the record's pace) shown as they were
    for a, b in zip(pages, pages[1:]):
        real = rec.pages[b.index]["t"] - (rec.pages[a.index]["t"] + a.body)
        assert a.tail + b.lead == pytest.approx(real) and a.cut_after is None and b.cut_before is None
    assert {video.facts(i).note for i in range(len(video))} <= {pv.NOTE_REAL, ""}
    rec.close()


def test_a_long_pause_is_shortened_and_the_caption_says_so(tmp_path):
    rec = made_up(tmp_path, "a", [(3000, 4), (2500, 3), (2800, 5)], pauses=[2000, 6000, 2000])
    video = pv.Video([rec], no_cards(max_pause_ms=2500), fps=30)
    p1, p2, p3 = (s for s in video.segments if s.kind == "page")
    assert p1.cut_after is None
    real = rec.pages[2]["t"] - rec.pages[1]["stop_t"]
    assert p2.cut_after == (pytest.approx(real), 2500) and p3.cut_before == p2.cut_after
    assert p2.tail + p3.lead == pytest.approx(2500)
    assert p2.body == 2500 and p3.body == 2800  # never the pages' own time
    said = {video.facts(i).note for i in range(len(video))}
    assert f"{pv.NOTE_REAL}. Pause between pages shortened from {real / 1000:.1f} s to 2.5 s" in said
    start = video.starts[video.segments.index(p2)]
    assert video.facts(int((start + p2.lead + 1000) * 30 / 1000)).note == pv.NOTE_REAL  # not while the page runs
    rec.close()


def test_two_sides_start_each_page_together_and_the_faster_stops_first(tmp_path):
    slow = made_up(tmp_path, "slow", [(3400, 6), (2900, 5), (4100, 8)])
    fast = made_up(tmp_path, "fast", [(2300, 6), (2000, 5), (2700, 8)])
    video = pv.Video([slow, fast], no_cards(), labels=["A", "B"], fps=30)
    for seg, start in zip(video.segments, video.starts):
        turn = int(round((start + seg.lead) * 30 / 1000)) + 1  # the first frame after the turn
        facts = video.facts(turn)
        assert [s.watch for s in facts.sides] == ["running", "running"]
        assert facts.sides[0].watch_ms == pytest.approx(facts.sides[1].watch_ms)  # the same moment on both
        assert seg.body == max(pv.page_span(slow, seg.index), pv.page_span(fast, seg.index))
        stops = {}
        for i in range(turn, int((start + seg.ms) * 30 / 1000)):
            for s, side in enumerate(video.facts(i).sides):
                if side.watch == "stopped":
                    stops.setdefault(s, i)
        assert stops[1] < stops[0]  # the faster side's stopwatch stops first
        for s, rec in enumerate((slow, fast)):
            page = rec.pages[seg.index]
            assert video.facts(stops[s]).sides[s].watch_ms == page["page_ms"]
            # a side that waits never shows what it showed after its own next turn
            assert all(video.facts(i).sides[s].source_t < page["until"]
                       for i in range(turn, int((start + seg.ms) * 30 / 1000)))
    assert all(f.note in (pv.NOTE_SIDES, "") for f in map(video.facts, range(len(video))))
    slow.close()
    fast.close()


def test_a_stretch_of_the_pages(tmp_path):
    rec = made_up(tmp_path, "a", [(3000, 4), (2500, 3), (2800, 5), (2600, 2)])
    video = pv.Video([rec], no_cards(pages=(2, 3), lead_ms=400))
    pages = [s for s in video.segments if s.kind == "page"]
    assert [(s.number, s.index) for s in pages] == [(1, 1), (2, 2)]
    assert pages[0].lead == 400  # the page before is one of the run's: a lead as any page's
    assert video.facts(len(video) - 1).of == 2
    for bad in ((0, 2), (3, 2), (2, 9)):
        with pytest.raises(SystemExit):
            pv.Video([rec], no_cards(pages=bad))
    rec.close()


def test_a_page_never_finished_says_so(tmp_path):
    rec = made_up(tmp_path, "a", [(3000, 4), (2500, 3)])
    rec.pages[1].update(page_ms=None, stop_t=None, finished=False)
    span = pv.page_span(rec, 1)
    assert span == rec.pages[1]["until"] - rec.pages[1]["t"]
    assert pv.side_state(rec, 1, span - 1).watch == "running"
    assert pv.side_state(rec, 1, span + 10).watch == "unfinished"
    rec.close()


def test_the_cards(tmp_path):
    rec = made_up(tmp_path, "a", [(2000, 3)])
    lines = ["Translation 2x faster", "Measured on a made-up computer", pv.PROJECT]
    video = pv.Video([rec], pv.Options(title_ms=2500, end_ms=4500), "Title\\nsecond line", lines)
    assert [s.kind for s in video.segments] == ["title", "page", "end"]
    assert video.segments[0].ms == 2500 and video.segments[-1].ms == 4500
    assert video.facts(0).kind == "title" and video.facts(len(video) - 1).kind == "end"
    title = video.image(video.facts(0))
    assert title.size == video.layout.size
    with pytest.raises(SystemExit):
        pv.Video([rec], pv.Options(), "T", ["1", "2", "3", "4", "5"])
    assert [s.kind for s in pv.Video([rec], no_cards()).segments] == ["page"]
    rec.close()


def test_an_end_line_too_long_is_set_smaller_before_it_is_wrapped():
    short, long = "Short", "A line of the end card that is much too long to stand at the card's own size"
    assert pv.fitting_size([short], 34, 24, 600) == 34
    size = pv.fitting_size([short, long], 34, 10, 1000)
    assert size < 34 and pv.text_width(long, pv.font(size)) <= 1000 < pv.text_width(long, pv.font(size + 1))
    assert pv.fitting_size([long], 34, 24, 200) == 24  # (no smaller than that: wrapped instead)


def test_every_frame_carries_the_credit(tmp_path):
    a = made_up(tmp_path, "a", [(2000, 3), (1500, 2)], pauses=[2000, 5000])
    b = made_up(tmp_path, "b", [(1500, 3), (1200, 2)])
    for recs in ([a], [a, b]):
        video = pv.Video(recs, pv.Options(title_ms=1000, end_ms=1000), "Title", ["one line"], fps=10)
        layout = video.layout
        w, h = layout.size
        assert w % 2 == 0 and h % 2 == 0 and w <= 1280
        reference = Image.new("RGB", layout.size)
        reference.paste(layout.caption(""), (0, h - layout.caption_h))
        box = layout.credit_box()
        credit = reference.crop(box)
        assert len(credit.getcolors(1 << 16) or ()) > 2  # (letters there)
        for i in range(len(video)):
            assert video.image(video.facts(i)).crop(box).tobytes() == credit.tobytes(), i
    a.close()
    b.close()


def test_the_video_is_at_most_1280_wide_and_never_enlarges(tmp_path):
    big = pv.Recording(pv.made_up(tmp_path / "big.zip", "big", [(1000, 1)], size=(900, 1000), fps=5))
    small = pv.Recording(pv.made_up(tmp_path / "small.zip", "small", [(1000, 1)], size=(500, 600), fps=5))
    assert pv.Video([big], no_cards()).layout.size[0] == 900
    two = pv.Video([big, big], no_cards()).layout
    assert two.size[0] <= 1280 and two.column == 634
    assert pv.Video([big, small], no_cards()).layout.column == 500  # the narrower side's width, not enlarged
    big.close()
    small.close()


# ---------------------------------------------------------------------------------------------------- MP4 and GIF
def box(kind: str, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), kind.encode("latin-1")) + payload


def made_up_mp4() -> tuple[bytes, list[bytes]]:
    """An MP4's boxes as an encoder that writes ``moov`` last leaves them: three samples of ten bytes in ``mdat``."""
    samples = [b"A" * 10, b"B" * 10, b"C" * 10]
    ftyp = box("ftyp", b"isom" + bytes(4) + b"isom")
    mdat = box("mdat", b"".join(samples))
    offsets = [len(ftyp) + 8 + 10 * k for k in range(3)]
    entry = bytes(6) + struct.pack(">H", 1) + bytes(16) + struct.pack(">HH", 320, 240) + bytes(50)
    avc1 = box("avc1", entry + box("avcC", bytes([1, 100, 0, 31, 0xFF, 0xE1, 0])))
    stbl = box("stbl", box("stsd", bytes(4) + struct.pack(">I", 1) + avc1)
               + box("stsz", bytes(4) + struct.pack(">II", 0, 3) + struct.pack(">III", 10, 10, 10))
               + box("stco", bytes(4) + struct.pack(">I", 3) + struct.pack(">III", *offsets)))
    mdia = box("mdia", box("mdhd", bytes(4) + struct.pack(">IIII", 0, 0, 1000, 3000) + bytes(4))
               + box("hdlr", bytes(8) + b"vide" + bytes(13)) + box("minf", stbl))
    return ftyp + mdat + box("moov", box("trak", mdia)), samples


def test_an_mp4_is_read_from_its_boxes_and_its_moov_put_first(tmp_path):
    data, samples = made_up_mp4()
    path = tmp_path / "v.mp4"
    path.write_bytes(data)
    facts = pv.mp4_facts(path)
    assert (facts["entry"], facts["profile"], facts["level"], facts["width"], facts["height"]) == ("avc1", "High", 3.1,
                                                                                                  320, 240)
    assert (facts["frames"], facts["seconds"], facts["moov_first"]) == (3, 3.0, False)
    assert pv.faststart(path) and not pv.faststart(path)
    moved = path.read_bytes()
    assert len(moved) == len(data) and pv.mp4_facts(path)["moov_first"]
    stco = pv.find_box(moved, ["moov", "trak", "mdia", "minf", "stbl", "stco"])
    offsets = struct.unpack(">III", moved[stco[1] + 8:stco[1] + 20])
    assert [moved[o:o + 10] for o in offsets] == samples  # the chunks found where they now are


def test_an_mp4_is_h264_read_back_frame_by_frame(tmp_path):
    if sys.platform != "win32":
        pytest.skip("Media Foundation is Windows'")
    rec = made_up(tmp_path, "a", [(1500, 2)], fps=10)
    video = pv.Video([rec], no_cards(), fps=10)
    try:
        facts = pv.write_mp4(video.frames(), tmp_path / "v.mp4", video.layout.size, 10, len(video))
    except pv.VideoError as e:
        if "did not open" in str(e):
            pytest.skip("no H.264 writer on this computer")
        raise
    assert facts["entry"] == "avc1" and facts["codec"] == "H.264" and facts["moov_first"]
    assert facts["frames"] == facts["read_back_frames"] == len(video)
    assert (facts["width"], facts["height"]) == video.layout.size
    assert facts["hardware_acceleration"] == 0  # (the software encoder: nothing on the GPU)
    assert not list(tmp_path.glob("*.part.*"))
    rec.close()


def test_no_mp4_gives_a_gif_and_says_why(tmp_path, monkeypatch):
    rec = made_up(tmp_path, "a", [(1200, 2)], fps=5)

    def refused(*_a, **_k):
        raise pv.VideoError("Media Foundation's H.264 writer did not open")

    monkeypatch.setattr(pv, "write_mp4", refused)
    report = pv.render([rec], tmp_path / "v.mp4", no_cards(), fps=10)
    assert report["mp4_failed"].startswith("Media Foundation") and report["result"]["format"] == "gif"
    assert Path(report["result"]["path"]) == tmp_path / "v.gif" and (tmp_path / "v.gif").is_file()
    assert not (tmp_path / "v.mp4").exists()
    rec.close()


def test_a_gif_is_made_smaller_until_it_fits(tmp_path):
    rec = made_up(tmp_path, "a", [(1500, 3), (1200, 2)], fps=5)

    def make(width, fps):
        return pv.Video([rec], no_cards(), fps=fps, max_width=int(width))

    steps = ((1.0, 10.0), (0.5, 10.0), (0.3, 5.0))
    whole = pv.write_gif(make, tmp_path / "a.gif", 10 ** 9, 200, steps)
    assert whole["tried"] == [{"width": 200, "fps": 10.0, "bytes": whole["bytes"]}]
    assert whole["seconds"] == pytest.approx(make(200, 10).ms / 1000, abs=0.1)
    smaller = pv.write_gif(make, tmp_path / "b.gif", whole["bytes"] - 1, 200, steps)
    assert len(smaller["tried"]) >= 2 and smaller["bytes"] <= whole["bytes"] - 1
    assert (tmp_path / "b.gif").stat().st_size == smaller["bytes"] and Image.open(tmp_path / "b.gif").n_frames > 1
    with pytest.raises(pv.VideoError):
        pv.write_gif(make, tmp_path / "c.gif", 100, 200, steps)
    assert not (tmp_path / "c.gif").exists() and not list(tmp_path.glob("*.part.*"))
    rec.close()


def test_gif_frame_times_add_up():
    for fps in (8.0, 10.0, 15.0, 30.0):
        times = pv.gif_durations(300, fps)
        assert all(t % 10 == 0 for t in times) and abs(sum(times) - 300 * 1000 / fps) <= 10


# ---------------------------------------------------------------------------------------------------- the record's parts
def test_where_files_go(tmp_path):
    with pytest.raises(SystemExit):
        pv.check_video_path(ROOT / "tools" / "promo.mp4")  # could be committed
    with pytest.raises(SystemExit):
        pv.check_video_path(pv.REAL_STATE / "promo.mp4")
    assert pv.check_video_path(tmp_path / "promo.mp4") == (tmp_path / "promo.mp4").resolve()
    for bad in (ROOT / "rec.zip", pv.REAL_STATE / "rec.zip"):
        with pytest.raises(SystemExit):
            pv.check_scratch_path(bad)
    assert pv.check_scratch_path(tmp_path / "rec.zip") == (tmp_path / "rec.zip").resolve()


# ---------------------------------------------------------------------------------------------------- from the start
FPS = 10.0


def from_start(tmp_path: Path, name: str, mode: str, **kw) -> pv.Recording:
    return pv.Recording(pv.made_up_start(tmp_path / f"{name}.zip", name, mode, size=SMALL, fps=FPS, **kw))


def page_frames(video: pv.Video) -> list[pv.FrameFacts]:
    return [f for f in map(video.facts, range(len(video))) if f.kind == "page"]


def test_a_recording_from_the_start_is_timed_from_the_windows_appearance(tmp_path):
    rec = from_start(tmp_path, "a", "start", appear_ms=900, ready_ms=4800, first_ms=6000, page_ms=9000, bubbles=4)
    assert rec.mode == "start" and rec.from_start
    assert rec.appeared == pytest.approx(rec.meta["launch_t"] + 900, abs=1000 / FPS)  # its first picture drawn
    (page,) = rec.pages
    assert page["start"] and page["t"] == rec.appeared and page["screen"] == [0, 0]
    assert (page["first_ms"], page["page_ms"], page["bubbles"], page["finished"]) == (6000, 9000, 4, True)
    facts = pv.start_facts(rec)
    assert facts["ready_after_appeared_s"] == round((rec.ready_t - rec.appeared) / 1000, 2)
    assert (facts["first_bubble_after_appeared_s"], facts["last_bubble_after_appeared_s"]) == (6.0, 9.0)
    plain = made_up(tmp_path, "plain", [(2000, 3)])
    assert plain.mode == "turns" and not plain.from_start and pv.start_facts(plain) is None
    assert plain.appeared == plain.first  # (no appearance noted: its first picture)
    rec.close()
    plain.close()


def test_a_segments_real_time_through_a_stretch_shown_faster():
    seg = pv.Segment("page", pv.shown_ms(1000 + 6000 + 500, ((1000.0, 5000.0, 4.0),)), lead=1000, body=6000,
                     tail=500, speeds=((1000.0, 5000.0, 4.0),))
    assert seg.ms == 7500 - 3000  # (4 s shown in 1 s)
    assert [seg.u_at(v) for v in (0, 1000, 2000, 2500, 3000, 4000, 4500)] == [-1000, 0, 1000, 3000, 5000, 6000, 6500]
    assert [seg.factor_at(v) for v in (1999, 2000, 2999, 3000)] == [1.0, 4.0, 4.0, 1.0]
    plain = pv.Segment("page", 7500, lead=1000, body=6000, tail=500)
    assert all(plain.u_at(v) == v - 1000 and plain.factor_at(v) == 1.0 for v in (0, 1234, 7500))
    assert pv.sped(0, 999, 4) == () and pv.sped(0, 2000, 1) == () and pv.sped(0, 2000, 4) == ((0, 2000, 4.0),)


def test_the_starts_quiet_stretch_is_sped_up_and_the_clocks_show_real_seconds(tmp_path):
    slow = from_start(tmp_path, "slow", "start", ready_ms=4900, first_ms=8000, page_ms=11000)
    fast = from_start(tmp_path, "fast", "start", appear_ms=1000, ready_ms=4700, first_ms=6000, page_ms=8000)
    opts = no_cards(start_speed=4, start_head_ms=1000, real_before_ms=1500)
    video = pv.Video([slow, fast], opts, labels=["0.7.0", "0.8.0"], fps=FPS)
    (seg,) = video.segments
    assert seg.lead == 0 and seg.body == 11000 and seg.speeds == ((1000, 6000 - 1500, 4.0),)
    assert seg.ms == pytest.approx(11000 + seg.tail - 3500 * 0.75)
    frames = page_frames(video)
    sped = [f for f in frames if f.speed > 1]
    assert sped and all(f.speed == 4 and f.note == pv.sped_note(4) and "x4" in f.note for f in sped)
    assert all(f.note == pv.NOTE_START_SIDES for f in frames if f.speed == 1)
    steps = set()
    for a, b in zip(frames, frames[1:]):  # one frame of the video: 4 x 100 ms of the clocks while sped, else 100 ms
        if a.sides[0].watch == b.sides[0].watch == "running" and a.speed == b.speed:
            step = b.sides[0].watch_ms - a.sides[0].watch_ms
            assert step == pytest.approx(1000 / FPS * a.speed)
            steps.add(round(step))
    assert steps == {100, 400}
    for f in frames:  # both clocks from each window's appearance, the same real seconds on both
        if all(s.watch == "running" for s in f.sides):
            assert f.sides[0].watch_ms == pytest.approx(f.sides[1].watch_ms)
            assert f.sides[0].source_t - slow.appeared == pytest.approx(f.sides[1].source_t - fast.appeared)
    assert all(s.lettered == 0 and s.first_ms is None for f in sped for s in f.sides)  # no bubble while sped up
    last_sped = max(f.sides[1].watch_ms for f in sped)
    assert last_sped <= 6000 - 1500 + 1  # the real time before the first of the first bubbles shown as it was
    end = frames[-1]
    assert [s.watch for s in end.sides] == ["stopped", "stopped"]
    assert [s.watch_ms for s in end.sides] == [11000, 8000] and [s.first_ms for s in end.sides] == [8000, 6000]
    assert [s.ready for s in end.sides] == [True, True]
    assert end.sides[0].start_ms == pytest.approx(slow.ready_t - slow.appeared)  # the start's clock stops at ready
    summary = video.summary()
    assert summary["kind"] == "start" and summary["sped"] == [{"page": 1, "from_s": 1.0, "to_s": 4.5, "factor": 4.0,
                                                               "real_s": 3.5, "shown_s": 0.88}]
    slow.close()
    fast.close()


def test_a_start_shown_in_full(tmp_path):
    rec = from_start(tmp_path, "a", "start", first_ms=6000, page_ms=8000)
    video = pv.Video([rec], no_cards(start_speed=1), fps=FPS)
    (seg,) = video.segments
    assert seg.speeds == () and seg.ms == seg.lead + seg.body + seg.tail
    frames = page_frames(video)
    assert all(f.speed == 1 and f.note == pv.NOTE_START for f in frames)
    assert all(f.sides[0].watch_ms == pytest.approx(min(f.ms, 8000)) for f in frames)  # one ms shown is one ms
    rec.close()


def test_a_turn_at_ready_shows_each_window_from_its_appearance_and_times_the_turn(tmp_path):
    slow = from_start(tmp_path, "slow", "turn_at_ready", appear_ms=900, ready_ms=4900, first_ms=7000,
                      page_ms=11000, turn_ms=150)
    fast = from_start(tmp_path, "fast", "turn_at_ready", appear_ms=1000, ready_ms=4300, first_ms=2600,
                      page_ms=6600, turn_ms=150)
    video = pv.Video([slow, fast], no_cards(), labels=["0.7.0", "0.8.0"], fps=FPS)
    (seg,) = video.segments
    stretch = [r.pages[0]["t"] - r.appeared for r in (slow, fast)]
    assert seg.lead == max(stretch) and seg.body == 11000
    assert seg.speeds == ((-seg.lead + 1000, -1500, 4.0),)
    frames = page_frames(video)
    first = frames[0]
    assert first.sides[0].present and not first.sides[1].present  # (the side whose start was shorter: not there yet)
    assert first.sides[1].start_ms is None
    turn = next(f for f in frames if f.sides[0].watch == "running")
    assert turn.sides[1].watch == "running" and turn.sides[0].watch_ms == turn.sides[1].watch_ms  # one moment
    before = [f for f in frames if f.ms < turn.ms]
    assert all(s.watch == "ready" and s.watch_ms == 0 and s.lettered == 0 for f in before for s in f.sides)
    assert any(f.speed == 4 for f in before) and all(f.speed == 1 for f in frames if f.ms >= turn.ms)
    for s, rec in enumerate((slow, fast)):  # the first bubble on the turn's clock, from the moment it was lettered
        marked = [f for f in frames if f.sides[s].first_ms is not None]
        assert marked and marked[0].sides[s].first_ms == rec.pages[0]["first_ms"]
        assert marked[0].sides[s].watch_ms >= rec.pages[0]["first_ms"] and marked[0].sides[s].lettered >= 1
        assert all(f.sides[s].lettered == 0 for f in frames if f.ms < marked[0].ms)
        ready = next(f for f in frames if f.sides[s].ready)
        assert ready.sides[s].start_ms == pytest.approx(rec.ready_t - rec.appeared)
    assert [s.watch_ms for s in frames[-1].sides] == [11000, 6600]
    facts = pv.start_facts(fast)
    assert facts["turn_after_ready_s"] == 0.15 and facts["first_bubble_after_turn_s"] == 2.6
    assert facts["first_bubble_after_sharp_s"] == round((2600 - 260) / 1000, 2)
    slow.close()
    fast.close()


def test_two_recordings_of_other_kinds_are_not_put_side_by_side(tmp_path):
    rec = pv.Recording(pv.made_up(tmp_path / "turns.zip", "t", [(2000, 3), (1800, 2)], size=SMALL, fps=FPS))
    start = from_start(tmp_path, "s", "start")
    at_ready = from_start(tmp_path, "r", "turn_at_ready")
    for pair in ([rec, start], [start, at_ready]):
        with pytest.raises(SystemExit):
            pv.Video(pair, no_cards())
    rec.close()
    start.close()
    at_ready.close()


def test_every_frame_from_the_start_carries_the_credit_and_says_its_speed(tmp_path):
    a = from_start(tmp_path, "a", "turn_at_ready", first_ms=6000, page_ms=8000)
    b = from_start(tmp_path, "b", "turn_at_ready", appear_ms=1200, first_ms=2000, page_ms=4000)
    video = pv.Video([a, b], pv.Options(title_ms=500, end_ms=500), "Title", ["one line"], fps=5)
    layout = video.layout
    w, h = layout.size
    reference = Image.new("RGB", layout.size)
    reference.paste(layout.caption(""), (0, h - layout.caption_h))
    box = layout.credit_box()
    credit = reference.crop(box).tobytes()
    for i in range(len(video)):
        facts = video.facts(i)
        image = video.image(facts)
        assert image.crop(box).tobytes() == credit, i
        if facts.kind == "page" and facts.speed > 1:  # the badge on the picture, in amber
            corner = image.crop((0, layout.header_h, layout.column // 3, layout.header_h + layout.header_h))
            assert any(abs(r - pv.AMBER[0]) < 12 and abs(g - pv.AMBER[1]) < 12 and abs(bl - pv.AMBER[2]) < 12
                       for _n, (r, g, bl) in corner.getcolors(1 << 16))
    a.close()
    b.close()


def test_a_picture_of_another_size_during_the_start_keeps_the_scale(tmp_path):
    writer = pv.RecordingWriter(tmp_path / "r.zip")
    small, full = Image.new("RGB", (100, 120), (200, 0, 0)), Image.new("RGB", (200, 240), (0, 0, 200))
    writer.add(1000.0, small)
    writer.add(1100.0, full)
    writer.finish({"turns": [], "displays": [], "results": [], "end_t": 3000.0, "mode": "start", "appeared_t": 1000.0,
                   "ready_t": 1500.0, "picture": [200, 240], "start_screen": [0, 0]})
    rec = pv.Recording(tmp_path / "r.zip")
    video = pv.Video([rec], no_cards(), fps=FPS)
    pw, ph = video.layout.pictures[0]
    early = video.scaled(0, rec.at(1000.0))
    assert early.size == (pw, ph)
    assert early.getpixel((2, 2)) == pytest.approx((200, 0, 0), abs=8)  # at the window's own scale, top left ...
    assert early.getpixel((pw - 2, ph - 2)) == pv.BG  # ... not stretched over the whole picture
    rec.close()


# ---------------------------------------------------------------------------------------------------- the texts
DOCS = (pv.README, pv.MANUAL, pv.LEGAL)


def documents() -> dict[str, str]:
    """The documents the video's texts follow, a run of white space as one space, bold marks left out."""
    return {doc: " ".join((ROOT / doc).read_text(encoding="utf-8").replace("**", "").split()) for doc in DOCS}


def every_said():
    yield from pv.SAID.items()
    yield from ((f"layer {name}", said) for name, said in pv.LAYERS)
    for f in (pv.ERASE_BEAT, *pv.FEATURES, *pv.OPTIONAL_FEATURES):
        yield f"{f.id} headline", f.headline
        if f.sub is not None:
            yield f"{f.id} sub", f.sub
        for tile in f.tiles:
            yield f"{f.id} {tile.kind}", tile.label
            if tile.note is not None:
                yield f"{f.id} {tile.kind} note", tile.note


def test_every_text_follows_the_documents_or_is_marked_the_tools_own():
    docs = documents()
    languages = str(pv.code_languages())  # (the opening's end card's count, the code's own)
    for where, said in every_said():
        assert said.follows or said.own.strip(), where
        for cite in said.follows:
            assert cite.doc in docs, f"{where}: {cite.doc} is not one of the documents the video follows"
            quote = " ".join(cite.quote.replace("**", "").replace("{languages}", languages).split())
            assert quote in docs[cite.doc], f"{where}: {cite.doc} no longer says {cite.quote!r}"
    # the four steps of a page turned: nothing of keys held or passed on, the README's or the manual's each
    steps = [pv.SAID[f"step{k}"].text for k in range(1, 5)]
    assert steps == ["You turn the page in your viewer, with its own keys or clicks.",
                     "TASlation takes a screenshot of the viewer's window.",
                     "It translates the page on this computer.",
                     "It shows the translation over the page, on its see-through layer."]
    assert not any(w in " ".join(steps).lower() for w in ("hold", "held", "hook", "pass"))
    assert [c.quote for c in pv.SAID["speed_cpu"].follows] == ["It runs without a GPU too"]
    assert pv.SAID["end_concept"].text == pv.SAID["title"].text == pv.CONCEPT
    assert pv.SAID["end_address"].text == pv.PROJECT == "github.com/tamachi955/taslation"
    assert [name for name, _said in pv.LAYERS] == ["OCR", "ERASE", "TRANSLATE", "LETTER"]
    assert all(said.own == pv.OWNER for _name, said in pv.LAYERS)  # (the owner's own lines)


def test_the_tool_has_no_word_of_the_translator_server_it_no_longer_starts():
    assert "ollama" not in (ROOT / "tools" / "promo_video.py").read_text(encoding="utf-8").lower()


# ---------------------------------------------------------------------------------------------------- the opening
@pytest.fixture(scope="module")
def opening(tmp_path_factory):
    """The sample opening (made-up pictures), its speed from a made-up recording."""
    rec = pv.Recording(pv.sample_speed(tmp_path_factory.mktemp("opening")))
    yield pv.Opening(pv.sample_opening_assets(), speed=rec)
    rec.close()


def test_the_openings_times_add_up():
    spans = pv.beat_spans()
    assert list(spans) == [b.id for b in pv.OPENING_BEATS] == ["viewer", "together", "steps", "inside", "layers",
                                                                "hold"]
    edges = list(spans.values())
    assert edges[0][0] == 0 and edges[-1][1] == pytest.approx(pv.OPENING_SECONDS)
    assert all(a[1] == pytest.approx(b[0]) for a, b in zip(edges, edges[1:]))  # (one after another, no gap)
    assert pv.OPENING_SECONDS == pytest.approx(20.0)
    steps = spans["steps"][1] - spans["steps"][0]
    assert list(pv.STEP_AT) == sorted(pv.STEP_AT) and all(0 <= at < steps for at in pv.STEP_AT)
    m = pv.STEP_MOMENTS
    assert (m["pressed"] < m["key_arrives"] < m["turned"] <= m["screenshot"] < m["shot_arrives"] <= m["work_from"]
            < m["work_to"] <= m["filled_from"] < m["filled_to"] < steps and m["to_you"] < m["seen"] < steps)
    # (each step lit as what it says begins)
    assert pv.STEP_AT[1] <= m["screenshot"] and pv.STEP_AT[2] <= m["work_from"] and pv.STEP_AT[3] <= m["filled_from"]
    assert len(pv.STEP_COLOURS) == len(pv.STEP_AT) == 4
    layers = spans["layers"][1] - spans["layers"][0]
    for (a, d), (after, _d) in zip(pv.NAMED, [*pv.NAMED[1:], (layers, 0.0)]):  # (each named after the one before)
        assert d >= 2 * pv.FORWARD_S and a + d <= after + 1e-9
    assert all(0 <= a < b <= pv.NAMED[1][1] - pv.FORWARD_S for a, b, _to in pv.ERASE_SHOWS)
    assert [to for _a, _b, to in pv.ERASE_SHOWS] == [0.0, 1.0, 0.0, 1.0]  # before, after, before, after
    assert pv.NAMED[3][0] + pv.NAMED[3][1] <= pv.TO_EYE_AT < layers


def test_the_openings_speed_is_in_real_time(opening):
    speed = opening.speed
    assert opening.parts == round(pv.OPENING_SECONDS * opening.fps)
    assert len(opening) == opening.parts + len(speed)
    (page,) = speed.pages  # (one turn: at the stand-in's size a screen of two pages)
    assert speed.t0 == pytest.approx(page["t"] - pv.SPEED_LEAD_S * 1000)  # (the still wait before the turn cut)
    assert speed.t1 == pytest.approx(page["stop_t"] + pv.SPEED_HOLD_S * 1000)
    steps = [speed.real(i + 1) - speed.real(i) for i in range(len(speed) - 1)]
    assert steps == pytest.approx([1000 / opening.fps] * len(steps), abs=1e-3)  # (a 30th of a second: nothing faster)
    assert len(speed) == round((speed.t1 - speed.t0) / 1000 * opening.fps)
    assert 27 <= opening.seconds <= 30
    for i in (0, opening.parts - 1, opening.parts, opening.parts + 7, len(opening) - 1):
        assert opening.frame(i).size == pv.OPENING_SIZE


def test_a_layer_in_front_hides_the_names_it_would_cover(opening):
    start, met = opening.spans["layers"][0], 0
    for i in range(1, 5):
        a, d = pv.NAMED[i - 1]
        layers = a + d / 2  # (the layer fully forward)
        assert opening.forward(layers, i) == pytest.approx(1.0)
        quads = opening.stack(opening.camera(start + layers), 1.0, layers)
        card = pv.quad_box(quads[i])
        labels = opening.labels(layers, quads)
        assert labels[i][1] > 0.9  # (its own name, above it)
        covered = [j for j, (label, _a) in enumerate(labels)
                   if j != i and pv.boxes_meet(pv.label_box(quads[j][0], j, label), card)]
        assert all(labels[j][1] < 0.01 for j in covered), (i, covered)
        met += len(covered)
    assert met  # (the cards in front do come over other names)
    assert pv.boxes_meet((0, 0, 10, 10), (5, 5, 20, 20)) and not pv.boxes_meet((0, 0, 10, 10), (10, 0, 20, 10))
    assert pv.quad_box([[3, 4], [9, 2], [8, 7], [1, 6]]) == (1, 2, 9, 7)


def drawn(canvas):
    """The texts on *canvas* (`Canvas.texts`), each with how strongly it is drawn: its alpha times its colour's
    distance from the ground."""
    return [(text, alpha * max(abs(c - g) for c, g in zip(colour, pv.O_BG)))
            for kind, _xy, text, _size, _bold, colour, alpha, _anchor in canvas.texts if kind == "text"]


def covered(texts, text):
    """How strongly each piece of *text* is drawn among *texts* (`drawn`): the texts that are parts of it, all its
    words among them."""
    pieces = [(t, ink) for t, ink in texts if t.strip() and t in text]
    assert set(text.split()) <= set(" ".join(t for t, _ink in pieces).split()), text
    return [ink for _t, ink in pieces]


def test_every_text_with_a_turn_is_there_dimmed_from_its_parts_first_frame(opening):
    spans = opening.spans
    texts = {"steps": [(line, pv.STEP_AT[k]) for k, _top, lines in opening.steps for line in lines]
             + [(pv.SAID[key].text, at) for key, at in pv.TAG_AT.items()],
             "layers": [(line, pv.NAMED[i - 1][0]) for i, _top, lines in opening.column
                        for line in (pv.LAYERS[i - 1][0], *lines)]}
    assert set(texts) == set(pv.opening_turns())
    for part, items in texts.items():
        start = spans[part][0]
        first = drawn(opening.canvas_at(start))
        for text, at in items:
            ink = [i for t, i in first if t == text]
            assert ink and min(ink) >= 70, (part, text)  # (there, and dimmed so as to be read)
            later = [i for t, i in drawn(opening.canvas_at(start + at + pv.FLASH_S + 0.01)) if t == text]
            assert max(later) > max(ink) + 40, (part, text)  # (full ink from its turn)


def test_every_flash_is_inside_its_part():
    spans = pv.beat_spans()
    layers = [at for _name, at in pv.opening_turns()["layers"]]
    assert layers == sorted(layers) and len(layers) == len(pv.LAYERS)  # (the layers lit in the order they work)
    for part, turns in pv.opening_turns().items():
        length = spans[part][1] - spans[part][0]
        for name, at in turns:
            assert 0 <= at and at + pv.FLASH_S <= length + 1e-9, (part, name)
    assert pv.pulse(0.99, 1.0) == pv.pulse(1.0, 1.0) == pv.pulse(1.0 + pv.FLASH_S, 1.0) == 0.0
    assert pv.pulse(1.0 + pv.FLASH_S * pv.FLASH_PEAK, 1.0) == pytest.approx(1.0)
    assert pv.lit(0.99, 1.0) == 0.0 and pv.lit(1.0 + pv.FLASH_S, 1.0) == 1.0
    assert pv.turn_colour(pv.O_INK, pv.MARK, 0.5, 1.0) == pv.dimmed(pv.O_INK)
    assert pv.turn_colour(pv.O_INK, pv.MARK, 1.0 + pv.FLASH_S, 1.0) == pv.O_INK


def test_the_layers_work_a_part_at_a_time_and_never_back(opening):
    length = opening.spans["layers"][1] - opening.spans["layers"][0]
    for i in (1, 3, 4):
        a, d = pv.NAMED[i - 1]
        starts = opening.starts[i]
        assert starts and starts == sorted(starts)  # (one after another, in reading order)
        assert starts[0] == pytest.approx(a + pv.WORK_FROM)
        assert starts[-1] + pv.WORK_TAKE[i] == pytest.approx(a + d - pv.FORWARD_S - pv.WORK_HOLD)
        n = len(starts)
        assert opening.shown(i, a - 0.01) == [1.0] * n  # (its result in its place before its turn)
        assert opening.shown(i, a + pv.WORK_RESET[1] + 0.001) == [0.0] * n  # (back to its start as it comes)
        times = np.arange(a + pv.WORK_RESET[1], length, 1 / 120)
        shown = np.array([opening.shown(i, t) for t in times])
        assert (np.diff(shown, axis=0) >= -1e-9).all(), i  # (each part only comes, never goes back)
        assert opening.shown(i, a + d - pv.FORWARD_S) == [1.0] * n  # (all done before it goes back)
    assert len(opening.starts[1]) == len(opening.assets.found) == len(opening.starts[4])
    words = sum(len(w) for w in opening.lines.words) + (opening.lines.more is not None)
    assert len(opening.starts[3]) == words


def test_the_lines_pictures_parts_are_found_by_their_colours():
    pairs = [("一行目です", "One two three"), ("二行目", "Four five"), ("三行目", "Six")]
    layout = pv.lines_layout(pv.lines_picture(pairs, (540, 760), more=True))
    assert [len(s) for s in layout.sources] == [1, 1, 1] and [len(w) for w in layout.words] == [3, 2, 1]
    assert layout.more is not None
    xs = [b[0] for b in layout.words[0]]
    assert xs == sorted(xs)  # (left to right)
    assert pv.lines_layout(pv.lines_picture(pairs[:1], (540, 760))).more is None


def test_each_bubbles_lettering_is_found_apart(opening):
    masks = opening.masks
    assert len(masks) == len(opening.assets.found) and all((m > 0.5).sum() > 50 for m in masks)
    differs = (np.abs(np.asarray(opening.assets.lettered).astype(int) - np.asarray(opening.assets.erased).astype(int))
               .max(axis=2) > 18)
    assert np.clip(sum(masks), 0, 1)[differs].min() > 0.9  # (all the lettering is some bubble's)


def test_the_opening_as_the_whole_video_ends_on_a_card_of_facts(tmp_path):
    news = "A line of news"
    rec = pv.Recording(pv.sample_speed(tmp_path))
    try:
        plain = pv.Opening(pv.sample_opening_assets(), speed=rec)
        whole = pv.Opening(pv.sample_opening_assets(), speed=rec, end_card=True, news=news)
        assert plain.end is None and len(plain) == plain.end_from
        assert whole.end_from == len(plain) and len(whole) == len(plain) + round(pv.END_CARD_S * whole.fps)
        texts = [line[0] for line in whole.end]
        assert texts == ["TASlation", pv.CONCEPT, "Free. Everything runs on your own computer.",
                         f"{pv.code_languages()} languages to translate into", pv.PROJECT, news]
        assert pv.end_card_problems(news) == []
        last = np.asarray(whole.frame(len(whole) - 1)).astype(int)
        for _text, size, _bold, _colour, y in whole.end:  # (every line on the card at its end)
            band = last[int(y - size * 0.4):int(y + size * 0.4), 100:1180]
            assert (np.abs(band - pv.O_BG).max(axis=2) > 60).sum() > 30, _text
    finally:
        rec.close()
    with pytest.raises(SystemExit, match="--end-card"):  # (the news is a line of the card)
        pv.opening_command(pv.parse(["opening", "--sample", "--out", str(tmp_path / "x.mp4"), "--news", news]))


def test_the_speed_leaves_out_the_rows_above_the_stand_ins_page(tmp_path):
    rec = pv.Recording(pv.sample_speed(tmp_path))
    try:
        w, h = rec.size
        plain = pv.Speed(rec)
        rec.meta["crop_top"] = 24
        cut = pv.Speed(rec)
        name = rec.frames[0][1]
        assert plain.top == 0 and cut.top == 24
        assert (cut.picture(name).w, cut.picture(name).h) == (w, h - 24)
        assert (plain.picture(name).w, plain.picture(name).h) == (w, h)
        bw, bh = cut.box[2] - cut.box[0], cut.box[3] - cut.box[1]
        assert bw / bh == pytest.approx(w / (h - 24), rel=1e-3)  # (the window's shape without its top rows)
        rec.meta["crop_top"] = h
        assert pv.Speed(rec).top == h // 3  # (never more than a third of it)
    finally:
        rec.close()


@windows_part(WINDOWS_FONTS)
def test_every_frame_of_the_opening_carries_the_credit(opening):
    box = opening.credit_box()
    c = pv.Canvas(opening.size, opening.s, opening.off)
    c.text((pv.OPENING_SIZE[0] - 18, pv.OPENING_SIZE[1] - 12), pv.CREDIT, pv.CREDIT_SIZE, colour=pv.O_CREDIT,
           anchor="rd")
    alone = np.asarray(c.image().crop(box)).astype(int)
    assert (np.abs(alone - pv.O_BG).max(axis=2) > 60).sum() > 200  # (the credit is in its box)
    fade = range(opening.parts - 2, opening.parts + int(pv.SPEED_FADE_S * opening.fps) + 2)
    for i in sorted({*range(0, len(opening), 15), *fade, len(opening) - 1}):
        assert np.abs(np.asarray(opening.frame(i).crop(box)).astype(int) - alone).max() <= 4, i


@windows_part(WINDOWS_FONTS)
def test_the_fixed_texts_fit():
    assert pv.opening_problems() == []
    assert pv.speed_problems() == []
    assert pv.features_problems() == []
    assert pv.end_card_problems() == []


def test_the_opening_assets_go_into_a_file_and_back(tmp_path):
    assets = pv.sample_opening_assets()
    back = pv.load_opening_assets(pv.save_opening_assets(assets, tmp_path / "assets.zip"))
    assert back.made_up and len(back.window_after) == len(assets.window_after)
    assert back.page_in_window == pytest.approx(assets.page_in_window, abs=0.01)
    assert back.found == [tuple(round(v, 1) for v in b) for b in assets.found]
    for name in ("screenshot", "erased", "lines", "lettered"):  # (the layers kept without a loss)
        assert np.array_equal(np.asarray(getattr(back, name)), np.asarray(getattr(assets, name).convert("RGB")))
    assert back.art == assets.art == [True, True, False, False, False]  # (which regions lie on the drawing)
    with pytest.raises(ValueError):
        pv.OpeningAssets(**{**back.__dict__, "window_after": back.window_after[:1]}).check()
    with pytest.raises(ValueError, match="judgement"):
        pv.OpeningAssets(**{**back.__dict__, "art": [True]}).check()
    # a file recorded before 2.2.1 says nothing of the drawing: it is read, its regions unjudged
    old = tmp_path / "old.zip"
    with zipfile.ZipFile(tmp_path / "assets.zip") as z, zipfile.ZipFile(old, "w") as out:
        for name in z.namelist():
            data = z.read(name)
            if name == "meta.json":
                meta = json.loads(data)
                del meta["art"]
                data = json.dumps(meta).encode("utf-8")
            out.writestr(name, data)
    assert pv.load_opening_assets(old).art == []


# ---------------------------------------------------------------------------------------------------- the speed
def test_the_speeds_figures_are_the_recordings_own(tmp_path):
    rec = made_up(tmp_path, "speed", [(4000, 3), (6000, 5)], pauses=1000.0)
    try:
        speed = pv.Speed(rec)
        (page,) = speed.pages  # (one turn)
        assert page["zero_t"] == page["sharp_t"]  # (from the turn's sharp frame)
        assert page["first_s"] == round((page["first_t"] - page["sharp_t"]) / 1000, 1)
        assert page["page_s"] == round((page["stop_t"] - page["sharp_t"]) / 1000, 1)
        assert (page["first_s"], page["page_s"], page["bubbles"]) == (1.5, 3.7, 3)
        assert speed.agrees == (False, False)  # (1.5 s is not "about 0.8", nor 3.7 s "about 2" for one page)

        def said(i):
            c = pv.Canvas(pv.OPENING_SIZE, 1.0, (0.0, 0.0))
            speed.draw(c, i)
            return [t[2] for t in c.texts]

        end = said(len(speed) - 1)
        assert "3.7 s" in end and "1.5 s" in end and not any(t.startswith("Turn ") for t in end)
        assert pv.SAID["speed_first_readme"].text not in end and pv.SAID["speed_page_readme"].text not in end
        joined = " ".join(end)  # (a line wrapped: its pieces in order)
        assert pv.SAID["speed_page"].text.replace("{bubbles}", "3") in joined  # (a screen of one page)
        assert "One page turn at its real speed: nothing sped up, nothing cut." in joined
        start = said(0)  # (before the turn: nothing lit, the clock at nought)
        assert "0.0 s" in start and "–" in start
        cpu = pv.SAID["speed_cpu"].text  # (none until the page is finished, then up and kept to the end)
        assert cpu not in start and cpu in end
        assert speed.cpu_shown(page["stop_t"] - 1) == 0 and speed.cpu_shown(page["stop_t"] + 300) == 1
    finally:
        rec.close()


def test_the_readme_is_said_only_where_every_screen_agrees():
    def pages(*rows):
        return [{"first_s": f, "page_s": p, "screen": [1, two]} for f, p, two in rows]

    assert pv.readme_agrees(pages((0.6, 2.2, 0), (0.9, 2.6, 0))) == (True, True)
    assert pv.readme_agrees(pages((0.6, 2.2, 0), (1.2, 2.6, 0))) == (False, True)
    assert pv.readme_agrees(pages((0.6, 4.6, 0), (None, 2.6, 0))) == (False, False)
    # a screen of two pages against the README's about 0.8 s and about 4 s
    assert pv.readme_agrees(pages((0.8, 4.3, 1))) == (True, True)
    assert pv.readme_agrees(pages((0.8, 6.0, 1))) == (True, False)
    assert pv.readme_agrees(pages((0.8, 2.0, 1))) == (True, False)
    assert pv.two_pages({"screen": [3, 4]}) and not pv.two_pages({"screen": [3, 0]}) and not pv.two_pages({})
    assert pv.turns_said(1) == "One page turn" and pv.turns_said(2) == "Two page turns"


def test_the_speeds_caption_names_the_gpu_the_recordings_computer_reported(monkeypatch):
    def rec(**meta):
        return SimpleNamespace(meta=meta)

    gpu = {"gpu": "GeForce GTX 1660 Ti", "gpu_memory_gb": 6}
    assert pv.computer_text(rec(computer=gpu)) == "Real time. Measured on a GeForce GTX 1660 Ti (6 GB)."
    assert pv.computer_text(rec(computer={"gpu": None})) == pv.SAID["speed_sub_cpu"].text
    assert pv.computer_text(rec()) == pv.SAID["speed_sub_cpu"].text
    assert pv.computer_text(rec(made_up=True, computer=gpu)) == pv.SAID["speed_sub_made_up"].text
    assert pv.gpu_name("NVIDIA  GeForce GTX 1660 Ti") == "GeForce GTX 1660 Ti"
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "-1")  # (a run on the CPU hides the GPU: none is named)
    assert pv.computer_facts() == {"gpu": None, "gpu_memory_gb": None}


def test_the_speed_recordings_turn_is_timed_as_the_readmes_figures(tmp_path, monkeypatch):
    """`speed_meta`: standin_e2e's turn rows (from the stand-in's sharp frame of the turn) into the recording's own
    format, which `Speed` reads."""
    asked = {}

    def turns_of(events, offset, end):
        asked["offset"] = offset
        return [{"why": "next", "soft_t": 9900.0, "sharp_t": 10000.0, "screen": [3, 4]},
                {"why": "previous", "soft_t": 30000.0, "sharp_t": 30100.0, "screen": [1, 2]}]

    def turn_rows(turns, notes, end):
        assert [t["why"] for t in turns] == ["next"] and notes == "notes"
        return [{"first_lettered_ms": 800.0, "finished_ms": 4600.0}]

    monkeypatch.setattr(standin_e2e, "turns_of", turns_of)
    monkeypatch.setattr(standin_e2e, "turn_rows", turn_rows)
    monkeypatch.setattr(pv, "computer_facts", lambda: {"gpu": "GeForce GTX 1660 Ti", "gpu_memory_gb": 6})
    notes = pv.Notes()
    notes.extra.update(bubbles=[9])
    director = SimpleNamespace(events=[{"recv": 105.0, "t": 100.0}, {"recv": 210.0, "t": 200.0}], notes="notes")
    meta = pv.speed_meta(notes, {"director": director})
    assert asked["offset"] == 5.0  # (the stand-in's clock against this one's: the least latency)
    assert meta["turns"] == [{"k": 1, "t": 10000.0, "screen": [3, 1], "sharp_t": 10000.0}]
    assert meta["figures"] == [{"first_ms": 800.0, "finished_ms": 4600.0, "bubbles": 9, "spread": True}]
    assert [(d["t"], d["lettered"]) for d in meta["displays"]] == [(10800.0, 1), (14600.0, 9)]
    assert meta["results"] == [{"t": 14600.0, "screen": [3, 1], "bubbles": 9}]
    assert meta["mode"] == "turns" and meta["computer"]["gpu"] == "GeForce GTX 1660 Ti"
    writer = pv.RecordingWriter(tmp_path / "speed.zip")
    for t in range(9000, 18000, 100):
        writer.add(float(t), Image.new("RGB", (40, 30), (t // 100 % 255, 0, 0)))
    writer.finish({**meta, "made_up": False})
    rec = pv.Recording(tmp_path / "speed.zip")
    try:
        speed = pv.Speed(rec)
        (page,) = speed.pages
        assert (page["first_s"], page["page_s"], page["bubbles"]) == (0.8, 4.6, 9)
        assert speed.agrees == (True, True)  # (a screen of two pages: about 0.8 s and about 4 s)
        assert speed.sub == "Real time. Measured on a GeForce GTX 1660 Ti (6 GB)."
        c = pv.Canvas(pv.OPENING_SIZE, 1.0, (0.0, 0.0))
        speed.draw(c, len(speed) - 1)
        said = [t[2] for t in c.texts]
        assert pv.SAID["speed_page_two"].text.replace("{bubbles}", "9") in " ".join(said)
        assert pv.SAID["speed_first_readme_two"].text in said and pv.SAID["speed_page_readme_two"].text in said
    finally:
        rec.close()
    assert pv.speed_meta(pv.Notes(), {})["turns"] == []  # (no run: nothing timed)
    # --back: the script's one turn goes to the screen before, and that turn alone is timed
    monkeypatch.setattr(standin_e2e, "turn_rows",
                        lambda turns, notes, end: ([] if [t["why"] for t in turns] != ["previous"]
                                                   else [{"first_lettered_ms": 700.0, "finished_ms": 3100.0}]))
    back = pv.Notes()
    back.extra.update(bubbles=[4], turned="previous")
    meta = pv.speed_meta(back, {"director": director})
    assert meta["turns"] == [{"k": 1, "t": 30100.0, "screen": [1, 1], "sharp_t": 30100.0}]
    assert meta["figures"] == [{"first_ms": 700.0, "finished_ms": 3100.0, "bubbles": 4, "spread": True}]


# ---------------------------------------------------------------------------------------------------- the feature run
@pytest.fixture(scope="module")
def run():
    """The feature run from a made-up recording (a drawn window and page under a drawn see-through layer; no window,
    no model, no manga page)."""
    clips = pv.sample_feature_sources()
    yield pv.FeatureRun(pv.FEATURES, clips)
    clips.close()


@pytest.fixture(scope="module")
def behind_run():
    clips = pv.sample_feature_sources()
    behind = pv.sample_behind_source()
    yield pv.FeatureRun(pv.features_of(["background"]), clips, extra={"background": behind})
    clips.close()
    behind.close()


@pytest.fixture(scope="module")
def erase_run():
    """The run as the video has it: the erase beat first (from the made-up opening's assets), then the background
    beat and the others."""
    clips = pv.sample_feature_sources()
    behind = pv.sample_behind_source()
    yield pv.FeatureRun(pv.features_of(["background"], erase=True), clips, extra={"background": behind},
                        erase=pv.sample_opening_assets())
    clips.close()
    behind.close()


@pytest.fixture(scope="module")
def drawn_run():
    """The drawn beat alone (`features --only --with drawn`), from its made-up recording."""
    clips = pv.sample_drawn_source()
    yield pv.FeatureRun(pv.features_of(["drawn"], only=True), None, extra={"drawn": clips})
    clips.close()


@pytest.fixture(scope="module")
def compare_run():
    """The compare beat alone (`features --only --with compare`), from its made-up recording."""
    clips = pv.sample_compare_source()
    yield pv.FeatureRun(pv.features_of(["compare"], only=True), None, extra={"compare": clips})
    clips.close()


@pytest.fixture(scope="module")
def light_run():
    """The light beat alone (`features --only --with light --with light-cpu`), from its made-up takes (the GPU's, a 6
    GB card, and the processor's)."""
    clips, cpu = pv.sample_light_source(), pv.sample_light_source(take="light-cpu")
    yield pv.FeatureRun(pv.features_of(["light"], only=True), None, extra={"light": clips, "light-cpu": cpu})
    clips.close()
    cpu.close()


@pytest.fixture(scope="module")
def light_cpu_run():
    """The light beat from the processor's made-up take alone (`--with light-cpu`: the runner's)."""
    cpu = pv.sample_light_source(take="light-cpu")
    yield pv.FeatureRun(pv.features_of(["light"], only=True), None, extra={"light-cpu": cpu})
    cpu.close()


def test_the_beats_follow_the_order_of_the_readmes_features_list():
    listed = pv.readme_features((ROOT / pv.README).read_text(encoding="utf-8"))
    assert listed[:3] == ["Real-time translation", "Laid over the viewer", "Background translation"]
    for features in (pv.FEATURES, pv.features_of(["background"]), pv.features_of(["drawn"]),
                     pv.features_of(["background", "drawn"]), pv.features_of(["compare"]),
                     pv.features_of(["compare", "drawn", "background"]), pv.features_of(["light"]),
                     pv.features_of(["light", "compare", "drawn", "background"])):
        at = [listed.index(f.place) + 1 if f.place is not None else None for f in features]
        placed = [a for a in at if a is not None]
        assert placed == sorted(placed)  # (no beat stands before one that follows an earlier entry)
        assert at.index(None) == len(placed) and set(at[len(placed):]) == {None}  # (what the list does not name, last)
    assert [f.id for f in pv.FEATURES] == ["not_done", "regions", "editing", "more"]
    assert [f.id for f in pv.features_of(["background"])] == ["background", "not_done", "regions", "editing", "more"]
    assert [f.id for f in pv.features_of(["drawn"])] == ["not_done", "regions", "drawn", "editing", "more"]
    assert [f.id for f in pv.features_of(["compare", "drawn"])] == ["not_done", "regions", "drawn", "compare",
                                                                     "editing", "more"]
    # the light beat: the README's last entry ("Runs on a modest computer"), before "And more", which it does not name
    assert listed[-1] == "Runs on a modest computer"
    assert [f.id for f in pv.features_of(["light"])] == ["not_done", "regions", "editing", "light", "more"]
    assert [f.id for f in pv.features_of(["light", "compare"], only=True)] == ["compare", "light"]
    # --only: the beats asked for alone, in their order (no opening's erase, no feature run)
    assert [f.id for f in pv.features_of(["drawn", "background"], only=True)] == ["background", "drawn"]
    assert [f.id for f in pv.features_of(["compare", "drawn"], only=True)] == ["drawn", "compare"]
    assert [f.id for f in pv.features_of(["drawn"], ["frame"], erase=True, only=True)] == ["drawn"]
    with pytest.raises(SystemExit, match="--only"):
        pv.features_of([], only=True)
    assert not any(f.layout == "languages" for f in (*pv.FEATURES, *pv.OPTIONAL_FEATURES))  # (no languages beat)
    # the erase, close: first, before the background beat (the close look of what the opening's ERASE layer shows
    # small, from its assets), the README's entry it follows named; the others in the list's order after it
    both = pv.features_of(["background"], erase=True)
    assert [f.id for f in both] == ["erase", "background", "not_done", "regions", "editing", "more"]
    assert [f.id for f in pv.features_of(erase=True)] == ["erase", "not_done", "regions", "editing", "more"]
    assert both[0] is pv.ERASE_BEAT and pv.ERASE_BEAT.place in listed and pv.ERASE_BEAT not in pv.FEATURES


def test_the_beats_texts():
    not_done = next(f for f in pv.FEATURES if f.layout == "not_done")
    assert [t.label.text for t in not_done.tiles] == [
        "sending pages outside", "saving page images", "operating the viewer by itself",
        "getting round capture protection", "commercial use"]
    readme = (ROOT / pv.README).read_text(encoding="utf-8")
    listed = readme.split("## What it does not do", 1)[1].split("\n## ", 1)[0]
    for item in ("saving page images", "operating the viewer by itself",
                 "getting round capture protection"):  # (the README's own list under "What it does not do")
        assert f"* {item}" in listed
    assert not_done.sub is None  # (the README's list opens with a plain sentence: no line under the headline)
    words = [t.label.text for t in not_done.tiles] + [not_done.headline.text]
    words += [pv.SAID[key].text for key in pv.FEATURES_END_ROWS]
    assert not any(w in text.lower().split() for text in words for w in ("ai", "train", "training", "trained"))
    assert [pv.SAID[key].text for key in pv.FEATURES_END_ROWS] == [
        "TASlation", "Version {version}", pv.SAID["end_idea"].text,
        "Free: no advertising, no donations, no paid version.", pv.PROJECT]
    more = next(f for f in pv.FEATURES if f.id == "more")
    assert [t.kind for t in more.tiles] == ["original", "reader"]  # (no update tile, no full screen)
    kinds = {t.kind for f in pv.FEATURES if f.layout in ("row", "grid") for t in f.tiles}
    assert kinds == set(pv.TILE_SCENES) and set(pv.TILE_SCENES.values()) == set(pv.FEATURE_SCENES)
    assert set(pv.FEATURE_NEEDED) <= set(pv.FEATURE_SCENES)


def test_the_feature_runs_times_add_up(run):
    assert [f.seconds for f in pv.FEATURES] == [3.0, 3.5, 4.0, 3.5]
    assert run.lengths == [round(f.seconds * run.fps) for f in pv.FEATURES]
    assert run.starts == [0, 90, 195, 315] and len(run) == 420 and run.seconds == pytest.approx(14.0)
    for f in pv.FEATURES:
        for j, (tile, cuts) in enumerate(run.tiles.get(f.id, [])):
            for cut in cuts:  # (one after another from the left, the top row first; still at the beat's end)
                assert cut.seconds == pytest.approx(pv.TILE_ACT_S), (f.id, tile.kind)
                assert cut.delay == pytest.approx(pv.TILE_FIRST_S + pv.TILE_STAGGER_S * j), (f.id, tile.kind)
                assert cut.ends <= f.seconds - pv.BEAT_STILL_S + 1e-9, (f.id, tile.kind)
    video = pv.FeaturesVideo(None, run, version="9.8.7")
    assert video.n_end == 105 and len(video) == 420 + 105
    assert video.beat_starts() == [0.0, 3.0, 6.5, 10.5]
    assert [line[0] for line in video.end][:2] == ["TASlation", "Version 9.8.7"]
    a, b = pv.NOT_TRAVEL
    first, every = pv.NOT_MARKS
    assert a < b < first
    last = first + every * (len(next(f for f in pv.FEATURES if f.layout == "not_done").tiles) - 1)
    assert last + 0.25 <= 3.0 - pv.BEAT_STILL_S  # (the last ring down, a moment to see them all)


def test_a_cut_shows_its_moments_in_real_time_and_waits_are_cut(run):
    for f in pv.FEATURES:
        for tile, cuts in run.tiles.get(f.id, []):
            for cut in cuts:
                for (s0, d0), (s1, _d1) in zip(cut.segments, cut.segments[1:]):
                    assert s1 >= s0 + d0 * 1000 - 1e-6, (f.id, tile.kind)  # (forward, never shown again)
                times = [cut.clock(cut.delay + i / run.fps) for i in range(round(cut.seconds * run.fps))]
                assert all(y - x > 1000 / run.fps - 0.01 for x, y in zip(times, times[1:])), (f.id, tile.kind)
                assert cut.clock(0.0) == cut.clock(cut.delay - 0.01) == cut.segments[0][0], (f.id, tile.kind)
                assert cut.clock(cut.ends + 0.001) == cut.clock(f.seconds), (f.id, tile.kind)
    cut = pv.Cut(None, (0, 0, 1, 1), ((1000.0, 0.5), (5000.0, 1.5)))
    assert (cut.clock(0.0), cut.clock(0.25), cut.clock(0.5), cut.clock(1.0)) == (1000.0, 1250.0, 5000.0, 5500.0)
    assert cut.last_from() == 0.5 and cut.seconds == 2.0 and cut.ends == 2.0
    later = pv.replace(cut, delay=0.5)
    assert (later.clock(0.0), later.clock(0.49), later.clock(0.75), later.clock(1.0)) == (1000.0, 1000.0, 1250.0,
                                                                                          5000.0)
    assert later.clock(2.5) == later.clock(9.0) == 6499.0


def test_every_text_with_a_turn_is_there_dimmed_from_its_beats_first_frame_and_lit_inside_it(run, behind_run,
                                                                                              erase_run, drawn_run,
                                                                                              compare_run, light_run):
    for each in (run, behind_run, erase_run, drawn_run, compare_run, light_run):
        for k, f in enumerate(each.features):
            turns = each.turns(k)
            assert len(turns) == len(f.tiles), f.id
            first = drawn(each.beat_canvas(k, 0.0))
            for text, at in turns:
                assert 0 <= at and at + pv.FLASH_S <= f.seconds - pv.BEAT_STILL_S + 1e-9, (f.id, text)
                ink = covered(first, text)
                assert min(ink) >= 70, (f.id, text)  # (there, and dimmed so as to be read)
                later = covered(drawn(each.beat_canvas(k, at + pv.FLASH_S + 0.01)), text)
                assert min(later) > max(ink) + 40, (f.id, text)  # (full ink from its turn)
            if f.layout in ("row", "grid"):  # (the turns one after another, as the tiles' actions begin)
                assert [at for _t, at in turns] == [pv.TILE_FIRST_S + pv.TILE_STAGGER_S * j for j in range(len(turns))]


def test_the_last_half_second_of_every_beat_is_still(run, behind_run, erase_run, drawn_run, compare_run, light_run):
    for each in (run, behind_run, erase_run, drawn_run, compare_run, light_run):
        for k, f in enumerate(each.features):
            still = each.beat_image(k, f.seconds - pv.BEAT_STILL_S)
            for u in (f.seconds - pv.BEAT_STILL_S / 2, f.seconds - 1 / each.fps):
                assert np.array_equal(np.asarray(each.beat_image(k, u)), np.asarray(still)), (f.id, u)
            if f.layout in ("row", "grid"):  # (and its tiles still moving shortly before)
                assert not np.array_equal(np.asarray(each.beat_image(k, pv.TILE_FIRST_S + 0.5)), np.asarray(still))


def test_a_cut_is_shaped_to_its_place_and_kept_on_the_page():
    assert pv.shaped((100, 100, 200, 150), (300, 300), max_zoom=1.5) == (50.0, 25.0, 250.0, 225.0)
    assert pv.shaped((100, 100, 200, 150), (100, 50), anchor="start") == (100.0, 100.0, 200.0, 150.0)
    assert pv.kept_in((-20, 10, 80, 60), (0, 0, 500, 500)) == (0.0, 10.0, 100.0, 60.0)
    assert pv.kept_in((0, 0, 600, 50), (0, 0, 500, 500)) == (-50.0, 0.0, 550.0, 50.0)  # (larger: centred on it)
    assert pv.field((100, 10, 300, 30), 40, 150) == (58.0, 7.0, 210.0, 33.0)
    assert pv.row_widths([pv.Tile("a", pv.Said("a", own="x"), weight=2.0), pv.Tile("b", pv.Said("b", own="x"))]) \
        == pytest.approx([(1200 - pv.ROW_GAP) * 2 / 3, (1200 - pv.ROW_GAP) / 3])


def test_the_tiles_are_cut_from_the_window_with_the_layer_over_it():
    clips = pv.sample_feature_sources()
    try:
        assert clips.size == pv.SAMPLE_WINDOW and clips.page is not None
        assert set(clips.scenes) == set(pv.FEATURE_SCENES)
        name, at = clips.where(clips.moment("move", "handle", 0.5))
        assert at == (0.0, 0.0, float(pv.SAMPLE_WINDOW[0]), float(pv.SAMPLE_WINDOW[1]))  # (the copy is the window)
        assert clips.page_picture().size == pv.SAMPLE_WINDOW
        for kind in pv.TILE_SCENES:
            cuts = pv.tile_cuts(kind, clips)
            assert cuts and all(c.clip is clips for c in cuts), kind
        down, up = clips.press_after(clips.moment("move", "handle", 0.5))
        assert up > down
        reader = pv.tile_cuts("reader", clips)[0]
        assert reader.ring is not None  # (the left pane's checkbox ringed as it is clicked)
        with pytest.raises(SystemExit, match="no such tile"):
            pv.tile_cuts("update", clips)
    finally:
        clips.close()


def credit_reference(video):
    """The credit alone on the ground, and its box."""
    c = pv.Canvas(video.size, video.s, video.off)
    c.text((pv.OPENING_SIZE[0] - 18, pv.OPENING_SIZE[1] - 12), pv.CREDIT, pv.CREDIT_SIZE, colour=pv.O_CREDIT,
           anchor="rd")
    alone = c.image()
    face = pv.font(pv.CREDIT_SIZE)
    x1, y1 = pv.OPENING_SIZE[0] - 18, pv.OPENING_SIZE[1] - 12
    box = (int(x1 - pv.text_width(pv.CREDIT, face)) - 3, int(y1 - face.size * 1.3) - 2, x1 + 3, y1 + 3)
    ref = np.asarray(alone.crop(box)).astype(int)
    assert (np.abs(ref - pv.O_BG).max(axis=2) > 60).sum() > 200
    return ref, box


def test_every_frame_of_the_feature_run_carries_the_credit_and_the_end_card_none(run, erase_run, drawn_run,
                                                                                 compare_run, light_run):
    video = pv.FeaturesVideo(None, run)
    ref, box = credit_reference(video)
    slides = {s + k for s in run.starts for k in range(int(pv.SLIDE_S * run.fps) + 1)}
    for i in sorted({*range(0, len(run), 23), *slides, len(run) - 1}):
        assert np.abs(np.asarray(video.frame(i).crop(box)).astype(int) - ref).max() <= 4, i
    for i in range(len(run) + int(round(pv.END_IN_S * run.fps)) + 1, len(video), 7):
        assert np.abs(np.asarray(video.frame(i).crop(box)).astype(int) - pv.O_BG).max() <= 4, i
    # every frame of the erase beat (a page close): the credit in its place, as on every other frame of a page
    video = pv.FeaturesVideo(None, erase_run)
    assert erase_run.features[0].id == "erase"
    for i in range(erase_run.lengths[0]):
        assert np.abs(np.asarray(video.frame(i).crop(box)).astype(int) - ref).max() <= 4, i
    # the drawn, the compare and the light beat alone (`features --only`): the credit on each of their frames, none on
    # the end card's
    for alone in (drawn_run, compare_run, light_run):
        video = pv.FeaturesVideo(None, alone)
        for i in range(0, len(alone), 9):
            assert np.abs(np.asarray(video.frame(i).crop(box)).astype(int) - ref).max() <= 4, (alone.features[0].id, i)
        assert np.abs(np.asarray(video.frame(len(video) - 1).crop(box)).astype(int) - pv.O_BG).max() <= 4


def test_the_beats_slide_in_over_the_one_before(run):
    k = 1
    start = run.starts[k]
    before = run.last_image(k - 1)
    mid = np.asarray(run.frame(start + 2)).astype(int)  # (part way: the one before at the left, this one coming in)
    assert np.abs(mid[300:420, 20:200] - np.asarray(before)[300:420, 20:200]).mean() > 0  # (it has moved)


def test_the_features_command_makes_stills_of_each_beat_and_of_the_end_card(tmp_path):
    out = tmp_path / "video.mp4"
    args = pv.parse(["features", "--sample", "--no-opening", "--out", str(out), "--stills", str(tmp_path / "s"),
                     "--stills-only"])
    report = pv.features_command(args)
    names = [Path(p).name for p in report["stills"]]
    assert names == ["beat_1_not_done.png", "beat_2_regions.png", "beat_3_editing.png", "beat_4_more.png",
                     "end_card.png"]
    assert all(Image.open(p).size == pv.OPENING_SIZE for p in report["stills"])
    assert report["made_up"] and report["tiles_left_out"] == [] and not out.exists()
    with pytest.raises(SystemExit, match="MP4"):
        pv.features_command(pv.parse(["features", "--sample", "--out", str(tmp_path / "v.gif")]))
    with pytest.raises(SystemExit, match="--recording"):
        pv.features_command(pv.parse(["features", "--out", str(tmp_path / "v.mp4")]))


def test_a_tile_whose_scene_failed_is_left_out():
    beats = pv.features_of(left_out=["add", "find"])
    regions = next(f for f in beats if f.id == "regions")
    editing = next(f for f in beats if f.id == "editing")
    assert [t.kind for t in regions.tiles] == ["move", "resize"]
    assert [t.kind for t in editing.tiles] == ["rewrite", "font", "names"]
    src = pv.sample_feature_sources().src
    meta = dict(src.meta)
    meta["scenes"] = [{**s, "failed": "timed out: the box selected"} if s["id"] == "add_region" else s
                      for s in meta["scenes"]]
    clips = pv.WindowClips(pv.intro_tool().MemorySource(meta, src.images))
    try:
        assert not clips.has("add_region") and clips.has("move")
        missing = sorted({kind for kind, scene in pv.TILE_SCENES.items() if not clips.has(scene)})
        assert missing == ["add"]
        run = pv.FeatureRun(pv.features_of(left_out=missing), clips)
        assert [t.kind for t, _cuts in run.tiles["regions"]] == ["move", "resize"]
    finally:
        clips.close()


def test_the_turns_are_shown_in_stills_and_a_part_alone_in_a_preview(opening, run, tmp_path):
    video = pv.FeaturesVideo(opening, run)
    names = [Path(p).stem for p in pv.turn_stills(video, tmp_path / "turns")]
    assert names[:4] == ["opening_steps_start", "opening_steps_flash", "opening_layers_start", "opening_layers_flash"]
    assert names[4:13] == [f"opening_layers_{w}_{j}" for w in ("read", "translate", "letter") for j in ("start", 1, 2)]
    assert names[13:] == [f"beat_{k + 1}_{f.id}_{w}" for k, f in enumerate(run.features) for w in ("start", "flash")]
    k = [f.id for f in run.features].index("editing")
    frames = video.part_frames(["editing", "layers"])
    assert frames[0] == round(opening.spans["layers"][0] * video.fps)  # (in the video's order)
    assert len(frames) == run.lengths[k] + round(pv.OPENING_BEATS[4].seconds * video.fps)
    assert frames[-1] == video.n_open + run.starts[k] + run.lengths[k] - 1
    with pytest.raises(SystemExit, match="no part"):
        video.part_frames(["nothing"])


def test_the_features_command_writes_the_mp4_at_the_bitrate_asked(tmp_path, monkeypatch):
    asked = []

    def written(video, out, bitrate=pv.FEATURES_BITRATE, profile="baseline"):
        asked.append((len(video), bitrate, profile))
        return {"result": {"path": str(out)}}

    monkeypatch.setattr(pv, "write_features", written)
    base = ["features", "--sample", "--no-opening", "--out", str(tmp_path / "v.mp4")]
    assert pv.parse(base).bitrate == pytest.approx(2.5) == pv.FEATURES_BITRATE / 1e6
    pv.features_command(pv.parse(base))
    pv.features_command(pv.parse(base + ["--bitrate", "1.5", "--profile", "high"]))
    assert asked[0][0] == asked[1][0]  # (the same frames)
    assert [a[1:] for a in asked] == [(2_500_000, "baseline"), (1_500_000, "high")]
    with pytest.raises(SystemExit):
        pv.parse(base + ["--profile", "extended"])
    for rate in ("0.2", "20"):
        with pytest.raises(SystemExit, match="Mbit/s"):
            pv.features_command(pv.parse(base + ["--bitrate", rate]))
    assert len(asked) == 2


# ---------------------------------------------------------------------------------------------------- the background beat
def test_the_background_beats_texts_follow_the_readme_and_the_manual():
    beat = next(f for f in pv.OPTIONAL_FEATURES if f.id == "background")
    assert [t.kind for t in beat.tiles] == list(pv.BEHIND_PARTS) == ["turning", "on_show", "behind", "back"]
    assert [beat.headline.text, beat.sub.text, beat.tiles[3].label.text, beat.tiles[2].note.text] == [
        "Background translation", "A page you turn past goes on being translated in the background.",
        "Turn back: the translation is there.", "the right pane"]
    for said in (beat.headline, beat.sub, *(t.label for t in beat.tiles), beat.tiles[2].note):
        assert said.follows and not said.own, said.text  # (the README's and the manual's own sentences)
    assert beat.place == "Background translation" and beat.before == "not_done" and beat.seconds == 5.5
    # (the whole video: the opening of 20 s and its speed, the beats - the erase beat first -, the end card: 50 to 57
    # s with a turn of a spread of about 4 s to 6 s)
    run_s = sum(f.seconds for f in pv.features_of(["background"], erase=True)) + pv.FEATURES_END_S
    for page_s in (4.0, 6.0):
        assert 50 <= pv.OPENING_SECONDS + pv.SPEED_LEAD_S + page_s + pv.SPEED_HOLD_S + run_s <= 57


def test_the_background_beat_cuts_its_moments_in_real_time_in_their_order(behind_run):
    plan = behind_run.behind["background"]
    cut = plan.cut
    seconds = behind_run.features[0].seconds
    assert cut.delay == 0.0 and cut.seconds == pytest.approx(seconds - pv.BEAT_STILL_S)  # (then the page held)
    assert plan.side_cut is not None and plan.side_cut.segments == cut.segments  # (the right pane at the same moments)
    for (s0, d0), (s1, _d1) in zip(cut.segments, cut.segments[1:]):
        assert s1 >= s0 + d0 * 1000 - 1e-6  # (forward, never shown again)
    times = [cut.clock(i / behind_run.fps) for i in range(round(cut.seconds * behind_run.fps))]
    assert all(b - a > 1000 / behind_run.fps - 0.01 for a, b in zip(times, times[1:]))  # (real time)
    assert cut.clock(cut.seconds) == cut.clock(seconds)
    parts = plan.parts
    assert list(parts) == list(pv.BEHIND_PARTS)
    assert parts["turning"][0] == 0.0 and parts["back"][1] == pytest.approx(seconds)
    assert [at for _text, at in behind_run.turns(0)] == [parts[p][0] for p in pv.BEHIND_PARTS]
    for a, b in (("turning", "on_show"), ("on_show", "behind"), ("behind", "back")):
        assert parts[a][1] == pytest.approx(parts[b][0])
    assert len(plan.presses) == pv.BEHIND_TURNS + 1  # (each screen turned, and the turn back)
    beats = cut.clip.beats[pv.BEHIND_SCENE]
    for k, u in enumerate(plan.presses[:-1], 1):  # (each from just before the window showed its new page)
        assert beats[f"turn_{k}"] - 150 < cut.clock(u) < beats[f"turn_{k}"] + 1500
    assert cut.clock(parts["on_show"][1] - 0.01) <= beats["shown"] + 100
    assert beats["shown"] - 500 < cut.clock(parts["behind"][0]) <= cut.clock(parts["behind"][1] - 0.01)
    assert cut.clock(parts["behind"][1] - 0.01) < beats["back_1"] <= cut.clock(parts["back"][0]) + 60 + 1e-6
    n = round(seconds * behind_run.fps)
    assert behind_run.lengths[0] == n and behind_run.starts[:2] == [0, n]
    video = pv.FeaturesVideo(None, behind_run)
    ref, box = credit_reference(video)
    for i in range(0, n, 11):
        assert np.abs(np.asarray(video.frame(i).crop(box)).astype(int) - ref).max() <= 4, i


def test_the_page_turned_back_to_is_shown_in_real_time_until_it_is_lettered():
    beat = next(f for f in pv.OPTIONAL_FEATURES if f.id == "background")
    for raw in (100.0, 250.0, 1300.0):  # (the page as captured for a while, then lettered: 2.0.0 fills it in)
        clips = pv.sample_behind_source(raw)
        try:
            plan = pv.behind_plan(clips, beat.seconds)
            back = clips.beats[pv.BEHIND_SCENE]["back_1"]
            lettered = back + 250.0 + raw
            assert plan.cut.clock(beat.seconds) >= lettered  # (what is held at the end: the page lettered)
            start, seconds = plan.cut.segments[-1]
            assert start <= back - 59.0 and start + seconds * 1000 >= lettered  # (one piece: nothing of it cut)
            assert seconds >= pv.BEHIND_BACK_S and plan.cut.seconds == pytest.approx(beat.seconds - pv.BEAT_STILL_S)
            assert plan.parts["back"][1] - plan.parts["back"][0] == pytest.approx(seconds + pv.BEAT_STILL_S)
        finally:
            clips.close()
    clips = pv.sample_behind_source(pv.BEHIND_AT_ONCE_MS)  # (standing in Japanese that long: not done behind; no beat)
    try:
        with pytest.raises(SystemExit, match="record the beat again"):
            pv.behind_plan(clips, beat.seconds)
    finally:
        clips.close()


def test_the_features_command_puts_a_beat_of_its_own_recording_in_only_when_asked(tmp_path):
    def stills(*more):
        args = pv.parse(["features", "--sample", "--no-opening", "--out", str(tmp_path / "v.mp4"), "--stills",
                         str(tmp_path / f"s{len(more)}"), "--stills-only", *more])
        return [Path(p).name for p in pv.features_command(args)["stills"]]

    assert "beat_1_background.png" not in stills()
    assert stills("--with", "background")[:2] == ["beat_1_background.png", "beat_2_not_done.png"]
    assert [f.id for f in pv.features_of()] == [f.id for f in pv.FEATURES]
    with pytest.raises(SystemExit, match="no beat"):
        pv.features_of(["nothing"])
    with pytest.raises(SystemExit, match="RECORDING"):
        pv.features_command(pv.parse(["features", "--recording", str(tmp_path / "r.zip"), "--out",
                                      str(tmp_path / "v.mp4"), "--with", "background"]))
    clips = pv.sample_feature_sources()
    try:
        with pytest.raises(SystemExit, match="its own recording"):
            pv.FeatureRun(pv.features_of(["background"]), clips)
    finally:
        clips.close()


# ---------------------------------------------------------------------------------------------------- the drawn beat
def test_the_drawn_beats_texts_and_times():
    beat = next(f for f in pv.OPTIONAL_FEATURES if f.id == "drawn")
    assert [t.kind for t in beat.tiles] == list(pv.DRAWN_PARTS) == ["frame", "erase", "type", "effects", "save"]
    assert (beat.layout, beat.place, beat.before, beat.seconds) == ("drawn", pv.EDITING, "editing", pv.DRAWN_S)
    assert beat.headline.text == "Lettering drawn on the picture"
    for said in (beat.headline, beat.sub, *(t.label for t in beat.tiles)):
        assert said.follows or said.own == pv.LABEL, said.text  # (the documents' own sentences, but one label)
    assert [t.kind for t in beat.tiles if not t.label.follows] == ["effects"]
    assert len(pv.DRAWN_COLOURS) == len(beat.tiles)
    assert sys.platform != "win32" or pv.features_problems() == []  # (WINDOWS_FONTS: the widths of Windows' fonts)
    assert [part for *_r, part in pv.DRAWN_SHOW if part is not None] == list(pv.DRAWN_PARTS)
    starts, split_at = pv.drawn_timeline()  # (all the moments: the longest the beat can be)
    assert starts[0] == 0.0 and split_at == pytest.approx(sum(s for _b, _l, s, _c, _p in pv.DRAWN_SHOW))
    assert split_at + pv.DRAWN_SPLIT_IN_S + pv.BEAT_STILL_S <= beat.seconds
    # the size typed by hand only where the take noted it (its two moments; no step begins there)
    shown = [b for b, *_r in pv.DRAWN_SHOW]
    assert set(pv.DRAWN_OPTIONAL) <= set(shown) and pv.drawn_moments() == pv.DRAWN_SHOW
    assert all(part is None for b, *_r, part in pv.DRAWN_SHOW if b in pv.DRAWN_OPTIONAL)
    automatic = pv.drawn_moments(())
    assert [b for b, *_r in automatic] == [b for b in shown if b not in pv.DRAWN_OPTIONAL]
    assert pv.drawn_moments({"size_go", "sized", "read"}) == pv.DRAWN_SHOW
    assert pv.drawn_timeline(automatic)[1] + 2.5 <= beat.seconds  # (the page before and after held a while)
    assert 20.0 <= beat.seconds + pv.FEATURES_END_S <= 35.0  # (the beat alone with its end card: a post's video)
    # the program's own work after the frame (a sound effect, its translation lettered) and the last moment (Reader
    # mode) are moments of their own; the frame's step says what the manual says of such a rectangle
    cuts = {b: c for b, _l, _s, c, _p in pv.DRAWN_SHOW}
    assert {"read", "opened", "done"} <= set(shown) and (cuts["opened"], cuts["read"], cuts["done"]) == ("kind", None,
                                                                                                        None)
    frame = beat.tiles[0].label
    assert pv.SOUND_RECT in documents()[pv.MANUAL] and any(c.quote == pv.SOUND_RECT for c in frame.follows)
    # what the take types and chooses is the product's own: the preset's word, its numbers stepped from where the
    # preset has them, within its number boxes' bounds, the effects then no longer the preset as made
    from taslation import drawn_lettering as dl
    from taslation.ui.dialogs import drawn as dialog

    assert pv.DRAWN_PRESET in dl.PRESET_WORDS and pv.DRAWN_PRESET in dialog.PRESET_KEYS
    code = dl.preset_effects(pv.DRAWN_PRESET)
    assert dl.preset_of(code) == pv.DRAWN_PRESET
    bounds = {"width": dl.WIDTHS, "skew": dl.SKEWS, "tremble": dl.STRENGTHS}
    for knob, value, by in pv.DRAWN_ADJUST:
        start = dl.knobs_of(code)[knob]
        steps = pv.stepped(start, value, by)
        assert steps[-1] == value and len(steps) >= 2, knob  # (the page follows a step or two before the last)
        assert bounds[knob][0] <= min(steps) and max(steps) <= bounds[knob][1], knob
        for v in steps:
            code = dl.adjusted(code, knob, v)
    assert [dl.knobs_of(code)[k] for k, _v, _by in pv.DRAWN_ADJUST] == [v for _k, v, _by in pv.DRAWN_ADJUST]
    assert dl.preset_of(code) == "custom"
    assert pv.DRAWN_WORD.isascii() and pv.DRAWN_WORD.upper() == pv.DRAWN_WORD
    # the format bar's size: a share of the region's height, a whole number within the size box's bounds
    from taslation.annotations import STYLE_SIZES

    assert 0.4 <= pv.DRAWN_SIZE_SHARE <= 0.58 and pv.DRAWN_BOLD is True  # (0.59 of it and more: not taken whole)
    assert 0.7 <= pv.DRAWN_AUTO_FILLS < 1.0  # (the automatic size left as it is where it fills the place)
    assert pv.drawn_size(98) == 55 and pv.drawn_size(1) == STYLE_SIZES[0] and pv.drawn_size(10_000) == STYLE_SIZES[1]
    # the session the take runs in: the inpainting model's fill at once (a setting of the program's own, valid)
    from taslation.config import Settings

    settings = Settings(state_dir=Path("."), models_dir=Path("."))
    assert standin_e2e.set_settings(settings, pv.DRAWN_SETTINGS) == {"art_erase": "lama"}
    settings.validate()
    # the box's lower edge above the figure under the word (at 0.43 its head went into the hole), the word's strokes
    # within it
    x0, y0, x1, y1 = pv.DRAWN_BOX
    assert 0 < x0 < x1 < 1 and 0 < y0 < y1 <= 0.415


def test_the_drawn_beat_shows_each_moment_in_real_time_waits_cut_then_the_page_before_and_after(drawn_run):
    plan = drawn_run.drawn["drawn"]
    f = drawn_run.features[0]
    cut = plan.page
    beats = cut.clip.beats[pv.DRAWN_SCENE]
    moments = pv.drawn_moments(beats)  # (the made-up take left the size automatic: no moment of a size typed)
    assert not set(pv.DRAWN_OPTIONAL) & set(beats) and len(moments) == len(pv.DRAWN_SHOW) - len(pv.DRAWN_OPTIONAL)
    starts, split_at = pv.drawn_timeline(moments)
    assert plan.split_at == split_at and len(cut.segments) == len(moments)
    for (s0, d0), (s1, _d1) in zip(cut.segments, cut.segments[1:]):
        assert s1 >= s0 + d0 * 1000 - 1e-6  # (forward, never shown again)
    for (beat, lead, seconds, part, _step), at, (s, d) in zip(moments, starts, cut.segments):
        assert d == seconds and s >= beats[beat] - lead - 1e-6, beat  # (from just before the moment, or on)
        assert cut.clock(at) == pytest.approx(s), beat
        box = plan.editor_at(at + seconds / 2)
        if part is None:
            assert box is None, beat  # (no region editor open: none of it shown)
        else:
            assert box == cut.clip.need(pv.DRAWN_SCENE, part), beat
    # the erase's wait left out: the choice, then the page from just before it followed
    k = [b for b, *_r in moments].index("erased")
    assert cut.clock(starts[k] - 0.01) < beats["erased"] - 1000 and cut.clock(starts[k]) == beats["erased"] - 100
    times = [cut.clock(i / drawn_run.fps) for i in range(round(split_at * drawn_run.fps))]
    assert all(b - a > 1000 / drawn_run.fps - 0.01 for a, b in zip(times, times[1:]))  # (real time, forward)
    # each step from its moment to the next one's, the last to the page before and after
    assert list(plan.parts) == list(pv.DRAWN_PARTS)
    assert [at for _text, at in drawn_run.turns(0)] == [plan.parts[p][0] for p in pv.DRAWN_PARTS]
    assert plan.parts["frame"][0] == starts[1] and plan.parts["save"][1] == split_at
    for a, b in zip(pv.DRAWN_PARTS, pv.DRAWN_PARTS[1:]):
        assert plan.parts[a][1] == plan.parts[b][0]
    # the page before (Reader mode, nothing done) and after (Reader mode, saved), one above the other at the end; the
    # last moment the finished page in Reader mode, as the picture after: no box on it
    assert beats["before"] < plan.before_t < beats["editing"] and plan.after_t > beats["done"] > beats["saved"]
    done = [b for b, *_r in moments].index("done")
    last = np.asarray(drawn_run.beat_image(0, starts[done] + 0.6)).astype(int)
    slot = pv.DRAWN_PAGE_SLOT
    orange = (np.abs(last[int(slot[1]) + 8:int(slot[3]) - 8, int(slot[0]) + 8:int(slot[2]) - 8] - np.array(pv.O_KEY))
              .max(axis=2) <= 30)
    assert orange.sum() < 20  # (none of the regions' boxes nor their numbers)
    top, low = pv.DRAWN_HALVES
    end = np.asarray(drawn_run.beat_image(0, f.seconds - 0.01)).astype(int)
    a = end[int(top[1]) + 40:int(top[3]) - 8, int(top[0]) + 8:int(top[2]) - 8]
    b = end[int(low[1]) + 40:int(low[3]) - 8, int(low[0]) + 8:int(low[2]) - 8]
    assert np.abs(a - b).mean() > 5  # (the word erased and lettered anew)
    early = np.asarray(drawn_run.beat_image(0, 0.5)).astype(int)
    slot = pv.DRAWN_EDITOR_SLOT
    assert np.abs(early[int(slot[1]):int(slot[3]), int(slot[0]):int(slot[2])] - pv.O_BG).max() <= 4  # (no editor)
    during = np.asarray(drawn_run.beat_image(0, starts[k] + 0.5)).astype(int)
    assert np.abs(during[int(slot[1]):int(slot[3]), int(slot[0]):int(slot[2])] - pv.O_BG).max() > 40  # (its part)
    # what the recording says of the take, numbers and ids only, and whether the word changed at all
    facts = plan.facts
    assert facts["word_changed"] > 20 and facts["preset_taken"] == 1 and facts["adjusted"] == [60, 8, 40]
    assert (facts["erased_with"], facts["art_erase"], facts["bold"], facts["size_kept"]) == ("model", "lama", 1, 1)
    assert (facts["kind"], facts["auto_text"], facts["size_typed"], facts["reader_mode"]) == ("sfx", "Ribbit", 0, 1)
    pv.intro_tool().check_no_text({"drawn": facts})
    pv.intro_tool().check_no_text(cut.clip.src.meta)


def test_a_drawn_take_that_changed_nothing_says_so_and_one_without_a_moment_makes_no_beat():
    clips = pv.sample_drawn_source()
    meta, images = dict(clips.src.meta), clips.src.images
    clips.close()
    first = meta["frames"][0][1]
    still = pv.WindowClips(pv.intro_tool().MemorySource({**meta, "frames": [[t, first] for t, _n in meta["frames"]]},
                                                        images))
    try:  # (every picture the first one: the word as drawn before and after)
        assert pv.drawn_plan(still, pv.DRAWN_S).facts["word_changed"] < 1.0
    finally:
        still.close()
    beats = {pv.DRAWN_SCENE: {k: v for k, v in meta["beats"][pv.DRAWN_SCENE].items() if k != "erased"}}
    lacking = pv.WindowClips(pv.intro_tool().MemorySource({**meta, "beats": beats}, images))
    try:
        with pytest.raises(SystemExit, match="record it again"):
            pv.drawn_plan(lacking, pv.DRAWN_S)
    finally:
        lacking.close()
    # a take that typed the size (the automatic one short of the place): its two moments shown too, in their place
    noted = dict(meta["beats"][pv.DRAWN_SCENE])
    noted["size_go"], noted["sized"] = noted["formatted"] + 300.0, noted["formatted"] + 1700.0
    typed = pv.WindowClips(pv.intro_tool().MemorySource({**meta, "beats": {pv.DRAWN_SCENE: noted}}, images))
    try:
        plan = pv.drawn_plan(typed, pv.DRAWN_S)
        assert len(plan.page.segments) == len(pv.DRAWN_SHOW) and plan.split_at == pv.drawn_timeline()[1]
        k = [b for b, *_r in pv.DRAWN_SHOW].index("size_go")
        assert plan.page.segments[k][0] >= noted["size_go"] - pv.DRAWN_SHOW[k][1] - 1e-6
        assert plan.split_at + pv.DRAWN_SPLIT_IN_S + pv.BEAT_STILL_S <= pv.DRAWN_S
    finally:
        typed.close()


def test_the_word_is_found_on_its_page_of_the_screen_and_the_regions_over_it():
    spread, single = (100.0, 50.0, 900.0, 550.0), (100.0, 50.0, 400.0, 550.0)
    shares = (0.25, 0.2, 0.75, 0.4)
    assert pv.drawn_target(spread, shares) == (600.0, 150.0, 800.0, 250.0)  # (the right page of two)
    assert pv.drawn_target(spread, shares, "left") == (200.0, 150.0, 400.0, 250.0)
    assert pv.drawn_target(single, shares) == (175.0, 150.0, 325.0, 250.0)  # (a page alone: all of it)
    assert pv.drawn_target(None) is None and pv.drawn_target((5.0, 5.0, 5.0, 9.0)) is None
    word = (100.0, 100.0, 300.0, 160.0)
    assert pv.over_word((120, 110, 180, 150), word)  # (on it)
    assert pv.over_word((250, 120, 330, 150), word)  # (more than DRAWN_DROP_SHARE of it on the word)
    assert pv.over_word((150, 40, 250, 200), word)  # (its middle on the word)
    assert not pv.over_word((280, 150, 380, 250), word) and not pv.over_word((400, 100, 500, 160), word)
    assert pv.stepped(100, 70, 10) == [90, 80, 70] and pv.stepped(0, 8, 4) == [4, 8]
    assert pv.stepped(0, 7, 4) == [4, 7] and pv.stepped(70, 100, 15) == [85, 100] and pv.stepped(5, 5, 1) == []


def test_the_drawn_beat_is_rendered_alone_with_its_headline_and_the_end_card(tmp_path, monkeypatch):
    args = pv.parse(["features", "--sample", "--only", "--with", "drawn", "--out", str(tmp_path / "v.mp4"),
                     "--stills", str(tmp_path / "s"), "--stills-only"])
    report = pv.features_command(args)
    names = [Path(p).name for p in report["stills"]]
    assert names == [f"beat_1_drawn_{p}.png" for p in pv.DRAWN_PARTS] + ["beat_1_drawn.png", "end_card.png"]
    assert all(Image.open(p).size == pv.OPENING_SIZE for p in report["stills"])
    assert report["drawn_take"]["word_changed"] > 20 and report["tiles_left_out"] == []
    made = []

    def written(video, out, bitrate=pv.FEATURES_BITRATE, profile="baseline"):
        made.append(video)
        return {"result": {"path": str(out)}}

    monkeypatch.setattr(pv, "write_features", written)
    pv.features_command(pv.parse(["features", "--sample", "--only", "--with", "drawn", "--out",
                                  str(tmp_path / "v.mp4")]))
    (video,) = made
    assert video.opening is None and [f.id for f in video.run.features] == ["drawn"]
    assert video.seconds == pytest.approx(pv.DRAWN_S + pv.FEATURES_END_S)
    with pytest.raises(SystemExit, match="--only"):  # (nothing to show alone)
        pv.features_command(pv.parse(["features", "--sample", "--only", "--out", str(tmp_path / "v.mp4")]))
    with pytest.raises(SystemExit, match="RECORDING"):  # (the beat's own recording, named)
        pv.features_command(pv.parse(["features", "--only", "--with", "drawn", "--out", str(tmp_path / "v.mp4")]))
    with pytest.raises(SystemExit, match="no made-up recording"):
        pv.sample_beat_source("nothing")


def test_the_drawn_recorder_on_the_command_line(tmp_path, capsys):
    iv = pv.intro_tool()
    args = pv.parse(["features-record", "--out", str(tmp_path / "d.zip"), "--beat", "drawn"])
    assert pv.recorder_page(args) == (pv.DRAWN_SERIES, pv.DRAWN_FIRST) == (4, 7)
    intro = pv.record_args(tmp_path / "d.zip", args)
    assert (intro.series, intro.first) == (4, 7)
    args = pv.parse(["features-record", "--out", str(tmp_path / "d.zip"), "--beat", "drawn", "--series", "2",
                     "--first", "9"])
    intro = pv.record_args(tmp_path / "d.zip", args)
    assert (intro.series, intro.first) == (2, 9)
    for command in (["record"], ["opening-record"], ["features-record"], ["features-record", "--beat", "background"]):
        args = pv.parse([*command, "--out", str(tmp_path / "r.zip")])
        intro = pv.record_args(tmp_path / "r.zip", args)
        assert (intro.series, intro.first) == (1, iv.FIRST_PAGE), command  # (as before the drawn beat)
    # --dry: what the take would do and the video's moments, printed; no window, no recording
    assert pv.main(["features-record", "--out", str(tmp_path / "d.zip"), "--beat", "drawn", "--dry"]) == 0
    dry = json.loads(capsys.readouterr().out)
    assert (dry["series"], dry["first"], dry["side"], dry["box"], dry["typed"], dry["preset"]) == (
        4, 7, "right", list(pv.DRAWN_BOX), pv.DRAWN_WORD, pv.DRAWN_PRESET)
    assert (dry["settings"], dry["bold"], dry["size_share"]) == (["art_erase=lama"], True, pv.DRAWN_SIZE_SHARE)
    assert dry["auto_fills"] == pv.DRAWN_AUTO_FILLS
    assert [a["knob"] for a in dry["adjust"]] == ["width", "skew", "tremble"]
    assert [s["step"] for s in dry["steps"]] == [s for s, _does in pv.DRAWN_STEPS]
    assert [v["moment"] for v in dry["video"][:-1]] == [b for b, *_r in pv.drawn_moments(())]
    assert [v["moment"] for v in dry["where_the_size_is_typed"]] == list(pv.DRAWN_OPTIONAL)
    assert dry["beat_s"] == pv.DRAWN_S
    assert dry["video"][-1]["from_s"] + dry["video"][-1]["seconds"] == pytest.approx(pv.DRAWN_S)
    assert not (tmp_path / "d.zip").exists()
    with pytest.raises(SystemExit, match="--dry"):
        pv.features_record(pv.parse(["features-record", "--out", str(tmp_path / "b.zip"), "--beat", "background",
                                     "--dry"]))
    with pytest.raises(SystemExit, match="background, drawn"):  # (refused before any window)
        pv.features_record(pv.parse(["features-record", "--out", str(tmp_path / "b.zip"), "--beat", "nothing"]))
    # the take's notes are numbers and ids only, as every recorder's
    notes = pv.Notes()
    notes.extra["drawn"] = {"dropped": 1, "kind": "sfx", "sound": "read", "auto_text": pv.answer_of("Ribbit"),
                            "read_size": 64, "erase": "inpaint", "erased_with": "model", "art_erase": "lama",
                            "preset": pv.DRAWN_PRESET, "preset_taken": 1, "adjusted": [60, 8, 40], "bold": 1,
                            "auto_size": 50, "size_typed": 0, "size": 50, "size_share": 0.51, "size_kept": 1,
                            "size_fits": 1, "reader_mode": 1, "fallbacks": ["erase"], "not_followed": ["type"],
                            "editor_over_cut": 0, "saved_new_set": 1, "effects_set": 1}
    iv.check_no_text(notes.meta())
    notes.extra["drawn"]["auto_text"] = pv.answer_of(chr(0x3042) * 3 + " ribbit " * 9)  # (an answer of any kind)
    iv.check_no_text(notes.meta())
    # the stand-in run the recorder starts: the session's settings passed on (--set), a developer's other runs as
    # before (none)
    intro = pv.record_args(tmp_path / "d.zip", pv.parse(["features-record", "--out", str(tmp_path / "d.zip"),
                                                         "--beat", "drawn"]))
    plan = iv.RecordPlan(lambda director, run: iter(()), (pv.DRAWN_SCENE,), settings=pv.DRAWN_SETTINGS)
    assert standin_e2e.parse(iv.e2e_argv(intro, tmp_path / "work", plan)).set == ["art_erase=lama"]
    assert standin_e2e.parse(iv.e2e_argv(intro, tmp_path / "work")).set == []


def test_a_recorder_on_a_runner_passes_its_monitor_timeout_tidy_and_evidence_to_the_stand_in_run(tmp_path):
    """(.github/workflows/promo-record.yml's command line: the runner's one monitor, the first rest's timeout, the
    runner image's windows tidied and evidence kept - each passed on through the intro tool to the stand-in run; a
    developer's command line as before)"""
    iv = pv.intro_tool()
    out = str(tmp_path / "d.zip")
    plain = pv.record_args(tmp_path / "d.zip", pv.parse(["features-record", "--out", out, "--beat", "drawn"]))
    assert (plain.standin_monitor, plain.timeout, plain.tidy_runner_desktop, plain.evidence_dir) == (2, None, False,
                                                                                                    None)
    runner = ["features-record", "--out", out, "--beat", "drawn", "--models", "models", "--standin-monitor", "1",
              "--timeout", "600", "--tidy-runner-desktop", "--evidence-dir", str(tmp_path / "evidence")]
    for command in (runner, ["record", *runner[1:3], *runner[5:]], ["opening-record", *runner[1:3], *runner[5:]]):
        intro = pv.record_args(tmp_path / "d.zip", pv.parse(command))
        assert (intro.standin_monitor, intro.timeout, intro.tidy_runner_desktop) == (1, 600.0, True), command[0]
        assert intro.evidence_dir == tmp_path / "evidence" and intro.models == "models"
        run = standin_e2e.parse(iv.e2e_argv(intro, tmp_path / "work"))
        assert (run.standin_monitor, run.timeout, run.tidy_runner_desktop, run.evidence_dir) == (
            1, 600.0, True, tmp_path / "evidence")
        assert run.standin_size == "1500x900" and run.editing  # (the place it asks for: 1500 x 900, as ever)


class SlowEditor:
    """A made-up window for `page_follows`: the page's set on show (*serial*), the region editor's change waiting for
    its moment (*job*) and its preview's requests made and shown (`LivePreview.serial`, ``shown``)."""

    def __init__(self) -> None:
        self.iv = pv.intro_tool()
        self.notes = pv.Notes()
        self.page = 5
        self.preview = SimpleNamespace(serial=0, shown=0, open=True)
        self.app = SimpleNamespace(_editor=SimpleNamespace(_preview_job=None),
                                   _editor_held=SimpleNamespace(preview=self.preview))

    wait = pv.Stage.wait

    def serial(self) -> int:
        return self.page


def test_the_page_is_waited_for_until_it_shows_the_editors_newest_change(monkeypatch):
    """A slow computer (the CPU's preview behind the worker's other jobs): the page's first new set may still show an
    older change; the moment is noted once the newest one asked for is on the page, the change that waits for its
    moment counted as not shown."""
    stage = SlowEditor()
    app, preview = stage.app, stage.preview
    assert pv.preview_caught_up(app)  # (nothing asked yet)
    app._editor._preview_job = "after#1"  # (a change: its preview asked PREVIEW_MS later)
    assert not pv.preview_caught_up(app)
    app._editor._preview_job, preview.serial = None, 2  # (two asked ...)
    assert not pv.preview_caught_up(app)
    preview.shown = 2  # (... the newest shown: one that waited took what the editor showed by then)
    assert pv.preview_caught_up(app)
    preview.open, preview.shown = False, 0  # (the editor closed: nothing more comes)
    assert pv.preview_caught_up(app) and pv.preview_caught_up(SimpleNamespace())
    preview.open = True
    follows = pv.page_follows(stage, 5, "type", "retyped")
    assert next(follows) == stage.iv.TICK_S  # (the page as it was)
    stage.page = 6
    assert next(follows) == stage.iv.TICK_S  # (a new set, but an older change on it)
    assert "retyped" not in stage.notes.beats.get(pv.DRAWN_SCENE, {})
    preview.shown = 2
    assert next(follows) == 0.5  # (the newest on the page: noted, then a moment for the eye)
    assert "retyped" in stage.notes.beats[pv.DRAWN_SCENE]
    with pytest.raises(StopIteration):
        next(follows)
    # between Adjust...'s number boxes: any set, the newest change on it, no pause, no moment
    assert list(pv.page_follows(stage, None, "width", pause=0.0)) == []
    # where it never comes the take goes on and says so
    monkeypatch.setattr(pv, "DRAWN_FOLLOW_S", 0.0)
    preview.serial = 3
    assert list(pv.page_follows(stage, 6, "effects", "styled")) == [0.5]
    assert stage.notes.extra["drawn"]["not_followed"] == ["effects"] and "styled" in stage.notes.beats["drawn"]


def test_what_drew_the_words_place_again_is_told_by_the_regions_fill():
    """`erased_with`: the inpainting model's fill new on the region once Erase is "Redraw the picture" ("model"),
    the one it held before (the program's own erase of the rectangle) not counted; a session where the model fills only
    after the page ("later": art_erase "auto" without a GPU) or not at all ("none")."""
    from taslation.render import artwork

    own, auto = (b"own", None, None), (b"auto", None, None)
    at_once = SimpleNamespace(pipeline=SimpleNamespace(art_eraser=SimpleNamespace(later=False)))
    after_the_page = SimpleNamespace(pipeline=SimpleNamespace(art_eraser=SimpleNamespace(later=True)))
    without = SimpleNamespace(pipeline=SimpleNamespace(art_eraser=None))
    assert pv.erased_with(at_once, SimpleNamespace(inpainted=own), None) == "model"
    assert pv.erased_with(at_once, SimpleNamespace(inpainted=own), auto) == "model"
    assert pv.erased_with(at_once, SimpleNamespace(inpainted=auto), auto) == "none"  # (nothing new: not filled)
    assert pv.erased_with(after_the_page, SimpleNamespace(inpainted=auto), auto) == "later"
    assert pv.erased_with(after_the_page, SimpleNamespace(inpainted=artwork.LATER), None) == "later"
    assert pv.erased_with(without, SimpleNamespace(inpainted=None), None) == "none"
    assert pv.erased_with(SimpleNamespace(), SimpleNamespace(), None) == "none"
    # made at once for the editor in a session that fills the page's regions after the page (marked filled), the
    # program's own erase of the rectangle marked so before not counted
    assert pv.erased_with(after_the_page, SimpleNamespace(inpainted=artwork.FILLED), artwork.LATER) == "model"
    assert pv.erased_with(after_the_page, SimpleNamespace(inpainted=artwork.FILLED), own) == "model"
    assert pv.erased_with(after_the_page, SimpleNamespace(inpainted=artwork.FILLED), artwork.FILLED) == "later"
    # the program's own answer as the take notes it: printable ASCII on one line, short, nothing else as it is
    assert pv.answer_of("  Ribbit\n ribbit ") == "Ribbit ribbit" and pv.answer_of(None) == ""
    assert pv.answer_of(chr(0x3042) * 3 + "!") == "???!" and len(pv.answer_of("x" * 100)) == 40
    # (typographic marks as their ASCII)
    assert pv.answer_of("I\u2019ve \u201cdone\u201d it\u2026 \u2014 ok") == "I've \"done\" it... - ok"
    assert len(pv.answer_of("x" * 200, pv.COMPARE_ANSWER_MOST)) == pv.COMPARE_ANSWER_MOST <= 120
    # the editor's Kind as a cut: its list and its label left of it
    label = object()
    master = SimpleNamespace(grid_slaves=lambda row, column: [label] if (row, column) == (0, 2) else [])
    editor = SimpleNamespace(kind_box=SimpleNamespace(master=master))
    stage = SimpleNamespace(widget_copy=lambda w: (100, 10, 200, 30) if w is editor.kind_box
                            else (60, 12, 96, 28) if w is label else None)
    assert pv.kind_cut(stage, editor) == (60, 10, 200, 30)
    assert pv.kind_cut(SimpleNamespace(widget_copy=lambda w: None), editor) is None
    assert pv.knob_row("tremble") == "treatment_row" and pv.knob_row("width") == pv.knob_row("skew") == "shape_row"
    assert {pv.knob_row(k) for k, _v, _by in pv.DRAWN_ADJUST} <= {c for *_r, c, _p in pv.DRAWN_SHOW}


def test_no_wait_of_the_drawn_take_ends_on_a_fixed_time_a_slow_computer_would_overrun():
    """Every wait of the take ends on the state it waits for; the most it is given is a slow computer's (GitHub's
    runners, the CPU: some 20 to 30 s a page), never the intro tool's PAGE_S, written for a GPU computer."""
    import inspect

    iv = pv.intro_tool()
    for function in (pv.act_drawn, pv.drawn_program, pv.beat_program, pv.editor_saved, pv.finished_page,
                     pv.reader_mode, pv.page_follows):
        source = inspect.getsource(function)
        assert "PAGE_S" not in source and "FIRST_PAGE_S" not in source, function.__name__
        assert not re.search(r"stage\.wait\([^)]*,\s*\d+(\.\d+)?\s*,", source.replace("\n", " ")), function.__name__
    assert pv.DRAWN_WORK_S >= 3 * iv.PAGE_S and pv.DRAWN_FIRST_S >= 2 * iv.FIRST_PAGE_S
    assert pv.DRAWN_FOLLOW_S >= 120


def test_a_slow_take_makes_the_same_beat_its_waits_left_out(drawn_run, monkeypatch):
    """The take on a slow computer: each wait for the program (the word read, the page following the editor, the
    page saved) 40 s longer. The beat is as long, each moment shown from just before it as on a fast one, and none of
    the waits is shown."""
    slow, extra = dict(pv.SAMPLE_DRAWN), 40_000.0
    waits = ("read", "erased", "retyped", "styled", "adjusted", "formatted", "done")
    for name in pv.SAMPLE_DRAWN:  # (every moment from a wait on, later by 40 s for each wait before it)
        slow[name] += extra * sum(1 for w in waits if pv.SAMPLE_DRAWN[name] >= pv.SAMPLE_DRAWN[w])
    monkeypatch.setattr(pv, "SAMPLE_DRAWN", slow)
    monkeypatch.setattr(pv, "SAMPLE_DRAWN_END", pv.SAMPLE_DRAWN_END + extra * len(waits))
    clips = pv.sample_drawn_source()
    try:
        run = pv.FeatureRun(pv.features_of(["drawn"], only=True), None, extra={"drawn": clips})
        assert len(run) == len(drawn_run) and run.features[0].seconds == drawn_run.features[0].seconds
        cut, fast = run.drawn["drawn"].page, drawn_run.drawn["drawn"].page
        beats, fast_beats = cut.clip.beats[pv.DRAWN_SCENE], fast.clip.beats[pv.DRAWN_SCENE]
        assert beats["done"] - beats["drawing"] > 6 * extra  # (the take: four minutes and more)
        shown = 0.0
        moments = pv.drawn_moments(beats)
        for (beat, lead, seconds, _part, _step), (s, d), (fs, fd) in zip(moments, cut.segments, fast.segments):
            assert d == fd == seconds and s >= beats[beat] - lead - 1e-6, beat  # (from just before the moment, ...)
            assert s - beats[beat] <= fs - fast_beats[beat] + 1e-6, beat  # (... no later than on a fast computer)
            shown += d
        assert shown == pytest.approx(pv.drawn_timeline(moments)[1])  # (the moments alone: no second of a wait)
        for w in waits:  # (from just before the wait's end; the 40 s before it never on the screen)
            k = [b for b, *_r in moments].index(w)
            assert cut.segments[k][0] == pytest.approx(beats[w] - moments[k][1]), w
            before_end = cut.segments[k - 1][0] + cut.segments[k - 1][1] * 1000
            assert cut.segments[k][0] - before_end > extra * 0.9, w
        assert run.drawn["drawn"].facts["word_changed"] > 20
    finally:
        clips.close()


# -------------------------------------------------------------------------------------------------- the compare beat
def test_the_compare_beats_texts_and_times():
    beat = next(f for f in pv.OPTIONAL_FEATURES if f.id == "compare")
    assert [t.kind for t in beat.tiles] == list(pv.COMPARE_PARTS) == ["line", "open", "compare", "pick", "save"]
    assert (beat.layout, beat.place, beat.before, beat.seconds) == ("compare", pv.EDITING, "editing", pv.COMPARE_S)
    assert beat.headline.text == "A line with no subject: compare all seven"
    said = (beat.headline, beat.sub, *(t.label for t in beat.tiles))
    assert all(s.follows and not s.own for s in said)  # (every text the manual's, none the tool's own)
    docs = documents()
    quotes = (pv.SUBJECT_MANUAL, pv.COMPARE_MANUAL, pv.PICK_MANUAL, pv.OPEN_MANUAL)
    for quote in quotes:  # (word for word: the test fails where the manual no longer says it)
        assert " ".join(quote.replace("**", "").split()) in docs[pv.MANUAL], quote
    assert set(quotes) <= {c.quote for s in said for c in s.follows}
    words = " ".join(s.text for s in said).lower().replace(":", " ").replace(".", " ").replace("?", " ").split()
    assert not set(words) & {"ai", "law", "legal", "share", "sharing", "shared", "piracy", "free", "gpt"}
    assert len(beat.headline.text) <= 45  # (short: one line at the headline's size)
    from taslation import subjects

    assert len(subjects.KEYS) == 7 and "seven" in beat.headline.text  # (all seven, as the manual has it)
    assert len(pv.COMPARE_COLOURS) == len(beat.tiles)
    assert sys.platform != "win32" or pv.features_problems() == []  # (WINDOWS_FONTS: the widths of Windows' fonts)
    assert [part for *_r, part in pv.COMPARE_SHOW if part is not None] == list(pv.COMPARE_PARTS)
    starts, split_at = pv.drawn_timeline(pv.COMPARE_SHOW)
    assert starts[0] == 0.0 and split_at + pv.DRAWN_SPLIT_IN_S + pv.BEAT_STILL_S <= beat.seconds
    assert split_at + 4.0 <= beat.seconds  # (the line before and after side by side, held a while)
    assert 20.0 <= beat.seconds <= 25.0  # (some 20 to 25 s; with its end card a post's video)
    shown = {b: (lead, show, cut) for b, lead, show, cut, _p in pv.COMPARE_SHOW}
    assert shown["compared"][1] >= 4.0 and shown["compared"][2] == "rows"  # (the rows held to be read)
    assert pv.COMPARE_ROWS_S >= shown["compared"][1] - shown["compared"][0] / 1000  # (... and the take holds them)
    assert shown["picked"][2] == "pick_rows" and shown["taken"][2] == shown["followed"][2] == "text"
    # the row taken seen marked (its button, the Subject list, the pointer on it) about 1.2 s before the box is shown
    assert shown["picked"][1] - shown["picked"][0] / 1000 >= 1.2 and pv.COMPARE_PICKED_S >= 1.2
    assert pv.COMPARE_S + pv.FEATURES_END_S <= 24.0 + 1e-9  # (the beat with its end card: about 24 s)
    assert shown["before"][2] is None and shown["done"][2] is None  # (no editor open: none of it shown)
    # the take's line, subject and session: the product's own keys and settings, the box within its page
    assert pv.COMPARE_SUBJECT in subjects.KEYS and pv.COMPARE_SUBJECT == "you-familiar"
    assert (pv.COMPARE_SERIES, pv.COMPARE_FIRST, pv.COMPARE_SIDE) == (5, 18, "right")
    x0, y0, x1, y1 = pv.COMPARE_BOX
    assert 0 < x0 < x1 < 1 and 0 < y0 < y1 < 1
    from taslation.config import Settings

    settings = Settings(state_dir=Path("."), models_dir=Path("."))
    assert standin_e2e.set_settings(settings, pv.COMPARE_SETTINGS) == {"art_erase": "lama"}
    settings.validate()
    # the editor's part is shown larger than the drawn beat's, within the most any cut is
    assert pv.COMPARE_PART_ZOOM <= pv.MAX_ZOOM and pv.COMPARE_PART_ZOOM > pv.PART_ZOOM


def test_the_compare_beat_shows_each_moment_in_real_time_waits_cut_then_the_line_before_and_after(compare_run):
    plan = compare_run.compare["compare"]
    f = compare_run.features[0]
    cut = plan.page
    beats = cut.clip.beats[pv.COMPARE_SCENE]
    starts, split_at = pv.drawn_timeline(pv.COMPARE_SHOW)
    assert plan.split_at == split_at and len(cut.segments) == len(pv.COMPARE_SHOW)
    for (s0, d0), (s1, _d1) in zip(cut.segments, cut.segments[1:]):
        assert s1 >= s0 + d0 * 1000 - 1e-6  # (forward, never shown again)
    for (beat, lead, seconds, part, _step), at, (s, d) in zip(pv.COMPARE_SHOW, starts, cut.segments):
        assert d == seconds and s >= beats[beat] - lead - 1e-6, beat  # (from just before the moment, or on)
        assert cut.clock(at) == pytest.approx(s), beat
        box = plan.editor_at(at + seconds / 2)
        if part is None:
            assert box is None, beat
        else:
            assert box == pv.compare_part(cut.clip, part), beat
    # the Subject row shown as large as the rows that come under it, from its own top left: the view stays put
    subject, rows = pv.compare_part(cut.clip, "subject"), cut.clip.need(pv.COMPARE_SCENE, "rows")
    assert subject[:2] == tuple(cut.clip.need(pv.COMPARE_SCENE, "subject"))[:2]
    assert (subject[2] - subject[0], subject[3] - subject[1]) == (rows[2] - rows[0], rows[3] - rows[1])
    # the model's wait left out: Compare pressed, then the rows from just before they came
    k = [b for b, *_r in pv.COMPARE_SHOW].index("compared")
    assert cut.clock(starts[k] - 0.01) < beats["compared"] - 1000
    assert cut.clock(starts[k] + 0.001) == pytest.approx(beats["compared"] - pv.COMPARE_SHOW[k][1] + 1.0)
    times = [cut.clock(i / compare_run.fps) for i in range(round(split_at * compare_run.fps))]
    assert all(b - a > 1000 / compare_run.fps - 0.01 for a, b in zip(times, times[1:]))  # (real time, forward)
    # each step from its moment to the next one's, the last to the line before and after
    assert list(plan.parts) == list(pv.COMPARE_PARTS)
    assert [at for _text, at in compare_run.turns(0)] == [plan.parts[p][0] for p in pv.COMPARE_PARTS]
    assert plan.parts["line"][0] == starts[1] and plan.parts["save"][1] == split_at
    for a, b in zip(pv.COMPARE_PARTS, pv.COMPARE_PARTS[1:]):
        assert plan.parts[a][1] == plan.parts[b][0]
    # the rows on the screen: the editor's part in its place while they are shown, nothing there before the editor
    slot = pv.COMPARE_EDITOR_SLOT
    early = np.asarray(compare_run.beat_image(0, 0.5)).astype(int)
    assert np.abs(early[int(slot[1]):int(slot[3]), int(slot[0]):int(slot[2])] - pv.O_BG).max() <= 4  # (no editor)
    during = np.asarray(compare_run.beat_image(0, starts[k] + 2.0)).astype(int)
    assert np.abs(during[int(slot[1]):int(slot[3]), int(slot[0]):int(slot[2])] - pv.O_BG).max() > 40  # (its part)
    # the line ringed while its step is on, the page's cut framed in the step's colour
    ring = np.asarray(compare_run.beat_image(0, starts[1] + 0.6)).astype(int)
    page = pv.COMPARE_PAGE_SLOT
    frame = ring[int(page[1]) - 3:int(page[1]), int(page[0]) + 40:int(page[2]) - 40]  # (round the slot, outside it)
    assert (np.abs(frame - np.array(pv.COMPARE_COLOURS[0])).max(axis=2) <= 40).mean() > 0.6
    mark = pv.slot_point(cut, page, plan.mark[:2]), pv.slot_point(cut, page, plan.mark[2:])
    edge = ring[int(mark[0][1]) - 9:int(mark[0][1]) - 6, int(mark[0][0]) + 20:int(mark[1][0]) - 20]
    assert (np.abs(edge - np.array(pv.COMPARE_COLOURS[0])).max(axis=2) <= 60).mean() > 0.6  # (the ring's top)
    later = np.asarray(compare_run.beat_image(0, plan.parts["open"][0] + pv.COMPARE_RING_S + 0.05)).astype(int)
    edge = later[int(mark[0][1]) - 9:int(mark[0][1]) - 6, int(mark[0][0]) + 20:int(mark[1][0]) - 20]
    assert (np.abs(edge - np.array(pv.COMPARE_COLOURS[0])).max(axis=2) <= 60).mean() < 0.1  # (gone with its step)
    # the line before (Reader mode, nothing done) and after (Reader mode, saved), side by side at the end
    assert beats["before"] < plan.before_t < beats["editing"] and plan.after_t > beats["done"] > beats["saved"]
    left, right = pv.COMPARE_HALVES
    end = np.asarray(compare_run.beat_image(0, f.seconds - 0.01)).astype(int)
    a = end[int(left[1]) + 40:int(left[3]) - 8, int(left[0]) + 8:int(left[2]) - 8]
    b = end[int(right[1]) + 40:int(right[3]) - 8, int(right[0]) + 8:int(right[2]) - 8]
    assert a.shape == b.shape and (np.abs(a - b).max(axis=2) > 60).sum() > 200  # (the line lettered anew)
    # under each the line set large, the words that differ in the half's colour (two of them here: he/his, you/your)
    for slot, colour in ((left, pv.O_NO), (right, pv.O_GREEN)):
        said = end[int(pv.COMPARE_SAID_Y[0]):int(pv.COMPARE_SAID_Y[1]), int(slot[0]):int(slot[2])]
        assert (np.abs(said - np.array(colour)).max(axis=2) <= 30).sum() > 300, colour
        assert (np.abs(said - np.array(pv.O_INK)).max(axis=2) <= 30).sum() > 100  # (the words that stay, in ink)
    # what changed set over the page's cut once the page has followed, not before
    inner = (slice(int(page[1]) + 8, int(page[3]) - 8), slice(int(page[0]) + 8, int(page[2]) - 8))

    def green(u):
        picture = np.asarray(compare_run.beat_image(0, u)).astype(int)[inner]
        return int((np.abs(picture - np.array(pv.O_GREEN)).max(axis=2) <= 30).sum())

    assert green(pv.COMPARE_CHANGED_AT - 0.05) < 20 and green(pv.COMPARE_CHANGED_AT + 0.5) > 150
    # the cuts of the page run through no other lettered region: the neighbour, which the cut made without them
    # runs through, taken whole; the take keeps the editor off the cut the video makes
    clip = cut.clip
    region, lettered = clip.need(pv.COMPARE_SCENE, "region"), clip.boxes_of(pv.COMPARE_SCENE, "lettered")
    others = pv.others_of(region, lettered)
    assert len(lettered) == 2 and len(others) == 1
    assert plan.facts["close_cuts"] == plan.facts["half_cuts"] == 0
    assert not any(pv.cuts_through(box, o) for box in (plan.half, cut.box) for o in others)
    plain = pv.kept_in(pv.shaped(pv.grown(region, *pv.COMPARE_HALF_PAD), (left[2] - left[0], left[3] - left[1])),
                       clip.page)
    assert pv.cuts_through(plain, others[0])  # (as the before and after were cut before)
    assert cut.box == pv.compare_close(region, lettered, clip.page)
    done = [b for b, *_r in pv.COMPARE_SHOW].index("done")
    last = np.asarray(compare_run.beat_image(0, starts[done] + 0.6)).astype(int)
    orange = (np.abs(last[int(page[1]) + 8:int(page[3]) - 8, int(page[0]) + 8:int(page[2]) - 8] - np.array(pv.O_KEY))
              .max(axis=2) <= 30)
    assert orange.sum() < 20  # (no box nor number on the finished page)
    # what the recording says of the take, numbers, keys and ASCII answers only, and whether the line changed
    facts = plan.facts
    assert facts["line_changed"] > 1 and facts["rows"] == 6 and facts["wanted"] == pv.COMPARE_SUBJECT
    assert facts["row_taken"] == pv.SAMPLE_COMPARE_TAKEN and pv.COMPARE_SUBJECT in facts["row_subjects"][2]
    assert (facts["box_changed"], facts["subject_changed"], facts["page_followed"]) == (1, 1, 1)
    assert facts["answer_before"] != facts["answer_after"] == facts["answer_taken"] == facts["answer_wanted"]
    assert ["you-familiar", "you"] in facts["row_subjects"]  # (the subjects that gave one translation: one row)
    pv.intro_tool().check_no_text({"compare": facts})
    pv.intro_tool().check_no_text(cut.clip.src.meta)


def test_the_words_that_changed_are_found_and_set_in_two_lines_at_the_most():
    before, after = pv.changed_words("He has fed his cat at noon.", "I have fed my cat at noon.")
    assert [w for w, changed in before if changed] == ["He", "has", "his"]
    assert [w for w, c in after if c] == ["I", "have", "my"]
    assert [w for w, _c in pv.changed_span(before)] == ["He", "has", "fed", "his"]
    before, after = pv.changed_words("You've got the map, right?", "I've got the map, right?")
    assert [w for w, c in before if c] == ["You've"] and [w for w, c in after if c] == ["I've"]
    assert pv.changed_span(before) == [("You've", True)]
    same, _ = pv.changed_words("Hello!", "hello")  # (case and the marks at a word's ends aside)
    assert same == [("Hello!", False)] and pv.changed_span(same) == []
    assert pv.changed_words("", "I did.") == ([], [("I", True), ("did.", True)])
    words = [(w, False) for w in "a line long enough to need more than one line at the largest size".split()]
    size, lines = pv.said_lines(words, 560)
    assert size in pv.COMPARE_SAID_SIZES and 1 <= len(lines) <= 2 and sum(len(line) for line in lines) == len(words)
    size, lines = pv.said_lines(words * 6, 560)  # (too long for two lines: the last size, cut, "..." at the end)
    assert size == pv.COMPARE_SAID_SIZES[-1] and len(lines) == 2 and lines[-1][-1] == ("...", False)


def test_the_band_shows_every_word_that_changed_on_its_one_line():
    sizes = pv.COMPARE_CHANGE_SIZES
    before, after = pv.changed_words("Is he ever going to find the old brass key of the garden gate he lost?",
                                     "Are you ever going to find the old brass key of the garden gate you lost?")
    assert pv.changed_gist(before, 1000.0, sizes) == pv.changed_span(before)  # (room enough: the span)
    gist = pv.changed_gist(before, 200.0, sizes)  # (too long: the words that changed, each with the one before it)
    assert gist == [("Is", True), ("he", True), ("...", False), ("gate", False), ("he", True)]
    assert [w for w, c in pv.changed_gist(after, 200.0, sizes) if c] == ["Are", "you", "you"]
    assert pv.changed_gist([("same", False)], 10.0, sizes) == []


def test_a_cut_of_the_page_is_made_to_run_through_no_lettered_region():
    page, line = (0.0, 0.0, 1000.0, 800.0), (500.0, 100.0, 600.0, 300.0)
    crop = (400.0, 60.0, 700.0, 340.0)
    neighbour = (380.0, 200.0, 450.0, 330.0)  # (the crop's left edge through it)
    assert pv.cuts_through(crop, neighbour) and not pv.cuts_through(crop, line)
    assert not pv.cuts_through(crop, (720.0, 100.0, 800.0, 200.0))  # (beside it)
    assert not pv.cuts_through(crop, (399.0, 100.0, 450.0, 200.0))  # (within CLEAN_TOUCH of its edge: not cut)
    clean = pv.clean_crop(crop, line, [neighbour, line], page)
    assert not pv.cuts_through(clean, neighbour)
    w, h = clean[2] - clean[0], clean[3] - clean[1]
    assert w / h == pytest.approx(300 / 280) and clean[0] <= line[0] - pv.CLEAN_MARGIN  # (its shape, the line in it)
    assert pv.clean_crop(crop, line, [line], page) == crop  # (nothing else lettered: as it was)
    assert pv.others_of(line, [line, (505.0, 105.0, 595.0, 295.0), neighbour]) == [neighbour]
    # never narrower than asked; where every crop tried cuts one, the one that cuts the fewest
    assert pv.clean_crop(crop, line, [neighbour], page, least_w=400.0)[2] - \
        pv.clean_crop(crop, line, [neighbour], page, least_w=400.0)[0] >= 400.0 - 1e-6
    fence = [(x, 0.0, x + 30.0, 800.0) for x in (300.0, 420.0, 640.0, 760.0)]  # (tall regions all round the line)
    best = pv.clean_crop(crop, line, fence, page)
    assert best[0] <= line[0] and best[2] >= line[2]


def test_the_compare_take_clicks_the_row_of_the_subject_only_where_it_differs_from_the_line():
    rows = [(("i",), "I made it.", None), (("we",), "We made it.", None), (("you-familiar", "you"), "You made it.", None)]
    assert pv.wanted_row(rows, "You made it.", "i") == (0, "I made it.")
    assert pv.wanted_row(rows, "I made it.") == (2, "You made it.")  # (COMPARE_SUBJECT's row: one of its two)
    assert pv.wanted_row(rows, "You made it.", "you") == (None, "You made it.")  # (the program's own line)
    assert pv.wanted_row(rows, " You  made it. ", "you-familiar") == (None, "You made it.")  # (spaces aside)
    assert pv.wanted_row(rows, "I made it.", "i") == (None, "I made it.")  # (the line right already: the take fails)
    assert pv.wanted_row(rows[:2], "You made it.") == (None, "")  # (no row of the subject)
    assert pv.wanted_row([], "You made it.") == (None, "")
    assert pv.wanted_row([(("i",), "  ", None)], "You made it.") == (None, "")
    # the take's failures say what to do, short enough for the notes (`SceneFailed`, at most 120 characters)
    import inspect

    source = inspect.getsource(pv.act_compare)
    assert "choose another line (COMPARE_BOX)" in source and "Compare listed no rows" in source
    # the line's box among Edit's: the one over it, the one sharing the most of it where more are
    line = (100.0, 100.0, 200.0, 300.0)
    assert pv.line_box([(0, 0, 50, 50), (110, 120, 190, 280), (150, 100, 400, 300)], line) == (1, (110, 120, 190, 280))
    assert pv.line_box([(0, 0, 50, 50)], line) is None and pv.line_box([], line) is None
    # the cut round the line: the page slot's shape, the line within it
    close = pv.compare_close(line)
    slot = pv.COMPARE_PAGE_SLOT
    assert close[0] <= 100 and close[1] <= 100 and close[2] >= 200 and close[3] >= 300
    assert (close[2] - close[0]) / (close[3] - close[1]) == pytest.approx((slot[2] - slot[0]) / (slot[3] - slot[1]))
    # the Subject row as a cut: its label, its list and Compare; the rows under it with it
    label, frame = object(), object()
    master = SimpleNamespace(grid_slaves=lambda row, column: [label] if (row, column) == (1, 0) else [])
    editor = SimpleNamespace(subject_box=SimpleNamespace(master=master), compare_btn=object(), compare_frame=frame)
    places = {id(editor.subject_box): (100, 10, 200, 30), id(label): (40, 12, 96, 28),
              id(editor.compare_btn): (210, 10, 290, 30), id(frame): (40, 34, 290, 180)}
    stage = SimpleNamespace(widget_copy=lambda w: places.get(id(w)))
    assert pv.subject_cut(stage, editor) == (40, 10, 290, 30)
    assert pv.rows_cut(stage, editor) == (40, 10, 290, 180)
    assert pv.subject_cut(SimpleNamespace(widget_copy=lambda w: None), editor) is None


class MadeUpEditor:
    """A region editor for `act_compare` without a window: Compare lists *rows* at once, a row's button puts its
    translation in the box and its first subject in the Subject list."""

    def __init__(self, rows, before):
        self._asking = self._ask_after = None
        self._compared, self._compare_radios, self.rows, self.subject = [], [], rows, ""
        self.box_text = before
        self.answer = {}
        self.subject_box = SimpleNamespace(master=SimpleNamespace(grid_slaves=lambda row, column: []))
        self.compare_frame = SimpleNamespace(grid_slaves=lambda row, column: [])
        self.text = SimpleNamespace(get=lambda a, b: self.box_text + "\n")
        self.compare_btn = SimpleNamespace(invoke=self.compare)
        self.save_btn = object()

    def compare(self):
        self._compared = list(self.rows)
        self._compare_radios = [SimpleNamespace(invoke=lambda i=i: self.take(i)) for i in range(len(self.rows))]

    def take(self, i):
        self.box_text, self.subject = self.rows[i][1], self.rows[i][0][0]

    def _subject(self):
        return self.subject

    def winfo_exists(self):
        return True


def run_compare_take(monkeypatch, rows, before="He made it."):
    """`act_compare` on a made-up stage and editor (the window's own steps - Reader mode, the editor opened, moved,
    the page following, Save - stand-ins that note their moments): its notes, or the failure it raised."""
    iv = pv.intro_tool()
    editor = MadeUpEditor(rows, before)
    region = SimpleNamespace(bbox=(110, 120, 190, 280), translated_text=before, subject="")
    notes = pv.Notes()
    notes.page = [0.0, 0.0, 400.0, 400.0]

    def nothing(*_a, **_k):
        yield from ()

    def opened(stage, index, box, clicking=None):
        clicking()
        yield 0.1
        return editor

    def follows(stage, before, step, beat=None, pause=0.5, scene=pv.DRAWN_SCENE):
        notes.beat(scene, beat)
        yield pause

    def saved(stage, ed, scene, take):
        notes.beat(scene, "save")
        region.translated_text, region.subject = ed.box_text, ed.subject
        notes.beat(scene, "saved")
        yield 0.1

    def finished(stage, scene, take, hold):
        notes.beat(scene, "done")
        notes.beat(scene, "after")
        yield hold

    def waited(cond, seconds, what):
        if not cond():
            raise iv.SceneFailed(what)
        yield iv.TICK_S

    def clicked(widget, seconds=0.5, invoke=None):
        (invoke or widget.invoke)()
        yield seconds

    stage = SimpleNamespace(iv=iv, notes=notes, origin=lambda: (0, 0), copy_xy=lambda: (0, 0),
                            boxes=lambda: [(0, 0, 50, 50), (110, 120, 190, 280)], regions=lambda: [region],
                            page_to_copy=lambda box: box, glide=nothing, park=lambda: (5, 5), serial=lambda: 7,
                            widget_copy=lambda w: (10, 10, 60, 30), wait=waited, click_widget=clicked)
    monkeypatch.setattr(pv, "drawn_target", lambda page, shares, side: (100.0, 100.0, 200.0, 300.0))
    for name, stand_in in (("reader_mode", nothing), ("open_editor", opened), ("page_follows", follows),
                           ("editor_saved", saved), ("finished_page", finished)):
        monkeypatch.setattr(pv, name, stand_in)
    monkeypatch.setattr(pv, "editor_in_sight", lambda *a, **k: (10, 40, 60, 80))
    yields = list(pv.act_compare(stage, pv.COMPARE_SCENE))
    assert all(isinstance(y, (int, float)) and y >= 0 for y in yields)
    notes.yields = yields  # (what the take waited, in its order)
    return notes


def test_the_compare_take_on_a_made_up_editor_notes_what_it_did_or_fails_where_no_row_differs(monkeypatch):
    rows = [(("i",), "I made it.", None), (("we",), "We made it.", None),
            (("you-familiar", "you"), "You made it.", None), (("he",), "He made it.", None)]
    notes = run_compare_take(monkeypatch, rows)
    take = notes.extra[pv.COMPARE_SCENE]
    assert (take["index"], take["rows"], take["row_subjects"], take["wanted"]) == (
        1, 4, [["i"], ["we"], ["you-familiar", "you"], ["he"]], "you-familiar")
    assert (take["answer_before"], take["answer_wanted"], take["answer_taken"], take["answer_after"]) == (
        "He made it.", "You made it.", "You made it.", "You made it.")
    assert (take["row_taken"], take["box_changed"], take["subject_before"], take["subject_after"]) == (
        2, 1, "", "you-familiar")
    assert (take["subject_changed"], take["page_followed"], take["subject_saved"]) == (1, 1, "you-familiar")
    beats = notes.beats[pv.COMPARE_SCENE]
    assert {b for b, *_r in pv.COMPARE_SHOW} | {"before", "after"} <= set(beats)
    order = ["before", "translated", "editing", "double", "opened", "compare_go", "compare", "compared", "pick_go",
             "picked", "taken", "followed", "save", "saved", "done", "after"]
    assert sorted(beats, key=lambda b: (beats[b], order.index(b))) == order
    assert {c["what"] for c in notes.cuts} == {"editor", "subject", "rows", "pick_rows", "text"}
    assert [r["what"] for r in notes.regions] == ["target", "region", "lettered"]  # (the screen's lettered regions)
    assert pv.COMPARE_PICKED_S in notes.yields  # (the rows held, the row marked, before the box is brought in)
    pv.intro_tool().check_no_text(notes.meta())
    # the line right already (the row of "you" the program's own line), or no rows at all: the take fails, saying why
    with pytest.raises(pv.intro_tool().SceneFailed, match="choose another line"):
        run_compare_take(monkeypatch, rows, before="You made it.")
    with pytest.raises(pv.intro_tool().SceneFailed, match="no rows"):
        run_compare_take(monkeypatch, [])


def test_save_is_pressed_once_the_moments_before_it_have_been_shown():
    """`shown_until`: where the moments before Save end in the recording as the beat shows them one after another -
    the take presses Save no earlier than its moment's lead after it, so that the page's following is never cut."""
    moments = pv.COMPARE_SHOW[:[b for b, *_r in pv.COMPARE_SHOW].index("save")]
    beats = {b: 10_000.0 + 1000.0 * k for k, (b, *_r) in enumerate(moments)}
    segments = pv.forward([(beats[b] - lead, show) for b, lead, show, _c, _p in moments])
    assert pv.shown_until(beats, moments) == segments[-1][0] + segments[-1][1] * 1000
    assert pv.shown_until({}, moments) == 0.0
    # the made-up take pressed it so: its Save shown from its lead, not from where the page's moment ends
    clips = pv.sample_compare_source()
    try:
        noted = clips.beats[pv.COMPARE_SCENE]
        k = [b for b, *_r in pv.COMPARE_SHOW].index("save")
        assert noted["save"] - pv.COMPARE_SHOW[k][1] >= pv.shown_until(noted, pv.COMPARE_SHOW[:k]) - 1e-6
    finally:
        clips.close()


def test_a_compare_take_without_a_moment_makes_no_beat_and_a_slow_one_the_same_beat(compare_run, monkeypatch):
    clips = pv.sample_compare_source()
    meta, images = dict(clips.src.meta), clips.src.images
    clips.close()
    beats = {pv.COMPARE_SCENE: {k: v for k, v in meta["beats"][pv.COMPARE_SCENE].items() if k != "compared"}}
    lacking = pv.WindowClips(pv.intro_tool().MemorySource({**meta, "beats": beats}, images))
    try:
        with pytest.raises(SystemExit, match="record it again"):
            pv.compare_plan(lacking, pv.COMPARE_S)
    finally:
        lacking.close()
    # the take on a slow computer: the rows, the page following the row and the page saved 40 s later each
    slow, extra = dict(pv.SAMPLE_COMPARE), 40_000.0
    waits = ("compared", "followed", "saved")
    for name in pv.SAMPLE_COMPARE:
        slow[name] += extra * sum(1 for w in waits if pv.SAMPLE_COMPARE[name] >= pv.SAMPLE_COMPARE[w])
    monkeypatch.setattr(pv, "SAMPLE_COMPARE", slow)
    monkeypatch.setattr(pv, "SAMPLE_COMPARE_END", pv.SAMPLE_COMPARE_END + extra * len(waits))
    clips = pv.sample_compare_source()
    try:
        run = pv.FeatureRun(pv.features_of(["compare"], only=True), None, extra={"compare": clips})
        assert len(run) == len(compare_run) and run.features[0].seconds == compare_run.features[0].seconds
        cut, fast = run.compare["compare"].page, compare_run.compare["compare"].page
        noted = cut.clip.beats[pv.COMPARE_SCENE]
        assert sum(d for _s, d in cut.segments) == pytest.approx(pv.drawn_timeline(pv.COMPARE_SHOW)[1])
        for (beat, lead, seconds, _c, _p), (s, d), (fs, fd) in zip(pv.COMPARE_SHOW, cut.segments, fast.segments):
            assert d == fd == seconds and s >= noted[beat] - lead - 1e-6, beat
        for w in ("compared", "followed"):  # (from just before the wait's end; the 40 s before it never shown)
            k = [b for b, *_r in pv.COMPARE_SHOW].index(w)
            before_end = cut.segments[k - 1][0] + cut.segments[k - 1][1] * 1000
            assert cut.segments[k][0] - before_end > extra * 0.9, w
        assert run.compare["compare"].facts["line_changed"] > 1
    finally:
        clips.close()


def test_no_wait_of_the_compare_take_ends_on_a_fixed_time_a_slow_computer_would_overrun():
    import inspect

    for function in (pv.act_compare, pv.compare_program):
        source = inspect.getsource(function)
        assert "PAGE_S" not in source and "FIRST_PAGE_S" not in source, function.__name__
        assert not re.search(r"stage\.wait\([^)]*,\s*\d+(\.\d+)?\s*,", source.replace("\n", " ")), function.__name__
    assert "DRAWN_WORK_S" in inspect.getsource(pv.act_compare)  # (the model asked seven times on the processor)


def test_the_page_followed_and_the_editor_over_the_cut_are_noted_for_the_beat_that_asked():
    stage = SlowEditor()
    stage.page = 6
    stage.preview.shown = stage.preview.serial = 1
    assert list(pv.page_follows(stage, 5, "pick", "followed", scene=pv.COMPARE_SCENE)) == [0.5]
    assert "followed" in stage.notes.beats[pv.COMPARE_SCENE] and pv.DRAWN_SCENE not in stage.notes.beats


def test_the_compare_beat_is_rendered_alone_with_its_headline_and_the_end_card(tmp_path, monkeypatch):
    args = pv.parse(["features", "--sample", "--only", "--with", "compare", "--out", str(tmp_path / "v.mp4"),
                     "--stills", str(tmp_path / "s"), "--stills-only"])
    report = pv.features_command(args)
    names = [Path(p).name for p in report["stills"]]
    assert names == [f"beat_1_compare_{p}.png" for p in pv.COMPARE_PARTS] + ["beat_1_compare.png", "end_card.png"]
    assert all(Image.open(p).size == pv.OPENING_SIZE for p in report["stills"])
    assert report["compare_take"]["line_changed"] > 1 and report["tiles_left_out"] == []
    made = []

    def written(video, out, bitrate=pv.FEATURES_BITRATE, profile="baseline"):
        made.append(video)
        return {"result": {"path": str(out)}}

    monkeypatch.setattr(pv, "write_features", written)
    pv.features_command(pv.parse(["features", "--sample", "--only", "--with", "drawn", "--with", "compare", "--out",
                                  str(tmp_path / "v.mp4")]))
    (video,) = made
    assert video.opening is None and [f.id for f in video.run.features] == ["drawn", "compare"]
    assert video.seconds == pytest.approx(pv.DRAWN_S + pv.COMPARE_S + pv.FEATURES_END_S)
    with pytest.raises(SystemExit, match="RECORDING"):  # (the beat's own recording, named)
        pv.features_command(pv.parse(["features", "--only", "--with", "compare", "--out", str(tmp_path / "v.mp4")]))


def test_the_compare_recorder_on_the_command_line(tmp_path, capsys):
    iv = pv.intro_tool()
    args = pv.parse(["features-record", "--out", str(tmp_path / "c.zip"), "--beat", "compare"])
    assert pv.recorder_page(args) == (pv.COMPARE_SERIES, pv.COMPARE_FIRST) == (5, 18)
    intro = pv.record_args(tmp_path / "c.zip", args)
    assert (intro.series, intro.first) == (5, 18)
    args = pv.parse(["features-record", "--out", str(tmp_path / "c.zip"), "--beat", "compare", "--first", "9"])
    assert pv.recorder_page(args) == (5, 9)
    # --dry: what the take would do and the video's moments, printed; no window, no recording
    assert pv.main(["features-record", "--out", str(tmp_path / "c.zip"), "--beat", "compare", "--dry"]) == 0
    dry = json.loads(capsys.readouterr().out)
    assert (dry["beat"], dry["series"], dry["first"], dry["side"], dry["box"], dry["subject"]) == (
        "compare", 5, 18, "right", list(pv.COMPARE_BOX), "you-familiar")
    assert dry["settings"] == ["art_erase=lama"]
    assert [s["step"] for s in dry["steps"]] == [s for s, _does in pv.COMPARE_STEPS]
    assert [v["moment"] for v in dry["video"][:-1]] == [b for b, *_r in pv.COMPARE_SHOW]
    assert dry["video"][-1]["from_s"] + dry["video"][-1]["seconds"] == pytest.approx(pv.COMPARE_S)
    assert dry["beat_s"] == pv.COMPARE_S and dry["end_card_s"] == pv.FEATURES_END_S
    assert not (tmp_path / "c.zip").exists()
    with pytest.raises(SystemExit, match="background, drawn, compare"):  # (refused before any window)
        pv.features_record(pv.parse(["features-record", "--out", str(tmp_path / "b.zip"), "--beat", "nothing"]))
    # the take's notes are numbers, keys and short ASCII answers only, as every recorder's
    notes = pv.Notes()
    notes.extra["compare"] = {
        "index": 2, "answer_before": pv.answer_of("You made it."), "subject_before": "", "rows": 6,
        "row_subjects": [["i"], ["we"], ["you-familiar", "you"], ["he"], ["she"], ["they"]], "wanted": "i",
        "answer_wanted": pv.answer_of("I made it."), "compare_s": 3.6, "row_taken": 0,
        "answer_taken": pv.answer_of("I made it."), "box_changed": 1, "subject_after": "i", "subject_changed": 1,
        "page_followed": 1, "not_followed": [], "saved_new_set": 1, "answer_after": pv.answer_of("I made it."),
        "subject_saved": "i", "reader_mode": 1, "editor_over_cut": 0, "model_error": 0}
    iv.check_no_text(notes.meta())
    # the stand-in run the recorder starts: the session's settings passed on (--set)
    intro = pv.record_args(tmp_path / "c.zip", pv.parse(["features-record", "--out", str(tmp_path / "c.zip"),
                                                         "--beat", "compare"]))
    plan = iv.RecordPlan(lambda director, run: iter(()), (pv.COMPARE_SCENE,), settings=pv.COMPARE_SETTINGS)
    assert standin_e2e.parse(iv.e2e_argv(intro, tmp_path / "work", plan)).set == ["art_erase=lama"]
    assert (standin_e2e.parse(iv.e2e_argv(intro, tmp_path / "work", plan)).series,
            standin_e2e.parse(iv.e2e_argv(intro, tmp_path / "work", plan)).first) == (5, 18)
    # every moment the take notes is a name the notes may hold (a moment named for text would refuse the recording)
    import inspect

    noted = set(re.findall(r'notes\.beat\(scene, "(\w+)"\)', inspect.getsource(pv.act_compare)))
    noted |= {"double", "save", "saved", "done", "after", "followed"}  # (noted by the helpers it calls)
    assert {b for b, *_r in pv.COMPARE_SHOW} | {"before", "after"} <= noted
    iv.check_no_text({"beats": {pv.COMPARE_SCENE: {name: 1.0 for name in noted}},
                      "cuts": [{"what": w} for w in ("editor", "subject", "rows", "pick_rows", "text", "save")]})


# ---------------------------------------------------------------------------------------------------- the light beat
def light_takes():
    """The made-up takes' notes as `light_meta` keeps them: the GPU's (a 6 GB card) and the processor's."""
    takes = {}
    for take in ("light", "light-cpu"):
        clips = pv.sample_light_source(take=take)
        try:
            takes[take] = json.loads(json.dumps(clips.src.meta["light"]))
        finally:
            clips.close()
    return takes


def test_the_light_beats_texts_follow_the_readme_or_are_the_tools_own():
    beat = next(f for f in pv.OPTIONAL_FEATURES if f.id == "light")
    assert (beat.layout, beat.place, beat.before, beat.tiles, beat.sub) == (
        "light", "Runs on a modest computer", "more", (), None)  # (its line under the headline is the takes')
    assert beat.headline.text == "Lightweight"  # (the owner's title, for the README's entry it follows)
    assert [c.quote for c in beat.headline.follows] == [
        "**Runs on a modest computer**: an NVIDIA GPU with 6 GB of memory is enough."]
    keys = [k for k in pv.SAID if k.startswith("light_")]
    assert all(pv.SAID[k].own for k in keys)  # (the tool's own words: labels, and what the takes measured)
    # the two captions say what the README and the manual say, and only where the take bears them out
    assert [c.doc for c in pv.SAID["light_part_fast"].follows] == [pv.MANUAL]
    assert {c.doc for c in pv.SAID["light_part_back"].follows} == {pv.README, pv.MANUAL}
    assert pv.SAID["light_part_fast"].text == "Turning fast: the page in front comes first"
    assert pv.SAID["light_part_back"].text == "The pages passed were translated in the background"
    for key in ("light_stack_wait", "light_stack_follow"):  # (what the stack shows: the manual's words of it)
        assert [c.doc for c in pv.SAID[key].follows] == [pv.MANUAL]
    assert "light_scene_back" not in pv.SAID and "light_behind_cut" not in pv.SAID
    # the side by side's: the GPU's line the README's sentence of the pace (said only where its figures agree with the
    # README's, `light_claims`' reading_pace), the processor's that it runs without a GPU and fills in as you read
    assert [(c.doc, c.quote) for c in pv.SAID["light_sbs_gpu"].follows] == [(pv.README, pv.README_FASTER)]
    assert [(c.doc, c.quote) for c in pv.SAID["light_sbs_cpu"].follows] == [(pv.README, pv.README_NO_GPU)]
    assert [c.doc for c in pv.SAID["light_sbs_read"].follows] == [pv.README]
    assert pv.SAID["light_sbs_gpu"].text == "With a graphics card: translated about as fast as you read"
    assert pv.SAID["light_sbs_cpu"].text == "Works on the processor alone, too"
    texts = " ".join(pv.SAID[k].text for k in keys)
    assert all(ord(ch) < 128 for ch in texts)  # (short, in English)
    assert not any(w in texts.lower() for w in ("nvidia", "geforce", "radeon", "intel", "ryzen", "core i", "readme"))
    assert pv.light_sub(False) is pv.SAID["light_sub"] and pv.light_sub(True) is pv.SAID["speed_sub_made_up"]
    assert sys.platform != "win32" or pv.light_problems() == []  # (WINDOWS_FONTS: the widths of Windows' fonts)


def test_the_light_figures_and_what_they_bear_out_are_the_takes_own():
    takes = light_takes()
    figures = pv.light_figures(takes["light"])
    assert figures["single"] == {"first_s": 0.7, "done_s": 4.9, "regions": 15, "two_pages": True}
    assert figures["front"] == {"first_s": 0.76, "done_s": 5.1, "regions": 17, "two_pages": True}
    assert [b["done_s"] for b in figures["back"]] == [1.5, 1.4] and figures["passed"] == 2
    assert (figures["behind_pages"], figures["behind_s"]) == (2, 8.9)  # (the page in front done to the last passed)
    assert (figures["peak_gb"], figures["card_gb"], figures["ran_on"], figures["take"]) == (3.1, 6, "gpu", "light")
    assert pv.light_claims(figures) == {"front_first": True, "behind_at_once": True, "reading_pace": True}
    cpu = pv.light_figures(takes["light-cpu"])
    assert cpu["single"]["first_s"] == 2.6 and cpu["single"]["done_s"] == 17.4
    assert (cpu["peak_gb"], cpu["front"], cpu["back"]) == (None, None, [])
    assert pv.light_claims(cpu) == {"front_first": None, "behind_at_once": None,
                                    "reading_pace": None}  # (no such turns, not on the GPU: nothing claimed)

    def turned(role, **changes):
        take = json.loads(json.dumps(takes["light"]))
        for t in take["turns"]:
            if t["role"] == role:
                t.update(changes)
        return pv.light_claims(pv.light_figures(take))

    # the page in front "comes first" only where it came no slower than the single turn (LIGHT_SLACK)
    assert turned("front", first_ms=1075.0)["front_first"]  # (0.7 x 1.25 + 0.2: just within)
    assert turned("front", first_ms=1100.0)["front_first"] is False
    assert turned("front", done_ms=7500.0)["front_first"] is False  # (its lines slower than 1.25 times the single's)
    # the pages passed "translated in the background" only where the pane counted them and each came back lettered
    # within BEHIND_AT_ONCE_MS
    assert turned("back", done_ms=pv.BEHIND_AT_ONCE_MS)["behind_at_once"]
    assert turned("back", done_ms=pv.BEHIND_AT_ONCE_MS + 1)["behind_at_once"] is False
    assert turned("back", done_ms=None)["behind_at_once"] is False
    none_counted = {**takes["light"], "backlog": [[0, 0, 0]]}
    assert pv.light_claims(pv.light_figures(none_counted))["behind_at_once"] is False
    # "about as fast as you read" only where the single turn agrees with the README's figures for its screen (the
    # recommended computer's: README_FIRST_S, README_PAGE_S), on the GPU
    assert turned("single", first_ms=1100.0)["reading_pace"]  # (a spread: 0.55 to 1.1 s to the first bubble)
    assert turned("single", first_ms=1150.0)["reading_pace"] is False
    assert turned("single", done_ms=6600.0)["reading_pace"] is False  # (two pages: 2.5 to 5.5 s)
    assert turned("single", spread=0)["reading_pace"] is False  # (one page: 4.9 s is not its about 2 s)
    # the card is said only where the take ran on the GPU and read it
    assert pv.light_figures({**takes["light"], "ran_on": "cpu"})["peak_gb"] is None
    assert pv.light_figures({**takes["light"], "memory": {"card_mib": 6144, "peak_mib": None}})["peak_gb"] is None
    assert pv.light_figures({**takes["light"], "memory": {"card_mib": 8188, "peak_mib": 3900}})["card_gb"] == 8
    with pytest.raises(SystemExit, match="no single turn lettered"):
        pv.light_figures({**takes["light"], "turns": [t for t in takes["light"]["turns"] if t["role"] != "single"]})


def test_the_light_card_has_a_column_for_each_take_given_and_no_typed_figure():
    takes = light_takes()
    card = pv.light_card_of(takes, pictures=True)
    assert [(c["name"], c["first_s"], c["done_s"]) for c in card["columns"]] == [
        ("With a graphics card", 0.7, 4.9), ("Processor alone", 2.6, 17.4)]
    assert card["memory"] == {"peak_gb": 3.1, "card_gb": 6} and card["same_turn"] and card["two_pages"]
    assert pv.light_card_lines(card) == ["Processor alone: the same page, no graphics card used."]
    # with both takes' turns as pictures the video opens on no card (scene 1 shows them side by side); light-card
    # draws it all the same (no pictures)
    assert not card["opens"] and pv.light_card_of(takes, pictures=False)["opens"]
    # one take given: its column alone (never a figure of the tool's own in the other's place)
    alone = pv.light_card_of({"light-cpu": takes["light-cpu"]}, pictures=False)
    assert [c["name"] for c in alone["columns"]] == ["Processor alone"] and alone["memory"] is None
    assert pv.light_card_lines(alone) == [pv.SAID["light_note_cpu"].text]
    gpu = pv.light_card_of({"light": takes["light"]}, pictures=True)
    assert [c["name"] for c in gpu["columns"]] == ["With a graphics card"] and gpu["memory"]["card_gb"] == 6
    assert pv.light_card_lines(gpu) == []  # (no line saying where it was measured: the owner's word)
    assert alone["opens"] and gpu["opens"]  # (one take: the video opens on its card)
    # (another screen in each take: not said to be the same page turn)
    moved = json.loads(json.dumps(takes["light-cpu"]))
    moved["turns"][0]["screen"] = [6, 1]
    assert not pv.light_card_of({**takes, "light-cpu": moved}, pictures=True)["same_turn"]
    # a take whose own placement is not its kind's, or not noted, is refused: no column of a name it did not earn
    for kind, ran_on in (("light", ""), ("light", "cpu"), ("light-cpu", "gpu"), ("light-cpu", "")):
        with pytest.raises(SystemExit, match=f"the {kind} take did not run on .*record it again"):
            pv.light_card_of({kind: {**takes[kind], "ran_on": ran_on}}, True)
    with pytest.raises(SystemExit, match="needs a take"):
        pv.light_card_of({}, pictures=False)
    # a recording of the other take, given in the wrong place, is refused
    with pytest.raises(SystemExit, match="holds 'light'"):
        pv.light_plan(None, SimpleNamespace(src=SimpleNamespace(meta={"light": takes["light"]})))
    # no line of the beat says where it was measured: "this computer" reads oddly in a video (the owner)
    assert not any("computer" in pv.SAID[k].text.lower() for k in pv.SAID if k.startswith("light_"))
    assert pv.SAID["light_sub"].text == "Real time. Nothing sped up."


def test_the_light_beat_with_both_takes_opens_on_its_first_scenes_card_then_each_scene_on_its_own(light_run):
    """With both takes no card (their figures are scene 1's, side by side): the beat opens on scene 1's card; each
    scene opened by a card of its own over the whole frame (its number and title, the headline gone under it), the
    scene's window coming only as its card goes, never over each other."""
    plan = light_run.light["light"]

    def said(u):
        return [t[2] for t in light_run.beat_canvas(0, u).texts]

    assert plan.card_s == 0.0 and not plan.card["opens"] and plan.facts["card_s"] == 0.0
    assert [(s.number, s.title, s.kind) for s in plan.scenes] == [
        (1, "One page turn, with and without a graphics card", "sbs"),
        (2, "With a graphics card: turn as fast as you like", "stack")]
    assert plan.scenes[0].from_u == 0.0
    for u in [k / 10 for k in range(int(plan.seconds * 10))]:  # (no card's table at any moment)
        assert pv.SAID["light_row_first"].text not in said(u) and pv.SAID["light_note_cpu"].text not in said(u)
    for scene in plan.scenes:
        first = next(p for p in plan.parts if p.kind == scene.kind)
        assert first.from_u == pytest.approx(scene.to_u) == pytest.approx(scene.from_u + pv.LIGHT_SCENE_S)
        middle = said((scene.from_u + scene.to_u) / 2)  # (the card alone: no headline, no window, no stopwatch;
        # its title in one line on every system's face, `light_scene_size`)
        assert middle == [str(scene.number), scene.title] and plan.scene_alpha((scene.from_u + scene.to_u) / 2) == 1.0
        for i in range(0, 61):  # (what was before going, then the scene's window coming: never over each other)
            u = scene.from_u + pv.LIGHT_SCENE_S * i / 60
            assert plan.scene_alpha(u) < 1.0 or plan.window_alpha(u) == 0.0
        # (while the card goes, the window's first picture is held: nothing runs before the scene is on show)
        for show in first.shows:
            assert plan.clock(scene.to_u - 0.1, show.take) == plan.clock(first.from_u, show.take) == show.start
    assert plan.window_alpha(0.0) == 0.0 and light_run.beat_image(0, 0.0).tobytes() != light_run.beat_image(
        0, 0.65).tobytes()  # (from the beat's first frame scene 1's card comes)
    framed = said(plan.scenes[0].to_u + 0.01)
    assert framed.count(pv.SAID["speed_clock"].text) == 2 and "With a graphics card" in framed
    assert "Processor alone" in framed and "3.1 GB" not in framed  # (the card memory: scene 2's, under its window)


def test_the_light_beats_first_scene_is_both_turns_side_by_side_in_real_time_said_as_they_come(light_run):
    """Scene 1 with both takes: their single turns side by side, in real time from the same moment after each one's
    turn (the later of the two first pictures of the new screen), each to LIGHT_HOLD_S after its screen done and held
    after that; each side's name, its stopwatch from its turn and its first bubble's and screen done's seconds as they
    come; across the frame the words of each moment, nothing claimed before the GPU's screen is done."""
    plan = light_run.light["light"]
    part = plan.parts[0]
    gpu, cpu = part.shows
    g, c = gpu.turns[0], cpu.turns[0]
    assert (part.kind, gpu.take, cpu.take, g.role, c.role) == ("sbs", "light", "light-cpu", "single", "single")
    lead = max(pv.shown_from(light_run.extra[k], t.zero_t) - t.zero_t for k, t in (("light", g), ("light-cpu", c)))
    assert 0 < lead <= 100 and gpu.start - g.zero_t == pytest.approx(lead) == pytest.approx(cpu.start - c.zero_t)
    for show, turn in ((gpu, g), (cpu, c)):
        assert show.start + show.runs * 1000 == pytest.approx(turn.done_t + pv.LIGHT_HOLD_S * 1000)
    g_done, c_done = (g.done_t - gpu.start) / 1000, (c.done_t - cpu.start) / 1000
    assert part.to_u - part.from_u == pytest.approx(c_done + pv.LIGHT_SBS_READ_S)
    rest = part.from_u + gpu.runs
    for i in range(round(part.from_u * 30) + 1, round(rest * 30) - 1):  # (both in real time, a 30th a frame)
        for take in ("light", "light-cpu"):
            assert plan.clock((i + 1) / 30, take) - plan.clock(i / 30, take) == pytest.approx(1000 / 30, abs=0.01)
    assert plan.clock(rest + 1.0, "light") == plan.clock(part.to_u - 0.01, "light") == pytest.approx(
        gpu.start + gpu.runs * 1000)  # (the GPU's side at rest on its screen done while the processor goes on)
    assert plan.clock(part.to_u - 0.01, "light-cpu") - plan.clock(rest + 1.0, "light-cpu") > 1000
    assert g.clock(gpu.clock(2.0))[0] == pytest.approx(c.clock(cpu.clock(2.0))[0])  # (the same seconds from the turn)
    assert plan.spreads == {"light": pv.SAMPLE_LIGHT_PAGE, "light-cpu": pv.SAMPLE_LIGHT_PAGE}
    assert [(s.key, s.du) for s in part.says] == [("turn", 0.0), ("gpu", pytest.approx(g_done)),
                                                  ("cpu", pytest.approx(g_done + pv.LIGHT_SBS_GPU_S)),
                                                  ("cpu_done", pytest.approx(c_done))]

    def said(u):
        return " ".join(t[2] for t in light_run.beat_canvas(0, u).texts)

    before = said(part.from_u + g_done - 0.05)
    assert pv.SAID["light_sbs_same"].text in before
    assert "as fast as you read" not in before and "processor alone, too" not in before and "4.9 s" not in before
    at_gpu = said(part.from_u + g_done + pv.LIGHT_SBS_FADE_S + 0.05)
    assert "With a graphics card: translated about as fast as you read" in at_gpu
    assert "Two pages in 4.9 s, a line every 0.30 s after the first bubble" in at_gpu  # ((4.9 - 0.7) / 14 lines)
    at_cpu = said(part.from_u + g_done + pv.LIGHT_SBS_GPU_S + pv.LIGHT_SBS_FADE_S + 0.05)
    assert "Works on the processor alone, too" in at_cpu
    assert "You read on while the page fills in: first bubble after 2.6 s" in at_cpu and "17.4 s" not in at_cpu
    end = said(part.to_u - 0.05)
    assert "Processor alone: two pages in 17.4 s" in end and "The same page, no graphics card used" in end
    assert end.count(pv.SAID["speed_clock"].text) == 2 and "With a graphics card" in end and "Processor alone" in end
    texts = [t[2] for t in light_run.beat_canvas(0, part.to_u - 0.05).texts]
    assert [x for x in texts if x.endswith(" s") and x[0].isdigit()] == ["4.9 s", "0.7 s", "4.9 s", "17.4 s", "2.6 s",
                                                                       "17.4 s"]  # (each side's stopwatch, stopped,
    # and its first bubble's and screen done's seconds)
    early = [t[2] for t in light_run.beat_canvas(0, part.from_u + 1.5).texts]
    assert "0.7 s" in early and early.count("-") == 3  # (the GPU's first bubble come; the rest not yet)
    # (a line giving way to the next: in the first half of LIGHT_SBS_FADE_S it goes, in the second the next comes)
    for k in range(1, len(part.says)):
        du = part.says[k].du
        (going, a), = part.said(du + pv.LIGHT_SBS_FADE_S * 0.25)
        (coming, b), = part.said(du + pv.LIGHT_SBS_FADE_S * 0.75)
        assert (going, coming) == (part.says[k - 1], part.says[k]) and 0 < a < 1 and 0 < b < 1
        assert part.said(du + pv.LIGHT_SBS_FADE_S) == [(part.says[k], 1.0)]
    assert [n for _u, n in plan.stills()][:5] == ["scene1", "sbs_turn", "sbs_gpu", "sbs_cpu", "sbs_cpu_done"]
    facts = plan.facts["side_by_side"]
    assert [k for _du, k in facts["says"]] == ["turn", "gpu", "cpu", "cpu_done"] and facts["line_every_s"] == 0.3
    pv.intro_tool().check_no_text(facts)  # (numbers and keys only)


def test_the_light_side_by_side_says_its_figures_where_the_readme_s_pace_is_not_borne_out(monkeypatch):
    """A GPU take whose single turn does not agree with the README's figures: its line says its seconds alone, and the
    report says the claim was refused; takes of other screens are not called the same page turn."""
    monkeypatch.setitem(pv.README_FIRST_S, True, (0.1, 0.5))
    clips, cpu = pv.sample_light_source(), pv.sample_light_source(take="light-cpu")
    try:
        cpu.src.meta["light"]["turns"][0]["screen"] = [6, 1]
        plan = pv.light_plan(clips, cpu)
        assert plan.claims["reading_pace"] is False and "reading_pace" in plan.facts["captions_refused"]
        (turn, gpu, alone, done) = plan.parts[0].says
        assert (gpu.text, gpu.under) == ("With a graphics card: two pages in 4.9 s",
                                         "A line every 0.30 s after the first bubble")
        assert turn.text == pv.SAID["light_sbs_turns"].text and done.under == ""
        assert plan.scenes[0].title == pv.SAID["light_scene_sbs_plain"].text
    finally:
        clips.close()
        cpu.close()


def test_a_light_takes_spread_is_found_in_its_picture_and_its_inset_reaches_the_panes_top():
    """`light_spread`: the spread as noted, else the longest run of bright columns and then rows under the stand-in's
    bars (a gutter let through), else the whole copy under them; `light_insets`: the plate and the right pane's rows
    above it, from the pane's top as noted with the copies, where that pane holds the plate."""
    clips = pv.sample_light_source()
    try:
        t = clips.src.frames[-1][0]
        assert pv.light_spread(clips, t) == pv.SAMPLE_LIGHT_PAGE  # (as noted)
        clips.page = None
        found = pv.light_spread(clips, t)
        assert found == pytest.approx(pv.SAMPLE_LIGHT_PAGE, abs=1.5)  # (its two halves and the gutter between)
        clips.src.image = lambda _name: Image.new("RGB", pv.SAMPLE_LIGHT_SIZE, (30, 30, 30))
        assert pv.light_spread(clips, t) == clips.ground()  # (no page in it: the copy under the bars)
    finally:
        clips.close()
    box = (1480.0, 314.0, 1680.0, 468.0)
    notes = [pv.LightStack(100.0, box, ("working",)), pv.LightStack(300.0, box, ("done",)),
             pv.LightStack(500.0, None, ())]
    src = SimpleNamespace(panes=[[50.0, -8, 229, 121, 621, 1480, 229, 1680, 875],
                                 [250.0, -8, 229, 121, 621, -1, -1, -1, -1]])
    shown = pv.light_insets(notes, src)
    assert [n.inset for n in shown] == [(1480.0, 229.0, 1680.0, 468.0), None, None]  # (the pane hidden: the plate)
    assert [n.shown for n in shown] == [(1480.0, 229.0, 1680.0, 468.0), box, None]
    assert pv.light_insets(notes[:1], SimpleNamespace(panes=[]))[0].shown == box  # (no panes noted)
    assert pv.light_insets(notes[:1], SimpleNamespace(panes=[[0.0, -1, -1, -1, -1, 0, 0, 300, 300]]))[0].inset is None


def test_the_light_beats_processor_scene_is_its_turn_whole_in_real_time_marked_as_it_comes(light_cpu_run):
    """Scene 1 of the processor's take alone: its single turn at full size, in real time from its new screen to its
    page done and LIGHT_HOLD_S more, never cut; the first bubble marked when it comes and kept, the reading on under
    it, the screen done at its end."""
    light_run = light_cpu_run
    plan = light_run.light["light"]
    part = plan.parts[0]
    show = part.shows[0]
    turn = show.turns[0]
    clips = light_run.extra["light-cpu"]
    assert (part.kind, part.caption, show.take, turn.role) == ("cpu", "Processor alone", "light-cpu", "single")
    assert show.start == pv.shown_from(clips, turn.zero_t) and 0 <= show.start - turn.zero_t <= 100
    assert show.start + show.runs * 1000 == pytest.approx(turn.done_t + pv.LIGHT_HOLD_S * 1000)
    assert part.to_u == pytest.approx(part.from_u + show.runs)
    for i in range(round(part.from_u * 30) + 1, round(part.to_u * 30) - 1):
        assert plan.clock((i + 1) / 30, "light-cpu") - plan.clock(i / 30, "light-cpu") == pytest.approx(
            1000 / 30, abs=0.01)  # (a 30th of a second each frame: real time)
    assert pv.FeatureRun.light_window(light_run, plan.windows["light-cpu"][1], pv.LIGHT_SLOT)[2] > 800  # (full size)

    def said(u):
        return [t[2] for t in light_run.beat_canvas(0, u).texts]

    def at(t):  # (the beat's moment of the recording's moment t)
        return part.from_u + (t - show.start) / 1000

    before = said(at(turn.first_t) - 0.2)
    assert "First bubble: –" in before and "Two pages: –" in before and "Processor alone" in before
    assert f"{(turn.first_t - 200 - turn.zero_t) / 1000:.1f} s" in before  # (its stopwatch running from the turn)
    first = light_run.beat_canvas(0, at(turn.first_t) + pv.LIGHT_MARK_S + 0.01)
    shown = {t[2]: t for t in first.texts}
    assert "First bubble: 2.6 s" in shown and "on the processor alone" in shown
    assert pv.SAID["light_cpu_read"].text in shown and "Two pages: –" in shown
    assert shown["First bubble: 2.6 s"][5] == pv.O_SHOT and shown["on the processor alone"][6] == 1.0
    middle = said(at(turn.first_t) + 5.0)  # (kept while the rest fills in)
    assert "First bubble: 2.6 s" in middle and pv.SAID["light_cpu_read"].text in middle and "Two pages: –" in middle
    done = said(part.to_u - 0.05)
    assert "First bubble: 2.6 s" in done and "Two pages: 17.4 s" in done and "15 lines lettered" in done
    assert "17.4 s" in done  # (its stopwatch stopped on the take's own figure)
    assert turn.clock(turn.done_t + 1) == (17.4, True) and turn.clock(turn.zero_t + 9000) == (9.0, False)
    # (its last picture held still while the next scene's card comes over it)
    assert plan.clock(part.to_u + 0.2, "light-cpu") == pytest.approx(show.start + show.runs * 1000)


def test_the_light_beats_gpu_scene_shows_the_fast_turns_and_the_background_work_with_its_stack_enlarged(light_run):
    """One scene of the GPU's take: the fast turns to the page in front and the background work after it, in real
    time to the last page passed done (no cut where the video stays under LIGHT_VIDEO_MOST_S), the right pane's stack
    enlarged at the right - the take's own pixels at the box it noted -, its words saying only what it shows; then each
    turn back lettered at once, the rests between cut."""
    plan = light_run.light["light"]
    beat = light_run.features[0]
    clips = light_run.extra["light"]
    take = clips.src.meta["light"]
    assert beat.seconds == pytest.approx(plan.seconds) and beat.sub is plan.sub
    assert [p.kind for p in plan.parts] == ["sbs", "stack", "back"]  # (with both takes the first turn back alone)
    assert [[s.take for s in p.shows] for p in plan.parts] == [["light", "light-cpu"], ["light"], ["light"]]
    assert [t.role for t in plan.turns] == ["single", "fast", "fast", "front", "back"]
    u = plan.card_s
    for part in plan.parts:
        scene = next((s for s in plan.scenes if s.from_u == pytest.approx(u)), None)
        if scene is not None:  # (a scene's card before its first part)
            u = scene.to_u
        assert part.from_u == pytest.approx(u)
        if part.kind == "sbs":  # (its own test)
            u = part.to_u
            continue
        show = part.shows[0]
        first, last = show.turns[0], show.turns[-1]
        # from the window's first picture of the part's first new screen (the one before never shown) ...
        assert show.start == pv.shown_from(light_run.extra[show.take], first.zero_t)
        assert 0 <= show.start - first.zero_t <= 100
        # ... to its last page done (the stack's: the last page passed done) and LIGHT_HOLD_S more, in real time ...
        end = take["behind_done_t"] if part.kind == "stack" else last.done_t
        assert show.start + show.runs * 1000 == pytest.approx(end + pv.LIGHT_HOLD_S * 1000)
        for i in range(round(part.from_u * 30) + 1, round((part.from_u + show.runs) * 30) - 1):
            assert plan.clock((i + 1) / 30, show.take) - plan.clock(i / 30, show.take) == pytest.approx(
                1000 / 30, abs=0.01)  # (a 30th of a second each frame)
        assert part.to_u == pytest.approx(u + show.runs)
        u = part.to_u
    assert plan.seconds == pytest.approx(u + pv.LIGHT_END_S)  # (the last picture held still, then the end card)
    stack = plan.parts[1]
    for turn in stack.turns[1:]:  # (the fast turns at their own moments: each a turn of the recording, in real time)
        assert turn.from_u == pytest.approx(stack.from_u + (turn.zero_t - stack.shows[0].start) / 1000)
    assert plan.facts["behind_cut_s"] == 0 and plan.facts["behind_shown_s"] == pytest.approx(
        (take["behind_done_t"] - plan.front_done) / 1000, abs=0.01)
    assert plan.facts["stack_notes"] == len(take["stack"]) == 6

    def said(u):
        return " ".join(t[2] for t in light_run.beat_canvas(0, u).texts)

    # before a page is passed nothing is behind: no stack, the caption; the stack's words only while it shows them
    early = said(stack.from_u + 0.3)
    assert pv.SAID["light_part_fast"].text in early and pv.SAID["light_inset"].text in early
    assert plan.stack_at(stack.shows[0].clock(0.3)) is None
    moments = [(plan.front_done - 300, "light_stack_wait", ("working", "waiting", "waiting")),
               (plan.front_done + 3000, "light_stack_follow", ("done", "working", "waiting")),
               (take["behind_done_t"] + 200, "light_stack_done", ("done", "done", "done"))]
    for t, key, states in moments:
        u = plan.u_of(t)
        assert u is not None and stack.from_u < u < stack.to_u
        assert plan.stack_at(t).states == states and pv.light_stack_said(plan.stack_at(t)) is pv.SAID[key]
        words = said(u)
        assert pv.SAID[key].text in words and "comes first" not in words and "s later" not in words
        # the inset: the take's own pixels of the plate alone at the box shown at that moment, enlarged, never past
        # MAX_ZOOM, at the top of its frame, LIGHT_INSET_PAD of the viewer's ground beside the pane round it
        box, z, pad = plan.stack_at(t).box, plan.inset_zoom, pv.LIGHT_INSET_PAD
        assert box == pv.SAMPLE_LIGHT_STACK and 1.0 < z <= pv.MAX_ZOOM
        w, h = round((box[2] - box[0]) * z), round((box[3] - box[1]) * z)
        assert (plan.inset_w, plan.inset_h) == pytest.approx(((box[2] - box[0]) * z + 2 * pad,
                                                              (box[3] - box[1]) * z + 2 * pad))
        x0, y0 = round(pv.LIGHT_X + pad), round(pv.LIGHT_INSET_Y + pad)
        image = light_run.beat_image(0, u)
        inner = (2, 2, w - 2, h - 2)  # (inside the cut's resampled edge)
        assert image.crop((x0, y0, x0 + w, y0 + h)).crop(inner).tobytes() == clips.cut(
            t, box, (w, h)).convert("RGB").crop(inner).tobytes()
        ground = pv.light_ground(clips.picture(clips.where(t)[0]), box)
        assert ground is not None and image.getpixel((x0 - 4, y0 + h // 2)) == ground  # (the margin: its ground)
    # the turn back: lettered at once, its caption, its stopwatch and its figures
    back = said(plan.parts[2].to_u - 0.05)
    assert pv.SAID["light_part_back"].text in back and "1.5 s" in back and pv.SAID["light_inset"].text not in back
    end = said(plan.seconds - 0.01)
    assert end.count("1.5 s") == 2
    assert light_run.beat_image(0, plan.parts[-1].to_u + 0.01).tobytes() == light_run.beat_image(
        0, plan.seconds - 0.01).tobytes()
    # with no card, the card memory under the GPU take's window (in LIGHT_MEMORY_SLOT) through its scene
    assert plan.memory_line() == ("3.1 GB", "of a 6 GB graphics card at its peak")
    assert plan.gpu_slot == pv.LIGHT_MEMORY_SLOT
    for u in (stack.from_u + 0.3, plan.parts[2].to_u - 0.05):
        canvas = light_run.beat_canvas(0, u)
        memory = next(t for t in canvas.texts if t[2] == "3.1 GB")
        window = pv.FeatureRun.light_window(light_run, plan.windows["light"][1], pv.LIGHT_MEMORY_SLOT)
        assert memory[1] == (window[0], window[3] + pv.LIGHT_MEMORY_GAP)
        assert "of a 6 GB graphics card at its peak" in [t[2] for t in canvas.texts]
    assert plan.facts["captions_refused"] == [] and plan.claims == {"front_first": True, "behind_at_once": True,
                                                                     "reading_pace": True}
    assert plan.facts["shown"] == ["light", "light-cpu"] and plan.facts["scenes"] == [s.title for s in plan.scenes]


def test_the_light_beats_background_work_is_cut_only_where_the_video_would_be_too_long(monkeypatch):
    """Background work too long for LIGHT_VIDEO_MOST_S: cut as much as it would run past, from the moment the stack
    is left to LIGHT_BEHIND_TAIL_S before the last page passed done, its seconds said; never less than
    LIGHT_BEHIND_SHOW_S shown after the page in front done."""
    cpu = pv.sample_light_source(take="light-cpu")
    long = pv.sample_light_source(behind=20000.0)
    try:
        plan = pv.light_plan(long, cpu)
        assert [p.kind for p in plan.parts] == ["sbs", "stack", "stack", "back"]
        assert plan.seconds + pv.FEATURES_END_S == pytest.approx(pv.LIGHT_VIDEO_MOST_S)
        cut = plan.facts["behind_cut_s"]
        a, b = plan.parts[1].shows[0], plan.parts[2].shows[0]
        assert b.start - (a.start + a.runs * 1000) == pytest.approx(cut * 1000)  # (the cut: between the two)
        behind = long.src.meta["light"]["behind_done_t"]
        assert b.start == pytest.approx(behind - pv.LIGHT_BEHIND_TAIL_S * 1000)
        assert plan.facts["behind_shown_s"] >= pv.LIGHT_BEHIND_SHOW_S
        assert plan.parts[2].footer == f"{cut:.1f} s later" and plan.parts[1].footer == ""
        assert plan.parts[2].from_u == pytest.approx(plan.parts[1].to_u)  # (no card at the cut: its seconds said)
        run = pv.FeatureRun(pv.features_of(["light"], only=True), None, extra={"light": long, "light-cpu": cpu})
        tail = " ".join(t[2] for t in run.beat_canvas(0, plan.parts[2].from_u + 0.5).texts)
        assert f"{cut:.1f} s later" in tail and pv.SAID["light_stack_follow"].text in tail
        stills = [name for _u, name in plan.stills()]
        assert stills == ["scene1", "sbs_turn", "sbs_gpu", "sbs_cpu", "sbs_cpu_done", "scene2", "paused", "following",
                          "passed_done", "back1"]
        # (a still shorter limit: the background work shown LIGHT_BEHIND_SHOW_S, its tail, no more)
        short = pv.sample_light_source(behind=15000.0)  # (under the limit: shown whole)
        try:
            plan = pv.light_plan(short, cpu)
            assert plan.facts["behind_cut_s"] == 0 and [p.kind for p in plan.parts] == ["sbs", "stack", "back"]
            assert plan.seconds + pv.FEATURES_END_S < pv.LIGHT_VIDEO_MOST_S
        finally:
            short.close()
        monkeypatch.setattr(pv, "LIGHT_VIDEO_MOST_S", 30.0)
        plan = pv.light_plan(long, cpu)
        assert plan.facts["behind_shown_s"] == pytest.approx(pv.LIGHT_BEHIND_SHOW_S)
        assert plan.parts[2].shows[0].runs == pytest.approx(pv.LIGHT_BEHIND_TAIL_S + pv.LIGHT_HOLD_S)
    finally:
        long.close()
        cpu.close()


def test_a_light_take_without_the_stack_is_refused_and_the_stacks_words_say_only_what_it_shows():
    old = pv.sample_light_source(stack=False)  # (a take made before the stack)
    try:
        with pytest.raises(SystemExit, match="record it again"):
            pv.light_plan(old)
    finally:
        old.close()
    note = pv.LightStack
    box = (0.0, 0.0, 10.0, 10.0)
    assert pv.light_stack_said(note(0, box, ("working", "waiting", "waiting"))) is pv.SAID["light_stack_wait"]
    assert pv.light_stack_said(note(0, box, ("working",), 3)) is None  # (none of them shown)
    assert pv.light_stack_said(note(0, box, ("working", "working"))) is None  # (the page in front not done)
    assert pv.light_stack_said(note(0, box, ("done", "working", "waiting"))) is pv.SAID["light_stack_follow"]
    # (the page in front done, the next step not begun yet: they still wait)
    assert pv.light_stack_said(note(0, box, ("done", "waiting", "waiting"))) is pv.SAID["light_stack_wait"]
    assert pv.light_stack_said(note(0, box, ("waiting", "waiting"))) is None  # (the page in front not at work)
    assert pv.light_stack_said(note(0, box, ("done", "done", "done"))) is pv.SAID["light_stack_done"]
    assert pv.light_stack_said(note(0, box, ("done", "done"), 2)) is pv.SAID["light_stack_wait"]  # (the pages not
    # shown are still to do, and the one at work is always shown: they wait)
    assert pv.light_stack_said(note(0, box, ("working", "done"))) is pv.SAID["light_stack_done"]  # (whatever the
    # page in front does)
    assert pv.light_stack_said(note(0, None, ())) is None and pv.light_stack_said(None) is None
    assert pv.light_stack_notes({"stack": [[5, [], [], 0], [1, [1, 2, 3, 4], ["working", "waiting"], 2]]}) == [
        note(1.0, (1.0, 2.0, 3.0, 4.0), ("working", "waiting"), 2), note(5.0, None, (), 0)]


# the bold faces `pv.font` takes on each system - Windows', macOS', Linux's (DejaVu Sans, the widest of them) - and
# Verdana's, about as wide as Linux's, which Windows and macOS have: each stands in for this system's face where this
# system has it, so that a run on any of them measures a face as wide as Linux's
SCENE_FACES = ("segoeuib.ttf", "arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "verdanab.ttf",
               "Verdana Bold.ttf")


def standing_in(monkeypatch, name: str) -> bool:
    """`pv.font` answering with the face *name* at every size (found as `pv.font` finds its own, in the system's font
    folders); False, and `pv.font` left as it was, where this system has no face of that name."""
    try:
        ImageFont.truetype(name, pv.LIGHT_SCENE_MIN_SIZE)
    except OSError:
        return False
    faces: dict[int, ImageFont.FreeTypeFont] = {}

    def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
        if size not in faces:
            faces[size] = ImageFont.truetype(name, size)
        return faces[size]

    monkeypatch.setattr(pv, "font", font)
    return True


def test_a_light_scenes_title_is_made_smaller_to_stay_in_one_line_by_one_rule_on_every_face(monkeypatch):
    """`light_scene_size`: LIGHT_SCENE_SIZE where the title fits one line across LIGHT_SCENE_W, else the largest size
    that does (never below LIGHT_SCENE_MIN_SIZE); the card draws it in one line at that size. Measured with the face
    this system has, then with each of SCENE_FACES standing in for it where this system has that face: the rule, not a
    width, is what holds everywhere, and every scene's title fits one line at the floor on each face, Linux's wider one
    too (ci/linux-69: scene 1's title took two lines there)."""
    def width(title, size):
        return pv.text_width(title, pv.font(size, bold=True))

    measured = []
    for name in (None, *SCENE_FACES):
        if name is not None and not standing_in(monkeypatch, name):
            continue
        measured.append(name or "this system's")
        for key in ("light_scene_cpu", "light_scene_fast", "light_scene_fast_plain", "light_scene_sbs",
                    "light_scene_sbs_plain"):
            title = pv.SAID[key].text
            size, lines = pv.light_scene_lines(title)
            assert lines == [title] and width(title, size) <= pv.LIGHT_SCENE_W, (key, measured[-1])
            assert size == pv.LIGHT_SCENE_SIZE or width(title, size + 1) > pv.LIGHT_SCENE_W  # (the largest that fits)
        long = "With a graphics card: turn the pages as fast as you like"
        size = pv.light_scene_size(long)
        if width(long, pv.LIGHT_SCENE_MIN_SIZE) <= pv.LIGHT_SCENE_W:  # (as on Windows' and macOS' faces)
            assert pv.LIGHT_SCENE_MIN_SIZE <= size < pv.LIGHT_SCENE_SIZE and pv.light_scene_lines(long)[1] == [long]
            assert width(long, size) <= pv.LIGHT_SCENE_W < width(long, size + 1)
        else:  # (as on Linux's: the floor, in two lines, where `light_problems` would say it does not fit)
            assert size == pv.LIGHT_SCENE_MIN_SIZE and len(pv.light_scene_lines(long)[1]) == 2
        c = pv.Canvas(pv.OPENING_SIZE, 1.0, (0.0, 0.0))
        pv.draw_light_scene(c, pv.LightScene(2, long, 0.0, "stack"), 1.0)
        size, lines = pv.light_scene_lines(long)
        assert [(t[2], t[3]) for t in c.texts] == [("2", 15 * 34 / 13), *((line, size) for line in lines)]  # (its
        # number, its title at that size: one line where the floor lets it)
        too_long = " ".join(["graphics"] * 30)  # (no size fits it in one line: the floor, wrapped)
        assert pv.light_scene_size(too_long) == pv.LIGHT_SCENE_MIN_SIZE and len(pv.light_scene_lines(too_long)[1]) > 1


def test_the_light_stacks_notes_are_moved_to_the_moments_the_screen_showed_them():
    """`light_stack_shown`: a note whose plate moved takes effect at the first copy whose pixels show the moved edge
    (`plate_edge`: the viewer's ground outside, the plate's grey inside); the notes of states alone are moved by the
    same number of copies (their median); the inset's plate stays within the copy (`light_plate`)."""
    ground, plate, text = (43, 43, 43), (36, 36, 36), (230, 230, 230)
    up, down = (40.0, 30.0, 220.0, 90.0), (40.0, 50.0, 220.0, 110.0)  # (the status above took a line more: down)

    def frame(box: tuple[float, ...], words: bool = True) -> Image.Image:
        image = Image.new("RGB", (232, 160), ground)
        d = ImageDraw.Draw(image)
        d.rounded_rectangle((40, 4, 219, box[1] - 5), radius=5, fill=plate)  # (the status's plate above)
        d.rounded_rectangle(tuple(int(v) - (1 if i > 1 else 0) for i, v in enumerate(box)), radius=5, fill=plate)
        if words:
            d.text((50, box[3] - 20), "2 paused", fill=text)
        return image

    names = ["a", "b", "c", "d", "e", "f"]
    shows = [up, up, up, down, down, down]  # (the screen: the plate moved at the fourth copy, ...)
    images = {n: frame(b) for n, b in zip(names, shows)}
    src = SimpleNamespace(frames=[(100.0 * i, n) for i, n in enumerate(names)])
    src.frame_times = [t for t, _ in src.frames]
    clips = SimpleNamespace(src=src, picture=lambda n: images[n], size=(232, 160))
    notes = [pv.LightStack(0.0, up, ("working", "waiting")), pv.LightStack(100.0, up, ("done", "waiting")),
             pv.LightStack(200.0, down, ("done", "waiting")),  # (... noted with the third: a copy early)
             pv.LightStack(400.0, down, ("done", "working"))]
    assert pv.plate_edge(images["d"], down, "top") and not pv.plate_edge(images["c"], down, "top")
    assert pv.plate_edge(images["c"], up, "top") and pv.plate_edge(images["d"], down, "bottom")
    shown, facts = pv.light_stack_shown(notes, clips)
    assert facts == {"lags": [1], "lag": 1, "unseen": 0}
    assert [n.t for n in shown] == [100.0, 200.0, 300.0, 500.0]  # (each a copy later: the moved one by its edge)
    assert [n.states for n in shown] == [n.states for n in notes] and shown[2].box == down
    # never found: left by the others' median (none: not moved)
    alone, facts = pv.light_stack_shown([notes[0], pv.LightStack(200.0, (40.0, 70.0, 220.0, 130.0), ("done",))],
                                        clips)
    assert facts == {"lags": [], "lag": 0, "unseen": 1} and [n.t for n in alone] == [0.0, 200.0]
    assert pv.light_plate((1272, 247, 1460, 353), (1452, 876)) == (1272, 247, 1452, 353)  # (the copy's edge)


def test_the_light_recorder_notes_the_stack_the_right_pane_shows():
    """`stack_now`: the stack's plate box on the screen from the right pane's picture and where the pane shows, its
    cards' states from the row the picture was made of; none without a stack or a pane shown."""
    from taslation import panes as pn

    row = pn.Row("", "", kind="stack", cards=(pn.Card(None, "working", front=True), pn.Card(None, "waiting")))
    picture = SimpleNamespace(stack=(4, 10, 204, 120))
    app = SimpleNamespace(_see_pane_memo={"right": (((), (pn.Row("", "x", kind="text"), row), ()), picture, None)},
                          _see_right_used="right")
    over = SimpleNamespace(pane_shown=lambda side: (1000, 200, 1240, 700) if side == "right" else None)
    assert pv.stack_now(app, over) == ((1004, 210, 1204, 320), ["working", "waiting"], 0)  # (no page left out)
    picture.stack = None  # (nothing behind: no stack)
    assert pv.stack_now(app, over) == (None, [], 0)
    assert pv.stack_now(None, over) == (None, [], 0)


def test_the_light_beat_refuses_a_caption_its_take_does_not_bear_out():
    """A page in front slower than the single turn, and turns back not lettered at once: plain words instead of the
    captions and of the fast scene's title, and the report says which were refused."""
    clips = pv.sample_light_source(front=(2000.0, 9000.0), back_ms=4000.0)
    try:
        run = pv.FeatureRun(pv.features_of(["light"], only=True), None, extra={"light": clips})
        plan = run.light["light"]
        assert plan.claims == {"front_first": False, "behind_at_once": False, "reading_pace": True}
        assert plan.facts["captions_refused"] == ["front_first", "behind_at_once"]
        assert [p.caption for p in plan.parts] == ["Turning fast", "Turning back", "Turning back"]
        assert [(s.number, s.title) for s in plan.scenes] == [(1, "With a graphics card: turning fast")]
        shown = " ".join(t[2] for p in plan.parts for t in run.beat_canvas(0, p.to_u - 0.05).texts)
        shown += " ".join(t[2] for s in plan.scenes for t in run.beat_canvas(0, (s.from_u + s.to_u) / 2).texts)
        assert "comes first" not in shown and "in the background" not in shown and "as you like" not in shown
        # (the notes say so too: what the take's figures bear out, kept with them)
        assert clips.src.meta["light"]["claims"] == plan.claims
        assert pv.SAID["light_part_fast_plain"].text in " ".join(
            t[2] for t in run.beat_canvas(0, plan.parts[0].from_u + 0.3).texts)  # (the caption: no stack yet)
        # (with the GPU's take alone: its column alone on the card, its fast turns and both turns back, the card
        # memory the card's: none under the window)
        assert [c["name"] for c in plan.card["columns"]] == ["With a graphics card"]
        assert plan.card_s == pv.LIGHT_CARD_S and plan.memory_line() is None and plan.gpu_slot == pv.LIGHT_SLOT
    finally:
        clips.close()


def test_the_light_beat_from_the_processors_take_alone_is_its_card_and_its_scene(tmp_path):
    clips = pv.sample_light_source(take="light-cpu")
    try:
        run = pv.FeatureRun(pv.features_of(["light"], only=True), None, extra={"light-cpu": clips})
        plan = run.light["light"]
        assert [(p.kind, p.caption, [s.take for s in p.shows]) for p in plan.parts] == [
            ("cpu", "Processor alone", ["light-cpu"])]
        assert [(s.number, s.title) for s in plan.scenes] == [(1, "No graphics card needed")]
        show = plan.parts[0].shows[0]
        assert plan.seconds == pytest.approx(pv.LIGHT_CARD_S + pv.LIGHT_SCENE_S + show.runs + pv.LIGHT_END_S)
        assert show.start + show.runs * 1000 == pytest.approx(show.turns[0].done_t + pv.LIGHT_HOLD_S * 1000)
        card = [t[2] for t in run.beat_canvas(0, 1.5).texts]
        assert "Processor alone" in card and "With a graphics card" not in card and not any("GB" in t for t in card)
        assert "2.6 s" in card and "17.4 s" in card and pv.SAID["light_note_cpu"].text in card
        done = [t[2] for t in run.beat_canvas(0, plan.parts[0].to_u - 0.05).texts]
        assert "Two pages: 17.4 s" in done and "17.4 s" in done and "Processor alone" in done
        for u in (0.0, pv.LIGHT_CARD_S - 0.01):  # (the card from the beat's first frame, still)
            assert run.beat_image(0, u).tobytes() == run.beat_image(0, 1.5).tobytes()
        alone = pv.light_card_image({"light-cpu": light_takes()["light-cpu"]}, made_up=True)
        framed = run.frame(int(round(1.5 * run.fps)))
        assert alone.size == framed.size and alone.tobytes() == framed.tobytes()  # (the video's own frame)
    finally:
        clips.close()
    report = pv.features_command(pv.parse(["features", "--sample", "--only", "--with", "light-cpu", "--out",
                                           str(tmp_path / "v.mp4"), "--stills", str(tmp_path / "s"),
                                           "--stills-only"]))
    assert [Path(p).name for p in report["stills"]] == ["light_card.png", "beat_1_light_scene1.png",
                                                        "beat_1_light_processor.png", "beat_1_light.png",
                                                        "end_card.png"]
    take = report["light_take"]
    assert [c["take"] for c in take["card"]["columns"]] == ["light-cpu"] and take["runs_on"]["light-cpu"] == {
        "readers": "cpu", "translator": "cpu", "page_models": "cpu"}
    assert take["scenes"] == ["No graphics card needed"]


def test_the_light_beat_is_rendered_alone_with_its_stills_and_its_figures(tmp_path, monkeypatch):
    args = pv.parse(["features", "--sample", "--only", "--with", "light", "--with", "light-cpu", "--out",
                     str(tmp_path / "v.mp4"), "--stills", str(tmp_path / "s"), "--stills-only"])
    report = pv.features_command(args)
    names = [Path(p).name for p in report["stills"]]
    assert names == ["beat_1_light_scene1.png", "beat_1_light_sbs_turn.png", "beat_1_light_sbs_gpu.png",
                     "beat_1_light_sbs_cpu.png", "beat_1_light_sbs_cpu_done.png", "beat_1_light_scene2.png",
                     "beat_1_light_paused.png", "beat_1_light_following.png", "beat_1_light_passed_done.png",
                     "beat_1_light_back1.png", "beat_1_light.png", "end_card.png"]  # (no card: scene 1 first)
    assert all(Image.open(p).size == pv.OPENING_SIZE for p in report["stills"])
    take = report["light_take"]
    assert take["figures"]["light"]["single"]["done_s"] == 4.9
    assert take["figures"]["light-cpu"]["single"]["done_s"] == 17.4
    assert take["claims"] == {"front_first": True, "behind_at_once": True, "reading_pace": True}
    assert take["captions_refused"] == [] and take["card_s"] == 0.0
    assert take["side_by_side"]["seconds"] == pytest.approx(17.4 - take["side_by_side"]["lead_s"] + pv.LIGHT_SBS_READ_S,
                                                           abs=0.01)
    assert take["memory"]["light"]["peak_mib"] == 3170 and take["made_up"] and 40 < take["beat_s"] < 44
    assert take["behind_cut_s"] == 0 and take["behind_shown_s"] == 9.05 and take["stack_notes"] == 6
    pv.intro_tool().check_no_text(take)  # (numbers and ids: no card's name, no page's text)
    made = []

    def written(video, out, bitrate=pv.FEATURES_BITRATE, profile="baseline"):
        made.append(video)
        return {"result": {"path": str(out)}}

    monkeypatch.setattr(pv, "write_features", written)
    pv.features_command(pv.parse(["features", "--sample", "--only", "--with", "light", "--with", "light-cpu",
                                  "--out", str(tmp_path / "v.mp4")]))
    (video,) = made
    assert video.opening is None and [f.id for f in video.run.features] == ["light"]  # (one beat for both takes)
    assert video.seconds == pytest.approx(take["beat_s"] + pv.FEATURES_END_S, abs=0.05)  # (the take's own length)
    assert 44 < video.seconds <= pv.LIGHT_VIDEO_MOST_S  # (the processor's turn whole beside the GPU's: about 20 s
    # of it; the background work shown whole, two scene cards, one turn back)
    with pytest.raises(SystemExit, match="RECORDING"):  # (the beat's own recording, named)
        pv.features_command(pv.parse(["features", "--only", "--with", "light", "--out", str(tmp_path / "v.mp4")]))


def test_the_light_card_is_drawn_alone_from_notes_with_no_window(tmp_path, capsys, monkeypatch):
    """`light-card`: the card alone into a PNG from the made-up takes, from the takes' printed notes or from their
    recordings' notes - no window, no model, no page."""
    takes = light_takes()
    assert pv.main(["light-card", "--sample", "--out", str(tmp_path / "a.png")]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["made_up"] and got["memory"] == {"peak_gb": 3.1, "card_gb": 6}
    assert Path(got["card"]) == tmp_path / "a.png"
    assert [c["name"] for c in got["columns"]] == ["With a graphics card", "Processor alone"]
    sample = pv.light_card_image(takes, made_up=True)
    assert Image.open(tmp_path / "a.png").tobytes() == sample.tobytes()
    # a take as features-record printed it (here the processor's: its column alone, no card memory)
    cpu = {**takes["light-cpu"], "made_up": 0}
    (tmp_path / "cpu.json").write_text(json.dumps({"light-cpu_take": cpu}), encoding="utf-8")
    assert pv.main(["light-card", "--notes", f"light-cpu={tmp_path / 'cpu.json'}", "--out",
                    str(tmp_path / "b.png")]) == 0
    got = json.loads(capsys.readouterr().out)
    assert not got["made_up"] and got["memory"] is None and [c["name"] for c in got["columns"]] == ["Processor alone"]
    assert Image.open(tmp_path / "b.png").size == pv.OPENING_SIZE
    # a GPU take's recording (its notes; its pictures not read), with the processor's printed notes beside it
    zipped = tmp_path / "LIGHT.zip"
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr("meta.json", json.dumps({"light": {**takes["light"], "made_up": 0}}))
    opened = []

    class Source:
        def __init__(self, path):
            opened.append(Path(path))
            self.meta = json.loads(zipfile.ZipFile(path).read("meta.json"))

        def close(self):
            opened.append("closed")

    monkeypatch.setattr(pv.intro_tool(), "ZipSource", Source)
    assert pv.main(["light-card", "--with", f"light={zipped}", "--notes", f"light-cpu={tmp_path / 'cpu.json'}",
                    "--out", str(tmp_path / "c.png")]) == 0
    got = json.loads(capsys.readouterr().out)
    assert opened == [zipped, "closed"] and not got["made_up"] and got["memory"]["card_gb"] == 6
    assert [c["take"] for c in got["columns"]] == ["light", "light-cpu"]
    assert Image.open(tmp_path / "c.png").tobytes() != sample.tobytes()  # (not made up: the line as the takes ran)
    for bad in ([], ["--sample", "--notes", f"light-cpu={tmp_path / 'cpu.json'}"]):
        with pytest.raises(SystemExit, match="--sample, or the takes"):
            pv.light_card_command(pv.parse(["light-card", "--out", str(tmp_path / "d.png"), *bad]))
    with pytest.raises(SystemExit, match="PNG"):
        pv.light_card_command(pv.parse(["light-card", "--sample", "--out", str(tmp_path / "d.jpg")]))
    with pytest.raises(SystemExit, match="light=PATH or light-cpu=PATH"):
        pv.light_card_command(pv.parse(["light-card", "--notes", f"gpu={tmp_path / 'cpu.json'}", "--out",
                                        str(tmp_path / "d.png")]))
    with pytest.raises(SystemExit, match="holds 'light-cpu'"):  # (the processor's notes named as the GPU's)
        pv.light_card_command(pv.parse(["light-card", "--notes", f"light={tmp_path / 'cpu.json'}", "--out",
                                        str(tmp_path / "d.png")]))
    (tmp_path / "none.json").write_text(json.dumps({"take": "light", "turns": []}), encoding="utf-8")
    with pytest.raises(SystemExit, match="no single turn lettered"):
        pv.light_card_command(pv.parse(["light-card", "--notes", f"light={tmp_path / 'none.json'}", "--out",
                                        str(tmp_path / "e.png")]))


def test_the_light_takes_card_memory_is_its_own_processes_at_once():
    samples = [(9.0, {10: ("python", 9000, 0)}),  # (before the first turn: not counted)
               (10.5, {10: ("python", 1500, 10), 20: ("llama-server", 1600, 0), 30: ("browser", 700, 0)}),
               (11.5, {10: ("python", 1580, 10), 20: ("llama-server", 1590, 0), 40: ("desktop", 300, 0)}),
               (12.5, {10: ("python", 1400, 10), 20: ("llama-server", 1650, 0)}),
               (30.0, {10: ("python", 9000, 0)})]  # (after the last page: not counted)
    got = pv.light_memory(samples, 10, {20}, 10.0, 20.0, 6144)
    assert got == {"card_mib": 6144, "peak_mib": 3170, "python_mib": 1580, "engine_mib": 1650, "samples": 3,
                   "engines": 1}  # (the most at once, never the browser's, the desktop's or another's)
    none = {"peak_mib": None, "python_mib": None, "engine_mib": None}
    assert {k: v for k, v in pv.light_memory(samples, 10, {20}, 10.0, 20.0, None).items() if k in none} == none
    assert pv.light_memory([], 10, {20}, 10.0, 20.0, 6144)["peak_mib"] is None  # (no sample: nothing said)
    assert pv.light_memory(samples, 99, set(), 10.0, 20.0, 6144)["peak_mib"] is None  # (none of ours on the card)
    assert pv.ran_on_of({"readers": "cpu", "translator": "cpu", "page_models": "gpu"}) == "gpu"
    assert pv.ran_on_of({"readers": "cpu", "translator": "cpu", "page_models": "cpu"}) == "cpu"
    assert pv.ran_on_of({"readers": "", "translator": "", "page_models": ""}) == ""


def test_the_pages_turned_past_are_done_by_the_right_panes_counts():
    assert not pv.light_drained([], 0.0, 99999.0)  # (nothing sampled yet)
    assert not pv.light_drained([[0.0, 2, 20]], 0.0, 99999.0)  # (pages still counted)
    assert pv.light_drained([[0.0, 2, 20], [500.0, 1, 6], [900.0, 0, 0]], 0.0, 1000.0)  # (counted, then none)
    assert not pv.light_drained([[0.0, 0, 0]], 0.0, pv.LIGHT_NONE_MS - 1)  # (none counted yet: they may come)
    assert pv.light_drained([[0.0, 0, 0]], 0.0, pv.LIGHT_NONE_MS)  # (none came: none went behind)


def test_the_light_takes_notes_are_timed_as_the_readmes_figures(monkeypatch):
    """`light_meta`: standin_e2e's turn rows (from the stand-in's sharp frame of each turn: the window's own display
    records), each turn's role, the regions counted, the right pane's counts, the card's memory from the single turn
    to a second after the last page done, and what the figures bear out."""
    whys = ["next", "next", "next", "next", "previous", "previous"]

    def turns_of(events, offset, end):
        return [{"why": "start", "soft_t": 5000.0, "sharp_t": 5000.0, "screen": (2, True)},
                *[{"why": why, "soft_t": 10000.0 * k - 100, "sharp_t": None if k == 2 else 10000.0 * k,
                   "screen": (2 + 2 * k, True)} for k, why in enumerate(whys, start=1)]]

    def turn_rows(turns, notes, end):
        assert [t["why"] for t in turns] == whys and notes == "notes"
        return [{"first_lettered_ms": first, "finished_ms": done}
                for first, done in ((700, 4900), (720, 3000), (740, None), (760, 5100), (180, 1500), (170, 1400))]

    monkeypatch.setattr(standin_e2e, "turns_of", turns_of)
    monkeypatch.setattr(standin_e2e, "turn_rows", turn_rows)
    closed = []
    sample = (10.5, {pv.os.getpid(): ("python", 1500, 0), 77: ("llama-server", 1600, 0)})
    watch = SimpleNamespace(samples=lambda: [sample], close=lambda: closed.append(1))
    notes = pv.Notes()
    placed = {"readers": "gpu", "translator": "gpu", "page_models": "gpu"}
    notes.extra["light"] = {"take": "light", "regions": {"single": 15, "front": 17, "back_1": 13, "back_2": 16},
                            "backlog": [[100.0, 0, 0], [40300.0, 2, 26], [52000.0, 0, 0]], "runs_on": placed}
    for name, t in (("single_asked", 9950.0), ("single_done", 15000.0), ("front_done", 45200.0),
                    ("behind_done", 52100.0), ("back_1_done", 51600.0), ("back_2_done", 61500.0)):
        notes.beat("light", name, t)
    director = SimpleNamespace(events=[{"recv": 105.0, "t": 100.0}], notes="notes")
    holder = {"director": director, "watch": (6144, watch), "engines": {77}}
    meta = pv.light_meta(notes, holder)["light"]
    assert [(t["role"], t["regions"]) for t in meta["turns"]] == [
        ("single", 15), ("fast", 0), ("fast", 0), ("front", 17), ("back", 13), ("back", 16)]
    assert meta["turns"][0] == {"k": 1, "role": "single", "turn_t": 10000.0, "first_ms": 700, "done_ms": 4900,
                                "first_t": 10700.0, "done_t": 14900.0, "regions": 15, "spread": 1, "screen": [4, 1]}
    assert meta["turns"][1]["turn_t"] == 19900.0  # (no sharp frame noted: from its draw)
    assert all(t["done_ms"] is None for t in meta["turns"][1:3])  # (turned past: never a page done of its own)
    assert (meta["front_done_t"], meta["behind_done_t"]) == (45200.0, 52100.0) and len(meta["backlog"]) == 3
    assert meta["memory"] == {"card_mib": 6144, "peak_mib": 3100, "python_mib": 1500, "engine_mib": 1600,
                              "samples": 1, "engines": 1}
    assert (meta["take"], meta["ran_on"]) == ("light", "gpu") and closed == [1] and "watch" not in holder
    assert meta["claims"] == {"front_first": True, "behind_at_once": True, "reading_pace": True}
    assert holder["light"] is meta
    pv.intro_tool().check_no_text({**notes.meta(), "light": meta})  # (numbers and ids only)
    printed = pv.light_take(meta)
    assert printed["figures"]["single"]["done_s"] == 4.9 and printed["figures"]["behind_s"] == 6.9
    # the processor's take: its one turn, no card read, nothing sampled
    whys[:] = ["next"]
    monkeypatch.setattr(standin_e2e, "turn_rows", lambda turns, notes, end: [{"first_lettered_ms": 2600,
                                                                              "finished_ms": 17400}])
    cpu = pv.Notes()
    cpu.extra["light"] = {"take": "light-cpu", "regions": {"single": 15},
                          "runs_on": {"readers": "cpu", "translator": "cpu", "page_models": "cpu"}}
    meta = pv.light_meta(cpu, {"director": director, "watch": None})["light"]
    assert [t["role"] for t in meta["turns"]] == ["single"] and meta["take"] == "light-cpu"
    assert meta["memory"]["peak_mib"] is None and meta["memory"]["card_mib"] is None and meta["ran_on"] == "cpu"
    assert meta["claims"] == {"front_first": None, "behind_at_once": None, "reading_pace": None}
    assert pv.light_meta(pv.Notes(), {})["light"]["turns"] == []  # (no run: nothing timed)


def test_the_light_takes_turn_their_screens_and_fail_with_a_line_saying_which(monkeypatch):
    from taslation import panes as pn

    iv = pv.intro_tool()
    state = {"serial": 1, "done": True}

    class Told:  # (the right pane's counts of the pages turned past, as the take samples them)
        def __init__(self):
            self.left, self.now = [], (0, 0)

        @property
        def pages(self):
            if self.left:
                self.now = self.left.pop(0)
            return self.now[0]

        @property
        def lines(self):
            return self.now[1]

    told = Told()
    app = SimpleNamespace(last_result=None, _side=SimpleNamespace(model=SimpleNamespace(backlog=told)),
                          _see_pane_memo={}, _see_right_used="right")
    director = SimpleNamespace(events=[], app=app, notes=None)
    released = []
    over = SimpleNamespace(pane_shown=lambda side: (1000, 200, 1240, 700) if side == "right" else None)
    row = pn.Row("", "2 paused", kind="stack", cards=(pn.Card(None, "working", front=True), pn.Card(None, "waiting")))
    plate = {"stack": (4, 10, 204, 120)}  # (the stack's plate in the right pane's picture)

    def release(d, k):
        released.append(k)
        draws = {1: ["next"], 2: ["next"] * 3, 3: ["previous"], 4: ["previous"]}[k]
        d.events += [{"ev": "draw", "why": why, "recv": float(len(d.events))} for why in draws]
        if k == 2:
            told.left = [(2, 26), (2, 26), (1, 8), (0, 0)]
            d.app._see_pane_memo["right"] = (((), (row,), ()), SimpleNamespace(stack=plate["stack"]), None)
        for _picture in range(2):  # (pictures kept, the stack noted with them where it changed)
            run.keep(1000.0 * k, None, None, (100, 50, 900, 600), over, 0.0)
        state["serial"] += 1
        if state["done"]:
            d.app.last_result = object()

    placed = {"readers": "gpu", "translator": "gpu", "page_models": "gpu"}
    monkeypatch.setattr(iv, "release_hold", release)
    monkeypatch.setattr(iv, "final_set", lambda o: SimpleNamespace(serial=state["serial"] - 1))
    monkeypatch.setattr(iv, "page_done", lambda d, o, before: state["done"])
    monkeypatch.setattr(iv, "crop_of", lambda d: 30)
    monkeypatch.setattr(pv, "light_watch", lambda: None)
    monkeypatch.setattr(pv, "own_engines", lambda: {77})
    monkeypatch.setattr(pv, "placement_of", lambda app: dict(placed))

    class Stage(pv.Stage):
        def __init__(self, director, run, notes):
            self.iv, self.director, self.run, self.notes, self.app = iv, director, run, notes, director.app

        def first_page(self, limit=None):
            assert limit == pv.DRAWN_FIRST_S  # (a slow computer's first screen: the drawn beat's limit)
            yield 0.0

        def over(self):
            return over

        def regions(self):
            return [1, 2, 3]

    monkeypatch.setattr(pv, "Stage", Stage)
    run = SimpleNamespace(on=SimpleNamespace(set=lambda: None, clear=lambda: None), crop_top=0,
                          begin=lambda s: None, end=lambda s: None, keep=lambda *a: None)
    notes, holder = pv.Notes(), {}
    for _wait in pv.light_program(notes, holder, "light")(director, run):
        pass
    assert released == [1, 2, 3, 4]  # (the single turn, the three fast ones at once, two back)
    assert set(notes.beats["light"]) == {"single_asked", "single_done", "front_asked", "front_done", "behind_done",
                                         "back_1_asked", "back_1_done", "back_2_asked", "back_2_done"}
    take = notes.extra["light"]
    assert take["regions"] == {"single": 3, "front": 3, "back_1": 3, "back_2": 3} and take["take"] == "light"
    assert [row[1:] for row in take["backlog"]] == [[0, 0], [2, 26], [1, 8], [0, 0]]  # (sampled until done)
    assert take["runs_on"] == placed and holder["engines"] == {77} and run.crop_top == 30
    # (the right pane's stack with the pictures: none before the fast turns, then its box in the copy's pixels and
    # its cards' states, noted once while it stays the same)
    assert take["stack"] == [[1000.0, [], [], 0], [2000.0, [904.0, 160.0, 1104.0, 270.0], ["working", "waiting"], 0]]
    pv.intro_tool().check_no_text(take)
    # the processor's take: the one turn, and only where nothing was placed on the GPU
    placed.update(readers="cpu", translator="cpu", page_models="cpu")
    released.clear()
    notes = pv.Notes()
    for _wait in pv.light_program(notes, {}, "light-cpu")(director, run):
        pass
    assert released == [1] and set(notes.beats["light"]) == {"single_asked", "single_done"}
    assert notes.extra["light"]["take"] == "light-cpu" and "stack" not in notes.extra["light"]
    placed["page_models"] = "gpu"
    with pytest.raises(iv.SceneFailed, match="placed work on the GPU"):
        for _wait in pv.light_program(pv.Notes(), {}, "light-cpu")(director, run):
            pass
    # a GPU take whose right pane showed no stack is no take: it fails, saying so
    app._see_pane_memo.clear()
    plate["stack"] = None
    with pytest.raises(iv.SceneFailed, match="showed no stack of the pages in play"):
        for _wait in pv.light_program(pv.Notes(), {}, "light")(director, run):
            pass
    # a screen not lettered within the limit: the take fails, saying which (LIGHT_PAGE_S, made short here)
    monkeypatch.setattr(pv, "LIGHT_PAGE_S", 0.05)
    state["done"] = False
    notes = pv.Notes()
    with pytest.raises(iv.SceneFailed, match=r"timed out: single turn: its screen lettered within 0.05 s"):
        for _wait in pv.light_program(notes, {}, "light")(director, run):
            pass
    assert notes.extra["light"]["runs_on"] == placed  # (noted all the same)


def test_the_light_recorder_on_the_command_line(tmp_path, capsys, monkeypatch):
    iv = pv.intro_tool()
    args = pv.parse(["features-record", "--out", str(tmp_path / "l.zip"), "--beat", "light"])
    assert pv.recorder_page(args) == (pv.LIGHT_SERIES, pv.LIGHT_FIRST) == (1, 2) and args.standin_size == "1500x900"
    cpu_args = pv.parse(["features-record", "--out", str(tmp_path / "c.zip"), "--beat", "light-cpu"])
    assert pv.recorder_page(cpu_args) == (1, 2)  # (the same screens: the card's columns of the same page turn)
    # --dry: the pages, the steps and the video's moments, printed; no window, no recording
    assert pv.main(["features-record", "--out", str(tmp_path / "l.zip"), "--beat", "light", "--dry"]) == 0
    dry = json.loads(capsys.readouterr().out)
    assert (dry["beat"], dry["series"], dry["first"], dry["settings"], dry["environment"], dry["mode"]) == (
        "light", 1, 2, [], {}, "Reader mode")
    # (the screens of the published videos: the feature run's 4-5, the background beat's 6-7, 8-9 and 10-11)
    assert (dry["start_screen"], dry["single"], dry["fast"], dry["front"], dry["back"]) == (
        [2, 3], [4, 5], [[6, 7], [8, 9], [10, 11]], [10, 11], [[8, 9], [6, 7]])
    assert dry["script"] == list(pv.LIGHT_SCRIPT)
    assert [s["step"] for s in dry["steps"]] == [s for s, _does in pv.LIGHT_STEPS]
    assert [v["moment"] for v in dry["video"]] == ["card", "scene card", "fast", "behind", "back 1", "back 2", "end"]
    assert [v["title"] for v in dry["video"] if v["moment"] == "scene card"] == [
        "With a graphics card: turn as fast as you like"]
    assert dry["video"][2]["words"] == [pv.SAID[k].text for k in ("light_stack_wait", "light_stack_follow",
                                                                   "light_stack_done")]
    assert "55 s" in dry["video"][3]["cut"] and dry["video"][3]["speed"] == "real time"
    assert dry["video"][0]["seconds"] == pv.LIGHT_CARD_S == 3.0 and dry["video"][-1]["seconds"] == pv.LIGHT_END_S
    both = dry["with_both_takes"]  # (with the processor's take beside it: no card, the two single turns side by side)
    assert both["scene_1"] == pv.SAID["light_scene_sbs"].text and both["turns_back"] == 1
    assert both["sides"] == ["With a graphics card", "Processor alone"] and "never cut" in both["speed"]
    assert all(v["speed"].startswith("real time") for v in dry["video"] if "pages" in v)
    assert dry["page_limit_s"] == pv.LIGHT_PAGE_S and dry["end_card_s"] == pv.FEATURES_END_S
    assert pv.main(["features-record", "--out", str(tmp_path / "c.zip"), "--beat", "light-cpu", "--dry"]) == 0
    dry = json.loads(capsys.readouterr().out)
    assert dry["settings"] == ["ocr_runs_on=cpu", "translator_device=cpu"] == list(pv.LIGHT_CPU_SETTINGS)
    assert dry["environment"] == {"CUDA_VISIBLE_DEVICES": "-1"} and dry["script"] == list(pv.LIGHT_CPU_SCRIPT)
    assert [s["step"] for s in dry["steps"]] == [s for s, _does in pv.LIGHT_CPU_STEPS] and dry["single"] == [4, 5]
    assert [v["moment"] for v in dry["video"]] == ["card", "scene card", "processor", "end"]
    assert dry["video"][1]["title"] == "No graphics card needed" and dry["video"][2]["label"] == "Processor alone"
    assert dry["video"][2]["pages"] == [4, 5] and "never cut" in dry["video"][2]["speed"]
    assert not (tmp_path / "l.zip").exists() and not (tmp_path / "c.zip").exists()
    pv.main(["features-record", "--out", str(tmp_path / "l.zip"), "--beat", "light", "--dry", "--standin-size",
             "860x1000", "--first", "16"])
    dry = json.loads(capsys.readouterr().out)  # (single pages: a window taller than wide)
    assert (dry["start_screen"], dry["single"], dry["fast"], dry["back"]) == (
        [16], [17], [[18], [19], [20]], [[19], [18]])
    # the right pane at the stand-in's size, estimated from the takes at 1500x900: its width and height, and the
    # column's pages in it - a taller window alone makes the spread wider and the pane narrower
    for size, wide, high in (("1500x900", 188, 573), ("1500x1000", 117, 646), ("1720x1000", 200, 646)):
        for beat in ("light", "light-cpu"):
            assert pv.main(["features-record", "--out", str(tmp_path / "l.zip"), "--beat", beat, "--dry",
                            "--standin-size", size]) == 0
            pane = json.loads(capsys.readouterr().out)["right_pane"]
            assert (pane["width_px"], pane["height_px"]) == (wide, high), (size, beat)
    assert "too narrow" in pv.light_pane("1500x1000")["column"]
    said = pv.light_pane("1720x1000")["column"]  # (the state and the pages left above the column, the book's pages
    assert said.startswith("the page on show and ") and "scrolling for the rest" in said  # under it: it scrolls)
    assert pv.light_pane("1720x1000")["picture_px"][1] == pn.FLOOR_H
    with pytest.raises(SystemExit):  # (--turns is gone: the take's turns are its script's)
        pv.parse(["features-record", "--out", str(tmp_path / "l.zip"), "--beat", "light", "--turns", "2"])
    capsys.readouterr()
    with pytest.raises(SystemExit, match="compare, light, light-cpu"):
        pv.features_record(pv.parse(["features-record", "--out", str(tmp_path / "b.zip"), "--beat", "nothing"]))
    # the takes: Reader mode, the GPU's with the session's default settings, the processor's with the program's own
    # settings and the card hidden from it while it runs; a failure said in a line of its own
    taken = {}

    def record(intro, plan):
        taken.update(intro=intro, plan=plan, cuda=pv.os.environ.get("CUDA_VISIBLE_DEVICES"))
        plan.report["failed"] = "timed out: single turn: its screen lettered within 300 s"
        plan.meta()
        return 1

    monkeypatch.setattr(iv, "record", record)
    monkeypatch.setattr(pv, "light_meta", lambda notes, holder: holder.setdefault("light", {"turns": []}) and {})
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    assert pv.features_record(args) == 1
    plan = taken["plan"]
    assert (plan.scenes, plan.script, plan.editing, plan.chooser, plan.settings) == (
        ("light",), pv.LIGHT_SCRIPT, False, False, ()) and taken["cuda"] == "0"
    parsed = standin_e2e.parse(iv.e2e_argv(taken["intro"], tmp_path / "work", plan))
    assert (parsed.series, parsed.first, parsed.standin_size) == (1, 2, "1500x900") and not parsed.set
    out, err = capsys.readouterr()
    assert json.loads(out) == {"light_take": {"turns": []}}
    assert err.strip() == "the light take failed: timed out: single turn: its screen lettered within 300 s"
    monkeypatch.delitem(sys.modules, "torch", raising=False)  # (as in a process of its own)
    assert pv.features_record(cpu_args) == 1
    plan = taken["plan"]
    assert (plan.script, plan.settings) == (pv.LIGHT_CPU_SCRIPT, pv.LIGHT_CPU_SETTINGS)
    assert taken["cuda"] == "-1" and pv.os.environ["CUDA_VISIBLE_DEVICES"] == "0"  # (hidden while it ran, then back)
    parsed = standin_e2e.parse(iv.e2e_argv(taken["intro"], tmp_path / "work", plan))
    assert list(parsed.set) == ["ocr_runs_on=cpu", "translator_device=cpu"]
    out, err = capsys.readouterr()
    assert json.loads(out) == {"light-cpu_take": {"turns": []}}
    assert err.strip().startswith("the light-cpu take failed")
    monkeypatch.setitem(sys.modules, "torch", object())
    with pytest.raises(SystemExit, match="process of its own"):  # (torch loaded already: its CUDA saw the card)
        pv.features_record(cpu_args)
    assert pv.os.environ["CUDA_VISIBLE_DEVICES"] == "0"


# ---------------------------------------------------------------------------------------------------- the erase beat
ERASE_SENTENCE =("Lettering is erased in two ways (a white bubble is filled with the colour of its paper; under "
                  "lettering on the drawing, the inpainting model LaMa fills the drawing in).")


def test_the_erase_beats_texts_follow_the_readmes_sentence_word_for_word():
    beat = pv.ERASE_BEAT
    assert pv.ERASE_README == ERASE_SENTENCE and ERASE_SENTENCE in documents()[pv.README]
    assert [t.kind for t in beat.tiles] == list(pv.ERASE_STATES) == ["viewer", "erased", "lettered"]
    assert [beat.headline.text, beat.sub.text, *(t.label.text for t in beat.tiles)] == [
        "Lettering erased, the drawing filled in",
        "Under lettering on the drawing, the inpainting model LaMa fills the drawing in.",
        "The page as your viewer shows it", "The lettering erased, the drawing filled in by LaMa",
        "The translation lettered on it"]
    for said in (beat.headline, beat.tiles[1].label):  # (the README's sentence of the erase, whole)
        assert [(c.doc, c.quote) for c in said.follows] == [(pv.README, ERASE_SENTENCE)] and not said.own
    (cite,) = beat.sub.follows
    assert cite.doc == pv.README and cite.quote in ERASE_SENTENCE and not beat.sub.own
    assert beat.sub.text == cite.quote[0].upper() + cite.quote[1:] + "."  # (the README's own words, as a sentence)
    for tile in (beat.tiles[0], beat.tiles[2]):  # (the tool's own short labels)
        assert tile.label.own == pv.LABEL and not tile.label.follows
    assert beat.place == "Accurate translation" and beat.layout == "erase" and 4.0 <= beat.seconds <= 5.0


def test_the_erase_beat_shows_its_three_states_one_after_another_in_one_place(erase_run):
    f = erase_run.features[0]
    assert f is pv.ERASE_BEAT
    at, fade = pv.ERASE_AT, pv.ERASE_FADE_S
    held = [at[1], at[2] - (at[1] + fade), f.seconds - (at[2] + fade)]  # (each state whole before the next comes)
    assert all(1.1 <= s <= 1.7 for s in held), held
    assert at[2] + fade <= f.seconds - pv.BEAT_STILL_S  # (the last one whole for the beat's still end)
    # in the slot: the page as captured, then erased, then lettered (the assets' own pictures, cut alike), each one
    # exactly, never one going back
    x0, y0, x1, y1 = (int(v) for v in pv.ERASE_SLOT)
    inner = (slice(60, -8), slice(60, -8))  # (past the state's number in its corner and the frame)

    def apart(u):
        shown = np.asarray(erase_run.beat_image(0, u)).astype(np.float32)[y0:y1, x0:x1][inner]
        return [float(np.abs(shown - cut[inner]).mean()) for cut in erase_run.erase_cuts]

    for u, state in ((0.0, 0), (at[1] - 0.05, 0), (at[1] + fade + 0.05, 1), (at[2] - 0.05, 1), (at[2] + fade, 2),
                     (f.seconds - 0.01, 2)):
        d = apart(u)
        assert d[state] < 0.01 and min(v for j, v in enumerate(d) if j != state) > 1.0, (u, d)
    weights = [erase_run.erase_shown(i / erase_run.fps) for i in range(erase_run.lengths[0])]
    assert all(sum(w) == pytest.approx(1.0) for w in weights)
    states = [w.index(max(w)) for w in weights]
    assert states == sorted(states) and states[0] == 0 and states[-1] == 2
    # the three states differ where the lettering was: the erased page is the captured one but for the lettering
    viewer, erased, lettered = erase_run.erase_cuts
    assert float(np.abs(viewer - erased).mean()) > 1.0 and float(np.abs(erased - lettered).mean()) > 1.0
    # each step lit at its turn, in the colour of its state; the picture's frame in the colour of the state on show
    assert [text for text, _at in erase_run.turns(0)] == [t.label.text for t in f.tiles]
    assert [a for _text, a in erase_run.turns(0)] == list(at)


def test_the_erase_cut_is_close_round_the_lettering_on_the_drawing():
    assets = pv.sample_opening_assets()
    assert assets.art == [True, True, False, False, False]  # (the made-up page's two big lines on the sky)
    close = pv.erase_close(assets)
    assert close is not None and close.lettering == pv.union(*assets.found[:2])  # (both lines, side by side)
    sw, sh = pv.ERASE_SLOT[2] - pv.ERASE_SLOT[0], pv.ERASE_SLOT[3] - pv.ERASE_SLOT[1]
    x0, y0, x1, y1 = close.box
    assert (x1 - x0) / (y1 - y0) == pytest.approx(sw / sh)  # (the slot's shape) ...
    assert sw / (x1 - x0) <= pv.MAX_ZOOM + 1e-9  # (... never larger than a copy of the screen bears)
    lx0, ly0, lx1, ly1 = close.lettering
    assert x0 <= lx0 and y0 <= ly0 and lx1 <= x1 and ly1 <= y1
    assert pv.erase_close(pv.replace(assets, art=[False] * len(assets.found))) is None  # (none on the drawing)
    assert pv.erase_close(pv.replace(assets, art=[])) is None  # (assets that say nothing of it: recorded before)
    # a spread: the largest region on the drawing with the line under it, kept on its own page; neither the far one
    # on the same page nor the other page's
    spread = pv.replace(assets, screenshot=Image.new("RGB", (1000, 700)),
                        found=[(100, 100, 300, 160), (600, 100, 900, 160), (650, 180, 850, 210), (620, 600, 640, 620)],
                        art=[True, True, True, True])
    close = pv.erase_close(spread)
    assert close.lettering == (600, 100, 900, 210) and close.within == (500.0, 0.0, 1000.0, 700.0)
    assert 500 <= close.box[0] and close.box[2] <= 1000 and close.box[1] >= 0  # (on that page)
    # the translation lettered wider than its line and over the page's edge: in the cut whole, with no more of the
    # next page than a pad round it; a far column of the same page joined while the cut stays close
    erased = Image.new("RGB", (1000, 700), (90, 90, 90))
    lettered = erased.copy()
    ImageDraw.Draw(lettered).rectangle((470, 200, 640, 240), fill=(250, 250, 250))
    spread = pv.replace(assets, screenshot=erased, erased=erased, lettered=lettered,
                        found=[(520, 100, 580, 400), (900, 100, 960, 300)], art=[True, True])
    close = pv.erase_close(spread)
    assert close.lettering == (520, 100, 960, 400) and close.within == (500.0, 0.0, 1000.0, 700.0)
    assert close.drawn is not None and close.drawn[0] <= 470 and close.drawn[2] >= 640
    x0, y0, x1, y1 = close.box
    assert x0 <= close.drawn[0] and x0 >= close.drawn[0] - pv.ERASE_PAD[0] / 2 - 1e-6 and x1 >= 960
    assert (x1 - x0) / (y1 - y0) == pytest.approx(sw / sh) and sw / (x1 - x0) >= pv.ERASE_JOIN_ZOOM - 1e-9
    assert pv.lettering_drawn(spread, (900, 100, 960, 300)) is None  # (nothing lettered touches it)
    with pytest.raises(SystemExit, match="lettering on the drawing"):
        pv.FeatureRun(pv.features_of(erase=True), None, erase=pv.replace(assets, art=[]))
    with pytest.raises(SystemExit, match="opening's assets"):
        pv.FeatureRun(pv.features_of(erase=True), None)


def test_the_erase_cut_stays_in_the_panel_and_holds_its_columns_whole():
    """A made-up page of two framed panels: the top one a toned sky with two columns of lettering on it (one at each
    side, near the frame), a drawn tower and a thick black bar between them; the bottom one with lettering of its own.
    The cut holds both top columns and their translation whole, inside the top panel's frame (its soft edge and all),
    and takes in nothing of the bottom panel; the bar and the tower are no frame."""
    w, h = 600, 860
    page = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(page)
    d.rectangle((53, 53, 547, 417), fill=(160, 160, 160))  # (the toned sky)
    d.rectangle((50, 50, 550, 420), outline=(0, 0, 0), width=3)  # (the top panel's frame, x 548-550 at the right)
    d.line((551, 50, 551, 420), fill=(182, 182, 182))  # (its soft edge in a picture of the screen)
    d.rectangle((298, 150, 302, 417), fill=(0, 0, 0))  # (a tower drawn from the ground up)
    d.rectangle((400, 53, 420, 417), fill=(0, 0, 0))  # (a black bar from the top of the panel to its foot)
    d.rectangle((50, 450, 550, 800), outline=(0, 0, 0), width=3)  # (the bottom panel)
    erased = page.copy()
    shot = page.copy()
    found = [(60, 64, 170, 318), (470, 65, 545, 275), (60, 460, 120, 640)]
    for b in found:  # (the glyphs, within their regions' boxes)
        ImageDraw.Draw(shot).rectangle((b[0] + 3, b[1] + 3, b[2] - 3, b[3] - 3), fill=(10, 10, 10))
    lettered = erased.copy()
    for b in ((58, 87, 170, 247), (440, 100, 545, 236), (62, 500, 118, 560)):
        ImageDraw.Draw(lettered).rectangle(b, fill=(250, 250, 250))
    assets = pv.replace(pv.sample_opening_assets(), screenshot=shot, erased=erased, lettered=lettered, found=found,
                        art=[True, True, True])
    assert pv.panel_round(shot, found[0], (0, 0, w, h)) == (50.0, 50.0, 552.0, 421.0)
    assert pv.panel_round(shot, found[2], (0, 0, w, h)) == (50.0, 450.0, 551.0, 801.0)
    assert pv.panel_round(Image.new("RGB", (w, h), (160, 160, 160)), found[0], (0, 0, w, h)) == (0, 0, w, h)
    close = pv.erase_close(assets)
    assert close is not None and close.panel == (50.0, 50.0, 552.0, 421.0)
    assert close.lettering == pv.union(*found[:2])  # (both columns; the bottom panel's lettering left out)
    x0, y0, x1, y1 = close.box
    assert 50 <= x0 and x1 <= 552 and 50 <= y0 and y1 <= 421  # (in the panel, its frame at the cut's edges)
    assert x0 <= 58 and x1 >= 545 and y0 <= 64 and y1 >= 318  # (both columns and their translation whole)
    sw, sh = pv.ERASE_SLOT[2] - pv.ERASE_SLOT[0], pv.ERASE_SLOT[3] - pv.ERASE_SLOT[1]
    assert (x1 - x0) / (y1 - y0) == pytest.approx(sw / sh) and sw / (x1 - x0) <= pv.MAX_ZOOM + 1e-9


def test_the_features_command_puts_the_erase_beat_first_with_the_openings_assets(tmp_path, monkeypatch):
    def stills(name, *more):
        args = pv.parse(["features", "--sample", "--out", str(tmp_path / "v.mp4"), "--with", "background",
                         "--stills", str(tmp_path / name), "--stills-only", *more])
        report = pv.features_command(args)
        return report, [Path(p).name for p in report["stills"]]

    report, names = stills("a")
    beats = [n for n in names if n.startswith("beat_")]
    assert beats[:4] == ["beat_1_erase_viewer.png", "beat_1_erase_erased.png", "beat_1_erase_lettered.png",
                         "beat_2_background.png"]
    assert len([n for n in names if n.startswith("opening_")]) == 6 and names[-1] == "end_card.png"
    assert len(report["erase_cut"]) == 4 and "erase_left_out" not in report and report["erase_from"] == "opening"
    first_cut = report["erase_cut"]
    # each state's still at its fullest: the three differ in the slot alone
    x0, y0, x1, y1 = (int(v) for v in pv.ERASE_SLOT)
    shots = [np.asarray(Image.open(tmp_path / "a" / n)).astype(int) for n in beats[:3]]
    for a, b in zip(shots, shots[1:]):
        assert np.abs(a[y0 + 60:y1 - 8, x0 + 60:x1 - 8] - b[y0 + 60:y1 - 8, x0 + 60:x1 - 8]).mean() > 1.0
    # assets with no lettering on the drawing: no erase beat, and the report says why
    made = pv.sample_opening_assets
    monkeypatch.setattr(pv, "sample_opening_assets", lambda: pv.replace(made(), art=[]))
    report, names = stills("b")
    assert not any("erase" in n for n in names) and "beat_1_background.png" in names
    assert "lettering on the drawing" in report["erase_left_out"]
    # the opening's page holds none, another opening-record's assets give the erase beat: cut from those
    pv.save_opening_assets(made(), tmp_path / "other.zip")
    report, names = stills("c", "--erase-from", str(tmp_path / "other.zip"))
    assert [n for n in names if n.startswith("beat_")][:4] == beats[:4]
    assert report["erase_from"] == "erase-from" and report["erase_cut"] == first_cut
    for n in beats[:3]:  # (the same cut; its pictures came through the file, a grey level or two apart at most)
        c, a = (np.asarray(Image.open(tmp_path / k / n)).astype(int) for k in ("c", "a"))
        assert np.abs(c - a).max() <= 3
    # the opening's own stills are of its own page still (its assets, not those of --erase-from)
    assert len([n for n in names if n.startswith("opening_")]) == 6
    # and assets of --erase-from with no lettering on the drawing are named in the report
    pv.save_opening_assets(pv.replace(made(), art=[]), tmp_path / "none.zip")
    report, names = stills("d", "--erase-from", str(tmp_path / "none.zip"))
    assert not any("erase" in n for n in names) and "--erase-from" in report["erase_left_out"]


# ---------------------------------------------------------------------------------------------------- the recorders
def a_capture(page=(100, 50, 300, 250), size=(400, 300)) -> Image.Image:
    """A copy of the stand-in's client area: its dark ground, a page on it."""
    image = Image.new("RGB", size, pv.GROUND_RGB)
    ImageDraw.Draw(image).rectangle((page[0], page[1], page[2] - 1, page[3] - 1), fill=(250, 250, 250))
    return image


def test_the_page_is_found_on_a_copy_of_the_stand_in():
    assert pv.page_box(a_capture()) == (100, 50, 300, 250)
    assert pv.page_box(Image.new("RGB", (80, 60), pv.GROUND_RGB)) == (0, 0, 80, 60)  # (no page: the whole of it)


def test_the_openings_assets_are_made_of_what_its_program_kept():
    viewer = a_capture()
    layers = [Image.new("RGBA", (400, 300), (k, 0, 0, 255)) for k in range(30)]
    kept = {"before": {"viewer": a_capture((120, 40, 280, 260)), "layer": Image.new("RGBA", (400, 300))},
            "after": {"viewer": viewer, "layers": layers, "lettered": viewer.copy(), "erased": viewer.copy(),
                      "found": [(150.0, 60.0, 190.0, 120.0)], "pairs": [("作り事", "Made up")], "erased_with": "lama",
                      "art": [True]}}
    assets = pv.opening_assets_of(kept)
    assets.check()
    assert assets.art == [True] and assets.facts["on_the_drawing"] == 1  # (the render's judgement, kept)
    assert not assets.made_up and assets.screenshot.size == (200, 200) == assets.lines.size == assets.erased.size
    assert assets.found == [(50.0, 10.0, 90.0, 70.0)]  # (on the page, as the layers show it)
    assert assets.page_in_window == (100.0, 50.0, 300.0, 250.0)
    after = assets.window_after
    assert len(after) == pv.OPENING_LAYERS + 1 and after[0].getpixel((0, 0))[3] == 0  # (the page as it came: clear)
    picked = [p.getpixel((0, 0))[0] for p in after[1:]]
    assert picked[0] == 0 and picked[-1] == 29 and picked == sorted(picked)  # (evenly, the first and the last kept)
    assert assets.facts["lines"] == 1 and "作り事" not in json.dumps(assets.facts)  # (numbers, never a text)
    assert assets.facts["cut_above"] == 0


def test_the_openings_assets_leave_out_the_rows_above_the_stand_ins_page():
    def with_title(page, size=(400, 300)):  # (the stand-in's own title bar, bright, across its top 40 rows)
        image = a_capture(page, size)
        ImageDraw.Draw(image).rectangle((0, 0, size[0] - 1, 39), fill=(235, 235, 240))
        return image

    viewer = with_title((100, 50, 300, 250))
    layers = [Image.new("RGBA", (400, 300), (k, 0, 0, 255)) for k in range(3)]
    kept = {"crop_top": 40,
            "before": {"viewer": with_title((120, 60, 280, 260)), "layer": Image.new("RGBA", (400, 300))},
            "after": {"viewer": viewer, "layers": layers, "lettered": viewer.copy(), "erased": viewer.copy(),
                      "found": [(150.0, 60.0, 190.0, 120.0)], "pairs": [("作り事", "Made up")], "erased_with": "lama"}}
    assets = pv.opening_assets_of(kept)
    assets.check()
    assert assets.page_in_window == (100.0, 10.0, 300.0, 210.0)  # (the page, not the title bar and the page)
    assert assets.found == [(50.0, 10.0, 90.0, 70.0)]  # (the same place on the page as without the cut)
    assert all(p.size == (400, 260) for p in (*assets.viewer, assets.window_before, *assets.window_after))
    assert assets.screenshot.size == (200, 200) and assets.facts["cut_above"] == 40
    assert assets.viewer[0].getpixel((5, 5)) == pv.GROUND_RGB  # (no row of the title left)
    assert assets.art == [] and assets.facts["on_the_drawing"] == 0  # (nothing judged: no erase beat from these)


def test_the_window_clips_ground_and_page_picture_leave_out_the_rows_above_the_page():
    clips = pv.sample_feature_sources()
    try:
        w, h = clips.size
        assert clips.ground() == (0.0, 0.0, float(w), float(h))  # (the made-up recording cuts nothing)
        clips.src.meta["crop_top"] = 30
        assert clips.ground() == (0.0, 30.0, float(w), float(h))
        assert clips.page_picture().size == (w, h - 30)
        clips.src.meta["crop_top"] = h  # (never more than a third of it)
        assert clips.ground()[1] == float(h // 3) and clips.page_picture().height == h - h // 3
    finally:
        clips.src.meta.pop("crop_top", None)
        clips.close()


def test_the_openings_erased_page_is_erased_as_the_render_erases_it():
    class Region:
        def __init__(self, box):
            self.box = box

    class Pipeline:  # (its erase of one region, keyed on the page before any erase)
        def __init__(self):
            self.keys = []

        def erase_key(self, page, region):
            return bytes(page[region.box[1], region.box[0]])

        def _erased_record(self, out, region, key):
            self.keys.append(key)
            x0, y0, x1, y1 = region.box
            out[y0:y1, x0:x1] = 255
            region.box = None  # (a copy: the region given is never changed)
            return (255, 255, 255), None, None

    page = Image.new("RGB", (20, 10), (10, 20, 30))
    regions = [Region((0, 0, 5, 5)), Region((2, 2, 8, 8))]
    pipeline = Pipeline()
    out = pv.erased_page(pipeline, page, regions)
    assert out[1, 1].tolist() == [255, 255, 255] and out[9, 19].tolist() == [10, 20, 30]
    assert pipeline.keys == [bytes([10, 20, 30])] * 2  # (both keys from the page before any erase)
    assert [r.box for r in regions] == [(0, 0, 5, 5), (2, 2, 8, 8)] and page.getpixel((1, 1)) == (10, 20, 30)


def test_the_recorders_on_the_command_line(tmp_path):
    plain = pv.parse(["record", "--out", "x.zip"])
    assert (plain.turns, plain.fps, plain.beside_a_running_one) == (pv.SPEED_TURNS, pv.RECORD_FPS, False)
    assert pv.parse(["record", "--out", "x.zip", sv.BESIDE]).beside_a_running_one
    iv = pv.intro_tool()
    for command in ("record", "opening-record", "features-record"):
        args = pv.parse([command, "--out", str(tmp_path / "r.zip")])
        assert (args.standin_monitor, args.standin_size) == (iv.STANDIN_MONITOR, iv.STANDIN_SIZE) == (2, "1500x900")
        intro = pv.record_args(tmp_path / "r.zip", args)  # (the intro tool's own record options)
        assert (intro.command, intro.out, intro.fps) == ("record", tmp_path / "r.zip", pv.RECORD_FPS)
        assert (intro.standin_monitor, intro.beside_a_running_one) == (2, False)
    assert pv.parse(["features-record", "--out", "a.zip", "--beat", "background"]).beat == "background"
    with pytest.raises(SystemExit, match="no beat"):  # (refused before any window)
        pv.features_record(pv.parse(["features-record", "--out", str(tmp_path / "b.zip"), "--beat", "nothing"]))
    for bad in ("--package", "--gpu", "--label"):  # (gone with the recorder of TASlation's own window)
        with pytest.raises(SystemExit):
            pv.parse(["record", "--out", "x.zip", bad, "1"])
    # --back: the stand-in opened one screen further on (a book left there), the one turn going back to --first's
    # page - a series' first page, which no page comes before
    assert not plain.back and pv.record_args(tmp_path / "r.zip", plain).standin_at == 0
    for size, at in (("860x1000", 1), ("1500x900", 2)):  # (single pages, or spreads: the stand-in's own rule)
        args = pv.parse(["opening-record", "--out", str(tmp_path / "o.zip"), "--back", "--first", "1",
                         "--standin-size", size])
        intro = pv.record_args(tmp_path / "o.zip", args)
        assert (intro.first, intro.standin_at, intro.standin_size) == (1, at, size)
    assert pv.turn_script(1) == ("h1", "n", "h2") and pv.turn_script(1, back=True) == ("h1", "p", "h2")
    assert pv.turn_script(2) == ("h1", "n", "h2", "n", "h3")
    with pytest.raises(SystemExit, match="one screen"):
        pv.turn_script(2, back=True)
    with pytest.raises(SystemExit, match="--back is the opening"):  # (refused before any window)
        pv.features_record(pv.parse(["features-record", "--out", str(tmp_path / "f.zip"), "--back"]))
    # --state-from: every recorder's run begins with a scratch state folder's files (a series sheet a reader filled in)
    assert pv.record_args(tmp_path / "r.zip", plain).state_from is None
    for kind in ("record", "opening-record", "features-record"):
        args = pv.parse([kind, "--out", str(tmp_path / "s.zip"), "--state-from", str(tmp_path / "seed")])
        assert pv.record_args(tmp_path / "s.zip", args).state_from == str(tmp_path / "seed")


def test_the_recorders_scripts_and_notes():
    turns = pv.SPEED_TURNS
    assert pv.BEHIND_SCRIPT.count("n") == pv.BEHIND_TURNS and pv.BEHIND_SCRIPT[-2:] == ("p", "h3")
    assert [s.op for s in sv.parse_script(",".join(pv.BEHIND_SCRIPT))][:2] == ["h", "n"]
    assert turns == 1
    notes = pv.Notes()
    notes.beat("move", "handle", 1234.56)
    notes.box("regions", "move", "moving", (1.234, 2.0, 3.0, 4.0))
    notes.box("cuts", "move", "panel", None)  # (nothing to note: left out)
    notes.page = [1.0, 2.0, 3.0, 4.0]
    notes.extra["fill"] = [[1.0, 2]]
    notes.failed["sheet"] = "timed out: the sheet's row"
    meta = notes.meta()
    assert meta["beats"] == {"move": {"handle": 1234.6}} and meta["regions"][0]["box"] == [1.2, 2.0, 3.0, 4.0]
    assert meta["cuts"] == [] and meta["fill"] == [[1.0, 2]]
    assert meta["scenes_failed"] == {"sheet": "timed out: the sheet's row"}
    pv.intro_tool().check_no_text(meta)  # (numbers and ids only)
    assert pv.note_name("山田", "Yamada") == ("山田", "Yamada")
    assert pv.note_name("山田太郎、", "Taro Yamada,") == ("山田太郎", "Taro Yamada")  # (a name the line goes on from)
    assert pv.note_name("山田", "O'Yama-Da") == ("山田", "O'Yama-Da")
    assert pv.note_name("「山田」，", "Yamada!") == ("山田", "Yamada") and pv.name_ends("…ー山田ー…") == "ー山田ー"
    assert pv.note_name("山田さん", "Mr Yamada") is None and pv.note_name("これは", "This") is None
    assert pv.note_name("山田", "Yamada 2") is None and pv.note_name("山田", "yamada") is None
    region = SimpleNamespace(source_text="「山田」", translated_text="yamada san", status="translated")
    assert pv.name_shape(region) == "2k2x"
    region = SimpleNamespace(source_text="山田さん", translated_text="Mr. Yamada!", status="repeated")
    assert pv.name_shape(region) == "4x2xsrepeated"  # ("Mr." has a stop in it)
    region = SimpleNamespace(source_text="いいぞぉ相川さん", translated_text="Way to go, Aikawa, my friend", status="")
    assert pv.name_shape(region) == ""
    pv.intro_tool().check_no_text({"failed": pv.name_shape(region) + "1k1c2x3c"})


def test_a_drag_sweep_covers_where_the_box_goes():
    box = (100, 200, 160, 260)
    assert pv.drag_sweep("move", (130, 230), box, (64, -30)) == (100, 170, 224, 260)
    assert pv.drag_sweep("corner", (159, 259), box, (26, 18)) == (100, 200, 186, 278)
    assert pv.drag_sweep("corner", (159, 259), box, (-10, -10)) == box  # (shrunk: the box itself)
    assert pv.drag_sweep("draw", (300, 400), None, (-50, 20)) == (250, 400, 300, 420)
    assert pv.drag_sweep("move", (0, 0), None, (5, 5)) == (0, 0, 5, 5)  # (no box: the rectangle drawn)
    with pytest.raises(ValueError):
        pv.drag_sweep("spin", (0, 0), box, (1, 1))

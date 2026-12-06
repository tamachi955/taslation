"""tools/ocr_knockout.py, the developer tool that sets OCR readers against each other: its combinations of readings,
its scores and its readers' registry, on made-up readings (no model is loaded)."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import ocr_knockout as ko  # noqa: E402


def runs(**texts):
    return {name: ko.Run(name, "cpu", list(t), [None] * len(t), [1.0] * len(t)) for name, t in texts.items()}


def crop(gold, kind="bubble", status="untranslated"):
    return ko.Crop(f"s/1/{gold}", "s/1", gold, kind, status, False)


def test_the_third_reader_is_asked_only_where_the_first_two_differ():
    r = runs(charspot=["あいう", "かきく", "さしす"], nar=["あいう", "かきこ", "さしせ"], cpt=["あいえ", "かきく", "さしせ"])
    agree = ko.combine("agree:charspot,nar,cpt", r, 3)
    assert agree.asked == [False, True, True]
    assert agree.texts == ["あいう", "かきく", "さしせ"]  # the medoid of the three where asked
    assert agree.used[0] == ("charspot", "nar") and agree.used[1] == ("charspot", "nar", "cpt")
    assert ko.combine("third:charspot,nar,cpt", r, 3).texts == ["あいう", "かきく", "さしせ"]


def test_pick_keeps_the_first_two_and_lets_the_third_break_the_tie_only():
    r = runs(charspot=["あいう", "あいう"], nar=["あいえ", "あいえ"], cpt=["あいう", "かきく"])
    pick = ko.combine("pick:charspot,nar,cpt", r, 2)
    assert pick.texts == ["あいう", "あいえ"]  # the second: neither is closer, the tie goes to the second reader
    assert "かきく" not in pick.texts


def test_a_single_reader_and_the_first_step_alone_count_the_gate():
    r = runs(charspot=["あ", "い"], nar=["あ", "う"])
    alone = ko.combine("nar", r, 2)
    assert alone.texts == ["あ", "う"] and alone.used == [("charspot", "nar")] * 2 and alone.asked is None
    pair = ko.combine("pair:charspot,nar", r, 2)
    assert pair.texts == ["あ", "い"] and pair.asked == [False, True]


def test_a_confidence_threshold_asks_the_second_reader_below_it():
    r = runs(nar=["あい", "かき"], cpt=["あう", "かく"], charspot=["", ""])
    r["nar"].confs = [0.99, 0.5]
    conf = ko.combine("conf:nar,cpt@0.9", r, 2)
    assert conf.asked == [False, True] and conf.texts == ["あい", "かく"]


def test_scores_and_the_third_readers_effect():
    crops = [crop("あいう"), crop("かきく"), crop("さしす")]
    r = runs(charspot=["あいう", "かきこ", "さしす"], nar=["あいう", "かきく", "さしせ"], cpt=["あいう", "かきく", "さしそ"])
    ans = ko.combine("agree:charspot,nar,cpt", r, 3)
    assert ans.texts == ["あいう", "かきく", "さしす"]  # (a tie of three goes to the first)
    s = ko.score(ans.texts, crops, range(3))
    assert s["n"] == 3 and s["exact"] == 100.0 and s["cer"] == 0.0
    eff = ko.third_effect(ans, crops)
    assert eff == {"asked": 2, "changed": 1, "better": 1, "worse": 0, "even": 0, "gained": 1, "lost": 0}


def test_content_leaves_out_the_marks_and_the_size_of_kana():
    assert ko.content("ちょっと待って!!…") == ko.content("ちよつと待つて!") == "ちよつと待つて"
    assert ko.content("「えーーっ!?」") == ko.content("え〜っ") == "えつ"
    assert ko.content("あいう") != ko.content("あいお")  # a misread character still counts
    crops = [crop("待って!!"), crop("あいう")]
    s = ko.score(["待って!", "あいお"], crops, range(2))
    assert s["exact"] == 0.0 and s["content"] == 50.0


def test_subsets_part_the_crops_by_length_kind_and_gate():
    crops = [crop("あ"), crop("あいうえお", "text-on-page"), crop("か" * 40, "text", "ocr-empty"), crop("さ", "gold-box", "")]
    names = dict(ko.subsets(crops))
    assert names["len 1-2"] == [0, 3] and names["len 3-10"] == [1] and names["len 31+"] == [2]
    assert names["kind closed block"] == [1] and names["kind no region (gold box)"] == [3]
    assert names["gate passed"] == [0, 1] and names["gate not passed"] == [2]
    assert names["outside bubbles"] == [1, 2]


def test_candidates_kept_outside_the_repository_register_from_their_folder(tmp_path, monkeypatch):
    (tmp_path / "cand_toy.py").write_text(
        "from ocrbench import Reader, Reading, register\n"
        "class Toy(Reader):\n"
        "    def read(self, image):\n"
        "        return Reading('トイ', 1.0)\n"
        "register('toy-reader', 'a made-up reader')(lambda models, candidates: Toy())\n", encoding="utf-8")
    monkeypatch.setenv("TASLATION_OCR_EXTRA", str(tmp_path))
    import ocrbench
    import ocrbench.candidates

    importlib.reload(ocrbench.candidates)
    known = ocrbench.known()
    assert {"charspot", "nar", "cpt", "toy-reader", "hayai27", "cpt-v2"} <= set(known)
    reader, _load_s = ocrbench.load("toy-reader", tmp_path, tmp_path)
    assert reader.read(None).text == "トイ" and reader.name == "toy-reader"

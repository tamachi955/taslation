"""The fit of tools/size_ratio.py (where `render.typeset.SIZE_RATIOS` come from): per script the ratio the "p90 rule"
proposes (the 90th percentile of the largest size a region fits at over its original lettering, to 0.05: what the
ratios are set by) and the ratio whose caps from the original lettering set each region nearest the size the page's
median set it at, on numbers alone; and the ratios set."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import size_ratio  # noqa: E402

from taslation.render import typeset  # noqa: E402


def _row(original, before, free, kind="speech", script="lgc", least=11, **extra):
    """A region set at *before* under the page's cap, that fits at *free* with none (each lower cap: set at the cap)."""
    at = {str(c): c for c in {size_ratio.cap_at(original, k, least) for k in size_ratio.RATIOS} if c < free}
    row = {"kind": kind, "display": False, "uncapped": False, "set_by_reader": False, "from_model": False,
           "glyph": original, "char_size": 0.0, "original": original, "script": script, "least": least,
           "page_cap": before, "page_size": before, "page_again": before, "free": free, "at": at}
    row.update(extra)
    return row


def test_the_ladder_and_the_cap_are_the_lettering_s():
    assert size_ratio.ladder(20) - size_ratio.ladder(19) == 1 and size_ratio.ladder(30) - size_ratio.ladder(28) == 1
    for original in (8.0, 14.0, 22.0, 31.0, 40.0, 57.0):
        for k in (0.5, 0.85, 1.0, 1.3):
            typeset.SIZE_RATIOS["lgc"], held = k, typeset.SIZE_RATIOS["lgc"]
            try:
                assert size_ratio.cap_at(original, k, 11) == typeset.region_cap("", original, "lgc", 11)
            finally:
                typeset.SIZE_RATIOS["lgc"] = held


def test_the_fit_finds_the_ratio_the_sizes_were_set_at():
    rows = [_row(g, round(0.8 * g), 99) for g in (15.0, 18.0, 20.0, 21.0, 24.0, 26.0)]
    rows += [_row(20.0, 14, 14)]  # (a long line that fits at 14 whatever the cap: never more than a step off)
    got = size_ratio.fit(rows)
    assert abs(got["ratio"] - 0.8) <= 0.03 and got["mean_steps"] < 0.5
    assert got["larger_by_more_than_a_step"] == got["smaller_by_more_than_a_step"] == 0
    assert got["by_kind"]["speech"]["regions"] == 7


def test_the_changes_are_counted_by_direction_and_kind():
    rows = [_row(20.0, 20, 99) for _ in range(8)]  # (the most at 1.0)
    rows.append(_row(20.0, 12, 99, kind="thought"))  # set far smaller before than its original: larger now
    rows.append(_row(20.0, 30, 99, kind="narration"))  # and far larger: smaller now
    got = size_ratio.fit(rows)
    assert got["ratio"] == 1.0 and got["same"] == 8
    assert got["larger_by_more_than_a_step"] == 1 and got["by_kind"]["thought"]["larger"] == 1
    assert got["smaller_by_more_than_a_step"] == 1 and got["by_kind"]["narration"]["smaller"] == 1


def test_merge_fits_each_script_and_leaves_out_what_no_cap_holds(tmp_path):
    regions = [_row(20.0, 18, 99), _row(20.0, 18, 99), _row(16.0, 18, 99, script="tc"),
               _row(40.0, 60, 60, kind="shout", uncapped=True), _row(0.0, 18, 99)]
    part = tmp_path / "sizes-0.json"
    part.write_text(json.dumps({"pages": [{"item": "syn:L01@full", "regions": regions}], "failed": []}),
                    encoding="utf-8")
    out, summary = tmp_path / "merged.json", tmp_path / "summary.md"
    assert size_ratio.merge([part], out, summary) == 0
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got["left_out"] == {"uncapped": 1, "not_measured": 1, "set_by_reader": 0}
    assert set(got["scripts"]) == {"lgc", "tc"} and got["scripts"]["lgc"]["regions"] == 2
    assert abs(got["scripts"]["lgc"]["ratio"] - 0.9) <= 0.025 and got["scripts"]["tc"]["ratio"] >= 1.1
    assert "| lgc | every region | 2 |" in summary.read_text(encoding="utf-8")


def test_the_p90_rule_proposes_the_quantile_of_what_fits_over_the_original_to_a_twentieth(tmp_path):
    rows = [_row(20.0, 20, 21 + k) for k in range(20)]  # (they fit at 1.05 .. 2.00 x their original)
    assert size_ratio.proposed(rows) == 1.95  # (the 18th of the 20, from 0: 39 px, nine in ten at or under it)
    assert size_ratio.fit(rows)["p90_rule"]["ratio"] == 1.95
    rows = [_row(1000.0, 1000, 1000) for _ in range(9)] + [_row(1000.0, 1000, 1509)]
    assert size_ratio.proposed(rows) == 1.5  # (1.509 to 0.05, as the runners' lgc)
    part = tmp_path / "sizes-0.json"
    regions = [_row(20.0, 20, 21 + k) for k in range(20)]
    part.write_text(json.dumps({"pages": [{"item": "syn:L01@full", "regions": regions}], "failed": []}),
                    encoding="utf-8")
    summary = tmp_path / "summary.md"
    assert size_ratio.merge([part], None, summary) == 0
    text = summary.read_text(encoding="utf-8")
    assert "| lgc | p90 rule | 20 | 1.95 |" in text and "the p90 rule proposes 1.95" in text


def test_the_ratios_set_are_the_p90_rule_s_and_every_script_has_one():
    from taslation.render import fonts

    assert typeset.SIZE_RATIOS == {"lgc": 1.5, "tc": 1.7}  # (p90 1.509 and 1.687 on the runners, 2026-11-29)
    assert "p90" in typeset.SIZE_RATIOS_FROM
    assert set(fonts.NOTO_FONTS) == set(typeset.SIZE_RATIOS) | set(typeset.RATIO_LIKE)  # (the ten scripts told)
    for script in fonts.NOTO_FONTS:  # (the full-width square blocks as tc, the rest as lgc: an assumption)
        assert typeset.size_ratio(script) == (1.7 if script in ("jp", "sc", "tc", "kr") else 1.5)


def test_the_ratio_where_the_cap_of_before_held_is_fitted_beside():
    rows = [_row(20.0, 40, 40) for _ in range(6)]  # (set as large as they fit, the cap of before above it)
    rows += [_row(20.0, 26, 50), _row(20.0, 26, 60)]  # held at 1.3 x their original
    got = size_ratio.fit(rows)
    assert got["ratio"] >= 2.0 and got["held"]["regions"] == 2 and 1.27 <= got["held"]["ratio"] <= 1.38
    assert got["held"]["at_it"]["smaller_by_more_than_a_step"] == 6  # (what the held ratio does to the rest)

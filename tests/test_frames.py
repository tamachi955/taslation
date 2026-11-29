"""The live view's frame helpers (`taslation.frames`): two frames' thumbnails told apart, and a soft picture told
from a sharp one by its fine detail."""
from __future__ import annotations

import numpy as np
from PIL import ImageFilter
from test_follow import _page, _toned

from taslation.frames import ALIKE, alike, crispness, detail, frames_differ, sharper, thumbnail


def test_frames_differ(sample_page, sample_page2):
    a, b = thumbnail(sample_page), thumbnail(sample_page2)
    assert not frames_differ(a, a)
    assert frames_differ(a, b)
    assert frames_differ(None, a)


def test_a_toned_page_s_soft_picture_lies_apart_on_the_thumbnail_but_alike_in_shape():
    for seed in (2, 3):
        sharp, soft = _toned(seed), _toned(seed, soft=3)
        assert frames_differ(thumbnail(sharp), thumbnail(soft))  # (further than another page: its tones sampled)
        assert alike(thumbnail(sharp), thumbnail(soft)) > 0.99 and sharper(detail(soft), detail(sharp))
        assert crispness(soft) < 0.5 * crispness(sharp)
        for other in (seed + 1, 50):  # another page, sharp or soft: nothing alike
            assert alike(thumbnail(sharp), thumbnail(_toned(other))) < 0.5
            assert alike(thumbnail(soft), thumbnail(_toned(other))) < 0.5
    t = thumbnail(_page(1))
    assert alike(t, 0.6 * t + 40) > 0.999  # (lighter or darker alone: alike all the same)
    assert alike(t, np.full_like(t, 255.0)) == 0.0 and alike(t, None) == 0.0 and alike(t, t[:32]) == 0.0
    assert ALIKE < 0.99


def test_crispness_tells_soft_from_sharp_across_pages():
    sharp = [crispness(_page(seed)) for seed in (1, 2, 3)]
    soft = [crispness(_page(seed, soft=2)) for seed in (1, 2, 3)] + [
        crispness(_page(4).filter(ImageFilter.GaussianBlur(1.0)))]
    assert min(sharp) > 1.5 * max(soft)


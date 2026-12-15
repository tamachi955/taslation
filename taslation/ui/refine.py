"""The window's side of the inpainting model's fill after the page is shown (`Pipeline.refine`).

On a computer without a GPU, with art_erase "auto" and the inpainting model installed, a page is shown with the fill
there is without the model (nothing waits for it), and each region the model would have filled is owed
(`render.artwork.LATER`). Once the page on show is finished and the window has nothing else to do, a step of the
refinement pass is queued for the worker (`tick`): the model fills the first owed region in reading order on the
processor, from the page as it was, and the page is lettered again from the cache; the window then shows that page in
place of the one on show (`shown`) when it is still the page on show and its lettering is the very same - the drawing
comes back under the same translation, nothing moves. One region a step, until none is owed. On a computer with a GPU
the same pass runs only for an erase asked for in the region editor whose fill at its size a page read along owes,
which would have left the GPU for the processor (`render.artwork.ArtEraser.mends`; `Pipeline.refines` is false while
none is owed).

What comes first: a page job, a turn (the step under way stops at once, between regions and while the model runs:
`backlog.Preempt`, as the backlog's step stops; the model's run on its own thread pauses after the network's layer at
work, at the most a third of a second, and goes on at the next step for the same window), the backlog's work behind
the reader (the pages turned past while they were at work, read and translated on: `backlog.holds_warming`), an
editor, a reading order or a place entry open, Stop (until the next page job, as the backlog). A page is first looked
at `HOLD_S` after it was shown, so that a page turned past at once costs the model nothing.

Nothing is written to disk; the person sees no new word: the page simply shows the drawing where the first fill was.
The developer report says which fill each region shows (`ui.report`)."""

from __future__ import annotations

import logging
import time
from typing import Any

from ..messages import Cancelled

LOG = logging.getLogger(__name__)

HOLD_S = 1.0  # s after a page is shown before its first step: a page turned past at once costs the model nothing


def owes(result: Any) -> int:
    """How many regions of *result* (a page as shown) still owe their inpainting (`render.artwork.LATER`)."""
    from ..render.artwork import LATER

    return sum(1 for r in getattr(result, "regions", ()) or () if isinstance(getattr(r, "inpainted", None), str)
               and r.inpainted == LATER)


def _open_work(window: Any) -> bool:
    """Whether *window* has something open the page on show is part of: the region editor, a reading order being
    set, a place entry."""
    editor = getattr(window, "_editor", None)
    try:
        if editor is not None and editor.winfo_exists():
            return True
    except Exception:  # noqa: BLE001 - (a dialog going)
        return True
    return getattr(window, "_ordering", None) is not None or getattr(window, "_see_place_entry", None) is not None


def _backlog_first(window: Any) -> bool:
    """Whether the backlog's work behind the reader comes first now (it has work it may do, or a step of it is queued),
    or the backlog is paused by Stop or a release of the translator (the pass waits for the next page job too)."""
    from ..backlog import backlog_of, holds_warming

    backlog = backlog_of(window, make=False)
    if backlog is None:
        return False
    if backlog.step_queued or "stop" in backlog.paused or "release" in backlog.paused:
        return True
    return holds_warming(window)


def tick(window: Any) -> None:
    """(the window's thread, at each look at its events) A step of the refinement pass queued for the worker when the
    page on show owes inpainting and the window is idle: ready, no job running, queued or waiting, not following the
    viewer (a turn), nothing of a page job held (`Pipeline.behind_allowed`), the backlog's work done
    (`_backlog_first`), nothing open over the page (`_open_work`), and the page shown `HOLD_S` ago at least."""
    if getattr(window, "_refine_queued", False):
        return
    pipeline = getattr(window, "pipeline", None)
    result = getattr(window, "last_result", None)
    if pipeline is None or result is None or getattr(result, "original", None) is None:
        return
    refines = getattr(pipeline, "refines", None)
    if not callable(refines) or getattr(window, "_refine_done_for", None) is result or not owes(result):
        return
    now = time.monotonic()
    seen = getattr(window, "_refine_seen", None)
    if seen is None or seen[0] is not result:
        window._refine_seen = (result, now)
        return
    if now - seen[1] < HOLD_S:
        return
    from ..backlog import follows_viewer

    if (not getattr(window, "ready", False) or getattr(window, "busy", False)
            or getattr(window, "_queued", None) is not None or not window._jobs.empty() or follows_viewer(window)
            or _open_work(window) or _backlog_first(window)):
        return
    allowed = getattr(pipeline, "behind_allowed", None)
    if (callable(allowed) and not allowed()) or not refines():
        return
    window._refine_queued = True
    image = result.image

    def job() -> None:
        step_of(window, pipeline, result, image)

    window._jobs.put(job)


def step_of(window: Any, pipeline: Any, result: Any, image: Any) -> None:
    """(the worker) A step of the pass on *result*'s capture (`Pipeline.refine`), stopped by a job that comes to wait
    for the worker, a turn and Stop (`Pipeline.behind_stop`: `ui.live._stop_behind`, `backlog.pause_backlog`); what
    it did posted to the window ("refined": `shown`)."""
    from ..backlog import Preempt

    stop = Preempt(waiting=lambda: not window._jobs.empty())
    pipeline.behind_stop = stop
    began = time.perf_counter()
    page = step = None
    try:
        page, step = pipeline.refine(result.original, stop)
    except Cancelled:
        pass
    except Exception:  # noqa: BLE001 - the page keeps its first fills
        LOG.exception("the inpainting after the page could not be done")
    finally:
        if pipeline.behind_stop is stop:
            pipeline.behind_stop = None
        window._post("refined", of=result, image=image, page=page, step=step,
                     ms=int(1000 * (time.perf_counter() - began)))


# What a region's lettering is, as the render set it: its place, its text, the size, fit and flags it was set at, its
# plate, its room given up, the reader's style. Not the largest size it might have been set at (`size_cap`): only the
# fit reads it, and the size it was set at is the fit's outcome - a cap that differs by a point where the text fits
# below both is the same lettering. (A region whose own lettering was not measured is capped by the book's usual size
# so far, which a page read since may move: a page come back to after another one showed a cap of 22 in place of 23
# on three such regions, each set at the same size, and the window took none of its steps.)
LETTERING = ("bbox", "status", "translated_text", "font_size", "fitted", "letter_flags", "plate", "kept", "ceded",
             "style")


def same_lettering(shown: Any, page: Any) -> bool:
    """Whether the regions of *page* (a step's) are lettered as those of *shown* (the page on show): the same regions
    in the same order, each with the same translation set the same way (`LETTERING`). A region the render leaves as
    drawn on both (`pipeline.erases` false) is the same at the same box whatever else it has: the step letters the
    page from the cache, which keeps no judgement of a region read as no line - an unsure reading, no Japanese -, and
    such a region comes "unmatched" there (on the stand-in viewer, ten screens of the sample pages: the one screen
    whose fills were owed had two such regions, and the window took none of its steps, the drawing never came back
    while it was on show)."""
    from ..pipeline import erases

    if len(shown) != len(page):
        return False
    for a, b in zip(shown, page):
        lettered = erases(a)
        if lettered != erases(b):
            return False
        for name in LETTERING if lettered else ("bbox",):
            x, y = getattr(a, name, None), getattr(b, name, None)
            if (x is None) != (y is None):
                return False
            try:
                if x != y:
                    return False
            except Exception:  # noqa: BLE001 - (arrays and the like): compared as their repr
                if repr(x) != repr(y):
                    return False
    return True


def shown(window: Any, data: dict[str, Any]) -> None:
    """(the window's thread, "refined") A step of the pass is over. When it filled a region and the page on show is
    still the one it refined (the very page, its picture unchanged since) and is lettered the very same
    (`same_lettering`), the step's page is shown in its place (its picture alone: the regions on show, a region chosen
    among them, stay; each takes what the step says of its inpainting). A page that owes nothing more, or for which the
    step could do nothing, is not looked at again while it is on show; a page lettered otherwise is left as shown
    (``refine_moved``: the next showing letters it from the cache, with the fill)."""
    window._refine_queued = False
    of, page, step = data.get("of"), data.get("page"), data.get("step")
    if step is None:  # (stopped: the next look queues it again)
        return
    if page is None:
        window._refine_done_for = of
        return
    if getattr(window, "last_result", None) is not of or getattr(of, "image", None) is not data.get("image"):
        return  # (another page, or the page changed meanwhile: an edit)
    if not same_lettering(of.regions, page.regions):
        window._refine_done_for = of
        window._refine_moved = getattr(window, "_refine_moved", 0) + 1
        return
    for mine, new in zip(of.regions, page.regions):
        mine.inpainted = new.inpainted
        mine.erase_route = getattr(new, "erase_route", None)  # (the way the pass's erase went: the editor says it)
    if step.refined:
        of.image = page.image
        window._redisplay()
    if not step.pending or not (step.refined or step.dropped):
        window._refine_done_for = of

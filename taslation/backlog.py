"""Work behind the reader: the pages of normal reading the reader turned past go on being read and translated, from
the capture taken while the viewer showed them, while the reader reads on (no UI here; the window draws what the
events below tell it).

What enters the backlog, and only that way: a page job on show in the window (`ui.jobs._job_translate`) that the
reader turned away from (`pipeline.turn_away`) while it was still at work, whose frame the window had confirmed - it
stayed as it is for KEEP_SETTLES times settle_ms counted from the look (`ui.live._early_confirm`), the job's
`pipeline.PageGate` confirmed - and whose confirmation lasts for good (`PageGate.sealed`: the time a viewer that draws a
page soft first may still take it back is over). On such a viewer a frame that looked soft (`PageGate.soft`) is never
caught; nor is a frame confirmed while the frames still changed (``PageGate.settled`` False: the window confirms the
frame there is once the frames have kept changing for its SETTLE_TRIES looks, pages flipped through without a stop)
unless a look of the window's KEEP_SETTLES times settle_ms after then still saw it (``PageGate.settled_by``: the recheck
RECHECK_MS after the confirmation), nor a page whose job had no gate, nor one over the caps. A
page that is not caught (for good, nor on sight: below) is as it was before there was a backlog: the lines answered by
then stay stored, and the page is read and asked for the rest when the viewer shows it again
(`Pipeline._complete_page`); the window is told so ("missed", the page counted among those that went by - ``backlog``'s
dropped -; a page whose job had no gate "waiting", not counted so: `Tracking.tell_not_caught`). A page job never leaves a stage told at work with nothing at work on it
(`Tracking._left`): stopped, its confirmation taken back, it waits; failed, it failed. (A page turned by TASlation's own
page key while a job ran was taken as settled, its job without a gate: `ui.live._await_change` now starts it early, a
gate of its own, as a page the viewer turned while the job ran.)

Caught on sight (``catch_on_sight``, on by default; off, none is, as before it was there): a page job turned away from
whose frame was not confirmed for good - never confirmed (its frame changed, or was turned away from, before
KEEP_SETTLES times settle_ms; 35 of 41 pages turned past in an owner's session of 2026-11-28, on show 152-628 ms),
confirmed while the frames still changed, or turned past within its take-back time - is caught provisionally
(`Tracking._catch_on_sight`, `Backlog.catch_on_sight`) when its job had a gate, its frame did not look soft, its
confirmation was not taken back (a sharper picture of the page came) and the viewer held its frame: HELD_AT_LEAST_MS or
more from the moment that frame came to the capture (`PageGate.held_since`: its arrival, `ui.live.Look.came`, with the
viewer's frames counted; else the start of the look that captured it, `PageGate.frame_at`; else its job's start), a
look of the window's still found it on show - before its confirmation, and after it in the recheck that follows a
confirmation (`ui.live._mark_stayed`: a frame confirmed while the frames still changed is confirmed as its job begins,
and only the looks after tell how long it stood) -, or the viewer's next frame after the last capture that showed it
came only then (`PageGate.shown_until`, `ui.live._frame_left`: the capture's frame times, with its frames counted)
(`PageGate.frame_held_ms`, `_sight_why`) - a frame a turn's animation passes through is followed by another at the
viewer's next refresh, which drops it - and that it was on show SHOWN_AT_LEAST_MS or more by the turn, as a page that
went by is (less: "moment"). (Counted from its job's start until the second change of 2026-11-29, which left out the
window's own work on the frame before the job began on it, 51-60 ms on an owner's viewer: seven pages the viewer had
held 81-110 ms from their capture were refused, "not_held", at 27-50 ms from their jobs' start.)
Such a page is worked
after every page caught for good (`_next`), its read and its translation held apart from every store (`_Apart`, in its
entry, in memory: the cache only looked up, nothing stored, kept for reuse, learnt or added to the pages' pairs, the
translator's count of the lines asked for put back after each step), and once worked it waits for the page's next
showing (``_unchecked``, its frame let go). There, before anything is read or lent (`Tracking.on_units`), the frame on
show is held against the mark of the frame it was caught from (`check_shown`, `_Mark`: the pixel size; the page units
as `lend` asks them - `same_units` -, but every side of a box within BOX_SLACK_PX of its own, as the ink's edges of
one page come out a pixel or two other from one showing to the next; what a read depends on part by part -
`Pipeline.read_parts`, the capture area apart only where it now leaves out more than the slack -; then the picture,
`_compare`: over the span of the units it was caught with the very pixels, where they were or moved as every unit's
box moved, else each frame over its own units' span a picture no sharper - `frames.sharper` - and a thumbnail no
further than CHECK_SAME): the same picture, what it held apart is stored by the page job on show
(`Pipeline.adopt_apart`, under that job's `Provisional`: it lasts once that job's frame is kept) and the page is
lettered from it at once, its read lent as placed on the frame on show (``Entry.rehomed``: moved where that frame's
pixels have the page, with that frame's units); another or a sharper picture, everything it held is thrown away - none
of it was ever stored or shown - and the page is read as new. Turned past again unconfirmed after its check found the
same picture, its entry stays as it was. So the second of the design's guarantees reads, since the owner's choice of
2026-11-29: nothing from a frame never confirmed for good is stored, nor shown, before the check at its page's next
showing found the very picture it was caught from; with catch_on_sight off, nothing of it is read or kept behind the
reader at all.

A page job of normal reading with Auto on still has no gate (`ui.jobs._start_translate` takes one only from the early
start, `ui.live._early_start`) when it is: F5 (`translate_now`); the sharper frame of a page read again
(`ui.live._take_retake`: a viewer that drew the page soft first, when the soft frame was taken - before the viewer is
known to draw so, or a soft frame not seen as soft); a frame taken as settled when the early start is not allowed
(`_early_allowed`: the first key of a viewer that ignores posted keys, pressed for real after a wait - ``turned_at`` -,
the first page of a book that waits for its start - `_translate_pending` -, a page the cache holds whole, also a soft
frame of one, and with early_start off); a frame two looks found alike with no follow under way (`ui.live._look`);
and in Translator mode the completion of a page taken from the cache (`_complete_taken`) and the completions after an
edit (follow = "poll" has no gate at all). Such a page was never confirmed - F5 captures at once, the settle path takes a
frame still changing after SETTLE_TRIES looks, a sharper frame is taken as it comes, no take-back time has passed on a
viewer that draws soft first - and so it is never caught, nor on sight (no gate says whether the viewer held its
frame); turned past, it is no page that went by too fast either, and waits for its next showing.

What is kept of a page caught, in memory only and never written anywhere: when the job had read every page unit it
reads (`PageWork.read_all`), its regions as read (copies taken before the translation changed them) and from them
the text and geometry of what is still to translate (`Pipeline.scanned_of`, a `ScannedUnit` per unit); else the frame
itself, packed without loss (`pageimages.pack`, on a thread of its own) until the backlog's read has read it
(`Pipeline.scan`), then dropped - the regions that read gave kept in its place. Caps: FRAME_CAP_MB of frames (counted
as they are until packed), of the regions' masks and of the marks of the frames caught on sight (MARK_BYTES each)
together, and UNIT_CAP page units, the pages caught on sight waiting for their check counted too; a page that would
pass either first lets go pages caught on sight - the last in the order of work first (`_rank`), never one caught for
good, and for a page caught on sight only those after it (`_make_room`): one let go is told as a page that went by,
"missed", read when shown again -, and is not caught when it would pass it still (regions that would pass it are not
kept: the page is then read again when shown). A page caught on sight costs what one caught for good does, and
20 KB of mark: on the 1240 x 1754 test page 0.27 MB of masks read whole, or its frame - a page turned past before its
read was over - 6.2 MB until packed, 0.15 MB packed.
The backlog is dropped (`drop`) when the window closes, for another book and for another viewer window; pages already
stored stay stored, and nothing more is told of a screen dropped. Auto-translate off, Stop and Tools > Release the
model now pause it (`paused`); the next page job, or Auto-translate on, goes on with it. A translator that does not
answer pauses it too ("no_answer", `follow_silence`: a request of any job's ended without an answer by the rule of
`translate.chat`, asked again and the engine's server started again): it goes on by itself at the next answer of any
request, and with F5 or Auto on (`go_on_after_silence`: asked once more, paused again at the next such end); a
request of its own that ends so is said (``model_status``, the sentence that the translator does not answer), and
never waits for a page job as a failure every request repeats does (`fatal`). The backlog's requests come under that
rule as any request does: the seconds one waited without a byte count with the page on show's (`llama_http.Waits`,
the translator's client's; a turn that stops one keeps them), and its restart takes the step's `Preempt` as a
request's cancel. What one of them tells - a load, the rule's sentences - is the backlog's, not the
page on show's (`in_step`: ``behind`` in the ``model_status`` event): the window says it in its status line only,
never as the page's stage, its badge or its slot (`ui.jobs._model_status`).

A page shown again whose entry holds its regions as read is not read again (`Backlog.lend`, at the job's start: the
frame of the same page units as the capture they came from - `same_units`, the very same boxes: no picture is looked
at there, and a box a few px other may be a page a few px aside -, of its pixel size, nothing a reading depends on
changed since - `Pipeline.read_signature`; a page caught on sight lends what its check placed on the frame on show):
its page job takes copies of them (`PageWork.reuse`), finds
and reads nothing on the frame on show, letters the lines stored at once and asks for the rest only - over the
viewer's current frame, which the window takes as it takes a page the cache does not hold whole (on a viewer that
draws a page soft first: not a frame that looks soft, `ui.live`). A read of the backlog's stopped (by a turn, any
job) leaves its detection and the units read by then (``found``, counted against FRAME_CAP_MB with the frame, let go
with the entry): a page job of that very page takes them and reads the rest, and so does the backlog's own next read
of the frame (`Backlog._resume_of`, under the conditions `lend` has), rather than read it from the start. A page done
- by the backlog, or on show - keeps its regions as read (`Backlog.keep_done`, DONE_CAP_MB, the oldest go first): shown
again, it is lettered from the cache over them, nothing found or read, its bar done throughout (`Tracking._progress`:
a stage told done is never told at work again while the page is on show).

The order of work on the window's single worker (`Backlog.tick`, `Backlog.step`): the page on show first, always - a
step of the backlog is queued only while no page job runs or waits, nothing of a page job is held for its frame
(`Pipeline.behind_allowed`) and the window is idle (not busy, nothing queued, no page of the viewer's followed:
`follows_viewer`); in the hold of a page
job kept for now (the 2 s in which the window may still take its confirmation back on a viewer that draws a page soft
first: `Pipeline.behind_reads_allowed`) a read only, of the nearest page that needs one - it asks the translator
nothing and changes nothing a take-back puts back -, the decision held off while it runs (`Pipeline.holding_decision`;
the worker does not decide that job before such a step, `ui.jobs.next_job`) and stopped as the hold's time is up, the
translations waiting for the decision; then the page
nearest the reader ahead of it, one page at a time (`_next`, chosen anew at each step: the entry with the smallest
`Screen.sight` past the screen on show, or the one last on show, else the smallest of all - the page the reader is
likeliest to turn to next), all it needs in order - its read, then its translation - before the next page; then the
warming of the next page's first request (`Pipeline.warm_soon`). A step is small and stops as soon as a page
or any job comes (`Preempt`: `Pipeline.stop_warm` sets it, and the job queue not being empty does) - a turn from the
window's first capture of the turned page, before it is drawn, and any follow of the viewer as it begins
(`ui.live._turn_seen`, `_stop_behind`): on a computer without a GPU the server's work for a step takes the processor
the window needs to follow the turn (a request asked from its start, its pairs cut back, kept a runner's 4 cores
busy 3 s, and the window drew the turned page 2.6 s after it had captured it). A read stops between
two regions (between the detectors too), a translation between two line requests - the request in flight is given up,
its connection closed -, and the lines answered by then are stored as a page turned away from stores them (the
sequence's host `keeps_answered`: `translate.sequence`). A turn waits for no more than the step under way. A step
that asks the translator has the engine's server compute one priority class below its own until the next request
that is not the backlog's (`asking_behind`: `llama_server.Engine.asking_behind`): the first capture of a turned page
is what stops the step, and on a computer without a GPU the server's prompt at the desktop's priority delayed that
very capture (GitHub's runners: 1.5-3 s, the stand-in viewer drawing 4 and 7 of 10 quick turns, with a request of
700-1000 tokens asked from its start right after a page was done).

Read ahead (``behind_read_ahead`` "on", a setting of the file alone and the default since 2.0.0; "off" is the order
above step for step): as a translation behind the reader begins to ask, the page whose read the next step would be
(`_after`: the next in the same order, when its frame waits to be read) is read on a thread of its own beside it
(`_ReadAhead`): its page units, its detection and every unit's regions - what a read needs of nothing a translation
changes -, the book's character sizes it samples held to it and no cache looked at. One page at a time, never a queue.
The step's `Preempt` stops both at once - the translation between two line requests, the read between two regions
(between the detectors too) -, so a turn waits for the longer of the two, which is what it waits for when it meets a
read step; the page on show has the readers to itself as the step ends, for the worker waits for the read before it ends
any step. Stopped, failed, or its page gone from the backlog (dropped, let go over the caps, caught anew), the read is
thrown away whole, nothing of it kept, and the page is read from its frame later as ever. Once the translation has run
to its end the worker waits for the read, then takes it up as it takes up a read of its own stopped half-way (`_read`
with it: its detection and every unit read, under `_resume_of`'s conditions and with the book's sizes the very ones it
read with - else read as ever), so that only the cache's part is left, as the step after would do it (where the book was
read last put back to where the reader was), the frame let go and the page's translation the next step. Its line in the
analysis log is a read's with ``ahead`` true; the translation it ran beside says what came of it (``ahead_read``) and
the translation of that page that it found the page read (``read_ahead``). Only where the translator runs on the GPU
(`Backlog._reads_ahead`: asked once in the window's session, `translator_on_gpu`): with the translator on the
processor the backlog reads after the translation, as with "off". Measured with `tools/behind_replay.py`
(docs/DEVELOPMENT.md): on a 6 GB card the backlog 13 to 19 % sooner and the page on show no slower; on the processor
the backlog 8 % sooner without turns and 1 % with them, and the page on show's first line later (median 1,697 against
1,554 ms).

The cut of the earlier pairs (``warm_cut`` "on", a setting of the file alone and the default since 2.0.0; "off" is the
order before it): PLaMo's requests start from the earlier pairs, grown to 60 and then cut back to the newest 20
(`translate.base.GrowingContext`, about one request in 50), after which the server holds nothing of the prompt past
the premises and computes some 570 to 800 tokens again (1.5 to 2 s on a 6 GB card). The cut is known as soon as the
last request's pairs were added (`Pipeline.cut_pending`), and its beginning - the premises and the pairs cut back - is
then computed at once, in the steps of the window's own warming (`Pipeline.warm_cut`, `PlamoTranslator.warm_prefix`),
whoever asks next, the page the reader turns to or this work's next translation, finding it computed: a translation of
this work's whose pairs left it pending warms it as it ends, beside the taking up of the page read beside it
(`_CutWarming`: the readers, no request), the worker waiting for the warming after that; a cut left pending otherwise
(a page job's pairs, a warming stopped) is warmed by the next step, as a step of its own (`_warm`), before the page it
would work on; and a page job that finds a cut pending not warmed yet - the one its turn's own stop left (the lines a
translation answered by then kept as earlier pairs), or one whose warming the turn stopped - warms it while its page is
read (`Pipeline.warm_for_page`), its first request computing only what is left. A cut never becomes pending in the
middle of a translation: its run takes the pairs once, as it begins (`GrowingContext.take`), and adds its own as it ends
or is stopped. And a request of this work's whose beginning the server does not hold - after such a cut, after the page
on show's requests with a context element of their own, after a load - has that beginning computed in the same steps
first (`stepped_behind`, `PlamoTranslator.stepped`), the request then computing its glossary and its line alone. Either
way the step's `Preempt` is looked at before every step (about 0.2 to 0.4 s on a 6 GB card), so that a turn waits for
one step in the server, never for one long prompt. The prompts, seeds and sampling are what they are without it; the
answers differ a little all the same, as the server computes the same beginning in other batches (23 of 292 lines in
the measurement, the first answer apart computed from the very prompt, the others' prompts apart through that answer
as one of their earlier pairs: docs/DEVELOPMENT.md). Only where the translator serves its model wholly on the GPU, as
the window's own warming: on the processor a step of 75 to 100 tokens takes 1 to 1.5 s, and nothing changes there.

Developer measuring (`taslation.devmeasure`) changes none of this: a page job gets its `Tracking` as in normal
reading (`tracking_for`), so that a session measures what normal reading does behind the reader, but over the
session's own stores (`Pipeline.measure_stores`): while measuring with none given, or with another cache open
(`Pipeline.foreign_cache`), no page job gets a Tracking and the backlog takes no step (`_allowed`). The backlog is
dropped as the mode begins and as it ends (`ui.measure`), so that nothing caught over the normal cache is stored into
the session's, nor anything of the session's into the normal one. A page caught on sight is worked and checked the
same way, over the session's stores.

The analysis log (`taslation.analysis`, numbers only, kept in a source checkout whether measuring or not) gets, of
this work: a ``turned_past`` line for each page job turned away from while still at work (`Tracking._log_turn`, once
a job) - ``caught`` ("sealed": for good; "on_sight"; or false), ``why`` not for good (`_why_not`: ``no_gate``,
``soft``, ``not_settled``, ``not_confirmed``, ``not_sealed`` - kept for now and taken back, or turned past within its
take-back time -, ``caps``; ``no_units``, a job turned before it had a page unit; ``dropped``, ``no_frame``, the
backlog's refusals; ``other``) and, not caught, why not on sight (``sight_why``: `_sight_why`'s, ``moment``, ``caps``,
``dropped``, ``no_frame``, ``caught_before``), the ms the page was on show from its job's beginning (``shown_ms``: the gate's
``shown_since``, else the Tracking's start) and from its confirmation (``confirmed_ms``; None, never confirmed) to the
turn (``turn_away``'s moment; a frame the window had dropped by then, its ``gone_at``), how long the viewer held its
frame - from the moment it came to the capture to the last moment it was known on show (``frame_held_ms``: what decides
a catch on sight, `PageGate.frame_held_ms`), counted from what (``held_from``: "arrival", "capture" or "job") - and how
long after its job's start it was last known on show (``held_ms``, counted so in the lines before that change too),
by how many looks it was still seen (``seen``), the ms from the last of those looks to the turn
(``seen_to_turn_ms``), from its job's start to the viewer's next frame after the last capture that showed it
(``next_frame_ms``), from the look that captured its frame to its job's start (``frame_ms``: the window's own work on
it first) and from the frame's arrival to that look (``arrival_ms``: how long the window took to look at it) - None
where not known -, its frame's mean fine detail, crispness and soft threshold (``detail``, ``crisp``, ``soft_below``:
None where not judged), whether its decision was held (kept for now); a ``sight_check`` line for each check of a page
caught on sight at its next showing (``kept``, ``why`` - "same", "sharper", "differs", "size", "units", "settings",
"no_mark", "failed" -, ``detail_then`` and ``detail_now``, the ms of the backlog's work thrown away ``thrown_ms``, and
for "size" and "units" what was apart in numbers, `apart_in_numbers`: ``size_then`` and ``size_now``; ``units_then``,
``units_now``, ``unit_why`` - the condition of `same_units` that failed first, "count", "index", "box", "aspect" or
"fingerprint" -, ``unit_at``, the largest box difference ``box_px``, aspect difference ``aspect_diff`` and fingerprint
distance ``distance`` over the units compared, and the distance allowed ``within``) and a ``sight_let_go`` line for each
let go at the caps; a ``behind`` line for each step of the backlog (`_StepLine`: its ``step`` - read, make, translate
-, ``did``, its stage seconds, ``page_done``, ``on_sight`` for a page caught so), never among the pages on show; and on
a page job's line what this work gave it (``lent``: the regions it took, ``read``, ``resume``, ``unchecked`` or
``none``, with ``lent_apart`` - the same numbers - where it was "size" or "units"; ``behind_did``: what the backlog had
done of that screen, ``read``, ``translated``, ``thrown`` - caught on sight, thrown away at its check - or ``none``;
``sight``: what the check of a page caught on sight said). A measuring session keeps each step as ``pNNNN-behind.json``
and the frame a read read (`devmeasure.Session`); `tools/analysis_summary.py` sums them up apart from the pages on show
(`analysis.behind_lines`: caught for good, caught on sight, checked - kept, thrown away -, let go over the caps, never
shown again, and the conditions of other page units that failed, at a check and at a lend).

History: every request of the backlog's, as every request of the page on show, gets the pairs in the order the
requests were made (the translator's `GrowingContext`), so that each extends the one before. (A history in story order,
each request given the pairs of the pages before it in the story, was measured in the stand-in's scenario k and on
OpenMantra and taken out: no better translation, more of the server's time - docs/OFFLINE_VERIFICATION.md.)

Events to the window (through *post*, the window's ``_post``), each with ``reading=True``:

* ``page_stage`` {seq, fingerprint, stage, state, reading}: a screen of normal reading, at every change:
  *seq* the screen's place in the order of first sight in this book and
  session (1, 2, ...), *fingerprint* that of its first page unit, *stage* "read" or "translate", *state* "waiting",
  "working", "done", "failed", "skipped" or "missed" (a page that went by before it could be caught: on show
  SHOWN_AT_LEAST_MS or more, not soft, its frame changed before it was confirmed - or confirmed and not caught -,
  caught neither for good nor on sight, or caught on sight and let go at the caps), and read "merged" {into} for a page
  that went by and was then seen to be the screen *into*. Nothing is told of a frame before it is confirmed, but that
  it went by or was caught on sight - then its stages as its work goes, as a page caught for good's (a page caught on
  sight thrown away at its check is told "waiting", then as its page job goes: never "done" before that job is).
* ``page_on_show`` {seq, reading}: the screen on show changed (None: none of the book's).
* ``backlog`` {pages, lines, paused, dropped, queue, sight, reading}: the backlog's totals changed - the pages caught
  (for good or on sight) and not done yet, the lines still to translate of those read, whether it is paused, and the
  screens that went by too fast to be caught (`missed`, caught neither way or done since); *queue* the seqs of the
  pages caught in the order of work (`_next`'s: the right pane's column, `ui.side_model`), *sight* those of them
  caught on sight; *dropped* True (pages and lines 0) when the backlog was dropped, told before anything else of it,
  the screens then numbered from 1 again. Empty totals are not told before anything was.
* ``page_thumb`` {seq, thumb, reading}: a screen's small picture (`frames.page_thumb`: within THUMB_W x THUMB_H, a
  `frames.Thumb`; 1-5 ms), made (`Backlog.picture`) from the capture its page job holds as its frame is confirmed on
  show (`Tracking._report`), or as it is caught on sight (never confirmed, so never reported): what the right pane's
  column of the pages in play shows. The backlog keeps no picture of it: one made before the screen was told waits on
  its `Screen` until then and goes with the event; the window holds it in memory only, while the page is in play
  (`ui.side_model`). Never written, logged, cached or exported.
* ``page_progress`` {seq, done, total, reading}: a page of the backlog's being translated - the lines answered of the
  lines its step asks for (`_Host.answered`), at the step's start and at every line answered.
"""

from __future__ import annotations

import copy
import hashlib
import logging
import threading
import time
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Callable, Sequence

from . import analysis
from . import linememo
from .messages import Cancelled, message_of
from .pageimages import MB, Packed, pack, unpack

LOG = logging.getLogger(__name__)

FRAME_CAP_MB = 256  # the frames the backlog holds, packed (counted as they are until packed)
UNIT_CAP = 1000  # the page units it holds read (text and geometry)
PICTURES_DEFERRED = 4  # pages turned past whose small pictures wait for the next page's first line (`defer_picture`;
# one more, and the oldest is made at once: its frame is not held longer)
SHOWN_AT_LEAST_MS = 150  # a frame dropped before its confirmation that was on show this long went by as a page
# (`ui.live.LEFT_PAGE_MS`: the time after which the window takes another frame for another page)
MERGE_WITHIN = 2  # a page that went by is the next screen confirmed when their fingerprints are this many times
# ``fingerprint_max_distance`` apart at most (a soft picture of the page, drawn first, and its sharp one)
HOLD_S = 0.0  # a step of the backlog that asks the model waits until the reader has stayed this long on a finished page
WAIT_STEP_S = 0.05  # how often a `Preempt` waited on looks whether a job waits for the worker
CUT_WARM_THREAD = "taslation-warm-cut"  # the thread of a cut's warming as a translation ends (`_CutWarming`)
DONE_CAP_MB = 64  # the regions as read kept of the pages done (`Backlog.keep_done`: a page shown again is read nowhere)
# a page turned past whose frame was not confirmed for good is caught on sight (`Tracking._catch_on_sight`) once its
# frame was known on show this long after it came to the capture (`PageGate.frame_held_ms`, from `PageGate.held_since`:
# the frame's own arrival, `capture.frame_arrived` of the count the look captured it at, `ui.live.Look.came` - known
# with the viewer's frames counted, where no frame came while the capture was taken -; else the start of the look that
# captured it, `PageGate.frame_at`, which comes after the arrival by as long as the window took to look; else the job's
# start): a look of the window's that still found it - before its confirmation (`ui.live._frame_seen`) and after it in
# the recheck (`ui.live._mark_stayed`) -, or, with the viewer's frames counted, the viewer's next frame after the last
# capture that showed it came this long after (`PageGate.shown_until`, `ui.live._frame_left`: up to then it was the
# capture's latest frame, as a look at that moment would have found). From the arrival to the next frame's arrival is
# just how long the frame was the capture's latest, both moments taken alike on the capture's thread. 50 ms of that
# still excludes a frame a turn's animation passes through: the animation draws a new frame at every refresh of the
# screen, 17 ms apart at 60 Hz, and the capture sends one every 16 ms at the most while the lettering lies over the
# viewer (`capture.wgc.FAST_UPDATE_MS`; the window runs only with it, `ui.seethrough.start`), so such a frame is the
# latest for one refresh, two where the viewer misses one - three refreshes in a row with no new frame is a page that
# stopped -; with the frames not counted, a second look (FOLLOW_STEP_MS, 100 ms, after the first) that saw the same
# picture. (At the system's MIN_UPDATE_MS, 50 ms, with no lettering over the viewer, the capture would hold every frame
# of an animation 50 ms: no window runs so.) Until the second change of 2026-11-29 it was counted from the job's start,
# after the window's own work on the frame (its capture, thumbnail, detail, the take: the analysis log's ``frame_ms``,
# 51-60 ms on an owner's viewer): seven pages that viewer had held 81-110 ms from their capture were refused at 27-50 ms
# from their jobs' start (``held_ms``, still in the log). Not lowered, then or now: the two figures are the log's
# (``frame_held_ms``, ``held_ms``), and whatever comes of a page caught on sight is checked at its next showing
HELD_AT_LEAST_MS = 50
CHECK_SAME = 0.5  # (`ui.live.SAME_PICTURE`) the frame shown again is another picture than the one caught on sight when
# their thumbnails over the page units differ by more than this on average (`frames.frames_differ`), each frame's over
# its own page units (their boxes BOX_SLACK_PX apart at most)
PARTS_BYTES = 4096  # what the read's parts of a frame's mark hold, about (`Pipeline.read_parts`: a digest a setting)
MARK_BYTES = 64 * 64 * 4 + 16 * 4 + 16 + PARTS_BYTES  # what a frame's mark holds (`_Mark`: thumbnail, detail, digest)
MARK_WAIT_S = 0.5  # how long the check at a page's showing waits for the mark of its frame still being worked out


def reading_event(window: Any, kind: str, data: dict[str, Any]) -> None:
    """(the window's event pump: `ui.jobs._handle_event`) An event of normal reading's - ``page_stage`` with
    ``reading``, ``page_on_show``, ``backlog``, ``page_thumb``, ``page_progress`` - to the window's handler of it
    (``_on_reading_<kind>``), when it has one; else nothing."""
    handler = getattr(window, f"_on_reading_{kind}", None)
    if handler is not None:
        handler(data)


_STEP = threading.local()  # (``on``: the thread is running a step of the backlog's: `in_step`)


def in_step() -> bool:
    """Whether the calling thread runs a step of the backlog's now (`Backlog.step`): what a request of the translator
    tells (its ``on_status``: a load, a request without an answer) is the backlog's then, which the window says in its
    status line only, never as the page on show's (`ui.jobs._model_status`)."""
    return bool(getattr(_STEP, "on", False))


def follows_viewer(window: Any) -> bool:
    """Whether *window* follows the viewer's frames now (`ui.live.Following.op`: a turned page until it settles, the
    page a key of TASlation's goes to, a page taken from the cache while it is looked at again): no step of the
    backlog's begins meanwhile, and the one under way was stopped as the follow began (`ui.live._stop_behind`)."""
    return getattr(getattr(window, "_following", None), "op", None) is not None


def _foreign(pipeline: Any) -> bool:
    """Whether *pipeline* holds a cache the backlog never touches: developer measuring with a cache that is not the
    session's own (`Pipeline.foreign_cache`, which the window never gives while measuring)."""
    check = getattr(pipeline, "foreign_cache", None)
    try:
        return bool(check()) if callable(check) else False
    except Exception:  # noqa: BLE001 - not known: nothing touched
        return True


def _allowed(pipeline: Any) -> tuple[bool, bool]:
    """Whether the backlog may work now at all, and whether a translation too: everything while nothing of a page
    job is held (`Pipeline.behind_allowed`), a read only in the hold of a page job kept for now
    (`Pipeline.behind_reads_allowed`); nothing while developer measuring holds a cache not the session's own
    (`_foreign`)."""
    if _foreign(pipeline):
        return False, False
    full = bool(pipeline.behind_allowed())
    reads = getattr(pipeline, "behind_reads_allowed", None)
    return full or (bool(reads()) if callable(reads) else False), full


def asking_behind(translator: Any) -> Any:
    """What *translator* asks inside is work behind the reader: its engine's server computes it one priority class
    below its own until a request that is not the backlog's (`ChatTranslator.asking_behind`,
    `llama_server.Engine.asking_behind`); a translator without an engine (echo, a test's stand-in) asks as ever."""
    asking = getattr(translator, "asking_behind", None)
    return asking() if callable(asking) else nullcontext()


class Preempt:
    """The cancel of a step of the backlog: set by `Pipeline.stop_warm` (a page to read, any job: `ui.jobs.next_job`),
    by the window at a turn and as it begins to follow the viewer (`ui.live._stop_behind`) and by Stop; and set by
    itself while *waiting*() says a job waits for the worker. Taken where a `threading.Event` is (`is_set`, `wait`):
    the translator's requests and its restart (`llama_server.Engine.restart`)."""

    def __init__(self, waiting: Callable[[], bool] | None = None) -> None:
        self._event = threading.Event()
        self._waiting = waiting
        self.set_at: float | None = None  # (when it was first seen set: what a turn waited for is measured from it)

    def set(self) -> None:
        if self.set_at is None:
            self.set_at = time.monotonic()
        self._event.set()

    def is_set(self) -> bool:
        if self._event.is_set():
            return True
        waiting = self._waiting
        if waiting is not None and waiting():
            self.set()
            return True
        return False

    def wait(self, timeout: float | None = None) -> bool:
        """As `threading.Event.wait`: True once it is set - a job that comes to wait for the worker is looked for
        every WAIT_STEP_S -, False when *timeout* seconds went by first."""
        end = None if timeout is None else time.monotonic() + max(0.0, float(timeout))
        while not self.is_set():
            left = WAIT_STEP_S if end is None else min(WAIT_STEP_S, end - time.monotonic())
            if left <= 0:
                return False
            self._event.wait(left)
        return True


@dataclass(eq=False)
class Screen:
    """A screen of normal reading (one page or a two-page spread: what is captured and cached as one), as the
    window is told of it. *sight*: its place in the order of first sight (what the order of work goes by); *seq*:
    its number as told (0 until it is told, then 1, 2, ... in the order they are told)."""

    sight: int
    fingerprint: str
    aspect: float
    fingerprints: tuple[str, ...] = ()
    seq: int = 0
    stages: dict[str, str] = field(default_factory=dict)
    missed: bool = False  # (told as gone by, not caught or done since)
    behind_did: str = ""  # (what the backlog did of it last: "read", "translated" - the analysis log's, `Tracking`)
    thumb: Any = None  # (its small picture made before it was told: told with its number, then let go - `picture`)


@dataclass(eq=False)
class Entry:
    """A page turned past and caught: its screen, the viewer window it was captured from, and what is kept of it -
    its frame until read (``raw`` until packed, then ``frame``), or what is still to translate of its page units
    (``units``; ``regions``: as `process` left them, until made units) - and, once read, its regions as read
    (``read``, by unit index: what a page job takes in place of a reading, `Backlog.lend`), with the capture's page
    units, pixel size and `Pipeline.read_signature` (``page_units``, ``size``, ``sig``); ``found``: the detection of a
    read of the backlog's stopped half-way (``read`` then holds the units read by then, and ``aliases`` what
    `Pipeline.scan` noted of their regions: what the backlog's own next read of the frame takes up, `_resume_of`)."""

    screen: Screen
    hwnd: Any
    raw: Any = None  # (PIL image: until packed)
    frame: Packed | None = None
    held_bytes: int = 0  # (what the frame counts against FRAME_CAP_MB)
    regions: list[tuple[Any, list[Any]]] | None = None
    units: list[Any] | None = None
    caught_at: float = field(default_factory=time.monotonic)
    order: int = 0  # (the order it was caught in)
    read: dict[int, tuple[Any, list[Any]]] | None = None
    found: list[Any] | None = None
    page_units: list[Any] = field(default_factory=list)
    size: tuple[int, int] | None = None
    sig: bytes = b""
    kept_bytes: int = 0  # (what the regions kept count against FRAME_CAP_MB: their masks)
    aliases: dict[int, list[Any]] | None = None
    # caught on sight (`Backlog.catch_on_sight`: its frame never confirmed): worked after every page caught for good,
    # what its work would store held apart (``apart``) until the check at the page's next showing compares the frame on
    # show with the one it was caught from (``mark``, worked out on the backlog's thread: ``marking``)
    provisional: bool = False
    mark: "_Mark | None" = None
    marking: Future | None = None  # type: ignore[type-arg]
    mark_bytes: int = 0  # (what its mark counts against FRAME_CAP_MB)
    apart: "_Apart | None" = None
    finished: str = ""  # (its work over: "done", "skipped", "failed" - it waits for its check, `Backlog._unchecked`)
    work_s: float = 0.0  # (the seconds of the backlog's steps on it: what throwing it away wasted)
    adopted: bool = False  # (the check found the same picture: the page job on show took what it held)
    # (adopted: what it read placed on the frame on show - its regions moved where that frame's pixels have the page,
    # with that frame's page units, size and read signature, `Backlog.check_shown` -, what `lend` gives that job and
    # `keep_done` keeps once it is done; None when nothing was read, and again once that job is over undone)
    rehomed: "Entry | None" = None
    # (its read done ahead, beside the translation of the page before it, and handed over as that translation ended
    # - `_ReadAhead`, ``behind_read_ahead`` -: the step that translates it next says it found the page read)
    ahead: bool = False

    def let_go(self) -> None:
        """Everything it holds of the page goes (its screen stays)."""
        self.raw = self.frame = None
        self.held_bytes = 0
        self.read = self.found = self.aliases = None
        self.kept_bytes = 0
        self.apart = self.mark = None
        self.mark_bytes = 0
        self.rehomed = None

    @property
    def unit_count(self) -> int:
        if self.units is not None:
            return len(self.units)
        if self.regions is not None:
            return len(self.regions)
        return 0

    @property
    def lines(self) -> int:
        return sum(len(u.japanese()) for u in self.units) if self.units is not None else 0


def _frame_bytes(image: Any) -> int:
    try:
        w, h = image.size
        return int(w) * int(h) * len(image.getbands())
    except Exception:  # noqa: BLE001
        return 0


def _region_bytes(regions: Any) -> int:
    """What *regions* (TextRegions, or a dict of (unit, regions) by index) hold in arrays: their masks, and those of
    the classical regions that gave them their shapes or that they hold for their bubble until read (``spare``)."""
    if isinstance(regions, dict):
        return sum(_region_bytes(rs) for _u, rs in regions.values())
    total = 0
    for r in regions or ():
        for part in (r, getattr(r, "adopted", None), getattr(r, "after", None), getattr(r, "spare", None)):
            mask = getattr(part, "mask", None)
            total += int(getattr(mask, "nbytes", 0) or 0)
    return total


ASPECT_SLACK = 0.02  # two page units are alike in aspect when theirs differ by this at most (`same_units`)
# The px a side of a page unit's box may lie apart from the same side at the page's next showing for the check of a
# page caught on sight (`Backlog.check_shown`; `lend` and `_resume_of` ask the very same box, the slack 0). On the
# owner's viewer 40 of 47 such checks threw the work away for boxes 1-2 px apart (aspects 0.001-0.002 apart, the
# fingerprints 0-9 bits of the 36 allowed), the page the same: a unit's box is its ink's extent within the paper found
# in the capture area (`fingerprint.content_box`), and the edge rows and columns that just reach the ink's share
# (``rneed``, ``cneed``: 0.3 % of the paper's other side) come and go with a pixel of anti-aliasing, a frame the viewer
# drew again, or a paper box or capture area a few px other (the area is set from the page panels found so far,
# `ui.live._apply_found_margins`, and the strips along its edges, `ui.seethrough.strip_margins`, while no job runs:
# `Pipeline.read_parts`). Not stabilised at the source: the boxes and fingerprints are the keys of everything stored.
# Within the slack the picture decides (`frames.sharper`, the thumbnail against CHECK_SAME), and what was read is
# placed on the frame on show where its pixels say the page lies (`_moves_of`).
BOX_SLACK_PX = 3


def _box_apart(a: Sequence[Any], b: Sequence[Any]) -> int:
    """The largest difference in px between a side of the box *a* and the same side of *b*."""
    return max(abs(int(x) - int(y)) for x, y in zip(tuple(a), tuple(b)))


def _unit_mismatch(a: Any, b: Any, within: int, slack: int = 0) -> str:
    """The first of `same_units`'s conditions the page unit *b* of a capture fails against *a*, in their order: "index",
    "box" (not the very same; with *slack*, a side further than so many px from its own: `_box_apart`), "aspect"
    (further apart than ASPECT_SLACK), "fingerprint" (further than *within* bits); "" when it fails none."""
    from .fingerprint import hamming

    if int(a.index) != int(b.index):
        return "index"
    box_a, box_b = tuple(a.box), tuple(b.box)
    if box_a != box_b and (slack <= 0 or len(box_a) != len(box_b) or _box_apart(box_a, box_b) > slack):
        return "box"
    if abs(float(a.aspect) - float(b.aspect)) > ASPECT_SLACK:
        return "aspect"
    if hamming(a.fingerprint, b.fingerprint) > within:
        return "fingerprint"
    return ""


def same_units(kept: Sequence[Any], units: Sequence[Any], within: int, slack: int = 0) -> bool:
    """Whether the page units *units* of a capture are those *kept* (one by one: the same index and box - with
    *slack*, every side within so many px of its own -, the aspect alike, the fingerprint within *within* bits, as
    `Backlog.screen_for` matches a screen: `_unit_mismatch`, the first unit that fails one ends it)."""
    if not kept or len(kept) != len(units):
        return False
    return not any(_unit_mismatch(a, b, within, slack) for a, b in zip(kept, units))


def units_apart(kept: Sequence[Any], units: Sequence[Any], within: int, slack: int = 0) -> dict[str, Any]:
    """How the page units *units* of a capture stand to those *kept* (`same_units`, with *slack*), in numbers and the
    program's own names for the analysis log: how many each (``units_then``, ``units_now``), the condition that fails
    first (``unit_why``: "count" - none kept, or not as many -, else unit by unit in order the first of
    `_unit_mismatch`'s; "none" when none fails, as `same_units` then says) and at which unit (``unit_at``, its place in
    order; None for "count" and "none"), and over the units compared one by one (those at the same place in either) the
    largest difference of a box's sides in px (``box_px``; *slack* allowed), of the aspects (``aspect_diff``, to 3
    places; ASPECT_SLACK allowed) and of the fingerprints in bits (``distance``), with the distance allowed
    (``within``) - None where none was compared. Nothing of a unit itself."""
    from .fingerprint import hamming

    kept, units = list(kept or ()), list(units or ())
    why, at = ("count", None) if not kept or len(kept) != len(units) else ("", None)
    box_px: int | None = None
    aspect: float | None = None
    distance: int | None = None
    for k, (a, b) in enumerate(zip(kept, units)):
        try:
            sides = list(zip(tuple(a.box), tuple(b.box)))
            if sides and len(tuple(a.box)) == len(tuple(b.box)):
                box_px = max(box_px or 0, max(abs(int(x) - int(y)) for x, y in sides))
        except Exception:  # noqa: BLE001 - only the log's
            pass
        try:
            aspect = max(aspect or 0.0, abs(float(a.aspect) - float(b.aspect)))
        except Exception:  # noqa: BLE001
            pass
        try:
            distance = max(distance or 0, int(hamming(a.fingerprint, b.fingerprint)))
        except Exception:  # noqa: BLE001
            pass
        if not why:
            try:
                failed = _unit_mismatch(a, b, within, slack)
            except Exception:  # noqa: BLE001 - as `same_units` would have raised: named so
                failed = "other"
            if failed:
                why, at = failed, k
    return {"units_then": len(kept), "units_now": len(units), "unit_why": why or "none", "unit_at": at,
            "box_px": box_px, "aspect_diff": None if aspect is None else round(aspect, 3), "distance": distance,
            "within": int(within)}


def _size_of(size: Any) -> list[int] | None:
    """A pixel size (width, height) as the analysis log writes it; None for none."""
    try:
        return [int(v) for v in size] if size is not None else None
    except Exception:  # noqa: BLE001 - only the log's
        return None


def apart_in_numbers(why: str, kept: Sequence[Any], at: Any, units: Sequence[Any], size: Any,
                     within: int, slack: int = 0) -> dict[str, Any]:
    """What `_not_the_same` found apart when it said *why*, in numbers for the analysis log (the ``sight_check`` line of
    `Backlog.check_shown`, a page job's ``lent_apart`` from `Backlog.lend`): for "size" the two pixel sizes
    (``size_then``, *at*; ``size_now``, *size*); for "units" `units_apart` (with the box *slack* the check allowed);
    else nothing."""
    if why == "size":
        return {"size_then": _size_of(at), "size_now": _size_of(size)}
    if why == "units":
        return units_apart(kept, units, within, slack)
    return {}


def _read_parts(pipeline: Any, units: Sequence[Any]) -> dict[str, Any] | None:
    """`Pipeline.read_parts` of *units*; None for a pipeline without it (the check then compares the read signature
    whole) or when it could not be worked out."""
    parts_of = getattr(pipeline, "read_parts", None)
    if not callable(parts_of):
        return None
    try:
        parts = parts_of(list(units))
    except Exception:  # noqa: BLE001 - not known: the signature whole decides
        LOG.debug("backlog: a read's parts could not be worked out", exc_info=True)
        return None
    return dict(parts) if isinstance(parts, dict) else None


def _area_px(then: Any, now: Any) -> int:
    """The largest change in px of a side of the capture area between the margins *then* and *now* (left, top, right,
    bottom); 0 when they are the same or not known."""
    try:
        return max(abs(int(a) - int(b)) for a, b in zip(tuple(then), tuple(now)))
    except Exception:  # noqa: BLE001 - only the log's and the check's: as the same
        return 0


def _parts_apart(then: dict[str, Any], now: dict[str, Any], slack: int) -> list[str]:
    """The names of the parts of `Pipeline.read_parts` that differ between *then* (the frame caught on sight) and *now*
    (the frame on show), in their order: every one that is not the very same, but the capture area (``area``), which
    differs only where it now leaves out more than *slack* px along a side of what it took in then (a margin grown by
    more). An area grown takes in more of the viewer's ground and nothing of the page that was read - a page cut by
    the area then would have its units' boxes grown past the slack, and the check throws it away there ("units") -,
    and the area is set from the page panels seen so far (`ui.live._apply_found_margins`: their union grows as more
    pages are seen, and the strips along its edges are found a few px either way), never by the reader alone - 6 of
    the 47 checks on the owner's viewer were thrown away as "settings" with no setting changed."""
    out: list[str] = []
    for name in [*then, *(n for n in now if n not in then)]:
        a, b = then.get(name), now.get(name)
        if name == "area":
            try:
                if a is not None and b is not None and len(tuple(a)) == len(tuple(b)):
                    if any(int(m) - int(n) > slack for m, n in zip(tuple(b), tuple(a))):
                        out.append(name)
                    continue
            except Exception:  # noqa: BLE001 - not known: apart
                pass
            if a != b:
                out.append(name)
            continue
        if a != b:
            out.append(name)
    return out


def parts_in_numbers(then: dict[str, Any] | None, now: dict[str, Any] | None, slack: int) -> dict[str, Any]:
    """What differs between two `Pipeline.read_parts` (`_parts_apart`), in names and numbers for the analysis log's
    ``sight_check`` line: ``sig_parts``, the parts apart with every setting named ``settings`` once ("settings",
    "area", "notes", "areas", "direction", "layout", "detector", "ocr"), and ``settings_apart``, the names of the
    settings apart (the settings' own field names, never a value), each only when there is one; ``area_px``, the largest
    change of a side of the capture area, whenever it changed (within the slack or not). Nothing without both."""
    if then is None or now is None:
        return {}
    names = _parts_apart(then, now, slack)
    out: dict[str, Any] = {}
    settings = [n.split(".", 1)[1] for n in names if n.startswith("setting.")]
    parts = []
    for n in names:
        part = "settings" if n.startswith("setting.") else n
        if part not in parts:
            parts.append(part)
    if parts:
        out["sig_parts"] = parts
    if settings:
        out["settings_apart"] = settings
    moved = _area_px(then.get("area") or (), now.get("area") or ())
    if moved:
        out["area_px"] = moved
    return out


def _not_the_same(pipeline: Any, kept: Sequence[Any], at: Any, sig: bytes, units: Sequence[Any], size: Any,
                  within: int, slack: int = 0, parts: tuple[dict[str, Any] | None, dict[str, Any] | None] | None = None
                  ) -> str:
    """Why what a read of a capture gave - its page units *kept*, its pixel size *at*, its `Pipeline.read_signature`
    *sig* - is not taken for a reading of a frame of page units *units* and pixel size *size*: "size", "units" (not
    `same_units`, its boxes' sides within *slack* px), "settings" (something a reading depends on changed since); ""
    when it is (`Backlog.lend`, `Backlog._resume_of`: the slack 0, the signature whole; `Backlog.check_shown`: the
    slack BOX_SLACK_PX and, with *parts* (`Pipeline.read_parts` then and now), those part by part, `_parts_apart`; what
    was apart, in numbers: `apart_in_numbers`, `parts_in_numbers`)."""
    if at is None or tuple(at) != tuple(size):
        return "size"
    if not same_units(kept, list(units), within, slack):
        return "units"
    if parts is not None and parts[0] is not None and parts[1] is not None:
        return "settings" if _parts_apart(parts[0], parts[1], slack) else ""
    try:
        same = bool(sig) and sig == pipeline.read_signature(list(units))
    except Exception:  # noqa: BLE001 - not known: read as ever
        same = False
    return "" if same else "settings"


class _Recording(deque):  # type: ignore[type-arg]
    """The pairs a request of a translator that does not grow them starts from (a deque), with those added to it
    since (``added``)."""

    def __init__(self, pairs: Any = (), maxlen: int | None = None) -> None:
        super().__init__(pairs, maxlen=maxlen)
        self.added: list[tuple[str, str]] = []

    def extend(self, pairs: Any) -> None:  # type: ignore[override]
        pairs = list(pairs)
        self.added.extend(pairs)
        super().extend(pairs)

    def append(self, pair: Any) -> None:  # type: ignore[override]
        self.added.append(pair)
        super().append(pair)


def _stopped_without_a_request() -> None:
    """(a translation of the backlog's, `Backlog._translate_page` and `_translate_apart`, its units not all complete
    and its step's stop set) The step stopped, as one stopped in a request is: `Cancelled`, the page left in the
    backlog, what was answered by then stored, its translation taken up at a later step. `translate_units` returns
    without a request's `Cancelled` where the stop is set before its run's first request - a turn, or a job waiting
    for the worker, as the translation begins - or between storing the run's answers and asking again for the lines
    still missing. Before, such a page was finished as "failed": out of the backlog, never translated behind the
    reader, read again only when shown (ci/linux-24: on GitHub's macOS runner a turn met a translation as it began,
    and tools/behind_replay.py's pass finished 2 of its 3 pages)."""
    raise Cancelled()


class _Host:
    """The host of `translate.sequence.translate_units` for a page of the backlog: its requests stopped by *stop*
    (`Preempt`), what was answered by then kept (``keeps_answered``), each unit stored as it completes
    (`Pipeline.commit_unit`)."""

    keeps_answered = True

    def __init__(self, pipeline: Any, stop: Any, lock: Any) -> None:
        self.pipeline = pipeline
        self.progress = SimpleNamespace(answering=0)
        self._stop = stop
        self._fatal: Any = None
        self._storing = lock
        self.failed: list[Any] = []
        self.left: list[Any] = []
        self.complete: set[int] = set()
        self.final: set[int] = set()
        self.stored = 0  # lines stored
        self.answered = 0  # lines answered in the step's requests (a line asked again in a new request: again)
        # (the right pane's progress: called with the lines done - answered or stored, the more - at each of either;
        # the caller keeps it within the step's lines)
        self.on_line: Callable[[int], None] | None = None

    def _translate_units(self, units: list[Any], recent: Any, notes_text: str, upcoming: list[str], language: str,
                         depth: int = 0) -> None:
        from .translate.sequence import translate_units

        translate_units(self, units, recent, notes_text, upcoming, language, depth)

    def _note(self, note: Any) -> None:
        LOG.debug("backlog: %s", getattr(note, "code", "note"))

    def _failed(self, error: Any) -> None:
        self.failed.append(error)

    def _reask_failed(self, e: Exception) -> bool:
        from .translate.base import worth_asking_again
        from .translate.sequence import fatal

        error = message_of(e)
        self._failed(error)
        if fatal(error):
            self._fatal = error
            return False
        return not self._stop.is_set() and worth_asking_again(error)

    def _leave_for_reading(self, units: Sequence[Any]) -> None:
        self.left.extend(units)

    def _on_slow(self, seconds: float) -> None:
        return None

    def _answered(self, answered: set[int], k: int, count: int) -> None:
        if 0 <= k < count:
            fresh = k not in answered
            answered.add(k)
            if fresh:
                self.answered += 1
                self._lines_done()

    def _lines_done(self) -> None:
        """`on_line` with the lines done by now."""
        if self.on_line is not None:
            try:
                self.on_line(max(self.answered, self.stored))
            except Exception:  # noqa: BLE001 - the pane's progress never stops a translation
                pass

    def _model_loaded(self) -> None:
        return None

    def _store_unit(self, unit: Any, texts: dict[int, str], flags: dict[int, list[str]], fresh: int,
                    large: dict[int, tuple[int, int, float]] | None = None) -> bool:
        with self._storing:
            complete = (self.pipeline.commit_unit(unit, dict(texts), {i: list(f) for i, f in flags.items()},
                                                  dict(large)) if large
                        else self.pipeline.commit_unit(unit, dict(texts), {i: list(f) for i, f in flags.items()}))
        self.stored += fresh
        if complete:
            self.complete.add(id(unit))
        self._lines_done()
        return bool(complete)

    def _units_final(self, units: Sequence[Any]) -> None:
        self.final.update(id(u) for u in units)


# ---------------------------------------------------------------------- a page caught on sight
@dataclass(eq=False)
class _Mark:
    """What the frame of a page caught on sight looked like (`Backlog.catch_on_sight`, worked out on the backlog's
    thread of its own: `Backlog._mark`): what the check at the page's next showing compares the frame on show with
    (`Backlog.check_shown`) - the capture's page units, pixel size, read signature and its parts by name (*parts*,
    `Pipeline.read_parts`: what the check compares one by one and names when one differs; None for a pipeline without
    them, the signature then compared whole, as `lend` compares it), and over the span of those units (*box*) its
    thumbnail (`frames.thumbnail`), its fine detail (`frames.detail`, what the window tells a sharper frame of a page
    by) and a digest of its pixels. No picture is kept but the thumbnail."""

    units: list[Any]
    size: tuple[int, ...]
    sig: bytes
    box: tuple[int, int, int, int] | None
    thumb: Any
    detail: Any
    digest: bytes
    parts: dict[str, Any] | None = None

    @property
    def nbytes(self) -> int:
        parts = sum(len(k) + (len(v) if isinstance(v, bytes) else 32) for k, v in (self.parts or {}).items())
        return (int(getattr(self.thumb, "nbytes", 0) or 0) + int(getattr(self.detail, "nbytes", 0) or 0)
                + len(self.digest) + parts)


def _span(units: Sequence[Any]) -> tuple[int, int, int, int] | None:
    """The box over every page unit of *units* (their content boxes in capture coordinates); None without one."""
    boxes = [tuple(int(v) for v in u.box) for u in units if getattr(u, "box", None) is not None]
    if not boxes:
        return None
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _digest_of(part: Any) -> bytes:
    """A digest of the pixels of *part* (a picture: `_Mark`)."""
    rgb = part if part.mode == "RGB" else part.convert("RGB")
    return hashlib.blake2b(rgb.tobytes(), digest_size=16).digest()


def _look_of(image: Any, box: tuple[int, int, int, int] | None) -> tuple[Any, Any, bytes]:
    """*image*'s part *box*: its thumbnail, its fine detail and a digest of its pixels (`_Mark`)."""
    from .frames import detail, thumbnail

    part = image.crop(box) if box is not None else image
    return thumbnail(part), detail(part), _digest_of(part)


def _translation_of(then: Sequence[Any], now: Sequence[Any]) -> tuple[int, int] | None:
    """(dx, dy) when the box *now* is the box *then* moved by it, every side by as much; None when it is not (a side
    of its own apart: the ink's edge found a pixel other, the page where it was)."""
    a, b = tuple(int(v) for v in then), tuple(int(v) for v in now)
    if len(a) != 4 or len(b) != 4:
        return None
    dx, dy = b[0] - a[0], b[1] - a[1]
    return (dx, dy) if (b[2] - a[2], b[3] - a[3]) == (dx, dy) else None


def _moves_of(kept: Sequence[Any], units: Sequence[Any]) -> dict[int, tuple[int, int]]:
    """Where the page lies on a frame of page units *units* against the frame of *kept* (the same units: `same_units`
    with the slack) as their boxes alone tell it: by unit index, the (dx, dy) a unit's box moved by, every side by as
    much (`_translation_of`); a unit whose box did not move, or moved by a side alone, is not in it (a box whose side
    alone is apart is an edge read a pixel other, its page where it was)."""
    out: dict[int, tuple[int, int]] = {}
    for a, b in zip(kept, units):
        try:
            move = _translation_of(a.box, b.box)
        except Exception:  # noqa: BLE001 - not known: where it was
            move = None
        if move is not None and move != (0, 0):
            out[int(b.index)] = move
    return out


def _one_move(moves: dict[int, tuple[int, int]], units: Sequence[Any]) -> tuple[int, int] | None:
    """The move of every unit of *units* when it is one and the same (`_moves_of`), else None."""
    every = {moves.get(int(u.index)) for u in units}
    if len(every) != 1:
        return None
    move = next(iter(every))
    return move if move is not None else None


def _moved_box(box: tuple[int, int, int, int], move: tuple[int, int]) -> tuple[int, int, int, int]:
    return (box[0] + move[0], box[1] + move[1], box[2] + move[0], box[3] + move[1])


def _rehomed_regions(read: dict[int, tuple[Any, list[Any]]] | None, found: list[Any] | None,
                     units: Sequence[Any], moves: dict[int, tuple[int, int]]
                     ) -> tuple[dict[int, tuple[Any, list[Any]]], list[Any] | None]:
    """What a read of the frame a page was caught on sight from gave (*read*, by unit index; *found*, the detection of
    a read stopped half-way), placed on the frame on show of page units *units*: each unit's regions moved by its move
    (*moves*, `_moves_of`: page coordinates, every box, outline and character box of a region, `regions.move_regions`),
    in copies - one copy of them all, what one region points at staying with the copy; the very ones when nothing
    moves -, and each unit read given as the frame's own unit of its index."""
    from .regions import move_regions

    own = {int(u.index): u for u in units}
    if moves:
        read, found = copy.deepcopy((read or {}, found))
        one = _one_move(moves, units)  # (the page moved as a whole: every region by it, whatever unit it is told of)
        seen: set[int] = set()
        for i, (_unit, regions) in read.items():
            move = one or moves.get(int(i))
            if move:
                move_regions(regions, *move, seen=seen)
        for r in found or ():
            move = one or moves.get(int(getattr(r, "unit", 0) or 0))
            if move:
                move_regions([r], *move, seen=seen)
    return {i: (own.get(int(i), unit), regions) for i, (unit, regions) in (read or {}).items()}, found


def _compare(mark: _Mark, image: Any,
             units: Sequence[Any]) -> tuple[str, float | None, str, dict[int, tuple[int, int]]]:
    """The frame on show (*image*, of page units *units*: `same_units` with the slack against the mark's) held against
    the frame a page was caught on sight from (*mark*), as `Backlog.check_shown` holds them: what it says ("same",
    "sharper", "differs"), the mean fine detail of the frame on show (the mark's when its pixels were found), how it
    was found the same ("pixels": the very pixels over the span of the units it was caught with, where they were -
    the page where it was, whatever box its edges gave now -; "moved": the very pixels over that span moved as every
    unit's box moved, each side by as much - the page moved as a whole -; "look": each frame over its own units' span
    no sharper and its thumbnail within CHECK_SAME; "" when not) and the moves of what it read (`_moves_of`: none for
    "pixels"; for "look" each unit whose box moved every side by as much, by that). The very pixels are a digest's
    few ms; the look is the window's own test of a frame that changed (`ui.live`), the boxes 1-2 px apart a
    thumbnail of 64 x 64 never sees."""
    from .frames import detail as detail_of
    from .frames import frames_differ, sharper, thumbnail

    box = mark.box
    part = image.crop(box) if box is not None else image
    if _digest_of(part) == mark.digest:  # (the very pixels: nothing more to look at, a few ms)
        return "same", _mean(mark.detail), "pixels", {}
    moves = _moves_of(mark.units, units)
    one = _one_move(moves, units)
    if one is not None and box is not None:
        moved = _moved_box(box, one)
        w, h = image.size
        if moved[0] >= 0 and moved[1] >= 0 and moved[2] <= w and moved[3] <= h \
                and _digest_of(image.crop(moved)) == mark.digest:
            return "same", _mean(mark.detail), "moved", moves
    own_box = _span(units)
    own = image.crop(own_box) if own_box is not None else image
    detail = detail_of(own)
    now = _mean(detail)
    # (as the window tells a frame that moved: sharper, or further than SAME_PICTURE, `ui.live`)
    if sharper(mark.detail, detail):
        return "sharper", now, "", {}
    if frames_differ(mark.thumb, thumbnail(own), CHECK_SAME):
        return "differs", now, "", {}
    return "same", now, "look", moves


def _mean(values: Any) -> float | None:
    import numpy as np

    try:
        return float(np.mean(values)) if values is not None and np.size(values) else None
    except Exception:  # noqa: BLE001 - only the log's
        return None


@dataclass(eq=False)
class _Apart:
    """What the work on a page caught on sight gave that would last, held apart from every store until the check at
    the page's next showing hands it to that showing's page job (`Pipeline.adopt_apart`) or throws it away - in memory
    only, never written, nowhere the window or a page job looks: the translations of its regions (``texts``: by the
    region's id, the region, the translation as answered, its review flags, the part set larger), the lines its
    requests would keep for reuse (``lines``: by scope and key), the names its translator learnt (``names``), the
    character sizes its read sampled (``sizes``), the pairs its requests answered (``pairs``), its line tally
    (``reused``, ``asked``) and the lines the translator counted as asked for again (``draws``, of the translator
    ``translator``: its id) - the translator's own count put back as it was after each step."""

    texts: dict[int, tuple[Any, str, list[str], Any]] = field(default_factory=dict)
    lines: dict[tuple[str, str], str] = field(default_factory=dict)
    names: list[tuple[str, str]] = field(default_factory=list)
    sizes: list[float] = field(default_factory=list)
    pairs: list[tuple[str, str]] = field(default_factory=list)
    reused: int = 0
    asked: int = 0
    draws: dict[str, int] = field(default_factory=dict)
    translator: int = 0


class _ApartLines(linememo.SeriesLines):
    """The lines a translation of a page caught on sight reuses: the book's and its series' found as ever, and what it
    keeps held in *kept* (`_Apart.lines`) - found by its own later requests, never put in the book's memo."""

    def __init__(self, own: Any, others: Sequence[Any], kept: dict[tuple[str, str], str]):
        super().__init__(own, others)
        self._kept = kept

    def find(self, scope_name: str, key: str) -> Any:
        found = super().find(scope_name, key)
        if found is not None and found.edited:
            return found
        text = self._kept.get((scope_name, key))
        return linememo.Entry(text) if text is not None else found

    def put(self, scope_name: str, key: str, text: str, edited: bool = False) -> bool:
        if self._kept.get((scope_name, key)) == text:
            return False
        self._kept[(scope_name, key)] = text
        return True


def _names_apart(names: Any, apart: _Apart) -> Any:
    """A copy of the book's *names* (`BookNames`) for a translation of a page caught on sight: it learns as the book's
    would, and notes each pair it learns from in *apart* (``names``), for the check to give the book's."""
    if names is None:
        return None
    lock = getattr(names, "_lock", None)
    with lock if lock is not None else nullcontext():
        state = {k: copy.copy(v) for k, v in vars(names).items() if k != "_lock"}
    twin = copy.copy(names)
    twin.__dict__.update(state)
    learn = twin.learn

    def noted(source: str, translation: str) -> None:
        apart.names.append((str(source), str(translation)))
        learn(source, translation)

    twin.learn = noted
    return twin


class _ApartPipeline:
    """The pipeline as the translation of a page caught on sight sees it (`Backlog._translate_apart`, its host's
    ``pipeline``): the same in all it reads - its translator, settings, sheet and checks, the cache as it is - while
    what that translation would change that lasts is held in *apart* (`_Apart`): the lines kept for reuse
    (``series_lines``, `_ApartLines`), the names its translator learns (`premises`: a copy of the book's names,
    `_names_apart`), the session's line tally (a `linememo.Tally` of its own), and the pages' pairs its requests start
    from read without cutting them (`context_pairs`). Nothing is set on the pipeline through it."""

    def __init__(self, pipeline: Any, apart: _Apart) -> None:
        self.__dict__["_pipeline"] = pipeline
        self.__dict__["_apart"] = apart
        self.__dict__["line_tally"] = linememo.Tally()
        self.__dict__["_names"] = _names_apart(getattr(pipeline, "book_names", None), apart)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.__dict__["_pipeline"], name)

    def __setattr__(self, name: str, value: Any) -> None:
        self.__dict__[name] = value  # (its own, never the pipeline's)

    @property
    def series_lines(self) -> Any:
        p = self.__dict__["_pipeline"]
        own = getattr(getattr(p, "cache", None), "lines", None)
        if own is None:
            return None
        held = getattr(p, "series_lines", None)
        others = list(held.others) if held is not None and getattr(held, "own", None) is own else []
        return _ApartLines(own, others, self.__dict__["_apart"].lines)

    def premises(self) -> Any:
        from .translate.renderings import NamedPremises

        notes = self.__dict__["_pipeline"].premises()
        return NamedPremises(str(notes), getattr(notes, "sheet", None), self.__dict__["_names"])

    def context_pairs(self) -> list[tuple[str, str]]:
        from .translate.base import GrowingContext, context_fits, grows_context

        p = self.__dict__["_pipeline"]
        grown = getattr(p, "_grown", None)
        if grows_context(p.translator) and isinstance(grown, GrowingContext):
            return grown.peek(context_fits(p.translator, p.premises()))  # (`take` would cut them)
        return list(p.context_pairs())


class _ApartHost(_Host):
    """The host of `translate.sequence.translate_units` for a page caught on sight: as `_Host`, but a unit is never
    stored - the translations of its regions are held in *apart* (`_Apart.texts`), which ones `Pipeline.commit_unit`
    would take (`Pipeline.real_translation`), and it is complete when every one of its regions has one."""

    def __init__(self, pipeline: Any, stop: Any, lock: Any, apart: _Apart) -> None:
        super().__init__(pipeline, stop, lock)
        self.apart = apart

    def _store_unit(self, unit: Any, texts: dict[int, str], flags: dict[int, list[str]], fresh: int,
                    large: dict[int, tuple[int, int, float]] | None = None) -> bool:
        complete = True
        with self._storing:
            for i, r in enumerate(unit.japanese()):
                raw = texts.get(i) or ""
                if raw.strip() and self.pipeline.real_translation(r.source_text, raw.strip()):
                    self.apart.texts[id(r)] = (r, raw, list((flags or {}).get(i, [])), (large or {}).get(i))
                elif id(r) not in self.apart.texts:
                    complete = False
        self.stored += fresh
        if complete:
            self.complete.add(id(unit))
        self._lines_done()
        return complete


def _sight_why(gate: Any, settings: Any) -> str:
    """Why a page turned past whose frame was not confirmed for good is not caught on sight: "off" (the settings'
    ``catch_on_sight``), "no_gate", "keys" (a gate of the following of the turns, `ui.turnfollow`: a page it leaves is
    caught for good from the frame the turn secured, or not at all), "soft" (its frame looked soft), "taken_back" (a
    sharper picture of the page came after its confirmation), "not_held" (its frame not known on show
    HELD_AT_LEAST_MS after it came to the capture - no look of the window's found it then, nor did the viewer's next
    frame come only then, `PageGate.frame_held_ms`: a frame a turn passed through); "" when it is."""
    if not bool(getattr(settings, "catch_on_sight", True)):
        return "off"
    if gate is None:
        return "no_gate"
    if getattr(gate, "follows", "") == "keys":
        return "keys"
    if _soft(gate):
        return "soft"
    if getattr(gate, "gone_by", "") == "taken back":
        return "taken_back"
    held = getattr(gate, "frame_held_ms", None)
    if not isinstance(held, (int, float)) or isinstance(held, bool) or held < HELD_AT_LEAST_MS:
        return "not_held"
    return ""


class _StepLine:
    """The analysis log's line of one step of the backlog's (`taslation.analysis`: ``"type": "behind"``, numbers only;
    nothing while the log is off), begun on the worker as the step begins - what is timed on the thread while it runs
    is the step's, never a page on show's - and written as it ends. Developer measuring keeps beside it what the step
    had of the page (`devmeasure.Session`, in the session's folder alone: the frame a read read, the regions read),
    which the line itself counts nothing of."""

    def __init__(self, pipeline: Any, what: str, entry: Entry | None) -> None:
        settings = getattr(pipeline, "settings", None)
        self.margins = getattr(settings, "margins", None)
        self.page = analysis.begin(None, self.margins, behind=what)
        self.what = what
        self.t0 = time.perf_counter()
        self.timings: dict[str, float] | None = None  # (s by stage: a read's, `Pipeline.scan`'s)
        self.frame: Any = None
        self.regions: list[Any] | None = None
        if entry is None:  # (a warming of the cut, ``warm_cut``: no page of its own, `Backlog._warm`)
            return
        self.note(screen=int(entry.screen.seq or 0), units=entry.unit_count, lines=entry.lines)
        if entry.provisional:
            self.note(on_sight=True)  # (a page caught on sight: its work held apart until its check)

    @property
    def keeps(self) -> bool:
        """Whether developer measuring keeps the step's page (its frame, its regions)."""
        return self.page is not None and self.page.keep is not None

    def note(self, **facts: Any) -> None:
        if self.page is not None:
            self.page.facts.update(facts)

    def look(self, image: Any) -> None:
        """(a read) The frame read: its pixel size and coarse look in the line (`analysis.frame`), and the frame kept
        where developer measuring keeps the step."""
        if self.page is None:
            return
        import numpy as np

        analysis.frame(np.asarray(image), self.margins)  # (the step's page: timed on this thread since `__init__`)
        if self.keeps:
            self.frame = image

    def end(self, did: str, page_done: bool) -> None:
        if self.page is None:
            return
        outcome = {"stopped": "cancelled", "failed": "failed", "": "none"}.get(did, "done")
        self.note(did=did or "none", page_done=bool(page_done))
        timings = self.timings if self.timings else {self.what: time.perf_counter() - self.t0}
        kept = (SimpleNamespace(original=self.frame, image=None, regions=list(self.regions or ()))
                if self.keeps and (self.frame is not None or self.regions) else None)
        analysis.end(self.page, None, outcome=outcome, timings=timings, kept=kept)


def reads_ahead(pipeline: Any) -> bool:
    """Whether the setting has the work behind the reader read the next page beside a translation (``behind_read_ahead``
    "on", the default since 2.0.0: `_ReadAhead`) - which it does only where the translator runs on the GPU as well
    (`Backlog._reads_ahead`, `translator_on_gpu`). Settings without the field - a stand-in's, never the program's - read
    none."""
    return getattr(getattr(pipeline, "settings", None), "behind_read_ahead", "off") == "on"


def translator_on_gpu(settings: Any) -> bool:
    """Whether the translation program translates on the GPU for *settings* (`translate.models.on_gpu`:
    ``translator_device``, else the card and the judgement at the start); False where that cannot be told. It looks at
    the card (NVML): the backlog asks it once in its life, the window's session (`Backlog._reads_ahead`)."""
    try:
        from .translate.models import on_gpu

        return bool(on_gpu(settings))
    except Exception:  # noqa: BLE001 - not known: taken as the processor, where nothing is read ahead
        return False


def warms_cut(pipeline: Any) -> bool:
    """Whether the setting has the work behind the reader warm a cut of the earlier pairs and step its requests
    (``warm_cut`` "on", the default since 2.0.0: `Backlog._warm`, `stepped_behind`) - which they do only where the
    translator serves its model wholly on the GPU (`PlamoTranslator.warm_prefix`, `Pipeline.warm_cut`: on the processor
    a step of 75 to 100 tokens takes 1 to 1.5 s, and nothing is warmed there, as the window's own warming). Settings
    without the field - a stand-in's, never the program's - warm nothing."""
    return getattr(getattr(pipeline, "settings", None), "warm_cut", "off") == "on"


def _warms_cut(pipeline: Any) -> bool:
    """(`Backlog._step`) Whether a cut pending is to be warmed before the step's page (`warms_cut`,
    `Pipeline.cut_to_warm`: pending, not warmed yet, the model on the GPU); False for a pipeline without it (a test's
    stand-in) and where asking fails."""
    if not warms_cut(pipeline):
        return False
    pending = getattr(pipeline, "cut_to_warm", None)
    try:
        return bool(pending()) if callable(pending) else False
    except Exception:  # noqa: BLE001 - not known: the step's page as ever
        LOG.debug("backlog: whether a cut is pending could not be told", exc_info=True)
        return False


def stepped_behind(pipeline: Any, translator: Any) -> Any:
    """(a translation of the backlog's, ``warm_cut`` "on") What *translator* asks inside on this thread has the
    beginning of its prompt computed in the warming's steps first where the server does not hold it
    (`PlamoTranslator.stepped`: after a cut of the earlier pairs, after the page on show's requests with a context of
    their own, after a load), so that a turn waits for one step and never for one long prompt; a translator without it
    (the chat translators, echo, a test's stand-in) asks as ever, and so does every translator with "off"."""
    stepped = getattr(translator, "stepped", None)
    return stepped() if warms_cut(pipeline) and callable(stepped) else nullcontext()


class _CutWarming:
    """(``warm_cut`` "on": `Backlog._translate`) The cut of the earlier pairs a translation's own pairs left pending,
    warmed as soon as that translation ends: its beginning taken on the worker (`Pipeline.cut_beginning`, while nothing
    changes the book's names), computed on a thread of its own (`Pipeline.warm_cut`, one class below the desktop as the
    translation was: `asking_behind`) while the worker waits for the page read beside the translation and takes it up
    (`Backlog._end_ahead`: the readers and the cache, no request); then the worker waits for the warming (``doing``
    "warm"). The step's `Preempt` - a turn, any job - is looked at before each of its steps, so that a turn waits for
    the step in the server at the most, and a warming stopped is taken up by a later step while the cut is still pending
    (`Backlog._warm`, from what the server holds). Before, the warming was the next step's, after the read's taking up
    and the window's next look: a turn that came meanwhile found the cut pending and nothing warmed (2026-12-03). What
    it did goes on the translation's line (``warm_why``, ``warm_steps``, ``warm_tokens``, ``warm_left``, ``warm_ms``:
    the warming's own time; the stage ``warm``: what the worker waited for it after the taking up) and into
    `Backlog.warms` as a step of its own counts there; a turn that came meanwhile is counted in ``waits`` to the end of
    the step the warming had in the server."""

    def __init__(self, backlog: "Backlog", pipeline: Any, stop: "Preempt") -> None:
        self.backlog, self.pipeline, self.stop = backlog, pipeline, stop
        beginning = getattr(pipeline, "cut_beginning", None)
        try:
            self.key = beginning() if callable(beginning) else None
        except Exception:  # noqa: BLE001 - not known: nothing warmed here (a later step looks again)
            LOG.debug("backlog: the cut's beginning could not be taken", exc_info=True)
            self.key = None
        self.facts: dict[str, Any] = {}
        self.failed = False
        self.began = self.ended = 0.0
        self.thread = threading.Thread(target=self._run, name=CUT_WARM_THREAD, daemon=True)

    def start(self) -> "_CutWarming | None":
        """The warming begun; None, and nothing begun, without a beginning to warm."""
        if self.key is None:
            return None
        self.began = self.ended = time.perf_counter()
        self.thread.start()
        return self

    def _run(self) -> None:
        try:
            with asking_behind(self.pipeline.translator):
                self.facts = dict(self.pipeline.warm_cut(self.stop, self.key) or {})
        except Exception:  # noqa: BLE001 - never a box over the book: the next request computes what was not warmed
            self.failed = True
            LOG.exception("backlog: a warming of the cut failed")
        finally:
            self.ended = time.perf_counter()

    def end(self) -> None:
        """(the worker, the read beside the translation taken up or thrown away) The warming waited for and said."""
        b = self.backlog
        b.doing = "warm"
        waited_from = time.perf_counter()
        self.thread.join()
        waited = time.perf_counter() - waited_from
        did = "failed" if self.failed else "stopped" if self.facts.get("why") == "stopped" else "warmed"
        with b._lock:
            b.warms[did] = b.warms.get(did, 0) + 1
        if self.stop.set_at is not None:  # (a turn, a job: what it waited for - the read, its taking up, a step)
            b.last_wait = time.monotonic() - self.stop.set_at
            b.waits.append(b.last_wait)
        line = b._line
        if line is None:
            return
        line.note(warm_why=str(self.facts.get("why") or ("failed" if self.failed else "done")),
                  warm_steps=int(self.facts.get("steps") or 0), warm_tokens=int(self.facts.get("tokens") or 0),
                  warm_left=int(self.facts.get("left") or 0), warm_ms=round(1000.0 * (self.ended - self.began), 1))
        timings = dict(line.timings) if line.timings else {"translate": self.began - line.t0}
        timings["warm"] = waited
        line.timings = timings


class _AheadRefused(Exception):
    """(`_ReadAhead.resume`) What a read ahead gave is not taken: the page is read from its frame as ever (*why*)."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


class _Either:
    """Set once either of two is (`check_cancel` asks ``is_set``): the step's `Preempt`, or a read ahead's own end."""

    def __init__(self, a: Any, b: threading.Event) -> None:
        self.a, self.b = a, b

    def is_set(self) -> bool:
        return self.b.is_set() or self.a.is_set()


class _ReadAhead:
    """The read of the page the backlog would read next (`Backlog._after`), on a thread of its own while the page
    before it is translated (``behind_read_ahead`` "on": `Backlog._translate`), in two parts:

    * beside the translation (``_run``, this thread): what a read of the frame needs of nothing the translation changes
      - its page units, its detection (`Pipeline._detect_kept`), every unit's regions read, ordered and given their
      rooms - by `Pipeline.scan` with nothing that lasts changed (``apart``: the character sizes it samples held to it,
      its own added to the book's as they were - `_HeldSizes` -, no page recorded in the book's order) and no cache
      looked at (*skip_cached* False: the cache is the translation's, on the worker); stopped between two regions
      (between the detectors too) by the step's `Preempt` - a turn, any job - or by its own end (``stop``). Its line in
      the analysis log is a read's (``"type": "behind"``, ``step`` "read") with ``ahead`` true, begun on this thread so
      that what is timed here is its own, never the translation's, and ended as the read ends;
    * as the translation ends, on the worker (`Backlog._end_ahead`): the backlog's own read of the frame
      (`Backlog._read`) takes it up as it takes up a read stopped half-way (`resume`: its detection and every unit read,
      under `_resume_of`'s conditions and with the book's sizes the very ones it read with), so that only the cache's
      part is left - the page units looked up and matched, as a read of the frame does it then -, and the step that
      comes next translates the page.

    Nothing the translation does is read here: the page's pixels, the settings, the readers and their memos, the
    book's sizes - none of which a translation changes. The readers have one user at a time, as with a spread's next
    unit read beside (`pipeline.ReadBeside`): the worker reads no region while it translates, and it waits for this
    thread before its step ends. Held meanwhile: the reading (``keep``: the page units, the detection, the regions read)
    and the samples - no copy of the frame beyond the one being read, which goes as the read ends."""

    def __init__(self, backlog: "Backlog", pipeline: Any, entry: Entry, preempt: Any) -> None:
        self.backlog, self.pipeline, self.entry = backlog, pipeline, entry
        self.stop = threading.Event()  # (its own end: the translation stopped or failed, its page gone)
        self.cancel = _Either(preempt, self.stop)
        self.keep = SimpleNamespace(units=None, found=None, read={}, aliases={})
        self.held = SimpleNamespace(sizes=[])  # (`Pipeline.scan`'s *apart*: the samples it took, until handed over)
        self.base: Any = None  # (the book's sizes it read with: handed over only while they are those still)
        self.size: tuple[int, int] | None = None
        self.sig = b""
        self.complete = False  # (read whole: every page unit read)
        self.why = ""  # (not read whole: "stopped", "failed", "no_frame")
        self.read_s = 0.0
        self.thread = threading.Thread(target=self._run, name="taslation-backlog-ahead", daemon=True)

    def start(self) -> "_ReadAhead":
        self.thread.start()
        return self

    def _run(self) -> None:
        from .pipeline import READ_BESIDE_PRIORITY

        if READ_BESIDE_PRIORITY is not None:  # (as a unit read beside, and the worker: normal - `ReadBeside`)
            try:
                from .threads import set_priority

                set_priority(READ_BESIDE_PRIORITY)
            except Exception:  # noqa: BLE001 - only a matter of speed
                pass
        began = time.perf_counter()
        entry, backlog, pipeline = self.entry, self.backlog, self.pipeline
        line = None
        did, scan = "stopped", None
        try:
            # (on this thread: what is timed here is the read's alone - from the frame's unpacking, as a read step's)
            line = _StepLine(pipeline, "read", entry)
            line.note(ahead=True)
            with backlog._lock:
                raw, packed = entry.raw, entry.frame
                here = entry in backlog.entries and (raw is not None or packed is not None)
                if here:
                    # (told under the same hold as the look: a page let go or dropped meanwhile was told "missed" -
                    # told "working" after that, its screen would stay told at work, nothing of the backlog's to end it)
                    backlog.tell(entry.screen, "read", "working")
            if not here:  # (let go meanwhile: read as ever, after the translation, if it is still there)
                self.why, did = "no_frame", ""
                return
            image = raw if raw is not None else unpack(packed)
            line.look(image)
            self.size = tuple(image.size)  # type: ignore[assignment]
            self.base = getattr(pipeline, "_book_sizes", None)
            scan = pipeline.scan(image, skip_cached=False, cancel=self.cancel, behind=True, keep=self.keep,
                                 apart=self.held)
            del image
            self.sig = pipeline.read_signature(list(self.keep.units or ()))
            self.complete, did = True, "read"
        except Cancelled:
            self.why = "stopped"
        except Exception:  # noqa: BLE001 - the page is read after the translation, as ever
            LOG.exception("backlog: a page read ahead could not be read")
            self.why, did = "failed", "failed"
        finally:
            image = None
            self.read_s = time.perf_counter() - began
            if line is not None:
                if scan is not None and getattr(scan, "timings", None):
                    line.timings = dict(scan.timings)
                if line.keeps:
                    line.regions = [r for i in sorted(self.keep.read) for r in self.keep.read[i][1]]
                if scan is not None:
                    line.note(units=len(scan.units), lines=sum(len(u.japanese()) for u in scan.units))
                try:
                    line.end(did, False)
                except Exception:  # noqa: BLE001 - the log never stops the work
                    LOG.debug("backlog: a read ahead's line could not be written", exc_info=True)

    def end(self) -> None:
        """Stopped at its next region (a turn already stopped it at the same) and waited for."""
        self.stop.set()
        self.thread.join()

    def resume(self, size: tuple[int, int], within: int) -> Callable[[Sequence[Any]], Any]:
        """(`Backlog._read`, on the worker) `Pipeline.scan`'s ``keep.resume`` with what was read ahead: given the
        frame's page units, its detection, every unit read and the boxes they stand for, when the frame (of pixel size
        *size*) has the page units it read, its pixel size, nothing a reading depends on changed since (`_not_the_same`,
        as `_resume_of`)
        and the book's sizes are the very ones it read with (no page read meanwhile: a reading takes them into
        account) - its samples then join them, as its own read would have added them; else `_AheadRefused` (nothing of
        it taken: the frame is read as ever)."""
        keep, pipeline = self.keep, self.pipeline

        def resume(units: Sequence[Any]) -> Any:
            why = _not_the_same(pipeline, list(keep.units or ()), self.size, self.sig, units, size, within)
            if not why and getattr(pipeline, "_book_sizes", None) is not self.base:
                why = "sizes"
            if why:
                raise _AheadRefused(why)
            if self.held.sizes:
                add = getattr(pipeline, "_add_sizes", None)
                if add is not None:
                    add(list(self.held.sizes))  # (a page caught on sight: held to it, `Pipeline.scan`'s *apart*)
            return keep.found, dict(keep.read), dict(keep.aliases or {})

        return resume


class Backlog:
    """The pages turned past of one window (see the module's docstring). *post*(kind, **data): the window's event
    queue. Its state is changed under its lock, from the window's thread (`tick`, the pauses, a confirmation) and its
    worker (a page job's `Tracking`, `step`)."""

    def __init__(self, post: Callable[..., None]) -> None:
        self._post = post
        self._lock = threading.RLock()
        self.screens: list[Screen] = []
        self.entries: list[Entry] = []
        self._held: dict[int, Entry] = {}  # (by sight: an entry whose page is on show again, its job at work)
        # (by sight, the oldest first: what a page done or failed kept of its read, for its next showing - `keep_done`)
        self._done: dict[int, Entry] = {}
        # (by sight: a page caught on sight whose work is over, what it holds apart waiting for its check at the page's
        # next showing - `check_shown` -: counted against the caps, not among the pages still to do)
        self._unchecked: dict[int, Entry] = {}
        self._sight = 0
        self._seq = 0
        self._order = 0
        self.paused: set[str] = set()  # "auto", "stop", "release", "no_answer"
        # (the translator and its count of requests ended without an answer when the reader last went on: F5, Auto on)
        self._silence_seen: tuple[int, int] = (0, 0)
        self.hwnd: Any = None  # (the viewer window its pages come from)
        self.book = ""
        self._told: tuple[Any, ...] | None = None  # (None: nothing told yet)
        self._on_show: Any = ()  # (the seq last told on show; () before any)
        self._here = 0  # (the sight of the screen on show, or of the one last on show: where the work begins, `_next`)
        self.step_queued = False
        self.peak_bytes = 0  # (the most the frames have held at once: the scenario's measurement)
        self.caught = 0
        self.not_caught = 0
        self.refused = ""  # (why the last `catch` caught nothing: "caps", "dropped", "no_frame" - the analysis log's)
        self._line: _StepLine | None = None  # (the step under way's line in the analysis log: the worker's)
        self.last_wait: float | None = None  # (what the last pre-empted step held the worker after it was stopped)
        self.waits: list[float] = []
        self.last_frame_wait: float | None = None  # (s from the catch of the frame read last to the end of its read)
        self.frame_waits: list[float] = []
        self.lends: dict[str, int] = {}  # (what `lend` said, how many times: the scenario's measurement)
        self.resumes: dict[str, int] = {}  # (what came of the reads stopped before, `_resume_of`: the same)
        self.in_hold: dict[str, int] = {}  # (the steps run in a page job's hold, by what they did; "time up": stopped)
        self.finished_at = float("-inf")  # (when the page on show was last done: `HOLD_S`)
        self.fatal: Any = None  # (a failure every later request repeats: the backlog waits for a page job)
        # (page jobs turned past whose confirmation is kept for now, `Pipeline.decide_kept`: caught once sealed)
        self.pending: list[tuple["Tracking", Any]] = []
        self.deferred: list[tuple[Screen, Any, list[Any]]] = []  # (pictures to make later: `defer_picture`)
        self._packer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="taslation-backlog")
        # (the marks of frames caught on sight, `_mark`: a thread of their own, never behind a frame being packed)
        self._marker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="taslation-backlog-mark")
        self.caught_on_sight = 0
        self.checks: dict[str, int] = {}  # (what `check_shown` said, how many times: "same", or why thrown away)
        self.let_go_on_sight = 0  # (pages caught on sight let go over the caps)
        # (``behind_read_ahead``: the read ahead beside the translation under way - the worker's -, what came of each
        # - "kept", or why thrown away: "stopped", "left", "failed", "no_frame", "size", "units", "settings", "sizes" -,
        # the seconds the worker waited for one after its translation ended, and where the book was read last as the
        # step under way began: what the read ahead's cache part runs with, as the step after would)
        self._ahead: _ReadAhead | None = None
        # (whether the translator runs on the GPU, asked once - at the first read ahead that could start -, for the
        # window's session: `_reads_ahead`; None before)
        self._translator_gpu: bool | None = None
        self.aheads: dict[str, int] = {}
        self.ahead_waits: list[float] = []
        self.warms: dict[str, int] = {}  # (``warm_cut``: the warmings of a cut, `_warm`, by how they ended)
        self._step_seq: Any = None
        # (what the step under way does now, for a look from another thread - what a turn found under way, the
        # developer's replay, tools/behind_replay.py -: "" between steps, the step's kind, and as a translation with a
        # read ahead ends "ahead wait" while the worker waits for that read, "ahead taken" while it takes it up)
        self.doing = ""

    # ------------------------------------------------------------------ the screens
    def screen_for(self, units: Sequence[Any], within: int) -> Screen:
        """The screen of a capture whose page units are *units*: the one of these first seen with the same first
        page unit (its fingerprint within *within* bits, `fingerprint.hamming`, and its aspect alike), else a new one,
        next in the order of first sight."""
        from .fingerprint import hamming

        first = units[0]
        with self._lock:
            best: tuple[int, Screen] | None = None
            for screen in self.screens:
                if abs(screen.aspect - float(first.aspect)) > 0.02:
                    continue
                d = hamming(screen.fingerprint, first.fingerprint)
                if d <= within and (best is None or d < best[0]):
                    best = (d, screen)
            if best is not None:
                return best[1]
            self._sight += 1
            screen = Screen(self._sight, first.fingerprint, float(first.aspect),
                            tuple(u.fingerprint for u in units))
            self.screens.append(screen)
            return screen

    def tell(self, screen: Screen, stage: str, state: str, **extra: Any) -> None:
        """``page_stage`` for *screen* (numbered now when it was never told), when its *stage* changes to *state*
        (no picture of it: the counts alone are shown)."""
        with self._lock:
            if not any(s is screen for s in self.screens):
                return  # (a screen dropped - or merged into another - is never told of again: its seq is another's)
            if screen.stages.get(stage) == state and not extra:
                return
            screen.stages[stage] = state
            if not screen.seq:
                self._seq += 1
                screen.seq = self._seq
            data: dict[str, Any] = {"seq": screen.seq, "fingerprint": screen.fingerprint, "stage": stage,
                                    "state": state, "reading": True, **extra}
            self._post("page_stage", **data)
            if screen.thumb is not None:  # (made before the screen was told: told now, and let go here)
                thumb, screen.thumb = screen.thumb, None
                self._post("page_thumb", seq=screen.seq, thumb=thumb, reading=True)

    def picture(self, screen: Screen, image: Any, units: Sequence[Any] | None) -> None:
        """*screen*'s small picture (`thumb_of`) told (`give_picture`)."""
        self.give_picture(screen, thumb_of(image, units))

    def defer_picture(self, screen: Screen, image: Any, units: Sequence[Any] | None) -> None:
        """*screen*'s small picture to be made later (`pictures_due`): a page turned past is caught as the next page's
        job begins, which its picture would hold up; it is made after that page's first line is lettered, at the end
        of a job not turned from, or as the work behind may go on (`step`). PICTURES_DEFERRED at the most wait (their
        frames held meanwhile): one more, and the oldest is made at once."""
        if image is None or not units:
            return
        with self._lock:
            kept = [d for d in self.deferred if d[0] is not screen]
            over, self.deferred = kept[:max(0, len(kept) - (PICTURES_DEFERRED - 1))], kept[-(PICTURES_DEFERRED - 1):]
            self.deferred.append((screen, image, list(units)))
        for old, old_image, old_units in over:
            self.picture(old, old_image, old_units)

    def pictures_due(self) -> None:
        """(the worker, after a page's first line was lettered or its job's end) The pictures deferred made and told."""
        with self._lock:
            due, self.deferred = self.deferred, []
        for screen, image, units in due:
            self.picture(screen, image, units)

    def give_picture(self, screen: Screen, thumb: Any) -> None:
        """*screen*'s small picture *thumb* told (``page_thumb``) - or, for a screen not told yet, kept on it until it
        is (`tell`). Nothing for none, or for a screen the backlog no longer has."""
        if thumb is None:
            return
        with self._lock:
            if not any(s is screen for s in self.screens):
                return  # (dropped since, or merged into another)
            if not screen.seq:
                screen.thumb = thumb
                return
            self._post("page_thumb", seq=screen.seq, thumb=thumb, reading=True)

    def progress(self, screen: Screen, done: int, total: int) -> None:
        """``page_progress``: *done* lines answered of the *total* a step of the backlog's asks for *screen*."""
        if screen.seq:
            self._post("page_progress", seq=screen.seq, done=int(done), total=int(total), reading=True)

    def show(self, screen: Screen | None) -> None:
        """``page_on_show`` when the screen on show is another than the one told last; nothing for a screen the
        backlog no longer has (dropped since)."""
        with self._lock:
            if screen is not None and not any(s is screen for s in self.screens):
                return
            if screen is not None:
                self._here = screen.sight
            seq = screen.seq if screen is not None and screen.seq else None
            if seq == self._on_show:
                return
            self._on_show = seq
            self._post("page_on_show", seq=seq, reading=True)

    def totals(self) -> None:
        """``backlog`` when its totals or its order of work changed - never while they were never other than empty
        (no page, no line, no screen gone by: a window that was told nothing of the backlog is told nothing of its
        pauses either)."""
        with self._lock:
            entries = [*self.entries, *self._held.values()]
            order = sorted(self.entries, key=lambda e: (e.provisional, self._rank(e.screen.sight)))
            queue = tuple(e.screen.seq for e in order if e.screen.seq)
            sight = tuple(e.screen.seq for e in order if e.screen.seq and e.provisional)
            told = (len(entries), sum(e.lines for e in entries), bool(self.paused),
                    sum(1 for s in self.screens if s.missed), queue, sight)
            if told == self._told or (self._told is None and not (told[0] or told[1] or told[3])):
                return
            self._told = told
            self._post("backlog", pages=told[0], lines=told[1], paused=told[2], dropped=told[3], queue=list(queue),
                       sight=list(sight), reading=True)

    # ------------------------------------------------------------------ memory
    def _all(self) -> list[Entry]:
        """(under the lock) Every entry the caps count: those to do, those held while their page is on show, and the
        pages caught on sight waiting for their check (`_unchecked`)."""
        return [*self.entries, *self._held.values(), *self._unchecked.values()]

    @property
    def frame_bytes(self) -> int:
        """What the backlog's frames hold (as they are until packed)."""
        with self._lock:
            return sum(e.held_bytes for e in self._all())

    @property
    def region_bytes(self) -> int:
        """What the regions it keeps as read hold (their masks: `Entry.kept_bytes`)."""
        with self._lock:
            return sum(e.kept_bytes for e in self._all())

    @property
    def bytes_held(self) -> int:
        """Frames, regions and the marks of frames caught on sight together: what FRAME_CAP_MB caps, and
        ``peak_bytes`` the most of."""
        with self._lock:
            return sum(e.held_bytes + e.kept_bytes + e.mark_bytes for e in self._all())

    @property
    def unit_total(self) -> int:
        with self._lock:
            return sum(e.unit_count for e in self._all())

    @property
    def done_bytes(self) -> int:
        """What the reads kept of the pages done hold (`keep_done`: DONE_CAP_MB at most, apart from FRAME_CAP_MB)."""
        with self._lock:
            return sum(e.kept_bytes for e in self._done.values())

    def keep_done(self, entry: Entry) -> None:
        """(under the lock, or not) What *entry* - its page done or failed, by the backlog or on show - read of its
        page kept for the page's next showing (`lend`): its regions as read with the capture's page units, pixel size
        and read signature, nothing else (no frame). Then a page turned back to is lettered from the cache over those
        regions, nothing found or read on its frame - before, its read was let go with the page done and the page job
        found and read the page again (3.4 s on the processor), its bar "reading" over a page shown translated. The
        oldest go first past DONE_CAP_MB; dropped with the backlog."""
        if not entry.read or not entry.page_units or entry.size is None or not entry.sig:
            return
        kept = Entry(entry.screen, entry.hwnd, read=dict(entry.read), page_units=list(entry.page_units),
                     size=tuple(entry.size), sig=entry.sig, kept_bytes=entry.kept_bytes or _region_bytes(entry.read))
        if kept.kept_bytes > DONE_CAP_MB * MB:
            return
        with self._lock:
            if not any(s is entry.screen for s in self.screens):
                return  # (a screen of before a drop)
            self._done.pop(entry.screen.sight, None)
            self._done[entry.screen.sight] = kept
            while sum(e.kept_bytes for e in self._done.values()) > DONE_CAP_MB * MB:
                self._done.pop(next(iter(self._done)))

    def _pack_later(self, entry: Entry) -> None:
        """*entry*'s frame packed on the backlog's thread (`pageimages.pack`); what it counts goes down to the packed
        size."""
        def run() -> None:
            raw = entry.raw
            if raw is None:
                return
            try:
                packed = pack(raw)
            except Exception:  # noqa: BLE001 - kept as it is
                return
            with self._lock:
                if entry.raw is raw:
                    entry.frame, entry.raw = packed, None
                    entry.held_bytes = len(packed.data)

        try:
            self._packer.submit(run)
        except RuntimeError:  # (shut down: the window closes)
            pass

    # ------------------------------------------------------------------ catching
    def catch(self, screen: Screen, image: Any, work: Any, pipeline: Any, hwnd: Any) -> bool:
        """(the worker, a page job turned away from, its gate sealed) The page caught when the caps allow: what its
        job read (`PageWork.read_all`) or its frame. Whether it was caught (when not, why in ``refused``: "caps",
        "dropped" - a screen of before a drop -, "no_frame")."""
        read = dict(work.read) if work is not None and work.read_all and work.read else None
        sig = b""
        if read is not None:
            try:
                sig = pipeline.read_signature(list(work.units))
            except Exception:  # noqa: BLE001 - kept to translate, never taken as read by a page job
                sig = b""
        with self._lock:
            if not any(s is screen for s in self.screens):
                self.refused = "dropped"
                return False  # (a screen of before a drop)
            # (a page caught on sight before, caught for good now: what it held apart goes - nothing of it was stored)
            self.entries = [e for e in self.entries if not (e.screen is screen and e.provisional)]
            if self._unchecked.get(screen.sight) is not None and self._unchecked[screen.sight].screen is screen:
                self._unchecked.pop(screen.sight).let_go()
            if read is not None:
                regions = [read[i] for i in sorted(read)]
                kept = _region_bytes(read)
                entry = Entry(screen, hwnd, regions=regions, read=read, page_units=list(work.units),
                              size=tuple(work.size) if getattr(work, "size", None) else None, sig=sig,
                              kept_bytes=kept)
                if not self._make_room(kept, len(regions)):  # (pages caught on sight let go first)
                    self.refused = "caps"
                    return False
            else:
                size = _frame_bytes(image)
                if image is None or not self._make_room(size, 2):
                    self.refused = "no_frame" if image is None else "caps"
                    return False
                entry = Entry(screen, hwnd, raw=image, held_bytes=size)
            self._order += 1
            entry.order = self._order
            self.entries = [e for e in self.entries if e.screen is not screen] + [entry]
            self._held.pop(screen.sight, None)
            self.peak_bytes = max(self.peak_bytes, self.bytes_held)
            self.caught += 1
            self.hwnd = hwnd
            screen.missed = False
        if entry.raw is not None:
            self._pack_later(entry)
        return True

    def catch_on_sight(self, screen: Screen, image: Any, work: Any, pipeline: Any, hwnd: Any,
                       keep: bool = False) -> Entry | None:
        """(the worker, a page job turned away from, its frame never confirmed for good but held by the viewer:
        `Tracking._catch_on_sight`) The page caught provisionally when the caps allow - after every page caught for
        good: of the caps only what no page caught for good, nor one caught on sight nearer the reader, needs (`_rank`:
        those farther go first, `_make_room`) -, with what its job read (`PageWork.read_all`) or its frame, and the
        mark of that frame worked out on a thread of its own (`_mark`) for the check at the page's next showing. Its
        entry; None when it was not caught (why in ``refused``: "caps", "dropped", "no_frame", "caught_before" - the
        page is caught for good from before and stays so -). With *keep*, the entry the page was caught on sight with
        before stays as it is (the check at this showing found the very same picture: what it holds apart is still
        good) and is given back."""
        units = list(getattr(work, "units", None) or ())
        read = dict(work.read) if work is not None and getattr(work, "read_all", False) and work.read else None
        size = tuple(getattr(work, "size", None) or ()) or (tuple(image.size) if image is not None else ())
        if not units or image is None:
            self.refused = "no_frame"
            return None
        try:
            sig = pipeline.read_signature(units)
        except Exception:  # noqa: BLE001 - never checked, so never caught
            sig = b""
        if not sig:
            self.refused = "no_frame"
            return None
        parts = _read_parts(pipeline, units)  # (what the check compares one by one: None, the signature whole)
        with self._lock:
            if not any(s is screen for s in self.screens):
                self.refused = "dropped"
                return None
            if any(e.screen is screen and not e.provisional for e in self.entries):
                self.refused = "caught_before"
                return None
            mine = next((e for e in [*self.entries, *self._unchecked.values()] if e.screen is screen), None)
            if mine is not None and keep:
                self.caught_on_sight += 1
                return mine
            if mine is not None:
                self._remove(mine)
            rank = self._rank(screen.sight)
            if read is not None:
                regions = [read[i] for i in sorted(read)]
                kept = _region_bytes(read)
                fits = self._make_room(kept + MARK_BYTES, len(regions), after=rank)
            else:
                regions, kept = None, 0
                fits = self._make_room(_frame_bytes(image) + MARK_BYTES, 2, after=rank)
            if not fits:
                self.refused = "caps"
                return None
            entry = Entry(screen, hwnd, provisional=True, apart=_Apart(), mark_bytes=MARK_BYTES)
            if read is not None:
                entry.regions, entry.read, entry.kept_bytes = regions, read, kept
                entry.page_units, entry.size, entry.sig = units, size, sig
            else:
                entry.raw, entry.held_bytes = image, _frame_bytes(image)
            self._order += 1
            entry.order = self._order
            self.entries.append(entry)
            self.peak_bytes = max(self.peak_bytes, self.bytes_held)
            self.caught_on_sight += 1
            self.hwnd = hwnd
            screen.missed = False
            try:
                entry.marking = self._marker.submit(self._mark, entry, image, units, size, sig, parts)
            except RuntimeError:  # (shut down: the window closes)
                entry.marking = None
        if entry.raw is not None:
            self._pack_later(entry)
        return entry

    def _mark(self, entry: Entry, image: Any, units: list[Any], size: tuple[int, ...], sig: bytes,
              parts: dict[str, Any] | None = None) -> None:
        """(the backlog's mark thread) The mark of the frame *entry* was caught on sight from (`_Mark`)."""
        try:
            box = _span(units)
            thumb, detail, digest = _look_of(image, box)
            mark: _Mark | None = _Mark(list(units), tuple(size), sig, box, thumb, detail, digest, parts)
        except Exception:  # noqa: BLE001 - no mark: thrown away at its check
            LOG.debug("backlog: a frame caught on sight could not be marked", exc_info=True)
            mark = None
        with self._lock:
            if entry.provisional and entry.apart is not None:
                entry.mark = mark
                entry.mark_bytes = mark.nbytes if mark is not None else 0

    def _rank(self, sight: int) -> tuple[int, int]:
        """(under the lock) Where a page of *sight* comes in the order of work (`_next`): those ahead of the reader
        first, nearest first, then the rest from the book's beginning on. The page caught on sight with the highest
        rank is the first to go at the caps."""
        return (0, sight) if sight > self._here else (1, sight)

    def _make_room(self, need_bytes: int, need_units: int, after: tuple[int, int] | None = None,
                   exclude: Entry | None = None) -> bool:
        """(under the lock) Whether *need_bytes* more against FRAME_CAP_MB and *need_units* more against UNIT_CAP fit:
        pages caught on sight let go until they do, the last in the order of work first (`_rank`) - with *after*, only
        those after it (a page caught on sight never pushes out one nearer the reader), and never *exclude*. A page
        caught for good is never let go for anything."""
        while (self.bytes_held + need_bytes > FRAME_CAP_MB * MB
               or (need_units > 0 and self.unit_total + need_units > UNIT_CAP)):
            victims = [e for e in (*self.entries, *self._unchecked.values()) if e.provisional and e is not exclude
                       and (after is None or self._rank(e.screen.sight) > after)]
            if not victims:
                return False
            self._let_go_sight(max(victims, key=lambda e: self._rank(e.screen.sight)), "caps")
        return True

    def _remove(self, entry: Entry) -> None:
        """(under the lock) *entry* out of the backlog, everything it holds let go."""
        if entry in self.entries:
            self.entries.remove(entry)
        sight = entry.screen.sight
        if self._unchecked.get(sight) is entry:
            self._unchecked.pop(sight)
        if self._held.get(sight) is entry:
            self._held.pop(sight)
        entry.let_go()

    def _let_go_sight(self, entry: Entry, why: str) -> None:
        """(under the lock) A page caught on sight let go before its check (*why*: "caps"): nothing it held apart was
        ever stored, and its screen is told as one that went by (its stages "missed", counted among them) - it is
        read when shown again."""
        work_ms = entry.work_s * 1000.0
        self._remove(entry)
        self.let_go_on_sight += 1
        screen = entry.screen
        screen.missed = True
        screen.behind_did = ""
        for stage in ("read", "translate"):
            self.tell(screen, stage, "missed")
        try:
            analysis.sight_let_go(why, work_ms, screen=int(screen.seq or 0))
        except Exception:  # noqa: BLE001 - the log never stops the work
            LOG.debug("backlog: a page let go could not be logged", exc_info=True)

    def hold(self, screen: Screen) -> None:
        """The page of *screen* is on show again, its job at work: its entry, if it has one, waits beside the backlog
        (`release`) - the page on show does what it would, taking what the entry read (`lend`); a page caught on sight
        is checked first (`check_shown`)."""
        with self._lock:
            for e in self.entries:
                if e.screen is screen:
                    self.entries.remove(e)
                    self._held[screen.sight] = e
                    return
            e = self._unchecked.get(screen.sight)
            if e is not None and e.screen is screen:
                self._held[screen.sight] = self._unchecked.pop(screen.sight)

    def release(self, screen: Screen, done: bool) -> None:
        """The job of the page of *screen* on show is over: its entry held (`hold`) goes when the page is *done*, else
        back to the backlog (a page turned past not caught anew: what it kept is still to do). A page caught on sight:
        done from what it held apart (its check found the same picture: ``adopted``), as a page caught for good; done
        otherwise, it goes with nothing kept; not done, it goes back as it was - what it gave the job is that job's,
        which lasts only with that job's frame - its work to go on or its check to come again (against the frame it was
        caught from: what it read as placed on this job's frame, ``rehomed``, goes). Done from what it held apart, what
        it read is kept as placed on that job's frame (`keep_done`)."""
        with self._lock:
            e = self._held.pop(screen.sight, None)
            if e is not None and e.screen is not screen:  # (another screen's of the same sight: one before a drop)
                self._held[screen.sight] = e
                return
            if e is not None and e.provisional and not done:
                e.adopted = False
                e.rehomed = None
                if e.finished:
                    if self._unchecked.get(screen.sight) is None:
                        self._unchecked[screen.sight] = e
                elif all(x.screen is not screen for x in self.entries):
                    self.entries.append(e)
                    self.entries.sort(key=lambda x: x.screen.sight)
            elif e is not None and e.provisional and not e.adopted:
                e.let_go()
            elif e is not None and not done and all(x.screen is not screen for x in self.entries):
                self.entries.append(e)
                self.entries.sort(key=lambda x: x.screen.sight)
            elif e is not None and done:
                self._frame_gone(e)
                self.keep_done(e.rehomed if e.rehomed is not None else e)  # (its read, for the page's next showing)
                e.let_go()

    def lend(self, screen: Screen, work: Any, pipeline: Any, within: int) -> str:
        """(the worker, a page job on show, its units known: `Tracking.on_units`) What the entry of *screen* held
        (`hold`) read of the page, given to the job (*work*, `PageWork`) in place of a reading of its frame: copies of
        its regions as read (``reuse``; ``lent``: the very ones kept, never changed, for what the job keeps of them;
        ``found``: the detection of a read stopped half-way, the units not read by then read from it). Only when the
        frame is of the same page units as the capture they came from (`same_units`), of its pixel size, and nothing
        a reading depends on changed since (`Pipeline.read_signature`). A page done has no entry: what its read kept
        is lent the same way (`keep_done`). A page caught on sight lends nothing before its check found the same picture
        (`check_shown`: ``adopted``), and then what it read as placed on the frame on show (``rehomed``: moved where
        that frame has the page, with that frame's page units, size and read signature - the match here as exact as
        ever, the check having allowed BOX_SLACK_PX and looked at the pixels). What it said: "reused", "partial", or
        why the page is read as ever - "none" (no entry, or one with nothing read), "frame" (its frame not read yet),
        "unchecked" (caught on sight, not found the same picture), "size", "units", "settings" -; for "size" and
        "units" what was apart, in numbers, goes on the page job's line in the analysis log (``lent_apart``:
        `apart_in_numbers`, as the check's)."""
        with self._lock:
            e = self._held.get(screen.sight)
            if e is None or e.screen is not screen:
                e = self._done.get(screen.sight)
            if e is None or e.screen is not screen:
                why = "none"
            elif e.provisional and not e.adopted:
                why = "unchecked"
            elif not e.read and e.found is None:
                why = "frame" if e.raw is not None or e.frame is not None else "none"
            else:
                why = ""
                view = e.rehomed if e.provisional and e.rehomed is not None else e
                read, found, kept, size, sig = view.read or {}, view.found, list(view.page_units), view.size, view.sig
        if not why:
            units_now, size_now = list(getattr(work, "units", ()) or ()), tuple(getattr(work, "size", ()) or ())
            why = _not_the_same(pipeline, kept, size, sig, units_now, size_now, within)
            if why in ("size", "units"):
                try:
                    analysis.fact("lent_apart", apart_in_numbers(why, kept, size, units_now, size_now, within))
                except Exception:  # noqa: BLE001 - the log never stops the work
                    LOG.debug("backlog: a lend refused could not be logged", exc_info=True)
        if not why:
            copies = copy.deepcopy(read)  # (one copy of them all: what one region points at stays with the copy)
            work.reuse = {i: regions for i, (_unit, regions) in copies.items()}
            work.lent = {i: regions for i, (_unit, regions) in read.items()}
            if found is not None:
                work.found = copy.deepcopy(found)
            why = "partial" if found is not None else "reused"
        with self._lock:
            self.lends[why] = self.lends.get(why, 0) + 1
        return why

    def check_shown(self, screen: Screen, work: Any, pipeline: Any, within: int, image: Any) -> str:
        """(the worker, a page job on show, its units known, before `lend`: `Tracking.on_units`) The page of *screen*
        caught on sight is shown again: the frame on show (*image*, the job's capture; its page units and pixel size
        *work*'s) held against the frame it was caught from (its `_Mark`) - the same pixel size, the same page units
        with every side of a box within BOX_SLACK_PX of its own (`same_units`'s slack: `lend` asks the very same box),
        and what a read depends on the same part by part (`Pipeline.read_parts`, `_parts_apart`: the capture area apart
        only where it now leaves out more than the slack along a side) -, then the picture (`_compare`): over the span
        of the units it was caught with the very same pixels (the page where it was, whatever box its edges gave now),
        or over that span moved as every unit's box moved the very same pixels (the page moved as a whole), else each
        frame over its own units' span a picture no sharper (`frames.sharper`: how the window tells a sharper frame of a
        page) and a thumbnail no further than CHECK_SAME. The same picture: what its work held apart is given to the
        page job (`Pipeline.adopt_apart`, under that job's `Provisional` as anything it stores: it lasts once that
        job's frame is kept; the cache holds its bubbles in its units' own terms, `scanned_bubble`, wherever the unit
        lay), what it read is placed on the frame on show (``rehomed``, `_rehomed_regions`: moved where that frame's
        pixels have the page - nowhere when its very pixels were found where they were -, with that frame's page units,
        size and read signature) and the page is lettered from it at once - that read lent (`lend`), its lines from the
        cache. Else everything it holds is thrown away - none of it was ever stored -, its stages told waiting, and the
        job reads the page as new. What it said: "" (no page caught on sight held for *screen*), "same", or why it was
        thrown away - "size", "units", "settings", "differs", "sharper", "no_mark", "failed"; logged
        (`analysis.sight_check`: the box slack allowed, ``box_slack``; for "size" and "units" what was apart in
        numbers, `apart_in_numbers`: the two sizes; which condition of `same_units` failed first, at which unit, the
        largest box, aspect and fingerprint differences and the distance allowed; past the units, the largest box
        difference when the boxes were not the very same, ``box_px``; for a picture kept how it was found the same,
        ``same_by`` - "pixels", "moved", "look" - and by how many px what it read was moved, ``moved_px``; what of the
        read's parts differs, `parts_in_numbers`) and counted in ``checks``."""
        with self._lock:
            e = self._held.get(screen.sight)
            if e is None or e.screen is not screen or not e.provisional or e.adopted:
                return ""
            mark, marking = e.mark, e.marking
        if mark is None and marking is not None:
            try:
                marking.result(timeout=MARK_WAIT_S)  # (worked out on its own thread as the page was caught: ms)
            except Exception:  # noqa: BLE001 - no mark: thrown away
                pass
            with self._lock:
                mark = e.mark
        now: float | None = None
        same_by = ""
        moves: dict[int, tuple[int, int]] = {}
        parts_now: dict[str, Any] | None = None
        units_now, size_now = list(getattr(work, "units", ()) or ()), tuple(getattr(work, "size", ()) or ())
        if mark is None or image is None:
            why = "no_mark"
        else:
            parts_now = _read_parts(pipeline, units_now) if mark.parts is not None else None
            why = _not_the_same(pipeline, mark.units, mark.size, mark.sig, units_now, size_now, within, BOX_SLACK_PX,
                                (mark.parts, parts_now))
            if not why:
                try:
                    why, now, same_by, moves = _compare(mark, image, units_now)
                except Exception:  # noqa: BLE001 - not known: thrown away
                    LOG.debug("backlog: a frame shown again could not be compared", exc_info=True)
                    why = "differs"
        if why == "same":
            try:
                with self._lock:
                    units, apart = list(e.units or ()), e.apart
                    read, found = e.read, e.found
                rehomed: Entry | None = None
                if read or found is not None:  # (placed on the frame on show before anything is given)
                    placed, placed_found = _rehomed_regions(read, found, units_now, moves)
                    sig_now = pipeline.read_signature(list(units_now))
                    rehomed = Entry(e.screen, e.hwnd, read=placed, found=placed_found, page_units=list(units_now),
                                    size=size_now, sig=sig_now, kept_bytes=e.kept_bytes)  # type: ignore[arg-type]
                if apart is not None and units:
                    pipeline.adopt_apart(units, apart)
                with self._lock:
                    e.adopted = True
                    e.rehomed = rehomed
            except Exception:  # noqa: BLE001 - not given: the page is read as new (the job's Provisional puts back
                LOG.exception("backlog: what a page caught on sight held apart could not be given")  # its part)
                why = "failed"
        thrown_ms = 0.0 if why == "same" else e.work_s * 1000.0
        if why != "same":
            with self._lock:
                self._remove(e)
                screen.behind_did = "thrown"
            for stage in ("read", "translate"):  # (the job tells its own progress from here: never "done" before it)
                if screen.stages.get(stage) not in (None, "waiting"):
                    self.tell(screen, stage, "waiting")
        with self._lock:
            self.checks[why] = self.checks.get(why, 0) + 1
        try:
            # (another size or other page units: what was apart, in numbers - which condition failed, by how much)
            apart: dict[str, Any] = {"box_slack": BOX_SLACK_PX}
            if mark is not None:
                apart.update(apart_in_numbers(why, mark.units, mark.size, units_now, size_now, within, BOX_SLACK_PX))
                if why not in ("size", "units"):  # (the units matched within the slack: by how much, when not exactly)
                    box_px = max((_box_apart(a.box, b.box) for a, b in zip(mark.units, units_now)), default=0)
                    if box_px:
                        apart["box_px"] = box_px
                apart.update(parts_in_numbers(mark.parts, parts_now, BOX_SLACK_PX))
            if why == "same" and same_by:
                apart["same_by"] = same_by
                apart["moved_px"] = max((max(abs(dx), abs(dy)) for dx, dy in moves.values()), default=0)
            analysis.sight_check(why == "same", why, _mean(mark.detail) if mark is not None else None, now, thrown_ms,
                                 work_ms=round(e.work_s * 1000.0, 1), finished=e.finished or "none",
                                 screen=int(screen.seq or 0), units=len(getattr(work, "units", None) or ()), **apart)
        except Exception:  # noqa: BLE001 - the log never stops the work
            LOG.debug("backlog: a check could not be logged", exc_info=True)
        return why

    def held_entry(self, screen: Screen) -> Entry | None:
        with self._lock:
            return self._held.get(screen.sight)

    # ------------------------------------------------------------------ dropping and pausing
    def drop(self, why: str = "") -> None:
        """Everything the backlog holds goes (another book, another viewer window, the close): its
        frames and units, its screens; pages stored stay stored. The window is told at once, when anything was there:
        ``backlog`` with *dropped* True (pages and lines 0: the screens told so far are gone, the numbering starts at 1
        again), then the totals as ever."""
        with self._lock:
            had = bool(self.entries or self._held or self.screens or self.pending or self._unchecked)
            self.entries, self._held, self.screens, self.pending, self.deferred = [], {}, [], [], []
            self._done = {}
            self._unchecked = {}
            self._sight = self._seq = 0
            self._here = 0
            self.paused.discard("stop")
            self.paused.discard("release")
            self.fatal = None
            self.book = ""
            if had:
                self._post("backlog", pages=0, lines=0, paused=bool(self.paused), dropped=True, queue=[], sight=[],
                           reading=True)
                self._told = ()  # (the totals told after it, empty as they are)
        if had:
            LOG.info("backlog dropped (%s)", why or "-")
            self.show(None)
            self.totals()

    def pause(self, why: str) -> None:
        with self._lock:
            self.paused.add(why)
        self.totals()

    def resume(self, why: str) -> None:
        with self._lock:
            self.paused.discard(why)
        self.totals()

    # ------------------------------------------------------------------ a translator that does not answer
    @staticmethod
    def _silence_of(pipeline: Any) -> tuple[int, tuple[int, int]]:
        """The translator's incident a request was ended in without an answer (0: none, or an answer since: its
        ``silent``) and the mark of where it stands (the translator, its ``endings``)."""
        translator = getattr(pipeline, "translator", None)
        silent = int(getattr(translator, "silent", 0) or 0)
        return silent, (id(translator), int(getattr(translator, "endings", 0) or 0))

    def follow_silence(self, pipeline: Any) -> None:
        """(`tick`) Paused ("no_answer") while the translator does not answer - a request of any job ended so (the
        rule of `translate.chat`) and no answer came since - unless the reader went on since its last such end
        (`go_on_after_silence`); going on by itself once an answer comes."""
        silent, mark = self._silence_of(pipeline)
        if silent and mark != self._silence_seen:
            if "no_answer" not in self.paused:
                LOG.info("backlog paused: the translation program does not answer (incident %d)", silent)
                self.pause("no_answer")
        elif "no_answer" in self.paused:
            LOG.info("backlog goes on: %s", "an answer came" if not silent else "the reader went on")
            self.resume("no_answer")

    def go_on_after_silence(self, pipeline: Any) -> None:
        """(F5, Auto on) The pause for a translator that does not answer lifted: the backlog asks once more, and pauses
        again at the next request ended without an answer."""
        _silent, self._silence_seen = self._silence_of(pipeline)
        if "no_answer" in self.paused:
            self.resume("no_answer")

    def close(self) -> None:
        """(the window closes) Dropped, and its thread let go."""
        self.drop("close")
        self._packer.shutdown(wait=False)
        self._marker.shutdown(wait=False)

    # ------------------------------------------------------------------ the work
    def _next(self, reads_only: bool = False) -> tuple[str, Entry] | None:
        """The next step, chosen anew at each: the page nearest the reader ahead of it - the entry with the smallest
        sight past the screen on show (or the one last on show, `_here`), else the smallest of all - and what it still
        needs, in order: its read (or its regions made units), then its translation. The next entry comes once it is
        done or failed (or the reader is elsewhere). With *reads_only* (a page job's hold: `step`) the nearest entry
        that still needs a read (or its regions made units), the translations left for after the hold, in the same
        order. The pages caught on sight come after every page caught for good, in the same order among themselves
        (`_rank`): never before a page caught for good, and nothing of the backlog's before the page on show."""
        with self._lock:
            order = sorted(self.entries, key=lambda e: (e.provisional, self._rank(e.screen.sight)))
            for e in order:
                if e.frame is not None or e.raw is not None:
                    return "read", e
                if e.regions is not None:
                    return "make", e
                if e.units is not None and not reads_only:
                    return "translate", e
        return None

    def _frame_gone(self, entry: Entry) -> None:
        """(under the lock) *entry*'s frame let go: how long it was held, from its catch (the scenario's
        measurement)."""
        if entry.raw is not None or entry.frame is not None:
            self.last_frame_wait = time.monotonic() - entry.caught_at
            self.frame_waits.append(self.last_frame_wait)

    def has_work(self) -> bool:
        with self._lock:
            return bool(self.entries)

    def settle_pending(self) -> None:
        """The pages turned past whose confirmation was kept for now (`Pipeline.decide_kept`, before the worker's next
        job): caught once their gate is sealed; told as not caught when it was taken back (`Tracking.tell_not_caught`: its
        stages not done "missed" - nothing holds the page any more, and a sharper picture of it on show again has a job
        of its own that tells it anew). Before, such a page was only let go of, its stages left as they were (translate
        "waiting", read perhaps "working") with nothing at work on it."""
        with self._lock:
            pending, self.pending = self.pending, []
        left: list[tuple[Tracking, Any]] = []
        for tracking, work in pending:
            gate = tracking.gate
            if gate is not None and _sealed(gate):
                tracking.catch(work)
            elif gate is not None and gate.state == "confirmed":
                left.append((tracking, work))
            else:
                tracking.tell_not_caught()
        if left:
            with self._lock:
                self.pending = left + self.pending

    def tick(self, window: Any) -> None:
        """(the window's thread, at each look at its events) A step of the backlog queued for the worker when the
        window is idle (see the module's docstring) and nothing is paused; the backlog dropped when the viewer chosen
        is another window than its pages came from; paused while Auto is off."""
        auto = getattr(window, "auto_var", None)
        try:
            on = bool(auto.get()) if auto is not None else True
        except Exception:  # noqa: BLE001
            on = True
        if on and "auto" in self.paused:
            self.resume("auto")
            self.go_on_after_silence(getattr(window, "pipeline", None))
        elif not on and "auto" not in self.paused:
            self.pause("auto")
        self.follow_silence(getattr(window, "pipeline", None))
        if self.pending:
            self.settle_pending()
        if not self.has_work() or self.step_queued:
            return
        win = getattr(window, "selected", None)
        if self.hwnd is not None and (win is None or getattr(win, "hwnd", None) != self.hwnd):
            self.drop("another viewer window")
            return
        pipeline = getattr(window, "pipeline", None)
        if (self.paused or self.fatal is not None or pipeline is None or not getattr(window, "ready", False)
                or getattr(window, "busy", False) or getattr(window, "_queued", None) is not None
                or not window._jobs.empty() or follows_viewer(window)):
            return
        allowed, full = _allowed(pipeline)
        if not allowed or getattr(pipeline, "translator", None) is None:
            return
        nxt = self._next(reads_only=not full)
        if nxt is None:
            return
        if nxt[0] == "translate" and time.monotonic() - self.finished_at < HOLD_S:
            return
        self.step_queued = True

        def job() -> None:
            self._run(window)

        job.in_hold = not full  # type: ignore[attr-defined] # (a read in a hold: `ui.jobs.next_job` leaves it undecided)
        window._jobs.put(job)

    def _run(self, window: Any) -> None:
        """(the worker) One step, then the window's idle look queues the next."""
        try:
            self.step(window.pipeline, lambda: not window._jobs.empty(), getattr(window, "settings", None))
        finally:
            self.step_queued = False

    def step(self, pipeline: Any, waiting: Callable[[], bool] | None = None, settings: Any = None) -> str:
        """(the worker) One step of the backlog's work, stopped by a page or any job (`Preempt`); what it did: "read",
        "translate", "made", "stopped", "failed" or "" (nothing to do, or not now). In the hold of a page job kept for
        now (`Pipeline.behind_reads_allowed` without `behind_allowed`) only a read (or regions made units): the
        nearest one (`_next` with *reads_only*), with the decision of that job held off meanwhile
        (`Pipeline.holding_decision`: the window's close decides it on its own thread) and stopped as the hold's time
        is up (`Pipeline.kept_open_left`), what it read by then kept for its next read (`_resume_of`)."""
        allowed, full = _allowed(pipeline)
        if full and self.deferred:  # (the page on show done: the pictures of pages turned past made now)
            self.pictures_due()
        if not allowed or self.paused:
            return ""
        if not full:
            with pipeline.holding_decision():
                allowed, full = _allowed(pipeline)  # (as it stands now: the close may have decided it meanwhile)
                if allowed and not full:
                    did = self._step(pipeline, waiting, settings, hold=True)
                    if did:
                        with self._lock:
                            self.in_hold[did] = self.in_hold.get(did, 0) + 1
                    return did
            if not allowed:
                return ""
        return self._step(pipeline, waiting, settings, hold=False)

    def _step(self, pipeline: Any, waiting: Callable[[], bool] | None, settings: Any, hold: bool) -> str:
        """`step`'s work: *hold* - a read only, stopped as the hold's time is up (not a turn: no wait counted). Outside
        a hold, a cut of the earlier pairs pending whose beginning the server was not given yet is warmed first
        (``warm_cut``: `_warm`), the step's whole work; the page's step comes at the next. (A cut a translation's own
        pairs left pending is warmed as that translation ends, in its step: `_CutWarming`; one left by a page job, or a
        warming a turn stopped, comes here.)"""
        if not hold and _warms_cut(pipeline):
            return self._warm(pipeline, waiting)
        nxt = self._next(reads_only=hold)
        if nxt is None:
            return ""
        what, entry = nxt
        began = time.perf_counter()
        time_up = [False]

        def stopping() -> bool:
            if waiting is not None and waiting():
                return True
            if hold:
                left = pipeline.kept_open_left()
                if left is None or left <= 0.0:
                    time_up[0] = True
                    return True
            return False

        stop = Preempt(stopping if waiting is not None or hold else None)
        pipeline.behind_stop = stop
        last_seq = self._step_seq = getattr(pipeline, "last_seq", None)
        _STEP.on = True  # (what the translator tells meanwhile is the backlog's: `in_step`)
        self.doing = what
        line: _StepLine | None = None
        did = ""
        try:
            line = self._line = _StepLine(pipeline, what, entry)  # (its line in the analysis log, apart from pages')
            if what == "translate" and entry.ahead:
                entry.ahead = False
                line.note(read_ahead=True)  # (found read: its read done beside the translation before, `_ReadAhead`)
            if what == "read":
                did = self._read(pipeline, entry, stop)
            elif what == "make":
                did = self._make(pipeline, entry)
            else:
                did = self._translate(pipeline, entry, stop, settings)
            return did
        except Cancelled:  # (a page, a job, Stop: the step ends, what it answered stored; it comes again)
            did = "stopped"
            if time_up[0]:  # (the hold's time up: no turn waited for it)
                self.last_wait = None
                with self._lock:
                    self.in_hold["time up"] = self.in_hold.get("time up", 0) + 1
            elif stop.set_at is not None:
                waited = time.monotonic() - stop.set_at
                self.last_wait = waited
                self.waits.append(waited)
            with self._lock:
                if entry in self.entries:
                    self.tell(entry.screen, "translate" if what == "translate" else "read", "waiting")
            return "stopped"
        except Exception:  # noqa: BLE001 - never a box over the book: the page is read when shown again
            did = "failed"
            LOG.exception("backlog: a step failed")
            self._finish(entry, "translate" if what == "translate" else "read", "failed")
            return "failed"
        finally:
            _STEP.on = False
            self.doing = ""
            pipeline.behind_stop = None
            if entry.provisional:
                entry.work_s += time.perf_counter() - began  # (what throwing it away at its check wastes)
            if last_seq is not None:
                pipeline.last_seq = last_seq  # (where the book was read last is the reader's, not the backlog's)
            self._line = None
            if line is not None:
                with self._lock:
                    finished = (entry not in self.entries
                                and entry.screen.stages.get("translate") in ("done", "skipped"))
                try:
                    line.end(did, finished)
                except Exception:  # noqa: BLE001 - the log never stops the work
                    LOG.debug("backlog: a step's line could not be written", exc_info=True)
            self.totals()

    def _warm(self, pipeline: Any, waiting: Callable[[], bool] | None) -> str:
        """(``warm_cut`` "on", outside a page job's hold: `_step`) The beginning the next request will start from after
        the cut of the earlier pairs that is pending, computed now as a step of its own (`Pipeline.warm_cut`: the
        premises and the pairs cut back, in the warming's steps of `plamo.WARM_STEP` tokens, nothing when the server
        holds it), so that whoever asks next - the page the reader turns to, or this work's next translation - finds it
        computed. The step's `Preempt` - a turn, any job, a job waiting for the worker - is looked at before every step
        of the warming, the first one too, so that a turn waits for the one step in the server at the most (about 0.2
        to 0.4 s on a 6 GB card) and no warming begins once a job waits: the worker then takes that job. Stopped, the
        cut is warmed again at a later step while it is still pending (what the steps computed is held by the server,
        `PlamoTranslator.held_of`). Its line in the analysis log is a step "warm" with no page (``warm_why``,
        ``warm_steps``, ``warm_tokens``, ``warm_left``); a turn that met it is counted in ``waits`` from the moment the
        stop was set. "warmed" or "stopped" ("failed" should the warming raise, which `warm_prefix` does not)."""
        stop = Preempt(waiting)
        pipeline.behind_stop = stop
        _STEP.on = True  # (what the translator tells meanwhile is the backlog's: `in_step`)
        self.doing = "warm"
        line: _StepLine | None = None
        did = ""
        try:
            line = self._line = _StepLine(pipeline, "warm", None)
            began = time.perf_counter()
            with asking_behind(pipeline.translator):  # (computed one class below the desktop, as a translation's)
                facts = pipeline.warm_cut(stop) or {}
            did = "stopped" if facts.get("why") == "stopped" else "warmed"
            line.note(warm_why=str(facts.get("why") or "done"), warm_steps=int(facts.get("steps") or 0),
                      warm_tokens=int(facts.get("tokens") or 0), warm_left=int(facts.get("left") or 0),
                      warm_ms=round(1000.0 * (time.perf_counter() - began), 1))
            return did
        except Exception:  # noqa: BLE001 - never a box over the book: the request computes what was not warmed
            did = "failed"
            LOG.exception("backlog: a warming of the cut failed")
            return "failed"
        finally:
            _STEP.on = False
            self.doing = ""
            pipeline.behind_stop = None
            self._line = None
            if stop.set_at is not None:  # (a turn, a job: what it waited for, the step in the server's end)
                waited = time.monotonic() - stop.set_at
                self.last_wait = waited
                self.waits.append(waited)
            with self._lock:
                self.warms[did or "none"] = self.warms.get(did or "none", 0) + 1
            if line is not None:
                try:
                    line.end(did, False)
                except Exception:  # noqa: BLE001 - the log never stops the work
                    LOG.debug("backlog: a step's line could not be written", exc_info=True)
            self.totals()

    def _read(self, pipeline: Any, entry: Entry, stop: Preempt, ahead: "_ReadAhead | None" = None) -> str:
        """The frame of *entry* read (`Pipeline.scan`, the cache's entries held to it), the units with something to
        translate kept, the frame dropped. A read of it stopped before is taken up where it stopped (`_resume_of`);
        with *ahead*, the read of it done beside the translation before (`_ReadAhead.resume`: `_AheadRefused` when it
        is not taken, nothing read then)."""
        with self._lock:
            raw, packed = entry.raw, entry.frame
        image = raw if raw is not None else unpack(packed) if packed is not None else None
        if image is None:
            return ""
        self.tell(entry.screen, "read", "working")
        size = tuple(image.size)
        line = self._line
        if line is not None:
            line.look(image)  # (the analysis log: the frame's size and coarse look; developer measuring: the frame)
        # (the reading as it goes: `Pipeline.scan`'s *keep*; *resume*: what a read of this frame stopped before had,
        # or what was read of it ahead)
        if ahead is not None:
            within = int(getattr(getattr(pipeline, "settings", None), "fingerprint_max_distance", 36) or 36)
            resume = ahead.resume(size, within)  # type: ignore[arg-type]
        else:
            resume = self._resume_of(pipeline, entry, size)
        keep = SimpleNamespace(units=None, found=None, read={}, aliases={}, resume=resume)
        # (a page caught on sight: nothing of the read lasts - the cache only looked up, its sizes held apart)
        apart = {"apart": entry.apart} if entry.provisional and entry.apart is not None else {}
        try:
            scan = pipeline.scan(image, skip_cached=True, cancel=stop, behind=True, keep=keep, **apart)
        except Cancelled:
            # (stopped half-way: its detection and the units read by then kept - for the page job of this very page
            # should the reader turn to it now, `lend`, and for the backlog's own next read of it, `_resume_of`)
            if keep.found is not None:
                self._keep_read(pipeline, entry, keep, size, partial=True)
            self._read_kept(keep)
            raise
        except _AheadRefused:
            raise  # (nothing of it read: the frame is read as ever, `_end_ahead`)
        except Exception:  # noqa: BLE001 - the page is read when shown again
            LOG.exception("backlog: a page could not be read")
            self._finish(entry, "read", "failed")
            return "failed"
        del image
        self._keep_read(pipeline, entry, keep, size)
        self._read_kept(keep, scan)
        with self._lock:
            self._frame_gone(entry)
            entry.raw = entry.frame = None
            entry.held_bytes = 0
            entry.units = [u for u in scan.units if u.japanese()]
            self.peak_bytes = max(self.peak_bytes, self.bytes_held)
            entry.screen.behind_did = "read"
        if line is not None:
            line.note(units=len(scan.units), lines=entry.lines,
                      cached=sum(1 for u in scan.units if getattr(u, "cached", False)))
        self.tell(entry.screen, "read", "done")
        if not entry.units:
            # (all of it in the cache by now: done; no line on it to translate: nothing needed)
            self._finish(entry, "translate", "done" if any(getattr(u, "kept", None) for u in scan.units) else "skipped")
        else:
            self.tell(entry.screen, "translate", "waiting")
        return "read"

    def _read_kept(self, keep: Any, scan: Any = None) -> None:
        """(a read, stopped or not) Its stages' seconds in its line (`Pipeline.scan`'s ``timings``), and the regions it
        read where developer measuring keeps the step (`_StepLine`)."""
        line = self._line
        if line is None:
            return
        if scan is not None and getattr(scan, "timings", None):
            line.timings = dict(scan.timings)
        if line.keeps:
            read = dict(getattr(keep, "read", None) or {})
            line.regions = [r for i in sorted(read) for r in read[i][1]]

    def _keep_read(self, pipeline: Any, entry: Entry, keep: Any, size: tuple[int, int], partial: bool = False) -> None:
        """What the read of *entry*'s frame gave (*keep*, `Pipeline.scan`'s), kept as read for a page job of the page
        (`lend`): the regions of each unit read, the capture's units, size and read signature; *partial*: the
        detection too, the read stopped half-way. Nothing is kept when that would pass the caps."""
        try:
            sig = pipeline.read_signature(list(keep.units or ()))
        except Exception:  # noqa: BLE001 - never taken as read
            return
        read = dict(keep.read)
        found = keep.found if partial else None
        aliases = dict(getattr(keep, "aliases", None) or {}) if partial else None
        kept = _region_bytes(read) + (_region_bytes(found) if found is not None else 0)
        with self._lock:
            # (the frame stays while a read stopped half-way; else it goes right after; pages caught on sight make room,
            # those after it in the order of work for one of them, `_make_room`)
            need = kept - entry.kept_bytes - (0 if partial else entry.held_bytes)
            if not self._make_room(need, 0, after=self._rank(entry.screen.sight) if entry.provisional else None,
                                   exclude=entry):
                entry.read, entry.found, entry.aliases, entry.kept_bytes = None, None, None, 0
                return
            entry.read, entry.found, entry.aliases, entry.kept_bytes = read, found, aliases, kept
            entry.page_units, entry.size, entry.sig = list(keep.units or ()), size, sig
            if partial:
                self.peak_bytes = max(self.peak_bytes, self.bytes_held)

    def _resume_of(self, pipeline: Any, entry: Entry, size: tuple[int, int]) -> Callable[[Sequence[Any]], Any] | None:
        """(`_read`) What a read of *entry*'s frame stopped half-way kept (`_keep_read` *partial*: its detection, the
        units read by then, the regions those were read in place of), for its next read to take up rather than read
        the frame from the start: `Pipeline.scan`'s ``keep.resume``, called with the frame's page units, which gives
        copies of them (found, read, aliases) under the conditions `lend` gives them to a page job - the same page
        units as the read stopped had (`same_units`), the frame's pixel size *size*, nothing a reading depends on
        changed since (`Pipeline.read_signature`) -, else None and the frame is read from the start. None when
        nothing was kept. What came of it is counted in ``resumes`` ("resumed", or why not)."""
        import copy

        with self._lock:
            found, read, aliases = entry.found, entry.read, entry.aliases
            kept, at, sig = list(entry.page_units), entry.size, entry.sig
        if found is None:
            return None
        within = int(getattr(getattr(pipeline, "settings", None), "fingerprint_max_distance", 36) or 36)

        def resume(units: Sequence[Any]) -> Any:
            why = _not_the_same(pipeline, kept, at, sig, units, size, within)
            with self._lock:
                self.resumes[why or "resumed"] = self.resumes.get(why or "resumed", 0) + 1
            if why:
                return None
            return copy.deepcopy((found, dict(read or {}), dict(aliases or {})))  # (the entry's own never change)

        return resume

    def _make(self, pipeline: Any, entry: Entry) -> str:
        """The regions `process` read of *entry*'s page units made units to translate (`Pipeline.scanned_of`)."""
        with self._lock:
            regions, entry.regions = entry.regions or [], None
        line = self._line
        if line is not None and line.keeps:
            line.regions = [r for _unit, rs in regions for r in rs]  # (as its page job read them)
        units = [pipeline.scanned_of(unit, rs) for unit, rs in regions]
        with self._lock:
            entry.units = [u for u in units if u.japanese()]
        if line is not None:
            line.note(units=len(units), lines=entry.lines)
        if not entry.units:
            self._finish(entry, "translate", "done")
        return "made"

    def _translate(self, pipeline: Any, entry: Entry, stop: Preempt, settings: Any) -> str:
        """*entry*'s translation (`_translate_page`, `_translate_apart`) and, with ``behind_read_ahead`` "on", the read
        of the page after it done beside it (`_start_ahead`: begun as the translation asks its first line): taken up as
        the translation ends (`_end_ahead`), thrown away whole when it is stopped or fails. With ``warm_cut`` "on", a
        cut of the earlier pairs the translation's own pairs left pending is warmed as soon as it ends, beside that
        taking up (`_CutWarming`), the worker waiting for the warming after it: the page the reader turns to meanwhile
        finds it begun or done, never left for a step of its own (2026-12-03: a turn that came while the read ahead was
        taken up paid the cut whole, 1.6 s)."""
        try:
            did = self._translate_page(pipeline, entry, stop, settings)
        except BaseException:
            self._end_ahead(pipeline, stop, "")  # (stopped - a turn, any job, Stop - or failed: nothing of it kept)
            raise
        warming = _CutWarming(self, pipeline, stop).start() if did == "translate" and _warms_cut(pipeline) else None
        try:
            self._end_ahead(pipeline, stop, did, counts_wait=warming is None)
        finally:
            if warming is not None:
                warming.end()  # (waited for, said on the step's line; a turn's wait counted to its end)
        return did

    def _after(self, entry: Entry) -> Entry | None:
        """(under the lock) The page whose read comes once *entry*'s translation is over: the step `_next` would choose
        then - the first in the order of work but *entry* - when it is a read from the frame (none stopped half-way
        before it: that one is taken up, `_resume_of`); None when it is another step, or none."""
        for e in sorted(self.entries, key=lambda e: (e.provisional, self._rank(e.screen.sight))):
            if e is entry:
                continue
            if e.frame is not None or e.raw is not None:
                return e if e.found is None else None
            if e.regions is not None or e.units is not None:
                return None
        return None

    def _start_ahead(self, pipeline: Any, entry: Entry, stop: Preempt) -> None:
        """(the translation of *entry* about to ask its first line) With ``behind_read_ahead`` "on" and a page whose
        read comes next (`_after`), that page read on a thread of its own beside the translation (`_ReadAhead`): one
        at a time, stopped with the step."""
        if self._ahead is not None or stop.is_set() or not self._reads_ahead(pipeline):
            return
        with self._lock:
            target = self._after(entry)
        if target is not None:
            self._ahead = _ReadAhead(self, pipeline, target, stop).start()

    def _reads_ahead(self, pipeline: Any) -> bool:
        """Whether a read ahead may start: the setting says so (`reads_ahead`) and the translator runs on the GPU -
        asked once in the backlog's life (`translator_on_gpu`: the card is looked at), and not since the engine was
        found unable to use the GPU (`ocr.place.translator_on_processor`). With the translator on the processor the
        read ahead made the page on show slower and the backlog little faster (tools/behind_replay.py --processor-only,
        2026-12-03, docs/DEVELOPMENT.md: the readers and the translator share the processor's cores there), so the
        backlog reads after the translation, one step at a time, as with "off"."""
        if not reads_ahead(pipeline):
            return False
        if self._translator_gpu is None:
            self._translator_gpu = translator_on_gpu(getattr(pipeline, "settings", None))
        if not self._translator_gpu:
            return False
        from .ocr import place

        return not place.translator_on_processor()

    def _end_ahead(self, pipeline: Any, stop: Preempt, did: str, counts_wait: bool = True) -> None:
        """(the translation over: *did* "translate", else stopped or failed) The read ahead under way, if any: waited
        for (stopped at its next region by a turn meanwhile) and taken up by the backlog's read of the frame (`_read`
        with it: only the cache's part left, the frame let go, the page to translate next) when the translation ran to
        its end, the read is whole, nothing stopped the step since and its page is in the backlog still; else thrown
        away whole, the page read from its frame as ever. The step's line says what came of it (``ahead_read``:
        "kept" or why not), how long the worker waited for it after the translation (``ahead_wait_ms``) and how long
        taking it up took (``ahead_taken_ms``): its stages ``ahead wait`` and ``ahead taken`` beside ``translate``. A
        turn that came after the translation ended waited for this: counted in ``waits`` as a stopped step's wait is
        (not with *counts_wait* False: a warming of a cut goes on after it, `_CutWarming.end` counts the wait whole)."""
        ahead, self._ahead = self._ahead, None
        if ahead is None:
            return
        line = self._line
        ended = time.perf_counter()
        self.doing = "ahead wait"
        if did != "translate":
            ahead.end()  # (at its next region: the step's stop stopped it already, or a failure ends it here)
        else:
            ahead.thread.join()  # (a turn meanwhile stops it at its next region: the step's `Preempt`)
        waited = time.perf_counter() - ended
        entry = ahead.entry
        why = "" if ahead.complete else (ahead.why or "stopped")
        if not why and (did != "translate" or stop.is_set()):
            why = "stopped" if stop.is_set() else "failed"  # (a turn as it ended too: nothing more before its page)
        if not why:
            with self._lock:
                if entry not in self.entries or (entry.raw is None and entry.frame is None) or entry.found is not None:
                    why = "left"  # (dropped, let go over the caps, caught anew)
        taken = 0.0
        page_done = False
        if not why:
            self.doing = "ahead taken"
            began = time.perf_counter()
            own, self._line = self._line, None  # (the read's line was the read ahead's own)
            if self._step_seq is not None:
                pipeline.last_seq = self._step_seq  # (where the reader was, as the step after has it: put back after)
            try:
                read = self._read(pipeline, entry, stop, ahead=ahead)
                why = "" if read == "read" else (read or "left")
            except _AheadRefused as e:
                why = e.why
            except Cancelled:  # (not met: nothing is left to read - as a read stopped, it is read again)
                why = "stopped"
            finally:
                self._line = own
            taken = time.perf_counter() - began
            if not why:
                with self._lock:
                    entry.ahead = entry in self.entries
                    # (nothing on it to translate - all of it in the cache, or no line -: the taking up finished the
                    # page, as its read step would have; said on this line, the read ahead's own being written)
                    page_done = (entry not in self.entries
                                 and entry.screen.stages.get("translate") in ("done", "skipped"))
                    if entry.provisional:
                        entry.work_s += ahead.read_s  # (what throwing it away at its check wastes)
        if why:
            with self._lock:
                if entry in self.entries and entry.screen.stages.get("read") == "working":
                    self.tell(entry.screen, "read", "waiting")
        with self._lock:
            self.aheads[why or "kept"] = self.aheads.get(why or "kept", 0) + 1
            if did == "translate":
                self.ahead_waits.append(waited)
        if did == "translate" and stop.set_at is not None and counts_wait:  # (a turn waited for the read's end or its
            # taking up)
            self.last_wait = time.monotonic() - stop.set_at
            self.waits.append(self.last_wait)
        if line is not None:
            line.note(ahead_read=why or "kept", ahead_wait_ms=round(1000 * waited, 1),
                      ahead_taken_ms=round(1000 * taken, 1))
            if page_done:
                line.note(ahead_page_done=True)  # (the page read ahead finished as it was taken up: `behind_lines`)
            line.timings = {"translate": ended - line.t0, "ahead wait": waited, "ahead taken": taken}

    def _translate_page(self, pipeline: Any, entry: Entry, stop: Preempt, settings: Any) -> str:
        """What is still to translate of *entry*'s units (held to the cache first: `Pipeline.resync`) asked for as a
        run of units (`translate.sequence.translate_units`), stopped between line requests,
        what was answered by then stored - stopped before its first request too (`_stopped_without_a_request`: the
        page stays). Its requests get the pairs in the order of work, as the page on show's do: a
        translator that grows them (`GrowingContext`) has them grown as it answers; for one that does not, the pairs
        answered (`_Recording`) join the pages' pairs (`Pipeline._context`) as the step ends, stopped or not."""
        from .translate.base import GrowingContext, grows_context

        if entry.provisional:
            return self._translate_apart(pipeline, entry, stop, settings)
        units = [pipeline.resync(u) for u in entry.units or []]
        todo = [u for u in units if u.japanese()]
        if not todo:
            self._finish(entry, "translate", "done")
            return "translate"
        translator = pipeline.translator
        s = pipeline.settings
        language = getattr(s, "target_language", "English")
        notes = pipeline.premises()
        context = getattr(pipeline, "_context", None)
        on = bool(getattr(context, "maxlen", 0))
        grown_pairs = getattr(pipeline, "_grown", None)
        grown = on and grows_context(translator) and isinstance(grown_pairs, GrowingContext)
        self.tell(entry.screen, "translate", "working")
        host = _Host(pipeline, stop, threading.Lock())
        total = sum(len(u.japanese()) for u in todo)
        self.progress(entry.screen, 0, total)
        host.on_line = lambda n: self.progress(entry.screen, min(n, total), total)
        if grown:
            recent: Any = grown_pairs
        else:
            recent = _Recording(pipeline.context_pairs() if on else (),
                                maxlen=max(0, int(getattr(s, "context_pairs", 40))))
        line = self._line
        self._start_ahead(pipeline, entry, stop)  # (``behind_read_ahead``: the next page read beside it)
        try:
            # (computed one class below the desktop: the engine's server; ``warm_cut``: a request's beginning the server
            # does not hold computed in steps first, a turn waiting for one of them)
            with asking_behind(translator), stepped_behind(pipeline, translator):
                host._translate_units(todo, recent, notes, [], language)
        finally:  # (stopped too - `Cancelled`, the lines answered by then stored -: what was answered goes on as context)
            if isinstance(recent, _Recording) and on and context is not None and recent.added:
                context.append(list(recent.added))  # (the pages' pairs of a translator that does not grow them)
            if line is not None:
                line.note(lines=sum(len(u.japanese()) for u in todo), stored=host.stored, failed=len(host.failed))
        if host._fatal is not None:
            if getattr(host._fatal, "code", "") == "ollama.not_answering":
                # (the translator does not answer, asked again and, when TASlation started it, started again: the
                # backlog pauses until the next answer, F5 or Auto on - `follow_silence` - and says so, in the status
                # line only: it is no page on show's)
                self.pause("no_answer")
                self._post("model_status", message=host._fatal, behind=True)
            else:
                with self._lock:
                    self.fatal = host._fatal
            self.tell(entry.screen, "translate", "waiting")
            return "failed"
        if all(id(u) in host.complete for u in todo):
            entry.screen.behind_did = "translated"
            self._finish(entry, "translate", "done")
        elif stop.is_set():
            _stopped_without_a_request()
        else:  # (a failed request, a line the model would not give: the page asks for it when shown again)
            self._finish(entry, "translate", "failed")
        return "translate"

    def _translate_apart(self, pipeline: Any, entry: Entry, stop: Preempt, settings: Any) -> str:
        """`_translate` of a page caught on sight: what is still to translate of its units (held to the cache first,
        `Pipeline.resync`, the regions it holds a translation for apart left out) asked for as a run of units, as for
        a page caught for good, but with nothing stored (`_ApartPipeline`, `_ApartHost`): the translations, the lines
        kept for reuse, the names learnt, the pairs answered (its requests start from the pages' pairs, read without
        cutting them, and add nothing to them), the tally and the lines the translator counted as asked for are held
        in the entry's `_Apart` - the translator's own count put back as it was before the step -, for the check at
        the page's next showing (`check_shown`)."""
        apart = entry.apart
        if apart is None:
            self._finish(entry, "translate", "failed")
            return "failed"
        views = []
        for u in (pipeline.resync(u) for u in entry.units or []):
            left = [r for r in u.japanese() if id(r) not in apart.texts]
            if left:  # (a view of the unit with what it still lacks: the regions held apart are answered already)
                view = copy.copy(u)
                view.regions = left
                views.append(view)
        if not views:
            self._finish(entry, "translate", "done")
            return "translate"
        translator = pipeline.translator
        s = pipeline.settings
        language = getattr(s, "target_language", "English")
        seen = _ApartPipeline(pipeline, apart)
        notes = seen.premises()
        on = bool(getattr(getattr(pipeline, "_context", None), "maxlen", 0))
        recent = _Recording(seen.context_pairs() if on else (), maxlen=max(0, int(getattr(s, "context_pairs", 40))))
        draws = getattr(translator, "draws", None)
        before = draws() if callable(draws) else None
        self.tell(entry.screen, "translate", "working")
        host = _ApartHost(seen, stop, threading.Lock(), apart)
        total = sum(len(u.japanese()) for u in views)
        self.progress(entry.screen, 0, total)
        host.on_line = lambda n: self.progress(entry.screen, min(n, total), total)
        line = self._line
        self._start_ahead(pipeline, entry, stop)  # (``behind_read_ahead``: the next page read beside it)
        try:
            # (one class below the desktop; ``warm_cut``: in steps where the server does not hold the beginning)
            with asking_behind(translator), stepped_behind(pipeline, translator):
                host._translate_units(views, recent, notes, [], language)
        finally:  # (stopped too: what was answered by then is held apart as well)
            if on:
                apart.pairs.extend(recent.added)
            apart.reused += seen.line_tally.reused
            apart.asked += seen.line_tally.asked
            if before is not None and pipeline.translator is translator:
                after = draws()
                for source, n in after.items():
                    more = int(n) - int(before.get(source, 0))
                    if more > 0:
                        apart.draws[source] = apart.draws.get(source, 0) + more
                translator.set_draws(before)  # (as it was: a line asked for again on show is drawn as if never asked)
                apart.translator = id(translator)
            if line is not None:
                line.note(lines=sum(len(u.japanese()) for u in views), stored=host.stored, failed=len(host.failed))
        if host._fatal is not None:
            if getattr(host._fatal, "code", "") == "ollama.not_answering":
                self.pause("no_answer")
                self._post("model_status", message=host._fatal, behind=True)
            else:
                with self._lock:
                    self.fatal = host._fatal
            self.tell(entry.screen, "translate", "waiting")
            return "failed"
        if all(id(u) in host.complete for u in views):
            entry.screen.behind_did = "translated"
            self._finish(entry, "translate", "done")
        elif stop.is_set():
            _stopped_without_a_request()
        else:
            self._finish(entry, "translate", "failed")
        return "translate"

    def _finish(self, entry: Entry, stage: str, state: str) -> None:
        """*entry*'s work over (*stage* told *state*): it leaves the backlog, its read kept for the page's next
        showing (`keep_done`) - but a page caught on sight whose translation is over, which waits with what it holds
        apart for its check at that showing (`_unchecked`; its frame let go) -, and the totals are told at once."""
        with self._lock:
            if entry in self.entries:
                self.entries.remove(entry)
            self._frame_gone(entry)
            if (entry.provisional and stage == "translate" and entry.apart is not None
                    and any(s is entry.screen for s in self.screens)):
                entry.finished = state
                entry.raw = entry.frame = None
                entry.held_bytes = 0
                self._unchecked[entry.screen.sight] = entry
            else:
                if stage == "translate" and not entry.provisional:
                    self.keep_done(entry)  # (its read, for the page's next showing)
                entry.let_go()
        self.tell(entry.screen, stage, state)
        self.totals()  # (its lines no longer to go from now: a step goes on after it - the cut warmed, a read ahead
        # taken up -, and the pane said the finished page's lines meanwhile)

    # ------------------------------------------------------------------ what a turn waited for
    def wait_stats(self) -> dict[str, float]:
        w = sorted(self.waits)
        if not w:
            return {"n": 0}
        return {"n": len(w), "median": w[len(w) // 2], "max": w[-1]}


def thumb_of(image: Any, units: Sequence[Any] | None) -> Any:
    """The small picture of *image*'s page units' span (`frames.page_thumb`: 1.5 ms from a 1920 x 1080 frame, 6 from
    3840 x 2160, the interpreter's lock let go most of that time); None for no frame, no units or a failure (the
    column draws a page's plain shape)."""
    from .frames import page_thumb

    box = _span(list(units or ()))
    if image is None or box is None:
        return None
    try:
        return page_thumb(image, box)
    except Exception:  # noqa: BLE001 - no picture
        LOG.debug("backlog: a page's small picture not made", exc_info=True)
        return None


class Tracking:
    """A page job of normal reading on show in the window (`ui.jobs._job_translate`), told to the window as it goes
    and, turned past, caught by the backlog or not (see the module's docstring). Made on the worker for the job; its
    gate's confirmation calls it on the window's thread (`PageGate.on_kept`)."""

    def __init__(self, backlog: Backlog, pipeline: Any, image: Any, gate: Any, hwnd: Any) -> None:
        self.backlog = backlog
        self.pipeline = pipeline
        self.image = image
        self.gate = gate
        self.hwnd = hwnd
        self.screen: Screen | None = None
        self.read_done = False
        self.reported = False
        self.reuse = ""  # (what `Backlog.lend` said of the page: "" before its units were known)
        self.ended = False  # (`finished` or `cancelled` came: else the job failed, `over`)
        self.work: Any = None  # (the job's `PageWork`, once its units are known)
        self.started = time.monotonic()  # (the job's start: its page's first sight where it has no gate)
        self.turn: dict[str, Any] | None = None  # (turned past: its ``turned_past`` line's numbers, `_log_turn`)
        self.sight = ""  # (what the check of a page caught on sight said as its units were known: `Backlog.check_shown`)
        self.sight_why = ""  # (why it was not caught on sight, turned past: `_sight_why`, the backlog's ``refused``)
        # (how the turn that left it came, the following of the turns' - ``by``: "key" or "wheel", ``still_ms``,
        # ``refused`` -, set by the worker from the job's cancel as it is cancelled: its ``turned_past`` line's too)
        self.turn_facts: dict[str, Any] = {}
        # (its page's small picture, made on the worker once its first line is lettered or its job ends: `lettered`;
        # told once both it is made and the frame is confirmed, `_report`)
        self.thumb: Any = None
        self.made = False  # (`lettered` came: the picture made, or none to be had)
        self.pictured = False
        self.turned = False  # (the job ended as the reader turned from its page: `cancelled`)
        self._lock = backlog._lock
        backlog.resume("stop")  # (the reader reads on: Stop and a release paused the backlog until now)
        backlog.resume("release")
        with backlog._lock:
            backlog.fatal = None

    def _within(self) -> int:
        return int(getattr(self.pipeline.settings, "fingerprint_max_distance", 36) or 36)

    def attach(self, work: Any) -> None:
        """*work* (`PageWork`) tells this as the job goes. A job without one (no gate: a page taken as settled, one
        from the cache) has its screen found and told when it ends (`finished`)."""
        if work is not None:
            work.on_units = self.on_units
            work.on_read = self.on_read

    def on_units(self, work: Any) -> None:
        """(the worker, in `process`) The capture's page units are known: its screen found, its entry held while it is
        on show - a page caught on sight checked against the frame on show first (`Backlog.check_shown`: the same
        picture, what its work held apart given to this job; else thrown away), then what the backlog read of the page
        given to the job in place of a reading (`Backlog.lend`) -; told to the window once the gate is confirmed (at
        once when it is)."""
        units = list(work.units or [])
        self.work = work
        if not units:
            self.backlog.show(None)
            return
        screen = self.backlog.screen_for(units, self._within())
        self.screen = screen
        self.backlog.hold(screen)
        self.sight = self.backlog.check_shown(screen, work, self.pipeline, self._within(), self.image)
        self.reuse = self.backlog.lend(screen, work, self.pipeline, self._within())
        analysis.fact("lent", self.reuse or "none")  # (the page's line: what came of the work behind the reader)
        analysis.fact("behind_did", screen.behind_did or "none")
        if self.sight:
            analysis.fact("sight", self.sight)  # (a page caught on sight: what its check said)
        on_kept = getattr(self.gate, "on_kept", None)
        if self.gate is None:
            self._report()
        elif on_kept is not None:
            on_kept(self._report)

    def on_read(self, work: Any) -> None:
        """(the worker) Every unit the job reads is read (none to read: a page the cache holds, `Pipeline.process`)."""
        with self._lock:  # (the backlog's: told in order with the confirmation's, `_report`)
            self.read_done = True
            if self.reported and self.screen is not None:
                self._progress("read", "done")
                self._progress("translate", "working")

    def _progress(self, stage: str, state: str) -> None:
        """(under the lock) The job's progress told: a stage the screen was told done or skipped - the page done by
        the backlog or a job before, shown translated from the cache - is never told at work again while it is on
        show (its job's end says what came of it, `finished`)."""
        screen = self.screen
        if screen is None:
            return
        if state == "working" and screen.stages.get(stage) in ("done", "skipped"):
            return
        self.backlog.tell(screen, stage, state)

    def _report(self) -> None:
        """(the frame confirmed) The screen on show, and how far its job is: its read done once every unit is read,
        or when the backlog's read of it is lent whole (`Backlog.lend`: nothing read on show)."""
        screen = self.screen
        if screen is None:
            return
        b = self.backlog
        with self._lock:
            self.reported = True
            screen.missed = False  # (a page told as gone by is on show now)
            read = self.read_done or self.reuse == "reused"
            self._progress("read", "done" if read else "working")
            if read:
                self._progress("translate", "working")
            merge_missed(b, screen, self._within())
            b.show(screen)
            thumb = self.thumb if not self.pictured else None
            self.pictured = self.pictured or thumb is not None
        b.give_picture(screen, thumb)  # (made already: told now; else told as it is made, `lettered`)
        b.totals()

    def lettered(self) -> None:
        """(the worker: the page's first line lettered - the first ``translated`` event posted -, or its job over) Its
        small picture made now, after what the reader waits for, and told once the frame is confirmed (`_report`; at
        once where it is); the pictures deferred of pages turned past made after it (`Backlog.pictures_due`). Once."""
        if not self.made and self.image is not None and self.work is not None:
            self.made = True
            self.thumb = thumb_of(self.image, getattr(self.work, "units", None))
        screen = self.screen
        with self._lock:
            give = self.reported and not self.pictured and self.thumb is not None and screen is not None
            self.pictured = self.pictured or give
        if give:
            self.backlog.give_picture(screen, self.thumb)
        self.backlog.pictures_due()

    def _left(self, state: str) -> None:
        """The job ends with its page neither done nor caught: a stage it told the window as at work is told *state*
        ("waiting": still to do - read, or asked for the rest, when shown again -; "failed": the job failed), never
        left at work with nothing at work on it. Nothing when it told the window nothing."""
        screen = self.screen
        if screen is None or not self.reported:
            return
        for stage in ("read", "translate"):
            if screen.stages.get(stage) == "working":
                self.backlog.tell(screen, stage, state)
        self.backlog.totals()

    def finished(self, result: Any) -> None:
        """(the worker) The job is done, the page shown: its stages ended as they came out."""
        self.ended = True
        b = self.backlog
        b.finished_at = time.monotonic()
        screen = self.screen
        if screen is None:
            units = list(getattr(result, "units", None) or [])
            if not units:
                b.show(None)
                return
            screen = self.screen = b.screen_for(units, self._within())
        if self.gate is not None and not self.gate.confirmed:  # (its confirmation taken back: a sharper picture
            b.release(screen, done=False)  # of the page came, whose own job tells it)
            self._left("waiting")
            return
        regions = list(getattr(result, "regions", None) or [])
        untranslated = any(getattr(r, "status", "") == "untranslated" for r in regions)
        translated = any(getattr(r, "translated_text", "") for r in regions)
        error = getattr(result, "error", "")
        b.tell(screen, "read", "done")
        if error or untranslated:
            b.tell(screen, "translate", "failed")
        else:
            b.tell(screen, "translate", "done" if translated else "skipped")
        screen.missed = False
        b.release(screen, done=not (error or untranslated))
        self._keep_read(screen)
        b.show(screen)
        b.totals()
        self.lettered()  # (a page from the cache, one with nothing to letter: its picture now)

    def _keep_read(self, screen: Screen) -> None:
        """(the page done on show) What the job read of every unit it read, kept for the page's next showing
        (`Backlog.keep_done`): that showing finds and reads nothing, as for a page the backlog did, where what was
        lettered ahead of it (`Pipeline.keep_shown`) does not serve it (another frame of the page, of the same size)."""
        work = self.work
        if work is None or not getattr(work, "read", None) or not getattr(work, "read_all", False):
            return
        try:
            sig = self.pipeline.read_signature(list(work.units))
        except Exception:  # noqa: BLE001 - not kept: the next showing reads the page as ever
            return
        size = tuple(work.size) if getattr(work, "size", None) else None
        self.backlog.keep_done(Entry(screen, self.hwnd, read=dict(work.read), page_units=list(work.units),
                                     size=size, sig=sig))

    def cancelled(self, turned: bool, work: Any, at: float | None = None) -> None:
        """(the worker, the job raised `Cancelled`) *turned*: the reader turned away from the page (`turn_away`; *at*:
        when, ``turned_at`` of the job's cancel); a page whose gate was sealed is caught (when the caps allow), one
        whose frame went by or was never confirmed is caught on sight when its frame was held (`_catch_on_sight`),
        else told as gone by, one with no gate (F5, a page taken as settled, a sharper frame read again: the module's
        docstring) is told as waiting for its next showing, not caught. A page turned past, and one whose frame went
        by, has its ``turned_past`` line in the analysis log (`_log_turn`: at once, or as the page kept for now is
        decided)."""
        self.ended, self.turned = True, bool(turned)
        b = self.backlog
        gate = self.gate
        screen = self.screen
        gone_at, since = getattr(gate, "gone_at", None), getattr(gate, "shown_since", None)
        went_by = gate is not None and gate.state == "dropped" and not _soft(gate) and gone_at is not None and \
            since is not None and (gone_at - since) * 1000 >= SHOWN_AT_LEAST_MS and \
            getattr(gate, "gone_by", "") == "window"
        if turned or went_by:
            self._measure_turn(at)
        if went_by and screen is not None:
            # (its frame changed before it was confirmed: a page that went by - caught on sight when the viewer held
            # its frame; else told so, unless the screen is known already)
            b.release(screen, done=False)
            if self._catch_on_sight(work):
                return
            if not screen.stages and not screen.seq:
                screen.missed = True
                b.tell(screen, "read", "missed")
            b.totals()
            self._log_turn(False, _why_not(gate) or "not_confirmed")
            return
        if screen is None:
            self._log_turn(False, _why_not(gate) or "no_units")  # (turned before its units were known)
            return
        if gate is not None and not gate.confirmed:  # (its confirmation taken back, or never given: what it told
            b.release(screen, done=False)  # the window waits for the page's next job - or, turned past, its frame
            if turned and self._catch_on_sight(work):  # held, it is caught on sight)
                return
            self._left("waiting")
            self._log_turn(False, _why_not(gate) or "not_confirmed")
            return
        if not turned:  # (Stop, the close: the page stays as it is - still to do, read or asked when shown again)
            for stage in ("read", "translate"):
                if screen.stages.get(stage) not in ("done", "failed", "skipped"):
                    b.tell(screen, stage, "waiting")
            b.release(screen, done=False)
            b.totals()
            return
        if gate is not None and not _sealed(gate) and not _soft(gate) and _settled(gate):  # (kept for now: caught
            # once sealed, `Backlog.settle_pending`)
            with b._lock:
                b.pending.append((self, work))
            if self.turn is not None:
                self.turn["held"] = True
            b.tell(screen, "translate", "waiting")
            return
        self.catch(work)

    def _measure_turn(self, at: float | None) -> None:
        """(the page turned past, `cancelled`) How long its frame had been on show by the turn - *at* (`turn_away`'s
        mark; the frame's change for a gate the window dropped; else now) -, from its job's start on that frame
        (`PageGate.shown_since`; the job's own start where it had no gate) and from its confirmation
        (`PageGate.confirmed_since`; None where there was none): its ``turned_past`` line's numbers (`_log_turn`)."""
        gate = self.gate
        end = at if at is not None else time.monotonic()
        if gate is not None and getattr(gate, "gone_by", "") == "window" and getattr(gate, "gone_at", None) is not None:
            end = float(gate.gone_at)
        since = getattr(gate, "shown_since", None) if gate is not None else self.started
        confirmed = getattr(gate, "confirmed_since", None) if gate is not None else None
        self.turn = {"shown_ms": 1000 * (end - since) if isinstance(since, (int, float)) else None,
                     "confirmed_ms": (1000 * (end - confirmed) if isinstance(confirmed, (int, float))
                                      and confirmed <= end else None),
                     "held": False, "end": end}

    def _log_turn(self, caught: bool | str, why: str = "") -> None:
        """The page's ``turned_past`` line in the analysis log (`analysis.turned_past`: numbers and names only), once,
        when it was turned past (`_measure_turn`): how it was caught (*caught*: "sealed", "on_sight", or False; True
        is "sealed"), and why not for good (`_why_not`, the caps: "caps") - nor on sight (``sight_why``: `_sight_why`,
        the backlog's refusals) -, with the ms it had been on show, the ms the viewer held its frame from the moment it
        came to the capture and from what that is counted (``frame_held_ms``, ``held_from``: `PageGate.frame_held_ms`,
        `PageGate.held_from` - what `_sight_why` judges -), the ms after its job's start its frame was last known on
        show (``held_ms``: `PageGate.held_ms`, as the lines before 2026-11-29's second change count it) and the number
        of looks that still found it (``seen``: `PageGate.seen_count`), the ms from the last of those looks to the turn
        (``seen_to_turn_ms``: the end ``shown_ms`` has; None, no look found it), the ms from its job's start to the
        viewer's next frame after the last capture that showed it (``next_frame_ms``: `PageGate.until_at`,
        `ui.live._frame_left`; None where not known), the ms from the look that captured its frame to its job's start
        (``frame_ms``: the window's own work on the frame first, `PageGate.frame_at`; None where not known) and from
        the frame's arrival at the capture to that look (``arrival_ms``: `PageGate.arrived_at`; None where not known),
        its frame's mean fine detail, its crispness and the soft threshold that was compared with (``detail``,
        ``crisp``, ``soft_below``: `ui.live._early_start`; None where not judged), whether its job had a gate, was kept
        for now (``held``) and had read every unit (``read_all``: what was caught is its reading, not its frame),
        whether it was told as gone by too fast (``missed``), the screen's number and its units."""
        turn = self.turn
        if turn is None or turn.get("logged"):
            return
        turn["logged"] = True
        how = "sealed" if caught is True else caught if caught in ("sealed", "on_sight") else False
        screen, work, gate = self.screen, self.work, self.gate
        since, looked = getattr(gate, "shown_since", None), getattr(gate, "frame_at", None)
        try:
            analysis.turned_past(how, "" if how == "sealed" else (why or "other"), turn.get("shown_ms"),
                                 turn.get("confirmed_ms"), gate=gate is not None, held=bool(turn.get("held")),
                                 read_all=bool(work is not None and getattr(work, "read_all", False)
                                               and getattr(work, "read", None)),
                                 missed=bool(getattr(screen, "missed", False)),
                                 screen=int(getattr(screen, "seq", 0) or 0),
                                 units=len(getattr(work, "units", None) or ()),
                                 frame_held_ms=_number(getattr(gate, "frame_held_ms", None)),
                                 held_from=str(getattr(gate, "held_from", "") or "none"),
                                 held_ms=_number(getattr(gate, "held_ms", None)),
                                 seen=int(getattr(gate, "seen_count", 0) or 0) if gate is not None else 0,
                                 seen_to_turn_ms=_span_ms(getattr(gate, "seen_at", None), turn.get("end")),
                                 next_frame_ms=_span_ms(since, getattr(gate, "until_at", None)),
                                 frame_ms=_span_ms(looked, since),
                                 arrival_ms=_span_ms(getattr(gate, "arrived_at", None), looked),
                                 detail=_number(getattr(gate, "detail", None)),
                                 crisp=_number(getattr(gate, "crisp", None)),
                                 soft_below=_number(getattr(gate, "soft_below", None)),
                                 sight_why=None if how else (self.sight_why or _sight_why(
                                     gate, getattr(self.pipeline, "settings", None)) or "none"),
                                 **_turn_facts(self.turn_facts))
        except Exception:  # noqa: BLE001 - the log never stops the work
            LOG.debug("backlog: a page turned past could not be logged", exc_info=True)

    def catch(self, work: Any) -> None:
        """(the page turned past, its gate sealed or soft, or none) Caught when it may be (see the module's
        docstring) - for good, else on sight (`_catch_on_sight`: a gate not confirmed for good whose frame the viewer
        held) -, else told as not caught (`tell_not_caught`): a page whose job had a gate as one that went by, one
        whose job had none as one waiting for its next showing - it is no page that went by too fast."""
        b = self.backlog
        gate = self.gate
        screen = self.screen
        if screen is None:
            return
        b.refused = ""
        good = gate is not None and _sealed(gate) and not _soft(gate) and _settled(gate)
        caught = good and b.catch(screen, self.image, work, self.pipeline, self.hwnd)
        if not caught:
            refused = b.refused
            if not good and self.turn is not None and self._catch_on_sight(work):
                return
            if good:
                self.sight_why = refused or "other"  # (caught for good it would have been: not tried on sight)
            self.tell_not_caught(went_by=gate is not None, why=_why_not(gate) or refused or "other")
            return
        b.tell(screen, "read", "done" if work is not None and work.read_all and work.read else "waiting")
        b.tell(screen, "translate", "waiting")
        b.totals()
        self._log_turn("sealed")

    def _catch_on_sight(self, work: Any) -> bool:
        """(the page turned past, its gate not confirmed for good) The page caught on sight when it may be: catch_on_sight
        on, a gate, not soft, not taken back, its frame held by the viewer (`_sight_why`), on show SHOWN_AT_LEAST_MS or
        more by the turn ("moment" when not: what a page that went by needs too), and room under the caps
        (`Backlog.catch_on_sight`; the entry it was caught on sight with before kept when this showing's check found
        the same picture). Then it is told as caught - its stages as its entry has them -, counted with the pages
        behind the reader, and has its ``turned_past`` line ("on_sight"). Whether it was; when not, why in
        ``sight_why``."""
        b = self.backlog
        screen = self.screen
        self.sight_why = _sight_why(self.gate, getattr(self.pipeline, "settings", None))
        shown = (self.turn or {}).get("shown_ms")
        if not self.sight_why and isinstance(shown, (int, float)) and shown < SHOWN_AT_LEAST_MS:
            self.sight_why = "moment"  # (on show less than a page that went by is: a frame on its way, `ui.live`)
        if self.sight_why or screen is None:
            return False
        b.refused = ""
        entry = b.catch_on_sight(screen, self.image, work, self.pipeline, self.hwnd, keep=self.sight == "same")
        if entry is None:
            self.sight_why = b.refused or "other"
            return False
        if self.thumb is not None:  # (never reported: its picture made already, or after the next page's first line)
            b.give_picture(screen, self.thumb)
        else:
            b.defer_picture(screen, self.image, getattr(work, "units", None))
        if entry.finished:  # (its work over before, its check to come: as it was)
            b.tell(screen, "read", "done")
            b.tell(screen, "translate", entry.finished)
        else:
            b.tell(screen, "read", "done" if entry.read or entry.units is not None else "waiting")
            b.tell(screen, "translate", "waiting")
        b.totals()
        self._log_turn("on_sight", _why_not(self.gate) or "not_confirmed")
        return True

    def tell_not_caught(self, went_by: bool = True, why: str = "") -> None:
        """(the page turned past, not caught: `catch`, and `Backlog.settle_pending` for a page kept for now whose
        confirmation was taken back) What its entry held goes back to the backlog (`Backlog.release`), and every stage
        not done is told "missed", the screen counted among the pages gone by (``backlog``'s dropped) when its
        translation was missed - as "waiting" when the backlog goes on with an entry of the page that was held while it
        was on show, and when the page did not go by (*went_by* False: a page job with no gate, which is never caught -
        see the module's docstring -: read, or asked for the rest, when the viewer shows it again, as after Stop). Every
        such page is counted in ``not_caught``, and has its ``turned_past`` line with *why* (`_log_turn`; none given:
        the gate's, `_why_not` - a confirmation kept for now and taken back: "not_sealed")."""
        b = self.backlog
        screen = self.screen
        if screen is None:
            return
        b.not_caught += 1
        b.release(screen, done=False)
        with b._lock:
            waiting = b._unchecked.get(screen.sight)  # (caught on sight before, its check to come)
            queued = any(e.screen is screen for e in b.entries) or (waiting is not None and waiting.screen is screen)
        state = "missed" if went_by and not queued else "waiting"
        for stage in ("read", "translate"):
            if screen.stages.get(stage) not in ("done", "failed", "skipped"):
                b.tell(screen, stage, state)
        screen.missed = state == "missed" and screen.stages.get("translate") == "missed"
        b.totals()
        self._log_turn(False, why or _why_not(self.gate) or "other")

    def over(self) -> None:
        """(the worker, the job's end, however it ended) What the backlog held for the page while it was on show
        (`Backlog.hold`) and was not let go of goes back to it; a job that ended neither done nor cancelled (it
        failed) leaves no stage told at work."""
        screen = self.screen
        if screen is not None and self.backlog.held_entry(screen) is not None:
            self.backlog.release(screen, done=False)
        if not self.ended:
            self._left("failed")
        if screen is not None and not self.made:  # (ended before its first line was lettered: its picture all the
            if self.turned:  # same - after the next page's first line where the reader turned on, else now)
                self.backlog.defer_picture(screen, self.image, getattr(self.work, "units", None))
            else:
                self.lettered()

    def kept_later(self, work: Any) -> bool:
        """A page turned past whose confirmation was kept for now (`Pipeline.decide_kept`): caught once it is sealed."""
        return self.gate is not None and self.gate.confirmed and not _sealed(self.gate)


# how a turn of the following of the turns came (`ui.turnfollow`), as its page's ``turned_past`` line tells it
TURN_FACTS = ("by", "key", "still_ms", "inputs", "refused")


def _turn_facts(facts: dict[str, Any] | None) -> dict[str, Any]:
    """Of *facts*, the TURN_FACTS that may go into an analysis line as they are (a number, a boolean, a short name,
    or None): nothing else, so that no key of the line's own is ever given twice."""
    def plain(v: Any) -> bool:
        return v is None or isinstance(v, (int, float, bool)) or (isinstance(v, str) and len(v) <= 32)

    facts = facts or {}
    return {k: facts[k] for k in TURN_FACTS if k in facts and plain(facts[k])}


def _number(value: Any) -> float | None:
    """*value* as a number for the analysis log (None for anything else)."""
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _span_ms(start: Any, end: Any) -> float | None:
    """The ms from *start* to *end* (`time.monotonic` moments) for the analysis log, to 0.1 ms; None unless both are
    numbers."""
    a, b = _number(start), _number(end)
    return None if a is None or b is None else round(1000.0 * (b - a), 1)


def _why_not(gate: Any) -> str:
    """The first of the catch's conditions on *gate* that fails (the analysis log's ``turned_past`` lines): "no_gate"
    (a page job with none), "soft" (its frame looked soft), "not_settled" (confirmed while the frames still changed) -
    the three that last -, "not_confirmed" (its frame changed or was given up before its confirmation), "not_sealed"
    (a confirmation that could still be taken back, or was); "" when none fails (the caps decide: `Backlog.catch`)."""
    if gate is None:
        return "no_gate"
    if _soft(gate):
        return "soft"
    if not _settled(gate):
        return "not_settled"
    if gate.confirmed:
        return "" if _sealed(gate) else "not_sealed"
    return "not_sealed" if getattr(gate, "gone_by", "") == "taken back" else "not_confirmed"


def _soft(gate: Any) -> bool:
    """Whether *gate*'s frame looked soft (`ui.live`: a viewer seen to draw a page soft first)."""
    return bool(getattr(gate, "soft", False))


def _settled(gate: Any) -> bool:
    """Whether *gate*'s frame had stayed as it is when it was confirmed (``settled``, set by `ui.live`; a gate it was
    not set on: confirmed is settled)."""
    return bool(getattr(gate, "settled", True))


def _sealed(gate: Any) -> bool:
    """Whether *gate*'s confirmation lasts for good (`PageGate.sealed`; a gate that cannot be taken back: confirmed)."""
    sealed = getattr(gate, "sealed", None)
    return bool(gate.confirmed if sealed is None else sealed)


def merge_missed(backlog: Backlog, screen: Screen, within: int) -> None:
    """A screen confirmed: a page told as gone by just before it whose fingerprint is near enough
    (MERGE_WITHIN times *within*) was this screen (a soft picture of it, drawn first): told as merged into it."""
    from .fingerprint import hamming

    with backlog._lock:
        gone = [s for s in backlog.screens if s.missed and s is not screen and s.seq
                and hamming(s.fingerprint, screen.fingerprint) <= MERGE_WITHIN * within]
        for s in gone:
            backlog.screens.remove(s)
    for s in gone:
        backlog._post("page_stage", seq=s.seq, fingerprint=s.fingerprint, stage="read", state="merged",
                      into=screen.seq or None, reading=True)


# ---------------------------------------------------------------------- the window's side (`ui.jobs`)
def backlog_of(window: Any, make: bool = True) -> Backlog | None:
    """*window*'s backlog (made on first use with *make*: its events go to the window's ``_post``)."""
    backlog = getattr(window, "_backlog", None)
    if backlog is None and make and hasattr(window, "_post"):
        backlog = Backlog(window._post)
        window._backlog = backlog
    return backlog


def tracking_for(window: Any, image: Any, gate: Any, again: Any = None, replace_edited: bool = False) -> Tracking | None:
    """(the worker, a page job of *window* starting) Its `Tracking`: None for "Translate again". While developer
    measuring is on (`Pipeline.measuring`) the work behind the reader goes on as in normal reading, over the session's
    own stores (`Pipeline.measure_stores`: what it reads and stores is kept nowhere else, and the window drops the
    backlog as the mode begins and as it ends, `ui.measure`); None only while measuring with no stores of the
    session's given, or with a cache open that is not theirs (every page then read afresh:
    `Pipeline.foreign_cache`)."""
    if again is not None or replace_edited:
        return None
    pipeline = getattr(window, "pipeline", None)
    if getattr(pipeline, "measuring", False) and getattr(pipeline, "measure_stores", None) is None:
        return None
    if _foreign(pipeline):
        return None
    backlog = backlog_of(window)
    if pipeline is None or backlog is None:
        return None
    backlog.settle_pending()  # (the job before it, kept for now, was decided before this one: `next_job`)
    if getattr(pipeline, "behind_paused", False):
        pipeline.behind_paused = False  # (a page read again: the model is wanted again, `release`)
    win = getattr(window, "selected", None)
    return Tracking(backlog, pipeline, image, gate, getattr(win, "hwnd", None))


def catch_frame(window: Any, image: Any, hwnd: Any, facts: dict[str, Any] | None = None,
                shown_ms: float | None = None) -> str:
    """(a thread of the following of the turns', `ui.turnfollow`) A page the reader turned past with no page job on
    it - pages flipped through faster than the worker came to them: the job of the page before still on its way out -
    caught for good from the frame the turn secured (*image*: as the window reads a capture, cut to the client area
    and bars painted over), when the caps allow, as a job's frame is caught (`Backlog.catch` with no work: its frame
    packed, read behind the reader), and told as waiting; its ``turned_past`` line (``direct``; *facts*: how the turn
    came - by, still_ms -, *shown_ms*: since the picture came). Never while developer measuring has no stores of the
    session's, nor over a cache that is not the measuring session's (`tracking_for`'s conditions), nor before the
    worker has made the window's backlog with a page job, nor over a page the backlog holds for good already (flipped
    past twice: "caught_before", it is worked on or done). What came of it: "caught", or why not: "measuring",
    "no_backlog", "no_units", "caught_before", "caps", "dropped", "no_frame", "failed"."""
    pipeline = getattr(window, "pipeline", None)
    why, caught, screen, units = "", False, None, []
    if pipeline is None or not hasattr(window, "_post"):
        why = "no_backlog"
    elif (getattr(pipeline, "measuring", False) and getattr(pipeline, "measure_stores", None) is None) \
            or _foreign(pipeline):
        why = "measuring"
    backlog = backlog_of(window, make=False) if not why else None  # (made by the worker alone: `tracking_for`)
    if not why and backlog is None:
        why = "no_backlog"
    if not why and backlog is not None:
        try:
            import numpy as np

            units = list(pipeline.units_of(np.asarray(image.convert("RGB"))))
        except Exception:  # noqa: BLE001 - nothing to catch it by
            LOG.debug("backlog: a frame turned past could not be analyzed", exc_info=True)
            units = []
        if not units:
            why = "no_units"
        else:
            try:
                within = int(getattr(pipeline.settings, "fingerprint_max_distance", 36) or 36)
                screen = backlog.screen_for(units, within)
                with backlog._lock:
                    before = any(e.screen is screen and not e.provisional for e in backlog.entries)
                backlog.refused = "caught_before" if before else ""
                caught = not before and backlog.catch(screen, image, None, pipeline, hwnd)
                if caught:
                    backlog.tell(screen, "read", "waiting")
                    backlog.tell(screen, "translate", "waiting")
                    backlog.totals()
                else:
                    why = backlog.refused or "other"
            except Exception:  # noqa: BLE001 - never in the way of the reader
                LOG.debug("backlog: a frame turned past could not be caught", exc_info=True)
                caught, why = False, "failed"
    try:
        analysis.turned_past("sealed" if caught else False, why, shown_ms, None, gate=False, held=False,
                             read_all=False, missed=False, direct=True,
                             screen=int(getattr(screen, "seq", 0) or 0), units=len(units),
                             **_turn_facts(facts))
    except Exception:  # noqa: BLE001 - the log never stops the work
        LOG.debug("backlog: a page turned past could not be logged", exc_info=True)
    return "caught" if caught else why


def drop_backlog(window: Any, why: str) -> None:
    """*window*'s backlog dropped (another book)."""
    backlog = backlog_of(window, make=False)
    if backlog is not None:
        backlog.drop(why)


def pause_backlog(window: Any, why: str) -> None:
    """*window*'s backlog paused (Stop): its step under way stopped (`Pipeline.stop_warm`)."""
    backlog = backlog_of(window, make=False)
    if backlog is None:
        return
    backlog.pause(why)
    stop = getattr(getattr(window, "pipeline", None), "behind_stop", None)
    if stop is not None:
        stop.set()


def go_on_after_silence(window: Any) -> None:
    """(F5) *window*'s backlog paused for a translator that does not answer goes on (`Backlog.go_on_after_silence`)."""
    backlog = backlog_of(window, make=False)
    if backlog is not None:
        backlog.go_on_after_silence(getattr(window, "pipeline", None))


def tick(window: Any) -> None:
    """(the window's event pump) `Backlog.tick`; the translator's model let go (`Pipeline.release_translator`, on
    another model: `stop_warm` with *wait*) pauses it until the next page job."""
    backlog = backlog_of(window, make=False)
    if backlog is None:
        return
    if getattr(getattr(window, "pipeline", None), "behind_paused", False) and "release" not in backlog.paused:
        backlog.pause("release")
    backlog.tick(window)


def holds_warming(window: Any) -> bool:
    """Whether the warming of the next page's first request waits (`ui.jobs._warm_when_idle`): the backlog has work
    it may do now (the warming comes once it is done, and after each page of it)."""
    backlog = backlog_of(window, make=False)
    return (backlog is not None and backlog.has_work() and not backlog.paused and backlog.fatal is None
            and not _foreign(getattr(window, "pipeline", None)))

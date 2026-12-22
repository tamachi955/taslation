# Development tools

## Setting up by hand

```bash
python -m venv .venv
.venv\Scripts\activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
# or, with an NVIDIA GPU, the build install.cmd takes there: whl/cu126 (driver 528.33+), whl/cu130 for Blackwell (580+)
# or, EXPERIMENTAL, with an Intel Arc GPU and no NVIDIA GPU: whl/xpu (a current Intel graphics driver; see below)
# or, EXPERIMENTAL, with an AMD GPU of install.ps1's $AmdRocmFamilies and no NVIDIA GPU: AMD's own index,
# https://repo.amd.com/rocm/whl/<family>/, over the CPU build (torch alone with --force-reinstall --no-deps, then
# again without them for AMD's runtime packages; see below)
pip install -e .[dev,backup]
python setup_models.py --font --fonts   # asks you to agree to the OCR model's licence (non-commercial, CC BY-NC-SA 4.0)
python setup_models.py --engine cpu     # the translation program, llama.cpp's server (cuda: its NVIDIA GPU build)
python setup_models.py --translator-for English   # PLaMo 3 Translate 2B, after you agree to its licence
taslation doctor
```

`backup` brings `cryptography`, needed only to import files of the earlier encrypted cache export, which no part of
TASlation writes any longer: the bookshelf's export and `taslation cache export` write mangamod files, docs/MANGAMOD.md,
with the standard library alone (the earlier writer lives on in `tests/old_export.py`, for the tests that make such files). `--font` fetches Comic Neue Bold and Bold Italic for English lettering, `--fonts` the Noto Sans family for other scripts (both SIL Open Font License); without them Windows' own fonts are used.

**On Linux** (EXPERIMENTAL since 2.8.0, not verified on a real Linux PC; "Other operating systems:
where the port stands" below) `./install.sh` does all of this in the repository's folder, in English alone: it
checks the system and prints the distribution's command for the packages that lack (apt, dnf or pacman - it never
runs sudo), chooses PyTorch's build and the translation program's as install.ps1 does (`Select-EngineVariant`,
`$TorchCudaBuilds`: CUDA's where nvidia-smi answers, else Vulkan's for a GPU of another maker found in sysfs, else
the CPU builds), lets setup_models.py ask for each licence, and ends with `taslation doctor`; `--no-models` leaves
the models, fonts and the translation model out (the Linux workflow runs it so on a clean copy), `--help` says the
rest. By hand:

```bash
python3 -m venv .venv                   # Python 3.11 or newer, with venv (and tkinter for the window)
. .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
# or, with an NVIDIA GPU (nvidia-smi answers), on x86-64: whl/cu126 (driver 525.60.13+), whl/cu130 for Blackwell (580+)
pip install -e .[dev,backup]
python setup_models.py --font --fonts
python setup_models.py --engine cpu     # vulkan: another maker's GPU (Mesa's Vulkan driver); cuda: NVIDIA, x86-64
python setup_models.py --translator-for English
taslation doctor
```

What the system must have (Debian's and Ubuntu's names; install.sh names Fedora's and Arch's too): `libgomp1` and
`libssl3` for the translation program, `libgl1` and `libglib2.0-0` for OpenCV, `libfontconfig1`, the X libraries the
window loads (`libx11-6`, `libxext6`, `libxcomposite1`, `libxdamage1`, `libxrandr2`, `libxres1`) and, for the Vulkan
build, `libvulkan1` and `mesa-vulkan-drivers`; the window wants an X11 session with a compositing manager.

**On macOS** (EXPERIMENTAL since 2.8.0, not verified on a real Mac; a Mac with Apple silicon and
macOS 14 or newer) the same `./install.sh` does it, run in Terminal from the repository's folder: it checks the Mac,
finds a Python 3.11 or newer of python.org's or Homebrew's (it installs none and runs no Homebrew command: what
lacks is named with where to get it; python.org's installer recommended, Homebrew's for a person who uses Homebrew),
takes PyTorch from PyPI and the translation program's one build for Apple silicon, lets setup_models.py ask for each
licence, ends with `taslation doctor` and then says which two permissions to give to which program in System
Settings, how to start the window (by double-click: TASlation.command in the folder) and how to remove everything
again ("macOS's install path" below says all of it, and what only a real Mac can confirm). By hand:

```bash
python3 -m venv .venv                   # Python 3.11 or newer (python.org's or Homebrew's)
. .venv/bin/activate
pip install torch                       # PyPI's macOS build, for Apple silicon (none for Intel Macs after PyTorch 2.2)
pip install -e .[dev,backup]
python setup_models.py --font --fonts
python setup_models.py --engine cpu     # the release's one macOS build for this processor (arm64's has Metal)
python setup_models.py --translator-for English
taslation doctor
```

Nothing of the system's is to be installed: the saved files' key is kept in the login keychain, and the fonts, ICU
(for Thai), the Trash and the rest are the system's own frameworks, asked through ctypes (`osys.macos`). Nothing more
is needed for the GPU on Apple silicon (EXPERIMENTAL, not verified on a real Mac: "The GPU on a Mac" below): PyPI's
torch for macOS has MPS, `--engine cpu` installs the translation program's Metal build there, Metal and the memory's
figure are read through ctypes, and `pip install -e .` brings the pyobjc bridges the window's part uses.

The scripts under `tools/` are for developing TASlation. They are not part of the application, never ship in a
release, and are the only code in the repository allowed to write page images to disk or to use the network.

## Snapshots of a book's screens

A developer may keep screens of a book they own under `~/.taslation/dev-snapshots/<book>/` (PNG files and a
`manifest.json`), so that detection and typesetting can be tuned without turning pages in the viewer at every
experiment. Nothing in the repository saves them: `tools/dev_frames.py` reads them for the other scripts and the
gated tests, lists them, and `python tools/dev_frames.py wipe --all` deletes every snapshot. The snapshots stay
on the development machine: they are pages of a book the developer owns, and they are never copied anywhere,
committed or attached to a report. A frame that exposes a bug is kept beside a `.json` of the expected facts and read
by a gated test (`tests/test_realdata_frames.py`, run with `TASLATION_REALDATA=1`).

## Scoring the OCR against a transcription

`python tools/ocr_gold.py score --book "<name>"` compares the OCR with a hand-made transcription
(`ocr_gold.json` in the book's snapshot folder) and prints the character error rate and counts only, never the text.
The transcription is the book's own text and stays with the snapshots.

## Setting OCR readers against each other

`python tools/ocr_knockout.py` scores the readers alone and in combinations on the same crops, cut as the pipeline
cuts them (each annotated box's region through `Pipeline.process` with nothing translated: the crop its readers were
given, `Pipeline._chosen`; an annotated box no region matched is cut as annotated, "gold-box"). `sample` takes the
sample set's 1,586 annotated boxes (`--crops DIR` keeps the crops in a scratch folder and reuses them, `--readings DIR`
each reader's readings), `gold --book "<name>"` a book's `ocr_gold.json` (numbers only: no crop kept, no reading
cached). `--readers` names the readers (`readers` lists them), `--combos` the combinations (the module's docstring:
a reader alone; `agree:A,B,C`, today's rule; `pick:A,B,C`, C a tie-break only; `third:A,B,C`; `conf:A,C@T`), and
it prints exact match and CER after `ocr_gold.norm` and the share right in its characters alone (`content`: marks
and the size of kana left out, since the sample set's annotation and each reader count dots, long marks and dashes
their own way) by length band, region kind, the gate and the slanted and outside ones, how often a third reader is
asked and what it changes, time a crop and a page, GPU memory and load time (`--device cuda`; `--time` also through
the engines, CUDA graphs and all). `--scale 0.73` reads the crops reduced. Its pipeline pass runs with the layout
model on (`--detect-model on`, as the application on a computer with a GPU); `ocr_gold.py`'s default is off.

Besides the program's own three readers it knows published OCR models as candidates (`tools/ocrbench/`), each rebuilt
in plain PyTorch from its published architecture or built with the installed `transformers`' own classes (local files
only, never remote code). Their weights are never in the repository: `--candidates` names the folder that holds them
(default `TASLATION_OCR_CANDIDATES`, else `~/.taslation/ocr-candidates/`, one folder each), and a rebuild whose
upstream code carries a licence the repository cannot take lives outside it too (`--extra DIR`). The tool installs the
network guard before anything and says at the end what it saw; nothing in it downloads.

The program's third reader is manga-ocr-base-CPT since 2026-12-07 (docs/OFFLINE_VERIFICATION.md, "The OCR readers
against published ones", for the figures and the decision): `cpt` in the tool reads it from the models folder through
the program's engine (`taslation/ocr/cpt.py`), `cpt-flex` the third reader before it (from
`models/manga-ocr-base-CPT-flex`, where an earlier version left it), and `cpt-v2` the same weights as `cpt` through
`transformers`' VisionEncoderDecoderModel from the candidates' folder. The tables of 2026-12-07 were made before the
swap: their `cpt` and "today's rule" are CPT-flex. The engine reads manga-ocr-base-CPT as `transformers` does: on the
CPU, 2026-12-07, the same text as `cpt-v2` on all 397 of every 4th annotated box of the sample set and on all 40 crops
of four boxes joined side by side (23 of them over 64 characters, the longest 89), and CPT-flex the same text as the
engine before the change on the 397 (a check made once, with the weights from the candidates' and the models folder; not
a test, as the tests have neither model).

## OpenMantra, the sample everyone can use

The evaluation dataset of "Towards Fully Automated Manga Translation" (Ryota Hinami, Shonosuke Ishiwatari, Kazuhiko
Yasuda, Yusuke Matsui; AAAI 2021), published by Mantra Inc.: five Japanese manga, 214 pages, 1,592 text regions with
frames, Japanese text and professional English and Chinese translations. Its licence is CC BY-NC 4.0 (non-commercial,
with attribution), which the MIT-licensed TASlation cannot carry, so the dataset is neither in the repository nor in a
release (the README's video, which shows pages of one of its titles being translated and is credited there, is an
attachment kept by GitHub, not a file of the repository): `python tools/fetch_openmantra.py` downloads it once into `~/.taslation/datasets/openmantra/` (the archive is
inspected and only what is needed is extracted; the provenance goes to `SOURCE.md` there). The application itself
never reads it. `python tools/openmantra_eval.py` prints numbers only: detection precision, recall and F1 at IoU 0.5,
the OCR character error rate, chrF of the default model's translation against the professional English, and the share
of lines the review flags (`--pages 4` for a quick run, `--no-translate` without the translator); results go to the
dataset folder's `results/`. It detects with the app's default `detect_model`, "auto" since 0.2.0: on a computer with a
CUDA GPU and both page models installed its numbers are the layout model's, elsewhere the classical detectors' as
before;
`--detect-model off` gives the classical detectors' on any computer, the default of earlier versions. The measurements so far are in
`docs/OFFLINE_VERIFICATION.md`. Work that uses the dataset cites
the paper.

### Comparing two settings fairly

One translation run is one draw. The model samples at temperature 0.2, so one early reply shifts the rest of a series
(about 1.2 chrF of run-to-run SD per series over different seeds with the earlier server, Ollama; with the engine
TASlation starts it is not measured over seeds yet - one seed on GitHub's runners gave a title's chrF up to 0.42 apart
from one job to the next, with the same launch and requests, as the runner's processor changed). A chrF
difference between two single runs of about 1 point can be noise alone, and a bootstrap over pages calls it
significant because the noise moves whole series, not separate pages. To compare two settings (arm A and arm B):

1. Fix the sampling with `--seed S`. It goes to the server as each request's `seed` (only in the eval; the app sends
   no seed). A seed draws alike on one server only: a run with the earlier server (Ollama, before 2.0.0) and one with
   the engine TASlation starts now are two different draws, never a pair.
2. Repeat with `--runs N` (3 or more). Run k uses seed S + k - 1. Detection and OCR are computed once, and every run's
   numbers are kept in `translation.run_results`.
3. Compare with `python tools/compare_runs.py a.json b.json`, or `--a a1.json a2.json --b b1.json` to pool several
   files per arm. The arms are paired by series. The tool prints B - A with a 95 % interval from a bootstrap over
   series and runs (not pages), and the run-to-run SD of each arm. It does not call a difference significant with
   fewer than 3 runs per arm unless both arms ran the same fixed seeds, and the output says so.

```
python tools/openmantra_eval.py --runs 3 --seed 1 --out a.json
python tools/openmantra_eval.py --runs 3 --seed 1 --detect-model off --out b.json
python tools/compare_runs.py a.json b.json
```

A fixed seed makes a run repeatable, but any setting that changes a prompt (a different detector changes the
geometry and so the room hints) still draws a different series, so several seeds are still the better measure. With
only five series the series bootstrap is coarse, and `--geometry gold` keeps detection changes out of a translation
comparison altogether. `--warm` translates with the warming the window does between pages
(`Pipeline.warm_soon`): the prompts stay the same, but the server computes their beginnings in other batches, so a
fixed seed can still draw some answers otherwise.

`python tools/openmantra_merge.py part1.json part2.json ... --out all.json` joins the results of the eval run on parts
of the dataset (`--series`: a title or several a part, say each in a job of its own) into those of the whole. The page
rows are pooled and scored again as the eval scores them, so the "all" row is the pooled one, never a mean of the
parts', and `compare_runs.py` reads the joined file as a run of the whole. Parts that share a title or were run
otherwise (the options but `--series`, the model, the settings, the dataset) are refused; `--force` joins them and
the file lists what differs. A title's context never reaches another title; what still differs from one
run of the whole is that a line asked for before in another title is drawn anew there, and that each part's server
starts without the caches of the titles before it.

`python tools/layer_bench.py --work DIR all` measures what the erase layer and the added-lettering layer of the open
translation file (the mangamod draft in `docs/research`, sections 5 and 8c) keep of a page when the reader shows
another master of it: the regions on the page's ground the pipeline reads on the sample pages, erased as the program
erases them (LaMa on the processor), each sorted by the ground round its erase mask (flat white, flat black, line art
crossing, screentone, gradient, busy drawing), laid on masters made from the same page (scaled by 0.5 to 2, JPEG 60
and 90, gamma 0.95 and 1.05, half a pixel and 0.3 % of the page box off) as a raster patch (with a feathered edge,
with and without a gain the reader fits, and erased again on a hole grown by 3 px into the ground, short of the
drawing), a screentone by its parameters (the dot lattice fitted round the mask, its phase as stored or fitted again
by the reader) and vector outlines (the lines in the erase and the original lettering as fitted Bezier curves; the
layer clipped to the tight mask and to the grown hole), with real lettering masks also planted on squares of
screentone, gradient and flat black the pages hold (the sample's bubbles seldom lie there), against the reader's own
erase of its master and the page's own texture round the mask; and the bytes of each. It runs on the processor alone
(it hides the GPU itself), in steps cached in `--work` (about an hour and a half in all), which must lie outside the
repository like `--report` and `--sheets`: the caches, the contact sheets and the report hold crops and numbers of the
sample pages. The tool's docstring lists the steps and every measure.

`python tools/layer_bench_r2.py --work DIR --out OUT squares|measure|sheets|report` is its second round, on the same
work folder: each failure of the vector layers stated as a cause and put to one measurement (the screentone, the page
box off, lines and grey in outlines, flat grounds under JPEG, gradients), and better candidates, every one written as
an SVG layer and drawn by the program's own profile (`taslation.svglayer`): the screentone as one lattice cell's tile
in a pattern, refitted or rebuilt by the reader; a registration of each region against the reader's page, less the
bias the writer finds by registering the region on its own page; paths fitted within a finer tolerance; the flat
ground's colour from farther out. Every candidate, raster and vector alike, is measured placed by the page box alone
and placed by the reader's registration. Planted regions are scored against the page as it was before the lettering
was planted; since every master is made from the one page the raster is cut from, a print drawn at three sizes shows
which layer follows the reader's resolution, and the edges of lettering and lines drawn at three and four times the
page are measured for their width. VTracer (the `vtracer` package), a ready-made tracer, is measured as one more
candidate when it is installed: an optional measuring aid of this tool only, not a dependency of the project; without
it the tool says so and leaves its candidates out. `squares` takes about twenty minutes, `measure` about thirty more;
OUT must lie outside the repository like DIR.

`python tools/layer_bench_r3.py --work DIR --out OUT plant|measure|sheets|report` is its third round, on line art:
the drawing's lines that cross the erased lettering. `plant` puts real lettering masks of the sample on squares of
plain line art and of busy drawing (none where the sample annotates text), each where its grown hole meets the most
line, spread over the series and over thin, thick, bundled lines and lines that end under the lettering, and erases
them by LaMa, so that the page before planting is the truth; every candidate is scored against it line by line (found
or not, the distance of the centre lines, the width and grey, the breaks, lines made up) besides the mean difference,
split into the error by the lines and on the ground. Beside round 2's candidates it measures lines stored as stubs and
connections: where the ring's lines meet the hole and which of them the erase joins, the reader finding its own stubs
on its own page, matching them, and drawing each connection between them with its own widths and greys (the curve's
shape kept, or joined from the stubs alone, or the reader's own pairing with nothing stored); the shift the stubs
agree on as a second anchor, and every layer also at the content's true place, which parts what a layer is worth
from what its placement costs; registration variants on line art; a line finder against the ground
closed over the line (and on a tone against the tile) next to round 1's; a tile with its lines drawn over it; a
feathered clip for the vector layers; and busy drawing with stubs on a flat ground. `measure --part i/n` runs every
n-th region from the i-th, so that parts can run side by side; `plant` takes about two minutes, `measure` about an hour
on one process. OUT must lie outside the repository like DIR.

What the program took of these rounds lives in the package, and the tools import it from there, so that a change to
it shows in their results: round 2's lattice and tile (`taslation/render/tone.py`), round 2's registration
(`taslation/render/register.py`), round 1's Bezier fitting (`taslation/svglayer/curves.py`) and round 3's line
finder (`taslation/render/linefind.py`). A line's layers are
made and drawn in `taslation/render/layerdraw.py`; tests/test_tone.py, tests/test_register.py, tests/test_layers.py
and tests/test_layer_pages.py pin them (the last end to end: a styled region on a dot tone written into a file and
shown from it on a page where nothing is found, the lines an inpainting drew on a tone kept over its tile and drawn
over the reader's tile only where the placement is trusted, no layer code run on a page without a line from a file, and no
lettering layer made on a page's way or an edit's); tests/test_layer_lettering.py draws the lettering layer made from
the recorded calls (`taslation/render/recorder.py`) over the page's own lettering on every path that letters a region
(across, stacked, slanted, with effects, stressed words, a region larger than its part, an edit's crop, an overflowing
fit cut at the region; each effects preset fitted in a bubble on several lines, its layer all outlines - a screentone,
ruled lines and hatching as patterns, a gradient as a gradient -, and a call a development build wrote with the
bubble's shape read without it). tests/test_render_effects.py checks the fit with every preset in an oval and a box at
24 and 13 px (the ink as far off the outline as plain lettering keeps, the size never above what fits, the ramp, the
letters' width and the widened spaces measured as drawn, the drawing checked only where the measure does not know
it), every preset at 13, 24 and 48 px in a bubble made for the line (inside it, legible, its word spaces kept), several
lines on a curve (no line's ink on another's, no line squeezed), a development build's effects read without the ones
2.6.0 does not offer, and that nothing in the lettering's code or words still names them.

## Whether a frame shows a page of a book

A browser window picked in the viewer chooser is read only once a frame under its tab is judged a page of a book
(`taslation/bookpage.py`, from the frame's layout alone: drawing in panels, lettering in bubbles, no grid of cards and
no colour off a page laid on a ground) - unless it is a viewer known on this computer, which is never on trial
(`ui.viewers.ViewerMixin._known_viewer`: a capture area set by hand for it, in profiles.json under the viewer's name
its title gives; or a book read in it before by what viewers.json remembers - its tab title chosen before, a viewer's
part learned at its start or end, or a title ending as one chosen before did). Translate pressed reads the frame on
show whatever it was judged. "not" is only for a blank tab or a page of text with no picture: a black page (a quarter
of the area at level 16 or darker), colour, a picture in grey tones, a column of squares of one size give "unsure" at
the most. `python tools/bookpage_eval.py` measures the judgement, all drawn in memory and nothing written:
OpenMantra's 214 pages as a viewer shows them (on a dark, white and black ground, as spreads, as the capture area
itself, in a window narrower than the page, and as a soft first picture), the made-up book pages of
`tools/make_sample_page.py` (alone, beside a black page, and a black page alone), a book's first five screens made up
(`tools/book_screens.py`: the cover alone, a dark page beside a black one holding a plate, a colour spread with a
column of squares, a grey page beside a black one holding a picture, a grey spread running off the window's foot;
each in both letterings, whole, with the browser's bar trimmed and in an area set about the spread), and made-up pages
of no book (pages of text in Latin letters and in Japanese, light and dark, with a picture in colour or in grey, a
table or two columns; a document; a shop's grid of cards, bordered, dark, with outlined buttons and one item's page;
shelves of covers in colour and grey; grids of pictures; a forum; blank tabs; the stand-in's other tab), each in
several window sizes and seeds; `--set made` only the made-up pages (no dataset needed), `--holdout` other window
sizes and seeds than the rules were set on. It prints per kind how many came out "book", "not" and
"unsure", the false accepts (a page of no book judged "book"), the false rejects (a page of a book judged "not") and
the time a judgement took. The measurements so far:

| Set | Pages of books | False rejects | Unsure | Pages of no book | False accepts | "not" | Unsure |
|---|---|---|---|---|---|---|---|
| The rules' set | 1,576 | 0 | 271 (17.2 %; 65 of 214 soft first pictures, the 30 frames of the five screens) | 252 | 0 | 109 | 143 |
| Hold-out | 846 | 0 | 100 (11.8 %) | 315 | 0 | 141 | 174 |

With the rules as they were before (a black page, colour and a picture no reason for "unsure"), the new frames gave
2 false rejects - a black page alone, and the dark page beside a black one with the bar trimmed - and the pages of no
book 115 "not" (146 in the hold-out): the 6 (5) more were pages of text with a picture and a shop's pages.
A page of text, a document, a blank tab and the stand-in's other tabs come out "not" (the right pane says so at once,
but where the window waits a pale or blank frame out as a page still loading: then after PICK_NOTHING_S, as for
"unsure"); a page of text with a picture, a shop, covers, a gallery or a forum "unsure" (nothing read, the right pane
says so after PICK_NOTHING_S). A column of squares raises the grid only on a frame of long lines (where a page of text
has its lines): a column of panels of one size on a page of a book with none is not one. One shelf of
grey covers came out "book" before a page with panels of lines only and no closed frame needed BUBBLES_LINES bubbles; a
judgement took some 25-30 ms (100 ms at the most) on a 1900 x 915 frame.

## Sound words

`taslation/soundwords.py` is the program's own list of Japanese sound words (677 base forms in katakana, written
from general knowledge of the language, no dictionary or site copied; their lengthened, repeated, small-tsu, hiragana
and voiced forms come by rule, `skeleton` and `KNOWN`). `Pipeline._sound_word` uses it on lettering set on the page
whose reading to translate is short kana: what the readers read alike stands (a sound word of the list makes the
region's kind "sfx"; one that is none is no reading to set right), and only where each reader read another thing is
one of theirs taken, or one with a kana they mix up changed (`CONFUSABLE`); where then none is a sound word the region
is left as drawn (the interim rule: neither erased nor lettered). A rectangle the reader drew and gave no kind
("(not set)", `MANUAL_KINDS`) takes the kind "sfx" in the same way where a sound word of the list is found in it, so
that it is asked as a sound effect (its rendering as the line's glossary); it is never left as drawn - the reader asked
for it to be lettered -, neither where none is found nor without `Settings.translate_sfx`, and one they gave a kind
(Speech, Narration, ...) is as read. The kind "sfx" also lifts the size cap that a rectangle, whose original
lettering is not measured, otherwise takes from the book's usual character size (`typeset.UNCAPPED_KINDS`), keeps a
slant the measure doubts (`_doubtful_slant`), sets the series sheet's sound-effect lettering where the sheet styles
one, keeps the line out of a run of joined bubbles (`continuation`), and goes with the line into the cache, the line
memo's key and a translation file's kind; the erase of a rectangle is the same either way.

It was measured on OpenMantra's 214 pages at full size and 1000 px high, through the whole pipeline with no
translation, each region `_sound_word` saw noted in memory (numbers only; the readings and the gold lines never
written), and the regions it touched cut out in scratch, looked at by eye and deleted:

| At full size / 1000 px high | Regions |
|---|---|
| Sound words found (as the readers read them / set right) | 20 (19 / 1) / 14 (14 / 0) |
| ... hand-lettered sound words or cries, by eye (full size) | 19 of the 20 (one was drawing that the gate had passed as a line before) |
| Short kana read alike that is no sound word, left as read | 3 / 3 (at full size a sign and two lines of narration, gold lines all three) |
| Left as drawn, each reader read another thing (the interim rule) | 0 / 1 (a hand-lettered sound word in outline, no gold line) |

What was tried and dropped, on the same pages at full size:

* Readings the gate drops (``ocr-noise``, ``low-confidence``) asked again of the other readers, and taken as sound words
  where two of them read alike: 82 regions, of which by eye 14 were sound words or cries (4 of them in bubbles), 2
  other lettering (part of a sign, a question mark) and 66 drawing - hair, hatching, speed lines, faces. Lettering them
  would have erased the drawing in 66 places for 14 sound words; they stay as the gate leaves them.
* A reading set right where the readers read alike: of the 11 readings changed in a first version, 4 changed one kana
  of what the readers had read alike into a word of the list (a line of narration, a muffled sound, a sniff and a
  rustle, the last three now on the list as read), 6 only the marks (dots, a long mark) and 1 took the reading the
  other two readers shared. The readers' agreement now stands, and a reading counts as set right only where its
  skeleton changes.
* A confusion table from the shapes alone (ソ and ン, シ and ツ and the like): the readers never mixed those up on the
  sample set's sound words. The table is what they did mix up: on the 33 regions of hand-lettered sound words among those
  read as short kana, ウ and カ 4 times and ジ and バ twice; against the gold lines' sound words, ウ and ラ twice and ワ and
  ア once. A small vowel read for a large one, as common, is folded by `skeleton`. The pairs between readers on the rest
  (ン and ー, イ and ハ, ...) came from drawing read as kana.

The audit (`tools/audit_render.py`, from version 8) counts per set and scale the sound words found, set right and
left as drawn, and the damage codes on the sound effects lettered (`sound_lines`). From version 9 its summary goes by
the owner's levels, S1 to S4, the worst first (`CODE_LEVELS`: each code's level), with the regions a neighbour's
erase, lettering or patch took lettering from (`OVER_OTHER`, S2) and the specks of lettering left joined to a line the
erased page keeps or beside an outline two bubbles share (`LEFT_BY_LINE`, `LEFT_SHARED`, S3); an outline counts as cut
only where the erase broke it (`LINE_CUT` on `line_cut`: not a glyph joined to it erased where it goes on past it); the
made-up layouts 18 and 19 are bubbles joined in pairs. From version 11 it counts lettering small in a large room
(`ROOM_LOOSE`, S3: its box under `LOOSE_SHARE` 0.2 of the bubble as seen - the room it was set in and the closed
interior round its text, joined over the drawing's thin lines and their holes filled, `_seen` - at a size under
`LOOSE_SIZE` 0.6 of its cap, `room_loose`), and made-up layout 20 holds tall bubbles over hair, a tone and a
hatching: one drawn see-through (the strands cross its paper), three semi-transparent (the drawing faint on their
paper), two narrow white ones and one toned inside. From version 12 a region whose original is kept as drawn on
purpose, its translation on a plate (`TextRegion.plate`: display lettering on a colour picture, lettering on the art
of a page in colour, an erase judged a failure or refused; `taslation.render.plate`), gets `PLATE` (S4) and no residue
codes, and its text counts as taken.

The renderings of the sound words are tables, one a target language, in `taslation/soundword_tables/<code>.txt` (the
code is PLaMo's for the languages it writes, pt-br and tr for the other two: `soundwords.table_code`), installed with
the package (pyproject's package data). Each is plain UTF-8 text that a person who does not program can correct, and its
header says how: one sound word a line - its base form in katakana as `BASES` writes it (or its `long_form`), a tab or
two spaces or more, the word to letter, " | " and what the sound means in English -, " | checked" after a line that a
reader of the language has checked, and `#` before a note. `soundwords.parse_table` reads it: a line that names no
sound word of the list, a sound an earlier line has, no rendering or no meaning, or a rendering longer than 40
characters is left out, logged by the app (`table`; never an exception while a page is read) and a failure of
tests/test_soundword_tables.py, which also holds every table to the script of its language, to the English table's
sound words and meanings, and to no copy of the English word but the ones it lists. A correction may come as plain
text through the project's issue tracker - the line as it is and as it should be -: change the line, run that test,
and end the line with " | checked" when a reader of the language sent it.

`en.txt` holds an English rendering and a short meaning for the 396 base forms PLaMo 3 Translate gets wrong as a sound
effect into English (ゲコ, a frog's call, added on 2026-12-13 with the rendering of ケロ, "Ribbit": a reader's rectangle
round ゲコゲコゲコ came out romanised; the other tables with a line for ケロ took ゲコ with that line's rendering), written for the program like the list (no dictionary or site copied); `tools/sfx_eval.py words`
and `renderings` (after earlier pairs, as the app asks) are how they were found, and docs/OFFLINE_VERIFICATION.md,
"Sound effects, the kind of a line and PLaMo", has the numbers. A base form gets an entry only where the model's own
answer is wrong: run `words` and `renderings` again for a model or a list that changes, judge the answers by eye, and
add or drop entries; `rendering` looks a reading up by its `long_form` (the lengthening kept: ガン is a clang, ガーン a
shock), so two entries must not share one. Until 2.6.0 they were `soundwords.RENDERINGS_TEXT`; the test holds the
English table to what that gave, reading by reading (tests/fixtures/soundword_renderings_en_before.txt), but for
the entries added since (the test's `ADDED_EN`: ゲコ).

The other 19 tables were made for the program on 2026-12-12 from general knowledge of the languages (no dictionary,
site or book copied), each headed "Machine-made; no native review.": for each word of the English table, the word a
comic in the language letters for it, and no line where the language has none (most of the words for a look, a mood
or a feel in the Romance languages, most of all in Arabic and Hebrew), so that the model answers alone there:

| Table | Entries | Table | Entries | Table | Entries | Table | Entries |
|---|---|---|---|---|---|---|---|
| es | 175 | it | 169 | tr | 173 | zh-hans | 352 |
| pt-br | 161 | ru | 234 | id | 140 | zh-hant | 352 |
| fr | 193 | pl | 219 | vi | 259 | ko | 380 |
| de | 335 | nl | 290 | th | 255 | ar | 47 |
| he | 54 | hi | 103 | bn | 120 | | |

Their renderings go to the model into the languages of `plamo.SOUND_TARGETS`: every language PLaMo writes that has a
table, the 17 other languages since 2026-12-13, when the rendering as glossary was measured into each of them, on the
GPU (docs/OFFLINE_VERIFICATION.md, "The sound-word tables of the other languages": the table's word written in 3,657
of the 3,662 answers given it):

    TASLATION_STATE_DIR=<a folder of its own> python tools/sfx_eval.py renderings --language French --conditions none,table --out sfx_tables_fr.json --show

asks each word of the language's table after ten made-up earlier pairs in that language (`HISTORIES`), with nothing and
with the table's rendering as the word's glossary entry, as `PlamoTranslator._sound` would send it, and prints per
condition the answers romanised, those that hold the table's rendering and those that differ from nothing, every
answer with ``--show`` for a person to judge against nothing; run it again for a table that changes much. Brazilian
Portuguese and Turkish are translated by the chat translator, which takes no glossary: the tool skips them, and their
tables are not sent. A table holds no word a reader of the language checked yet: a wrong word is corrected in the
table's file, as its header says.

## The analysis log

`taslation/analysis.py` writes one JSON line per page read or shown from the cache to `<state dir>/analysis.jsonl`
(4 MB, then it starts again, the one before kept as `analysis.1.jsonl`), and lines of what the person saw (`"type":
"ui"`, written by `ui/measure.py` as the next page comes) and of each change they made (`"type": "edit"`, from the
history's steps). **Numbers only**: no page text, no reading, no translation, no title, no file or window name, no
pixel. Every key and every string value is one of the program's own names (lowercase ASCII, `analysis.NAME`); anything
else becomes "other" as it is written (`analysis.clean`), and `tests/test_analysis_log.py` puts random marker texts,
titles and names into every field of random pages and checks that none reaches the file.

It is on by default when TASlation runs from a source checkout (a `.git` beside the package) and off in an installed
copy (the release's ZIP has no `.git`); `analysis_log = "on"` or `"off"` in taslation.toml forces either. It is in no
dialog. The stand-in's runs write it too (`tools/standin_e2e.py` copies it into its `--out` folder with its tables,
`analysis.txt`). A page's line holds its stages' and helpers' times (`analysis.timed`, `analysis.timing`; a thread
that works for the page adopts it, `analysis.adopt`: the spread's next unit read beside, the drafts' lettering, the
classical detectors run beside the layout model on a thread of `pipeline._detect_pool` - `pipeline._for_page`; before
2026-11-29 those were "timed outside the pages"), what the helpers counted, how many regions each helper CHANGED the
outcome for (`analysis.acted`: not how often it ran), the
regions counted by status, kind, tier, fit and flag (and those left as drawn within a lettered one, `drawn_on_text`:
one bubble's two regions that reached the page; the pairs made one before any reader ran are counted as
`regions.nested`, `regions.merged`, `regions.apart.*`, `regions.spare_read`, `regions.spare_took`,
`Pipeline._one_region_each`), the page's coarse look on a 64 x 64 grid of its pixels (colour,
ink, dark ground, drawn), the time to its first lettering, the GPU's free memory where torch has CUDA up already, and
what the log itself cost (`self_ms`). Measured on the made-up screens on the processor (pages of about 95 ms): about
1 ms a page, all of it counted, the writing of the line included; on a real page of one to several seconds that is
well under 1 %.

A page job, the lettering ahead of a page's next showing and a read behind the reader take the detection kept of the
very same pixels in place of one (`Pipeline._detect_kept`, `render.memo.Detections`: four captures at most, 16 MB of
their regions' masks, geometry alone). Such a page is no detection of next to no time: its line counts
`detect_memo.hit` and has the stage `detect_held` in place of `detect` (Settings > System's "Finding the text" is the
mean of the pages that detected), a page that detected counts `detect_memo.miss`, and the look (`detect_memo.look`),
the digest of the capture area's pixels (`capture_digest`, on the detection pool beside a detection) and the keeping
(`detect_memo.keep`) are timed as helpers. For timings of the detection itself, count the pages with `detect`.

Every defect the log counts carries its level, the owner's scale of how bad it is for the reader (`analysis.LEVELS`);
how often it happens is what the log measures, and nothing that prevents an S1 or S2 defect is removed for being
rare:

| Level | What | Found by the log |
|---|---|---|
| S1 reading fails | a bubble not translated, its original shown where a translation exists, a translation on the wrong page, keys or panes keeping the person from reading, a page over 15 s with a GPU (45 s without) | `not_translated`, `bubble_left_as_drawn` (read as Japanese with confidence in a bubble, left as drawn), `patch_not_shown` (the window: a lettered region not on show for no meant reason), `keys_not_back`, `page_slow`; the person's own changes: a region added (`edit_add`), one with no translation given one |
| S2 content lost or damaged | a translation cut, covered or out of sight; the drawing destroyed by an erase; a false region lettered over the art | `lettering_cut`, `unsure_lettered_on_art`; a translation retyped, the page asked again, a region deleted that had been lettered over the art |
| S3 readable but hard | under the readable size, hyphenated, specks or ghosts, an outline or a line cut, lettering over an outline | `small`, `hyphenated`, `overrun`, `unsure_left_as_drawn`, the review flags; a region moved, resized or deleted |
| S4 cosmetic | a slant, a face, a size a little off, a pane a little far | `turned`, the lettering's checks, a region's kind or direction changed |

S1 and S2 cases are written one by one with their numbers (the region's index, box, kind, tier, confidence and the
helpers that acted on it), S3 and S4 counted. `python tools/analysis_summary.py [FILE or FOLDER]` prints the tables:
the defects by level first (S1 and S2 case by case with the page's number in the session, S3 and S4 with their rates),
then the stages and helpers (total, share, median and 95th percentile per page), the slowest pages with their facts,
the regions each helper changed, the counts, the window's lines and the edits. Copy a report gets the same tables as an
`[analysis]` section while the log is on.

A page finished region by region (`pipeline.FINISH_PER_REGION`, with `size_caps = "original"`) counts its groups
finished (`finish.groups`, the regions finished together because their parts written meet), the regions in them
(`finish.regions`), the final patches sent while the model still wrote (`finish.sent`), the regions left for the page's
end (`finish.at_end`), and the pages rendered whole after all (`finish.redone`, with the fact `finish_redone`: why -
`text` a final translation changed, `region`, `cap`, `bounds`, `rooms`, `order`, `left`, `apart`, `late` something it
hung on changed, `erase_reach` or `ink_reach` an erase or a lettering past the part it was given, `error` a failure);
the time of each group's erase and lettering is `finish`, spent on the drafts' thread while the model writes on, and the
first lettering's time (`first_letter_ms`) is that of the first draft or final patch. `finish.sent` against the page's
regions translated is how much of the page was finished before its end; `finish.redone` should stay rare.

The lettering of a page once more after its page job (`Pipeline.keep_shown`, its line marked `ahead`) and the page as it
is kept after "Translate again" brought nothing new (`kept_page`) count `render.reused` where the job's render was taken
(the key of what a render depends on the same, `Pipeline.render_key`) and `render.again` where they rendered the page
anew; `render.reused` against both is how often the second render is saved.

### A page's time budget and the helpers' risks

Every page read has a time budget (`taslation/budget.py`): `PAGE_BUDGET_S`, 15 s, where torch has CUDA up, and
`PAGE_BUDGET_CPU_S`, 45 s, without a GPU - past it the page is an S1 defect. The page's thread holds it, and the threads
that work for the page (the drafts' lettering, the next unit read beside) adopt it. What grows with what a page holds
is bounded by it:

* **LaMa** takes no new window once the page has spent `LAMA_UNTIL` (60 %) of its budget, past `LAMA_PAGE_WINDOWS` (12)
  windows on the page, past `LAMA_PAGE_PX` of their pixels (4 million on the GPU, 1.5 million on the processor: some
  0.5 s and 5.4 s a million pixels there), or past holes of `LAMA_PAGE_HOLE` (12 %) of the page's area; the page's first
  window is never refused for its pixels or its hole. A refused window is filled by OpenCV's inpainting
  (`artwork.telea`, milliseconds, a smoother fill). Each window is scaled down to `LAMA_PART_PX` (768 x 768 on the GPU)
  or `LAMA_PART_CPU_PX` (512 x 640 on the processor) before LaMa and its fill scaled back, only the hole pasted (the
  hole widened 5 x 5 before the scaling, so the cubic scaling back takes nothing of the lettering into it). An erase
  the person asked for in the region editor (a rectangle of theirs, "Redraw the picture") is neither scaled nor refused
  nor charged, and its time is set aside (`budget.aside`): it is run at the part's own size, bounded by memory alone
  (`artwork.ArtEraser._full`). On a computer with a GPU, a page read along where that run would leave the GPU for the
  processor gets the capped fill (and the page's budget) as any region, and the fill at its size comes in the pass
  after the page (`artwork.ArtEraser.mends`, `Pipeline.refine`), on a copy of the model on the processor.
* **The tone fill** looks at no window of more than `TONE_MOST_PX` (900,000 px) and tries `TONE_ROUNDS` (400) rounds of
  shifts at the most.
* **The shade and grain fill** (`artwork.fill_fine`, with no inpainting model) looks at no window of more than
  `TONE_MOST_PX` either, and its membranes take `MEMBRANE_ROUNDS` (24) rounds a level. On the sample set's 469 page runs
  erased with no model (the three scales and the recorded frames, 3,498 regions) it was asked 112 times, painted 21
  regions and took 3.2 s in all (some 29 ms an ask); the whole erase took 44.3 s against 46.7 s before it (23 regions
  since `FINE_TONE` is 0.18: a tone fading into white paper, at two of the page's three sizes). With LaMa
  there (`FINE_SURE`) it is asked for each region the tone fill leaves to LaMa, before LaMa: on the same runs on that
  path it was asked 112 times and painted 4 (a grey bubble's dot tone); a refusal took 4.3 ms (median, 13 ms at the
  most, 38 ms on a page at the most), a region it paints 45 to 68 ms where LaMa took 138 ms on the GPU (GTX 1660 Ti,
  medians of 7 runs; the region's whole erase 77 to 131 ms against 169 to 215), and the page of the two bubbles at its
  full size was erased in 241 ms against 391 ms.
* **The drawing's lines left out of a bubble's hole** (`artwork._drawing_out`) take some 0.1 ms a region (median; 6 ms
  at the most, 80 to 90 ms over the 108 regions LaMa fills on the sample set's 469 page runs) and look at the hole's
  box and the glyphs' reach round it alone.
* **A line's long dash past its lettering box** (`Pipeline._take_dashes`, `detect.dashes`) is looked for round each
  region whose lettering is erased, once a unit is read: 2.1 s on the sample set's 642 page runs (the three scales, some
  3.3 ms a page). It found two: a closing dash on hair past a layout model's text box (series 3 page 29 at full size,
  erased with the line since) and the opening dash of a line on series 1 page 1 at 0.78, which the inpainting's hole
  takes by the reading's word since (`artwork._dashes_in`: its white ring is a pixel wide there, and `artwork.ringed`
  finds a stroke's ring in the 2 px round it, half of which is the ring's grey edge there, under `RING_SHARE`). The
  finder's rules were set on what it found before them: speed lines, a door frame below a bubble, a hatching's line
  beside a column and a brush stroke of a sound word.
* **A long dash's ring a pixel wide** (`artwork.THIN_RING`, `artwork._within_ring`) costs `artwork.ringed` some 0.03 ms
  a crop (median; 2 ms at the most) on the 116 crops LaMa fills on the sample set's page runs; the whole erase took
  108.0 s against 109.3 s on the GPU path and 51.6 s against 52.3 s with no model, with the reading's dashes in the hole
  (`DASH_HOLE`), back to back with fresh fills: within the runs' spread.
* **Large unsure lettering on a colour picture** is left as drawn (`Pipeline._big_unsure`): a region not in a bubble,
  read with a confidence under 0.8, its characters 2.5 times the body lettering or more (the smallest of the page's
  usual size, the book's median and a thirtieth of the page's height), on a colour picture (a ring round it with 35 %
  of its pixels in colour or more, and not flat). It is a cover's title or the picture itself read as lettering more
  often than dialogue, and erasing it on the drawing is the dearest erase there is; it is counted as S3,
  `unsure_left_as_drawn`, acted `big_unsure`.
* `erase.line_pixels` works on a window round the box and each line, not on the whole region's padding: the same
  pixels in 300 made-up cases, 45 ms a call instead of 77.

The layout model's and LaMa's first loads are timed (`layout_model.load`, `lama.load`), and so is the wait for either
model while another thread holds it (`analysis.lock_wait`: `layout_model.wait_ms` / `lama.wait_ms` the sum, `.waits`
how many, `.wait_longest_ms` the longest - a count ending in `_longest_ms` is the largest on the page and in the
summary, `analysis.longest` -, `.waits.warm_up` / `.waits.other` by what held the lock as the wait began; before
2026-11-29 the sum alone, 24 s over 78 s of quick flips on the owner's viewer). The start's warm-up runs below normal
but holds a model's lock at normal priority (`threads.at_least_normal`); what LaMa was refused is counted
(`lama.refused.time`, `.windows`, `.pixels`, `.hole`; `lama.scaled`; `lama.cpu_windows_with_gpu` where it ran on the
processor with a GPU there). A page read for the window over its budget writes one warning in `log.txt`: its seconds against the budget,
its slowest stage, its slowest helper (with the analysis log on) and what LaMa was refused; the analysis log has the
page as an S1 case, `page_slow`. `tests/test_page_budget.py` reads the made-up screens of `tools/book_screens.py` (the
cover, the colour spread, the grey spread and `hard_cover`: a saturated picture with six pieces of large outlined
lettering in several colours, 40 to 90 px, and a bubble) on the processor, each stage against its own budget scaled
by how fast the computer runs a fixed piece of work, and the harder cover with a slow stand-in for LaMa against the
page's budget; the runners' bw-walk group says each screen's seconds by stage and judges each screen read inside its
budget.

Measured on the GTX 1660 Ti computer (2026-11-28; the error is the mean difference, 0 to 255, from the drawing as it was
before the lettering was put on it, over the pixels the erase changed):

| Page or function | Before | After |
|---|---|---|
| the made-up screens on a warm GPU: cover, colour spread, a big title, the harder cover | 0.14, 0.20, 0.14, 0.95 s | the same |
| the harder cover as a session's first page, the layout model and LaMa on the processor | 8.40 s (the layout model's load 4.1 s, the wait for it 3.3 s, LaMa 2.7 s for 2 windows) | 8.37 s |
| the harder cover drawn 2.2 times as large, LaMa on the processor | 1.25 s | 1.08 s |
| 16 regions of outlined lettering on a drawing, processor | 20.0 s, 16 LaMa windows, error 10.7 | 7.9 s, 5 LaMa and 11 OpenCV, error 13.4 |
| the same, GPU | 3.24 s, error 10.7 | 2.73 s, 12 LaMa and 4 OpenCV, error 11.3 |
| one large region (a box of some 760 x 690), processor | 3.63 s, error 7.8 | 2.51 s, error 8.9 |
| the same, GPU | 1.22 s, error 7.8 | 1.11 s, error 7.8 |
| `line_pixels`, 300 made-up cases | 77 ms a call | 45 ms a call, the same pixels |

A cover that took 80 s with a GPU (its detection 23 s, its erase and lettering 53 s) was not reproduced with made-up
pages: the slowest here was the harder cover as a session's first page with both models on the processor, 8.4 s. What the numbers point to is LaMa on the
processor with nothing bounding it per page or per window (some 5.4 s a million pixels; a cover's large lettering on a
colour picture gives windows of a million pixels and more) and the layout model's first load; both are now bounded or
timed, and the next such page says its stage and helper.

`tools/analysis_summary.py` ends the time tables with each helper's risk line: the level of the defect it prevents,
how often it changes a region's outcome (per 100 regions; "n/c" where that is not counted), the level of the defect it
can cause, and its ms a page read (the 95th percentile of the pages it ran on). A helper that prevents only S3 or S4
and changes under `CANDIDATE_EFFECT` (1 per 100 regions), or costs `CANDIDATE_MS` (100 ms) a page or more, is marked
"candidate for removal" - only marked: nothing is removed before the owner's read-through numbers on real books. On
the sample set's 214 pages (GPU, a canned translator; 2,272 regions; 187.2 s in all, the slowest page 1.88 s; 38 LaMa
windows, none refused or scaled, so the same as with no budget; nothing left as drawn by the large-unsure rule;
defects S1 17, S2 12, S3 211, S4 129):

| Helper | Prevents | Per 100 | Can cause | ms a page (p95) |
|---|---|---|---|---|
| layout_model | S1 | 70.9 | S2 | 84.5 (100) |
| bubbles, text_blocks | S1 | 29.1 | S2 | 2.7 (9), 0.2 (5) |
| paper_fill, fill_paper | S1 | 68.3 | S2 | 60.6 (120), 9.6 (19) |
| letter | S1 | 70.0 | S3 | 90.9 (170) |
| telea | S1 | 0.0 | S3 | 0.0 |
| lama, art_mask | S2 | 1.7 | S3 | 25.4 (286), 4.3 (10) |
| on_art | S2 | 26.5 | S2 | 10.0 (23) |
| keep_lines, line_pixels | S2 | 0.0 | S3 | 11.8 (29), 24.5 (58) |
| see_through, closed_room | S2 | 0.1, 0.3 | S3 | 0.4 (38), 0.3 (11) |
| big_unsure | S2 | 0.0 | S3 | 0.0 |
| sound_word | S2 | 1.0 | S1 | 0.0 |
| fit_frames, fit_rescue | S2 | 9.4, n/c | S3 | 44.2 (114), 19.1 (67) |
| ground_fill | S3 | 24.7 | S2 | 8.1 (19) |
| tone_fill (with tone_look) | S3 | 0.0 | S3 | 10.6 (282) - candidate |
| closed_interior | S3 | n/c | S3 | 9.0 (21) |
| left_out | S3 | 1.6 | S2 | 0.0 |
| whole_glyphs | S3 | 0.1 | S2 | 0.0 (2) - candidate |
| stray_erase | S3 | 0.5 | S2 | 1.6 (4) - candidate |
| ring_erase | S3 | 0.0 | S2 | 7.8 (24) - candidate |
| page_caps, slant, slant_doubtful | S4 | n/c | S3, S4, S4 | 38.9 (73), 48.2 (87), 0.1 |

The sample set has few tones and eight pages in colour (`artwork.colour_share` `COLOUR_PAGE` 0.12 or more: seven
of one title, 0.135 to 0.220, and another title's first page, 0.435; two more pages of the first title are in pale
colours under the line, 0.084 and 0.107, and are lettered as black and white); a helper that changes nothing there
may still prevent its defect on a real book, which is why the candidates wait for the read-through.

Three helpers came from the owner's pages, not the sample set. `bubble_paper` (S1 prevented: a hand-lettered cry run to
its bubble's outline, its shape a sliver of the paper, came out unerased under a tiny turned translation; S2 it can
cause: a bubble's paper taken whole for its room) takes the paper of two regions of the sample set (CPU audit, full
scale), set larger there (9 to 13 px, 13 to 26 px; `SMALL`, `SQUEEZED`, `ROOM_LOOSE`, `GHOST` and `LEFT_BY_LINE` gone,
one `LINE_CUT` new); without its gate, `PAPER_SHAPE_MOST` 0.5 (the shape's share of the paper; the sample's bubbles 0.67
to 0.9, the cry's 0.18 and 0.42), it took the paper of 113 ordinary bubbles, and the audit's `LINE_CUT` rose by 113.
`colour_kept` (S2 prevented: lettering on a picture in colour smeared by the erase, or past the page's budget filled
flat; S4 caused: a plate beside the original) keeps two regions of the sample set's colour pages as drawn (a short
column on a page of 0.147, a model's plain box on one of 0.170); the bubble under the first no longer has its outline
cut by that erase, and every region of every other page, made-up ones included, comes out the same field for field (the
audit's one other change is a measure: a bubble finished with the plate's reach is recorded with a mask 203 px larger,
its erased and finished pixels the very bytes they were, and 66 px of a line kept there count as `LEFT_BY_LINE`).
`COLOUR_PAGE` 0.12 lies between the black-and-white pages measured (the sample set's under 0.05, the owner's 0.0 to
0.06) and the colour ones (the sample set's 0.135 to 0.435; the owner's cover 0.249, contents page 0.555, another 0.215,
some pages 0.27 to 0.29), the tint of cream or sepia paper taken out first (`TINT_LIGHT`, `TINT_PAPER`, `TINT_MOST`); a
colour page in pale colours under it is lettered as before. Its plates go beside the box (`plate.place_beside`,
`own_ground`): the list entries of the owner's contents page (boxes of 347 x 91, 314 x 84, 291 x 79 and 371 x 51) take
one line each at three quarters of the dialogue's size, the first above, the two in the middle to the right, the last
below. `plate_refused` (S2 prevented: the quick fill used where the page's budget refused the inpainting smears the
drawing; S4 caused: a plate) puts the drawing back and sets a plate; on the sample set (CPU audit, LaMa on) no page's
budget refused one.

Two more came from the owner's page in 2.10.0: a narrow column of white glyphs with a thin black outline and a white
ring, set on black with a band of the drawing (white edges, grey hatching) crossing under it, a model's plain box with
tight character boxes, about 70 % of them light. The band was under a tenth of the ring round the box, so that ring
passed for flat (`on_art` no), and it crossed the band round the lettering, so that was no plain ground (no ground
fill): the paper fill alone took it, its colour the darker half's median - the anti-aliasing, a grey of 42 on a black
of 0 - painted over the lettering and the band in blocky columns. Its neighbours, with no band, had the ground fill
first and came out clean. The region report's ``erase_route`` line (`render.route`: the way, the ring's spread, the
lettering's hole, the band's spread, the fill's colour, the ground beside) gives those figures for any region now.
`dark_crossed` (`artwork.DARK_CROSSED`; S2 prevented: lettering and the drawing under it painted over in one flat
colour; S2 it can cause: the inpainting drawing something into what was no lettering) sends light lettering on a dark
ground in that state to the inpainting, within the page's budget (refused, it goes to the paper fill as before, never a
plate). `ground_beside` (`erase.DARK_BESIDE`; S2 prevented: a grey blotch on a black ground; S3 it can cause: a tone
ground taken for flat) makes the paper fill of light lettering set on a dark ground paint the ground measured beside
the lettering where that is flat, and only from that ground's own pixels, so that a soft frame's glow round the
lettering is no source either (a frame blurred at sigma 3 came out 14 to 26 on black without it). Neither touches
dark lettering on a light ground: on the sample set (every region erased alone on its page as read, CPU, with a
deterministic stand-in for the model and with none) 4,332 of 4,332 such erases came out byte for byte the same, 3,170 of
3,170 of the regions the program translates; of the dark kinds 129 of 148 were the same, the 19 others all regions the
program never translates (hair highlights, a machine, a moon read as low-confidence lines, OCR noise or not Japanese),
which the inpainting draws again now - with LaMa on the processor some better, a few worse, one a face-like smear in
hair - and the paper fill paints black where it painted grey; one sound word of the regions it translates, on a dark
tone, is painted 0 where it was 2 (both blocky: the next point). The gated tests on the sample set give the same
figures before and after. Tests: tests/test_dark_erase.py (the column drawn with lines, no font; ground levels 0 to 20,
two scales, blurred frames, the budget refusing, the page shown first, the neighbours with no band and dark lettering on
white byte for byte as before).

Known, not mended: a model's plain box with tight character boxes erased by the paper fill (no model, or the budget
refusing it) leaves slivers of the glyphs' white rings outside the boxes grown by `CHAR_GROW` (42 to 505 px on the
drawn column), and the band's part under the lettering is painted in the ground's colour, not kept: `keep_lines` keeps
only thin dark lines, and the band is light, 12 to 14 px wide and joined to the glyphs' rings. A sound word on a dark
tone gets the same blocky rectangles.

The same record is what the region editor's line under its Erase row says (`render.route.way_of`,
`drawn_lettering.erased_by`; the Erase row came out of Formatting in 2.10.0, on the owner's word, as did Reset
formatting leaving the erase alone). It is kept in memory only, on purpose: the cache holds text, and a page from it
is erased anew from the frame on show, which writes the record as a page read now does - a word stored with the page
would tell an earlier showing's erase, which can differ (another budget, another frame). A per-series default erase
by detection class was considered and not built (the owner, 2026-12-15: a choice nobody needs is not offered; where
Automatic chooses wrongly, the automatic rule is mended).

### The inpainting after the page on a computer without a GPU

With art_erase "auto", no CUDA and LaMa installed (`artwork.later_here`), the page is erased and lettered with no wait
for the model and the model fills in afterwards, one region a step, while the reader reads (`Pipeline.refine`,
`ui.refine`; docs/ARCHITECTURE.md). Measured 2026-12-07 on the 8-thread test computer (i7-9700F), CUDA hidden:

* **The pass ends where "lama" begins.** The sample set's erase on the processor (`_erase_one` in order, keys on the
  page before any erase, LaMa's runs shared by their very input so that both ways get the same fill), with the pass run
  to its end, against art_erase "lama" region for region: on the layout model's detections 470 of 471 page runs equal,
  3 of 3,518 regions not - one region of series 4 page 26 at full size given up for its plate (its paper fill was
  judged failed and its translation set on a plate; LaMa's fill would have been lettered on the page: the plate
  stays, the text does not move) and the two regions whose reach meets it -; on the classical detectors' 466 of 466
  equal (3,370 regions). 117 regions reach the pass on the first, 42 on the second (33 page runs).
* **The window is the processor's own.** 384 x 384 in place of `LAMA_PART_CPU_PX` (512 x 640) changed 272 of 3,518
  regions; side by side at three times (original | first fill | 512 | 384, the 36 that differ most) 384 drew worse on
  most of them - hair broken into black blots, a face's shading smeared, the drawing's lines cut short - and better on
  one (a shop sign whose lettering 512 drew back as ghost letters, 384 as a smear), so `LATER_PART_PX` is
  `LAMA_PART_CPU_PX`.
* **One thread, paused between layers.** LaMa on a thread of its own at below-normal priority, its OpenMP threads set
  for that thread alone:

  | window | 1 thread | 2 threads | 3 threads |
  |---|---|---|---|
  | 512 x 640 | 6.1 s | 3.9 s | 2.7 s |
  | 384 x 512 | 3.8 s | 2.1 s | 1.5 s |

  The window's thread kept its 8 threads (`omp_get_max_threads` after the run). More threads fill a region sooner, but
  the OpenMP library starts the threads a run takes beyond its own at normal priority (of the threads new to the
  process during a three-thread run, the pass's own was below normal, the four others normal), and those compete with
  the next page whenever a run is under way at a turn; on one thread all the pass runs is below normal. A turn pauses
  the run after the network's layer at work (`Lama.stepped`: the plain run's operations in the same order, the very
  same picture; 36 layers at 512 x 640, at the most 332 ms, median 257 ms on one thread, 155 / 110 ms on three) until
  a step asks for that window again.
* **The next page beside the pass.** The window's page work without the window (`Pipeline.process` with the
  window's events: the first lettered bubble, the finished page), seven screens of series 3 as the stand-in shows
  them (two pages, 1300 x 815), PLaMo and the OCR on the processor, the translator at temperature 0 (the same lines in
  every run), the reader turning 3 s after each page is finished; with the pass, its steps as the window runs them
  (`HOLD_S` after the page, the turn stopping the step under way). Four of the screens owe five regions; on three
  screens the turn came while the model ran. Sums over the seven screens, in ms:

  | | runs | first bubble | finished |
  |---|---|---|---|
  | art_erase "off" | 2 | 10,349 / 10,473 | 78,713 / 79,433 |
  | the later erase, no pass | 2 | 10,579 / 10,428 | 79,377 / 79,537 |
  | the later erase and the pass | 3 | 10,492 / 10,503 / 10,509 | 80,558 / 80,537 / 79,898 |

  On the three screens turned to while the model ran the first bubble came -14, +4 and +11 ms against the later erase
  with no pass (means; two runs with "off" differ by up to 63 ms on one screen); the layer at work ended 89 and 105 ms
  after the turn. Before the pause (temperature 0.2, against "off") the run going on had cost those screens +315, -19
  and +10 ms on one thread and +535, +70 and +153 ms on three. The finished pages took 1.1 % more with the pass than
  without it (+130, +250 and +89 ms on those three screens), which no measure here explains: no step asks the
  translator anything (the server's requests counted), the model's leftover is under 0.11 s of one core below normal;
  the same screen's finished time differs by up to 0.6 s between two identical runs. The first fill's own share is
  0.5 % (52 ms a screen, `_erase_one` timed). A step: 166-456 ms before the wait for the model, the wait 5.0-5.4 s, then
  85-150 ms; the two regions of series 3 screen 20 were filled 12.1 s after the page was finished. The processor
  during steps: 14-15 % of the 8 threads; the process's working set at the most 1987 MB against 1513 MB with "off".
  The backlog's work comes first (`ui.refine._backlog_first`): it reads and translates the pages turned past while
  they were at work, which the next page's time does not hang on either way, and its server and the pass would
  otherwise share the processor below normal.
* **No layout model with it.** The layout model on the processor took 757 ms a page (median, the sample set at full
  size, 8 threads), the detection 848 ms against 52 ms for the classical detectors alone: on "auto" it stays off with
  this erase, and only the regions the classical detectors find on the drawing reach the pass. With detect_model "on"
  there is no later erase: the layout model's regions are erased from the reading's character boxes, which the cache
  does not keep, and a step, lettering the page again from the cache, found 0 of the 6 owed erases of series 1 page 1
  (with the classical detectors 18 of 18 keys of series 3 screen 20 the same). Series 1 page 1 alone on the screen
  (one page, 815 high) gives the classical detectors 3 regions, none of them on the drawing: nothing reaches the pass
  there; at the sample set's size 3 do.
* **The first fill.** The erase with the eraser's branches but LaMa's (`_first_fill` where LaMa would fill) against
  art_erase "off", the classical detectors' 466 page runs, each page erased afresh, the two in turn: 116 ms a page
  against 58 at first (median; p90 210 against 103 ms), 56.8 s against 29.3 s in all. Under the profiler the plate
  check judged LaMa's whole window (`Pipeline._erase_failed`: 10.7 s more than "off"), and `artwork._ground` took the
  hole's box with `np.nonzero` of a page-sized mask (5.4 s). Both now take only what they judge (the box and its ring;
  the rows and columns holding the hole), the same to the byte on every region of both detectors' sweeps, "lama" and
  the later erase, and faster on the GPU's path too: 77 ms a page against 54 (median; p90 138 against 97 ms), 39.4 s
  against 27.6 s. The rest is the GPU's path's ground and line fills (`plain_ground`, `fill_ground`, `_keep_lines`).
* **On the screen.** `tools/standin_e2e.py` on the stand-in viewer, 1900 x 1000 on the second monitor, CUDA hidden,
  the OCR and PLaMo on the processor, `--wait-done 120 --wait-refined 120 --see-swaps` (each page left on show until
  it owed nothing; the screen copied every 33 ms for 1.5 s about each swap): series 3 from page 37 and series 1 from
  page 1 (scenario a, ten screens each), and scenario rt twice. At first the window took none of the steps on the one
  screen of series 3 that owed fills (pages 39 and 40, two regions): two regions read as no line (an unsure reading,
  no Japanese) come "unmatched" on the step's page, lettered from the cache, and `ui.refine.same_lettering` took that
  for other lettering; and on a page come back to after another one, three regions whose own lettering was not
  measured were capped at 22 in place of 23 (the book's usual size moved by the page read meanwhile), each set at the
  same size. Both are the same lettering now (a region left as drawn by its box alone; the size a region was set at,
  not its cap): every region owed on a screen held until it owed nothing was then swapped in while on show, 10 swaps
  in 6 runs (and the first rt run's return, the cap's, before its change); a run's first screen is not held (series
  1 page 1: its step stopped at the first turn, the run given up). The 6 copied with the final measures, 32 copies
  each over 1.5 s: the lettering whole in every copy but the 11 of one swap where the tool's own pointer had the patch
  out (the see-through window's patch under the pointer, by design), the Japanese seen in no other copy, the new set
  drawn 49-69 ms after the step, the letters' cores the same pixels before and after, the patches elsewhere unchanged.
  Nothing of the window took a region's lettering off a screen on show otherwise: in 8 runs (1,801 pictures the
  window laid) the only takings were the tool's own - its click of the lettering switch at 8 s (4-5 regions a run,
  434-469 ms) and its pointer on a patch from 14 s on (18-30 a run, median 262-311 ms, at most 1,064 ms). Scenario rt
  turned on 2.0 s into the model's run on the second region: the next screen's first request came 676 and 745 ms
  after its sharp picture, its first bubble 1,922 and 2,072 ms, finished 13.2 s (scenario a's same screen with no run
  under way: 694-820 ms, 1,956-2,534 ms, 13.3-15.7 s); turned back, the page came from memory in 112-120 ms, the run
  went on where it had paused (no run given up; the rest of it some 2.2 s, a whole run 5.4-5.9 s) and its fill was
  swapped in 3.5 s after the page was finished again.

### The layout model's pass

`detect.layout` folds the model's 97 batch norms into the convolutions before them at the load (`fold_norms`), runs
the pass in inference mode and uploads the page unit as bytes, turned into k / 255 on the device by a table (`UNIT`:
the numpy division of before, so the model gets the same float32 values and layout bit for bit). Measured 2026-12-07
on the GTX 1660 Ti, the code before (9381435c) and after each in a process of its own, taken in turn, the owner's
program not running, transformers 5.24.0:

| | runs | a call, median (p10-p90) |
|---|---|---|
| before | 3 | 62.6 (61.7-64.9), 64.2 (63.1-65.2), 64.4 (63.5-65.3) ms |
| after | 2 | 55.3 (54.4-56.5), 55.5 (54.6-56.7) ms |

40 of the sample set's pages three times a run. The three runs before found the very same boxes; after, every page
kept the same boxes, within 0.0003 px and their scores within 1e-6. Through the page pipeline (`Pipeline.process`
with no translator, the layout model and the readers on the GPU, 17 pages after 3 to warm up, twice each) the regions
were the same on all 17 pages - boxes, text boxes, kinds, masks and readings, 155 regions, 112 of them the model's -,
the layout model's share of a page 86 and 89 ms before against 73 and 75 ms after. `tools/openmantra_eval.py
--no-translate` on all 214 pages gave the same detection F1 (0.9716) and the same row on every page.

On the processor (8 threads, 20 pages twice, the plain model and the folded one in turn in one process) a call took
732 ms against 761 (median; 3.3 % less in all), the boxes within 0.0003 px. An experimental GPU
(`torchdev.on_experimental`) gets the model unfolded, as it was tried there; inference mode and the table are the
same values on any device.

### A spread's next unit, the readers and the watch

A page's line keeps each page unit's reading (``read_units``: read beside the unit before or not; its reading's, its
wait's and its translation's start, end and ms from the page's start; the crops; each reader's calls, ms and longest
call on the GPU and on the processor, those begun while a request to the translator ran apart - ``gpu_translating``
on the GPU through it, ``cpu_translating`` on the processor while the copy on the GPU waited; its passes
with no CUDA graph; the ms it waited for the readers' graphs) and the translator's requests that began in the page's
time (``requests``). `tools/analysis_summary.py` tables unit 0 against unit 1, the time from the first unit's last
request to the next unit's first with the slowest spreads, and the see-through watch's duty from the window's counts
(its compare ms a second, looks and frames a second, frames not compared; and of the frames as the capture delivered
them, how many a second and the shares of the very bytes of the one before, with the pointer still, with the viewer
in front, within 20 and 40 ms). `tools/screens_read.py` reads screens kept
on this computer (a measuring session's frames, or any folder of screen pictures) as the window reads them, at their
own pixel size, with a translator of its own (`--engine`: the engine TASlation starts, for the run alone and stopped
at its end; or `--canned MS`, `tools/canned_engine.py`, answering each line after MS ms), and prints the same
numbers, nothing else. `tools/behind_replay.py` replays the work behind the reader on the public sample pages
(`~/.taslation/datasets/openmantra`) with its read ahead (`behind_read_ahead`) off and on: the pages fed to the
window's own backlog as pages turned past (`backlog.catch_frame`), its steps queued by `backlog.tick` and run by a
worker that takes them as the window's does (`ui.jobs.next_job`), TASlation's readers and translation program as
the window starts them (`--engine`, or `--canned MS`), no window; two passes a mode from a cold cache each, the same
seed, the translation program started anew before each pass (`--server fresh`, the default: no pass begins with
what the one before left in the server's slot and RAM prompt cache; `--server kept` keeps one for the whole run):
plain (the backlog's span, its steps' medians, the reads ahead and what came of them, the requests beside a
read ahead and alone, the GPU's peak by torch and by NVML, and whether off and on stored the very same lines -
`IDENTICAL`, or how many differ, which input of the first call apart changed, and every request to the server
apart with its number, page and call, its prompt's digest in both, both seeds, the prompt's tokens taken from the
server's cache against its length in both, and why: prompt, seed, cache or engine) and with turns (every
`--turn-every` s a page of its own read as a page job while the backlog works: ms to its first line and to its
end, median/p90/max, the turns' waits for the step under way, and each turn's parts - what it met, the stop, its
reading, its first request with the server's own ms and the rest, its tokens from the cache -, the slowest ones
printed). `--control` runs the plain pass twice with the read ahead off and compares them as off and on are: what
the engine and its cache do of themselves, set against what the read ahead does. `python tools/behind_replay.py
--engine` is the run (`--pages 40` by default, `--out FILE` for the JSON); `--help` gives the command lines and how
to read the table. Measured on 2026-12-03 on a 6 GB card with the 40 public sample pages and a turn every 6 s, three
rounds of off and on: the translations IDENTICAL in every round (0 of 292 lines apart, 269 of 269 requests the same,
the control off/off as well), 40 of 40 pages finished, the backlog done in 162.4, 129.8 and 126.0 s with the read
ahead against 188.9, 148.7 and 155.4 s without it (-14 %, -13 %, -19 %; plain 71.5 and 73.4 s against 89.2 and
87.5 s), the page on show no slower (first line median/p90/max 688/1084/2317, 614/978/1854 and 604/1324/1839 ms on
against 677/1081/2181, 658/1816/1921 and 575/1560/2462 ms off) and the card's peak the same; so `behind_read_ahead`
is "on" by default since 2.0.0. The long waits of a turn's first request behind a backlog request given up came in
both modes. With the translator and the readers on the processor (`--processor-only`, 8 pages, a turn every 15 s,
2026-12-03) the translations were IDENTICAL and 6 reads ahead kept, but the backlog came only 8 % sooner without turns
(72.0 against 77.9 s) and 1 % with them (152.6 against 153.8 s), and the page on show's first line later
(median/p90/max 1697/4040/4764 against 1554/4013/4552 ms): the readers and the translator share the processor's cores
there, so the read ahead runs only where the translator runs on the GPU (`Backlog._reads_ahead`, asked once in the
window's session). Every request is labelled against the last one sent to its slot (`classify`: where its prompt parts
from what the slot holds - "extends", "context block", "history cut", ... as `tools/prompt_replay.py` names it -, a
context element or not, given back from the RAM prompt cache or not, after the other side's or not); a turn is D1
where its first request was computed in full (under a fifth of its prompt from the cache) and D2 where it waited over
300 ms before the server's own work on it, both counted with their labels. `--try NAME[:FLAGS]` runs experiments on
the engine's launch beside a base arm (today's launch, the read ahead on), a plain and a turns pass each, every arm's
plain pass compared with the base's (`IDENTICAL` or the requests apart): `E1` two slots (`-np 2`, `-c` doubled,
`--no-kv-unified`, the page on show's requests pinned to slot 0 and the backlog's to slot 1 by `id_slot` - the tool's
requests alone, never the app's client), `E2:-ub N` / `E2:-b N` the server's batch sizes, `E3:--cache-ram N`,
`E3:-sps X`, `E3:--cache-reuse N` or `E3:--no-cache-idle-slots` the RAM prompt cache and how a prompt finds a state;
the flags are the pinned build's (its `--help`), never one of `llama_server.NEVER_PASSED`.
`--processor-only` replays with the translator on the processor (`translator_device = "cpu"`: `-ngl 0`) and the
readers too (8 pages, 8 for the turns, a turn every 15 s by default), the read ahead off and on.

None of E1 to E3 was taken (2026-12-03, 6 GB card, 40 pages fed, 40 for the turns, a turn every 6 s; first line
median/p90/max ms, the turns pass's span; the switches stay in the tool to say so). Base: 607/1992/2082, 119.1 s,
3 D1 turns (all "history cut"), 3 D2 turns (the backlog's request in flight a "history cut" of about 770 to 790 new
tokens; waits 938 to 1151 ms). E1, two slots: 1546/2118/3338, 189.4 s, 10 D1 turns (9 "history cut"), 3 lines apart
(engine), the card 182 MiB higher - worse. E2 `-b 256 -ub 256`: 597/1967/2032, 119.1 s, D1 3, D2 1, 27 lines apart
(194 requests, engine); `-b 128 -ub 128`: 551/1865/2148, 117.1 s, D1 2, D2 2, 18 lines apart - within the noise, and
the answers moved. E3 `--cache-ram 1024`: 517/1859/2143, 118.0 s, D1 3, D2 1, IDENTICAL - nothing gained;
`--cache-reuse 256`: 746/3166/4904, 353.9 s, 206 lines apart (290 requests), the "context block" requests computed in
full 14 to 19 times - far worse. The slow first requests are not the backlog holding the slot but the cut of the
earlier pairs (`translate.base.GrowingContext.take`: more than `CONTEXT_GROWS_TO` = 60 pairs, cut back to the newest
`CONTEXT_CUT_TO` = 20, about once in 50 requests): everything after the premises is computed again (about 570 to 800
tokens, 1.5 to 2 s at 3.3 ms a token), and that falls on the page's first request (D1) or on a backlog request the
page then waits behind (D2). Three arms of the replay's own (no flag reaches the engine) tried it on 2026-12-03 (the
same 40 pages and turns; first line median/p90/max ms, the turns pass's span; "stop" the ms from a turn to its page
job's start): base 704/1927/2097, 119.3 s, the page's requests computed in full 2 ("history cut", median 1595 ms), the
backlog's 5. `E4a` - the beginning after a cut, the premises and the pairs cut back, computed as soon as a job of the
worker left a cut pending (`Pipeline.warm_soon`, in steps of `plamo.WARM_STEP` tokens) -: 554/847/2135, 113.3 s, the
page's in full 0, the backlog's 2, 52 warming steps (190/231/257 ms, 72/88/106 tokens), queue 5/27/28 ms, but stop
60/117/1557. `E4b` - a backlog request's beginning that the server holds less than `plamo.WARM_LEAST` tokens of
computed in the same steps first, the step's stop looked at between them -: 514/1944/2062, 117.8 s, the page's in full
4 (2 "extends", 2 "history cut", median 1538 ms), the backlog's 0, 34 steps (228/342/449 ms), queue 4/22/33, stop
35/96/206. `E4c:--cut-to 10` (cut back to 10 pairs instead of 20: a cut every 51 pairs, each computing fewer again):
561/1177/1590, 107.9 s, but 49 lines apart (prompt): it changes what the model is given, and was not taken. E4a and
E4b each had 23 of 292 lines apart from the base (180 requests, cause engine or cache: the same prompts and seeds), the
known effect of computing a beginning in other batches - the window's warming of 2026-11-20 had it too (`--warm`,
chrF 41.12 against 41.22, docs/OFFLINE_VERIFICATION.md) -, not a change of what the model is given.

E4a's one stop of 1557 ms was the experiment's own fault, not the warming's: the replay ran E4a after each job of the
worker and waited for the whole warming there, with a stop event of its own made at its start - after the turn had
already set the step's stop. A turn that met a translation ending (its stop came as the last request was answered)
or a step queued while a warming ran (the warming stopped, the queued step yielding at once to the page job) then had
the worker start a whole new warming of the same cut, 1.3 to 1.5 s, before it took the page job. Both arms became the
app's behaviour in 2.0.0 (`warm_cut = "on"`, a setting of the file alone; "off" is the order before it) without that
fault: the warming of a cut pending is a step of the work behind the reader of its own (`backlog.Backlog._warm`,
`Pipeline.warm_cut`, through `PlamoTranslator.warm_prefix`), queued by `backlog.tick` only while no job waits or runs
and stopped by the step's `Preempt` - a turn, any job, a job waiting for the worker - before every one of its steps,
the first one too, so no warming begins once a job waits; and the backlog's requests are stepped by the translator
itself (`backlog.stepped_behind`, `PlamoTranslator.stepped`, `_step_to`), the same `Preempt` looked at before each
step, the request itself then the very one sent without them. A turn waits for one step in the server at the most,
whichever it meets (tests/test_warm_cut.py fails on a wait of two steps). Only with the model wholly on the GPU, as the
window's own warming (`warm_prefix` sends nothing for a model the engine serves on the processor, "not on the GPU";
it would end a warming after any step slower than `plamo.WARM_STEP_MOST_S` = 0.6 s, and a step of 75 to 100 tokens
takes 1 to 1.5 s there at 12 to 16 ms a token): on the processor nothing changes until it is measured - `python
tools/behind_replay.py --engine --processor-only --warm-cut both --warm-anywhere --out FILE` takes the model as on the
GPU and lifts the 0.6 s end for its passes alone. `--warm-cut both` runs the app's own code with the setting off, then
on (the read ahead on), a plain and a turns pass each, the plain passes compared; each pass gives its cuts, its
warming steps by kind ("cut", "stepped"), their tokens, ms and seconds in all, and the requests stepped first (sent
after their steps, or given up between them by a turn), and a table gives the span, the first line and the stop
(median/p90/max), the D1 and D2 turns and the warming's seconds a pass: `python tools/behind_replay.py --engine
--warm-cut both --out FILE`. `E4c:--cut-to N` stays among the `--try` arms to say so: `python tools/behind_replay.py
--engine --try "E4c:--cut-to 10" --out FILE`.

The app's `warm_cut` on the 6 GB card (2026-12-03, two runs of `--warm-cut both`, the same 40 pages and turns; first
line median/p90/max ms): off 600/1836/2104 and 612/2015/2119, D1 2 and 3, D2 4 and 2; on 614/1924/2116 and
509/1894/2044, stop 46/93/199 and 38/82/110, D1 3 and 3 (2 "history cut", 1 "extends"), D2 0 and 0, 8.9 and 8.0 s of
warming steps, none of the backlog's requests computed in full. The stepping did what it is for - no D2, no turn
waiting behind a long backlog prompt, every stop within a step -, but the page's own D1 stayed (p90 about 1.9 s; E4a's
847 ms had the cut's cost in two stops of 1354 and 1557 ms instead, and a p90 of 18 turns rests on two or three slow
ones). The D1 turns were much the same in both runs. Turn 6 of both and turn 17 of the second met a translation of the
backlog's in the server; the turn stopped it, the lines it had answered were kept as earlier pairs, and those took the
pairs past 60: the cut was made pending by the turn's own stop, a few ms before the page's first request, and nothing
before it could have warmed it. One in each run met the read ahead being taken up after a translation whose pairs had
left the cut pending: the warming was the next step's, after the taking up (about 60 + 60 ms) and the window's next
look. One in each met that warming after its first step; the page's first request computed the rest, about 450
tokens, 1.4 to 1.6 s. A cut never becomes
pending in the middle of a translation: a run takes the pairs once as it starts (`sequence._translate_run`,
`GrowingContext.take`) and adds its own as it ends or is stopped (`settle`, `kept_when_stopped`), so no request goes on
extending the old beginning while a cut is pending; and a cut a page job leaves is warmed by the backlog's first step
after it, before any translation, as it was. Since then (``warm_cut`` "on"): a translation that leaves a cut pending
warms it at once, on a thread of its own beside the taking up of the page read ahead, as part of its step
(`backlog._CutWarming`; its line says `warm_why`, `warm_steps`, `warm_ms`, the stage "warm"; a turn meanwhile waits for
the step in the server), the step of its own (`Backlog._warm`) left for cuts made pending otherwise; and a page job
that finds a cut pending and not warmed - the turn's own stop left it, or stopped its warming - warms it while its page
is read (`Pipeline.warm_for_page`), its first request stopping the warming before its next step and extending what it
computed. The readers share the GPU with those steps meanwhile, so what that gains is measured, not assumed: `python
tools/behind_replay.py --engine --warm-cut all --out FILE` runs off, "behind" (on without the page job's own warming,
`page_warm_left_out`; a turns pass alone) and on, and every turn's row says the cut it met - "[cut pending since N ms
(by), warming begun yes/no, steps done k of n, the page's own m]", or made pending by the turn's own stop
(`CutWatch`, `cut_at_turn`). What is left is a turn that meets a warming in flight: the page waits for that one step
and its first request computes the rest; keeping a stopped translation's lines out of the pairs where they would take
them past 60, or the page's own cut put off, would avoid the turns 6 and 17 kind but change what the model is given,
and is not done. The off/on comparison had 23 of 292 lines apart in both runs (requests apart: prompt 179, engine 1);
these are not the stepping's labels: one request had the very prompt, seed and cache of "off" and another answer (its
beginning computed in the warming's steps, in other batches: slightly other values, a near tie turned), and every
later request carries that answer as an earlier pair, so its prompt really differs - the tool's E4a and E4b arms had
the same 23 lines. Nothing of what the app gives the model changed.

The graphics card kept ready for the next page (``wake_gpu``). Measured on the 6 GB card on 2026-12-03 (scratch
scripts and benches; the engine started as the app starts it, PLaMo on the GPU, a warmed beginning; the GPU otherwise
idle):

* the layout model's pass (`LayoutModel._forward`, one page unit) takes 58 to 70 ms back to back, 62 to 71 after 0.5 s
  of idle, 70 to 246 after 1 s, 205 to 403 after 2 to 6 s - the pass itself (the resize 3 ms, the copy to the card 1
  to 2, the rest 0). In the stand-in's sharp runs of that day the layout model took a median of 316 to 375 ms a
  one-page unit (min 109 to 156), the detection 324 to 387, where docs/OFFLINE_VERIFICATION.md records 62: every turn
  came after seconds of idle (one page: the first request 560 ms after the turn, the first bubble 887 to 957 ms);
* the translation program pays the same: a request back to back has a prompt part of 45 ms (wall 65 to 165 ms by the
  answer's length), after 4 s of idle 184 to 307 ms (wall 250 to 420). With the layout model's quarter of a second, a
  turn after a pause lost 0.4 to 0.5 s before its first bubble;
* what did NOT keep the card ready: a trivial CUDA call just before the pass (0.8 ms, then the pass 208 to 215 ms);
  the main thread spinning instead of sleeping; a small matrix product every 0.02 to 0.5 s on a thread (the clocks at
  1500 MHz, P2, the pass still 213 to 406 ms); a 4096 x 4096 product every 0.3 to 0.7 s (66 to 336 ms: only
  sometimes); the engine asked for 1 token of its cached beginning every 1.0 / 0.5 / 0.25 s (its prompt part after
  idle still 165 to 252 / 160 to 213 / 128 to 190 ms, a tick about 30 ms, and the layout model's pass 184 to 268 ms) or
  for 8 tokens every 0.5 s (56 to 179 ms);
* what did: the layout model itself on a blank square, run by a thread of this process. Every 0.7 s: the real pass 58
  to 83 ms (17 to 25 % of the GPU, 44 to 67 W against 12 W idle in the first bench); the engine's prompt part after 4 s
  of nothing else a median of 107 ms (56 to 198), the layout model 64 to 86 ms (one 230), the card about 93 W. Every
  0.4 s: 80 ms (77 to 153), 86 to 132. Every 0.2 s: 117 ms (69 to 169), 85 to 151. Every 0.1 s: 58 ms (46 to 94), 64
  to 130, about 96 W and 51 C. Back to back: 88 ms, 65 to 130, about 119 W and 63 C - and the engine's own requests
  beside it slowed by the sharing (wall 279 / 168 / 201 ms where 139 / 84 / 103 alone; at 0.1 s 204 / 94 / 153, at
  0.4 s nearly none: 143 / 84 / 117). Idle without any of it: about 27 W, 37 C.

So the cure is real load of the app's own, about every 0.1 to 0.25 s, while nothing else runs, stopped the moment real
work begins. The owner's decision (2026-12-03): the response first, the power may be spent, the work may run all the
time the viewer is read. `wake_gpu` (`taslation/gpuwake.py`, a setting of the file alone): "on", the default, keeps
the card warm - the layout model's pass every `KEEP_WARM_S` = 0.15 s while the viewer (or one of TASlation's windows
over it) is in front and not minimised, the layout model and the translation program on the GPU, and no page job,
detection, request to the translator or step behind the reader under way or ended within `KEEP_WARM_AFTER_S` = 0.3 s;
the work is looked at before each pass and a job counted as it begins, so what begins waits for the one pass in flight
at the most (about 65 ms on a warm card, ``layout_model.waits.wake`` on its page). Developer measuring writing its lines
is no reason to stop. "turn" - the first build of the idea, kept as the lesser mode - wakes the card at a turn input
only: the pass back to back from the key, the wheel tick or the click (`TurnKeys`'s *on_turn*; with no input to see, a
soft first picture held or a page started once settled asks "frame") until the page's own detection begins (1.5 s at
the most), waiting while the app's own work uses the card. "off": nothing. The OCR readers are not run for it - their
CUDA graphs replay under one lock shared with every read (`ocr.graphs`), so a read of the keep-warm's in flight would
hold up the page's first crops by a whole batch - and neither is the translation program: it has one slot, which a
request of the keep-warm's would take from the page's first request, and its own light requests did not keep it ready
(above); the layout model's passes in this process did, for both.

What the page's line says: with "on", ``keep_warm_s`` and ``keep_warm_forwards`` (the session's so far); for a page
whose detection took a turn's ask, ``wake_by``, ``warm_at_turn`` (the card being kept warm as the input came),
``idle_at_turn_ms`` (since the card's last work of TASlation's), and ``wake_refused`` ("warm" for a card kept warm, or
why not) or what the turn's wake did (``wake_ms``, ``wake_forwards``, ``wake_first_ms``, ``wake_lead_ms``,
``wake_waited_ms``, ``wake_busy_ms``, ``wake_end``); the layout model's own time stays its helper's, ``layout_model``.
The session's tables (`analysis.wake_lines`) give the keep-warm's seconds and passes, how many turns met a card kept
warm, and the layout model's ms a call on the pages kept warm or woken against the others; the following's numbers
(``gpu_wake_*``: `GpuWake.counters`) are among the window's.

To measure the three against each other with the stand-in, with the same seed: `python tools/standin_e2e.py --scenario
a,f2,f3 --wait-done 120 --seed 1 --soft-first off --set wake_gpu=off`, then `--set wake_gpu=turn` and `--set
wake_gpu=on`, and the same three without `--soft-first off`; the run's `analysis.txt` has the tables, each page's line
in `analysis.jsonl` its facts. The scenarios turn by their own script; with `--follow-turns keys`, the default, every
`n` and `p` of it is said `TURN_LEAD_MS` = 60 ms before the stand-in makes it and handed to the window as the key its
hooks would see - the turn input a turn's wake starts at -, while the stand-in's first page and a narrowed window's
come with no input and ask "frame" only where their job waits for a soft first picture to sharpen. The keep-warm's
"viewer in front" is the window's own `ui.live.Following.owner`, which `--front viewer`, the tool's default, answers
"viewer" whoever is in front: it is met in a stand-in run. The keep-warm also needs the translation program served on
the GPU (`gpu_share` 1.0; a run's `server_started` says where it was).

`tools/still_frames.py` counts the frames a capture session delivers for a window standing still - windows of its own on the monitor given,
or with `--pick-front S` the window in front S seconds after its start - under each variant of the session's options
and of what lies over the window, and with `--engine winrt` each frame's dirty regions (docs/OFFLINE_VERIFICATION.md,
"Frames of a window standing still"); numbers only, refused beside a running TASlation like the tools above.

Measured with the earlier server on a made-up spread at 1920 x 1032 (21 bubbles a page, 44 crops a unit; GTX 1660 Ti;
PLaMo on an Ollama of the run's own - before 2.0.0 - answering requests of three lines back to back; the unit read on a
thread of its own; the computer shared with other work then, so the processor's figures vary between runs - CPT 213 to
964 ms a call at normal priority):

| A unit's reading | ms | charspot / nar ms a crop | CPT ms a call | a request |
|---|---|---|---|---|
| alone (GPU) | 2,137 | 15.1 / 24.5 | 214 | - |
| beside the requests, on the processor during each (the rule before), normal priority | 20,995 | 182 / 487 | 790 | 296 ms |
| beside the requests, on the GPU with the graphs, normal priority | 4,961 | 18.6 / 39 | 964 | 366 ms |
| the same, below normal (as the reading beside ran) | 20,995 | 24.8 / 44 | 5,644 | 313 ms |
| with the drafts' lettering and the watch's compare at 40 a second too, processor during requests, normal | 64,586 | 577 / 1,576 | 1,815 | - |
| the same on the GPU with the graphs, normal | 8,879 | 20.6 / 39 | 2,152 | 348 ms |
| the same on the GPU, below normal | 38,598 | 36 / 48 | 11,337 | 319 ms |
| on the GPU without graphs (the plain pass), beside the requests, normal | 3,163 | 23.4 / 47 | 270 | 419 ms |
| the translator alone | - | - | - | 296 ms |

So: a reader reads on the GPU through a request, with its CUDA graphs or without them, and the reading beside keeps
the page's priority (`pipeline.READ_BESIDE_PRIORITY`). A copy without graphs (the graphs left out by the start's
judgement, or a shape they do not hold) reads on the processor through a request only where the start was short of
room and went on all the same (`place.plain_beside_requests`: the plan leaves less than `MARGIN_MIB`, a setting having
forced a part onto the GPU or nothing being able to go): the plain pass needs nothing on the card beyond the copy and
a crop's work, which the readers' need already counts, so the 687 ms a crop of before - a card past its memory, the
driver moving memory - is the over-full card that rule keeps out. What it can cause: a request while a unit is read on
the GPU beside it takes some 24 % longer with the graphs (366 ms against 296) and 42 % by the plain pass (419), for the
seconds the reading lasts. The two rules taken in turn page by page on made-up spreads at 1920 x 1032 (12 to 22 crops
a unit; the graphs left off; 2 x 16 pages, each frame read as often by either rule; the computer shared with other
work, about half its processor; 2026-11-28), the GPU through the requests against the processor through them, in
all: unit 0 read in 16,609 ms against 21,242 (its readers' calls through a request 260 on the GPU at 23-26 ms
charspot and 43-46 nar, against 159 on the processor at 46-56 and 122-132), unit 1 in 12,401 against 11,500, the
requests 138 and 157 ms median in the two runs against 108 and 118, the first bubble 24,867 ms against 27,042 and the
pages 57,101 against 55,063: the first bubble 8 % sooner, the page 4 % later, where the processor had room; with
less room the processor's way grows as in the table above (21.0 s a unit against 3.2). A failure on the GPU through
a request re-reads that crop on the processor at once and keeps the reader there for the session (`place.failed`,
the System page says so), as any failure on the GPU does.
`DeviceModels.run` decides at the start of each read; `PLAIN_BESIDE` False brings back the rule before (every copy
without graphs on the processor through a request) for a measurement.

### The start's judgement of the GPU's memory against measurement

The judgement (`taslation/ocr/place.py`) adds up each part's own peak as if all came at once, counts it against the
card's capacity alone - other programs' memory is not read (the owner's decision, 2026-11-30) -, leaves the margin
(`MARGIN_MIB` = `FLOOR_MIB`, 490: the driver's part of the card) and leaves out the readers' CUDA graphs first,
without asking, where the sum does not fit. Measured on the GTX 1660 Ti (6 GB, 6,144 MiB)
on 2026-11-28 as the card's used memory (NVML, every 10 ms) rose with each load, the window's start order, a server of
the measurement's own with q8_0 and the full window, then pages of made-up two-page spreads at 1920 x 1032 read and
translated as the window reads them (MiB):

| Part | Counted before | Counted now | Measured |
|---|---|---|---|
| translator (PLaMo; the earlier server's /api/ps 1,955) | 2,100 | 1,970 | 2,056-2,065 (the earlier server); 1,962-1,967 (the engine) |
| CUDA context | 100 | 100 | 70-77 |
| readers | 420 | 420 | 311-418 |
| readers' graphs | 270 | 270 | 178-239 (261-268 on 2026-11-27) |
| LaMa | 680 | 680 | weights 133-189, a window 318-330 at 658x512 to 815x512, 624 at 768 x 768 |
| layout model (one input size) | 430 | 360 | 328-340 |
| this process, the parts at once | 1,900 | 1,830 | 1,976 (LaMa at 768 x 768, the layout model, the readers on three threads) |
| this process, a page as the pipeline reads it | - | - | 1,153-1,397 |
| ours (translator and this process) | 4,000 | 3,800 | 3,247-3,453 at a page's peak (the earlier server) |

The measured column was taken on 2026-11-28 with the earlier server (Ollama, before 2.0.0, PLaMo at context 8192 with
a q8_0 KV cache; its /api/ps said 1,955 MiB for the model): those figures are not the engine's and are not compared
with it. The translator's measured with the engine TASlation starts now (llama.cpp's server, 2026-12-02, the 6 GB card;
what starting the program with the launch added to the card's used memory, `gpu_room_bench.py --loads`): PLaMo
+1,962 to 1,967 MiB at context 8192 with a q8_0 KV cache, Qwen3.5 4B +3,124 MiB at context 16384; counted now as
`place.KNOWN_TRANSLATORS` has them, rounded up to 10 MiB (1,970 and 3,130). The other rows are the earlier
measurement's; the parts in this process do not depend on the server.

A page took 450-650 MiB less than the sum counted then, but the parts can come at once and then reach it (past it with
LaMa's window at its cap, which no screen up to 1,440 px gave), so the sum stays the bound; only the rounding went:
the translator's to the next 100 MiB (up to 99 more than any load took; with the engine, to the next 10 MiB) and the
fifth added to the layout model's peak for inputs not measured (it has one input size), 100 MiB in all. On the 6 GB card
every part counted - CPT and the graphs too - leaves 1,874 MiB at the peak (1,584 with a screen taller than 1,440 px;
the translator counted as the engine's launch was measured to add, `place.KNOWN_TRANSLATORS`): everything goes on the
GPU at every start, whatever
the desktop holds. A 4 GB card has room with the graphs off and CPT on the processor (566 MiB left at the peak) and
asks nothing; a card 100 MiB smaller is short by 24 MiB, and asks; Start on the processor then sends the readers there
too. The figure `gpu_free_mb` on a page's
line is torch's
`mem_get_info`, which on Windows counts this process alone (a fixed part of some 940 MiB and what this process holds:
4,000-4,170 there while the card had 1.3-1.5 GB free), not the card's.

CPT, the third reader, is a part of its own (`place.CPT`), counted at `CPT_MIB`, 470 MiB. As manga-ocr-base-CPT-flex
it was counted at 450 MiB, measured beside the other parts (below: torch's reserved memory at most 442 MiB more with CPT
on the GPU; its weights' 423.2 MiB in fp32, 110,935,974 parameters, among them; it was counted at 530, its weights and a
quarter more, before); manga-ocr-base-CPT, the third reader since 2026-12-07, is the same network (the same 110,935,974
parameters as the reader takes them from its file) with 300 decoder slots instead of 66, and took 20 MiB more alone on
the card in the comparison of that day (`tools/ocr_knockout.py`: 490 against 470), not measured beside the other parts
since. Where the start is short with everything, the readers' graphs are left off first, then CPT goes to the
processor, both unasked (CPT read there in every session before it had a place on
the GPU, so a start never asks where it did not ask before), and the graphs come back where the rest has room for them
then. The order is by the loss: the graphs' is 5-13 ms on every crop the readers read on the GPU, some 150-310 ms on a
page; CPT's is the time of its few calls - 102 of the 1,601 lines of the sample set, about one call in two pages - on
the processor (347-723 ms a call in the owner's sessions; 95-102 ms on the made-up art spreads below) against the
GPU's (35-38 ms), which only differs where it falls before a page's first line - and on those spreads it showed in
no page's figures. CPT alone on the card, with TASlation closed, numbers only:

    python tools/cpt_gpu_bench.py

(the card's used memory before CUDA, with the context, with CPT's copy and its highest over the reads of the sample
pages' 12 crops, torch's reserved and allocated memory, ms a call on the GPU and on the CPU, how many lines are the
same on both).

What the judgement by the card's capacity gives beside the desktop's programs, with the real translator at work while
made-up spreads are read, and where the card's edge lies with a process holding dummy memory beside it, idle or
computing (numbers only, TASlation closed; the translator TASlation's own engine, started in each round's process by
its first request on a free loopback port with a key of its own and stopped at the round's end by
`llama_server.finish_all`, its record and log in the tool's temporary state folder; a server a round left running is
stopped after it, `stop_left`; an Ollama on the computer is never asked anything):

    python tools/gpu_room_bench.py --rounds A,B,A,B,A,B --spreads 6 --pages art
    python tools/gpu_room_bench.py --rounds A,B,A,B,A,B --spreads 6 --pages art --tall
    python tools/gpu_room_bench.py --rounds A,B,A,B,A,B --loads 3
    python tools/gpu_room_bench.py --rounds B@0,B@200,B@400,B@600,B@800,B@1000,B@1200,B@400c
    python tools/gpu_room_bench.py --rounds B@1600c,T@1600c,B@1600c,T@1600c

(A: CPT on the processor, the rest on the GPU; B: everything on the GPU; L: everything but LaMa; T: the judgement as a
command settles it; `--pages art` lettering over drawn and toned art, where LaMa erases; `--tall` a 3840 x 2160
screen, LaMa counted at its tall figure; @MIB a filler process holding that much on the card, c computing on it. Each round in a process of its
own with its plan settled before any load; per round what the card held before, its
least free memory over the pages and each program's dedicated and shared memory then - the roles `ours:engine` the
round's translation program, `ours:python` the round's process, `ours:other`, `engine:other` a llama-server not the
tool's, `ollama` an Ollama of the person's own -, the readers' ms a call beside a request or not, the requests' ms to
the first event of the answer, the prompt's tokens the server computed and those it took from its cache and its
prompt time (no load time: the load is the program's start, in the round's `engine` record), those that failed, each
spread's first lettered line, each phase's seconds; `--loads` the translation model's need as
`place.KNOWN_TRANSLATORS` was measured: the card's used memory as the program starts, its start's seconds and the
buffers its own log names on the GPU, `log_buffers` - not the earlier server's /api/ps size.)

The rounds behind `CPT_MIB` and the capacity rule, measured with the earlier server (GTX 1660 Ti 6 GB, driver 610.88,
Ollama 0.40.19 with q8_0 and the full window - the role then `ours:ollama`, a request's time to its first piece and its
load time Ollama's own: not compared with the engine's figures -, torch 2.14.1 cu126, 2026-11-30; the ordinary desktop
beside it, 0.8-1.0 GB of the card in other
programs' hands; 6 made-up art spreads a round at 1920 x 1080, LaMa 8 windows a spread, all 48 on the GPU; MiB and ms,
medians of the 6 spreads; the card's least free memory by NVML over the pages; this process's dedicated GPU memory as
Windows counts it, least and most over the pages, its shared memory 80 and the server's 2,065 dedicated and 302 shared
in every round, from the load on):

| Round | Card used before | Least free | This process | First lettered line | Page | CPT a call | Failed requests |
|---|---|---|---|---|---|---|---|
| A (CPT on the processor) | 965 | 1,389 | 1,059-1,429 | 820 | 4,492 | 100 (CPU) | 0 |
| B (everything on the GPU) | 903 | 1,246 | 1,495-1,849 | 866 | 4,465 | 37 (GPU) | 0 |
| A | 920 | 1,674 | 1,059-1,429 | 833 | 4,454 | 95 (CPU) | 0 |
| B | 927 | 1,222 | 1,495-1,861 | 826 | 4,444 | 38 (GPU) | 0 |
| A | 898 | 1,708 | 1,059-1,429 | 852 | 4,465 | 102 (CPU) | 0 |
| B | 826 | 1,345 | 1,495-1,861 | 843 | 4,450 | 35 (GPU) | 0 |

On a 3840 x 2160 screen (`--tall`, LaMa counted at `LAMA_TALL_MIB`; 39-42 windows a round, the largest scaled to
768 x 768 at most) B left the card 904-1,100 MiB free at the least (A 1,458-1,550), this process at most 2,049 MiB
(188 more than at 1920 x 1080, against 290 more counted), the first lettered line 0.93-1.01 s and a page 9.4-10.1 s
either way, and no request failed; this process's shared memory stayed at 80 MiB in every round with CPT on the GPU,
the server's at 302 where the tool told it apart (in four rounds it counted the window manager's memory with
TASlation's processes: `CardWatch.tree_of` since). With every part on the GPU the card
kept at least 904 MiB free beside the desktop, above the driver's floor: on the 6 GB card nothing needs to go to the
processor, and CPT on the GPU costs it 430-450 MiB for nothing a page showed.

The watch decides a frame whose rows of the client
area hold the very bytes of the frame compared last, with the same sets, box and DPI, as that frame was decided,
by a memcmp (`seethrough.same_rows`, `SeeThrough._decide`): a change of any byte there is compared at the frame that
shows it, as before.

## Following the page turns by the reader's keys

`follow_turns = "keys"` (the default; `taslation/ui/turnfollow.py`, `taslation/capture/turnkeys.py`) follows the
reader's turns by the keys, the wheel and the clicks they give the viewer, seen first through Windows' low-level hooks
and passed on unchanged (`CallNextHookEx`: nothing swallowed, nothing sent again); TASlation still sends the viewer
nothing.
`follow_turns = "frames"` is the following by the viewer's frames as it was (`ui.live`: frame counts every
`FRAME_STEP_MS`, a capture every `auto_interval_ms`, the catch on sight, the recheck and the retake); it stays until
"keys" has been confirmed on the real viewer and goes then, with what only it needs.

* A turn key with the viewer in front (the arrows, Space, Page Up/Down, Home, End; no Ctrl, Alt or Windows key), a
  wheel tick over the viewer's window, or a click of the left button on it (pressed and let go within `DRAG_PX`, 4 px,
  of where it went down; no Ctrl or Windows key) - in Reader mode; while editing the lettering's window takes the
  mouse -, holds the capture's newest frame by reference (a click's: as the button went down). The page is left once
  the viewer draws another picture after the input; none within `page_turn_wait_ms` (a key at the last page, one the
  viewer ignored, a click that turns nothing - one that shows the viewer's bars) and the page stays as it is. A drag
  is no input (out of scope): while the button is held in the viewer (a page dragged along with the pointer) and
  until the viewer has answered its release (`RELEASE_ANSWER_MS` at most), no job gives way and no picture is
  started. The mouse hook's callback does nothing for a move but one look-up in a set of the messages it takes
  (`turnkeys.MOUSE_SEEN`) and the call on to the next hook.
* The page left: its job confirmed by the turn when it was not yet and cancelled as a turned page (the backlog catches
  it for good); a page with no job on it - flipped past while the worker was busy - caught for good from the frame the
  turn held (`backlog.catch_frame`); nothing for a picture that changed less than `STILL_MS` (50 ms) before the input
  (`moving`: a step of a slide) or one the window knows soft.
* A new picture is read at once and kept once it has stood still `KEEP_SETTLES` times `settle_ms` (0.8 s), measured by
  one one-shot timer from the frame's arrival; its job asks the model as soon as it is read, its gate answered from the
  capture in memory (`PageGate.still`). The page's own sharper picture is no answer to a turn waiting, nor is any
  picture no further than another page from the page on show (a mark the viewer lays over it).
* The viewer's one fact - whether it draws a page soft first - is learnt once for its window and kept for the session
  (`TurnState.soft_first`; nothing saved, another viewer chosen learns it anew). Until it is known each changed picture
  is judged against the page on show by its thumbnail, fine detail and crispness: a picture showing the page sharper
  teaches "soft first" (two pictures, at the first turn to a page the viewer had not ready), and `LEARN_PLAIN_TURNS` (5)
  turns answered by a page that settled with no sharper picture of it teach the other. Once it is known the turn inputs
  are the page boundaries and no picture is judged: a picture has its thumbnail alone (the live view's own) and
  comparisons of it. Between two inputs a changed picture is the page on show - before its confirmation its job dropped
  and the page started anew on it -; after an input the first picture that is no picture of the page on show is the next
  page, started at once - on a viewer that draws soft first its first picture is its soft one, held until the page's
  next picture comes or it has settled, never read nor confirmed by a turn (a next picture the same on the thumbnail is
  looked at by its detail when it is a frame of its own - a look asked for captures the very frame again -,
  `OPENER_LOOKS` of them at most: line art drawn soft keeps its means), and a turn that leaves
  a page still soft keeps nothing of it (`soft`). After the page's confirmation with no input since, a picture of it is
  the one comparison by fine detail left for a page at rest (`_turns_after_confirmation`): the page come sharper is read
  anew (`READ_SHARPER_ANEW`, the one switch) - what the job on the soft picture kept taken back or dropped from the
  cache first -, a picture alike in shape that is no sharper one is another page, anything else nothing. A viewer known
  not to draw soft first has a picture of the page come before its confirmation looked at for being sharper all the same
  (`insured` in the counts), which turns the fact. The page number the inputs would give is no page's identity anywhere:
  the cache and the backlog know a page by its fingerprint as ever. For the judging: a page of fine tones drawn soft
  first lies further from its sharp picture on the thumbnail than another page does: sampled smaller, its tones come out
  lighter or darker. The stand-in's soft pictures of made-up pages with dot and line tones (its browser, two-page
  spreads) lay 6.3-10.1 from their sharp ones, against 2.0 for another page (the repository's test pages, with no tones:
  1.9-2.0), and the window never knew them for the page come sharper - nothing learnt, every soft picture read, and a
  turn pressed before the sharp picture came was taken as answered by it: the soft job confirmed by the turn, its empty
  page shown (c-a-b on GitHub's runners, on the sample set's pages: "no empty result read from a frame that was not the
  sharp one shown"; three runs of four on the made-up pages), a confirmed soft job still asking cancelled as a page
  turned past (the backlog catching it from the soft reading). Such a pair is told by its shapes: the thumbnails'
  correlation (`frames.alike`) was 0.95-0.98 for a page's soft and sharp picture, 0.08-0.45 for a page and the next one,
  `frames.ALIKE` 0.9; with the sharp one sharper by its detail and the soft one less crisp than `PAGE_SHARP_SHARE` of it
  (`TurnFollowMixin._turns_sharper_apart`), so that a page made lighter or darker alone (a viewer that dims it) is none.
  The analysis log's summary of the following counts the pages come sharper, those further apart among them
  (`analysis.follow_lines`).
* Nothing polls the viewer: the heartbeat (`FOLLOW_STEP_MS`) takes Windows' notes of the windows and the looks asked
  for, and a frame of bytes of its own (`wgc.add_change_listener`) wakes the window once (`Waker`). A capture session
  of the viewer that ended - no frame would wake the window again - is started again by a look every `wgc.RETRY_S` at
  most (`revives` in the counts); a window the compositor's capture cannot capture at all is then looked at only so
  often, through PrintWindow, until `follow_turns = "frames"` is set for it.

In the analysis log: a `turn` line per turn input whose page was left or let go (`by`: key, wheel or click, `key`,
`still_ms` - how long the picture had stood still by the input -, `inputs` - keys repeated with no new picture between
-, `outcome`: `done`, `job`, `direct`, `no_change`, `moving`, `soft`, `no_frame`, `busy`, `auto_off`, `failed`,
`wait_ms` - from the input to the viewer's next picture -, `held_kb`); the turn's facts in its page's `turned_past` line
(`sight_why` `keys` for a page job of it never confirmed; `direct` for a page caught with no job); the sums in the `ui`
lines (`follow.looks`, `follow.captures`, `follow.compares`, `follow.keys_calls`, ...); and a `follow` line at the close
with all of them and the hooks' callback's longest and mean ms (`keys_call_ms_max`, `keys_turn_ms_mean`), how often the
hooks were installed and refused, the clicks and drags it saw (`keys_clicks`, `keys_drags`), the viewer's fact as it was
learnt (`learnt_soft`, `learnt_plain`, `relearnt`, `insured`) and a page's first picture held on a viewer that draws
soft first (`opener_next`: started at its next picture; `opener_settled`: once settled - a page it drew sharp at once,
read 0.8 s late -; `opener_looked`), and the picture facts the window worked out on the Tk thread (`facts_look`,
`facts_thumb`, `facts_detail`, `facts_crisp`, `facts_units`, each with its summed `_ms`: what following the viewer costs
that thread besides the capture, `ui.live.fact_costs`; a fact a frame's memo held, or one a worker made, is not
counted), in the summary with their ms a picture taken and a turn input. `tools/analysis_summary.py` prints them after
the see-through watch (`analysis.follow_lines`). No test installs the hooks (`tests/conftest.py`'s
`no_real_input_hooks`): the callback's body is `TurnKeys.on_input` (`on_press`, `on_release` for the left button), plain
functions the tests call (`tests/test_turn_keys.py`), and the window's following runs on a fake clock with the capture
stood in for (`tests/test_turn_follow.py`).

## Developer measuring

A switch on top of the analysis log, for the owner's own measurements on their own computer, and the one exception to
"no page image and no page text on disk": Tools > Developer measuring > Measure (`ui/measure.py`,
`taslation/devmeasure.py`). It exists only in a source checkout: an installed copy has no entry for it and
`devmeasure.Session` refuses to start there (`devmeasure.Refused`; tested on a folder with no `.git`). Its words are
English and Japanese only, never put into the 16 languages: no reader of an installed copy sees them. It is off at
every start and never remembered; switched on, it asks once, in a plain box that says what is kept and where; while it
is on the right pane's lasting rows begin with "DEV".

While it is on, under `<state dir>/dev-measure/<the session's start>/` (outside the repository; a `README.txt` beside
the sessions says what they hold and that they are private), for every page read: `pNNNN-frame.png` (the frame as
captured), `pNNNN-erased.png`, `pNNNN-lettered.png` (the whole lettered page: the frame with every patch composed in,
as seen over the viewer), `pNNNN.json` (every region: its boxes, kind, tier, each reader's reading and charspot's
confidence - nar and cpt give none -, the settled reading, the translation, the flags, the helpers that acted, the fit
taken; the page's analysis line; the requests made for it), each later finished state after an edit or Ask again
(`pNNNN-sK-lettered.png`, `pNNNN-sK.json`); for each step of the work behind the reader (a page turned past read from
its capture, its regions made units, its lines translated) `pNNNN-behind.json` (its analysis line, `"type": "behind"`,
the regions read, the requests made in it) and, for a read, `pNNNN-behind-frame.png` (the frame it read: nothing
erased or lettered, the backlog letters nothing); `requests.jsonl` (the prompt's parts, the prompt and the raw answer
of each request), the session's `analysis.jsonl`, `log.txt` (the session's lines of the program's log) and
`input.jsonl`.

* **The session's own stores.** Pages are read as in normal reading, over a cache of the session's own (`_stores` in
  its folder, deleted when the mode ends: `Pipeline.measuring`, `Pipeline.measure_stores`); the normal cache is neither
  read nor written (`Pipeline.foreign_cache`: while measuring, a cache that is not the session's is never touched -
  every page is then read afresh and nothing behind the reader). The work behind the reader runs as in normal reading
  (`backlog.tracking_for`: the pages turned past caught under the same conditions, the same order of work, the same
  lines in the right pane), its backlog dropped as the mode begins and as it ends, so nothing of the normal stores
  goes into the session's nor the other way. A page shown again in the session comes as in normal reading - from the
  session's cache, from what the backlog or its job before read of it, its short lines reused from the session's own -
  and its analysis line says so (`cached`, `hits`, `lent`, `behind_did`). The series sheet and the book's marks are
  read and never written (`devmeasure.ReadOnly`: a change made to them while measuring lasts until the mode ends).
* **Behind the reader, in numbers.** The analysis log (measuring or not) has a `turned_past` line for each page job
  turned away from while at work: how it was caught (`caught`: `sealed` for good, `on_sight`, or false), the condition
  of a catch for good that failed first (`no_gate`, `soft`, `not_settled`, `not_confirmed`, `not_sealed`, `caps`, ...)
  and why it was not caught on sight (`sight_why`: `off`, `soft`, `taken_back`, `not_held`, `moment`, `caps`, ...), the
  ms on show by the turn since its job began and since its confirmation, how long the viewer held its frame from the
  moment it came to the capture and from what that is counted (`frame_held_ms`, `held_from`: `arrival`, `capture` or
  `job` - what a catch on sight is judged by, HELD_AT_LEAST_MS -), how long after its job's start it was last known on
  show (`held_ms`, counted as in the lines before 2026-11-29's second change, so that sessions before and after
  compare) and by how many looks it was still seen (`seen`), the ms from the last such look to the turn
  (`seen_to_turn_ms`), from its job's start to the viewer's next frame after it (`next_frame_ms`, with the viewer's
  frames counted), from the look that captured it to its job's start (`frame_ms`) and from the frame's arrival to that
  look (`arrival_ms`), its frame's mean detail, crispness and soft threshold; a
  `sight_check` line for each page caught on sight shown again (kept or thrown away, why - `same`, `sharper`,
  `differs`, `size`, ... -, the two frames' mean detail, the ms of work thrown away, the px a side of a page unit's box
  was allowed to lie apart, `box_slack` (`backlog.BOX_SLACK_PX`, 3: the check's alone, a lend asks the very same box);
  for `size` the two sizes, `size_then` and `size_now`; for `units` which condition of the match failed first,
  `unit_why` - `count`, `index`, `box`, `aspect`, `fingerprint` -, at which unit, `unit_at`, the units then and now,
  and over the units compared the largest box difference in px, `box_px`, aspect difference, `aspect_diff`, and
  fingerprint distance, `distance`, with the distance allowed, `within`; a page job's `lent` of `size` or `units` has
  the same in `lent_apart`; past the units, `box_px` when the boxes were not the very same, and for a picture kept how
  it was found the same, `same_by` - `pixels` where they were, `moved` where every box moved, `look` -, and by how many
  px what it read was moved onto the frame on show, `moved_px`; the parts of what a read depends on that differed,
  `sig_parts` - `settings`, `area`, `notes`, `areas`, `direction`, `layout`, `detector`, `ocr` -, the settings among
  them by name, `settings_apart`, and the largest change of a side of the capture area, `area_px`, whatever came of
  the check - the area apart only where it now leaves out more than the slack) and a `sight_let_go` line for each let
  go at the caps; and a `"type": "behind"` line for each step of the backlog, never among the pages on show.
  `tools/analysis_summary.py` prints them in a block apart (`analysis.behind_lines`): the pages turned past, caught for
  good, caught on sight and not caught (by why, and why not on sight), then of those caught on sight how many were
  checked (kept, thrown away by why), let go over the caps and never shown again, with the seconds of work thrown away;
  of those kept, how many with the boxes apart (the largest, the slack), how they were found the same and how far what
  was read was moved; the read's parts apart by part and setting and the capture area's changes; and the checks and
  lends refused for other page units by `unit_why`, with the largest differences.
* **The input record** (`input.jsonl`): which page the person asked for and when (ms), so that `tools/analysis_summary.py
  SESSION_FOLDER` can time each turn from the press to its first lettering and to its end (median, 90th percentile, the
  10 slowest with their page's facts). Its limits are not negotiable: keys are recorded only while the viewer's window
  or one of TASlation's is the foreground window, and only their kind (left, right, up, down, space, page up, page
  down, home, end, enter, escape, Insert, Delete; every other key "other", with nothing of which it was) - never a
  character, never while another program is in front; of the mouse, the presses on TASlation's lettering and side
  panes with their place and button, and the wheel's ticks over the viewer. They are seen through Windows' low-level
  hooks (`WH_KEYBOARD_LL`, `WH_MOUSE_LL`, `capture.turnkeys.Hooks`: the following of the turns' own where it runs,
  else the mode's own), on a thread of their own with a message loop, installed only while the viewer or TASlation is
  in front - Windows tells that thread of every change of the window in front (`EVENT_SYSTEM_FOREGROUND`): no timer -
  and removed otherwise; each event is looked at again against the window in front when it comes. Their cost: while
  installed, every key and mouse event of the desktop passes through a few microseconds of Python (the window in front
  looked at, the kind appended, `CallNextHookEx`), plus the wait for Python's interpreter lock where another thread
  holds it (handed over every 5 ms); nothing at all while they are not installed.
* **Never read again, never sent, never exported.** The program never reads the folder afterwards; the offline guard
  holds as ever; an export never includes it: a mangamod file is written from the stores alone (`packs.py`; tested in
  `tests/test_analysis_log.py`). The tools never open the
  kept pictures or texts: `tools/analysis_summary.py` reads `analysis.jsonl` and `input.jsonl` alone.
* Tools > Developer measuring > Open the folder, and Delete all sessions... (asked first; the session under way stays);
  `python tools/dev_measure.py list | delete NAME... | delete --all | open` does the same from a shell.
* `tools/standin_e2e.py --dev-measure` switches it on at the start with nothing asked (the stand-in's made-up pages
  only) and moves the session's folder into its `--out` folder. Its turns are posted to the stand-in, never typed, so
  the hooks see none of them and such a session has no turns to time (the summary says so).

## A setting in a settings dialog

The settings dialogs (`taslation/ui/dialogs/settings.py`: Format > Lettering settings..., View > Appearance...) take another part's setting in one line of `EXTRA_ROWS`:
`SettingRow(key, label, tip, section="window", choices=(), page=False)`, with *key* a field of `config.Settings`
(also in `taslation.toml.example`), *label* and *tip* in English with their 16 languages in
`taslation/locales/features/settings_dialog.py`, *section* "lettering" (Lettering settings) or "window" (Appearance, its frame labelled Dialogs: `SECTION_PART`),
*choices* `((value, label), ...)`
for a list instead of a checkbox, and *page* when a change must letter the page on show again. The row shows only
where `Settings` has the key, in its dialog alone (`PART_KEYS`); that dialog's Save writes it into taslation.toml when changed and sets it on the running program's settings at once
(`App._settings_saved`); the part reads `settings.<key>` whenever it acts. `tests/test_settings_rows.py` checks the
rows' languages.

## Other scripts

* `tools/make_sample_page.py` draws the synthetic test pages in `tests/fixtures/` (no real book is in the repository);
  `--layout edges` a page whose bubbles are cut by its four edges, for a case reproduced on the stand-in (`--pages`);
  `--layout pairs` bubbles joined in pairs, each drawn over the one before it (two tall narrow ones side by side, a
  narrow one over another's upper corner, over a side, over a foot; the lettering audit's layout 18 with its layers).
* `tools/fake_viewer.py` shows those pages in a window of its own, so the whole flow can be tried without a viewer.
* `tools/book_screens.py` draws a book's first five screens made up, as a browser-based reader shows them in a
  maximised window (the cover alone; a dark page beside a black one holding a plate; a colour spread with a column of
  squares; a grey page beside a black one holding a picture; a grey spread running off the window's foot, a bubble cut
  by the content's top), with glyphs of strokes or a font's made-up lines for lettering: shared by
  `tests/test_see_book_walk.py`, `tests/test_bookpage.py`, `tools/bookpage_eval.py` and the stand-in's scenario bw
  (`--out DIR` writes them as PNG); beside them a harder cover (`hard_cover`: a saturated picture, six pieces of
  large outlined lettering in several colours, a bubble) for `tests/test_page_budget.py`.
* `tools/page_area.py` prints what the page-area detector finds in a window, for tuning.
* `tools/room_eval.py` letters the regions of OpenMantra's pages (or of a book's dev snapshots, `--frames`) with
  canned English and counts, numbers only, the regions whose rooms or lettering run into each other's, fragments of
  one block of text read as several regions, and gold texts merged into one region or split over several; `--pictures`
  draws the worst cases and a sample of ordinary regions into a scratch folder, `--compare` the lettering sizes of two
  runs.
* `tools/size_ratio.py` measures where `render.typeset.SIZE_RATIOS` come from (`size_caps = "original"`: a region's
  cap is its original lettering's size times its script's ratio): the lettering audit's pages processed as the program
  does with the caps of before (`size_caps = "page"`), English (and with `--targets zh` the sample set's traditional
  Chinese) from the gold or made up, and for every lettered region its kind, its original lettering's size, the cap
  and size the page's median gave it, the size it fits at with no cap and the size each ratio's cap sets it at;
  `merge` gives per script the ratio the "p90 rule" proposes - the 90th percentile of the largest size a region fits
  at over its original, to 0.05, what `SIZE_RATIOS` are set by (lgc 1.5 and tc 1.7 from the runners' 904 pages on
  2026-11-29) - and the ratio that sets the lettering nearest where it was (mean steps on the ladder of sizes), and
  counts at each the regions more than a step larger or smaller than before, by kind. Numbers only, on the processor,
  refused beside a running TASlation. On GitHub's runners: a push to `ci/...` whose commit message holds `[sizes]`
  runs it in 16 shards
  and merges them (`.github/workflows/audit.yml`, jobs `sizes` and `sizes-merge`; `[audit]` runs the audit alone);
  by hand `python tools/size_ratio.py run --shard 0 --of 16 --out sizes-0.json`, then
  `python tools/size_ratio.py merge sizes-*.json --out merged.json --summary summary.md`.
* `tools/premises_eval.py` measures the effect of the series sheet on the translations (`tools/premises_eval_set.json`); `--long-sheet 200` measures the entries the premises block cuts, block alone against those entries after the bubbles.
* `tools/hint_eval.py` measures whether PLaMo 3 Translate follows a region's hint for the model, its kind or its room put in its PFML3 ``context`` block, on lines written for the test (in several wordings, ``bare`` being the one the app sends; against the prompt without a hint; seeds 1 to 3; the answers kept in a JSON file to go on from).
* `tools/prompt_replay.py` replays OpenMantra's pages through PLaMo's way of translating page by page, and counts
  for every request whether its prompt extends the last request's prompt and answer, and
  where and why it parts from it (the context block, a joined run, a pair changed or gone, the glossary, a cut, a
  request beside the page, a line asked again), with the tokens that then have to be computed again, numbers only.
  A stand-in model answers with the gold English (no server, about 30 s); `--answers live` asks PLaMo itself, served
  by the engine TASlation starts (on a free loopback port with a key of its own, stopped at the end; its record and log
  in the state folder, so give `TASLATION_STATE_DIR` a scratch one), and adds the server's own counters per reason -
  the prompt's tokens it computed and those it held, its prompt and answer times. `--warm` does after every page
  what the window does while the reader reads (`Pipeline.warm_soon`) and says whether the page requests' prompts
  are the very same with it and without it (their number and a digest of them in their order). `--ask-again K` asks
  the K-th line of every page again after it, as the region editor's Ask again does (`Pipeline.ask_again`: after the
  pairs the reading asked that line after, `PlamoTranslator.read_after` / `translate_again`), its requests counted as
  ``ask-again`` and the next page's first one as ``after ask-again`` where it would have extended the page's last one;
  with `--answers live` the server's ``computed_n`` of the two says what Ask again costs and what it costs the
  reading's next request (`python tools/prompt_replay.py --answers live --pages 8 --seed 1 --ask-again 1 --out
  FILE`, against the same run without `--ask-again`; the page requests' prompts stay the very same).
* `tools/make_icon.py` draws the window's icon with Pillow alone.
* `tools/demo_video.py` made a recording of a whole-book run (`docs/media/whole-book-demo.gif` by default; the README's
  recording until November 15, 2026): the real window, the real OCR and the real translator over OpenMantra pages in a
  stand-in viewer of its own, pictures of TASlation's own window only, a scratch state folder, no other window touched.
  From then to November 21, 2026 the README's recording, `docs/media/taslation-intro.gif`, was made with this tool's
  guard and scratch state by a longer script that is not in the repository; since then it is made by
  `tools/intro_video.py` (the next entry), the first time with version 0.9.0. Each of these recordings holds
  CC BY-NC 4.0 material. From version 0.9.4 to 1.0.1 the README showed a video instead (an attachment kept by GitHub)
  and the repository held no recording; since the one mode it holds the GIF `tools/intro_video.py` makes (the next
  entry). With the whole-book run gone (2026-11-22) this tool only says so and ends (exit code 2).
* `tools/intro_video.py` makes an introduction as a GIF (a dev tool, never part of a release). Until 2.0.0 the
  repository held it as `docs/media/taslation-intro.gif` and the README showed it; since 2.0.0 the README shows the
  video `tools/promo_video.py features` makes, by the address GitHub gave its upload, and the repository holds no
  recording. `record --out SCRATCH/intro.zip`
  is a run of `tools/standin_e2e.py` on a scenario of its own: the stand-in viewer on OpenMantra pages drawn sharp at
  once, the real program in English with its lettering over the stand-in and its two side panes, the translator the
  engine TASlation starts (`record` refuses to begin where the translation program or PLaMo's file is missing, so that
  the README's recording is never made with the canned translator), a scratch state; TASlation starts editing
  (`--editing`) and asks for the viewer (`--chooser`), the stand-in remembered in the
  scratch state as the viewer chosen before, so that the chooser comes over it with it preselected. It acts eight
  scenes - the viewer chooser answered through its own object, Reader mode checked, a page the stand-in turns by its
  own script filling in, the side panes, the right pane's foot, the list of languages opened and closed with no
  change, the pointer resting on a bubble past the hover delay (the original in its place; the Edit menu names it),
  Reader mode unchecked with a box clicked (selected), double-clicked (the region editor, closed again),
  dragged and dragged back and its number plate clicked (the place entry, given up) - with a pointer of its own (the
  see-through window is told where it is: the real pointer never moves) and clicks and drags posted to TASlation's own
  windows only; nothing is sent to the stand-in or to any other window. The stand-in goes on monitor 2
  (`--standin-monitor`) at the top left of its work area: the tool refuses to start where a window of another program
  lies on that place, and gives the take up as soon as one meets the stand-in's window while it runs (every shown
  top-level window, looked at with every frame and four times a second, no title read). Nothing takes the foreground
  from another program's window: the stand-in's browser opens without taking it (as in every stand-in run: below),
  what TASlation would take it with acts only while one of ours is in front, Windows' lock on foreground changes is
  asked for, and a take in which the foreground came to ours from another program's is given up. Its frames are
  copies of the screen in the stand-in's client area, each kept only when no other program's window lies over the
  stand-in and, outside where TASlation's own windows draw, it shows the stand-in's own frame of that moment (as the
  stand-in run's pane shot is checked); a frame that fails is never kept, and six in a row stop the run with the
  recording deleted. It says how long the screen was in use. A recording keeps no page text. `render FILE --out GIF`
  makes a 960x620 GIF of about 30 to 60 s - a title card, the numbered scenes with the tool's pointer drawn in, a
  closing card - where git ignores it or outside the repository (it is copied to `docs/media` by hand), refuses one
  over 5 MB (`--allow-large`), with `--fit` takes the first of a few settings (fewer frames where only the picture
  changes, fewer colours, fewer frames a second) that keeps it within the size of the GIF it replaces, and deletes the
  recording once the GIF is written; `render --sample` renders made-up frames. The recording and the GIF hold CC BY-NC
  4.0 material. Each card line and step names the sentences of docs/MANUAL.md it follows, or is marked as the tool's
  own words; `tests/test_intro_video.py` fails when one of those sentences no longer stands word for word, so change
  the line with the document. `record` acts a plan (`RecordPlan`: the scenes' program, the scenes that must be done,
  the stand-in's script, editing or Reader mode, the chooser or not, more facts for the recording); the README's GIF
  is `readme_plan`, and `tools/promo_video.py`'s recorders bring plans of their own to the same run, guard and checks.
* `tools/judge_order_check.py` reads pages with each region judged as soon as it is read and with all of a unit's
  regions read first (`pipeline.JUDGE_AT_READ`), with one pipeline and the book's sizes put back between the two, and
  compares every field of every region, the progress told and the book's sizes after, counts only: the repository's
  test pages, `--sets openmantra` and `gold` (the dev snapshots that hold `ocr_gold.json`), `--detect on,off`;
  `--flag slants` compares the slants measured as each region's turn comes with all of a unit's measured first
  (`pipeline.SLANTS_AS_READ`) the same way.
* `tools/cached_turn_profile.py` times, stage by stage, a page whose translations are cached, from the settled frame to
  the page drawn, on a stand-in viewer in memory.
* `tools/standin_e2e.py` checks the real program end to end on a browser-type stand-in viewer, in its one mode (the
  lettering laid over the stand-in's own window, TASlation's own window hidden)
  (`tools/standin_viewer/`: a local page the browser shows in an app window of its own, with a scratch profile; it
  fetches nothing and turns its pages by its own script: soft first, spreads, black frames, a spinner, a band whose
  cells say the page). The window chooses that window alone (the others are not listed, a guard stops the run when
  any other is chosen), reads and translates with the real OCR and the default model, served by the engine the window
  starts itself, as in a person's session (llama.cpp's server from the program's `engine` folder on a free loopback
  port with a key of its own, stopped as the window closes and by `llama_server.finish_all`; `--window-cache` and
  `--translator-device` set those settings, `--set NAME=VALUE` any other of the window's for the run - the report's
  `settings_set` says which, e.g. `--set wake_gpu=off` -; the report's `server_started`: what the server got, its
  start, why the GPU could not be used if it could not, and whether every server the run started was stopped - the
  runners' summary fails a run where one was left). `--canned` puts a made-up answerer in its place
  (`tools/canned_engine.py`: a canned llama-server answering "Line N." after a set time, and an engine the program
  uses as its own), and so does a computer without the translation program or PLaMo's file; the report's
  `translator` says which and why. The tool writes numbers (the sharp frame to the first request, the first lettered
  bubble and the finished page; the requests sent for nothing, for frames that changed, with what they cost; the
  lines sent to the translator as they were read (`streamed_lines`: those sent early, those that stood and those
  taken back - a unit's first line among them - and why, the requests so thrown away, counted apart from those sent
  for nothing, how long a taken-back lettering stayed on show, and that nothing of one was in a page's lines or on
  show at its result: the runners' summary fails a run on that; `units_taken_back`: each unit that took a run back,
  its counts, why, what became of the regions of the first run taken back once the unit was read (`taken_back_as`)
  and the page jobs of its requests; `lines_held`, `held_ms`: the lines held back by a candidate
  not read yet or by the order foreseen, and how long after the rule before 2026-11-22 would have sent them;
  `order_ms`: what foreseeing a unit's order cost it, on the reading's thread); where each page job's time went
  (`stage_split`: among its stages the time between a spread's two units' translations and what the worker did in
  it - the wait for the unit read beside, `between_beside_wait`, the store, the order, the rest -, the model's idle
  time between the job's requests, `requests_idle`, and the slants the worker measured, `slants`, those before the
  first request apart; with `TASLATION_STAGE_TIMELINE` set each job's spans, the readers' reads with their device,
  and its requests, in ms from the job's start: times and labels only); the page jobs cancelled
  past their page
  (`jobs_cancelled_past_their_page`: the cancel after the result, the job's end after the cancel); jobs kept
  from a frame that was not the sharp one; jobs cancelled per scenario; stale pages; where the OCR ran; which capture
  gave the stand-in's frames, Windows.Graphics.Capture or PrintWindow where it gave none (`capture_route`); the pages the
  cache held as they were stored at another window size only, met right after a change of size or on a turn back, with
  the page units the cache gave and did not and the requests sent for them, a page alone and a page of a spread told
  apart; each page unit looked for in the cache, with the frame's size, the capture area and the distance of the page
  found and of the nearest one, and the capture areas in force; each look for a page the cache did not hold as found,
  as it reads at other sizes, with the readings it went through, their time and what they found; how long after a turn
  the page before stayed on the page area, and its lettering; how long lettering showed on a soft picture of the page, and how far the boxes of a page read from
  a soft frame lie from those its sharp frame gives, in pixels; for the pages the cache held, drawn soft first or sharp
  at once, when their lettering came after the turn, when the lettering read from the sharp frame did, and how often
  and how long lettering left the page and came back; each frame the window judged soft or sharp, by the page's own
  sharp picture and by the viewer's pictures of all pages, against what the stand-in drew, `soft_looks`) and pictures of TASlation's own window to the `--out`
  folder (one of them 3 s after each change of the stand-in's size, its page at the new size; there too
  `stacks.txt` when a request to the translator stays under way 20 s without going out, or 60 s at all, or the Tk
  thread is silent 20 s - each thread's stack, its files, lines and functions only, with what the server answers just
  then to /health -, the report's `no_answer` (each line of the rule for a request without an
  answer and of the backlog's pause for it, a silence with what the server answered just then), the report's
  `frame_stalls` (a sharp page the stand-in kept 6 s that none of the window's frames showed while it went on taking
  them: what covered the stand-in by program file name, the window's capture session, the first frame of a session of
  the tool's own, the seconds since anyone's input), `server_priority` (the server TASlation started lowered for the
  backlog's work and set back, how many of the backlog's requests were computed low, and every other request
  computed while it was low - a failure in `.github/gpu-checks/summarise.py`) and `input_spells` (when the computer
  got input from anyone: a run
  with a person at the machine, whose windows may cover the stand-in, is told apart), the app's log in `app_log/` when
  the run had a stop, a stall or a request without an answer (unless it holds Japanese script), `--cover
  SEGMENT:AT:FOR` laying a window of the tool's own over the stand-in on purpose (the stand-in, a browser, stops
  drawing under it, as under any window that hides it wholly), `--standin-draws-covered` keeping it drawing under
  any window (a run that does not depend on the windows of a person at the machine), and the translation program's
  own log `engine.log` (copied out of the scratch state before it is deleted; at llama-server's default level, pinned:
  its start, its settings and its counts, no prompt and no answer in it),
  each with the part of the frame the page view draws against the page the stand-in drew there (rows of the browser's
  title bar and of the band drawn, the ground round the page) and the reading's page units in the capture area and
  outside it, with their fingerprints' distance; no key or click is sent, the state folder is a scratch one, and the
  profile, the state and the model it loaded are gone at the end. Scenarios by `--scenario` (all by default: c, a,
  b, d, e, x and f2): c, the turns while the model loads; a, slow reading; b, fast flipping; d, black flashes and
  spinners; e, turning back to cached pages; x, a request cancelled in flight at the translator (pages of one or two
  lines of text, by the annotation's counts, drawn soft for `--cancel-soft-ms` at half resolution, so that the window
  reads the soft frame and asks on it before the sharp one comes; needs the dataset); f2, the narrow window; f3, never
  in all, a's slow reading in that narrow window (nine screens of one page where f2 has two; after f2 when both are
  asked, else the stand-in made narrow first); s, never in all and refused with `--standin-profile`, the page pressed
  and slid along with the pointer, as a viewer that moves the whole page with a drag does (the stand-in's steps `rN`
  and `lN` slide it to the right or left edge over N ms, `rN-D` only D CSS px; `o` lets go: at the edge the next or
  the previous screen, else the page snaps back; `oN` draws that answer N ms after the release, the page left as it
  was held meanwhile; each frame of a slide has its cells say "slide"): to the edge and let go, 150 px and let go -
  the page snapped back 400 ms after the release, as a viewer on a busy computer answers it (the job of the page on
  show must go on: `live.RELEASE_ANSWER_MS`) -, to the other edge, and a slow slide held long. The tool's own pointer and button follow
  each slide (`SeeWatch._follow_slides`: the window reads them, the real ones never move), and on the hold of the
  slide to the left the press is moved over the left pane's Show translation row and let go there (posted to TASlation's
  own pane). The report's `see_through.slides` gives per slide the panes' hidden spells from the press and why, the
  panes' draws while pressed, the patches of slide frames shown after the release and the plate's probe (nothing may
  fire, nothing stay stuck), and the jobs, requests and pictures made of slide frames (none should be). The
  scenarios of TASlation's own window went with it in 2.0.0 (r and t
  with t2, its full screen in the two roles; o, over the book; z, its text size at 150 %; f, its dark theme). And k, never in all: on pages no scenario before turned to, `--k-turns` pages (20) flipped past at 0.5,
  1 and 2 s a page (k5, k1, k2; `k` is the three, each once the backlog of the one before has nothing left; k3, 3 s
  a page, only by its name), then a
  jump back to the first of them and `--k-read` of them read at `--k-read-ms` a page (8 s); the tool tells, per pace,
  how long each page flipped past had its sharp frame on show and whether the backlog caught it, how each page read
  back began (wholly from the cache, from what the backlog had read, or read again on show and why: another size, not
  caught, a soft gate, its entry still a frame), its first lettered bubble, what a turn to the page being worked on
  waited for the worker, how long the backlog held each frame and the most it held, its steps and their requests,
  the backlog's first step after a page job that showed its page (from the page shown and from the job's end) and
  how long each such job went on after showing its page; and for the run (`told`) the screens left told at work at
  the end (`left_working`: none should be) and how often a stage told done was told at work again.
  `--k-soft off` draws every page sharp at once, `--k-narrow` places the stand-in at the narrow size first (single
  pages), `--k-backlog off` catches nothing (the baseline of
  the same turns), `--k-stay-ms` keeps the last page
  flipped to that long (a page read afresh on show while the pages turned past wait); `--ocr-runs-on` and
  `--translator-device` set those settings (`CUDA_VISIBLE_DEVICES=-1 --ocr-runs-on cpu --translator-device cpu` is a
  computer without a GPU). The report gives the event pump's times (`poll_events_ms`). `--wait-done CAP_S` keeps each
  scenario's meaning on a slower computer (GitHub's
  runners): each rest of a, d, e, x, f2 and f3, the one at a scenario's end too, is held until the page on
  show is finished, or the window rests with it unfinished, or CAP_S have passed (the stand-in waits at an `hN` step
  of its script until the tool's word), and x's soft frames stay on show until the window has asked on them (15 s and
  CAP_S at most); the report keeps the holds and their reasons (`waits`). Without it the script and the stand-in's
  control file are the same as ever. `--wait-refined CAP_S` (with `--wait-done`) holds a finished page's rest on, on
  a computer that inpaints after the page (CUDA hidden, LaMa installed), until the page on show owes no inpainting
  (every region refined or given up, or the window done with it), CAP_S at most from the page finished (`waits`:
  `refine_why`, `refine_ms`, the regions owed at the finish and at the release); scenario rt (by its name only, with
  `--wait-done`) turns on while the model runs on a region of the screen (2 s into the run), rests on the next screen
  until it is finished and turns back, resting until the first owes nothing. Every run keeps what the see-through
  window drew (`run.see_through.lettering`): each time a region's lettering was taken off a screen still on show and
  put back, its cause and how long the Japanese showed (`standin_seethrough.lettering_gaps`: the lettering switched off
  or the patch under the pointer, the watch's own doing, a hide, a swap of the inpainting, drafts over a page
  finished, a region taken off while filling in, another frame of the screen read; `not_back` where it was not put
  back before the turn), and the pass's steps on show. `--see-swaps` copies the screen every 33 ms for 1.5 s round the
  regions of each swap (with the layered window, CAPTUREBLT) and judges each copy by the old and new patches it shows
  and the viewer's own picture under them (`swaps[].series`: copies with the lettering whole, those taken while the
  tool's pointer left a patch out told apart, the new lettering's first copy, the least shown, the most Japanese,
  the lettering's core before and after); a hold of `--wait-refined` looks at the window's page only once its result
  for the screen came (its finished picture comes first); the first four swaps keep their copies in shots/ (sample
  pages: scratch only). A turn's rest ends at the next turn or where the tool changed the window for the next
  scenario (the stand-in's size: the report's `driver_acts`), whichever comes first, and the page at rest is what the
  window showed then; a job cancelled as the window took its page at a new size of the stand-in is not one cancelled
  with its page on show (`resized_away`). The
  tool does not start while another TASlation runs on the computer - a person's own window (`pythonw.exe -m taslation
  gui`), or another run of it, of `intro_video.py` or `promo_video.py` recording, or of `screens_read.py`,
  `still_frames.py`, `cpt_gpu_bench.py`, `gpu_room_bench.py` or `behind_replay.py`: one line
  and exit code 3, nothing started (`standin_viewer.refuse_beside_running`; those tools do the same) -, unless told to
  with `--beside-a-running-one`. The tool never changes the foreground (but between its own windows with `--start-behind` and `--chooser`: below). The
  stand-in's browser opens without taking it either: started minimised and not activated (STARTUPINFO, which Chrome
  does not take for its first window), with Windows' lock on foreground changes set while its window comes
  (`standin_viewer.lock_foreground`: a change is possible only once the person has given no input for a while, and
  then the tool may set the lock; it is lifted as the window is shown, at the close, or by any key or click of the
  person's), its window then shown without activation; should it take the foreground all the same, it is minimised
  and shown again without activation (Windows hands the foreground to the window behind). A window that does not
  come within 20 s (on the runners, now and then) is waited for on, up to 45 s, while the browser still gets on (a
  process or a window more or less in the last 10 s); then the browser is closed and started once more on a profile
  of its own, waited for 45 s, before the run gives up. The report's `browser_start` says what came
  (`took_the_foreground`, where, whether the lock was taken; `window_s`, the seconds from the browser's start to its
  window, `own_window_s` to its first window titled or not, the processes then and a `timeline` of their changes;
  `no_window`: what was there when it did not come - processes, its own windows' classes and titles, its log's
  severities and last error lines, the token and the home folder left out; `started_again`: why, after how long,
  and the first start's facts; `program`: the browser's version folders and an update pending), and a job's summary
  says it in a line (a window later than 10 s, or a second start, among the speed notes). A run thus starts with
  the person's window in front: whatever needs the stand-in in front gets it where TASlation gives the viewer the
  foreground (a region editor's closing) or by the tool's guarded steps below. The run's end waits for a scene the
  see-through watch is acting (`SeeWatch.acting`: the pointer on a bubble, editing's clicks and drags, a text area being added), so that
  its measures are not cut.
  `--scale 1.5` draws the stand-in as on a display
  of that scale (the browser's `--force-device-scale-factor`) and sets TASlation's text size (its dialogs') to it; no system setting
  changes. OpenMantra pages from the datasets folder, or `--synthetic`. The window runs with the app's defaults, so on
  a computer with a CUDA GPU and both page models installed it loads the layout model as well as LaMa (since 0.2.0):
  its times are not comparable with runs of earlier versions there.
  `--soft-first off` makes the stand-in draw every turn sharp at once and nothing after it, so that no wait of the
  viewer's is in what is timed: the published timing figures (the README's and the installation guide's table of a
  screen's time and the first bubble) are measured with it, `--scenario a,f2 --wait-done 120` on a quiet computer
  (screens of two pages from a, of one page from f2; `a,f2,f3` adds f3's nine), from the report's `timing`: per screen of one page and of
  two, over the turns rested on to a page the cache did not hold, the first lettered bubble and the finished page from
  the turn and from the sharp picture's draw (the same in this mode), the first request, and the way from the turn to
  the finishing job's start (the window's first capture, its first capture of the sharp picture, from there to the
  job, the job's wait for its worker). The window starts in a process of its own on a scratch state and a browser
  window it has never seen, and what it learns of a viewer that draws soft first is held for that window in memory
  only; `timing` says that the stand-in drew nothing soft and how often the window learnt it all the same (never, or
  the figures are not sharp mode's). x needs soft frames: it is left out of all and refused by name. The correctness
  runs, here and on the runners (`.github/gpu-checks`), keep the default, `on`.
  `--standin-slider 1` gives the stand-in a page slider under its page (`slider=1` in its page's query; off by default,
  so the scenarios and their figures stay as they were; `2` also draws the pages as the knob moves): a bar with a
  round knob, the first page at its right end, as a web reader's slider takes the pointer - the canvas listens to
  `pointerdown`, `pointermove` (its coalesced events counted), `pointerup`, `pointercancel` and `lostpointercapture`,
  and to the DOM's `click`; a press on the knob or the bar takes the pointer (`setPointerCapture`), the release goes
  to the page at the knob's place (a press on the bar without a move jumps there), a cancel or a lost capture goes
  back to the page it came from. Its log says each jump (`ev=jump`: from, to, by drag or click, the moves), every
  press elsewhere and every click. The page area leaves the bar out (`fingerprint.page_box`: background lies between
  it and the page) and the reading finds no page unit in it.
  `--standin-profile dark|light` has the stand-in behave as one of two kinds of web viewer, read from the owner's
  screen recordings of two real ones (30 fps, 1920 x 1080); only the behaviour is copied, never the look: no name,
  mark, colour or text of theirs, the sample pages only. Off by default, so every scenario and its figures stay as
  they were. In both the band stands for the browser's own tabs and address bar and is drawn only while the window
  does not fill the screen; under it the viewer's area, the page fitted to its height, a spread centred on the ground
  (1918 x 946 in a window: the spread about 1332 wide, about 294 of ground each side; the browser's full screen
  1920 x 1080: about 1524 and 198), the cover and a last page alone and centred; a turn drawn at once (no slide, no
  fade; the soft first only with `--soft-first on`, off by default with a profile); bars that lie OVER the page (it
  is neither moved nor resized) and fade in and out over 0.2 s; a slider in the bottom bar, right to left, that takes
  a drag of the knob and a click on the bar. The browser's own full-screen notice is not drawn (it comes by itself
  in a real browser): a scenario in the full screen has to expect it.
  `dark`: black ground; a white top bar of 94 px (a back mark, a mark in the middle, three controls; a title and a
  button under them) and a white bottom bar of 56 px (the slider's line with a knob and a few dots, "page/pages,
  percent" under it); white tabs with an arrow at the very left and right edges, 32 x 70, shown on a pointer move and
  gone 3 s later, apart from the bars, none for back on the first screen; a jump by the slider draws the viewer's
  area black with a small spinner for 0.5 to 1.1 s (as measured: 1.03, 0.73, 1.10, 0.53 s), the bars staying over it,
  and once in four jumps (seeded; seen once) one page of the spread first and the other 2 s later, its half black; a
  resize (the full screen in or out) the same black for 0.4 to 0.5 s. The bars come while the pointer is in the top
  bar's band or the bottom bar's (`bars=edge`) and go a second after it leaves - the owner's recollection ("probably"),
  not measured; a key turn hides them (seen once). Turns: the arrow keys, the side arrows, and a click anywhere on the
  ground beside the page (left of it the next page, right of it back; full height, but the bars while shown), as far
  as the owner remembers.
  `light`: white ground; see-through grey bars of 40 px (small marks and the title in the top one; a zoom figure and
  two zoom marks, the slider in the middle and "page/pages" beside it in the bottom one), shown on any pointer move
  and gone 3 s after the last (`bars=move`); round dark arrows of 30 px set 180 px in from the viewer's edges, shown
  always while the page can be turned that way; no black at a jump or a resize; a jump draws the target washed out
  and soft for 0.2 s, then sharp (`preview=1`; the 1.7 s picture seen once is not built). The second recording was a
  novel: no page geometry is taken from it, so the geometry is the first one's.
  Every part has its own name, given by `--standin-option NAME=VALUE` (again for more; `profile=` and the same names
  in the page's query): `ground` black|white, `cover` 1|0, `bars` none|edge|click|move, `bar_top`, `bar_bottom` (px),
  `bar_style` solid|glass, `bar_fade_ms`, `bar_hide_ms` (empty: edge 1000, move 3000), `bar_key_hide`, `arrows`
  none|edge|inset, `arrow_show` move|always, `arrow_hide_ms`, `arrow_inset` (px), `page_clicks` (a click on the page's
  left or right third turns it), `ground_clicks`, `jump` plain|spinner, `jump_ms` (A-B), `jump_half` (a share),
  `half_ms`, `preview` 1|0, `preview_ms`, `resize` plain|spinner, `resize_ms` (A-B), `focus_black` (the black of the
  focus, off with a profile), `counter` percent|pages. Not known, so an option with a default chosen here: whether a
  click ON the page turns it (`page_clicks`: off for dark, on for light), the clicks on the ground in light (off),
  whether a key hides light's bars (no), how long the bars and the arrows stay (above), whether the arrows fade (they
  do not), the arrows' inset in light (180 px, from the novel's recording: to be checked on a manga). The page says
  each event with its time: `turn` with its cause (`by=key|arrow|ground|page|script`) and a click's place, `key`,
  `bars`/`bars_done`, `arrows`, `spinner` (`why=jump|resize`), `preview`, `draw` (`kind=half|preview`, both coded
  soft for the e2e tool's decoder; the black with the spinner decodes as `spinner`, or black in the full screen),
  `size` (`full=`, `band=`), `pointer` and `click`, and its own frame times: `anim` as a bar fade or a spinner ends
  (its frames, and the median, p90 and longest gap between them) and `painted` after every turn's draw, also
  without a profile (until the frame after the one that showed it). Its script has `vN` (the bars for N ms) and `a` (the side arrows),
  and its n and p hide the bars as a key does. Scenario q (by its name only) is written for a profile: turns, two
  jumps, the bars at rest and just after a turn, the arrows.
  `tools/standin_selfcheck.py --out SCRATCH` drives the stand-in alone, no TASlation, in a headless browser (no
  window on the screen, no input of the system's: the browser's debugging protocol on a loopback port gives the
  page trusted pointer and key events, sets its window to 1918 x (946 + band) and its full screen to 1920 x 1080, and
  takes its pictures): in each profile, and then with a few parts switched, a turn by key, by the side arrow and by a
  click on the ground or the page, the bars in and out, a drag of the knob and a click on the bar (the spinner, the
  washed-out picture), the full screen and back. It prints the page's log and PASS or FAIL for each check, with what
  the e2e tool's decoder reads in each picture (into SCRATCH/shots: the sample pages, scratch only).
  The window is in its one mode, see-through (the lettering laid over the viewer's own window by a click-through
  window of TASlation's, `capture/seethrough.py`; `--see-indicators off` with the indicators' pane switched off,
  `Settings.see_through_indicators`; the option `--see-through` of 1.0.1 went with the setting), and
  `tools/standin_seethrough.py` watches it from the tool's own thread, nothing sent to any window: the time from the
  stand-in's change of screen (its spinner, its washed-out picture or its draw) to the see-through window showing none
  of the old page's patches, from its own notes; which window `WindowFromPoint` gives on the patches shown, on the
  page and on the ground (always the stand-in's); who was in front, and each change, with the activations of
  TASlation's own windows from before its window is made (a CBT hook of the tool's Tk thread that refuses none: the
  window starts with a decoy as Tk's first window, `ui.seethrough.quiet_start`, so 0 is expected) and how its main
  window was on the screen once a second (`hidden_window`: it is never on the screen - its handle
  read with `capture.seethrough.window_facts`, "off" when it lies on no monitor, at alpha 0, an application's window
  with its taskbar button (no tool window, owned by none) titled "TASlation" and not minimised, "not shown" before Tk
  first shows it; once shown it stays shown in Windows' sense, since Tk's dialogs need a master in its normal state -
  every look "off" (or "not shown") is expected, with what `keep_hidden` put back, how often the foreground went
  back to the viewer (and how often a dialog's closing gave it back at once, `closing_gave_back`), the log of the
  foreground's counts and newest lines (`foreground`, `foreground_lines`: kinds only, a line to a window of TASlation's
  ending in what it did just before; `foreground_notes` the changes the hook brought, `foreground_polled` those first
  seen at a tick; `guarded`: how often the guard of the keys gave the foreground back, by what was in front, and
  `woke`: how often a press on the lettering or a pane made the viewer the foreground window), what the window being
  in front gave instead (`front`: a dialog brought up, the chooser, the
  taskbar button's menu at the pointer, the viewer - after a click on its taskbar button, which only the owner's own click makes),
  how many dialogs of the process were on a monitor at each look, and when the viewer chooser and the banner's
  dialog came and went). The tools choose the stand-in with `App(settings, window_query=browser.token, ...)`, as
  `gui --window` does: a viewer named that way brings no viewer chooser (the dialog the person chooses the viewer in
  at every start), so no dialog of TASlation's takes the foreground in a tool's run (but with `--chooser`: below).
  `--no-viewer-s S` gives the
  window no viewer to find for its first S seconds (the window looks for the stand-in named every 2 s and chooses it
  once it is listed: `run.no_viewer`; no chooser comes meanwhile), and `--book-asked` starts it with a name that names no book, so that Auto's first page
  asks it in the start dialog, which the driver answers 1.5 s after it is on the screen through the dialog's own
  object (`run.book_asked`: whether it was on a monitor, topmost, and whether it had the foreground).
  `--start-behind MODE` has the stand-in out of sight before the window is made, as a viewer behind the reader's
  other windows is when TASlation starts: covered by a plain window of a process of its own (`tools/standin_cover.py`,
  another program's to the window, which tells its own windows by the process) over all of it (`cover`), its left
  half (`part`), its monitor's work area (`max`, as a maximised window), or over all of it and in front (`front`: the
  foreground taken from the stand-in only), or minimised (`minimised`); `--behind-before-s S` so long first.
  `--behind-s S` after the window chose it, it is back in sight (`--behind-end close`: the cover goes; `raise`: the
  stand-in put over the cover and given the foreground as a click on it does, only while the stand-in, the cover or
  TASlation is in front - over a window the person uses meanwhile nothing is raised, the cover only goes). Scenario
  `h` (by its name only) is two turns once it is back. `--chooser` names no viewer: the viewer chooser comes and the
  driver answers it through its own object, first giving it the foreground (only while the stand-in or the cover is
  in front). Scenario `fg` (by its name only) is the start and one turn, then 20 s with nothing done, for where the
  keys are (`run.keys`, `keys_report`): from KEYS_GRACE_MS after the start (the chooser answered, or the window
  ready) and after each turn's first frame until the next, the windows that were in front (looked at every 10 ms)
  and the longest spell of the stand-in in front without its page having the keys (the stand-in's page says so by
  itself every KEYS_LOOK_MS, `keys on=`: nothing is pressed for it); a moment is ok when only the stand-in, a dialog
  or a menu of TASlation's - or anything while a dialog of TASlation's is on the screen - was in front and the page
  never without its keys for KEYS_LAG_MS. A window of another process in front ("other") is described with its
  moment and in the verdict's line (`other_windows`, `standin_seethrough.describe_front`: its class, visible or not,
  its size, its program's file name and whose - the engine TASlation started, another process of the run's, the
  stand-in's browser or a foreign program -, the title only of a process the run started). `--standin-bars-held MS`
  has a stand-in with a profile come with its bars up for MS ms (with `--standin-option bar_key_hide=0` its turns
  leave them up). The side panes are looked at every 0.25 s (wanted,
  shown, visible, topmost, above the stand-in; their ground and the room beside the page; the lettering; the windows
  over the viewer; who is in front) and `run.behind` keeps them as they changed, with the time from back in sight to
  both panes on the screen (`panes_back_ms`). These are the only times the tool moves the foreground, between its own
  windows. `--see-edit`
  keeps the book's role as editing, the program's default (every other run sets Reader mode), so that the left
  pane's Reader mode is off from the start (`ui/see_edit.py`: the overlay takes the mouse over the whole client area,
  the viewer the keys alone), and from some 14 s in measures it in place of the patch under the pointer (`edit`:
  messages POSTED to TASlation's own windows, no input of the system's, its look at the physical button left out for
  them): on a region of the page on show, whether the window takes the mouse, which window `WindowFromPoint` gives
  on the box, beside every box and at the client area's bottom corner (the see-through window each time) and just
  above the client area (the stand-in's frame), the pointer on it (outlined; after the hover delay its patches give
  way to the original, the others stay; the window knows the bubble the Edit menu's first three entries name), a click (`select`: the ms until the
  region is chosen, in the window and in the marks, and no editor comes), a double click - two clicks posted at once,
  past the system's double-click time after the first - (the ms until the region editor is on the screen, beside the
  box or over it, on the box's monitor,
  whether it took the keys and holds that region; a WM_CLOSE posted to it, and the ms until the stand-in is in front
  again), a drag of the box by 24 x 12 px (handed over as a move, outlined at its new place meanwhile, the ms until
  the page's marks have it there, the fewest patches shown meanwhile) and one of its bottom right corner (a resize);
  then a click on the number plate of the last region of the page's first unit (handed over as a "plate", the ms until the
  place entry shows and has the keys), "1" and Enter posted to the entry's own window (the ms until it is gone and the
  stand-in is in front again, the job and its end; whether the region is first now, the others in their order, the
  history's newest change an "order", the marks with its box first), a click on the empty ground (a "ground": no
  editor, no change, nothing chosen after it) and a rectangle drawn there (a "draw": a region of the reader's at the
  rectangle, and the others still in the order typed); last, that region chosen by a click and the Delete key's
  WM_HOTKEY POSTED to the lettering's own window (`delete`: the ms until the key is TASlation's, until the region is
  dropped, the change in the history, and until the key is let go of after); then, with another program in front - a
  small window of the tool's own over a fifth of the stand-in (`tools/standin_cover.py --part 0.2`, its word "front"
  made the foreground window only while the stand-in has it) -, a press and its release POSTED to the lettering's
  window on a box and on the empty ground (`wake`: per spot whether the other program was in front, the ms until the
  stand-in is the window in front, whether the press was handed over and as what - the one on the ground as nothing -,
  the layer's "woke" notes, and whether the stand-in's page had the keys after it). Meanwhile what the stand-in's page said of the pointer (`standin_said_meanwhile`: bars,
  presses, clicks - none expected, the whole client area being the overlay's - and its turns). In every run the
  right pane's foot rows are looked at once a second (`panes.foot`: their tops in the client area, one per frame
  size, `constant`). `--editing` keeps the role as editing as `--see-edit` does, but does nothing on the page (the
  patch under the pointer measured as in Reader mode): for timing runs of editing against Reader mode (the report's
  `role_kept`). With `--see-edit` or `--see-add` the measure is on the first page done and the first scenario is
  released only once it is over (`SeeWatch.scene_pending`), so best with scenario `g`; `--see-edit` runs on the
  runners only (the group g-see-edit), its region editor taking the keys from whatever window is in front.
  In every run the page on show's lettered regions whose patch did not show are counted once a second
  (`run.see_through.unshown`, from `ui.seethrough.unshown_tick`; not by a look the window made before the page's
  newest patches reached it, `SeeThrough.presented`): per page the looks, the regions' boxes, the kinds
  summed over the looks - "no match" (the frame on show is not the page read: its distance over the limit), "bars" (a
  bar of the viewer's over it or by it), "covered", "no patch", ... -, those of the last look with the page's distance
  against the limit and the rows of the bars; "hover" and "original" are the pointer's and the editor's doing,
  `pages_with_unmeant` counts the pages where any other kind was seen (must be 0). `--pages A.png,B.png` shows
  made-up pages of the developer's instead (`tools/make_sample_page.py --layout edges`: bubbles cut by the page's
  four edges, their text 5 px from it), and `--standin-option band_line_ms=700` (a profile's) has the band's line
  just over the page drawn in another shade every 700 ms, the page as it is. With `--standin-profile dark` and
  scenario `f2` on the edge pages, the bubble touching the page's top was "differs:top" on 4 pages when each patch
  was compared by its own margin, and every region shown after.
  `--see-add` measures adding text areas in place of both (`add`; editing with `--see-edit`, Reader mode without; best with
  scenario `g`, one page held long): once a page is done and on show, the Insert key
  (its WM_HOTKEY POSTED to the lettering's own window: no key of the system's is pressed) - and in a window from before
  the menus' groups the left pane's add row first; Edit > Add a place to translate the tool does not open, a menu running
  modal -,
  each followed by a rectangle dragged on the page's empty space - the ms until the row (where there is one) shows
  pressed and the whole page takes the mouse,
  which window `WindowFromPoint` gives there, the drag handed over as an "add", the ms until the page has a region of
  the reader's there, and in Reader mode until every click is the viewer's again -, then each way of giving it up (the
  row again where there is one, the key again, a right click); meanwhile who is in front every 50 ms against whether the key is held
  (read only: the tool moves no foreground) and the hot key's registrations, releases, failures and presses
  (`SeeThrough.counts`);
  each time the
  bars went from a page read under
  them, the pages carried over to the frame without them and the bubbles left out (`carries`: those cut by a bar,
  read and asked for again); the stand-in's frames a second
  while its bars fade or its spinner turns; the process's CPU at rest and while following; what the run
  cost (`cost`: the working set, the CPU of the stand-in's processes together - its sandboxed ones too, read with
  `NtQuerySystemInformation` -, the GPU memory of this process and of the stand-in's from Windows' own counter, and
  PyTorch's peak); the stand-in's own frame times (`viewer_frames`: its `anim` and `painted` lines, and each change's
  draw to the first frame captured after it); the Tk thread's steps (`tk_steps`: see-through mode's tick, the
  patches handed over - `seethrough.make_patches` itself runs on the patch thread, `ui.seethrough.Patcher`, and is
  timed in `pipeline` as `make_patches_ms` -, the panes' rows, sizes and pictures, the hidden window's redisplay and its canvas' picture, which
  draw nothing on the screen - each call's ms, and the per cent of a processor each took at rest, while a job
  ran and while following); each change of screen's first patches and whole page over the viewer (`on_screen`); and, from the
  see-through window's notes, why it hid what it showed and the page's distance it decided by at each new frame
  (`distances`: those of the frames shown and the nearest of the frames hidden; `seethrough.PAGE_TOL` lies between
  them). The side panes (`taslation/panes.py`, at the capture area's two outer edges or nearer the page, 300 px at
  the most from the widest page seen at the frame's size) are watched once a second (`panes`): shown or hidden with
  a single page or a spread, the most px each shared with the page box (0 expected), their gaps to it (`gaps_px`:
  beside a single page after a spread as far as the spread left them), their px to their edge of the area (8 at
  100 % where the page leaves that near enough), their columns in the client (the same with a single page and a
  spread once a spread was seen; one move at the first spread after a single page) and their sizes, and which
  window `WindowFromPoint` gives on the right pane (the stand-in: click-through), on a control of the left one (the
  pane) and between two of its rows (the stand-in); some 8 s in,
  the left pane's Show translation switch is clicked twice by a press and a release POSTED to the pane's own window
  (no input of the system's: the lettering off and on again), with the time until it changed and the window in front
  looked at every 5 ms meanwhile (the stand-in throughout). The see-through window's reading of the pointer is the
  tool's for the whole run (`capture.seethrough.cursor_pos` put in its place: none, so the real pointer, wherever it
  rests, changes nothing; the tool never moves it); some 14 s in, it is put on a patch shown and off it again five
  times (`hover`: the ms until the patch is gone - once the pointer has rested `hover_delay_ms` on it, `delay_ms` -
  and until it is back, the other patches staying, the ms until the window knows the bubble the Edit menu's entries
  name (``bubble_block_ms``, the name of 2.8.x's measure, when the right pane showed the bubble), and whether it stays
  known once the pointer has left the patch) and then at the edge of a patch with no other one near that
  side (4 px off hides it, 10 px off keeps it hidden, 12 px off shows it again, 5 px off keeps it shown, 4 px off
  hides it again, at 100 %; each point held 0.3 s and the delay). `--see-pane-shot` keeps one copy of the
  stand-in's place on the screen the first time both panes show with a spread whose page is done and the copy shows
  nothing of another program's (outside where TASlation's windows draw it must be the viewer's own frame: a
  notification lies in a band of the window order that `cover_rects` does not walk; else put off to a later look,
  `shot_put_off`, or, where those pixels lie in the bottom third only, cut 32 px above them with both panes whole and
  the rest looked at again pixel by pixel but for an 8 px rim, `shot_rows_cut`) (SCRATCH/shots: a sample page, delete it after). `--see-truth` adds copies of the
  stand-in's place on the screen every 33 ms, in memory, checked for patches
  of another page than the one the copy shows (an old patch counts when its lettering's ink is on the screen and not
  in the viewer's own frame of that moment) and for how the page's own patches lie (0 px off at 100 %); two of them,
  of a page lettered in full, go into SCRATCH/shots (the sample pages: delete them after). `--standin-size WxH` gives
  the stand-in's window another size (1904x1024 for a 1920 x 1080 screen) and `--standin-full-screen` starts it in
  the browser's own full screen (the reader's area then the whole frame). `--standin-monitor N` starts the stand-in
  at the top left of monitor N's work area (1 the primary, the default; the others left to right, then top to
  bottom) and `--standin-maximised` maximised there (refused on the primary: a run never covers the person's main
  screen). Two scenarios, never in all, take the stand-in round the monitors as they are - no display setting is
  changed (`tools/standin_monitors.py`): m, the window where it starts (m0), moved to the other monitor (m1), with its
  middle on the edge the two share (m2), maximised on the second (m3) and back where it started (m4), each place
  with every dialog and menu opened through its own object and measured (the viewer chooser, the region editor,
  Lettering settings, File's menu and the language list, the GPU box, the legal notice, the book-name dialog, a plate's place
  entry: the monitor each lies on against the viewer's, the scale it took), the foreground locked meanwhile and who
  is in front read before and after each; and resize, the window resized as a drag of its edge gives it (the tool's
  own button held from before its first size to after its last, 45 sizes over 1.5 s): narrower (r1; with
  `--editing` the region editor open on the page's first region), wider (r2), taller (r3), by its corner to too little
  room for the panes beside a spread (r4, then the taskbar button's menu from a click on that button, `seethrough.front_tick`),
  and without a button half the screen (r5), maximised (r6), restored (r7) and by its corner (r8). A sampler looks
  at the stand-in and TASlation's windows every 50 ms (15 ms while the window changes); the report's
  `run.monitors` gives per step the lettering's offset from the client area and its looks at a stale place or
  scale (how long after the look that saw the client so, with patches on show or the editing ground alone), the
  panes and why each was hidden (no ground yet, no room, off the screen, covered by a window above the viewer such
  as the region editor, the viewer sized with the button held on its border), the scales, the hidden root's monitor; per resize the lettering hidden and back at the new
  size, the jobs started while the button was held and on the sizes between, the capture area found again, the
  marks, an open editor's place and its region carried to the page at the new size, and a timeline (numbers only);
  the hover on the stand-in's monitor; and how far a region read at one size lies from the same region read at
  another (`region_fit`). The tab scenarios, never in all and by their names only ("tab" asks for tab1-tab6), give
  the stand-in's browser window a second tab through the page's own script - no key, no click (standin.html's "the
  tabs": the window's title is the active tab's, its frames that tab's page, the band stays; the other tab a plain
  page with a neutral title or one of made-up Japanese lines with a made-up Japanese title): another tab shown and
  the book's again (tab1, tab2 the Japanese one), the other tab closed (tab3), shown 0.7 s into the page's job (tab4),
  the titles late - the other tab's 0.4 s after its page, the book's 0.4 s before its page - (tab5), and the book's
  tab moved out into a window of its own (tab6, always last: a second browser of the same program on a throwaway
  profile, opened at the start right behind the first and covered by it - a browser's window opened later in a run,
  or restored from minimised, took the foreground -, drawing all the same - its browser's occlusion tracking off, as
  `--standin-draws-covered` has it: hidden from its start, it was taken for a window out of sight even once raised,
  its page went on minutes late and no frame of it came -, and brought above it without activation at the move).
  `--standin-start-tab plain|japanese` starts the window with the other tab on show (with tab0, which brings the
  book's tab back after 3 s; with `--chooser` the chooser is answered while it shows: the window picked on trial
  with that tab, whose title is then the one chosen - the right pane's lines of the pick and when the one that the
  tab shows no page of a book came in `run.tabs.pick`, the frames' verdicts in `run.tabs.tk_rows` -, the book's tab
  back being another tab to it). `run.tabs`
  (`tools/standin_tabs.py`) gives per spell away from the book's tab what was captured, read, asked, looked up,
  learned and said while it lasted, the lettering's, the editing ground's and the mouse's looks over the other tab
  (and the last of the lettering and of the mouse taken there, in ms after its title came; a look lies on the window
  whose client area's origin is the lettering's, the book's own window lying within the first one's place), the
  panes, the right pane's line, the window followed, and the ms from the book's page drawn again to the panes and to
  the lettering (tab6: to the book's own window followed, and lettered there).
* `tools/promo_video.py` makes the introduction video for posts (a dev tool, never part of a release; the videos and
  recordings hold CC BY-NC 4.0 material): an opening (the viewer alone; TASlation's see-through layer coming in
  between it and you and the four steps of a page turned; TASlation taken apart into its layers - read, erase,
  translate, letter -, each doing its work again as it is named; then the speed in real time), a run of feature beats
  in the order of the README's Features list (what it does not do, easy region editing, rich translation editing,
  and more; with `--with background=REC` the background beat first, and before everything, where the opening's
  assets hold lettering on the drawing, the erase close: a cut round that lettering, large, as the viewer shows it,
  erased with the drawing filled in by LaMa, and lettered, one after another), and an end card of facts (the name,
  the version from the code, the README's idea and Free lines, the address). Its pictures come from three recorders,
  each a run of `tools/intro_video.py`'s `record` with a plan of its own (the stand-in on monitor 2, sharp from the
  start, its window picked by its token - never the chooser -, the engine TASlation starts, the intro tool's guard,
  foreground guard and checked screen copies; the tool's pointer is its own drawing, its clicks and drags are posted
  to TASlation's own windows): `record --out SPEED.zip` turns one screen in Reader mode and times it as the README's
  figures are (standin_e2e's turn rows, from the stand-in's sharp frame), with the GPU the computer reports;
  `opening-record --out ASSETS.zip` keeps the stand-in's own picture and the see-through layer before a turn and as
  the page turned to fills in, and that page's capture, regions (each with whether the render judges it lettering on
  the drawing, `artwork.on_art`: the erase close is cut round those and the translation lettered for them, nearest
  first while the cut stays 1.25 times the screen, in the panel round the largest of them - its frame line found on
  the screenshot, `panel_round`; only the regions in that panel are joined - and on their page, but where that
  translation is set over the panel's or the page's edge; an assets file from before 2.2.1 says nothing of it and
  makes no erase close), lines, lettered and erased page in an assets file (the recording made on the way deleted).
  With `--back` (record and opening-record) the stand-in opens one screen on, as a viewer opens a book where it was
  left (`standin_e2e --standin-at`), and the one turn goes back to --first's page: a series' first page, which no page
  comes before, turned to all the same, not read from the cache. With `--state-from DIR` (every recorder) the run's
  state begins with the files of a scratch state folder (`standin_e2e --state-from`; never the repository or
  ~/.taslation): a series sheet filled in with `taslation glossary set` while TASLATION_STATE_DIR names that folder,
  so that the opening and the speed letter the same words. The 2.3.0 video shows series 1 alone (the one title the
  README credits): its opening and speed are recorded with `--series 1 --first 16 --back --standin-size 860x1000` (a
  window taller than wide shows single pages: the stand-in opens on page 17 and the turn goes back to page 16; both
  pages hold bubbles only, no hand-drawn sound word, and the erased page 16 keeps no lettering at all) and
  `--state-from` a scratch state whose series sheet (series "Stand-in sample", standin_e2e's book) has three terms of
  page 17, each as its line writes it, with the rendering its line means - without them one run gave a line's
  objection to other people and the next turned a refusal and the answer to it into their opposites; the speed take:
  the first bubble 0.6 s, the page (10 bubbles) 2.4 s. Its erase beat comes from another opening-record (`features
  --erase-from`): page 1 by `--first 1 --back`, whose top panel holds three large columns of lettering on a toned sky
  with the launch site - the erase close is that panel, its frame at the cut's left, top and right -, recorded with a
  sheet of two terms of that panel (without them the translator wrote the first line as a title and gave the second
  another verb). Looked at and left for the opening and speed: page 4 by 5 -> 4 (lines of both pages gave an action to
  the wrong person), page 20 by 19 -> 20 and by 21 -> 20 (a bubble of one character not found, so left on the erased
  page; a line of the page before with the wrong meaning), 3 -> 4 (the cover gets no lettering, and the recorder waits
  for a lettered first page until it gives up) and page 11 by 10 -> 11 (page 10: the girl called a guy, a sentence
  with no subject). The 2.2.1 video was recorded on series 5 page 30 (`--series 5 --first 29 --standin-size
  860x1000`). Looked at and left for the erase beat before page 1's erase was mended: series 1 page 1 (its large lines
  on a toned sky: the one judged on the drawing erased as a striped block with a white one under it, the other as grey
  ghosts of its glyphs; mended since: the tone fill measures the tone's repeats on its pattern, the layout model's
  lettering whose box's ground is grey is judged on the drawing although the white rings of its glyphs close on a
  cloud, `artwork._grey_ground`, and the page is measured at its own height under the stand-in's bar,
  `Pipeline.page_scale`), page 2 (its large lines on white sky: no lettering on the drawing, so no erase close) and
  page 3 (its lettering not found), series 2 page 20 (bubbles only), series 3 pages 14, 43 and 47 (sound words in or
  beside the cut, or on the page beside it); `features-record --out FEATURES.zip` acts the feature scenes editing (a
  box dragged off its bubble and back onto it, one resized, one dropped and drawn again; one rewritten, one given
  bold, italic and a font; a name put in the series sheet; a word found and replaced; Reader mode checked; the
  original under the pointer) - a needed scene that fails ends it, an optional one (add, sheet, find and replace) is
  noted and its tile left out of the video -, and
  `features-record --beat background` turns three screens past and one back in Reader mode while the right pane counts
  the pages to go; `features-record --out DRAWN.zip --beat drawn` takes the drawn beat, editing, on series 4 from page
  7 unless `--series`/`--first` say otherwise (page 7, the right one of its screen, has a large word drawn in brush
  strokes with a white rim across a grey wall, outside any bubble; LaMa on the processor redrew the wall whole in an
  offscreen look): the regions found over the word dropped, the page held in Reader mode, a rectangle dragged round
  the word (its lower edge above the figure under it: "Redraw the picture" gives the model the lettering found in the
  rectangle, followed past its edges, and a figure the edge crosses goes with it) - the program reads it, translates
  it as a sound effect (the frog's call is a sound word of its list: "Ribbit" in the English table) and letters it as
  large as it fits -, its region editor opened with its Kind in sight, Erase set to "Redraw the picture", the
  program's translation selected and RIBBIT RIBBIT typed in its place, the preset Tremble chosen and Adjust...'s Letter
  width, Skew and Tremble stepped to 60, 8 and 40, Bold pressed in the format bar, the size left automatic where it
  fills the place (at least 0.85 of 0.56 of the region's height; it came to 0.90 to 1.03 of it offscreen) and only
  where it does not, the size's Auto unticked and that size typed, the page following each change, Save, then Reader
  mode checked: the finished page as a reader sees it, with no box. The window's session has art_erase "lama"
  (standin_e2e's `--set`): the program erases as it does by default on a computer with a GPU - the model fills every
  region before the page is shown, and the layout model comes with it -, here on the processor ("auto" without a GPU
  shows the page first with the fill without the model and fills it after the page, without the layout model; an
  erase the region editor asks for is made at once either way). `--dry` prints those steps, the page, the word's box
  (shares of the page), the session's settings and the video's moments (and the two a take that types the size
  adds), and opens nothing. `features --only --with drawn=DRAWN.zip --out promo/NAME.mp4` makes that beat alone with
  its headline and the end card (28 s): the page close round the word as each step is taken, the region editor's part
  in use, then the page before and after; the report's `drawn_take` says what the take did (what the program made of
  the framed word: `kind`, "sfx" for a sound effect, its answer `auto_text`, printable ASCII only, and its size
  `read_size`; the erase and what drew the word's place again, `erased_with`: "model", "later" or "none"; whether the
  preset took, the numbers set, the automatic size after Bold `auto_size`, whether a size was typed `size_typed`, the
  size the lettering has and whether it took it whole; whether Reader mode came on at the end, `reader_mode`; the
  lists that fell back to their handlers, the changes the page did not follow) and `word_changed` how much the word's
  place differs between the page before and after (about 0: nothing was done).
  `features-record --out COMPARE.zip --beat compare` takes the compare beat, editing, in the drawn beat's session
  (art_erase "lama"), on series 5 from page 18 unless `--series`/`--first` say otherwise: on the right page of that
  screen a bubble (`COMPARE_BOX`, shares of the page) whose line leaves out its subject, which the program translated
  as speaking of a third person where the speaker addresses the one before him (looked at without a window on
  2026-12-13 at screen heights of 760, 807 and 860 px and on either side of a spread, on the GPU as the program places
  it by default, and at 807 px on the processor: the same line before, the row of "you" a translation that addresses
  him, its subject and the possessive at its end changed; Compare 1.3 to 1.4 s on the GPU, 5.8 s on the processor).
  The take holds the page in Reader mode with the line as translated, opens the line's region editor with a double
  click on its box, presses Compare and waits for its rows (the model asked once with each subject), holds them 4.2 s,
  clicks the row of `COMPARE_SUBJECT` ("you-familiar", on the row of both "you") on its translation (the row's
  button's own action: the translation goes into the box, the Subject list to "You (familiar)") and holds the rows
  1.3 s more with that row marked and the pointer on it, then brings the box into sight, waits for the page to follow,
  presses Save and checks Reader mode: the finished page with no box. It notes every lettered region of the screen
  (`lettered`): the video's cuts of the page run through none of them (`clean_crop`: of the cut's shape, as near its
  size and place as can be, larger to take a neighbour whole or smaller to leave it out), and the editor is kept off
  the cut as the video makes it. A take whose rows have no row of that subject with a translation other than the
  program's line fails and says to choose another line; one whose rows did not come (the model not asked, or no
  answer) fails too. `--dry` prints the steps, the page, the line's box, the subject and the video's moments, and
  opens nothing. `features --only --with compare=COMPARE.zip --out promo/NAME.mp4` makes the beat alone with its
  headline and the end card (24 s): the page close round the line (ringed while its step is on), the steps beside it
  with the region editor's part in use under them (the Subject row, Compare's rows - held 1.2 s with the row taken
  marked -, the box with the translation taken, Save; shown 1.5 times its size on the screen), the words that changed
  set over the page's cut once the page has followed (`changed_words`, `changed_gist`: before in red, after in green),
  then the line before and after side by side with each line set large under its picture, the words that differ
  coloured and underlined; the wait for the model is left out, as the page's following is shown from just before it
  came. The report's `compare_take` says what the take did - the line's answer before (`answer_before`), the rows'
  count and the subjects of each row (`rows`, `row_subjects`), the seconds Compare took (`compare_s`), the row taken
  and its answer (`row_taken`, `answer_taken`, `answer_wanted`), whether the box and the Subject list changed
  (`box_changed`, `subject_changed`, `subject_after`), whether the page followed (`page_followed`), the line and the
  subject saved (`answer_after`, `subject_saved`) and `reader_mode`; answers printable ASCII only, cut at 100
  characters - and `line_changed` how much the line's place differs between the page before and after, `close_cuts`
  and `half_cuts` how many lettered regions the cuts still run through (0 where one could be found that runs through
  none). The line was chosen on 2026-12-13 among those of series 5 whose translation names another person than the
  dataset's English, under the beat's conditions on the GPU (every screen of the series): the first take's (from page
  43) changes one word only; page 12's was already translated with the right person when the session starts at its
  screen, on either side of a spread; page 11's came out wrong-then-right on the right of a spread only, and it and
  the line beside it with the most words changing are on pages not shown in a public video.
  `features-record --out LIGHT.zip --beat light` takes the light beat's GPU take ("Lightweight", for the README's "Runs
  on a modest computer": how fast a screen is lettered, how little card memory the program uses, and that the page in
  front comes first while the pages turned past are translated in the background) in Reader mode with the session's
  default settings, on series 1 from page 2 at 1500x900 unless `--series`/`--first` say otherwise. The stand-in opens on
  the screen 2-3 (translated before the take, never shown) and turns by itself, each hold let go by the take
  (`LIGHT_SCRIPT`): one turn to 4-5, waited for lettered (the single turn); three fast turns to 6-7, 8-9 and 10-11, the
  first two screens on show 0.9 s each (a page the viewer showed for 0.8 s or more goes on in the background, as in the
  background beat), the last - the page in front - waited for lettered; then the right pane's counts of the pages turned
  past (`app._side.model.backlog`) sampled until they are done (`LIGHT_DRAIN_S`, 300 s at the most; none counted 3 s
  after the page in front was done: none went behind); then two turns back, to 8-9 and 6-7, each waited for lettered -
  the screens the other beats' recordings of the series show (the feature run's from its default page 4, and the three
  the background beat turns past), no other. A screen not lettered within `LIGHT_PAGE_S` (300 s) fails the take with a
  line saying which (`timed out: single turn: its screen lettered within 300 s`, and the recorder ends on `the light
  take failed: ...`); the window rests 2 s before each turn. Before the single turn the take reads the card's size
  through NVIDIA's driver library and starts Windows' per-process card memory counters (`tools/gpu_room_bench.py`'s
  `Card` and `ProcessWatch`; on a computer without an NVIDIA card neither). Its notes (`light_meta`, numbers only) are
  per turn its role, the stand-in's sharp frame of it, the first bubble and the page done as the window showed them
  (standin_e2e's turn rows: the window's own display records, not pixels; a screen turned past has no page done of its
  own) and the regions; the right pane's counts and the moments the page in front and the pages passed were done; the
  right pane's column of the pages in play with each picture kept, where it changed (`stack_now`: the column's plate box
  in the copy's pixels, from the pane's picture - `panes.Picture.stack` - and where the pane shows, as the foot's box
  is found; [] while none shows; and its cards' states, the page in front first, from the row the picture was made
  of: `stack` rows [t, box, states, more]), a take whose pane showed no stack failing ("the right pane showed no stack
  of the pages in play"); the most dedicated card memory this process and the translation program it started
  (`llama-server` in its process tree; never the stand-in's browser) used at once from the single turn to a second
  after the last page done, and the card's size - never its name; where the window placed its work (the OCR readers, the
  translator, and the inpainting and layout models, which go to a GPU wherever torch sees one: `ran_on`); and what the
  figures bear out (`light_claims`). It prints `light_take` (those notes and the figures).
  `features-record --out LIGHT-CPU.zip --beat light-cpu` takes the processor's take, recorded as the GPU's: the same
  single turn (to 4-5, `LIGHT_CPU_SCRIPT`) with the program's own settings `ocr_runs_on=cpu` and `translator_device=cpu`
  (the settings file's, as `ocr_runs_on`; no dialog offers it) and the card hidden from the program (`CUDA_VISIBLE_DEVICES=-1` in
  the recorder's process before torch is loaded, put back afterwards, refused where torch is loaded already: the
  inpainting and the layout model have no setting and follow whether torch sees a GPU). The take fails where any part
  was placed on the GPU all the same, and prints `light-cpu_take`. It takes some minutes: the models loaded on the
  processor, then the first screen and the single turn, up to 300 s each. `--dry` prints either take's steps, its
  screens, its settings and environment, the video's moments and the right pane the stand-in's size gives
  (`light_pane`, estimated from the 2.9.0 takes at 1500x900 - the pane 188 x 573 px, the spread 1076 x 758 px in the
  copy -: the window's height goes to the spread's, the spread's width with it, the pane gets what is left beside it,
  up to 200 px, and the steady band's share of the height; then the column of six pages as the product fits it there,
  with the state, the pages left and the foot's rows as the window gives them), and opens nothing. A taller stand-in
  alone narrows the pane: 1500x1000 leaves it about 117 px wide, "too narrow"; both takes are recorded at
  `--standin-size 1720x1000` (a pane 200 x 646 px: the page on show and two more whole, the column scrolling for the
  rest), so that scene 1 shows them side by side at one size with the same pane: one monitor session records them one
  after the other (`--beat light`, then `--beat light-cpu`, two processes: the card is hidden before torch is loaded).
  On the processor alone the larger window costs time: the same screen took 21.0 s to its screen done at 1500x900 and
  26.9, 27.2 and 27.3 s at 1720x1000 (2026-12-15, two takes of 2.9.0 and one of the build before it: not the build,
  not the run). The translator's requests themselves were slower, prompts and answers alike (7.9 to 8.2 s and 17.2 to
  17.3 s against 5.9 s and 13.1 s), while the OCR read beside them on the processor took longer (6.4 to 7.2 s against
  4.7 s; its reads 11.8 to 13.1 s of processor time against 10.3 s), and one region read a mix of lettering sizes at
  the larger scale alone (its larger part asked for: 0.4 s). How many tokens each request had is not in a take (the
  run's report is not kept), so whether the requests lost speed to the reads beside them alone is not settled.
  `features --only --with light=LIGHT.zip --with light-cpu=LIGHT-CPU.zip --out promo/NAME.mp4` makes the beat alone with
  its headline ("Lightweight", the line under it "Real time. Nothing sped up.") and the end card (one beat for both
  takes; either may be left out). With one take it opens on a card of the take's own figures, held 3 s
  (`LIGHT_CARD_S`; the owner's order: the figures first, the turns as their proof): a small table (`light_card_of`)
  with a column for the take ("With a graphics card" or "Processor alone"; a take whose own placement is not its
  kind's, or not noted, is refused), a row for the first bubble and one for the screen's two pages, each the single
  turn's seconds from its notes alone; under it the GPU take's most card memory, "3.6 GB of a 6 GB graphics card at its
  peak", where it read the card; and under the processor's column one line: "Processor alone: the same page, no
  graphics card used." No line says where it was measured (the owner: "this computer" reads oddly). No figure is typed
  into the tool; the card names no hardware but the card's size, and no processor thread count (the program does not
  know one). With both takes the video opens on no card (`light_card_of`'s `opens`): scene 1 shows the same figures as
  they come, and the card memory stands under the GPU take's window through scene 2 (the window fitted into
  `LIGHT_MEMORY_SLOT`, 40-872 x 132-628, the line 12 px under it: "3.6 GB" and "of a 6 GB graphics card at its peak");
  `light-card` draws the table all the same. Each figure is one page turn, the same screen in both takes, not a
  median: the published screens after it are spent on the fast turns and the turns back. Then the scenes, each opened
  by a card of its own over the whole frame (`LightScene`, 1.3 s: its number in a disc and its title in large words,
  in one line - at 50 px where it fits across 1080, else at the largest size that does, 36 at the least, measured with
  the system's own face (`light_scene_size`): Linux's is wider than Windows', and one rule holds on both; every title
  fits one line at 36 on Linux's face (DejaVu Sans Bold, the widest), which the test measures with each system's face
  standing in where the system running it has that face (`SCENE_FACES`) -, coming over what was before in 0.3 s and
  giving way to its window in 0.3 s, the headline gone under it, the window's first picture held while it goes,
  nothing running), numbered in the order shown (the owner's wish): 1 with both takes "One page turn, with and without
  a graphics card" (`light_sbs`; "A page turn with a graphics card, and one without" where the two single turns are
  not of the same screen) - the owner's wish of 2026-12-15: the GPU's and the processor's turn beside each other, the
  processor's waiting put to use. Each take's single turn in a
  slot of 590 x 416 (`LIGHT_SBS_SLOTS`), its spread alone fitted in (`light_spread`: as the recording noted it, else
  found in its picture under the stand-in's bars - the longest run of columns brighter than 110 on the mean, then of
  rows with a fifth of their pixels brighter, gaps of 2 % let through -, else the copy under the bars), its name above
  at the left, its stopwatch from its own turn at the right ("since the page turn"), the first bubble's and the screen
  done's seconds under it as they come, a green frame at its screen done; both in real time from one moment, the
  later of the two takes' first pictures of their new screens after their turns (0.06 s after the turn in the takes of
  2026-12-15), each to 0.8 s after its screen done and then held still - the GPU's rests on its lettered page while the
  processor's fills in; nothing sped up, nothing cut -; the scene ends 2.5 s after the processor's screen done
  (`LIGHT_SBS_READ_S`). Under them across the frame the words of the moment (`LightSay`, `LightPart.said`: each giving
  way to the next in 0.4 s, the one going in the first half, the next coming in the second): from the turn "The same
  page turn on both sides, each from its turn"; at the GPU's screen done "With a graphics card: translated about as
  fast as you read" (the README's "the translation generally moves faster than you read"), "Two pages in 5.8 s, a line
  every 0.24 s after the first bubble" under it (the seconds from the first bubble to the screen done over the lines
  after the first); 3.5 s later (`LIGHT_SBS_GPU_S`), or once the processor's first bubble is marked where that is
  later, "Works on the processor alone, too" (the README's "It runs without a GPU too"), "You read on while the page
  fills in: first bubble after 1.4 s" under it; at the processor's screen done "Processor alone: two pages in 26.9 s",
  "The same page, no graphics card used" under it. Nothing is said of the GPU's pace before its screen is done, and
  "about as fast as you read" only where its single turn agrees with the README's figures for its screen
  (`light_claims`' reading_pace: the take on the GPU, its first bubble and its screen done within `README_FIRST_S` and
  `README_PAGE_S`); elsewhere "With a graphics card: two pages in N s", "A line every N s after the first bubble".
  With the processor's take alone, 1 "No graphics card needed" - its single turn alone at full size, in real time from
  the first picture of its new screen to 0.8 s after its page done, whole and never cut, with the stopwatch at the
  right; when the first bubble comes it is marked and stays ("First bubble: 1.2 s", "on the processor alone", in a
  box), "You read on while the page fills in" under it, and at its page done "Two pages: 21.0 s" with the lines
  lettered. 2 "With a graphics card: turn as fast as you like"
  (`light_claims`' front_first; else "With a graphics card: turning fast") - of the GPU's take the window at the left
  in real time from the first fast turn's new screen through the page in front done and the background work after
  it to 0.8 s after the last page passed done (`draw_light_stack`), and at the right "The right pane, enlarged": the
  right pane from its top - the state ("Translating pages turned past") and the pages left with their time ("Left: 2
  pages (about 10 s)"), 2.9.0's rows (`light_insets`: the pane's top as the recorder noted it with the copies,
  `panes`, where the pane holds the plate; the plate alone where none was noted) - to the foot of the column of the
  pages in play, cut from the take's own pictures at the column's box as the screen showed it
  (`light_stack_shown`: the take notes the window's picture of the pane with each copy, and the see-through window
  draws it after, so a note whose plate moved is moved to the first copy showing the moved edge - `plate_edge` -, the
  others by those copies' median; one copy in the first GPU take) and within the copy (`light_plate`), at the top of a
  frame of one size through the scene (its largest box and 8 px round it fitted into 340x480 - taller than wide, as
  the pane is, the right side's height from y 44, its words under it above the credit's line at 684 -, never past
  `MAX_ZOOM`; about 1.08 times for a 1720x1000 take's pane top and column of three pages) filled with the viewer's
  ground beside the pane (`light_ground`), outlined in the window too, a line between; so that "paused" is seen
  turning into "working" as the page in front is done; under it in words only what the column
  shows at that moment (`light_stack_said`): "The page in front first: the pages passed wait" (pages passed paused and
  none working, the page in front at work or done), "Page in front done: the pages passed follow" (the page in front
  done, a page passed working: with the translator on the GPU two can be, one translated and the next read beside
  it), "Every page passed done" (each one done); elsewhere (before a page is passed: nothing behind)
  the part's caption ("Turning fast: the page in front comes first"). The background work is shown in real time; only
  where the video would run past 55 s (`LIGHT_VIDEO_MOST_S`, the end card in it) it is cut, by as much as it would run
  past and never less than 1 s: shown at the least 6 s from the page in front done (`LIGHT_BEHIND_SHOW_S`), the
  picture then jumps to 1.5 s before the last page passed done (`LIGHT_BEHIND_TAIL_S`) with "N s later" under the
  words. Then the turns back ("The pages passed were translated in the background"), with its stopwatch and its
  figures: lettered at once - with both takes the first alone (`LIGHT_BACKS_BOTH`: the side by side's processor turn
  is long), with the GPU's take alone both, no card between them. With the GPU's take alone its single turn is not
  shown: its figures are the card's. A stopwatch from each turn in the opening's speed's style stops at its page done,
  with the first bubble's and the page done's seconds and the lines lettered as they come; the last picture is held
  still 0.7 s, then the usual end card. The captions and scene 2's title are said only where the figures bear them out
  (`light_claims`): the page in front's first bubble within 1.25 times the single turn's and 0.2 s more, and its
  seconds a line within 1.25 times the single turn's; the right pane counted pages passed, and each turn back lettered
  within 2.5 s (`BEHIND_AT_ONCE_MS`, the background beat's). Elsewhere plain words stand ("Turning fast", "Turning
  back") and the report's `captions_refused` names the claims. With the processor's take alone (the runner's) the beat
  is its card's one column, scene 1 and the end; with the GPU's alone, its card, then scene 1 of its own (the fast
  turns and the background work, the turns back). A GPU take recorded before the stack (2.9.0) is refused ("record it
  again"). The beat is as long as its takes: with both takes the two scene cards 2.6 s, the side by side to 2.5 s after
  the processor's screen done, the GPU's from its first fast turn to its last page passed done, the turn back, 0.7 s -
  with the takes of 2026-12-15 (both at 1720x1000, the processor's screen done 26.9 s after its turn) 51.5 s, the video
  55.0 s, 2.4 s of the background work cut (6.2 s shown) - the card and the second turn back left out keep it within
  55 s (with them it would be about 59 s); with the made-up takes 42.0 s and 45.5 s, nothing cut (20 s of made-up
  background work: 1.5 s cut, the video 55.0 s). The processor's turn is never shortened. The report's `light_take`
  holds the figures, the claims, the scenes' titles, `beat_s`, `card_s`, the side by side's moments (`side_by_side`:
  the shared moment after the turns, each screen done, the words' moments and keys, a line's seconds, the spreads),
  the background work shown and cut (`behind_shown_s`, `behind_cut_s`) and the stack's notes counted. `--stills DIR`
  writes the card as `light_card.png` where the video opens on it, then in the order shown each scene's card at its
  middle (`scene1`, ...), the side by side's words each at the middle of its time (`sbs_turn`, `sbs_gpu`, `sbs_cpu`;
  `sbs_cpu_done` at the scene's end), the processor's turn alone at its end
  (`processor`), the stack with the pages passed paused 0.3 s before the page in front done (`paused`) and following
  3 s after it (`following`), the background work's end (`passed_done`), each turn back at its end (`back1`, `back2`),
  the beat's end and the end card, and `promo_video.py light-card --out CARD.png` draws the card alone, as the video's
  frame shows it where it opens on it, from `--with light=LIGHT.zip` and
  `--with light-cpu=LIGHT-CPU.zip` (their notes; their pictures not read), `--notes light=TAKE.json` (a take as
  features-record printed it) or `--sample` (the made-up takes): no window, no model, no page, so that its look can be
  judged before a video is made. Recordings are kept in a scratch folder outside the checkout (the recorder refuses one
  inside it); `--keep-recording` keeps them when a video is made from them.
  `tests/test_promo_video.py` checks the beat from made-up takes (`sample_light_source`, of either take, `--sample
  --with light --with light-cpu`): the figures and the claims from the notes, the card's columns for the takes given
  and the takes refused for their placement, no line of the beat naming a computer, with one take the card first and
  alone (still, the same picture as `light-card` draws), with both takes no card and scene 1 first, the two single
  turns side by side in real time from one moment with each side's marks and the words as they come (the GPU's pace
  said only once its screen is done and as the README's only where its figures agree), the spread found in a picture,
  the inset from the pane's top, the card memory under the GPU's window, each scene's card alone over the frame (no
  headline, no window) and never over the windows, the processor's scene alone in real time with its marks as they
  come, each part in real time, the stack's inset the take's own pixels at its noted box with only the words it bears
  out, the background work shown whole or cut only past 55 s (6 s shown at the least, its seconds said), a take
  without the stack refused, the recorder's stack notes from the pane's picture, the stopwatches' frames, the captions
  and the scene's title refused where the figures do not bear them out, the
  processor's take alone as the card and its scene, the card memory summed over this process and its translator
  alone, the notes from the turn rows, the takes' turns and their failure lines, `light-card` from each source,
  `--dry` (with both takes' scene: `with_both_takes`), and the recorder's plans with the processor's settings and the
  card hidden while it runs.
  What the scenes note is moments, boxes and counts (`check_no_text`). `features --recording
  FEATURES.zip --assets ASSETS.zip --speed SPEED.zip --with background=BACKGROUND.zip --out promo/NAME.mp4 --stills
  FOLDER` makes the 1280x720 MP4 at 2.5 Mbit/s (Media Foundation's sink writer) and deletes the recordings
  (`--keep-recording` keeps them); `--erase-from ASSETS.zip` cuts the erase beat from another opening-record's assets
  than the opening's (a page whose lettering on the drawing shows the erase, where the opening's page has none); for a
  video that must stay under about 10 MB, `--bitrate 1.55 --profile high` (the 2.0.0 video: 50 s, 9.2 MB; the 2.2.1
  video, 52.5 s with the erase close, at `--bitrate 1.4`: 9.4 MB; the 2.3.0 video, 53.1 s, at `--bitrate 1.4`: 9.2 MB;
  High keeps the frames where the whole picture changes readable at that rate, where Baseline breaks them into
  blocks);
  `--sample` draws made-up pictures in place of all of them (no window, no model, no
  page), `--stills-only` with `--stills` writes a frame of each beat and of the end card, `--parts` a preview. Every
  text names the sentence of README.md, docs/MANUAL.md or docs/LEGAL.md it follows, or is marked as the tool's own
  words; `tests/test_promo_video.py` fails when one of those sentences no longer stands word for word. The README's
  speed figures are said only where the recorded turn agrees with them (about 0.7 s to the first bubble and about 2 s
  a screen of one page; about 0.8 s and about 5 s for two). `opening` makes the opening alone (with `--end-card`, a
  video of its own); `render` puts recordings of `record`'s side by side at real speed with a stopwatch a page (the
  comparison video of 1.x), `info` prints a recording's numbers, `sample` renders made-up recordings. The videos go to
  `promo/` (listed in `.git/info/exclude`: never committed, never shipped) or another folder git ignores; recordings go
  to a scratch folder outside the repository.

## The README and the manual

`README.md`, `docs/MANUAL.md`, `docs/INSTALL.md` and `docs/LEGAL.md` are in English, for the public repository;
`README.ja.md`, `docs/MANUAL.ja.md`, `docs/INSTALL.ja.md` and `docs/LEGAL.ja.md` are the Japanese originals, and the English says that the Japanese prevails where the two differ. Each file links to the
other in its first lines. A change goes into the Japanese text and the English one together, in the same commit: the
same headings in the same order, the same tables, commands, file names, numbers and caveats, and the legal sections'
hedges exactly as strong. The English takes the window's labels from the app's English strings (the `_()` source
strings), not from a translation of the Japanese labels. `tests/test_translator_install.py` checks that both READMEs
carry the PLaMo credit and the download sizes. The README is kept short (what it is, its features, what it does not
do, installing in three steps, the requirements as a table); the long explanations live in `docs/INSTALL` (every
question and step of the installer, updating, uninstalling, the measurements) and `docs/LEGAL` (what TASlation does in
legal terms, country by country with the sources, the disclaimer, what it does not do).

The README alone is also there, whole, in the 15 other languages of the window (`taslation.i18n.UI_LANGUAGES`: "pt"
is Portuguese (Brazil), "zh" Simplified and "zh-tw" Traditional Chinese), as `docs/readme/README.<code>.md`: translated
from `README.ja.md`, with the English beside it for the terms, machine-translated with no native review. Each says so
near its top, in its language and with the English sentence "Machine-translated; no native review.", together with
that the Japanese text prevails and that the manual, installation and legal texts it links to are the English ones
(its links go where `README.md`'s go, written from `docs/readme`; the video's address stays bare on its own line).
Every README, the two at the top included, carries the same row of the 17 languages, each by its own name as the
window's language list shows it and in that list's order, below the lines the pairs' test wants in its first lines. A
change to `README.ja.md` goes into `README.md` and into all 15 translations in the same commit, with nothing added or
dropped: the same headings in the same order, the same tables, numbers (in the language's own way of writing them),
links and inline code. The menus, entries, buttons and settings a translation names are worded as that language's
catalogs have them (`taslation/locales/`, `locales/features/`), and the keys as the keyboards print them, as the
Shortcut keys dialog does (de Strg, Umschalt, Einfg, Entf; fr Maj, Inser, Suppr; es Mayús, Supr; it Maiusc, Ins,
Canc); "TASlation", command names, paths and the credit "Built with PLaMo" stay as they are. `tests/test_docs_pairs.py`
guards the structure, not the meaning: a README for every language of the window (a new language of the window without
one fails, in every file's row), the same row in all 17, no byte-order mark, every link into the repository to a file
that is there, and for each translation the notice with the machine-translation sentence in its first lines, the
heading levels of `README.ja.md` in its order, the same table rows (cells per row), code blocks and inline code, the
same link targets as `README.md`, the video's bare address and the PLaMo credit. The translations ship like the README:
they are in GitHub's ZIP and `update.cmd` copies them, and `tools/version_check.py` counts them as installed files, so a
change to them alone carries a new version.

## The install check

`.github/workflows/install-check.yml` installs TASlation from scratch on a fresh Windows runner of GitHub
(`windows-2025`: Windows Server 2025, which has winget, and no GPU) and shows that it works. It is started by hand
(Actions > Install check > Run workflow) and once a week by itself (Monday 07:00 in Japan), so that a file withdrawn
or changed where the installer downloads it is noticed within days; it downloads several GB. GitHub e-mails the owner
when the weekly run fails, and stops weekly runs after 60 days without activity. It unpacks the repository as
"Download ZIP" gives it (`git archive`, so `.gitattributes` applies), hides the runner's own Python from the installer
(the input `hide_python`), and runs `install.cmd -Yes` in it. Then it checks, one step each, what the installer made
(`.venv`, the three OCR models, the translation model's file in `models\translators` at its size, the translation
program `engine\llama-server.exe` with the stamp of the release `engine-pin.json` names in its CPU build (the
installer's line that the runner has no GPU it can use, beside the display adapters Windows lists there), and the
licence files that folder holds, kept for the summary; no Ollama installed and none mentioned in the installer's
output, no process of the translation program and no record of a server left, neither `LLAMA_ARG_CACHE_RAM` for the
user nor a marker of 1.x's, the Start-menu shortcut), `taslation doctor` (ready, the translation program found in the
install folder, answering on the processor, started for its check and stopped again), the server TASlation starts
(`.github/install-check/hold-engine.py`, run by the installed `.venv`, starts it with `translate.models.engine_for`
and `launch_for` as the translators do; while it holds it, the workflow checks the server's one process against
TASlation's record, its command line - `--swa-full --cache-ram 256`, `--host 127.0.0.1`, `--offline`, no `--api-key` -
and, by the variables' names only, its environment block: `LLAMA_API_KEY` there and no other `LLAMA_*`, `OLLAMA_*`,
`HF_*` or `HUGGING*`, or says that a runner does not show it; a completion request without the key must be refused
with 401; then it lets the helper end, which must say that it stopped the server, leave no process and no record), a
`taslation translate` of `tests/fixtures/sample_page.png` with no translation program running before (counts only,
and that it stopped the one it started), `uninstall.cmd -DryRun -Yes` and `uninstall.cmd -Yes` (the translation
program's folder among what goes, nothing of 1.x to undo). The job summary lists every check, the installer's step
times and the sizes, the translation program's release and licence files, and what the check does not cover (a GPU and
the CUDA and Vulkan builds of the translation program, the questions a person answers, the move from 1.x, a real viewer, Windows
10 and 11); the console output and the translation program's log are kept as the artifact `install-check-output`. Its
helpers are in `.github/install-check/`. `.gitattributes` leaves `.github` out of GitHub's ZIP, and `update.ps1`
never copies it. `tests/test_install_check_workflow.py` checks the workflow without running it.

`-Yes` never agrees to a licence by itself. The workflow sets `TASLATION_AGREE_OCR_LICENCE` to
`I agree to CC BY-NC-SA 4.0` and `TASLATION_AGREE_PLAMO_LICENCE` to `I agree to the PLaMo Community License`, which
install.ps1 counts as agreement only with `-Yes` and only as these exact sentences, and the comment beside them records
that the repository owner has read both licences and agrees to them for this non-commercial check. Whoever runs the
workflow in a copy of the repository agrees through those lines too, so reads the two licences first.

The job `install-sh` does the same for `install.sh` (EXPERIMENTAL, as the port) in the same run, on a fresh Linux runner
(`ubuntu-24.04`, its own Python 3.12) and a fresh macOS runner (`macos-latest`, Apple silicon, Python 3.13 from
setup-python as in `macos-core.yml`), under the same rules: the same two licences, agreed the same way in one step
with the owner's comment beside them, and the same downloads - PyTorch's CPU build (PyPI's one build on macOS), the
three OCR models and the fonts, PLaMo 3 Translate 2B, and the translation program's pinned build for the system (the
CPU build on Linux, where install.sh finds no GPU; the macos-arm64 build on a Mac), never a CUDA build (the job checks
that the runner has no `nvidia-smi` and that the installed PyTorch has no CUDA), no layout or inpainting model. It
needs no console and no agreement from install.sh: `./install.sh --no-models` first (macOS's own bash 3.2 on the Mac),
and on Linux the system packages it names (`sudo apt-get install ...`, which install.sh prints and never runs) installed
with apt as a person would, then install.sh again, three runs at most; then the models through `setup_models.py` with
the switches `install.ps1 -Yes` gives it (`--agreed --brief --font --fonts --skip-page-models`, then
`--translator-for English --brief --keep-partial --plamo-agreed TASLATION_AGREE_PLAMO_LICENCE`); then `./install.sh`
once more, whose final check must say "Result: ready". The checks after it are the Windows job's where they apply
(`.venv`, the OCR models, the translation model, the translation program's stamp and build, nothing left running, the
desktop entry or TASlation.app, `taslation doctor`, the translation of the test page with the same
`translate-page.py`); the saved files are sealed with the stand-in of the secret store (`TASLATION_KEYSTORE=memory`).
Its helper `.github/install-check/checks.py` (the runner's own `python3`, the standard library alone) writes each check
down, fails a step one of whose checks failed, and makes the job summary, which names the first step that failed (from
the steps' outcomes, so a step that ran out of time is named too) and says what the check does not cover (a GPU, a
desktop session and macOS's two permissions, the questions, the real secret store, update.sh and removal, other
distributions, 64-bit Arm Linux and Intel Macs); the output is kept as `install-check-output-Linux` and `-macOS`. A
weekly run where an upstream file or package broke install.sh is red, with the failed step in the run's annotations.

## A trial MSIX package

A TRIAL, not a release and not a way to install TASlation: whether the program works as an MSIX package, the form the
Microsoft Store takes, and what the Store would ask of it. Nothing a person installs changes for it, and no README,
manual or installer mentions it.

`tools/build_msix.py --out DIR` (on Windows, run by python.org's Python 3.13 x64, with the Windows SDK's makeappx and
makepri) builds one folder, `DIR\layout`, and packs it twice, the two forms differing in their manifest alone:
`DIR\TASlation-store.msix`, the form the Store takes, one application (the Start entry, `python\pythonw.exe -I -m
taslation gui`), and `DIR\TASlation-trial.msix`, the same with a second application without a Start entry whose alias
`taslation-trial-python.exe` runs the package's `python.exe` in the package (the checks' way in). In the folder:

* that Python, copied whole with tcl/tk (its tests, headers, import libraries and scripts left out), made isolated by
  `python\python313._pth` beside its DLL (the lines `DLLs`, `Lib`, `Lib\site-packages`, `..\app`; no `import site`):
  no PYTHONPATH, PYTHONHOME or PYTHONUSERBASE, no user site, no .pth file, no working directory on the path, for the
  window's process and every Python it starts (python.exe or the alias). The Start entry's `-I` closes the PYTHON*
  variables Python reads before it finds that file (PYTHONWARNINGS, PYTHONOPTIMIZE, PYTHONUTF8 ...) for the window's
  own process; a process it starts keeps them, as setup_models.py needs PYTHONUTF8. `-I` alone would not reach the
  processes it starts. The file isolates Python, not Tcl: Tcl and Tk take TCL_LIBRARY and TK_LIBRARY from the
  environment, which a computer with another Tcl installed may have set, and the window would then not start. So in a
  package `python -m taslation` leaves both out of its environment before anything else
  (`taslation.packaged.leave_foreign_tcl`, the first line of `taslation/__main__.py`, before tkinter is imported), and
  the package's Tcl and Tk read their own libraries; nothing changes outside a package;
* the requirements of pyproject.toml in its site-packages, torch in its CPU build - the lean torch for the Store, or conda-forge's packages (both below) -,
  less what nothing runs: the
  packages' own `tests` folders (numpy's, networkx's, sympy's ...; `testing` stays, numpy.testing and torch.testing
  are imported at run time), networkx's graph atlas (an archive only `graph_atlas()` reads), setuptools' script
  launchers and torch's protoc.exe, an installer left beside python.org's Python, Tcl's nmake helper, venv's launchers,
  ensurepip's wheel, torch's files for building against it, and opencv's FFmpeg video plugin (LGPL; TASlation reads
  no video). The build runs the program's imports - every taslation module, every module the program's files name in
  an import, the libraries others import at run time - and a small exercise of torch, numpy, OpenCV, Pillow and Tcl
  in the layout's Python before the pruning and after it, notes every file it opened or loaded (an audit hook and the
  DLLs the process holds), and stops when a file to be left out was used or when anything that ran before does not
  after; what was left out and its size are in build.json; torch's exercise multiplies and inverts a 512 x 512 matrix
  and takes an FFT, so that MKL loads its threading layer and this processor's kernels in the run;
* the program in `app\` (the taslation package, setup_models.py, engine-pin.json, installer-texts.json, the example
  settings file, README.md, PRIVACY.md, docs/THIRD_PARTY.md, LICENSE and docs/licenses; no install, update or uninstall
  script), in `app\engine` the Windows engine install.cmd installs on a computer with a GPU - llama.cpp's Vulkan build
  of the pinned release with TASlation's `ggml-vulkan.dll` over the release's - put there by `setup_models.py --engine
  vulkan --engine-build vulkan` itself, and
  `app\docs\PACKAGE_LICENSES.txt`, made from the installed packages' metadata and licence files: every component
  (Python, each package, each conda-forge package torch came from with the licence files it carries - MKL's licence
  and its third-party programs file, LLVM's OpenMP licence - and the files of it the package holds, llama.cpp) with
  its licence as it states it and the texts of its licence files, the libraries bundled inside them (numpy's OpenBLAS
  with the GCC runtime, llama.cpp's LLVM OpenMP; PyPI's torch's OpenMP and libuv when it is PyPI's) and what the
  packages' SBOMs list with a copyleft or unstated licence; a LicenseRef licence (MKL's) is among those to look at.
  A component without a licence text
  stops the build; the texts no wheel or archive carries (tokenizers' and kernels' Apache-2.0, llama.cpp's MIT) are
  in `tools/msix-licences`, each verbatim from the upstream repository's LICENSE at the version named, used only for
  the licence it is;
* the engine, checked byte for byte against engine-pin.json: the release's ZIP by its size and SHA-256
  (setup_models.py), the ZIP of TASlation's DLL (`gpu_builds.vulkan`: its `file`, `bytes`, `sha256`) by the build when
  given with `--engine-zip` and by setup_models.py again, the DLL in it by `dll_sha256`, and once installed the stamp
  and the DLL in `app\engine` once more (`engine_problems`); the build stops when any differs, when the stamp names
  another variant or no build of TASlation's (setup_models.py keeps llama.cpp's own file and goes on where TASlation's
  cannot be had: a package never does), and - first of all, before anything is downloaded - when `gpu_builds.vulkan`
  still holds placeholders (`package_build`: "no package is built with a ggml-vulkan.dll that cannot be checked
  against the pin"). The package's engine-pin.json keeps `gpu_builds.vulkan` alone (`package_pin`); no CUDA file, no
  ZIP of a build is in the package, the build's `LICENSE-llama.cpp.txt` and `TASLATION-BUILD.txt` are, beside its
  DLL. The pin's address of the ZIP is an asset of the version's release, attached when it is published: before that,
  `store-package.yml` takes the ZIP from the artifact of a successful `engine-vulkan.yml` run instead
  (`tools/msix_engine.py fetch`: the pin's address first, then the newest runs' artifacts named as the ZIP, the first
  whose ZIP is the pin's byte for byte; `actions: read` for that) and hands it to the build with `--engine-zip`. The
  packaged program never installs an engine (its setup window fetches the models and fonts alone);
* the logos in `Assets\`, drawn as taslation/ui/assets has them (tools/make_icon.py): every scale of the Store logo,
  the tile and the app-list icon, and the app-list icon in every target size, plated and unplated for both themes,
  indexed by `resources.pri` (makepri, the map named after the package, no resource packs); when makepri fails the
  logos keep their plain names alone, and the job says so;
* the manifest: a full-trust desktop program, its Resource languages the window's (taslation.i18n.UI_LANGUAGES as the
  Store's tags, English first, the default; the Store shows these to customers as the program's languages), the
  version pyproject.toml's as A.B.C.0.

torch from conda-forge. PyPI's CPU wheel of torch carries Intel's OpenMP runtime (`torch\lib\libiomp5md.dll`),
whose terms are Intel's, and its `torch_cpu.dll` imports five `_vcomp_*` functions from it that LLVM's OpenMP does not
have, so LLVM's runtime cannot simply take its place. conda-forge builds torch for Windows against LLVM's OpenMP
(`-openmp:llvm`, its pytorch-cpu-feedstock's patch 0013) with Intel's MKL, and the package can take torch from there
(`--torch conda`, the build tool's default; in `store-package.yml` only when chosen by hand, never for a submission:
the Store package carries the lean torch, below, decided on 2026-12-17):

* `tools/msix-conda-lock.json` names each package taken - pytorch and libtorch 2.15.0 (cpu_mkl builds; conda-forge
  has no Windows build without MKL), llvm-openmp, mkl, libblas and libcblas (MKL's), libabseil, libprotobuf, fmt,
  sleef, libuv, libzlib - with its address on conda.anaconda.org, SHA-256, size and licence as anaconda.org's files
  API states them, and every package they depend on that is not taken with why: the Python packages (pip installs
  them; `python_requirements`), conda's markers, the Universal C Runtime (Windows'), Microsoft's Visual C++ runtime
  (below), and tbb, which only MKL's TBB threading layer uses and whose conda-forge dependencies reach libiconv
  (LGPL-2.1-only). The build downloads each package once (`--conda-cache`, `DIR\conda` by default), checks its size
  and SHA-256 and its own index.json against the lock, fails on a dependency the lock does not account for, and
  unpacks it (a .conda is a ZIP of two zstd-compressed tars; zstd is read by the `zstandard` module, which the
  workflow installs into the runner's Python from `.github/store-package/build-requirements.txt` with a hash, or by
  Windows' tar.exe where it reads zstd; neither goes into the package);
* where the files go (`tools/msix_native.py`): the site-packages part into site-packages, MKL's DLLs beside
  `python.exe`, every other package's DLLs into `torch\lib`, where PyPI's wheel has its own; no program, header,
  import library or conda file, and no file conda would rewrite on installing (a prefix placeholder). How each is
  found, with no PATH, no variable and nothing in taslation/ knowing of it: torch's `__init__` adds `torch\lib` and
  loads every DLL in it before its extension, as with the wheel; MKL loads its threading layer and the processor's
  kernels itself, by name, at run time, from the folder the process was started from, which Windows searches for
  every way of loading a DLL, packaged or not (Microsoft's "Dynamic-link library search order"); they are not in
  `torch\lib` because torch would load every processor's kernels at each start. MKL's threading layer imports
  `libiomp5md.dll`: conda-forge's llvm-openmp ships a file of that name that forwards every function to its
  `libomp.dll`, already loaded from `torch\lib` when MKL asks (Windows takes a DLL of a name already loaded before it
  searches any folder). The program's thread limit of the pass after the page
  (`taslation.render.artwork.openmp_libraries`, `torch\lib\libiomp5md.dll` on Windows) finds that file as before and
  so sets LLVM's runtime's count;
* MKL goes whole: every DLL of conda-forge's mkl, as it is, with its `license.txt` (Intel Simplified Software
  License, which allows redistribution "without modification") and its third-party notices (`tpp.txt` and
  `share/doc/mkl/licensing`, whose item on Microsoft's HPC Pack SDK says its Distributable Code may not be removed
  from the Software Package); the build fails when one of its DLLs is not in the package (build.json's
  `torch.mkl.missing`). Some of its parts import what nothing in the package has and are loaded only on request:
  the TBB threading layer (`tbb12.dll`; only `MKL_THREADING_LAYER=TBB` asks for it, and TBB is not taken) and the
  BLACS for MPI (`msmpi.dll`, `impi.dll`; only a cluster program that has MPI loads them). The import check accepts
  exactly those, by file and DLL, each with its reason (`msix_native.UNMET_BY_DESIGN`, build.json's
  `unmet_by_design`); any other import met by nothing, MKL's own included, still fails, and so does a run that
  loaded one of those files;
* what is left out before any run (torch loads every DLL in `torch\lib`, needed or not): a dependency's DLL, other
  than torch's and MKL's own, that no program file of the python folder imports - directly, delay-loaded or through
  an export forwarder, read from their headers -;
* pip installs the requirements and torch's own (its METADATA's Requires-Dist without extras, and the lock's
  `python_requirements`) beside conda-forge's torch, after its dry run showed that it would install no other torch;
  `pip check` must pass and torch's dist-info must still be conda's;
* the checks that stop the build: no file of Intel's OpenMP - a `libiomp5md.dll` or `libiompstubs5md.dll` is LLVM's
  only when its version resource says so or it forwards every function to a file whose resource says so; any DLL
  whose resource says Intel's OpenMP fails, whatever its name -; no import of a `_vcomp_*` function that no file of
  the package exports; every DLL a program file of the python folder imports there or Windows'; `import torch` in the
  package's Python (its error, and what is missing, said at once); and the program's run holds one OpenMP runtime
  (a module that holds an OpenMP entry point within itself; a forwarding file is not one).

Microsoft's Visual C++ runtime is not taken from conda-forge (vc14_runtime, vcomp14): its files there carry the
runtime's end-user terms, which do not allow passing them on, and Microsoft's redistribution list allows its files to
"licensed Visual Studio users". python.org's Python brings `vcruntime140.dll` and `vcruntime140_1.dll` beside
`python.exe` under its own licence (its LICENSE.txt's "Additional Conditions for this Windows binary build").
`msvcp140.dll`, `msvcp140_atomic_wait.dll` and the others torch, numpy, OpenCV and llama.cpp import come from
Microsoft's framework package for packaged desktop programs: the manifest names `Microsoft.VCLibs.140.00.UWPDesktop`
as a `PackageDependency` with the Publisher Microsoft's "C++ Runtime framework packages for Desktop Bridge" gives and
a MinVersion (`tools/build_msix.py`'s `VCLIBS_*`), Windows installs it with the package from the Store (a
sideloaded package needs it installed first), and PACKAGE_LICENSES.txt says under "Not in this package" that its
files are not in the package and its terms are Microsoft's. A packaged process looks for a DLL by name in the
package's dependency graph (the package, then its PackageDependency entries in order) before the folder of its
program and System32, never PATH (Microsoft's "Dynamic-link library search order"); whether the same holds for the
LOAD_LIBRARY_SEARCH flags Python and torch use is not said there, so the workflow shows where each comes from.
Microsoft's rule for mixed binaries is that the runtime must be at least as new as the newest build tools that linked
any part of the program: build.json's `vc_toolsets` names those tools (each file's linker version, from its header,
the python folder's and `app\engine`'s), and `vc_runtime` lists each runtime DLL imported, whether the package holds
it and the runner's version; python.org's `vcruntime140.dll` is compared with the version conda-forge's packages ask
for. Visual Studio ships the framework package (its ExtensionSDKs' `Microsoft.VCLibs.Desktop\14.0`); Microsoft's
documentation gives no download address for it, and its Q&A says the newest Visual Studio ships holds an older
runtime than conda-forge's packages ask for: the workflow says what the runner's holds.

`--torch pypi` builds as before from PyPI's CPU index, torch pinned to the lock's version; the Intel OpenMP checks are
then facts, not failures. The workflow builds that second layout (not packed) after the hooks' step and compares the
two, findings only (`.github/store-package/compare-torch.py`, each layout's own Python started from its folder, the
models the first-run window downloaded): the readers' regions and texts on the synthetic pages (tests/fixtures, whose
texts are invented and may be shown), the same or not and each the same in every round; the sample page translated by
both, counted as the install check counts it; the reading's speed in five interleaved rounds of one process each -
start-up, `import torch`, the pipeline built, each page cold and twice warm - as medians and ranges; and once each,
MKL's documented variations: `MKL_CBWR=COMPATIBLE` on any processor, `MKL_ENABLE_INSTRUCTIONS=AVX2` and `=SSE4_2` on
an Intel processor only (MKL documents them as not available on others), each with the MKL libraries the process
loaded. The job summary has both.

Every .py is byte-compiled. No model, no font, no CUDA file and no NVIDIA library is in it; the build fails on any.
The build writes a marker, `app\taslation-packaged.txt`, and `taslation/packaged.py` is the one place that asks for it:
with it, the models go to the package's own data folder,
`%LOCALAPPDATA%\Packages\<family>\LocalCache\Local\TASlation\models` as its real path (`package_data_dir`: the family
name Windows gives the process, used only when the program folder lies in that package), which every process sees at
that path and Windows removes with the package, while the settings, the translations and the licence record stay in
`~\.taslation`; a first-run window downloads what reading needs, after the
legal notice (`taslation/package_setup.py`, `taslation/ui/dialogs/package_setup.py`: the OCR models with their licence
ticked, the fonts, the layout model and LaMa where Vulkan finds a GPU whose memory holds them beside the other models
(`ocr.place.room_for_page_models`; no tick, their licences said; one that does not come keeps nothing from starting),
the translation model with PLaMo's licence ticked, through `setup_models.py --package-setup`, with
Cancel and Try again from what came); no taslation.toml is looked for in the program folder; no look for a new
version is offered; TCL_LIBRARY and TK_LIBRARY are left out (above). Without it nothing changes.

The identity is a build input: `--identity FILE`, a JSON file with the keys `name`, `publisher`,
`publisher_display_name` and `display_name`, kept OUTSIDE the checkout (the build refuses one inside it), and the
options `--package-name`, `--publisher`, `--publisher-display-name` and `--display-name` over it; what is not given is
the trial's placeholder (`TASlation.Trial`, `CN=TASlation trial`, "TASlation trial", "TASlation (trial package)").
Partner Center's values (Product identity) go there; none is committed. The build checks them against the manifest
schema's rules (the name's characters, length and reserved names; the publisher a distinguished name, which must be
the signing certificate's subject) and writes the identity into build.json, where the workflow's signing reads it.

`.github/workflows/store-package.yml` (a push to a `ci/store-...` branch, or by hand, or called by `lean-torch.yml`
below; the other workflows leave `ci/store-**` and `ci/torch-**` out, so the whole test suite runs on a `ci/` branch of
its own) builds both forms on `windows-2025` and
signs them with a certificate made on the runner and trusted there alone. It installs the trial form and checks, a step
each: what the package's Python sees through the alias (`.github/store-package/probe.py paths`: its package identity,
no file can be made in the installed folders, the models folder the package's own data folder,
`Packages\<family>\LocalCache\Local\TASlation\models`, made and written to by that Python, named the same by a
python.exe it starts, which reads its file and writes one it reads back, both files found from outside the package at
that same path; the engine the package's Vulkan build; where a file it makes outside the package lands, seen from
outside); its isolation (`probe.py isolation`, run with a PYTHONPATH, a PYTHONUSERBASE, a PYTHONHOME and a working
directory holding a torch.py, a taslation package, a sitecustomize and a usercustomize that leave a mark when
imported, the runner's own Python taking them first as the control; the same asked of a python.exe and an alias
process it starts, and of Tcl's library; then, with another Tcl's TCL_LIBRARY and TK_LIBRARY set, whose init.tcl and
tk.tcl fail, the package's Tcl taking them as the control and `python -m taslation gui` started through the alias
showing its window all the same); the models downloaded by the package's own first-run window, used as a person uses
it (`.github/store-package/setup-window.py`, run by the package's Python through the alias with the program's settings
and English: its title, texts and size on the work area, no tick ticked and the button waiting, a picture; the two
ticks ticked only when install-check.yml's licence sentences are in their variables, with the owner's agreement beside
them; the button, PLaMo's agreement recorded "window" on it; Cancel some tens of MB in, the window saying it stopped,
the parts kept and counted; Try again, the parts watched every 2 ms so that none begins anew and no whole file is
written again, a picture while it downloads; the window closing by itself, nothing missing, every OCR file, PLaMo's
file and its licence texts against their checksums, the fonts there, no `.part` left; each part with a time limit, a
failure naming what the window said); the test page translated in the package (counted by install-check's
`translate-page.py`, the package's processes seen with their identity, llama-server's `-m` in the package's data folder
at the path the runner finds it); the window started from its Start entry (a visible Tk window of the package's
`pythonw.exe`, the legal notice, its DPI awareness, one picture kept); the stand-in viewer's scenario c run by the
package's Python (with the checkout's taslation, as the tool insists: window capture and the see-through layer in the
package's context); the window's low-level hooks there (`probe.py hooks`); where each C++ runtime DLL of the
package's process comes from - the framework package, the package's own folder or System32 - and its version, the
synthetic pages read and `llama-server --version` started by the package's Python. Before the install, the framework
package: what the runner has installed and what Visual Studio's copy in the Windows Kits' ExtensionSDKs is (its
signature checked by Windows and by `signtool verify /pa`, its SHA-256, its manifest's identity, the MinVersion its
SDK manifest names), that copy installed when it is newer, then which DLLs and versions the one in use holds, against
the DLLs the package's files import (a check); every name each file imports from them exported by the framework's copy
(a check, `tools/msix_native.py runtime-names`: for every file, loaded in a run or not - a DLL loaded on request, such
as a backend of the translation program, would otherwise fail only then); and as findings, per runtime DLL, the files
linked by build tools newer than the framework's copy, named (decided: the framework's runtime is used all the same;
the package's processes take every runtime DLL from the framework, python.org's copies beside python.exe included, as
the runs show), and with conda-forge's torch `vc14_runtime >= 14.44.35211`; nothing is downloaded. It removes the trial
form - its models folder must be gone with it, and TASlation's state folder stay with all it held -, installs the store
form (no alias, one application in its installed manifest, resources.pri in it), starts its window from its Start entry
with no models and a usercustomize and the rest planted in the user site Python 3.13 looks in (none may be taken; the
legal notice comes, as before), runs the Windows App Certification Kit on it (findings only, never a failure), and
removes it, with what stays in the user's folder said. Last (the runner is thrown away after the job), System32's copies
of the C++ runtime are moved away - a plain process's `LoadLibrary` of `msvcp140.dll` from System32 succeeding before
and failing after is the control -, the trial form is installed again and reads the pages as before with the models kept
outside it (the readers' and the translation model), the same regions and texts and every runtime DLL from the framework
package or the package, then translates the test page as the translate step does (its counts, the translation program
started from `app\engine`); the copies are put back in the step's `finally`, and by the next step should it stop. Only
the check folder is kept as the artifact (with the windows' pictures); the packages are not - but the package for a
submission (below).
`tests/test_store_package.py` checks the build's pure parts, the marker's effects, the first-run window's drive off the
screen with a stand-in download (its stop, a part begun anew named, nothing ticked without the sentences) and the
workflow without running it.

What the kit said of the trial's first form, and of the store form since (the run of 2026-12-16):

| Kit test (its own mark) | Then | Now |
|---|---|---|
| Application count (optional) | failed: two applications | passes: the store form has one; the trial form's second application is the checks' alone |
| Archive files usage (optional) | failed: 8 test data files (.bz2, .gz) | passes: the packages' tests folders and the graph atlas are left out |
| Blocked executables (optional) | failed: 526 messages | fails, 426 messages: the 14 that named a program nothing starts are gone with it; what stays is needed (below) or the word "cmd", "reg", "bash" or "powershell" in a Python source |
| DPIAwarenessValidation (required) | warning | warning: stays, see below |

The Blocked executables that stay, each needed: `python313.dll` (CreateProcess and ShellExecute: subprocess, the
program's own Python and llama-server started as child processes, os.startfile), `DLLs\tcl86t.dll` (Tcl's `exec`;
Tk needs Tcl), torch's `libiomp5md.dll` and `uv.dll` (torch_cpu.dll imports both), llama.cpp's `llama-server-impl.dll`,
`llama-common.dll` and `mtmd.dll` (llama-server's own), and some hundreds of Python sources and their byte-compiled
files that contain those words. With torch from conda-forge this list may change: Intel's `libiomp5md.dll` is gone
(LLVM's forwarding file of that name and `libomp.dll` take its place), `uv.dll` stays if torch imports it, MKL's DLLs
beside `python.exe` and conda-forge's other DLLs in `torch\lib` are read for the first time, and there is no
`protoc.exe`; the package grows by what MKL's separate libraries take (every processor's kernels). Microsoft's Desktop Bridge test page says of this test: "If the flagged file(s) is part
of your application, you may ignore the warning."; the kit marks it optional, and optional tests are informational.

DPIAwarenessValidation reads the program's own embedded manifest. python.org's `pythonw.exe` and `python.exe` declare
no DPI awareness there and call no DPI function themselves; an embedded manifest takes precedence over a loose one, and
the package manifest has no element for it. The clean ways - declaring it in python.org's binaries or a launcher of
our own - mean changing signed third-party binaries or shipping a program of our own, so the warning stays.
TASlation sets per-monitor DPI awareness v2 itself at its start (`taslation.capture.enable_dpi_awareness`, before any
window), and the workflow's window steps read the awareness its windows have.

### Submitting the Store package

From 2.13.0 the store form is what goes to the Microsoft Store. It is the same program as an installation by
install.cmd, but for what a package cannot or need not do (each by `taslation.packaged.packaged`, above):

* no install.cmd, update.cmd, uninstall.cmd or check_update.py in it, no Help > Check for updates... and no daily look
  for a new version: the Store updates the package; doctor's lines and the window's messages name Windows' repair of
  the package, its first-run window or File > Download model where install.cmd's would name install.cmd (the C++
  runtime is the framework package's, so doctor does not look for it in System32);
* Python, PyTorch and the translation program (the engine above) are inside the package; nothing that runs is ever
  downloaded. The first-run window downloads the models and fonts alone (about 0.7 GB of OCR models, 0.05 GB of
  fonts and the translation model, about 1.8 GB, or 2.7 GB for Portuguese (Brazil) and Turkish; on a computer whose
  GPU will run them also the layout model and LaMa, 0.36 GB, which install.cmd's Enter installs there too), and only
  after the person ticks both licences; without those last two TASlation starts all the same, the window comes for them
  alone once - in a package updated from a version that did not offer them too -, and File > Download model opens it
  again. They go into the package's own data folder, which Windows removes with the package.
  Settings and translations stay in `~/.taslation`, as with install.cmd;
* the package's version is pyproject.toml's, A.B.C.0 (2.13.0.0).

The steps, in order:

1. The owner reserves the name in Partner Center (Apps and games > New product > MSIX or PWA app) and reads its
   Product identity page: Package/Identity/Name, Package/Identity/Publisher (`CN=...`) and
   Package/Properties/PublisherDisplayName, and the reserved name as the display name. These are the owner's
   values and steps alone; none is committed.
2. The owner sets them as the repository's Actions variables (Settings > Secrets and variables > Actions > Variables):
   `STORE_IDENTITY_NAME`, `STORE_PUBLISHER`, `STORE_PUBLISHER_DISPLAY_NAME`, `STORE_DISPLAY_NAME` - all four, or none
   (a run with some of them fails its build step). With them `store-package.yml` writes the identity file outside the
   checkout and builds with `--identity`; without them it builds with the trial's placeholders as before.
3. engine-pin.json's `gpu_builds.vulkan` must hold the build's values (from BUILD-INFO.txt of `engine-vulkan.yml`'s
   run), not placeholders, and the ZIP must be had: from the version's release once its asset is attached, or before
   that from the artifact of that run (kept 7 days: a run older than that is started again by a push to a `ci/vk-...`
   branch; its ZIP is taken only when it is the pin's byte for byte).
4. A push of the commit to a `ci/store-submit-...` branch (the push runs `store-package.yml` as any `ci/store-...`
   branch does, with the lean torch: `torch` is `lean` wherever nothing says otherwise - every push, a run by hand
   unless `conda` is chosen, and `lean-torch.yml`'s call -, its wheel the one `tools/lean-torch-lock.json` names,
   downloaded from its draft release by the `lean_wheel` job and checked by size and SHA-256 there and by the build;
   route `lock`). When every step ended well, the identity was Partner Center's and the torch the lock's lean wheel
   (route `lock`; conda-forge's torch or a branch's cache never makes a package to submit), the store form, unsigned, as the build made it before the
   workflow's own signing, is the artifact `store-package-for-submission`, `TASlation-<A.B.C.0>-x64.msix`, kept 3
   days (its size and SHA-256 are in the step's log); the trial form and the check folder are as before.
5. The owner downloads that file and uploads it in Partner Center as the submission's package (Partner Center signs
   it), with the listing, the privacy policy's address (PRIVACY.md on main) and the notes for certification, and
   submits it. The App Certification Kit's run of the workflow (its report in the check folder) shows what the Store's
   own check may flag.

A local build is the same command: `python tools/build_msix.py --out DIR --identity FILE [--torch lean --lean-wheel
DIR --lean-lock tools/lean-torch-lock.json] [--engine-zip FILE]` with the Windows SDK, outside the checkout.

### The lean torch

A trial too: torch 2.15.0 built from its official source release for the package - Windows x64, CPython 3.13, the
processor only - without Intel's oneMKL and Intel's OpenMP runtime, and without what TASlation does not run.
`tools/lean-torch-recipe.json` is the recipe, `tools/lean_torch.py` does each step, `.github/workflows/lean-torch.yml`
runs them on `windows-2025` runners (a push to a `ci/torch-...` branch, or by hand). It is the torch of the Store
package (decided on 2026-12-17): `store-package.yml` builds with it by default, through the lock's wheel.
`tools/build_msix.py` keeps `--torch conda` as its own default; nothing install.cmd installs changes.

* The switches follow what the package runs of torch (the recipe gives each with its reason): the readers'
  convolutions (oneDNN, kept), their float32 matrix products (BLAS), LaMa's FFTs (pocketfft, torch's own without MKL),
  attention and the usual layers; nothing of LAPACK (no `torch.linalg`, inverse, svd, qr or eig in the program, its
  models or transformers' RT-DETR v2), quantization (FBGEMM, QNNPACK), `torch.distributed` (gloo, TensorPipe, MPI,
  libuv), profiling (Kineto, ITT), XNNPACK, NNPACK, the GPU or the C++ tests. Headers, CMake files, protoc, import
  libraries and debug files are left out of the wheel. A selected-operator build is not tried: it would take about
  half of `torch_cpu.dll` away, at the risk of an operator only some pages reach.
* BLAS is OpenBLAS 0.3.34 (BSD-3-Clause), built with clang-cl for every x86-64 processor family (`DYNAMIC_ARCH`, AVX-512
  off as conda-forge builds it on Windows), without LAPACK and without Fortran, so no Fortran runtime comes with it.
  torch then has no LAPACK (`torch._C.has_lapack` false); the build's exercise inverts its matrix only where it has.
  Its work buffer is 32 MiB a thread (`BUFFERSIZE` 20, as numpy's own OpenBLAS is built), not x86-64's 128 MiB: at its
  load OpenBLAS's OpenMP server commits one buffer for each processor thread and the first matrix product one for the
  calling thread (`VirtualAlloc` with `MEM_COMMIT`, never touched), which the first package's run showed as 500 MiB more
  commit charge than PyPI's torch after `import torch` on four threads (2.1 GiB on sixteen). The buffer bounds only the
  columns one block of a matrix product takes, far more than any product here; the wheel's check records the commit
  charge before and after `import torch` and after a product, and OpenBLAS's own word on its build and threads.
  A product of one row or column goes to OpenBLAS's matrix-vector kernel (`GEMM_GEMV_FORWARD`, which OpenBLAS turns on
  for ARM64, POWER and RISC-V alone), as oneMKL does it, in place of its general product, which packs the whole weight
  matrix for each call: the CPT reader decodes one token at a time, and its 2314 products of [1, 768] x [768, 768] took
  489 ms against oneMKL's 260 in the package's profile (revision 4). The wheel's check times the reader's four shapes
  and holds each product within 1e-4 of float64's; the package's profile times them in both torches.
* OpenMP is LLVM's runtime (Apache-2.0 WITH LLVM-exception), conda-forge's llvm-openmp as `tools/msix-conda-lock.json`
  pins it. MSVC compiles torch and oneDNN with `-openmp:llvm` (the recipe's patch of torch's `FindOpenMP.cmake`, as
  conda-forge's patch 0013 but with no way back to `vcomp`) and links LLVM's `libomp.lib`, first on LIB; OpenBLAS uses
  the same runtime, so a process has one pool of threads. Microsoft's own runtime for `/openmp:llvm`
  (`libomp140.x86_64.dll`) is not redistributable, and `vcomp140.dll` is not used. The wheel carries `libomp.dll` and
  LLVM's `libiomp5md.dll`, which forwards every function to it, so the program's thread limit after a page
  (`taslation.render.artwork.openmp_libraries`, `torch\lib\libiomp5md.dll`) reaches LLVM's runtime unchanged. That
  is all the name is for: nothing in the wheel imports it (its check refuses an import of it), and the licences' list
  says it is LLVM's file, not Intel's runtime (`tools/lean_torch.py`'s `FORWARDER_SAYS`).
* LaMa's FFTs: with no oneMKL torch takes pocketfft, and torch 2.15.0 calls it with one thread, where oneMKL used
  every thread (LaMa's 36 `rfftn`/`irfftn` pairs a run), and MSVC builds it without its vector path (pocketfft turns
  it on for gcc and clang alone). The recipe's patches of `SpectralOps.cpp` split each transform over the longest
  dimension it leaves alone - the 192 channels of LaMa's (1, 192, 32, 33) - into one pocketfft call a part with
  `at::parallel_for`, on torch's own OpenMP threads (pocketfft's own pool would meet LLVM's threads still spinning),
  so `torch.set_num_threads` holds (revision 4). With one thread, inside a parallel region, with no such dimension or
  with fewer than two parts of 4096 values the call is one. Since revision 5 each call goes through ATen's dispatch
  (`lean_pocketfft_stub`) to the recipe's own `ATen/native/cpu/LeanFFTKernel.cpp`, which ATen builds once for each
  CPU capability: pocketfft there in a namespace of the capability's own, with its vector path on through the recipe's
  patches of `pocketfft_hdronly.h` (MSVC's intrinsics: 4 floats a step with SSE2 in the DEFAULT build, 8 with AVX in
  the AVX2 build, which a processor with AVX-512 takes too) and the plans of its last 16 lengths kept; complex to real
  over several axes is made in two calls as pocketfft makes it, its temporary from ATen's allocator instead of
  `malloc`. pocketfft transforms every line alone with a plan made from its length alone, its vector path does on each
  lane the operations its scalar path does on one line (no fused multiply-add: MSVC fuses none under `/fp:strict` and
  `/fp:precise`), so every part and every build gives the bits of one scalar call. Proven three times: the configure
  job's probe (`tools/lean_torch.py probe`, before hours of building) compiles `SpectralOps.cpp` and the kernel's
  copies with the configuration's own flags after ATen's code generation, then builds a test of the recipe's
  `LeanPocketfft.h` with each copy's flags and compares 22 cases (LaMa's shapes, one axis, three axes, Bluestein
  lengths, odd lengths, a batch of one, permuted, strided and expanded inputs, `float64`) bit for bit with pocketfft's
  scalar path built with `SpectralOps.cpp`'s flags as revision 4 called it, any difference stopping the run; the
  wheel's check compares one thread and all bit for bit (LaMa's shapes, 1-D, 3-D, odd lengths, a batch of one, strided,
  permuted and expanded inputs, `float64`, `fft2` of real numbers) and the DEFAULT build with the processor's
  (`ATEN_CPU_CAPABILITY=default`), any difference failing it, checks the round trip and times LaMa's 36 pairs with 1,
  2, torch's own and every thread (a finding).
* The MSVC toolset is the recipe's `msvc_toolset` (14.40 now, installed by Visual Studio's own installer where the image
  lacks it; empty means the image's newest): Microsoft asks that the Visual C++ runtime be at least as new as the
  newest build tools of any part, and the Store's framework package Microsoft.VCLibs.140.00.UWPDesktop holds 14.40's.
  The wheel's check lists each DLL's linker version, the runtime DLLs each imports and, where the runner has the
  framework, which of them it holds.
* The run: a configure job (the toolset; the sources checked against the recipe's SHA-256 and size; OpenBLAS built and
  cached; torch configured by CMake alone, printing its summary, every forwarded switch's final value and the licence
  files, and stopping on a value the recipe does not want; then the probe above), then up to three build jobs
  (`lean-torch-build.yml`), one after another: `pip wheel` (scikit-build-core, Ninja, a compile job a core and per
  3.5 GB of memory) with sccache as the compilers' cache, stopped 35 minutes before the job's 6 hours with the cache
  saved, the next job going on from it. Once built, the wheel is completed (OpenBLAS's and LLVM's DLLs into
  `torch\lib`, their licences and torch's NOTICE
  into its licenses folder) and checked (every import of its DLLs in the wheel or Windows'; no import of `vcomp`,
  `libomp140`, Intel's OpenMP, oneMKL or TBB; none of oneMKL's own strings; torch run once) and kept in the branch's
  cache under the recipe's key. Then `store-package.yml` runs with `torch: lean`: the package built with it
  (`--torch lean --lean-wheel DIR`, the checks of conda-forge's torch and no oneMKL string in torch's files), the PyPI
  layout beside it, both packed, and `compare-torch.py --lean`: results, translation counts, speed, memory (working set
  and commit charge) and every model the program can run on the processor, each loaded as the program loads it - LaMa
  (the window and tiled 2 x 2, cold and warm; its FFTs are pocketfft here), the layout model (every query) and the three
  readers (every region of the synthetic pages) - judged by `taslation.mpscheck`'s own comparisons and bounds (LaMa
  within `LAMA_LEVELS`, the layout model within `LAYOUT_PX` and `LAYOUT_SCORE`) and the readers by their texts: with the
  lean torch a model missing or apart fails the job. Where the time goes is a finding beside it (`--profile-out`):
  each layout's threads (`torch.get_num_threads`, `torch.__config__.parallel_info`, the CPU capability), LaMa's 36 FFT
  pairs with one thread, torch's own count and every logical processor, the CPT reader's four products of one row
  (microseconds a call, both torches in one table), and one warm run of LaMa's window and of the CPT reader under
  `torch.profiler` with input shapes, the 15 operators with the most self time in either torch side
  by side in the summary and every operator in `torch-profile.json` of the check folder. LaMa and the layout model come
  from main's models cache, as tests.yml takes it, or from `setup_models.py --skip-ocr` at its pins. The wheel is
  never an artifact; the artifacts are the logs and the facts.
* GitHub keeps a branch's caches for that branch: a following run on it (a new commit pushed, or the run re-run) goes
  on from the last compiler cache, and one that finds the recipe's wheel builds nothing; a new `ci/torch-...` branch
  starts from nothing. Each build job deletes the compiler cache it went on from once its own is saved.
* What lasts beyond the caches' week is one asset of a release of this repository, one release a recipe
  (`lean-torch-<recipe key>`), which a person makes as a draft - nothing here makes a release or publishes one - and
  `tools/lean-torch-lock.json`, which names the wheel: its name, size and SHA-256, the recipe's key and revision, the
  run that built it and the asset's address in GitHub's API (null until delivered). `lean-torch.yml`'s `deliver` job
  puts the wheel of the branch's cache into that release once it is there (never replacing an asset, never a wheel
  built again under the lock's recipe) and writes the lock to commit into its summary; when no such release is there
  the summary gives the `gh release create ... --draft` that makes it. `store-package.yml`'s `lean_wheel` job then
  downloads the lock's wheel, checked against its size and SHA-256 while it comes, and hands it to the package job
  through the branch's cache under its SHA-256, where `build_msix.py --lean-lock` checks name, size, SHA-256 and recipe
  again; a `ci/torch-...` branch whose lock names no address of its recipe's wheel takes its own cache instead, and a
  run with neither fails its build check. A lock that names this recipe's wheel with its address spares a
  `ci/torch-...` run its build. A draft release and its assets are seen only with push access (GitHub's REST API:
  "Only users with push access will receive listings for draft releases"), so the two jobs that touch the release
  have `contents: write` - each runs the checkout's `tools/lean_torch.py` and nothing else, the token only in that
  step, no checkout keeping it - and every other job reads the repository. A published release's asset needs no token.
* Reproducible from: the recipe (each source's release address, SHA-256 and size; the switches; the patches; the
  toolset), the lock's llvm-openmp, `.github/lean-torch/build-requirements.txt` (CMake, Ninja, scikit-build-core and
  torch's build requirements as PyTorch's CI pins them for Python 3.13, hashed), sccache by digest, and the runner
  image, whose Visual Studio, Windows SDK and tools' versions the wheel's `lean-torch.json` records. A change of how
  `tools/lean_torch.py` builds goes with the recipe's `revision` raised, which changes the key.

## The OCR readers on the GPU through ggml

Where torch has no GPU - the lean torch of the Store package, or install.cmd's CPU build with an AMD or Intel GPU -
the three OCR readers and the page's two models (the layout model, LaMa) may still compute on the graphics card: the
engine folder holds llama.cpp's ggml libraries with the Vulkan backend, and `taslation/ocr/ggml/` runs their networks
through them. Nothing more is downloaded, and
there is no setting: `ocr_runs_on` means what it always did ("cpu" keeps them on the processor). On Windows only. With
torch's CUDA, XPU or ROCm build in use nothing of it runs.

MEASURED ON ONE CARD: a GeForce GTX 1660 Ti (6 GB), December 2026. The project
has not measured the speed on an AMD or Intel GPU, nor on another NVIDIA GPU; the check at the start (below) decides on
each computer.

How it goes, at every start:

1. The start's judgement (`ocr.place`) asks for the GPU (`ggml.client.device`): a helper process says the first
   graphics card Vulkan finds, or else an integrated GPU, and its memory in all. None, or a helper that fails: the
   processor, said once in the log.
2. The readers are judged beside the translation model on the card's capacity, at `VULKAN_CHARSPOT_MIB`,
   `VULKAN_NAR_MIB` and `VULKAN_CPT_MIB` and a second process's context. Short of room, CPT and then charspot and nar go
   to the processor, unasked. On an NVIDIA card the capacity is NVML's and the translation model is judged as ever; on
   another maker's the figure is Vulkan's, and the translation model's place stays the translation program's choice.
   The figures are counted from the tensors' sizes, not measured on a card yet (tools/ocr_ggml_bench.py prints what an
   NVIDIA card's used memory rises by).
3. Each reader's network is loaded into its helper and CHECKED ON THIS COMPUTER (`ggml.proof`): three crops drawn in
   memory must read the same as on the processor, and the median read must be faster. A reader that does not pass stays
   on the processor for the session; the log says the two times and why.
4. The crops' usual shapes are readied by passes over empty crops in a thread behind the start (`client.ready`): the
   first pass of a shape may compile the card's programs, which was seen to take up to a second.

The page's models go after the readers, behind the window's start (`ggml.pages.Behind`, from
`Pipeline.warm_page_models`, on a thread below normal priority; every step waits until no page job, detection or
request is under way): each is loaded into a helper of its own, readied (the layout model's programs take some seconds
to compile the first time), and checked against torch's model on the processor - the layout model on a drawn page (the
same boxes that count, sides within 1 px, scores within 0.01), LaMa on a drawn window (within 2 of 255) -, and must be
the faster. UNTIL THEN, AND WHERE A CHECK SAYS NO, the page is read as on a computer without a GPU: no layout model on
"auto", LaMa's fills after the page is shown. A model that passed is in force from the next page on: the window's worker
makes the page models anew (`_job_settings_changed`), and `place.page_gpu` answers yes to everything that asks whether
the page's models have a GPU - `artwork.runs_here` and `later_here`, `ArtEraser.mends`, `budget.seconds_now`,
`devices.stage_devices` -, so that "auto" goes as with an NVIDIA GPU under CUDA. It stays yes after a failure there, as
CUDA's does: that model then runs on the processor for the session, at once (`place.failed`). LaMa's windows of 512 x
512, 640 x 512 and 512 x 640 are readied last; another size's first fill takes longer. Commands (`taslation page` and
the like) do not check the page's models and read as without a GPU; `taslation doctor` runs the checks to say.

What the processor still does there: capturing, the classical detectors, the preprocessing of every model, charspot's
ordering, the tone and paper fills, the lettering; an erase in the region editor larger than the judgement leaves
memory for (`place.lama_room_mib`); the references of the checks; and every model that did not pass or failed.

The layout model is one graph (`ggml/layout.py`), its deformable attention's bilinear sampling written out with
`floor`, a cast and `get_rows`: no way back to the processor between its layers. On 40 pages of the sample
set: no box missing either way; 138 ms a page unit. LaMa
(`ggml/lama.py`) computes its Fourier units as products with cosine and sine matrices; its picture was within 0.043 of
255, in 129 / 440 / 1,105 ms at 256 / 512 / 768 px a side, against 285 / 1,297 / 3,166 on the processor and 53 / 154 /
327 under CUDA. Tried and left: half floats, convolutions through im2col, cut by channels or by Winograd's products -
none faster.

Through ggml an NVIDIA card (told by its name) is woken at a turn, by passes of the layout model, and never kept warm
between the turns: `wake_gpu` "on" does there what "turn" does (`gpuwake.GpuWake.setting`). A rest costs the next work
time there as under CUDA - a read of nar's took 20 ms on a busy card, 31 after 0.1 s of nothing, 54 after 0.3, 110
after 1 and 164 after 3 -, but keeping it warm cost more. Measured on the GTX 1660 Ti with driver 621.47: some seconds
after the load on the card changes (another graph, or work after a rest), the convolutions and products of a pass run
about 20 times slower for 1.5 to 4 s, at full clocks, with the memory resident and plain element-wise work at its
usual speed.

What was observed from outside while a pass is slow (the same card and driver): the card runs at full clocks and is
busy; nothing crosses PCIe, so the memory was not moved out; only convolutions and matrix products are slow, and two
copies of the model are slow alike; a thread of the driver's own (nvoglv64.dll) uses about a processor core during the
pass and just after it, next to nothing otherwise. What it points to: the driver profiling the shaders used most and
building them anew. That is a conclusion from these observations, not NVIDIA's word. What made no difference: the
memory's pressure, the shape, the picture, the gap between passes, the switches of ggml's Vulkan backend, the
pipelines' creation flags, a CUDA context beside it, a small keep-alive work. No switch for it was found.

| `wake_gpu` through ggml | What the pages met |
|---|---|
| kept warm (as "on" under CUDA) | the slow spell at nearly every page: the layout model's pass 1,062 to 1,770 ms, the first bubble after up to 5.2 s; the same with a part of the model as with the whole pass |
| "off" | the layout model's pass 300 to 470 ms after the rest, some 0.2 s more a page |
| "turn" (and so "on") | about one page in 20 meets the slow spell: nar 500 ms a read, the first bubble after 2.3 s |

Why processes of their own: ggml ends the process on some errors (GGML_ASSERT, a lost device), which must not take the
window with it, and a read there asks nothing of the interpreter lock the window's threads share. They are the
program's own Python without a window, import no torch, and are asked over anonymous pipes; crops go from memory to
memory, never through a file, a socket or a log. Every exchange has a deadline (`client.READ_S`, 10 s for a read); a
helper that dies, hangs or answers nonsense costs that crop its read on the processor, and that reader stays there for
the session, as after any failure on a GPU.

Why the readers have two of them: ggml's Vulkan backend computes matrix products in half floats wherever the card has them, whatever
the tensors' type, unless `GGML_VK_DISABLE_F16` is set as the device is opened - for the whole process. charspot's
attention multiplies up to some 7,600, where a half float's step is 4: it needs full floats, and its matrices made
contiguous first (one that is not is turned into half floats all the same). charspot and CPT read in the helper with
the variable (`EXACT`), nar in the one without (`FAST`), its weights as half floats and ggml's own attention.
Measured over the sample set's 1,592 crops: charspot 0 read otherwise than on the processor, the scores within
2.4e-5; nar in half floats 2 (with the prototype). The page's models have a third helper (`PAGE`), in full floats too,
so that a pass of theirs of a hundred milliseconds and more never holds a crop's read.

For tests and tools, the environment variable `TASLATION_OCR_GGML`: "off" starts no helper at all (the test suite
sets it, `tests/conftest.py`), "cpu" has the helpers compute on ggml's own processor backend, without a GPU.
`tests/test_ggml_networks.py` compares every network with torch's that way, where the engine folder and the models are
there. torch's OpenMP and ggml's cannot share a process: a test that needs both starts a process for ggml.

    python tools/ocr_ggml_bench.py                      # every reader on the GPU against the processor, numbers only
    python tools/ocr_ggml_bench.py --readers cpt --limit 200 --busy
    python tools/ocr_ggml_bench.py --readers layout lama
    python tools/ocr_ggml_bench.py --keep-warm layout:0.15 nar:0.15

## The experimental Intel GPU

PyTorch's build for Intel GPUs (`whl/xpu`, torch's device "xpu") is an EXPERIMENTAL choice: install.cmd offers it
only on a computer without an NVIDIA GPU whose display adapters include an Intel Arc GPU with Intel's driver
(`Get-IntelArcGpu`; Arc cards and the Arc graphics of Core Ultra processors, not UHD or Iris Xe Graphics), default no,
and only a person answers it (`Request-IntelBuild`). The project has no Intel GPU, and neither have GitHub's runners:
nothing of it has run on one. What is known comes from reading torch's own `torch/xpu` in the venv (the CPU and CUDA
builds have it too) and from tests with a stand-in `torch.xpu`; the installer's side is tested with a stand-in pip and
torch (`tests/test_install_scripts.py`, the tests with "intel" in their names).

`taslation/torchdev.py` is the one place that says which accelerator the page's torch models use (the OCR readers,
the layout model, LaMa; the translation program chooses its own, its Vulkan build): CUDA as always, the Intel GPU
(`torchdev.xpu`: the setting `intel_gpu` not "off", torch's version with "+xpu", `torch.xpu.is_available()`, no CUDA,
a name and a memory from `get_device_properties(0)`, one sum computed there), the AMD GPU (below), Apple silicon's
GPU for the OCR readers, and for LaMa and the layout model after this Mac's own check of each ("The GPU on a Mac"
below), or none. On a CUDA
or CPU build it only reads torch's version from its package's files, and torch is not imported for it. The tests
stand both experimental GPUs down (`tests/conftest.py`, `no_experimental_gpu_unless_asked`); `tests/test_torchdev.py`
asks for them with stand-ins.

On the Intel GPU the start's judgement (`ocr.place`) reads the GPU's memory in all from torch (`torchdev.total_mib`)
in place of NVML, never asks (what does not fit goes to the processor, the translation model counted but fixed), and
leaves the readers' CUDA graphs out; any exception of a model there - its copy, its load, a run - takes that part to
the processor for the session through `ocr.place.failed`, and `torchdev.failed` writes the error once a part. Nothing
is kept warm there (`gpuwake` needs the layout model on CUDA) and a page has the processor's time budget
(`budget.gpu_up` asks CUDA).

What a person with an Intel Arc GPU should look at first, in `log.txt` (the state folder) after one page:
`the Intel GPU (experimental): <name>, <N> MiB in all, torch <version> (XPU <version>); the page's models may run
there` and `the GPU at the judgement: ...` (where each part was put) say it is in use; `the Intel GPU (experimental)
<name> could not be used (<error>): the processor this session` says it is not, and why;
`the <part> failed on the Intel GPU (experimental) (<error>)` names a part that went to the processor
(`OCR reader charspot`, `layout`, `lama`), with the error to report. Tools > "System..." shows each stage's place, the
Intel GPU as "GPU (<name>, experimental)". `intel_gpu = "off"` in `taslation.toml` puts everything back on the
processor without a reinstall, for a comparison of the same pages.

Not known, as nothing has run there: whether every operation of the readers (manga-ocr's generation), the layout model
(RT-DETR's deformable attention, `grid_sample`) and LaMa (its FFT) has a kernel on the Intel GPU (one that has not
raises, and that part goes to the processor); how much the Intel runtime the build brings takes to download and on
disk; what an integrated GPU's `total_memory` says (it shares the computer's RAM); the times. Measure before any
figure is written down.

## The experimental AMD GPU

AMD's build of PyTorch for its GPUs (ROCm) is an EXPERIMENTAL choice made the same way as the Intel GPU's: install.cmd
offers it only on a computer without an NVIDIA GPU whose display adapters include, with AMD's driver and working, an
AMD GPU whose name is in install.ps1's `$AmdRocmFamilies` (`Get-AmdRocmGpu`), default no, only a person answers it
(`Request-AmdBuild`), never in an update's run; with an Intel Arc GPU there too, one question at most
(`Select-ExperimentalBuild`: the Intel one beside an AMD processor's graphics, else the AMD one). It comes from AMD's
own server, one pip index a GPU family (`https://repo.amd.com/rocm/whl/<family>/`, AMD's "ROCm 7.12.0 preview"
page), as AMD's preview stream: on 2026-12-07 the indexes had torch 2.11.0+rocm7.13.0 for Python 3.10 to 3.13 (and an
older 2.10.0); AMD's production Windows release, torch 2.9.1 for Python 3.12 alone, cannot serve the program files'
Python 3.13 (transformers needs torch 2.6 or newer anyway). No version is pinned. AMD names graphics driver 26.2.2 or
newer for its Windows release. pip is given AMD's index alone, never PyPI beside it: with `--extra-index-url` a
package of the same name on PyPI, torch too, could come in place of AMD's. So where no torch is there the CPU build
comes first (it brings torch's generic requirements), then torch alone from AMD's index (`--force-reinstall
--no-deps`), then a second run without them that adds AMD's runtime packages from the same index (`Install-TorchRocm`,
`Install-TorchRuns`); "+rocm" in the version, `torch.cuda.is_available()` and one sum on "cuda" (`Test-TorchRocm`)
must hold, or the CPU build comes back (`Restore-TorchCpu`) and the installation goes on. The project has no AMD GPU,
and neither have GitHub's runners: nothing of it has run on one. The installer's side is tested with a stand-in pip
and torch (the tests with "amd" in their names in `tests/test_install_scripts.py`), the program's with a stand-in ROCm
build (`tests/test_torchdev.py`).

`$AmdRocmFamilies`, made on 2026-12-07 from AMD's lists of the GPUs each family's index is for, and deliberately
narrow (Windows' adapter name, matched as a whole, to the family):

| Family (index) | Offered for | Kind |
|---|---|---|
| gfx120X-all | Radeon RX 9070, RX 9070 XT, RX 9060 XT | card |
| gfx110X-all | Radeon RX 7600, 7600 XT, 7650 GRE, 7700, 7700 XT, 7800 XT, 7900 GRE, 7900 XT, 7900 XTX | card |
| gfx1151 | Radeon 8050S, 8060S (Ryzen AI Max) | the processor's graphics |
| gfx1150 | Radeon 880M, 890M (Ryzen AI 300) | the processor's graphics |

Not offered: the RX 6000 series and older, the 700M-class integrated GPUs (780M and the like; AMD lists them under
gfx110X-all), the 860M and 840M, the laptop RX 7000 (M and S), the RX 9070 GRE and RX 9060, Radeon PRO and Radeon AI
PRO cards, and any name not in the table. The table could not be checked against an AMD document that maps the names
Windows gives the adapters to the families: a name Windows spells otherwise is not offered (a no, as without it).

In the program (`taslation/torchdev.py`, `torchdev.amd`): the setting `amd_gpu` not "off", torch's version with
"+rocm" (`rocm_build`, read once a process from its package's files), `torch.cuda.is_available()`, a name, its
`gcnArchName` and a memory from `torch.cuda.get_device_properties(0)`, one sum computed on "cuda". How AMD's build for
Windows presents itself was read from torch's own source in the venv (`torch.version.hip` and `.rocm`, the ROCm
branches of `torch/cuda`, `_rocm_init` in `torch/__init__.py` for ROCm's runtime wheels), not seen on such a build: a
ROCm build answers through `torch.cuda` with the device "cuda" and `torch.version.cuda` None. The code does not lean
on more than that: a build that presents itself otherwise finds no GPU there or fails the sum, and the processor
reads, as without it. Because such a build's `torch.cuda.is_available()` would say yes whatever the setting or the sum
said, every "may torch's CUDA be used" goes through `torchdev.cuda` (`devices.cuda_available`, `layout._planned`,
`ArtEraser._device`), which with AMD's build is `amd()`'s answer. On the AMD GPU: the start's judgement reads
`total_memory` as the capacity (NVML knows no AMD card) and never asks; any exception of a model on "cuda" takes that
part to the processor (`torchdev.on_experimental`); no CUDA graphs (`ocr.graphs.wanted`), no keep-warm or wake
(`gpuwake`: "processor"), the processor's page budget (`budget.gpu_up`); the models in fp32 as everywhere; the name of
the translation program's GPU is NVML's alone (`devices.gpu_name`); the translation program keeps its Vulkan build.
Nothing of it changes anything with an NVIDIA GPU and torch's CUDA build: there `rocm_build` is False and every
answer is `torch.cuda.is_available()` as before.

What a person with such an AMD GPU should look at first, in `log.txt` (the state folder) after one page:
`the AMD GPU (experimental): <name> (<gfx...>), <N> MiB in all, torch <version> (ROCm <version>); the page's models
may run there` and `the GPU at the judgement: ...` say it is in use; `the AMD GPU (experimental) <name> could not be
used (<error>): the processor this session`, `the AMD GPU (experimental): AMD's ROCm build of torch finds none through
torch.cuda; the processor` or `the AMD GPU (experimental) is not used: amd_gpu is "off"` say it is not, and why;
`the <part> failed on the AMD GPU (experimental) (<error>)` names a part that went to the processor (`OCR reader
charspot`, `layout`, `lama`). The error log's lines say `<name> (AMD GPU, experimental); <N> MiB in all` and
`torch <version>, ROCm <version> (experimental): <name>`. Tools > "System..." shows the AMD GPU as "GPU (<name>,
experimental)". The installer's log lines: `the AMD GPU build: no GPU after its install` (installed, the check
failed) and `the AMD GPU build of the program files did not download (exit code N)` (a download that failed three
times), each followed by the warning that the CPU build came instead. `amd_gpu = "off"` in `taslation.toml` puts
everything back on the processor without a reinstall, for a comparison of the same pages.

The sizes, measured on 2026-12-08 on the development computer (installing needs no AMD GPU): `install.ps1`'s own two
pip runs in a fresh venv, for each of the four families, brought torch 2.11.0+rocm7.13.0, rocm 7.13.0, rocm-sdk-core
and the family's rocm-sdk-libraries (rocm-sdk-devel is not pulled in). Site-packages in all: 5,185 MB for gfx120X-all,
5,094 for gfx110X-all, 4,225 for gfx1151, 4,220 for gfx1150 - of it rocm-sdk-core 2,038 MB, the family's libraries
1,028-2,336, torch 682-1,040, and about 110 the rest a CPU install has too: `$TorchRocmBuild`'s UnpackedGB 5.2, the
largest. Its DownloadGB 2.1 is added up from the files the index listed on 2026-12-07 (torch's wheel 271-645 MB,
rocm-sdk-core 723, the family's libraries 515-685: at the most about 2.1 GB); pip's byte counts were not logged per
family.

Not known, as nothing has run there: whether AMD's Windows build presents itself as torch's source says; whether the
name table matches what Windows calls each GPU; whether AMD's index serves every requirement of its torch that the CPU
build has not brought (a missing one fails the second run, and the CPU build comes back); whether every operation of
the readers, the layout model (RT-DETR's deformable attention, `grid_sample`) and LaMa (its FFT) has a kernel there
(one that has not raises, and that part goes to the processor); what `total_memory` says on a Ryzen AI processor,
whose GPU shares the computer's RAM; the times. After a fall back to the CPU build, AMD's runtime packages stay in
the program folder (as the Intel runtime does). Measure before any figure is written down.

## The GPU on a Mac (experimental)

On a Mac with Apple silicon TASlation may use the GPU: the translation program's Metal build for the translation
model, torch's MPS for the OCR readers. It is EXPERIMENTAL and NOT VERIFIED: the project has no Mac, and GitHub's
macOS runner has a virtual GPU ("Apple Paravirtual device") on which the Metal build starts and lists its device but
torch's MPS is not available. Nothing of the speed or the correctness on Metal or MPS has been seen on a real Mac;
the models' memory needs below were measured on CUDA and only stand in for figures nobody has. Intel Macs are not
supported (neither torch nor llama.cpp's translation program is built for them; `osys.intel_mac`: install.sh,
update.sh, setup_models.py and doctor say so and stop).

**The one judgement at the start** is the same rule as on an NVIDIA card (`ocr.place`: the capacity alone, judged
once at the start, nothing moved during the session; what other programs hold is the person's business). The GPU has
no memory of its own, so its capacity is read otherwise (`taslation/applegpu.py`): the smaller of Metal's working set
for the default device (``recommendedMaxWorkingSetSize``, the figure llama.cpp's Metal backend gives as MTL0's memory:
4,778 MiB on the runner, whose memory is 7,168 MiB) and two thirds of ``hw.memsize`` - read once a session in the
process through ctypes (`osys.macos.metal_gpu`, `memory_bytes`; nothing is computed or compiled for it, while
``llama-server --list-devices`` took 27 s on the runner). The smallest Apple silicon Mac, 8 GB, counts at most
5,461 MiB (two thirds; what Metal says there is not known to the project); the defaults need 3,450 (PLaMo, the three
OCR readers, the context and the margin) and Qwen in PLaMo's place 4,610, so everything goes to the GPU there unless
Metal says far less, and the start's box (Start on the processor / Quit, no new words) does not come with the
defaults; where it comes, it says what it says on an NVIDIA card. The readers share that one pool with the
translation model: one judgement for both.

**The translation model on Metal.** The pin's macos-arm64 archive (setup_models.py's `--engine cpu`) is the Metal
build (``libggml-metal.dylib`` beside the server: `llama_server.KIND_METAL`, `engine_kind`). Where the judgement puts
the translation model on the GPU (`translate.models.on_gpu`: the Metal build, `applegpu.facts`, not moved to the
processor), it is launched as the CUDA and Vulkan builds are: ``-ngl 99`` and no device named - llama.cpp uses its
one GPU device, MTL0, as it uses the one CUDA device; naming ``-dev MTL0`` would add a launch argument no other
system has, for the same effect. On the processor: ``-dev none -ngl 0``, as everywhere. Its KV cache is q8_0
(`default_kv_cache`, as for the Vulkan build: the pool is shared). A server that does not start on the GPU is served
on the processor for the session, through the same net as on the other systems (`gpu_unusable`); the driver dialog
never comes for Metal's words (`driver_fault_kind` knows CUDA's and Vulkan's alone).

**The page's models under MPS** (`torchdev.mps`, beside the Intel and AMD GPUs above, with no setting of its own:
``ocr_runs_on = "cpu"`` is the way off). Asked once a session on macOS with an arm64 processor: torch built with MPS
and finding it, one sum on the device (`_probe`, as for XPU and ROCm) and, beyond what those two are asked, the
readers' kinds of work computed on "mps" and on the processor from the same small inputs and compared within 1e-4
(`_sanity`: matrix products, softmax, layer norm, convolutions dense and depthwise, unfold, bilinear grid sampling,
attention with a mask, einsum, argmax, bytes made floats). Not built or not available (the runner): the processor,
one INFO line, no error. A failed sum or check: one WARNING, the processor for the session.
``PYTORCH_ENABLE_MPS_FALLBACK=1`` is set before torch is imported (`torchdev.prepare_environment`, from
`torchdev.use` at the start of the window and of every command, and of `tools/openmantra_eval.py`), so an operation
MPS lacks runs on the processor instead of raising. It is not in the update's guard variables: the updater is
Windows' alone. Model by model, until a real Mac has shown otherwise:

* the OCR readers (charspot, nar, CPT): on the GPU. Their work is what `_sanity` checks; fp32 as on CUDA (no half
  floats, no bfloat16); the page's bytes copied over as bytes and made floats there (as on CUDA since 2.5.3); no CUDA
  graphs (CUDA's alone; `readers_graphs` counts none); one read or copy at a time on the device (`torchdev.serial`,
  from `ocr.place.DeviceModels`), as torch makes no promise for MPS work from several threads at once and a crash
  there would end the process. Any exception there takes the readers to the processor for the session through the
  experimental GPUs' net (`on_experimental`; `the <part> failed on Apple silicon's GPU (experimental)` in the log once).
* the layout model and LaMa: on the GPU only where THIS Mac has shown, with the real model, that the GPU gives what
  the processor gives (`taslation/mpscheck.py`, below), on the processor until then. The layout model's deformable
  attention samples where the model's own offsets say (``grid_sample`` with zeros outside, beyond what `_sanity`
  vouches for), and a box gone wrong loses bubbles on every page, a fault no net catches; LaMa's Fourier convolutions
  compute in complex numbers (torch.fft's rfftn and irfftn on complex64), which MPS took up late and not for every
  shape. On the processor LaMa erases after the page is shown (`artwork.later_here`), so the page does not wait for it,
  and the layout model, which on "auto" runs beside an erase at once alone, does not run; its batch norms are folded
  for the processor as on any computer without a GPU, and left unfolded on the GPU (an experimental GPU's way).

**This Mac's own check of LaMa and the layout model** (`mpscheck`). The rule: a model runs on the GPU in a session
only where a pass of its check was remembered BEFORE that session, under the key it has now - the system's version
and build (`osys.macos.system_version`, from ``kern.osproductversion`` and ``kern.osversion``), torch's version, the
GPU's name and the model's files (names, sizes, SHA-256; a file whose size and modification time are those remembered
is not read again). Any of them changed - an update of macOS or of torch, another Mac, another model file - and the
model is checked again. The session's answers are settled at the first ask and kept: nothing moves in a session.

* *When it runs*: behind the reader, once a session per model, in the window's warm-up of the page's models
  (`mpscheck.Behind`, appended by `Pipeline.warm_page_models` after the session's own models; the warm-up's thread
  runs below normal), on model instances of its own. A pass counts from the next start. Chosen over a check at the
  load, before the first use, because the one judgement at the start comes before any model is loaded (its box asks
  before anything is in memory) and a check needs both copies of a model loaded and run: at the load it would either
  come after the judgement, which could then not count the model where it goes, or move both loads before the
  judgement and hold the start - for a cost on a real Mac nobody has measured (the GPU's half compiles Metal's kernels
  for every operation it meets the first time) and that comes again after every update of macOS or of torch. Behind,
  the judgement stays the one place that places the models, reading the remembered pass as one more fact of the
  computer, the same at every start; the first session after a change runs as the Mac build did before (LaMa after
  the page, no layout model). The GPU's half holds the GPU's lock (`torchdev.serial`) for one model's load and run:
  a page reading on the GPU meanwhile waits for that at most, once per key.
* *The inputs* (numpy's arithmetic alone, no font, nothing of a book, the same bytes on every computer): LaMa one
  window of 256 x 264 px (`artwork.SMALLEST`, the smallest window the erase runs it on, and not square, so its Fourier
  units meet an odd width, 33 after three downsamplings, which ``irfftn``'s ``s=`` rebuilds - with the ortho norm the
  model uses) of a tone, a gradient and strokes with an elliptic hole, compared as the network gives it before it is
  made bytes (`render.lama.LamaInpainter.raw`, taken to levels by `run`'s own arithmetic); the layout model one page of
  900 x 640 px with three outlined bubbles holding columns of crosses and a toned panel - 3 bubbles and 3 texts over
  0.84 on the processor - compared query by query (`LayoutModel.raw`: every query's best score, class and box).
* *The bounds*: LaMa every value within 2 of 255 levels (`LAMA_LEVELS`); the layout model: the processor found a box
  of 0.5 or more, every query either side keeps (0.05, the model's own `LOW_SCORE`) of the same class, its box within
  0.05 px (`LAYOUT_PX`; the pipeline keeps boxes to 0.1 px) and its score within 0.001 (`LAYOUT_SCORE`); a value that
  is not a number, an exception or a bound exceeded fails. What they stand on, measured 2026-12-08 on the development
  computer's processor with the real models and these inputs: float32 against float64 LaMa 0.00038 levels at the most
  (9 of 202,752 values one level apart once made bytes), the layout model 0.00004 px and 2e-7 in score; one thread
  against eight (another order of the sums) LaMa 0.00023 levels; the layout model folded against unfolded 0.00009 px
  and 1.2e-7. The 2.5.3 round found the detector's boxes on CUDA within 0.00031 px of the processor's; how far CUDA
  lies from the processor on these two inputs was not measured (no GPU runs for it). The bounds sit orders of
  magnitude above that noise and below anything a page would show: float noise a thousand times the processor's own
  moves a level by one at most, while an operation that computes wrongly - a spectrum off by a bin, a padding off by
  a pixel - moves many values by tens.
* *What is said*: a pass, one INFO line (`LaMa computes on Apple silicon's GPU (experimental) as on the processor
  (at most N of 255 levels apart, ...): on the GPU from the next start; the check took X s on the processor and Y s
  on the GPU, loads included`); a failure, one WARNING line naming the model and by how much (`... computes otherwise
  on Apple silicon's GPU (experimental) than on the processor (...)`) or why (`... could not be checked on Apple
  silicon's GPU (experimental) (<error>)`), the model on the processor, the next session checking again. Nothing more
  reaches the reader than the experimental paths say. At the next start a remembered pass is said once (`... passed
  this Mac's check there before; on the GPU this session`).
* *The file*: `mps-checks.json` in the state folder, plain JSON like `timings.json` - per model the key, the date, what
  was found and the seconds; a pass rewrites it whole, a failure writes nothing. Never exported
  (`backup.NEVER_EXPORTED`), gone with the data folder at the uninstall; deleting it only makes the next session check
  again.
* *The judgement* counts the two models on the GPU only with a pass (`ocr.place.page_models_on_gpu`, at their CUDA
  figures, LaMa 680 or 970 MiB and the layout model 360), and only where they fit beside the rest: where one would make
  the start short it stays on the processor, said at INFO, the layout model first, then LaMa
  (`ocr.place._room_for_checked`) - a pass never brings the start's box or sends the readers to the processor, which
  `TO_PROCESSOR` would move before them. On the 8 GB Mac with PLaMo all of it fits (3,450 + 970 + 360 MiB of 5,461:
  off Windows the screen's height is not read, so LaMa counts its tall figure); with Qwen in PLaMo's place (4,610) the
  layout model stays on the processor there, and LaMa too where Metal says less than two thirds of the memory.
* *The page's flow* follows where LaMa runs this session, not whether the computer has a GPU: with LaMa on the GPU
  (`artwork.on_apple_gpu`: a pass and the plan keeping it there) the erase runs at once with the GPU's window sizes and
  pixel budget, as on CUDA, and the layout model beside it on "auto"; without, the erase comes after the page. A
  failure there at run time takes LaMa to the processor at once for the rest of the session, as on CUDA.
* *What it costs*: on a Mac, not known. The processor's half on the development computer (8 threads, torch 2.14.1):
  LaMa 0.29 s a run, 0.7 s with its load; the layout model 0.45-0.6 s a run, 4.6 s with its load and the first import
  of transformers (that import is paid once a session anyway where the layout model runs). The GPU's half adds as
  much again or more the first time (Metal's kernels compiled); `tests/test_mps_check.py` prints the processor's half
  of every run as a notice.

A page has the processor's time budget (`budget.gpu_up` asks CUDA). **Nothing is kept warm** (`gpuwake`: it needs the
layout model on CUDA - "mps" is not; no measurement says Apple silicon's GPU is slow to wake), and **no NVML** is asked
(`devices._nvml_first` answers none off Windows and Linux): no driver row on the System page, the GPU named as Metal
says it, the translation program's release named "(Metal)", no CUDA note under the stage list
(`system_page.first_notes`). `taslation doctor` adds one line: `Apple silicon's GPU (experimental): <name>, <N> MiB
counted for it (...)` or `Apple silicon's GPU: none here (...)`, and under it a line per model on the check
(`mpscheck.describe`: passed on its date and on the GPU, or no pass under this system, torch and model, or not
installed, or MPS not usable here).

**Tests.** `tests/test_apple_gpu.py` stands in for all of it on every system (the capacity's arithmetic with made-up
memory, the read once and never off a Mac, the Metal build's launch arguments, `on_gpu`, MPS asked never off a Mac,
the unavailable path without a warning, the failed sum and check, the readers and CPT placed on "mps", the lock, a
failure there going to the processor, the variable set before torch's import in a child Python, the judgement on an
8 GB and a 4 GB Mac, the System page's rows); on the macOS runner it also reads the real Metal device and asks the
real `torchdev.mps()` (not available there: the processor, no WARNING allowed). `tests/test_osys.py`'s
`test_the_engine_installed_from_the_pin_lists_metal_s_device_as_taslation_counts_it` (with the pinned engine installed,
macos-core.yml) runs ``--list-devices`` as TASlation starts the server and checks that MTL0's name and MiB are what
`osys.macos.metal_gpu` reads. No translation model is downloaded on the runner for it, so nothing is translated on
Metal there. `tests/test_mps_check.py` stands in for this Mac's check of LaMa and the layout model on every system:
the inputs and the bounds, the comparisons, the check with stand-in models and a stand-in "mps" that computes alike,
beyond the bound, raises or gives values that are not numbers (one WARNING each, nothing written), the pass counting
from the next start alone, each change of the key (macOS, torch, the GPU, a model file's size or bytes) checking
again, the file's leave-outs, the warm-up that runs the check once, the judgement with and without passes and where
they do not fit, where the models and the erase then run; with the real models installed it runs the check's
processor's half twice (the layout model's second copy unfolded) and prints its seconds as a notice; on the macOS
runner it asks the real `torchdev.mps()` (not available there: nothing due, checked, written or warned).

**What a person with an Apple silicon Mac should run** to verify (and report, with the Mac's model and memory):

1. `taslation doctor`: the line `Apple silicon's GPU (experimental): Apple M..., <N> MiB counted for it (the smaller
   of Metal's working set, <W> MiB, and two thirds of the memory, <M> MiB)` and under it a line for LaMa and one for
   the layout model (at the first start: `no pass of this Mac's check under this system, torch and model; on the
   processor - ...`); under "Where each stage runs" the reading on "GPU (Apple M..., experimental)", detection and the
   erase on the CPU, the translation on "GPU (Apple M...)"; the translation program's lines without an error.
2. `log.txt` (the state folder) after one page: `Apple silicon's GPU (experimental): <name>, <N> MiB counted for it,
   torch <version> (MPS); the OCR readers may run there` and `the GPU at the judgement: ...` say it is in use;
   `Apple silicon's GPU (experimental) could not be used (<error>): the processor this session` says it is not, and
   why (the error is what to report); `the <part> failed on Apple silicon's GPU (experimental) (<error>)` names a
   reader that went to the processor. Then, within a minute of the window's start, the check of the two page models:
   `LaMa computes on Apple silicon's GPU (experimental) as on the processor (...): on the GPU from the next start; the
   check took X s on the processor and Y s on the GPU, loads included` and the same for the layout model - or a
   WARNING that one `computes otherwise` (by how much) or `could not be checked` (why). Report those lines whole: the
   figures in them and the seconds are what nobody has yet. `mps-checks.json` in the state folder holds what was
   found (no book in it). Quit and start again: `LaMa and the layout model passed this Mac's check there before; on
   the GPU this session`, doctor's lines saying `passed this Mac's check there on <date>`, "Where each stage runs"
   with detection and the erase on the GPU, and `the GPU at the judgement: ...` counting `lama 970` and `layout 360`
   (or a line that one stayed on the processor for the room). A page then: the erase at once, not after the page; the
   seconds of the first lettered line and of the whole page beside those of the first start (the processor's).
3. One page: `taslation translate <a page image of your own> --json` twice, once as installed and once with
   ``ocr_runs_on = "cpu"`` and ``translator_device = "cpu"`` in `taslation.toml`: the Japanese lines must be the same,
   the translations close (the model samples), the seconds of each run noted.
4. The sample pages (OpenMantra, `python tools/fetch_openmantra.py` once): `python tools/openmantra_eval.py --seed 1
   --dump gpu.jsonl --out gpu.json` and the same with `--processor --dump cpu.jsonl --out cpu.json`. Detection runs
   where the same check put it in both (`--processor` moves the readers and the translation model alone), so its
   numbers must be equal; the CER and the Japanese lines in the two dumps should be the
   same (a line read otherwise on MPS is a finding to report, with the lines: the self-check allows 1e-4, which can
   turn a close choice of a letter); chrF close (Metal and the
   processor sum the model's numbers in other orders, so a seed draws alike only on one of them; `compare_runs.py`
   with `--runs 3` for a fair look); the seconds per stage the figures nobody has yet.

## The GPU computer's checks on GitHub's runners

`.github/workflows/gpu-checks.yml` runs the two checks that need the developer's computer for their timings,
`tools/standin_e2e.py` and `tools/openmantra_eval.py`, for their verdicts on GitHub's Windows runners
(`windows-2025`: 4 processors, 16 GB, no GPU, so the OCR, the layout model and PLaMo run on the CPU). The GPU computer
keeps only the timing figures (the stand-in's times from the sharp frame to the finished page, the benchmark's seconds
per stage and tokens a second); what must hold on any computer is judged on the runners. It runs for every push to a
branch named `ci/...` (one push starts it, `tests.yml`, `linux-core.yml` and `macos-core.yml`) but `ci/promo-...`, `ci/store-...` and `ci/torch-...`
(below), for a push to `main` (the caches alone, see below), and
when started by hand (Actions > GPU checks on runners > Run workflow), with inputs: which checks (both, stand-in,
benchmark or none), the stand-in's groups and the benchmark's titles, the benchmark's `detect_model`
(`on`, the layout model, as a GPU computer's default has it) and pages, the stand-in's `--wait-done` cap (90 s; 0
runs the scenarios as written), `--timeout` (600 s) and `--cancel-soft-ms`, and the runner's screen (1920x1080 for
the session where the display offers it; the job's summary says which it had).

The translator is the one TASlation starts itself (llama.cpp's server, on a free loopback port with a key of its
own), installed as `install.ps1` installs it: by `setup_models.py` with the installer's own switches, so that there
is one way to install it. The job `prepare` plans the jobs and looks for four caches:

* the translation program, `engine` (`setup_models.py --engine cpu --brief`: the CPU build of the release
  `engine-pin.json` pins, from llama.cpp's GitHub releases, checked against each file's size and SHA-256 there,
  unpacked with the installer's record `engine-installed.json`; nothing of it is started in `prepare`), keyed
  `engine-<tag>-cpu-<the first 16 digits of engine-pin.json's hash>`;
* the translation model, `models/translators` (`setup_models.py --models-dir models --translator-for English --brief
  --plamo-agreed TASLATION_AGREE_PLAMO_LICENCE`: PLaMo 3 Translate 2B's file at its pinned revision, checked against
  its size and SHA-256; its licence agreed through `TASLATION_AGREE_PLAMO_LICENCE` in that step alone, with the
  owner's agreement written beside it, as in the install check), keyed `translator-plamo-<the first 16 digits of the
  SHA-256 taslation/translate/models.py pins>`;
* the models folder (`models-<setup_models.py's hash>`, kept before the translation model comes into it, so that its
  cache never holds it) and pip's downloads (`pip-Windows-py3.13-<pyproject.toml's hash>`; `tests.yml` reads those
  two as well).

The first two have no fallback key: another release or another model is never taken for the pinned one. A run on `main`
makes the caches: a `ci/` branch reads main's (GitHub lets a branch read the default branch's caches), saves nothing,
and its `prepare` stops at once with an error naming what is missing when main has not made them. A `ci/` branch that
changes `engine-pin.json` or a model's pin before `main` has it puts `[caches]` in the message of the commit it pushes:
its `prepare` then makes what is missing with the very steps a run on `main` takes (`MAKE_CACHES`; each only when its
lookup missed, the models only when no models of main's serve, pip's downloads never: the jobs take main's newest by
their prefix) and keeps it in the branch's own scope, where that run's jobs find it. It costs the downloads once per
branch (a new `ci/` branch sees no other branch's caches), up to some 3 GB with PLaMo's file and the models. GitHub
deletes a cache not used for 7 days; a run started by hand on `main` (checks none) makes it again. Each job restores
the models, the translation program, then the translation model into the models folder;
`.github/gpu-checks/helpers.ps1`'s `Get-EngineFacts` fails the job when the program's folder holds no
`llama-server.exe` or no installer's record, and puts its release, its build and its size among the run's facts.

Then thirteen stand-in jobs (the scenarios in groups: c-a-b; d-e-x-f2, e turning back to d's pages; k5-k1-k2, k's
three paces; and of those by their names only, the ones a runner's one monitor can show: tab1-...-tab6, another tab
shown; r1-...-r8, the window resized, r6 maximised on the primary monitor, as the tool may on a runner,
`GITHUB_ACTIONS`; s, the page slid with the pointer; h, with `--start-behind cover`; m0-m4 need a second monitor;
c-a-b-editing, c, a and b again in editing; g-see-edit, editing on the page measured with `--see-edit` on the
first page done, then g's one page held long; and tab0-pick and tab0-pick-plain, tab0 with the window picked in the
viewer chooser while the stand-in's other tab is in front - made-up Japanese lines, grey bars -, judged on nothing of
that tab read or learnt and the right pane's line that it shows no page of a book (both tabs are pale pages the window
waits out as pages still loading, so the line comes after PICK_NOTHING_S, and tab0 begins no sooner after the pick:
`Director.pick_waited`); and fg-keys, scenario fg in editing with `--chooser --book-asked` (the viewer chooser and
the start's dialog for the book's name answered as a person would, then a turn), judged on where the keys were; and
bw-walk, scenario bw in editing with `--chooser` at 1900 x 1000 (a book's first five screens, `tools/book_screens.py`,
in a font's made-up lines, on the dark profile with no bars nor arrows, the stand-in's band 3 px into the capture area
set by hand), judged on each screen read and translated, no frame read as one with no page, no trial nor "no page"
said (the stand-in is known by its area), the panes never over the page (looked at once a second against the
window's ground, but not while they move to a new one: placed by it at the window's next tick and drawn after that,
a pane beside the page before lies over a wider one meanwhile, `SeeWatch._placed`), every patch on show, what was
read with low confidence left as drawn and each screen's page inside its time budget, its stages' seconds summed
(`run.book_walk`; the summary's table gives each screen's most seconds by stage); each with `--wait-done`, which
holds no rest of k; seven at a time).
Each group states its role in `STANDIN_GROUPS` - Reader mode, the tool's own, or editing (`--editing`: where
TASlation starts for a new book), judged as a criterion of its own -, the stand-in's size - the tool's 1300 x 900
leaves no room for the side panes beside a spread, so the groups whose criteria look at the panes (the tabs, the
resizes, s, h) run at 1900 x 1000, the others at the tool's size, as the GPU computer's timings have it - and what
it measures besides (`measure`: "edit" runs `--see-edit` in place of `--editing`; "pick" and "pick-plain" run
`--chooser --standin-start-tab japanese` or `plain`). `--see-edit` runs there and
nowhere else: the region editor its double click opens takes the keys, which a runner has no person's window to
take them from; with it (and with `--see-add`) the first scenario is released only once the measure is over, so
that no turn comes under its drags and the jobs they start. And five
benchmark jobs (a title a job, `--series`; at most five at a time) run beside `tests.yml`'s eight, each restoring the
caches, fetching OpenMantra from its publisher (never cached, never uploaded) and starting the translation program as
TASlation starts it (`openmantra_eval.py` starts the engine before the first page and stops it at the end; its record
and log in the step's scratch `TASLATION_STATE_DIR`; the results' `translation.server_started.launch` and the job's
summary say the server's command line with file names alone, the sampling each request sends and the backends and
processor lines its log names, so that two runs that score differently can be told apart). The stand-in jobs'
window starts its own as in a person's session, and their summary fails a run that left one. Scenario k runs in a
short form there, `--k-turns 6 --k-read 3` (6 pages flipped past at each pace, 3 read back): each pace waits until
the backlog has nothing left, and on the CPU a caught page takes some 20 to 30 s to read and translate, so that 20
pages at the 2 s pace would take near the scenario's `--timeout`. A stand-in
job fails when a criterion of correctness fails, and only then (`.github/gpu-checks/summarise.py`'s `correctness`: the
run went through, the window chose the stand-in alone, nothing was kept or shown from a frame that was not the sharp
one where the sharp frame came in time, no request was sent for nothing outside x and k - in k only page jobs' asked
before their frame was confirmed and dropped as the page was flipped past, none on a soft frame, none of the
backlog's -, a page translated at rest came back without a request, no rested page was left unfinished with the
window at rest, the narrow window's page was read at its new size, the
backlog held no frame after its read and, the window at rest at the end, nothing at all and no screen told at work;
while another tab showed no page job on a frame of it, nothing asked, stored or learnt of it, no lettering and no mouse
taken over it a second after its title came, the right pane's line, the book's tab followed into its own window;
while the window was sized with the button held no job and no request, at no look a side pane outside the window,
each pane back at rest or hidden for want of room; no side pane hidden on a slide; both panes on the screen once the
stand-in was back in sight, and there they stayed; with `--see-edit` a region of a page done found and the overlay
taking the mouse over it, a click choosing it with no editor, a double click opening its editor on it, the drags,
the plate and the rectangle handed over as what they are, a click on the empty ground choosing, opening and
changing nothing, the Delete key's message dropping the region chosen as a change of the history and the key let
go of after, a press on the page with another program in front making the stand-in the window in front and one on the
empty ground doing nothing else; in fg the start and the turn looked at, after each the window in front the viewer's,
its page with the keys, unless a dialog of TASlation's was open, and the stand-in's page saying where its keys were,
...); what depends on the computer's speed is reported beside it (`speed`: rests too short for a page,
holds at their cap, pages left half done, ...; for k the pages caught, how the pages read back began and their first
bubble, the time the backlog took to empty; editing's times, `edit_figures`: the jobs a drag, a place typed or a
rectangle start, the Delete key held, which needs the stand-in really in front), with what each scenario was meant
to show and whether it still did. The step "The verdict" starts its Python again - after 5 s, at most three tries,
each said by a warning - when, and only when, it could not start at all (exit code 0xC0000142, the process could not
initialise, and nothing written): that happened three times in eight runs, right after the stand-in's run had ended;
a verdict's own failure is never tried again. A benchmark job
fails when its title's F1, CER or chrF leaves its tolerance around
the runners' own figures in `.github/gpu-checks/benchmark-expected.json` (a run of fewer pages or another
`detect_model` is not compared). The expected figures were taken with the translation program TASlation starts (the
release `engine-pin.json` pins, its cpu build, the launch and sampling the file's note says, seed 1): the chrF is
the mean of three runs (2026-12-02), each run's own figures kept beside it (`seen`: F1 and CER the same in all three,
chrF up to 0.42 apart on a title, which follows the runner's processor - the same launch and requests in every job;
`openmantra_eval.py`'s `server_started.launch` says the backend and processor lines of each run), the pooled chrF
the titles' weighted by their lines. The figures the earlier server gave (Ollama v0.40.17, before 2.0.0: chrF 38.96 /
43.69 / 44.32 / 41.7 / 38.01, pooled 41.2) are kept as history (`measured.earlier`). The tolerances stay as they are
(2.0 chrF a title, 1.0 pooled) until more runs show the spread. The job `Summary` joins
the titles (`tools/openmantra_merge.py`), compares the pooled
scores with the expected ones, and puts every job's minutes (waiting, setting up, the run, after it: GitHub's step
times), both checks' verdicts and tables and the repository's caches against GitHub's 10 GB on the run's page. The
artifacts are the tools' reports, their console output and the summaries, numbers only, never the stand-in's pictures.
The one exception is a stand-in job's `evidence-<group>`, kept for one day: when another program's window is first in
front or a side pane is first hidden as covered, `tools/runner_evidence.py` keeps a picture of the whole desktop (at
most 1280 px wide, at most two a run) with a listing of its windows and processes, and the picture shows the runner's
own desktop and the stand-in viewer with the public sample pages (those of the README's recording). It runs only
where GITHUB_ACTIONS is true and the workflow passes `--evidence-dir`, never off the runners: on a developer's
computer the screen is the person's own and is never captured. The runner image leaves windows on the desktop
(measured 2026-12-02: a Windows Terminal window started beside the runner's agent, which some machines have in front
where the side panes of a viewer on the left half would be, a console window and the Performance Options dialog of
SystemPropertiesPerformance.exe). With `--tidy-runner-desktop`, again only where GITHUB_ACTIONS is true, the tool
minimises exactly those kinds of window - and only ones there before the run began, of neither the run nor the
stand-in's browser - before the scenarios, recording each in `runner_desktop` (class, size, program), so that a window
that comes later is still judged. A window minimised without activation keeps the foreground it had (ci/see-30,
2026-12-03: the minimised terminal stayed in front past the keys' first look in scenario fg), so when the window in
front is one the tidy minimised, the tool then gives the foreground to the stand-in's window (the desktop's when there
is none), as TASlation gives the viewer the foreground, and records to which. One of those windows in front while
still minimised is "tidied" to the keys' look (listed with its moment, not a fault, no evidence taken); any other
process's window, one of those shown again included, is "other" as before.
The stand-in job of the resized window (r1-r8) twice ended so that from the end of the tool's process on no process
could start in that session (0xC0000142 for the verdict's pwsh and for the uploads' node: ci/linux-26 and
ci/linux-32), and nothing after the step was kept. So the stand-in jobs pass `--resource-probe`, again only where
GITHUB_ACTIONS is true (`tools/runner_resources.py`, measurement alone): the tool prints to its console, each line
beginning "resources:", what the session holds - USER and GDI objects (now and at their peak) and handles of the
tool's process (TASlation's window runs in it), its other children, the engine, the stand-in's browser (summed, and
its largest process) and the session (summed, and GetGuiResources' GR_GLOBAL totals); the desktop's top-level and
message-only windows, with the window classes of the run's own processes counted (class names, never titles); the
session's processes and which came and went; the commit left; SM_SHUTTINGDOWN; the window station, desktop and input
desktop; and two starts of a program with no window (`cmd /c exit 0`, the Python asking user32 for the desktop's
window), their exit codes and ms. A probe is taken at the start, after each segment (the hover scene too) once the
window is at rest - the next segment held until it is done, 5 s at most (`Director.probe_hold`), never inside a
segment -, after TASlation, the engine and the browser are closed, and as the process's last act (an atexit handler
registered before TASlation's), then a table of the changes from probe to probe; the "exit" probe also names the
session's winlogon.exe, sihost.exe, csrss.exe, explorer.exe, dwm.exe, fontdrvhost.exe and ctfmon.exe that were there
at the start and are gone. Where a start fails, the whole probe and the last 5 minutes of the System and Application
event logs (read in the tool's own process with ReadEventLogW) follow at once. A look costs some 10-60 ms, the two
starts some 150 ms (measured on a developer's computer, 2026-12-09; the runner's are in each line: "look", "starts").
The probes of ci/linux-33 found the stand-in browser's close ending processes by a list of numbers taken earlier: in
every run one of the numbers named a process that had ended in the meantime, and the list itself was a tree by parent
numbers alone, which takes in a desktop process whose parent ended long ago (winlogon.exe, csrss.exe, explorer.exe)
when the browser is given that parent's old number. So a tool now ends a process only through `OwnedTree`
(`tools/standin_viewer`): the browser it started is held open from its start, and at the close each process listed
under a held one is held as well when it was made after that parent and before the list, runs the program the list
names and is in the tool's session; the ending, through those handles, is only of those still running the browser's
program in the tool's session, their creation time read again. The numbers of the former list are looked at and said,
never ended; with the probes on, every process the close looked at is one line ("the browser's close, process ...":
held or not proven the browser's, creation time matched, in the old list, and "THE OLD CLOSE WOULD HAVE ENDED IT" for a
process of that list still running that is not the browser's). The headless check (`tools/standin_selfcheck.py`)
closes its browser the same way.
`tests/test_gpu_checks_workflow.py` checks the workflow without running it.

The promotional video's drawn and compare beats and the light beat's processor take can be recorded on runners when the
developer's computer cannot give a recording its screen: a push to a branch named `ci/promo-...` starts
`.github/workflows/promo-record.yml` alone (`tests.yml`, `gpu-checks.yml`, `linux-core.yml` and `macos-core.yml` leave
those branches out; a workflow not on `main` cannot be started by hand). Its job runs once for each beat, each on a
runner of its own (a matrix of `drawn`, `compare` and `light-cpu`, with `fail-fast` off: one that fails leaves the
others going). It prepares as the stand-in jobs do (main's caches read, nothing saved; the sample pages from their
publisher; the screen at 1920x1080), prints `--dry`'s plan and runs `promo_video.py features-record --beat drawn` (or
`--beat compare`, `--beat light-cpu`) with `--standin-monitor 1` (the runner's one monitor; the tool's default stays 2),
`--timeout 600` for the window's first rest, `--tidy-runner-desktop` (the image's terminal, console and dialog do not
count against the stand-in's clean 1500x900 place, as the run minimises them before its checks begin; any other window
there still refuses it) and `--evidence-dir` (a picture of the desktop when the place is not clean); then `features
--only --with drawn=...` (or `compare=...`, `light-cpu=...`) `--stills ... --stills-only` and the MP4. Every wait of the
takes ends on its state, at the most a slow computer's (`DRAWN_WORK_S`, `DRAWN_FOLLOW_S`: the page waited for until it
shows the editor's newest change; Compare's rows waited for until the model has answered, the model asked seven times on
the processor; `LIGHT_PAGE_S` a screen), and the drawn and the compare beat show each moment from just before it, so the
waits are never on the screen. The light beat's take there is the processor's (`--beat light-cpu`; the runner has no
GPU): it is the proof that the take works, and its beat is its card with that column alone (no card memory read, none
shown) and its scene; the GPU's take, its column and its scenes are recorded on a computer with a GPU. The MP4 is Media
Foundation's, which a Windows Server may lack: that step may fail without failing the job, and the MP4 is then made from
the recording on a developer's computer (the render opens no window). The artifacts `promo-drawn` (DRAWN.zip, the
stills, the MP4), `promo-compare` (COMPARE.zip, ...) and `promo-light-cpu` (LIGHT-CPU.zip, ...) - pictures of the public
sample pages - are kept for one day: `gh run list --branch ci/promo-1` for the run's id, then `gh run download RUN-ID -n
promo-drawn -D FOLDER` (or `-n promo-compare`, `-n promo-light-cpu`; a scratch folder); a failed take keeps
`promo-drawn-failed`, `promo-compare-failed` or `promo-light-cpu-failed` (the console output and the evidence), one day
too.
`tests/test_promo_record_workflow.py` checks the workflow and the branches each workflow runs for.

## Releases

What people download is GitHub's source ZIP of `main`, and `install.cmd` or `update.cmd` in it does the rest
(`install.sh` or `update.sh` on Linux and macOS). Nothing is built. So every push to `main` that changes what a person installs is a release and carries a new version:

* the version is `X.Y.Z`, written in two places that must agree: `version` in `pyproject.toml` (what `update.cmd` and
  the installer read from a copy) and `__version__` in `taslation/__init__.py`;
* `Z` goes up for a push that only fixes or speeds up, `Y` (and `Z` back to 0) for one that adds or changes what a
  person sees or does; `X` stays 0 until the saved files are promised to stay readable;
* `CHANGELOG.md` gets an entry for the version at its top, `## X.Y.Z - YYYY-MM-DD`, in the words of someone who uses the
  program; what only a developer meets (tests, tools, notes) is left out;
* the commit that is pushed is tagged `vX.Y.Z`, and the tag is pushed with it.

`tools/version_check.py` says before a push whether this was done: it compares the working tree with the newest version
tag and fails when a file a person installs differs while the version has not gone up, or when the changelog has no
entry for it. `tests/test_version.py` keeps the two places and the changelog's top entry in step. `.gitattributes`
keeps CRLF for `*.cmd` and `*.ps1` in the ZIP, and leaves `docs/media` and `.github` out of it.

## The translation program's pin, and TASlation's build of one of its files

`engine-pin.json` names the llama.cpp release TASlation installs, and every file of it by name, size and SHA-256 as
GitHub lists them (its `_about` says how). Windows' variants are `vulkan` and `cpu` since 2.13.0 (one translation
program for every GPU, NVIDIA's included; no `cuda`), Linux's keep `cuda` (`systems`). Beside them the pin names,
under `gpu_builds`, TASlation's own build of one file of that release; there is one, `vulkan`: `ggml-vulkan.dll` with
`.github/engine-vulkan/vulkan-small-n.patch` (its README: the rounds measured, the settings and "Release defaults
(2.13.0)"), whose changes run on NVIDIA GPUs without matrix cores alone (the GeForce GTX 16 series and older) and
leave every other GPU on llama.cpp's code paths. Its entry holds `variant` (`vulkan`), `tag` (the release it is made
from: the pin's own, else it is never installed), `file`, `url` (a release of this repository), `bytes` and `sha256`
of the ZIP, `dll` and `dll_sha256`, and the GPUs it is for: `gpus` "all" (every computer that gets its variant), or -
the other kind, which the TU11x build had - `compute_cap` and `names`, regular expressions on the names `nvidia-smi`
gives. Its values come from `BUILD-INFO.txt` of engine-vulkan.yml's run; written before that run, the entry holds
placeholders (a `placeholder` field, `bytes` 1, SHA-256 of zeros), which no installation takes (setup_models.py's
`build_placeholder`, install.ps1's `Test-EngineBuildPlaceholder`) and on which `tools/version_check.py` and
`test_the_pinned_builds_hold_no_placeholder` in tests/test_engine_build.py fail. install.ps1 takes a build where it
fits (`Select-EngineBuild`, `Test-EngineBuildFits`; `llama_server.build_fits` is the same rule, tests/test_engine_build.py
runs both on one table), and passes `--engine-build vulkan` to setup_models.py, which puts the DLL into a new engine,
or into the release there as a new engine folder of hard links with the one file replaced, swapped in whole
(`_apply_build`, `_switch_build`; update.ps1's run keeps the engine it replaces in `.previous\engine` as always -
not an engine of a build the pin no longer names, Windows' CUDA build, which is deleted: `$engineDropped`). Anything
of it that fails - the download, a size or SHA-256, an entry of the ZIP, the room - leaves the release's own file,
says so in one line and the installation goes on; an engine with the build where none is wanted is installed anew
from the release. A user's own `engine_path` is never touched. `taslation doctor` says which backend file is there
(`llama_server.backend_build`: the stamp, and the DLL's SHA-256 where the stamp names the build).

Until 2.12.x the pin's one build was `tu11x`: `ggml-cuda.dll` for Turing GPUs without tensor cores (TU116, TU117:
GeForce GTX 16xx, MX450, MX550, T400, T600, T1000), on which llama.cpp's own CUDA build runs its quantized matrix
multiplication and FlashAttention with tensor-core instructions these GPUs do not have, taken where every NVIDIA GPU
`nvidia-smi` lists has compute capability 7.5 and a name of its list. Nothing installs it since 2.13.0; its workflow
and folder stay (below: engine-vulkan.yml's windows-cuda-tests job applies `tu11x.patch` to time the same ops on CUDA,
and the Vulkan build's `pack.py` uses its `pack.py`, `pe.py` and `compare.py`), and the official CUDA package it is
compared against is named in `.github/engine-tu11x/official-cuda.json`, as the pin no longer names it.

The TU11x DLL holds the rule itself as well, by the device's properties alone: compute capability 7.5 and at most 24
multiprocessors (`.github/engine-tu11x/tu11x.patch`, `ggml_cuda_tu11x`; a TU116 has 24 at most, every Turing GPU with
tensor cores 30 or more); only such a device runs the dp4a MMQ, MMVQ up to 6 columns and the tile FlashAttention,
every other device llama.cpp's code. A Turing GPU with tensor cores that meets this DLL (a card changed after the
install) runs llama.cpp's code compiled for sm_75, as fast as the release's; a GPU of a later generation runs it
through the PTX for compute_75, which the driver compiles at its first start (about half a minute, kept in the driver's
cache) and which uses none of that generation's own instructions: slower than the release's file until install.cmd or
update.cmd puts that back. The names list grows only by a GPU known to be a TU116 or TU117.

The TU11x build: `.github/workflows/engine-tu11x.yml`, by hand, or for a push to a `ci/` branch whose head commit's message
ends with the marker `[tu11x]` in the run of bracketed words it ends with (`... [wayland] [tu11x]`): a marker named in
the text of a message counts for nothing (`.github/engine-tu11x/gate.py`, its first job, which
tests/test_engine_build.py runs on such messages). Two legs build the same inputs on two runners as upstream's release
builds its Windows CUDA package (Visual Studio 2022, Ninja Multi-Config, the target `ggml-cuda`), from llama.cpp's
source at the commit and tree the workflow pins, with the patch, the CUDA parts of
`.github/engine-tu11x/cuda-windows-x86_64.json` (NVIDIA's redist, each by size and SHA-256),
`CMAKE_CUDA_ARCHITECTURES=75` (machine code for sm_75 and its PTX) and `/Brepro`, in `C:\tu11x` (the source's paths in
the DLL's assertion messages are the same in every build). Each leg keeps the ZIP (`pack.py`: the DLL, llama.cpp's
licence text, `TASLATION-BUILD.txt`, the notice that it is a modified build, by whom and from what) with
`BUILD-INFO.txt` (the sizes and SHA-256 the pin takes) for 30 days; `check.ps1` fails a leg whose DLL holds code for
another GPU or was linked by a newer toolset than the C++ runtime install.ps1 asks for (`$VcRuntimeMin`). The
comparison (`compare.py`) says whether the legs gave the same bytes, and where not, section by section; and whether
the DLL imports the same DLLs and exports the same names as the release's, downloaded and checked against the pin.
With `[attest]` beside `[tu11x]` in that last run of markers (or the input `attest` by hand) a last job attests leg
a's ZIP and DLL with GitHub's artifact attestation: it alone gets `id-token: write` and `attestations: write`, and for
a public repository the record is public in Sigstore's transparency log and stays, so only a build that is to be
released is attested. A person can then check a file with `gh attestation verify <file> --repo tamachi955/taslation
--signer-workflow tamachi955/taslation/.github/workflows/engine-tu11x.yml`: it came from that workflow, at that commit
of this repository.

Moving the pin to another release, step by step (a pin moved without the builds' sources, steps 2 to 4, fails
`test_the_build_moves_with_the_engine_pin` in tests/test_engine_build.py):

1. `engine-pin.json`: the release's tag, files, sizes, SHA-256 and `disk_bytes`, as before (Windows' `disk_bytes`
   can be had from each ZIP's own list of its files, read by HTTP range requests: a few kilobytes, the sizes as
   unpacking gives them). `gpu_builds.vulkan` keeps naming the build of the release before until step 7: an entry
   whose `tag` is not the pin's is never taken (setup_models.py's `engine_build`, install.ps1's `Select-EngineBuild`,
   `llama_server.pinned_builds`), so every computer gets the release's own `ggml-vulkan.dll` meanwhile.
2. `engine-vulkan.yml` and `engine-tu11x.yml`: `LLAMA_TAG`, and `LLAMA_COMMIT` and `LLAMA_TREE` of the release's
   commit (`gh api repos/ggml-org/llama.cpp/git/ref/tags/<tag> --jq .object.sha`, then
   `gh api repos/ggml-org/llama.cpp/git/commits/<commit> --jq .tree.sha`); `.github/engine-tu11x/official-cuda.json`:
   the release's Windows CUDA package (file, bytes, sha256 as GitHub lists them).
3. `vulkan-small-n.patch` and `test-cases.patch` (and `tu11x.patch`): applied to the new commit (`git apply --3way`;
   for the Vulkan patch the touched upstream files fetched with `gh api ... -H "Accept: application/vnd.github.raw"`
   into a scratch folder), mended where upstream moved, written again with `git diff` (LF; the header names the tag
   and commit), and checked with `git apply --check` on a fresh copy.
4. Where the release's CUDA moved: `cuda-windows-x86_64.json` from NVIDIA's `redistrib_<version>.json` (the parts
   upstream's release installs, and `cuda_cuobjdump`; the list's own SHA-256 in its comment).
5. A push to a `ci/vk-*` branch: the windows job green (its ZIP and `BUILD-INFO.txt`; the DLL stands in for the
   official one), the lavapipe legs green, and the windows-tests artifact for step 6.
6. On a computer with an NVIDIA GPU without matrix cores (the developer's GTX 1660 Ti, the release's package in a
   scratch folder with this DLL in place, nothing of the program folder touched): `test-backend-ops` against the
   processor (the README's "Checking on a real GPU"), the sample set at temperature 0.2 with three seeds and at 0
   ("Comparing two settings fairly" above), the time a line and the start, the memory taken.
7. The release: the ZIP of step 5's run attached to the GitHub release of the version that pins it
   (`gh release upload vX.Y.Z <zip>`, right after the release is made: until then that version's installation takes
   the release's own file, with its one line), and `gpu_builds.vulkan` filled from `BUILD-INFO.txt` (`bytes`,
   `sha256`, `dll_sha256`; its `tag` the pin's again, the `placeholder` line deleted) with `url`
   `https://github.com/tamachi955/taslation/releases/download/vX.Y.Z/<file>`. A later version that keeps the pin
   keeps the entry as it is. Where the patch cannot follow a release, the entry goes from the pin: every computer then
   gets the release's own files. (engine-vulkan.yml has no attestation job, as engine-tu11x.yml has.)

Linux and macOS are not built: they keep llama.cpp's own builds (Linux its CUDA build for an NVIDIA GPU, its Vulkan
build for another maker's, macOS its Metal build); TASlation's DLL is Windows' alone (`pin_for_system` offers no
`gpu_builds` elsewhere).

The Vulkan build (installed since 2.13.0, a trial before): `.github/workflows/engine-vulkan.yml` (a push to a `ci/vk-*` branch, or by hand)
builds the pinned release's `ggml-vulkan.dll` with `.github/engine-vulkan/vulkan-small-n.patch` (other schedules for
few new tokens on NVIDIA GPUs without matrix cores, a small-n integer matmul shader of its own for q4_K and q6_K, a
q4_K matrix-vector shader for one column and the replay of a repeated graph's command buffers, each a
`TASLATION_VK_*` setting read at the program's start: the folder's README) and checks the same tree with
`test-backend-ops` on Mesa's lavapipe, with the cases of `test-cases.patch` added there, and with llama.cpp's own
decode of a small random model made by its test tooling, the replay off and on (`test-tas-decode`, added by the same
file; the logits must be the same to the bit), and builds that `test-backend-ops.exe` and `test-tas-decode.exe` for
Windows as a separate artifact, to check the integer-dot paths lavapipe lacks and the replay with the real model on a
real GPU by hand (the README's commands); moving the pin means applying both patches anew as well.

## Other operating systems: where the port stands

TASlation runs on Windows, and on Linux and macOS as EXPERIMENTAL: released as such in 2.8.0 (CHANGELOG.md), built
and tested on GitHub's hosted machines only, not verified on a real Linux PC or a real
Mac (README, docs/INSTALL.md, "Linux (experimental)" and "macOS (experimental)"). The port goes in four stages; the first is done, the second and the
third under way:

1. **The seam and the headless core** (done). What differs by system is behind `taslation/osys/` (docs/ARCHITECTURE.md,
   "The systems: what runs where"), Windows' code unchanged behind it. On Linux the headless core runs: the commands
   `doctor`, `translate`, `audit`, `cache`, `glossary`, `annotations`, `review` and `notice`, the pipeline, the OCR, the
   lettering (ICU's Thai line breaks from the system's `libicuuc`) and the stores - sealed with AES-256-GCM under a
   key the Secret Service keeps (`osys.keystore`: GNOME Keyring, KDE Wallet, KeePassXC; nothing is saved where none
   answers) -, the Trash for deletes (`osys.trash`) and the translation program's process control (`osys.procs`:
   signals to its process group, `flock` for the record, nice values only where they can be raised again). `taslation
   gui` and `taslation read` run in an X11 session (stage 2) and in a Wayland one (Wayland's stage 1, item 5 below:
   what lacks there - XWayland, the portal, GStreamer's pieces - said in one line, `cli.wayland_window_part_missing`);
   on Linux and the BSDs with no session (`osys.display_session`: `XDG_SESSION_TYPE`, else `WAYLAND_DISPLAY`, else
   `DISPLAY`), they say in one line that the window's part needs one (`cli.WINDOW_PART_NEEDS_SESSION`, in every
   language of the window: `locales/features/display_session.py`); on macOS
   they run where the window's preflights pass, and say in one line what lacks otherwise (stage 3b). The
   translation program's CPU builds for Linux (x64, arm64: the release's "ubuntu" archives) and macOS (arm64, x64)
   are pinned in `engine-pin.json`'s `systems`, with the sizes and sums GitHub lists for them, and `setup_models.py
   --engine cpu` installs them as it installs Windows' (`install_engine`): their archives hold every file in one
   folder, `llama-<tag>/` (llama.cpp's release workflow packs them so), which `_unpack` leaves out, refusing a name
   that would land outside the engine folder. On Linux and the BSDs the server starts with its own folder first on
   `LD_LIBRARY_PATH` (`llama_server.library_path`): its shared libraries lie beside it, and whether the build's run
   path names that folder ($ORIGIN) or not, they are found there - the variable names the very same folder; macOS's
   loader variables are left alone (the builds name their folder with @loader_path). The Linux x64 archive of the
   pinned release, as listed on 2026-12-08: 62 entries under `llama-<tag>/`; `llama-server` is a small launcher
   whose work is in `libllama-server-impl.so`, which needs `libllama.so.1`, `libllama-common.so.1`, `libggml.so.1`,
   `libggml-base.so.1` and `libmtmd.so.1`, each library a chain of links (`libllama.so` -> `libllama.so.1` ->
   `libllama.so.1.1.0`), the CPU backends `libggml-cpu-<processor>.so` beside them; the launcher and the impl library
   name `$ORIGIN` as their run path, so `LD_LIBRARY_PATH` is a second way to the same folder. The unpacking keeps the
   links, and the pruning deletes programs alone (`_a_program`: never a `.so` or `.so.<n>`, a link to one included).
   **What a Linux system must have for it** (the build does not ship them): OpenSSL 3 (`libssl.so.3`,
   `libcrypto.so.3`), GNU OpenMP (`libgomp.so.1`, Debian's and Ubuntu's `libgomp1`), `libstdc++.so.6`,
   `libgcc_s.so.1`, `libm` and `libc`. Where one is missing the dynamic loader ends the server before it runs, and
   its line in the server's log names the library: the start fails with `CODE_NO_LIBRARY` and the window and the
   commands say which library to install with the system's package manager (`health.engine_library_missing`), in
   place of "did not start". The Linux workflow's headless leg installs that build at each run through install.sh
   on a clean copy of the repository (`setup_models.py --engine cpu`: the real download, checked against the pin)
   and starts `llama-server --version` in the environment TASlation gives it, with every library found (`ldd`) and
   the links kept (`tests/test_osys.py`, `TASLATION_TEST_ENGINE_DIR`); it prints what the build takes on disk,
   which is the pin's `disk_bytes` for linux-x64 (48,170,120 bytes on 2026-12-08, pinned rounded up; the Vulkan
   build's 94,976,650 bytes the same day; the other builds are counted as three times their download until
   measured). No model is served there; the Linux arm64 archives have not been downloaded (the macOS arm64 one:
   stage 3a). `engine_path` in `taslation.toml` still names a `llama-server` of
   the person's own.
   **Linux's GPU builds** are pinned as Windows' are (`cpu`, `cuda`, `vulkan`): the Vulkan builds for x64 and arm64
   (`ubuntu-vulkan`: the CPU build's layout and flags - every backend a library loaded at run time, `$ORIGIN` the run
   path - with `libggml-vulkan.so` beside the server), and for x64 alone the build of the CUDA version Windows' has,
   with its runtime in an archive of its own (`cudart-...`) whose one folder is named after that archive and holds
   three plain files, `libcudart.so.<major>`, `libcublas.so.<major>` and `libcublasLt.so.<major>`, which land beside
   the server as llama.cpp's release says ("extract next to the binaries"); `_unpack` leaves out each archive's own
   one folder, whatever its name. The ROCm, SYCL and OpenVINO builds and arm64's CUDA build are not pinned, nor the
   older CUDA version's (a current driver is expected, as on Windows: the newest CUDA build only). The kind of a build
   (`llama_server.engine_kind`) is read from the backend beside the server (`libggml-cuda.so`, `libggml-vulkan.so`),
   its CUDA major from the runtime's file names; a GPU build is started with its folder first on `LD_LIBRARY_PATH`
   and no `GGML_BACKEND_PATH` (the backend lies beside the program). The start's one judgement of the card's
   capacity, the translator's place, the KV cache's type for a small card and the System page read NVIDIA's NVML as
   on Windows: on Linux `libnvidia-ml.so.1`, which NVIDIA's driver installs into the system's library folders
   (`devices._nvml_first`; nvidia-smi uses the same library); a Vulkan build counts as on the GPU as on Windows
   (`translate.models.on_gpu`). The headless leg installs the Vulkan build at each run (about 38 MB) and starts
   `--version` with the system's Vulkan loader, and prints once what `--list-devices` finds there with Mesa's
   lavapipe (a Vulkan device on the processor; said, not checked - on 2026-12-08 it found none: the runner's Mesa
   offered no lavapipe device, and the program still started). The CUDA pair (about 680 MB) is never downloaded
   on a runner (GitHub's bandwidth): its layout - two archives with differently named folders unpacked into one flat
   folder, the runtime's files and the backends kept by the pruning, the kind, the CUDA major, the environment - is
   tested with archives made in the real layouts (`tests/test_osys.py`). That it runs on a real NVIDIA GPU under
   Linux, and the Vulkan build on a real AMD or Intel GPU, has not been tried.
2. **Linux on X11: the window's part** (started: the seam, the test run with an X server; "The second stage's
   design" below). The capture of the viewer's window, the see-through click-through layer and the page-turn keys
   taken first and passed on, behind the capture package's seam; `keep_awake`; the fonts of the lettering and the
   panes found through fontconfig (done: `osys.fontconfig`, the system's `libfontconfig.so.1` - a script's font after
   the files of Debian's and Ubuntu's packages, the panes' for the window's language before Windows' files, each
   taken where it has the script's letters); the scale (done: `Xft.dpi`, one for every monitor) and several monitors;
   the window itself in an X11 session, tried from end to end over a stand-in viewer (started: "The window from end to
   end on X11" below).
3. **macOS**, in two parts. **3a, the headless core** (under way: on the runner, "Testing on macOS" below): the
   commands and the pipeline as on Linux, with macOS's own frameworks behind the seam, through ctypes alone
   (`osys.macos`): the saved files' key in the login keychain (Security's `SecItemAdd` / `SecItemCopyMatching`,
   generic-password items of the service "TASlation saved-files key", each named by its key's id; `osys.keystore`),
   the processes by libproc (`proc_pidinfo`, `proc_pidpath`, `proc_listallpids`: the program and the start in
   microseconds since 1970, a zombie no process; `osys.procs`), signals to the server's group and `flock` as on
   Linux, no nice value ever lowered (macOS lets a process that is not root's raise one only); a thread's priority
   its quality of service (below normal = utility, which the thread lowers and raises again itself: `threads`);
   keeping the computer awake by a power assertion named "TASlation: a page is on show" (IOKit); deletes to the
   Finder's Trash (`NSFileManager trashItemAtURL:resultingItemURL:error:` through the Objective-C runtime: Put Back
   restores them); Thai line breaks from the system's ICU through CoreFoundation's `CFStringTokenizer` (the line-break
   unit; `libicucore` itself is no public interface); a script's font from CoreText's cascade after Helvetica Bold
   (the face CoreText draws the script's letter in, then the faces of its cascade list for the language, the first
   that has the letter and that FreeType opens - the system's own face for Chinese on macOS 26, PingFang UI in a
   private folder, is one FreeType calls "unknown file format" -, wherever the system keeps it - some faces are
   downloaded assets outside the fonts folders -, its face in a collection found by its PostScript name, the last
   resort's placeholders never), then the paths `render.fonts` knew; `osys.display_session` "aqua" where the window
   server gives the process a session. The pinned macOS arm64 build of the translation program is installed by
   `setup_models.py --engine cpu` and started on the runner (34,001,965 bytes on disk, `disk_bytes` in
   engine-pin.json); it is built with Metal - on the runner it lists the virtual GPU, "Apple Paravirtual device", and
   Accelerate for BLAS. Its libraries are named by @rpath with @loader_path as
   the run path (no DYLD_* variable is set: macOS drops them for protected programs, and they would be searched before
   the system's own libraries). `gui` and `read` say in one line that the window's part is not there (the line of the
   other systems: no new words). Apple silicon's GPU (EXPERIMENTAL, not verified on a real Mac: "The GPU on a Mac"
   above): the translation model on the Metal build and the OCR readers on torch's MPS where the start's one judgement
   and the self-check allow it - on the runner the Metal build lists the virtual GPU, and PyTorch 2.15's MPS is built
   but not available there (its virtual GPU lacks what MPS needs: the processor, without an error). **3b, the window's
   part** (started: "Stage
   3b: the desktop and the frames on macOS" below), in five steps, each tried on the runner before the next: the
   desktop (the windows, their places and order, the displays, the front; done) and the viewer's frames by
   ScreenCaptureKit (done), then the see-through layer and the panes (a click-through, non-activating window over the
   viewer), the keys (an event tap holding a turn key and the wheel and giving them on), and `gui` allowed on macOS
   where the permissions are there, the window tried end to end against a stand-in viewer.
4. **Wayland, through XWayland.** A viewer under XWayland is served by stage 2; a viewer that is a native Wayland
   window is out of reach of a program's capture and keys without the portal's consent each time. What a Wayland
   session gives is being found on GitHub's runners by the Wayland probe (`tools/wayland_probe.py`,
   `.github/workflows/wayland-probe.yml`, on the branch `port-wayland`; it runs only for a `ci/` push whose head commit
   says `[wayland]`, or by hand): in a headless session of each job's own - sway (wlroots), weston, GNOME Shell and
   KWin as Ubuntu 24.04's archive has them, and KWin 6 as Ubuntu 26.04's has it (a job in a container of the official
   `ubuntu:26.04` image, the probe run as a user of the job's own: KWin refuses root; the container given
   `SYS_NICE`, the capability `kwin_wayland`'s file asks for, without which its start is refused), each with
   PipeWire, XWayland and its xdg-desktop-portal backend on a session bus of the job's own (KDE's with Plasma's
   workspace, whose QML modules its choosers are made of) - it lists the globals the compositor
   advertises and what the portals say they can do, leaves a screen cast, a non-interactive screenshot and a shortcut
   binding waiting for a person (and looks at the screen meanwhile; no dialog is answered), shows XWayland windows of
   the X11 layer's kind and a layer-shell surface over a native window, and such a window over an XWayland "viewer",
   and reads where they are drawn and whether presses go through them (by the compositor's own test-only input:
   sway's seat command, Mutter's remote-desktop interface, KWin's fake input; all before the portal requests; a
   control press on every window first, and each press looked at while held - who got it, whether XWayland's pointer
   was there with its button held, and on GNOME the actor Mutter picks). Where the X11 port's overlay lets presses
   through, it then takes the pointer on a part while shown, as the window's editing does, followed each time by one
   way of making XWayland commit the window's surface anew (Mutter applies an XWayland window's input shape to its
   pick at the surface's next commit, not when the shape changes: nothing more, one pixel or the whole window painted
   again, a resize by a pixel and back, an unmap and map; after a repaint also with the pointer moved, as a person
   moves it to what they click), and a second overlay that takes the pointer from its first showing is shown and
   hidden. It runs the X11 port's own capture under XWayland, and reads a window's frames through PipeWire (Mutter's
   own screen cast, KWin's own screencast protocol; the portal's on sway, xdg-desktop-portal-wlr set to choose
   without a chooser and started by the probe with its own log, which the job's log shows where the request is
   refused, beside what wlr-screencopy offers for a frame: xdg-desktop-portal-wlr 0.7.1 starts no stream without a
   DMA-BUF format, which a renderer without a GPU's render node, as on the runners, cannot offer). On GNOME and KWin
   it also measures, through the compositor's own interface (test-only: Mutter's is private by its own description,
   KWin's `zkde_screencast_unstable_v1` a restricted global its test switch offers to the probe), what design B stands
   on: a window stream and a monitor stream of the same native window at once - the window's place found by matching its
   frame in the monitor's while the X layer covers a part, the frames a second while the content changes and while it
   is still, the delay from a change to its frame, the window stream's frame full screen, maximised and as a normal
   window (its size, where the window lies in it, the crop it gives) against the compositor's frame and buffer
   rects - and whether the X layer is in a monitor stream and kept out of a window stream, read at known points, and
   what lies over the window (the X layer, the layer-shell surface) read in the window stream's frame. Where the
   compositor has wlr-layer-shell, the probe tries the product's candidate for the layer: a layer surface of a
   pure-Python client of its own (`WaylandLayer`, in the shape of the X11 port's overlay - its picture in a memory file
   shared with the compositor, its input region empty, a part, changed while shown, its pointer events, moved, hidden
   and shown again); and it reads what a layer surface anchored to every edge is given with exclusive zone 0 and -1,
   without a panel and beside stand-in panels (a layer-shell one at the top, then at the bottom; on KWin a window of
   plasma-shell's panel role), against the maximised window's frame and, on KWin, its window stream. It sends F9 and
   Ctrl+F9 by the compositor's test-only keyboard (on sway wlroots' virtual-keyboard protocol) while the native window
   has the keyboard's focus and the X11 layer grabs them on XWayland's root, and has a layer surface ask for the
   keyboard (exclusive, none, on demand before and after a press on it); over a full-screen window it reads which of an
   X pane and the layer-shell surface is drawn over the other, and what is still drawn after a press on the window. Last
   it ends the session and starts the compositor again with two outputs (facts named `two outputs: ...`): the native
   window full screen on each, which output a layer surface given none is put on, the monitor streams' sizes. Sway's job
   first tries to make a render node (the kernel's `vgem` module, as the runner has it or from Ubuntu's archive; a step
   the job goes on without), on which that second session draws with wlroots' GL renderer and asks again what
   wlr-screencopy offers and what the portal's stream gives; KWin 6's container gets none (it is made before any step,
   and the 26.04 archive has no modules of the runner's kernel). A portal frontend some program had the bus start before
   the activation environment was set is replaced by one started with it (round 5: KWin 6's `--help`, which now runs
   without the bus). KWin is started in up to two ways (with XWayland - without glamor: KWin 5.27's XWayland died as it
   started on the runner, and KWin waited for it for good - and its switches that leave out the screen locker, the
   global shortcuts and the activities; without XWayland) until one answers a Wayland client and goes on answering;
   where one does not, the end of its log, the processes and its thread stacks (gdb) go to the job's log as
   `wayland-log:` lines. Each fact
   is a line `wayland: <compositor> <topic>: <result>`, each step is said as it starts (`wayland-step:`), the jobs'
   tables are set side by side at the end, and only an error of the probe's own fails the run. Whatever could hang
   the probe's own process (Xlib calls, GStreamer) runs in children waited for a bounded time; a deadline of 400 s
   names the step it cut and kills every process of the probe's, `timeout` ends the session at 460 s (8 minutes in the
   container), and every job ends within 15 minutes. GNOME Shell runs with its test switch `--unsafe-mode` (for the
   windows' places, Mutter's pick and its screenshots; the last step turns it off and records what an ordinary
   program is refused), KWin with `KWIN_SCREENSHOT_NO_PERMISSION_CHECKS` for its screenshots and
   `KWIN_WAYLAND_NO_PERMISSION_CHECKS` for its fake input, its screencast protocol and plasma-shell's panel role. A
   restore token of the ScreenCast portal (the consent kept for the next session) cannot be had without a person and is
   not tried for.
5. **Wayland, stage 1 in the program (released, EXPERIMENTAL, in 2.8.0).** A viewer that is a native Wayland window, made full screen: the
   window the person shares through the ScreenCast portal is the viewer, its content box the whole output, and the
   see-through layer lies over it. The program has exactly two choices of the session and none of a desktop: the
   session's kind (X11 or Wayland, `osys`) and inside Wayland the see-through layer's kind - a layer surface where the
   compositor offers `zwlr_layer_shell_v1`, else the X11 port's overlay under XWayland, made to take a new input region
   by a one-pixel resize (`capture.wayland.shell`). The lettering layer and both panes are always of the same kind.
   tests/test_no_desktop_names.py holds the rule: no file of the program (every `.py` under `taslation/`,
   `TASlation.sh`, `install.sh`) names a desktop or a compositor - code, strings, comments and docstrings alike, from
   a list of their names as written - or names a variable that says the desktop (`XDG_CURRENT_DESKTOP`,
   `XDG_SESSION_DESKTOP`, `DESKTOP_SESSION` and their like); the documents, the tests, the tools and the workflows may.
   Its three exceptions are phrases pinned to their files (a secret store's name, a terminal program's command, a
   sound word). The parts in `taslation/capture/wayland` (docs/ARCHITECTURE.md) speak the Wayland wire format and the
   session bus's protocol in pure Python, and read the shared window's PipeWire stream through GStreamer's libraries by
   ctypes, so that the virtual environment needs no new package and no system binding (the system's packages
   GStreamer, its base plugins and its PipeWire source are what a Wayland session needs besides PipeWire and the
   portal). In a Wayland session they are the seam's services (`capture.SERVICES`: `wayland.desktop`, `.stream`,
   `.layer`, `.keys`; TASlation's own windows are Tk's under XWayland, X11's desktop answers for them):

   * **The shared window** is the one window listed (`desktop.SHARED_TITLE`, a number no X window has); choosing it
     shares it (`capture.share_again`: the portal's dialog, or none where a kept permission is taken - a share in use
     or a dialog up is kept; chosen again while it is shared and not on show, the screen it is on is asked for: item
     6). `taslation windows --forget-share` drops the kept permissions (`capture.forget_share`).
   * **Full screen only** where no screen is shared beside the window (item 6: where one is, the window's place is
     found on it) (`desktop.full_screen_output`): a frame is the window full screen where its size is one of
     an output's sizes - its mode's pixels (turned with its transform) or its logical size at its integer scale - and,
     where the frames carry an alpha (`stream.carries_alpha` of `stream.source_format`), its last row and its last
     column each hold a pixel that is not clear. Of several outputs of that size the portal's position chooses, else
     the first. What the rule asks is that the frame map onto an output one to one: a maximised window that covers a
     whole output with no panel passes, rightly. A frame that is not full screen is no capture
     (`viewer.wayland_full_screen`: "Let the viewer fill the whole screen" - the shown words avoid "full screen", the
     former window's mode: tests/test_see_panes.py) and the lettering hides (`desktop.viewer_state`). Without an alpha
     the content is not judged: black edges would take a dark viewer full screen with letterbox margins for a window
     made smaller (a one-strike-out defect), and a window stream of the output's size whatever the window's (Mutter's)
     would take a maximised or normal window for full screen.
   * **The frames' format** (`gst.description`): the stream is asked for a format with an alpha first (BGRA, RGBA,
     ARGB or ABGR; Wayland core, ci/linux-50: Mutter then leaves what is not the window clear - a normal window 44 %
     of the frame clear, its last row and column wholly; maximised, the last row clear under the window; full screen
     none -, and KWin sends BGRA too). Where the compositor sends none - the pipeline ends before its first frame, or
     its source has negotiated no format `stream.NEGOTIATE_S` after it was made - the share's next pipelines take the
     format it sends. The format is told before a pipeline's first frame is delivered (a frame is never judged
     without it - ci/linux-50's GNOME leg judged the first frames before the format was read), said once in the log
     when it changes ("the shared window's frames: BGRA - with an alpha: ...") and kept in the state folder, its name
     alone (`stream.FORMAT_FILE`), for `taslation doctor`.
   * **A stream without a first frame** (`stream._Session._follow`): a pipeline that has taken no frame
     `stream.FIRST_FRAME_S` (10 s) after it was made is made anew on the same share - no dialog, the session going on:
     the compositors send a new consumer a frame at once (measured on GNOME and KWin), so none at all is a stream that
     does not run. A pipeline that has taken frames is never made anew for taking no more - a still page sends none, by
     design. On GNOME a change of the window's size has its frames on the running pipeline at once. KWin on the runner
     (KWin 5.27, PipeWire 1.0.5, its headless virtual output with software GL) sends a running pipeline next to none:
     the Wayland probe saw 1 of 90 pictures in 3 s on a window stream and none at all on the output's stream; Wayland
     core saw none for 5 s and more after a change of size (ci/linux-50) and none within 16 s (ci/linux-52). A renewal
     after 3 s without a frame (ci/linux-51) had every frame after a change come from a pipeline made anew - the test's
     "on the running pipeline" there was its own race, a renewal and its first frame within one look - and was taken out
     of the program: the output's stream sending nothing at all marks the runner's headless output, not a desktop's way
     (KDE's screen sharing runs on these streams), and a renewal every 3 s on a still page would be work on every
     reader's computer. A pipeline is made anew when asked (`stream.renew`, its first frame waited for by the capture
     after it): the person's Translate asks for it before it reads (`capture.frames_anew`, from
     `ui.jobs.JobsMixin.translate_now` - the left pane's row, its key, the taskbar button's menu): where a compositor
     sends a running stream no frame of a turned page, the new pipeline's first frame is the page on show, read and
     lettered; and the KWin leg asks for it where its output sends none. `stream.renewals` counts them by why (no first
     frame, no alpha, asked, a frame cut) and by whether the pipeline had taken a frame: the stream makes none with
     frames anew by itself but for a frame cut by its edge (the KWin leg checks it; ci/linux-53 had counted there the
     pipeline the test made anew, which took no frame for 10 s and was made anew by the rule). A pipeline made anew when
     asked that has taken no frame `stream.ASKED_FIRST_FRAME_S` (1 s) after it was made is made anew once more at once,
     the one after it given `FIRST_FRAME_S` again: on ci/linux-56 GNOME's app leg had the pipeline Translate asked for
     take a buffer without memory from its source (the plugin's own "GStreamer-CRITICAL ... gst_buffer_peek_memory"
     assertion, also on ci/linux-55's KWin leg) and no frame for 10 s, so that Translate read the frame before it, while
     a pipeline made anew takes its first frame 0.1 to 0.3 s after it is made (the KWin leg the same round, four times):
     the second pipeline's first frame comes within the 2 s Translate's capture waits. Every pipeline after the share's
     first gets a PipeWire connection of its own (`portal.ScreenCast.remote`: OpenPipeWireRemote asked again on the same
     session).
   * **A window frame drawn cut by the frame's edge** (`stream._Session._cut`, `place.cut_by_edge`): on ci/linux-63 and
     -65 GNOME's first window frame after an X11 client's still 900 x 737 window under XWayland was moved by 120 x 50
     had its drawn part 794 x 699, at the frame's top left where it had been at (14, 12) - the window drawn 106 x 38
     beyond the frame's corner -, and the still window sent no other in 12 s: the page would have been read without its
     top left, and the window's place was found for that part alone, where the screen shows it (its share and lead 1.0);
     ci/linux-59, -60 and -64 had the first frame after the same move whole. A frame with an alpha whose drawn box is
     the last frame's handed on of the same size cut so - no larger either way, against an edge of the frame where the
     last one's was not and smaller across it - is not handed on: the pipeline is made anew as for Translate (counted by
     `stream.renewals` as cut, its first frame waited for by `latest`), the last frame handed on staying the newest
     meanwhile, so that the place is looked for with the window whole; a pipeline's first frame is handed on whatever it
     is, so that a cut is never waited out. A box that shrinks away from the frame's edges, grows, or reaches an edge
     while it grows the other way (maximised, full screen, snapped to a half) is no cut. The XWayland leg says the cuts
     held and the pipelines made anew for them, and checks the place found again by the compositor's shift where the
     frame in use is whole, else (a cut again in the new pipeline's first frame) that the cut was held and the place is
     that of the frame in use's drawn part, where the screen shows it.
   * **Scaled outputs**: a frame of an output at a scale other than 1 is read at the logical size (`desktop.logical`,
     once per frame), the size TASlation's windows have under XWayland; the surfaces are placed at the factor 1.
   * **The sharing's states** each give one line (`desktop.state_message`: asking in the dialog, stopped, not shared,
     no portal, whole screens only, failed), as the capture's error and with the lettering hidden; the person
     chooses the viewer again to share again. A window shared whose stream has given no frame says the viewer is not
     seen (`viewer.gone`, "Check it is open and not minimised"), not the dialog's line.
   * **The page turns** are told by the frames (`keys.Hooks`, the keeper, first of the change listeners): a change
     after the picture stood still for 50 ms or more is a turn with the frame before it (`TurnKeys.on_frame`, a
     `Turn` by "frame"); closer changes are the same turn's. The Wayland desktop's `WindowEvents` has no events (the
     shared window is the one in front for the following), so the following of the turns begins as with keys. Any
     window in front that is not TASlation's is taken for the viewer (`desktop.foreground_window`): a viewer may run
     under XWayland, and taken for another program's (ci/linux-53's stand-in, "front": "other") its turns would wait
     for it to leave the front.
   * **The see-through layer** (`layer.SeeThrough`, X11's with the session's surfaces) asks every question of the
     viewer its own way - the shared window is no X window: in ci/linux-53 the viewer's boxes were still X11's, every
     look after the first frame ended there, and the lettering stayed hidden over a page read and translated
     (tests/test_wayland_desktop.py checks that each of X11's methods that asks X11's `desktop` or `stream` has the
     Wayland layer's own). Its frames wake it from the shared window's stream (`_frames`). A look that ends with a
     fault (X11's, Wayland's) is said in the log once for each kind, with where it came from.
   * **The action keys** work only while one of TASlation's surfaces holds the keyboard: a layer surface takes it on
     demand at a press (layer shell 4 on, never exclusive), and the keys are read from it by their place
     (`layer.EVDEV_CODES`: a letter at its place on a US keyboard). Under XWayland the overlay windows are never
     focused: no action key, the pane's buttons and the menus do it all.
   * **Known limits** (nothing generic tells them): no stacking information - a window stream keeps sending the
     window's own pixels while another window covers it, so where no screen is shared (item 6) the lettering stays
     over a window put over the viewer;
     the pointer over the viewer and its buttons are not seen (no hover modes); frames stopping says nothing (a still
     page sends none, measured), so only the not-full-screen frame, the share's end and the session's end hide the
     lettering - a window made smaller keeps the lettering until its next frame comes; a compositor whose window
     stream sent a running pipeline no frames, as the runner's KWin does, would leave the lettering over a turned page
     (not seen on a desktop; unverified on a real KDE Plasma) - the person's way out is Translate, which asks the
     share's frames anew (a new pipeline) and reads the page on show; two outputs of one size with no position from the
     portal: the first; sway's portal shares whole screens only (refused: `viewer.wayland_no_window_source`).
   * **Before the window starts** (`cli.window_part_preflight`): XWayland (DISPLAY), the portal's ScreenCast with a
     window source on the session bus and GStreamer's elements (`capture.wayland_lacks`, only looked at) - what lacks
     said in one line, the GStreamer packages named by the package manager (`cli.gstreamer_packages`); TASlation.sh
     starts the program in a Wayland session and install.sh checks the same pieces once the program files are
     there. `taslation doctor` prints the session's facts for a bug report as "Wayland:" lines
     (`capture.wayland_report`: the surfaces' kind and the layer shell's version, XWayland's display, the portal's
     version, sources and cursor modes, the kept permission, the format the last share's frames came in and what it
     means for the full-screen rule - "with an alpha: the full-screen rule looks at the window's edges too" or "no
     alpha: the full-screen rule judges the frame's size alone" -, GStreamer's pieces, the outputs and their scales) -
     no desktop is named.

   `.github/workflows/wayland-core.yml` ("Wayland core", for a `ci/` push whose head commit says `[wayland]`, or by
   hand) runs tests/test_wayland_live.py in a headless session of each job's own on GitHub's runner, started by the
   probe's helpers: GNOME Shell (the overlay under XWayland), sway and KWin 5 (the layer surface) on the runner, and
   KWin 6 in a container of Ubuntu 26.04's official image, with a native GTK window full screen as the viewer: the
   overlay's kind, the outputs, the bus client against a real bus daemon, a press let through where the surface takes
   none and taken in its box, the surface drawn, hidden and shown again, and `taslation doctor`'s Wayland lines with
   what the window's part lacks as the program reads them. On GNOME and KWin a window stream of the compositor's own
   interface stands in for the portal (test-only: Mutter's private ScreenCast, KWin's screencast protocol), and the
   program's services read it: the format with an alpha the program asks for, the page read as the window reads it,
   frames while the window draws (KWin on the runner's software GL: one at least) and none while it is still, the
   surface not in them, a change after standing still told as a turn with the frame before it, the full-screen rule's
   verdicts on the window full screen, maximised, normal and full screen again - each change of size followed by the
   program's stream on its running pipeline, none made anew by itself (on KWin the test asks for a pipeline made anew
   where the running one gives no frame within 4 s, `stream.renew`) -, and the share's end giving the stopped state
   and its line. What needs the compositor's pixels (its screenshots, a window stream) is skipped with the reason
   where it gives none at all - KWin 6 in the container ("Unsupported compositing type") -, the rest runs there too.
   It runs on the system's Python with the archive's packages, without the suite's conftest. Its app job runs the
   whole window (`ui.app`) from end to end in GNOME Shell's session (tests/test_wayland_app.py): the program's whole set
   of packages in a virtual environment of the job's own, as the Linux core job installs them (the CPU build of
   PyTorch and the program's packages in about 50 s, the models' download without a cache 7-38 s: ci/linux-20/21/51),
   the X leg's runner (tests/x11_app_run.py) with the canned engine, over a Tk stand-in viewer full screen under
   XWayland showing the sample page; the window stream of the stand-in is started by Mutter's own interface and its node
   handed to the runner (`x11_app_run.use_node`, TEST-ONLY, in place of the portal's dialog); GNOME Shell's banners are
   blocked and dismissed by its Eval (test-only: a session without GNOME's display manager says at its start that the
   screen lock is off, in a banner that stays while the session is idle - ci/linux-52). Checked: the shared window
   chosen by its query ("Shared window") at the output's place, the page read from its frames (the share's state and
   format, the frame taken for full screen) and its lines translated, the lettering on the compositor's screenshot where
   the patches are (against a screenshot of the stand-in before the window started), the side panes beside the page,
   Translate (the runner's "translate", `translate_now`: the pipeline made anew, its first frame, the same page lettered
   again), and the close. Each line of the runner's says the faults the layer's looks ended with.
6. **Wayland, stage 2 in the program (released, EXPERIMENTAL, in 2.8.0): a viewer that does not fill the screen.** A window stream tells nothing
   of the window's place (Mutter's frames are the output's size with the rest clear, KWin's the window's own size), so
   where the person shares the screen the viewer is on as well, the window's place is found in the screen's picture and
   kept watched there (`capture.wayland.place`, `capture.wayland.screen`). The window stream stays the one source of
   what is read. The screen's picture is the person's whole desktop: its frames are only compared, never read for the
   page, kept, written, logged or reported - a copy in memory only while a match is due, dropped once the place is
   found or `place.SCREEN_KEPT_S` (3 s) after it came; the facts kept (`place.Match`, `Tracker.facts`) are numbers.

   * **Sharing: nothing opens by itself.** Where the portal offers both kinds and tells each stream's kind (version 3
     on), the window's dialog asks for the window and the screen it is on in one (`types` window and monitor,
     `multiple` true; the line while it is up: `viewer.wayland_asking_both`); the streams are sorted by their
     `source_type` (`portal.sort_streams`), the first window read, the first screen the place's (`Shared.screen`). A
     result without a screen is stage 1's share exactly; a screen alone is refused with a line
     (`viewer.wayland_screen_only`). Where the window was shared alone, the person's own act - choosing the viewer
     again while it is shared and not on show (`capture.share_again`, `stream.share_screen`) - opens a second session
     for the screen alone (`portal.ScreenCast(screen=True)`; `viewer.wayland_asking_screen` while its dialog is up);
     its restore token is kept apart (`wayland-screen.token`) and taken without a dialog at the window's next share.
     `taslation windows --forget-share` drops both tokens. The screen's session ends with the window's.
   * **The match** (`place.find`): the window frame's drawn part (the box of its opaque pixels, alpha 250 or more,
     where the frames carry an alpha; else the whole frame) looked for in the screen's picture at one common scale (the
     ratios the output gives, `place.ratios_for`: 1, the screen frame's pixels to the output's logical units, and that
     over the output's scale), each pixel TASlation's own pictures cover left out (`place.Covers`: the lettering and
     the side panes as the layer shows, replaces, moves and hides them - told before each shows, and covering as they
     were 0.5 s after each change, as the screen's frames lag; TASlation's X11 windows with a 48-pixel margin, where
     they were 0.5 s longer once moved, asked again at once where a check fails) and every pixel of the window not
     opaque. TASlation's own pixels never make a miss nor a loss: a match compares what of the window they leave,
     whatever share of it that is, and a place they lie over all but 100 of its sampled edges is no other place seen.
     Coarse first (a masked
     sum of squared differences at every place by Fourier transforms, both pictures at most 400 pixels a side), the six
     best places apart from each other refined on the window's edges at the full scale, the best compared pixel by
     pixel. NumPy and Pillow only (the runner's system Python has no OpenCV); no package added.
   * **One strike and out**: a place only beyond doubt - at least 95 % of the compared pixels equal (no channel more
     than 32 apart), 85 % of its edges, a lead of 0.35 over the edges' share at the best other place farther than 12
     pixels (two places alike: neither is taken), at least 4,000 pixels compared and 300 edges among them (a blank
     window is found nowhere: it would be found everywhere). Otherwise no place: no
     capture, the lettering hidden, one line - `viewer.wayland_not_found` ("TASlation cannot find the viewer's window
     on the shared screen. Check that it is on that screen and that nothing covers it."); with no screen shared and the
     window not full screen `viewer.wayland_fill_or_share` where the portal can share one ("Let the viewer fill the
     whole screen, or choose the viewer again in TASlation to share the screen it is on as well: TASlation then finds
     its window there."); with a screen shared whose stream sends no picture - none yet within the capture's wait, or
     none `screen.SILENT_S` (10 s) after its reading began - `viewer.wayland_screen_unseen` ("TASlation receives no
     picture of the shared screen, so it cannot find the viewer's window on it. Let the viewer fill the whole screen:
     TASlation then reads it without the screen."); else stage 1's line. The six new lines are in every window
     language (machine-made, not reviewed).
   * **Keeping it right** (`place.Tracker`: searching, found, lost, not found): each frame of the screen is checked at a
     sample of the window's points (at most 400 edges and 200 others of 4,000 drawn once for the place, chosen at
     each check among those TASlation's own pictures leave then: lettering over 90 % of the window still leaves it its
     points, with no window frame since - a still page sends none) against the window's last frames (8 within 1 s:
     the screen's picture lags the window's by 16 to 18 ms, measured by the Wayland probe on GNOME); a check that fails
     - moved, sized, covered, gone from that screen - loses the place at once (the lettering hides) and a new match is
     made, as does a window frame of another size or drawn box. Not a loss: a check where TASlation's pictures leave
     fewer than 120 of the points (unjudged, the place kept), and one that fails within 0.5 s of a change of the
     covers (a wait: the frame kept in memory and checked again once they have settled, unless a newer frame is
     checked first - a window moved at that very moment is lost 0.5 s later). A miss is tried again when either
     stream sends a new frame or the covers change (a picture hidden and kept no longer: a still desktop sends no
     frame), 0.15 s after it and twice that after each miss, 2 s at most. A window full screen
     on the very screen shared but seen covered there (the place lost, or the screen unlike the window) is not placed;
     full screen with no screen shared, on another screen, or where the match cannot tell (a blank page's few edges),
     is stage 1's.
   * **Everything else sees an ordinary window rectangle** (`desktop.placement`, `desktop.view`): the window's rect, its
     client rect, the viewer's boxes, the frame's drawn part at its place's logical size; the layer is placed by it and
     woken by each change of the place (`screen.add_listener`). While the screen's stream has sent no frame, stage 1's
     rule holds; where it has sent none `screen.SILENT_S` (10 s) after its reading began, the screen is given up for
     the share (`screen.silent`): its reading ends, a session of its own is closed, the capture waits for it no more,
     and the line above says so - no endless looking. The person's act (choosing the viewer again) asks for the screen
     again. What the person sees there after 12 s: a viewer filling the screen read and lettered as stage 1 has it;
     one that does not, no lettering over it and the line `viewer.wayland_screen_unseen` where TASlation reads.
   * **What the thresholds stand on**: the Wayland probe (GNOME on the runner, Mutter's own streams of a native window
     and of its monitor): the drawn part found in the monitor's frame at Mutter's buffer origin exactly, 79 % of the
     pixels equal with the see-through layer over a part of it and not left out (hence the covers: the layer is in a
     monitor stream and nothing keeps it out); the monitor stream 29.9 frames a second while the window drew 30, none
     while still. Made-up frames (tests/test_wayland_place.py, a 900 x 700 window of 16-pixel blocks on a 1280 x 1024
     desktop): the window found compares equal at 1.0 of its pixels and edges, the best other place at 0.0 (lead 1.0),
     in 130 ms on the development computer's processor (1920 x 1080: 230 ms, 3840 x 2160: 0.7 s, once for each move);
     shown twice a lead of 0 (not alone); another picture there 0.02 equal, another window over 38 % of it 0.62
     (unlike); a check 0.3 ms, 0.5 at most. Wayland core's legs print every match's and check's numbers on a real
     compositor (`wayland-core: <compositor> stage 2 ...`). On ci/linux-56 (GNOME Shell's headless session on the
     runner, 1280 x 1024 at the scale 1): the native window normal, moved, maximised, uncovered and full screen, and
     the X11 client's window under XWayland, found at the compositor's frame rect with a share of 0.993 to 1.0, an edge
     share of 0.991 to 1.0 and a lead of 0.962 to 1.0, 650,000 to 1,311,000 pixels and 39,000 to 81,000 edges
     compared, in 98 to 112 ms; covered in part by a second window, not found ("unlike") in four matches, the best
     place's share 0.027 to 0.49, edge share 0.017 to 0.49, lead 0.005 to 0.47 (117 ms at most); six checks of the
     screen's frames, two failed (the move and the cover), 0.61 ms on average and 0.82 ms at most. The thresholds stay:
     95 % is 0.043 below the least share found and 0.46 above the most not found, 85 % of the edges 0.14 below the
     least found and 0.36 above the most not found, the lead of 0.35 0.61 below the least found. What the lead decides
     was measured on ci/linux-58 by the one-strike-out leg's case (a) below: the viewer (600 x 450) and its twin beside
     it, the same picture but for the title, the viewer looked for again "not alone" with a share and edge share of
     1.0, the twin's edge share 0.971, a lead of 0.029 (0.32 below 0.35), found nowhere and found again 0.10 s after
     the twin went. The four matches "unlike" (share 0.066 to 0.084) printed beside them were not made with the twin
     beside the viewer: the probe's window maximises itself at its start, and those matches came while the twin, just
     started, lay maximised and plain over the whole screen - the viewer nowhere on it - (one match alone told after the
     viewer's move, at 1.71 s, "not alone"); the twin comes a normal window since, placed before it shows the picture,
     and each match carries its moment. Case (b) on ci/linux-58, the lettering over 71 % of the page: the check of
     the first screen's frame with it failed and the following matches were "unlike", the place lost on every lettered
     page - both the program's own rules, found for certain in made-up frames of the same case: the check's points had
     been chosen at the window's last frame, before the lettering, which a still page does not follow with a new one
     (96 left of 452 where 120 are asked), and a match left out every place where less than half of the window could
     be compared, the window's own among them (share 0.013). The points are chosen at each check since, and a match
     compares what the covers leave: in the same made-up case kept with no failed check (the fewest points compared
     251), and a match under the lettering found at its place (64,600 pixels and 3,576 edges compared, lead 0.978).
   * **Known limits**: a window over less than 5 % of the viewer is not seen (the lettering stays); a window partly off
     its screen is not found; a window moved under TASlation's lettering while it leaves fewer than 120 of the check's
     points is seen moved only by its frames' size or drawn box (unjudged checks keep the place); a window that shows
     the viewer's very picture while the viewer is hidden cannot be told from the viewer; the first window and the
     first screen of a share are used; at another scale than the
     window stream's the thresholds are of made-up frames alone; the screen's stream on KDE Plasma is not seen working
     (the runner's KWin sends its output's stream no frame at all - none within 12 s and two pipelines made anew on
     ci/linux-56: the legs check there what the person is told, the screen given up and its line, and skip the rest) -
     unverified on a real KDE Plasma, which may well differ; sway's portal shares no window (stage 1's refusal).
   * **A viewer under XWayland in a Wayland session** is not listed, captured or lettered by the X11 path in any state:
     in a Wayland session the seam's services are Wayland's, whose window list holds the shared window alone
     (TASlation's own X windows beside it); an X11 viewer is read only by sharing it through the portal as a window -
     full screen as stage 1 has it, as a normal window with its screen as stage 2 has it.

   Wayland core's stage 2 legs (tests/test_wayland_live.py; GNOME must pass, KWin as far as its streams allow, sway
   skipped: its portal shares no window): the native window a normal one, its stream and its output's started together
   by the compositor's own interface (`CompositorWindowAndScreen`, test-only, as the portal's dialog shares both), its
   place found against the compositor's frame rect, the page read there, a lettered patch put where the layer puts it
   read on the compositor's screenshot (magenta inside, the page's own pixels just outside) and the place kept under
   it; moved by the compositor's test-only interface (hidden, then found at the compositor's new frame rect),
   maximised, covered in part by a second GTK window (hidden, the capture's line `viewer.wayland_not_found`),
   uncovered (back), full screen (found as the whole output; with the screen's stream ended, stage 1's rule); the
   same GTK window as an X11 client under XWayland (GDK_BACKEND=x11), a normal window from its start
   (`WAYLANDPROBE_START=normal`): not in the program's window list by itself, shared as a window with its screen,
   found, lettered there, made sure not maximised (GNOME's word on it says so: `max`; else its own request, else the
   compositor's), moved once - by the compositor's interface, else by the X11 client's own request - and found again
   by the compositor's shift, its states said with their moments; and the one-strike-out leg (GNOME): (a) a second
   window showing the viewer's very picture beside it, both wholly on the screen, the viewer moved - "not alone",
   never found anywhere but at the viewer, no capture, the lettering hidden; the twin gone, found -, (b) the viewer
   with lettering over 71 % of its page, put and told to the covers as the layer does at each look, moved half over
   its last place - kept under it with no failed check while still, lost, found at its new place with the lettering
   on it again and kept there with no failed check, magenta in its middle on the screen, never found anywhere else.
   Where the screen's stream sends no frame (KWin's legs) they check that it is given up and what a capture says. On
   ci/linux-56: a normal window found 0.14 s after the screen's reading began; moved by (150, 60), lost 0.024 s after
   the move and found at the new frame rect 0.14 s after it; maximised found again; covered not found; uncovered
   found 0.17 s after; the XWayland viewer found (share 1.0, lead 0.969, 98 ms) and lettered there, but GNOME's
   `move_frame` left the X11 window where it was; KWin's two stage 2 legs skipped (no screen frame). On ci/linux-58
   the X11 window, asked to be maximised at its start and normal in GNOME's word after its "unmaximize", was
   maximised again when moved (GNOME's answer to the move its whole work area, 1280 x 992), so neither way moved it
   (as on ci/linux-56, whose "moved" place was of another size at the same corner); the one-strike-out leg's numbers
   are above. The app job (tests/test_wayland_app.py) runs the whole program over a stand-in viewer full screen
   (stage 1), then over the same stand-in in a normal window with its output's stream shared beside its window's
   (stage 2, `x11_app_run.use_node`'s screen): the place found where Mutter has the window, the page read and
   lettered there - inside the stand-in's page on the compositor's screenshot -, kept through three looks a second
   apart with no failed check, and found and lettered again once the stand-in has moved itself.

What the probe on GitHub's runners found (`tools/port_probe.py` on the branch `port-probe`, not merged): on Linux
with X11 (an Xvfb of the job's own) another process's window is found and captured, a borderless always-on-top
layer shows the window through it with per-pixel alpha and lets a click through, and a passive key grab with
`XAllowEvents(ReplayKeyboard)` sees a key first, holds it and passes the very key on, as the low-level hook does on
Windows. On macOS, with the runner's permissions granted, the capture, a click-through window and an event tap work;
PyTorch's MPS is not available on its virtual GPU. PyTorch's CPU build installs on both, and llama.cpp's pinned
release publishes archives for Ubuntu and macOS.

**Testing on Linux.** `.github/workflows/linux-core.yml` runs on every push to a `ci/` branch, as `tests.yml` does
(and by hand): the commands without a window once each, then the whole test suite with the CPU build of PyTorch and the
models (downloaded at each run, as on macOS: main's caches are saved on Windows, where no Linux or macOS job can open
them), then - without a display - install.sh run on a clean copy of the commit with `--no-models` (it must end with 0
and leave the program files and the translation program, whose CPU build is then started) and the Vulkan build
installed and started (stage 1 above), the tests against a real Secret Service (a GNOME Keyring of the run's own,
under `dbus-run-session`), an export made on Linux for the import on Windows ("An export between systems" below), and
a table of what passed, failed and was skipped, by reason, with the outcome of each step after the suite
(`.github/ci/junit_summary.py`, which macOS's run takes too: the suite's junit report, and the steps' words and
outcomes in `STEP_n` and `OUTCOME_n`). A test that needs Windows says so with
`windows_part("why")` (tests/conftest.py), or from inside a fixture or one case of a parametrised test with
`needs_windows("why")` - a fixture that stands in for user32's functions (`capture.seethrough._user32`,
`capture.windows.user32`, which those modules have on Windows alone) skips its tests that way; the reasons the window's
part gives are a few shared ones (`SEE_THROUGH_CALLS`, `CAPTURE_CALLS`, `WINDOWS_TOOL`, `WINDOWS_FONTS`), so that the
table has a row each. A whole file of such tests is listed in `WINDOWS_ONLY_FILES` there (each test skipped with its
reason), one whose module cannot even be imported elsewhere - it imports a tool that opens user32 as it loads - in
`WINDOWS_ONLY_MODULES` (not imported, reported skipped as one); a file with a few such tests marks them itself
(tests/test_wgc.py: what `capture.frames` does, which Windows' stream hands on, runs on every system). The other gates
are there too, one of each: `needs_x` (an X server, X11's part), `darwin_only` (macOS asked for real), `POSIX_BASH` (a
script of the POSIX systems run by bash) and `real_data` (the OpenMantra dataset's pages). A test whose case was made
to the widths of Windows'
lettering font (Comic Sans MS Bold, what `find_font` picks there without a fonts folder) calls
`windows_lettering_font(path)`: elsewhere another font breaks its lines at other places, which tells nothing of the
code. A test that needs a display skips as on any computer without one ("no display": the shared Tk root's fixture,
or `no_display_skip()` for a test that opens its own root). The window language is put back after every test (a test
that failed halfway through its loop over the languages once left German set for some thirty later tests). The
workflow installs the system fonts the lettering looks for on Linux (Noto Sans CJK, Garuda for Thai), and runs the
suite twice: without a display (the about 800 tests of the window's dialogs skip "no display") and with an X server
of the job's own (Xvfb with Composite and RandR, openbox, picom), where they run; a test still running after five
minutes has every thread's stack written to the log (`faulthandler_timeout`). Off Windows the tests seal the saved
files with the stand-in of the secret store (`TASLATION_KEYSTORE=memory`, set by tests/conftest.py: the keys in the
process's memory alone; what one process saved, another cannot open). A test stands another system in with the
`as_system` fixture of tests/conftest.py: `osys.family` and the copies of it the modules that only choose keep (the
secret store's, the start entries') - never those of `osys.procs`, `osys.icu`, `osys.fontconfig` or `osys.macos`, which
reach the system's processes or keep the library they loaded for the process: a test of one of those stands its own
copy in. Its `keyed` fixture adds the stand-in store: on Windows, tests/test_osys.py runs the key format so (its
Linux-only tests skipped), and tests/test_protect.py what the stores do with a protected file in both formats (DPAPI's
on Windows alone).

**Testing on macOS.** `.github/workflows/macos-core.yml` runs on GitHub's macOS machine (Apple silicon) for every push
to a `ci/` branch - so that one push checks Windows, Linux and macOS together - (and by hand): the
commands without a window once each, the whole test suite with PyTorch's macOS build and the models (stopped by a
timer of Python's, macOS having no `timeout`), the pinned macOS build of the translation program installed and
started (`--version`, its libraries by `otool`, what it takes on disk and the devices it finds printed), the tests
against a real Keychain - a keychain of the run's own, made the default and the only one the user's search list
names, so that no dialog of the runner's login keychain can come (`TASLATION_TEST_KEYCHAIN=1`) -, an export made on
macOS for the import on the other systems, and the table of what passed, failed and was skipped (the script Linux's
run takes). Tk is refused in
the suite's own process on macOS as on a machine without a display (tests/conftest.py, `TASLATION_TEST_MAC_TK=1` lets
it open): Cocoa makes a process's windows on its main thread alone and ends the process otherwise, which the window's
tests were not written for. Stage 3b's tests open their windows in child Pythons of their own, each on its own main
thread: the stand-in viewer of tests/test_macos_desktop.py (a Tk window, red with its right half blue, taking
commands on its stdin - minimise, show again, recolour, draw the same again, grow, rename, ask to come in front) and a
green `-topmost` cover; the suite's process reads them through the window server as the window reads the viewer. Each
system keeps its own stand-in script; what X11's and macOS's tests share of them - the child Python started, its
answers read, its end, the wait for the window server, the colours - is tests/standins.py's. Before
any of that, the desktop's and the frames' calls are tried once in a child Python (`MAC_DESKTOP_CHECK`: its own Tk
window listed, streamed and captured, the displays, the pointer, the application in front), so that a function
declared with a wrong type ends the child and not the run; the tests take the `mac_desktop` fixture, which skips where
the window server cannot be read (not macOS, no aqua session, no Screen Recording permission, the check failed: the
reason said) and fails instead where the workflow sets `TASLATION_TEST_MAC_DESKTOP=1` - on the runner, whose
permissions are granted. macOS's frameworks are asked for real by tests/test_macos.py, each question in a child
Python (a function declared with a wrong type ends the child, not the run); on Windows and Linux the code that calls
them runs with them stood in (tests/test_osys.py, tests/test_macos_desktop.py and tests/test_macos_stream.py: the
window server, ScreenCaptureKit and pyobjc stood in). There is no Intel leg: PyTorch has published no build for Intel
Macs since 2.3. A step lists the lettering's font for each script as CoreText gives it and as the lettering takes it,
and the install step what pyobjc's packages take on disk. install.sh is run on a clean copy of the commit by macOS's
own bash with `--no-models`, twice (the second run must change nothing and say so), `taslation doctor` and
`llama-server --version` from the place it installed them, and a step says what Gatekeeper sees of the translation
program ("macOS's install path" below).

**What the first macOS run found.** CoreText draws Chinese on macOS 26 in PingFang UI, a collection in a private
folder that FreeType calls "unknown file format": the lettering would have set Chinese in Pillow's own font, which has
none. A face of CoreText's is taken only where FreeType opens it, the next of its cascade list for the language where
the first does not (`osys.macos.fonts_for`), and a known path is left out where FreeType does not open it or it lacks
the script's letter. The keep-warm of the GPU counted a spell of its own for a pass that was in flight when a page job
or a detection began (`gpuwake.GpuWake._keep_tick`); the test now holds a pass in flight until the work begins. Three
tests were made to Windows' and Linux's fonts - a quarter-turned line's ink by its centre (Arial Bold, the first Latin
font on macOS, moves it less than Comic Sans Bold: the words are found by the space between them now), and the made-up
pages of tools/bookpage_eval.py and tools/promo_video.py, drawn in Pillow's own font where their fonts' file names are
not there (they know macOS's now) -, and the reader who turns pages before the no-answer bound counted the real
seconds of a slow runner (tests/test_no_answer.py reads the client's waits by a clock of the reader's own: a request's
look at its cancel is one step of it). The second run found the keep-warm resuming early after a step behind the reader
(0.27 s after it on Linux, 0.18 s on macOS, against 0.3): the end of such a step, and of a read holding the layout
model's lock, is told by no one, and the pause was counted from the last look that saw the work under way, up to a look
before its end; it counts from the first look that finds the work over now (`gpuwake.SEEN_ONLY`), and a test ends the
work right before a look, the worst case, on every system. tools/promo_video.py knew no Japanese font of macOS's and
drew its Japanese lines in Arial there, which drew nothing for them: it opens Hiragino Sans by its whole path (Pillow
compares a bare file name with the font folders' names as they are written, and macOS may keep a Japanese name
decomposed).

**The faces of each script off Windows.** The side panes looked for Windows' font files alone and took Arial for
Japanese, Chinese, Korean and Thai on macOS (a case-insensitive disk finds arial.ttf there), which drew empty boxes;
they take the system's faces now, by file and PostScript name (`panes.MAC_FONTS`: Hiragino Sans W3, PingFang SC/TC,
Hiragino Sans GB/CNS, Heiti SC/TC Light, Apple SD Gothic Neo, Thonburi, Helvetica; `panes.LINUX_FONTS` after
fontconfig: Noto Sans CJK's face of the language, WenQuanYi, Nanum, Noto Sans Thai, Garuda, DejaVu), each only where
FreeType opens it and it has the language's letter, CoreText's cascade after them on macOS. The lettering's
Traditional Chinese is never set in a Simplified face (`render.fonts._FACES`, `_REGION`: PingFang TC, Hiragino Sans
CNS, Heiti TC by name on macOS, CoreText's face of Taiwan's region first; Noto Sans CJK TC on Linux, not the
collection's first, Japanese, face). Where no font has the letters of the window's language or of the language
translated into, the banner says so once (`ui.status.font_lines`, 17 languages; the window's own language in English,
which every font draws). tests/test_system_faces.py checks on each runner that the faces chosen are there, open and
cover sample words.

**What the first Linux run found in the core.** Pillow lays text out with libraqm wherever it finds FriBiDi at run time,
which is most Linux systems and not Windows (Pillow's Windows build looks for a FriBiDi DLL TASlation does not ship):
the same fonts lettered the sample page at other sizes there, right-to-left lines (turned by TASlation itself) would
have been turned again, and Hindi and Bengali shaped twice. The lettering's fonts are loaded with Pillow's basic
layout on every system now (`render.fonts.LAYOUT`), which is what Windows always had; `render.shaping.letter_by_letter`
no longer counts on libraqm. glibc's `%Y` writes a year before 1000 short and Linux has a local time for a time before
1970 where Windows has none: the caches list's `shown_time` writes the year's four digits itself and shows a zoned time
before 1970 as it is on every system. The inpainting's pass after the page, a thread of its own that ends with its
run, is lowered below normal for good on Linux too (`threads.lower_priority(for_good=True)`), as on Windows; other
workers still only where they can be raised again.

**What the second Linux run found.** Nothing more in the core; the failures left were tests whose page was drawn in a
face of Windows' and the Linux run draws in another (Noto Sans or Serif CJK Bold, Garuda Bold), and one leak between
tests that the merge of the jobs' files brought out on Windows too. Where a case asks something of the drawing that
another face changes, the test now asks it of the ink as drawn: the Thai lines are tried at widths that every word
fits in (a word wider than its line is broken inside on every system; "ขอบคุณ" is 57 px wide at 18 px in Leelawadee
UI and more than 60 in Garuda Bold), a block or a paragraph is held to the edges of its ink darker than the
detectors' threshold (Noto's faint edges at 13 px made the drawn box a pixel taller), and the fused bubbles read
whole are no region or one over both texts, never the two. The short words' slants (tests/test_slant.py,
`in_the_short_words_face`) stay with the face they were measured in, Microsoft YaHei Bold: in Yu Gothic Bold, Meiryo
Bold and Noto Sans CJK Bold the same short measure leaves "目元" turned 10 degrees upright and measures other words
some degrees off, a matter of the measure and the face of a book's lettering, not of the system. The leak:
`errorlog.setup` set the `taslation` logger to INFO for the session's file and `errorlog.shutdown` left it so, and
`caplog` in a later test of the same job counted INFO lines among its warnings; `shutdown` now gives back the levels
`setup` set. Windows' own ICU is 72.1 (Windows 11 here), the runner's Ubuntu has ICU 78.2; both cut the Thai sample
sentences only between their words (tests/test_breaks.py).

**Decisions of the first stage.** The secret store is reached through the `secretstorage` package (with `jeepney`,
both small, pure Python, the Linux back end of `keyring`; Linux only in pyproject.toml), not through `secret-tool`
(not installed by default, and its exit code is the same for "nothing found" and "the store failed" - taking a
failure for "no key yet" would make a second key and leave every file sealed with the first unopenable) nor `gdbus`
(one call per connection, and the Secret Service closes its session with the connection). Keys are never replaced or
deleted; a file names its key's id. A priority is lowered only where the process may raise it again
(`RLIMIT_NICE` or `CAP_SYS_NICE`), since a server or a thread left low for good would compute the reader's own page
slowly - on most desktops nothing is lowered; control groups, the one way an unprivileged process could give way and
take it back, are not used. ICU is loaded by its versioned name from the system's library folders alone, with ICU's
versioned function names (`ubrk_open_74`), the plain ones as a fallback.
Where no Secret Service answers (a desktop without a keyring, a server, a runner), the saved files are not written:
`protect` raises `Unavailable` at once (no wait for a bus), the book's translations stay in memory and are shown as
ever, and the person is told - in the window once, on the banner (the session held, below; never "free some disk
space"), doctor's "Saved files: CANNOT BE PROTECTED here (...)", a command's warning on stderr (`cli._say_unsaved`). Neither a plain
file nor a key in a file is the fallback: DPAPI's intent on Windows is that what a book's text is in on disk can be
opened by the person's own login alone, and a key file beside the files it opens (or anywhere the same user reads)
gives a copy of the folder the text with it - which is what the seal is there to prevent; writing in plain text
without a word would break the promise silently. These are a reader's translations and notes, not passwords, so
going without the saves costs the reader a re-translation, never a secret. (Should a keyring-less Linux be wanted
after all, a key file of mode 0600 outside the state folder, named in doctor's line, would be the owner's choice to
make; it is not made.) tests/test_keeping_work.py tries it with the real store's code over a session bus that is
not there. The window holds such a session from then on (`protect.hold`, Linux and macOS alone): at its start where
`protect.missing` names a store that does not answer, or at the first save the store refuses (a keyring not running,
its unlock prompt dismissed). Held, the store is not asked again (no prompt at every page), a save is refused before
anything is written, and a protected file of an earlier session is read as none (`CacheStore.open` and
`StoreFiles.load` start an empty copy in memory; a rename of the book is refused as before, nothing deleted): the
marks and series sheets are written whole, so a copy saved over the unreadable one would lose them. The banner says it
once, with Close (`ui.status.keyring_line`: the desktop's keyring on Linux, the login keychain on macOS, 17
languages); no status line at every page and no box at the close. What it costs: the session's translations are gone
when the window closes, and the books saved earlier show none of theirs until a start with the store answering - a
store that failed for a moment holds the session too, which the line says to restart for. Windows (DPAPI) is never
held. tests/test_session_hold.py.

**Decisions of stage 3a.** macOS's frameworks are called through ctypes, not pyobjc (MIT-licensed, but some tens
of megabytes of bridges for a few C functions per framework; the Objective-C calls are three, the Trash's, made with
`objc_msgSend` cast to each method's exact type - on Apple silicon a variadic call would pass the arguments where the
method does not look). The key is kept in the login keychain, a file-based keychain, not in the data-protection
keychain, which only a signed program with a keychain-access-groups entitlement may use; an item is read without a
question by the program that made it, and by another (a Python updated in place) after macOS asks the person once,
in its own dialog. Where the keychain cannot be asked (locked with no way to ask, a login over ssh) nothing is saved,
as on Linux without a Secret Service (doctor: "until the Keychain answers"). The Thai line breaks come from the public
tokenizer rather than from `libicucore`, which Apple keeps private. A thread's quality of service stands for its
priority because a thread may raise it again itself, where a process's nice value, once raised, stays.

**Decisions of stage 3b.** The C interfaces are still called through ctypes - CoreGraphics' window list, pictures,
displays, pointer and input time, the permissions' preflights, the Accessibility API, CoreMedia's and CoreVideo's
buffers, the event tap and CFRunLoop -, and so are the few methods of AppKit's the desktop asks (`NSScreen
screens` and `visibleFrame`, `NSWindow windowNumberAtPoint:belowWindowWithWindowNumber:`), each with `objc_msgSend`
cast to its exact type. pyobjc (MIT) is taken where ctypes would have to build Objective-C itself: ScreenCaptureKit
answers through blocks on queues of its own and calls an object of the program's that adopts its protocols
(`SCStreamOutput`, `SCStreamDelegate`), and the layer's AppKit panels are such objects too (classes of the program's
own: a panel that never becomes the key window, a view that takes the mouse's events). Only the
bridges needed are named, macOS-only in pyproject.toml (`sys_platform == 'darwin'`), pinned to the version the runner
proved: `pyobjc-framework-ScreenCaptureKit` and `pyobjc-framework-CoreMedia` (a frame's interval is a `CMTime`),
which bring `pyobjc-core` and `pyobjc-framework-Cocoa` (Foundation, AppKit) - four packages; the workflow's install
step prints what each takes on disk. pyobjc is never imported off macOS, nor on macOS before a stream is asked for
(`capture.macos.stream.bridge`). Where it is not installed, or the Screen Recording permission is missing, no stream
runs and the desktop takes the window's picture itself (`route` says why).

**Stage 3b: the desktop and the frames on macOS** (`capture.macos`: `quartz`, `desktop`, `stream`). `taslation.capture`
takes the two services' names (`PROVIDES`) in place of Windows' on macOS; `layer` and `keys` are macOS's own too (the
next paragraph), and `WINDOW_PART` is true there ("TASlation's window on macOS" below). What a window is: the
window server's number (a
CGWindowID: the desktop's ``hwnd``); Tk's ids of its widgets are none of them. The list (`list_windows`) holds the
windows on the screen at the ordinary level (layer 0: not the menu bar, the Dock, menus or panels) that have a title
and are not fully transparent, largest first. A minimised window is not on the screen, and macOS does not tell it from
one on another Space or of a hidden program: none is listed (Windows lists a minimised one), while a window chosen
before keeps its number (`window_minimised`: it exists and is not on the screen). The title is the window server's
(`kCGWindowName`; a browser's is its tab's), given for another program's window only with the Screen Recording
permission: without it the list holds TASlation's own windows alone, the log says once which permission is missing
(System Settings, Privacy & Security, Screen & System Audio Recording) and a capture of another program's window
raises a `CaptureError` naming it (`missing_permissions`). The class is the program's name as the window server gives
it ("Google Chrome", "Safari", "Firefox": `capture.windowinfo.BROWSER_CLASSES` has the browsers' macOS names), the
program the executable's file name (libproc). The places are in points ("Points and pixels on macOS",
docs/ARCHITECTURE.md): a window's frame without its shadow, the title bar included - macOS draws no frame of the
system's round a window, so all of it is its own area (`client_rect_on_screen`), and the title bar's rows are the
reading area's to leave out, as on Windows those of a title bar a browser draws itself. A display is CoreGraphics'
(its rectangle, its backing scale from its mode's pixel and point widths), a window's the one that holds most of it;
the work area is AppKit's visible frame of it (without the menu bar and the Dock), turned from AppKit's space (origin
at the bottom left, y upwards) into the window server's. The window in front is the frontmost ordinary window of the
application in front - the Accessibility API's focused application, which needs that permission; without it the
frontmost ordinary window of any program. The window under the pointer is AppKit's hit test (`windowNumberAtPoint:`),
which passes over a window that lets every click through (the layer's). A window counts as over another while it
is at a level from the ordinary one up to the utility panels' (0 to 19: Tk's `-topmost` among them; the Dock is 20,
the menu bar 24) and not fully transparent, and hides what lies under it while it is opaque. The last input is
CoreGraphics' seconds since any input of the session. The pixels: the stream's newest frame of the window, else its
picture now by `CGWindowListCreateImage` of the window alone (gone from the SDK since macOS 15, still in the system:
the runner's macOS 26 has it; where it is missing the capture fails) - both the window's own pixels whatever lies over
it, all of it at its display's backing scale, and both in sRGB: CGWindowListCreateImage's pictures (the window's, and
the screen's in `capture_screen_rect`, which only Windows' own fallback calls) come in the display's colour space and
are drawn again into a bitmap of sRGB's (`quartz.srgb_pixels`), so that a capture's colours do not depend on its way
(on a Display P3 display sRGB's (250, 50, 50) is about (230, 71, 62)). A window is asked of the window server alone
first and, where that lists nothing or lists it off the screen, looked for among all of its windows (`quartz.window`),
lest one off the screen be taken for gone or taken as the lone answer has it - that answer is not promised for a
window off the screen, and on ci/linux-65 it gave the layer's pane not shown yet the level 0 and bounds of 0 x 0
where AppKit had given it 4 (the layer's test reads AppKit's levels at the start, the window server's once each
window shows). The stream is ScreenCaptureKit's of the window alone
(`SCContentFilter(desktopIndependentWindow:)`), made to the window's points times its scale in 32-bit BGRA, sRGB,
without the cursor or the shadow, at most one frame in `update_ms` (`minimumFrameInterval`): Windows' contract
(`wgc.Frame`, the counts, changes, arrivals and listeners), with what differs said in the module - ScreenCaptureKit
sends a frame when the window's picture changed and "idle" frames otherwise, which are none here, so a window that
draws the same picture again may give no frame at all (the counts of `Frame.same` are fewer than on Windows); a resize
is taken up by the running stream (`updateConfiguration`, the count going on) and a new update interval too (the
module's functions over its one session are X11's, `capture.onesession`, "The stream on X11" below); the
session ends when the window server lists the window no more or the stream stops with an error. A session's start
(the windows ScreenCaptureKit shares, the stream's start) takes longer than `START_WAIT_S`, so the first capture of a
viewer may be its picture now; the frames come from then on. tests/test_macos_desktop.py and
tests/test_macos_stream.py try all of it with the window server, ScreenCaptureKit and pyobjc stood in on every system,
and on the macOS runner against the stand-in viewer: listed with its title, program and process, its places, its own
pixels under a green cover while the screen shows the cover, minimised and shown again, its frames as it draws, the
same picture drawn again told as no change, the capture cut from the newest frame, a resize, and the session's end
with the window; tests/test_cross_system_export.py measures there, as on the X leg, a page shown by a stand-in and
captured, against its fingerprint drawn directly and the one the Windows export holds (its route and the backing scale
said with it). On the runner (2.5.4, ci/linux-24) every page's capture differed from its drawing in the same 178
pixels, none within 24 pixels of a top corner and all 178 within 24 of a bottom one: the window's rounded bottom
corners, which macOS cuts from a window's own picture and which the stand-in's canvas reaches, as it fills the window
to its foot. Nothing is done about it: a viewer's page does not reach the window's corners (a frame, a toolbar or a
margin lies between), the fingerprint was within the lookup width all the same, and counting those pixels as the
page's would only put back what the window server does not draw. The runner's display is of 1 pixel a point: a
Retina display's 2 (pictures twice the size, Tk's drawing of a picture doubled), several displays, a full-screen
Space and a real viewer are for a real Mac. The runner may show a window of its own over the stand-in (2.5.4: one of
260 x 250 points in the middle of the display, over the stand-in's right half): tests/test_macos_desktop.py judges
the screen's picture only where no other window lies (nor within `SHADOW_PT` of one, for its shadow) and says in the
run's log which windows they were. The same run's macOS leg met, in tests/test_behind_replay.py, a defect of every
system's, not of the port: a turn that came as a translation of the work behind the reader began, before its first
request, made `translate_units` return with nothing asked and the page was finished as failed - never translated
behind the reader (2 of the pass's 3 pages done). The moment is narrow - 128 passes on Windows with the turn, the
reads and the requests moved about never met it -, so it is made to come in tests/test_backlog.py and
tests/test_catch_on_sight.py
(`stop_as_the_run_begins`); such a step now stops as one stopped in a request does, the page left for a later step
(`backlog._stopped_without_a_request`).

**Stage 3b: the see-through layer and the turn inputs on macOS** (`capture.macos`: `layer`, `keys`). The layer is
Windows' `SeeThrough` with the system's answers and acts in their place, as X11's is (the module names each); its
windows are three of AppKit's panels - the lettering's and the two side panes' -, each borderless, non-opaque,
shadowless and NON-ACTIVATING (a click on it never makes TASlation the application in front, and it never becomes the
key window: the viewer keeps the keys), at a panel's level (the lettering at the floating one, the panes one above
it), on every Space and as auxiliary windows over a full-screen one (`canJoinAllSpaces`, `fullScreenAuxiliary`), out
of the window cycling, never hidden while TASlation is not in front, each picture the contents of a layer of
CoreAnimation's (a CGImage of the layer's own premultiplied BGRA bytes). Cocoa makes and changes windows on the main
thread alone, so `start` makes them there (Tk's thread) and refuses on any other; the window thread decides as on
Windows and hands the newest of what it decided - a picture, a place, shown or hidden, the boxes where a window takes
the pointer, the cursor - to the main thread, which applies it at its next turn of the run loop
(`performSelectorOnMainThread:` without a wait): nothing waits for the main thread. macOS has no input region a program
may set (Windows' alpha, X11's shape extension): a window lets every press through or takes every one over its whole
frame. So the main thread sets each window's `ignoresMouseEvents` by where the pointer is - taken while it is in one
of the boxes the window's picture takes (the left pane's opaque pixels, the right pane's plates, while editing the
page but its holes: `alpha_boxes`, `edit_input`, shared with X11's layer in `capture.layerinput` now), let through
otherwise - at each move of the pointer (AppKit's monitors of the mouse's moves: no permission, no event taken) and at
each look, never while a button is held. The windows' views queue AppKit's mouse events for the window thread, which
gives them to the code it shares with X11's layer (`capture.layerpointer`: a pane's click, editing - Windows' own
underneath -, the viewer made the window in front at a press; each layer's `_pane_event` and `_edit_event` put its
system's events in that module's form, macOS's views queue them in it); Control with the first button is the second,
as macOS's secondary click. A press on the layer while another program is in front first makes the viewer the window in
front (`desktop.give_foreground`: the Accessibility API raises the window and makes its application frontmost, else
AppKit activates the program). The layer's space is the viewer's display's pixels (docs/ARCHITECTURE.md "Points and
pixels on macOS"); Tk's windows placed by its places take them in points (`tk_scale`, `ui.seethrough.tk_box`). The
keys of the actions on the page are a Mac's own: Control and Option with the action's letter (`ui.shortcuts`
`Action.mac_keys`) - Translate ⌃⌥T, Show translation ⌃⌥S, Open the menu ⌃⌥M, Add a place to translate ⌃⌥A, Drop the
chosen regions ⌃⌥D, Undo on the page ⌃⌥Z, Redo on the page ⌃⌥⇧Z (Redo as Command+Shift+Z is to Command+Z). Windows'
keys have no counterpart there (no Insert key; a Mac's Delete is Windows' Backspace; the F keys are the media keys
unless Fn is held), Command's combinations are the browsers' and macOS's own (Safari's, Chrome's and Firefox's
shortcuts are Command, Option+Command, Control+Command and Control+Tab ones), Control alone is the text fields'
editing and Option alone types characters (Option+T is †); macOS's own Control+Option shortcuts carry Command too
(Control+Option+Command+8, the inverted colours) and Control+Option+Space, the input source's, has no letter. Known
clashes, neither detectable: VoiceOver while it is on (its VO keys are Control+Option) and a program of the person's
own that took a Control+Option letter (a window manager's, say). On the page a key must be such a letter with or
without Shift (`Keymap.why`: "mac_page", said in every language); the dialogs' keys stay Tk's Control bindings
(Control is the ⌃ key on a Mac too). The keys are named with a Mac's symbols on a Mac (`key_text`: ⌃⌥⇧T, ↩, ⎋, ⌫, ⌦)
and the menus get Tk's words for them (`accelerator`: "Control-Option-t", a small letter - a capital would add Shift
to AppKit's key equivalent); the window's sentences that name Insert, Delete or Windows have a Mac's in their place
(`shortcuts.MAC_KEYBOARD_TEXTS`, `for_keyboard`: the help, a tip of Settings, the status line while editing, two
reasons), their translations in taslation/locales/features/mac_keys.py - on Windows and Linux every word is as it was,
byte for byte (`mac_keyboard` is macOS alone). The Shortcut keys dialog reads a pressed key by its letter on a Mac
(`key_of_event`: Tk names Option+T "dagger"; the letter from Control's control character, else from the key code's
top byte, the ANSI keyboard's place, `keys.ANSI_LETTERS` through the seam's `capture.mac_letter_at`; Command: no key
of TASlation's). The layer takes them where
Windows registers its hot keys (`_take_key`, `_let_key`, on Windows' own rule `_key_tick`: while wanted and the
viewer's window in front): the event tap (`keys.ActionKeys`) swallows - returns NULL for - a key down whose process is
the viewer's, whose modifiers are exactly the key's (Caps Lock aside) and whose letter (the layout's, read by
``CGEventKeyboardGetUnicodeString``: a control character with Control, else the key's place) is the key's; its
auto-repeats and its key up are swallowed too, as Windows' hot key takes the key from the viewer, and the press is
handed to the layer's thread, which does it as Windows' WM_HOTKEY (`_hot_key`). The turn keys are not touched by it:
they are held and given on, never swallowed. The tap is the turns' while that one is enabled, else one of the keys'
own, enabled only while a key is held (the viewer in front) - no new permission: the Accessibility permission the turn
keys need already. A Control+Option letter typed in TASlation's own windows stays Tk's (the tap takes only keys going
to the viewer's process). The cursor while editing is set as best it can be (the program in front owns the cursor).
The turn inputs are an event tap of CoreGraphics' where the window server has named each event's process
(`kCGAnnotatedSessionEventTap`), on a thread of its own with its run loop: a turn key while the key goes to the
viewer's program and the viewer's window is in front, a tick of the wheel over the viewer's window (a mouse's each
tick, a trackpad's gesture once at its first movement, its momentum none; not with Control or Command, the zoom) and a
primary click on it are handed to Windows' `TurnKeys` - the code Windows' hooks call. "Over the viewer's window" is
the window the window server names as taking the mouse's event (or under the pointer); where it names none - the two
fields are a mouse event's, and on the runner (ci/linux-26) a tick posted over the stand-in reached the tap with its
movement yet was not taken for one over the viewer -, an event that goes to the viewer's program at a place within the
viewer's window (its bounds as the tap's thread last looked) is (`Hooks._over`); what the tap read of the last tick is
kept for the tests' notice (`Hooks.last_scroll`). The tap is an active one: the
window server gives the session's input on only when its function returns, so a turn input is HELD while the page on
show is secured (the newest frame by reference) and the very event goes on to the viewer after it - its target,
modifiers, auto-repeats and key up as they came -, as Windows' hook (`CallNextHookEx` after the secure) and X11's
synchronous grab (`ReplayKeyboard` after it) hold theirs. No event is taken out (NULL) to be posted again once the
page is secured: nothing swallowed, nothing sent again, as on Windows ("Following the page turns by the reader's
keys"); on macOS a posted event would also be a new one of TASlation's process, its target decided again as it is
posted, and one held for later would be lost should TASlation stall or macOS disable the tap meanwhile. The hold is
bounded by macOS's own limit on a tap's function: past it the tap is disabled and the events go on without it (never
lost), and it is enabled again at the notice; secure input (a password field) gives the tap no key. It is enabled
only while it is wanted (the viewer's window or one of TASlation's in front): macOS gives this thread no cheap notice
of the window in front, so it looks every 0.25 s (`WANTED_S`) and at once at each `refresh` and `stop`. Without the
Accessibility permission the tap is never asked for (no dialog of the system's: `quartz.accessibility_allowed` only
looks), the permission is named in the log once and the turns are followed by the frames alone; it is looked at again
every 5 s while the tap is wanted. macOS tells the tap's function that it disabled the tap by a notice in place of an
event, of two kinds, counted in `Hooks.disabled`: "timeout" (kCGEventTapDisabledByTimeout: the function kept an event
past macOS's limit) and "input" (kCGEventTapDisabledByUserInput, of which Apple's header says no more than "disabled by
user input" - the secure input of a password field, say, whose keys a tap never sees anyway). At either the tap is
enabled again while it is wanted (`Hooks._disabled`), the first of each kind is said in the log (a hold too long as a
warning, the input's as information), and the last notice is kept as it came (`Hooks.last_disabled`: why, whether the
tap was wanted then, the milliseconds since TASlation's own last disabling and enabling of the tap). The "input" kind
is ALSO the window server's echo of TASlation's own disabling: on the runner, where no one types, the keys test saw one
"input" and no "timeout" (ci/linux-28), and its notice of the last one (ci/linux-29: `{'why': 'input', 'wanted': True,
'own_disable_ms': 0.1, 'own_enable_ms': 0.1}`) showed it came 0.1 ms after the tap was disabled at its making - the
tap was made enabled (CGEventTapCreate has no option to make one disabled), `_make` disabled it at once and the same
look enabled it again. So `_make`, called only where the tap is wanted, now leaves it enabled as it is made (enabled
once: `hooked`, `installs`), and the runner's keys test asks for no "input" notice at all; and an "input" notice
within `ECHO_S` (0.25 s) of TASlation's own disabling (the tap no longer wanted: `_look`) is counted apart as "own" and
not said. The bound: the echo is handled as soon as the tap's thread is back in its run loop - at once after the look
that disabled the tap, unless events held before it are given on first, a few milliseconds each -, so 0.25 s is far
beyond it, and short enough that a person's input in it is unlikely; one counted wrongly changes only the count and
the log line, never what is done (an echo finds the tap not wanted and leaves it disabled, or enabled again by a look
meanwhile, where enabling it again changes nothing). Nothing is lost to the viewer while the tap is disabled: a
disabled tap is passed by, and the events meanwhile go on to their programs as without TASlation; what is lost is the
tap's sight of them - a turn input in the gap is neither held nor counted, and its page is followed by the viewer's
frames, as without the permission. The gap lasts until the notice is handled on the tap's thread, which waits in its
run loop but for its looks and the function's calls. The keys test's notice says the counts and the last notice, the
App test's notice the App's counts (the App runner's facts: the turns' `disabled`). The App's securing
is a reference to the newest frame under the session's lock (`stream.secure`); the tap test's securing asks the stand-in
what it was given, by a command the stand-in answers without a turn of Tk's event loop ("given": one that turned it,
"facts", made a call of the tap's function 560 ms long on the runner, ci/linux-27 - Tk's loop asks the window server for
events, which held the input meanwhile), and its notice says the securing's times and whether macOS disabled the tap.
tests/test_macos_layer.py and tests/test_macos_keys.py try both with AppKit, pyobjc's classes, CoreGraphics and
CoreFoundation stood in, on every system; on the macOS runner the layer runs in a child Python of its own on its main
thread over the stand-in viewer (its patch on the screen over the viewer, letting a click through, left out under a
cover, following a recolour; the panes beside the page; editing's input; its windows gone at its close), and the tap in
the suite's process on the stand-in. A test that moves the pointer or posts a key does so only where the macOS workflow
sets `TASLATION_TEST_MAC_KEYS=1` (tests/conftest.py `MAC_KEYS`, `mac_sends_keys`: the twin of the X leg's
`TASLATION_TEST_KEYS_DISPLAY`) - the pointer moved onto the runner's own stand-in, a right arrow, a tick of the wheel
and the keys of an action posted to the stand-in in front, never anything on a person's Mac -, and the tap's test is
skipped with a notice where the tests' process has no Accessibility permission. AppKit's hit test
(`quartz.window_number_at`: the window a press
would reach) is asked in the layer's child, a process with an application of AppKit's as TASlation's own is; in the
tests' process, which has none, it answered 0 over the stand-in (ci/linux-26), and the notices say both answers. A
Retina display, a full-screen viewer, several displays, a trackpad's gestures, the cursor over a program not in front
and a real viewer are for a real Mac.

**Stage 3b: TASlation's window on macOS** (step 5). `taslation gui` and `taslation read` run on macOS where the window's
preflights pass (`cli._no_window_part`, `cli.macos_window_part_missing`): the desktop of a person logged in at the Mac
(`osys.display_session` "aqua", not a login over ssh), the Screen Recording permission (another program's window listed,
titled and captured) and the Accessibility permission (the turn keys' tap, the application in front, the viewer given
the foreground). The permissions are only looked at, through the seam (`capture.permissions_missing`:
``CGPreflightScreenCaptureAccess``, ``AXIsProcessTrusted``) - no dialog of the system's is brought up -, and what lacks
is said in one line in the window's language (`cli.WINDOW_PART_NEEDS_AQUA`, `WINDOW_PART_NEEDS_SCREEN_RECORDING`,
`WINDOW_PART_NEEDS_ACCESSIBILITY`, each naming the place in System Settings; both permissions missing: both lines, one
after the other; the words in every language of the window, taslation/locales/features/macos_session.py); doctor's
"Capture:" line names the same. `capture.WINDOW_PART` is true on macOS, so the window asks there what it asks where the
system does what Windows does (the windows listed, the viewer named with --window chosen and watched for: `ui.viewers`).
The window events (`capture.macos.events`, the `desktop` service's `WindowEvents` and `ForegroundNotes` there - the
foreground's notes `capture.shareddesktop.ForegroundNotes` over a `WindowEvents` of their own, as X11's): a thread
looks at the window server - the window in front, and the watched window's title, bounds and whether it is on the
screen - and notes what changed as Windows' and X11's do ("front", "renamed", "moved" with `on_moved`, "closed"; a
window server that does not answer is no change, never a closing). It is WOKEN BY THE PROGRAMS' NOTES: an AXObserver of
the Accessibility API's for the viewer's program and for the program in front (`events.Observers`; never TASlation's
own, whose answers would come from Tk's main thread), each set on the program's application element - which needs no
window's element, so nothing is looked for by place and size -, with its windows moved, resized, minimised and shown
again, retitled, made and gone, its focused and main window changed, and the program activated, deactivated, hidden and
shown (`NOTIFICATIONS`); the observers' sources are on the thread's own run loop, which it waits in a slice of
`EVENTS_S` at a time (``CFRunLoopRunInMode`` returning after a source), so a note has it look at once. The notes only
wake it: what changed is what the look finds. After a note or a change it looks every `EVENTS_S` (0.1 s) for `BURST_S`
(1 s), a drag told of at its start only; else every `SAFETY_S` (0.5 s), the safety net. It looks every `EVENTS_S`, as
it always did, where the notes cannot come: no Accessibility permission (looked at, never asked), another system, a
program that takes no observer or accepts none of its windows' notes, and a program that takes it but does not tell -
one whose window a look every `SAFETY_S` found changed with no note before it, `UNTOLD_AFTER` (3) times (said once in
the log). No new permission (the turn keys' Accessibility), no new package (ctypes, `osys.macos`); each program's
answers are waited for `quartz.AX_TIMEOUT_S` at the most. NSWorkspace's notices would tell only of a program come to
the front, on Tk's run loop through pyobjc: not used. A page turned is followed by its frames and the turn keys, not by
these notes. With them the viewer is followed by events (follow = "events") and the following of the turns by the
keys begins, as on Windows and X11. The places of the layer's that place one of Tk's windows or menus (a pane's tip and its menus,
the target languages' list, a dialog kept clear of a pane, the area editor, the place entry) are made Tk's points first
(`ui.seethrough.tk_box`, by the layer's `tk_scale`: its `space_scale` on macOS, 1 on Windows and X11 - nothing changes
there). The keys of the actions on the page are a Mac's own (the paragraph above). tests/test_macos_events.py tries the
looks with the window server stood in, and the observers with the Accessibility API and the run loop stood in (set and
let go of with the programs, refused, silent, a note that wakes the thread), on every system; on the runner the
stand-in viewer renamed, grown, minimised and shown again, and closed, and how soon a move and a resize of it are noted
with the notes and with the polling of before (its notice: the delays from the stand-in asked to the note, the looks a
second, the notes that came). tests/test_mac_keys.py tries a Mac's keys on every system (the table, the rule, the
names, the sentences in every language, the tap's swallowing with CoreGraphics stood in, the layer's holding), and
tests/test_macos_keys.py posts ⌃⌥T to the stand-in on the runner (swallowed, its press handed on; ⌃T and a Right
arrow after it reach the stand-in); tests/test_osys.py the preflights' lines; tests/test_macos_app.py runs the
window from end to end on the runner as tests/test_x11_app.py does on the X leg - the same runner, tests/x11_app_run.py,
with nothing of X11's in it, over the same stand-in viewer, its translations the canned engine's -: the viewer its query
names chosen, its frame's place, followed by the window events with the turns followed by the keys, the page read and
its lines translated, the lettering on the screen where the patches are (the runner's display is of 1 pixel a point),
the side panes beside the page, a Right arrow posted to the stand-in in front where the workflow allows input and the
tests' process has the Accessibility permission (held by the tap while the page is secured, given on, the next page
shown, read and translated), and its windows gone at its close. The tap is on only while the viewer's window (or one
of TASlation's) is in front, Windows' rule (`ui.turnfollow._turns_hooks_wanted`); on the runner another program is in
front at the start ("front": "other", ci/linux-27, where the test waited for the tap before giving the stand-in the
front), so the test gives the stand-in the front first and then fails within 10 s, with what the hooks counted
(made, enabled, refused), if the tap is not on. The runner's own alert (a window of 260 x 250 points at (382, 118))
lies over the middle of its display of 1024 x 768 points, which the page at a size the OCR reads covers wherever the
stand-in stands: the patches under it are left out, as they should be, and the lettering's test says in its notice
which, and under which windows. A window over the viewer is said in the log by its program on macOS
(`capture.macos.layer.cover_facts`: the window server's program name and the executable's, its level and opacity,
never its title; the viewer's own process not named), where Windows' class and flags have no counterpart.
tests/test_macos_keys.py shows the hold itself: a turn key posted to the stand-in reaches it once, in order, only
after the page was secured. A Retina display (Tk's places in
points against the layer's pixels), a full-screen viewer and a real viewer are for a real Mac; the hints that name
Windows' keys (the action keys) are not changed for macOS yet.

**macOS's install path** (install.sh on a Mac, EXPERIMENTAL; in README and INSTALL, and in the changelog's 2.8.0
entry). One
script for Linux and macOS, not a second one: the most of install.sh is the same on both - the options, the venv, the
pip installs, the three runs of setup_models.py with their exit codes, the final check and its words -, and what
differs is the look at the system (`linux_system`, `macos_system`) and macOS's last words (`macos_after`). It runs in
the bash every Mac has, 3.2 (/bin/bash, which the macOS workflow runs it with): nothing of bash 4 in what runs there
(no empty arrays under `set -u`, no `sort -V`, no here-document inside `$( )`). In Terminal, from the repository's
folder, `./install.sh`:

1. *This computer.* Refused in one line, before anything is made: an Intel Mac (`sysctl hw.optional.arm64` is not 1:
   "Intel Macs are no longer supported", as neither PyTorch, since 2.3, nor llama.cpp's translation program, after
   b13171, is built for them; update.sh says the same before anything else), a terminal that runs under Rosetta 2 (`uname -m` says
   x86_64 on Apple silicon: its Python would too), macOS older than `MACOS_FLOOR`, 14 - the builds of PyTorch on PyPI
   TASlation is tested with are made for 14 and newer (their wheels' tag, macosx_14_0_arm64: torch 2.15 on the runner,
   2026-12), NumPy's newest too, and pip would take older ones below it, which nothing is tested with; pyobjc's 13.1
   wheels go back to 10.13 and the ScreenCaptureKit calls TASlation makes are 12.3's, so neither sets the floor -, root.
   Python: $PYTHON, else python3.13, 3.12, 3.11, python3, python on the PATH, then Homebrew's (/opt/homebrew/bin) and
   python.org's (/Library/Frameworks/Python.framework) places - for a shell whose profile has not been given them -,
   each taken only where it is 3.11 or newer and a program for Apple silicon (`py_fault`); never /usr/bin/python3,
   macOS's stand-in for the command line tools' Python 3.9, which, where the tools are not installed, brings up the
   system's offer to install them. None found: the one line recommends python.org's installer for macOS first (it
   brings tkinter; then its "Install Certificates.command" once, the step the script checks below) and names Homebrew
   second, for a person who already uses it (`brew install python@3.13 python-tk@3.13`, with the caution that a later
   `brew upgrade` can replace that Python, after which install.sh has to be run again - the venv's Python is gone then,
   which TASlation.command says too); either is accepted, and nothing is run - no Homebrew command, no installer
   (owner's choice, 2026-12-09; tests/test_osys.py checks the order of the parts). A Python without
   certificates for HTTPS (python.org's, until its "Install Certificates.command" has run once: Python's own HTTPS
   trusts its OpenSSL's certificates, never the keychain - pip carries its own and would not show it, setup_models.py's
   downloads would fail) is refused with that command named; a Python without tkinter is said (the window needs it; the
   commands without a window do not) with `brew install python-tk@X.Y` for Homebrew's, and the run goes on. A login
   over ssh is said: the window needs the desktop of a person at the Mac.
2. *The program files.* .venv in the folder, PyTorch from PyPI (its one build for Apple silicon, MPS in it), then
   `pip install -e .[backup]`, which brings the pyobjc packages pyproject.toml pins for macOS. The packages are left as
   they are where `INSTALL_STAMP` (.venv/taslation-install.stamp: the extras, pyproject.toml's SHA-256, the Python's
   version) says they were made from this pyproject.toml with this Python - TASlation's own code is installed as
   editable and needs no new install.
3. *The models and fonts* (left out with `--no-models`), with the same licence questions and pinned hashes as on the
   other systems: setup_models.py asks them.
4. *The translation program*: `setup_models.py --engine cpu`, the program's own install code (`install_engine`): the
   pin's macos-arm64 archive (Metal in it), checked against its size and SHA-256 before it is unpacked. macOS's
   quarantine mark (com.apple.quarantine) is what makes Gatekeeper assess a program at its first start and refuse one
   that is not notarised - llama.cpp's builds for macOS are not; the linker signs them ad hoc. A file gets the mark only
   where the program that writes it asks for it (an application that declares LSFileQuarantineEnabled - a browser, a
   mail program - and, by what is reported, programs started inside some of them); Python's urllib and tarfile ask for
   none, so the files carry none where Python runs in a plain terminal. Where they carry it all the same, it is taken
   off the release's unpacked files alone, after the check against the pin (`setup_models.unquarantine`, the one
   attribute, a link's own and never what it points to), and the run names them. Nothing of the system's policy is
   changed: no `spctl --master-disable`, no `xattr` by hand, no sudo. What the runner showed is in the macOS workflow's
   notice "Gatekeeper and the quarantine mark on the runner" (the archive the program's own download fetched, the
   files its unpacking wrote, the installed files, `codesign -dv`, `spctl --assess`, `spctl --status`).
5. *The final check*, `taslation doctor` (its lines name install.sh where something is missing: `cli.installer`,
   `cli.engine_missing`, `cli.model_missing_how`; on Windows install.cmd and llama-server.exe, as before). A run that
   changed nothing - every file of the folder (but .git and Python's caches) and of TASLATION_MODELS_DIR the same in
   path, size and time before step 2 and after step 4 (`fingerprint`) - says "Nothing was changed: everything was
   already installed here." before it.
6. *The two permissions* (`macos_after`), said and never asked for: no settings pane is opened, no dialog of the
   system's brought up (doctor's preflights only look). macOS gives a permission to the program responsible for the one
   that asks - started from a terminal, the terminal (Terminal, iTerm, Visual Studio Code's terminal: named from
   TERM_PROGRAM) - and every program run in it then has it: System Settings > Privacy & Security > Screen & System Audio
   Recording (macOS 15's name; Screen Recording on 14) and > Accessibility, the terminal turned on (added with + where
   it is not listed), the terminal quit and opened again; `taslation doctor` names what still lacks.
7. *The start*: by double-click, TASlation.command in the folder (below), which the Finder opens in Terminal - so
   Terminal needs the two permissions too where the install ran in another terminal (said then, "too (Terminal's own,
   beside iTerm's)"); where the folder's launcher carries the quarantine mark (`LAUNCHER_MARKED`, looked at with the
   venv's Python, getxattr through ctypes: nothing is taken off), a line says that macOS asks once before its first
   start, with where to allow it; or `"<folder>/.venv/bin/taslation" gui` in that terminal. Either way TASlation runs
   in that terminal window, which stays open while it is used. *The removal*: the folder (the program files,
   the translation program, the models; the models' folder TASLATION_MODELS_DIR names, where set), the state folder
   (~/.taslation or TASLATION_STATE_DIR: settings, translations, series sheets, logs), the saved files' key in the
   login keychain (Keychain Access, or `security delete-generic-password -s "TASlation saved-files key"` until no such
   item is found: one item per key), the terminal's entries in the two lists (select, "-"; Terminal's too where it got
   them for TASlation.command), and pip's downloads (~/Library/Caches/pip) if the space is wanted back.

**The window's texts that name a Windows step** (install.cmd, update.cmd) are whole sentences of their own off
Windows, in all 17 languages, never a placeholder filled per system (a placeholder would leave each language's
sentence built around "double-click" half right): the window's catalog keys through `systemtexts.ELSEWHERE` and
`for_system` (the caches dialog's missing export, the status line's lettering that cannot be shaped, the update
dialog's newer version - which off Windows offers Update now with a sentence of its own naming ./update.sh --back
(update.sh in a terminal window, below), and only where no terminal program is found no Update now,
`ui.updates.updates_itself`, saying to download the new version, unpack it over the folder and run install.sh
again), the messages through `messages.TEMPLATES_ELSEWHERE`
and each `message_texts` module's own (the models, readers and layout model that are missing, the translation program
that is not installed). Windows' sentences stay byte for byte (pinned in tests/test_systemtexts.py). Left as they are,
on purpose: texts reached on Windows alone (`systemtexts.WINDOWS_ONLY`: update.cmd that could not be started; the
update dialog's file check), the line that says the window needs Windows (shown on the other systems, where Windows is
the point), the double-clicks of the mouse in the window's help (the same on every system), the log's lines and the
comments. tests/test_systemtexts.py sweeps the package's catalog keys and
messages for a Windows file name (`WINDOWS_FILES`) or the double-click word (`DOUBLE_CLICK`) and renders every such
text for Linux and macOS in every language.

**The window's texts that name a part of Windows' desktop** go the same way: `systemtexts.WORDS` (Linux, and macOS
where it has no word of its own) and `systemtexts.MAC_WORDS` (macOS), translated in locales/features/system_words.py;
the messages through `messages.TEMPLATES_WORDS` and `TEMPLATES_MAC_WORDS` and each `message_texts` module's own. Linux
gets neutral words that hold on any desktop, macOS its own: the library's Delete moves to the trash (macOS: the Trash;
废纸篓, Prullenmand, Çöp Sepeti, Lixo, ゴミ箱 there), "restart your PC" is your computer or your Mac, the saved files
are protected for "this user" (Windows: this Windows user), Help's "Your data" names what leaves them unreadable there
(a keyring made afresh, a reset login keychain, a new user account, a reinstalled system), Japanese 「この PC」 in the
fonts' lines is このコンピューター or この Mac, the text size's tip names the desktop's or the Mac's size, a minimised
browser is brought back from the desktop's panel or window list (macOS: the Dock), the viewer shown again "was
minimised", the keys Windows keeps for itself (Tab, F10, Alt+F4: the Shortcut keys dialog's reason) are the
desktop's on Linux (a Mac's are its own, `ui.shortcuts.MAC_SYSTEM_KEYS`). Three say what is different there, not only
the word. The way to the menu: TASlation's own window has no taskbar button off Windows, so the note of a left pane
with no room and Help's panes paragraph name the system's own way (`ui.menu_way`: TASlation's icon in the Dock, whose
click comes to Tk as the application's reopening, ``::tk::mac::ReopenApplication``; on X11 a window of its own kept
minimised in the desktop's panel or window list, `menu_way.PanelEntry`, shown again at a click there and minimised
again at once) - and where the window manager keeps no such entry, the note says to widen the viewer's window
(`seethrough.NO_ROOM_WIDER`). The colours: "as the system is set" follows the system's light or dark there too
(`osys.appearance`: macOS's appearance, ``AppleInterfaceStyle`` through CoreFoundation's preferences; on Linux the
freedesktop.org settings portal's ``color-scheme`` over the session's D-Bus with jeepney, which the Secret Service's
package brings, else ``GTK_THEME``, GTK's settings.ini and KDE's kdeglobals; asked in the background, the answer kept,
looked at every 2 s - TASlation's window never comes to the front there), and where the desktop tells nothing of it
the dialogs offer Light and Dark alone, the tip saying why (`ui.dialogs.settings.theme_choices`, `theme_tip`) - a
setting of "system" shows as Light and is kept until another choice is made. The sweep reads every text the window
shows on Linux and macOS, every message, in every language, for the words of Windows' desktop
(`systemtexts.WINDOWS_WORDS`: Windows, PC, the Recycle Bin, the taskbar in each language's word); set apart, each with
why: the high contrast line (Windows alone), the line that the window needs Windows and the Windows part's own guard.
Both kinds, the files and the words, are laid over Windows' texts by one rule, for the window's keys, the messages'
English and every language's alike (`systemtexts.layered`: Windows' own table as it is, the very object).

**The start by double-click on macOS: TASlation.command** (EXPERIMENTAL; the owner's choice for now, 2026-12-09 -
the application bundle waits). A tracked bash script in the repository's folder, mode 100755 in git (a
clone and GitHub's source ZIP give it its executable bit; .gitattributes keeps it LF: `*.command text eol=lf`), for
macOS's /bin/bash 3.2. The Finder opens a `.command` file in Terminal, which runs it:

* It finds its own folder from wherever it is opened, a symbolic link to it followed link by link (bash 3.2 has no
  `readlink -f`; at most 40 hops), then `cd -P` for the folder's real path; a Finder alias is no link - the Finder
  opens the file the alias stands for. It runs nothing outside that folder.
* Where `.venv/bin/taslation` or `.venv/bin/python` is missing it says so in one line and, in a second, to run
  install.sh first (`cd "<folder>" && ./install.sh` in Terminal) and open TASlation.command again after it; where the
  venv's Python no longer runs (the Python it was made with replaced since - a `brew upgrade` of Homebrew's -), it says
  that with "install.sh again". Exit status 1. (A folder moved after the install is not caught there: the venv's
  Python still runs, `taslation`'s first line names the old place, and bash's "bad interpreter" and the exit status
  line say it; install.sh again mends it.)
* Otherwise one line says that TASlation runs in this window and closing it quits TASlation, and it runs
  `.venv/bin/taslation gui` there (no arguments passed on: the Finder gives none, and bash 3.2's `set -u` refuses an
  empty `"$@"`). Its exit status is TASlation's; a failure is said in one more line ("TASlation ended with exit status
  N (what it said is above).").
* *Terminal's window stays open while TASlation runs* (decided): TASlation is a process of that window - Terminal is
  the program macOS gives the two permissions to, and closing the window (or quitting Terminal) ends TASlation with
  it. The launcher does not detach it (a TASlation that outlived its window would lose the terminal its permissions
  are counted for, and its messages would go nowhere).
* After a message or a failure it waits for a key ("Press any key to close this window."), so that a Terminal set to
  close its window when the shell exits does not take the message with it; only where its input is a terminal
  (`[ -t 0 ]`): a test or a script never waits. A clean end of TASlation does not wait.
* It asks for nothing: no sudo, no settings pane, no permission asked for, no quarantine mark taken off (none of
  `NEVER_RUN` at a command's place, tests/test_launcher.py). What the window lacks on the Mac is said by TASlation's
  own line, gui's preflights (`cli.macos_window_part_missing`), and the window stays readable then (the wait above).
* `TASLATION_LAUNCHER_DRY=1` is honoured by the launcher alone, for its tests: everything up to the start is done, the
  command it would run is said, nothing is started - the macOS runner's preflights may pass (its Screen Recording
  permission is granted), where a real run would open the window. `gui` has no dry way of its own.

The quarantine mark: a ZIP downloaded by a browser and unpacked by the Finder (Archive Utility) gives every file the
mark, the launcher too; then macOS asks once before its first start - an unsigned script opened from the Finder: on
macOS 15 and newer the Finder refuses it and System Settings > Privacy & Security offers "Open Anyway", on 14 a
Control-click > Open asks. install.sh says so in its last words where the launcher carries the mark (`LAUNCHER_MARKED`)
and takes nothing off. A clone, `git archive` and the runner's checkout carry no mark.

tests/test_launcher.py: the file itself on every system (shebang, LF, nothing of bash 4, mode 100755 in git, nothing
asked for, install.sh named and nothing of Windows'), and on a POSIX system with bash runs against stand-ins of the
program files (missing, a Python that does not run, TASlation ending with 0, 1, 3, two symbolic links, a
pseudo-terminal on the input for the wait). The macOS workflow's step "TASlation.command, the start by double-click"
runs it from the clean copy install.sh made: its mode and `bash -n`, a run in a folder with no program files (the two
lines, exit 1, no wait), then through a symbolic link: where the runner's preflights do not pass, for real (gui's own
line, its failure said), where they pass, dry; each run ended after 120 s at most, and no process of the clean copy
left behind. Only a real Mac can confirm: the Finder's double-click opening it in Terminal and Gatekeeper's question
for a quarantined copy (both macOS versions' ways to allow it), that a browser's ZIP keeps the executable bit through
Archive Utility, Terminal's "When the shell exits" setting with the wait, that closing the window ends TASlation
(SIGHUP to the window's processes), the two permissions given to Terminal and counted for the launcher's start, and a
venv broken by a Homebrew upgrade said by the launcher's second line.

**The start without a terminal: TASlation.sh, Linux's desktop entry, macOS's TASlation.app** (EXPERIMENTAL;
`taslation/osys/start_entries.py`, written by install.sh's step 6 unless `--no-shortcut`; TASlation.command stays macOS's
named start). TASlation.sh is a tracked launcher beside install.sh (mode 100755, LF, bash 3.2): it finds its folder
as TASlation.command does, says in two lines on stderr what lacks - the program files missing or their Python no
longer running (install.sh named, with the `cd` line), and on Linux no desktop session (the rule of
`osys.display_session`; a Wayland session starts the program, whose own preflight says what lacks there) - and, with
no terminal on stderr off macOS, shows the same two lines in the
first box program of the desktop's it finds (zenity, kdialog, xmessage); then it sets `TASLATION_STARTED_BY` (desktop,
or app as TASlation.app gives it) and runs `.venv/bin/taslation gui` with `exec`, in its own process.
`TASLATION_LAUNCHER_DRY=1` says the command and starts nothing. `taslation gui`, started so without a terminal, says a
failure at its start in a box of Tk's as well (`cli._started_without_terminal`, `_show_in_a_box`).

*Linux*: `~/.local/share/applications/taslation.desktop` (`$XDG_DATA_HOME` where it is absolute; never a system-wide
path, never sudo) with `Exec=` and `TryExec=` naming the folder's TASlation.sh (the specification's quoting: the
argument in double quotes with `"`, `` ` ``, `$` and `\` escaped, `%` doubled, then the string escapes; a path with
a line break gets no entry), `Terminal=false`, `Icon=taslation`, `Categories=Utility;`, and its icons in the hicolor
theme (16 to 512 px). Only the person's own folders; written only where it changed (a second install.sh changes
nothing); `python -m taslation.osys.start_entries remove <folder>` takes the entry and icons away only where the entry
names that folder's launcher, and install.sh's last words name the files. No `update-desktop-database` (the menus
watch the folder) and no `StartupWMClass` (Tk's window class is "Tk", its instance the program's name, "taslation" -
GNOME is thought to match that instance to the entry's name; unverified).

*macOS*: `TASlation.app` in the folder (in .gitignore; KEPT by update.py), written as data - never copied, so it
carries no quarantine mark and Gatekeeper does not assess it; no `codesign`, `xattr`, `spctl` or `open` is run by
install.sh. Info.plist: `io.github.tamachi955.taslation`, `LSMinimumSystemVersion` 14.0, `LSUIElement` (Tk's window
brings its own Dock icon), the version of pyproject.toml, the tracked `taslation.icns`. Its program (Contents/MacOS/
TASlation, bash 3.2) finds TASlation.sh in the folder the bundle lies in, else the folder it was made for (a bundle
dragged to /Applications), and runs it with `exec /bin/bash`; TASlation.sh `exec`s the venv's `taslation`, whose first
line runs the venv's Python - a link to the framework Python's `bin/python3.X`, which itself runs
`Python.app/Contents/MacOS/Python` in the same process. So the process macOS's privacy checks (TCC) see as
responsible for the Screen Recording and Accessibility requests is thought to be that Python.app (org.python.python),
not TASlation.app and not Terminal: install.sh's last words name its path (`PYAPP`), and `taslation gui`'s preflight
lines, started from TASlation.app, add one sentence naming it (`cli.WINDOW_PART_PYTHON_FROM_APP`,
locales/features/start_without_terminal.py). python.org's Python is signed with a Developer ID, so the grant is kept
across TASlation's updates and Python's own patch updates; Homebrew's is signed ad hoc, so a `brew upgrade` of it
asks again. Making TASlation.app itself the responsible program would need a compiled main program that starts
Python as a child, signed - ad hoc its identity changes at every build (each install.sh), so the grant would be lost
at each update; with a Developer ID it would hold. Not done. Unverified on a real Mac: the attribution, the Dock and
menu bar while Python runs a bundle with `LSUIElement`, Finder's start of an unsigned bundle written locally, and a
failure before Python runs (shown nowhere: TASlation.command says it).

The icons are drawn at development time by tools/make_icon.py (taslation.png, .ico, icons/taslation-N.png,
taslation.icns, `*.icns binary` in .gitattributes) and tracked; nothing is drawn at install time.

**Updating on Linux and macOS: update.sh** (EXPERIMENTAL). update.sh (tracked, 100755) runs update.py (standard
library only) with the venv's Python, `-I`, `exec`; update.py does update.ps1's steps with update.ps1's guarantees:
asked only (`./update.sh`, or the window's Update now after it showed both versions), the network only through the
same check_update.py (CHANGELOG.md's beginning, then the tag's ZIP from GitHub's hosts, checked as on Windows), the
ZIP unpacked as data (`unpack`: no entry outside its folder, no link or device, a size cap; executable bits as the ZIP
keeps them), the copy checked (install.sh, pyproject.toml naming taslation, the package; the version GitHub announced),
nothing of it run before; the files it replaces kept in .previous with update.ps1's note (`version:`, `kept:`, `to:`,
`added:`), the person's files never copied (`KEPT_NAMES`: update.ps1's and TASlation.app), each file put in place by a
rename (a running update.sh keeps the file it opened), then the new install.sh run with `TASLATION_UPDATING` (PyTorch's
build kept; the translation program it replaces to .previous/engine, `--engine-keep`); `--back` puts it all back.
Options: `--from`, `--download [--version]`, `--back`, `--yes`, `--dry-run`, `--wait-for PID`, `--confirmed`,
`--restart [desktop|app|terminal]`. install.sh also asks the daily look question at a console (as install.ps1) and
keeps the answer in taslation.toml (`taslation/install_answers.py`). The window's Update now off Windows
(`ui.updates.launch_in_terminal`): a script in a private temporary folder, opened by macOS's Terminal
(`open -a Terminal`) or Linux's first terminal program found ($TERMINAL, then `LINUX_TERMINALS`), which says that it
started (a marker file the window waits 10 s for), removes itself and runs `update.sh --download --version X.Y.Z
--wait-for <pid> --confirmed --restart <way>`; the window closes only then. Its environment is the one this process
had before the offline guard (`netguard.value_before_guard`). Restarted as the window was started: TASlation.sh on
Linux; TASlation.app through `open`, else in update.sh's terminal, on macOS.

tests/test_start_without_terminal.py (the entry read back by the specification's rules, the bundle, its program on
stand-ins, desktop-file-validate where installed, the box of a failed start), tests/test_launcher.py (TASlation.sh),
tests/test_update_sh.py (update.py on made-up folders, update.sh on stand-ins), tests/test_updates_window.py (the
terminal, its script, the handshake). The
Linux and macOS workflows' steps "The start from the desktop's menu and update.sh" and "TASlation.app and update.sh"
run them on the clean copy: the entry validated where the runner has desktop-file-validate, plutil on the bundle, the
launchers dry, an update from a ZIP made by `git archive` with a higher version and its `--back`. Only a real desktop
can confirm the menu's entry and its icon, the box programs, each terminal program's handling of the script, and
GNOME's matching of the window to the entry.

The Keychain: doctor reads the saved files' key (none on a first install: nothing is asked). Where the Python a venv
was made from is replaced (a Homebrew upgrade of python@3.13), the keychain's access list no longer names the program
that reads the item, and macOS may ask once whether to allow it - a dialog of the system's, at the window's start or
doctor's, not install.sh's.

On GitHub's runner (`.github/workflows/macos-core.yml`, "install.sh on a clean copy"): the script from a clean copy
with `--no-models` and macOS's bash, its look at the runner's Mac (setup-python's 3.13 found by name), PyTorch from
PyPI, the pin's build downloaded, checked and installed, doctor and `llama-server --version` from the installed place,
the last words checked, and a second run that changes nothing; then TASlation.command from that copy (above) and the
Gatekeeper notice. Its refusals and its last
words are tried with stand-ins of the Mac on every POSIX system (tests/test_osys.py: `_mac_stand_ins`, macOS's own
bash where there is one). Only a real Mac can confirm: a person's Terminal with python.org's or Homebrew's Python (the
runner's is setup-python's), the quarantine mark where the person's terminal sets it and Gatekeeper's answer at a real
first start, the two permissions given in System Settings and counted after Terminal's restart, the window started
from that Terminal, and the removal's steps.

**An export between systems.** The saved files never move between systems (DPAPI's seal opens for one Windows user
on one computer, the key format's for the user whose secret store keeps the key); an export does. Here it is the
earlier encrypted export, which TASlation no longer writes but still imports (`backup.py`; the files are written by
the tests' own writer of that format, `tests/old_export.py`; the mangamod files TASlation writes now, `packs.py`, have
no leg between systems yet), and tests/test_cross_system_export.py shows it with real files written on each system:
`tests/fixtures/export-from-windows.taslation-cache`, made on Windows, `export-from-linux.taslation-cache`, made on
Linux, and `export-from-macos.taslation-cache`, made on macOS, each read on every system (its own too; marked binary
in .gitattributes, so no checkout changes a byte). Both hold one invented book (tests/cross_system_export.py,
their maker: three pages drawn with NumPy in whole numbers - no font, no smoothing, the same pixels everywhere -,
invented lines, page information, a series sheet and series defaults: every part of the payload's schema 2), under the
test's passphrase written as a Japanese input method types it (full-width spaces, the accent apart), with the real
scrypt parameters; beside each, a `.json` of what it was made with (the system, Python's, NumPy's and OpenCV's
versions, each page's pixels' SHA-256 and fingerprint). The test checks each file's format against what the earlier
version wrote (a silent change of the first line, the header's fields, scrypt's parameters or the payload's version fails
there), that the pages drawn here are the maker's pixels and that OpenCV's fingerprints of them here are bit for bit
the maker's (a difference is a finding: the distance is said), that the passphrase typed otherwise opens it, that the
import is sealed in this system's way and holds what the same book made here holds, that the pipeline finds each
page drawn here in the imported cache and letters the invented lines without reading or asking anything, and that
with no secret store the import refuses as every save does and writes nothing (the command's one line: "this system
cannot protect saved files (no secret store answered: ...); nothing was written"). The Linux workflow imports the
Windows file once more under its real Secret Service (another process opens the files), and on its X leg measures a
page shown at half its size by a Tk stand-in viewer and captured through the X server against its fingerprint
computed directly and the one the Windows file holds (a notice in the log; asserted only within the cache's lookup
width, `fingerprint_max_distance`). The Windows file is made with `python tests/cross_system_export.py --out
tests/fixtures/export-from-windows.taslation-cache` (a `TASLATION_STATE_DIR` of its own; its stores lie in a
temporary folder); the Linux one by the workflow's headless leg at each run ("An export written on Linux", kept in the
run's output as `made/`), committed once: `gh run download <run id> -n linux-none -D <a folder of its own>`, then its
`made/export-from-linux.taslation-cache` and `made/export-from-linux.json` copied into tests/fixtures; the macOS one
alike by the macOS workflow (`-n macos`, `made/export-from-macos.*`). The macOS workflow imports the Windows and the
Linux files once more under a real Keychain. Until a file is committed its tests skip, saying so. A file is made again only when the format or the book changes on purpose.

**The second stage's design.** The window's part reaches the system through one package, `taslation.capture`, and
nothing outside it imports one of its system modules (tests/test_capture_seam.py). It names four services, each a
module of the system's: `desktop` (Windows: `capture.windows`), `stream` (`capture.wgc`), `layer`
(`capture.seethrough`) and `keys` (`capture.turnkeys`), plus the functions it exports by name. What of them is the
same on every system lives in modules of its own, which each system's modules import and Windows' hand on under their
old names, the very same objects: `capture.windowinfo` (a window, its rectangle, the errors, the rules of a title),
`capture.frames` (a frame and its holding, the listeners, the sessions' times, a black or a blank frame),
`capture.turns` (`Turn`, `TurnKeys`) and `capture.layerinput` (`wakes_viewer`, `alpha_boxes`, `edit_input`). What the
neutral callers (`ui/`, `recovery`, `cli`, `pagekeys`, `viewerparts`, `devmeasure`) ask of them:

* `desktop` - the windows: `list_windows` (`WindowInfo`: handle, title, class, pid, rectangle), `window_exists`,
  `window_title`, `window_class`, `window_pid`, `program_name`, `window_shown`, `window_minimised`,
  `window_maximised`, `is_fullscreen`; their places: `window_rect`, `client_rect_on_screen`, `visible_rect`,
  `caption_rows`, `move_window`, `restore_window`, `unminimise_window`, `raise_window`, `lower_window`,
  `stay_on_top`; their order (from one primitive, the shown top-level windows top to bottom with their boxes and
  opacity): `windows_over`, `windows_between`, `behind_others`, `fully_covered`, `covered_by_opaque`,
  `keep_viewer_under`; the foreground: `foreground_window`, `foreground_owner`, `give_foreground`, `fronted` with
  `ForegroundNotes`, `WindowEvents` (a window came in front, moved, went); the monitors: `monitor_rect`, `work_area`,
  `enable_dpi_awareness`; the pointer and the reader: `window_at_pointer`, `last_input`; the pixels of a window
  now: `capture_window`, `capture_screen_rect`, `fresh_frame`, `ask_repaint`, `captured_frame`, `frame_image`.
* `stream` - a window's frames as they come: `route`, `live`, `arrived`, `count`, `close`, `latest`, `restart`,
  `set_update_ms` with `FAST_UPDATE_MS` and `MIN_UPDATE_MS` (the counting and the listeners are the same on every
  system: the listeners and the frame are `capture.frames`', the counting `wgc._Session`'s).
* `layer` - TASlation's own window over the viewer: `SeeThrough.start()` (its methods: the lettering's patches, the
  side panes, the clicks the panes take, the keys it takes while the viewer is in front, `key_state`, `pressing`,
  `report_facts`), `PaneWatch`, `cover_rects`, `cursor_pos`, `button_down`, `double_click`, `viewer_dpi`,
  `viewer_in_front`, `virtual_screen`, `window_facts`, `shell_at`, `no_peek`, `own_menu`, `WATCHED`,
  `describe_cover`, `tk_scale` (the layer's screen units in one of Tk's: 1 but on macOS).
* `keys` - the turn inputs taken first: `Hooks` (installed while the viewer or TASlation is in front), `TurnKeys`,
  `Turn` (the last two the same on every system: `capture.turns`), `foreground_root` and `root_of` (the window in
  front and a window's top-level one, which the following of the turns compares).

On X11 these come from `capture.x11`, one service at a time and each only once it works on the runner's X server,
through ctypes on the X libraries (libX11, libXext, libXcomposite, libXdamage, libXrandr, libXRes: MIT/X11
licensed, on every X11 desktop) rather than python-xlib: python-xlib is LGPL-2.1, which
THIRD_PARTY.md's rule does not cover, and it decodes a window's pixels in Python, where ctypes hands XGetImage's
buffer to NumPy as it is; the Windows side reaches user32 the same way, and no package is added. The desktop's
questions share one connection, used by whichever thread asks (one connection per thread would be one more for every
short-lived worker); the services that wait for the server's events (the stream, the layer, the keys) have their own.
Every call on these connections is made under one lock (`xlib.X_LOCK`): `XInitThreads` cannot be called after Tk has
opened its display, and without it Xlib keeps some state for all displays unguarded. An error handler of the
module's own (`capture.x11.xlib`) notes an X error of its connections - each call tells by its own result whether it
worked, and the desktop raises a `CaptureError` where Windows' does - instead of Xlib's default, which ends the
process; another display's error (Tk's) goes on to the handler that was there before, so a connection is closed only
after its last errors are in.
The techniques are those the port probe proved: the viewer found by
`_NET_CLIENT_LIST_STACKING` and `_NET_ACTIVE_WINDOW`; its pixels by `XCompositeNameWindowPixmap` (its own, under
TASlation's layer) and `XGetImage`; the layer an ARGB (32-bit TrueColor) override-redirect window drawn from the
rendered page and the panes, its input region (Shape 1.1's `XShapeCombineRectangles`, ShapeInput) the panes' boxes
alone, so that every other click goes through; a turn key taken by a passive `XGrabKey` on the viewer's window and given on
with `XAllowEvents(ReplayKeyboard)` once the page is secured - the very key, nothing synthesised - and the wheel by
`XGrabButton` the same way. A Wayland session (`XDG_SESSION_TYPE`, `WAYLAND_DISPLAY` without `DISPLAY`) gets the
Wayland services (item 5 of "where the port stands"); a viewer under XWayland is stage 4's.

**What the first run with an X server found.** The window's colours named Windows' own (`SystemWindow`,
`SystemButtonFace`, ...), which Tk knows on Windows alone: there a box that took the light mode's field colour
raised an error (the region editor's box after its flash, the picture of a composition). Outside Windows the light
mode is Tk's own look by value now (`theme.X11_LIGHT`: #d9d9d9 the ground, white boxes, #c3c3c3 a selection), with
the notes' grey and the warnings' red darker on that darker ground for 4.5:1; and as those plain colours have no
names, a change to dark finds them on the classic widgets as the options still at Tk's defaults (`X11_DEFAULTS`,
plus the "white" Tk's option database gives a combobox's list), never as a colour the window set (the scan band's
white text, an ink swatch's black, which is written "black" for that). The resize cursors were Windows' names
("size_nw_se"; X11 has none of them and the handles showed none): `area.cursors` gives the X cursor font's corners
and sides there. Whether the button is held in the viewer was asked of Windows alone; it is the layer's question now
(False where it cannot tell). Three tests read what Windows gives at once and X11 later or not at all, and are
Windows' (a never-shown window's frame, 0 on X11 until it is first shown; a book's cache without the cryptography
package, which outside Windows seals the cache itself; high contrast); `-topmost` read back on X11 is the window
manager's answer, so the chooser's test asks whether it was asked. A name broken in two lines of a wider font, and
the stand-in of user32 in two dialogs' tests (taken only where there is one), were the tests'.

**The desktop on X11** (`capture.x11.desktop`, the first service there). `taslation.capture` takes its names
(`PROVIDES`) in place of Windows' on Linux and the BSDs - the window events among them ("The window events on X11"
below); what X11 has no counterpart for - the viewer kept directly under TASlation's window, the covered viewer's
probe, the put-back of a window a Windows version up to 1.0.1 enlarged (`restore_window`) - is still Windows'
module's there, which does nothing off Windows (the module's docstring says why each). What it does as macOS's
desktop does - the windows a query names, whose window is in front, the slack of the last input's time, the newest
frame cut to the window, the windows over it, the foreground's notes - is `capture.shareddesktop`'s, over the
module's own answers asked by name at every call (`Desktop`: what a test stands in on the module is what it asks);
the units stay the system's. A window's number is an X window id, and the windows of the
list are the window manager's clients (`_NET_CLIENT_LIST_STACKING`): a program's top-level window, the one with
WM_STATE - for a Tk window its wrapper, which `wm frame` names only where no window manager put a frame around it. A
function given the frame or a widget's window answers for the program's window where Windows answers for the
top-level one. So the window's own comparisons of `foreground_window()` with `wm frame` (the see-through mode's)
have to name Tk's windows by their client window on X11: the layer's step. The pixels are the window's own
(Composite, automatic redirection of the window read, the last four kept redirected), under any window; the order of
the windows is the root's children, where a window with no input region (a compositing manager's overlay, the layer)
lies over nothing, as Windows' click-through windows. tests/test_x11_desktop.py reads a stand-in viewer, a Tk window
in a process of its own, on the runner's Xvfb, and tests/test_capture.py's windows tests run there too. install.sh
looks for the X libraries the window's part loads and names the packages that bring them (Debian's and Ubuntu's
libx11-6, libxcomposite1, libxdamage1, libxrandr2, libxres1, libxext6): Tk brings libX11 alone.

**The stream on X11** (`capture.x11.stream`). The viewer's frames come as on Windows, through the classes every
system's stream keeps them in (`capture.frames`: `Frame`, `Held`, `crop_box`, the listeners) and Windows' session's
way of keeping them (`wgc._Session`: the count, changes, arrivals, the listeners told): a session's thread has a
connection of its own, keeps the viewer redirected and follows its Damage
(ReportNonEmpty: one event until the damage is subtracted, which is done just before each frame is taken, so that no
draw is missed), and takes its whole pixmap by XGetImage, at most one frame in `update_ms` - the last draw of a burst
taken too -, under the X lock; the image is made the frame after the lock is let go (a copy, or the frame before's
for the very same bytes, the fourth byte of a 24-bit window's pixels made 255 first so that a picture drawn again is
the same bytes). A window draws each time a frame comes here, whether or not its picture changed, as Windows' frames
come with each present, so `Frame.same` and the change listeners mean what they mean there. What differs: a new
update interval is taken up by the running session (no new session), and a frame of another size than the window's
has the running session take one at once (`restart`) rather than a session started over - as on macOS, whose stream
shares this module's functions over its one session and the wait for a frame asked anew (`capture.onesession`: the
functions bound to each module's names, each finding the module's session class, test and state there at each call;
Windows' `wgc` keeps its own, which start a session over). The session's thread waits on its connection and on an
`xlib.Waker`, a pipe any thread writes a byte to (a frame asked for, a new interval, Stop). The desktop's
`capture_window` of a window's own area is the newest frame cut to it (`captured_frame`, `frame_image` and
`fresh_frame` as Windows' have them); with its frame, or where there is no frame (no Composite or Damage on the
server), it is the window's pixmap or XGetImage as before. XGetImage copies the pixels through the X connection, some
8 MB for a window of 1920 x 1080; MIT-SHM would spare that copy and is left for the measuring on a real desktop.
tests/test_x11_stream.py follows the stand-in viewer's frames as it draws, changes, draws the same picture again,
grows and goes.

**The layer's window on X11** (`capture.x11.overlay`, the first piece of the layer there). What Windows' layered
windows are to `capture.seethrough`: an override-redirect window of depth 32 (the screen's ARGB visual, a colormap of
its own) that the compositing manager blends by its premultiplied alpha, so the layer's BGRA pictures go to it as they
are (a copy in A, R, G, B order for a big-endian server alone). A picture is put once into a pixmap that the server
keeps as the window's background, so an exposure is painted again by the server with nothing kept in the process; the
window is click-through by an empty input region (Shape 1.1, from libXext: XFixes is not needed for it), and only the
boxes it is told to take (the panes' plates, editing) take the pointer. The window manager never frames, lists or
focuses it; it lies over the windows it was raised over. Without a compositing manager a window of depth 32 shows
black where it is clear, which the overlay tells (`composited`) and the layer will act on. tests/test_x11_overlay.py
lays it over the stand-in viewer and reads the screen: the clear band shows the viewer, the opaque one itself, the
half-clear one blended; and it asks the server where a press would go (`XTranslateCoordinates` honours input
regions), sending none.

**The see-through window on X11** (`capture.x11.layer`). It is Windows' `SeeThrough`, not a second one: what the
system answers and does for the window went into methods of their own in Windows' class (the viewer's state and
boxes, its newest frame, the pointer, the button, the viewer in front, its DPI, the windows over it, the lettering's
window drawn and hidden, a pane's drawn and hidden), and X11's class gives its own in their place, so that what a look
decides from the frame, where the panes go and when they hide, hovering and the records are the very same code on
both systems. Its thread makes three overlays: the lettering's, click-through all over but while the page is edited;
the left pane's, taking the pointer on its opaque pixels (what a layered window takes on Windows: `alpha_boxes`); the
right pane's, on the plates the Tk thread names, set as its input region when it is drawn, where Windows switches the
whole window to take the click while the pointer is on one. The thread waits on the three connections and an
`xlib.Waker` of its own (`_wait`, `_poke`: Windows' wait for the thread's messages), so a pane's click and a key's press
are taken as they come. A click on a pane is a press of the first button on it and its release within the part that
takes the pointer, read from the pane's own connection; the server sends the pane every event of a press until its
release, so a press let go elsewhere is no click and one begun on the viewer never comes. A
window manager raises the window the person clicks over every other one, override-redirect ones too, so a look that
finds one of the see-through windows under the viewer raises them again; a window over the viewer leaves out the
patches and the panes it meets, as on Windows. The keys of the actions on the page (Windows' hot keys: Insert,
Delete, the F2 family, Ctrl+Z and Ctrl+Y at first) are held by Windows' own rule (`_key_tick`: while wanted and the
viewer is in front) and taken through three methods of their own (`_hot_keys_here`, `_take_key`, `_let_key`): on X11
a passive grab on the root window by the lettering's connection, the key with exactly its modifiers and Caps Lock and
Num Lock either way - what RegisterHotKey does -, refused where another program holds it as Windows refuses a hot key
(`key_state`: "refused"); their presses are read as they come, a key held down one press (`keys.Repeats`: Windows'
MOD_NOREPEAT), and a new mapping of the keyboard has them grabbed anew by their symbols. Editing on the page is
Windows' own code too, with what the system does in its methods (`_mouse_take`, `_set_cursor`, `_edit_held`): the
picture is drawn at EDIT_ALPHA but its holes (the windows over the viewer, a bar's rows), and where a layered window
takes the pointer wherever its alpha is not 0, the lettering's input region is the page less the holes (`edit_input`,
set with each picture), emptied at once when editing ends. Its presses, releases and the pointer's moves over it are
read on its connection and handed to Windows' `_edit_press`, `_edit_move` and `_edit_release` (`_edit_event`, X11's
`_edit_message`): the second button gives a press up (and a region to add), the middle one, the wheel and the side
buttons reach nothing. What a pane's or the lettering's press, release or move does - a click, editing, the viewer
made the window in front first - is one code with macOS's layer (`capture.layerpointer`), X11's events put in its form
by `_pane_event` and `_edit_event` (`KINDS`; the buttons by their own numbers; Shift from the event's state). The
server's automatic grab keeps a press's events the window's until it is let go wherever the pointer goes (Windows'
SetCapture); the button's state is asked on the lettering's own connection, so a release on the
way is read before a press is taken for one let go elsewhere. While editing, any event of the lettering's ends the
thread's wait, so a drag follows the pointer at once; the cursor is the X server's cursor font's (`CURSOR_SHAPES`,
which a cursor theme draws in its own pictures), said anew at every look and event. The override-redirect window is
never focused: the viewer keeps the keys. A press on a pane or on the page while editing, with another program's
window in front or none, first makes the viewer the window in front by Windows' own rule (`wakes_viewer`; the windows
in front read with `desktop.front_facts`): the window manager is asked as a pager asks and the press goes on without
waiting for its answer (`give_foreground(wait=False)`); one on the empty ground of the page does nothing else. The
viewer's DPI, which sizes the panes and the marks, is the desktop's for the whole screen: X11 has one for every monitor,
the X resource `Xft.dpi` the desktop's settings put in the root window's RESOURCE_MANAGER (`desktop.screen_dpi`, read
again once a second; 96 where none is set), by which the browsers draw their pages. The viewer sized by its border
hides the side panes from the press to the release, as on Windows (`_sizing_tick`): the window manager's frame takes
that press, which no other program gets, so the first look that finds the first button down asks where the pointer is
(`desktop.sized_at`: inside the top-level window - the frame, or a program's own frame with its shadow -, not on the
window's own area, and either in that shadow or within 4 px at 96 DPI of the frame's edge; never while maximised or
in full screen); a press on the title bar is no sizing (the panes hide while the window moves, as at any change of
its place or size). Without a compositing manager nothing is made (`start_failure` says why, and the log has it as the program ends). tests/test_x11_layer.py shows a
page's patch over the stand-in viewer where it shows that page, leaves it out under a window over the viewer and when
the viewer shows another page, lays the panes beside it taking the pointer on their plates alone, keeps the windows
over the viewer after it was brought to the front, and, while editing, has the whole page take the pointer but a
window over it, its cursor the arrow; what a press, a drag and the other buttons do is checked on every system with a
fake of the lettering's window (a press is never sent).

**Tk's side on X11** (`ui.seethrough`). The seam's `layer` is X11's on Linux and the BSDs, so the program's one mode
starts there. TASlation's own window, which Windows keeps off every monitor as an application's window with its
taskbar button, cannot be had so under a window manager: one keeps the windows it handles at least partly on a
monitor (openbox a tenth of them, others the title bar), where a window at alpha 0 would still take the clicks it lies
under. So it is an override-redirect window there (`UNMANAGED_ROOT`, made so before Tk first shows it: `_unmanaged`):
it goes where it is put, off every monitor, at alpha 0, is never activated - no decoy is needed at the start - and has
no frame and no taskbar button; the left pane, the key of Open the menu and a window of its own kept minimised in the
desktop's panel (`ui.menu_way.PanelEntry`) are the way to the program. Its dialogs stay
Tk transients of it (Tk shows a transient as its master is: mapped), which the window manager handles as its own
windows. The desktop service names a program's window by the window that carries WM_STATE, not by the frame a window
manager put around it, which is what Tk's ``wm frame`` gives; Tk's windows are named so for the log of the
foreground, the dialogs' kinds and a dialog's closing (`top_handle`). The layer gives what the Tk side asks of it
(tests/test_capture_seam.py `LAYER_NAMES`): the window's facts (`window_facts`, Windows' keys), and nothing for
the taskbar's button and peek. The dialogs' text is scaled by the desktop's DPI (`ui.scaling.screen_dpi`, the
`Xft.dpi` above; Tk's own measure where none is set), and Tk's own fonts, which are sized in pixels on X11, are given
their size in points at the first scale (`fonts_in_points`), so that they follow it as Windows' do. The log of the
foreground has its notes from the X server's events (`ForegroundNotes`, "The window events on X11" below) and the
window in front at each tick. A dialog that comes by itself while the person reads is shown without the keys as on
Windows (`ui.layout._before_quiet_show`, before Tk maps it): the window manager is asked not to give it the keys
(`capture.map_without_focus`: `_NET_WM_USER_TIME` 0, EWMH's "do not focus this window as it is mapped") and to keep
it over the viewer chosen, a full-screen viewer with the keys too (`capture.dialog_over`: WM_TRANSIENT_FOR the
viewer's window, which makes it a dialog of the viewer's that window managers stack over it; Tk's ``-topmost``,
`_NET_WM_STATE_ABOVE`, alone is stacked under a full-screen window that has the keys). A window manager that gives it
the keys all the same has them given back to the window that had them (`_keys_kept`: looked at 150 and 600 ms after
the dialog is shown, while the person has not clicked it). As a dialog closes, Windows hands the foreground to its
owner, TASlation's hidden window, which gives it on to the viewer; that window is never activated on X11 (no window
manager handles it), and where nothing is in front just after a dialog of its own went, it counts as in front
(`ui.seethrough._root_in_front`) so that the viewer gets the keys back the same way; a window manager that gave
them back to the viewer or the window before needs nothing. tests/test_x11_desktop.py checks the properties on every
system against a fake window manager and, on the X leg's Xvfb with openbox, a dialog shown without the keys over the
stand-in viewer, in sight over it full screen with the keys, and the keys back with it when a dialog clicked goes;
whether other window managers honour `_NET_WM_USER_TIME` 0 is not known.

**The turn inputs on X11** (`capture.x11.keys`, the `keys` service there). X11 has no hook that sees every key
before the programs do, so the turn keys (the arrows, Space, Page Up and Page Down, Home and End, alone or with Shift)
and the wheel's four buttons are passive grabs on the viewer's own window, each synchronous: at a press the server
freezes the keyboard (the pointer, for the wheel) and hands the event to the keys' thread alone, which stamps the turn
with Windows' own code (`TurnKeys.on_input`: the newest frame by reference) and gives the very event on at once with
`XAllowEvents` (ReplayKeyboard, ReplayPointer), in a ``finally``; nothing is synthesised. A grab of the viewer's
window holds only where it has the keyboard's focus or the pointer, so nothing watches which window is in front
(Windows' *wanted* is not asked). Ctrl, Alt and the Windows key are not grabbed (another command, a zoom). A click is
no turn input on X11: the first button would be grabbed on the viewer's window, where window managers grab it for
click-to-focus (openbox for every client; others while a window is unfocused), so one of the two grabs would be
refused - and if TASlation's were made first, the window manager's would fail and the viewer would lose its
click-to-focus. A page a click turns is followed by its frames alone there. The risk of a synchronous grab is a frozen
keyboard while the thread does not answer: it does nothing but the stamp between the event and its release, the X
lock (`xlib.X_LOCK`) may hold it some milliseconds while another thread puts or takes a page's pixels, and a thread
or process that ends closes the connection, which lets everything go. tests/test_x11_keys.py checks on the runner's
Xvfb that the grabs are held (a second connection's grab of the same input is refused) and let go, sending no input;
tests/test_x11_app.py presses the Right arrow by XTest in the stand-in viewer on the X leg's own Xvfb (below) and sees
the turn counted and the key passed on.

**The window events on X11** (`capture.x11.desktop.WindowEvents`, the seam's `WindowEvents` there). Windows' notes
from the X server's own events, which a connection of their own asks for - the root's PropertyNotify
(`_NET_ACTIVE_WINDOW` names another window: "front"), and on the viewer's window, its program's window with WM_STATE,
PropertyNotify of `_NET_WM_NAME` or WM_NAME ("renamed"), its own ConfigureNotify and its frame's (another place or
size than that window had: "moved"; one that only restacks it is none, the window manager's synthetic one counted
apart from the server's), UnmapNotify, MapNotify and WM_STATE (minimised, shown again: "moved", as Windows' location
change has them), ReparentNotify (another frame, which is watched then) and DestroyNotify ("closed") - and a thread of
their own reads as they come, taking notes alone (`take` hands them to Tk's thread at the heartbeat, `ui.live
._take_notes`) and calling `on_moved` at each move (the see-through window's `poke`). Asking for a window's events is
the connection's own selection on it: the window and its program are left as they are. With them the viewer is
followed by events as on Windows (follow = "events": no poll while it is in front), and the following of the turns by
the keys begins there (`ui.turnfollow`, with `capture.x11.keys`); where no X server answers, `start` gives None and
the viewer is polled. The foreground's notes for the see-through mode's log (`desktop.ForegroundNotes`, the seam's
`ForegroundNotes` there: `capture.shareddesktop.ForegroundNotes`, as macOS's) are a `WindowEvents` of their own,
no window watched, whose `on_front` notes each window that
came to the front as `fronted` gives it (its process and windows; the class of TASlation's own alone) on the events'
thread, at most MAX_NOTES until taken; no window in front is no note. The time of the last input (`last_input`, by
which a wheel over the viewer while TASlation's own window is in front asks for a look) is the X server's idle time,
SYNC's IDLETIME system counter (libXext, which the X server has had since 1.6, Xvfb too): the time of this process's
clock it gives, the same while no input comes (`shareddesktop.INPUT_SLACK_MS` absorbs the readings' round trips); 0
without SYNC.

**The viewer's window raised, shown again and moved on X11** (`desktop.raise_window`, `lower_window`,
`unminimise_window`, `move_window`). Each is asked of the window manager as a pager asks (source 2, a request the
person made), no key pressed: raised for a look (`ui.live._raise_viewer`, `ui.trouble.front`) by
`_NET_RESTACK_WINDOW` Above the topmost window shown - that window as the sibling, so that the request names where
exactly it goes -, not made to stay on top as Windows' topmost; put back by `_NET_RESTACK_WINDOW` Below
the window that was above it (a window manager may put it lower still, to the bottom; it is under that window all the
same). A viewer chosen minimised (`ui.viewers.show_minimised`) is mapped, ICCCM's way out of the Iconic state, and put
under TASlation's window; a window manager may give it the foreground as it shows it (openbox does), so the window of
TASlation's that was in front is asked for again then, whether or not the window manager has said yet that the shown
window is in front. Moved (`move_window`, Windows' put-back of a window an old version enlarged, which X11 never had):
`_NET_MOVERESIZE_WINDOW` by the frame's corner (north-west gravity), the program's window's size without
`_NET_FRAME_EXTENTS` and with the drawn shadow's `_GTK_FRAME_EXTENTS`. Without EWMH's requests the X server's own are
made (XRaiseWindow, XRestackWindows, XMoveResizeWindow). A dialog kept on top (`stay_on_top`, SetWindowPos on
Windows) is Tk's ``-topmost`` here, and over a full-screen viewer a dialog of the viewer's (`dialog_over`, "Tk's side
on X11" above). Windows' alone, with no honest counterpart on X11: the viewer kept directly under TASlation's window
(`keep_viewer_under`, `ui.order`) and the covered viewer's probe (`ui.live._learn_covered`) - on Windows a browser
covered wholly stops drawing, which they are there for; on X11 the compositing manager keeps a covered window's own
pixels and the stream reads them (tests/test_x11_desktop.py: the stand-in covered wholly still draws and is read;
whether a real browser on X11 stops drawing when covered was not tried) -, and the put-back of a window an old
Windows version enlarged (`restore_window`, `recovery.put_back_enlarged`: no version enlarged a window elsewhere).
tests/test_x11_desktop.py
checks the requests on every system against a fake window manager and, on the X leg's Xvfb with openbox, the
stand-in raised over a window of the test's and put back under it with the foreground left alone, shown again from
minimised under it with the foreground kept, and moved and resized and back.

**The window from end to end on X11.** `taslation gui` and `taslation read` run in an X11 session on Linux and the BSDs
(`cli._no_window_part`; the rule `osys.x11_system`, the judgement with the session `cli.window_part_preflight`, the one
place for gui, read, doctor and `taslation windows`); what the window asks where X11 does what Windows does is
`capture.WINDOW_PART` (the windows listed, the viewer named with --window chosen and watched for, a viewer chosen
minimised shown again: `ui.viewers`), where `IS_WINDOWS` stays for what only Windows does yet (a viewer that draws
nothing while covered found out, TASlation's own windows' places for a copy of the screen). The viewer is followed by
the X server's events ("The window events on X11" above), and the following of the turns by the keys begins with them,
as on Windows.
tests/test_x11_app.py runs the window as `ui.app.run_app` does, in a process of its own (tests/x11_app_run.py, its
translations the canned engine's, its boxes told on its output instead of asked, its state folder its own), over a
stand-in viewer showing the sample page between dark margins on the runner's Xvfb, and the second sample page at the
Right arrow: the viewer its query names chosen and its frame's place, the viewer followed by events with the turn
keys' grabs made on its window, the page read on the processor and its lines translated, the lettering on the screen
where the patches are (not the viewer's own pixels there, which the capture still reads under the layer), the side
panes beside the page, then the Right arrow pressed in the viewer by XTest - seen first by the grab (a turn by a key
counted), passed on (the stand-in shows its next page) and that page read and translated -, and at the close the
see-through windows gone and the process ended. That one key and a move of the pointer by one pixel and back
(tests/test_x11_desktop.py: a later time of the last input) are the only input any test sends, and only where the X
leg names its own Xvfb for it (`TASLATION_TEST_KEYS_DISPLAY`, which must be $DISPLAY: never a person's desktop, never
on Windows; conftest's `sends_keys`); no click is sent. The `taslation gui` of the workflow's commands runs with no
display named, where it says in one line that it needs a desktop session.

### How fast the port is, against Windows

`.github/workflows/port-speed.yml` runs one tool, `tools/port_speed.py`, the same way on GitHub's Windows
(windows-2025), Linux (ubuntu-latest, x64) and macOS (macos-latest, Apple silicon) runners, for a push to a `ci/...`
branch whose commit message holds `[speed]`, or by hand. Each job prints its table into its step summary and keeps a
JSON of numbers (`port-speed-<system>`, 14 days); the job "Side by side" sets the three next to each other, Linux's and
macOS's figures also as shares of Windows' (`port_speed.py compare`: for a time above 1.00 is slower than Windows,
for tokens a second above 1.00 is faster). What each job measures:

* the machine (`facts`): the processor's model, logical and physical cores, memory, PyTorch's version, threads, MKL,
  oneDNN, OpenMP and MPS, the translation program's release;
* the layout model and LaMa alone on the processor (`models`), on mpscheck's own inputs (the same bytes everywhere):
  torch's arithmetic on each system with nothing else around it; LaMa once more on one thread - the count its pass
  after the page takes (`render.artwork._omp_threads`, below). Then the three readers alone on the crops of the
  repository's own test pages (`tests/fixtures/sample_page*.png`: 12 crops), ms a crop at torch's count of threads and
  on one: charspot in each way of doing its depthwise layers - with oneDNN where torch has it, and as a torch without
  oneDNN does them: channels-last, plain (torch's own depthwise kernel where it has one) and unfold - with how those
  layers were done and torch's profile of its operators (the 10 that took most time of their own); nar and the third
  reader; a digest of what each read (whether the ways and the systems read alike, never the text). And the reading
  while LaMa's pass after the page runs on another thread below normal priority: alone, with the pass limited to one
  OpenMP thread as TASlation limits it, and unlimited, with the cores the pass took alone;
* the translation program's threads (`engine`): its first start on the system and the next (`--version`), then the
  test pages' lines (the fixtures' own invented lines) translated on the processor with each thread count - none given
  (llama.cpp's own choice, as TASlation starts it), one, the performance cores (Apple silicon), the physical and the
  logical cores -, each in a process and a server of its own: the threads it says it computes on, tokens written and
  read a second, the start (and on macOS the seconds Metal's library took to make, from the server's log);
* the sample pages (`pages`; OpenMantra, the first two pages after the first two of the first three titles: 6 pages)
  read as the window reads the page on show, by `tools/screens_read.py` in a process of its own: twice with the
  canned translator answering each line after 1 ms (`--leg canned`: detection, reading, ordering, the rooms and the
  lettering, the same answers on every system), once with PLaMo on the processor and the sampling seed 1 (`--leg
  engine-cpu`: the whole page; the server's tokens a second, its command line and its lines about the processor), and
  on the Mac once more with the model on Metal (`--leg engine-gpu`, one page a title). From the analysis log: the
  page's time and the first lettering's (median and p90; the process's first page apart), each stage, the helpers
  that took most, each reader's ms a call, the requests, and the regions found per page - the same on every system
  when the work is alike;
* the screen (`screen`, on the runners alone): a stand-in viewer (a Tk window of another Python showing one of two
  made-up pictures) captured through `taslation.capture`'s seam as the window captures the viewer (ms a capture), the
  time from the stand-in told to change picture to the capture showing it (and to the first frame after the command),
  at the capture's usual interval and at the one the window takes while the lettering lies over the viewer, and the
  see-through layer over it: the time until handed patches show, until they are hidden once the other picture shows
  and until they show again, with the layer's own counts (ms a draw, ms a compare).

**The models come from the repository's caches alone.** Main's caches of the models and of the translation model
(gpu-checks.yml's job "Prepare") are saved on Windows without `enableCrossOsArchive`: GitHub keeps them as Windows'
alone, and Linux and macOS cannot restore them. The job "Bridge" restores them on Windows and saves the very same
files again as cross-system caches (`xos-` before the keys, `enableCrossOsArchive`, the same paths), which the Linux
and macOS jobs restore - made only by a push whose commit message holds `[caches]` as well as `[speed]` (never by a
run started by hand), some 2.9 GB in the branch's scope each time. Without them the Linux and macOS jobs do not run
and the side-by-side table says why. The pinned CPU build of each system's translation program is downloaded
(Windows' comes from main's cache where it is there); the CUDA builds never.

What the figures can say: the runners are not alike (the facts' rows name them: Windows' and Linux's x64 virtual
machines, macOS's an Apple M1 with 3 virtual processors and a paravirtual GPU on 2026-12-08), so a ratio is the
system and its machine together, never the system alone; the canned leg and the models' leg say where the time goes,
the engine leg what a reader would wait. A runner of one image is not always the same machine either: set runs of
one push side by side, and run again before a small difference is read as one.

What ci/linux-34 (2026-12-09) found, and what came of it:

* **charspot on a torch without oneDNN.** charspot read 5 times slower on the macOS runner (368 ms a call against
  72 on Windows and 58 on Linux) while nar, the layout model and LaMa were as fast or faster there. charspot's network
  has 13 depthwise convolutions (one filter a channel), and it ran in channels-last. torch's x86 builds convolve those
  with oneDNN; its macOS arm64 build has no oneDNN, and there torch takes for a channels-last depthwise layer its
  plain way, one channel after another, each a convolution of its own, then joins them. On this PC with oneDNN
  switched off (`torch.backends.mkldnn.flags(enabled=False)`, as such a build) the call took 174 ms against 23.5 ms.
  `ocr.charspot.cpu_layout` now picks the layout by the build: channels-last where oneDNN is there (Windows and
  Linux x64: the very same path as before), else the usual layout with each depthwise layer done by torch's own
  kernel for a whole layer where torch has one for it (`Winograd3x3Depthwise` on ARM: stride 1, 3x3, a contiguous
  input; asked of torch with `torch._C._select_conv_backend`) and by unfold where it has none (`_depthwise_for_cpu`:
  the layers' tensors shared, the GPU's copy still made from the network as loaded). Here without oneDNN: 46.6 ms, the
  same characters, scores and boxes (`tests/test_cpu_paths.py`). The third reader's 1.6 times is not of that kind: it
  writes its line token by token, many small operations, and the per-operation cost of the runner's 3 virtual
  processors (LaMa too ran faster there on one thread than on three) shows in it; the readers' rows at one thread say
  how much.
* **The pass after the page on Linux and macOS.** `_omp_threads` set the pass's thread to one OpenMP thread on Windows
  alone (through torch's `libiomp5md.dll`). OpenMP keeps that count per thread (`omp_set_num_threads`;
  `torch.set_num_threads` would set the whole process's, the reading's too), so the same call is made now in the
  OpenMP library torch runs on in this process wherever it is: found by its file's name among the process's mapped
  files on Linux (`/proc/self/maps`: torch's wheels bring `libgomp-<hash>.so.1`) and among its loaded images on macOS
  (`_dyld_get_image_name`: `libomp.dylib`), the library already loaded asked again (`artwork.openmp_libraries`).
  The `models` leg measures the reading beside the pass, limited and not.
* **The translation program's threads.** llama.cpp's server is started with no `-t`; it takes the physical cores by
  itself (on Apple silicon the performance cores). TASlation's start arguments stay so until the `engine` leg's
  figures show a count that is better on a system: on a GPU every layer is on the card and the processor's threads
  matter little; the owner's Windows figures are on a real GPU computer.
* **47 s for the model's start on the macOS runner** (3.7 s on Linux): the `engine` leg's and the engine-cpu leg's
  records keep the server's start and the lines of its log about the start (Metal's library, the model's load,
  `mmap`/`mlock`) and the program's first start on the system against its next. TASlation does nothing at the
  server's start but wait for its health answer (no warm-up of its own, no `--mlock`); llama.cpp's Metal backend
  makes its library of shaders at each start, even with the model on the processor (`taslation/applegpu.py`: 27 s for
  `--list-devices` on that runner), and macOS looks a program over at its first start.
* **The Windows screen step** ended at "the stand-in's window is not listed": a venv's `python.exe` on Windows starts
  the interpreter as a process of its own, and the window was looked for by the started process's number alone. The
  stand-in says its own process's number in its first line, and its window is looked for by that and its title.

    python tools/port_speed.py facts --dir speed
    python tools/port_speed.py models --dir speed
    python tools/port_speed.py pages --dir speed --leg canned --canned 1 --rounds 2 --root <openmantra>
    python tools/port_speed.py engine --dir speed --seed 1
    python tools/port_speed.py table --dir speed

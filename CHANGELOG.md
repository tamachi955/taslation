# Changelog

What changed for someone who uses TASlation, newest first. The version is under Help → "About TASlation", and
`update.cmd` shows it before it updates.

## 2.14.0 - 2026-12-22

- Pages come up faster in the Windows package for the Microsoft Store: the three OCR models now run on the graphics
  card there, as they do with `install.cmd`'s version on an NVIDIA GPU. The same goes for a computer with an AMD or
  Intel GPU, through the translation program's Vulkan files.
- The layout model, which finds the text, and LaMa, which erases lettering on the drawing, run on the graphics card
  there too. The package now downloads both (about 360 MB) with the other models where the graphics card has room for
  them; a package installed earlier offers them once, and File > "Download model" does afterwards. TASlation also works
  without them. With an AMD or Intel GPU, Enter at `install.cmd`'s question about them now means yes, as with NVIDIA's.
- TASlation checks each model on your computer at every start. One that reads or draws otherwise than on the
  processor, or is not faster, stays on the processor. The project has measured this on a GeForce GTX 1660 Ti only,
  not on an AMD or Intel GPU. `ocr_runs_on = "cpu"` in the settings file keeps the OCR models on the processor.
- Without a GPU, reading a page is no longer slowed down many times over while another part of TASlation is working.
- With `install.cmd`'s version on an NVIDIA GPU nothing changes.

## 2.13.0 - 2026-12-19

- One translation program for every GPU on Windows: NVIDIA's, AMD's and Intel's GPUs all get TASlation's Vulkan build
  of llama.cpp, the newest release of llama.cpp (December 17, 2026) with one file, `ggml-vulkan.dll`, built by
  TASlation from llama.cpp's source with a change for few new tokens on NVIDIA GPUs without matrix cores (the GeForce
  GTX 16 series and older); every other GPU runs llama.cpp's own code in it. A computer without a GPU keeps the CPU
  build. The download is much smaller: NVIDIA's CUDA runtime is no longer downloaded, and the translation program takes
  about 0.08 GB on disk where the CUDA build took about 0.8 GB. The graphics card needs a Vulkan driver, which a
  current driver from its maker has.
- On the GeForce GTX 16 series, measured on the public sample pages with a GeForce GTX 1660 Ti: 52.7 + 71.8 ms a line
  with the Vulkan build, against 38.9 + 69.0 with the CUDA build of 2.12.0 (with the GPU's clocks held low, 72 + 83
  against 56 + 96), with the same translation quality; the translation program starts in about 4.7 s.
- The README's and INSTALL's times with a GPU measured again with the Vulkan build (2026-12-21, the public sample
  pages, a GeForce GTX 1660 Ti, two runs each): a screen of one page about 2 s (2.24 and 2.26 s, 1.5 to 3.3 s), one
  of two pages about 4 s (4.30 and 4.31 s, 2.7 to 8.4 s, before about 5 s), the first bubble about 0.8 s on both
  (before about 0.7 s on one page); without a GPU a screen of two pages takes about 4 times as long (before 3.5).
- `update.cmd` replaces the CUDA build of an earlier version with the Vulkan build and deletes the CUDA build's files
  (about 0.8 GB), so `update.cmd -Back` does not bring them back. `taslation doctor` says which `ggml-vulkan.dll` is
  there: TASlation's build, or llama.cpp's own when TASlation's could not be had.
- Intel Macs are no longer supported, because llama.cpp no longer builds its translation program for them.
  `install.sh`, `update.sh` and `taslation doctor` say so on an Intel Mac and stop before anything is downloaded. Macs
  with Apple silicon are as before. Linux keeps llama.cpp's own builds, the CUDA build among them.
- The translation program's new options that keep data on the disk or take commands from outside are never passed.
- docs/THIRD_PARTY.md names Shaderc and SPIRV-Tools (in the Vulkan build) and Wuffs (in every build), and TASlation's
  build of `ggml-vulkan.dll`.
- The Windows package for the Microsoft Store is built from this version: the same program with Python, PyTorch and the
  Vulkan build of the translation program inside, and the models downloaded at its first start once their licences are
  agreed to. PRIVACY.md says what stays on the computer and when the network is used; Help > About TASlation names it.

## 2.12.0 - 2026-12-17

- Translating is faster on NVIDIA's GeForce GTX 16 series (and the MX450, MX550, T400, T600 and T1000): about 40 % less
  time for a line, 111 ms against 185 on a GTX 1660 Ti, and the wait of more than half a minute at the translation
  program's first start is gone. The graphics memory it takes is the same. A few lines come out in other words than
  before; measured on the public sample pages, the translations are as close to the reference ones as before.
- For these GPUs alone, `install.cmd` and `update.cmd` download one file of the translation program, `ggml-cuda.dll`
  (about 60 MB), from TASlation's own releases: TASlation's build of llama.cpp's source with a change for GPUs without
  tensor cores. It is checked against its pinned size and SHA-256; when it cannot be had, llama.cpp's own file stays.
  `taslation doctor` says which of the two is there. Nothing changes for other GPUs or on the processor.

## 2.11.2 - 2026-12-17

- `install.cmd` (and `update.cmd`) now notices when Windows lacks the "Microsoft Visual C++ v14 Redistributable (x64)",
  which PyTorch and the translation program load from Windows, or has one older than version 14.44. It says so and asks
  whether to install it with winget, as it does for Python: about 19 MB to download, for the whole computer, so Windows
  asks for your permission. Until now such an installation downloaded everything and then ended with "Not ready yet"
  without naming the cause, each time it was run.
- If you answer no, or Windows' permission is not given, the installation stops before its large downloads and shows
  Microsoft's address to install it yourself; the next run asks again. Where a recent one is in place, nothing changes.
- `taslation doctor` names the redistributable when one of its files is missing.

## 2.11.1 - 2026-12-16

- The translation model PLaMo 3 Translate 2B is pinned to its publisher's revision of November 17, 2026, which revised
  the PLaMo Community License again. The model file is the same: a PLaMo already installed is left as it is.
- The licence's points, shown where you agree to it (in install.cmd, in TASlation and at the console), follow the
  revised licence: whoever is given a translation must be told that models trained on it fall under the licence only
  when it is given or made public for training or in a form usable for training. The manuals and the READMEs name the
  revised licence.
- The legal notice at the start no longer speaks of PLaMo's licence, whose points are shown where you agree to it, and
  the installation guide's short list of those points leaves out what to say when a translation is handed on. The
  notice is not shown again for this.
- If you agreed to the licence of November 9, 2026, the revised licence is shown and asked about the next time PLaMo is
  installed (a language change back to it, a new computer).

## 2.11.0 - 2026-12-16

- One name for one thing, in the window, the manuals and the READMEs, in every language of the window. The series'
  names, terms and lettering are the "Series dictionary" everywhere (Japanese シリーズ辞書): the menu entry "Series
  dictionary...", its window, the messages, the commands' help and the settings file's notes, where many said "series
  sheet" (Japanese シリーズ設定). The window that edits one region is the "Region editor" (Japanese 領域エディター),
  its title included, where it was "Edit region" (Japanese 領域の編集).
- In Japanese, taking the original lettering off is 消字 everywhere (消字のみ, 消字と写植), where 消去 and 文字消し were
  said too, and the processor is CPU everywhere, where a few places said プロセッサー. In English the processor is
  "processor" everywhere: the list of where each stage runs in Tools > System... says "Processor", "GPU and processor
  (60 % on the GPU)" and "On the processor since the GPU failed (...)", where it said CPU.
- The manuals and the installation guide no longer speak of the status line, gone since 2.9.0: they say what shows in
  the right pane, under the column of pages.
- View > Appearance... no longer has "Delay under the pointer", "The key that adds a place to translate" or "Reuse
  the translation of a short line seen before"; Tools > System... no longer has "Translate on"; Format > Lettering
  settings... no longer has arrows to reorder the tries. "Reuse the translation of a short line seen before" is now in
  Tools > System..., under "Translation program". To leave "Add a place to translate" without a key, use "No key" in
  Tools > Shortcut keys....
- Settings files keep working: hover_delay_ms, add_area_key, translator_device and an order of your own in fit_tries
  are honoured as before, and a Save in the dialogs leaves them as they are (in Format > Lettering settings..., the
  tries are shown in your order, and a try you tick goes after the others). Where the settings file has
  add_area_key = false, Tools > Shortcut keys... shows "(off in the settings file)" after the key of "Add a place to
  translate"; where translator_device = "cpu" or "gpu" put the translation where it is, Tools > System... says "As set
  in translator_device".

## 2.10.0 - 2026-12-15

- Light lettering on a black ground with part of the drawing crossing under it (white glyphs with a thin black
  outline and a white ring in a narrow column, a band of the drawing running under them) is no longer painted over with
  a grey blotch. Where the inpainting model runs, it draws the picture again there, the drawing under the lettering
  included, within the page's time budget as everywhere else; where it does not (not installed, or the budget spent
  on the page), the lettering is painted with the black measured beside it, and the part of the drawing under the
  lettering is painted black too. On a soft frame (the viewer's page not yet sharp) the same lettering is painted with
  that black instead of a dark grey. Dark lettering on white paper is erased exactly as before.
- The region editor shows how the original lettering is taken off on its first screen, under Subject: the Erase row
  (Automatic, Fill with a colour, Redraw the picture, Leave as drawn; Wider, Narrower, Erase again) is no longer folded
  into Formatting, which keeps the lettering alone. Under the row a line, always there, says how the lettering was
  taken off this time: with Automatic the way it went ("Erased by: filling with the ground's colour", "redrawing the
  picture", "redrawing the picture (in progress)" while the redraw comes after the page, "the ground's pattern",
  "lettering kept (translation on a plate beside it)", "the translation file's erase"), with a choice of the person's
  that choice ("your choice"). It is said again with each change the page shows, and for a page from the cache as for
  a page read now: the cache keeps no pictures, and the page is erased anew whenever it is shown, so the cache's
  files are as they were. "Flat colour" is now called "Fill with a colour", and the erase's label in Japanese is
  消字.
- Reset formatting leaves the erase as it is and sets the lettering alone back to automatic. Copy format and Paste
  format carry the erase as before; a region whose only formatting is its erase opens with Formatting folded.
- The region report (Copy a report of this region) has a new line, ``erase_route``: the way the automatic erase took
  the region's lettering away and the figures it went by (numbers only), from the same record as the editor's line.

## 2.9.0 - 2026-12-14

- The right pane is rebuilt around what goes on, as the left one is for doing. At its top, always, the state
  ("Translating this page", "Translating pages turned past", "Waiting for a page turn", "Stopped: Auto-translate is
  off" or "Stopped") and the pages left with the time they still take ("Left: 6 pages (about 3 min 10 s)"), each in
  a room that does not change with what it says. Under them the pages of this sitting as a column of small pictures,
  each whole, one under another: the page on show at the top, then the pages still to do in the order they are
  worked, then the others, the most recent first; every page read in this sitting stays in it, with its state (a page
  shown from the cache counts as translated). Each picture's state has a mark and a word: a ring that fills as its
  lines are translated with "working 3/12" ("finishing" once they all are and the page is being completed; the page
  on show's ring fills by quarters, with no count), two bars with "paused" (the picture a little greyer and dimmer),
  a tick with "done", "!" with "not done". The page being worked has a coloured frame, a page caught only briefly a
  dashed edge. While every page fits, the pictures are as wide as the pane (a spread about 170 pixels wide at 100 %)
  with their states under them; when they do not, all of them get smaller alike, down to 80 pixels high (a spread
  about 116 pixels wide), their states at their right or on a strip at their foot where that lets one more page show;
  where they still do not fit, the column scrolls. In a pane 650 pixels high (a browser on a 1920 x 1080 screen) the
  page on show and two pages more are whole, the others a scroll away. The page on show is worked first; once it is
  done, the pages behind follow in that order, translated one at a time (with the translator on the GPU the next one
  is read meanwhile, so two can show the ring at once).
- The time left is worked out from this sitting alone: the seconds a line has taken to translate here, a page's
  reading and a page's lines, each the middle value of the newest, measured anew on another computer, with the
  translator moved between the GPU and the processor, or with another book. It is given in steps of 5 seconds, in
  whole minutes from 10 minutes on, worked out at most once a second and changed only by most of a step; until five
  lines have been timed only the pages are given ("Left: 6 pages"), and "Left: none" with nothing to do.
- The column scrolls with a scrollbar at its right: the wheel over the column scrolls it (the viewer does not get
  that wheel, so no page turns for it), the thumb can be dragged (on Windows a drag let go away from the pane ends
  as the pointer comes back over it) and a click on the track moves by the column's height less a page; nothing
  takes the keys from the viewer. While you scroll, pages coming above do not move what
  you look at and a turn does not take the list away; 8 seconds after you last scrolled, or at a turn 1.5 seconds or
  more after that, it is back at its top. Only the pages in view are drawn: the whole pane in about 8 ms at 100 %,
  15 ms at 150 % and 22 ms at 200 % with 60 pages. On macOS the pane takes the wheel once the system has told
  TASlation the pointer is over the column; a turn of the wheel just before that still reaches the viewer.
- Under the column, what the state does not say (a fault, a notice, a suggested font missing, lines not translated
  yet, the pages turned too fast to be taken), and two plates that read as buttons, each only while it has something
  to open: "Worth a look: 2 lines" opens "Review > Check translations (page)..." for the page on show, and "New name:
  ..." opens the dialog of the names new to the series dictionary. They are the only places of the right pane that
  take a click (and the column while it scrolls); every other click goes to the viewer, in Reader mode as while
  editing. A page's own line, its lines translated and the seconds they took, goes to the log only; the right pane
  no longer says the lines still to go under the column, nor "+N".
- The right pane's foot says the pages of the book translated ("This book: 23 pages translated": the pages the
  translation cache keeps for the book and the target language, this sitting's and earlier ones'), and the mode
  while editing as "Editing: keys turn pages".
- The bubble last under the pointer is no longer shown at the right pane's top. "Edit" has its three entries at its
  head instead, each naming the bubble by the first twelve characters of its line ("Copy the Japanese: “おい、待てよ！
  置いてい…”", "Copy the translation: “Hey, wait! D…”", "Ask again: “Hey, wait! D…”"), greyed while there is none,
  in Reader mode as while editing. "Review" has "New names..." for the same dialog as the plate. "Help > How to
  use..." says the right pane and the bubble under the pointer as they are now, in every window language.
- "Review > Check translations (page)..." can be opened in Reader mode too, as the plate opens it; the other entries
  of "Review" that edit stay greyed in Reader mode.
- The line after a page with lines worth a look says where to open them without "(with Reader mode off)":
  "3 worth a look: Review > Check translations (page)...", in every window language.
- The small pictures are made from the pictures TASlation already holds of those pages (at most 360 x 260 pixels,
  about 1.4 ms for a 1920 x 1080 window), after the page's first bubble is lettered so that they never hold it up,
  kept in memory only for the sitting (until another book, another viewer window, or the end of the program): about
  20 MB for every 100 pages, every page of the sitting keeping its own. They are never saved, logged or exported; a
  page translated in an earlier sitting has none and is counted only in "This book: N pages translated".
- Under Wayland (experimental): a frame of the shared window drawn cut by the frame's edge - seen on GNOME as the
  first frame after an X11 program's window was moved, the window's top left missing, with no other frame while the
  window stood still - is not read: TASlation asks the stream anew, as Translate does, and reads its first frame,
  so that a page is not read without a part of it and the window's place is found for the whole window.
- On macOS a window off the screen (minimised, on another Space, never shown yet) is taken from the window server's
  list of all windows, where its answer about that window alone is not promised (it once gave TASlation's own pane,
  not shown yet, a size of 0 x 0).
- docs/INSTALL lists what the install check verified on GitHub's hosted Linux and macOS machines on 2026-12-14, and
  what ran on GNOME under Wayland.

## 2.8.0 - 2026-12-14

- TASlation for Linux and macOS, experimental. It was built and tested on GitHub's hosted machines only, on the
  processor: the whole test suite, and the program from end to end over a stand-in viewer on Linux with X11, on
  Linux with Wayland, and on macOS. It has not yet been run on a real Linux PC or a real Mac, nor on their GPUs. On
  Linux it needs an x86-64 processor and an X11 or a Wayland desktop session; on macOS, a Mac with Apple silicon and
  macOS 14 or newer. It is installed with `bash install.sh` in a terminal in the unpacked folder (in English only; it
  installs nothing into the system and never runs sudo) and updated with Help → "Check for updates..." or
  `./update.sh`. What it needs, what differs from Windows and what has not been verified are in docs/INSTALL.md
  ("Linux (experimental)", "macOS (experimental)") and docs/MANUAL.md ("On Linux and macOS (experimental)").
- Under Wayland, TASlation reads the viewer through the desktop's screen-sharing dialog. Where the screen the viewer
  is on is shared too, the viewer can be an ordinary window on that screen; otherwise it has to fill the whole
  screen.
  `taslation windows --forget-share` forgets a choice the desktop kept.
- On a Mac with Apple silicon, translation runs on the Mac's GPU through Metal, and the OCR readers through PyTorch's
  MPS where a check at the start allows it (experimental, not verified on a real Mac).
- When Windows' data protection refuses to protect the saved translations, the status line now says that
  TASlation saves them protected or not at all and keeps them in memory until a save works. Before, it asked to
  free disk space or close what holds the file, which does not help there.
- `taslation translate --book ...` and `taslation read` print a warning with the reason when the book's
  translations could not be saved. Before, the command line said nothing of it.
- `taslation windows` says in one line why the windows could not be listed, where it showed Python's error
  report before.

## 2.7.1 - 2026-12-14

- The line of plain words at the top of each protected saved file, and the documents, no longer point to the
  encrypted export, which 2.6.0 replaced: they name File → "Translation bookshelf..." with its "Export
  translations..." and "Export dictionary...". Files saved before open as they did. Nothing else changed.

## 2.7.0 - 2026-12-13

- The region editor has **Compare** beside its Subject list: it asks the model for the line once with each subject
  (I, We, You (familiar), You (polite), He, She, They), each as "Ask again" asks it with that subject, and lists the
  translations under the Subject row, one row for each different translation with the subjects that gave it. A click
  on a row puts its translation in the box, as an answer to "Ask again" is put there, and sets the Subject list to
  that row's subject; "Save" keeps both, and nothing is kept before. Changing "Read as:" takes the rows away. In a
  measurement on sample pages, for 14 of 17 lines whose person came out wrong, a translation with the right person
  and a sound meaning was among the answers asked with three of the subjects.

## 2.6.0 - 2026-12-13

- Translations and the series dictionary can be exported to `.mangamod` files and imported from them, without a
  passphrase (docs/MANGAMOD.md describes the format). In File → "Translation bookshelf...", "Export
  translations..." writes the chosen book in its row's language, and "Export dictionary..." its series' dictionary.
  "Import..." reads either kind of file and, before anything is written, shows what the file holds, what the import
  would do and the fonts it asks for that this computer does not have. Lines you wrote and page information of your
  own stay; a line the import replaces is kept under the new one. "Imports of this book..." lists a book's imports,
  and "Take back..." undoes one. On the command line: `taslation cache export`, `taslation cache import`,
  `taslation cache imports` and `taslation cache undo`. For a line read with this version, the file also holds the
  outlines of the original lettering and of what is erased round it; lettering formatted as drawn goes in as outlines,
  and a screentone TASlation's own erase drew again as one period of the tone, with the lines the inpainting drew
  through it. An imported line with those outlines is shown where they lie on the page, also where TASlation finds no
  bubble there, erased where the writer erased (a white ring round lettering on the picture with it), and keeps the
  file's lettering until it is edited. The lettering's outlines are those TASlation last drew on the page: the
  export says how many lines formatted as drawn went without them (their pages not shown since the formatting or the
  translation changed), and showing those pages once puts them in.
- Sound effects into every language PLaMo translates into get TASlation's own word for the sound from that language's
  table, as English already did (Brazilian Portuguese and Turkish, which the other model translates, do not). The
  tables are machine-made, with no native review. A wrong word can be corrected in the table's file
  (`taslation/soundword_tables/<code>.txt`, whose first lines say how), and a correction can be sent as plain text
  through the project's issue tracker.
- A rectangle you drew round a sound effect, and gave no kind, is now translated as a sound effect when its reading is
  a sound word TASlation knows: before, it was asked as a line of dialogue, and a frog's call (ゲコゲコゲコ) came out
  romanised. Its lettering is then sized as a sound effect's (no longer held to the book's usual dialogue size). It is
  always lettered, as before. A kind you choose in the region editor still decides.
- ゲコ (a frog's call) is a sound word now, rendered as ケロ is in each sound-word table that has ケロ ("Ribbit" in
  English).
- Into French and Russian, a line whose region has a speaker with a name goes to the model as a script writes it,
  the name as the series dictionary spells it, a colon, then the line, and the name is taken off the answer again.
  In a measurement on sample pages the speaker's own gender came out wrong less often: in 5 to 8 of 50 Russian lines
  instead of 17, in 2 to 4 of 19 French lines instead of 6. "A woman", "A man", "Genderless", sound effects and every
  other language are asked as before.
- The region editor's "Ask again" asks a line read in this session with the same earlier lines, of the earlier pages
  and of its page, as the reading did; before, it had the page's earlier lines alone, and its answers were wrong
  more often than the reading's. On a page shown from the cache of another session it asks as before.
- A paragraph TASlation put together from several pieces, and an imported line shown where its outlines lie, keep
  the formatting, kind and speaker you gave them when the page is shown again (they were lettered as if unformatted).
- Files of the earlier encrypted export still import, with the passphrase they were made with. They are no longer
  written, and the export of several books in one file is gone.
- The region editor's Formatting has **Erase** and **Effects**, for lettering drawn on the picture such as a sound
  effect or a sign. Erase: Automatic, Flat colour (in a colour of your choice, or the colour round the lettering),
  Redraw the picture, or Leave as drawn (the original stays, and the translation goes on a small plate beside it);
  Wider and Narrower take a little more or less round the lettering, and Erase again erases it afresh. Effects: 11
  presets (White outline, Hollow, Double outline, Screentone, Shadow, Slanted, Arch, Bulge, Brush, Tremble,
  Cracked); Adjust... for up to three rims, a shadow (its offset, its colour, Depth), the fill (solid, a gradient
  of two colours, screentone, ruled lines, hatching), arc, wave and bulge, the letters' skew, width and size ramp, and
  the dry brush, the tremble and the cracks; and Another variation for other random marks of those three. The
  lettering is fitted to its region as the effects draw it, keeps the spaces between its words, and is drawn in a
  lighter form where it is small. Each change shows on the page a moment later; Save keeps it, Edit → "Undo" takes it
  back, and Copy format and Paste format carry it to other regions.
- A region set to Redraw the picture, and a rectangle you drew, resized or moved, are drawn again at the page's own
  resolution, also when the page is shown again later. Before, a part larger than 768 x 768 pixels (512 x 640 without
  a GPU) was drawn again from a smaller copy and scaled back up, which blurred large lettering drawn across a page.
  Where the GPU has no room for so large a part, it is drawn again on the CPU, which takes longer (on an 8-thread CPU
  about 13 seconds for 1400 x 1400 pixels, 41 seconds for 3000 x 2000); where even the computer's memory is short, at
  the largest size it holds. A page you read along is not held up for it: the page is shown at once with the part
  drawn from a smaller copy, as before, and the part is drawn again at full resolution on the CPU afterwards, while
  you read (a page turn pauses that; it goes on when the page is shown again in the same session; a region the layout
  model found that is set to Redraw the picture is still drawn again before the page is shown). In the region
  editor it is drawn again as you make the change, on a computer without a GPU too, and the bar at the foot of the
  region editor runs while you wait. Pages without such a region are erased as before.
- In the region editor, Adjust... for drawn lettering moves, turns or sizes one letter alone: ◀ ▶ choose the letter,
  the arrows move it, ↺ ↻ turn it, − + make it smaller or larger (five steps at once with Shift); Reset this letter
  and Reset all letters set them back. When the text changes, a letter that is no longer there loses its own
  adjustment.
- The region editor says under its header when a line came from an imported file: the translators the file names
  and the date of the import, or that it was changed here since.
- At the top of the region editor, the region as TASlation draws it, erased and lettered, is shown to the left of the
  region as the page has it (above it for a wide region), and follows each change a moment later.
- The region editor's **Subject** has "you" in two forms: "You (familiar)", for a line said to someone the speaker is
  close to, and "You (polite)". Into a language with a familiar and a polite "you" (French tu and vous, Russian ты
  and вы) the translation then takes the one the scene wants more often. A region given "You" before keeps it as
  "You (polite)" and is translated as before; a `.mangamod` file holds the familiar form as the subject
  `you-familiar`.
- The words TASlation gives the translation model for sound effects are now plain text files, one for each language
  it translates into (`taslation/soundword_tables`), with one sound word a line, so that someone who reads the
  language can correct them without programming. English is translated as before. The other languages have a first
  table, machine-made and not yet checked by a reader of the language; it is not used for translating yet. A
  correction can be sent as plain text through the project's issue tracker.
- A fixed text size and letter spacing follow the page's size: when the viewer shows the page larger or smaller, the
  lettering is larger or smaller with it. Before, it kept its size in pixels and came out smaller against a page
  shown larger. A size set before this version is taken as set at the page's height when the region's formatting is
  next saved.
- The notice at the start, the README and docs/LEGAL.md are shorter. The notice is shown once more to everyone,
  because its text changed.

## 2.5.7 - 2026-12-11

- A file read in with "Import" (the Translation bookshelf, `taslation cache import`) can no longer name a font
  by a file or a path. Before, a font name in the file that was a network path made Windows contact that
  computer when the page was lettered. Only a font's family name is taken now; any other is left out, the
  automatic font is used there, and the import says how many were left out.
- Invisible control characters in a file read in (those that change the order a text is shown in, zero-width
  ones and others) are removed from every text. The joiners that Hindi, Bengali and emoji need stay.
- A file with a text, an outline or a list of marks far larger than TASlation writes is refused before
  anything is written.
- A file holding a broken character in a later book no longer leaves the import half done.

## 2.5.6 - 2026-12-10

- When TASlation stops its translation program, it no longer can end an unrelated program that Windows gave
  the process number of a helper that had just ended.
- `install.cmd` and `uninstall.cmd` stop a translation program an earlier TASlation left running, and the
  Ollama server the move from 1.x starts, together with only the programs it started itself: each is checked
  by when it started. Before, Windows' `taskkill /T` could also end an unrelated program whose ended parent
  had used the same process number.
- `install.cmd` could take a program it runs (winget, pip, a download) as failed when that program ended very
  quickly, because Windows PowerShell 5.1 then lost its exit code. It now always reads the exit code.
  `update.cmd`'s check that TASlation started again after an update could miss a TASlation that ended at once
  for the same reason.
- When `install.cmd` or `update.cmd` cannot start a program, the message is Windows' own sentence alone.

## 2.5.5 - 2026-12-08

- A page being translated ahead at the very moment the reader turned could be marked as failed and dropped from
  the pages translated ahead, so that it was translated only once it was shown. Such a page now stays among
  them, with what was already answered kept.

## 2.5.4 - 2026-12-08

- With a GPU kept ready between pages, the next warm-up could begin up to a few hundredths of a second before
  the 0.3 s pause after a step of reading ahead had passed, so that work starting just then waited for it (about
  0.1 s at most). The pause is counted from the step's real end now.

## 2.5.3 - 2026-12-08

- The page is read a little sooner on an NVIDIA GPU: finding the text areas takes about 55 ms a page instead of
  about 63 (GTX 1660 Ti), with the same areas found. On the processor it takes about 3 % less time.
- The layout model loads whether or not the `kernels` package that transformers 5.25 and newer list is installed.
  Without that package the load failed with those versions, and only the simpler detectors ran for the session.
- Thai text lettered with Windows' own fonts is in the bold Leelawadee UI, as intended; it was in the regular face
  because the font list had a wrong file name.
- `install.cmd` gives the sizes of the experimental AMD GPU build as measured: about 2.1 GB to download at the
  most (it said 2.5 GB), and about 4.2 to 5.2 GB on disk depending on the GPU.

## 2.5.2 - 2026-12-07

- Russian: a speech bubble is «облачко» everywhere in the window, the notice and the README (it was «пузырь» in
  most places and «облачко» in a few).
- The translated READMEs word their headings as the English one does ("Accurate translation", "Free", "System
  requirements"), where some followed the Japanese wording.

## 2.5.1 - 2026-12-07

- The README in every language of the window: beside the English and the Japanese text, the whole README is in
  `docs/readme/` in the 15 other languages (machine-translated, no native review; the Japanese text prevails), and
  every README has a row of links to all of them.
- The README says for which AMD GPUs `install.cmd` offers the experimental build: some Radeon RX 7000 and RX 9000
  GPUs and some built-in GPUs of Ryzen AI processors, listed in docs/INSTALL.md. It named the whole series before.

## 2.5.0 - 2026-12-07

- Experimental: reading the page (the OCR and the erasing) on an Intel or an AMD GPU. On a computer without an
  NVIDIA GPU, `install.cmd` asks one more question where it finds an Intel Arc GPU (the Arc graphics of a Core Ultra
  processor included), or a Radeon RX 7000 or RX 9000 or the built-in GPU of a Ryzen AI processor; Enter is no. After
  a yes it fetches PyTorch's build for that GPU (about 1.5 GB for Intel from PyTorch's index; about 2.5 GB for AMD
  from AMD's own index, its preview stream), tries it, and goes back to the processor's build when it does not work.
  The project has no such GPU and has not run it on one: a part that fails there runs on the processor for the
  session, and the log says which. `intel_gpu = "off"` or `amd_gpu = "off"` turns it off without reinstalling.
  Nothing changes on a computer with an NVIDIA GPU or with none of these.

## 2.4.0 - 2026-12-07

- The region editor has a choice **Subject** (I, we, you, he, she, they) for a line whose translation took the wrong
  person - Japanese often leaves the subject out, and the translation then says "she" where "you" was meant. Choose
  it and press Ask again: the line is translated once more with that subject. The page keeps showing the Japanese as
  it was read, and nothing is chosen or changed by itself.

## 2.3.2 - 2026-12-07

- `taslation translate` and `taslation read` say at their end that the translation program they started was
  stopped, as the other commands do. It was stopped before too; only the line was missing.

## 2.3.1 - 2026-12-07

- The README shows the introduction video of this version, in both languages. Nothing in the program changed.

## 2.3.0 - 2026-12-07

- On a computer without a GPU the inpainting model now draws the art behind erased lettering too, if it is installed:
  the page is shown at once with the quick fill, and the model's drawing replaces it place by place afterwards, while
  you read. Turning a page does not wait for it. With a GPU nothing changes: the model draws before the page is shown.
- The third OCR reader is manga-ocr-base-CPT in the place of manga-ocr-base-CPT-flex: long lines and lettering
  outside the bubbles are read right more often (on a hand-checked book 83.2 % of the lines against 81.4 %), at the
  same speed. `update.cmd` asks for the reading models' licence once more and fetches it (about 450 MB); until then
  TASlation reads with the models it has. The earlier reader's folder may be deleted afterwards (about 440 MB).
- The long dashes of a line (――) are erased with it instead of being left on the page.
- In a bubble that lies over the drawing, the drawing's lines beside the lettering are kept instead of being redrawn.

- Large lettering on a toned sky or on a tone that fades into white no longer leaves a white block, stripes or grey
  shadows of the letters where it stood: the ground behind it is drawn on through the place, the edge of a cloud
  included. With a GPU the inpainting model draws it; without one the place gets the tone's own shade and grain.
- Bubbles filled with grey are erased to an even grey, without pale marks where the letters were.
- A page read ahead of you is read at the size the viewer shows it, as a page read on arrival is; on a small window
  it could be read and erased with measures meant for a larger page.
- Where the viewer shows a bar above the page, the page's size is measured on the page itself.

## 2.2.1 - 2026-12-06

- A translation no longer appears and vanishes again where a page holds lines written across (a note, a letter, a
  page of text): those lines were read once more as one paragraph when the page was read to its end, and the
  translations of their pieces, already shown, were taken away. They now wait for the paragraph. The lines of
  bubbles appear as early as before.

## 2.2.0 - 2026-12-05

- The box that offers a new name proposes the person's sex where the book's own Japanese lines suggest it (a form
  such as お嬢様 or 兄さん after the name, ちゃん or くん in two lines or more, or the first person of lines whose
  speaker is that person), with a line saying what it went by and in how many lines. Anything pointing both ways gives
  no guess, and nothing is written until you press Add.

## 2.1.1 - 2026-12-05

- The README and the installation guide say what holds now: Windows 10 from version 1903, what a GPU with 4 GB of
  memory runs, the series dictionary by the name the window gives it, and the RAM TASlation and the translation
  program use, measured with 2.1.0. Nothing in the program changed.

## 2.1.0 - 2026-12-05

- A name the translations bring that the series dictionary does not have is offered to it: a row in the right pane
  ("New name: ..."), and a click on it opens a small box with the name's rendering and the person's sex (Add to the
  series dictionary / Not a person's name / Later). Nothing opens by itself. With a person's name and sex in the
  series dictionary the name is spelt alike on every page, and "Mr."/"Ms." and "he"/"she" follow the sex where the
  line names the person.
- The region editor's speaker list goes on after the series dictionary's names with "A woman", "A man" and
  "Genderless" (a monster, say), for someone the line does not name.

## 2.0.0 - 2026-12-04

TASlation has no window of its own any more. The translations lie over the page in your viewer, and two panes beside
the page hold the controls and what TASlation has to say. It translates with a program of its own and no longer uses
Ollama.

Updating from 1.x cannot be undone. The update removes TASlation's models from Ollama (your other models stay), and
Ollama itself when TASlation's installer had installed it; an Ollama that was there before is removed only if you say
yes. `update.cmd -Back` does not go back to 1.x afterwards. Before anything is changed, the update says what it
removes and what it downloads for this computer, with the sizes, and asks once (Enter is no); a no leaves 1.x as it
was.

The translation program

* TASlation starts its own translation program, llama.cpp's server, when it translates, and stops it when it closes.
  There is no separate server to install, start or keep running.
* The installer downloads it from llama.cpp's official release that `engine-pin.json` names, checks every file
  against its size and SHA-256, and installs the build for this computer: CUDA with an NVIDIA GPU (about 0.66 GB to
  download), Vulkan with a GPU of another maker (about 0.04 GB), the CPU build otherwise (about 0.03 GB). It says
  which, and why, in one line.
* The translation model is a plain file under `models\translators`: PLaMo 3 Translate 2B (1.8 GB), or Qwen3.5 4B for
  Portuguese (Brazil) and Turkish (2.7 GB). Without Ollama's program, TASlation takes about 3 GB less disk space
  (about 2 GB less on a computer with an NVIDIA GPU).
* The program listens on this computer only, on a port chosen at each start, and answers only requests that carry a
  key made anew at each start. TASlation starts it offline and passes it its settings: nothing is set for your
  Windows user and nothing starts with Windows.
* With an NVIDIA GPU it needs a current graphics driver (confirmed with 621.47 of December 2026); with an older one
  translation runs on the processor until the driver is updated. With a GPU of another maker, translation runs on
  that GPU through Vulkan with the maker's current driver, and reading the page stays on the processor (not measured
  on such hardware by the project).
* Translation on the GPU is as fast as before. The check of the GPU's memory at the start counts the translation
  model at what it takes in the new program: a 4 GB card now holds every part but the third OCR reader without
  asking.
* `taslation doctor` names the translation program and the translation model, starts the program as a page would,
  and says whether it answers on the GPU or on the processor and, when the GPU could not be used, why and what to do.
* The settings are renamed: `translator_model`, `translator_timeout`, `translator_temperature`, `translator_num_ctx`,
  `translator_keep_alive`, `translator_window_cache`, and `translator_device` in place of `ollama_num_gpu` (empty:
  as the check at the start decides; "cpu": the processor; the model runs wholly on one or the other). A settings
  file with the `ollama_*` names is still read: `ollama_num_gpu = "0"` as "cpu", any other number as empty, and an
  `ollama_model` naming a model of your own as "auto". New: `engine_path`. `ollama_url`, `ollama_host` and
  `ollama_port` are gone, and so is `--ollama-url` on the command line.
* `uninstall.cmd` removes the translation program with the rest. It never removes Ollama or a model in it: its last
  lines say what is left there and how to remove it.

Reading

* The lettering is a see-through layer over the viewer's own window. Every click and every key goes to the viewer:
  you turn pages, zoom and go full screen there, as without TASlation. TASlation sends the viewer no key and no
  click, and never moves or resizes its window (a viewer that 1.0.1 left enlarged is put back once).
* Left pane: Translate (Stop while a page is translated) with a small circular arrow that asks for the page anew,
  Auto-translate, the language to translate into (a click lists all 20 beside the pane), Show translation, Reader
  mode, and the seven menus File, Edit, Format, View, Review, Tools and Help (see "Menus and keys"). Right pane: above, what changes - how far the page and the pages
  behind have come, and what needs your attention (a missing model, a translator that stopped), which used to come
  as a box over the book; below, what lasts - the mode, where the translator and the readers run, the viewer, the
  language and the book.
* The viewer is chosen from a list at every start, the one you chose last first; the list comes up at once, while
  the models load ("Loading the models..." in the right pane). Nothing is chosen for you. A browser
  window is read only while it shows the tab you chose it with. A viewer known on this computer (an area set for it,
  or a book read in it before) is read at once; in a tab picked for the first time, a blank page or a page of text
  with no picture is not read, and Translate always reads the page on show.
* A page's lettering shows whole for as long as the viewer shows the page it was made for. It gives way only to what
  is really there: another program's window over the place, a bar of the viewer's, another tab, the pointer resting
  on a bubble, the region open in the editor. A bubble cut by the edge of the area is read and lettered up to it.
  What was read from a frame the viewer had not yet drawn sharp is not shown.
* After another program was in front, a click on the page or on a pane brings the viewer back to the front, so its
  keys work again.
* In Reader mode, put the pointer on a translation and that bubble shows the original (after 0.45 s; the delay is in
  View > "Appearance...", 0 for at once). The right pane shows that bubble's Japanese and its translation, and stays on it when
  the pointer leaves, with "Copy the Japanese", "Copy the translation" and "Ask again" for that bubble alone.
* TASlation has an ordinary button on the taskbar. Closing it there quits the program; a click on it brings the
  viewer to the front, or opens the menu at the pointer while the left pane has no room beside the page.
* The panes need some of the viewer's ground beside the page. A pane that would come too near the page hides
  instead of covering it, and never lies over the page. A pane is at most 300 pixels from the widest page shown in
  that window (on an ultrawide monitor too), and it stands still from spreads to single pages.

Editing

* TASlation starts in editing; "Reader mode" in the left pane (checked: you only read) replaces the Translator
  role's window. While editing, the page's regions are outlined over the viewer with their reading-order numbers and
  the viewer gets the keys only. A click selects a region (corner handles; a drag moves it, a corner resizes it,
  Shift+click selects several), a double click opens the region editor beside it, Delete removes the selected
  regions, a click on a number plate types its place in the reading order, a drag on the empty page adds a region,
  and the pointer resting on a region shows the original.
* Insert adds a place to translate, in Reader mode too (View > "Appearance..." can switch the key off).
* "Set area..." is now File > "Set the reading area by hand...". A strip of a few rows along the area's edge that never changes
  (a browser's own frame under an area set a little short) is no longer taken for a bar of the viewer's.
* What the menubar held for editing is in the menus Edit, Format and Review.
* The rotate handle is gone; the editor's Slant does it.

Lettering

* Settings has a section "Fitting lettering into bubbles": what is tried for a translation that does not fit, and in
  what order - the line turned a quarter in a tall, narrow bubble (on), narrower glyphs (on), a hyphen (on, at most
  one in a word), running over the outline (off) - and the smallest size. A translation is never shortened to fit.
* Erasing follows the size the viewer shows the page at: lettering in a white bubble is never handed to the
  inpainting model (it left dark specks there), lettering on a screentone is painted over with the tone, the line
  between two joined bubbles and a tail through lettering stay, and a bubble the drawing shows through is erased as
  lettering on the drawing.
* A bubble whose shape the detectors could not take is lettered within its paper, not across its outline. Upright
  lettering is no longer set at a slant because of one glyph.
* Two bubbles joined in a pair each keep their own lettering: neither one's translation covers the other's, the
  column beside the outline they share is erased, and the outline stays. A word that could only be broken is turned
  with its line where that keeps every word whole.
* A bubble the drawing shows through gets lettering as large as the bubble allows; a line of the drawing seen
  through it no longer makes the translation small.
* Hand-lettered sound words the program recognises on the page are lettered as sound effects, as large as they fit
  and at their slant; into English, 395 of them get a fixed rendering. Short kana on the page that each reader read
  differently and that is no known sound word is left as drawn.
* On a page in colour (a cover, a contents page, a title page), lettering that lies on the picture is left as it is
  drawn - nothing of the picture is painted over - and its translation is set on a small plate beside it: below or
  above a block, beside a column, never over another line's place. Lettering in a paper bubble or a flat box on such
  a page is erased and lettered as on any page. Black-and-white pages are unchanged.
* Where lettering on the drawing could not be erased (the page's time ran out, or most of the strokes were still
  there), the drawing is put back as it was and the translation goes on a plate, in place of letters over a smear.
* Large hand lettering that fills a bubble (a drawn-out cry) is erased with the bubble's paper and its translation
  set in the bubble at a size near its own; it was left standing with a small turned line beside it.

Speed

* With an NVIDIA GPU the readers replay recorded computation graphs: their part of a page about a third shorter on
  the test computer (596 to 379 ms summed over a page's calls), the readings unchanged, for about 260 MiB more of
  the GPU's memory and 2.4 s more at the start. Where the memory is short, the readers run without them.
* On a spread the left page no longer waits for the right one. The readers stay on the GPU while the translator
  answers (they moved to the processor for that time), the left page is read at normal priority beside the right
  page's translation, and the watch over the viewer skips a frame that is the same as the one before. On ten spreads
  of a real book the left page's idle wait went from 2.2 s to 0.2 s (median) and from 10.2 s to 2.5 s (longest).
* The check of the GPU's memory at the start counts the card's capacity against what TASlation's parts need as
  measured, and nothing of the moment: one card with the same settings is judged the same at every start. A 6 GB
  card holds every part. Where the capacity is too small, the box at the start offers "Start on the processor"
  and "Quit". What other programs hold on the card is not looked at.
* Every page has a time budget (15 s with a GPU, 45 s without). Past its share of it, lettering on the drawing is
  filled the quick way, not by the inpainting model, and large lettering on a colour picture that was read with
  little confidence (a cover's title) is left as drawn.
* With the translator on the GPU, the pages you turned past are worked on without a pause between them: the next
  page is read while the current one is translated. On the test computer the work behind the reader ended 13 to 19 %
  sooner (40 sample pages, a turn every 6 s), the translations unchanged. `behind_read_ahead = "off"` in
  `taslation.toml` gives the earlier order.
* A turn while pages are worked on behind you waits less for its first bubble. When the earlier lines given to the
  model as context are cut back, what follows is computed again (about 1.5 s on the test computer); that is now done
  ahead in short steps - at the end of the translation that made it due, and while the page you turned to is read -
  and a long request behind you is computed in steps a turn can stop. The slowest tenth of the turns went from about
  1.9 s to about 1.4 s to the first bubble; the median stays near 0.6 s. A few lines come out worded otherwise than
  without it (23 of 292 on the sample pages), since the same context is computed in other steps.
  `warm_cut = "off"` gives the earlier behaviour.
* The graphics card is kept ready between pages. A card that has rested for a second or two answers its next
  computation slowly (on the test computer the model that finds the lettering took about 0.3 s where it takes 0.06 s
  back to back, and the translation program's first request about 0.25 s more than its 0.05 s). While the viewer is in
  front and TASlation has nothing to do, that model now runs on a blank picture about seven times a second, and stops
  the moment a page is to be read. The first bubble on a screen of one page came after about 0.65 s where it took
  0.84 s (0.78 s for 0.9 s with two pages). It costs power: about 95 W where the resting card took 27 W on the test
  computer. `wake_gpu = "turn"` in `taslation.toml` wakes the card only as a page is turned, `"off"` does nothing.
  Only with an NVIDIA GPU.

The graphics driver and the System page

* When the graphics driver is too old for the translation program's GPU build, a dialog says so at the start that
  finds it, with the driver's version and how to update it. "Continue on the processor" goes on with translation on
  the processor for that session; "Quit" closes TASlation.
* Tools > "System..." has a group "Translation program": whether it is installed, its release and build against the
  one this version expects, the graphics card, the graphics driver, the GPU support, and where it translates this
  session and why. Its one choice, "Translate on" ("Automatic" or "The processor"), takes effect from the next start.

Side panes

* Where the room beside the page is narrower than a pane, the pane gets narrower instead of hiding: the left pane's
  words are cut with "..." (resting the pointer on the row shows them whole), the right pane's lines wrap. Where even
  that leaves no room, a note says once a session which key opens the menu, and the right pane's setup lines come in
  a small dialog of their own.
* Every row of a pane whose words are not all on show - a control, a status line, a bubble's text, the viewer's
  title - shows them whole in a tip when the pointer rests on it, in Reader mode too.
* The line about translations worth a look says where to open them first ("Review > Check translations (page)...")
  and has a row of its own, so it is never cut off before the menu's name.

Menus and keys

* The left pane's "Settings..." and "Menu" rows are replaced by seven menus, as an office program has them:
  File (the viewer, the reading area, the book, the bookshelf, Copy a report, Quit), Edit (Undo, Redo, the
  regions, the reading order, Find and replace...), Format (kind, text size, formats, "Lettering settings..."),
  View (Show translation, Indicators, Language, "Appearance..."), Review, Tools ("System...", "Shortcut keys...",
  Open settings file) and Help. An entry that cannot act at the moment is greyed, not hidden.
* The Settings dialog is three: Format > "Lettering settings...", View > "Appearance..." and Tools > "System...".
* New names: "Auto" is "Auto-translate", the "Lettering" switch is "Show translation", "Add area" and "Add a text
  area" are the one entry "Add a place to translate", "Saved translations..." is "Translation bookshelf...",
  "Review..." is "Check translations (page)...", "Lines to review..." is "Check translations (whole book)...",
  "My corrections..." is "Corrected translations...", "Series sheet..." is "Series dictionary...", "Names rendered
  in more than one way..." is "Check name spellings...".
* Keys while the viewer is in front: F2 shows or hides the translation, Shift+F2 translates the page, Ctrl+F2
  opens the menu, Insert adds a place to translate, Delete drops the chosen regions, and, while the page is edited
  with the translation shown, Ctrl+Z and Ctrl+Y undo and redo (in Reader mode they are the viewer's). Every other
  key goes to the viewer. Tools > "Shortcut keys..." changes them; a key another program holds is marked "(not available)".

Settings

* The System page lists each stage of a page (finding the lettering, reading it, translating, erasing and
  lettering) with where it runs and which model does it, then the translation program with "Translate on". Below are
  two more choices: start without asking when the GPU's memory is short, and the daily update check.
* Out of the dialog, still in `taslation.toml`: `load_model_at_start`, `ocr_runs_on`, `translator_window_cache`,
  `detect_model`, `art_erase`, and `translator_device = "gpu"`. The seconds each stage took are in "Copy a report".

Fixes

* The installer spoke English on every computer (since 0.1.0); it now follows Windows' display language (Japanese
  where Windows shows Japanese).
* install.cmd, update.cmd and uninstall.cmd say every line in that language, the download lines too, and show the
  package installer's own lines only when it fails.
* Where Windows' WMI does not answer, a console window no longer flashes up at each start.
* The left pane's note about the menu key goes by itself once the pane is back, and neither that note nor the setup's
  dialog lies over the other pane.
* The right pane's setup lines were shown nowhere while that pane had no room; they now come in their own dialog
  until it is back.

Help

* File > "Copy a report" puts what TASlation knows of the page on show on the clipboard (regions, panes,
  screen, program, the log's end), with no page text and no titles, to paste into a problem report.

Removed

* The window with the page in it, and with it: zoom, "Show original" and the hover choices, the hover panel, "Always
  on top", "Over the full-screen viewer" and its hot keys, TASlation's own full screen, "Move TASlation aside", the
  column of pages beside the page, the first-steps popup, the menubar (what still has a meaning is in the left pane's
  menus) and Help → "Keys...".
* Ollama: TASlation no longer installs, starts or asks it, and a model of your own in it can no longer be chosen.
* "Release the model now": to free the GPU for another program, quit TASlation.
* Page keys: TASlation no longer passes a key on to the viewer, so "Page keys..." and the command `taslation keys`
  are gone.
* Settings that are gone: `next_page_key`, `prev_page_key`, `always_on_top`, `over_book`, `bubble_zoom`,
  `hover_shows`, `hover_reveal`, `side_indicator`, `panel_font_size`. A `taslation.toml` that still holds them loads
  as before; they do nothing. `ui_scale` and `theme` act on the dialogs only.
* `gui --on-top`, `--full-screen` and `--reading` are accepted and do nothing.

Documents

* The README, the manual, the installation guide and the in-program help describe the one way of reading and the
  translation program.
* `docs/THIRD_PARTY.md` lists llama.cpp, and the NVIDIA CUDA runtime that its CUDA build brings.

## 1.0.1 - 2026-11-23

Speed

* A page's first line goes to the translator a little sooner: the slant of the lettering is measured bubble by bubble
  as each is read, no longer all of a page's first (on the test computer the first bubble of a two-page screen about
  60 ms sooner; the whole page as before).

Fixes

* When the translation program stopped answering a line sent as it was read, starting it again failed and the pages
  after it stayed without lettering; it is now started again and waited for as for any other request.

## 1.0.0 - 2026-11-23

Reading

* There is one way of reading now. "Read whole book..." is gone, with its dialog, the "Finished reading" button, the
  thumbnail strip under the page and the questions it asked at Stop and at closing: the pages you turn past are
  translated in the background as you read (0.9.7), and the margin beside the page shows how far they are.
* Translations an earlier version saved by reading a whole book first stay in the cache and show as any page
  translated before.
* Settings that only the whole-book run used are gone (`context_mode`, `chunk_bubbles`, `lookahead_bubbles`,
  `batch_max_pages`, `batch_memory_mb`, `scan_mode`, `flash_when_done`, `sound_when_done`). A `taslation.toml` that
  still holds them loads as before; they do nothing. The command `taslation batch` and `gui --mode` are gone.
* docs/LEGAL and the manual say what is true now; the README's and the installation guide's whole-book times are
  gone.
* The README and the installation guide give the times measured again with this version (a screen of one page about
  3 s with the GPU, one of two pages about 6 s; the first bubble after about 0.7 s and about 1 s).

Speed

* A page's lines go to the translator as soon as they are read, so the first bubble comes sooner: on a screen showing
  two pages about 1.0 s after the turn instead of 1.6 s (without a GPU 1.8 s instead of 2.9 s; measured on the test
  computer with a viewer that draws the page sharp at once). The whole page takes as long as before. The lines go in
  the order the page will have once it is read, so a bubble translated that early is rarely replaced afterwards (on
  the test pages 3 lines in about 90); a line may wait a quarter of a second, a second at most, while a bubble not
  read yet could come before it.
* A line the book has already translated is lettered as soon as it is read.
* A page already translated and on show gives way at once when you turn the page.
* The GPU's memory is judged once, as the window starts, for everything TASlation puts there (the translation model,
  two of the OCR readers, LaMa, the layout model). When it all fits, everything loads in the background at once and
  stays ("Loading the models..." in the status bar; you can choose the viewer meanwhile). When it does not, a box says
  by how much, with "Check again", "Start on the processor" (only what does not fit goes there: the OCR readers first,
  the translation model last) and "Quit", and "Do not ask again on this computer". Nothing moves between the GPU and
  the processor during the session any more. Before, the OCR readers went to the processor whenever less than 1 GB of
  the GPU's memory would stay free, a figure set by hand; the judgement is now made of measured figures and asks for
  about 700 MB.
* While pages turned past are translated in the background, the translation server TASlation started runs at
  a lower priority, so the viewer and the page on show keep the processor (an Ollama of your own is left as it
  is).

Fixes

* Stopping a page no longer leaves lettering of lines sent early on show.

For developers

* The stand-in viewer can draw every page sharp at once (`tools/standin_e2e.py --soft-first off`): the speed figures
  we publish are measured so, without the time a viewer takes to draw a page soft first. The checks of correctness
  keep the viewer that draws soft first.

## 0.9.8 - 2026-11-22

Documents

* The README shows the new introduction video, with background translation in it.

## 0.9.7 - 2026-11-22

Reading

* Background translation: a page you turn past before it is finished goes on being read and translated from what was
  captured while the viewer showed it (a page shown long enough to be confirmed, 0.8 seconds). When the viewer shows
  that page again, its translation is laid over it without waiting. Nothing is shown from memory: a translation
  appears only over the viewer's own page. The captures of pages turned past stay in memory only until their
  lettering is read (256 MB at most) and are never written to disk. On the test computer, turning back through pages
  passed at one every 2 seconds, the first bubble came 0.16 seconds after the turn instead of 0.46.
* The margin on the side the pages turn to shows the pages turned past: a column of small thumbnails with a bar for
  reading and one for translating where the margin is wide enough, a thin rail where it is not. A page whose words
  changed after you saw it translated carries a mark, and its changed bubbles are marked when you come back. Choose
  the shape, or none, under Tools → Settings → "Pages turned past" (`side_indicator`).
* In the Reader role the filling bubbles are the progress display: the badge at the top right is gone there, and the
  status bar says what is being done only when no bubble is lettered a second after the page came up. The Translator
  role and a whole-book run keep the badge.
* While you read with TASlation in front, the viewer's window is kept directly under it, so that another window
  that comes between them does not cover the page being captured.
* docs/LEGAL says what happens to a page turned past.
* README and the installation guide give the times measured again with this version: a screen of one page about
  4 s with the GPU and about 10 s without, a screen of two pages about 8 s and about 23 s.

## 0.9.6 - 2026-11-22

Translating a whole book

* A whole-book run could read a page from the soft picture a viewer draws first and never read its sharp one: when
  the sharp picture arrived while the soft one was being read, it was kept but not read. The run now throws that
  reading away - nothing of it is translated or stored - and reads the page again from the sharp picture. Seen once
  in 13 runs on the test computer, and more often on a slower one. (With `context_mode` off, the run that reads page
  by page, this is not changed yet.)

For developers

* The stand-in viewer run and the benchmark also run on GitHub's machines, in parallel jobs, for a push to a branch
  named `ci/...` (`.github/workflows/gpu-checks.yml`): about 20 minutes beside the test suite's six. The developer's
  computer is needed only for the timing figures.

## 0.9.5 - 2026-11-22

Lettering

* Lettering turned a quarter turn (text that runs down or up the page) sat half a pixel off and came out slightly
  blurred: the turned picture was made one pixel too large. It is now placed exactly; the words, their size and the
  line breaks are unchanged. With OpenCV 5.1, which a new installation gets, the old fault also moved the erased
  shape by a pixel.

For developers

* The whole test suite runs on GitHub's own machines in eight parallel jobs for a push to a branch named `ci/...`
  (`.github/workflows/tests.yml`, `tools/test_shards.py`), in about six minutes. Nine tests that depended on the
  developer's computer (its fonts, its GPU, its package versions, its speed) no longer do.

## 0.9.4 - 2026-11-21

Documents

* The README shows the introduction video at its top (49 seconds: the idea, what happens inside, the speed and the
  features). The earlier recording is no longer in the repository.

## 0.9.3 - 2026-11-21

Translating

* When the translation program (Ollama) takes a request and sends nothing back, TASlation no longer waits for up to
  15 minutes. After 30 seconds without an answer (counted over the pages you turn meanwhile; longer for a long
  request) it says so and asks again on a new connection. If that gets nothing either, it starts the translation
  program again and goes on with the page - only a program TASlation started itself, and at most once in ten
  minutes. A translation program you run yourself is never stopped: TASlation then says that it does not answer and
  asks you to restart it and press F5.
* This was seen once in 33 long test runs with Ollama 0.40.16: the program logged the requests but none reached the
  model, while it still answered other questions. With the change the run went on by itself.

## 0.9.2 - 2026-11-21

Other

* The name is spelt out as "Tool Assisting Self-translation of manga" (before: "Tool Assisting Self-translation") in
  the window's title, under Help → "About TASlation", in the README and in the project's description on GitHub.
* The README links a 49-second video that shows the idea, what happens inside TASlation, its speed and its
  features. The video is a file attached to this version's release on GitHub, not a part of the program.

## 0.9.1 - 2026-11-21

Updating

* The "Check for updates" dialog is placed again when the answer makes it taller: it no longer hangs below the window,
  and on a low screen its buttons stay on the screen (a long list of changes then shows fewer lines and scrolls). It
  no longer takes the focus when the answer comes.
* The changes in that dialog are shown as paragraphs the box wraps itself, each change with a bullet, in place of the
  changelog's short broken lines.
* Looking for a new version also works with a server that closes the connection after its answer; such an answer made
  it say that GitHub could not be asked. (GitHub does not answer that way today.)

Other

* The README and the project's description on GitHub call what TASlation does real-time translation (before:
  on-the-fly translation).
* The README's recording is new: made with version 0.9.0, and 1.4 MB where the old one was 7.5 MB. It is made by a tool
  in the repository now (`tools/intro_video.py`), so that it can be made again for a later version.

## 0.9.0 - 2026-11-21

Updating

* Help → "Check for updates..." asks GitHub whether a newer version is out, only when you choose it, and shows both
  versions with what changed. "Update now" closes TASlation, downloads the new version, updates the program files and
  starts TASlation again. It asks once before it starts, and the installation that follows still asks before any
  download of its own.
* The files an update replaces are kept in the folder `.previous`, and `update.cmd -Back` goes back to the version
  before. An update that stops no longer leaves you without the old version.
* The installer asks once whether TASlation may look for a new version when it starts (Enter means no). If you say
  yes, it looks at most once a day, while nothing is being read or translated; a newer version is named in the Help
  menu and in one line of the status bar, never in a dialog. Tools → "Settings..." → System changes it later
  (`update_check`).
* What is asked of GitHub is the first 16 KB of the project's `CHANGELOG.md`, by a small program of its own
  (`check_update.py`); the window itself still connects to nothing but Ollama on this computer. Nothing about you,
  your computer, the installed version or your books is sent; GitHub sees your IP address and the time, as any site
  you open does. Nothing is downloaded or installed without asking.
* Double-clicking `update.cmd` first asks whether to look on GitHub (Enter means no; it then takes a ZIP you
  downloaded yourself, as before).
* A TASlation of version 0.8.1 or earlier has none of this yet: update it once with the ZIP and `update.cmd`, as
  before.

Other

* The Settings dialog fits a 1366 x 768 screen in every language: a page that is too tall scrolls, and Save and Close
  stay on the screen. Before, the dialog was taller than such a screen.
* The boxes of choices in the Settings dialog are as wide as their longest choice in Japanese, Korean and Chinese
  too; some of them cut their text.
* The notice at the start names updating and the look for a new version where it says when the network is used. It is
  shown once more to everyone, because that sentence changed.
* The README's requirements say that the network is used only when installing and updating.

## 0.8.1 - 2026-11-20

Reading

* The reading order is right on more pages. A speech bubble under another in the same panel is read after it, even
  where a tall bubble beside them used to pull it forward; and two panels whose gutter is crossed by a figure or by
  effect lines are now told apart. On the public sample pages the order the translator gets is wholly right on 163
  of 193 pages instead of 159, and no page got worse. The order decides which lines the translator sees before a
  line, and the order in which the bubbles of a page fill in.

## 0.8.0 - 2026-11-20

Speed and memory

* The page on show when you start TASlation, and a page you turn to just as the window becomes ready, get their first
  bubble sooner: the code of the model that finds the bubbles now loads while the Japanese reader loads, not when the
  first page needs it. On the test computer the first page's first bubble comes 1.3 to 3.0 seconds sooner, and a page
  turned to right as the window becomes ready after 6.3 seconds instead of 8.4 (recorded with TASlation starting
  Ollama itself; in a trace with the turn forced 40 ms after "ready", 2.6 seconds instead of 7.1). With the OCR on
  "auto" the window says it is ready about 0.4 seconds later.
* On a viewer that draws a page blurred first, TASlation no longer starts reading the blurred picture: it waits for
  the sharp one (a page with little on it no longer than it always waited). On those turns the first bubble comes
  about 0.1 to 0.2 seconds sooner.

Reading

* A page you turned to while TASlation was still starting could be read from its blurred first picture without the
  check that keeps nothing from such a picture; it now gets that check like any other page.

Saved files

* The notice at the start says in four short sentences that no page image is saved, what is kept of a book and where
  the help lists it all, and when the network is used. It is shown once more to everyone, because the earlier text
  left some of this out. Help → "Your data" also names the window's settings and the error log, and the whole-book
  dialog says that no page image is written to disk.

Other

* The manual, the install guide, the legal notes and `taslation --help` say what is true of the cache (the colophon's
  details and reused short lines are kept), of the model download you agree to, and of the network (while it reads,
  the only peer is the Ollama server on this computer). The README names the two articles of Japan's Copyright Act it
  relies on and points to the notes on 30 countries, and says which changes Ctrl+Z takes back.
* The repository no longer holds a developer's script that turned a viewer's pages and saved its screens, and the
  package no longer holds two functions only that script used (a real click at a screen position, an ALT tap to
  take the foreground). The program never called them.

## 0.7.0 - 2026-11-20

Speed and memory

* After a whole-book run in the window, the translation model stays loaded when Auto goes back on, so the next
  untranslated page does not wait for the model to load again: its first bubble comes after about 1.5 seconds instead
  of 4.3 on the test computer. With Auto off it is released at once, as before.
* A page you turn away from before it is finished keeps the bubbles translated by then. Coming back, they show at
  once and only the rest is translated (2 requests instead of 11 on the test pages). Stop and Esc keep nothing, as
  before.
* While you read a page, the window has Ollama prepare the beginning of the next page's first request where Ollama
  does not hold it, so that request does not take a second or more. Nothing is read ahead, and a page turn never
  waits for it. The requests are the same; the model may word about one line in ten otherwise, at the same score.

## 0.6.1 - 2026-11-20

Other

* The README is shorter: it says in one sentence which viewers TASlation works with (every viewer a screenshot can
  be taken of), and it no longer carries the benchmark's figures, the note on which languages were measured, or the
  long note under the recording. Nothing in the program changed.

## 0.6.0 - 2026-11-20

Speed and memory

* Translating is about a quarter faster where TASlation starts Ollama itself. The server keeps the cache of PLaMo's
  whole window (`LLAMA_ARG_SWA_FULL=1`) and 256 MB of earlier requests in RAM (`LLAMA_ARG_CACHE_RAM=256`), so a
  request no longer goes back over the lines before it. Measured on the sample dataset with a 6 GB GPU: 413 to 294
  seconds page by page (29 % less), 400 to 296 seconds for the whole book (26 % less); without a GPU, 1.28 to 0.98
  seconds a line. The translations score the same.
* It takes 132 MB more GPU memory (220 MB with the f16 cache) and about 1 GB less RAM. Where those MB would move
  the OCR readers from the GPU to the processor, TASlation starts Ollama as before: this is decided at each start,
  and the System page and `taslation doctor` say which.
* The new setting `ollama_window_cache` ("auto", "off", "on"; also on the System page) chooses it.
* The rule that places the OCR readers counts the translation model's GPU memory as measured for the server's
  settings; it counted too much before.
* An Ollama that was running before TASlation is left as it is. `docs/INSTALL.md` says how to set the two variables
  for your own Ollama.

## 0.5.0 - 2026-11-20

Installing

* The installer stops at a no to a licence, to Python, to Ollama or to the translation model: nothing is downloaded
  or installed, and running `install.cmd` again asks again.
* A download that fails is tried 3 times, 15 seconds apart, and then the installation stops; a server that refuses
  the download stops it at once. What was already downloaded is kept, and running `install.cmd` again goes on from
  there.
* An installation that stopped makes no Start-menu shortcut and says that TASlation is not installed yet, what failed
  and how to go on (`docs/INSTALL.md`, "If the installation stops").

Lettering

* English is hyphenated by American English patterns (hyph-utf8): a word broken over two lines in a narrow bubble
  breaks where English breaks it (for-ward, hyphen-ation), not between any two letters.

Translating

* Translating with PLaMo asks less of Ollama: a page's lines are held for the next request as Ollama computed them,
  so the next request goes on from the last one. On the sample dataset the translation takes 6 to 7 % less time at the
  same quality.
* A page whose reading was taken back (a viewer that draws a page soft first) no longer leaves its lines in what the
  translation model is given as the story so far.

Other

* Messages that asked you to name the book first pointed at a Book field the tool bar no longer has; they now point
  at the Series field (and the volume beside it), in every language.
* The spelling check is off by default: its word lists are an optional extra that TASlation does not install. Turned
  on without them, the region editor says so once and tells you where to turn it off; it no longer asks you to run pip.

## 0.4.0 - 2026-11-19

Reading

* "Reading mode" is now called "Full screen" (Japanese フルスクリーン) on its button, in the help, in the settings and in
  every language. `taslation gui --full-screen` starts in it, and `--reading` still works.
* The full screen keeps the role you chose. The Reader role is as before. In the Translator role the page keeps its
  frames and marks, and the pointer and keys are the Translator's: a click selects a region, a drag moves or resizes it,
  a double click opens the editor. No click goes to the viewer there, the page keys still turn the viewer's pages, and
  Auto stays as you set it. Esc first lets go of a selected region, then leaves; F11 always leaves.
* Starting a whole-book run by its key on the full screen says to leave the full screen first.

Translating

* Chapter labels and the words of a contents page are translated wherever they stand, a contents list row by row.
* Japanese that was read surely beside digits or Latin letters is translated; before, such a reading was taken for a
  drawing. A Japanese heading with a subtitle in Latin letters is translated too.
* A paragraph set across, as on an explanation page, is read and lettered as one region instead of in pieces.
* Prices, addresses, colophons, a viewer's own panels and a title page's title and author stay as they are.

Other

* The README is short: what TASlation is, its features, what it does not do, installing in three steps and the
  requirements. The installer's questions and steps are now in `docs/INSTALL.md`, and the legal position, country by
  country, in `docs/LEGAL.md`.

## 0.3.0 - 2026-11-19

Lettering

* Where the original letters part of a bubble larger than the rest, that part of the translation is lettered larger
  too, by the original's ratio and at most twice the size. The words of the translation never change. The rest of the
  bubble keeps at least four fifths of its size; where both sizes do not fit so, the part is set less larger, then not
  at all, and a bubble whose part is not found in the translation is lettered at one size as before.
* The region editor shows the part in larger text, and "Set larger" and "One size" set it on the selected words or
  clear it. Find and replace keeps the part where it does not touch it.
* The setting "Set larger what the original sets larger" (on by default, `size_emphasis`) turns it off.

Saved files

* A saved translation keeps the place of its larger part. Versions 0.1.0 and 0.2.0 read these files and letter them
  at one size.

## 0.2.0 - 2026-11-19

Reading

* A new page is read from its first frame, without a fixed wait after the turn. A turn during a translation takes the
  old lettering off at once and starts the new page.
* A page translated at one window size is shown from the saved translations at another size, and at another display
  scale, without being translated again.
* The status line and the busy badge speak of the page on show only.
* After the viewer's window is given another size, the page shows as fast as any new frame.
* While a whole-book run reads or translates, a page turned in the viewer shows on the window at once.
* On a viewer that draws a page soft first, saved lettering goes on the sharp picture, once, and nothing read from
  the soft picture is kept once the sharp one comes.
* The bubble under the pointer shows its other side, its Japanese can be selected and copied, and F3 and Shift+F3 go
  from bubble to bubble.
* A book's reading direction is set in Book settings.
* In the Translator role too, resting the pointer on a translated bubble shows its original, in a panel beside it
  or in the bubble itself; a click still selects the region. F2, Shift+F2, Ctrl+F2, F3 and Shift+F3 work there too.
* A page key is no longer lost when the viewer is slow for a moment: the viewer keeps the focus until it has taken
  the key. On a desktop viewer TASlation does not know yet, every press turns one page.

Translating

* A whole-book run translates while the pages are still being read, and the window follows the viewer meanwhile.
* A short line translated before in the book or its series is given that translation again.
* A page translated alone spells names as the series sheet spells them.
* Names rendered in more than one way are offered for a single spelling.
* A translation written by the person is marked as theirs and kept by Translate again.
* "Lines to review..." lists every line of the book worth a look.
* Find and replace and the series sheet can rename across all volumes of a series.

Lettering

* A translation is set along its bubble's body, each target language hyphenates by its own patterns, Thai breaks
  between words, and Hindi and Bengali are shaped with HarfBuzz.
* Outlined lettering on the art is erased with its ring, and a region moved or resized is erased on its paper alone.
* The lettering size goes up to 200 %, and the panel's text size is a setting.
* Translations of bubbles that touch or overlap are not lettered over each other: each keeps the part of the shared
  space nearest to its own text. Pages translated before look right when shown again.
* Two bubbles joined into one shape are read and translated as two when their texts sit apart, and a paragraph on
  the page that came apart in pieces is read as one.
* A rectangle you draw on the drawing, or a region you move or resize there, is no longer wiped as a flat box: only
  its lettering is erased and the drawing under it is filled in.
* On a computer with an NVIDIA GPU and the two page models installed, the layout model finds the lettering by
  default, together with the inpainting (`detect_model = "auto"`): lettering on the drawing is found far more often.
  A computer without a GPU, or without the two models, detects as before, and a settings file that says
  `detect_model = "off"` keeps it off.

Speed and memory

* The translation model loads while the window starts, and the OCR readers run on the GPU where it has room, on a
  6 GB card too beside the layout model and the inpainting. The inpainting gives back the GPU memory it leaves idle.
* When the GPU runs out of memory, the OCR readers, the layout model and the inpainting go on on the CPU only until
  the GPU memory is next let go, no longer until TASlation is closed.
* Ollama runs only while TASlation needs it, unless the person runs it themselves. Tools → "Release the model now" gives
  the GPU memory back at once.

Saved files

* The saved files with text of a book are protected for the Windows user (Windows DPAPI).
* An export can hold several books with their page information and series sheets; an import keeps the reader's
  corrections.
* The Saved translations list shows sizes, sorts, and takes several rows at once.
* A new volume starts from its series' defaults.

Other

* The window can be dark, following Windows' app mode.
* Text typed through an input method (Japanese, Chinese, Korean) shows in the box while it is being composed.
* Help → "About TASlation" shows the version of the program files that run. It no longer lists the offline lines; "Copy details"
  carries the offline guard's state.
* The translation model is pinned to its publisher's revision of November 9, 2026.

## 0.1.0 - 2026-11-15

The first public version.

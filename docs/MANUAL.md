# TASlation detailed manual

日本語: [MANUAL.ja.md](MANUAL.ja.md)

This is a translation. The Japanese text, [MANUAL.ja.md](MANUAL.ja.md), is the original, and it prevails where the two differ.

Everyday use is explained in the app, under "Help > How to use...". This manual gathers the detailed explanations: the settings, the command line and so on.
It describes TASlation on Windows; on Linux and macOS (experimental), what differs is in "On Linux and macOS (experimental)".

TASlation does real-time translation: you read the book in its viewer as it is, and each page you turn there is lettered in your language over the viewer's window.
There is no account to make and no limit on the pages it translates. Nothing of your books leaves this computer: the pages are read and translated on it
(see "Checking for yourself that it works offline").

## How to use

1. Open the book in the viewer and show the page where you want to start.
2. Start TASlation from "TASlation" in the Start menu. TASlation has no window of its own on the screen: it lays its lettering over the viewer's window
   and puts two side panes on the viewer's ground beside the page (see "The side panes").
3. At every start, after the legal notice, TASlation asks at once which window is the viewer, while the models load behind it: a small dialog
   with a "Viewer" list of the windows on the screen, each named as its taskbar button is (a browser window by its tab's title and the browser's name;
   a long name is shortened in the middle). TASlation never chooses a window by itself. It carries no list of stores or viewers: the viewer you chose before
   comes first in the list and is already selected, so Enter or "OK" is enough; then come the windows whose titles look like a viewer's (without the viewer you chose before, the first of them
   is selected), then the rest. A browser window is listed by the title of the tab in front, so when the book is in a browser, bring its tab to the front first (the line under the list says so).
   When none looks like one, nothing is selected and "OK" is greyed until you choose the viewer's window in the list. "List again" lists the windows again
   (a window opened while the dialog is up comes into the list by itself too), and "Quit" ends TASlation. Nothing of any window is followed, shown or read
   before you press "OK"; then the right pane's foot says "Viewer: <title>" for as long as that window is followed. When the viewer's window is closed, the lettering and the side panes go
   and the same dialog comes again, saying so: a new window of the same viewer is selected in it, not chosen by itself. "File > Viewer..." opens the dialog
   to choose another window (its last button is then "Close"). A browser window is judged by its tab title without the browser's name. In a browser-based reader,
   the part that is the page, without the tabs, the address bar and the reader's own frame, is found automatically, and only that part is read. If that does not work, use "File > Set the reading area by hand..." once
   and drag a rectangle around the page on the picture it shows (it is remembered per window). The area you set is treated as an outer frame,
   and the page part is looked for and read inside it as well (the part found is shown with a dashed line). The rectangle is resized with its eight handles, moved by dragging inside it,
   and drawn again by dragging outside it. Enter confirms, Esc cancels, and "Clear area" goes back to finding the page automatically.
4. Read in the viewer as it is: turn the pages there, with its own keys, buttons or clicks. TASlation presses no key and sends no click to the viewer,
   turns no page by itself, and reads only the page the viewer shows. "Auto-translate" in the left pane is on from the start: each page you turn is translated, or lettered from the cache.
   "Translate" in the left pane processes the page on show by hand (when the page is in the cache, it is lettered from there); the circular arrow at the right end of its row
   translates it again without using the cache (see "Editing: correcting the page"). If you press Translate while the OCR model is still loading, for example, it runs as soon as it can.
   "Show translation" unchecked hides TASlation's lettering, so that the page shows as the viewer has it; checked again, it shows it again.

The lettering lies in a window of its own over the viewer's. In Reader mode it takes no click and no key: every click and key goes to the viewer, as without TASlation,
but for TASlation's few keys on the page while the viewer is in front (at first F2 shows or hides the translation, Shift+F2 translates the page, Ctrl+F2 opens the menu and Insert adds a text area; see "Keys").
While editing (as TASlation starts), the mouse over the viewer's window is TASlation's and the keys
stay the viewer's (those keys excepted, Ctrl+Z and Ctrl+Y, "Undo" and "Redo", while the translation is shown, and Delete while a region is selected: it drops it): turn the pages with the keys (see "Editing: correcting the page"). Each piece of the lettering belongs to the pixels
it was made from, and shows only while the viewer shows those very pixels there: when you turn the page, the old lettering goes at the first picture of the new page,
and where the viewer draws something over the page (a bar, a menu, a panel) or another window lies over it, the lettering there is left out.
A page whose translations are all in the cache is lettered as soon as the viewer shows it.
With a viewer that has drawn a blurred picture first, though, a blurred picture is left as it is, and the page is lettered from the cache as soon as the sharp picture arrives
(on a blurred picture only some of the bubbles are found, and the translations would sit off their places). While editing,
once the picture has settled (no new picture for 0.4 seconds), the page is read once more and the bubbles not in the cache are added.
While the viewer is in front, each new picture it draws is looked at (and it is looked at every 0.7 seconds besides); while another program is in front, it is not looked at
(after a move, a resize or a tab switch it is looked at once). Windows tells it which window is in front, so it does not read the contents of other windows.
With `follow = "poll"` in `taslation.toml`, it always looks every 0.7 seconds.
A picture to wait out (a loading screen, half of a spread, a faded preview) starts nothing. While the viewer shows its own bars over the page (a toolbar or a page slider,
which most viewers hide again by themselves after a moment), the page is read only once they have stayed 3.5 seconds, with their rows left out; once they have gone,
the bubbles they cut are read again.
A page that is not in the cache is read from the first new picture, without waiting for the picture to settle.
As soon as it has been read, and a look has found the picture still the same, the model is asked for its translations, and the picture is
watched while the model answers. What it translates is kept in the cache only once the picture has stayed the same for 0.8 seconds (twice the
`settle_ms` setting, the same for every viewer). If the picture changes before that (a page sliding in, a blurred picture replaced by the sharp one),
the request is stopped, what was read from the picture is dropped and the page is read again from the new picture.
A sharp picture that replaces a blurred one later than that drops what was kept from the blurred picture too: while its translation still runs,
and with a viewer that has drawn a blurred picture first, up to 2 seconds after it is done.
With `early_start = false` in `taslation.toml`, a page is read only once its picture has stayed the same for `settle_ms`, as in earlier versions.
A page turned while another is being translated shows at once as the viewer draws it, with nothing of the other page's lettering over it;
that translation is stopped only once the new picture has stayed the same for a moment (0.15 seconds; a black flash or a loading indicator stops
nothing, and back on that page, its lettering shows again), and the new page is read then. A page already translated and on show,
whose work is only to get its next showing ready, gives way at once.
The bubbles the stopped page had translated by then stay in the cache, the page marked as not finished (only when its picture had stayed the same for 0.8 seconds, as above):
back on it, they are lettered at once and only the rest is read and translated. A page stopped with "Stop" in the left pane keeps nothing.

An untranslated page fills in while you look at it. The bubbles are translated in the order the page's bubbles are read, each with the lines before it as context.
Each bubble is lettered as soon as its translation is ready.
A line goes to the translator as soon as it is read, before the rest of the page is read, so the first bubbles come sooner; once the page is read,
a bubble translated that early may be replaced (for example when the reading order turned out different): it shows without lettering for a moment and is lettered again. At the end,
names spelled differently from the series dictionary are made consistent mechanically, so a few bubbles may change. A translation that does not fit its bubble is set in smaller letters
(the model is not asked to shorten it).
The right pane (with "View > Indicators" on) says how far the page is ("This page: 3 of 7 lines"). Only when no bubble is lettered 1 second after you look at the page
does it also say "Loading the model...", "Reading the page..." or "Translating...", and that goes when the first bubble is lettered. A page that could not be translated
gets "This page could not be translated." there while that page is on show (Translate tries again), and a page with nothing to read gets "Nothing to read on this page." for 4 seconds.

### The side panes

TASlation's controls and indicators lie in two panes on the viewer's ground beside the page, at the left and right edges of the capture area, or nearer the page where that edge is far from it: a pane is never more than 300 pixels (at 100 % scaling) from the widest page shown in that window, on an ultrawide monitor too.
Where you set the capture area yourself ("Set the reading area by hand...") and it leaves room beyond its left or right edge, the pane on that side stands outside the area, never inside it.
A pane never lies over the page on show: one that would hides until there is room for it beside that page.
The panes stand still while you read: once a two-page spread has been shown, they stay where the spread put them on single pages too, however far a single page is from them. Only a page wider than any shown before in a window of that size (the first spread after a cover) moves them, once, and only as far as it must; a window of another size starts afresh.
They take their colours from that ground (light on a dark ground, dark on a light one) and their size from the scaling of the viewer's monitor, and they move with the viewer's window.

* **The left pane** holds the controls: "Translate" ("Stop" while a page is being translated), with the circular arrow at the right end of its row that translates the page on show again;
  "Auto-translate" (checked: each page you turn is translated); the target language (a click lists every language at the right side of the pane, and a click on one takes it at once; a click elsewhere, or Esc, closes the list with no change);
  "Show translation" (checked: the translation over the page; unchecked: the page as the viewer has it); "Reader mode" (checked: the mouse is the viewer's; unchecked: editing);
  then the seven groups of the menus: "File", "Edit", "Format", "View", "Review", "Tools" and "Help" (below). A click on a control never takes the keyboard from the viewer, and in Reader mode a click between the rows goes to the viewer.
* **The right pane** (while "View > Indicators" is on) is for seeing what goes on, as the left one is for doing. From its top: the lines of the setup (what is missing and how to fix it) while there are some;
  then, always, the state ("Translating this page", "Translating pages turned past", "Waiting for a page turn", "Stopped: Auto-translate is off" or "Stopped") and the pages left with the time they still take
  ("Left: 6 pages (about 3 min 10 s)", see "Pages you turn past"), each in a room that does not change with what it says, so that nothing under them moves;
  then the pages of this sitting as a column of small pictures (see "Pages you turn past"); under it what the state does not say (a fault, a notice, a suggested font missing, lines not translated yet, the pages turned too fast to be taken);
  and two plates that read as buttons, each only while it has something to open: "Worth a look: 2 lines" opens "Review > Check translations (page)..." for the page on show,
  and "New name: ..." ("New names: 3" for several) opens the dialog of the names the translations brought that the series dictionary does not have yet (see "Series dictionary..." under "Editing: correcting the page").
  A page's own line (its lines translated and the seconds they took) goes to the log only. Its foot keeps its rows in their places whatever the rest says:
  how far the page on show is, the mode ("Editing: keys turn pages" or "Reader mode"), where the translator runs (on the GPU or the processor; and the OCR, where it runs elsewhere),
  the viewer followed ("Viewer: <title>", a long title shortened in the middle), the pages of the book translated ("This book: 23 pages translated": the pages the translation cache keeps for this book and target language, from this sitting and earlier ones),
  and, where there is room, the target language with the book's name. What does not fit above the foot is left out, the oldest lines first, and the warnings, the state, the pages left and the column last.
  The right pane takes a click on its two plates only, and the pointer and the wheel over the column while it scrolls; everything else on it goes to the viewer, in Reader mode as while editing.
  With "View > Indicators" off (or "Indicators at the right of the viewer" in "View > Appearance...", `see_through_indicators`; the choice is kept for the next starts),
  the right pane is not shown, and the lines of the setup come in a small dialog of their own while there is something to say.
* **The menus**: a click on a group's row opens its menu at the right edge of the pane, level with the row; a click on an entry acts, and a click elsewhere, or Esc, closes the menu with nothing done.
  Every entry is always in its place: an entry that acts only while editing ("Reader mode" unchecked), on the regions chosen or on something copied is greyed until it can act, never hidden.
  An entry that opens a dialog gives the dialog the keys while it is open; an entry that acts at once leaves them with the viewer.
  An entry whose action has a key on the page names the key at its right ("Show translation" F2, for example; "(not available)" after it while another program holds that key, see "Keys").
  Ctrl+F2 ("Open the menu") opens the menu of the taskbar button (below) at the left pane, to go through with the keyboard. The groups hold, in this order:
  * "File": "Viewer..." (another window as the viewer, see "How to use"), "Set the reading area by hand...", "Series and Volume...", "Book settings..." (while editing), "Translation bookshelf...",
    "Copy a report", "Copy a report of the chosen regions" and "Copy a report with this region's text" (see "Reporting a problem"), and "Quit".
    While the setup has something TASlation can fix for you ("Start translator again", "Download model", "Show viewer"), those buttons come first in "File".
  * "Edit" (see "Editing: correcting the page"): "Undo", "Redo", "Copy the Japanese", "Copy the translation" and "Ask again" (the bubble last under the pointer, see "The bubble under the pointer"),
    "Copy region", "Paste region", "Drop the chosen regions", "Ignore this area on all pages of this book",
    "Add a place to translate" (checked while a text area is to be added; in Reader mode too), "Reading order" ("Finish order" while the order is being clicked), "Cancel the reading order",
    "Place in reading order...", "Skip page", "Use these areas for the series" and "Find and replace...".
  * "Format": "Set kind...", "Set text size...", "Copy format", "Paste format", "Paste format on every region of this kind..." and "Lettering settings..." (see "Settings").
  * "View": "Show translation" (the left pane's switch), "Indicators" (the right pane shown or not), "Language" (TASlation's own language, see "TASlation's language") and "Appearance..." (see "Settings").
  * "Review": "Check translations (page)..." (in Reader mode too), "Check translations (whole book)...", "Corrected translations...", "Series dictionary..." (these three while editing),
    "Check name spellings..." and "New names..." (while names the translations brought wait for the series dictionary). For the series dictionary, see "Editing: correcting the page".
  * "Tools": "System..." (see "Settings"), "Shortcut keys..." (see "Keys") and "Open settings file" (and, in a source checkout only, "Developer measuring").
  * "Help": "How to use...", "Legal notice...", "Check for updates..." and "About TASlation".

A pane needs room beside the page: one that would come near the page, or that the viewer's ground is too short for, hides rather than cover the page.
Where the room is narrower than a pane's rows ask, the pane gets narrower, down to a least: in the left pane a row's words are cut with "..." (their first two characters at least; the square button, a switch's box and a list's arrowhead stay whole),
in the right pane the lines wrap onto more lines, a row cut with "..." after its last line where it needs more (a line under the column of pages, a setup line), the viewer's title and the book's name shortened in the middle.
Resting the pointer on any row whose words are not all on show, in either pane, shows its whole words beside the pane, clear of both panes; it takes no keys, and it works in Reader mode too.
After a page with lines worth a look, the right pane's plate says how many ("Worth a look: 2 lines"), in Reader mode as while editing; a click on it opens "Review > Check translations (page)..." for that page, where each line opens the region editor. The plate is always whole.
Beside a two-page spread on a whole screen the panes show whole on 1920 x 1080 at 100 % and 125 %, on 2560 x 1440 and on 3840 x 2160; narrower on 1920 x 1080 at 150 %, on 1366 x 768 (the left one, in some languages), on 1920 x 1200 and on 2560 x 1600 at 150 %.
On 2880 x 1800 at 200 % the left one hides in some languages, and on 2560 x 1600 at 200 % both hide (in a narrow window, or beside a wide page, there may be no room either).
When the left pane has had no room for a few seconds while a page is on show, a note says once a session which key opens the menu ("Open the menu", see "Keys"; Ctrl+F2 unless you changed it); it goes by itself once the pane is back.
When the right pane has had no room for a few seconds, the lines of the setup come in a small dialog of their own, as with "View > Indicators" off, until the pane is back. Neither dialog lies over the other pane's place. The panes also hide while the viewer is minimised or hidden,
and where another window lies over them.
Once the viewer is in sight again and there is room beside the page, the panes come back within about half a second, with no page turned (a viewer brought in front with its bars over the page too). While the left pane has no room, a click on TASlation's button on the taskbar opens a menu at the pointer
with the left pane's controls ("Translate", "Auto-translate", "Translate into" (the list of the target languages), "Reader mode"), then the seven groups, each a cascade with the same entries as its row's menu
("Show translation" is in "View", "Add a place to translate" in "Edit"). The taskbar button is the way to the program at any time;
closing it there (from the button's menu, or with Alt+F4) quits TASlation as "File > Quit" does.

TASlation's dialogs open over the viewer, on the viewer's monitor. A dialog you asked for takes the keys while it is open; once it closes, the keys go back to the viewer at once.
A dialog that comes by itself while you read (a warning, a question after a change of the series dictionary, the name of a book you opened, the box about the GPU's memory) stays in sight over the viewer but leaves the keys with it: the keys keep turning the pages, and a click on the dialog gives it the keys to answer.

### The bubble under the pointer: the original, and copying the Japanese

Rest the pointer on a bubble, and after a moment (`hover_delay_ms` in the settings file, 450 milliseconds by default, 0 to 3000, 0 at once)
its lettering gives way to the original lettering in its place. The lettering comes back once the pointer leaves the bubble.
The pointer is only read: the viewer keeps the keyboard, and in Reader mode a click there goes to the viewer as ever (while editing, the bubble's box gets a stronger outline and its lettering gives way to the original in the same way; a click selects it, a double click opens the region editor).

The bubble last under the pointer is what the first three entries of "Edit" act on, each naming it by the first characters of its line
("Copy the Japanese: “おい、待てよ！ 置いてい…”", "Copy the translation: “Hey, wait! D…”" and "Ask again: “Hey, wait! D…”": twelve characters, then "…" where the line goes on).
It stays the bubble they act on after the pointer has left it, so that the pointer can go to the left pane's "Edit", until another bubble is under the pointer or the viewer shows another page;
while there is none, the three entries are greyed. They work in Reader mode as while editing; with the region editor open, they act on the region open in it.
"Ask again" asks the translator for that bubble's line alone, anew, and letters the answer (as the model's answer, not as your correction).

For a page read in this session the Japanese is in memory. A page shown from the cache has none (the cache keeps no Japanese): "Copy the Japanese" then names no characters of it,
and when you choose it, the bubble's part of the capture in memory is read again first. The Japanese read is kept in memory with the page only, never written to disk or to a log.
TASlation writes the clipboard only when you choose a Copy entry. A line of the book you copied stays on the clipboard until you copy something else, and other programs can read it there.

### Pages you turn past

While you read, TASlation goes on reading and translating the pages you have turned past.
This work runs at a lower priority than the programs you use, so that turning a page, and the page you are on, come first.
The right pane shows the pages of this sitting as a column of small pictures, each whole, one under another: the page on show at the top, then the pages still to do in the order they are worked,
then the others, the most recent first. Every page read in this sitting stays in it with its state; a page shown from the cache counts as translated.
A page's picture is made after its first bubble is lettered, so that it never holds that bubble up.
Each picture's state has a mark and a word: a ring that fills as its lines are translated with "working 3/12" (its lines translated; "finishing" once they all are and the page is being completed),
two bars with "paused" (waiting while the page on show is worked, or while the work is paused; the picture a little greyer and dimmer), a tick with "done", "!" with "not done" (it is asked for again when you open it).
The page on show's ring fills by quarters and its word has no count: the foot says its lines ("This page: 3 of 7 lines"). The page being worked has a coloured frame.
While every page fits, the pictures are as wide as the pane and their states are under them. When they do not, all the pictures first get smaller alike, down to 80 pixels high (a single page; a spread about 116 pixels wide);
where that lets one more page show, a smaller picture has its state at its right (the picture at the left) or on a strip at its foot. Where the states go depends on the pane's room and the longest word the column can show, so they do not move as the counts change.
Where the pages still do not all fit, the column scrolls: a scrollbar stands at its right, and the wheel over the column scrolls it (no page turns for that wheel: the viewer does not get it).
Drag the scrollbar's thumb, or click its track above or below the thumb to move by the column's height less a page. Scrolling takes no keys from the viewer.
While you scroll, the pages coming or going above do not move what you look at, and a turn does not take the list away; 8 seconds after you last scrolled, or at a turn 1.5 seconds or more after that, the column is back at its top.
Only the pages in view are drawn. In a pane 650 pixels high (about what a browser gives on a 1920 x 1080 screen) the page on show and two pages more are whole, the others a scroll away.
On macOS the pane takes the wheel once the system has told TASlation that the pointer is over the column, a moment after it comes there; a turn of the wheel before that still reaches the viewer.
A page turned past only briefly (taken on sight, below) has a dashed edge. The page on show is worked first; once it is done, the pages behind follow in that order, translated one at a time. With the translator on the GPU, the page after the one being translated is read meanwhile, so two pages behind can show the ring at once.

Under the state, the right pane says how many pages are still to do and, once this sitting has measured it, the time they still take: "Left: 6 pages (about 3 min 10 s)" -
the page on show while it is translated, and the pages turned past waiting or at work. The time is worked out from this sitting alone: the seconds a line has taken to translate here, the seconds a page took to read
and the lines a page had, each the middle value of the newest; on another computer, with the translator moved between the GPU and the processor, or with another book, it is measured anew.
It is given in steps of 5 seconds, and in whole minutes from 10 minutes on; it is worked out at most once a second and changes only by most of a step, so it does not jump about.
Until five lines have been timed only the pages are given ("Left: 6 pages"), no estimate rather than a wrong one; with nothing to do, "Left: none". The time holds where you turn no further: a page you turn to comes first and adds its own.
The small pictures are made from the pictures TASlation already holds of those pages, kept in memory only for the sitting (until another book, another viewer window, or the end of the program) and never saved: about 20 MB for every 100 pages.
A page translated in an earlier sitting has no picture (nothing of a page's picture is kept anywhere); it is counted only in the foot's "This book: N pages translated".
The right pane also says how many pages were turned too fast to be taken; turn back to such a page in the viewer and it is read like any other.
Back on a page done behind you, its lettering shows as soon as the viewer shows it.
A page you turn before its picture has stayed the same for 0.8 seconds is taken all the same when the viewer held it still for a twentieth of a second (a picture the turn's animation only passes through is not), unless it was on show for less than about a sixth of a second.
Such a page is worked after the others and kept aside, in memory only: nothing of it is stored or shown until you are back on it.
Then its picture is compared with the one it was taken from: the very same, its lettering shows at once; another one (a sharper picture, say), that work is thrown away and the page is read anew.
With `catch_on_sight = false` in `taslation.toml`, only the pages whose picture stayed the same for 0.8 seconds are taken, as in earlier versions.
TASlation never shows a page from its memory as a page to read, and sends nothing to the viewer.

### A single screen and the viewer's full screen

You do not need a second monitor: TASlation lies over the viewer itself.
The viewer can be a window of any size, maximised, or on its own full screen (switch it there yourself, inside the viewer; TASlation never does): the lettering and the panes follow it.
TASlation never moves or resizes the viewer's window. The panes need some of the viewer's ground beside the page ("The side panes").

Keep some of the viewer in sight while you read. Some viewers stop drawing while other windows cover them wholly, and a browser stops while an opaque window covers it completely;
the page cannot be read then (see "How the viewer is read").

### More than one monitor, and the viewer's window resized

With more than one monitor it is the same: put the viewer on any of them, move it from one to another or across two, and the lettering and the panes follow it
(the panes hide while the viewer's window moves or changes its size, and come back a moment after it stops).
TASlation's dialogs open on the monitor that holds most of the viewer; the region editor and a number plate's entry open beside their bubble, on the monitor where the bubble is. A pane that would run off the screen, or that a window lies over, hides.
TASlation's taskbar button is wherever Windows shows it (with one taskbar, on the main monitor's).

While you drag an edge or a corner of the viewer's window, the lettering and the panes hide and nothing is taken from the viewer. Once you let go, they come back at the new size: the panes a moment later, the lettering at once where the page was shown at that size before, else within a second or two.
Snapping the window to half the screen, maximising it and restoring it work the same way.
An open region editor stays where it is and goes on with its bubble at the new size; should it now lie over the bubble, it moves beside it.
When the window becomes too narrow for the panes beside the page, they get narrower, then hide, and the menus come from a click on TASlation's taskbar button ("The side panes"); make it wider and they come back.

### Starting a book: the setup and the book's name

Each page is translated when you open it (what "Auto-translate" and "Translate" do), with only the few pages just before it as context, and the pages you turn past go on being read and translated in the background ("Pages you turn past" above).

When something translating needs is missing (the translation program did not start, or the translation program, the model or the OCR models are not installed),
the right pane says what is missing and how to fix it, and checks again every 10 seconds until it is fixed (with "View > Indicators" off, a small dialog says it).
A translation program that is not installed is put in place by running `install.cmd` again; the line says so.

**The buttons of the setup's lines.** A line gets a button when it is something TASlation can fix for you; the buttons are the first entries of "File" (and the small dialog's).

| The line says | Button | Pressing it |
|---|---|---|
| The translation program did not start | Start translator again | Starts the translation program there and then, and checks the setup again |
| The translation model the target language needs is not installed | Download model | Asks whether to download it, showing its size (it asks even if you answered "Not now" before) |
| The viewer's window is minimised | Show viewer | Restores the viewer to its size (no key is pressed, and the focus does not move) |
| The viewer stays black | Show viewer | Brings the viewer's window in front of the other windows. Click the book and reload it |

When translation runs on the processor (CPU) in this session (there is no GPU the translation program can use, the settings file says `translator_device = "cpu"`, the GPU's memory is short, or the translation program could not use the graphics card),
the right pane shows once roughly how many seconds a page takes to translate. Its "Close" in "File" removes it for the rest of that session.
When the translation program could not use the graphics card because of the graphics driver, a dialog says so as well ("What runs on the GPU").

When the viewer window's title gives the book no name, a small dialog asks for the book's name on its first page.
At the start it comes as soon as the viewer is chosen and its page is seen, while the models are still loading; the page is read once they are there.
The cache and the series dictionary are saved under this name. Some viewers read in a browser have a tab title that is only the viewer's name, whatever book is open,
and with such a title it always asks (a viewer's or a browser's name is never used as the book's name).
Which part of a title is the viewer's name is learned on this computer: when you choose a second book in the same viewer, or type the book's name without the viewer's part in "File > Series and Volume...". From then on that part is left out of the book's name. For the first book the whole title may show in the "Series" field; correct the name there. A browser-based viewer whose tab shows only its own name asks for the book's name first, and your answer teaches it that the title names no book.
What is learned (the titles and program file names of the windows you chose as the viewer, and which parts of titles are a viewer's or a book's) is kept only in `~/.taslation/viewers.json` on this computer. It never goes into an exported file or a log, and it is never sent anywhere. Deleting the file only means choosing the viewer once more.
A book you have named once is recognised from its translated pages, whatever capture area you read it with, and its name is filled in. If several books look alike, the candidates are offered in the box's list,
and if it cannot tell, the name last given with the same viewer is filled in ("Last time with this viewer: ...").
Even after you resize the viewer's window, the book is recognised from its pages the next time you open it (if the two pages of a spread are both close to different pages of the same book, it is taken to be that book). Old caches are matched the way pages were cut out at the time, so they still work as they are.
Closing the dialog without a name reads nothing, and it asks again on the next page, since nothing can be kept without a name.

The pages you translate are also checked for the same character's name written more than one way in the translations ("竜司" split into "Ryuji" and "Ryūji", for example).
"Review > Check name spellings..." lists such names.
Each name is listed with its spellings and how many lines use each; choose the spelling to keep, or type one in "Other:", and press "Apply": the lines with the other spellings are changed to it.
If "Keep it in the series dictionary" is ticked (the default), it also goes into the character's rendering in the series dictionary, and later translations use that spelling.
Nothing is changed until you press "Apply". Only the name itself is changed, and only in the lines whose Japanese has that name; the rest of the line, the review flags, the notes to the reader and the positions stay as they are.
"Take back" restores both the lines and the series dictionary (while editing, "Edit > Undo" can also take back the lines alone; pressing "Take back" after that restores the series dictionary too).
The names are found by fixed rules; no model is used. Only names that carry an honorific such as "さん", "くん" or "様" in the Japanese (2 or more katakana, or 2 to 4 kanji) are considered,
and a name is listed only when the translations write it in two or more ways, each in separate lines, that look like spellings of the same name (missing a case is preferred to making a wrong suggestion).
It lists nothing for translations in languages without capital letters (Chinese, Korean, Thai and so on).
The Japanese lines are only kept in memory while TASlation is open, and are written nowhere. So it covers only the lines of the pages translated in this session (at most some 3,000 lines, the oldest going first; a page shown from the cache has no Japanese to look at).

When the model answers nothing for a while, TASlation asks it again, and the right pane says so.
While TASlation is open, the screen does not switch off and the computer does not sleep (because the viewer stops redrawing when the screen switches off).
It cannot prevent closing the lid, putting the computer to sleep by hand, or locking it. Quitting TASlation puts this back as it was.

The translations an earlier version saved by reading a whole book first stay in the cache, and show as any page translated before.

### How the viewer is read

The viewer's screen is taken with Windows.Graphics.Capture. A window can be read even behind other windows; the picture taken is only the latest one,
in memory, and is not saved to disk. Where this is not available, it switches to PrintWindow automatically (`taslation doctor`
shows which one is in use). Drawing stops when the display switches off, so the display is kept on while TASlation is open.

TASlation reads the viewer's window at the size it has; it never moves or resizes it, and it presses no key. The larger the viewer's window, the better it is read.
Versions up to 1.0.1 enlarged a viewer's window that was smaller than the monitor's work area. A window such a version left enlarged (it ended without closing)
is put back at the next start, if it still has the size it was given (kept in `ui.json` in the state folder).

Some viewers stop drawing while they are hidden. When you choose the viewer and it is completely hidden by other windows,
TASlation asks it to redraw without pressing any key (the same request Windows makes when another window is moved away), checks whether it draws while still hidden,
and records that per viewer in `profiles.json`; when nothing comes, it brings the viewer to the front for a moment to look (with no key press and no change of focus)
and puts it back in its place in the order at once. The same look is taken once when the viewer's picture has stayed blank for 3 seconds (`page_turn_wait_ms`) while other windows lie over it.
A viewer that draws nothing while it is covered is said so in the right pane: keep some of it in sight. A viewer that is even partly visible goes on drawing.
Browsers follow a published rule: they stop drawing only when they are completely covered by an opaque window. So browsers are not checked.

### When the viewer stays black

A viewer read in a browser can get stuck on its loading screen, or stay black. When the capture area stays black, TASlation does the following. It never presses a key.

1. **Wait**: loading may just be slow, so it waits for `black_wait_s` (30 seconds by default). After about 8 seconds it says the viewer is "still loading".
   Meanwhile it only checks in memory, about once a second, whether a new frame has arrived (when capturing with PrintWindow, it captures once every 2 seconds).
2. **Tell you**: if it is still black, it tells you, once, in the right pane, to reload the book in its own window: click the book, then press that window's reload key
   (F5 in a browser). "Show viewer" in "File" brings the viewer's window in front of the other windows.

TASlation goes on waiting, and when a page appears, it continues from the page shown at that moment. It never translates or caches a black screen. A page that really is all black cannot be told from a stalled loading screen, so it is treated the same way.

### The book's name: series and volume

A book's name is given in two fields, "Series" and "Volume" (in "File > Series and Volume...", in the dialog at the start of a book, and in the colophon's offer).
The translations, the information attached to pages and the series dictionary are saved under the one name these two make. As they are joined in only one way,
"3巻", "３" and "第三巻" no longer make three books that differ only in how the volume was written.

* Series: the name the volumes share. An edition such as "完全版" belongs here too. The series dictionary is saved under this name.
* Volume: a number (half-width digits, no leading zeros; a decimal such as 10.5 is allowed). Full-width digits, circled numbers such as ① or ❸ and kanji numerals from 一 to 九百九十九 can be typed as well,
  and "第3巻", "3巻", "Vol. 3", "#3" and "(3)" all become 3 (when you leave the field, it shows the way the volume is saved).
  The only volumes that are not numbers are 上, 中, 下, 前編 and 後編 (上巻, 前篇 and the like count as the same). Anything else is refused, with the reason shown.
  For a book of one volume, leave it empty.
* The name is "series volume" (one half-width space), or the series alone when there is no volume. Full-width letters and digits become half-width, and runs of spaces become one.

A name that arrives as one string, such as a viewer window's title or the name of an older cache, is split into the two fields by finding the volume at its end (written as above,
or before an imprint such as "(見本コミックス)"). A title that ends in a digit with no separator ("Some Title13" and the like), a four-digit number with no volume mark
(a year, for example) and brackets with no volume before them stay part of the title. If the split is wrong, correct the fields. A split you corrected
(for example "Gate 51" as the series with no volume) is remembered in `~/.taslation/ui.json` on this computer, and that name is treated that way from then on.

Translations saved before this version under a spelling such as "Some Title 3巻" are found as they are when the fields say "Some Title" and "3", and are read and written under their old name
(the same series and the same volume make the same book). Nothing is renamed by itself. For such a book, once each time TASlation starts,
it offers to rename the book to the one spelling. "Rename" moves the translations, the information attached to pages and the series dictionary, as the colophon's rename does (next section;
if the series dictionaries disagree, the table to answer comes first). With "Not now" the old name stays, and everything works as before.
Whether the book was in Reader mode carries over after the rename. A series dictionary that an earlier version kept under a whole name with a kanji volume
("第一巻" and the like) as its series is found and used too, and moves along when the book is renamed.

On the command line, `--series` and `--volume` name the book the same way. A name given with `--book` is split as one string by the same rules
and put in the one spelling (if translations were saved under an older spelling, they are read and written under that name).

### The colophon and renaming the book

Near the end of a volume, TASlation reads the colophon (title, volume, author, publisher, ISBN), saves it in the cache's header,
and offers the colophon's title as the book's name, once per book. The offer shows the name in its "Series" and "Volume" fields, so you can correct it. Choose "Use" or "Keep".

When there are files under the book's current name (the name you typed first, or an old cache saved under the viewer's name), "Use" renames the book.
The translations in every language and the information attached to pages, and the series dictionary too if the new name belongs to another series, are moved to the new name,
and the right pane says under the column of pages what was moved and how much.

If that series already has a series dictionary (when you renamed an earlier volume to its full title, for example), this book's series dictionary is merged into it.
What is added is taken in as it is. Where the two disagree (a term's rendering, a character's first-person pronoun, a policy in the style guide and so on),
the series' value and this book's value are shown side by side, one item at a time, before anything is moved,
and you choose "Keep the series'" or "Take this book's" (you can also choose for all at once). "Rename" renames the book following those answers;
with "Cancel" the name stays as it is, and the colophon's title is offered again next time. This table appears only while editing. In Reader mode it does not ask, and merges keeping the series' value in every row.
If there is nothing to answer, it merges at once and shows how many entries were added, how many were taken from this book, and how many were kept as the series had them.

The series' defaults (see "Book settings...") follow too when the new name belongs to another series. If the new series has none yet, the old series' defaults are moved to it,
or copied when other volumes are still kept under the old series, so that those keep theirs. If the new series already has defaults of its own, they stay as they are, and so do the old series'.
A book that was following its series keeps the values that were in force for it: if the new series' defaults (or none, for a name without a volume) would give it others,
the values it took from the old series become its own, and it no longer follows a series.

Nothing else is overwritten. If translations or page information under the new name already exist, nothing is moved,
and the files in the way are shown.

### TASlation's language

At the first start, it asks which country you are in and TASlation's language (see "The notice at start"), and remembers them in `~/.taslation/notice.json` and
`~/.taslation/ui.json`. The language can be changed at any time in "View > Language",
and the country with "Help > Legal notice...". They can also be set with `--ui-language ja` or with
`ui_language` in the settings file.

There are 17 built-in languages: English, 日本語, Español, Português (Brasil), Français, Deutsch,
Italiano, Nederlands, Polski, Русский, Türkçe, Bahasa Indonesia, Tiếng Việt, 简体中文,
繁體中文, 한국어, ไทย. This is the language of the panes, the menus, the dialogs and the messages, not of the translations.
Translations can be into any of the 20 languages of the left pane's language row.
"Help > About TASlation" shows the version, the licence,
the folder where the cache, series dictionaries and settings are kept, and where the README and docs/THIRD_PARTY.md are.

### Editing: correcting the page

TASlation starts editing. "Reader mode" in the left pane (checked: you only read) switches editing off, and unchecked again, on. It stays as you left it for each book (a book you have not chosen for
starts editing, or in Reader mode with "Start in Reader mode" in "View > Appearance...", `--role reader` or `role = "reader"` in the settings file); until the book's choice is known,
a moment after its name is, the lettering takes no clicks and shows no boxes. While editing, every region of the page on show
is outlined over the viewer in its colour, with its number in the reading order on a small plate of that colour (green: translated, orange: not translated, blue: a region you marked yourself,
red: translated but flagged for review). A translated region whose lettering is not on the screen at the moment (the picture on show is not quite the page that was read,
for example) is outlined with a dashed line in its colour. A region is outlined once it has been read: while a page is being read nothing is outlined, and on a page drawn from the cache the regions the cache holds no translation for are outlined after the page has been read again (orange, or not at all when they are no text). The right pane's foot says "Editing: keys turn pages" or "Reader mode".

* **The viewer takes the keys only**: while editing, the mouse over the viewer's window is TASlation's, and the keys stay the viewer's (TASlation's keys on the page excepted, "Keys": Insert, "Adding a text area", and Delete while a region is selected, "The mouse on the boxes", below).
  Turn the pages with the keys; to use the mouse in the viewer (its buttons, its page slider, the wheel), check "Reader mode". The wheel reaches nothing while editing,
  and the viewer's bars do not come up under the pointer (bars already up go when the viewer hides them by itself). While a dialog of TASlation's (the region editor among them) is open, the keys are the dialog's.
* **Adding a text area** works while editing and in Reader mode: choose "Edit > Add a place to translate" (it shows checked), or press Insert while the viewer is in front,
  and drag a rectangle around text that was not detected. It is read, translated and added to the page (later readings use it too), and the page goes back to
  reading as before. Until the rectangle is drawn, the whole page takes the mouse; a click without a drag, a right click, Insert again or "Edit > Add a place to translate" again gives it up.
  A text area can be added once the page on show is translated, with "Show translation" on and the book named (the right pane says what is missing, under the column of pages).
  While editing, a rectangle dragged on the page's empty ground adds a text area in the same way.
  TASlation takes Insert only while the viewer is the window in front: not while another program or a dialog of TASlation's is, nor while the viewer
  is minimised. Only Insert alone is taken (Shift+Insert and Ctrl+Insert stay the viewer's). "Tools > Shortcut keys..." gives the action another key, or none with "No key", and the key then stays the viewer's ("Keys").
  A settings file where an earlier version's "View > Appearance..." turned the key off (`add_area_key = false`) keeps it the viewer's whatever key the action has, as before; "Tools > Shortcut keys..." then shows "(off in the settings file)" after the key.
  Where another program holds the key already, it does nothing, the menu shows "(not available)" after it, and "Edit > Add a place to translate" still works (the log says so once).
  TASlation takes Delete in the same way, only while a region is selected ("The mouse on the boxes", below), F2, Shift+F2 and Ctrl+F2, and Ctrl+Z and Ctrl+Y only while editing with the translation shown ("Keys").

* **The mouse on the boxes**: a click on a box selects it: it gets a stronger outline with its corner handles. A double click opens the region editor beside it.
  Like shapes in office software, a region is moved by dragging and resized with its corner handles (a corner of any box resizes it),
  and it is read again only when the new frame covers a larger area (a right click during a drag gives the drag up). Shift+click adds a box to the selected regions,
  or takes it out; dragging one of the selected regions moves them all together (the whole group stops when one of them reaches the edge of the page).
  Delete drops the selected regions ("Undo" brings them back). TASlation takes Delete only while a region is selected and the viewer is the window in front,
  and lets it go as soon as nothing is selected: at all other times Delete is the viewer's (with the region editor open, the editor's).
  The box under the pointer gets a stronger outline, and "Edit" names it in its first three entries; after the same delay as in Reader mode its lettering gives way to the original
  (not while you drag it, nor for the region open in the editor). A click on the empty ground clears the selection.
* **The number plates**: a click on a box's number opens a small field over it to type the region's place in the reading order (1 to the number of regions on show).
  Enter takes it: the regions are numbered anew, and the lines whose earlier lines changed (from the first place that changed on) are translated again, your own corrections kept;
  "Undo" takes the new order and those translations back in one step. Esc, or a click anywhere else, gives it up. A drag from the number moves the box.
  On a spread, a region stays on its own page: a place that belongs to the facing page puts it first or last on its own page, whichever is nearer
  (the order is kept page by page, so the next reading keeps it).
  A region added later to a page whose order you set by hand takes its place by its position, the others keeping the order you gave.
  "Edit > Reading order" (click the regions in order) and "Edit > Place in reading order..." work the same way: the lines whose earlier lines changed are translated again,
  and "Undo" takes it all back in one step.
* **The menus** hold the editing (every entry is listed in "The side panes"): "Edit" has "Undo" and "Redo", the tools for the page and the chosen regions ("Copy region", "Paste region",
  "Drop the chosen regions", "Ignore this area on all pages of this book", "Add a place to translate", "Reading order", "Place in reading order...", "Skip page",
  "Use these areas for the series") and "Find and replace..."; "Format" has, for the chosen regions, "Set kind...", "Set text size...", "Copy format", "Paste format" and
  "Paste format on every region of this kind..."; "Review" has "Check translations (page)...", "Check translations (whole book)...", "Corrected translations..." and "Series dictionary..."; "File" has "Book settings...".
  An entry that ends in "..." opens a dialog of its own. The entries that need editing, or regions chosen, are greyed until then. A click on a box chooses that region.

* **Copying and pasting formatting**: as with a word processor's format painter, "Copy format" remembers the formatting of the chosen region (font, size, bold and italic,
  alignment, line and letter spacing, slant, text direction, text colour and outline, erase and effects), and "Paste format" gives it to the regions chosen then
  ("Undo" takes it back in one step). The kind (speech, thought, shout and so on) is premise information the model is told when it translates, so it is not copied with the formatting.
  "Paste format on every region of this kind..." applies the copied formatting to every region of this book of the same kind as the chosen region
  (it shows how many and asks first; the kinds are held by the book's premises, so it also applies to regions on pages not shown yet;
  when the kind is "(not set)", the regions of translated pages are the ones covered). Whatever page is shown, one "Undo" takes back the whole of it.
  "Copy region" remembers the chosen region itself (frame and formatting), and "Paste region" on another page with the same layout
  adds a region at the same place, then reads and translates it (it does not add one where there already is a region, or when the page's size differs).

* **Regions**: every text region has a box with its number (a region of your own is added with "Edit > Add a place to translate": "Adding a text area", above).
  On the drawing, only the lettering inside a region is erased and the drawing under it filled in (by the inpainting model where it runs, otherwise from the drawing around the strokes);
  in a bubble or on a flat box, the rectangle is wiped on its paper, and the outline and the drawing beyond it stay.
  Light lettering on a dark ground (white letters in a thin dark outline, set on black) that the drawing crosses under it is lettering on the drawing too: the drawing is drawn again there.
  Where no model runs, or the page's time for it is up, it is painted in the dark ground's own colour, measured right beside the letters, so that no grey patch is left; the part of the drawing that crossed under the lettering is painted over with it.
  Large hand lettering that fills a round closed bubble (a cry in brush strokes twice the book's usual size or more, which the usual detection takes for a drawing) is a line of that bubble: it is erased with the bubble's paper colour, and its translation is set upright across the bubble, at most about the original's size,
  in the series dictionary's lettering for handwriting, or in a shout's heavier lettering where the series dictionary has none.
  On a page in colour (a cover, a contents or title page in colour, a colour page in a black-and-white book: an eighth of the page or more in colour, the tint of cream or sepia paper taken out first), lettering on the picture is not erased, large or small, read surely or not. The picture stays as it is, and the translation is set on a small backing (light or dark as the picture under it is, the picture showing through a little)
  on free ground next to the lettering: below it, else above it, for lettering set across, beside it for a column, never over another region or another backing (the ground beside a line belongs to that line, so each entry of a list keeps its backing on its own line).
  It is set at three quarters of the dialogue's size (the book's usual character size, or 24 pixels at the page's scale where that is larger), smaller down to the review size (`readable_font_size`) where that finds no ground, and where none does, inside the lettering's box at its foot or its top, whichever covers less of the lettering.
  Bubbles and boxes closed round their lettering, and lettering on a flat colour, are erased and lettered in place as on any page.
  On other pages, large lettering on a picture in colour (a cover's title: two and a half times the dialogue's size or more) is not erased either, and its backing goes
  inside the lettering's box, at its foot or its top, whichever covers less of the lettering, or just past the box's edge where both would cover much of it. It is set at most at three quarters of the book's usual character size, and never under the review size.
  Lettering on the drawing whose erase left most of its strokes as they were (on a page in colour, told by their colour off the picture round them), or whose inpainting the page's time budget refused (the quick fill used in its place smears the drawing), is put back as it was, and its translation goes on such a backing too: a translation is never set over the strokes it translates.
  A slant is set in the region editor ("Slant"); a slanted region keeps its slant when it is moved or resized.
  "Drop the chosen regions" removes them, and a removed region is remembered as "not text" on that page, so a false detection never comes back.
* **Areas ignored on every page**: for things that appear at the same place on every page and that you do not want translated, such as watermarks, page numbers or a band printed on every page, choose the region and
  then "Ignore this area on all pages of this book": that place (the region's frame, slightly widened) is then ignored on every page of the book.
  When you remove a region at the same place as one you removed on another page, the same is asked after the removal is saved (a place you answered "Only this page" for
  is not asked about again until TASlation closes; removing a region you added yourself does not ask). A detection that falls almost entirely (70% or more of its area) inside such an area
  is treated as not found, and left as drawn. Regions you added yourself stay, even inside the area.
  An area set on a page of a spread applies to the pages on that side (right or left) and to pages shown one at a time; an area set on a page shown one at a time applies to every
  page; neither applies to pages of a very different shape (a spread made into a single image and the like). Adding one can be taken back with one "Undo",
  whatever page is shown. The translations inside the area stay in the cache, so taking it back brings them back as they were. All that is saved is the area's four numbers,
  the side of the spread and the page's aspect ratio.
* **Editing a region**: a double click on its box opens the region editor beside it (a click selects the box). The formatting fields are folded into the "Formatting" button when the region has no formatting of its own. You can change the **speaker** (chosen from the series dictionary's names, or "A woman", "A man" or "Genderless" for someone the line does not name: "A woman" and "A man" go to the model as who says the line, "Genderless" does not; whether this changes a translation was not measured, and it can matter in languages whose words change with the speaker's sex. In French and Russian a speaker with a name is written before the line as in a script, "Name：", and the name is taken off the answer again; measured, the speaker's own gender came out wrong less often), the **kind** (Speech,
  Thought, Shout, Narration, Sound effect, Handwritten, Erase only), how its original lettering is taken off (the **Erase** row, with the line under it that says how it was: "Lettering drawn on the picture", below), whether the **sentence continues in the next bubble**, the **hint for the model** (a pun, who is addressed),
  and the translation. Enter starts a new line (the lettering keeps that line break too), and Ctrl+Enter saves.
  A line that came from an imported file says so under the header: the translators the file names and the date it was imported, or "From an imported file, changed here" once you have changed it.
  The **subject** (I, We, You (familiar), You (polite), He, She or They; "(not set)" by default) is for a line whose Japanese leaves out who does what it says and whose translation got the person wrong
  (a question put to someone translated as one about "she"): choose it and press "Ask again", and the model is asked for the line with that subject written before it in Japanese
  (私は, 私たちは, 君は, あなたは, 彼は, 彼女は or 彼らは). On the sample pages this put right each such line tried, where telling the model who speaks to whom changed nothing
  (docs/OFFLINE_VERIFICATION.md). "Save" keeps it with the region, and the line is asked with it whenever it is translated again; the Japanese shown, the earlier lines
  the model is given and the other lines stay as read. Nothing is chosen for you, the page does not show it, and "Undo" takes it back.
  For a line said to the person spoken to, choose "You (familiar)" when the speaker is close to them (a friend, family, a child) and "You (polite)" otherwise:
  into a language with a familiar and a polite "you" (French tu and vous, Russian ты and вы), the translation then takes that one more often (docs/OFFLINE_VERIFICATION.md).
  A region given "You" before this version keeps it as "You (polite)", asked as before.
  **Compare**, beside the subject's list, has the model translate the line once with each subject (all seven) and lists the translations under it, the subjects that gave the same translation on one row
  (into English, "You (familiar)" and "You (polite)" mostly give the same one). Click the row that fits the picture: its translation goes into the box as an answer to "Ask again" does,
  and the subject becomes the row's. Nothing is kept until "Save". Changing "Read as:" takes the rows away, and pressing "Compare" again asks again.
  Measured on the sample pages, for 14 of 17 lines whose person came out wrong, a translation with the right person and a sound meaning was among the answers
  asked with three subjects (私は, 君は, 彼は) (docs/OFFLINE_VERIFICATION.md).
  A **sound effect** is lettered at the slant the drawing gives it, as large as it fits, in the series dictionary's lettering for sound effects.
  Where its erase left most of its strokes, and on a page in colour wherever it is drawn on the picture, the original is kept and the translation goes on a backing beside it ("Regions" above).
  TASlation finds the sound words lettered on the drawing itself (from its own list of Japanese sound words): "(not set)" keeps what it found, and another kind turns it off.
  A rectangle you drew with no kind set is translated as a sound effect too when its text is a sound word of that list; such a rectangle is always lettered, sound word or not.
  Into English, a sound word PLaMo gets wrong is given TASlation's own rendering of it ("Ba-dump" for ドキッ), unless the series dictionary has one.
  Into the other languages PLaMo translates into, a sound word is given the word of that language's table (machine-made, with no native review; a wrong word can be corrected in `taslation/soundword_tables/<code>.txt`, whose first lines say how). Brazilian Portuguese and Turkish get none.
  PLaMo 3 Translate (the model of every target language but Brazilian Portuguese and Turkish, see "Choosing the model") follows a hint only sometimes (about half the time in a test), and the editor says so under it:
  it works best for how a name or a term is read and for who or how many are meant; names and terms that must always come out the same belong in the series dictionary. Qwen3.5 4B and a model of your own are given the hint with the bubble.
  A hint can change the wording of its own line even where it does not need to, but it never reaches another line: the request that translates a bubble together with the next one as one sentence carries no hint, and "Ask again" asks the bubble alone, with its hint.
  With the kind set to "Erase only", the region's original lettering is only erased, and nothing is lettered there (as soon as you choose it, the lettering over the viewer shows it erased).
  It is not sent for translation, and it is counted neither as flagged for review nor as untranslated. The earlier translation stays in the cache, so setting the kind back letters it again.
  The change can be taken back with "Undo".
  Where the original letters part of the bubble larger than the rest and that part was found in the translation ("Format > Lettering settings...", `size_emphasis`), those words show larger in the translation's box.
  They follow your typing; an edit that touches them letters the bubble at one size again. "Set larger" and "One size" on the formatting bar set and clear them.
  "Ask again" looks for the part in the new answer too.
  At the top of the editor, the region as it originally looks is shown, cut out of the captured screen, and to its left the region as TASlation draws it, erased and lettered
  (for a wide region, the two are one above the other, the one TASlation draws on top).
  The one TASlation draws follows what you change in the editor a moment later (both are images in memory only, saved nowhere); "Show original", held down,
  shows the viewer's original in place of the region's lettering.
  A page shown from the cache has no Japanese (the cache keeps only translations), so "Read the Japanese" reads it again there and then;
  "Read as:" then appears, and "Ask again" can be used too (if you press "Ask again" without having read it, it reads first).
  Where the Japanese was misread, correct it in the "Read as:" field: "Ask again" translates your reading, and so does everything that reads that bubble again in this session
  (translating again, reading it again from the cache, moving it). Where nothing was read, the field appears after a reading, to type the Japanese in.
  Your reading stays in memory only and is never saved; "Save" keeps only the translation, and "Undo" takes back the translation, not the reading.
  "Previous (Alt+↑)" and "Next (Alt+↓)" move to editing the region before or after in reading order. If you changed something, it is saved before moving, as "Save" does
  ("Undo" takes it back as one change); if you changed nothing, nothing is written.
  If you try to close it with Esc or the editor's close button with changes made, it asks whether to discard them ("Keep editing" is the default).
  The "Cancel" button closes without asking.
* **Formatting bar**: the formatting bar above the translation works like a word processor's text box.
  It has "Bold" and "Italic" ("Auto" goes back to what the series dictionary sets for the kind), **Font** (the fonts installed on this computer;
  a computer without that font uses the automatically chosen font; at the top of the list come the fonts you starred with the ☆ beside them, then the fonts used recently
  (the last 10); pressing ★ again removes the star; you can also move to it with Tab and press it with Space; only the font's family name is remembered,
  saved in this computer's ui.json), **Size** ("Auto" is the largest size that fits; a fixed size is not shrunk,
  and text that does not fit is cut off at the bubble's edge, which is shown), "Condense to fit" (automatic under 14 points),
  "Set larger" (the words selected in the translation are lettered larger than the rest, as many times larger as the original's larger part where it was measured, else 1.5 times; the box shows them larger) and "One size" (the whole translation at one size),
  align left, centre and right, and align top, middle and bottom, **Line spacing**, **Letter spacing**, **Slant** (the angle, anticlockwise; "Auto" keeps the original lettering's slant), **Text direction** (as in a Word text box: Auto (across; in a tall, narrow bubble where across would come out small, the line turned as Rotate all text 90° turns it, as "Fitting lettering into bubbles" in "Format > Lettering settings..." says), Horizontal, Rotate all text 90° (reads from the top down, the direction of an English book's spine), Rotate all text 270° (reads from the bottom up), and Stacked (vertical writing: the letters are stacked downward, and the columns run from right to left; the long-vowel mark "ー", dashes, "…" and brackets take their vertical forms, small kana and punctuation sit in their vertical positions, and Latin letters are stacked upright one at a time; horizontal-in-vertical (tate-chū-yoko) and ruby are not supported); combined with a slant, the text in the chosen direction is slanted together with its frame), **Text colour** and **Outline colour** (Auto, Black, White, Custom...; with Custom, you choose any colour in Windows' colour dialog, and clicking the colour swatch beside it lets you choose again; nothing is asked of the network), **Outline** (Auto, With outline, No outline), "Effects" ("Lettering drawn on the picture", below), and "Reset formatting" (the lettering back to automatic; the erase stays as it is). "Auto" for the colours and the outline follows the colour and outline the series dictionary set for that kind; if it set none, the text is black or white to suit the background, the outline is drawn only on art and screentone, and the outline colour is the opposite of the text's. Colours and outlines do not change the text's size or line breaks. "Copy format" (Ctrl+Shift+C) remembers the bar's formatting and the erase, and "Paste format" (Ctrl+Shift+V) puts it into the bar of another region's editor (confirmed with "Save").
  After a change, the lettering over the viewer follows a moment later. The formatting is saved with the book's page information.
  A fixed size and the letter spacing are saved with the height of the page they were set on, and when the viewer shows the page larger or smaller, they are lettered larger or smaller with it
  (so are a size set with "Format > Set text size..." and a pasted format). A size fixed in an earlier version is lettered at the size it had,
  and is taken as set at the page's height when the region's formatting is next saved.
* **Lettering drawn on the picture**: for lettering drawn into the art, such as a sound effect or a sign, open its region in the region editor: "Erase" is on its first screen, under "Subject", and "Effects" on the formatting bar (unfold "Formatting"). Both work on any region.
  "Erase" is how the original lettering is taken off: "Automatic" (as TASlation judges: "Regions" above), "Fill with a colour" (painted over in one colour, chosen in the colour box beside it from Auto, Black, White and Custom...;
  "Auto" is the colour right round the lettering), "Redraw the picture" (the drawing is drawn again where the lettering was: by the inpainting model where it runs, otherwise from the drawing around it)
  or "Leave as drawn" (the original stays, and the translation goes on a backing beside it). Any choice but "Automatic" goes before what TASlation would judge (keeping lettering on the picture of a page in colour,
  putting back lettering whose erase left most of its strokes, and so on).
  The line under the row, always there, says how the lettering was taken off: with "Automatic", the way TASlation went ("Erased by: filling with the ground's colour", "redrawing the picture", "redrawing the picture (in progress)" while the redraw is still to come after the page is shown, "the ground's pattern", "lettering kept (translation on a plate beside it)", or "the translation file's erase" for a line an imported file gave its erase); with a choice of your own, that choice ("your choice").
  It is said again each time a change shows on the page, and for a page from the cache as for a page read now (the cache keeps no pictures: the page is erased anew whenever it is shown). "Not known until it is erased again" is said only of a region that was not erased yet.
  "Wider" and "Narrower" widen or narrow what "Fill with a colour" and "Redraw the picture" take off, by 2 % of the region's height a click (20 % at most; never less than the letters themselves).
  "Erase again" drops what was kept of the region's erase and erases it afresh from the page as it is now (not with "Leave as drawn").
  A region set to "Redraw the picture", and a region you drew, resized or moved, are drawn again at the page's own resolution (on a page read along, a large part is drawn again from a smaller copy and scaled back).
  Where the GPU has no room for a part that large, it is drawn again on the CPU, which takes longer (on an 8-thread CPU about 13 seconds for 1400 x 1400 pixels, 41 seconds for 3000 x 2000): in the editor at once, and on a page you read along after the page is shown, while you read (until then the page shows the part drawn from a smaller copy; a page turn pauses it, and it goes on when the page is shown again in the same session; a region the layout model found that is set to "Redraw the picture" is still drawn again before the page is shown). On a computer without a GPU too, it is drawn again as you make the change, not after the page. While you wait, the bar at the foot of the editor runs.
  "Effects" is how the new lettering looks: "None", or one of 11 presets: "White outline", "Hollow" (white letters in a dark outline), "Double outline", "Screentone", "Shadow", "Slanted", "Arch", "Bulge", "Brush", "Tremble" and "Cracked".
  "Adjust..." unfolds the adjustments below it: "Rims" (up to three, outermost first, each with a colour and a width; a width of 0 is none), "Shadow" (checked, a copy of the letters behind them, moved right (→) and down (↓) by the numbers beside it, in the colour beside them; "Depth" fills the space between the letters and their shadow, as if the letters stood out of the page),
  "Fill" (Solid, Gradient, Screentone, Ruled lines, Hatching; with Gradient, the two colour boxes beside it choose its first and last colour, down the letters), "Arc" (the word bent through that many degrees; below 0 it sags), "Wave" (the word waved up and down), "Bulge" (its middle swollen, in %; below 0 it is pinched),
  "Skew" (the letters leant by that many degrees), "Letter width" (the letters made wider or narrower, in %), "Size ramp" (the last letter's size against the first's, in %), and the three treatments of the letters' strokes, "Dry brush", "Tremble" (a trembling, jagged edge) and "Cracks", each as strong as its %.
  A rim's width, the shadow's offset and the wave's height are in hundredths of the letters' size.
  The lettering is fitted to its region as the effects draw it: the rims, the shadow and the rest stay inside the region, and the spaces between the words stay open. Where the letters are small, the effects are drawn in a lighter form that stays legible (a screentone as its grey, hollow letters dark), and the dry brush, the tremble and the cracks in coarser marks, so that they show on letters as small as speech.
  At the end of Adjust..., "Letter:" moves one letter alone. ◀ and ▶ choose the letter (its number, the count and the letter are shown between them); the arrows move it, ↺ and ↻ turn it, − and + make it smaller or larger.
  Hold Shift to take five steps at once. "Reset this letter" sets the chosen letter back; "Reset all letters" sets every letter back.
  The letters are counted on the text in the translation's box, without spaces; if you change the text, a letter that is no longer there loses its adjustment, and the others keep theirs.
  Once adjusted, the list shows "Custom", and what was not adjusted stays as the preset had it. "Another variation" draws the same effects with other random marks (only where Dry brush, Tremble or Cracks is set).
  A translation on a backing gets no effects.
  As with the rest of the formatting, a change shows in the lettering over the viewer a moment later; "Save" keeps it and "Cancel" drops it, and after a Save, "Edit > Undo" takes it back.
  "Copy format" and "Paste format" carry it, and the erase, to other regions; "Reset formatting" sets the effects back to automatic and leaves the erase as it is.
* **Into the series dictionary**: when your edit replaces a name or term that the series dictionary renders differently, it asks whether to make yours the series dictionary's rendering,
  and replaces it on the pages already translated as well (replacing the translations is one change that "Undo" takes back; the series dictionary's rendering does not go back).
* "Reading order": when the order decided automatically is wrong, choose "Reading order" and click the boxes in reading order, then choose "Edit > Finish order"
  ("Cancel the reading order" leaves the order as it was). Split sentences, and who answers whom, are decided by this order.
  To correct the place of a single region, choose that region and, with "Place in reading order...",
  enter which place it should have (with several chosen, they are put at that place in their present order; the order of the other regions
  does not change; on a spread each stays on its own page, as with the number plates; "Undo" takes it back).
  Either way, the lines whose earlier lines changed are translated again, as after a place typed on a number plate.
  "Skip page" marks a page with nothing to translate, such as an advertisement or the viewer's own panel, and the circular arrow (not using the cache) translates the page again with the current premises.
  The translations you corrected yourself (in the editor, or with Find and replace) stay as they are and are not sent to the model;
  tick "Replace the lines I corrected too" in its question to have them translated again as well.
* "Corrected translations..." lists the translations you corrected yourself in this book, page by page, from the saved translations alone.
  Selecting one says which page it is on; nothing is sent to the viewer, so you turn to that page yourself.
  The model's answer to "Ask again", saved as it came, is not your correction; a spelling made consistent by the series dictionary or the name check leaves a line as it was.
* "Check translations (whole book)..." lists every line of this book worth a look, page by page, from the saved translations alone: the lines flagged for review as they were translated
  (the reasons are those of "Check translations (page)...", as `taslation review` lists them) and those with a note to the reader. For the page on show it also lists what the checks of its lettering found
  (those are worked out as a page is lettered and are not saved, so other pages show only their flags). "Show:" narrows the list to one reason, and a click on the
  "Page" or "Why" heading sorts it. Selecting a line says which page it is on; nothing is sent to the viewer, so you turn to that page yourself and edit it there with "Check translations (page)...".
  The list follows each translated page and each change.
* "Check translations (page)..." lists the regions on that page worth a look (flagged for review, untranslated, or with a note to the reader).
  It also lists the regions whose automatic lettering could not be set well: letters touching the bubble's edge, the text
  off the bubble's centre (as when one translation for two joined bubbles is set in one of them), a word split with a
  hyphen, a short word alone on a line, a line much narrower than those round it, or letters hard to see on their ground.
  "Ask again" in the editor has the model translate that bubble again, with the lines before it as context (alternatives are listed only by subject, with "Compare").
  For a line read in this session it is asked with the same lines of the earlier pages and of its page as when it was read; on a page shown from the cache of another session and the like, with its page's earlier lines alone;
  in its answer too, names and terms spelled differently from the series dictionary are made consistent mechanically.
  A translation reused from an earlier identical line says so in the editor ("Reusing short lines"); "Ask again" gives a fresh one.
  Translations that contain a word the dictionary does not know can be flagged as well, with the spellcheck setting (`spellcheck = true` in the settings file; off by default).
  Its word lists are an optional extra that TASlation does not install: the Python package `pyspellchecker` (MIT licence; word lists for English, Spanish, French, Portuguese, German, Italian, Russian and Dutch, kept on disk),
  and the check runs only where it has been added to TASlation's Python. The series dictionary's names and renderings are exempt.
  When the setting is on but the word lists are not installed, the editor says so once, the first time you open it, with where to turn the setting off
  ("Tools > Open settings file"). Nothing is fetched from the network.
* "Undo" takes back the changes to the page on show, newest first (edits of translations and notes; moving, resizing, adding and removing regions (a change made to several regions at once
  counts as one); saved formatting; setting kinds and text sizes;
  "Skip page"; setting the reading order; translating the page again),
  and "Redo" applies them again. Changes on other pages can be taken back when that page is shown again.
  On the page, Ctrl+Z and Ctrl+Y do the same while the viewer is in front, as long as you edit with the translation shown; in Reader mode, or with the translation hidden, they are the viewer's ("Keys").
  Taking back a translation of the page again brings back the page's earlier translations. One that ended without translating anything (a stop, for example) is not something to take back.
* "Find and replace..." searches and replaces across all the translations of the current book in the current language
  (and, if you choose so under "Look in:", in the other volumes of its series too).
  Use it, for example, to correct a wrong character name throughout a volume at once. You can keep reading the book with its dialog open, and as you type, the matches
  are listed with their page numbers and the text around them (the match is between `«` and `»`; the page number is not the book's printed page number,
  but the order in which the page entered the cache). "Match case" and "Whole word" narrow the search. "Whole word" does not look for word boundaries next to
  scripts that put no spaces between words, such as Japanese, Chinese, Korean and Thai.
  Nothing is written until you press a replace button. "Replace selected" replaces only the matches selected in the list (Ctrl and Shift select several),
  and "Replace all" replaces every match (the list shows only the first 500, but the count and "Replace all" cover them all).
  The page on show is lettered again at once, and other pages show the new translations the next time they are shown.

  Only the translations change. Review flags, notes to the reader, draft marks, marks of unfinished pages and the bubbles' positions stay as they are.
  A part of a translation set larger moves with its words; where the replacement touches it, that bubble is lettered at one size.
  The lines were not looked at and corrected one by one, so, unlike an edit of a region, it does not clear review flags. A bubble whose translation would become empty is not replaced, and this is said.
  A replacement is one change as a whole: while it is the book's latest change, "Undo" takes it back on all pages at once, whatever page is shown,
  and "Redo" applies it again (in the Find and replace dialog, Ctrl+Z and Ctrl+Y do the same, and Ctrl+F goes back to the "Find:" box; see "Keys"). If you edit another page after it, that edit must be taken back first.
  A bubble whose content changed because it was translated again is no longer part of what is taken back.

  The series dictionary does not change on its own. Only when the words replaced with "Replace all" were a rendering in the series dictionary does it ask, once, as for a region edit,
  whether to use the new rendering. When only some lines were replaced, it does not ask. Undoing does not take back a change to the series dictionary.
  Nothing can be replaced while a page is being processed. Press it again once that is over.

  "Look in:" says where "Replace all" replaces: "This book" (what the dialog starts with every time it opens) or "All volumes of the series".
  With the second, the list still shows this book, and "Replace all" first counts the matches in the other volumes of the book's series kept in the same language
  (found as `taslation glossary apply` finds them: by the series name), shows the count volume by volume, and asks.
  "Replace in all volumes" replaces in this book as "Replace all" does ("Undo" takes it back) and in each other volume, where the change is saved at once
  and "Undo" does not reach it. Before a volume is changed, a copy of its file as it was is kept beside it (`<file>.before-replace.<date>.json`, protected as the cache is);
  to take the change back, replace the other way round in all volumes, or put that copy back in place of the file. The lines replaced there are marked as your corrections too.
  "Replace selected" always stays in this book.
* "Book settings..." saves the detection and OCR values that suit this book (thresholds, text-block detection, sound effects) and this book's lettering size
  ("Lettering size" and "Largest size"; "As in Lettering settings" and an empty box mean the values in "Format > Lettering settings..."), together with the book's premises,
  without changing your own settings. "Apply to this book" re-sets the page on show from the cache (nothing is translated again).
  "Reading direction" says which page of a two-page spread and which bubble come first: "Right to left (Japanese books)", the default,
  or "Left to right"; "Clear all" leaves it as it is.
  "Clear all" shows how many settings will go and asks before clearing them (the default button is "Keep them"),
  and leaves the dialog open. Meanwhile "Undo" brings the cleared settings back. Below that, the areas ignored on every page of this book are listed
  with the pages they apply to (All pages, Right-hand pages, Left-hand pages) and their position (in % of the page's width and height), and "Remove area" (or the Delete key in the list)
  removes the selected area at once (text is looked for there again). "Undo" takes back the last thing done in this dialog (Clear all, or removing an area).

  The volumes of a series can share these values. "Save as the series' default" applies the values shown to this book and keeps them (the choices, the sizes, the other settings and the reading direction) as its series' defaults;
  "Use these areas for the series", beside the areas (and in "Edit", greyed while the book has no series), keeps the areas listed as the series' areas. A volume opened for the first time (nothing of its own kept yet) starts from its series' defaults and follows them wherever it has no value of its own:
  such a value is marked "(the series' default)", "As the series' default" or "(series' default: ...)", a value set for the volume always wins, and "Clear all" goes back to the series' defaults (your own settings where the series has none).
  The areas are the series' list as a whole until you remove or add one in the volume; then the volume keeps its own list. The series is the Series field of a book that has a volume number (letter case and spaces aside);
  a book without a volume has no series defaults, and a book whose annotations were kept before goes by its own values as before. Areas are kept relative to the page and its shape, so they fit a volume captured at another size,
  and a volume whose pages have another shape is left alone. The series' defaults are kept in `~/.taslation/annotations/series/`, protected as the annotations are.
* "Series dictionary..." keeps, for each series, terms (the term and its rendering or spelling), characters (gender, age, first-person pronoun, way of speaking, role, how they address other characters)
  and a style guide (the policy on honorifics, tone, house rules, the lettering font the series suggests, and per kind the typeface and the text colour, outline and outline colour). The colours and outline per kind become "Auto" for the regions of that kind, and a colour and outline set for a region in the editor take precedence over them. Everything except the typefaces
  is told to the model before it translates. Only facts go in, never the book's dialogue. The lettering font is given by its family name, such as Comic
  Neue (it can also be set with `taslation glossary font`; the lettering-font and per-kind typeface boxes can also be chosen from a list,
  where, as in the editor, the starred fonts and the recently used fonts come first, and the ☆ beside one stars it);
  if that font is installed on this computer, it is used wherever it has the glyphs; if not, this is said and the automatically chosen font is used.
  A character entered with the rendering of their name and their sex ("Gender": female or male) has that name spelt the same on every page, and forms of address and pronouns
  ("Mr." or "Ms.", "he" or "she") follow the sex in the lines that name the person; a line that leaves the person unnamed is not helped.
  When the translations bring a name the dictionary does not have yet (a name written with an honorific, or with its reading in brackets), the right pane offers it in one row,
  "New name: <the name as the book writes it> = <its rendering>" ("New names: <how many>" for several). No box opens by itself. A click on the row opens a small box for each name in turn:
  the name as the book writes it, its rendering as the translations gave it (you can change it), and the person's sex ("(not set)", "Female", "Male" or "Genderless").
  Where the book's own Japanese lines suggest the person's sex - by how they write or address the name (such as お嬢様 or 兄さん right after it, or ちゃん or くん in two lines or more), or by the first person the person uses in lines of the page on show whose speaker is set to them (such as 俺 or あたし) -, that choice is already selected,
  and a line under the choices says what it went by and in how many lines. It is only a proposal for you to check: you can choose another, and nothing is written before "Add to the series dictionary".
  "Add to the series dictionary" adds the person as a character, and the pages translated from then on use it (lines already translated stay as they are: "Ask again" or the circular arrow translates them again);
  "Not a person's name" keeps it from being offered again for this series and language (it is kept in the series dictionary's file); "Later" leaves the offer as it is.
  "Remove selected" for terms and characters shows how many and which will be removed, and asks first (the default button is "Keep them").
  "Undo" at the bottom takes back the last change made in this dialog (an addition, update, removal or saved style guide), one step.
  When you change the rendering or spelling of a term or character (also when you bring one back with "Undo"), it shows how many translated lines use the old rendering,
  and asks whether to give them the new one. "Apply to the {n} line(s)" replaces it, word by word, in that book's translations in that language in the cache (changing "Miyu"
  leaves "Miyuki" alone; the page on show is lettered again at once). The replacement is one change as a whole, and "Edit > Undo" takes it back, as with Find and replace.
  If a page is being processed, it asks once that is over.
  When other volumes of the series kept in the same language use the old rendering too, the question lists them with their lines, and its box
  "All volumes of the series" (unticked at first) gives them the new one as well; when only other volumes use it, it asks about them alone.
  The other volumes are saved at once and "Undo" does not reach them; a copy of each file as it was is kept beside it (`<file>.before-replace.<date>.json`).
  To take it back, change the rendering back and apply it to all volumes, or put that copy back. These lines are not marked as your corrections, in this book or in the others.

The speaker, subject, kind, continuation mark and note go with each bubble, and the series dictionary is placed before the bubbles, when they are given to the model. They are saved in
`~/.taslation/annotations/<book>.json` and
`~/.taslation/glossary/<series>.json` (names that would give the same file name get `<name>-<hash>.json`),
and hold only positions, facts and policies. Neither the text nor the translations go in. Both are saved protected, as the translation cache is (see "The translation cache and backups").

The effect of the premises can be measured without a book with
`python tools/premises_eval.py` (it translates test lines with and without a series dictionary and scores names, pronouns, honorifics,
split sentences and ways of speaking). With the default model, the series dictionary raised the pass rate from 58% to 90%. Translating a real volume again
with a series dictionary whose facts had been checked against the book brought character-name errors from 208 to 0, and in a blind evaluation with context,
the new translation was preferred for 51% of the changed bubbles and the old one for 36% (`docs/OFFLINE_VERIFICATION.md`).
Check the facts first. A series dictionary written from the model's own guesses was no better than none.

### Page fingerprints

A page fingerprint is a 320-bit perceptual hash of the page's content area (a 16x16 gradient hash and an 8x8 brightness hash of the shrunken page),
not a hash of a file. The same page captured at another size or zoom gives nearly the same bits, and a difference of up to 36 bits counts as "the same page".
At another window size the content area itself can come out otherwise (a page whose edges are black art, read with a sliver of the viewer's background beside it; a line a pixel thick at the page's edge; a page shown alone in a window too narrow for its spread).
So a page the cache does not hold as it is read now is also looked for as it is read at other sizes, within the same 36 bits: a page translated at one window size is shown from the cache at another without asking the model again.
The page cannot be rebuilt from its fingerprint. Similar pages (blank pages, an advertisement that recurs) are told apart by their aspect ratio and their place in the order.

### Reading in a browser: give the book's tab its own window

A browser window is recognised by its title, but a browser window's title is that of its active tab.
If the book's tab shares a window with other tabs, TASlation can see the book only while that tab is in front.

The fix is needed only once. Drag the reader's tab out of the window (or right-click the tab and choose "Move tab to new window")
to give it a window of its own. Leave that window open behind your other work. It may be hidden, but do not minimise it.
A desktop viewer is an app of its own, so it does not need this. A window other than a browser, such as an image viewer, is treated as the book as long as the same window stays open, even if its title (a file name or page number)
changes with every page you turn, and a change of title does not make it wait. Only when the window is hidden or minimised
does TASlation wait for it to come back (with "Auto-translate" on, the right pane says so under the column of pages).

If the window shows another tab even so, nothing of that tab is captured, lettered, cached or learned.
The side panes stay, and the right pane says in one line "The viewer's window shows another tab."
Once the book's tab is in front again, the reading goes on by itself. A page of the book that was being translated is finished meanwhile.
A tab with another book of the same viewer (its title starts or ends with the viewer's name, or ends as a window chosen before did, with another book before that) is read as the book's tab, under the name its title gives.
When you drag the book's tab out into a window of its own, TASlation finds that window and reads on there, under the same book name.

In the dialog that chooses the viewer, a browser window is listed by the title of the tab in front.
Bring the book's tab to the front first, then press "List again" (the line under the list says so). A window chosen while another tab is in front is taken with that tab as the book's,
but only on trial: nothing of that tab is read until the picture it shows looks like a page of a book -
drawings in panels, with text in speech bubbles - and nothing of the window is remembered for the next start until text on such a page has been read in the tab chosen.
A viewer known on this computer is never on trial: one you set a capture area for ("File > Set the reading area by hand..."), or one a book was read in before (its tab's title was chosen before, or starts or ends with a viewer's name learned, or ends as a window chosen before did).
This is judged from the picture alone, before anything is read: only a blank tab or a page of text with no picture is taken for no page of a book at once.
Where one page cannot tell (no panels, no bubbles, a page in colour, a black page, a picture, a shop's grid of items), TASlation waits for the next page you turn to; "Translate" reads the page on show whatever it looks like, and when text is read and lettered there, the trial ends.
Until then, a tab you bring to the front that looks like a reader (it starts or ends with a viewer's name learned before, it was chosen before, or its title has a word such as "book") is taken as the book's tab in its place.
If the tab chosen shows no page of a book, the right pane says "No page with text found in this tab." and how to choose the window again in "File > Viewer..." - at once,
or after about 5 seconds where the page cannot tell or looks like a page still loading (a pale or blank page). The side panes stand in the viewer's window then, even with no page to stand beside.
With another tab in front meanwhile, the right pane says how to have that tab read.

When the reading reaches the end of the volume, some viewers show an end-of-book panel (ratings, the next volume). The arrow keys may not get you out of this panel,
so then close it with "x" and go back to the first page. Text that looks like part of the viewer itself or of a colophon page (horizontal lines of Latin letters and numbers:
prices, addresses, ratings, dates of publication, the record of where each chapter first ran) is taken as print, not dialogue, and left as it is, and so are the title and the author's name on a title page.
A chapter's label and the words of a contents page (第3話, 第十二章, 最終話, 番外編, 目次, あとがき and the like) are translated wherever they stand: set across, on a band, beside a page number,
and a contents list row by row. Japanese read surely beside digits or Latin letters (3年B組, a heading with a subtitle in Latin letters) is translated too; a subtitle on a line of its own in Latin letters
is left as it is. A paragraph set across (an explanation page, a foreword) is read and lettered as one, not in pieces.

### The translation cache and backups

The cache is in `~/.taslation/cache/<book>.json`,
one file per target language (the book's name comes from the viewer window's title and can be changed in "File > Series and Volume..."; books that give the same file name, such as "My:Book 1" and "My
Book 1", get `<book>-<hash>.json`). "File > Translation bookshelf..."
lists and deletes caches (the list shows each book as its series and volume, with its pages, bubbles, the file's size, language and last change,
and under it how many files, pages and bytes there are in all). A click on a heading sorts the list by that column, a second click the other way round;
at first it goes by series, volume and language. Ctrl+click and Shift+click choose several rows, Ctrl+A all of them. "Delete" moves only the files of the chosen rows' books, each in its row's language, to the Windows Recycle Bin
(the translations in other languages stay), after one question that names the book, or how many and which. The confirmation's default button is "Keep them", and the files can be restored from the Recycle Bin. When a file cannot be moved to the Recycle Bin
(on a drive without one, for example), it is not deleted, and this is said. On the command line, `taslation cache delete` deletes all languages, as before.
"Rename..." gives the one book chosen a new name in its Series and Volume fields; the rename then goes as every rename of a book does (the review first where the series dictionaries
say otherwise), its translations in every language, page information and series dictionary moving along, and the list follows once it is done. A file holds the translations, the normalised shapes and positions of the bubbles, the page fingerprints and the notes to the reader (and, for a bubble with a part set larger, that part's place in its translation),
what the colophon says of the book (title, volume, author, publisher, ISBN) and the translations of short lines kept for reuse, each under a keyed hash of the line's Japanese, never the Japanese itself ("Reusing short lines"); it holds no page image.
Everything TASlation keeps is listed in "Help > How to use..." under "Your data".
The model never writes notes about the story to keep (note files that an old version wrote in
`~/.taslation/series` are left as they are, unread; delete them if you do not need them).

On Windows, the cache, page-information and series-dictionary files (with the copies kept beside them, and an old version's note files) are saved protected with Windows' own data protection (DPAPI),
and only your Windows user on this computer can open them. There is no passphrase. Copied to another computer, or opened by another Windows user, they cannot be read.
But a program running as your Windows user can open them, as TASlation does. The file names still end in `.json`, but what is inside is no longer JSON,
so a text editor shows no translations. To see what they hold, use `taslation cache list`, `taslation review` and `taslation glossary show`.
Files saved by an earlier version are replaced one by one by their protected form when TASlation starts (the right pane, under the column of pages, and the log give only the counts).
A file that another program holds and that could not be replaced is read as it is and tried again at the next start. `taslation cache protect` replaces them too,
and `taslation audit` shows whether any file is left unprotected. TASlation versions before this one cannot read the protected files (they keep them beside as unreadable).
What an earlier version saved unprotected, and files you delete, may still be recoverable from the disk.

A cache, page-information or series-dictionary file that TASlation cannot read (a broken one, one written by a newer version, or one saved by another Windows user or on another computer) is not overwritten.
It is kept beside as `<name>.unreadable-<date>.json`, a line is printed on the console, and a new file takes its place.
When there are files that cannot be opened on this computer, TASlation says at its start how many and how to move the translations (only when the number changes).
Deleting the book or the series deletes such copies too.

A book's translations and a series' dictionary can be exported to a file, as a backup or to move them to another computer ("File > Translation bookshelf...",
or `taslation cache export` and `taslation cache import`). The file is in the mangamod format (UTF-8 JSON in a ZIP archive, `docs/MANGAMOD.md`),
not encrypted and without a passphrase. It holds no page image and no Japanese text.
For each line read with this version it holds the outlines of the place the original lettering took on the page and of the area erased round it (shapes, no pixels), used to put the line in the right place and to erase there.
Since the saved files cannot be read on another computer even when copied, this is the only way to move translations, page information and series dictionaries.
When an administrator resets your Windows password (changing it yourself is fine), when you move to a new Windows profile,
or when Windows is reinstalled, the protected files can no longer be opened. If the translations matter to you, keep an exported file.
What is imported is saved protected as well.

* "Export translations..." writes the one book chosen in the list, in its row's language. The file holds the translations and where each goes on its page (the bubble's shape, what is erased, the lettering's format),
  the page fingerprints, the book's page information (speakers, kinds, formatting, rectangles you drew or skipped, skipped pages, reading orders, the reading direction) and what the colophon says of the book.
  Before it writes, it shows the book and the language with the numbers of pages and lines. A name typed in "Translator (optional):" goes into the file as well (left empty, none does).
  The notice the translation model's licence asks for (for PLaMo's translations, the sentence of the PLaMo Community License) goes into the file too, and is shown there.
  "Export..." then asks where to save it. While the file is written, a small window with "Cancel" shows it and the rest of TASlation goes on; "Cancel" stops it, and no file is written.
* "Export dictionary..." writes the dictionary of the chosen book's series (the series dictionary's characters, terms, style guide and lettering in that language). When the series has no dictionary in that language yet, this is said.
* Fonts go in by their family names only, never a font file or a path. The book's detection settings, the reading areas, the series' defaults, the short lines kept for reuse
  ("Reusing short lines") and notes do not go in.
* For a line read with this version, the file holds the outlines of the place the original lettering took on the page and of the area erased round it (shapes, no pixels), used to put the line in the right place and to erase there.
  Where you formatted the lettering as drawn (Erase or Effects in the region editor), it holds the lettering as outlines (a gradient as a gradient, a fill of screentone, ruled lines or hatching as its pattern).
  The outlines are taken from the lettering as TASlation last drew it on the page, so a line whose formatting or
  translation changed on a page not shown since ("Paste format on every region of this kind...", a formatting set with an
  earlier version) goes in without them; the export says how many, and showing their pages once puts them in.
  Where TASlation's own erase drew a screentone again, it holds one period of the tone, 16 x 16 dots of grey, and the lines the inpainting drew through the erased part as outlines.
* "Import..." reads both kinds of file, and files an earlier version exported encrypted (`.stcache`). A mangamod file is checked whole first;
  then what it holds (the book or series, the language, the numbers of pages and lines, the translators, the notice of the translation model's licence, fonts this computer does not have) and what the import would do are shown,
  and nothing is written until you press "Import". The translations go into the book in "Import into:" (by default the series and volume the file names; a name not on your bookshelf makes a new book).
  Each page of the file is matched with the page of the book whose fingerprint is nearest, and a page that matches none is added. A line you wrote stays. Any other line is replaced by the file's,
  and the replaced line is kept under the new one. Page information such as speakers goes in only where you have none.
  A line that has the outline of what is erased is shown where that outline lies on your page, also where TASlation finds no bubble there. Its lettering is the file's
  until you edit the line; then TASlation letters it. An outline or lettering the file holds in a form the format does not allow is left out (`taslation cache import --list` says how many).
  A dictionary joins the series dictionary of the "Series:" field: what the file adds is added, and for each place where the two differ you choose "Keep yours" (the default) or "Take the file's".
* Each import keeps every file it changes (cache, page information, series dictionary) beside it as `<name>.before-import.<date>.json`.
  An import that would change nothing (the same file again, for example) writes nothing. A broken file, a file too large, a file in a newer version of the format,
  or one in a language TASlation does not translate into: in these cases it refuses without writing anything.
* "Imports of this book..." lists the imports of translations into the chosen book in its language, with their date, kind, translators and numbers of pages and lines. "Take back..." undoes them one at a time:
  the import's lines that nothing changed since go and the lines they replaced come back; lines and page information you changed since stay. A page it added goes when none of its lines is left.
  Imports of a dictionary are not listed; the series dictionary can be put back by hand from the copy kept beside it.
* An import of a file an earlier version exported encrypted asks for the passphrase it was made with. While you type it, what it still lacks is shown, and "Show" unmasks it.
  A full-width space is treated as an ordinary space. Reading such a file needs the extra package `cryptography` (install.cmd installs it); without it,
  one sentence says to double-click install.cmd, and no passphrase is asked for. Exporting and importing mangamod files need none. This version writes no encrypted file.
  Such a file is merged with what is there, as before: when it holds several books or meets corrections, page information, series' defaults or series dictionary values of your own,
  what it holds and what the import would do are shown first, and you choose the books, "Keep my corrections" (the default) or "Take the file as it is", what to do with the page information and the series' defaults, and with each place where the series dictionaries differ.
  A wrong passphrase, a broken file or a file too large (a book's cache over 5,000 pages, or over 500 bubbles on a page; over 1,000 books or 100,000 pages in one file): in these cases it refuses without writing anything.

On the command line, `taslation cache export <book> --out FILE` exports the book's translations in the target language (the `target_language` setting, or `--language`).
`--translator NAME` (again for several) writes a translator's name, and `--kind dictionary` exports the dictionary of the book's series (or of `--series NAME`) instead. It does not overwrite an existing file unless you add `--force`.
`taslation cache import FILE` imports a mangamod file: `--book NAME` is the book its translations go into, `--series NAME` the series its dictionary joins, and `--take-file` takes the file's values where the series dictionaries differ.
`--list` shows what the file holds without importing anything. `taslation cache imports <book>` lists the imports, and `taslation cache undo <book> --id ID` takes one back.
`cache export`, `cache import` and `cache undo` only print a short note to standard error before they start, and ask nothing more, so they can run unattended from a script. With `--confirm` they ask "Continue? [y/N]",
and anything but yes ends with exit status 1, reading and writing nothing. An import that meets lines you wrote or series dictionary values of your own asks once more with `--confirm`.
An import of a file an earlier version exported encrypted takes `--book NAME` (only that book; again for several), `--take-file` (your corrections, page information and series' defaults become the file's too)
and `--replace` (the whole cache is replaced), as before, and asks for the passphrase without showing it. The environment variable
`TASLATION_PASSPHRASE` is for scripts only, because PowerShell's PSReadLine writes a line such as
`$env:TASLATION_PASSPHRASE = "…"` to its history file (its filter for secrets reacts to
"password" but not to "passphrase"). The safe way is to type it at the command's prompt.
If you use the variable even so, do not write the value on the command line; have the shell ask for it:

```
$env:TASLATION_PASSPHRASE = Read-Host -MaskInput               # PowerShell 7
read -rs TASLATION_PASSPHRASE && export TASLATION_PASSPHRASE   # bash, zsh
```

### Reusing short lines

A short line already translated in the same book, or in another volume of the same series, gets that translation again
without the model being asked (the setting `reuse_lines`, on by default; "Reuse the translation of a short line seen
before" in "Tools > System...", under "Translation program"). The same cry, reply or name called out comes back page after page: reusing its
translation saves a request and keeps the line the same each time. It applies to lines of at most 10 characters, once
differences that change no reading are evened out (full-width and half-width forms, spaces, "……" and "...", "〜" and
"ー", "!?" and "！？！", a final "。"). A line whose sentence goes on in the next bubble or comes from the one before, and a
line with a hint for the model, are always translated. The speaker, the subject and the kind you gave a line in the
region editor are part of it: the same words said by someone else, with another subject, or marked as a thought, are
another line. Only translations made by
the same model into the same language are reused, and never those of another series. The series is the one the
series dictionary goes by: the Series field, so a volume still kept under a name typed before the two fields ("Some Title
3巻") shares its lines with "Some Title 4".

* A translation you corrected yourself wins: later identical lines get your text. "Ask again" in the editor
  asks the model; its answer, once saved, counts as your correction here (not in "Corrected translations"). When a translation
  was reused from an earlier identical line, the editor says so. "Undo" on a correction also takes back the line it kept.
* Translating the page again (the circular arrow) asks the model for every line but those you corrected (unless you
  ask for them to go too), and the new answers replace the model's earlier ones (never your corrections).
* What is kept is spelt as the series dictionary spells, as the page shows it. Before it is reused, a kept translation is
  held to the series dictionary as it is now: a name spelt another way is put right, as in a translation just made, and a
  translation that still misses a rendering the series dictionary asks for is not reused (the model is asked).
* On OpenMantra's five short works, the lines this rule reuses were 3.5 % of the lines and saved about 3.5 % of the
  translation time with all pages translated in one pass (4.0 % and 3.8 % page by page). Translated afresh, those lines came no
  measurably closer to the professional translations than the reused ones, and the other lines of their pages were
  translated as well as without reuse (`docs/OFFLINE_VERIFICATION.md`, "Line reuse"). A longer book has more repeats.
  What reuse risks: a first translation that misses comes back wherever the line does, until you correct it once (or
  translate the page again).

What is kept: in the book's cache file, for each such line, a keyed hash of the line (HMAC-SHA-256 with a random key of
the book's own, kept in the same file) and its translation; the Japanese is not written. It is protected like the rest
of the file, counted by `taslation cache list` ("line(s) kept for reuse"), deleted with the book's translations,
left out of an exported file (what a file of the earlier encrypted export holds is brought back by its import, which adds
only the lines a cache with its own lacks). Since the key is in the file, whoever can open the file (your Windows user,
or anyone with a file of the earlier encrypted export and its passphrase) can test whether a line they guess was in the book, and a short exclamation is easy to
guess. With the setting off nothing is reused or kept from then on; what was kept stays in the cache until the book's
translations are deleted. The report ("File > Copy a report", "Reporting a problem") counts the lines this session reused.

### Translating into other languages

The target language is chosen in the language row of the left pane (or with `--language`, or the setting `target_language`).
The cache and the series dictionary are saved per language, and the lettering switches to a font for that script. The model that translates is decided by the target language
(see "Choosing the model"). The quality depends on how good the model is in that language. Only translation into English has been measured (see "Choosing the model");
the models used now have not been measured in the other target languages.
Hindi and Bengali are shaped with HarfBuzz (the `uharfbuzz` package that install.cmd installs): conjuncts, vowel signs
and the reph are set as the font forms them. Where that package is missing, their letters are drawn one by one, and
the right pane says so (run install.cmd again). Everything else is set correctly too, including Arabic and
Hebrew, which are written from right to left; only Hebrew's vowel points, which translations seldom have, may sit on
the letter next to theirs.

### Command line

```
taslation                      start TASlation over the viewer (the same as `taslation gui`)
taslation gui --window "<title>"   start with the viewer chosen (Auto-translate on; --no-auto starts with it off)
taslation windows              list the windows that can be captured
taslation doctor               check the models, fonts, the translation program, the network guard, and whether each stage runs on the GPU or the CPU
taslation notice [--country CODE] [--reset]   show the legal notice of the start for a country (ISO code); --reset shows it again at the next start
taslation cache export <book> --out FILE [--translator NAME] [--force] [--confirm]   export the book's translations with its page information to a mangamod file (not encrypted, docs/MANGAMOD.md) as a backup, or to move them to another computer; --translator writes a translator's name; --force overwrites an existing FILE
taslation cache export <book> --kind dictionary --out FILE   export the dictionary of the book's series (with --series NAME, of that series in place of the book's)
taslation cache import FILE [--list] [--book NAME] [--series NAME] [--take-file] [--confirm]   import that file (lines you wrote and your page information stay; --take-file takes the file's values where the series dictionaries differ); files of the earlier encrypted export are read too (the passphrase is asked for; --replace replaces the cache); --list only shows what it holds
taslation cache imports <book>   list the imports into the book
taslation cache undo <book> --id ID [--confirm]   take that import back (its lines that nothing changed since go, the lines they replaced come back)
taslation read --window "<title>" --book "My Book 1"   capture the window once as it is, translate and show the result
    (it takes the book's name from the viewer window's title; a title with no book's name in it, such as
     "<viewer> - <browser>" with only the viewer's name, is refused, so give --book NAME)
taslation read --window "<title>" --series "My Book" --volume 1   the book's name as its series and volume (--volume 第1巻, ① and 一 are 1 too; a book of one volume: --series alone)
    (read, gui, review and translate take them; --volume goes with --series, never with --book)
taslation translate page.png --show    translate an image file of your own (writes nothing)
taslation translate page.png --translator echo --no-translate   detection and OCR only
taslation review --book <book> | --series S --volume V [--notes] [--corrections]   cached translations flagged for review (could only be set small, a rendering missing, much longer or shorter than the Japanese, the OCR unsure, a word not in the dictionary); --notes also lists the notes to the reader; --corrections lists the translations you corrected yourself instead
taslation cache list | delete <book> | path
taslation cache protect        protect the saved files that are not protected yet, and show the counts (also done at every start)
taslation glossary list | show <series> | set <series> <term> <rendering> [--note ..] | delete <series> [term]
taslation glossary apply <series> --rename OLD=NEW [..] [--dry-run]   replace OLD with NEW in what is already translated
taslation glossary font <series> "Comic Neue" | --clear   the lettering font the series suggests (checks whether this PC has it)
taslation glossary lettering <series> thought|shout|narration|handwritten|sfx [--family NAME] [--italic|--no-italic] [--bold|--no-bold] [--reset]
taslation gui --role reader       start in Reader mode
taslation audit page.png       run the processing and show every network connection made (and at the end, whether any saved file is left unprotected)
taslation annotations list [--json]          list the books that have a notes file on this PC (pages, frames, memos, skipped pages, reading orders; no text is shown)
```

Global options: `--model NAME` (the default is the setting `translator_model = "auto"`: the target language decides the model; see "Choosing the model"),
`--margins L,T,R,B`, `--font path.ttf`, `--uppercase`, `--language German`,
`--models-dir DIR`, `--config taslation.toml`. There is no `--ollama-url` any more: TASlation starts its own translation program, on an address that changes at each start.

`gui` options of earlier versions that were for TASlation's own window (`--on-top`, `--full-screen`, `--reading`) are accepted and ignored
(the log says so), so a shortcut or a script that still has them goes on working. There is no `keys` command any more: TASlation sends no key to the viewer.
`read` reads the viewer's window at the size it has; it never moves or resizes it.

`--window` is matched against, in this order: the window's whole title; in a browser, the tab's whole title; the beginning of the tab's title; part of a tab title that looks like a viewer;
part of the window's title. When several windows match, it does not guess: it shows the candidates and exits (exit code 2).
Give a somewhat longer title. `gui --window` brings no viewer dialog at the start: the window named is chosen as soon as it is there,
and again when it is opened anew after it was closed.

### Choosing the model

By default (`translator_model = "auto"`), the target language decides the model.

| Target language | Model (its name in TASlation) | Download | Licence | How it translates |
|---|---|---|---|---|
| Every language except Brazilian Portuguese and Turkish | PLaMo 3 Translate 2B (Preferred Networks; `taslation-plamo3-translate-2b`, Q4_K_M) | 1.8 GB | PLaMo Community License | One line at a time |
| Brazilian Portuguese, Turkish | Qwen3.5 4B (`qwen3.5:4b`, Q4_K_M) | 2.7 GB | Apache-2.0 | About 30 lines at a time |

Each model is one file, fetched from Hugging Face at a fixed revision, checked against its size and SHA-256, and kept in `models\translators`; the translation program serves it (docs/THIRD_PARTY.md says where each comes from).

PLaMo 3 Translate is a model made only for translation. TASlation builds its PFML3 prompt itself and sends it as it is to the translation program's raw completion (`/completion`)
(the form the model's card recommends for production use; the model's own chat template is not used). Each line is one request,
which carries the earlier lines and their translations, the series dictionary as reference information (for a line with a speaker set, that speaker too, except "Genderless"; in French and Russian a speaker with a name is written before the line instead), and, as a glossary, the series dictionary's renderings that appear in that line.
The earlier lines grow from page to page and are cut back to the newest 20 only once they pass 60, so that each request's prompt begins with the one before it and the translation program does not compute that part again
(when they moved on by a page at every page, the first request of each page took about 1,050 ms instead of 142).
A region's hint for the model goes into the reference information of that line alone: in a test with invented lines it was followed in 38 of 78 answers (17 without it) and spoilt none,
but never for the register or for who is addressed, and hints that should change nothing changed the wording of 5 of 30 answers (docs/OFFLINE_VERIFICATION.md); the region editor says so.
The context is 8192 tokens, and it takes about 1.9 GB of GPU memory. On OpenMantra (Japanese to English, whole books, three runs each with fixed seeds),
its chrF was 5.9 higher than Qwen3.5 4B's (a bootstrap interval of roughly +4.7 to +7.2), and it was about twice as fast.
It cannot write Brazilian Portuguese or Turkish (it answers in another language), so for these two only, Qwen3.5 4B translates, in the JSON chat format, through the translation program's chat completion with the model's own chat template.
Its context is 16384 tokens (`translator_num_ctx`), its vision weights are not used, and thinking mode is turned off for every request.

You only need to install the one your target language needs. install.cmd asks for the target language in its first question and fetches that language's model.
Answer with a number from the list or with the English name (a language not in the list can also be chosen by name, if PLaMo or Qwen can write it). Enter means
the language last chosen in TASlation, otherwise the language that matches this PC's display language, otherwise English. If `taslation.toml` has `target_language`,
that is used without asking. If you choose a language other than the one shown, TASlation also starts with that language (it is written to `ui.json`).
What install.cmd, update.cmd and uninstall.cmd show, their questions included, is in Japanese if Windows' display language is Japanese (the translations are in `installer-texts.json`, and other languages can be added;
a language without a translation gets English). Commands, paths and names stay as they are. The download programs of TASlation's own that they run (`setup_models.py`, `check_update.py`) follow the same language, their progress included; what a newer version lists as its changes stays as the CHANGELOG has it. pip's lines are not shown while it works (a large download shows one line of progress instead) and are shown whole, as pip printed them, under the error when it fails; winget says its own.
When you choose a language in the left pane that needs the other model, TASlation asks once whether to download that model (showing its size) and to remove the one no longer needed (showing the room it frees).
TASlation installs only one translation model at a time, and every file in `models\translators` is its own. The first time PLaMo is installed, it first asks for your agreement to its licence (the PLaMo Community License as revised on November 17, 2026;
the main points are in `docs/THIRD_PARTY.md`). A PLaMo installed after agreeing to the earlier text goes on working as it is; agreement to the revised text is asked the next time PLaMo is installed.
When the publisher's server refused the download or no longer has the file, trying again will not help, so it tells you to update TASlation or to see the project's issues page.
On the command line, `--language` asks the same, and `python setup_models.py --translator-for "Turkish"` installs it too.
When PLaMo is not installed but Qwen is, it translates with Qwen meanwhile, and the right pane says so.
When the model the target language needs is not installed and there is nothing to stand in for it, the right pane says that model is not installed. In both cases,
"Download model" in "File" installs it there and then, without running install.cmd again.

Both models only translate. No further requests are made of the model, such as writing translation notes on the volume, reviewing translations, shortening translations that are too long,
or offering alternatives (removed on 2026-11-06). Only lines returned in Japanese as they were, and lines left out, are asked again automatically.
How Qwen3.5 4B, the default until November 2026, was chosen among other open models is recorded in docs/OFFLINE_VERIFICATION.md ("Lighter models compared" and "A knockout among the 4B models").

`translator_model` takes `"auto"` or the name in TASlation of one of the two models, which is then used whatever the target language (`--model NAME` does the same for one run; `"auto"` goes back to the choice by target language).
A model of your own can no longer be chosen: the translation program serves only these two files. A settings file of 1.x whose `ollama_model` names another model is read as `"auto"`, and the log says so.

### Settings

The settings you change often are in three dialogs, each opened from its own menu entry and holding settings of its own: "Format > Lettering settings..." (the lettering),
"View > Appearance..." (the dialogs' look, the right pane and Reader mode at the start) and
"Tools > System..." (where the work runs, reusing short lines, and the look for a new version). The three share no setting: each one's "Save"
writes only what was changed among its own settings, so two of them can be open at once and each saves apart. Each has "Open settings file" (below), as "Tools" has.

"Lettering settings" has, under "Lettering", the largest lettering size; the size below which a translation is put on the list for a second look (Review);
the lettering size (80 to 200 %; 100 % keeps the largest size that fits the bubble, and 90 % sets every translation a tenth smaller;
above 100 %, nothing goes past the bubble or the largest size, and only translations that were held back to keep sizes even on the page get larger;
in the settings file it is `text_scale`, and a book's own value is in "File > Book settings...", while editing); whether to letter in capitals; whether to set slanted lettering at the same slant; and whether to set larger what the original sets larger.
Under "Fitting lettering into bubbles" it has what is tried where a translation would be lettered small or with a hyphen, from the top down, and the smallest lettering size.
The translation itself is never shortened or asked again to fit. The rows (`fit_tries`, `["turn", "condense", "hyphenate"]` by default, in the order tried;
a settings file whose `fit_tries` names them in an order of its own, by hand or with the arrows an earlier version had, is tried in that order, the rows are shown in it, and "Save" keeps it, a row ticked going after the others):
"Turn the line 90 degrees" (`turn`, on by default): in a bubble at least 1.2 times as tall as it is wide, whose text direction is Auto, with no formatting and no part set larger, the line is set across and turned to read from the top down, the tops of the letters to the right (as "Rotate all text 90°" in the region editor turns it).
It is taken only where the lettering across is under the review size (`readable_font_size`), at the smallest size, or has a hyphen, and turned it comes out at least 1.25 times as large and 2 pixels larger, with no more hyphens - or, where across a word has to be split anywhere it fits at the smallest size (in a narrow bubble, a long word in three pieces), turned it keeps every word whole at no smaller a size. Japanese and Chinese are never turned (they are set in columns).
"Narrower letters (down to 92 %)" (`condense`): where the lettering would be under 14 pixels, the letters may be set up to 8 % narrower.
"Hyphens (at most one in a word)" (`hyphenate`): there too, a long word may take a hyphen at one of its hyphenation points, once at most, leaving three letters or more on each line; the hyphens are tried before the narrower letters where `fit_tries` names this row first.
On, a word too wide for its bubble even at the smallest size is split as a last resort, at one of its hyphenation points where one fits (so too a word too long for two lines: a German compound breaks at its syllables).
Off, no word takes a hyphen at all: such a word is set whole at the smallest size and runs past its room, and the review list says "letters touch the bubble's edge" for it.
"Run over the bubble's outline" (`overrun`, off by default): where the lettering would still be small and this sets it larger by the same margin as for the turned line, the bubble's room is grown by 6 pixels (at the page's scale) over its outline, and the letters get an outline in the paper's colour (it shows where they cross the bubble's line).
A row unticked is not tried; with none ticked, the lettering is set at the size that fits with whole words (a word too wide even at the smallest size stays whole and runs past its room). The report of a region ("Copy a report of this region") says "turned" or "over the outline" when the lettering took one of these rooms.
"Appearance" has, under "Dialogs", the size of the dialogs' text, the dialogs' colours (light, dark, or as Windows is set),
"Indicators at the right of the viewer" (`see_through_indicators`, the same as "View > Indicators") and "Start in Reader mode" (`role = "reader"`, off by default; from the next start, for a book you have not switched "Reader mode" for).
The wait under the pointer (`hover_delay_ms`) and `add_area_key` are in the settings file alone: an earlier version had them in "Appearance", and a file where it saved them works as before ("Keys").
"Set larger what the original sets larger" (`size_emphasis`, on by default, in "Lettering settings"): where the original letters part of a bubble larger than the rest (its characters are measured as they are read: a part at least 1.25 times the size of the rest, in whole lines),
that part is looked for in the translation once the page's translations are final, and no word of the translation changes. First the Japanese part is translated alone and looked for in the translation;
where it is not found, the bubble's line is asked once more with the part marked, and the answer only points at the words in the translation (kept only where their share of the translation fits the Japanese part's share and the part's own translation bears them out).
These are one or two short requests beside the page's, only for such a bubble (on the test volume about one bubble in ten pages, and about half a second for each such bubble). Measured with stand-in parts on a test set, the words it found were the right ones about 11 times in 12, and it found some for about half of the parts.
The part found is lettered larger (never more times larger than in the original, and at most twice the size; the rest never smaller than the readable size `readable_font_size`, nor than four fifths of the size the whole translation gets at one size). Where the bubble cannot hold both sizes so, the part is set less larger first, and under 1.15 times the rest the bubble is lettered at one size; where nothing is found, the bubble is lettered as before.
The translation cache keeps the part as its place in the translation (no Japanese), so a page from the cache asks nothing. With the setting off, every translation is lettered at one size. The right pane and copying keep the plain text.
The two page models are not chosen in the settings dialogs: TASlation decides by the GPU.
The inpainting (erasing lettering on the drawing with LaMa and filling in the drawing) is used as the page is erased only on a computer where the model is installed and there is a GPU TASlation can use (an NVIDIA GPU with CUDA, one that PyTorch can use with CUDA).
On a computer without such a GPU where the model is installed, the page is shown erased without it first, and once the page is finished and nothing else is being done, LaMa fills in the drawing on the CPU one place at a time, in reading order, under the same translation: nothing waits for it, and a page turn stops it (it goes on when the page is shown again in the same session); a region you drew, resized or moved, or set to "Redraw the picture", is filled at once as you draw, resize or move it and as the region editor shows or saves it ("Lettering drawn on the picture", above). Without the model, erasing is done without it, and the model is not even loaded (the erase row of "System" then names the paper fill alone).
Without it too, lettering on a screentone, a hatching or another pattern that repeats itself is painted over with that pattern (no model takes part in that).
Lettering in a bubble the layout model found and the usual detection could not outline, drawn see-through over the drawing (the drawing's lines cross the lettering), counts as lettering on the drawing too. Where the inpainting is not used, the straight lines of the drawing through it are kept.
`install.cmd` installs PyTorch's GPU build (the CUDA build) on a computer with an NVIDIA GPU, so there it is used as it is.
On a computer without a GPU (AMD and Intel GPUs are not counted as GPUs either, but for the experimental builds below), with an old driver, or where the GPU build did not work, the CPU build is installed, and there the inpainting comes only after the page is shown, as above (docs/INSTALL.md, "Installation").
On a computer where an installation before this version put in the CPU build, running `install.cmd` again replaces it with the GPU build. The installation after `update.cmd` does not replace it, and says so.
In the settings file, `art_erase` says the same: `"auto"` (the default) is the rule above, `"lama"` uses it as the page is erased even without a GPU, but it takes about 4 seconds a screen (about 0.6 seconds on a GPU), and `"off"` never uses it.
The layout model (it finds lettering on the drawing that the usual detection misses) is used on a computer that uses the inpainting as the page is erased, so on a computer without a GPU, or without the two models, detection works as before (on the CPU it would add almost a second to each page before its first bubble).
In the settings file it is `detect_model`: `"auto"` (the default) is that rule, `"on"` always uses it and `"off"` never does.
With `"on"` on a computer without a GPU, LaMa does not fill in after the page is shown: erasing works without the model, as in earlier versions.
Before version 0.2.0 the default was off. A settings file that says `detect_model = "off"` (a copy of the old `taslation.toml.example` has that line too) keeps it off, and so does one where an earlier version's settings dialog saved a choice for either model: it loads and works as before.
Neither model makes clear where the images used to train it come from (`docs/THIRD_PARTY.md`).
The two models are installed together, with one question (`install.cmd` tells you about their origin before it asks). On a computer where TASlation uses LaMa on the GPU (one where the GPU build of PyTorch is being or has been installed),
Enter installs them ([Y/n]); elsewhere Enter does not ([y/N]). A run without a console installs them on neither (`-Yes` does not answer this question either).
Running `python setup_models.py` by hand asks the same way, and what Enter means is decided by whether PyTorch can use a CUDA GPU (the same judgement as `art_erase = "auto"`). With `--agreed`, it installs them without asking.
"Save" writes what was changed in its dialog to `taslation.toml` and takes effect at once (after a change in "Lettering settings", the page on show is re-set from the cache); with nothing changed, it says so and writes nothing. The file's comments and other lines stay as they are.
The dialogs' text size and colours change as soon as you save.
The dialogs' colours are "As Windows is set" (the default: the app mode in Windows' colour settings, looked at when TASlation starts), "Light" (Windows' own look) or "Dark"
(dark grounds with light text in the dialogs and their title bars).
The side panes take their colours from the viewer's ground and their size from the scaling of the viewer's monitor, whatever these two settings say. While Windows' high contrast is on, the dialogs use Windows' colours whatever this setting says (the row says so).
In the settings file it is `theme` (`"system"`, `"light"` or `"dark"`).

"Open settings file", in each of the three dialogs and as "Tools > Open settings file", opens `taslation.toml`, with every setting in it, in a text editor. If there is no file, it first makes one from `taslation.toml.example`.
What happened is said in the dialog's message line, or for "Tools > Open settings file" in the right pane under the column of pages (in a box when the file cannot be opened).
In the file it makes, every setting is a description with `#` at the start of the line, and removing the `#` turns that setting on (no default value is written in, so if a later version changes a default, you get the new default).
It is made where the settings are read from (the file that was read, or else `taslation.toml` in the state folder; the state folder survives updates).
Updating with `update.cmd` does not overwrite `taslation.toml` in the TASlation folder (docs/INSTALL.md, "Updating").
Settings changed in the file take effect from the next start.

TASlation's keys are not in these dialogs nor in the settings file: they are listed and changed in "Tools > Shortcut keys..." (see "Keys").

"System" ("Tools > System...") lists, for each stage of processing a page (finding the text, reading the text, translation, erasing and lettering), where it runs ("GPU (the GPU's name)" or "Processor"; "-" when that is not known) and the models that run there, by their names.
For detection, the classical detectors run on the CPU, and when the layout model (comic-text-and-bubble-detector) is used, it runs on the GPU. The OCR runs on the CPU, or its three readers (manga-ocr-charspot-small, manga-ocr-nar-small, manga-ocr-base-CPT) on the GPU where it has room for them, the third, which reads only a few lines a page, back on the CPU first where the room is short (`ocr_runs_on`, below); each reader is named with where it reads, and a grey line under them says why they read on the CPU when they do. Translation names the translation model and where the translation program serves it, all of it on the GPU or all of it on the processor
(when the translation program is not running now, it says "Not loaded now").
For erasing, the paper fill runs on the CPU, and when the inpainting is used, LaMa erases the part on the drawing on the GPU (on the CPU with no GPU: with `art_erase = "lama"` as the page is erased, with `"auto"` after the page is shown). Only NVIDIA GPUs with CUDA are counted as GPUs in the list,
and it neither loads a model nor starts the translation program to find out. "Look again" refreshes it. When the start was short of GPU memory, or a part failed on the GPU, a note under the list says so and what runs on the processor.

Under the list, the group "Translation program" says, read from its files and nothing started for it:
"Program" ("Installed", or "Missing": run `install.cmd` again); "Release", the release of llama.cpp installed with its build, against the one this version of TASlation expects ("installed bNNNNN (Vulkan), expected bNNNNN", say; a grey line under it when they differ);
"Graphics card" (the NVIDIA GPU's name and memory, or "No NVIDIA GPU found"); "Graphics driver" (the NVIDIA driver's version); "GPU support" ("Present (Vulkan)" for the Vulkan build, "Present (CUDA 13)", say, for the CUDA build on Linux, or "Not installed" for the CPU build);
and "This session": "On the GPU" ("As set in translator_device" under it where the settings file puts it there), "On the processor" with why (no NVIDIA GPU, as set in `translator_device`, the GPU's memory too small, or "The graphics card could not be used:" with the translation program's reason and, where the driver is the matter, the advice to update it), or "Not started yet".
With the Vulkan build, a line under the list says that the translation program uses the GPU through Vulkan, which is not limited to NVIDIA.
Where the translation program translates is the check at the start's ("What runs on the GPU", below), unless the settings file's `translator_device` says (below); no dialog chooses it.
Under the group, "Reuse the translation of a short line seen before" (`reuse_lines`, on by default; "Reusing short lines", above) applies at once.
`taslation doctor` prints the same as "Where each stage runs:", with how many seconds a page each stage took, and the report has those seconds too ("Reporting a problem"). They are the average of the last 20 pages lettered, saved in `timings.json` in the state folder when TASlation quits (numbers only; nothing of the pages' content).
Under the list, the box "When the GPU's memory is short at the start, start with part of the work on the processor without asking" (`gpu_short`) decides what a start does when its check finds the GPU's memory short ("What runs on the GPU", below).
Off (the default), it says by how much and asks; on, it starts with what does not fit on the processor. It applies from the next start.
Under it, the box "Look for a new version once a day when TASlation starts" (`update_check`: `"off"`, the default, or `"daily"`; the installer asks once) makes TASlation, at a start a day or more after the last look,
30 seconds or more after TASlation is ready and while no page is read or translated, run a program of its own, `check_update.py`, which asks GitHub for the first 16 KB of `CHANGELOG.md`.
A newer version is named in the "Check for updates..." item of "Help" and in one line of the right pane under the column of pages (no dialog). When it could not ask, it says nothing. It applies from the next start.
"Help > Check for updates..." asks when you choose it, whether the box is on or off; chosen again within a minute of an answer, it shows that answer again and asks nothing (after "could not ask" it asks again at once). It shows this version and the new one with their dates and what changed; "Update now" closes TASlation,
and `update.cmd` downloads the new version, updates and starts TASlation again (docs/INSTALL.md, "Updating"). The same box is in that window too.
The time of the last look and the newest version it found are kept in `update-check.json` in the state folder (nothing else is written there). In a git clone there is no look at the start.

The other settings of where the work runs are in the settings file alone (an earlier version had them on the System page; a file where it saved them loads and works as before). Like every setting in the file, they apply from the next start:
`translator_device = "gpu"` puts the translation program on the GPU whatever the check at the start says, `"cpu"` on the processor (for a graphics card that translates more slowly than the processor, as a GPU built into the processor may), and `""`, the default, where the check puts it (an earlier version's "Translate on" wrote `""` and `"cpu"`); the translation program runs all of the model on the one or all of it on the other.
`ocr_runs_on` chooses where the OCR readers run: `"auto"` (the default: the GPU when it has room), `"cpu"` (the processor) or `"gpu"` (see "What runs on the GPU", below); where they run, and why, is in the OCR row of "System" ("Tools > System...").
`load_model_at_start` (on by default) starts the translation program with the translation model at the start ("What runs on the GPU", below), and `translator_window_cache` decides whether the translation program keeps the cache of the translation model's whole window
(`"auto"`, the default, or `"on"`: with it; `"off"`: without it; below). The report's `server` line says whether the translation program running now has it.
`engine_path` names another `llama-server.exe` to translate with (empty, the default: the one installed with TASlation, in the folder `engine`).
`behind_read_ahead = "on"`, the default, reads the next of the pages you turned past ("Pages you turn past", above) while the one before it is being translated, one page at a time; a turn stops both, that read is thrown away and the page is read again later. It does so only while the translation program translates on the GPU; when it translates on the processor (CPU), the page is read after the translation, as with `"off"` (there the reading beside it made the page you turn to slower). `"off"` reads it after the translation, one step at a time, the order before 2.0.0.
`warm_cut = "on"`, the default, deals with the moment the earlier lines given to the translation model with each line are cut back (about one line in 50), after which the translation program would work through the start of the next line's request again (1.5 to 2 seconds on a 6 GB card): the work behind the reader does that start at once, before its next page, and its own lines whose start the translation program does not hold yet have it worked through in small steps first, so that a turn waits for one small step (about 0.2 to 0.4 seconds) rather than a whole request. It does so only while the translation program translates on the GPU; on the processor nothing changes. `"off"` does neither, the order before 2.0.0.
`wake_gpu` keeps the graphics card ready for the next page. A card left idle for a second or more answers its first work slowly: on the 6 GB test card the layout model took 200 to 400 ms on a page instead of about 60 ms, and the translation program 180 to 310 ms instead of about 45 ms before its first word, together about half a second before the first bubble of a page turned to after a pause. With `"on"`, the default, while the viewer is in front and TASlation has nothing else to do on the card, TASlation runs the layout model on a blank square every 0.15 seconds, and stops it the moment a page's own work begins. This costs power while the viewer is in front: the test card drew about 95 W this way against about 27 W idle. It does so only while the layout model and the translation program both run on the GPU. With `"turn"` the card is woken only when you turn a page - at the turn key, the wheel or a click on the viewer TASlation runs the layout model on a blank square, again and again, until the new page's own detection begins or 1.5 seconds have passed. `"off"` lets the card wake on the page's own work. Where the layout model runs on the GPU through Vulkan (PyTorch has no GPU), `"on"` does the same as `"turn"`: passes between the turns made the pages slower there.
The settings of 1.x are read under these names: `ollama_model`, `ollama_timeout`, `ollama_temperature`, `ollama_num_ctx`, `ollama_keep_alive` and `ollama_window_cache` as the `translator_*` setting of the same name,
and `ollama_num_gpu` as `translator_device` (`"0"` as `"cpu"`, any other value as `""`). Where a file has both names, the new one counts; "Save" turns the line with the old name into a comment.
`ollama_url`, `ollama_host` and `ollama_port` are no longer used: the translation program's address changes at each start.

The settings file `taslation.toml` is looked for in this order: the one given with `--config`, `./taslation.toml` in the folder it was run from, and `taslation.toml` in the state folder (`~/.taslation`,
or the place in the environment variable `TASLATION_STATE_DIR`); the first one found is read (with none, the defaults apply).
Put it in the state folder. `taslation doctor` shows which file was read.

A `taslation.toml` placed in the working directory or in this folder is read (optional):

```toml
translator_model = "auto"    # "auto": PLaMo 3 Translate 2B, or Qwen3.5 4B for Brazilian Portuguese and Turkish; or "taslation-plamo3-translate-2b" / "qwen3.5:4b"
translator_num_ctx = 16384   # the chat translator's context window; PLaMo has its own (8192)
target_language = "English"
uppercase = false            # scanlation-style capitals (Latin script only)
size_emphasis = true         # the part the original letters larger is set larger in the translation too, where it is found there
readable_font_size = 11      # a translation set smaller than this is flagged "small" for review (0 = never)
text_scale = 1.0             # the lettering size (0.5-2.0): 0.9 a tenth smaller, 1.2 larger where the page held it back (a book can have its own)
enforce_terms = true         # a translation that misses a rendering from the series dictionary is flagged "rendering"
spellcheck = false           # flag a word the dictionary does not know; its word lists (the pyspellchecker package) are an optional extra that TASlation does not install
take_columns_beyond = false  # dark bubbles: also read a column that goes on past the interior on the bubble's own black (a book setting too)
page_turn_wait_ms = 3000     # after a turn, a blank frame is looked at closely so long; a viewer behind other windows still blank then is raised once for a look
erase_mode = "fill"          # "fill": the bubble's own paper, flat or along its shading, within its outline;
                             # "inpaint": the same way, inpainted; "classic": the erase before 2026-10-30, byte for byte
art_erase = "auto"           # with "fill", lettering on the drawing is inpainted by LaMa once installed: "auto" at once where PyTorch has a CUDA GPU (else after the page is shown, on the CPU), "lama" at once also on the CPU, "off"
detect_model = "auto"        # the layout model first, the classical detectors add what it missed: "auto" (where art_erase runs at once), "on", "off" (the default of earlier versions)
translator_keep_alive = "5m" # how long the translation program runs after a request: "2h", "90s", seconds; "-1" never
                             # stops it, "0" stops it after every request
translator_device = ""       # "" where the check at the start puts it, "cpu" the processor only, "gpu" the GPU whatever it says
load_model_at_start = true   # TASlation starts the translation program at start, beside the OCR models; false: the first line to translate does
translator_window_cache = "auto"  # the cache of the model's whole window ("auto", "on"); "off": without it
engine_path = ""             # another llama-server.exe to translate with; "": the one in the folder engine
behind_read_ahead = "on"     # the next page turned past is read while the one before it is translated; "off": after it
warm_cut = "on"              # after the earlier lines are cut back, the next request's start is worked through at once, in small steps (GPU only); "off": not
wake_gpu = "on"              # the card kept ready while the viewer is in front (GPU only); "turn": woken at a turn only; "off": not
ocr_threads = 0              # CPU threads for the OCR model (0 = torch's default, one per core); while
                             # other programs keep the CPU busy, half the cores can be faster
ocr_runs_on = "auto"         # "auto": the OCR readers where the check at the start puts them (the GPU when they fit); "cpu"; "gpu"
gpu_short = "ask"            # the GPU's memory short at the start: "ask" (a box), or "processor" (what does not fit runs on the processor)
intel_gpu = "auto"           # EXPERIMENTAL, with PyTorch's build for an Intel GPU only: "auto" reads pages on it; "off" on the processor
amd_gpu = "auto"             # EXPERIMENTAL, with AMD's build of PyTorch for an AMD GPU only: "auto" reads pages on it; "off" on the processor
font_path = ""               # auto: the series dictionary's font where installed, then models/fonts per script, then system fonts
reuse_lines = true           # a short line translated before in the book or its series gets that translation again
see_through_indicators = true  # the right pane: the state, the pages left, the column of the pages, how far the page is
hover_delay_ms = 450         # the wait before a bubble under the pointer gives way to the original (0-3000; 0: at once)
role = "translator"          # at the start: "translator" (editing) or "reader" (Reader mode); a book keeps its own choice ("Start in Reader mode")
add_area_key = true          # the key of Add a place to translate (Insert at first) adds a text area while the viewer is in front (taken only then); false: that key stays the viewer's
update_check = "off"         # "daily": at the start, look for a new version at most once a day (check_update.py asks GitHub); "off": only Help > Check for updates...
```

The size of the dialogs' text can be changed with `ui_scale` (1.0 follows Windows' scaling; 0.5 to 3.0).
It acts on the dialogs only: the side panes follow the scaling of the viewer's monitor.

Every key is a field of `taslation/config.py:Settings`, and
`taslation.toml.example` lists all of them with their defaults. Settings that were removed (`review_pass`, `series_notes`,
`notes_pages_per_request`, `revision_flag_distance`, `revision_changes_only`, `ollama_prompt_style` and others) may remain in the settings file: it is still read as before, and they do nothing.
So may the settings of TASlation's former window (`see_through`, `next_page_key`, `prev_page_key`, `always_on_top`, `over_book`, `bubble_zoom`, `hover_shows`, `hover_reveal`,
`side_indicator`, `panel_font_size`): a settings file that still has them loads, they are left out, and the log says so in one line.
A key this version does not know (a misspelling, or a setting of a newer version) does not stop the start. That key is skipped, and TASlation names it once (without showing its value).
On the command line, it is shown as a warning every time. The old-named `~/.selftrans` folder (and the even older
`~/.cleantrans`) is moved to `~/.taslation` at the first start, and `SELFTRANS_*` environment variables
are still read when there is no `TASLATION_*`.

### Keys

TASlation has a few keys of its own, listed and changed in "Tools > Shortcut keys...". Every other key is the viewer's: TASlation takes no other key from it, and sends it none. At first they are:

| Action | Key | Works |
| --- | --- | --- |
| "Translate" (as the left pane's) | Shift+F2 | on the page |
| "Show translation" (the left pane's switch) | F2 | on the page |
| "Open the menu" | Ctrl+F2 | on the page |
| "Add a place to translate" | Insert | on the page (not with `add_area_key = false` in the settings file) |
| "Drop the chosen regions" | Delete | on the page, while editing with a region selected |
| "Undo" | Ctrl+Z | on the page, while editing with the translation shown |
| "Redo" | Ctrl+Y | on the page, while editing with the translation shown |
| "Undo" | Ctrl+Z | in "Find and replace" |
| "Redo" | Ctrl+Y, Ctrl+Shift+Z | in "Find and replace" |
| "Find" (back to the "Find:" box) | Ctrl+F | in "Find and replace" |
| "Copy format" | Ctrl+Shift+C | in the region editor |
| "Paste format" | Ctrl+Shift+V | in the region editor |
| "Region editor: save and go to the previous region" ("Previous") | Alt+↑ | in the region editor |
| "Region editor: save and go to the next region" ("Next") | Alt+↓ | in the region editor |

On a Mac the keys on the page are others (⌃⌥ with a letter): "On Linux and macOS (experimental)".

A key on the page is TASlation's only while the viewer is the window in front and not minimised (and, in a browser, shows the book's tab); while another program or a dialog of TASlation's is in front, it is the viewer's or that window's like every other key.
It is taken with exactly its modifiers: Shift+Insert and Ctrl+Insert stay the viewer's while Insert is TASlation's, and Shift+F2 is not F2.
The keys on the page at first are among those the browsers leave alone: the F2 family, and Insert and Delete alone (the browsers use F1, F3, F5, F6, F7, F10, F11 and F12 themselves).
"Undo" and "Redo" have the keys every editor has, Ctrl+Z and Ctrl+Y, and TASlation takes them only while you edit the page with the translation shown: in Reader mode, or with the translation hidden, they are the viewer's.
While you edit, they are TASlation's whether or not there is anything to take back (the right pane then says "Nothing to undo."), so that the key does not change hands as you make and take back changes. Ctrl+Shift+Z is not taken on the page.
A menu entry whose action has a key on the page names it at its right ("Translate" in the taskbar button's menu, "Show translation" in "View", "Undo", "Redo", "Add a place to translate" and "Drop the chosen regions" in "Edit").
"Open the menu" opens the taskbar button's menu (the left pane's controls, then the seven groups as cascades; see "The side panes") at the left pane, level with "File", or at the pointer while the left pane is not shown.
Go through it with the arrow keys and Enter, or with an entry's underlined letter (in a language written in Latin, Greek or Cyrillic letters); Esc closes it.

A key in a dialog works while that dialog has the keys, and a text box keeps the keys it edits with: Ctrl+A, Ctrl+C, Ctrl+V and Ctrl+X in a box select, copy, paste and cut its text, and in a box of several lines (the region editor's translation, which has an undo of its own) Ctrl+Z, Ctrl+Y and Ctrl+Shift+Z take back and redo its typing.
The region editor's buttons name their keys ("Previous (Alt+↑)").

"Tools > Shortcut keys..." lists every action with its key and where it works. Choose a row and "Change key..." (or double-click the row, or press Enter), then press the new key (Esc gives it up);
"No key" leaves the action without a key, "Default" gives it back its key above, and "Reset all" gives every action its key above.
Where the settings file has `add_area_key = false` (an earlier version's "View > Appearance..." wrote it), the key of "Add a place to translate" stays the viewer's whatever it is, and the list shows "(off in the settings file)" after it; without that line it is TASlation's again from the next start.
A key that cannot be the action's is refused, and the line under the list says why: never Esc (it closes the dialogs) nor the key of another action in the same place
(a key on the page may also be a dialog's, since it is never taken while a dialog of TASlation's is in front: the page's "Undo" and that of "Find and replace" are both Ctrl+Z);
in a dialog, a key with Ctrl or Alt, or an F key, but not Tab, F10 or Alt+F4 (Windows' own) nor Ctrl+A, C, V or X (the text boxes');
on the page, F2, F4, F8, F9 or F13 to F24, Insert or Delete, alone or with Ctrl, Shift or Alt, but never Ctrl and Alt together (that is AltGr, which types characters on many keyboards),
nor Alt+F4, Ctrl+F4, Ctrl+Insert, Shift+Insert, Shift+Delete, Ctrl+Delete or Ctrl+Shift+Delete (the browsers' and the text boxes'); "Undo" and "Redo" may also have their own Ctrl+Z and Ctrl+Y back.
A change applies at once: a key on the page within a moment, in "Find and replace" while it is open, in the menus the next time one opens, and in the region editor the next time it opens.
The keys that differ from those above are saved in `shortcuts.json` in the state folder. Where that file cannot be written, the dialog says so, and the keys apply until TASlation closes.
A key an earlier version saved there still applies where this version allows it for that action; one it does not allow leaves that action without a key until you give it one, and the keys of actions this version no longer has are left out.

Windows gives a key to one program at a time. Where another program holds a key on the page already, the key does nothing in TASlation, and the menus and the list of "Tools > Shortcut keys..." show "(not available)" after it
(choosing its row there says that another program holds it; TASlation cannot tell which); no box comes up. The left pane and the menus still do the action, and the key is tried again each time the viewer comes in front.
To use it, give the action another key, or close the program that holds it.

### The OCR models and their licence

The lettering on the page is read by three OCR models (about 700 MB in all). manga-ocr-charspot-small finds and reads the characters one by one;
it is strong on long lines, but it also tries to read something from drawings with no text. So TASlation first checks this model's confidence
(the product of the mean likelihood of character centres and the mean certainty of telling the characters apart; `ocr_min_confidence`, 0.65 by default),
that the text is at most three times the page's usual character size, and that it has 2 characters or more; what fails is treated as not text.
That is why a line of a single character is skipped. In that case, add the region by hand ("Edit > Add a place to translate", or Insert). A region added by hand
is never put through this check.

A region that passes the check is also read by manga-ocr-nar-small. If the two readings are the same, that reading is taken. If not, manga-ocr-base-CPT reads it too,
and of the three, the reading closest to the other two is taken (on a tie, charspot, then nar). When all three differ widely,
the line is flagged "TASlation may have misread the Japanese" for review. A region added by hand is read by all three models.

The weights of all three models are licensed **CC BY-NC-SA 4.0**, **for non-commercial use only**. TASlation's code is MIT, but
reading pages needs these models, so using TASlation requires agreeing to these terms. `install.cmd` shows the terms and
asks for your agreement once; if you do not agree, it ends without installing anything (`-Yes` does not count as agreeing either). The weights are not in the repository,
and the application never downloads them. Only `setup_models.py` downloads them.

`setup_models.py` shows the progress of large files in percent and MB. When the connection breaks partway, it continues from where it broke, up to 3 times in the same run
(when the server honours HTTP Range; if not, it starts that file again). For the OCR models, the page models
and the fonts, a failure leaves the partial file (`.part`), and the next run fetches the rest. A file completed this way, too,
is put in place only after the checksum of the whole file has been checked. The translation model's file, on a failure or a cancellation, has its partial file deleted too
(because an installation from TASlation leaves nothing behind); only `install.cmd`, which tries a failed download 3 times and then stops, keeps it, so that its next attempt or run goes on from there. A file the server refused or no longer has (HTTP 401, 403, 404, 410) is not fetched again,
and the script ends with exit code 5 (running it again would not help, so it tells you to update TASlation or to see the project's issues page). When winget installs Python, your Y to the question is passed on to winget
as agreement to its terms of use (`--accept-source-agreements --accept-package-agreements`; this is said before the question).

If an earlier installation has only manga-ocr-charspot-small, TASlation works with that model alone. The right pane says so in one line, under the column of pages,
and it is not an error. Running `install.cmd` installs the other two.

TASlation 2.2.1 and earlier read with manga-ocr-base-CPT-flex as the third model. After an update, `install.cmd` asks for your agreement to
the same terms once more and downloads manga-ocr-base-CPT (about 450 MB); until it is there, TASlation reads with manga-ocr-base-CPT-flex
as before (`taslation doctor` says so). The folder `models\manga-ocr-base-CPT-flex` is left as it is, for going back to the earlier version
(`update.cmd -Back`); you may delete it (about 440 MB).

On the CPU, the OCR models share the `ocr_threads` setting. When the CPU is busy with
other work, setting `ocr_threads` to half the number of cores can make it faster.
The third OCR model reads only a few lines a page; where the three read is in the next section.

### What runs on the GPU

With an NVIDIA GPU, TASlation checks once, as it starts, whether the card's memory holds everything its settings put there.
It counts the translation model whole (with its window cache when it has one, below), the three OCR readers (`ocr_runs_on`), LaMa and the layout model when they are used (LaMa needs more on a screen taller than 1440 pixels, where the lettering is larger in pixels) and PyTorch's own memory, against the card's whole memory, with about 500 MB of it left free. What other programs hold is not counted.
When it does not all fit, the third OCR reader (manga-ocr-base-CPT) reads on the CPU first, without asking: it reads only a few lines a page, and earlier versions always read it there. The box below comes only when the rest does not fit either.
Those 500 MB are what the graphics driver keeps free (with less, it moves the memory of a program that is not computing just then into the computer's RAM, and that program waits for it at its next turn).
The same card with the same settings is judged the same at every start.
The translation model is counted as the translation program was measured to take with it on the GPU, the model and its cache together.
The check comes after the legal notice, while the viewer is being chosen, before the translation program starts and before any model is loaded. It asks nothing over the network (the figures are this computer's card's and TASlation's own).
With `translator_device = "cpu"` in the settings file the translation model is not counted, as it runs on the processor; with `"gpu"` it goes on the GPU whatever the check says.

When it all fits, the models load in the background while you choose the viewer (and give the book's name, when it is asked for). The right pane says "Loading the models..." from the start until they are all there. A page shown before that waits until what it needs is there, and is read then.
With `load_model_at_start = false`, the translation model loads at the first page that needs it, but its room is counted at the start all the same.
Everything stays where it was put for the session: nothing is looked at again, and nothing moves.

When it does not fit, a box comes before anything loads, once the viewer is chosen (and the book's name given, when it is asked for): it never comes over those dialogs, nothing is read until it is answered, and over the viewer it leaves the keys to the viewer until you click it. It says: "The GPU's memory is N MB too small for all of TASlation's parts. Part of the work can run on the processor instead, which is slower." Under that, it says what would run on the processor.
"Start on the processor" (Enter) starts with only what does not fit on the processor: the OCR readers first, then LaMa, then the layout model, and the translation model last. "Quit" (Esc, or closing the box) closes TASlation. As the check counts only the card's memory and TASlation's own parts, checking again would come to the same answer, so the box does not offer it.
The order puts first what loses the least time: the OCR reads beside the translation (a page about 1.2 s on the CPU, about 0.6 s on the GPU), LaMa erases only lettering on the drawing (about 1.7 s a place on the CPU, about 0.2 s on the GPU), the layout model works on every page before its first bubble (about 0.5 s a page unit on the CPU, about 0.06 s on the GPU), and the translation model translates about four times slower on the CPU.
With "Do not ask again on this computer" ticked, the next starts do so without asking (`gpu_short = "processor"`; the box "When the GPU's memory is short at the start, start with part of the work on the processor without asking" in "Tools > System..." is that setting).
"System" ("Tools > System...") then says, under its list, by how much the start was short and what runs on the processor this session.
On a 6 GB card with the default settings (PLaMo, both page models, a screen up to 1440 pixels high), everything goes on the GPU, and at their peak TASlation's parts leave about 1.9 GB of the card (about 1.6 GB with a taller screen): other programs can use that less the 500 MB before the driver begins to move memory. On a 4 GB card the box does not come: the third OCR reader reads on the CPU, the first two read on the GPU a little slower, and everything else goes on the GPU. The larger translation model (Qwen3.5 4B) goes on a 6 GB card with everything else too, but leaves only about 730 MB of it: about 250 MB for other programs.

A computer without an NVIDIA GPU never sees the box. Neither do the `taslation` commands and the developer's tools, which cannot ask: they do as "Start on the processor" does.

Experimental: with PyTorch's build for an Intel GPU, which the installer offers on a computer with an Intel Arc GPU and no NVIDIA GPU (docs/INSTALL.md), the OCR readers, LaMa and the layout model can run on that GPU. The project has not tested this on an Intel GPU.
As it starts, TASlation computes once on it; when that fails, or the GPU does not say its memory, everything reads on the processor, as without it. The check above counts the GPU's whole memory as PyTorch says it, and what does not fit runs on the processor without the box; the translation model is counted there but never moved.
A part that fails on that GPU, whatever the error, goes on on the processor for the rest of the session, and the log says why. "System" shows the GPU's name with "experimental" in the rows that run on it. `intel_gpu = "off"` keeps the pages on the processor.
The same goes, just as experimentally, for AMD's build of PyTorch, which the installer offers on a computer with an AMD GPU of its list and no NVIDIA GPU (docs/INSTALL.md): it comes from AMD's own server as a preview, and the project has not tested it on an AMD GPU. It is checked, counted and fallen back from as above, and `amd_gpu = "off"` keeps the pages on the processor.
On either GPU the OCR readers run without the CUDA graphs, the card is not kept ready between pages (`wake_gpu`), and a page has the processor's time budget.
`ocr_runs_on`'s `"cpu"` and `"gpu"`, and `translator_device`'s, put those parts there whatever the room. With a part put on the GPU that way, the start never asks: it starts as the settings say and shows in "System" by how much it is short.

The memory other programs take is theirs: TASlation does not count it, at the start or later. On Windows a card used past its memory gives no error; it gets slower, because the driver moves memory to and fro and the reading and the translation wait for it (on the 6 GB card a request began 0.2 to 0.5 s later, and with another program computing on a card it had filled, the OCR read more slowly than on the CPU and some requests to the translation model got no answer). "System" still says GPU meanwhile. Close the other program.
When a part fails on the GPU (its memory runs out, a CUDA error), it goes on on the CPU until the session ends, the page comes out as usual, and "System" says so. The readings are the same on both.
While the translation model answers (the next page of a spread is read meanwhile, for one), the OCR readers on the GPU go on reading there (the first two about 0.02 to 0.05 s a line; on the CPU meanwhile, shared with the page's other work, about 0.2 to 0.5 s). Only when a part was put on the GPU by a setting and the start was short of memory do they read on the CPU meanwhile.

The translation program (llama.cpp's server, which TASlation starts itself) has the translation model in memory while it runs. TASlation starts it at its start, while the OCR models load (`load_model_at_start = true`, the default,
in the settings file), so the first page to translate does not wait for it (a start took 2 to 5 seconds with the model's file in Windows' disk cache, about 16 seconds from a cold disk). Nothing is shown for this start,
and when the translation program or the model is not installed it does nothing (the first page that needs the model says what is wrong, as before).
With the setting off, and for the `taslation` commands, it is started when a line that needs translating comes up
(the right pane says "Loading the model..." while the page waits for it). It is not started for a page whose translations are in the cache. It runs for
`translator_keep_alive` ("5m" by default) after the last request (or after the start), then is stopped; with `translator_keep_alive = "0"` nothing is started at the start, and it stops after every request. While you read on through untranslated pages, each request
extends this, so it is not started again for every page. When TASlation quits, and at the end of a run of a `taslation` command, it is stopped at once.
With `translator_keep_alive = "-1"` it is started at the start, before the OCR models, and is not stopped while TASlation runs.
While you read a page and nothing is being translated, TASlation has the translation program compute the beginning of the next page's first request (the series dictionary and the earlier lines that request starts from) when it does not hold it already, as after the earlier lines were cut back to the newest: the next untranslated page you turn to does not wait for it (a second or so).
It sends what that request would send and keeps nothing of the answer, so the requests are what they are without it; as when the translation program computes a request from another starting point, the model can word a line slightly otherwise (on a test set about one line in ten, with about the same score). It shows nothing, is done only while the model is on the graphics card, and stops as soon as you turn.

The translation program listens only on this computer (127.0.0.1), on a port chosen anew at each start, and answers only requests that carry a key TASlation makes anew at each start. It is started offline, with nothing that fetches, and its window is never shown.
TASlation writes down that it started it in `engine-started.json` in the state folder (the process's number, its program, when it started, its address and the TASlation processes that use it; no text of a book), and its output goes to `engine.log` in the state folder, made anew at each start (the model's loading and timings; no line of a book).
When you quit TASlation, or when a `taslation` command that translated ends, it stops the translation program, except while another TASlation still uses it. When TASlation crashed and left it running, the next TASlation takes it over when it serves the same model in the same way, and otherwise stops it.
When a message such as "The translation program did not start" tells you to restart your PC, that is to end for certain a translation program that stopped answering. "Start translator again" in "File" tries once more first.

It runs the translation model all on the GPU or all on the processor. On the GPU it gets a smaller cache of the model's context (`q8_0`) on a card of 6 GB or less, and with the Vulkan build on any card; elsewhere, and on the processor, the usual one (`f16`).
It also keeps the cache of the translation model's whole window, so that each request goes on from the one before instead of computing its whole prompt again (with PLaMo 3 Translate 2B, measured on 2026-12-01: about 50 ms instead of 750 ms a request),
and 256 MB of earlier requests in RAM. The model takes about 130 MB more GPU memory with it (220 MB with the usual cache). The setting `translator_window_cache` in the settings file decides: `"auto"` (the default) or `"on"` uses both, `"off"` neither.
The check at the start counts the translation model with its window cache (the start of this section). What the translation program got is in the log, one line each time it starts,
and in the report's `server` line ("Reporting a problem").

When the translation program cannot use the GPU (it ends as it starts there, or its log says it found no GPU it can use), it is started again on the processor, and for the rest of the session it translates there: no start on the GPU again.
The right pane says so once, and "System" says why under "This session".
When the reason is the graphics driver (a driver older than the build of the translation program needs: measured with NVIDIA's driver 610.88, while 621.47 works), a dialog says so once at the start of the session that found it,
after the viewer is chosen and the book's name given: "The graphics card could not be used for translation with the graphics driver installed.", the installed driver's version, the advice to update the driver (NVIDIA's, with the NVIDIA app or from NVIDIA's driver download page; for another maker's card, from the card's maker), "Until then, translation runs on the processor, which is slower.", and the reason in small grey letters.
"Continue on the processor" (Enter, Esc, or closing the dialog) goes on with translation on the processor; "Quit" closes TASlation. Once the driver is updated, start TASlation again: the GPU is tried anew at every start.
`taslation doctor` says the same in its lines ("Reporting a problem").

The translation program comes in one of two builds on Windows, which the installer chooses for the computer (docs/INSTALL.md, "Installation"): the Vulkan build with a GPU of any maker (NVIDIA, AMD, Intel, ...), with TASlation's build of its `ggml-vulkan.dll`, else the CPU build. On Linux it is one of three: the CUDA build with an NVIDIA GPU, the Vulkan build with a GPU of another maker, else the CPU build.
"System" says which under "Release" and "GPU support" (the translation program's group, "Settings"), and so does `python setup_models.py --check`.
With a GPU of another maker than NVIDIA, translation runs on it through the Vulkan build with no check of its memory, and on Windows the OCR, LaMa and the layout model run on it through Vulkan too, where the GPU's memory holds them and each passes TASlation's check on the computer: the same results as on the processor, and faster. A model that does not pass runs on the processor. `ocr_runs_on = "cpu"` keeps the OCR there. The project has not measured TASlation on such hardware.
With `translator_device = "cpu"` in the settings file, translation stays on the processor: for a GPU that translates more slowly than the processor, as a GPU built into the processor may.

### The translation program: checking, updating and uninstalling

`taslation doctor` (in PowerShell in the folder that holds `install.cmd`: `.\.venv\Scripts\taslation.exe doctor`) checks the translation program as a command that translates would use it. Its lines on it:

* `Translation program: <its path>`, or `Translation program: MISSING (llama-server.exe under <folder>) -> run install.cmd again`;
* `  translation model '<name>' for <language> (translator_model "auto"): installed`, or `NOT INSTALLED -> run install.cmd again` in place of `installed` (`configured` in place of the language when `translator_model` names a model);
* `  translating with '<name>' for now` when Qwen3.5 4B stands in for a PLaMo not installed, and `  installed: ...`, the translation models installed;
* `  answers: '<name>' on the GPU, started in 3.2 s` (or `on the processor`), then `  (it was not running: it was started for this check, and is stopped again when the check ends)`; for a translation program another TASlation runs, `(started by another TASlation)` instead. Or `  it did not start: ...` with the reason;
* `  the GPU could not be used: <reason>` when it could not, followed, where the graphics driver is the matter, by `  -> update the NVIDIA graphics driver (with the NVIDIA app or from NVIDIA's driver download page), then start TASlation again` (for a card of another maker, `  -> update the graphics driver of your graphics card (from the card's maker), then start TASlation again`).

The installation's final check runs the same check.

The update from TASlation 1.x to 2.0.0 or later moves the installation from Ollama to the translation program once, and cannot be undone. Before anything is changed, the update says what it removes (TASlation's models in Ollama, and Ollama itself when TASlation's installer had installed it) and what it downloads, and asks once (Enter is No); a No leaves 1.x as it was.
Your other models in Ollama stay, an Ollama that was there before is removed only after a Yes to a question of its own, and Ollama's model folder is never deleted (docs/INSTALL.md, "Updating from TASlation 1.x").
Between versions from 2.0.0 on, `update.cmd -Back` goes back to the version before, with the translation program the update replaced. It never puts 1.x back over 2.0.0 or later: it then says why and changes nothing.

`uninstall.cmd` removes the translation program (the folder `engine`) and the translation model (in the folder `models`). It never removes Ollama or its models: on a computer where they are still there from TASlation 1.x, its last lines say what is left and how to remove it (docs/INSTALL.md, "Uninstalling").

### Trying it without a book

`.\.venv\Scripts\python.exe tools\fake_viewer.py`, run in PowerShell in the folder that holds `install.cmd` (`python tools/fake_viewer.py` in a source checkout), opens a stand-in viewer that shows synthetic test pages (left arrow for the next page, pressed in its window).
Choose the window titled "Fake Viewer" in TASlation and turn its pages there: you can check that capture, translation
and the lettering over it all work.

### The error log and "Copy details"

TASlation records errors in `log.txt` in the state folder (when it grows large, it moves on to a next file, and the oldest are deleted, so it is about 1 MB in all).
It writes the environment at start (TASlation's version and date, Python, Tk, Windows, torch and the graphics card), the names and values of settings changed from their defaults,
warnings, and errors with where they happened (the program's file name and line).
It does not write the page's text, OCR results, translations, book titles or window titles. For file locations, it writes only the state folder and the models folder, by name (`<state dir>` and the like),
and replaces the file names beyond them, and any other place, with `<path>`. Quotations in error messages, and characters that are not ASCII (Japanese and so on), are replaced with `…`.

"Copy details", in "Help > About TASlation" and on the screens that report an error, puts the same content (environment, changed settings, the last error) on the clipboard,
with the offline guard's state added (on or off, the address of the translation program on this computer it can reach, and how many connection attempts it blocked).
Paste it when you report a problem. It sends nothing anywhere. On the screen shown when it could not start, too, "Yes" copies it.

### Reporting a problem

"File > Copy a report" puts a report of the page on show on the clipboard, ready to paste where you ask for help (an issue, a message).
It holds numbers and states only: no text of the page, no title of a book or of the viewer's window, none of your file names and no pictures, and its first line says so.
Nothing is written to disk and nothing is sent anywhere; you paste it yourself. After copying, the right pane says how many lines went to the clipboard.

It is plain text between two lines of three backquotes, in sections with English names whatever TASlation's language (`[region 3]`, `[page]`, `[screen]`, `[panes]`, `[program]`, `[log]`), each a list of `key = value` lines, the most important first:

- the regions: each one's number (as its plate shows it and as the region editor counts it), state, kind, box in the frame and on the page and its distance to the page's edges, how many characters were read and how sure the readers were, the translation's length and flags, the lettering's size and what it could not do, how it was erased and how many dark pixels of the original the erase left inside it (`dark_kept`), its pieces on the lettering's window and whether its lettering shows now and, when it does not, why (`differs:top`, for example: the pixels round it at the top changed since the page was read);
- the page: its key as the log names it, its size, single page or spread, from the cache or read now, the regions by state, how many of those lettered show, the times of the page jobs (started, first request, first line lettered, finished or cancelled and why) and the translator's requests;
- the screen: the monitors, the viewer's window (a browser or an app, never its name), its place, DPI and state, whether it is in front and what covers it, the capture, the frames per second and what the frames were lately, the capture area, the page box at rest, the band where bars never come and the bars;
- the side panes and the lettering's window: where each shows, or why it is hidden and for how long; since the viewer was chosen, how soon each pane first showed and how long it was hidden for each reason; for a window over the viewer that hid a pane, its kind of window and its program, never its title; whether the lettering takes the mouse, TASlation's keys on the page, the last changes of the window in front;
- the program: its version and commit, Python, Windows, torch and the GPU with its memory free, the languages, the mode, the models and where each runs, how many short lines this session reused, the seconds a page each stage took, the translation program (the model, the GPU or the processor, the context, the cache, whether it has the window cache, how long it took to start, and why the GPU could not be used when it could not), the offline guard, the settings changed and the last error;
- the log: the kinds of warnings and errors of this session and how many, without their values.

Under it, "File" has "Copy a report of the chosen regions" (those first and in full) and "Copy a report with this region's text", greyed until regions are chosen while editing (the second, until one alone is).
In the region editor, "Copy a report of this region" does it for its region; check "With this region's text" first to add that region's Japanese and translation. No other region's text goes in, and never a title.

## On Linux and macOS (experimental)

TASlation for Linux and macOS is experimental in 2.8.0. It was verified on GitHub's hosted machines only, on the processor: it has not yet been run on a real Linux PC or a real Mac, nor on their GPUs. Windows is the system TASlation is verified on.
docs/INSTALL.md ("Linux (experimental)", "macOS (experimental)") says how to install it, what it needs, and what has been verified and what has not.
The window, the panes, the menus, editing and the settings are as this manual describes them for Windows. This is what differs:

* **Starting and quitting.** On Linux, "TASlation" in the desktop's applications menu, or `./TASlation.sh` in the folder. The window needs an X11 session with a compositing manager, or a Wayland session (the next item).
  On macOS, `TASlation.command` in the folder (TASlation runs in its Terminal window, and closing that window quits TASlation), or TASlation.app (experimental). "File > Quit" quits TASlation on both.
* **Under Wayland.** When you choose the viewer, the desktop asks in its own sharing dialog what to share: choose the viewer's window, and, where the dialog offers screens too, the screen the viewer is on unless the viewer is to fill the whole screen. TASlation reads the page from the shared window only. The shared screen's picture is used only to find where the viewer's window is on the screen, so that the translation is shown over it: it is compared in memory and dropped, never read for its text, kept or written anywhere. Without a shared screen, TASlation reads the viewer while it fills the whole screen. While the viewer's window is not found on the shared screen (moved, covered, on another screen), the translation is hidden and the window says why. The desktop may keep your choice so that the dialog does not come again; `taslation windows --forget-share` forgets it.
  Under Wayland TASlation sees neither the keys nor the pointer over the viewer: it follows the pages by the viewer's picture, the original of the bubble under the pointer is not shown, and TASlation's keys work only after a click on one of its panes or on the translation (on GNOME not at all: use the buttons and the menus of the left pane).
  When you move the viewer's window just after the translation on it changed, the translation can stay at the old place for up to about half a second. A window partly off its screen is not found.
* **Reading the viewer.** On Linux in an X11 session the viewer's window is read through the X server; on macOS through ScreenCaptureKit, which needs the permission "Screen & System Audio Recording" ("Screen Recording" on macOS 14), and the keys on the page and the look at the window in front need "Accessibility".
  macOS gives both to the program TASlation runs in (docs/INSTALL.md, "The two permissions of macOS"); until it has them, the window says which one lacks.
* **The way to the menu**, which is the taskbar button on Windows ("The side panes"): on macOS, a click on TASlation's icon in the Dock; on Linux, the entry "TASlation" in the desktop's panel or window list, which stands for TASlation's window and is kept minimised (its "Close" quits TASlation).
  Where the window manager does not keep that entry minimised, the key of "Open the menu" is the only way, and the note of the left pane with no room beside the page says to make the viewer's window wider.
* **Keys.** On Linux in an X11 session, as on Windows (under Wayland, as the item above says). On a Mac, which has no Insert key, whose F keys are the brightness and the sound unless Fn is held, and where Command is every program's own, the keys on the page are Control and Option with a letter:
  "Translate" ⌃⌥T, "Show translation" ⌃⌥S, "Open the menu" ⌃⌥M, "Add a place to translate" ⌃⌥A, "Drop the chosen regions" ⌃⌥D, "Undo" ⌃⌥Z and "Redo" ⌃⌥⇧Z, in the places the table of "Keys" gives.
  "Tools > Shortcut keys..." changes them; a key on the page there is a letter with ⌃⌥, with ⇧ or without. VoiceOver, while it is on, and a program that took the same combination for itself have it first. The dialogs' keys are as in "Keys", with the Control key (⌃), named with a Mac's symbols.
* **Saved files.** In place of Windows' data protection, the saved files are sealed with AES-256-GCM under a key the system keeps for your user: on Linux in the desktop's keyring (the Secret Service: GNOME Keyring, KDE Wallet, KeePassXC), on macOS in the login keychain.
  As on Windows, there is no passphrase, a program running as your user can open them, and copied to another computer they cannot be read; the key deleted from the keyring or keychain, they can no longer be opened.
  Where no keyring or keychain answers (none running, or a locked one), TASlation saves nothing with text of a book: the session's translations stay in memory and are gone when it closes, and the files saved before stay as they are. The window says so once, and `taslation doctor` prints `Saved files: CANNOT BE PROTECTED here` with what is needed.
  A file saved on one system opens there only: translations move between computers, and between Windows, Linux and macOS, with an export to a mangamod file ("The translation cache and backups").
* **Files and folders.** The data folder is `~/.taslation` on every system (the log is `log.txt` in it). The program is `.venv/bin/taslation` in the folder, and the translation program `llama-server` in `engine`.
  "Delete" in "File > Translation bookshelf..." moves the files to the trash (the desktop's trash on Linux, the Trash on macOS).
* **Colours.** "As the system is set" (in place of "As Windows is set") follows macOS's light or dark appearance, and on Linux the desktop's (the colour scheme of the desktop portal, the GTK theme and settings, or KDE's colours); where none can be read, the choice is "Light" or "Dark".
* **The GPU.** On Linux, an NVIDIA GPU is used as on Windows ("What runs on the GPU"); with another GPU, translation runs on it through the Vulkan build and the pages are read on the processor.
  On a Mac the GPU uses the Mac's memory, counted at the start as the smaller of what Metal gives as its working set and two thirds of the memory; translation runs on it through Metal, and the OCR readers through PyTorch's MPS where its check at the start allows it.
* **Updating.** "Update now" runs `update.sh` in a terminal window; `./update.sh` and `./update.sh --back` in the folder do it by hand (docs/INSTALL.md).
* **Checking that it works offline.** The commands below are run in a terminal in the folder as `.venv/bin/taslation doctor` and `.venv/bin/taslation audit tests/fixtures/sample_page.png --translator echo`.

## Checking for yourself that it works offline

What the guard covers is TASlation's own process: the one the Start menu starts (`taslation gui`) and every `taslation` command. Before anything heavy is loaded, it makes every connection and every name lookup fail
unless it goes to this computer (loopback) on the port of the translation program TASlation started (chosen anew at each start; before the translation program starts, no port at all), and it tells the libraries that load models to stay offline.
It does not cover other programs. The translation program, which does the translating (llama.cpp's server, `llama-server.exe` in the folder `engine`), is a program of its own: TASlation starts it on 127.0.0.1, offline (`--offline`) and with no option that fetches anything or saves a prompt,
gives it the translation model's file, asks it to translate the lines TASlation sends (`/completion`, `/v1/chat/completions`, `/health`, `/props`) with a key made anew at each start, and stops it when it no longer uses it.
What else the translation program does is not under TASlation's control.
The downloader (`setup_models.py`, which TASlation and the command line run as a separate process when you agree to download a model) and the installer (`install.cmd`, which `update.cmd` also runs) run without the guard: they download.
The third is `check_update.py`, the program that looks for a new version: TASlation runs it as a process of its own when you choose "Help > Check for updates..." and, when you turned on the look at the start, once a day;
`update.cmd` runs it when it is asked to look for and download a new version. It runs without the guard too, and the TASlation package never imports it.
It asks GitHub's three hosts only: raw.githubusercontent.com for the first 16 KB of `CHANGELOG.md` (a Range header asks for that part only, so the request stays this small however long the file grows), and github.com for that version's ZIP, with an HTTPS GET
(the ZIP is tried up to three times when a download breaks off or what came is not a whole ZIP, every entry of it read back: a broken one is downloaded whole again); github.com sends the ZIP on to codeload.github.com. Sent on to any other address, it stops without asking there.
Besides the plain headers HTTP needs and that Range header, it sends only a fixed User-Agent (`TASlation-update-check`): no query string, no cookie, not the installed version, nothing about this computer or your books.
GitHub sees the IP address and the time, as any site you open does. It uses no proxy.
TASlation's own process connects nowhere for it, so what `taslation audit` lists of TASlation's own connections is the same with it.

With an installation made with `install.cmd`, TASlation's program is `.venv\Scripts\taslation.exe` in the folder that holds `install.cmd`; it is not on PATH.
Open PowerShell in that folder (with the folder open in File Explorer, type `powershell` in the address bar and press Enter), then:

1. `.\.venv\Scripts\taslation.exe doctor` prints, among its lines,
   `Network guard: ON (loopback:none yet only; 0 attempt(s) blocked)` (the line comes before doctor starts the translation program for its check, so no port is allowed yet).
   In TASlation, "Copy details" in "Help > About TASlation" copies the same state, as a line `Offline guard: on; ...` with the translation program's port once it has started. The right pane shows something
   only when the guard has blocked an attempt to connect (it then stays until you quit TASlation).
2. `.\.venv\Scripts\taslation.exe audit tests\fixtures\sample_page.png --translator echo`
   runs detection and OCR on a sample page that comes with TASlation, with a stand-in translator that sends nothing, and lists every network connection the process made.
   Under `--- network audit ---` it says `allowed calls: none (no network call at all)` and `blocked attempts: none`.
   Its last part, `--- saved files (at rest) ---`, counts the saved files with text of a book in the data folder and ends with `plain files with text of a book: none` when every one is protected; it changes nothing.
3. The same command without `--translator echo` translates the page with the translation program (starting it, and stopping it at the end):
   the allowed calls listed are lookups of and connections to `127.0.0.1` on the translation program's port only (for the looks that it answers, and the page's requests).
4. Turn off Wi-Fi or unplug the cable, and use it as usual. The translation program goes on answering, and the OCR models and the page models
   are loaded from `models\`.

From a source checkout with the development tools (`pip install -e .[dev]`), the tests check the guard and the protection of the saved files:
`python -m pytest tests/test_netguard.py -q` (name lookups, direct connections, UDP and a loopback port other than the translation program's are refused, and a subprocess using the raw socket module is stopped by the audit hook)
and `python -m pytest tests/test_protect.py -q` (with Windows' data protection, in a temporary folder).

`docs/OFFLINE_VERIFICATION.md` records the procedure and the results of the checks made during development.

## How it works

See `docs/ARCHITECTURE.md` for the details. In outline: a page on the screen is identified by a 320-bit perceptual page fingerprint (one page at a time for a spread; the fingerprint is taken over the inked area on that page's paper, and in a viewer with a dark background, the page's large bright part and what lines up with it are taken as paper; any text in the area is treated as belonging to the page above, below or beside it),
and if it is in the cache, the saved translations are laid over the live page. If not, it detects the text (with the layout model and OpenCV's classical detection where the inpainting runs, with OpenCV alone elsewhere), runs the OCR,
translates with the translation model, through the translation program TASlation starts (with the series dictionary and the pages just before as context; PLaMo one line at a time, Qwen once per page), erases and letters, and saves the translations in the cache.
The program's icon is drawn by `tools/make_icon.py`
with Pillow alone and kept in `taslation/ui/assets/`. Run it again if you change the drawing.

## Limitations

* Where the inpainting runs (by default, a computer with an NVIDIA GPU that PyTorch can use with CUDA and both page models installed; `detect_model` and `art_erase` in the settings file), the layout model finds the lettering first and the classical image processing adds what it missed; elsewhere detection is classical image processing alone.
  The classical detection covers closed bubbles and boxes (bright and dark alike; dark bubbles, and light lettering on dark parts, are lettered in white)
  and dialogue and sound effects written straight on the page. For text written straight on the page, only the letters and the bright background around them are erased; the drawing next to them, fine lines and halftone dots included, is kept,
  and the translation is set in the space that is freed. When the drawing is close, the translation gets smaller, and small bits of drawing mistaken for parts of letters are erased with them.
  Text that runs into busy drawing of the same darkness is missed by the classical detection. With `translate_sfx = false`,
  hand-drawn sound effects are left as drawn. The layout model, its licence and what its card says of its training data are in `docs/THIRD_PARTY.md`.
  A bubble the layout model found and the classical detection could not outline has its translation set on the paper closed round its lettering, inside the bubble's outline, where there is such paper; elsewhere in the box the model found. Inside the outline, the translation of a narrow bubble is smaller.
  A bubble the layout model found whose lettering runs into its outline (a hand-lettered cry with strokes as wide as the bubble) is erased over all of its paper, large strokes included, and its translation is set across that paper; the outline, the tail and the drawing outside stay as drawn. The very tip of a stroke drawn into the outline may stay, and a bubble whose outline is open, or whose paper is mostly hidden by the lettering, is handled as before.
* Bubbles that touch or overlap and form one white area are cut apart where they narrow, or where the outline turns sharply inward from both sides, and each is translated on its own.
  This also holds when the two texts sit offset from each other, as long as they are set further apart than the lines within each.
  A single bubble with two sets of columns stays one region (`split_joined_bubbles`, which can also be changed in the book's settings).
  Where the boxes of two regions overlap, each translation is set in the part nearest its own Japanese, so no two translations run over each other; pages from the cache get this as they are shown.
  Pages cached by an earlier version hold only one translation for a pair of touching bubbles, so translate them again with the circular arrow (not using the cache).
* OCR accuracy hardly depends on the size of the letters (clean vertical text reads as well at 12 px as at 28 px,
  and enlarging the crop changes nothing). What lowers the accuracy is text on screentone, decorative typefaces, and regions that are not text at all; these are problems of detection.
* Erasing stays inside the bubble's outline and paints with the bubble's paper colour (cream and shading too), so
  it does not paint over thin outlines broken by anti-aliasing (on the test volume, the pixels changed outside bubbles fell from 67,624 to 19,882,
  and the pixels of broken outlines from 13,398 to 166). `erase_mode = "classic"` brings back the earlier way of erasing.
  Letters drawn into the outline itself, parts without a clear outline (ink splatter and the like), and one or two characters in a small bubble may be left unerased.
* On a page in colour, lettering on the picture is never erased, so the original stays beside its translation, and the backing covers a little of the picture; where there is no free ground next to it (entries of a list close together with lettering beside them), the backing covers part of its own lettering. Pages from the cache get this as they are shown, whichever version cached them.
  A page is taken as in colour when an eighth of it or more is in colour (on the pages measured, colour pages gave about a seventh to a little over a half, black-and-white pages a twentieth at most); a black-and-white page with a little colour on it is lettered as before, and so is a colour page in pale, muted colours that stays under an eighth.
  On other pages, large lettering on a picture in colour is never erased either. Whether lettering is that large goes by the dialogue's size (taken as a thirtieth of the page's height at the most).
  A failed erase is told by the strokes left exactly as they were: an erase that took only part of the lettering, or smeared it, is not told, and its translation is set over what is left.
  Large hand lettering is taken as a bubble's line only where it fills a round bubble closed round it with no drawing inside: in paper drawn round it irregularly or far larger than it (a panel's white ground), and as two hand-lettered lines in one bubble, it is lettered as before.
  Pages cached by an earlier version letter large lettering on other pages and large hand lettering as before until they are translated again.
* Regions the OCR model can only guess at (faces, highlights, illegible sound effects) are dropped by the confidence filter (`ocr_min_confidence`). One or two characters in a small region (`min_short_bubble`,
  under 60 px on a page 1170 px high or more, proportionally less on a smaller one) are taken for dots in the drawing and the like, but a short line with a confidence of 0.95 or more that starts with hiragana or kanji,
  in a bubble with an outline, is translated. Katakana in a small region (mostly parts of drawn sound effects) and lone symbols (exclamation marks,
  ellipses) are left as drawn.
* Capture only the page part (for a viewer read in a browser,
  leaving out the browser's tabs and address bar is enough; the reader's own toolbar is ignored automatically). A spread is split into two pages. In a viewer with a dark background, even on a page whose lower half is a black panel, the bubbles and panels lined up with the bright part are taken as one page, and the reader's slider, buttons and bars are not captured. Where the page's edge is the same black as the viewer, that part falls outside the page, but its text is read as part of the neighbouring page. Text in the area that belongs to no page is read as part of the nearest page, so keep the reader's own bars out of the area. While the reader shows a header or page slider over the page, it is read together with its bar, so the page fingerprint changes.
* Bubbles with screentone or a dark colour inside, and bubbles with a broken outline, may be missed.
* The quality of the translation depends on the translation model.
  In languages the model is weak in, the translations are worse.
* Names are rendered consistently only when they are written in the series dictionary. A name not written there is read by the model line by line, so its rendering may vary.
  Find such names with the review flags or "Find and replace...", and add them to the series dictionary.
* Page fingerprints stand up to differences in window size and viewer background,
  but not to switching between single-page and two-page display (a spread is split into two pages, so pages translated as spreads are recognised in single-page display too,
  but not the other way round).
* Capture works on Windows, and as an experiment on Linux in an X11 or a Wayland session and on macOS ("On Linux and macOS (experimental)"). Elsewhere (Linux without a desktop session, for one), the `translate` command processes image files.

# The mangamod format, version 1.0

A mangamod file holds the translations of one book's pages in one language, or one series' dictionary, as plain
JSON in a ZIP archive. It is not encrypted. It holds no page image, no font file and no text of the book in its
original language. For each line it may hold the outlines of the original lettering on the page and of the area erased
round it (shapes, no pixels: `erase.mask`, `erase.hole`), used to put the line in the right place and to erase there.
TASlation writes it with `taslation cache export` and reads it with `taslation cache import`; the code is
`taslation/mangamod.py` (the format) and `taslation/packs.py` (TASlation's stores).

## The container

- File name extension `.mangamod`. A ZIP archive whose entries are stored or deflated, nothing else (no encryption,
  no other compression).
- The first entry is `mimetype`, stored (not compressed), with no extra field, holding exactly
  `application/vnd.mangamod+zip` (no line break).
- `manifest.json`: what the file is (below).
- A file of translations: `pages/0001.json`, `pages/0002.json`, ... one entry per page, four digits, in reading
  order as the writer knew it.
- A dictionary: `dictionary.json`.
- Every JSON text is UTF-8 (RFC 8259): no `NaN`, no `Infinity`, no object with a key twice.
- `layers/0001/r1-lettering.svg`, ...: a region's SVG layers (below), one entry each, opened only where a region
  names it.
- Any other entry (a program's own) is ignored by this version: it is never opened.

## Units

| Quantity | Unit |
|---|---|
| A position (x, y) | whole numbers, 1/10000 of the page's content box: x of its width, y of its height, from its top left (`[6120, 840]` is 61.2 % from the left, 8.4 % from the top) |
| A length (a size, a width, a spacing) | 1/10000 of the content box's height |
| An angle | degrees, clockwise |
| A colour | `#rrggbb` or `#rrggbbaa` (sRGB) |

The content box is the page as drawn, without a viewer's margins. A position may lie outside the page, from -10000
to 20000. TASlation keeps its own positions as fractions of the same box with four decimals, so they travel exactly.

## The manifest

```json
{
  "format": "mangamod",
  "version": "1.0",
  "kind": "translation",
  "generator": "TASlation 2.6.0",
  "created": "2026-12-11",
  "work": {"series": "Lantern Quay", "volume": "1", "title": "Lantern Quay", "author": "", "publisher": "",
           "isbn": "", "source_language": "ja", "reading_direction": "rtl"},
  "translation": {"language": "en", "translators": [{"name": "Tester"}], "engine": "PLaMo 3 Translate 2B",
                  "license_notice": "Machine translation made with PLaMo 3 Translate 2B (...)"},
  "fingerprint": {"kind": "dhash16+ahash8", "bits": 320, "of": "page content box, grey"},
  "units": {"position": "...", "length": "...", "angle": "degrees clockwise"},
  "fonts": {"speech": {"families": ["Comic Neue"], "generic": "comic"}},
  "required_fonts": [{"family": "Comic Neue", "styles": ["regular", "bold italic"], "roles": ["speech"],
                      "version": "", "license": "", "source": "", "needed": "preferred"}],
  "counts": {"pages": 3, "regions": 7}
}
```

- `format` must be `mangamod`. `version` is `MAJOR.MINOR`; a reader of 1.x reads every 1.x and refuses 2.0 and later.
- `kind` is `translation` or `dictionary`; a file may name several as `kinds` (`["base", "translation"]`). A reader
  ignores a kind it does not know: TASlation 1.0 reads `translation` and `dictionary` and ignores `base`.
- `work`: what the book is, as the writer knew it. TASlation suggests the book an import goes into from `series` and
  `volume`.
- `translation.language` is a BCP 47 tag (`en`, `pt-BR`, `zh-Hans`, `zh-Hant`, ...). `translators` holds the names
  a person typed at the export, none by default. `engine` names the translation model; `license_notice` is the
  sentence its licence asks to go with its translations (for a PLaMo model: that a model trained on them falls under
  the PLaMo Community License, asked when they are given or made public for training or in a form usable for
  training).
- `fingerprint.kind` names how a page is recognised (below).
- `fonts` maps a role (`speech`, `thought`, `shout`, `narration`, `sfx`, `sign`, `hand`, or a role a file makes for a
  family of its own) to `families` (family names, the first the most wanted), `generic` (`comic`, `serif`, `sans`,
  `display`, `hand`, `mono`: the last resort), `weight` (1-1000) and `italic`.
- `required_fonts` lists the families the file's lettering asks for: `family`, `styles` (`regular`, `bold`,
  `italic`, `bold italic`), `roles`, `version`, `license`, `source` (plain text, a name or an address; a reader
  never fetches anything from it) and `needed` (`exact`: the lettering depends on this face; `preferred`: another
  may stand in). A font file is never part of a mangamod file. TASlation writes the families its regions and the
  series dictionary's lettering use, with `version`, `license` and `source` empty and `needed` "preferred", and on import
  says which of them are not installed.
- A font family is a plain family name: never a path, a font file's name or a network address.
- `counts` is informative.

## A page

```json
{
  "ordinal": 1,
  "fingerprints": ["aaaaaaaa...(80 hex digits)"],
  "aspect": 0.71,
  "skip": false,
  "ignore": [[8000, 8000, 9000, 9000]],
  "regions": [
    {
      "id": "r1",
      "order": 1,
      "kind": "shout",
      "by": "person",
      "text": [{"t": "I said "}, {"t": "no", "em": true}, {"t": "!"}],
      "speaker": "Hanako",
      "subject": "she",
      "context": "a pun on her name",
      "container": {"shape": [[1000, 1000], [3000, 1000], [3000, 2000], [1000, 2000]]},
      "style": {"font": "Comic Neue", "weight": 700, "color": "#ffffff", "strokes": [{"color": "#000000"}]},
      "placement": {"box": [1000, 1000, 3000, 2000], "writing_mode": "vertical-rl", "orientation": "upright"}
    }
  ],
  "notes": [{"region": "r1", "text": "The name is a pun on 'flower'."}]
}
```

- `fingerprints`: the page's fingerprints, each a string of the manifest's `fingerprint.kind` or an object
  `{"kind", "value"}`. TASlation's kind, `dhash16+ahash8`, is 320 bits as 80 lower-case hex digits, of the page's
  content box in grey. A page with no fingerprint of a kind the reader knows is left out (counted).
- `aspect`: the content box's width divided by its height.
- `skip`: nothing on the page is translated. `ignore`: boxes where nothing is read.
- `notes`: notes for the reader of the translation (a pun, a reference), each tied to a region by its `id`.
- A page may have `panels` and a region `lines`: this version ignores both.

### A region

| Field | Meaning |
|---|---|
| `id` | unique within the page |
| `order` | the place in the reading order, from 1 |
| `kind` | `speech`, `thought`, `shout`, `whisper`, `narration`, `caption`, `sfx`, `sign`, `handwriting`, `title`, `credit`, `note`; another value reads as `speech` |
| `by` | who wrote the text: `person`, `machine`, `machine-edited` |
| `text` | runs: `t` (the text), `em` or `strong` (stressed), `scale` (a size as a multiple of the region's, 0.5-3.0), `break: "hard"` (a line break after it); no `text` means a region with nothing written yet, `[]` a region only to be erased |
| `speaker`, `subject`, `context` | who speaks; the subject a line leaves out (`i`, `we`, `you-familiar`, `you`, `he`, `she`, `they`: `you-familiar` is the person spoken to by someone close to them, `you` the person spoken to politely, or with no more said; a value a reader does not know leaves the subject out); a remark on the region |
| `placed` | true: a region a person drew by hand |
| `container.shape` | the outline of the space the text goes in, a list of points |
| `erase` | `method` (`fill`, `inpaint`, `none`, ...), `color` (`fill`'s colour; none: the colour right round the lettering), `grow` (a length: the hole taken this much wider every way, below 0 narrower; `fill` and `inpaint`), `mask.shapes`, `mask.lock` and `hole.shapes` (below); `none`: the original lettering stays as drawn; no `method`: the reading program erases as it judges |
| `layers` | the region's SVG layers (below): each `role` (`erase`, `lettering`), `box` (where its viewBox goes) and `src` (its entry) |
| `style` | `font` (a role of the manifest's `fonts`), `weight`, `italic`, `size` (a length: the font size), `tracking` (a length added between two letters), `line_height` (times the size), `color`, `strokes` (each `color`, `width`), `effects` (lettering effects: below) |
| `placement` | `box` (where the text goes: required, else the bounds of the outline or of the mask), `writing_mode` (`horizontal-tb`, `vertical-rl`, `vertical-lr`, `sideways-rl`, `sideways-lr`), `orientation` (`upright`, `sideways`), `align` and `valign` (`start`, `center`, `end`, `justify`), `rotate` (degrees clockwise) |

Fields this version does not know are ignored, wherever they are (a stroke's `width`, `placement.fit`, `ruby`,
...). Later versions may add facts of the scene - who a line is said to, how the people stand to one another, what
a word the line leaves out refers to - as new optional keys; a reader of 1.0 ignores them. TASlation writes
`style.size` and `style.tracking` where it knows the height of the page they were set on, and reads them as the size
on the page they go on, whatever its height; a stroke's `width` it neither writes nor reads (its outline's width
follows the size, and an effects rim's is in `style.effects`). It writes an `erase` with a `method` only where the
person chose how a region is erased, or where the lettering stays as drawn.

#### Lettering effects (`style.effects`)

An optional object for lettering that looks drawn rather than typed (a sound effect, a sign) - a reader that does
not draw effects may ignore it and letter the text plainly. Lengths in it are in em (the font size) or shares of the
region's box, never pixels or the format's units; angles are degrees counter-clockwise, 0 pointing right. Every
number is brought within its range below, a value of another type is its default, keys not known are ignored, and
lists are cut to their most. `v` is the version of this object (1).

| Field | Meaning (range; default) |
|---|---|
| `seed` | the number every random mark is drawn from (0 to 2^31-1; 0) |
| `paint` | the fill: `kind` (`solid`, `gradient`, `tone` (dots), `lines`, `hatch`), `colour`, `stops` (a gradient's two colours, each `at` 0-1 and `colour`), `angle` (-180-180; -90), `pitch` (em from one dot or line to the next, 0.03-1; 0.12), `density` (the share they cover, 0.05-0.95; 0.5), `ground` (the colour between them), `opacity` (0-1; 1) |
| `strokes` | up to 3 rims, outermost first: `colour`, `width` (em, 0.005-0.5; 0.08), `join` (`round`, `miter`), `opacity` (0-1) |
| `shadow` | a hard copy of the letters behind them: `dx`, `dy` (em right and down, -1-1; 0.06), `colour` (black), `opacity` (0-1; 1), `depth` (true: the space between the letters and the shadow filled; false) |
| `letters` | up to 256 letters moved alone: `index` (from 0, as the renderer numbers the letters it draws: spaces not counted; across, line by line as the text breaks, each line as it is drawn, a character with the marks that combine with it one letter, a hyphen the layout adds at a line's end a letter of its own; stacked, cell by cell in reading order), `dx`, `dy` (em, -2-2), `rotate` (-180-180), `sx`, `sy` (0.2-5; 1) |
| `ramp` | the last letter's size over the first's (0.25-4; 1) |
| `skew` | degrees the letters lean, each about its own middle (-45-45; positive: their tops to the right) |
| `width` | the letters' width as a share of the font's (0.5-2; 1) |
| `warp` | the word bent: `arc` (degrees over its length, -180-180; up above 0), `wave` (em, -0.5-0.5) and `wavelength` (em, 0.5-20; 3), `bulge` (-1-1) |
| `filters` | up to 3 treatments of the letters' strokes, one of each kind: `kind` (`tremble`: a trembling, jagged edge; `dry-brush`: streaks towards the end of each stroke; `cracks`: cracks and chips), `strength` (0-1; 0.5), `scale` (em, the size of its detail, 0.02-2; 0.08), `angle` (-180-180) |

Colours are `black`, `white` or `#rrggbb`; none (`""`) is the lettering's own.

### A region's mask and layers

```json
"erase": {"mask": {"shapes": [[[1210, 1130], [1388, 1127], [1392, 1460], [1205, 1466]]],
                   "lock": {"shift": [2, -1], "scale": 1.0, "sure": true, "height": 1170}},
          "hole": {"shapes": [[[1190, 1110], [1408, 1107], [1412, 1480], [1185, 1486]]]}},
"layers": [{"role": "erase", "box": [1150, 1080, 1450, 1520], "src": "layers/0001/r1-erase.svg"},
           {"role": "lettering", "box": [1000, 1000, 3000, 2000], "src": "layers/0001/r1-lettering.svg"}]
```

- `erase.mask.shapes`: the original lettering, tight (the ink of its strokes, not the bubble), as outer outlines in
  positions, filled together. A reader places it on its own page; where the file has no `erase.hole`, it erases inside
  it, taken a little wider into the ground. At most 1,000 outlines; a mask of more than 20,000 points in all only
  bounds its region.
- `erase.mask.lock`: where the writer's page itself puts the mask, which a reader needs to place it more exactly than
  the page box does: `shift` (two lengths, x and y: where the mask's best match on the writer's own page lies from
  where the box puts it), `scale` (that match's size, 0.9-1.1), `sure` (whether the match was clear: a row of like
  strokes or lettering a dense drawing swamps is not) and `height` (the height in pixels of the writer's page). A
  reader that registers the mask on its own page subtracts the writer's shift and uses its own match only where both
  are sure; anywhere else the page box places it. A lock of another shape is ignored.
- `erase.hole.shapes`: the area the writer erased (the lettering with its soft edges, and a white ring round lettering
  drawn on the picture), outlines as the mask's and under the same caps; one past them is left out. A reader erases
  inside it, moved as the mask was placed.
- `layers`: at most one layer of each role. `erase`: a picture drawn only inside the erase hole, over the page
  (a reader that does not trust where it lies erases on its own); `lettering`: the added lettering as outlines, sharp
  at any size, on transparency. A layer's viewBox is stretched onto its `box`; its lengths are best kept in 1/10000 of
  the page's height so that it keeps its proportions on a page of any size.
- A layer is SVG in the mangamod profile (`taslation/svglayer`): UTF-8, at most 2 MiB, 20,000 elements nested 64
  deep, 200 attributes an element, 500,000 numbers of path data in all (1 MiB in one `d`), references 16 deep;
  shapes, groups, `use` within the file, gradients, patterns, clip paths and masks, and embedded PNG pictures
  (`data:image/png;base64,` only, at most 4 MiB and 4096 px a side each, 2 x 4096 x 4096 pixels in all). Anything
  that can run, load something, point outside the file or draw in a way the renderer does not follow is refused:
  scripts, text (lettering comes as outlines), fonts, filters, animation, links, foreign content, events, a DOCTYPE or
  entity, an external or non-PNG image. Editor metadata (Inkscape's, Illustrator's) is dropped unread.

TASlation writes a region's mask, lock and hole for each line it read on a page with this version (made when the page's
lines are stored); an `erase` layer where its own erase drew the hole again from a screentone (one period as a 16 x
16 grey picture repeated on the tone's lattice; where the person's inpainting drew it again, with the lines it drew
inside the hole as outlines over the tone, nothing outside the hole); and a `lettering` layer where the person
formatted the lettering as drawn (effects, or the erase chosen), as outlines of cubic curves within a quarter pixel of
the lettering on the writer's page, each shape in its colour, opacity or gradient, a fill of tone, lines or hatch as a
pattern of its dots or lines on their lattice, cut at the region's edge where the page cut it. The lettering layer is made when the file is exported, from the lettering as it was
drawn on the page (no page is needed for it); a line whose font is no longer on the computer goes without it, and the
export says how many did.

On import, a line with a mask is shown where its mask lies, also where the page's reading finds no region there. Its
erase: the person's fill where one is set; a flat ground filled with its colour; a screentone drawn again from the
page's own ground round the hole where its lattice is sure; else the file's erase layer, only where the mask's
placement was sure (a tone TASlation wrote is fitted to the page's own ground first); else TASlation's own erase.
The lines a TASlation erase layer carries are drawn over the tone either way, only where the mask's placement was
sure. Its
lettering comes from its lettering layer while the line is as the file had it; once edited, TASlation letters it.

## A dictionary

```json
{
  "cast": [{"source": "灯台守", "name": "the Keeper", "sex": "male", "age": "elderly", "pronoun": "わし",
            "speech": "gruff", "role": "mentor", "addresses": [{"to": "花子", "as": "girl"}]}],
  "terms": [{"source": "花子", "target": "Hanako", "note": "the heroine"}],
  "style": {"honorifics": "keep", "tone": "light comedy", "rules": ["Keep the puns"]},
  "lettering": {"shout": {"strokes": [{"color": "#ffffff"}]}}
}
```

`source` is the name or term as the book writes it, which the person entered in the series dictionary. The lettering
fonts of the roles are in the manifest's `fonts`; `lettering` holds each role's ink. A `notes` text is read as house
rules, a line each.

## What a reader refuses

TASlation reads and checks the whole file before anything is written, and refuses, with a sentence that says why:

- a file larger than 32 MiB, more than 10,000 entries, an entry larger than 8 MiB unpacked, more than 64 MiB
  unpacked in all;
- a first entry other than the stored `mimetype` above; no `manifest.json`; a manifest of another format; a version
  2.0 or later;
- an entry name that is a path (`..`, a leading slash, a drive letter, a NUL) or two entries of one name; an
  encrypted entry;
- JSON that is not UTF-8, has a key twice or a number that is not finite;
- more than 2,000 pages, 500 regions on a page, 10,000 characters in a text, 5,000 points in an outline, 10,000 items
  in any other list;
- a field of another type than the table says, a position outside -10000 to 20000, a box of no size.

A region's layer that is no entry of the file, or that the SVG profile refuses, is left out and counted, and the rest
of the file is taken; so is a layer reference of another shape.

Every string is cleaned as one from a file made elsewhere: no control character but a translation's tabs and line
breaks, no format character but the joiners Hindi and Bengali need (ZWNJ, ZWJ), no half character. A font family that
is not a plain family name is left out, the rest of its line taken, and counted.

## `x-taslation`

Keys starting with `x-` belong to a program; others ignore them. TASlation writes `x-taslation` where it keeps
something the format has no field for, as the difference between what it keeps and what the format's fields alone
give. A file of another program has none; one whose fields were changed by hand since has one that no longer fits
them, and then the fields alone are read. What it holds:

- on a region, `bubble`: the line's fields TASlation keeps beyond the format's (`flags`: why the line deserves a
  look; `reused`, `joined`, `sfx`, `hand`, `kept` - `display` or `colour`, why the lettering stays as drawn -;
  the line's own `angle` where the person's formatting gives the region another; its `box` where it differs from the
  region's; its part set larger as `large`), `note`: the person's facts beyond the format's (`continues`, a speaker
  kept without a name such as "a woman", the note's own `box`, and in `style` the font size and letter spacing in
  pixels with the height of the page they were set on, `slant`, `condense`, the erase and the effects exactly as kept
  and the other formatting), `added`: the exact box a person drew;
- on a page: `seq` (the order in which the page was first seen), `incomplete` (the page is to be translated
  further), `order` (the person's reading order as boxes), `cached`, and `marks` (where the person's facts sit under
  another fingerprint or aspect of the same page);
- on the manifest: `details` (the book's colophon details exactly as kept) and `reading_direction` (the book's own,
  where the work's says otherwise);
- on the dictionary: `not_names` (names declined as no person's) and `lettering` (a kind's lettering exactly as
  kept, where the roles and inks do not say it all).

## How TASlation imports a file of translations

- The book: the one `work.series` and `work.volume` name, or the one the person chooses; the language: the file's,
  or the one the person chooses.
- A page of the file is the book's page whose fingerprint is nearest, 16 bits at most and of an aspect within 12 %,
  each page of the book taken once; else it is added (unless a page of the book lies within 6 bits of it, one that
  another page of the file took or one of another shape: then it is left out, and counted).
- Within a page, a region of the file is the line here its box overlaps most (an intersection over union of 0.4 at
  least, each once). A line a person wrote here stays. Any other is replaced, and kept under the new line. A line
  with none here is added. A line already as the file has it is left.
- The person's facts about a region or page (speaker, kind, remark, formatting, a region drawn by hand, a place
  ignored, a skipped page, a reading order, the reading direction) are written only where the person has none there.
- A region's mask, lock and layers go with its line, under the line's seal: taking the import back takes them away
  with it.
- Each store file the import changes is first kept beside it as `<file>.before-import.<date>.json`. Each line the
  import writes records the import's id (the first twelve hex digits of the file's SHA-256) and a seal; the book's
  cache lists the import; the book's annotations record each fact it wrote. An import of the same file again adds
  nothing.
- `taslation cache imports BOOK` lists the imports of a book; `taslation cache undo BOOK --id ID` takes one back:
  each of its lines that nothing changed since goes, and the line it replaced comes back; a line or a fact changed
  since stays and is counted; a page the import added goes when none of its lines is left.
- A dictionary joins the series dictionary as two series dictionaries join: what it adds is added, and where the two
  say otherwise the series dictionary here keeps its values unless the person takes the file's (`--take-file`). The
  series dictionary is first kept beside.

## What does not travel

The book's detection settings, its areas, the order its pages were first scanned and the series' defaults; the lines
kept for reuse (the line memo); where a line came from and the record of imports; the translation model's id (its
name travels as `engine`). The order of the person's region notes and drawn boxes within a page is not kept (they are
found by position). A font size and a letter spacing set before TASlation kept the height of the page they were set
on travel only in `x-taslation`, in pixels.

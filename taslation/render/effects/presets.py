"""Named sets of effects for drawn lettering (sound effects), a start the person adjusts: the looks lettering in
manga-making tools is given - outlines, a hollow letter, a hard shadow, a screentone, a slant, an arch, a bulge - and
the three treatments (a dry brush, a tremble, cracks).

The names are keys - plain English words - that a window shows in its own words (`drawn_lettering.PRESET_WORDS`);
the settings are written as a file holds them and read through `Effects.from_json`, so that a preset is exactly what a
file would carry."""

from __future__ import annotations

from typing import Any

from .settings import Effects

_PRESETS: dict[str, dict[str, Any]] = {
    # black letters in a wide white outline (on the art they stand out of the drawing)
    "white-outline": {"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.1}]},
    # white letters in a dark outline: hollow letters
    "hollow": {"paint": {"colour": "white"}, "strokes": [{"colour": "black", "width": 0.06}]},
    # black letters, a white outline and a black one round it
    "double-outline": {"paint": {"colour": "black"},
                       "strokes": [{"colour": "black", "width": 0.05}, {"colour": "white", "width": 0.08}]},
    # letters filled with a screentone, a black outline and a white one round it
    "tone": {"paint": {"kind": "tone", "colour": "black", "ground": "white", "pitch": 0.09, "density": 0.3,
                       "angle": 45},
             "strokes": [{"colour": "white", "width": 0.06}, {"colour": "black", "width": 0.05}]},
    # a white outline and a hard black shadow below and to the right
    "shadow": {"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.07}],
               "shadow": {"dx": 0.08, "dy": 0.08, "colour": "black"}},
    # leaning forward and growing to the end: lettering in motion
    "slanted": {"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.07}],
                "skew": 14, "ramp": 1.3},
    # the word bent up in an arch
    "arch": {"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.07}], "warp": {"arc": 40}},
    # the word swollen in its middle
    "bulge": {"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.08}], "warp": {"bulge": 0.7}},
    # dry streaks towards the end of each stroke, as a brush running out of ink
    "brush": {"seed": 47, "paint": {"colour": "black"},
              "filters": [{"kind": "dry-brush", "strength": 0.6, "scale": 0.035, "angle": -30}]},
    # a trembling, jagged edge
    "tremble": {"seed": 41, "paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.06}],
                "filters": [{"kind": "tremble", "strength": 0.8, "scale": 0.07}]},
    # cracks and chips knocked out of black letters in a white outline and a black one, mitred
    "cracked": {"seed": 31, "paint": {"colour": "black"},
                "strokes": [{"colour": "black", "width": 0.035, "join": "miter"},
                            {"colour": "white", "width": 0.06, "join": "miter"}],
                "filters": [{"kind": "cracks", "strength": 0.7, "scale": 0.22, "angle": -60}]},
}

PRESETS: dict[str, Effects] = {name: Effects.from_json(d) for name, d in _PRESETS.items()}

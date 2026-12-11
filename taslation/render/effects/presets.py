"""Named sets of effects for drawn lettering (sound effects), a start the person adjusts.

The names are keys - plain English words - that a window will show in its own words; the settings are written as a
file holds them and read through `Effects.from_json`, so that a preset is exactly what a file would carry."""

from __future__ import annotations

from typing import Any

from .settings import Effects

_PRESETS: dict[str, dict[str, Any]] = {
    # heavy black letters, a white rim and a black rim round it, tails dragged back to the left
    "impact": {"seed": 11, "paint": {"colour": "black"},
               "strokes": [{"colour": "black", "width": 0.04}, {"colour": "white", "width": 0.09}],
               "filters": [{"kind": "speed", "strength": 0.45, "scale": 0.12, "angle": 180}],
               "ramp": 1.25},
    # a low rumble: shaken, the outline rough, a white rim
    "rumble": {"seed": 23, "paint": {"colour": "black"},
               "strokes": [{"colour": "white", "width": 0.07}],
               "filters": [{"kind": "rough", "strength": 0.6, "scale": 0.08},
                           {"kind": "shake", "strength": 0.5, "scale": 0.08, "angle": 0}],
               "jitter": {"shift": 0.04, "rotate": 4}},
    # a whisper: thin grey letters on a gentle wave
    "whisper": {"seed": 5, "paint": {"colour": "#7a7a7a"},
                "strokes": [{"colour": "white", "width": 0.04}],
                "baseline": 0.08, "baseline_length": 3.0, "jitter": {"rotate": 3}},
    # cracked letters: cracks and chips knocked out of black letters with a white rim and a black one, mitred
    "crack": {"seed": 31, "paint": {"colour": "black"},
              "strokes": [{"colour": "black", "width": 0.035, "join": "miter"},
                          {"colour": "white", "width": 0.06, "join": "miter"}],
              "filters": [{"kind": "cracks", "strength": 0.7, "scale": 0.22, "angle": -60}],
              "jitter": {"rotate": 5}},
    # a brush: dry streaks towards the end of each stroke, thick where it starts and thin where it ends
    "brush": {"seed": 47, "paint": {"colour": "black"},
              "filters": [{"kind": "contrast", "strength": 0.7, "scale": 0.4, "angle": -30},
                          {"kind": "dry-brush", "strength": 0.6, "scale": 0.035, "angle": -30}],
              "jitter": {"shift": 0.02, "rotate": 3}},
    # white letters glowing, a thin dark edge
    "glow": {"seed": 3, "paint": {"colour": "white"},
             "strokes": [{"colour": "#202020", "width": 0.025}],
             "glow": {"size": 0.1, "blur": 0.12, "colour": "white", "opacity": 0.95}},
    # letters filled with a screentone, a black outline and a white rim round it
    "tone": {"seed": 7, "paint": {"kind": "tone", "colour": "black", "ground": "white", "pitch": 0.09,
                                  "density": 0.3, "angle": 45},
             "strokes": [{"colour": "white", "width": 0.06}, {"colour": "black", "width": 0.05}]},
    # a pop: arched, growing to the end, a white rim and a hard shadow
    "pop": {"seed": 13, "paint": {"colour": "black"},
            "strokes": [{"colour": "white", "width": 0.08}],
            "shadow": {"dx": 0.07, "dy": 0.07, "colour": "black", "opacity": 0.85},
            "warp": {"arc": 40}, "ramp": 1.6},
    # bouncing letters: each moved and turned by the seed, on a wave
    "bounce": {"seed": 19, "paint": {"colour": "black"},
               "strokes": [{"colour": "white", "width": 0.07}],
               "jitter": {"shift": 0.06, "rotate": 12, "scale": 0.08},
               "baseline": 0.15, "baseline_length": 2.2},
    # a slam: thrown back in perspective, a deep extrude behind it
    "slam": {"seed": 29, "paint": {"colour": "white"},
             "strokes": [{"colour": "black", "width": 0.05, "join": "miter"}],
             "extrude": {"depth": 0.18, "angle": -50, "colour": "black"},
             "warp": {"corners": [0.06, 0.12, -0.06, -0.04, 0.0, 0.04, 0.0, -0.06], "shear": 0.12}},
    # a wobble: the whole word on a wave, its outline rough
    "wobble": {"seed": 37, "paint": {"colour": "black"},
               "strokes": [{"colour": "white", "width": 0.07}],
               "warp": {"wave": 0.12, "wavelength": 3.5},
               "filters": [{"kind": "rough", "strength": 0.4, "scale": 0.15}]},
    # a shiver: a cold gradient, shaken a little, a thin dark edge
    "shiver": {"seed": 41, "paint": {"kind": "gradient", "angle": -90,
                                     "stops": [[0, "#ffffff"], [1, "#8fb3d9"]]},
               "strokes": [{"colour": "#1a2a3a", "width": 0.035}, ],
               "filters": [{"kind": "shake", "strength": 0.3, "scale": 0.06, "angle": 0}],
               "jitter": {"shift": 0.015}},
    # hatched letters inside a heavy outline
    "hatch": {"seed": 2, "paint": {"kind": "hatch", "colour": "black", "ground": "white", "pitch": 0.08,
                                   "density": 0.2, "angle": 30},
              "strokes": [{"colour": "white", "width": 0.05}, {"colour": "black", "width": 0.07}]},
    # a zoom: swollen in the middle, tails behind it, a white rim
    "zoom": {"seed": 43, "paint": {"colour": "black"},
             "strokes": [{"colour": "white", "width": 0.08}],
             "warp": {"bulge": 0.7},
             "filters": [{"kind": "speed", "strength": 0.35, "scale": 0.1, "angle": -160}]},
    # a splash: rough letters with drops of ink beside them
    "splash": {"seed": 53, "paint": {"colour": "black"},
               "filters": [{"kind": "rough", "strength": 0.7, "scale": 0.12, "spatter": 0.7}],
               "strokes": [{"colour": "white", "width": 0.05}]},
    # an arch: the word set along a curve, a white rim and a soft shadow
    "arch": {"seed": 17, "paint": {"colour": "black"},
             "strokes": [{"colour": "white", "width": 0.07}],
             "shadow": {"dx": 0.04, "dy": 0.06, "blur": 0.05, "opacity": 0.6},
             "warp": {"path": [0.05, 0.85, 0.3, 0.05, 0.7, 0.05, 0.95, 0.85]}},
}

PRESETS: dict[str, Effects] = {name: Effects.from_json(d) for name, d in _PRESETS.items()}

"""How the automatic erase took a region's lettering away (`Route`, kept on the region as `TextRegion.erase_route`,
memory only), as the erase measured it on its way: the ring round its box (`artwork.on_art`'s spread), the lettering
found for the inpainting (`artwork.art_mask`'s pixels), the band right round that lettering (`artwork.plain_ground`'s
spread), the colour the paper fill painted with (`erase.paper_colour`) and, for light lettering on a dark ground, the
ground measured beside the lettering (`erase.ground_beside`). What came of it (`way_of`: the picture redrawn, the
ground's pattern painted on, filled with the ground's colour, left as drawn) is what the region editor's line under its
Erase row says of Automatic (`drawn_lettering.erased_by`), and its facts are the region report's ``erase_route`` line
(`line`, numbers only), from the same record. Nothing of it is stored: a page from the cache (text only) is erased
anew from the page as it is shown, and that erase writes its record as a page read now does.

Window-free; the tests are tests/test_dark_erase.py."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# what the erase did (`Route.way`): the model drew the picture again ("redrawn"; "telea": OpenCV's fill where the page's
# budget refused the model, the original then put back and the translation set on a plate); the ground's pattern
# ("tone") or its shade and grain ("fine") painted on; the ground fitted round the lettering painted over it, then the
# paper fill ("ground"); the paper fill alone ("fill"); the paper fill shown first, the model's fill owed ("later");
# the erase layer a translation file gave the line drawn as it is ("file", `Pipeline._layer_erase`: its flat fill is
# "fill", its tile "tone")
WAYS = ("redrawn", "telea", "tone", "fine", "ground", "fill", "later", "file")


@dataclass
class Route:
    """The automatic erase's way for one region, and the figures it went by (None: not measured on its way)."""

    way: str = ""
    ring: float | None = None  # the ring round the box: its 90th percentile off its median (grey levels)
    lettering: int | None = None  # the lettering's hole for the inpainting (px; 0: none found)
    band: float | None = None  # the band right round that hole: its 90th percentile off the fitted ground
    colour: tuple[int, int, int] | None = None  # the paper fill's colour
    beside: tuple[int, int, int] | None = None  # the dark ground beside light lettering, where it was flat


def begin(region: Any) -> Route:
    """A new record of *region*'s erase, kept on it (`TextRegion.erase_route`)."""
    route = Route()
    try:
        region.erase_route = route
    except AttributeError:  # (a stand-in with slots)
        pass
    return route


def of(region: Any) -> Route | None:
    """*region*'s record of its last automatic erase, or None."""
    route = getattr(region, "erase_route", None)
    return route if isinstance(route, Route) else None


def note(region: Any, **facts: Any) -> None:
    """*facts* written on *region*'s record (`Route` fields by name), where it has one; ``way`` only where none was
    written yet (the paper fill after a ground fill stays "ground")."""
    route = of(region)
    if route is None:
        return
    for name, value in facts.items():
        if name == "way" and route.way:
            continue
        setattr(route, name, value)


# what the region editor's line under its Erase row says the automatic erase did (`way_of`)
SHOWN = ("redrawn", "pending", "pattern", "colour", "plate", "file")


def way_of(region: Any) -> str:
    """Which way the automatic erase went for *region*, as the region editor's line under its Erase row says it and
    the region report's ``erase`` line tells it: "redrawn" (the inpainting model's fill, kept on the region or done by
    the pass after the page), "pending" (the page's first fill shown, the model's fill owed), "pattern" (the ground's
    pattern or its shade and grain painted on), "colour" (filled with the ground's colour: the ground fill, the paper
    fill), "plate" (its lettering left as drawn, the translation on a plate beside it), "file" (the erase layer of the
    translation file the line came from); "" where nothing tells (the region not erased yet). A page from the cache
    is erased anew on the page as it is shown (the cache keeps no pixels), so it tells as a page read now does."""
    from .artwork import DROPPED, FILLED, LATER

    if getattr(region, "plate", ""):
        return "plate"
    inpainted = getattr(region, "inpainted", None)
    if isinstance(inpainted, tuple) or inpainted == FILLED:
        return "redrawn"
    if inpainted == LATER:
        return "pending"
    route = of(region)
    way = route.way if route is not None else ""
    if getattr(region, "toned", False) or way in ("tone", "fine"):
        return "pattern"
    if way in ("ground", "fill", "later") or inpainted == DROPPED:
        return "colour"
    if way in ("redrawn", "telea"):  # (OpenCV's fill where no plate took the region: the picture redrawn too)
        return "redrawn"
    if way == "file":
        return way
    return ""


def _number(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"


def _colour(value: tuple[int, int, int] | None) -> str:
    return "-" if value is None else ",".join(str(int(c)) for c in value)


def line(region: Any) -> str:
    """The region report's ``erase_route`` line: the way and its figures, numbers only ("-": not measured on its way;
    "not measured": no record, as for a region not erased yet or one the person set the erase of)."""
    route = of(region)
    if route is None:
        return "not measured"
    lettering = "-" if route.lettering is None else f"{route.lettering} px"
    return (f"way {route.way or '-'}; ring {_number(route.ring)}; lettering {lettering}; band {_number(route.band)}; "
            f"colour {_colour(route.colour)}; ground beside {_colour(route.beside)}")


__all__ = ["Route", "SHOWN", "WAYS", "begin", "line", "note", "of", "way_of"]

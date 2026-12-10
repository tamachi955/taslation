"""What the see-through layer's windows do with a press of the person's, the same on every system (pure): whether a
press on the lettering's window or a side pane makes the viewer the window in front first (`wakes_viewer`), and where
a window of the layer takes the pointer (`alpha_boxes`, `edit_input`; whether two boxes meet, `_meets`). Windows' layer
(`capture.seethrough`) and the layers of X11 (`capture.x11.layer`) and macOS (`capture.macos.layer`, with the code the
two share, `capture.layerpointer`) import these, and Windows' module hands them on under its names
(``seethrough.wakes_viewer is layerinput.wakes_viewer``)."""

from __future__ import annotations

import numpy as np

from .. import seethrough as st


def wakes_viewer(front: int, pid: int, tops: tuple[int, ...], viewer: int, own_pid: int, own: frozenset[int]) -> bool:
    """Whether a press of the person's (a button pressed, the wheel turned) that the lettering's window or a side pane
    has just received makes the viewer's window *viewer* the foreground window first: it is not in front - neither it
    nor a popup of its is the window in front *front* (*tops*: that window, its root and its root owner) -, and the
    window in front is no window of this process's (*own_pid*) the person types in: it is another program's (*pid*),
    none, or one of *own* (the hidden window, the lettering's, the panes'), never a dialog, the region editor, the place
    entry, a message box nor a menu of TASlation's. In editing the lettering's window takes the mouse over the
    viewer's whole page and is never activated (MA_NOACTIVATE): a click on the page would otherwise leave the keys
    with the program that had them before, which the person left for the book."""
    if not viewer:
        return False
    if front and viewer in tops:
        return False
    return not (front and pid == own_pid and front not in own)


def _meets(a: st.Box, b: st.Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


# ------------------------------------------------- where a window of the other systems' layers takes the pointer
# (the X11 layer's input regions, `capture.x11.layer`, and the macOS layer's, `capture.macos.layer`, are boxes where
# Windows' layered windows take the pointer by their pictures' alpha)
def alpha_boxes(bgra: np.ndarray) -> list[st.Box]:
    """Boxes (left, top, right, bottom) that together hold exactly the pixels of the picture *bgra* whose alpha is not
    0: each row's runs of them, a run of rows with the very same runs one box (a pane's plates: a few boxes each)."""
    opaque = np.asarray(bgra)[:, :, 3] > 0
    height, width = opaque.shape
    boxes: list[st.Box] = []
    open_runs: dict[tuple[int, int], int] = {}  # (left, right) -> the row it began at
    padded = np.zeros(width + 2, np.int8)
    for y in range(height + 1):
        runs: set[tuple[int, int]] = set()
        if y < height:
            padded[1:-1] = opaque[y]
            edges = np.flatnonzero(np.diff(padded))
            runs = {(int(edges[k]), int(edges[k + 1])) for k in range(0, len(edges), 2)}
        for run in [r for r in open_runs if r not in runs]:
            boxes.append((run[0], open_runs.pop(run), run[1], y))
        for run in runs:
            open_runs.setdefault(run, y)
    boxes.sort(key=lambda b: (b[1], b[0]))
    return boxes


def edit_input(size: tuple[int, int], holes: tuple[st.Box, ...]) -> list[st.Box]:
    """Boxes (left, top, right, bottom) that together hold exactly the pixels of a page of *size* (width, height) that
    are not in one of the *holes* - the boxes where the lettering's window takes the pointer while editing:
    `edit_compose` draws the page at EDIT_ALPHA but the holes (the windows over the viewer, a bar's rows), which it
    leaves clear, and Windows' layered window takes the pointer wherever its alpha is not 0 (`alpha_boxes` would find
    the same in the picture; this needs no look at its pixels). Each band of rows between the holes' edges gives the
    runs it has outside them, a run of bands with the very same runs one box."""
    width, height = int(size[0]), int(size[1])
    cut = [(max(0, int(h[0])), max(0, int(h[1])), min(width, int(h[2])), min(height, int(h[3]))) for h in holes]
    cut = [h for h in cut if h[2] > h[0] and h[3] > h[1]]
    edges = sorted({0, height, *(h[1] for h in cut), *(h[3] for h in cut)})
    boxes: list[st.Box] = []
    open_runs: dict[tuple[int, int], int] = {}  # (left, right) -> the row it began at
    for top, bottom in zip(edges, edges[1:]):
        runs: list[tuple[int, int]] = []
        x = 0
        for left, right in sorted((h[0], h[2]) for h in cut if h[1] <= top and bottom <= h[3]):
            if left > x:
                runs.append((x, left))
            x = max(x, right)
        if x < width:
            runs.append((x, width))
        for run in [r for r in open_runs if r not in runs]:
            boxes.append((run[0], open_runs.pop(run), run[1], top))
        for run in runs:
            open_runs.setdefault(run, top)
    boxes.extend((run[0], began, run[1], height) for run, began in open_runs.items())
    boxes.sort(key=lambda b: (b[1], b[0]))
    return boxes

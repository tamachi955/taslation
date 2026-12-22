"""The frames the program and its helper processes (`taslation.ocr.ggml.helper`) exchange over anonymous pipes.

A frame: `HEAD` (a mark, the exchange's number, the lengths of what follows), a JSON object with the frame's kind and
its small values, then the arrays one after another as they lie in memory. The JSON names each array's type and shape
under "arrays". Both sides hold every length to a limit and every array to its shape before anything is made of it;
what does not fit is a `BadFrame`, after which the pipe is of no more use. The crops' pixels go this way and no other:
from memory to memory, never through a file."""

from __future__ import annotations

import json
import math
import struct
from collections.abc import Sequence
from typing import Any

import numpy as np

HEAD = struct.Struct("<4sIII")  # mark, number, the JSON's bytes, the arrays' bytes
MARK = b"TGO1"
TEXT_MOST = 64 * 1024
DATA_MOST = 64 * 1024 * 1024
TYPES = {"u1": np.dtype("<u1"), "i4": np.dtype("<i4"), "f4": np.dtype("<f4")}
NAMES = {dtype: name for name, dtype in TYPES.items()}


class BadFrame(RuntimeError):
    """What came over the pipe is no frame."""


class Closed(RuntimeError):
    """The other side closed the pipe."""


def _write(pipe: Any, data: Any) -> None:
    view = memoryview(data).cast("B")
    while len(view):
        view = view[pipe.write(view):]


def _read(pipe: Any, size: int) -> bytearray:
    data = bytearray(size)
    view = memoryview(data)
    while len(view):
        got = pipe.readinto(view)
        if not got:
            raise Closed("the pipe was closed")
        view = view[got:]
    return data


def write(pipe: Any, number: int, kind: str, values: dict[str, Any] | None = None,
          arrays: Sequence[np.ndarray] = ()) -> None:
    """A frame written to *pipe* (unbuffered)."""
    arrays = [np.ascontiguousarray(a) for a in arrays]
    said = {**(values or {}), "kind": kind, "arrays": [[NAMES[a.dtype], list(a.shape)] for a in arrays]}
    text = json.dumps(said).encode("utf-8")
    size = sum(a.nbytes for a in arrays)
    if len(text) > TEXT_MOST or size > DATA_MOST:
        raise ValueError("a frame over its limit")
    _write(pipe, HEAD.pack(MARK, number, len(text), size) + text)
    for a in arrays:
        if a.nbytes:
            _write(pipe, a)


def read(pipe: Any) -> tuple[int, str, dict[str, Any], list[np.ndarray]]:
    """The next frame of *pipe* (unbuffered): its number, its kind, its values, its arrays. `Closed`, `BadFrame`."""
    mark, number, text_size, size = HEAD.unpack(_read(pipe, HEAD.size))
    if mark != MARK or text_size > TEXT_MOST or size > DATA_MOST:
        raise BadFrame("not a frame")
    try:
        values = json.loads(_read(pipe, text_size).decode("utf-8"))
        kind, shapes = values.pop("kind"), values.pop("arrays")
        layouts = [(TYPES[name], tuple(int(n) for n in shape)) for name, shape in shapes]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise BadFrame("a frame's values cannot be read") from None
    sizes = [dtype.itemsize * math.prod(shape) for dtype, shape in layouts]
    if not isinstance(kind, str) or any(n < 0 for _, shape in layouts for n in shape) or sum(sizes) != size:
        raise BadFrame("a frame's arrays are not of the sizes it says")
    arrays = [np.frombuffer(_read(pipe, n), dtype).reshape(shape) for n, (dtype, shape) in zip(sizes, layouts)]
    return number, kind, values, arrays

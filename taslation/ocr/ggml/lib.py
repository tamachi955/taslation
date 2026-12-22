"""ggml through ctypes: the DLLs of the engine folder, one device, tensors on it and graphs computed there.

``ggml-base.dll`` and ``ggml.dll`` are loaded from the engine folder, then the one backend that is asked for, by its own
file: ``ggml-vulkan.dll`` (`VULKAN`), whose first device is taken, a graphics card before an integrated GPU; or, for
the tests and the developer's tools alone, ggml's processor backend (`CPU`: the ``ggml-cpu-*.dll`` that scores highest
on this processor), which computes the same graphs without a GPU. No other backend file is looked at (never
``ggml_backend_load_all``: it would open every device there is).

A `Library` makes `Weights` (tensors with their values on the device, for the process's life or a graph's) and `Graph`s.
The graphs' working memory is one buffer for all of them (`Library.arena`): they are computed one at a time. A graph
that needs a larger one makes it grow, and the graphs allocated before it are dropped by whoever keeps them
(`Cache`): their tensors point into the buffer that was.

ggml ends the process on some errors (its GGML_ASSERT, a lost device), which is why this runs in a helper process
(`helper`) and never in the window's."""

from __future__ import annotations

import ctypes as C
import os
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

VULKAN, CPU = "vulkan", "cpu"
BACKENDS = (VULKAN, CPU)
F32, F16, I32 = 0, 1, 26  # ggml_type
DEV_CPU, DEV_GPU, DEV_IGPU = 0, 1, 2  # ggml_backend_dev_type
NODES = 4096  # a graph's nodes at the most
KEPT = 96  # the graphs of a network kept at the most, the longest unused dropped first
MiB = 1024 * 1024

_P, _I, _L, _F, _Z, _B, _S = C.c_void_p, C.c_int, C.c_int64, C.c_float, C.c_size_t, C.c_bool, C.c_char_p


class _Init(C.Structure):  # ggml_init_params
    _fields_ = [("mem_size", _Z), ("mem_buffer", _P), ("no_alloc", _B)]


class GgmlError(RuntimeError):
    """The libraries cannot be loaded, no device is there, or one of their calls failed."""


class Unsupported(GgmlError):
    """The device has no way to compute an operation of a graph (*names*, ggml's)."""


_UNARY = ("argmax", "cont", "floor", "gelu_erf", "hardsigmoid", "hardswish", "log", "mean", "neg", "relu", "sigmoid",
          "silu", "step", "swiglu", "transpose")
_BINARY = ("add", "cpy", "div", "get_rows", "mul", "mul_mat")
_FUNCTIONS: dict[str, tuple[Any, ...]] = {  # name -> (result, arguments...)
    "ggml_init": (_P, _Init), "ggml_free": (None, _P), "ggml_tensor_overhead": (_Z,),
    "ggml_graph_overhead_custom": (_Z, _Z, _B), "ggml_new_graph_custom": (_P, _P, _Z, _B),
    "ggml_build_forward_expand": (None, _P, _P), "ggml_graph_n_nodes": (_I, _P), "ggml_graph_node": (_P, _P, _I),
    "ggml_op_desc": (_S, _P), "ggml_new_tensor_4d": (_P, _P, _I, _L, _L, _L, _L), "ggml_nbytes": (_Z, _P),
    "ggml_set_input": (None, _P), "ggml_set_output": (None, _P),
    "ggml_backend_load": (_P, _S), "ggml_backend_dev_by_type": (_P, _I), "ggml_backend_dev_init": (_P, _P, _S),
    "ggml_backend_dev_description": (_S, _P), "ggml_backend_dev_memory": (None, _P, C.POINTER(_Z), C.POINTER(_Z)),
    "ggml_backend_dev_supports_op": (_B, _P, _P), "ggml_backend_get_default_buffer_type": (_P, _P),
    "ggml_backend_alloc_ctx_tensors": (_P, _P, _P), "ggml_backend_buffer_get_size": (_Z, _P),
    "ggml_backend_buffer_free": (None, _P), "ggml_backend_tensor_set": (None, _P, _P, _Z, _Z),
    "ggml_backend_tensor_get": (None, _P, _P, _Z, _Z), "ggml_backend_graph_compute": (_I, _P, _P),
    "ggml_gallocr_new": (_P, _P), "ggml_gallocr_alloc_graph": (_B, _P, _P),
    "ggml_gallocr_get_buffer_size": (_Z, _P, _I),
    "ggml_rms_norm": (_P, _P, _P, _F), "ggml_norm": (_P, _P, _P, _F), "ggml_scale": (_P, _P, _P, _F),
    "ggml_scale_bias": (_P, _P, _P, _F, _F), "ggml_clamp": (_P, _P, _P, _F, _F), "ggml_cast": (_P, _P, _P, _I),
    "ggml_top_k": (_P, _P, _P, _I), "ggml_view_4d": (_P, _P, _P, _L, _L, _L, _L, _Z, _Z, _Z, _Z),
    "ggml_concat": (_P, _P, _P, _P, _I), "ggml_permute": (_P, _P, _P, _I, _I, _I, _I),
    "ggml_set_rows": (_P, _P, _P, _P, _P), "ggml_soft_max_ext": (_P, _P, _P, _P, _F, _F),
    "ggml_flash_attn_ext": (_P, _P, _P, _P, _P, _P, _F, _F, _F),
    "ggml_reshape_1d": (_P, _P, _P, _L), "ggml_reshape_2d": (_P, _P, _P, _L, _L),
    "ggml_reshape_3d": (_P, _P, _P, _L, _L, _L),
    "ggml_reshape_4d": (_P, _P, _P, _L, _L, _L, _L), "ggml_cont_2d": (_P, _P, _P, _L, _L),
    "ggml_view_1d": (_P, _P, _P, _L, _Z), "ggml_view_2d": (_P, _P, _P, _L, _L, _Z, _Z),
    "ggml_view_3d": (_P, _P, _P, _L, _L, _L, _Z, _Z, _Z),
    "ggml_conv_2d_direct": (_P, _P, _P, _P, *[_I] * 6), "ggml_conv_2d_dw_direct": (_P, _P, _P, _P, *[_I] * 6),
    "ggml_conv_transpose_2d_p0": (_P, _P, _P, _P, _I), "ggml_pad_reflect_1d": (_P, _P, _P, _I, _I),
    "ggml_pad": (_P, _P, _P, _I, _I, _I, _I), "ggml_pool_2d": (_P, _P, _P, _I, _I, _I, _I, _I, _F, _F),
    "ggml_upscale": (_P, _P, _P, _I, _I),
    **{f"ggml_{name}": (_P, _P, _P) for name in _UNARY}, **{f"ggml_{name}": (_P, _P, _P, _P) for name in _BINARY},
}


@dataclass(frozen=True)
class Device:
    """What the backend says of the device: its name, whether it is an integrated GPU, its memory in all (MiB)."""

    name: str
    integrated: bool
    total_mib: int


class Library:
    """The ggml of *folder* with the one *backend*, its device opened. `GgmlError` where any of it is not there."""

    def __init__(self, folder: Path | str, backend: str = VULKAN):
        if backend not in BACKENDS:
            raise ValueError(f"not a backend: {backend!r}")
        folder = Path(folder).resolve()
        self.folder, self.backend_name = folder, backend
        try:
            # (what the DLLs load themselves lies beside them, or is Windows' own)
            self._folder = os.add_dll_directory(str(folder)) if hasattr(os, "add_dll_directory") else None
            self._dlls = [C.CDLL(str(folder / name)) for name in ("ggml-base.dll", "ggml.dll")]
        except OSError as e:
            raise GgmlError(f"the ggml libraries cannot be loaded ({type(e).__name__})") from None
        for name, (result, *arguments) in _FUNCTIONS.items():
            setattr(self, name, self._function(name, result, arguments))
        file = folder / "ggml-vulkan.dll" if backend == VULKAN else self._processor_file()
        if not file.is_file() or not self.ggml_backend_load(str(file).encode("utf-8")):
            raise GgmlError(f"{file.name} cannot be loaded")
        kinds = (DEV_GPU, DEV_IGPU) if backend == VULKAN else (DEV_CPU,)
        found = [(kind, device) for kind in kinds if (device := self.ggml_backend_dev_by_type(kind))]
        if not found:
            raise GgmlError("no device was found")
        kind, self.dev = found[0]
        free, total = _Z(), _Z()
        self.ggml_backend_dev_memory(self.dev, C.byref(free), C.byref(total))
        name = (self.ggml_backend_dev_description(self.dev) or b"").decode("utf-8", "replace").strip()
        self.device = Device(name, kind == DEV_IGPU, int(total.value // MiB))
        self.backend: Any = None
        self.arena: Any = None
        self.arena_mib = 0.0
        self.caches: list[Cache] = []

    def open(self) -> None:
        """The device readied to compute (what was said of it before this took next to no memory there)."""
        if self.backend is not None:
            return
        self.backend = self.ggml_backend_dev_init(self.dev, None)
        if not self.backend:
            raise GgmlError("the device could not be opened")
        self.arena = self.ggml_gallocr_new(self.ggml_backend_get_default_buffer_type(self.backend))

    def _function(self, name: str, result: Any, arguments: list[Any]) -> Any:
        for dll in self._dlls:
            try:
                function = getattr(dll, name)
            except AttributeError:
                continue
            function.restype, function.argtypes = result, arguments
            return function
        raise GgmlError(f"the ggml libraries have no {name}")

    def _processor_file(self) -> Path:
        """The ``ggml-cpu-*.dll`` made for this processor: the highest of their own scores (0: it cannot run it)."""
        best, found = 0, self.folder / "ggml-cpu.dll"
        for file in sorted(self.folder.glob("ggml-cpu-*.dll")):
            try:
                score = C.CDLL(str(file)).ggml_backend_score
            except (OSError, AttributeError):
                continue
            score.restype, score.argtypes = _I, []
            if score() > best:
                best, found = score(), file
        return found

    def supported(self, graph: Any) -> set[str]:
        """The names of *graph*'s operations the device cannot compute (empty: all of them can be)."""
        nodes = (self.ggml_graph_node(graph, i) for i in range(self.ggml_graph_n_nodes(graph)))
        return {self.ggml_op_desc(n).decode() for n in nodes if not self.ggml_backend_dev_supports_op(self.dev, n)}


class Weights:
    """Tensors with their values on the device: `add` each, then `load` them all into one buffer."""

    def __init__(self, lib: Library, most: int = 1024):
        self.lib = lib
        self.context = lib.ggml_init(_Init(lib.ggml_tensor_overhead() * most, None, True))
        self.buffer: Any = None
        self._waiting: list[tuple[Any, np.ndarray]] = []

    def add(self, values: np.ndarray, half: bool = False, integer: bool = False) -> Any:
        """The tensor of *values* (numpy's last axis is ggml's first), as float32, float16 (*half*) or int32."""
        kind, dtype = (I32, np.int32) if integer else (F16, np.float16) if half else (F32, np.float32)
        values = np.ascontiguousarray(values, dtype)
        sizes = [*values.shape[::-1], 1, 1, 1, 1][:4]
        tensor = self.lib.ggml_new_tensor_4d(self.context, kind, *sizes)
        if not tensor:
            raise GgmlError("a tensor could not be made")
        self._waiting.append((tensor, values))
        return tensor

    def load(self) -> float:
        """Their values copied to the device; the MiB they take there."""
        self.buffer = self.lib.ggml_backend_alloc_ctx_tensors(self.context, self.lib.backend)
        if not self.buffer:
            raise GgmlError("out of memory for the weights")
        for tensor, values in self._waiting:
            self.lib.ggml_backend_tensor_set(tensor, values.ctypes.data, 0, values.nbytes)
        self._waiting = []
        return self.lib.ggml_backend_buffer_get_size(self.buffer) / MiB

    def free(self) -> None:
        if self.buffer:
            self.lib.ggml_backend_buffer_free(self.buffer)
        self.lib.ggml_free(self.context)
        self.buffer = self.context = None


class Ops:
    """ggml's operations in one graph's context: ``ops.mul_mat(a, b)`` is ``ggml_mul_mat(context, a, b)``."""

    def __init__(self, lib: Library, context: Any):
        self._lib, self._context = lib, context

    def __getattr__(self, name: str) -> Callable[..., Any]:
        function, context = getattr(self._lib, "ggml_" + name), self._context

        def call(*arguments: Any) -> Any:
            return function(context, *arguments)

        self.__dict__[name] = call
        return call


class Graph:
    """A graph being built, then computed: `input` and `output` name its ends, `finish` allocates it, `run` computes
    it on the inputs' values. *owned*: weights of its own (a grid's constants), freed with it."""

    def __init__(self, lib: Library, owned: Weights | None = None):
        self.lib, self.owned = lib, owned
        size = lib.ggml_tensor_overhead() * NODES + lib.ggml_graph_overhead_custom(NODES, False)
        self.context = lib.ggml_init(_Init(size, None, True))
        self.ops = Ops(lib, self.context)
        self.graph = lib.ggml_new_graph_custom(self.context, NODES, False)
        self._inputs: list[tuple[Any, np.dtype, int]] = []
        self._outputs: list[tuple[Any, tuple[int, ...], np.dtype]] = []

    def input(self, shape: tuple[int, ...], integer: bool = False) -> Any:
        """An input of numpy's *shape*, float32 or int32."""
        sizes = [*shape[::-1], 1, 1, 1, 1][:4]
        tensor = self.lib.ggml_new_tensor_4d(self.context, I32 if integer else F32, *sizes)
        self.lib.ggml_set_input(tensor)
        self._inputs.append((tensor, np.dtype(np.int32 if integer else np.float32), 4 * int(np.prod(shape))))
        return tensor

    def output(self, tensor: Any, shape: tuple[int, ...], integer: bool = False) -> None:
        """*tensor* read back after a run, as an array of numpy's *shape*."""
        self.lib.ggml_set_output(tensor)
        self.lib.ggml_build_forward_expand(self.graph, tensor)
        self._outputs.append((tensor, shape, np.dtype(np.int32 if integer else np.float32)))

    def also(self, tensor: Any) -> None:
        """*tensor* computed too (a copy into weights that a later graph reads)."""
        self.lib.ggml_build_forward_expand(self.graph, tensor)

    def finish(self) -> "Graph":
        missing = self.lib.supported(self.graph)
        if missing:
            self.free()
            raise Unsupported("the device cannot compute " + ", ".join(sorted(missing)))
        before = self.lib.ggml_gallocr_get_buffer_size(self.lib.arena, 0)
        if not self.lib.ggml_gallocr_alloc_graph(self.lib.arena, self.graph):
            raise GgmlError("out of memory for a graph")
        after = self.lib.ggml_gallocr_get_buffer_size(self.lib.arena, 0)
        self.lib.arena_mib = after / MiB
        if after != before:  # (a new, larger buffer: the graphs allocated in the old one are gone)
            for cache in self.lib.caches:
                cache.clear()
        return self

    def run(self, *values: np.ndarray) -> list[np.ndarray]:
        lib = self.lib
        for (tensor, dtype, size), value in zip(self._inputs, values, strict=True):
            value = np.ascontiguousarray(value, dtype)
            if value.nbytes != size:
                raise ValueError(f"an input of {value.nbytes} bytes where the graph takes {size}")
            lib.ggml_backend_tensor_set(tensor, value.ctypes.data, 0, size)
        status = lib.ggml_backend_graph_compute(lib.backend, self.graph)
        if status != 0:
            raise GgmlError(f"a graph could not be computed (status {status})")
        out = []
        for tensor, shape, dtype in self._outputs:
            value = np.empty(shape, dtype)
            lib.ggml_backend_tensor_get(tensor, value.ctypes.data, 0, value.nbytes)
            out.append(value)
        return out

    def free(self) -> None:
        if self.context:
            self.lib.ggml_free(self.context)
            self.context = None
        if self.owned is not None:
            self.owned.free()
            self.owned = None


class Cache:
    """A network's graphs by their inputs' shape, *kept* at the most; *build* makes one that is not there."""

    def __init__(self, lib: Library, build: Callable[..., Graph], kept: int = KEPT):
        self._build, self._kept = build, kept
        self._graphs: OrderedDict[tuple[Any, ...], Graph] = OrderedDict()
        lib.caches.append(self)

    def __len__(self) -> int:
        return len(self._graphs)

    def get(self, *key: Any) -> Graph:
        graph = self._graphs.get(key)
        if graph is None:
            graph = self._build(*key)  # (which clears the others where it needs a larger buffer: kept after it)
            self._graphs[key] = graph
            while len(self._graphs) > self._kept:
                self._graphs.popitem(last=False)[1].free()
        self._graphs.move_to_end(key)
        return graph

    def clear(self) -> None:
        while self._graphs:
            self._graphs.popitem()[1].free()


def parted(store: Weights, matrix: np.ndarray, parts: int, half: bool = False) -> tuple[Any, int, int, int]:
    """The weights [out, in] of a `product`, cut into *parts* along their inputs."""
    outs, ins = matrix.shape
    return store.add(np.stack(np.split(matrix, parts, 1)), half), parts, outs, ins // parts


def product(o: Ops, held: tuple[Any, int, int, int], x: Any, n: int) -> Any:
    """``mul_mat`` of `parted` weights and *x* of *n* rows: each part's product, side by side on the device, then
    their sum - the same sums in another order. ggml's Vulkan backend shares a product out by its outputs and rows
    alone, so one with few of them and long sums keeps a GPU half idle: on a GTX 1660 Ti (2026-12-22) 384 x 322 sums
    of 1,536 took 474 us whole and 255 in 4 parts, 768 x 197 of 768 took 412 and 266 in 2 (float32)."""
    weights, parts, outs, ins = held
    y = o.mul_mat(weights, o.view_3d(x, ins, n, parts, ins * parts * 4, ins * 4, 0))
    total = None
    for i in range(parts):
        part = o.view_2d(y, outs, n, outs * 4, i * outs * n * 4)
        total = part if total is None else o.add(total, part)
    return total


def attention(o: Ops, q: Any, k: Any, v: Any, head: int, heads: int, n: int, mask: Any = None) -> Any:
    """Scaled dot-product attention in full precision: *q*, *k*, *v* of [head, heads, tokens] -> [head * heads, n].
    The matrices are made contiguous first: ggml's Vulkan backend turns one that is not into half floats, and
    charspot's products reach some 7,600, where a half float's step is 4."""
    return attend(o, q, o.cont(o.permute(k, 0, 2, 1, 3)), o.cont(o.permute(v, 1, 2, 0, 3)), head, heads, n, mask)


def attend(o: Ops, q: Any, k: Any, v: Any, head: int, heads: int, n: int, mask: Any = None) -> Any:
    """`attention` with *k* [head, tokens, heads] and *v* [tokens, head, heads] laid out for it already."""
    weights = o.soft_max_ext(o.mul_mat(k, o.cont(o.permute(q, 0, 2, 1, 3))), mask, head ** -0.5, 0.0)
    return o.cont_2d(o.permute(o.mul_mat(v, weights), 0, 2, 1, 3), head * heads, n)


def folded(w: dict[str, np.ndarray], conv: str, norm: str, eps: float = 1e-5, transposed: bool = False
           ) -> tuple[np.ndarray, np.ndarray]:
    """The weight and bias of the convolution *conv* of the tensors *w* with the batch norm *norm* right after it folded
    in: the norm, in use, is a fixed scale and shift a channel. Computed in float64 (`detect.layout.fold_norms` is
    torch's)."""
    scale, shift = affine(w, norm, eps)
    weight, bias = w[conv + ".weight"].astype(np.float64), w.get(conv + ".bias")
    along = scale.reshape(1, -1, 1, 1) if transposed else scale.reshape(-1, 1, 1, 1)
    return weight * along, shift if bias is None else bias * scale + shift


def affine(w: dict[str, np.ndarray], norm: str, eps: float = 1e-5) -> tuple[np.ndarray, np.ndarray]:
    """The scale and the shift a channel of the batch norm *norm*, float64."""
    scale = w[norm + ".weight"] / np.sqrt(w[norm + ".running_var"].astype(np.float64) + eps)
    return scale, w[norm + ".bias"] - w[norm + ".running_mean"].astype(np.float64) * scale

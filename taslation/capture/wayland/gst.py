"""GStreamer's own libraries through ctypes, for the PipeWire stream of the shared window (`stream`): a pipeline of
pipewiresrc (GStreamer's PipeWire source, gstreamer1.0-pipewire), videoconvert to BGRA and an appsink, whose
samples are pulled and read in place - no Python binding (a virtual environment cannot import the
system's PyGObject), no code of PipeWire's own format spoken here.

What it needs of the system: libgstreamer-1.0 and libgstapp-1.0 (gstreamer1.0-plugins-base's libraries) and the
pipewiresrc element (`missing` says which are not there). Only the calls below are used, each with its C signature
declared; a pipeline is made, run and taken down by one thread (`Pipeline`)."""

from __future__ import annotations

import ctypes
import ctypes.util
import threading
from typing import Any

import numpy as np

GST_STATE_NULL, GST_STATE_PLAYING = 1, 4
GST_STATE_CHANGE_FAILURE = 0
GST_MAP_READ = 1
GST_MESSAGE_EOS, GST_MESSAGE_ERROR = 1, 2
SECOND_NS = 1_000_000_000
LIBRARIES = {"gstreamer": ("gstreamer-1.0", "libgstreamer-1.0.so.0"), "app": ("gstapp-1.0", "libgstapp-1.0.so.0"),
             "glib": ("glib-2.0", "libglib-2.0.so.0")}
ELEMENTS = ("pipewiresrc", "videoconvert", "appsink")  # (gstreamer1.0-pipewire; gstreamer1.0-plugins-base twice)
# the formats with an alpha a compositor may send a window's frames in (GStreamer's names), asked for first (`stream`)
ALPHA_FORMATS = ("BGRA", "RGBA", "ARGB", "ABGR")

_lock = threading.Lock()
_libs: dict[str, Any] | None = None
_why = ""


class GstUnavailable(OSError):
    """GStreamer's libraries or an element the pipeline needs are not on the system, or a pipeline cannot be made."""


class GstMapInfo(ctypes.Structure):
    _fields_ = [("memory", ctypes.c_void_p), ("flags", ctypes.c_int), ("data", ctypes.c_void_p),
                ("size", ctypes.c_size_t), ("maxsize", ctypes.c_size_t), ("user_data", ctypes.c_void_p * 4),
                ("_gst_reserved", ctypes.c_void_p * 4)]


class GError(ctypes.Structure):
    _fields_ = [("domain", ctypes.c_uint32), ("code", ctypes.c_int), ("message", ctypes.c_char_p)]


def _declare(lib: Any, name: str, result: Any, *args: Any) -> None:
    function = getattr(lib, name)
    function.restype, function.argtypes = result, list(args)


def libraries() -> dict[str, Any]:
    """GStreamer's libraries loaded and initialised once, their calls declared; GstUnavailable where they are not
    there or GStreamer does not start."""
    global _libs, _why
    with _lock:
        if _libs is not None:
            return _libs
        if _why:
            raise GstUnavailable(_why)
        found: dict[str, Any] = {}
        for key, (short, soname) in LIBRARIES.items():
            try:
                found[key] = ctypes.CDLL(ctypes.util.find_library(short) or soname)
            except OSError:
                _why = f"GStreamer's library {soname} is not installed"
                raise GstUnavailable(_why) from None
        p, v, i, u, b = ctypes.c_void_p, None, ctypes.c_int, ctypes.c_uint, ctypes.c_int
        g, app, glib = found["gstreamer"], found["app"], found["glib"]
        _declare(g, "gst_init_check", b, p, p, ctypes.POINTER(ctypes.POINTER(GError)))
        _declare(g, "gst_parse_launch", p, ctypes.c_char_p, ctypes.POINTER(ctypes.POINTER(GError)))
        _declare(g, "gst_bin_get_by_name", p, p, ctypes.c_char_p)
        _declare(g, "gst_element_set_state", i, p, i)
        _declare(g, "gst_element_factory_find", p, ctypes.c_char_p)
        _declare(g, "gst_element_get_bus", p, p)
        _declare(g, "gst_bus_pop_filtered", p, p, u)
        _declare(g, "gst_message_parse_error", v, p, ctypes.POINTER(ctypes.POINTER(GError)),
                 ctypes.POINTER(ctypes.c_char_p))
        _declare(g, "gst_sample_get_buffer", p, p)
        _declare(g, "gst_sample_get_caps", p, p)
        _declare(g, "gst_caps_get_structure", p, p, u)
        _declare(g, "gst_structure_get_int", b, p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_int))
        _declare(g, "gst_structure_get_string", ctypes.c_char_p, p, ctypes.c_char_p)
        _declare(g, "gst_element_get_static_pad", p, p, ctypes.c_char_p)
        _declare(g, "gst_pad_get_current_caps", p, p)
        _declare(g, "gst_buffer_map", b, p, ctypes.POINTER(GstMapInfo), i)
        _declare(g, "gst_buffer_unmap", v, p, ctypes.POINTER(GstMapInfo))
        _declare(g, "gst_mini_object_unref", v, p)
        _declare(g, "gst_object_unref", v, p)
        _declare(app, "gst_app_sink_try_pull_sample", p, p, ctypes.c_uint64)
        _declare(app, "gst_app_sink_is_eos", b, p)
        _declare(glib, "g_error_free", v, ctypes.POINTER(GError))
        _declare(glib, "g_free", v, p)
        error = ctypes.POINTER(GError)()
        if not g.gst_init_check(None, None, ctypes.byref(error)):
            _why = "GStreamer did not start: " + _error_text(found, error)
            raise GstUnavailable(_why)
        _libs = found
        return found


def _error_text(libs: dict[str, Any], error: Any) -> str:
    if not error:
        return "no reason given"
    text = (error.contents.message or b"").decode("utf-8", "replace")
    libs["glib"].g_error_free(error)
    return " ".join(text.split())[:300] or "no reason given"


def missing() -> list[str]:
    """What of GStreamer the stream needs is not on the system: its libraries (a sentence for them), the elements
    (ELEMENTS) not found; [] where everything is there."""
    try:
        libs = libraries()
    except GstUnavailable as e:
        return [str(e)]
    out = []
    for name in ELEMENTS:
        factory = libs["gstreamer"].gst_element_factory_find(name.encode())
        if factory:
            libs["gstreamer"].gst_object_unref(factory)
        else:
            out.append(name)
    return out


def description(node: int, fd: int, alpha: bool = False) -> str:
    """The pipeline for the PipeWire stream *node* on the connection *fd* (-1: the session's PipeWire daemon): the
    source copies each buffer (none of the compositor's held) - with *alpha*, in one of ALPHA_FORMATS alone, which the
    compositor then chooses among (none of them sent: no format is negotiated) -, videoconvert gives BGRA, the appsink
    keeps the newest sample alone and never waits for a clock. (The source is named: `Pipeline.source_format` reads
    what it gives.)"""
    source = f"pipewiresrc name=source path={int(node)} always-copy=true" + (f" fd={int(fd)}" if fd >= 0 else "")
    asked = f" ! video/x-raw,format=(string){{{','.join(ALPHA_FORMATS)}}}" if alpha else ""
    return (f"{source}{asked} ! videoconvert ! video/x-raw,format=BGRA ! "
            "appsink name=sink max-buffers=1 drop=true sync=false emit-signals=false")


class Pipeline:
    """One pipeline of `description` (see the module; *alpha*: a format with an alpha asked for), playing from its
    making until `close`; GstUnavailable where it cannot be made or started. `pull` gives the next frame."""

    def __init__(self, node: int, fd: int = -1, alpha: bool = False) -> None:
        self.libs = libraries()
        g = self.libs["gstreamer"]
        error = ctypes.POINTER(GError)()
        self.pipeline = g.gst_parse_launch(description(node, fd, alpha).encode(), ctypes.byref(error))
        if error:
            text = _error_text(self.libs, error)
            if self.pipeline:
                g.gst_object_unref(self.pipeline)
            raise GstUnavailable(f"the stream's pipeline cannot be made: {text}")
        if not self.pipeline:
            raise GstUnavailable("the stream's pipeline cannot be made")
        self.sink = g.gst_bin_get_by_name(self.pipeline, b"sink")
        self.bus = g.gst_element_get_bus(self.pipeline)
        if not self.sink or not self.bus or \
                g.gst_element_set_state(self.pipeline, GST_STATE_PLAYING) == GST_STATE_CHANGE_FAILURE:
            reason = self.ended() or "it does not play"
            self.close()
            raise GstUnavailable(f"the stream's pipeline does not start: {reason}")

    def ended(self) -> str:
        """Why the pipeline has ended - its error's text, or "the stream ended" -; "" while it plays."""
        g = self.libs["gstreamer"]
        if not self.bus:
            return "no pipeline"
        msg = g.gst_bus_pop_filtered(self.bus, GST_MESSAGE_ERROR)
        if msg:
            error, debug = ctypes.POINTER(GError)(), ctypes.c_char_p()
            g.gst_message_parse_error(msg, ctypes.byref(error), ctypes.byref(debug))
            text = _error_text(self.libs, error)
            if debug:
                self.libs["glib"].g_free(debug)
            g.gst_mini_object_unref(msg)
            return text
        msg = g.gst_bus_pop_filtered(self.bus, GST_MESSAGE_EOS)
        if msg:
            g.gst_mini_object_unref(msg)
            return "the stream ended"
        if self.sink and self.libs["app"].gst_app_sink_is_eos(self.sink):
            return "the stream ended"
        return ""

    def source_format(self) -> str:
        """The pixel format the compositor sends, as the source negotiated it ("BGRx", "BGRA", ...; "" while none is
        negotiated - the source's caps are set once the compositor and it agree, before the first frame): whether its
        frames carry an alpha - what a window stream leaves out of the window is then clear, not black
        (`desktop.full_screen_output`) - and a fact for a report (`taslation doctor`)."""
        g = self.libs["gstreamer"]
        source = g.gst_bin_get_by_name(self.pipeline, b"source") if self.pipeline else None
        if not source:
            return ""
        pad = caps = None
        try:
            pad = g.gst_element_get_static_pad(source, b"src")
            caps = g.gst_pad_get_current_caps(pad) if pad else None
            structure = g.gst_caps_get_structure(caps, 0) if caps else None
            name = g.gst_structure_get_string(structure, b"format") if structure else None
            return (name or b"").decode("ascii", "replace")
        finally:
            if caps:
                g.gst_mini_object_unref(caps)
            if pad:
                g.gst_object_unref(pad)
            g.gst_object_unref(source)

    def pull(self, timeout: float, take: Any) -> bool:
        """The newest frame, waited for up to *timeout* seconds, handed to *take* as a BGRA array (height x width x 4)
        over the sample's own memory - valid during the call alone: *take* copies what it keeps. Whether one came."""
        g, app = self.libs["gstreamer"], self.libs["app"]
        sample = app.gst_app_sink_try_pull_sample(self.sink, int(max(0.0, timeout) * SECOND_NS))
        if not sample:
            return False
        try:
            buffer, caps = g.gst_sample_get_buffer(sample), g.gst_sample_get_caps(sample)
            structure = g.gst_caps_get_structure(caps, 0) if caps else None
            width, height = ctypes.c_int(0), ctypes.c_int(0)
            if not buffer or not structure or not g.gst_structure_get_int(structure, b"width", ctypes.byref(width)) \
                    or not g.gst_structure_get_int(structure, b"height", ctypes.byref(height)):
                return False
            w, h = int(width.value), int(height.value)
            info = GstMapInfo()
            if w <= 0 or h <= 0 or not g.gst_buffer_map(buffer, ctypes.byref(info), GST_MAP_READ):
                return False
            try:
                if not info.data or info.size < w * h * 4:
                    return False
                raw = (ctypes.c_uint8 * (w * h * 4)).from_address(info.data)
                take(np.frombuffer(raw, np.uint8).reshape(h, w, 4))
                return True
            finally:
                g.gst_buffer_unmap(buffer, ctypes.byref(info))
        finally:
            g.gst_mini_object_unref(sample)

    def close(self) -> None:
        """The pipeline stopped and let go (its PipeWire connection closed with it)."""
        g = self.libs["gstreamer"]
        if getattr(self, "pipeline", None):
            g.gst_element_set_state(self.pipeline, GST_STATE_NULL)
        for name in ("sink", "bus", "pipeline"):
            obj = getattr(self, name, None)
            if obj:
                g.gst_object_unref(obj)
            setattr(self, name, None)

"""ctypes bindings to the X libraries the window part uses on X11, and one connection to the X server.

The libraries are libX11 and its extensions' (libXcomposite, libXdamage, libXrandr, libXRes, libXext - Shape, whose
input regions make the layer click-through): MIT/X11 licensed and on every X11 desktop, reached through ctypes as
Windows' user32 is (python-xlib is LGPL-2.1, which THIRD_PARTY.md's rule does not cover, and decodes a window's pixels
in Python where ctypes hands XGetImage's buffer to NumPy as it is). Each is loaded when first asked for (`library`),
so that importing this module costs nothing and a computer without them - Windows, a Linux server with no X - imports
it all the same; with no libX11 or no display, `shared` raises `XUnavailable` (an OSError), and an extension that is
missing is None (`Connection.extension`), which tells the server the version spoken as it finds it (a server answers
an extension's other requests only after that, Damage's at least).

One connection serves the desktop's questions (`shared`): opened from $DISPLAY on first use and used by whichever
thread asks; the services that wait for the server's events - the stream, the layer, the keys - have connections of
their own. Every connection of this module's is used under one lock (`X_LOCK`, each connection's `lock`): Xlib may be
used from several threads one at a time without `XInitThreads`, which must not be called once Tk has opened its own
display. An X error is reported asynchronously and Xlib's default handler ends the process: the handler here
(`_on_error`) notes an error of one of this module's connections instead, which `Connection.errors` takes after a
round trip, and hands any other display's (Tk's) to the handler that was there before it - Tk's own, which keeps doing
what it did."""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import threading
from contextlib import contextmanager
from typing import Any, Iterator, Sequence

import numpy as np

Window = Atom = Pixmap = Drawable = XID = ctypes.c_ulong
Bool = Status = ctypes.c_int

SUCCESS = 0
ANY_PROPERTY_TYPE = 0
XA_ATOM, XA_CARDINAL, XA_STRING, XA_WINDOW = 4, 6, 31, 33  # the atoms every X server predefines
INPUT_OUTPUT, INPUT_ONLY = 1, 2  # XWindowAttributes.class_
IS_UNMAPPED, IS_UNVIEWABLE, IS_VIEWABLE = 0, 1, 2  # XWindowAttributes.map_state
Z_PIXMAP = 2
ALL_PLANES = ctypes.c_ulong(-1).value
LSB_FIRST, MSB_FIRST = 0, 1
TRUE_COLOUR_MASKS = (0xFF0000, 0x00FF00, 0x0000FF)  # red, green, blue of a TrueColor visual of depth 24 or 32
COMPOSITE_REDIRECT_AUTOMATIC = 0  # the server keeps drawing the window on the screen as ever
XRES_CLIENT_ID_PID_MASK = 1 << 1  # XRES_CLIENT_ID_PID
SHAPE_INPUT = 2  # the Shape extension's input region (1.1): where a window takes the pointer
ICONIC_STATE = 3  # ICCCM's WM_STATE: the window is minimised
DESTROY_NOTIFY, UNMAP_NOTIFY, MAP_NOTIFY, CONFIGURE_NOTIFY, CLIENT_MESSAGE = 17, 18, 19, 22, 33  # event types
REPARENT_NOTIFY, PROPERTY_NOTIFY = 21, 28
KEY_PRESS, KEY_RELEASE, BUTTON_PRESS, BUTTON_RELEASE, MOTION_NOTIFY = 2, 3, 4, 5, 6
MAPPING_NOTIFY = 34  # (sent to every client: the keyboard's mapping or the modifiers changed)
BUTTON_PRESS_MASK, BUTTON_RELEASE_MASK = 1 << 2, 1 << 3  # event masks: the pointer's buttons on a window ...
POINTER_MOTION_MASK = 1 << 6  # ... and its moves over it (while a button pressed there is held: wherever it goes)
BUTTON1_MASK = 1 << 8  # (XQueryPointer's state: the first button - the primary one, as the pointer's mapping has it)
# the modifiers of an event's state and of a grab: Shift, Caps Lock, Ctrl, Alt (Mod1) and the Windows key (Mod4, the
# "Super" key); Num Lock is one of Mod1-Mod5 as the server's modifier mapping has it (`Connection.numlock_mask`)
SHIFT_MASK, LOCK_MASK, CONTROL_MASK, MOD1_MASK, MOD4_MASK = 1 << 0, 1 << 1, 1 << 2, 1 << 3, 1 << 6
GRAB_MODE_SYNC, GRAB_MODE_ASYNC = 0, 1  # a grab's mode: the device frozen until XAllowEvents, or not
REPLAY_POINTER, REPLAY_KEYBOARD = 2, 5  # XAllowEvents: the event the grab froze on given on as if there were no grab
BAD_ACCESS = 10  # the error of a grab another client holds on the same key or button, modifiers and window
XK_NUM_LOCK = 0xFF7F
STRUCTURE_NOTIFY = 1 << 17  # event masks: a window's own changes (mapped, resized, destroyed) ...
SUBSTRUCTURE_NOTIFY, SUBSTRUCTURE_REDIRECT = 1 << 19, 1 << 20  # ... and its children's: what the window manager hears
PROPERTY_CHANGE = 1 << 22  # ... and its properties set or deleted (a title, the root's window in front)
DAMAGE_REPORT_NON_EMPTY = 3  # XDamageReportNonEmpty: one event when a window's damage stops being empty
DAMAGE_NOTIFY = 0  # the Damage extension's event, after its event base
MAX_PROPERTY_LONGS = 1 << 16  # a property read up to this many 32-bit units (a title of 256 KiB)
TRUE_COLOR = 4  # a visual's class
ALLOC_NONE = 0  # a colormap of a TrueColor visual: nothing to allocate
# XSetWindowAttributes' fields a window is made with (CW...)
CW_BACK_PIXEL, CW_BORDER_PIXEL, CW_OVERRIDE_REDIRECT, CW_COLORMAP = 1 << 1, 1 << 3, 1 << 9, 1 << 13
SHAPE_SET, UNSORTED = 0, 0  # XShapeCombineRectangles: the region replaced by the rectangles, in no order
PROP_MODE_REPLACE = 0

# the libraries by the name ctypes.util.find_library knows them, with the file names tried first (find_library may
# run ldconfig, a program); "Xsync" is libXext's other extension, SYNC - its idle time (`Connection.idle_ms`) -, by
# a name of its own so that it is asked of the server on its own
SONAMES = {"X11": ("libX11.so.6",), "Xcomposite": ("libXcomposite.so.1",), "Xrandr": ("libXrandr.so.2",),
           "XRes": ("libXRes.so.1",), "Xext": ("libXext.so.6",), "Xdamage": ("libXdamage.so.1",),
           "Xsync": ("libXext.so.6",)}
# each extension's library by the call that asks the server whether it has the extension ...
EXTENSION_QUERIES = {"Xcomposite": "XCompositeQueryExtension", "Xrandr": "XRRQueryExtension",
                     "XRes": "XResQueryExtension", "Xext": "XShapeQueryExtension", "Xdamage": "XDamageQueryExtension",
                     "Xsync": "XSyncQueryExtension"}
# ... and the one that tells the server which version the client speaks, with that version (a server answers a
# Damage request only after it; for the others the server's version is what is read: `Connection.versions`)
VERSION_QUERIES = {"Xcomposite": ("XCompositeQueryVersion", 0, 4), "Xrandr": ("XRRQueryVersion", 1, 5),
                   "XRes": ("XResQueryVersion", 1, 2), "Xext": ("XShapeQueryVersion", 1, 1),
                   "Xdamage": ("XDamageQueryVersion", 1, 1), "Xsync": ("XSyncInitialize", 3, 1)}
IDLE_COUNTER = b"IDLETIME"  # SYNC's system counter of the time since the last input of any device, in ms
# Every call on a connection of this module's is made under this one lock, whatever the connection and the thread:
# without `XInitThreads` Xlib keeps some state for all displays (the extensions' lists of displays) unguarded.
X_LOCK = threading.RLock()


class XUnavailable(OSError):
    """What the X server or a library cannot give here: no display, a library or an extension missing."""


class XErrorEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("display", ctypes.c_void_p), ("resourceid", XID),
                ("serial", ctypes.c_ulong), ("error_code", ctypes.c_ubyte), ("request_code", ctypes.c_ubyte),
                ("minor_code", ctypes.c_ubyte)]


class XWindowAttributes(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("width", ctypes.c_int), ("height", ctypes.c_int),
                ("border_width", ctypes.c_int), ("depth", ctypes.c_int), ("visual", ctypes.c_void_p),
                ("root", Window), ("class_", ctypes.c_int), ("bit_gravity", ctypes.c_int),
                ("win_gravity", ctypes.c_int), ("backing_store", ctypes.c_int), ("backing_planes", ctypes.c_ulong),
                ("backing_pixel", ctypes.c_ulong), ("save_under", Bool), ("colormap", ctypes.c_ulong),
                ("map_installed", Bool), ("map_state", ctypes.c_int), ("all_event_masks", ctypes.c_long),
                ("your_event_mask", ctypes.c_long), ("do_not_propagate_mask", ctypes.c_long),
                ("override_redirect", Bool), ("screen", ctypes.c_void_p)]


class _ImageFuncs(ctypes.Structure):
    _fields_ = [("create_image", ctypes.c_void_p), ("destroy_image", ctypes.c_void_p),
                ("get_pixel", ctypes.c_void_p), ("put_pixel", ctypes.c_void_p), ("sub_image", ctypes.c_void_p),
                ("add_pixel", ctypes.c_void_p)]


class XImage(ctypes.Structure):
    _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int), ("xoffset", ctypes.c_int),
                ("format", ctypes.c_int), ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int),
                ("bitmap_unit", ctypes.c_int), ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int),
                ("depth", ctypes.c_int), ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int),
                ("red_mask", ctypes.c_ulong), ("green_mask", ctypes.c_ulong), ("blue_mask", ctypes.c_ulong),
                ("obdata", ctypes.c_void_p), ("f", _ImageFuncs)]


class XRRMonitorInfo(ctypes.Structure):
    _fields_ = [("name", Atom), ("primary", Bool), ("automatic", Bool), ("noutput", ctypes.c_int),
                ("x", ctypes.c_int), ("y", ctypes.c_int), ("width", ctypes.c_int), ("height", ctypes.c_int),
                ("mwidth", ctypes.c_int), ("mheight", ctypes.c_int), ("outputs", ctypes.POINTER(ctypes.c_ulong))]


class XResClientIdSpec(ctypes.Structure):
    _fields_ = [("client", XID), ("mask", ctypes.c_uint)]


class XResClientIdValue(ctypes.Structure):
    _fields_ = [("spec", XResClientIdSpec), ("length", ctypes.c_long), ("value", ctypes.c_void_p)]


class Visual(ctypes.Structure):
    _fields_ = [("ext_data", ctypes.c_void_p), ("visualid", ctypes.c_ulong), ("class_", ctypes.c_int),
                ("red_mask", ctypes.c_ulong), ("green_mask", ctypes.c_ulong), ("blue_mask", ctypes.c_ulong),
                ("bits_per_rgb", ctypes.c_int), ("map_entries", ctypes.c_int)]


class XTextProperty(ctypes.Structure):
    _fields_ = [("value", ctypes.c_void_p), ("encoding", Atom), ("format", ctypes.c_int), ("nitems", ctypes.c_ulong)]


class XRectangle(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short), ("width", ctypes.c_ushort),
                ("height", ctypes.c_ushort)]


class XSyncValue(ctypes.Structure):
    """SYNC's 64-bit value: its high half signed, its low half unsigned (sync.h)."""

    _fields_ = [("hi", ctypes.c_int), ("lo", ctypes.c_uint)]


class XSyncSystemCounter(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char_p), ("counter", XID), ("resolution", XSyncValue)]


class XClientMessageEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", Bool),
                ("display", ctypes.c_void_p), ("window", Window), ("message_type", Atom), ("format", ctypes.c_int),
                ("data", ctypes.c_long * 5)]


class XVisualInfo(ctypes.Structure):
    _fields_ = [("visual", ctypes.c_void_p), ("visualid", ctypes.c_ulong), ("screen", ctypes.c_int),
                ("depth", ctypes.c_int), ("class_", ctypes.c_int), ("red_mask", ctypes.c_ulong),
                ("green_mask", ctypes.c_ulong), ("blue_mask", ctypes.c_ulong), ("colormap_size", ctypes.c_int),
                ("bits_per_rgb", ctypes.c_int)]


class XSetWindowAttributes(ctypes.Structure):
    _fields_ = [("background_pixmap", Pixmap), ("background_pixel", ctypes.c_ulong), ("border_pixmap", Pixmap),
                ("border_pixel", ctypes.c_ulong), ("bit_gravity", ctypes.c_int), ("win_gravity", ctypes.c_int),
                ("backing_store", ctypes.c_int), ("backing_planes", ctypes.c_ulong),
                ("backing_pixel", ctypes.c_ulong), ("save_under", Bool), ("event_mask", ctypes.c_long),
                ("do_not_propagate_mask", ctypes.c_long), ("override_redirect", Bool), ("colormap", ctypes.c_ulong),
                ("cursor", ctypes.c_ulong)]


class XAnyEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", Bool),
                ("display", ctypes.c_void_p), ("window", Window)]


class XButtonEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", Bool),
                ("display", ctypes.c_void_p), ("window", Window), ("root", Window), ("subwindow", Window),
                ("time", ctypes.c_ulong), ("x", ctypes.c_int), ("y", ctypes.c_int), ("x_root", ctypes.c_int),
                ("y_root", ctypes.c_int), ("state", ctypes.c_uint), ("button", ctypes.c_uint), ("same_screen", Bool)]


class XKeyEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", Bool),
                ("display", ctypes.c_void_p), ("window", Window), ("root", Window), ("subwindow", Window),
                ("time", ctypes.c_ulong), ("x", ctypes.c_int), ("y", ctypes.c_int), ("x_root", ctypes.c_int),
                ("y_root", ctypes.c_int), ("state", ctypes.c_uint), ("keycode", ctypes.c_uint), ("same_screen", Bool)]


class XMotionEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", Bool),
                ("display", ctypes.c_void_p), ("window", Window), ("root", Window), ("subwindow", Window),
                ("time", ctypes.c_ulong), ("x", ctypes.c_int), ("y", ctypes.c_int), ("x_root", ctypes.c_int),
                ("y_root", ctypes.c_int), ("state", ctypes.c_uint), ("is_hint", ctypes.c_char), ("same_screen", Bool)]


class XModifierKeymap(ctypes.Structure):
    _fields_ = [("max_keypermod", ctypes.c_int), ("modifiermap", ctypes.POINTER(ctypes.c_ubyte))]


class XPropertyEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", Bool),
                ("display", ctypes.c_void_p), ("window", Window), ("atom", Atom), ("time", ctypes.c_ulong),
                ("state", ctypes.c_int)]


class XConfigureEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", Bool),
                ("display", ctypes.c_void_p), ("event", Window), ("window", Window), ("x", ctypes.c_int),
                ("y", ctypes.c_int), ("width", ctypes.c_int), ("height", ctypes.c_int),
                ("border_width", ctypes.c_int), ("above", Window), ("override_redirect", Bool)]


class XDestroyWindowEvent(ctypes.Structure):
    """DestroyNotify's event - and the fields UnmapNotify's, MapNotify's and ReparentNotify's begin with, in the same
    places: the window selected on (*event*) and the window it tells of (*window*)."""

    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", Bool),
                ("display", ctypes.c_void_p), ("event", Window), ("window", Window)]


class XEvent(ctypes.Union):
    _fields_ = [("type", ctypes.c_int), ("xany", XAnyEvent), ("xclient", XClientMessageEvent),
                ("xbutton", XButtonEvent), ("xmotion", XMotionEvent), ("xkey", XKeyEvent),
                ("xproperty", XPropertyEvent), ("xconfigure", XConfigureEvent),
                ("xdestroywindow", XDestroyWindowEvent), ("pad", ctypes.c_long * 24)]


ERROR_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(XErrorEvent))

_P = ctypes.POINTER
_c_int, _c_uint, _c_ulong, _c_long, _vp = ctypes.c_int, ctypes.c_uint, ctypes.c_ulong, ctypes.c_long, ctypes.c_void_p
# name -> (argument types, result type), per library
PROTOTYPES: dict[str, dict[str, tuple[list[Any], Any]]] = {
    "X11": {
        "XOpenDisplay": ([ctypes.c_char_p], _vp),
        "XCloseDisplay": ([_vp], _c_int),
        "XDefaultRootWindow": ([_vp], Window),
        "XDefaultScreen": ([_vp], _c_int),
        "XDisplayWidth": ([_vp, _c_int], _c_int),
        "XDisplayHeight": ([_vp, _c_int], _c_int),
        "XInternAtom": ([_vp, ctypes.c_char_p, Bool], Atom),
        "XGetAtomName": ([_vp, Atom], _vp),
        "XGetWindowProperty": ([_vp, Window, Atom, _c_long, _c_long, Bool, Atom, _P(Atom), _P(_c_int), _P(_c_ulong),
                                _P(_c_ulong), _P(_vp)], _c_int),
        "XFree": ([_vp], _c_int),
        "XGetWindowAttributes": ([_vp, Window, _P(XWindowAttributes)], Status),
        "XGetGeometry": ([_vp, Drawable, _P(Window), _P(_c_int), _P(_c_int), _P(_c_uint), _P(_c_uint), _P(_c_uint),
                          _P(_c_uint)], Status),
        "XTranslateCoordinates": ([_vp, Window, Window, _c_int, _c_int, _P(_c_int), _P(_c_int), _P(Window)], Bool),
        "XQueryTree": ([_vp, Window, _P(Window), _P(Window), _P(_P(Window)), _P(_c_uint)], Status),
        "XQueryPointer": ([_vp, Window, _P(Window), _P(Window), _P(_c_int), _P(_c_int), _P(_c_int), _P(_c_int),
                           _P(_c_uint)], Bool),
        "XGetImage": ([_vp, Drawable, _c_int, _c_int, _c_uint, _c_uint, _c_ulong, _c_int], _P(XImage)),
        "XDestroyImage": ([_P(XImage)], _c_int),
        "XFreePixmap": ([_vp, Pixmap], _c_int),
        "XSync": ([_vp, Bool], _c_int),
        "XSetErrorHandler": ([ERROR_HANDLER], ERROR_HANDLER),
        "Xutf8TextPropertyToTextList": ([_vp, _P(XTextProperty), _P(_P(ctypes.c_char_p)), _P(_c_int)], _c_int),
        "XFreeStringList": ([_P(ctypes.c_char_p)], None),
        "XSendEvent": ([_vp, Window, Bool, _c_long, _P(XEvent)], Status),
        "XSetInputFocus": ([_vp, Window, _c_int, _c_ulong], _c_int),
        "XRaiseWindow": ([_vp, Window], _c_int),
        "XConnectionNumber": ([_vp], _c_int),
        "XPending": ([_vp], _c_int),
        "XNextEvent": ([_vp, _P(XEvent)], _c_int),
        "XSelectInput": ([_vp, Window, _c_long], _c_int),
        "XFlush": ([_vp], _c_int),
        "XGetSelectionOwner": ([_vp, Atom], Window),
        "XMatchVisualInfo": ([_vp, _c_int, _c_int, _c_int, _P(XVisualInfo)], Status),
        "XCreateColormap": ([_vp, Window, _vp, _c_int], _c_ulong),
        "XFreeColormap": ([_vp, _c_ulong], _c_int),
        "XCreateWindow": ([_vp, Window, _c_int, _c_int, _c_uint, _c_uint, _c_uint, _c_int, _c_uint, _vp, _c_ulong,
                           _P(XSetWindowAttributes)], Window),
        "XDestroyWindow": ([_vp, Window], _c_int),
        "XMapRaised": ([_vp, Window], _c_int),
        "XMapWindow": ([_vp, Window], _c_int),
        "XRestackWindows": ([_vp, _P(Window), _c_int], _c_int),
        "XUnmapWindow": ([_vp, Window], _c_int),
        "XMoveResizeWindow": ([_vp, Window, _c_int, _c_int, _c_uint, _c_uint], _c_int),
        "XMoveWindow": ([_vp, Window, _c_int, _c_int], _c_int),
        "XCreatePixmap": ([_vp, Drawable, _c_uint, _c_uint, _c_uint], Pixmap),
        "XCreateGC": ([_vp, Drawable, _c_ulong, _vp], _vp),
        "XFreeGC": ([_vp, _vp], _c_int),
        "XCreateImage": ([_vp, _vp, _c_uint, _c_int, _c_int, _vp, _c_uint, _c_uint, _c_int, _c_int], _P(XImage)),
        "XPutImage": ([_vp, Drawable, _vp, _P(XImage), _c_int, _c_int, _c_int, _c_int, _c_uint, _c_uint], _c_int),
        "XSetWindowBackgroundPixmap": ([_vp, Window, Pixmap], _c_int),
        "XClearWindow": ([_vp, Window], _c_int),
        "XChangeProperty": ([_vp, Window, Atom, Atom, _c_int, _c_int, _vp, _c_int], _c_int),
        "XImageByteOrder": ([_vp], _c_int),
        "XKeysymToKeycode": ([_vp, _c_ulong], ctypes.c_ubyte),
        "XGetModifierMapping": ([_vp], _P(XModifierKeymap)),
        "XFreeModifiermap": ([_P(XModifierKeymap)], _c_int),
        "XRefreshKeyboardMapping": ([_P(XEvent)], _c_int),
        "XGrabKey": ([_vp, _c_int, _c_uint, Window, Bool, _c_int, _c_int], _c_int),
        "XUngrabKey": ([_vp, _c_int, _c_uint, Window], _c_int),
        "XGrabButton": ([_vp, _c_uint, _c_uint, Window, Bool, _c_uint, _c_int, _c_int, Window, _c_ulong], _c_int),
        "XUngrabButton": ([_vp, _c_uint, _c_uint, Window], _c_int),
        "XAllowEvents": ([_vp, _c_int, _c_ulong], _c_int),
        "XCreateFontCursor": ([_vp, _c_uint], _c_ulong),
        "XDefineCursor": ([_vp, Window, _c_ulong], _c_int),
        "XFreeCursor": ([_vp, _c_ulong], _c_int),
    },
    "Xcomposite": {
        "XCompositeQueryExtension": ([_vp, _P(_c_int), _P(_c_int)], Bool),
        "XCompositeQueryVersion": ([_vp, _P(_c_int), _P(_c_int)], Status),
        "XCompositeRedirectWindow": ([_vp, Window, _c_int], None),
        "XCompositeUnredirectWindow": ([_vp, Window, _c_int], None),
        "XCompositeNameWindowPixmap": ([_vp, Window], Pixmap),
    },
    "Xrandr": {
        "XRRQueryExtension": ([_vp, _P(_c_int), _P(_c_int)], Bool),
        "XRRQueryVersion": ([_vp, _P(_c_int), _P(_c_int)], Status),
        "XRRGetMonitors": ([_vp, Window, Bool, _P(_c_int)], _P(XRRMonitorInfo)),
        "XRRFreeMonitors": ([_P(XRRMonitorInfo)], None),
    },
    "XRes": {
        "XResQueryExtension": ([_vp, _P(_c_int), _P(_c_int)], Bool),
        "XResQueryVersion": ([_vp, _P(_c_int), _P(_c_int)], Status),
        "XResQueryClientIds": ([_vp, _c_long, _P(XResClientIdSpec), _P(_c_long), _P(_P(XResClientIdValue))],
                               Status),
        "XResGetClientPid": ([_P(XResClientIdValue)], _c_int),
        "XResClientIdsDestroy": ([_c_long, _P(XResClientIdValue)], None),
    },
    "Xext": {
        "XShapeQueryExtension": ([_vp, _P(_c_int), _P(_c_int)], Bool),
        "XShapeQueryVersion": ([_vp, _P(_c_int), _P(_c_int)], Status),
        "XShapeGetRectangles": ([_vp, Window, _c_int, _P(_c_int), _P(_c_int)], _P(XRectangle)),
        "XShapeCombineRectangles": ([_vp, Window, _c_int, _c_int, _c_int, _P(XRectangle), _c_int, _c_int, _c_int],
                                    None),
    },
    "Xdamage": {
        "XDamageQueryExtension": ([_vp, _P(_c_int), _P(_c_int)], Bool),
        "XDamageQueryVersion": ([_vp, _P(_c_int), _P(_c_int)], Status),
        "XDamageCreate": ([_vp, Drawable, _c_int], XID),
        "XDamageSubtract": ([_vp, XID, XID, XID], None),
        "XDamageDestroy": ([_vp, XID], None),
    },
    "Xsync": {
        "XSyncQueryExtension": ([_vp, _P(_c_int), _P(_c_int)], Bool),
        "XSyncInitialize": ([_vp, _P(_c_int), _P(_c_int)], Status),
        "XSyncListSystemCounters": ([_vp, _P(_c_int)], _P(XSyncSystemCounter)),
        "XSyncFreeSystemCounterList": ([_P(XSyncSystemCounter)], None),
        "XSyncQueryCounter": ([_vp, XID, _P(XSyncValue)], Status),
    },
}

_loaded: dict[str, ctypes.CDLL | None] = {}
_load_lock = threading.Lock()


def library(name: str) -> ctypes.CDLL | None:
    """The library *name* (a key of `SONAMES`) with its functions' prototypes set, loaded once; None where it is not
    there."""
    with _load_lock:
        if name not in _loaded:
            _loaded[name] = _load(name)
        return _loaded[name]


def _load(name: str) -> ctypes.CDLL | None:
    for soname in SONAMES[name]:
        try:
            lib = ctypes.CDLL(soname)
            break
        except OSError:
            continue
    else:
        found = ctypes.util.find_library(name)
        if not found:
            return None
        try:
            lib = ctypes.CDLL(found)
        except OSError:
            return None
    for function, (argtypes, restype) in PROTOTYPES[name].items():
        try:
            f = getattr(lib, function)
        except AttributeError:
            if name == "X11":
                return None  # (no libX11 that is one)
            continue  # (an older library without that call: asked for, it is missing)
        f.argtypes, f.restype = argtypes, restype
    return lib


# ------------------------------------------------------------------ errors
_errors: dict[int, list[tuple[int, int, int, int]]] = {}  # an own display -> (error, request, minor, resource) noted
_previous: Any = None  # the handler before this module's (Tk's, or Xlib's default)
_handler: Any = None  # this module's, kept alive as long as the process


def _on_error(display: int | None, event: Any) -> int:
    """The X error handler (see the module): an own connection's error noted, another display's handed on."""
    try:
        noted = _errors.get(int(display or 0))
        if noted is not None:
            e = event.contents
            noted.append((int(e.error_code), int(e.request_code), int(e.minor_code), int(e.resourceid)))
            del noted[:-64]  # (a long run of errors no one took: the newest kept)
            return 0
        if _previous:
            return int(_previous(display, event))
    except Exception:  # noqa: BLE001 - a callback from Xlib must never raise
        pass
    return 0


def _install_handler(x11: ctypes.CDLL) -> None:
    global _previous, _handler
    if _handler is None:
        _handler = ERROR_HANDLER(_on_error)
        _previous = x11.XSetErrorHandler(_handler)


# ------------------------------------------------------------------ the connection
class Connection:
    """One connection to the X server ($DISPLAY): its root window, the atoms it interned, the extensions it found and
    the windows it redirected (`redirect`). Used under its lock (`use`; `X_LOCK`, every connection's), by any
    thread."""

    def __init__(self) -> None:
        x11 = library("X11")
        if x11 is None:
            raise XUnavailable("libX11 is not installed")
        name = os.environ.get("DISPLAY", "")
        if not name:
            raise XUnavailable("no X display ($DISPLAY is not set)")
        with _load_lock:
            _install_handler(x11)
        self.lock = X_LOCK
        with self.lock:
            dpy = x11.XOpenDisplay(None)
            if not dpy:
                raise XUnavailable(f"the X display {name} cannot be opened")
            self.x11, self.dpy, self.name = x11, int(dpy), name
            _errors[self.dpy] = []
            self.root = int(x11.XDefaultRootWindow(dpy))
            self.screen = int(x11.XDefaultScreen(dpy))
        self._atoms: dict[str, int] = {}
        self._extensions: dict[str, ctypes.CDLL | None] = {}
        self.event_bases: dict[str, int] = {}  # an extension found -> the number of its first event
        self.versions: dict[str, tuple[int, int]] = {}  # ... -> its version the server speaks ((0, 0): not told)
        self._redirected: list[int] = []
        self._idle_counter: int | None = None  # SYNC's IDLETIME counter (0: none; None: not looked for yet)

    @contextmanager
    def use(self) -> Iterator["Connection"]:
        """The connection to oneself while the block runs (its lock held); the errors the block's requests brought
        are dropped at its end (each call there tells by its own result whether it worked)."""
        with self.lock:
            try:
                yield self
            finally:
                self.errors()

    def errors(self) -> list[tuple[int, int, int, int]]:
        """The errors the requests made so far brought (after a round trip that has them all in): (error code,
        request code, minor code, resource), oldest first; taken."""
        self.x11.XSync(self.dpy, 0)
        noted = _errors.get(self.dpy, [])
        taken = list(noted)
        noted.clear()
        return taken

    def extension(self, name: str) -> ctypes.CDLL | None:
        """The library of the extension *name* (a key of `EXTENSION_QUERIES`: "Xext" for Shape) when the server has
        the extension too, the version this connection speaks told to the server (`VERSION_QUERIES`; the server's in
        `versions`, its first event's number in `event_bases`); None where either is missing."""
        if name not in self._extensions:
            lib = library(name)
            query = EXTENSION_QUERIES[name]
            found = None
            if lib is not None and hasattr(lib, query):
                event, error = ctypes.c_int(), ctypes.c_int()
                if getattr(lib, query)(self.dpy, ctypes.byref(event), ctypes.byref(error)):
                    found = lib
                    self.event_bases[name] = int(event.value)
                    self.versions[name] = self._version(lib, name)
            self._extensions[name] = found
        return self._extensions[name]

    def _version(self, lib: ctypes.CDLL, name: str) -> tuple[int, int]:
        call, major, minor = VERSION_QUERIES[name]
        if not hasattr(lib, call):
            return 0, 0
        server_major, server_minor = ctypes.c_int(major), ctypes.c_int(minor)  # (ours in, the server's out)
        if not getattr(lib, call)(self.dpy, ctypes.byref(server_major), ctypes.byref(server_minor)):
            return 0, 0
        return int(server_major.value), int(server_minor.value)

    def atom(self, name: str) -> int:
        if name not in self._atoms:
            self._atoms[name] = int(self.x11.XInternAtom(self.dpy, name.encode("ascii"), 0))
        return self._atoms[name]

    def atom_name(self, atom: int) -> str:
        if not atom:
            return ""
        pointer = self.x11.XGetAtomName(self.dpy, atom)
        if not pointer:
            return ""
        try:
            return (ctypes.string_at(pointer) or b"").decode("latin-1")
        finally:
            self.x11.XFree(pointer)

    def prop(self, window: int, name: str, kind: int = ANY_PROPERTY_TYPE) -> tuple[int, int, Any] | None:
        """The property *name* of *window*: (its type, its format, its value - bytes for format 8, a list of ints for
        16 and 32); None where it is not set or the window is gone."""
        actual, fmt, count, after = Atom(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong()
        data = ctypes.c_void_p()
        status = self.x11.XGetWindowProperty(self.dpy, window, self.atom(name), 0, MAX_PROPERTY_LONGS, 0, kind,
                                             ctypes.byref(actual), ctypes.byref(fmt), ctypes.byref(count),
                                             ctypes.byref(after), ctypes.byref(data))
        try:
            if status != SUCCESS or not actual.value:
                return None
            n, address = int(count.value), data.value
            if not address or n == 0:
                value: Any = b"" if fmt.value == 8 else []
            elif fmt.value == 8:
                value = ctypes.string_at(address, n)
            elif fmt.value == 16:
                value = list((ctypes.c_ushort * n).from_address(address))
            elif fmt.value == 32:  # (each a C long, whatever its size: Xlib's rule)
                value = list((ctypes.c_ulong * n).from_address(address))
            else:
                return None
            return int(actual.value), int(fmt.value), value
        finally:
            if data.value:
                self.x11.XFree(data)

    def cardinals(self, window: int, name: str) -> list[int] | None:
        """A property of 32-bit numbers (CARDINAL, WINDOW, ATOM) as a list; None where it is not set."""
        found = self.prop(window, name)
        if found is None or found[1] != 32:
            return None
        return [int(v) & 0xFFFFFFFF for v in found[2]]

    def text(self, window: int, name: str) -> str | None:
        """A text property of *window* (WM_NAME, WM_CLASS, ...) as text, its NULs kept (WM_CLASS is two strings):
        UTF8_STRING as UTF-8, STRING as Latin-1, any other encoding (COMPOUND_TEXT, an older program's title) through
        Xlib's own conversion; None where it is not set."""
        found = self.prop(window, name)
        if found is None or found[1] != 8:
            return None
        kind, _fmt, raw = found
        if kind == self.atom("UTF8_STRING"):
            return raw.decode("utf-8", "replace")
        if kind == XA_STRING:
            return raw.decode("latin-1")
        buffer = ctypes.create_string_buffer(raw, len(raw))
        prop = XTextProperty(ctypes.addressof(buffer), kind, 8, len(raw))
        strings, count = ctypes.POINTER(ctypes.c_char_p)(), ctypes.c_int()
        status = self.x11.Xutf8TextPropertyToTextList(self.dpy, ctypes.byref(prop), ctypes.byref(strings),
                                                      ctypes.byref(count))
        if status < 0 or not strings:
            return raw.decode("latin-1")  # (no converter for it in this locale: its ASCII part is right)
        try:
            return "\0".join((strings[i] or b"").decode("utf-8", "replace") for i in range(count.value))
        finally:
            self.x11.XFreeStringList(strings)

    def masks(self, attrs: XWindowAttributes) -> tuple[int, int, int]:
        """The red, green and blue masks of the visual of a window (*attrs*: its attributes): what an image of a
        pixmap of it does not carry (Xlib gives a pixmap's image no visual)."""
        if attrs.visual:
            visual = Visual.from_address(attrs.visual)
            masks = (int(visual.red_mask), int(visual.green_mask), int(visual.blue_mask))
            if all(masks):
                return masks
        return TRUE_COLOUR_MASKS

    def input_empty(self, window: int) -> bool:
        """Whether *window* takes no pointer input anywhere: its input region (Shape 1.1) is empty - a see-through,
        click-through window such as a compositing manager's overlay or TASlation's layer. False where it cannot be
        told."""
        shape = self.extension("Xext")
        if shape is None or not hasattr(shape, "XShapeGetRectangles"):
            return False
        self.errors()  # (an earlier request's error is not this one's)
        count, ordering = ctypes.c_int(), ctypes.c_int()
        rects = shape.XShapeGetRectangles(self.dpy, window, SHAPE_INPUT, ctypes.byref(count), ctypes.byref(ordering))
        if rects:
            self.x11.XFree(rects)
        return not self.errors() and count.value == 0

    def set_input(self, window: int, boxes: Sequence[tuple[int, int, int, int]]) -> bool:
        """*window*'s input region (Shape 1.1) made of *boxes* (left, top, right, bottom in the window; `rectangles`):
        where it takes the pointer - with none, nowhere: every press, wheel and move goes to the window under it, and
        the server's own hit test passes it by (`child_at`). Whether it was set (False without Shape 1.1)."""
        shape = self.extension("Xext")
        if (shape is None or not hasattr(shape, "XShapeCombineRectangles")
                or self.versions.get("Xext", (0, 0)) < (1, 1)):
            return False
        rects = rectangles(boxes)
        array = (XRectangle * max(1, len(rects)))(*(XRectangle(*r) for r in rects))
        self.errors()  # (an earlier request's error is not this one's)
        shape.XShapeCombineRectangles(self.dpy, window, SHAPE_INPUT, 0, 0, array, len(rects), SHAPE_SET, UNSORTED)
        return not self.errors()

    def child_at(self, x: int, y: int) -> int:
        """The root's child that takes the pointer at (*x*, *y*) on the screen: the topmost mapped one whose input
        region holds the point, as the server finds the window of a press (XTranslateCoordinates, which honours input
        regions); 0 for none."""
        rx, ry, child = ctypes.c_int(), ctypes.c_int(), Window()
        if not self.x11.XTranslateCoordinates(self.dpy, self.root, self.root, x, y, ctypes.byref(rx), ctypes.byref(ry),
                                              ctypes.byref(child)):
            return 0
        return int(child.value or 0)

    def argb_visual(self) -> XVisualInfo | None:
        """The screen's TrueColor visual of depth 32: a window of it has an alpha channel, which a compositing manager
        blends it by (`compositing`); None where the server has none."""
        info = XVisualInfo()
        if not self.x11.XMatchVisualInfo(self.dpy, self.screen, 32, TRUE_COLOR, ctypes.byref(info)):
            return None
        return info

    def compositing(self) -> bool:
        """Whether a compositing manager runs on the screen (it owns the selection _NET_WM_CM_S<screen>, EWMH): only
        then does a window of depth 32 show what lies under it where its alpha is below full - without one the server
        shows its colour bytes as they are."""
        return bool(self.x11.XGetSelectionOwner(self.dpy, self.atom(f"_NET_WM_CM_S{self.screen}")))

    def set_prop(self, window: int, name: str, kind: int, value: bytes | Sequence[int]) -> None:
        """The property *name* of *window* set to *value* of the type *kind* (an atom): bytes of format 8, or numbers
        of format 32 (each a C long, Xlib's rule for that format)."""
        if isinstance(value, bytes):
            data: Any = ctypes.create_string_buffer(value, max(1, len(value)))
            fmt, count = 8, len(value)
        else:
            data = (ctypes.c_ulong * max(1, len(value)))(*value)
            fmt, count = 32, len(value)
        self.x11.XChangeProperty(self.dpy, window, self.atom(name), kind, fmt, PROP_MODE_REPLACE, data, count)

    def send_to_root(self, window: int, message: str, data: tuple[int, ...]) -> bool:
        """The client message *message* about *window* with up to five numbers *data*, sent to the root window as
        the window manager listens for it (EWMH: a request to the window manager, such as _NET_ACTIVE_WINDOW).
        Whether it was sent."""
        self.errors()  # (an earlier request's error is not this one's)
        event = XEvent()
        event.xclient.type = CLIENT_MESSAGE
        event.xclient.send_event = 1
        event.xclient.display = self.dpy
        event.xclient.window = window
        event.xclient.message_type = self.atom(message)
        event.xclient.format = 32
        for i, value in enumerate(data[:5]):
            event.xclient.data[i] = value
        sent = self.x11.XSendEvent(self.dpy, self.root, 0, SUBSTRUCTURE_REDIRECT | SUBSTRUCTURE_NOTIFY,
                                   ctypes.byref(event))
        return bool(sent) and not self.errors()

    def idle_ms(self) -> int | None:
        """How long ago the last input of any device came (a key, a button, the wheel, the pointer moved), in ms:
        SYNC's IDLETIME system counter (X servers since 1.6 have it, Xvfb too); None without SYNC or the counter."""
        sync = self.extension("Xsync")
        if sync is None or not hasattr(sync, "XSyncQueryCounter"):
            return None
        if self._idle_counter is None:
            self._idle_counter = 0
            n = ctypes.c_int()
            counters = sync.XSyncListSystemCounters(self.dpy, ctypes.byref(n))
            if counters:
                try:
                    for i in range(n.value):
                        if counters[i].name == IDLE_COUNTER:
                            self._idle_counter = int(counters[i].counter)
                finally:
                    sync.XSyncFreeSystemCounterList(counters)
        if not self._idle_counter:
            return None
        value = XSyncValue()
        if not sync.XSyncQueryCounter(self.dpy, self._idle_counter, ctypes.byref(value)):
            return None
        return (int(value.hi) << 32) | int(value.lo)

    def restack(self, windows: Sequence[int]) -> bool:
        """*windows* (top-level windows: frames, or windows of no frame) stacked one directly under the other, the
        first kept where it is (XRestackWindows: a window manager that frames them is asked, as for any other
        configure of a top-level window). Whether it was done."""
        if len(windows) < 2 or not all(windows):
            return False
        self.errors()  # (an earlier request's error is not this one's)
        array = (Window * len(windows))(*windows)
        self.x11.XRestackWindows(self.dpy, array, len(windows))
        return not self.errors()

    def select(self, window: int, mask: int) -> bool:
        """The events of *mask* (STRUCTURE_NOTIFY, PROPERTY_CHANGE, ...; 0: none any more) of *window* asked for on
        this connection: its own selection on the window, which leaves the window and every other client's selection
        on it as they are. Whether it was made (False: no such window)."""
        if not window:
            return False
        self.errors()  # (an earlier request's error is not this one's)
        self.x11.XSelectInput(self.dpy, window, mask)
        return not self.errors()

    def attributes(self, window: int) -> XWindowAttributes | None:
        """XGetWindowAttributes of *window*; None for no window."""
        if not window:
            return None
        attrs = XWindowAttributes()
        if not self.x11.XGetWindowAttributes(self.dpy, window, ctypes.byref(attrs)):
            return None
        return attrs

    def geometry(self, drawable: int) -> tuple[int, int, int, int, int, int] | None:
        """(x, y in its parent, width, height, border width, depth) of *drawable*; None for none."""
        root, x, y = Window(), ctypes.c_int(), ctypes.c_int()
        w, h, border, depth = ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()
        if not drawable or not self.x11.XGetGeometry(self.dpy, drawable, ctypes.byref(root), ctypes.byref(x),
                                                     ctypes.byref(y), ctypes.byref(w), ctypes.byref(h),
                                                     ctypes.byref(border), ctypes.byref(depth)):
            return None
        return x.value, y.value, w.value, h.value, border.value, depth.value

    def on_root(self, window: int, x: int = 0, y: int = 0) -> tuple[int, int] | None:
        """The point (*x*, *y*) of *window* on the screen (the root's coordinates); None for no window."""
        rx, ry, child = ctypes.c_int(), ctypes.c_int(), Window()
        if not window or not self.x11.XTranslateCoordinates(self.dpy, window, self.root, x, y, ctypes.byref(rx),
                                                            ctypes.byref(ry), ctypes.byref(child)):
            return None
        return rx.value, ry.value

    def tree(self, window: int) -> tuple[int, list[int]] | None:
        """(the parent, the children bottom to top) of *window*; None for no window."""
        root, parent = Window(), Window()
        children, count = ctypes.POINTER(Window)(), ctypes.c_uint()
        if not window or not self.x11.XQueryTree(self.dpy, window, ctypes.byref(root), ctypes.byref(parent),
                                                 ctypes.byref(children), ctypes.byref(count)):
            return None
        try:
            return int(parent.value), [int(children[i]) for i in range(count.value)]
        finally:
            if children:
                self.x11.XFree(children)

    def pointer(self) -> tuple[int, int, int] | None:
        """(x, y on the screen, the child of the root under it - 0 for none) of the mouse pointer."""
        found = self.query_pointer()
        return found[:3] if found is not None else None

    def buttons(self) -> int:
        """The pointer's buttons and the modifier keys held now (XQueryPointer's state: BUTTON1_MASK, ...); 0 where
        it cannot be told."""
        found = self.query_pointer()
        return found[3] if found is not None else 0

    def numlock_mask(self) -> int:
        """The modifier Num Lock is on this server (one of Mod1-Mod5, as its modifier mapping has it: `modifier_mask`);
        0 where no key is Num Lock."""
        code = int(self.x11.XKeysymToKeycode(self.dpy, XK_NUM_LOCK) or 0)
        found = self.x11.XGetModifierMapping(self.dpy) if code else None
        if not found:
            return 0
        try:
            keymap = found.contents
            per = int(keymap.max_keypermod)
            rows = [[int(keymap.modifiermap[row * per + k]) for k in range(per)] for row in range(8)]
        finally:
            self.x11.XFreeModifiermap(found)
        return modifier_mask(rows, code)

    def grab_key(self, keycode: int, modifiers: int, window: int, sync: bool) -> tuple[int, tuple[int, ...]]:
        """A passive grab of the key *keycode* pressed with exactly *modifiers* on *window*, once for each way Caps Lock
        and Num Lock may be (`lock_variants`: a grab is of exactly its modifiers). *sync*: at a press the keyboard is
        frozen until this connection lets the press go on (XAllowEvents with REPLAY_KEYBOARD: the keys service, which
        sees a turn key before the viewer gets it); else the press is this connection's alone (a key of TASlation's).
        (0, the modifier sets grabbed - for `ungrab_key`) where each grab was made; else (the server's error -
        BAD_ACCESS: another client holds the key -, ()), the grabs that were made let go again."""
        self.errors()  # (an earlier request's error is not these')
        sets = tuple(modifiers | extra for extra in lock_variants(self.numlock_mask()))
        mode = GRAB_MODE_SYNC if sync else GRAB_MODE_ASYNC
        for mods in sets:
            self.x11.XGrabKey(self.dpy, keycode, mods, window, 0, GRAB_MODE_ASYNC, mode)
        errors = self.errors()
        if errors:
            self.ungrab_key(keycode, sets, window)
            return errors[0][0] or BAD_ACCESS, ()
        return 0, sets

    def ungrab_key(self, keycode: int, sets: Sequence[int], window: int) -> None:
        """The grabs of `grab_key` let go (*sets*: the modifier sets it gave); a window gone takes its grabs with it."""
        for mods in sets:
            self.x11.XUngrabKey(self.dpy, keycode, mods, window)
        self.errors()

    def grab_button(self, button: int, modifiers: int, window: int) -> tuple[int, tuple[int, ...]]:
        """A passive grab of the pointer's *button* pressed with exactly *modifiers* over *window* (as `grab_key`:
        once for each way Caps Lock and Num Lock may be), the pointer frozen at the press until this connection lets
        it go on (XAllowEvents with REPLAY_POINTER: the press then goes where it would have gone). (0, the modifier
        sets grabbed) where each grab was made; else (the server's error, ()), the ones made let go again."""
        self.errors()
        sets = tuple(modifiers | extra for extra in lock_variants(self.numlock_mask()))
        for mods in sets:
            self.x11.XGrabButton(self.dpy, button, mods, window, 0, BUTTON_PRESS_MASK | BUTTON_RELEASE_MASK,
                                 GRAB_MODE_SYNC, GRAB_MODE_ASYNC, 0, 0)
        errors = self.errors()
        if errors:
            self.ungrab_button(button, sets, window)
            return errors[0][0] or BAD_ACCESS, ()
        return 0, sets

    def ungrab_button(self, button: int, sets: Sequence[int], window: int) -> None:
        """The grabs of `grab_button` let go."""
        for mods in sets:
            self.x11.XUngrabButton(self.dpy, button, mods, window)
        self.errors()

    def query_pointer(self) -> tuple[int, int, int, int] | None:
        """(x, y on the screen, the child of the root under it - 0 for none -, the buttons and modifiers held: the
        state's mask) of the mouse pointer, in one round trip; None where it cannot be told."""
        root, child = Window(), Window()
        rx, ry, wx, wy, mask = ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_uint()
        if not self.x11.XQueryPointer(self.dpy, self.root, ctypes.byref(root), ctypes.byref(child), ctypes.byref(rx),
                                      ctypes.byref(ry), ctypes.byref(wx), ctypes.byref(wy), ctypes.byref(mask)):
            return None
        return rx.value, ry.value, int(child.value or 0), int(mask.value)

    def screen_size(self) -> tuple[int, int]:
        return (int(self.x11.XDisplayWidth(self.dpy, self.screen)),
                int(self.x11.XDisplayHeight(self.dpy, self.screen)))

    def monitors(self) -> list[tuple[int, int, int, int]]:
        """The monitors as RandR (1.5) has them, (left, top, right, bottom) each; [] without RandR's monitors."""
        randr = self.extension("Xrandr")
        if randr is None or not hasattr(randr, "XRRGetMonitors"):
            return []
        count = ctypes.c_int()
        found = randr.XRRGetMonitors(self.dpy, self.root, 1, ctypes.byref(count))
        if not found:
            return []
        try:
            return [(m.x, m.y, m.x + m.width, m.y + m.height) for m in (found[i] for i in range(count.value))
                    if m.width > 0 and m.height > 0]
        finally:
            randr.XRRFreeMonitors(found)

    def client_pid(self, window: int) -> int:
        """The process of the X client that made *window*, as the server knows it (X-Resource 1.2: a client on this
        computer); 0 where it cannot be told."""
        xres = self.extension("XRes")
        if xres is None or not hasattr(xres, "XResQueryClientIds"):
            return 0
        spec = XResClientIdSpec(window, XRES_CLIENT_ID_PID_MASK)
        count, values = ctypes.c_long(), ctypes.POINTER(XResClientIdValue)()
        if xres.XResQueryClientIds(self.dpy, 1, ctypes.byref(spec), ctypes.byref(count), ctypes.byref(values)):
            return 0  # (a Status of an error: the extension is older than 1.2, or the window is gone)
        try:
            for i in range(count.value):
                pid = int(xres.XResGetClientPid(ctypes.byref(values[i])))
                if pid > 0:
                    return pid
            return 0
        finally:
            if values:
                xres.XResClientIdsDestroy(count, values)

    def redirect(self, window: int, keep: int = 4) -> bool:
        """*window* redirected off the screen (Composite, automatic: the server keeps showing it as ever), so that
        its own pixels can be named (`XCompositeNameWindowPixmap`) whatever lies over it; the windows redirected
        before beyond the last *keep* are given back. Whether it is redirected."""
        composite = self.extension("Xcomposite")
        if composite is None:
            return False
        if window in self._redirected:
            return True
        self.errors()  # (an earlier request's error is not this one's)
        composite.XCompositeRedirectWindow(self.dpy, window, COMPOSITE_REDIRECT_AUTOMATIC)
        if self.errors():
            return False
        self._redirected.append(window)
        while len(self._redirected) > keep:
            composite.XCompositeUnredirectWindow(self.dpy, self._redirected.pop(0), COMPOSITE_REDIRECT_AUTOMATIC)
        self.errors()  # (one gone meanwhile: nothing to give back)
        return True

    def forget(self, window: int) -> bool:
        """*window* no longer counted as redirected (it is gone, and the server undid it: its number may be another
        window's now). Whether it was counted."""
        if window in self._redirected:
            self._redirected.remove(window)
            return True
        return False

    def window_grab(self, window: int, box: tuple[int, int, int, int]) -> Any | None:
        """`grab` of *box* (x, y, width, height in the window, its border included) of the redirected *window*'s own
        pixels (`redirect`: its pixmap holds its border); None where they cannot be had (the window gone, unmapped or
        hidden with its parent, or the box outside it)."""
        composite = self.extension("Xcomposite")
        if composite is None:
            return None
        self.errors()  # (an earlier request's error is not this one's)
        pixmap = int(composite.XCompositeNameWindowPixmap(self.dpy, window) or 0)
        if self.errors() or not pixmap:
            if pixmap:
                self.x11.XFreePixmap(self.dpy, pixmap)
                self.errors()  # (the pixmap was never made)
            return None
        try:
            return self.grab(pixmap, box)
        finally:
            self.x11.XFreePixmap(self.dpy, pixmap)
            self.errors()

    def window_pixels(self, window: int, box: tuple[int, int, int, int],
                      masks: tuple[int, int, int]) -> np.ndarray | None:
        """`window_grab` as an RGB array, the window's visual having the colour *masks* (`masks`); None as there."""
        found = self.window_grab(window, box)
        if found is None:
            return None
        try:
            return rgb_of(found.contents, masks)
        finally:
            free_image(found)

    def grab(self, drawable: int, box: tuple[int, int, int, int]) -> Any | None:
        """XGetImage of *box* (x, y, width, height) of *drawable*: the image (a pointer to an XImage, which the caller
        frees with `free_image` - on any thread, without the lock: the image lives in this process alone); None where
        it cannot be had."""
        x, y, width, height = box
        if width <= 0 or height <= 0:
            return None
        found = self.x11.XGetImage(self.dpy, drawable, x, y, width, height, ALL_PLANES, Z_PIXMAP)
        if not found:
            self.errors()
            return None
        return found

    def image(self, drawable: int, box: tuple[int, int, int, int],
              masks: tuple[int, int, int] = TRUE_COLOUR_MASKS) -> np.ndarray | None:
        """`grab` as an RGB array (*masks*: the colour masks where the image has none, a pixmap's); None as there."""
        found = self.grab(drawable, box)
        if found is None:
            return None
        try:
            return rgb_of(found.contents, masks)
        finally:
            free_image(found)

    def close(self) -> None:
        """The connection closed: what it redirected given back, what it made destroyed (the server's doing). Its
        errors are noted until it is gone (an error of a display no longer noted would go to the handler before
        this module's, Xlib's own perhaps, which ends the process)."""
        with self.lock:
            if self.dpy:
                self.errors()
                self.x11.XCloseDisplay(self.dpy)
                _errors.pop(self.dpy, None)
                self.dpy = 0


def channel_bytes(masks: tuple[int, int, int], byte_order: int) -> tuple[int, int, int]:
    """Where red, green and blue are in a 32-bit pixel's four bytes as they lie in memory, from the image's masks
    (red_mask, green_mask, blue_mask: each a byte's worth of bits) and byte order (LSB_FIRST: the lowest byte
    first)."""
    found = []
    for mask in masks:
        shift = (mask & -mask).bit_length() - 1
        if mask <= 0 or shift % 8 or mask >> shift != 0xFF or shift > 24:
            raise ValueError(f"a channel mask {mask:#x} that is not one byte of four")
        byte = shift // 8
        found.append(byte if byte_order == LSB_FIRST else 3 - byte)
    return found[0], found[1], found[2]


def _pixels(image: XImage, masks: tuple[int, int, int]) -> tuple[np.ndarray, tuple[int, int, int]]:
    """The pixels of an XImage of ZPixmap's 32 bits a pixel (depth 24 or 32: what an X server of today gives) as
    they lie in its buffer, (height, width, 4) - a view, as long as the image lives - and where red, green and blue are
    in a pixel's bytes (`channel_bytes`; *masks* where the image carries none, a pixmap's)."""
    if image.bits_per_pixel != 32 or not image.data:
        raise ValueError(f"an image of {image.bits_per_pixel} bits a pixel (only 32 are read)")
    height, width, stride = int(image.height), int(image.width), int(image.bytes_per_line)
    own = (int(image.red_mask), int(image.green_mask), int(image.blue_mask))
    channels = channel_bytes(own if all(own) else masks, int(image.byte_order))
    raw = (ctypes.c_ubyte * (stride * height)).from_address(image.data)
    return np.frombuffer(raw, np.uint8).reshape(height, stride)[:, : width * 4].reshape(height, width, 4), channels


def rgb_of(image: XImage, masks: tuple[int, int, int] = TRUE_COLOUR_MASKS) -> np.ndarray:
    """An XImage (`_pixels`) as an RGB array, copied out of its buffer; *masks* where the image carries none."""
    rows, (r, g, b) = _pixels(image, masks)
    return np.ascontiguousarray(rows[:, :, [r, g, b]])  # (a copy: the buffer goes with the image)


def bgra_of(image: XImage, masks: tuple[int, int, int] = TRUE_COLOUR_MASKS, opaque: bool = True) -> np.ndarray:
    """An XImage (`_pixels`) as a BGRA array, a frame's (`wgc.Frame`): the image's own buffer where its bytes lie in
    that order already - what an X server on a little-endian computer gives -, valid as long as the image lives; else
    a copy in that order. With *opaque* (a window of depth 24, whose fourth byte is padding the server may leave as it
    is) the fourth byte is 255, as Windows' frames have it, so that a picture drawn again is of the very same bytes."""
    rows, (r, g, b) = _pixels(image, masks)
    pad = 6 - r - g - b  # (the byte that is none of the three: 0 + 1 + 2 + 3 = 6)
    if (b, g, r, pad) != (0, 1, 2, 3):
        rows = np.ascontiguousarray(rows[:, :, [b, g, r, pad]])
    if opaque:
        rows[:, :, 3] = 255  # (in the image's own buffer where it is not a copy: the image is the caller's)
    return rows


def free_image(image: Any) -> None:
    """An image of `Connection.grab` freed."""
    x11 = library("X11")
    if x11 is not None and image:
        x11.XDestroyImage(image)


def in_server_order(bgra: np.ndarray, masks: tuple[int, int, int], byte_order: int) -> np.ndarray:
    """A BGRA picture (height, width, 4) with its bytes laid out as a 32-bit pixel of the visual of *masks* lies in
    memory for a server of *byte_order* (`channel_bytes`; the alpha in the byte that is none of the three): the picture
    itself, contiguous, where it is in that order already - a server on a little-endian computer -, else a copy (A, R,
    G, B on a big-endian one)."""
    r, g, b = channel_bytes(masks, byte_order)
    alpha = 6 - r - g - b
    if (b, g, r, alpha) == (0, 1, 2, 3):
        return np.ascontiguousarray(bgra)
    out = np.empty_like(bgra)
    for source, at in enumerate((b, g, r, alpha)):
        out[:, :, at] = bgra[:, :, source]
    return out


def modifier_mask(rows: Sequence[Sequence[int]], keycode: int) -> int:
    """The mask of the modifier whose row of the server's modifier mapping holds *keycode* (*rows*: Shift, Lock,
    Control, Mod1-Mod5, each the keycodes of its keys, 0 for none); 0 where none does."""
    for index, row in enumerate(rows[:8]):
        if keycode and keycode in row:
            return 1 << index
    return 0


def lock_variants(numlock: int) -> tuple[int, ...]:
    """The modifiers a grab is made with besides its own, so that it holds whether Caps Lock and Num Lock (the
    modifier *numlock*; 0: none) are on or off: none, Caps Lock, Num Lock, both."""
    if not numlock or numlock == LOCK_MASK:
        return 0, LOCK_MASK
    return 0, LOCK_MASK, numlock, numlock | LOCK_MASK


def without_locks(state: int, numlock: int) -> int:
    """The modifiers of an event's *state* (Shift, Ctrl, Alt, ...: its low eight bits, not the buttons held) without
    Caps Lock and Num Lock (*numlock*), which no grab of TASlation's tells apart (`lock_variants`)."""
    return int(state) & 0xFF & ~(LOCK_MASK | int(numlock or 0))


def rectangles(boxes: Sequence[tuple[int, int, int, int]]) -> list[tuple[int, int, int, int]]:
    """Boxes (left, top, right, bottom) as the X protocol's rectangles (x, y, width, height), held to its 16-bit
    numbers (a box beyond them cut at their end); an empty box dropped."""
    found = []
    for left, top, right, bottom in boxes:
        left, top = max(-32768, min(32767, int(left))), max(-32768, min(32767, int(top)))
        width, height = min(65535, int(right) - left), min(65535, int(bottom) - top)
        if width > 0 and height > 0:
            found.append((left, top, width, height))
    return found


class Waker:
    """A pipe that ends a thread's wait on its connection at once: the thread selects on it (`fileno`) beside the
    connection's file and reads what came (`drain`) when it is readable; any thread writes a byte to it (`poke`). Open
    from its making until `close` (the thread's, as it ends), after which a poke writes nothing anywhere."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._read, self._write = os.pipe()
        os.set_blocking(self._write, False)

    def fileno(self) -> int:
        """The pipe's end to wait on (`select`); -1 once closed."""
        return self._read

    def poke(self) -> None:
        """(any thread) The wait ended at once: a byte written, unless the pipe is closed."""
        with self._lock:
            if self._write >= 0:
                try:
                    os.write(self._write, b"!")
                except OSError:  # (woken many times over already: the pipe is full)
                    pass

    def drain(self) -> None:
        """(the waiting thread, once a wait found it readable) What came read, so that the next wait waits."""
        try:
            os.read(self._read, 4096)
        except OSError:
            pass

    def close(self) -> None:
        """Both ends closed (a second close does nothing)."""
        with self._lock:
            for fd in (self._read, self._write):
                if fd >= 0:
                    os.close(fd)
            self._read = self._write = -1


_shared: Connection | None = None
_shared_lock = threading.Lock()


def shared() -> Connection:
    """The connection the desktop's questions share, opened on first use; `XUnavailable` where there is no X server
    to reach (and again at every ask, so that one started later is reached)."""
    global _shared
    with _shared_lock:
        if _shared is None or not _shared.dpy:
            _shared = Connection()
        return _shared

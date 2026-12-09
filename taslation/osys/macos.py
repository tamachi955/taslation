"""What macOS's own frameworks give the seam (`taslation.osys`, the port's third stage, docs/DEVELOPMENT.md), through
ctypes alone. No package: pyobjc (MIT-licensed) would bridge all of it, but it is some tens of megabytes of bridges for
a few C functions of each framework, and the Objective-C calls here are a handful (the Trash's, Metal's device's).
Every function answers as "none here" off macOS and where its framework does not load (a test that stands in for macOS
on another system gets that answer); none of them raises for a missing framework but where it says so.

* CoreFoundation's values (`cf_string`, `text_of`, `cf_data`, `bytes_of`, `dictionary`, `release`): what the other
  frameworks take and give. A value made or copied here is released by the code that made it (CoreFoundation's "Create
  and Copy" rule); one only got (from a dictionary, an array) is not.
* The Keychain (Security's SecItem functions: `keychain_accounts`, `keychain_secret`, `keychain_add`), for the key that
  seals the saved files (`osys.keystore`): generic-password items of one service, each named by its account. Nothing is
  ever replaced or deleted. A locked keychain is unlocked as macOS asks (its own dialog: the person types the login
  password there, never here), and a process with no way to ask (a login over ssh) is refused: `KeychainError`.
* The Trash (Foundation's ``NSFileManager trashItemAtURL:resultingItemURL:error:`` through the Objective-C runtime:
  `trash`, `can_trash`): what the Finder's Move to Trash does, each file restorable with Put Back.
* A font for a script's letter (CoreText's cascade: `font_for`): the system's bold face for the script, wherever the
  system keeps it, before the files the lettering knows by their path (`render.fonts`).
* A text's line breaks (CoreFoundation's ``CFStringTokenizer`` by line-break units, ICU's line-break iterator with its
  dictionaries underneath - public API, where the system's ``libicucore`` is not: `line_breaks`), for Thai
  (`render.breaks`, `osys.icu`).
* Keeping the computer awake (IOKit's power assertions: `keep_awake`, `let_sleep`), as SetThreadExecutionState does on
  Windows.
* A thread's quality of service (libSystem's pthread QoS: `qos`, `set_qos`), macOS's thread priority, which a thread
  may lower and raise again for itself (`taslation.threads`).
* Who a process is (libproc: `bsd_info`, `program_of`, `pids`), for the translation program's processes
  (`osys.procs`): macOS has no ``/proc``.
* Whether this process runs in a desktop session of the window server's (CoreGraphics: `aqua_session`), what
  `osys.display_session` calls "aqua".
* Whether the Mac's appearance is dark (CoreFoundation's preferences: `interface_dark`), which the dialogs' colours
  follow where they are set to follow the system (`osys.appearance`, `ui.theme`).
* The computer's memory (``hw.memsize``: `memory_bytes`) and what Metal says of its default GPU (`metal_gpu`: name,
  recommended working set, unified memory), for the one judgement at the start on Apple silicon (`taslation.applegpu`);
  the system's version and build (`system_version`), part of what a check of the page's models on that GPU is
  remembered under (`taslation.mpscheck`).

The window's part on macOS (`taslation.capture.macos`, stage 3b) asks its frameworks through the same loading and
declaring, CoreFoundation's values (`number_of`, `items_of`, `value_in` read the window server's lists) and Objective-C
runtime, by the public names at the end of the module (`declare`, `cf`, `send`, ...).

Nothing here reaches the network, writes a page or a text of a book anywhere, or shows anything; the one thing that may
show is macOS's own dialog to unlock the keychain or to let this program read its item, which only the system draws."""

from __future__ import annotations

import ctypes
import errno
import os
import threading
from pathlib import Path
from typing import Any, NamedTuple

from . import MACOS, family

FRAMEWORKS = "/System/Library/Frameworks"
LIBOBJC = "/usr/lib/libobjc.A.dylib"
LIBSYSTEM = "/usr/lib/libSystem.B.dylib"
UTF8 = 0x08000100  # kCFStringEncodingUTF8

_vp = ctypes.c_void_p
_index = ctypes.c_long  # CFIndex (a signed long)


class CFRange(ctypes.Structure):
    _fields_ = [("location", ctypes.c_long), ("length", ctypes.c_long)]


_lock = threading.Lock()
_loaded: dict[str, Any] = {}  # a library's path -> the library, or None where it did not load
_declared: dict[str, Any] = {}  # a group of functions -> its library with their types declared, or None


def _load(path: str) -> Any:
    """The library at *path*, loaded once (dyld finds a system library in its shared cache by that path); None off
    macOS and where it does not load."""
    with _lock:
        if path not in _loaded:
            lib = None
            if family() == MACOS:
                try:
                    lib = ctypes.CDLL(path)
                except OSError:
                    lib = None
            _loaded[path] = lib
        return _loaded[path]


def framework(name: str) -> Any:
    """The system framework *name* (CoreFoundation, Security, ...), None where it does not load."""
    return _load(f"{FRAMEWORKS}/{name}.framework/{name}")


def _sig(fn: Any, restype: Any, *argtypes: Any) -> Any:
    fn.restype = restype
    fn.argtypes = list(argtypes)
    return fn


def _declare(group: str, path: str, declare: Any) -> Any:
    """The library at *path* with *declare*(library) run on it once (its functions' types); None where the library
    does not load or a function is missing."""
    with _lock:
        if group in _declared:
            return _declared[group]
    lib = _load(path)
    if lib is not None:
        try:
            declare(lib)
        except AttributeError:
            lib = None
    with _lock:
        _declared[group] = lib
    return lib


def forget() -> None:
    """(the tests) What was loaded forgotten: the next question loads again (a test that stood in for macOS)."""
    with _lock:
        _loaded.clear()
        _declared.clear()


# ------------------------------------------------------------------ CoreFoundation's values
def _declare_cf(lib: Any) -> None:
    ulong = ctypes.c_ulong
    _sig(lib.CFRelease, None, _vp)
    _sig(lib.CFGetTypeID, ulong, _vp)
    for name in ("CFStringGetTypeID", "CFDataGetTypeID", "CFArrayGetTypeID", "CFDictionaryGetTypeID",
                 "CFNumberGetTypeID", "CFBooleanGetTypeID"):
        _sig(getattr(lib, name), ulong)
    _sig(lib.CFNumberGetValue, ctypes.c_ubyte, _vp, _index, _vp)
    _sig(lib.CFNumberIsFloatType, ctypes.c_ubyte, _vp)
    _sig(lib.CFBooleanGetValue, ctypes.c_ubyte, _vp)
    _sig(lib.CFStringCreateWithBytes, _vp, _vp, ctypes.c_char_p, _index, ctypes.c_uint32, ctypes.c_ubyte)
    _sig(lib.CFStringCreateWithCharacters, _vp, _vp, _vp, _index)
    _sig(lib.CFStringGetLength, _index, _vp)
    _sig(lib.CFStringGetMaximumSizeForEncoding, _index, _index, ctypes.c_uint32)
    _sig(lib.CFStringGetCString, ctypes.c_ubyte, _vp, ctypes.c_char_p, _index, ctypes.c_uint32)
    _sig(lib.CFDataCreate, _vp, _vp, ctypes.c_char_p, _index)
    _sig(lib.CFDataGetLength, _index, _vp)
    _sig(lib.CFDataGetBytePtr, _vp, _vp)
    _sig(lib.CFDictionaryCreate, _vp, _vp, ctypes.POINTER(_vp), ctypes.POINTER(_vp), _index, _vp, _vp)
    _sig(lib.CFDictionaryGetValue, _vp, _vp, _vp)
    _sig(lib.CFArrayCreate, _vp, _vp, ctypes.POINTER(_vp), _index, _vp)
    _sig(lib.CFArrayGetCount, _index, _vp)
    _sig(lib.CFArrayGetValueAtIndex, _vp, _vp, _index)
    _sig(lib.CFURLGetFileSystemRepresentation, ctypes.c_ubyte, _vp, ctypes.c_ubyte, ctypes.c_char_p, _index)
    _sig(lib.CFLocaleCreate, _vp, _vp, _vp)
    _sig(lib.CFStringTokenizerCreate, _vp, _vp, _vp, CFRange, ulong, _vp)
    _sig(lib.CFStringTokenizerAdvanceToNextToken, ulong, _vp)
    _sig(lib.CFStringTokenizerGetCurrentTokenRange, CFRange, _vp)


def _cf() -> Any:
    return _declare("cf", f"{FRAMEWORKS}/CoreFoundation.framework/CoreFoundation", _declare_cf)


def constant(lib: Any, name: str) -> int | None:
    """The value of the framework's constant *name* that is a pointer (a ``CFStringRef`` key such as kSecClass, a
    ``CFBooleanRef``), read where the framework keeps it."""
    return ctypes.c_void_p.in_dll(lib, name).value


def _address(lib: Any, name: str) -> int:
    """Where the framework keeps *name* (a structure such as kCFTypeDictionaryKeyCallBacks, passed by its address)."""
    return ctypes.addressof(ctypes.c_char.in_dll(lib, name))


def release(ref: Any) -> None:
    """A CoreFoundation value made or copied here let go of (nothing for None)."""
    if ref:
        cf = _cf()
        if cf is not None:
            cf.CFRelease(ref)


def cf_string(text: str) -> int | None:
    """*text* as a new CFString (to `release`)."""
    data = text.encode("utf-8", "surrogateescape")
    return _cf().CFStringCreateWithBytes(None, data, len(data), UTF8, 0)


def text_of(ref: Any) -> str:
    """The text of the CFString *ref* ("" where it cannot be read)."""
    cf = _cf()
    size = cf.CFStringGetMaximumSizeForEncoding(cf.CFStringGetLength(ref), UTF8) + 1
    buffer = ctypes.create_string_buffer(size)
    if not cf.CFStringGetCString(ref, buffer, size, UTF8):
        return ""
    return buffer.value.decode("utf-8", "replace")


def cf_data(data: bytes) -> int | None:
    """*data* as a new CFData (to `release`)."""
    return _cf().CFDataCreate(None, bytes(data), len(data))


def bytes_of(ref: Any) -> bytes:
    """The bytes of the CFData *ref*."""
    cf = _cf()
    size, start = cf.CFDataGetLength(ref), cf.CFDataGetBytePtr(ref)
    return ctypes.string_at(start, size) if size and start else b""


def dictionary(pairs: list[tuple[Any, Any]]) -> int | None:
    """A new CFDictionary of *pairs* (CoreFoundation values: each is retained by it), to `release`."""
    cf = _cf()
    keys = (_vp * len(pairs))(*[key for key, _ in pairs])
    values = (_vp * len(pairs))(*[value for _, value in pairs])
    return cf.CFDictionaryCreate(None, keys, values, len(pairs), _address(cf, "kCFTypeDictionaryKeyCallBacks"),
                                 _address(cf, "kCFTypeDictionaryValueCallBacks"))


def _is(ref: Any, kind: str) -> bool:
    """Whether the CoreFoundation value *ref* is of *kind* ("String", "Data", "Array", "Dictionary", "Number",
    "Boolean")."""
    cf = _cf()
    return bool(ref) and cf.CFGetTypeID(ref) == getattr(cf, f"CF{kind}GetTypeID")()


NUMBER_SINT64, NUMBER_DOUBLE = 4, 13  # kCFNumberSInt64Type, kCFNumberDoubleType


def number_of(ref: Any) -> int | float | None:
    """The value of the CFNumber or CFBoolean *ref*: an int for a whole number and for a boolean (1, 0), a float for a
    floating one; None for no value, or a value of another kind."""
    if not ref:
        return None
    cf = _cf()
    if _is(ref, "Boolean"):
        return int(bool(cf.CFBooleanGetValue(ref)))
    if not _is(ref, "Number"):
        return None
    if cf.CFNumberIsFloatType(ref):
        real = ctypes.c_double()
        cf.CFNumberGetValue(ref, NUMBER_DOUBLE, ctypes.byref(real))
        return float(real.value)
    whole = ctypes.c_int64()
    cf.CFNumberGetValue(ref, NUMBER_SINT64, ctypes.byref(whole))
    return int(whole.value)


def items_of(ref: Any) -> list[int]:
    """The values of the CFArray *ref*, got and not retained: they live as long as the array ([] for no array)."""
    if not _is(ref, "Array"):
        return []
    cf = _cf()
    return [cf.CFArrayGetValueAtIndex(ref, i) for i in range(cf.CFArrayGetCount(ref))]


def value_in(ref: Any, key: Any) -> int | None:
    """The value of *key* (a CoreFoundation value: a framework's CFString constant) in the CFDictionary *ref*, got and
    not retained; None where it holds none, or *ref* is no dictionary."""
    if not key or not _is(ref, "Dictionary"):
        return None
    return _cf().CFDictionaryGetValue(ref, key) or None


# ------------------------------------------------------------------ the Keychain (Security)
ERR_NOT_FOUND = -25300  # errSecItemNotFound
ERR_DUPLICATE = -25299  # errSecDuplicateItem


class KeychainError(OSError):
    """The Keychain did not answer (its status and the system's words for it; never a secret): no keychain, one locked
    that was not unlocked, a dialog dismissed, a process that may not ask (no window server), or no Security
    framework here. Never "none found": that is an answer (an empty list, None)."""

    def __init__(self, status: int, text: str) -> None:
        super().__init__(0, f"{text} ({status})" if status else text)
        self.status = status

    def __str__(self) -> str:
        return str(self.strerror)


def _declare_security(lib: Any) -> None:
    _sig(lib.SecItemAdd, ctypes.c_int32, _vp, ctypes.POINTER(_vp))
    _sig(lib.SecItemCopyMatching, ctypes.c_int32, _vp, ctypes.POINTER(_vp))
    _sig(lib.SecCopyErrorMessageString, _vp, ctypes.c_int32, _vp)


def _security() -> Any:
    lib = _declare("security", f"{FRAMEWORKS}/Security.framework/Security", _declare_security)
    if lib is None or _cf() is None:
        raise KeychainError(0, "the Keychain is not reachable here (no Security framework)")
    return lib


def _status_text(lib: Any, status: int) -> str:
    said = lib.SecCopyErrorMessageString(status, None)
    try:
        return text_of(said) if said else "the Keychain refused"
    finally:
        release(said)


def _query(lib: Any, service: str, *more: tuple[str, Any]) -> tuple[int | None, list[Any]]:
    """A query of the generic-password items of *service* with *more* ((a Security key's name, a value) pairs), and
    the values made for it (to `release` after it)."""
    made = [cf_string(service)]
    pairs = [(constant(lib, "kSecClass"), constant(lib, "kSecClassGenericPassword")),
             (constant(lib, "kSecAttrService"), made[0])]
    for key, value in more:
        if isinstance(value, str):
            made.append(cf_string(value))
            value = made[-1]
        elif isinstance(value, bytes):
            made.append(cf_data(value))
            value = made[-1]
        pairs.append((constant(lib, key), value))
    query = dictionary(pairs)
    return query, made + [query]


def keychain_accounts(service: str) -> list[str]:
    """The accounts of the generic-password items of *service* in the keychains searched (their attributes alone: no
    secret is read, so no dialog asks for one); [] where there are none. KeychainError when the Keychain does not
    answer."""
    lib, cf = _security(), _cf()
    true = constant(cf, "kCFBooleanTrue")
    query, made = _query(lib, service, ("kSecMatchLimit", constant(lib, "kSecMatchLimitAll")),
                         ("kSecReturnAttributes", true))
    found = _vp()
    try:
        status = lib.SecItemCopyMatching(query, ctypes.byref(found))
        if status == ERR_NOT_FOUND:
            return []
        if status != 0:
            raise KeychainError(status, _status_text(lib, status))
        items = [found.value]
        if _is(found.value, "Array"):
            items = [cf.CFArrayGetValueAtIndex(found.value, i) for i in range(cf.CFArrayGetCount(found.value))]
        accounts = []
        for item in items:
            if not _is(item, "Dictionary"):
                continue
            value = cf.CFDictionaryGetValue(item, constant(lib, "kSecAttrAccount"))
            if _is(value, "String"):
                accounts.append(text_of(value))
            elif _is(value, "Data"):
                accounts.append(bytes_of(value).decode("utf-8", "replace"))
        return accounts
    finally:
        release(found.value)
        for ref in reversed(made):
            release(ref)


def keychain_secret(service: str, account: str) -> bytes | None:
    """The secret of *service*'s item named *account*; None where there is none. Reading it may have macOS ask the
    person once whether this program may (an item another program made). KeychainError when the Keychain does not
    answer, or the person said no."""
    lib, cf = _security(), _cf()
    query, made = _query(lib, service, ("kSecAttrAccount", account),
                         ("kSecMatchLimit", constant(lib, "kSecMatchLimitOne")),
                         ("kSecReturnData", constant(cf, "kCFBooleanTrue")))
    found = _vp()
    try:
        status = lib.SecItemCopyMatching(query, ctypes.byref(found))
        if status == ERR_NOT_FOUND:
            return None
        if status != 0:
            raise KeychainError(status, _status_text(lib, status))
        return bytes_of(found.value) if _is(found.value, "Data") else None
    finally:
        release(found.value)
        for ref in reversed(made):
            release(ref)


def keychain_add(service: str, account: str, label: str, secret: bytes) -> None:
    """A new generic-password item of *service* named *account*, *label* what Keychain Access shows, *secret* its
    password, in the default keychain (the login keychain). An item of that service and account already there is left
    as it is (its account names its secret: the same one). KeychainError when it was not kept."""
    lib = _security()
    query, made = _query(lib, service, ("kSecAttrAccount", account), ("kSecAttrLabel", label),
                         ("kSecValueData", bytes(secret)))
    try:
        status = lib.SecItemAdd(query, None)
        if status not in (0, ERR_DUPLICATE):
            raise KeychainError(status, _status_text(lib, status))
    finally:
        for ref in reversed(made):
            release(ref)


# ------------------------------------------------------------------ the Objective-C runtime (the Trash)
NS_TRASH_DIRECTORY = 102  # NSTrashDirectory
NS_USER_DOMAIN = 1  # NSUserDomainMask


def _declare_objc(lib: Any) -> None:
    if framework("Foundation") is None:  # (NSFileManager, NSURL and NSString are Foundation's classes)
        raise AttributeError("Foundation")
    _sig(lib.objc_getClass, _vp, ctypes.c_char_p)
    _sig(lib.sel_registerName, _vp, ctypes.c_char_p)
    _sig(lib.objc_autoreleasePoolPush, _vp)
    _sig(lib.objc_autoreleasePoolPop, None, _vp)
    lib.objc_msgSend  # noqa: B018 - (there, or AttributeError)


def _objc() -> Any:
    return _declare("objc", LIBOBJC, _declare_objc)


def _send(restype: Any, *argtypes: Any) -> Any:
    """``objc_msgSend`` as a function of exactly this type (receiver, selector, *argtypes*): it must be called so, not
    as a variadic function, or on Apple silicon its arguments go where the method does not look for them."""
    address = ctypes.cast(_objc().objc_msgSend, _vp).value
    return ctypes.CFUNCTYPE(restype, _vp, _vp, *argtypes)(address)


def _class(name: str) -> int:
    return _objc().objc_getClass(name.encode("ascii"))


def _sel(name: str) -> int:
    return _objc().sel_registerName(name.encode("ascii"))


def _utf8(obj: Any) -> str:
    """The text of the NSString *obj* ("" for nil)."""
    if not obj:
        return ""
    raw = _send(ctypes.c_char_p)(obj, _sel("UTF8String"))
    return raw.decode("utf-8", "surrogateescape") if raw else ""


def _file_url(path: str | os.PathLike) -> int:
    text = os.fsencode(os.path.abspath(path))
    string = _send(_vp, ctypes.c_char_p)(_class("NSString"), _sel("stringWithUTF8String:"), text)
    return _send(_vp, _vp)(_class("NSURL"), _sel("fileURLWithPath:"), string)


def _file_manager() -> int:
    return _send(_vp)(_class("NSFileManager"), _sel("defaultManager"))


def can_trash_here() -> bool:
    """Whether the Trash can be reached at all here: the Objective-C runtime and Foundation load (macOS)."""
    return _objc() is not None


def can_trash(path: str | os.PathLike) -> bool:
    """Whether the volume of *path* has a Trash this user may move it to (``URLForDirectory:NSTrashDirectory`` for
    it: the home Trash on the start-up disk, ``.Trashes`` on another volume; none on most network volumes)."""
    lib = _objc()
    if lib is None:
        return False
    pool = lib.objc_autoreleasePoolPush()
    try:
        error = _vp()
        found = _send(_vp, ctypes.c_ulong, ctypes.c_ulong, _vp, ctypes.c_bool, ctypes.POINTER(_vp))(
            _file_manager(), _sel("URLForDirectory:inDomain:appropriateForURL:create:error:"), NS_TRASH_DIRECTORY,
            NS_USER_DOMAIN, _file_url(path), False, ctypes.byref(error))
        return bool(found)
    finally:
        lib.objc_autoreleasePoolPop(pool)


def trash(path: str | os.PathLike) -> Path:
    """*path* moved to its volume's Trash as the Finder moves it (restorable there with Put Back); where it went.
    OSError when it was not moved (it stays where it was), with the system's words for why."""
    lib = _objc()
    if lib is None:
        raise OSError(errno.ENOSYS, "macOS's Trash is not reachable here (no Objective-C runtime or Foundation)",
                      os.fspath(path))
    pool = lib.objc_autoreleasePoolPush()
    try:
        where, error = _vp(), _vp()
        done = _send(ctypes.c_bool, _vp, ctypes.POINTER(_vp), ctypes.POINTER(_vp))(
            _file_manager(), _sel("trashItemAtURL:resultingItemURL:error:"), _file_url(path), ctypes.byref(where),
            ctypes.byref(error))
        if not done:
            said = _utf8(_send(_vp)(error.value, _sel("localizedDescription"))) if error.value else ""
            raise OSError(errno.EIO, f"the Trash did not take it ({said or 'no reason given'})", os.fspath(path))
        return Path(_utf8(_send(_vp)(where.value, _sel("path")))) if where.value else Path()
    finally:
        lib.objc_autoreleasePoolPop(pool)


# ------------------------------------------------------------------ a font for a script's letter (CoreText)
BASE_FONT = "Helvetica-Bold"  # the font the cascade starts from: bold, so that it gives the script's bold face
FONT_PATH_MAX = 4096
CASCADE_MOST = 64  # the faces of a cascade list looked at, at most
# the system's font of placeholders, one for every letter of a block: its cmap has them all, and it draws none of them
LAST_RESORT = "LastResort"
_by_language: list[bool] = []  # whether CoreText takes a language for its cascade (macOS 10.15 and later)


def _declare_coretext(lib: Any) -> None:
    if _cf() is None:
        raise AttributeError("CoreFoundation")
    _sig(lib.CTFontCreateWithName, _vp, _vp, ctypes.c_double, _vp)
    _sig(lib.CTFontCreateWithFontDescriptor, _vp, _vp, ctypes.c_double, _vp)
    _sig(lib.CTFontCreateForString, _vp, _vp, _vp, CFRange)
    _sig(lib.CTFontCopyAttribute, _vp, _vp, _vp)
    _sig(lib.CTFontCopyPostScriptName, _vp, _vp)
    _sig(lib.CTFontCopyDefaultCascadeListForLanguages, _vp, _vp, _vp)
    try:
        _sig(lib.CTFontCreateForStringWithLanguage, _vp, _vp, _vp, CFRange, _vp)
        _by_language[:] = [True]
    except AttributeError:
        _by_language[:] = [False]


def _coretext() -> Any:
    return _declare("coretext", f"{FRAMEWORKS}/CoreText.framework/CoreText", _declare_coretext)


def _face_of(ct: Any, font: Any) -> tuple[str, str] | None:
    """(the file, the face's PostScript name) of the CTFont *font*; None where it names no file."""
    cf = _cf()
    url = ct.CTFontCopyAttribute(font, constant(ct, "kCTFontURLAttribute"))
    if not url:
        return None
    try:
        buffer = ctypes.create_string_buffer(FONT_PATH_MAX)
        if not cf.CFURLGetFileSystemRepresentation(url, 1, buffer, FONT_PATH_MAX):
            return None
    finally:
        release(url)
    postscript = ct.CTFontCopyPostScriptName(font)
    try:
        return os.fsdecode(buffer.value), text_of(postscript) if postscript else ""
    finally:
        release(postscript)


def font_for(letter: str, language: str = "", base: str = BASE_FONT) -> tuple[str, str] | None:
    """(the font file, the face's PostScript name) CoreText draws *letter* in for *language* (a BCP 47 code: "ja",
    "zh-Hans", "th"; the system's own order where "") when the bold *base* font lacks it - the system's cascade, as a
    text field would draw it -, the base itself where it has it; None where CoreText is not here or names no file.
    The face's index in a collection is the caller's to find by that name (`render.fonts`)."""
    ct = _coretext()
    if ct is None or not letter:
        return None
    cf, made = _cf(), []
    try:
        name = cf_string(base)
        made.append(name)
        font = ct.CTFontCreateWithName(name, 24.0, None)
        if not font:
            return None
        made.append(font)
        text = cf_string(letter)
        made.append(text)
        span = CFRange(0, cf.CFStringGetLength(text))
        if language and _by_language == [True]:
            code = cf_string(language)
            made.append(code)
            drawn = ct.CTFontCreateForStringWithLanguage(font, text, span, code)
        else:
            drawn = ct.CTFontCreateForString(font, text, span)
        if not drawn:
            return None
        made.append(drawn)
        return _face_of(ct, drawn)
    finally:
        for ref in reversed(made):
            release(ref)


def fonts_for(letter: str, language: str = "", base: str = BASE_FONT) -> list[tuple[str, str]]:
    """The faces CoreText would draw *letter* in for *language*, in its order: the one it draws it in (`font_for`),
    then the faces of the bold *base* font's cascade list for the language (CTFontCopyDefaultCascadeListForLanguages:
    the system's fallback order, the language's own faces first) - each once, as (the file, the PostScript name), the
    ones that name no file and the last resort's placeholders (`LAST_RESORT`) left out, CASCADE_MOST looked at; []
    where CoreText is not here. Which has the letter, and which a reader of font files other than CoreText can open,
    is the caller's to find (`render.fonts`): the face the system draws a script in may be one FreeType has no reader
    for (macOS 26 draws Chinese in a face of a private folder that FreeType calls "unknown file format")."""
    found = font_for(letter, language, base)
    faces = [found] if found is not None and not _last_resort(found[1]) else []
    ct = _coretext()
    if ct is None or not letter:
        return faces
    cf, made = _cf(), []
    try:
        name = cf_string(base)
        made.append(name)
        font = ct.CTFontCreateWithName(name, 24.0, None)
        if not font:
            return faces
        made.append(font)
        languages = None
        if language:
            code = cf_string(language)
            made.append(code)
            languages = cf.CFArrayCreate(None, (_vp * 1)(code), 1, _address(cf, "kCFTypeArrayCallBacks"))
            made.append(languages)
        cascade = ct.CTFontCopyDefaultCascadeListForLanguages(font, languages)
        if not cascade:
            return faces
        made.append(cascade)
        for i in range(min(int(cf.CFArrayGetCount(cascade)), CASCADE_MOST)):
            descriptor = cf.CFArrayGetValueAtIndex(cascade, i)  # (the list's own: not released here)
            if not descriptor:
                continue
            each = ct.CTFontCreateWithFontDescriptor(descriptor, 24.0, None)
            if not each:
                continue
            try:
                face = _face_of(ct, each)
            finally:
                release(each)
            if face is not None and face not in faces and not _last_resort(face[1]):
                faces.append(face)
        return faces
    finally:
        for ref in reversed(made):
            release(ref)


def _last_resort(postscript: str) -> bool:
    return postscript.lstrip(".").startswith(LAST_RESORT)


# ------------------------------------------------------------------ line breaks (CFStringTokenizer)
TOKENIZE_LINE_BREAKS = 3  # kCFStringTokenizerUnitLineBreak
TOKEN_NONE = 0  # kCFStringTokenizerTokenNone


def line_breaks(data: bytes, units: int, locale: str) -> list[int] | None:
    """Where a line of the UTF-16 text *data* (*units* code units, little-endian) may break, in code units from its
    start, its start and end left out: the starts of CoreFoundation's line-break tokens for *locale* ("th": ICU's line
    breaks with its Thai dictionary, which CoreFoundation's tokenizer runs). None where it cannot be asked."""
    cf = _cf()
    if cf is None or units <= 0:
        return None
    buffer = ctypes.create_string_buffer(bytes(data), len(data))
    made: list[Any] = []
    try:
        string = cf.CFStringCreateWithCharacters(None, buffer, units)
        if not string:
            return None
        made.append(string)
        name = cf_string(locale)
        made.append(name)
        place = cf.CFLocaleCreate(None, name)
        if place:
            made.append(place)
        tokens = cf.CFStringTokenizerCreate(None, string, CFRange(0, units), TOKENIZE_LINE_BREAKS, place)
        if not tokens:
            return None
        made.append(tokens)
        cuts: set[int] = set()
        for _ in range(units + 1):  # (at most one token a unit: never a loop without an end)
            if cf.CFStringTokenizerAdvanceToNextToken(tokens) == TOKEN_NONE:
                break
            at = int(cf.CFStringTokenizerGetCurrentTokenRange(tokens).location)
            if 0 < at < units:
                cuts.add(at)
        return sorted(cuts)
    finally:
        for ref in reversed(made):
            release(ref)


def line_breaks_available() -> bool:
    """Whether CoreFoundation's tokenizer is here to ask (`line_breaks`)."""
    return _cf() is not None


# ------------------------------------------------------------------ keeping the computer awake (IOKit)
ASSERTION_NAME = "TASlation: a page is on show"  # what `pmset -g assertions` names
ASSERTION_ON = 255  # kIOPMAssertionLevelOn
_assertions: list[int] = []  # the power assertion this process holds (one at most)


def _declare_iokit(lib: Any) -> None:
    if _cf() is None:
        raise AttributeError("CoreFoundation")
    _sig(lib.IOPMAssertionCreateWithName, ctypes.c_int, _vp, ctypes.c_uint32, _vp, ctypes.POINTER(ctypes.c_uint32))
    _sig(lib.IOPMAssertionRelease, ctypes.c_int, ctypes.c_uint32)


def _iokit() -> Any:
    return _declare("iokit", f"{FRAMEWORKS}/IOKit.framework/IOKit", _declare_iokit)


def keep_awake(display: bool) -> bool:
    """The computer kept from sleeping while idle, and with *display* the display too (a power assertion of this
    process's: "PreventUserIdleDisplaySleep", which keeps the system awake as well, else
    "PreventUserIdleSystemSleep"), in place of the one it held; whether it was taken. macOS lets go of it when the
    process ends."""
    io = _iokit()
    if io is None:
        return False
    kind = cf_string("PreventUserIdleDisplaySleep" if display else "PreventUserIdleSystemSleep")
    name = cf_string(ASSERTION_NAME)
    taken = ctypes.c_uint32(0)
    try:
        status = io.IOPMAssertionCreateWithName(kind, ASSERTION_ON, name, ctypes.byref(taken))
    finally:
        release(name)
        release(kind)
    if status != 0:
        return False
    with _lock:
        before = list(_assertions)
        _assertions[:] = [taken.value]
    for held in before:
        io.IOPMAssertionRelease(held)
    return True


def let_sleep() -> None:
    """The power assertion `keep_awake` took let go of."""
    io = _iokit()
    with _lock:
        before = list(_assertions)
        _assertions.clear()
    if io is not None:
        for held in before:
            io.IOPMAssertionRelease(held)


def held_assertion() -> int | None:
    """(the tests) The id of the power assertion this process holds, None for none."""
    with _lock:
        return _assertions[0] if _assertions else None


# ------------------------------------------------------------------ a thread's quality of service (pthread)
QOS_USER_INTERACTIVE, QOS_USER_INITIATED, QOS_DEFAULT = 0x21, 0x19, 0x15
QOS_UTILITY, QOS_BACKGROUND, QOS_UNSPECIFIED = 0x11, 0x09, 0x00


def _declare_pthread(lib: Any) -> None:
    _sig(lib.pthread_self, _vp)
    _sig(lib.pthread_get_qos_class_np, ctypes.c_int, _vp, ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_int))
    _sig(lib.pthread_set_qos_class_self_np, ctypes.c_int, ctypes.c_uint, ctypes.c_int)


def _pthread() -> Any:
    return _declare("pthread", LIBSYSTEM, _declare_pthread)


def qos() -> int | None:
    """The calling thread's quality-of-service class (`QOS_DEFAULT`, `QOS_UTILITY`, ...; `QOS_UNSPECIFIED` for one
    that never had one set), None where it cannot be read."""
    lib = _pthread()
    if lib is None:
        return None
    cls, relative = ctypes.c_uint(0), ctypes.c_int(0)
    if lib.pthread_get_qos_class_np(lib.pthread_self(), ctypes.byref(cls), ctypes.byref(relative)) != 0:
        return None
    return int(cls.value)


def set_qos(cls: int) -> bool:
    """The calling thread given the quality-of-service class *cls* (a thread may set its own lower and higher again);
    whether it was."""
    lib = _pthread()
    return lib is not None and lib.pthread_set_qos_class_self_np(int(cls), 0) == 0


# ------------------------------------------------------------------ processes (libproc)
PROC_PIDTBSDINFO = 3
PATH_MAX_INFO = 4096  # PROC_PIDPATHINFO_MAXSIZE
SZOMB = 5  # a process that has ended and is not reaped yet


class BsdInfo(ctypes.Structure):
    """libproc's ``struct proc_bsdinfo`` (sys/proc_info.h), 136 bytes."""

    _fields_ = [("pbi_flags", ctypes.c_uint32), ("pbi_status", ctypes.c_uint32), ("pbi_xstatus", ctypes.c_uint32),
                ("pbi_pid", ctypes.c_uint32), ("pbi_ppid", ctypes.c_uint32), ("pbi_uid", ctypes.c_uint32),
                ("pbi_gid", ctypes.c_uint32), ("pbi_ruid", ctypes.c_uint32), ("pbi_rgid", ctypes.c_uint32),
                ("pbi_svuid", ctypes.c_uint32), ("pbi_svgid", ctypes.c_uint32), ("rfu_1", ctypes.c_uint32),
                ("pbi_comm", ctypes.c_char * 16), ("pbi_name", ctypes.c_char * 32), ("pbi_nfiles", ctypes.c_uint32),
                ("pbi_pgid", ctypes.c_uint32), ("pbi_pjobc", ctypes.c_uint32), ("e_tdev", ctypes.c_uint32),
                ("e_tpgid", ctypes.c_uint32), ("pbi_nice", ctypes.c_int32), ("pbi_start_tvsec", ctypes.c_uint64),
                ("pbi_start_tvusec", ctypes.c_uint64)]


def _declare_libproc(lib: Any) -> None:
    _sig(lib.proc_pidinfo, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint64, _vp, ctypes.c_int)
    _sig(lib.proc_pidpath, ctypes.c_int, ctypes.c_int, _vp, ctypes.c_uint32)
    _sig(lib.proc_listallpids, ctypes.c_int, _vp, ctypes.c_int)


def libproc() -> Any:
    """libSystem's libproc with its functions' types declared; None where it is not here."""
    return _declare("libproc", LIBSYSTEM, _declare_libproc)


def bsd_info(pid: int) -> BsdInfo | None:
    """Process *pid*'s ``proc_bsdinfo`` (its parent, group, status, start); None where there is no such process or it
    may not be asked."""
    lib = libproc()
    if lib is None or not isinstance(pid, int) or pid <= 0:
        return None
    found = BsdInfo()
    size = ctypes.sizeof(found)
    if lib.proc_pidinfo(pid, PROC_PIDTBSDINFO, 0, ctypes.byref(found), size) != size:
        return None
    return found


def program_of(pid: int) -> str | None:
    """The full path of process *pid*'s program, None where it cannot be had."""
    lib = libproc()
    if lib is None:
        return None
    buffer = ctypes.create_string_buffer(PATH_MAX_INFO)
    length = lib.proc_pidpath(pid, buffer, PATH_MAX_INFO)
    return os.fsdecode(buffer.raw[:length]) if length > 0 else None


def pids() -> list[int]:
    """Every process's number, as libproc lists them now ([] where it cannot)."""
    lib = libproc()
    if lib is None:
        return []
    count = lib.proc_listallpids(None, 0)
    for _ in range(4):
        if count <= 0:
            return []
        room = count + 64
        buffer = (ctypes.c_int * room)()
        got = lib.proc_listallpids(buffer, ctypes.sizeof(buffer))
        if got < 0:
            return []
        if got < room:
            return [pid for pid in buffer[:got] if pid > 0]
        count = got * 2  # (more came meanwhile: asked again with room for them)
    return []


# ------------------------------------------------------------------ the window server's session (CoreGraphics)
def aqua_session() -> bool:
    """Whether this process runs in a desktop session of the window server's - a person logged in at the computer, or
    a runner's own session - where a window could be shown (``CGSessionCopyCurrentDictionary`` gives that session's
    facts); False for one with no such session (a login over ssh, a daemon) and off macOS."""
    lib = _declare("coregraphics", f"{FRAMEWORKS}/CoreGraphics.framework/CoreGraphics",
                   lambda cg: _sig(cg.CGSessionCopyCurrentDictionary, _vp))
    if lib is None or _cf() is None:
        return False
    session = lib.CGSessionCopyCurrentDictionary()
    release(session)
    return bool(session)


# ------------------------------------------------------------------ the light or dark appearance (CoreFoundation)
INTERFACE_STYLE = "AppleInterfaceStyle"  # the global preference System Settings > Appearance sets ("Dark", or none)


def _declare_preferences(lib: Any) -> None:
    _sig(lib.CFPreferencesAppSynchronize, ctypes.c_ubyte, _vp)
    _sig(lib.CFPreferencesCopyAppValue, _vp, _vp, _vp)


def interface_dark() -> bool | None:
    """Whether the Mac's appearance is dark (System Settings > Appearance: Dark, or Auto while it is dark): the global
    preference ``AppleInterfaceStyle`` is "Dark" then and absent while it is light - read through CoreFoundation's
    preferences of any application (``CFPreferencesCopyAppValue`` with ``kCFPreferencesAnyApplication``) after they
    are read again from the system (``CFPreferencesAppSynchronize``: a value this process read before is not kept
    while the person changes it). Only read, in this process, in well under a millisecond; None off macOS and where
    CoreFoundation cannot be asked."""
    cf = _cf()
    lib = _declare("preferences", f"{FRAMEWORKS}/CoreFoundation.framework/CoreFoundation", _declare_preferences)
    if cf is None or lib is None:
        return None
    try:
        anyone = constant(cf, "kCFPreferencesAnyApplication")
    except (ValueError, OSError):
        return None
    key = cf_string(INTERFACE_STYLE)
    try:
        lib.CFPreferencesAppSynchronize(anyone)
        value = lib.CFPreferencesCopyAppValue(key, anyone)
        try:
            return bool(value) and _is(value, "String") and text_of(value).strip().lower() == "dark"
        finally:
            release(value)
    finally:
        release(key)


# ------------------------------------------------------------------ the computer's memory and its GPU (Metal)
class MetalGpu(NamedTuple):
    """What Metal says of the system's default GPU (`metal_gpu`): its *name* ("Apple M2"), the most memory it
    recommends a process keep in use on it at once in bytes (*working_set*: ``recommendedMaxWorkingSetSize``, the figure
    llama.cpp's Metal backend gives as the device's memory, "MTL0: Apple Paravirtual device (4778 MiB, 4778 MiB free)"
    on GitHub's macOS runner) and whether it shares the computer's memory (*unified*: ``hasUnifiedMemory``; Apple
    silicon's GPU does, and an Intel Mac's built-in one)."""

    name: str
    working_set: int
    unified: bool


def _declare_sysctl(lib: Any) -> None:
    _sig(lib.sysctlbyname, ctypes.c_int, ctypes.c_char_p, _vp, ctypes.POINTER(ctypes.c_size_t), _vp, ctypes.c_size_t)


def memory_bytes() -> int | None:
    """The computer's memory in bytes (``hw.memsize``, what ``sysctl hw.memsize`` prints), None where it cannot be
    read (off macOS)."""
    lib = _declare("sysctl", LIBSYSTEM, _declare_sysctl)
    if lib is None:
        return None
    value, size = ctypes.c_uint64(0), ctypes.c_size_t(ctypes.sizeof(ctypes.c_uint64))
    if lib.sysctlbyname(b"hw.memsize", ctypes.byref(value), ctypes.byref(size), None, 0) != 0:
        return None
    return int(value.value) or None


def _sysctl_text(name: bytes) -> str:
    """The text value of the sysctl *name* ("" where it cannot be read): its length asked first, then the bytes."""
    lib = _declare("sysctl", LIBSYSTEM, _declare_sysctl)
    if lib is None:
        return ""
    size = ctypes.c_size_t(0)
    if lib.sysctlbyname(name, None, ctypes.byref(size), None, 0) != 0 or not 0 < size.value < 4096:
        return ""
    buffer = ctypes.create_string_buffer(size.value)
    if lib.sysctlbyname(name, buffer, ctypes.byref(size), None, 0) != 0:
        return ""
    return buffer.value.decode("utf-8", "replace").strip()


def system_version() -> str:
    """macOS's version and build as the system says them, "15.1.1 (24B91)" (``kern.osproductversion``, what
    ``sw_vers -productVersion`` prints, and ``kern.osversion``, the build: every update of the system changes the build,
    a security response among them); "" off macOS. Read through ctypes - Python's platform module would read a file
    of the system's, and elsewhere starts programs (tests/test_no_console.py)."""
    version, build = _sysctl_text(b"kern.osproductversion"), _sysctl_text(b"kern.osversion")
    return f"{version} ({build})" if version and build else version or build


def _declare_metal(lib: Any) -> None:
    _sig(lib.MTLCreateSystemDefaultDevice, _vp)


def metal_gpu() -> MetalGpu | None:
    """The system's default Metal GPU (`MetalGpu`), asked of Metal in this process: ``MTLCreateSystemDefaultDevice``
    (CoreGraphics loaded first - Apple's documentation: a program that draws nothing gets the default device only with
    it), its name, working set and unified memory read and the device let go again. Nothing is computed, compiled or
    allocated on it. None off macOS, where Metal does not load, and where there is no GPU (a virtual machine without
    one)."""
    if framework("CoreGraphics") is None:
        return None
    lib = _declare("metal", f"{FRAMEWORKS}/Metal.framework/Metal", _declare_metal)
    runtime = _objc()
    if lib is None or runtime is None:
        return None
    pool = runtime.objc_autoreleasePoolPush()
    try:
        device = lib.MTLCreateSystemDefaultDevice()  # (a device of the caller's: released below - the Create rule)
        if not device:
            return None
        try:
            name = _utf8(_send(_vp)(device, _sel("name")))
            working = int(_send(ctypes.c_uint64)(device, _sel("recommendedMaxWorkingSetSize")))
            has = _send(ctypes.c_bool, _vp)(device, _sel("respondsToSelector:"), _sel("hasUnifiedMemory"))
            unified = bool(_send(ctypes.c_bool)(device, _sel("hasUnifiedMemory"))) if has else False
        finally:
            _send(None)(device, _sel("release"))
    finally:
        runtime.objc_autoreleasePoolPop(pool)
    return MetalGpu(name.strip(), working, unified)


# ------------------------------------------------------------------ for the window's part (`taslation.capture.macos`)
# The loading and declaring, CoreFoundation's values and the Objective-C runtime of this module, under the names the
# window's part on macOS calls them by: its CoreGraphics, Accessibility and AppKit questions (`capture.macos.quartz`)
# and the frames' bytes (`capture.macos.stream`) are declared and asked the same way, through the same caches.
declare = _declare  # declare(group, path, declare_fn): a library with its functions' types declared once, or None
cf = _cf  # CoreFoundation with its functions' types declared, or None
kind_is = _is  # kind_is(ref, "Array"): whether a CoreFoundation value is of that kind
objc_runtime = _objc  # libobjc with its functions' types declared (Foundation loaded), or None
send = _send  # send(restype, *argtypes): objc_msgSend as a function of exactly that type
objc_class = _class  # objc_class("NSScreen"): a class of the runtime's (nil where its framework is not loaded)
selector = _sel  # selector("screens")
sig = _sig  # sig(function, restype, *argtypes): a function's types declared


__all__ = ["BsdInfo", "KeychainError", "MetalGpu", "QOS_BACKGROUND", "QOS_DEFAULT", "QOS_UNSPECIFIED",
           "QOS_USER_INITIATED", "QOS_USER_INTERACTIVE", "QOS_UTILITY", "aqua_session", "bsd_info", "bytes_of",
           "can_trash", "can_trash_here", "cf", "cf_data", "cf_string", "constant", "declare", "dictionary", "font_for",
           "forget", "framework", "items_of", "keep_awake", "keychain_accounts", "keychain_add", "keychain_secret",
           "kind_is", "let_sleep", "line_breaks", "line_breaks_available", "memory_bytes", "metal_gpu", "number_of",
           "objc_class", "objc_runtime", "pids", "program_of", "qos", "release", "selector", "send", "set_qos", "sig",
           "system_version", "text_of", "trash", "value_in"]

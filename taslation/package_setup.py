"""The first start of an installed package (TRIAL, `packaged.packaged`). No install.cmd comes with a package: it holds
the program (Python, torch's CPU build, llama.cpp's server) but no model. So what TASlation cannot read and letter
pages without - the three OCR models, the lettering fonts and the translation model the target language needs - is
downloaded by the setup window (``ui.dialogs.package_setup``), shown after the legal notice and before the viewer is
chosen, whenever one of them is missing (`due`). Nothing is downloaded before the person agreed to the licences there
(the OCR models' CC BY-NC-SA 4.0 and, when PLaMo is needed and was not agreed to yet, the PLaMo Community License,
recorded as the translation model's window records it: `translator_install.record_agreement`).

The download is setup_models.py's (``--package-setup``), run in a process of its own (`SetupRun`, a
`translator_install.Installer`): its progress lines, its cancel, its checksums and pinned revisions. What it downloaded
before a stop or a failure stays (``.part`` files and folders, and every file already checked), and the next try goes
on from there.

The layout model and LaMa (`config.PAGE_MODELS`) come with the rest where this computer's GPU will run them - Vulkan
finds one whose memory holds them beside the other models (`ocr.place.room_for_page_models`; a package has torch's CPU
build only) -, as install.cmd's Enter means yes with a GPU: no question of their own, their licences (Apache-2.0, MIT:
nothing to agree to) said in the window. TASlation works without them: where they alone are missing the window comes by
itself once (`offered`: an earlier version's package, a download of theirs that failed), its other button goes on
without them, and File > Download model opens it again (`page_models_missing`). Without such a GPU nothing is said of
them.

What is here makes no connection."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import translator_install as tinstall
from .config import OCR_MODELS, PAGE_MODELS, OcrModel, PagedModel
from .i18n import load_ui_table, save_ui_entry
from .packaged import packaged
from .translate.models import AUTO, PLAMO, installed_ids, model_path

OCR_LICENCE = "CC BY-NC-SA 4.0"
OCR_LICENCE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"  # (install.ps1's $OcrLicenceUrl)
# The lettering fonts install.cmd puts into the models folder's ``fonts`` (setup_models.py --font --fonts: Comic Neue
# Bold and Bold Italic, Noto Sans for every script, each family's licence text), with about their size in bytes (the
# google/fonts repository's files, which are not pinned: an estimate for the total and the progress only).
FONT_FILES: tuple[tuple[str, int], ...] = (
    ("ComicNeue-Bold.ttf", 55_716),
    ("ComicNeue-BoldItalic.ttf", 55_928),
    ("OFL.txt", 4_390),
    ("NotoSans[wdth,wght].ttf", 2_049_096),
    ("NotoSansSC[wght].ttf", 17_772_300),
    ("NotoSansTC[wght].ttf", 11_941_968),
    ("NotoSansJP[wght].ttf", 9_589_900),
    ("NotoSansKR[wght].ttf", 10_414_588),
    ("NotoSansThai[wdth,wght].ttf", 218_652),
    ("NotoSansArabic[wdth,wght].ttf", 844_676),
    ("NotoSansHebrew[wdth,wght].ttf", 112_640),
    ("NotoSansDevanagari[wdth,wght].ttf", 641_944),
    ("NotoSansBengali[wdth,wght].ttf", 463_668),
    ("OFL-NotoSans.txt", 4_396),
)
FONT_SIZES = dict(FONT_FILES)


def fonts_dir(models_dir: Path | str) -> Path:
    return Path(models_dir) / "fonts"


def missing_fonts(models_dir: Path | str) -> tuple[str, ...]:
    """The lettering fonts (`FONT_FILES`) that are not in the models folder's ``fonts``."""
    folder = fonts_dir(models_dir)
    return tuple(name for name, _size in FONT_FILES if not (folder / name).is_file())


def missing_ocr(models_dir: Path | str) -> tuple[OcrModel, ...]:
    """The OCR models one of whose files is missing (`config.OcrModel.missing`)."""
    return tuple(model for model in OCR_MODELS if model.missing(Path(models_dir)))


OFFERED = ("package_setup", "page_models")  # (ui.json's table and entry: the window came for these two alone)


def offered(state_dir: Path | str) -> bool:
    """Whether the setup window was closed, or ended, with the layout model and LaMa alone missing."""
    return OFFERED[1] in load_ui_table(Path(state_dir), OFFERED[0])


def note_offered(state_dir: Path | str) -> None:
    """Such a window is not to come by itself again (`offered`)."""
    try:
        save_ui_entry(Path(state_dir), OFFERED[0], OFFERED[1], "1")
    except OSError:  # (it comes again at the next start)
        pass


def missing_page_models(settings: Any) -> tuple[PagedModel, ...]:
    """The layout model and LaMa where one of their files is missing and this computer's GPU would run them (asked only
    then: `ocr.place.room_for_page_models`)."""
    missing = tuple(model for model in PAGE_MODELS if model.missing(Path(settings.models_dir)))
    if not missing:
        return ()
    from .ocr.place import room_for_page_models

    return missing if room_for_page_models(settings) else ()


def page_models_missing(settings: Any, root: Path | str | None = None) -> bool:
    """Whether File offers Download model for them: in an installed package alone."""
    return packaged(root) and bool(missing_page_models(settings))


def _size_of(path: Path) -> int:
    try:
        return path.stat().st_size if path.is_file() else 0
    except OSError:
        return 0


def part_bytes(models_dir: Path | str, ocr: tuple[OcrModel, ...] = (), fonts: tuple[str, ...] = (),
               switch: tinstall.Switch | None = None, pages: tuple[PagedModel, ...] = ()) -> int:
    """What an earlier try already downloaded of what is missing: the files in an OCR or page model's ``.part`` folder,
    a font's and the translation model's ``.part`` file (each counted no larger than the size expected of it)."""
    models_dir = Path(models_dir)
    have = 0
    for model in (*ocr, *pages):
        folder = models_dir / (model.dirname + ".part")
        if folder.is_dir():
            got = sum(_size_of(path) for path in folder.iterdir())
            have += min(got, model.mb * 1_000_000)
    for name in fonts:
        have += min(_size_of(fonts_dir(models_dir) / (name + ".part")), FONT_SIZES.get(name, 0))
    if switch is not None:
        target = model_path(switch.needed, models_dir)
        have += min(_size_of(target.with_name(target.name + ".part")), switch.needed.size_bytes)
    return have


@dataclass(frozen=True)
class Needs:
    """What translating into *language* needs that is not on this computer: the OCR models (*ocr*), the lettering
    fonts (*fonts*: file names), the layout model and LaMa where this computer's GPU runs them (*pages*: what TASlation
    works without) and the translation model (*switch*, `translator_install.plan`: with the other model
    that then goes, when its file is there); *plamo_licence*: PLaMo is needed and its licence was not agreed to yet
    (`translator_install.has_agreed`); *have*: bytes of it an earlier try downloaded already (`part_bytes`)."""

    language: str
    ocr: tuple[OcrModel, ...] = ()
    fonts: tuple[str, ...] = ()
    pages: tuple[PagedModel, ...] = ()
    switch: tinstall.Switch | None = None
    plamo_licence: bool = False
    have: int = 0
    free_gb: float | None = field(default=None, compare=False)

    @property
    def empty(self) -> bool:
        return self.ready and not self.pages

    @property
    def ready(self) -> bool:
        """Whether TASlation can start: what it cannot read and letter pages without is there."""
        return not self.ocr and not self.fonts and self.switch is None

    @property
    def ocr_bytes(self) -> int:
        return sum(model.mb * 1_000_000 for model in self.ocr)

    @property
    def font_bytes(self) -> int:
        return sum(FONT_SIZES.get(name, 0) for name in self.fonts)

    @property
    def page_bytes(self) -> int:
        return sum(model.mb * 1_000_000 for model in self.pages)

    @property
    def model_bytes(self) -> int:
        return self.switch.needed.size_bytes if self.switch is not None else 0

    @property
    def total_bytes(self) -> int:
        return self.ocr_bytes + self.font_bytes + self.page_bytes + self.model_bytes

    @property
    def download_gb(self) -> float:
        """What is left to download, in GB."""
        return max(0, self.total_bytes - self.have) / 1e9

    @property
    def room_gb(self) -> float:
        """What the download needs on the disk of the models folder, in GB (as a translation model's alone:
        `translator_install.room_gb`)."""
        return self.download_gb + tinstall.ROOM_SPARE_GB

    @property
    def too_little_room(self) -> bool:
        return self.free_gb is not None and not self.empty and self.free_gb < self.room_gb


def needs(settings: Any, language: str) -> Needs:
    """What translating into *language* needs that is missing, with the settings *settings* (their models and data
    folders, and ``translator_model``). Only looks at the disk, but for the GPU where the layout model or LaMa is
    missing (`missing_page_models`)."""
    models_dir = Path(settings.models_dir)
    state_dir = Path(settings.state_dir)
    ocr = missing_ocr(models_dir)
    fonts = missing_fonts(models_dir)
    switch = tinstall.plan(language, installed_ids(models_dir), getattr(settings, "translator_model", AUTO))
    plamo = switch is not None and switch.needed.id == PLAMO.id and not tinstall.has_agreed(state_dir)
    pages = missing_page_models(settings)
    have = part_bytes(models_dir, ocr, fonts, switch, pages)
    return Needs(language, ocr, fonts, pages, switch, plamo, have, tinstall.free_gb(models_dir))


def due(settings: Any, language: str | None = None, root: Path | str | None = None) -> bool:
    """Whether the start shows the setup window: only in an installed package (`packaged.packaged` of the program
    folder *root*), and only when something translating into *language* (by default the settings' target language)
    needs is missing (`needs`) - or, once, the layout model and LaMa alone (`offered`)."""
    if not packaged(root):
        return False
    found = needs(settings, language or settings.target_language)
    return not found.ready or (bool(found.pages) and not offered(settings.state_dir))


class SetupRun(tinstall.Installer):
    """setup_models.py --package-setup in a process of its own (`translator_install.Installer`'s run, progress lines and
    cancel): the OCR models with *ocr_agreed* only (the person ticked their licence in the window), the lettering fonts,
    and the translation model *language* needs - PLaMo with --plamo-agreed only when the person ticked its licence in
    the window (*plamo_agreed*; one agreed to before is read from the record by the script), and the layout model and
    LaMa where the window offered them (*page_models*: last, and no failure of the run). What a stop or a failure
    leaves stays, for the next try (`keep_parts`)."""

    keep_parts = True

    def __init__(self, language: str, models_dir: Path | str, state_dir: Path | str, ocr_agreed: bool = False,
                 plamo_agreed: bool = False, page_models: bool = False, **kwargs: Any):
        super().__init__(language, models_dir, state_dir, **kwargs)
        self.ocr_agreed = bool(ocr_agreed)
        self.plamo_agreed = bool(plamo_agreed)
        self.page_models = bool(page_models)

    def command(self) -> list[str]:
        command = [self.python, "-u", str(self.script), "--package-setup", self.language, "--progress",
                   "--models-dir", str(self.models_dir)]
        if self.ocr_agreed:
            command.append("--agreed")
        if self.plamo_agreed:
            command += ["--plamo-agreed", self.where]
        if self.page_models:
            command.append("--page-models")
        return command


__all__ = ["FONT_FILES", "FONT_SIZES", "Needs", "OCR_LICENCE", "OCR_LICENCE_URL", "SetupRun", "due", "fonts_dir",
           "missing_fonts", "missing_ocr", "missing_page_models", "needs", "note_offered", "offered",
           "page_models_missing", "part_bytes"]

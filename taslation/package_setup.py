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
on from there. The layout and inpainting models are not offered: a package has torch's CPU build only, where
install.cmd leaves them out too.

What is here makes no connection."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import translator_install as tinstall
from .config import OCR_MODELS, OcrModel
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


def _size_of(path: Path) -> int:
    try:
        return path.stat().st_size if path.is_file() else 0
    except OSError:
        return 0


def part_bytes(models_dir: Path | str, ocr: tuple[OcrModel, ...] = (), fonts: tuple[str, ...] = (),
               switch: tinstall.Switch | None = None) -> int:
    """What an earlier try already downloaded of what is missing: the files in an OCR model's ``.part`` folder, a
    font's and the translation model's ``.part`` file (each counted no larger than the size expected of it)."""
    models_dir = Path(models_dir)
    have = 0
    for model in ocr:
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
    fonts (*fonts*: file names) and the translation model (*switch*, `translator_install.plan`: with the other model
    that then goes, when its file is there); *plamo_licence*: PLaMo is needed and its licence was not agreed to yet
    (`translator_install.has_agreed`); *have*: bytes of it an earlier try downloaded already (`part_bytes`)."""

    language: str
    ocr: tuple[OcrModel, ...] = ()
    fonts: tuple[str, ...] = ()
    switch: tinstall.Switch | None = None
    plamo_licence: bool = False
    have: int = 0
    free_gb: float | None = field(default=None, compare=False)

    @property
    def empty(self) -> bool:
        return not self.ocr and not self.fonts and self.switch is None

    @property
    def ocr_bytes(self) -> int:
        return sum(model.mb * 1_000_000 for model in self.ocr)

    @property
    def font_bytes(self) -> int:
        return sum(FONT_SIZES.get(name, 0) for name in self.fonts)

    @property
    def model_bytes(self) -> int:
        return self.switch.needed.size_bytes if self.switch is not None else 0

    @property
    def total_bytes(self) -> int:
        return self.ocr_bytes + self.font_bytes + self.model_bytes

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
    folders, and ``translator_model``). Only looks at the disk."""
    models_dir = Path(settings.models_dir)
    state_dir = Path(settings.state_dir)
    ocr = missing_ocr(models_dir)
    fonts = missing_fonts(models_dir)
    switch = tinstall.plan(language, installed_ids(models_dir), getattr(settings, "translator_model", AUTO))
    plamo = switch is not None and switch.needed.id == PLAMO.id and not tinstall.has_agreed(state_dir)
    have = part_bytes(models_dir, ocr, fonts, switch)
    return Needs(language, ocr, fonts, switch, plamo, have, tinstall.free_gb(models_dir))


def due(settings: Any, language: str | None = None, root: Path | str | None = None) -> bool:
    """Whether the start shows the setup window: only in an installed package (`packaged.packaged` of the program
    folder *root*), and only when something translating into *language* (by default the settings' target language)
    needs is missing (`needs`)."""
    if not packaged(root):
        return False
    return not needs(settings, language or settings.target_language).empty


class SetupRun(tinstall.Installer):
    """setup_models.py --package-setup in a process of its own (`translator_install.Installer`'s run, progress lines and
    cancel): the OCR models with *ocr_agreed* only (the person ticked their licence in the window), the lettering fonts,
    and the translation model *language* needs - PLaMo with --plamo-agreed only when the person ticked its licence in
    the window (*plamo_agreed*; one agreed to before is read from the record by the script). What a stop or a failure
    leaves stays, for the next try (`keep_parts`)."""

    keep_parts = True

    def __init__(self, language: str, models_dir: Path | str, state_dir: Path | str, ocr_agreed: bool = False,
                 plamo_agreed: bool = False, **kwargs: Any):
        super().__init__(language, models_dir, state_dir, **kwargs)
        self.ocr_agreed = bool(ocr_agreed)
        self.plamo_agreed = bool(plamo_agreed)

    def command(self) -> list[str]:
        command = [self.python, "-u", str(self.script), "--package-setup", self.language, "--progress",
                   "--models-dir", str(self.models_dir)]
        if self.ocr_agreed:
            command.append("--agreed")
        if self.plamo_agreed:
            command += ["--plamo-agreed", self.where]
        return command


__all__ = ["FONT_FILES", "FONT_SIZES", "Needs", "OCR_LICENCE", "OCR_LICENCE_URL", "SetupRun", "due", "fonts_dir",
           "missing_fonts", "missing_ocr", "needs", "part_bytes"]

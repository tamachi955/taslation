# TASlation

日本語: [README.ja.md](README.ja.md)

This is a translation. The Japanese text, [README.ja.md](README.ja.md), is the original, and it prevails where the two differ.

[English](README.md) · [日本語](README.ja.md) · [Español](docs/readme/README.es.md) · [Português (Brasil)](docs/readme/README.pt.md) · [Français](docs/readme/README.fr.md) · [Deutsch](docs/readme/README.de.md) · [Italiano](docs/readme/README.it.md) · [Nederlands](docs/readme/README.nl.md) · [Polski](docs/readme/README.pl.md) · [Русский](docs/readme/README.ru.md) · [Türkçe](docs/readme/README.tr.md) · [Bahasa Indonesia](docs/readme/README.id.md) · [Tiếng Việt](docs/readme/README.vi.md) · [简体中文](docs/readme/README.zh.md) · [繁體中文](docs/readme/README.zh-tw.md) · [한국어](docs/readme/README.ko.md) · [ไทย](docs/readme/README.th.md)

**A tool for reading your own manga on your own computer, translating as you read**

TASlation (Tool Assisting Self-translation of manga) reads the manga page your viewer is showing, translates it on this computer, and shows the translation laid over the page in the viewer. It has no window of its own: a see-through layer over the viewer and two panes beside the page are all there is.

* **No limits**: no limit on pages or on how often you ask, and no account.
* **Nothing leaves your computer**: not the pages, not the lines, not what you read.
* **Read as you always do**: in your usual viewer, turning pages with its usual keys.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

The pages in the video above are from the [OpenMantra dataset](https://github.com/mantra-inc/open-mantra-dataset) (published by Mantra Inc.; Hinami, Ishiwatari, Yasuda, Matsui, "Towards Fully Automated Manga Translation", AAAI 2021): the title バルーンドリーム by Mitsuki Kuchitaka (朽鷹みつき). The dataset is provided under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (attribution, non-commercial); the pages in the video are changed.

## Features

* **Real-time translation**: when you turn a page in the viewer, its bubbles are replaced by their translations there and then, in reading order (from the top right). On the recommended computer the first bubble comes about 0.8 seconds after the turn on a screen showing one page or two, and from there the translation generally moves faster than you read.
* **Laid over the viewer**: the translations appear as a see-through layer over the page the viewer shows. Every key still goes to the viewer, so turning pages stays the viewer's (TASlation takes a few keys of its own: F2 shows or hides the translation, Shift+F2 translates the page, Ctrl+F2 opens the menu, and, in editing, Insert adds a place to translate, Delete drops the chosen regions, and Ctrl+Z and Ctrl+Y undo and redo. Tools → "Shortcut keys..." changes them). Check "Reader mode" in the left pane and every click and the wheel go to the viewer as well. In Reader mode, put the pointer on a translation and that bubble alone shows the original, while the pane beside the page shows the original and the translation, to copy or to ask for again.
* **Background translation**: a page you turn past before its translation is finished goes on being read and translated in the background (a page the viewer showed for 0.8 seconds or more). When you turn back to it, the translation is there. The right pane shows how far the pages have come.
* **No limits**: free for as many pages as you read and as often as you ask again. No account and no quota.
* **Fully local**: the reading and the translating happen on this computer, and no page and no translation is sent outside. The record of what you read exists on this computer only. No model is trained further.
* **Any viewer**: TASlation reads the viewer's window as the screen shows it. It works with every viewer that a screenshot can be taken of. TASlation sends the viewer no key and no click, and never moves its window.
* **Many languages**: 20 languages to translate into (English, Spanish, Portuguese (Brazil), French, German, Italian, Russian, Polish, Dutch, Turkish, Indonesian, Vietnamese, Thai, Chinese (Simplified), Chinese (Traditional), Korean, Arabic, Hebrew, Hindi, Bengali), and 17 languages for the panes and dialogs.
* **Accurate translation**: the text is read by three OCR models, and where their readings differ, the one closest to the other two is taken. Lettering is erased in two ways (a white bubble is filled with the colour of its paper; under lettering on the drawing, the inpainting model LaMa fills the drawing in). The translation is made by PLaMo 3 Translate 2B, a model built for translation, which is given the pages before as context and your list of names and terms. Where a translation does not fit a tall, narrow bubble across, its line is turned a quarter and set down the bubble; the translation is never shortened to fit. Hand-lettered sound effects the program recognises are lettered as sound effects.
* **Tools for editing a translation**: TASlation starts in editing, where you correct the page right over the viewer (check "Reader mode" when you only read): a click selects a region, a drag moves or resizes it, a double click opens it in the region editor, Delete removes it, and the pointer resting on it shows the original; add regions; change their reading order; rewrite a translation; choose its font, bold and italic; choose how lettering drawn on the picture is erased and the effects of its new lettering; keep a list of names and terms (the series dictionary); find and replace. Translations and the series dictionary can be exported to `.mangamod` files and imported from them. Edit → "Undo" (Ctrl+Z) takes back a change.
* **Free**: the author makes no profit from this program. It is free, with no advertising, no donations and no paid version.
* **Runs on a modest computer**: an NVIDIA GPU with 6 GB of memory is enough. One with 4 GB runs everything but the third OCR model on the GPU (not tried on a 4 GB GPU). It runs without a GPU too; a screen of two pages then takes about 4 times as long.

## What it does not do

TASlation has none of these:

* saving page images
* operating the viewer by itself
* getting round capture protection

## Installation

1. [Download the ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) and extract all of it.
2. Double-click `install.cmd`.
3. Open your book in the viewer and start "TASlation" from the Start menu. Quit with File → "Quit" in the left pane, or from TASlation's button on the taskbar.

The questions (the language to translate into, agreeing to the models' licences and so on) are all asked at the beginning. After that it takes about 15 to 60 minutes.

### Updating

In the left pane, choose Help → "Check for updates..." and press "Update now". Or download the new ZIP, close TASlation, and double-click `update.cmd`. A TASlation of version 0.8.1 or earlier is updated with the ZIP once.

An update from TASlation 1.x to 2.0.0 or later cannot be undone. It removes TASlation's models from Ollama, which 2.0.0 no longer uses, so it asks once before anything is changed.

### Uninstalling

Double-click `uninstall.cmd`, and delete the folder when it has finished.

### Linux and macOS (experimental)

TASlation for Linux and macOS is experimental in 2.8.0. It was verified on GitHub's hosted machines only, on the processor: the whole test suite, and the program from end to end over a stand-in viewer on Linux with X11, on Linux with Wayland (GNOME, with the viewer's window in any state) and on macOS. It has not yet been run on a real Linux PC or a real Mac, nor on their GPUs. Windows is the system TASlation is verified on.

1. Download the ZIP, extract all of it, go to that folder in a terminal and run `bash install.sh` (it speaks English only, installs nothing into the system, and says how to get what is missing).
2. On Linux, start "TASlation" from the applications menu or with `./TASlation.sh` (it needs an X11 or a Wayland session). On macOS, double-click `TASlation.command`, after giving the program the installer names at its end the two permissions it names there (screen recording and accessibility). On a Mac the keys on the page are ⌃⌥ with a letter (⌃⌥S shows or hides the translation).

Under Wayland, TASlation reads the viewer through the desktop's screen-sharing dialog. On a desktop that sends no picture of the shared screen it works only with the viewer filling the screen, and on KDE Plasma a viewer in an ordinary window could not be verified.

Update with Help → "Check for updates..." or `./update.sh`. What else differs, and what has not been verified, is in [docs/INSTALL.md](docs/INSTALL.md).

## Requirements

| Item | What is needed |
|---|---|
| OS | Windows 10 (version 1903 or later) / 11 (64-bit). Experimental: Linux (x86-64, an X11 or a Wayland session) and macOS 14 or later (Apple silicon) |
| GPU | An NVIDIA GPU (6 GB of memory) recommended. It runs with 4 GB, and without one |
| Graphics driver | With an NVIDIA GPU, the current NVIDIA driver (confirmed with 621.47 of December 2026). With an older one, translation runs on the processor until the driver is updated |
| Screen | 1920×1080 or larger recommended. A smaller screen, or a 16:10 one, works too: the panes beside the page get narrower where there is little room |
| RAM | 16 GB recommended |
| Free disk space | About 4.6 GB (the translation model, about 1.8 GB, included). On a computer with an NVIDIA GPU, about 3.7 GB more |
| Network | Used only when installing and updating |
| Viewer | An app or a browser that shows the book |

The translation program TASlation starts answers only to TASlation, on this computer, and is stopped when TASlation closes.

With a GPU of another maker than NVIDIA, translation runs on that GPU through Vulkan, with the maker's current driver. On Windows, reading the page (the OCR and the erasing) runs there through Vulkan too, where TASlation's check at the start passes; else it runs on the processor. On a computer with an Intel Arc GPU, or with some Radeon RX 7000 or RX 9000 GPUs or some built-in GPUs of Ryzen AI processors, `install.cmd` offers an experimental build that reads the page on that GPU too (the GPUs it is offered for are listed in [docs/INSTALL.md](docs/INSTALL.md)). The project has not measured any of this on such hardware. With `translator_device = "cpu"` in the settings file (Tools → "Open settings file"), translation stays on the processor.

Where even narrower panes leave no room (a two-page spread at full screen on a 16:10 screen at 200 % display scale, for example), "Open the menu" opens the menu: its key is shown in Tools → "Shortcut keys..." (Ctrl+F2 unless you changed it).

Translating into Portuguese (Brazil) or Turkish uses another translation model (about 2.7 GB), and then about 5.5 GB of free disk space is needed.

| Step | With a GPU | Without a GPU |
|---|---|---|
| One screen showing one page (about 7 lines) | about 2 s | about 8 s |
| One screen showing two pages (about 17 lines) | about 4 s | about 18 s |

Measured on an Intel Core i7-9700F with 48 GB of RAM and a GeForce GTX 1660 Ti (6 GB).

## Documentation

* [Manual](docs/MANUAL.md): how to use it, the settings, the limitations
* [Installation and requirements in detail](docs/INSTALL.md)
* [Legal position](docs/LEGAL.md): country by country
* [Privacy](PRIVACY.md): what stays on the computer, and when the network is used
* [Changelog](CHANGELOG.md)

## Licence

TASlation's code is under the MIT licence (`LICENSE`). The projects and models it uses, and their licences, are listed in [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md). The weights of the three OCR models are under CC BY-NC-SA 4.0, and each person agrees to them and fetches them when installing. The translation program is llama.cpp's server (MIT licence), which the installer downloads from llama.cpp's official releases.

Built with PLaMo: translation uses PLaMo 3 Translate 2B by Preferred Networks (PLaMo Community License, revised November 17, 2026). Portuguese (Brazil) and Turkish use Qwen3.5 4B (Apache-2.0).

# Installation and requirements

日本語: [INSTALL.ja.md](INSTALL.ja.md)

This is a translation. The Japanese text, [INSTALL.ja.md](INSTALL.ja.md), is the original, and it prevails where the two differ.

Everything from "Requirements" to "Uninstalling" is for Windows, the system TASlation is verified on. TASlation for Linux and macOS is experimental in 2.8.0; each has a section of its own at the end of this page ("Linux (experimental)", "macOS (experimental)").

## Requirements

* Windows 10 (version 1903 or later) / 11 (64-bit). Capturing the viewer's window needs version 1903 or later on Windows 10
* A screen of 1920×1080 or larger recommended. A smaller screen, or a 16:10 one, works too: where the room beside the page is short, the panes get narrower (docs/MANUAL.md, "The side panes").
  Where even that leaves no room (a two-page spread at full screen on a 16:10 screen at 200 % display scale, for example), "Open the menu" opens the menu: its key is shown in Tools > "Shortcut keys..." (Ctrl+F2 unless you changed it)
* About 4.6 GB of free disk space (about 5.5 GB when you translate into Portuguese (Brazil) or Turkish). Of it, the translation model takes about 1.8 GB (PLaMo 3 Translate 2B) or, for Portuguese (Brazil) and Turkish, about 2.7 GB (Qwen3.5 4B); only one of the two is installed, whichever your target language needs. The translation program takes about 0.1 GB.
  On a computer with an NVIDIA GPU, PyTorch's GPU build needs about 3.7 GB more (and, during the installation only, up to about 2.7 GB more again for its download)
* 16 GB of RAM recommended (measured with TASlation 2.1.0 on 2026-12-05, reading a little over 20 screens of the sample pages: with a GPU TASlation itself used up to about 2.9 GB and the translation program up to about 2.4 GB; without one, TASlation itself up to about 2.0 GB and the translation program up to about 3.6 GB. When you close TASlation, the translation program stops too, and that RAM is free again. It has not been tried on a computer with 8 GB)
* An NVIDIA GPU (6 GB of memory) recommended, with the current NVIDIA graphics driver (confirmed with 621.47 of December 2026). Translation uses the GPU through Vulkan, which the graphics driver provides: with a driver too old for it, translation runs on the processor until the driver is updated. Measured: the translation model used about 1.9 GB and the model that erases lettering on the art about 0.5 GB, besides what Windows and your other programs use. On a 4 GB GPU everything goes on the GPU but the third OCR reader, without asking. On a GPU with less memory not everything fits: TASlation says so as it starts, and runs what does not fit on the processor (the models that read the text first, the translation model last), which is slower. It also runs without a GPU (a screen of two pages then takes about 4 times as long).
  With a GPU of another maker than NVIDIA, translation runs on that GPU through Vulkan, with the maker's current driver, and so does reading the page (the OCR and the erasing), where TASlation's check at the start passes; else it runs on the processor (on an Intel Arc GPU, and on some AMD GPUs, it can run on that GPU through PyTorch, as an experimental option: "Installation", below). The project has not measured this on such hardware. With `translator_device = "cpu"` in the settings file (Tools > "Open settings file"), translation stays on the processor
* A viewer that shows the book (an app or a browser)

| Step | With a GPU | Without a GPU |
|---|---|---|
| One screen showing one page (about 7 lines) | about 2 s (1 to 4) | about 8 s (5 to 13) |
| One screen showing two pages (about 17 lines) | about 4 s (2 to 9) | about 18 s (9 to 35) |
| The first page after starting | nothing more once the translation model has loaded, which it does while TASlation starts (about 9 s from the start; "Loading the models..." shows until then); with `load_model_at_start = false` in `taslation.toml`, 4 to 5 s more | the same |

The computer used for the measurements has an Intel Core i7-9700F (8 cores), 48 GB of RAM and a GeForce GTX 1660 Ti (6 GB). They were made on sample manga pages shown on a 1920×1080 screen. Pages with more lines take longer (translating one line takes about 0.3 s with the GPU and about 1 s without). The times run from the turn of the page until every line of the screen is lettered; the first bubble comes after about 0.8 s on a screen of one page or two (about 1.5 to 3.5 s without a GPU), because a page's lines go to the translator as they are read. The times with the GPU were measured on 2026-12-21 with TASlation's Vulkan build of the translation program, those without a GPU on 2026-12-04; all with a viewer that draws the page sharp at once: a viewer that draws a page soft first adds that time. With the GPU, everything had room on it (docs/MANUAL.md, "What runs on the GPU"): the translation model, two of the three OCR readers, LaMa and the layout model.

## Installation

1. On GitHub, download it with "Code" → "Download ZIP", and **extract all** of the ZIP. Do not move the folder after the installation.
2. Double-click `install.cmd`. If a warning appears, go on with "More info" → "Run anyway".
3. First it asks for the language to translate into (a number or the English name; Enter takes the language shown). This language decides the translation model.
   Next it asks, once only, for your agreement to the terms of use of the three OCR models (about 700 MB in all) (non-commercial only, CC BY-NC-SA 4.0). TASlation cannot read pages without these models,
   so if you do not agree, it does not install. If the target language is neither Portuguese (Brazil) nor Turkish, it also asks for your agreement to the licence (the PLaMo Community License) of the translation model PLaMo 3 Translate 2B (about 1.8 GB), and if you do not agree, it does not install either (those two languages use Qwen3.5 4B, about 2.7 GB, whose licence needs no agreement).
   The main points of PLaMo's licence (as revised on November 17, 2026): free for non-commercial use with no registration, 18 or older or a guardian's consent, and the rights needed for what goes in and what comes out are yours to secure (`docs/THIRD_PARTY.md`). If you answer the remaining questions with Enter, this computer gets everything it needs.
   When Python or the translation model is missing and you answer No to the question whether to install it, TASlation could not run or could not translate, so the installation also stops then and there, with nothing installed. Running `install.cmd` again asks again.
   If you answer Y to the question whether to install Python, you also agree to the terms of use shown by winget (Windows' package manager), which installs it (so that winget does not ask you partway through).
   When the Microsoft Visual C++ v14 Redistributable (x64), which PyTorch and the translation program load from Windows, is missing or too old, it asks in the same way whether to install it with winget (about 19 MB to download; it is installed for the whole computer, so Windows asks for your permission).
   After a No, or when that permission is not given, it stops and shows Microsoft's address to install it yourself, https://aka.ms/vc14/vc_redist.x64.exe.
   The translation program needs no question: it is downloaded in the build for this computer (below), and the installer says which.
   It also asks whether to install the two models that find and erase lettering on the drawing (a layout model, about 170 MB, and an inpainting model, LaMa, about 200 MB).
   On a computer with a GPU TASlation can use (NVIDIA, or an AMD or Intel GPU with a Vulkan driver), Enter installs them ([Y/n]; TASlation uses both on the GPU by default),
   and on a computer without one, Enter does not ([y/N]; on such a computer the layout model is not used by default, and LaMa fills in the drawing only after the page is shown). A run without a console, and `-Yes`, do not install them on either kind of computer.
   What the installer shows, its questions included, is in Japanese if Windows' display language is Japanese, and in English otherwise.
4. Start it from "TASlation" in the Start menu. Open the book in its viewer first: at every start TASlation asks which window is the viewer
   (choose it in the list and press OK; the viewer you chose before comes first, already selected), then lays the translation
   over the page the viewer shows (real-time translation). You turn the pages in the viewer as always.
   TASlation starts editing: the page's regions are outlined over the viewer, the mouse there is TASlation's, and the keys stay the viewer's, so turn the pages with the viewer's keys.
   Check "Reader mode" in the left pane to give the mouse back to the viewer ("Start in Reader mode" in View > "Appearance..." starts that way).
   There is no account and no limit on the pages you translate, and nothing of the book leaves this computer.
   Help > "How to use..." explains the rest.

PyTorch (the component TASlation uses for the OCR and LaMa) is installed as the GPU build (the CUDA build; a download of about 2.6 GB, or about 2.0 GB for the newest GPUs such as the RTX 50 series) on a computer with an NVIDIA GPU,
and as the CPU build (about 0.13 GB) on a computer without one. Whether there is a GPU is found out only by asking `nvidia-smi`, which comes with NVIDIA's driver (no network is used), and you are asked nothing about it.
The sizes of the downloads are shown during the questions, before any download starts. The GPU build needs NVIDIA driver 528.33 or later (580 or later for the RTX 50 series and the like);
with an older driver, it says so and installs the CPU build (update the driver and run install.cmd again to get the GPU build). After installing the GPU build, it checks it by computing once on the GPU,
and if it did not run on the GPU, it says so in one line, installs the CPU build and goes on with the installation. When the GPU build could not be downloaded in three attempts, the installation stops, as for any other download
(a CPU build already installed stays as it is). PyTorch's GPU build runs on NVIDIA's GPUs only: with a GPU of another maker, PyTorch's CPU build is installed (the translation program still translates on that GPU, below).
A GPU build already installed is left as it is. On a computer where a version before this one installed the CPU build, running install.cmd again replaces it with the GPU build (`update.cmd` does not replace it).

Experimental: reading pages on an Intel GPU. On a computer without an NVIDIA GPU whose display adapters include an Intel Arc GPU (an Arc graphics card, or the Arc graphics of a Core Ultra processor, listed by Windows with Intel's driver),
the installer asks one more question among the first ones: whether to install PyTorch's build for Intel GPUs (its XPU build, from download.pytorch.org) instead of the CPU build, so that the OCR, the layout model and LaMa can run on that GPU.
It is experimental: the project has no Intel GPU and has not tested it on one. It needs a current Intel graphics driver. Its download is about 1.5 GB instead of about 0.13 GB (PyTorch 0.8 GB and the Intel runtime packages it requires, as its index listed them on 2026-12-07).
Enter answers no, and so do a run without a console and `-Yes`; Intel's other integrated graphics (UHD Graphics, Iris Xe Graphics) are not offered it. After installing it, the installer computes once on the GPU;
when that fails, or when it could not be downloaded, it says so, installs the CPU build instead and goes on with the installation. TASlation checks the GPU again as it starts: when it cannot use it, it reads pages on the processor, as without this build,
and a model that fails on it goes on on the processor for the rest of the session; the log says why. `intel_gpu = "off"` in `taslation.toml` keeps the pages on the processor without reinstalling.
"System" ("Tools > System...") shows the GPU's name with "experimental" in the rows that run on it. This build, once installed, is kept, by `update.cmd` too, which never asks the question. The translation program keeps its Vulkan build either way.

Experimental: reading pages on an AMD GPU. On a computer without an NVIDIA GPU whose display adapters include, with AMD's driver, an AMD GPU on the installer's list (Radeon RX 9070, RX 9070 XT and RX 9060 XT; the desktop Radeon RX 7600 to RX 7900 XTX; the Radeon 880M and 890M of Ryzen AI 300 processors; the Radeon 8050S and 8060S of Ryzen AI Max processors),
the installer asks one more question among the first ones: whether to install AMD's build of PyTorch for that GPU (its ROCm build, from AMD's own server, repo.amd.com) over the CPU build, so that the OCR, the layout model and LaMa can run on that GPU.
It is experimental: the project has no AMD GPU and has not tested it on one. It is AMD's preview release (torch 2.11 for the Python TASlation uses, as AMD's server listed it on 2026-12-07); AMD's production release for Windows does not support that Python. It needs a current AMD graphics driver (AMD names 26.2.2 or newer for its Windows release).
Its download is about 2.1 GB at the most instead of about 0.13 GB (PyTorch and the AMD runtime packages it requires, added up from the files its index listed on 2026-12-07); installed, they take about 4.2 to 5.2 GB on disk, depending on the GPU (measured). The list was made from AMD's lists of the GPUs its builds support and kept narrow, and it could not be checked against an AMD document that gives the names Windows shows: the Radeon RX 6000 series and older, the Radeon 780M and other integrated graphics, the laptop RX 7000 (M and S) and Radeon PRO cards are not offered it.
Enter answers no, and so do a run without a console and `-Yes`. With an AMD GPU of the list and an Intel Arc GPU both there, only one of the two questions comes: the Intel one beside the Radeon graphics of a Ryzen AI processor (the Arc GPU is then a graphics card), else the AMD one.
After a yes the installer installs the CPU build first where there is none yet (it brings what PyTorch needs), then AMD's PyTorch and its runtime packages from AMD's server alone, and computes once on the GPU;
when that fails, or when it could not be downloaded, it says so, puts the CPU build back and goes on with the installation (AMD's runtime packages stay in the program folder). TASlation checks the GPU again as it starts: when it cannot use it, it reads pages on the processor, as without this build,
and a model that fails on it goes on on the processor for the rest of the session; the log says why. `amd_gpu = "off"` in `taslation.toml` keeps the pages on the processor without reinstalling.
"System" ("Tools > System...") shows the GPU's name with "experimental" in the rows that run on it. This build, once installed, is kept, by `update.cmd` too, which never asks the question. The translation program keeps its Vulkan build either way.

The translation program is llama.cpp's server (`llama-server.exe`, MIT licence). The installer downloads it without a question from the llama.cpp release that `engine-pin.json` in this folder names,
checks every file against the size and SHA-256 written there before anything is unpacked, and puts it into the folder `engine`.
It comes in one of two builds, chosen by what the computer has; the installer says in one line which, and why:

| Build | For | Download | On disk |
|---|---|---|---|
| Vulkan | a computer with a GPU of any maker: an NVIDIA GPU (as `nvidia-smi` says), or a GPU of another maker (AMD, Intel, ...) with that maker's driver | about 0.03 GB, and TASlation's `ggml-vulkan.dll` | about 0.08 GB |
| CPU | any other computer | about 0.03 GB | about 0.07 GB |

The downloads are deleted once unpacked. Of the programs the release comes with, only `llama-server.exe` is kept, with the libraries it needs and the release's licence files.
Which build is installed, and whether it is the release this version of TASlation expects, is shown under "Translation program" in Tools > "System..." (docs/MANUAL.md, "Settings").
A computer whose GPU changes gets the build for it when install.cmd runs again.

One file of the Vulkan build, `ggml-vulkan.dll`, is TASlation's build of it from the same release's source.
That file is not llama.cpp's official one: it comes from a release of TASlation's own repository, checked against the address, size and SHA-256 written in `engine-pin.json`. Every other file is llama.cpp's release as it is.
What is changed is only how an NVIDIA GPU without matrix cores (the GeForce GTX 16 series and older) computes a prompt of a few new tokens and the answer one token after another: it is scheduled more like llama.cpp's CUDA build does it, and the programs the GPU needs for it are prepared while the translation model loads.
Every other GPU runs llama.cpp's code as it is. The change (`.github/engine-vulkan/vulkan-small-n.patch` in TASlation's repository on GitHub), how the file is built (`.github/workflows/engine-vulkan.yml` there) and its licence (MIT) are written in `TASLATION-BUILD.txt`, which comes with it.
When the file cannot be downloaded, or does not pass its checks, the installer says so in one line and goes on with llama.cpp's own file. `taslation doctor` says which of the two is there.
Up to TASlation 2.12, a computer with an NVIDIA GPU got the CUDA build (with NVIDIA's CUDA runtime, about 0.66 GB to download and 0.8 GB on disk). `update.cmd` replaces it with the Vulkan build and deletes its files; they are not kept for `update.cmd -Back`.

TASlation starts the translation program itself and stops it when it ends, and also after 5 minutes without a translation (`translator_keep_alive` in `taslation.toml`); the next page starts it again.
It listens only on this computer (127.0.0.1), on a port chosen anew at each start, and answers only TASlation, which gives it a key made anew at each start. It is started offline, so that it fetches nothing.
The installer sets nothing for your Windows user for it, and nothing starts with Windows.

The translation program gets what suits the computer, without a setting:

* the full-size cache of the translation model's window, so that each request goes on from the one before instead of computing its whole prompt again (with PLaMo 3 Translate 2B, measured on 2026-12-01: about 50 ms instead of 750 ms a request), and 256 MB of RAM for earlier requests. `translator_window_cache = "off"` in `taslation.toml` turns both off;
* on a GPU of 6 GB or less, and with the Vulkan build on any GPU, a smaller cache of the model's context (`q8_0`), so that the translation model fits on the GPU more easily.

The check of the GPU's memory as TASlation starts counts the translation model with that cache (docs/MANUAL.md, "What runs on the GPU"):
on a 6 GB GPU with the default settings everything goes on the GPU, about 1.9 GB of it left at the peak; on a 4 GB GPU everything but the third OCR reader goes on the GPU, without asking.
The report (File > "Copy a report") says in its `server` line what the translation program got.

When a download fails, it is tried again after 15 seconds, three times in all (it says what failed, which attempt it was and how long it waits).
When all three fail, the installation stops. When the publisher's server refused a download or no longer has the file
(HTTP 401, 403, 404, 410), trying again will not help, so it stops at once and tells you to update TASlation (download its newest copy and run `update.cmd`)
or to see the project's issues page. What a stop means is under "If the installation stops" below.

When the installation gets to its end but TASlation cannot translate yet (the final check found something missing, or the translation program did not start),
its last line says so, and what to do. Any warnings are listed before it.
The final check starts the translation program once and stops it again. When the program could not use the GPU, the installation says so, with the reason:
TASlation then translates on the processor, which is slower, and a graphics driver too old for the build is the usual cause (the GPU maker's).
Update that driver, then run install.cmd again to check.

The network is used during the installation: Python and the translation model are downloaded with your agreement if they are missing, and the translation program, the Python packages and the models that read the page are downloaded as the installation needs them.
After that, TASlation connects to nothing outside this computer, except to download a translation model when you agree to it (TASlation offers this when the language you translate into needs a model that is not installed),
and to look for a new version only if you turn that on or choose Help > "Check for updates..." (then `check_update.py`, a program of its own, asks GitHub; see "Updating" below).

All the questions come first. Once you have answered them, you can leave the computer. Depending on your connection, it takes about 15 to 60 minutes.
Download progress is shown in percent and MB. If the connection breaks partway, it goes on from where it broke off.

`install.cmd -Yes`, for runs nobody watches, never agrees to a licence by itself. Agreeing beforehand is only for automated checks of the installation: someone who has read both licences sets `TASLATION_AGREE_OCR_LICENCE` and `TASLATION_AGREE_PLAMO_LICENCE` to the exact sentences in install.ps1's help, and setting them is that person's agreement (to install TASlation for yourself, answer the questions).
A `-Yes` run without that agreement stops too, with nothing installed. A failed download gets the same three attempts.

### If the installation stops

When the installation stops, its last lines say that TASlation is not installed yet (in a folder installed before, that the installation was not finished)
and what happened. A stopped installation makes no Start-menu shortcut. Its exit code is not 0.

* Stopped after a No to a question (exit code 3): nothing was installed. Running `install.cmd` again asks again.
* Stopped after a download or an installation failed three times (exit code 1): check the network and the disk space, and run `install.cmd` again.
  Everything installed and downloaded so far is kept, and it goes on from there. The OCR models, the page models, the fonts and PLaMo's file
  go on from what was downloaded of them.
* The publisher's server refused a download or no longer has the file (exit code 5): running it again will not help.
  Update TASlation, or see the project's issues page.
* Stopped for any other reason (exit code 1): the `error:` line says what happened and what to do.

When it stops in a folder installed before, the Start-menu shortcut stays only if TASlation starts as it is now (it says so).
If it does not start, the shortcut is removed, and the installation makes it again when it gets to its end.

## Updating

The easiest way is Help > "Check for updates..." in TASlation. Only when you choose it, a program of its own, `check_update.py`, asks GitHub (raw.githubusercontent.com) for the first 16 KB of one file, `CHANGELOG.md`: the request stays this small however long the list of changes grows.
Nothing about you, this computer, the installed version or your books is sent; GitHub sees your IP address and the time, as any site you open does.
It shows this version and the new one with their dates, and what changed. "Update now" closes TASlation, and `update.cmd` runs in a window of its own:
it downloads the new version's ZIP (about 5 MB) from GitHub, keeps the files it replaces or deletes in the folder `.previous`, copies the new files,
goes on with the same installation as `install.cmd` (if the new version needs anything more, it asks before downloading), and starts TASlation again once that has got to its end.
The window of `update.cmd` stays open so that you can read what it did (Enter closes it).
When `update.cmd` cannot be started, TASlation says so and stays open.

When you install, the installer asks once whether TASlation should look for a new version when it starts (the default is No). With Yes, it asks at most once a day,
30 seconds or more after TASlation is ready and while no page is read or translated. A newer version is named in the item of Help (as "Check for updates... (0.9.0 is available)")
and in one line of the right pane, under the column of pages (while View > "Indicators" is on): no dialog, and nothing on the page. When it could not ask, it says nothing.
Nothing is downloaded or installed without asking you. Tools > "System...", or the box in the "Check for updates..." window, changes it later
(`update_check` in `taslation.toml`). In a git clone there is no look at the start, and "Check for updates..." only says to update it with git.

A double-click on `update.cmd` first asks whether to look on GitHub for the newest version (the default is No). With Yes, it shows the versions and what changed, asks once to confirm,
downloads it and updates. With No, it asks for a ZIP you downloaded yourself, as below.

TASlation 0.8.1 and earlier have no "Check for updates...", and their `update.cmd` cannot download. Update such a version once with a ZIP you downloaded yourself, as below;
from then on "Update now" works.

### Updating with a ZIP you downloaded yourself

1. Download the new ZIP ("Code" → "Download ZIP" on GitHub) and close TASlation.
2. Double-click `update.cmd` in the TASlation folder and answer its question about GitHub with Enter (No).
3. When it asks where the new ZIP is, drag the ZIP file (or the extracted folder) onto the window and press Enter.
   If it is the newest `taslation*.zip` in your "Downloads" folder, Enter alone chooses it.
4. It shows the current version and the new version (with their dates) and asks once to confirm. Then it copies the new files and goes on with the same installation as `install.cmd`
   (if the new version needs anything more, it asks before downloading).

When that installation stops, the new version's files are already copied over the old version's, and the old version's files are kept in the folder `.previous` (its last lines say so).
The Start-menu shortcut stays only if TASlation starts as it is now. Running `update.cmd` again with the same ZIP goes on from there
(a ZIP that "Update now" downloaded is kept then, and its place is said; after a No to a question, it asks again).

The installation after an update uses the PyTorch already installed, as it is. When the CPU build is installed although there is an NVIDIA GPU (installed by a version before this one),
it does not start a download of about 2.6 GB without asking; it says so instead. To get the GPU build, run `install.cmd`.
When the new version names another release of the translation program, the installation after the update downloads it, and the one it replaces is kept in `.previous\engine`.

`taslation.toml`, `.venv`, `models` and the data folder (`~/.taslation`) stay as they are. The program folder `taslation\` gets the same contents as the new version
(files that are not in the new version are deleted); no other file is deleted.
`update.cmd` uses the network only when it is asked to look for and download a new version ("Update now", a Yes to its first question, `-Download`):
then `check_update.py` asks raw.githubusercontent.com for the first 16 KB of `CHANGELOG.md` and downloads that version's ZIP from github.com (GitHub sends it on to codeload.github.com).
Given a ZIP or a folder, it uses no network and reads only what it was given.
You can also check the current version and its date under Help > "About TASlation".

To copy by hand, close TASlation, copy the **contents** of the `taslation-main` folder in the ZIP into the folder that holds `install.cmd`
(do not copy the folder itself; when asked, choose "Replace"), and run `install.cmd`.

### Updating from TASlation 1.x

TASlation 1.x translated through Ollama; 2.0.0 has a translation program of its own and does not use Ollama.
The update from 1.x ("Update now" in 1.x, or its `update.cmd`) moves the installation over once, and this cannot be undone: a TASlation updated to 2.0.0 or later never goes back to 1.x.
Before anything is changed, it says what the move removes and what it downloads for this computer (the translation program in its build and the translation model, with their sizes),
and asks "Update this installation of TASlation 1.x to 2.0.0?". Enter is No, and only a person answers it: `-Yes`, and a run without a console, count as No.
After a No, nothing is changed: the run stops (exit code 3), and the files of 1.x that the update had already copied over are put back, so that 1.x is as it was. Running `update.cmd` again asks again.
A stop for another reason before the downloads begin (too little disk space, for example) puts the files of 1.x back too.

After a Yes, once the new translation program and translation model are in place:

* TASlation's own translation models are removed from Ollama (PLaMo, and the models 1.x's record says it installed). Your other models stay. When Ollama is not running, it is started for that in a hidden window and stopped again.
* The environment variables 1.x set for your Windows user (`LLAMA_ARG_CACHE_RAM=0`, and `OLLAMA_KV_CACHE_TYPE=q8_0` on a GPU of 6 GB or less) are cleared if they still have that value. A value you set yourself stays.
* An Ollama that 1.x's installer installed for TASlation (the file `.ollama-by-install` in the TASlation folder says so) is uninstalled with winget.
* An Ollama that was there before is asked about once ("Uninstall Ollama too?"; the default is No, and `-Yes` never answers it). Its uninstaller may also delete the models in Ollama's model folder.
  After a No, the file `.ollama-kept-by-install` says so, and the question does not come again. An Ollama that stays starts with Windows again if 1.x's installer had stopped that.
* Ollama's model folder (`~/.ollama`) is never deleted by the installer.
* The files of 1.x kept in `.previous` are deleted.

When the run stops after the downloads have begun, the new version's files stay copied over those of 1.x, which `update.cmd -Back` does not put back (its last lines say so).
Run `update.cmd` again with the same ZIP, and it goes on from there.

The settings of 1.x in `taslation.toml` keep working under their new names (docs/MANUAL.md, "Settings"): each `ollama_*` setting is read as the `translator_*` one of the same name (`ollama_num_gpu` as `translator_device`).
`ollama_url`, `ollama_host` and `ollama_port` are no longer used.

### Going back to the earlier version

`update.cmd` keeps the program files it replaces or deletes in the folder `.previous` in the TASlation folder, with a note of their version and of the files the update added.
It keeps only the version just before: the next update replaces it, and an update to the same version leaves it as it is.
To go back, close TASlation and run `update.cmd -Back` in a Command Prompt (the end of an update prints the line to use).
It puts the kept files back, and the translation program kept in `.previous\engine` when the installation after the update had replaced it, and deletes the files the update added.
What the newer version's installation put into `.venv` stays; if TASlation does not start, run `install.cmd`.
A version below 2.0.0 is never put back over 2.0.0 or later: `update.cmd -Back` then says why and changes nothing ("Updating from TASlation 1.x" above).
`uninstall.cmd` removes `.previous` too. In a git clone, `update.cmd` neither updates nor goes back, and says to use git.

## Uninstalling

Double-click `uninstall.cmd`: it shows a list of what will be removed and asks you to confirm (the default is "No"). It also asks, then and there, whether to delete data such as the translation cache (the default is to keep it).
It removes the program files (`.venv`), the translation program (`engine`, with its licence files), the models (`models`: the OCR models, the page models, the fonts and the translation model), `.previous` and the Start-menu shortcut.
A translation program TASlation left running is stopped (not while a TASlation still uses it). Python stays (when the installer installed it, the last lines say how to remove it), and so does pip's download cache.
Ollama and its models are never removed by `uninstall.cmd`. On a computer where they are still there from TASlation 1.x, its last lines say what is left and how to remove it.
For an installation of 1.x that the installation of 2.0.0 never ran over, it also clears the environment variables 1.x set if they still have that value, and an Ollama whose start with Windows 1.x's installer had stopped starts with Windows again. Finally, delete the folder.

## Linux (experimental)

TASlation for Linux is experimental in 2.8.0. It was verified on GitHub's hosted machines only (Ubuntu on x86-64), on the processor: the whole test suite; the program from end to end over a stand-in viewer, in an X11 session (an X server of the test's own, the openbox window manager and the picom compositing manager) and in a GNOME Wayland session (the viewer filling the screen, and in an ordinary window, moved too; TASlation's finding of the window was also checked there with the window maximised, covered and uncovered); install.sh without the models (`--no-models`); update.sh and its way back; and, on 2026-12-14, an installation from scratch from GitHub's ZIP by an automatic check: install.sh, the models' downloads (through setup_models.py, as install.sh runs it, with the licences agreed by the check's own settings), install.sh again with everything in place and its final check, and a test page translated. It has not yet been run on a real Linux PC, nor on its GPU.
Under Wayland, TASlation's parts were run on KDE Plasma (KWin) too, but the shared screen's picture never came there, so only a viewer filling the screen was checked; a real KDE Plasma may differ. sway's screen sharing shares whole screens only, so TASlation cannot read the viewer there, and says so.
Not verified: other desktops in an X11 session (GNOME, KDE Plasma, Xfce and the rest: the menu entry and its icon, the message boxes, each terminal program's run of the update, the entry that stands for the window in the panel), a real viewer,
an NVIDIA GPU under Linux (the automatic checks never download the CUDA builds), the Vulkan build on a real AMD or Intel GPU, install.sh's questions in a terminal (the check answers none of them). No speed has been measured on Linux. install.sh and update.sh speak English only.

### What TASlation needs on Linux

* A 64-bit x86 processor (x86-64). install.sh also goes on with a 64-bit Arm processor (aarch64), for which the translation program has a CPU and a Vulkan build, but nothing of it has been tried, not even on GitHub's machines.
* An X11 (Xorg) or a Wayland desktop session for the window. Under Wayland TASlation reads the viewer through the desktop's screen-sharing dialog, and needs XWayland and GStreamer's PipeWire plugin (`pipewiresrc`); `taslation doctor` says what is missing.
  The commands without a window (`taslation translate IMAGE`, `taslation doctor`) work in any session.
* In an X11 session, a compositing manager: without one the see-through layer's clear parts would show black, so TASlation does not start its layer. Most desktops have one; with a plain window manager, picom is one. install.sh says whether one runs.
* Python 3.11 or newer with venv and tkinter, from the distribution. install.sh takes the first of python3.13, python3.12, python3.11, python3 and python that is 3.11 or newer; `PYTHON=/path/to/python3 bash install.sh` names another.
* The system's libraries TASlation and the translation program load: libgomp, OpenSSL 3, libGL, GLib, fontconfig and the X libraries (libX11, libXext, libXcomposite, libXdamage, libXrandr, libXRes); for the Vulkan build also the Vulkan loader and Mesa's Vulkan driver for the GPU.
* The desktop's keyring (the Secret Service: GNOME Keyring, KDE Wallet, KeePassXC), running and unlocked, to save translations. Without one TASlation saves nothing with text of a book: the session's translations stay in memory and are gone when it closes. It says so once, and `taslation doctor` says what is needed.
* A GPU is not needed. With an NVIDIA GPU that `nvidia-smi` answers for: PyTorch's GPU build (cu126, or cu130 for a GPU of compute capability 10.0 or higher; from download.pytorch.org) and the translation program's CUDA build (x86-64 only).
  PyTorch's GPU build needs NVIDIA's driver 525.60.13 or newer (580 or newer for cu130), and with an older driver install.sh installs its CPU build; the translation program's CUDA build is of CUDA 13 and needs 580 or newer, and with an older driver translation runs on the processor (the final check says so).
  With an AMD GPU (the amdgpu driver), an Intel GPU (the i915 or xe driver) or a GPU of another maker with a driver of its own: the translation program's Vulkan build, and the pages are read on the processor (the experimental builds of PyTorch for Intel and AMD GPUs are for Windows only). Else the CPU builds.
* Disk space and memory have not been measured on Linux. The models are the same as on Windows.

### Installing on Linux

1. Download the ZIP ("Code" → "Download ZIP" on GitHub) and extract all of it. Do not move the folder after the installation.
2. In a terminal, go to that folder and run `bash install.sh`. Run it as yourself: it refuses to run as root.
3. It first looks at the system and says what it found: the distribution, Python, the session, the GPU, the builds it chose and why, and the system's libraries. It installs nothing into the system and never runs sudo.
   Where something lacks, it prints the distribution's command for it (apt, dnf or pacman, such as `sudo apt-get install libxres1`) and goes on; run that command yourself, then install.sh again. Without Python 3.11 or newer it stops with the command that installs one.
4. Then the same steps as on Windows, into the folder: the program files (`.venv`: PyTorch, then TASlation's packages); the reading models and the fonts, with the same questions about their licences
   (the OCR models' CC BY-NC-SA 4.0, the terms of the two page models, which Enter installs only with an NVIDIA GPU that PyTorch can use, and the PLaMo Community License), each asked at the console: without an agreement nothing is downloaded;
   the translation program in its build for this computer, checked against `engine-pin.json` as on Windows; the translation model for the language you answer (Enter takes the language shown, English at first); the question whether to look for a new version when TASlation starts (Enter: no);
   and, outside the folder, the entry "TASlation" in the desktop's applications menu (`~/.local/share/applications/taslation.desktop`, with its icon in your own icon theme).
5. It ends with the final check (`taslation doctor`) and says how to start, update and remove TASlation. Its last line says whether TASlation is installed, or what still lacks.

Its options: `--language NAME` (the language to translate into), `--no-models` (no model, font or translation model is downloaded; the translation program still is), `--no-shortcut` (no menu entry) and `--help`.
The licences are agreed to only at the console: run without one, install.sh stops at the models. Run again over an installation, it goes on from what is there; a run that changed nothing says so.

### Starting, updating and removing on Linux

Start "TASlation" from the desktop's applications menu (it runs `TASlation.sh` in the folder, without a terminal; where the program files are missing or there is no desktop session, it says so in a box of the desktop's: zenity, kdialog or xmessage, the first one there).
Or in a terminal, in the folder: `./TASlation.sh`. The window is used as on Windows (docs/MANUAL.md); what differs is in docs/MANUAL.md, "On Linux and macOS (experimental)".

To update, choose Help > "Check for updates...": "Update now" runs `update.sh` in a terminal window (`$TERMINAL`, else the first terminal program found, such as x-terminal-emulator, gnome-terminal, konsole or xterm).
Where no terminal program is found, the window says to download the new version, unpack it over the folder and run install.sh again. Or in a terminal, in the folder: `./update.sh`.
It asks whether to look on GitHub for the newest version, else for a ZIP or folder you downloaded yourself (`./update.sh --help` lists its options).
As on Windows, it keeps the files it replaces in `.previous`, leaves `taslation.toml`, `.venv`, `models`, `engine` and the data folder as they are, and runs install.sh afterwards. `./update.sh --back` goes back to the version before the last update.

There is no uninstaller: install.sh's last lines name each thing with its path. Remove, in this order:

1. the entry in the desktop's menu and its icon, with the command install.sh's last lines give (`taslation.osys.start_entries remove`);
2. the folder, with the program files, the translation program and the models (and the folder `TASLATION_MODELS_DIR` names, if you set it);
3. the data folder, `~/.taslation`, with the settings, the translations, the series dictionaries and the logs;
4. the key of the saved files in the desktop's keyring ("TASlation: the key of its saved translations"), with the keyring's own program.

## macOS (experimental)

TASlation for macOS is experimental in 2.8.0. It was verified on GitHub's hosted Mac only (Apple silicon), on the processor: the whole test suite, the program from end to end over a stand-in viewer, install.sh without the models (`--no-models`), and, on 2026-12-14, an installation from scratch from GitHub's ZIP by an automatic check: install.sh, the models' downloads (through setup_models.py, as install.sh runs it, with the licences agreed by the check's own settings), install.sh again with everything in place and its final check, and a test page translated. It has not yet been run on a real Mac, nor on its GPU.
Not verified: which program macOS names in the two permissions' lists and in its own questions, Gatekeeper's handling of `TASlation.command` and of the unsigned TASlation.app, Retina screens, the Dock and the menu bar, a viewer in full screen, a real viewer,
install.sh's questions in a terminal (the check answers none of them), and the GPU: the translation program's Metal build starts on the hosted Mac's virtual GPU, but PyTorch's MPS is not available there, so nothing of the speed or the results on Metal or MPS has been seen. No speed has been measured on macOS. install.sh and update.sh speak English only.

### What TASlation needs on macOS

* A Mac with Apple silicon (M1 or newer). Intel Macs are not supported: install.sh and update.sh stop there.
* macOS 14 Sonoma or newer.
* Python 3.11 or newer for Apple silicon, with tkinter (TASlation is tested with 3.13). macOS's own `/usr/bin/python3` is not used.
  Recommended: python.org's installer for macOS, which brings tkinter; then double-click "Install Certificates.command" in "/Applications/Python 3.13" once (without the certificates nothing can be downloaded, and install.sh stops).
  If you use Homebrew already: `brew install python@3.13 python-tk@3.13`. A later `brew upgrade` can replace that Python; run install.sh again then.
* A terminal that does not run under Rosetta 2 (install.sh says how to untick "Open using Rosetta").
* The two permissions of Privacy & Security, for the program TASlation runs in (below).
* The login keychain, unlocked, to save translations. Without it TASlation saves nothing with text of a book: the session's translations stay in memory and are gone when it closes. It says so once, and `taslation doctor` says what is needed.
* The GPU is the Mac's own: the translation program's build for Apple silicon translates on it through Metal, and PyTorch runs the OCR readers on it through MPS where its check at the start allows it (both experimental and not verified, above). Disk space and memory have not been measured on macOS.

### Installing on macOS

1. Download the ZIP ("Code" → "Download ZIP" on GitHub) and extract it. Do not move the folder after the installation.
2. In Terminal (or your terminal program), go to that folder and run `bash install.sh`.
3. It first checks the Mac: Apple silicon, the version of macOS, a terminal not under Rosetta 2, Python, its certificates and tkinter. Where something lacks, it says what and where to get it, and stops (a missing tkinter is said, and it goes on).
   It installs nothing into the system, never runs sudo or a Homebrew command, and opens no dialog of the system's.
4. Then the steps of Linux above, into the folder: the program files (PyTorch from PyPI, its one build for Apple silicon, then TASlation's packages), the reading models and the fonts with the same questions about their licences (Enter does not install the two page models on a Mac),
   the translation program in its build for Apple silicon (checked against `engine-pin.json`; its unpacked files, and only they, lose macOS's quarantine mark), the translation model, the question about new versions,
   and TASlation.app in the folder (experimental).
5. It ends with the final check (`taslation doctor`), then names the two permissions and the program they go to, and says how to start, update and remove TASlation.

The options are those of Linux above (`--no-shortcut`: no TASlation.app).

### The two permissions of macOS

TASlation's window reads the viewer's pages from the screen and sees the page-turn keys first. macOS allows that with two permissions in System Settings > Privacy & Security, given to the program TASlation runs in:

* "Screen & System Audio Recording" (on macOS 14: "Screen Recording");
* "Accessibility".

Started from a terminal, that program is the terminal (install.sh names it); started by a double-click on `TASlation.command`, it is Terminal; started from TASlation.app, it is Python (install.sh gives the path of its Python.app).
Turn the program on in both lists (where it is not listed, add it with the + button below the list), then quit it and open it again: a permission counts from a program's next start.
Neither install.sh nor TASlation opens the settings or asks for anything; `taslation doctor`, and the window as it starts, say what still lacks.

### Starting, updating and removing on macOS

Double-click `TASlation.command` in the folder: the Finder opens it in Terminal, and TASlation runs in that window. Keep it open while you use TASlation (closing it quits TASlation).
A copy that a browser downloaded carries macOS's quarantine mark, and macOS asks once before the first start: on macOS 15 and newer allow it in System Settings > Privacy & Security ("Open Anyway"), on macOS 14 Control-click the file and choose Open.
Or in a terminal, in the folder: `.venv/bin/taslation gui`.
TASlation.app in the folder (experimental, not yet tried on a real Mac) starts it without a terminal; where it shows nothing, start `TASlation.command`, which says in its window what is missing.
The window is used as on Windows (docs/MANUAL.md), but with other keys on the page (⌃⌥ with a letter): docs/MANUAL.md, "On Linux and macOS (experimental)".

To update, choose Help > "Check for updates...": "Update now" runs the update in a Terminal window. Or in a terminal, in the folder: `./update.sh`, as on Linux. `./update.sh --back` goes back to the version before the last update.

There is no uninstaller: install.sh's last lines name each thing with its path. Remove:

1. the folder, with the program files, the translation program and the models (and the folder `TASLATION_MODELS_DIR` names, if you set it), and a TASlation.app moved out of it;
2. the data folder, `~/.taslation`, with the settings, the translations, the series dictionaries and the logs;
3. the key of the saved files in the login keychain: the item "TASlation saved-files key" in Keychain Access, or `security delete-generic-password -s "TASlation saved-files key"` in a terminal, repeated until it says that no such item could be found;
4. the two permissions, where nothing else needs them: select the program in each list and click the − button;
5. if you want the space back, pip's downloads in `~/Library/Caches/pip`.

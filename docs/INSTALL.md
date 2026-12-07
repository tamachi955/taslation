# Installation and requirements

日本語: [INSTALL.ja.md](INSTALL.ja.md)

This is a translation. The Japanese text, [INSTALL.ja.md](INSTALL.ja.md), is the original, and it prevails where the two differ.

## Requirements

* Windows 10 (version 1903 or later) / 11 (64-bit). Capturing the viewer's window needs version 1903 or later on Windows 10
* A screen of 1920×1080 or larger recommended. A smaller screen, or a 16:10 one, works too: where the room beside the page is short, the panes get narrower (docs/MANUAL.md, "The side panes").
  Where even that leaves no room (a two-page spread at full screen on a 16:10 screen at 200 % display scale, for example), "Open the menu" opens the menu: its key is shown in Tools > "Shortcut keys..." (Ctrl+F2 unless you changed it)
* About 4.6 GB of free disk space (about 5.5 GB when you translate into Portuguese (Brazil) or Turkish). Of it, the translation model takes about 1.8 GB (PLaMo 3 Translate 2B) or, for Portuguese (Brazil) and Turkish, about 2.7 GB (Qwen3.5 4B); only one of the two is installed, whichever your target language needs. The translation program takes about 0.1 GB.
  On a computer with an NVIDIA GPU, PyTorch's GPU build needs about 3.7 GB more and the translation program's CUDA build about 0.7 GB more (and, during the installation only, up to about 3.3 GB more again for their downloads)
* 16 GB of RAM recommended (measured with TASlation 2.1.0 on 2026-12-05, reading a little over 20 screens of the sample pages: with a GPU TASlation itself used up to about 2.9 GB and the translation program up to about 2.4 GB; without one, TASlation itself up to about 2.0 GB and the translation program up to about 3.6 GB. When you close TASlation, the translation program stops too, and that RAM is free again. It has not been tried on a computer with 8 GB)
* An NVIDIA GPU (6 GB of memory) recommended, with the current NVIDIA graphics driver (confirmed with 621.47 of December 2026; with an older one, translation runs on the processor until the driver is updated). Measured: the translation model used about 1.9 GB and the model that erases lettering on the art about 0.5 GB, besides what Windows and your other programs use. On a 4 GB GPU everything goes on the GPU but the third OCR reader, without asking. On a GPU with less memory not everything fits: TASlation says so as it starts, and runs what does not fit on the processor (the models that read the text first, the translation model last), which is slower. It also runs without a GPU (a screen of two pages then takes about 3.5 times as long).
  With a GPU of another maker than NVIDIA, translation runs on that GPU through Vulkan, with the maker's current driver, and reading the page (the OCR and the erasing) runs on the processor (on an Intel Arc GPU, and on some AMD GPUs, it can run on that GPU, as an experimental option: "Installation", below). The project has not measured this on such hardware. With "Translate on" in Tools > "System..." set to "The processor", translation stays on the processor
* A viewer that shows the book (an app or a browser)

| Step | With a GPU | Without a GPU |
|---|---|---|
| One screen showing one page (about 7 lines) | about 2 s (1 to 4) | about 8 s (5 to 13) |
| One screen showing two pages (about 17 lines) | about 5 s (3 to 14) | about 18 s (9 to 35) |
| The first page after starting | nothing more once the translation model has loaded, which it does while TASlation starts (about 9 s from the start; "Loading the models..." shows until then); with `load_model_at_start = false` in `taslation.toml`, 4 to 5 s more | the same |

The computer used for the measurements has an Intel Core i7-9700F (8 cores), 48 GB of RAM and a GeForce GTX 1660 Ti (6 GB). They were made on sample manga pages shown on a 1920×1080 screen. Pages with more lines take longer (translating one line takes about 0.3 s with the GPU and about 1 s without). The times run from the turn of the page until every line of the screen is lettered; the first bubble comes after about 0.7 s on a screen of one page and about 0.8 s on one of two (about 1.5 to 3.5 s without a GPU), because a page's lines go to the translator as they are read. They were measured with a viewer that draws the page sharp at once: a viewer that draws a page soft first adds that time. With the GPU, everything had room on it (docs/MANUAL.md, "What runs on the GPU"): the translation model, two of the three OCR readers, LaMa and the layout model.

## Installation

1. On GitHub, download it with "Code" → "Download ZIP", and **extract all** of the ZIP. Do not move the folder after the installation.
2. Double-click `install.cmd`. If a warning appears, go on with "More info" → "Run anyway".
3. First it asks for the language to translate into (a number or the English name; Enter takes the language shown). This language decides the translation model.
   Next it asks, once only, for your agreement to the terms of use of the three OCR models (about 700 MB in all) (non-commercial only, CC BY-NC-SA 4.0). TASlation cannot read pages without these models,
   so if you do not agree, it does not install. If the target language is neither Portuguese (Brazil) nor Turkish, it also asks for your agreement to the licence (the PLaMo Community License) of the translation model PLaMo 3 Translate 2B (about 1.8 GB), and if you do not agree, it does not install either (those two languages use Qwen3.5 4B, about 2.7 GB, whose licence needs no agreement).
   The main points of PLaMo's licence (as revised on November 9, 2026): free for non-commercial use with no registration, 18 or older or a guardian's consent, the rights needed for what goes in and what comes out are yours to secure, and what you must say when you give a translation to someone or make it public (`docs/THIRD_PARTY.md`; TASlation asks you not to publish translations). If you answer the remaining questions with Enter, this computer gets everything it needs.
   When Python or the translation model is missing and you answer No to the question whether to install it, TASlation could not run or could not translate, so the installation also stops then and there, with nothing installed. Running `install.cmd` again asks again.
   If you answer Y to the question whether to install Python, you also agree to the terms of use shown by winget (Windows' package manager), which installs it (so that winget does not ask you partway through).
   The translation program needs no question: it is downloaded in the build for this computer (below), and the installer says which.
   It also asks whether to install the two models that find and erase lettering on the drawing (a layout model, about 170 MB, and an inpainting model, LaMa, about 200 MB).
   On a computer with an NVIDIA GPU, Enter installs them ([Y/n]; TASlation uses both on the GPU by default),
   and on a computer without a GPU, Enter does not ([y/N]; on such a computer the layout model is not used by default, and LaMa fills in the drawing only after the page is shown). A run without a console, and `-Yes`, do not install them on either kind of computer.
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
It comes in one of three builds, chosen by what the computer has; the installer says in one line which, and why:

| Build | For | Download | On disk |
|---|---|---|---|
| CUDA (with NVIDIA's CUDA runtime) | a computer with an NVIDIA GPU (as `nvidia-smi` says; also beside a GPU of another maker) | about 0.66 GB | about 0.8 GB |
| Vulkan | a computer with a GPU of another maker (AMD, Intel, ...), with that maker's driver | about 0.04 GB | about 0.11 GB |
| CPU | any other computer | about 0.03 GB | about 0.06 GB |

The downloads are deleted once unpacked. Of the programs the release comes with, only `llama-server.exe` is kept, with the libraries it needs and the release's licence files.
Which build is installed, and whether it is the release this version of TASlation expects, is shown under "Translation program" in Tools > "System..." (docs/MANUAL.md, "Settings").
A computer whose GPU changes gets the build for it when install.cmd runs again.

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
TASlation then translates on the processor, which is slower, and a graphics driver too old for the build is the usual cause (NVIDIA's for the CUDA build, the GPU maker's for the Vulkan build).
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
and in one status line of the right pane (while View > "Indicators" is on): no dialog, and nothing on the page. When it could not ask, it says nothing.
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

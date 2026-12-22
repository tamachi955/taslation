# Privacy

TASlation runs on your computer. It has no account, no sign-in, no telemetry, no advertising and no usage statistics, and it sends nothing about you, your computer or what you read anywhere.

## What stays on your computer

* **Settings, translations, series dictionaries, notes and corrections**: in the folder `.taslation` in your user folder (Help > About TASlation names it). The translations, series dictionaries and notes are protected for your Windows user on this computer.
* **An error log** (`log.txt` in the same folder): errors and the program's environment, with no text of a book, no translation, no book title and no window title.
* **The models and fonts**: in the TASlation folder's `models` folder; in the Microsoft Store package, in the package's own data folder, which Windows removes with the package.
* **Page images**: the page on show is read from the screen and held in memory only. No page image is ever written to disk, nor are the Japanese lines read from it.

File > Translation bookshelf... lists the saved translations and deletes them.

## When the network is used

While you read, TASlation talks only to its translation program on the same computer, which listens on `127.0.0.1` (localhost) alone and is not reachable from other computers.

The network is used only to download what TASlation needs, after you agree to it:

* **The models and fonts**, at the first start of the Microsoft Store package, or during `install.cmd` / `install.sh`, and a translation model for another language when you choose to download it (File > Download model): the OCR and translation models, and the two models that find and erase lettering on the drawing (in the Microsoft Store package only where the computer's graphics card will run them), from `huggingface.co` (and the download servers it redirects to), the lettering fonts from `raw.githubusercontent.com` (Google Fonts' repository).
* **Installing and updating** with `install.cmd`, `update.cmd`, `install.sh` or `update.sh` (not in the Microsoft Store package, which the Store updates): Python's packages from `pypi.org` and `download.pytorch.org` (for some AMD GPUs, when chosen, `repo.amd.com`), Python and Microsoft's C++ runtime through winget when you agree, the translation program from llama.cpp's releases and TASlation's own files from `github.com`.
* **Looking for a new version** (not in the Microsoft Store package): only when you choose Help > Check for updates... or turn the daily look on, a separate small program asks `raw.githubusercontent.com` for TASlation's CHANGELOG.md.

These servers see your IP address and the time of the request, as any website you open does. Nothing about what you read is sent with it.

## Questions

Ask in the project's issues: https://github.com/tamachi955/taslation/issues

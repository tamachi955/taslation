# Third-party projects: what was used, what was only studied

TASlation is MIT licensed. The rule applied throughout: code from MIT /
Apache-2.0 / BSD projects may be used with its notice kept; GPL projects are
studied for ideas only and no code is copied from them; projects without a
clear license are design references only.

Licenses were checked on 2026-10-24 through the GitHub license API
(`https://api.github.com/repos/<owner>/<repo>/license`) and the Hugging Face
model API.

| Project | License | What was looked at | Code taken? |
|---|---|---|---|
| [huggingface/transformers](https://github.com/huggingface/transformers) (its RT-DETR v2 model) | Apache-2.0 | The layout model's network, computed through ggml where PyTorch has no GPU. | **Followed in `taslation/ocr/ggml/layout.py`** (the notice kept at the head of the file, what changed said there; licence text in `docs/licenses/Apache-2.0-transformers.txt`). |
| [muscgab/manga-ocr-charspot-small](https://huggingface.co/muscgab/manga-ocr-charspot-small) (code) | Apache-2.0 | The OCR's model definition, preprocessing and decoding. | **Adapted in `taslation/ocr/charspot.py` and `taslation/ocr/ggml/charspot.py`** (the notice kept at the head of the file, what changed said there; licence text in `docs/licenses/Apache-2.0-manga-ocr-charspot-small.txt`). |
| [muscgab/manga-ocr-charspot-small](https://huggingface.co/muscgab/manga-ocr-charspot-small) (model weights), revision `72ca2920` | **CC BY-NC-SA 4.0: non-commercial use only** | The OCR model itself; TASlation cannot read pages without it. | **Not in this repository, never bundled, never downloaded by the application.** `setup_models.py` fetches it into `models/manga-ocr-charspot-small` with its `LICENSE_MODEL` and `NOTICE.md`, checked against `SHA256SUMS`, after a person agreed to the terms (`install.ps1` asks; `-Yes` does not agree). See "The OCR model's licence" below. |
| [muscgab/manga-ocr-nar-small](https://huggingface.co/muscgab/manga-ocr-nar-small) (code, revision `81ff4f33`) | Apache-2.0 | The second reader's model definition and preprocessing; its encoder is upstream's re-implementation of [MonkeyOCRv2-S](https://huggingface.co/zenosai/MonkeyOCRv2-S) (Apache-2.0). | **Adapted in `taslation/ocr/nar.py` and `taslation/ocr/ggml/nar.py`** (the notice kept at the head of the file, what changed said there; licence text in `docs/licenses/Apache-2.0-manga-ocr-nar-small.txt`). |
| [muscgab/manga-ocr-nar-small](https://huggingface.co/muscgab/manga-ocr-nar-small) (model weights), revision `81ff4f33` | **CC BY-NC-SA 4.0: non-commercial use only** | The second OCR reader. | **Not in this repository, never bundled, never downloaded by the application.** `setup_models.py` fetches it into `models/manga-ocr-nar-small` with its `LICENSE_MODEL`, `NOTICE.md` and `THIRD_PARTY_LICENSE_MONKEYOCRV2`, checked against `SHA256SUMS`, after a person agreed. |
| [muscgab/manga-ocr-CPT](https://github.com/muscgab/manga-ocr-CPT) (code) | Apache-2.0 | The third reader's model definition and preprocessing, a re-implementation of the mangaOCR architecture without `transformers`. | **Adapted in `taslation/ocr/cpt.py` and `taslation/ocr/ggml/cpt.py`** (the notice kept at the head of the file, what changed said there; licence text in `docs/licenses/Apache-2.0-manga-ocr-CPT.txt`). The square input of manga-ocr-base-CPT and the reading of its tensors under `transformers`' names are written in that file from the model's published configuration; that model's repository holds no code. |
| [muscgab/manga-ocr-base-CPT](https://huggingface.co/muscgab/manga-ocr-base-CPT) (model weights), revision `783a691a` | **CC BY-NC-SA 4.0: non-commercial use only** (its `LICENSE_MODEL`, the same file as the other OCR models') | The third OCR reader, since 2026-12-07 (docs/OFFLINE_VERIFICATION.md, "The OCR readers against published ones"). Its v2, trained further from its v1, which was initialised from [kha-white/manga-ocr-base](https://huggingface.co/kha-white/manga-ocr-base) (Apache-2.0 by its model card, which lists Manga109-s as training data). | **Not in this repository, never bundled, never downloaded by the application.** `setup_models.py` fetches it into `models/manga-ocr-base-CPT` with its `LICENSE_MODEL` and `NOTICE.md`, each file checked against its SHA-256 pinned in `taslation/config.py` (the repository keeps no `SHA256SUMS`), after a person agreed. |
| [muscgab/manga-ocr-base-CPT-flex](https://huggingface.co/muscgab/manga-ocr-base-CPT-flex) (model weights), revision `9cc15742` | **CC BY-NC-SA 4.0: non-commercial use only** | The third OCR reader until 2026-12-07. Initialised from [kha-white/manga-ocr-base](https://huggingface.co/kha-white/manga-ocr-base) (Apache-2.0 by its model card, which lists Manga109-s as training data). | **Not in this repository, never bundled, never downloaded by the application, and no longer fetched by `setup_models.py`.** Where an earlier version fetched it into `models/manga-ocr-base-CPT-flex` (checked against `SHA256SUMS`, after a person agreed), TASlation reads with it until manga-ocr-base-CPT is installed; the folder stays (an earlier version, `update.cmd -Back`, reads with it). |
| [zyddnys/manga-image-translator](https://github.com/zyddnys/manga-image-translator) | GPL-3.0 | Overall pipeline shape (detect, OCR, translate, erase, render), batching a page's bubbles into one translation request, handling vertical right-to-left reading order; its detection/OCR options (inverted detection for light-on-dark text, thresholds for non-bubble text, minimum text length, text filtering) informed the equivalent switches here. | **No.** Design reference only (README and option descriptions); TASlation is an independent implementation. |
| [dmMaze/BallonsTranslator](https://github.com/dmMaze/BallonsTranslator) | GPL-3.0 | Typesetting: automatic font-size fitting inside a bubble, centred lines, drawing after erasing. | **No.** Design reference only (`taslation/render/typeset.py` is original). |
| [dmMaze/comic-text-detector](https://github.com/dmMaze/comic-text-detector) | GPL-3.0 | Neural text-region detection model. | **No.** Not used at all; TASlation detects bubbles with classical OpenCV operations and a permissively tagged layout model instead (`taslation/detect/`). Adopting this model would make TASlation GPL-3.0; it was not adopted. See "Decisions left open" below. |
| [ramjke/Translumo](https://github.com/ramjke/Translumo) | Apache-2.0 | Capturing a chosen window by handle, polling it and re-running only when the picture changes, letting the user pick a capture area. | **No** (C# project). Approach reference only; `taslation/capture/windows.py` is a ctypes implementation written for this project. |
| [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) | AGPL-3.0 | Considered as a detector backbone. | **No.** AGPL; rejected for license reasons. |

## The OCR models' licence

TASlation's own code is MIT. The weights of all three OCR models are CC BY-NC-SA 4.0 (the same `LICENSE_MODEL` file,
byte for byte), and TASlation cannot read pages without them, so **using TASlation needs the models' terms:
non-commercial use only**, with attribution. Commercial use needs separate permission from the models' authors. Copying
or changing TASlation's code under the MIT licence is not touched by this; the weights are simply not part of what the
MIT licence covers. The models were trained in part on data under the same licence; `NOTICE.md`, saved next to each
model's weights, says what it was trained on.

ONNX Runtime, the models' own CPU route, is deliberately not used: its official builds send telemetry from native code,
which `taslation/netguard.py` cannot see. The OCR does not use `transformers` either: `taslation/ocr/nar.py` and
`cpt.py` are plain PyTorch (`cpt.py` reads manga-ocr-base-CPT's tensors, saved by `transformers`, under its own names).

## The OCR models' training data

As published on 2026-11-02, the first three OCR models (charspot, nar and CPT-flex) were trained with AnimeText-OCR, and
that dataset does not state where its source images come from. manga-ocr-base-CPT, the third reader since 2026-12-07,
says in its `NOTICE.md` (at the pinned revision) that its v2 was trained on text-box crops from publicly downloadable
manga pages with labels made from the readings of five OCR models (the three above among them), on AnimeText-OCR's
real crops, and on synthetic printed and handwritten text (kana glyphs cut from AnimeText's images among them); which
pages those are, and where they come from, is not stated, and it says they may include pages of a public OCR
benchmark. TASlation did no training and adds no data to these models. Their licence above is a separate matter and
applies whatever the data's origin.

## The layout model and the inpainting model

Two more models find lettering on the drawing and take it out (`taslation/detect/layout.py`,
`taslation/render/artwork.py`, `taslation/render/lama.py`). Neither is in this repository, neither is ever bundled:
`setup_models.py` fetches them from fixed revisions, checks each file, and does so only after a person said yes
(install.ps1 asks; run by hand, the script asks; the Microsoft Store package's setup window names them, on a computer
whose GPU will run them, with what its Download button fetches), with the terms and the unstated origin of their
training images shown first. Enter is yes where TASlation will run the inpainting model on the GPU (an NVIDIA GPU the
GPU build of PyTorch runs on, or a GPU of any maker the translation program's Vulkan build was installed for) and no
elsewhere; a run without a console never agrees. TASlation works without them, as it did before them. Once installed, the inpainting model is used by
default where it runs on a GPU (`art_erase = "auto"`; `"lama"` uses it on the CPU too, `"off"` never), and so is
the layout model where the inpainting model runs (`detect_model = "auto"`; `"on"` always, `"off"` never).

| Model | Licence, as its repository states it | Lineage | Training data |
|---|---|---|---|
| [ogkalu/comic-text-and-bubble-detector](https://huggingface.co/ogkalu/comic-text-and-bubble-detector), revision `16e8a622` | Apache-2.0 | RT-DETR v2 r50vd fine-tuned for text and speech bubbles. Read by `transformers` from its two local files (safetensors, no remote code). | About 11k manga, webtoon, manhua and Western comic images, says its card; where they come from is not stated. |
| [dreMaz/AnimeMangaInpainting](https://huggingface.co/dreMaz/AnimeMangaInpainting) `lama_large_512px.ckpt`, revision `2953a4e9` | MIT | Big LaMa ([advimman/lama](https://github.com/advimman/lama), Apache-2.0) fine-tuned on manga and anime. The checkpoint holds tensors only; `setup_models.py` reads it once with `torch.load(weights_only=True)` and keeps the generator as safetensors. | 300k manga and anime style images, says its card; where they come from is not stated. |

The inpainting model chosen in the measurements was [ogkalu/lama-manga-onnx-dynamic](https://huggingface.co/ogkalu/lama-manga-onnx-dynamic)
(Apache-2.0), an ONNX export of the checkpoint above. Its weights are the checkpoint's: of the checkpoint's 837 tensors,
452 are in the export under their names bit for bit, and the other 385 are its 77 convolutions with their batch norms,
which the export folded into one; folded the same way, they match to 1e-6. TASlation runs the checkpoint itself, in
PyTorch, so no ONNX Runtime is needed.

`taslation/render/lama.py` is written for TASlation from the architecture of the LaMa paper (Suvorov et al., WACV 2022)
and of its authors' Apache-2.0 repository (the big-lama generator: fast Fourier convolutions, 18 residual blocks) and
from the checkpoint's own tensor names and shapes. No code of a GPL project is in it. It is the network as trained:
the ONNX export differs from it in one place, the inverse FFT of its Fourier units, which mirrors each row's spectrum
one bin off (W+1 terms where `torch.fft.irfftn` takes W). TASlation follows the original. On the synthetic sets of
`tools/erase_eval.py` the two score 29.76 and 29.80 (outlined lettering) and 56.69 and 56.49 (plain), the original first.

An unstated training set is disclosed here and is no reason to leave a model out.

## The translation models

TASlation translates with one model at a time, served on this computer by the translation program (llama.cpp's server,
below), and only the one the target language needs is installed (TASlation offers the other when the language changes,
and removes the one no longer needed: every file under `models\translators` is TASlation's own;
`taslation/translator_install.py` keeps the record of the licences agreed to, `translator_models.json` in the data
folder). Neither is in this repository or bundled: `setup_models.py --translator-for LANGUAGE` installs it, after a
person said yes (install.ps1 asks, TASlation and the command line ask when the language changes). Each is one GGUF file
from Hugging Face at a fixed revision, checked against its size and SHA256 and kept as it is in
`models\translators\<model>\`.

| Model | Licence | Lineage | Training data |
|---|---|---|---|
| [PLaMo 3 Translate 2B GGUF](https://huggingface.co/pfnet/plamo-3-translate-2b-GGUF) (`plamo-3-translate-2b-Q4_K_M.gguf`, 1.81 GB), revision `78472351`; every target language but the two below | [PLaMo Community License](https://plamo.preferredai.jp/info/plamo-community-license-en) ([Japanese](https://plamo.preferredai.jp/info/plamo-community-license-ja)); its English and Japanese texts are in the repository's `LICENSE/` folder and saved next to the model file | Preferred Networks (PFN). Built on PLaMo 3 NICT, a pretrained model of joint research by PFN and the National Institute of Information and Communications Technology (NICT), then trained further for translation; quantized for llama.cpp by PFN. | "Tens of billions of tokens of translation-focused data", says its card; where that data, or PLaMo 3 NICT's, comes from is not stated there. |
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) (Alibaba), as the GGUF of [lmstudio-community/Qwen3.5-4B-GGUF](https://huggingface.co/lmstudio-community/Qwen3.5-4B-GGUF) (`Qwen3.5-4B-Q4_K_M.gguf`, 2.71 GB), revision `f9f88ac3`; Portuguese (Brazil) and Turkish | Apache-2.0, as that repository states | Alibaba's Qwen3.5 family; converted to GGUF and quantized by a third party, that repository's publisher, not by Alibaba. | Not reviewed for this table; see its card. |

PLaMo is downloaded from Hugging Face as that one file at that revision, checked against its SHA256
(`1ffd9073...69e0276c13`, 1,807,203,040 bytes), and served as it is by the translation program under the name
`taslation-plamo3-translate-2b` (TASlation sends its prompts raw, with no template). The licence texts saved beside it
come from the same revision. The name has "PLaMo" in it, as article 4 of the licence asks of a model made from it.
Qwen3.5 4B is downloaded the same way (SHA256 `25082a7d...dfa1418c`, 2,707,513,696 bytes) and served under the name
`qwen3.5:4b` with its own chat template.

The revision pinned before, `f2b4599d` (SHA256 `2c288ecc...c4cc060787`, 1,807,192,480 bytes), is refused by Hugging
Face's storage since PFN's revision of November 9, 2026, which moved the chat template into system messages and
revised the licence. Its file and the new one hold the same tensors and the same metadata byte for byte, but for the
embedded chat template, which TASlation does not use, and they translate the same (504 OpenMantra lines, 445 requests
with context, glossary and earlier lines: the same answer to each). PFN's revision of November 17, 2026, `78472351`,
pinned now, revised the licence again; its model file is the one of `4f672106`, the revision of November 9 pinned
before it (the same SHA256 and size).

## The translation program

TASlation translates through [llama.cpp](https://github.com/ggml-org/llama.cpp)'s server, `llama-server.exe` (MIT;
built on the [ggml](https://github.com/ggml-org/ggml) library, MIT), which TASlation starts on 127.0.0.1 and stops
itself. It is not in this repository and not bundled: install.ps1 (through `setup_models.py --engine`) downloads one
build of the release `engine-pin.json` names from llama.cpp's official releases on GitHub, on the
computer it runs on, checks each file against the size and SHA-256 written there, and unpacks it into `<app>\engine`.
Of the programs the release holds only `llama-server.exe` is kept, with its libraries and the release's licence files,
which stay in `<app>\engine` beside it.
On a Windows computer where PyTorch has no GPU, TASlation also computes the networks of the OCR models, the
layout model and LaMa with the ggml libraries among them (`ggml-base.dll`, `ggml.dll`, `ggml-vulkan.dll`), in helper processes of its own.

* The Vulkan build (with a GPU of any maker: NVIDIA, AMD, Intel, ...): `llama-<release>-bin-win-vulkan-x64.zip`, the
  same MIT program built for Vulkan; it uses the Vulkan driver of the GPU's maker that is on the computer already. Its `ggml-vulkan.dll` holds
  [Shaderc](https://github.com/google/shaderc) with SPIRV-Tools linked in (Apache-2.0; their licence text is
  `licenses/LICENSE-shaderc` in llama.cpp's source), with which it compiles its GPU programs on the computer when they
  are first needed.
* The CPU build (otherwise): `llama-<release>-bin-win-cpu-x64.zip`.

Every build's server also holds [Wuffs](https://github.com/google/wuffs) (MIT and Apache-2.0; its licence text is
`vendor/wuffs/LICENSE` in llama.cpp's source), with which it decodes images sent to a model that reads images; the
translation models TASlation uses read none.

One file comes from TASlation's own repository instead, on every Windows computer that gets the Vulkan build:
`ggml-vulkan.dll` is replaced by a MODIFIED BUILD of it, made by TASlation from the same release's source with
`.github/engine-vulkan/vulkan-small-n.patch` and built on GitHub's runners by `.github/workflows/engine-vulkan.yml` (both
in TASlation's repository on GitHub, not in its ZIP). It is not llama.cpp's official build, and llama.cpp's authors did
not make or check it. It is downloaded as `taslation-ggml-vulkan-<release>-small-n.zip` from a release of TASlation's
repository, checked against the address, size and SHA-256 in `engine-pin.json` (`gpu_builds`, with the DLL's own
SHA-256), and holds the DLL, llama.cpp's licence text (`LICENSE-llama.cpp.txt`, MIT) and `TASLATION-BUILD.txt`, which
says that it is a modified build, by whom, from which commit, with which patch and tools; both stay in `<app>\engine`
beside the DLL. The change: on an NVIDIA GPU without matrix cores (no cooperative-matrix extension: the GeForce GTX 16
series and older), and on no other, prompts of a few new tokens and the generation of one token after another are
scheduled more like llama.cpp's CUDA backend does it (written anew for Vulkan, with ideas taken from llama.cpp's own
CUDA backend, MIT), and the GPU programs these need are compiled while the model loads; every other GPU runs
llama.cpp's code as it is. TASlation sets none of the build's environment variables (`TASLATION_VK_*`). TASlation's
changes are MIT, as TASlation is. As the official file does, the DLL holds Shaderc and SPIRV-Tools (Apache-2.0, as
above). Every other file is llama.cpp's release as it is. (Up to TASlation 2.12 a computer with an NVIDIA GPU got
llama.cpp's CUDA build, with NVIDIA's CUDA runtime, and on Turing GPUs without tensor cores TASlation's build of its
`ggml-cuda.dll`; neither is installed on Windows any more, and `update.cmd` deletes them.)

On Linux and macOS (experimental) install.sh does the same through `setup_models.py --engine`, and the program kept is
`llama-server` in `<app>/engine`:

* Linux on x86-64: `llama-<release>-bin-ubuntu-cuda-<version>-x64.tar.gz` with llama.cpp's
  `cudart-llama-<release>-bin-ubuntu-cuda-<version>-x64.tar.gz` (NVIDIA's CUDA runtime libraries, under NVIDIA's own
  licence terms for them, not MIT; downloaded on the computer, never redistributed),
  `llama-<release>-bin-ubuntu-vulkan-x64.tar.gz` or `llama-<release>-bin-ubuntu-x64.tar.gz`: the CUDA build with an
  NVIDIA GPU, the Vulkan build with a GPU of another maker, else the CPU build. On
  64-bit Arm, `llama-<release>-bin-ubuntu-vulkan-arm64.tar.gz` or `llama-<release>-bin-ubuntu-arm64.tar.gz` (never
  tried).
* macOS on Apple silicon: `llama-<release>-bin-macos-arm64.tar.gz`, built with Metal. Its unpacked files, and only
  they, lose macOS's quarantine mark after the check. (Intel Macs are not supported: llama.cpp builds nothing for them
  any more, and install.sh stops there.)

What the PLaMo Community License, as revised on November 17, 2026, means here, in short (the licence itself decides):

* personal and other non-commercial use is free, with no registration; commercial use needs registering with PFN first
  (article 3; free up to 1 billion yen of yearly revenue, a separate contract above);
* the user must be 18 or older, or of age where they live, or have a parent's or guardian's consent (article 2): the
  agreement step says so;
* the user is responsible for having the rights, permissions and consents needed for what they put into it and for
  what comes out, and the licence gives no licence to anyone else's rights in them (article 9): the agreement step
  says so; for a book, that is what the legal notice is about;
* "Built with PLaMo" is shown where TASlation is described: Help > About TASlation and the README. Article 4 asks it,
  with a copy of the licence and "PLaMo" in a model's name, of whoever provides the model or a model made from it to
  others (since the revision of November 9, 2026, no longer of whoever provides outputs). TASlation provides neither,
  as each computer downloads the file from Hugging Face itself, and keeps the credit all the same. The revision of
  November 17, 2026 adds to article 4 an "end-user limited provision": a product that holds the model may have the
  individuals it is provided to agree to "limited provision conditions" instead of the licence. That is not open
  where the product's source code is public. Whoever installs PLaMo with TASlation agrees to the licence itself, as
  before;
* a translation made with it may be published without a note that it is PLaMo's output (article 5 (2): PLaMo 3
  Translate is a "conversion model"), but one published as all or a large part of a book or another long standalone
  publication must say, in a reasonable place such as the colophon, that PLaMo was used; and when a translation is
  given to someone or made public for training or in a form usable for training, whoever is given it, or can see it,
  must be told that models trained on it fall under the licence (article 5 (4)). The licence's points shown where it
  is agreed to (install.ps1, TASlation, the console) say so; the legal notice at the start does not speak of the
  licence;
* the model and its output come as is, without any warranty, and the user is responsible for how they use them
  (article 7);
* the agreement is asked for before anything is downloaded, in install.ps1, in TASlation (a tick and a button of its
  own) and at the console, and written down with its time, the revision and the licence texts' SHA256 in
  `translator_models.json`; a changed licence is asked about again before PLaMo is next installed.

A revised licence: PFN may change it, and tells "the modification details and the effective date" in the way it
chooses by that date (article 12). The revised terms then apply to whoever agreed before as well; the licence asks no
new agreement of them. TASlation therefore leaves a PLaMo already installed as it is and does not ask about the
revision then; its record of the agreement names the earlier texts, so the revised one is shown and asked about the
next time PLaMo is installed (a language change back to it, a new computer).

Qwen3.5 4B is Apache-2.0: no step of its own beyond the yes to the download.

## Runtime dependencies (all permissive, but for NVIDIA's libraries in torch's GPU build)

| Package | License | Role |
|---|---|---|
| numpy | BSD-3-Clause | arrays |
| Pillow | MIT-CMU (HPND) | image I/O, text rendering |
| opencv-python | Apache-2.0 | connected components, morphology, inpainting (this build rather than the headless one because windows-capture requires it, and the two would share one `cv2` folder) |
| [windows-capture](https://github.com/NiiightmareXD/windows-capture) 2.0.1 | MIT | the viewer's frames through Windows.Graphics.Capture (native extension, Windows only; no network) |
| torch: the CPU build, or on a computer with an NVIDIA GPU the GPU build (CUDA 12.6, or 13.0 for the newest GPUs) | BSD-3-Clause; the GPU build also holds NVIDIA's CUDA libraries (cudart, cuBLAS, cuDNN, cuFFT, cuRAND, cuSOLVER, cuSPARSE, CUPTI), which come under NVIDIA's own licence terms for them, not BSD, and whose texts the wheel does not carry | OCR inference and the inpainting model; with the GPU build both on the GPU. install.ps1 fetches the build from the official PyTorch index (`download.pytorch.org`) on the computer it runs on; TASlation's repository and releases hold neither. The two experimental builds install.ps1 offers come the same way and only after a yes: the build for an Intel GPU from the same index (`download.pytorch.org/whl/xpu`), with Intel's oneAPI runtime packages under Intel's own licence terms for them; the build for an AMD GPU from AMD's index (`repo.amd.com`, its preview stream), with AMD's ROCm runtime packages under their own licences. On Linux (experimental) install.sh fetches the CPU build or the GPU build (CUDA 12.6 or 13.0) from the same index, the GPU build's CUDA libraries coming beside it as NVIDIA's own packages under NVIDIA's terms; on macOS (experimental) it installs PyTorch's one build for Apple silicon (with MPS) from PyPI. |
| safetensors | Apache-2.0 | loads the OCR models' weights |
| transformers | Apache-2.0 | the layout model's definition; reads local files only |
| jaconv | MIT | full-width marks in what the OCR reads |
| arabic-reshaper | MIT | joins Arabic letters into their contextual forms for rendering |
| [uharfbuzz](https://github.com/harfbuzz/uharfbuzz) | Apache-2.0; the [HarfBuzz](https://github.com/harfbuzz/harfbuzz) library built into its wheel is under HarfBuzz's MIT-style "Old MIT" licence | shapes Devanagari and Bengali (conjuncts, vowel signs before their consonant, the reph) for the lettering; the glyphs are drawn by Pillow's own FreeType (`taslation/render/shaping.py`). Pillow's built-in shaping (libraqm) is not used, on any system (`render.fonts.LAYOUT`): on Windows it needs a FriBiDi DLL, which is LGPL and not shipped |
| cryptography (optional on Windows: the `backup` extra, or `pip install cryptography`; required on the other systems) | Apache-2.0 or BSD-3-Clause | AES-256-GCM, to import files of the earlier encrypted export of the translation cache (no longer written); off Windows also the seal of the saved files (`taslation/protect.py`) |
| [secretstorage](https://github.com/mitya57/secretstorage) and the [jeepney](https://gitlab.com/takluyver/jeepney) it brings (Linux only, experimental) | BSD-3-Clause; MIT | the key of the saved files' seal kept in the desktop's secret store over D-Bus's Secret Service (`taslation/osys/keystore.py`) |
| [pyobjc](https://github.com/ronaldoussoren/pyobjc) 13.1: `pyobjc-framework-ScreenCaptureKit` and `pyobjc-framework-CoreMedia`, with the `pyobjc-core` and `pyobjc-framework-Cocoa` they bring (macOS only, experimental) | MIT | the viewer's frames from ScreenCaptureKit (`taslation/capture/macos/stream.py`): its classes, completion blocks and protocols from Python; the frames' bytes are read through ctypes. The see-through layer's AppKit panels (`taslation/capture/macos/layer.py`, through the Cocoa bridge). Imported only when a stream or the layer is asked for |
| Tkinter | Python Software Foundation License | GUI (ships with Python) |

Optional assets fetched by `setup_models.py --font` / `--fonts`:

| Asset | License | Role |
|---|---|---|
| Comic Neue Bold (google/fonts) | SIL Open Font License 1.1 (OFL.txt is saved next to the font) | English lettering |
| Noto Sans, Noto Sans SC/TC/JP/KR/Thai/Arabic/Hebrew/Devanagari/Bengali (google/fonts) | SIL Open Font License 1.1 (OFL-NotoSans.txt saved alongside) | lettering for other scripts |

External program and models (not bundled, not required to install TASlation):

| Program / model | License | Role |
|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) `llama-server.exe` (`llama-server` on Linux and macOS), with [ggml](https://github.com/ggml-org/ggml) (the release `engine-pin.json` names) | MIT (the parts it holds of others: Shaderc and SPIRV-Tools in the Vulkan build, Apache-2.0; Wuffs, MIT and Apache-2.0) | the translation program: serves the translation model on 127.0.0.1 only, started and stopped by TASlation; downloaded by install.ps1 (install.sh on Linux and macOS) from llama.cpp's official releases in its Vulkan or CPU build (on Linux also its CUDA build; on macOS its Metal build); its licence files stay in `<app>\engine` (see "The translation program" above) |
| TASlation's build of `ggml-vulkan.dll` (`taslation-ggml-vulkan-<release>-small-n.zip`, a release of TASlation's repository) | MIT (llama.cpp's licence text in the ZIP; TASlation's changes MIT as well; Shaderc and SPIRV-Tools in it, Apache-2.0) | a modified build of llama.cpp's Vulkan backend from the release `engine-pin.json` names, with `.github/engine-vulkan/vulkan-small-n.patch`; on every Windows computer with a GPU, in place of the release's `ggml-vulkan.dll` (see "The translation program" above) |
| NVIDIA's CUDA runtime libraries, in llama.cpp's `cudart-llama-<release>-bin-ubuntu-cuda-<version>-x64.tar.gz` (Linux) | NVIDIA's own licence terms for them, not MIT | with Linux's CUDA build only; downloaded by install.sh from llama.cpp's release, never redistributed by the project |
| [PLaMo 3 Translate 2B](https://huggingface.co/pfnet/plamo-3-translate-2b-GGUF) (PFN; served as `taslation-plamo3-translate-2b`) | PLaMo Community License | default translation model (see "The translation models" above) |
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) (Alibaba; the GGUF of [lmstudio-community/Qwen3.5-4B-GGUF](https://huggingface.co/lmstudio-community/Qwen3.5-4B-GGUF), served as `qwen3.5:4b`) | Apache-2.0 | translation model for Portuguese (Brazil) and Turkish |

## Hyphenation patterns (bundled) and line breaking

The typesetter hyphenates eight target languages with Liang's patterns, read by `taslation/render/breaks.py` (an
implementation of Liang's algorithm written for TASlation) from the files below. They are verbatim copies, LF line
endings, of [hyph-utf8](https://github.com/hyphenation/tex-hyphen) at commit `5684c0f51c0b81133db2efbe60a408b4155a3ff5`
(`hyph-utf8/tex/generic/hyph-utf8/patterns/tex/`), in `taslation/render/hyphenation/`, shipped with the package. Each
keeps its header, which holds its copyright line and its licence (the text too, but for Dutch: its MIT text, with the
file's copyright line, is in `docs/licenses/MIT-hyph-nl.txt`). Only files whose header offers a permissive licence were
taken; where it offers a choice, TASlation takes the licence named in the table.

| File | Language | Copyright (from its header) | Licence |
|---|---|---|---|
| `hyph-en-us.tex` | English (American spelling) | 1990, 2004, 2005 Gerard D.C. Kuiken; it holds D. E. Knuth's `hyphen.tex` patterns and exceptions unchanged | Kuiken's notice in its header (no licence name): copying and distribution, with or without modification, in any medium and without royalty, provided the copyright notice and the notice are kept |
| `hyph-de-1996.tex` | German (reformed spelling) | 2013-2024 Stephan Hennig, Werner Lemberg, Günter Milde, Sander van Geloven, Georg Pfeiffer, Gisbert W. Selke, Tobias Wendorf, Keno Wehr (Deutschsprachige Trennmustermannschaft) | MIT |
| `hyph-fr.tex` | French | 1994-2002 Daniel Flipo, Bernard Gaulle, 2016 Arthur Reutenauer | MIT |
| `hyph-es.tex` | Spanish | 1993, 1997, 2001-2019 Javier Bezos, CervanTeX | MIT/X11 |
| `hyph-it.tex` | Italian | 2008-2011 Claudio Beccari | MIT (the file offers LPPL 1.3 or MIT) |
| `hyph-pt.tex` | Portuguese | 1987-2015 Pedro J. de Rezende, J. Joao Dias Almeida, 2024 Leonardo Araujo, Aline Benevides | BSD-3-Clause |
| `hyph-pl.tex` | Polish | 1987-1995 Hanna Kołodziejska, Bogusław Jackowski, Marek Ryćko | MIT (one of the licences the file offers) |
| `hyph-nl.tex` | Dutch | 1996 Piet Tutelaers | MIT (named in the header, without its text) |

The English file is hyph-utf8's American English file (once `ushyphmax.tex`): Gerard D.C. Kuiken's patterns added to
the patterns and the exception list of D. E. Knuth's `hyphen.tex`, the Plain TeX hyphenation tables, which it holds
unchanged (its lines 59 to 4507 and 5002 to 5018, as its comments say). Its header gives Kuiken's notice as its licence:
copying and distribution of the file, with or without modification, are permitted in any medium without royalty,
provided the copyright notice and the notice itself are preserved. `hyphen.tex`'s own notice, which the file does not
repeat, permits unlimited copying and redistribution of that file as long as it is not modified, and modifications
only in a file not named `hyphen.tex`. Both notices were judged permissive enough to ship the file as published, like
the others: it is shipped unchanged, under its own name, its header with it. The header asks for at least two letters
before a hyphen and three after it, as the typesetter does for every language (`HYPHEN_HEAD`, `HYPHEN_EDGE`), and
names a known fault of the patterns: "democrat" is broken de-mo-c-rat instead of dem-o-crat.

SHA256 of each file as committed:

| File | SHA256 |
|---|---|
| `hyph-en-us.tex` | `f4ffcd96c5cbc886bdad23f95dcae8edc3cd3620eae62f7946eceda97c4e68f8` |
| `hyph-de-1996.tex` | `374ad1ce3263f8a2791ec070ef9b516c532dae64456f3fb656e617e8ae53a9d3` |
| `hyph-fr.tex` | `526cad6fe8f52fcd3caa3fcaf667cb1740cfc14bca198680e00dc343a84594de` |
| `hyph-es.tex` | `6a2e5f39a991a23d1cd8a23dbd0f6fe96a9f07561a6695f4f3320f47030e236c` |
| `hyph-it.tex` | `6ce56ed6ed2ca7c0688838e366e6595e0429f984f4fc6e96ec045cebb1e76a47` |
| `hyph-pt.tex` | `c110a39e501db372d1d755e1c64464321a2efa7d8e9617f66001000389b941f2` |
| `hyph-pl.tex` | `83ddbbd21bc06a44bc4f4a4c49c38782e809cff5f026b764c044daa29e818843` |
| `hyph-nl.tex` | `d21499bfbee53e4d50e867ef92a41fd28b65725d7c91c980e4f8f02889bf6b2a` |

Not taken, as their licences are not clearly permissive: Russian (`hyph-ru.tex`, LPPL 1.2 only), Indonesian
(`hyph-id.tex`, GPL-2), Turkish (`hyph-tr.tex`, LPPL 1). For these, and Ukrainian, TASlation uses simple rules of its
own instead (`breaks.py`: Russian and Ukrainian by their vowels, the soft and hard signs and й staying with the letter
before them; Turkish and Indonesian by their syllables). Vietnamese is never hyphenated; a target language with neither
patterns nor a rule here keeps the typesetter's own rule. In English a word that fits nowhere, split as a last resort,
is split at one of its hyphenation points where one fits. The lists of words a line should not end on, per language,
are written for TASlation.

Thai has no spaces between its words. Where Windows has its ICU library (`icu.dll` in the system folder, part of
Windows 10 version 1703 and later), TASlation asks its line-break iterator, through ctypes, where Thai words end; nothing
of it is bundled or downloaded. On Linux it asks the system's ICU (`libicuuc.so`) the same way, and on macOS the
system's ICU through CoreFoundation's tokenizer. Without it, a rule of `breaks.py`'s own keeps a line from breaking
inside a syllable.

## Decisions left open for the project owner

* **Neural text detection.** Settled on 2026-11-03: the layout model above (Apache-2.0 by its tag), which keeps the
  whole project's licence. comic-text-detector (GPL-3.0) and YOLO (AGPL) stay unused.

## OpenMantra (development only, not shipped)

The evaluation dataset of Hinami, Ishiwatari, Yasuda and Matsui, "Towards Fully Automated Manga Translation" (AAAI
2021), published by Mantra Inc. under CC BY-NC 4.0. It is downloaded by `tools/fetch_openmantra.py` into the
developer's own folder for measurements (`docs/DEVELOPMENT.md`); the dataset is not in the repository or in a release.
The README's video (an attachment kept by GitHub, not a file of the repository) shows pages of one of its titles
(バルーンドリーム by Mitsuki Kuchitaka, 朽鷹みつき, as its title page credits it) while
TASlation translates them (the Japanese erased, an English translation set in its place, a Spanish one in one scene,
and a translation rewritten in the editing scenes: the pages are changed). The
video is under CC BY-NC 4.0 with that credit, not under TASlation's MIT licence.
The video the README links (a file attached to a release on GitHub, not in the repository or in a ZIP of it) shows
pages of the same title and of the dataset's other titles in the same way, with the credit on every frame that shows
one; it is under CC BY-NC 4.0 too.

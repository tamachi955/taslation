<#
.SYNOPSIS
Installs TASlation in this folder: its program files, the translation program
(llama.cpp's server), the OCR model and fonts, and (when you agree) Python and
the translation model: PLaMo 3 Translate 2B (PLaMo Community License, which
you are asked to agree to), or Qwen3.5 4B for Portuguese (Brazil) and Turkish.
TASlation cannot read pages without the OCR model, whose licence you are asked
to agree to first: it is for non-commercial use only (CC BY-NC-SA 4.0).

.DESCRIPTION
Unpack the ZIP of the repository (a git clone works the same) and double-click
install.cmd, which runs this script; no administrator rights are needed (but
for Microsoft's C++ runtime where it is missing: see below). From a
PowerShell window:

    powershell -ExecutionPolicy Bypass -File install.ps1

Every question comes first: the language you translate into (it decides the
translation model), the licences, then what to install. The downloads follow
without another question, so you can leave it running. What this script says,
its questions and its lines, is in this PC's display language where
installer-texts.json has it (Japanese for now; more can be added there), else
in English, and so are the lines of setup_models.py, which is given the same
texts. pip's and venv's own lines are not shown unless they fail (then in
full, under the line that says so); a large download shows its progress as
one line. The commands a dry run names, the paths, names and version numbers
stay as they are, and so does what other programs it runs print themselves
(winget, and the final check's lines on what is missing).

It can be run again at any time: what is already in place is checked and kept.
It writes into this folder (.venv, engine and models) and makes one Start-menu
shortcut, plus Python when you agree (installed by winget into your user
profile). Nothing is set for your user and nothing starts with Windows.
PyTorch's DLLs and the translation program's load Microsoft's C++ runtime, the
"Microsoft Visual C++ v14 Redistributable (x64)", from Windows (System32),
and neither brings it. Where one of its DLLs that they load is missing, or
older than they need (14.44, or the toolset that built the PyTorch installed
when that is newer), the run says so and asks once to install it with winget
(Microsoft.VCRedist.2015+.x64, about 19 MB) for the whole computer: Windows
asks for its permission, after the last question and before anything else is
installed. A no, Windows' permission not given, no winget or a failed install
stops the run with Microsoft's address of it, to install it by hand; when
Windows needs a restart to finish it, the run says so and stops, and the next
run goes on. Where it is there and new enough, nothing is said.

The translation program is llama.cpp's server (llama-server.exe, MIT licence),
from the release that engine-pin.json in this folder names: its Vulkan build
on a computer with a GPU of any maker (NVIDIA, AMD, Intel, ...), with
TASlation's build of its ggml-vulkan.dll, else its CPU build. Its files are checked
against the sizes and SHA-256 in engine-pin.json before anything is unpacked,
unpacked into a folder of their own and put in place as the folder engine only
when complete, without the other programs the release comes with (their
licence files stay beside it). TASlation starts it when it translates and stops
it when it ends; it listens only on this computer (127.0.0.1).
Your data folder (~/.taslation) is created later by TASlation itself; only a
language you choose other than the one offered is written into its ui.json
first, for the window to start with.

TASlation 1.x translated through Ollama. A run over such an installation moves
it over once, after the new translation program and model are in place:
  * TASlation's own translation models are removed from Ollama (ollama rm):
    PLaMo, and the models 1.x's record says it installed; your other models
    stay. When Ollama's server does not run, it is started for that in a hidden
    window and stopped again;
  * the variables 1.x set for your user (LLAMA_ARG_CACHE_RAM=0, and
    OLLAMA_KV_CACHE_TYPE=q8_0 on a small GPU) are cleared when they still have
    that value; a value you set yourself stays;
  * an Ollama that 1.x's install installed for TASlation (its file
    ".ollama-by-install" in this folder says so) is uninstalled with winget;
  * an Ollama that was there before is asked about once (default no: it stays;
    -Yes never answers it); after a no the file .ollama-kept-by-install says so
    and the question does not come again. An Ollama that stays starts with
    Windows again when 1.x's install had stopped that.
Ollama's model folder (~/.ollama) is never deleted by this script.
The move cannot be undone: a TASlation moved to 2.0.0 or later never goes back
to 1.x (update.cmd -Back refuses that). So before anything of it is changed,
the run says what the move removes and the downloads it needs, with their
sizes for this computer, and asks once. Enter is no, and only a person answers
it: -Yes and a run without a console count as no. (Update now in TASlation 1.x
runs 1.x's update.cmd in a window of its own, which asks the person there.)
When 1.x's update.cmd runs this script, it has copied this version's files
over its own already and kept its own in the folder .previous: a stop before
anything is changed, at this question or at another, puts them back and
deletes the files that update added, so that 1.x is as that update found it.
Once the move is made, those files of 1.x are deleted.

What it downloads, and from where:
  * Python 3.13 with winget, about 30 MB, only when no Python 3.11 or newer is
    found and after your Y (which also accepts the terms winget shows for it);
  * the Microsoft Visual C++ v14 Redistributable (x64) with winget, from
    Microsoft, about 19 MB, only when it is missing or too old and after your Y
    (which also accepts the terms winget shows for it);
  * Python packages from PyPI (pypi.org), and PyTorch from download.pytorch.org:
    on a computer with an NVIDIA GPU its GPU build (about 2.6 GB; about 2.0 GB
    for the newest GPUs), tried on the GPU once installed, with the CPU build
    instead when it does not run there; else its CPU build (about 0.13 GB), or
    after your yes its EXPERIMENTAL build for an Intel Arc GPU (about 1.5 GB,
    tried on that GPU the same way);
  * after your yes, AMD's EXPERIMENTAL build of PyTorch for an AMD GPU, a
    preview, from AMD's own server (repo.amd.com; about 2.1 GB at the most,
    tried on that GPU the same way), put in over the CPU build;
  * the translation program from llama.cpp's releases on GitHub
    (github.com/ggml-org/llama.cpp): the Vulkan build on a computer with a
    GPU of any maker, else the CPU build (the sizes are in engine-pin.json,
    and the disk step says them); with the Vulkan build, TASlation's build of
    its ggml-vulkan.dll from TASlation's releases on GitHub
    (github.com/tamachi955/taslation);
  * the three OCR models from Hugging Face, about 700 MB, once you have agreed
    to their licence, and the OFL fonts from the google/fonts repository on GitHub (by setup_models.py);
  * the layout and inpainting models from Hugging Face (about 170 and 200 MB),
    after your yes: Enter is yes on a computer with an NVIDIA GPU, which the
    GPU build runs on, and no on one without;
  * the translation model for the language you translate into (the first
    question; taslation.toml decides it when it names one), only after your Y,
    one file from Hugging Face, checked against its size and SHA-256 and kept in
    models\translators: PLaMo 3 Translate 2B (about 1.8 GB) once you have
    agreed to its licence, or for Portuguese (Brazil) and Turkish Qwen3.5 4B
    (about 2.7 GB). Only one of the two is installed; TASlation offers the
    other when you change the language.
TASlation itself never uses the network after this.

A no to what TASlation cannot work without (the OCR models' licence, PLaMo's,
installing Python, Microsoft's C++ runtime or the translation model when they
are missing) stops the run at once, before anything is installed. A
download that fails is tried again, three times in all, 15 seconds apart,
going on from where it broke where it can; one the server refused or no
longer has (HTTP 401, 403, 404, 410) is not, as trying again does not help.
A download that still fails stops the run. A stopped run makes no Start-menu
shortcut, keeps what is installed and downloaded so far for the next run,
and says so in its last lines (an earlier installation's shortcut stays only
while that installation starts).
The exit code: 0 when the run got to its end (its last line says whether
TASlation can translate yet); 1 when it stopped, a download that failed three
times among the reasons; 3 when it stopped at an answer (Windows' permission
for Microsoft's C++ runtime not given among them), with nothing installed; 5
when a server refused a download.

The NVIDIA GPU is what nvidia-smi, which comes with NVIDIA's driver, says of
it; a GPU of another maker is a display adapter Windows lists with its maker's
own driver (on the PCI bus, not a virtual machine's or a remote or virtual
display's adapter, not Windows' Basic Display Adapter). Nothing is fetched to
find them, and there is no question about them. A computer with an NVIDIA GPU
gets the Vulkan build as well (an engine of the CUDA build that an earlier
version installed is replaced, and its files are deleted, not kept for
update.cmd -Back). PyTorch's GPU build runs only on NVIDIA's
GPUs: on others the program files are its CPU build. A CUDA build of PyTorch
already installed is kept; a CPU build on a computer with an NVIDIA GPU is
replaced by the GPU build, except in the run after update.cmd, which keeps it
and says how to get the GPU build. On a computer without an NVIDIA GPU whose
display adapters include an Intel Arc GPU (with Intel's driver), one more
question offers PyTorch's build for Intel GPUs instead of the CPU build:
EXPERIMENTAL, not tested by the project on an Intel GPU, it needs a current
Intel graphics driver; Enter is no, and -Yes does not answer it. When it does
not run on the GPU after its install, the CPU build takes its place. Such a
build already installed is kept, by update.cmd too, which never asks this
question. The same goes for an AMD GPU on the installer's short list (Radeon
RX 9070, 9070 XT and 9060 XT; RX 7600 to 7900; Radeon 880M, 890M, 8050S and
8060S) with AMD's driver: one question offers AMD's build of PyTorch for it,
a preview from AMD's own server (repo.amd.com), EXPERIMENTAL, not tested by
the project on an AMD GPU, needing a current AMD graphics driver; Enter is
no, -Yes does not answer it, update.cmd never asks it and keeps such a build.
With an AMD GPU and an Intel Arc GPU both there, only one of the questions
comes: the Intel one beside an AMD processor's graphics, else the AMD one.
When the final check finds that the
translation program could not use the GPU, the run says so: TASlation then
translates on the processor, and a graphics driver too old for the build is
the usual cause (the GPU maker's).

Automated checks of the installation (a run with -Yes that nobody watches) are
the one case where a licence can be agreed to without its question: whoever
has read the licence and agrees to it sets its variable to its exact sentence
before the run, and setting it is that person's agreement:
  * TASLATION_AGREE_OCR_LICENCE = "I agree to CC BY-NC-SA 4.0", for the three
    OCR models' licence;
  * TASLATION_AGREE_PLAMO_LICENCE = "I agree to the PLaMo Community License",
    for PLaMo 3 Translate 2B's.
The sentence is compared exactly (without the quotes); any other value agrees
to nothing, and the run says so. The run prints which licence was agreed to
through which variable. A run without -Yes asks the person and ignores both.

.PARAMETER Yes
For unattended runs and checks; install.cmd asks instead. Takes the language
offered and answers Y to the questions for Python, Microsoft's C++ runtime
and the Qwen translation model (a Y there accepts winget's agreements for
Python and the runtime, as a person's does; Windows still asks for its own
permission for the runtime where it asks one).
It never answers the question about the layout and inpainting models, the one
about moving an installation of TASlation 1.x (a no, which stops the run: see
the description) nor the one about removing an Ollama that was there before,
and by itself never agrees
to the OCR models' licence nor to PLaMo's, which take a person: without either
the run stops, with nothing installed (exit code 3). For automated checks by
someone who has read and agrees to the licences, each one counts as agreed
when its variable holds its exact sentence (see the description); setting the
variable is that person's agreement. Too little disk space also stops it.

.PARAMETER DryRun
For checks: look at everything and print what would be done, with the details
a normal run leaves out; change nothing.
#>
[CmdletBinding()]
param(
    [switch]$Yes,
    [switch]$DryRun
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

# A folder or user name outside the ANSI code page: Python prints paths into our pipes in that code page unless told
# otherwise, and fails on them. UTF-8 on both ends of the pipe; the console's own setting comes back in Exit-Install.
$env:PYTHONUTF8 = '1'
$script:ConsoleEncoding = $null
try {
    $script:ConsoleEncoding = [Console]::OutputEncoding
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
} catch { $script:ConsoleEncoding = $null }

# ---------------------------------------------------------------- constants
$Root = $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$VenvPy = Join-Path $Venv 'Scripts\python.exe'
$VenvPyw = Join-Path $Venv 'Scripts\pythonw.exe'
$Icon = Join-Path $Root 'taslation\ui\assets\taslation.ico'
$ShortcutPath = Join-Path ([Environment]::GetFolderPath('Programs')) 'TASlation.lnk'
$MinPython = [version]'3.11'
$PythonPage = 'https://www.python.org/downloads/windows/'
# --source winget: without it a first run asks to agree to the Microsoft Store's terms, which neither install needs.
# The agreements: the Y to the question accepts what winget would ask about (the question says so), so that winget
# asks nothing in the middle of the downloads, when nobody may be watching. Not tried on a fresh PC.
$WingetAgreements = @('--accept-source-agreements', '--accept-package-agreements')
$PythonWingetArgs = @('install', '--id', 'Python.Python.3.13', '--exact', '--source', 'winget', '--scope', 'user') + $WingetAgreements
# The removal of an Ollama the migration from 1.x removes (an Ollama 1.x's install installed, or one the person says
# yes for): winget runs Ollama's own uninstaller. The source agreement only, so that a first run of winget asks
# nothing.
$OllamaUninstallArgs = @('uninstall', '--id', 'Ollama.Ollama', '--exact', '--accept-source-agreements')
# winget does not refresh this process's PATH, so the folder it installs into is looked at directly.
$PythonUserExe = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
# The C++ runtime of Microsoft's compilers, which Microsoft calls the "Microsoft Visual C++ v14 Redistributable (x64)"
# ("2015-2022" before Visual Studio 2026). PyTorch's DLLs take it from Windows - read in the import tables of torch\lib
# of torch 2.14.1: msvcp140.dll (c10.dll, torch_cpu.dll and others), vcruntime140.dll, vcruntime140_1.dll,
# vcruntime140_threads.dll (torch_cpu.dll) and msvcp140_atomic_wait.dll (torch_python.dll) -, and so does the
# translation program (msvcp140.dll and vcruntime140.dll in the DLLs of llama.cpp's builds for Windows): neither brings
# it, and python.org's Python brings vcruntime140.dll and vcruntime140_1.dll for itself alone. Without it `import
# torch` fails ("DLL load failed while importing _C: The specified module could not be found.", or "[WinError 126] ...
# c10.dll or one of its dependencies" where only some of the DLLs are there) and TASlation reads no page. Each DLL is
# looked for where Windows' loader takes it from for a 64-bit program, System32 (Get-VcRuntimeFolder), at a version not
# older than $VcRuntimeMin. Why 14.44: msvcp140_atomic_wait.dll came with 14.28 (Visual Studio 2019 16.8) and
# vcruntime140_threads.dll with 14.38 (2022 17.8), so an older runtime lacks a DLL; from 14.40 (2022 17.10) on, a
# program built with the newer toolset dereferences null in std::mutex where an older msvcp140.dll is loaded; and
# Microsoft's rule is that the runtime be at least as new as the newest toolset that built any part of a program
# (learn.microsoft.com, "Latest supported Visual C++ Redistributable downloads"): torch 2.14.1's own DLLs carry 14.42
# in their PE headers (the linker's version: Visual Studio 2022 17.12; read on 2026-12-17 in the cu126 wheel), the
# pinned translation program's ggml-cuda.dll 14.44 (2022 17.14; read the same day; the CUDA build, which 2.13.0 no
# longer installs: TASlation's ggml-vulkan.dll is linked on GitHub's windows-2025 runner, its linker's version is in
# BUILD-INFO.txt of its run), the newer of the two. A
# PyTorch in .venv linked by a newer toolset raises it to that toolset (Get-VcRuntimeNeed). The registry is not asked:
# what counts is the files the loader finds.
$VcRuntimeDlls = @('msvcp140.dll', 'msvcp140_atomic_wait.dll', 'vcruntime140.dll', 'vcruntime140_1.dll',
                   'vcruntime140_threads.dll')
$VcRuntimeMin = [version]'14.44'
# Microsoft's own package in winget's source, its newest x64 build (Microsoft.VCRedist.2015+.x64: no other id carries
# the v14 runtime, Visual Studio 2026's included; 14.52.37029.0 on 2026-12-17). Its manifest installs it for the whole
# computer with an installer that asks Windows for the rights itself (ElevationRequirement elevatesSelf), so Windows
# asks the person for permission (the question says so), and counts the installer's 3010 (a restart wanted) as
# success, so that winget then ends with 0 (Test-VcRuntimeRestart). The same agreements as Python's.
$VcRuntimeWingetArgs = @('install', '--id', 'Microsoft.VCRedist.2015+.x64', '--exact', '--source', 'winget') + $WingetAgreements
# Microsoft's own addresses of it, to install it by hand: the latest x64 package (aka.ms/vc14, Microsoft's permalink on
# that page), and the page
$VcRuntimeUrl = 'https://aka.ms/vc14/vc_redist.x64.exe'
$VcRuntimePage = 'https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist'
# what it takes, for the disk step: the package is 18.9 MB to download (14.52), and its files and Windows' copy of the
# package take about as much again (an estimate, rounded up)
$SizeVcRuntime = 0.1
# winget's exit codes (and the installer's, as such) that say: Windows wants a restart to finish or before the install
# (3010, 1641; winget's INSTALL_REBOOT_REQUIRED_TO_FINISH, _FOR_INSTALL and _INITIATED, 0x8A150109 to 0x8A15010B); the
# person cancelled, as Windows' question for the rights declined (winget's INSTALL_CANCELLED_BY_USER, 0x8A15010C, which
# it gives for the installer's 1602; 1602 and 1223 as such); or there was nothing to install (0; UPDATE_NOT_APPLICABLE,
# PACKAGE_ALREADY_INSTALLED, INSTALL_ALREADY_INSTALLED: 0x8A15002B, 0x8A150061, 0x8A15010D), which another attempt does
# not change where the files are still missing (Get-VcRuntimeState after winget)
$VcRuntimeRestartCodes = @(3010, 1641, -1978334967, -1978334966, -1978334965)
$VcRuntimeCancelCodes = @(-1978334964, 1602, 1223)
$VcRuntimeDoneCodes = @(0, -1978335189, -1978335135, -1978334963)
# The translation program (taslation/llama_server.py): llama.cpp's server, in this folder's engine folder, put there by
# setup_models.py --engine from the release engine-pin.json names (the one place that names it), with a stamp of the
# release and variant installed. While its files come and are unpacked they are in the .engine-* folders beside it.
$EnginePin = Join-Path $Root 'engine-pin.json'
$EngineDir = Join-Path $Root 'engine'
$EngineExe = 'llama-server.exe'
$EngineStamp = 'engine-installed.json'
$EngineWork = @('.engine-download', '.engine-new', '.engine-old')
# what a build takes on disk unpacked, as a multiple of its downloads, for a pin without its disk_bytes
# (setup_models.ENGINE_UNPACKED_FACTOR, Get-EngineDiskGB; an estimate)
$EngineUnpackedFactor = 3.0
# The display adapters that are no GPU for the translation program's Vulkan build by this look, by their PCI vendor:
# NVIDIA's (10DE: an NVIDIA GPU is found by nvidia-smi, Get-NvidiaGpu, and gets the Vulkan build through
# Select-EngineVariant; one nvidia-smi does not answer for has no working driver), and the adapters virtual machines make up - Microsoft's Hyper-V (1414), VMware (15AD), VirtualBox (80EE),
# QEMU's standard VGA (1234), Red Hat's QXL and virtio (1B36, 1AF4) and Parallels (1AB8). Every other PCI vendor counts
# (AMD 1002, Intel 8086 and any other), with its maker's own driver (Get-VulkanGpu).
$NotVulkanVendors = @('10DE', '1414', '15AD', '80EE', '1234', '1B36', '1AF4', '1AB8')
# the GPU makers by PCI vendor, as the installer names them (others by the driver's maker as Windows has it)
$GpuMakers = @{ '1002' = 'AMD'; '8086' = 'Intel' }
# Where an update keeps the translation program it replaces (update.cmd -Back puts it back): beside the program files
# update.ps1 keeps there, when it kept them.
$Previous = Join-Path $Root '.previous'
$PreviousFiles = Join-Path $Root '.previous\files'
$PreviousEngine = Join-Path $Root '.previous\engine'
$PreviousNote = Join-Path $Root '.previous\previous-version.txt'
# The first version that does not translate through Ollama. An installation of an earlier one that a run moves to it
# never goes back (update.ps1 -Back refuses that), so the move is a person's choice (the question in step 1), and the
# files of 1.x that its update kept in .previous are put back only at a stop before anything is changed (Restore-OneX).
$NoWayBackFrom = [version]'2.0.0'
# What no update copies over nor puts back, at the top of this folder (update.ps1's $KeptNames): a file that the note in
# .previous names there is none of the program files Restore-OneX deletes.
$UpdateKeptNames = @('taslation.toml', '.venv', 'models', 'engine', '.engine-download', '.engine-new', '.engine-old',
                     '.git', '.github', '.kv-cache-by-install', '.cache-ram-by-install', '.ollama-by-install',
                     '.ollama-autostart-by-install', '.ollama-kept-by-install', '.previous')
# Ollama, only for the migration from TASlation 1.x (which translated through it): its server's address, how long a
# server started for `ollama rm` is given to answer, and its model folder, whose manifests say which models it has
# while its server does not run (no server is started for a look): OLLAMA_MODELS as this window or the user has it,
# else Ollama's default.
$OllamaUrl = 'http://127.0.0.1:11434'
$OllamaStartWaitS = 30
$OllamaStore = $env:OLLAMA_MODELS
if (-not $OllamaStore) { $OllamaStore = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'User') }
if (-not $OllamaStore) { $OllamaStore = Join-Path $env:USERPROFILE '.ollama\models' }
# Where Windows starts programs at sign-in for this user: the Startup folder and the Run key (1.x's install removed
# Ollama's start with Windows after a person's yes; an Ollama that stays gets it back).
$StartupFolder = [Environment]::GetFolderPath('Startup')
$RunKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
# setup_models.py's exit code for a download the server refused or no longer has (translator_install.REFUSED):
# running install.cmd again does not help then, a newer TASlation that names the current file does
$RefusedCode = 5
# The exit code of a run stopped at a person's no (or nobody's yes) to what TASlation cannot work without, with
# nothing installed: setup_models.py's for a stop that left nothing behind (translator_install.CANCELLED).
$DeclinedCode = 3
# A download that fails is tried this many times in all, this many seconds apart (Invoke-Attempts), before the run
# stops; one the server refused ($RefusedCode) is not tried again.
$Attempts = 3
$RetryWaitS = 15
$TorchCpuIndex = 'https://download.pytorch.org/whl/cpu'
# The GPU builds of PyTorch, from the same index (NVIDIA's CUDA libraries come inside the wheel), by the compute
# capability a GPU reaches (nvidia-smi's compute_cap): cu126 runs on every NVIDIA GPU from Maxwell (5.0) to Hopper and
# Ada with a driver of the CUDA 12 generation (528.33 or newer: CUDA's minor version compatibility), and torch 2.14 is
# its last release; Blackwell (10.0 and up) has kernels only in the CUDA 12.8 and newer builds: cu130, whose driver
# must be of the 580 branch or newer (CUDA 13). Measured on the index for torch 2.14.1, Python 3.13 (the CPU build is
# 2.15.0): download and unpacked, cu126 2.60 / 4.19 GB, cu130 1.99 / 3.02 GB, CPU 0.13 / 0.48 GB.
$TorchCudaBuilds = @(
    [pscustomobject]@{ Index = 'https://download.pytorch.org/whl/cu126'; FromCompute = [version]'5.0'; MinDriver = '528.33';
                       DownloadGB = 2.6; UnpackedGB = 4.2 },
    [pscustomobject]@{ Index = 'https://download.pytorch.org/whl/cu130'; FromCompute = [version]'10.0'; MinDriver = '580.00';
                       DownloadGB = 2.0; UnpackedGB = 3.0 })
# PyTorch's build for Intel GPUs (its device "xpu"), from the same server: EXPERIMENTAL, offered only after a person's
# yes on a computer without an NVIDIA GPU and with an Intel Arc GPU (Get-IntelArcGpu); it needs a current Intel graphics
# driver, and the project could not test it on an Intel GPU. The index's torch for Python 3.13 is 2.15.0+xpu, its
# wheel 0.78 GB to download; the Intel runtime it brings beside it was not measured, nor its size unpacked (an
# estimate kept generous for the disk step).
$TorchXpuBuild = [pscustomobject]@{ Index = 'https://download.pytorch.org/whl/xpu'; DownloadGB = 1.5; UnpackedGB = 3.0 }
# AMD's build of PyTorch for its GPUs (ROCm: it presents an AMD GPU through torch's CUDA, device "cuda"), from AMD's own
# server: EXPERIMENTAL, offered only after a person's yes on a computer without an NVIDIA GPU and with an AMD GPU of
# $AmdRocmFamilies (Get-AmdRocmGpu); it needs a current AMD graphics driver (AMD names 26.2.2 or newer for its Windows
# release), and the project could not test it on an AMD GPU. Seen on AMD's server on 2026-12-07: one pip index a GPU
# family, IndexBase + the family + '/' (AMD's "ROCm 7.12.0 preview" page), each with torch 2.11.0+rocm7.13.0 for Python
# 3.10 to 3.13 (and an older 2.10.0) - AMD's PREVIEW stream: AMD's production release for Windows is torch 2.9.1 for
# Python 3.12 alone, which the program files' Python 3.13 cannot use. No version is pinned: pip takes the newest the
# index has for this Python. UnpackedGB is MEASURED on 2026-12-08 (this installer's own two pip runs in a fresh venv,
# for all four families: torch 2.11.0+rocm7.13.0, rocm 7.13.0, rocm-sdk-core and the family's rocm-sdk-libraries;
# rocm-sdk-devel is not pulled in): site-packages in all 5.19 GB for gfx120X-all, 5.09 gfx110X-all, 4.23 gfx1151,
# 4.22 gfx1150 (of it rocm-sdk-core 2.04 GB, the family's libraries 1.03-2.34, torch 0.68-1.04, about 0.11 the rest a
# CPU install has too); the largest is taken. DownloadGB is ADDED UP FROM THE INDEX'S FILES as it listed them on
# 2026-12-07 (pip's byte counts were not logged per family): torch's wheel 0.27-0.65 GB, rocm-sdk-core 0.72 GB, the
# family's libraries 0.52-0.69 GB, at the most about 2.1 GB.
$TorchRocmBuild = [pscustomobject]@{ IndexBase = 'https://repo.amd.com/rocm/whl/'; DownloadGB = 2.1; UnpackedGB = 5.2 }
# The AMD GPUs AMD's build is offered for: AMD's GPU family (its index's name) by the name Windows gives the display
# adapter (Win32_VideoController's Name: "AMD Radeon RX 9070 XT", "AMD Radeon(TM) 8060S Graphics"), the first family
# that matches. Made on 2026-12-07 from AMD's lists of the GPUs each family's index is for, and DELIBERATELY NARROW:
# only the names those lists give plainly. Not offered: the Radeon RX 6000 series and older, the integrated 700M-class
# GPUs (780M and the like), the laptop RX 7000 (M and S), Radeon PRO and any other name. It could not be checked
# against an AMD document that maps Windows' adapter names to the families. Discrete: a card, not the processor's
# graphics (Select-ExperimentalBuild weighs it against an Intel Arc GPU).
$AmdRocmFamilies = @(
    [pscustomobject]@{ Family = 'gfx120X-all'; Discrete = $true  # RX 9000
                       Pattern = '\bRadeon(\s*\(TM\))?\s+RX\s+(9070(\s+XT)?|9060\s+XT)$' },
    [pscustomobject]@{ Family = 'gfx110X-all'; Discrete = $true  # RX 7000, desktop
                       Pattern = '\bRadeon(\s*\(TM\))?\s+RX\s+(7600(\s+XT)?|7650\s+GRE|7700(\s+XT)?|7800\s+XT|7900\s+(GRE|XT|XTX))$' },
    [pscustomobject]@{ Family = 'gfx1151'; Discrete = $false  # Ryzen AI Max
                       Pattern = '\bRadeon(\s*\(TM\))?\s+(8050S|8060S)(\s+Graphics)?$' },
    [pscustomobject]@{ Family = 'gfx1150'; Discrete = $false  # Ryzen AI 300
                       Pattern = '\bRadeon(\s*\(TM\))?\s+(880M|890M)(\s+Graphics)?$' })
$TorchCpuDownloadGB = 0.13
$TorchCpuUnpackedGB = 0.48
# Run by update.ps1: an update keeps the program files' PyTorch as it is, a CPU build on a computer with an NVIDIA GPU
# too (install.cmd replaces that), so that an update never starts the GPU build's download unasked. update.ps1 says so
# in TASLATION_UPDATING; the update.cmd of the versions before it sets only TASLATION_UPDATE_PAUSE, and nothing else
# sets either.
$FromUpdate = [bool]($env:TASLATION_UPDATING -or $env:TASLATION_UPDATE_PAUSE)
# Sizes measured on the development machine, in GB (the translation program's come from engine-pin.json).
$SizePython = 0.2
$SizeVenvCpu = 1.3
$SizeModels = 1.2
$SizeQwen = 2.7
$SizePlamo = 1.8
# The translation models (taslation/translate/models.py, which pins each file: repository, revision, size, SHA-256;
# setup_models.py fetches and checks it): their ids (also the names TASlation 1.x gave them in Ollama, which the
# migration removes there), and where their files are kept, <models>\translators\<folder>\<file>; the folder alone is
# no model, the file is (Test-ModelFile). PLaMo for every language but these (spelt as QWEN_LANGUAGES spells them,
# lower case), which take Qwen ...
$PlamoName = 'taslation-plamo3-translate-2b'
$PlamoFolder = 'plamo-3-translate-2b'
$PlamoFile = 'plamo-3-translate-2b-Q4_K_M.gguf'
$QwenName = 'qwen3.5:4b'
$QwenFolder = 'qwen3.5-4b'
$QwenFile = 'Qwen3.5-4B-Q4_K_M.gguf'
$PlamoBytes = 1807203040
$QwenBytes = 2707513696
$TranslatorsDir = 'translators'
$QwenLanguages = @('brazilian portuguese', 'portuguese', 'portuguese (brazil)', 'portuguese (brazilian)', 'pt', 'pt-br', 'tr', 'turkish')
# ... and the ones PLaMo writes (its codes too); a language in neither list goes to Qwen, as in models.py.
$PlamoLanguages = @(
    'ar', 'arabic', 'armenian', 'az', 'azerbaijani', 'basque', 'be', 'belarusian', 'bengali', 'bg', 'bn',
    'bulgarian', 'burmese', 'ca', 'catalan', 'ceb', 'cebuano', 'chinese', 'chinese (simplified)',
    'chinese (traditional)', 'croatian', 'de', 'dutch', 'en', 'english', 'es', 'estonian', 'et', 'eu', 'fa', 'fr',
    'french', 'georgian', 'german', 'gu', 'gujarati', 'he', 'hebrew', 'hi', 'hindi', 'hr', 'hu', 'hungarian', 'hy',
    'id', 'indonesian', 'it', 'italian', 'ja', 'japanese', 'javanese', 'jv', 'ka', 'kazakh', 'khmer', 'kk', 'km',
    'ko', 'korean', 'latvian', 'lithuanian', 'lt', 'lv', 'malay', 'malayalam', 'marathi', 'ml', 'mr', 'ms', 'my',
    'ne', 'nepali', 'nl', 'pa', 'persian', 'pl', 'polish', 'punjabi', 'ru', 'russian', 'serbian', 'si',
    'simplified chinese', 'sinhala', 'sk', 'sl', 'slovak', 'slovenian', 'spanish', 'sr', 'sw', 'swahili', 'ta',
    'tagalog', 'tamil', 'te', 'telugu', 'th', 'thai', 'tl', 'traditional chinese', 'ur', 'urdu', 'uz', 'uzbek',
    'vi', 'vietnamese', 'zh-hans', 'zh-hant')
# The window's target languages (taslation/ui/constants.py LANGUAGES), offered by number in the first question.
$WindowLanguages = @('English', 'Spanish', 'Portuguese (Brazil)', 'French', 'German', 'Italian', 'Russian', 'Polish',
    'Dutch', 'Turkish', 'Indonesian', 'Vietnamese', 'Thai', 'Chinese (Simplified)', 'Chinese (Traditional)', 'Korean',
    'Arabic', 'Hebrew', 'Hindi', 'Bengali')
# The texts this script prints (its questions and its lines) in this PC's language: the English text, then its
# translation by TASlation's language code (T).
$TextsFile = Join-Path $Root 'installer-texts.json'
$script:Texts = $null
$script:TextLanguage = ''
$OcrLicenceUrl = 'https://creativecommons.org/licenses/by-nc-sa/4.0/'
$PlamoLicenceUrls = @('https://plamo.preferredai.jp/info/plamo-community-license-en',
                      'https://plamo.preferredai.jp/info/plamo-community-license-ja')
# For automated checks only (with -Yes; Get-LicenceConsent): a licence agreed to beforehand by whoever sets its variable
# to this exact sentence. A person running install.cmd is asked instead.
$OcrConsentVar = 'TASLATION_AGREE_OCR_LICENCE'
$OcrConsentText = 'I agree to CC BY-NC-SA 4.0'
$PlamoConsentVar = 'TASLATION_AGREE_PLAMO_LICENCE'
$PlamoConsentText = 'I agree to the PLaMo Community License'
$Interactive = (-not [Console]::IsInputRedirected) -and [Environment]::UserInteractive
# The longest file in .venv has 154 characters (a licence file in torch 2.15.0's CPU build; 151 in 2.14.1's GPU
# builds), and without long paths enabled Windows opens no path of 260 characters or more. Four are kept spare, as
# the licence folders of a later torch may be deeper.
$MaxRootLength = 100
# What TASlation 1.x's install did for Ollama, which the migration to the translation program undoes (Invoke-Migration):
# it set OLLAMA_KV_CACHE_TYPE (.kv-cache-by-install) and LLAMA_ARG_CACHE_RAM (.cache-ram-by-install) for the user,
# installed Ollama itself (.ollama-by-install), or removed the start with Windows of an Ollama that was there before
# after the person's yes (.ollama-autostart-by-install, lines "shortcut<TAB>path" and "run<TAB>name<TAB>command",
# which the migration puts back while that Ollama stays). update.ps1 keeps them, so that the run after an update
# finds them.
$KvMarker = Join-Path $Root '.kv-cache-by-install'
$CacheRamMarker = Join-Path $Root '.cache-ram-by-install'
$OllamaMarker = Join-Path $Root '.ollama-by-install'
$AutostartMarker = Join-Path $Root '.ollama-autostart-by-install'
# The values 1.x set them to: a variable that has another value now is the person's and stays.
$KvCacheValue = 'q8_0'
$CacheRamValue = '0'
# The person's no to removing an Ollama that was there before 1.x's install: the question is not asked again (the
# file says when). update.ps1 keeps it; uninstall.ps1 deletes it with the folder's other files.
$KeptMarker = Join-Path $Root '.ollama-kept-by-install'
# The record of the servers TASlation started (taslation/llama_server.py RECORD_FILE, in the data folder): a server
# left over from a run that ended badly holds files of the engine folder, which an update cannot replace then.
$EngineRecord = 'engine-started.json'
$StepCount = 7
$script:StepNo = 0
$script:Warnings = New-Object System.Collections.Generic.List[string]
$script:LastCommand = $null
# pip's and venv's own lines, kept and not shown (Invoke-Quiet): the last run's, for Write-QuietOut when it failed;
# whether pip shows its progress as lines this script reads ($null: not asked yet); the files whose progress is shown
# (pip's downloads of at least so many bytes), in a pipe a line every so many percent
$script:Quiet = $null
$script:PipRaw = $null
$PipProgressBytes = 10e6
$PipProgressStep = 10
$script:OwnServer = $null  # the ollama serve the migration started for `ollama rm` (Start-OwnOllama), until it stops
$script:OwnServerHeld = $null  # that process held from its start, with its start (Open-HeldProcess), until it stops
# Whether this folder was installed before this run (its Start-menu shortcut is there): what a stop says of it
$script:WasInstalled = $false
# The update from TASlation 1.x whose install this run is (Get-OneXUpdate: that update's note in .previous), and whether
# the run has begun to change things (step 3): until then a stop puts the files of 1.x back (Restore-OneX).
$script:OneX = $null
$script:Changing = $false

# ---------------------------------------------------------------- helpers
function Write-Step([string]$Text) {
    $script:StepNo++
    Write-Host ''
    Write-Host ('[{0}/{1}] {2}' -f $script:StepNo, $StepCount, $Text) -ForegroundColor Cyan
}
# The output helpers: *Text* comes through T already (the caller's), and their own words go through T too.
function Write-Ok([string]$Text) { Write-Host "  $(T 'ok'): $Text" -ForegroundColor Green }
function Write-Info([string]$Text) { Write-Host "  $Text" }
function Write-Warn([string]$Text) {
    $script:Warnings.Add($Text)
    Write-Host "  $(T 'warning'): $Text" -ForegroundColor Yellow
}
function Write-Plan([string]$Text) { Write-Host "  $(T 'dry run, would'): $Text" -ForegroundColor DarkYellow }
# A command as a real run would run it, after Write-Plan's words: the command itself is shown as it is, never
# translated (the tests let its argument through).
function Write-PlanCommand([string]$Command) { Write-Plan $Command }
# A text in this PC's language (Read-InstallerTexts), else as it is: every line a person reads goes through it, the
# questions and everything else this script says (not the commands, paths, names and version numbers in them, nor what
# a program it runs prints itself). Always called in parentheses, with the English text itself: the tests check
# installer-texts.json against these calls.
function T([string]$Text) {
    try {
        $value = $script:Texts.PSObject.Properties[$Text].Value.PSObject.Properties[$script:TextLanguage].Value
        if ($value) { return [string]$value }
    } catch { }
    return $Text
}
# What a reader need not see; a dry run shows it. A failure shows the command that failed (Stop-Install).
function Write-Detail([string]$Text) { if ($DryRun) { Write-Host "  $(T 'detail'): $Text" -ForegroundColor DarkGray } }
function Exit-Install([int]$Code) {
    Stop-OwnOllama  # a stop in the middle of the migration leaves no Ollama server of the run's own running
    if ($script:ConsoleEncoding) { try { [Console]::OutputEncoding = $script:ConsoleEncoding } catch { } }
    Pop-Location
    exit $Code
}

# ---------------------------------------------------------------- stops
# A run that does not get to its end never looks finished: it makes no Start-menu shortcut, its last lines say that
# TASlation is not installed yet (or that this run over an earlier installation did not finish), what stopped it, that
# what is installed and downloaded so far is kept for the next run, and where the details are; its exit code is not 0.

# Whether TASlation as it is in this folder starts: the program and the window's modules import, as the Start-menu
# shortcut would have them, without opening a window.
function Test-TaslationStarts {
    if (-not (Test-Path -LiteralPath $VenvPy)) { return $false }
    return ((Invoke-Captured $VenvPy @('-c', 'import torch, taslation.cli, taslation.ui.app')).Code -eq 0)
}

# A stopped run over an earlier installation of this folder: its Start-menu shortcut stays while TASlation starts as it
# is now (update.cmd has copied the new files over the old ones by then), else it is removed, so that the Start menu
# offers nothing that cannot start; the run that gets to its end makes it again. Nothing for a shortcut to elsewhere.
function Write-ShortcutState {
    if ($DryRun -or -not $script:WasInstalled -or (Get-ShortcutTarget) -ine $VenvPyw) { return }
    if (Test-TaslationStarts) {
        Write-Host (T 'TASlation starts from the Start menu as it is now, without what this run did not install.')
        return
    }
    try {
        Remove-Item -LiteralPath $ShortcutPath -Force -ErrorAction Stop
        Write-Host (T 'TASlation does not start as it is now, so its Start-menu shortcut is removed: the installation makes it again when it gets to its end.')
    } catch {
        Write-Detail ((T 'the shortcut was not removed: {0}') -f $_.Exception.Message)
        Write-Host (T 'TASlation does not start as it is now: do not start it from the Start menu before the installation gets to its end.')
    }
}

# The end of a stopped run, after why it stopped. *Again*: how the next run goes on (or asks again). In the install of
# an update from 1.x that has changed nothing yet, the files of 1.x are put back instead (Restore-OneX), which says so.
function Write-StopEnd([string]$Again) {
    Write-Host ''
    if ($script:WasInstalled -or $FromUpdate) {
        Write-Host (T 'Installation stopped before it was finished.') -ForegroundColor Yellow
    } else {
        Write-Host (T 'Installation stopped: TASlation is not installed yet.') -ForegroundColor Yellow
    }
    if (-not (Restore-OneX)) {
        if ($FromUpdate) { Write-Host (Get-UpdateNotFinished) }
        Write-ShortcutState
        Write-Host $Again
    }
    Write-Host (T 'The details are in docs\INSTALL.md, under "If the installation stops".')
}

# What a stopped run in an update says of it: the old version's files are in .previous when update.ps1 kept them there
# (its last lines then say how to go back: update.cmd -Back; not to 1.x, whose files stay there only until the move
# from it is made), else they are not kept (the update.ps1 of 0.8.1 and earlier keeps none).
function Get-UpdateNotFinished {
    if ($script:OneX) {
        return ((T 'The update is not finished: the new version''s files are already copied over those of TASlation {0}, which update.cmd -Back does not put back (2.0.0 and later never go back to 1.x).') -f $script:OneX.Version)
    }
    if (Test-Path -LiteralPath (Join-Path $Root '.previous\previous-version.txt')) {
        return (T 'The update is not finished: the new version''s files are already copied over the old version''s, which are kept in the folder .previous.')
    }
    return (T 'The update is not finished: the new version''s files are already copied over the old version''s, which are not kept.')
}

# What the next run of a stopped one does: it keeps what is there and goes on (update.cmd again after an update).
function Get-GoOnText {
    if ($FromUpdate) { return (T 'Everything installed and downloaded so far is kept: run update.cmd again with the same ZIP, and it goes on from there.') }
    return (T 'Everything installed and downloaded so far is kept: run install.cmd again, and it goes on from there.')
}

# A stop for a reason the run can say (*Text*, which says what to do too when the person must do something first);
# with *Quiet* (Invoke-Quiet's record of the pip or venv that failed) what that printed follows the last command.
function Stop-Install([string]$Text, $Quiet = $null) {
    Write-Host "  $(T 'error'): $Text" -ForegroundColor Red
    if ($script:LastCommand) { Write-Host "  $(T 'last command'): $($script:LastCommand)" }
    Write-QuietOut $Quiet
    Write-StopEnd (Get-GoOnText)
    Exit-Install 1
}

# A stop at a download the server refused or no longer has (*What*, as New-Failure has it): trying again does not
# help, a newer TASlation names the current file.
function Stop-Refused([string]$What) {
    Write-Host ("  $(T 'error'): " + ((T '{0}: the publisher''s server refused the download or no longer has the file. Running install.cmd again will not help: update TASlation (download its newest copy and run update.cmd), or see the project''s issues page.') -f $What)) -ForegroundColor Red
    if ($script:LastCommand) { Write-Host "  $(T 'last command'): $($script:LastCommand)" }
    Write-StopEnd (T 'Everything installed and downloaded so far is kept: the installation that update.cmd runs goes on from there.')
    Exit-Install $RefusedCode
}

# A stop at a person's no (or nobody's yes) to what TASlation cannot work without, before anything was installed:
# *Why* says what was declined, *Again* that nothing was installed and that a next run asks again. In the install of an
# update from 1.x the files of 1.x are put back (Restore-OneX), which says so and how to update later.
function Stop-Declined([string]$Why, [string]$Again) {
    Write-Host ''
    Write-Host $Why -ForegroundColor Yellow
    if (-not (Restore-OneX)) {
        if ($FromUpdate) {
            Write-Host (Get-UpdateNotFinished)
            Write-ShortcutState
            Write-Host (T 'To finish it, run update.cmd again with the same ZIP: it asks again.')
        } else {
            Write-Host $Again
        }
    }
    Exit-Install $DeclinedCode
}

# One failed attempt of a download step: What it was (lower case, for the end of a sentence), Advice (what to do when
# it still fails), whether the server Refused it (no attempt more then), and for pip what it printed (Quiet:
# Invoke-Quiet's record, shown under the line that says the attempt failed).
function New-Failure([string]$What, [string]$Advice = '', [switch]$Refused, $Quiet = $null) {
    if (-not $Advice) { $Advice = (T 'Check the network and the disk space.') }
    return [pscustomobject]@{ What = $What; Advice = $Advice; Refused = [bool]$Refused; Quiet = $Quiet }
}

function Wait-BeforeRetry([int]$Seconds) { Start-Sleep -Seconds $Seconds }

# A download step (*Step*, called with the attempt's number; it returns $null when it worked, else New-Failure) tried
# up to $Attempts times, $RetryWaitS seconds apart, each failed attempt said with what failed and the wait (and under it
# what pip printed, Write-QuietOut); what is downloaded stays for the next attempt, which goes on from there where the
# download can. A refusal is not tried again: it stops the run at once (Stop-Refused), as does the last failure
# (Stop-Install, with what pip printed in it), so this returns only when the step worked.
function Invoke-Attempts([scriptblock]$Step) {
    for ($attemptNo = 1; ; $attemptNo++) {
        $script:LastCommand = $null  # the stop's "last command" is this attempt's, when it ran one
        $failure = & $Step $attemptNo
        if ($null -eq $failure) { return }
        if ($failure.Refused) { Stop-Refused $failure.What }
        if ($attemptNo -ge $Attempts) { Stop-Install ((T '{0}; tried {1} times. {2}') -f $failure.What, $Attempts, $failure.Advice) $failure.Quiet }
        Write-Host ('  ' + ((T 'Attempt {0} of {1}: {2}. Trying again in {3} seconds.') -f $attemptNo, $Attempts, $failure.What, $RetryWaitS)) -ForegroundColor Yellow
        Write-QuietOut $failure.Quiet
        Wait-BeforeRetry $RetryWaitS
    }
}

# Asks a yes/no question (*Question* comes through T already); -Yes, a dry run and a run without a console answer it
# without a prompt. With -DefaultYes a plain Enter means yes and a dry run counts a yes; without a console it is still
# no: nobody agreed. With -PersonOnly only a person answers it: -Yes answers no. The answers (y, n), the hint ([y/N],
# [Y/n]) and -Yes stay as they are in every language (update.ps1's texts: one translation serves both).
function Confirm-Choice([string]$Question, [bool]$DefaultYes = $false, [switch]$PersonOnly) {
    $hint = '[y/N]'
    $counted = 'n'
    if ($DefaultYes) { $hint = '[Y/n]'; $counted = 'y' }
    if ($Yes -and $PersonOnly) {
        Write-Info ((T '{0} {1} n (-Yes does not answer this: only a person does)') -f $Question, $hint)
        return $false
    }
    if ($Yes) { Write-Info ((T '{0} {1} y (-Yes)') -f $Question, $hint); return $true }
    if ($DryRun) {
        Write-Info ((T '{0} {1} (dry run: would ask; counted as {2})') -f $Question, $hint, $counted)
        return $DefaultYes
    }
    if (-not $Interactive) { Write-Info ((T '{0} {1} n (no console to ask)') -f $Question, $hint); return $false }
    $answer = Read-Host "  $Question $hint"
    # also what a Japanese input method gives: full-width y and yes, hai
    $words = 'y|yes|\uFF59|\uFF59\uFF45\uFF53|\u306F\u3044'
    if ($DefaultYes) { return ($answer -match "^\s*($words)?\s*$") }
    return ($answer -match "^\s*($words)\s*$")
}

# A licence agreed to for an automated check, which -Yes alone never does: 'agreed' when this is a -Yes run and the
# variable *Name* holds exactly *Sentence* (whoever set it read the licence and agrees: the help says so), 'wrong' when
# it holds anything else, which agrees to nothing, 'unset' when it is not set or the run is not a -Yes run (a person
# is asked then, whatever the variable says).
function Get-LicenceConsent([string]$Name, [string]$Sentence) {
    if (-not $Yes) { return 'unset' }
    $value = [Environment]::GetEnvironmentVariable($Name)
    if ($null -eq $value) { return 'unset' }
    if ([string]::Equals($value, $Sentence, [StringComparison]::Ordinal)) { return 'agreed' }
    return 'wrong'
}

# What a -Yes run says of a licence's question (*Question*) when its variable *Name* is set (*Consent*, from
# Get-LicenceConsent: 'agreed' or 'wrong'): the answer that counts, and for an agreement which licence it was and
# through whom, with the licence's name (*Licence*) and address (*Urls*) as the question's text gives them (the
# question and the licence's name come through T already; the variable's name and the hint stay as they are).
function Write-LicenceConsent([string]$Question, [string]$Consent, [string]$Name, [string]$Licence, [string[]]$Urls) {
    if ($DryRun -and $Consent -eq 'agreed') {
        Write-Info ((T '{0} [y/N] (dry run: {1} holds the sentence that agrees, so a real run counts it as y)') -f $Question, $Name)
    } elseif ($DryRun) {
        Write-Info ((T '{0} [y/N] (dry run: {1} is set, but not to the sentence that agrees, so a real run counts it as n; counted as y)') -f $Question, $Name)
    } elseif ($Consent -eq 'agreed') {
        Write-Info ((T '{0} [y/N] y ({1})') -f $Question, $Name)
        Write-Info ((T '{0} ({1}) is agreed to through {2}, by whoever set that variable.') -f $Licence, ($Urls -join ', '), $Name)
    } else {
        Write-Info ((T '{0} [y/N] n ({1} is set, but not to the sentence in install.ps1''s help that agrees: not agreed)') -f $Question, $Name)
    }
}

# Runs a program and returns its exit code and output lines (stderr included) without stopping on stderr.
function Invoke-Captured([string]$Exe, [string[]]$Arguments) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $Exe @Arguments 2>&1 | ForEach-Object { "$_" }
        $code = $LASTEXITCODE
    } catch {
        $out = @("$_")
        $code = -1
    } finally {
        $ErrorActionPreference = $old
    }
    if ($null -eq $code) { $code = 0 }
    return [pscustomobject]@{ Code = $code; Out = @($out) }
}

# One command line: Start-Process joins its arguments with spaces and quotes nothing.
function Join-Arguments([string[]]$Arguments) {
    $quoted = foreach ($a in $Arguments) {
        if ($a -and $a -notmatch '[\s"]') { $a }
        else { '"' + (($a -replace '(\\*)"', '$1$1\"') -replace '(\\+)$', '$1$1') + '"' }
    }
    return ($quoted -join ' ')
}

# Runs a program straight on the console, so that a prompt or a progress bar is seen as it comes. Returns the exit code.
# Start-Process -Wait would not do: Windows PowerShell 5.1 then waits for every descendant too, and Ollama's installer
# leaves the tray app running. Nor Start-Process -PassThru: its process object has no handle in Windows PowerShell 5.1,
# and a program that ended before the handle was taken leaves ExitCode empty (Start-HeldProcess).
function Invoke-Console([string]$Exe, [string[]]$Arguments) {
    $script:LastCommand = (Split-Path $Exe -Leaf) + ' ' + ($Arguments -join ' ')
    try {
        # a name on the PATH may be a .cmd, which the process start does not look for
        $found = @(Get-Command -Name $Exe -CommandType Application -ErrorAction SilentlyContinue)
        if ($found.Count -gt 0) { $Exe = $found[0].Source }
        $p = Start-HeldProcess $Exe (Join-Arguments $Arguments) -Console
        try {
            $p.WaitForExit()
            return $p.ExitCode
        } finally {
            $p.Dispose()
        }
    } catch {
        Write-Info ((T 'could not run {0}: {1}') -f $Exe, (Get-InnermostMessage $_))
        return -1
    }
}

# *Exe* started with the command line *Arguments* (one string, as Start-Process -ArgumentList passed it on) in *Folder*
# (else the current folder, as Start-Process takes it): -Console on this console, which it shares as with
# Start-Process -NoNewWindow (its output where this script's goes, Ctrl+C to both), else as Windows starts a program
# (ShellExecute, as Start-Process without -NoNewWindow; -Hidden: in a hidden window), with this process's environment
# either way. The process object holds its handle from the start, so that its exit code is there whenever it has ended:
# Windows PowerShell 5.1's Start-Process -PassThru gives an object without the handle, whose ExitCode stays empty when
# the program ended before the handle was taken (a test's stand-in that ended at once did, now and then).
# (update.ps1 has the same function.)
function Start-HeldProcess([string]$Exe, [string]$Arguments, [string]$Folder, [switch]$Console, [switch]$Hidden) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $Exe
    # (Windows PowerShell 5.1's Start-Process ended the command line with a blank after the arguments; PowerShell 7's
    # does not: the program gets the same command line as before, to the byte)
    if ($Arguments -and $PSVersionTable.PSEdition -ne 'Core') { $Arguments += ' ' }
    $psi.Arguments = $Arguments
    if (-not $Folder) { $Folder = (Get-Location -PSProvider FileSystem).ProviderPath }
    $psi.WorkingDirectory = $Folder
    $psi.UseShellExecute = -not $Console
    if ($Hidden) { $psi.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Hidden }
    return [System.Diagnostics.Process]::Start($psi)
}

# What went wrong, as the innermost exception of *Failure* (an error record) says it: Windows' own words, without
# PowerShell's 'Exception calling "Start" ...' around them.
function Get-InnermostMessage($Failure) {
    $e = $Failure.Exception
    while ($null -ne $e.InnerException) { $e = $e.InnerException }
    return $e.Message
}

# ---- pip and venv, quietly
# pip and `python -m venv` print lines of their own, in English and many of them (what they download, what is already
# there, what they build): a run shows none of them and says its own one line instead. Invoke-Quiet keeps their lines
# in memory ($script:Quiet, the last run's) and, when the program fails, Write-QuietOut prints them whole under the line
# that says so (an attempt's line, or the stop's error and last command): nothing is lost for a report. A download that
# takes long is still seen to go on: with -Progress, pip's own progress (its --progress-bar raw, "Progress <bytes> of
# <bytes>" lines, asked for through the variable PIP_PROGRESS_BAR so that pip's command line stays as it is) becomes
# this script's line of the file's name, percent and MB for each file of at least $PipProgressBytes, written over in
# place in a console (a line every $PipProgressStep percent in a pipe, as setup_models.py does) and taken off again when
# pip ends. A pip without that option (before 24.1; Test-PipRawProgress) is not asked for it: one line before the step
# says that it takes a while instead (Write-PipWait).

# Whether the virtual environment's pip has --progress-bar raw (pip 24.1 and later), asked once.
function Test-PipRawProgress {
    if ($null -eq $script:PipRaw) {
        $script:PipRaw = $false
        $r = Invoke-Captured $VenvPy @('-m', 'pip', '--version')
        $first = "$(@($r.Out) | Select-Object -First 1)"
        if ($r.Code -eq 0 -and $first -match '^pip (\d+)\.(\d+)') {
            $script:PipRaw = ([int]$Matches[1] -gt 24) -or ([int]$Matches[1] -eq 24 -and [int]$Matches[2] -ge 1)
        }
    }
    return $script:PipRaw
}

# Before a step pip downloads for: one line that it takes a while, when pip shows no progress (Test-PipRawProgress).
function Write-PipWait {
    if (-not (Test-PipRawProgress)) { Write-Info (T 'This takes a while: nothing more is shown until it is done.') }
}

# The distribution a "Downloading <file or address> (<size>)" line of pip names: torch, numpy, opencv_python.
function Get-PipFileName([string]$Named) {
    $leaf = ($Named -split '[/\\]')[-1]
    $leaf = ($leaf -split '[?#]')[0]
    try { $leaf = [Uri]::UnescapeDataString($leaf) } catch { }
    $name = ($leaf -split '-')[0]
    if ($name.Length -gt 24) { $name = $name.Substring(0, 24) }
    return $name
}

# One "Progress <bytes> of <bytes>" line of pip (Invoke-Quiet, *Shown*: what is on the screen): the file's progress
# when it is at least $PipProgressBytes, written over in place in a console, else a line every $PipProgressStep percent.
function Write-PipProgress($Shown, [double]$Done, [double]$Total) {
    if ($Total -lt $PipProgressBytes) { return }
    $percent = [int][Math]::Floor([Math]::Min(100, $Done * 100 / $Total))
    $over = -not [Console]::IsOutputRedirected
    $step = $percent
    if (-not $over) { $step = [int][Math]::Floor($percent / $PipProgressStep) }
    $key = '{0}|{1}|{2}' -f $Shown.Name, $Total, $step
    if ($key -eq $Shown.Key) { return }
    $Shown.Key = $key
    $text = '  '
    if ($Shown.Name) { $text += $Shown.Name + '  ' }
    $text += ('{0,3} %  ' -f $percent) + ((T '({0:N1} of {1:N1} MB)') -f ($Done / 1e6), ($Total / 1e6))
    if (-not $over) { Write-Host $text; return }
    if ($text.Length -gt $Shown.Width) { $Shown.Width = $text.Length }
    Write-Host -NoNewline ("`r" + $text.PadRight($Shown.Width))
    $Shown.Over = $true
}

# The progress line written over in place, taken off again (Invoke-Quiet's end).
function Clear-PipProgress($Shown) {
    if (-not $Shown.Over) { return }
    Write-Host -NoNewline ("`r" + (' ' * $Shown.Width) + "`r")
    $Shown.Over = $false
}

# Runs pip or `python -m venv` (*Exe* and *Arguments*, as Invoke-Console takes them) without showing what it prints:
# its lines are kept in $script:Quiet (Name: the module run, pip or venv; Lines) for Write-QuietOut. With -Progress,
# pip's progress is shown as this script's line (see above). Returns the exit code.
function Invoke-Quiet([string]$Exe, [string[]]$Arguments, [switch]$Progress) {
    $script:LastCommand = (Split-Path $Exe -Leaf) + ' ' + ($Arguments -join ' ')
    $name = 'python'
    $at = [Array]::IndexOf($Arguments, '-m')
    if ($at -ge 0 -and $at + 1 -lt $Arguments.Count) { $name = $Arguments[$at + 1] }
    $kept = New-Object System.Collections.Generic.List[string]
    $shown = @{ Name = ''; Key = ''; Width = 0; Over = $false }
    $raw = $Progress -and (Test-PipRawProgress)
    $oldBar = $env:PIP_PROGRESS_BAR
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $code = -1
    try {
        if ($raw) { $env:PIP_PROGRESS_BAR = 'raw' }
        $null = & $Exe @Arguments 2>&1 | ForEach-Object {
            $line = "$_"
            if ($raw -and $line -match '^Progress (\d+) of (\d+)\s*$') {
                Write-PipProgress $shown ([double]$Matches[1]) ([double]$Matches[2])
            } else {
                if ($line -match '^\s*Downloading (\S+)') { $shown.Name = Get-PipFileName $Matches[1] }
                $kept.Add($line)
            }
        }
        $code = $LASTEXITCODE
    } catch {
        $kept.Add("$_")
        $code = -1
    } finally {
        $ErrorActionPreference = $old
        if ($raw) { $env:PIP_PROGRESS_BAR = $oldBar }
        Clear-PipProgress $shown
    }
    if ($null -eq $code) { $code = 0 }
    $script:Quiet = [pscustomobject]@{ Name = $name; Lines = $kept.ToArray() }
    return $code
}

# What a run of Invoke-Quiet printed (*Quiet*: its $script:Quiet), whole, under the line that says it failed, its lines
# indented; nothing when it printed nothing.
function Write-QuietOut($Quiet) {
    if ($null -eq $Quiet -or @($Quiet.Lines).Count -eq 0) { return }
    Write-Host ('  ' + ((T 'What {0} printed:') -f $Quiet.Name))
    foreach ($line in @($Quiet.Lines)) { Write-Host "    $line" }
}

function Get-PythonInfo([string[]]$Command) {
    $exe = $Command[0]
    $rest = @($Command | Select-Object -Skip 1)
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { return $null }
    $r = Invoke-Captured $exe ($rest + @('-c', "import sys; print('%d.%d.%d' % sys.version_info[:3]); print(sys.executable)"))
    if ($r.Code -ne 0 -or $r.Out.Count -lt 2) { return $null }
    try { $v = [version]$r.Out[0].Trim() } catch { return $null }
    return [pscustomobject]@{ Command = $Command; Version = $v; Exe = $r.Out[1].Trim() }
}

# The first Python new enough among `py -3`, `python` and the folder winget installs into; $null when there is none.
function Find-BasePython {
    foreach ($candidate in @(@('py', '-3'), @('python'), @($PythonUserExe))) {
        $info = Get-PythonInfo $candidate
        if ($null -eq $info) { continue }
        if ($info.Version -lt $MinPython) {
            Write-Info ((T 'found Python {0}, too old') -f $info.Version)
            continue
        }
        return $info
    }
    return $null
}

function Get-TomlValue([string]$Key) {
    $toml = Join-Path $Root 'taslation.toml'
    if (-not (Test-Path -LiteralPath $toml)) { return $null }
    foreach ($line in Get-Content -LiteralPath $toml -Encoding UTF8) {
        if ($line -match ('^\s*' + $Key + '\s*=\s*["'']([^"'']+)["'']')) { return $Matches[1] }
    }
    return $null
}

function Get-StateDir {
    foreach ($name in @('TASLATION_STATE_DIR', 'SELFTRANS_STATE_DIR')) {
        $v = [Environment]::GetEnvironmentVariable($name)
        if ($v) { return $v }
    }
    $configured = Get-TomlValue 'state_dir'
    if ($configured) { return $configured }
    return (Join-Path $env:USERPROFILE '.taslation')
}

# ---- This PC's display language: the same lines in install.ps1, update.ps1 and uninstall.ps1 (the tests compare them).
# Windows' display language for this user, as 'ja-JP', read from Windows and not from this PowerShell: Windows
# PowerShell 5.1, which install.cmd, update.cmd and uninstall.cmd start, may run in English on a Windows shown in
# another language (seen on a Japanese Windows 11 with a UTF-8 console: Get-UICulture, .NET's CurrentUICulture and
# even GetUserPreferredUILanguages said en-US in it, where PowerShell 7 said ja-JP). The first of these that names a
# language decides:
#   1. kernel32's GetUserDefaultUILanguage, the display language Windows uses for this user (Get-NativeUiLanguage);
#   2. the display language the user chose: PreferredUILanguages in HKCU\Control Panel\Desktop;
#   3. Windows' own: MachinePreferredUILanguages in HKCU\Control Panel\Desktop\MuiCached;
#   4. the first of the user's languages: Languages in HKCU\Control Panel\International\User Profile, the list
#      Get-WinUserLanguageList shows (read here without loading that cmdlet's module);
#   5. this PowerShell's own culture.
# No program is started for it (no Add-Type, whose compiler is a program of its own) and nothing is written.

# GetUserDefaultUILanguage through a P/Invoke defined in memory (Reflection.Emit, alike in Windows PowerShell 5.1 and
# PowerShell 7): its language id as a name, '' for none or for an id that names no one language (0, and the ids of
# "the default" and of a custom locale, whose primary language is 0: 0x0400, 0x0800, 0x0C00, 0x1000, 0x1400).
function Get-NativeUiLanguage {
    try {
        $name = New-Object Reflection.AssemblyName 'TaslationUiLanguage'
        $assembly = [Reflection.Emit.AssemblyBuilder]::DefineDynamicAssembly($name,
            [Reflection.Emit.AssemblyBuilderAccess]::Run)
        $type = $assembly.DefineDynamicModule('TaslationUiLanguage').DefineType('TaslationUiLanguage',
            [Reflection.TypeAttributes]'Public, Class, Sealed, Abstract')
        $method = $type.DefinePInvokeMethod('GetUserDefaultUILanguage', 'kernel32.dll',
            [Reflection.MethodAttributes]'Public, Static, PinvokeImpl', [Reflection.CallingConventions]::Standard,
            [uint16], [Type[]]@(), [Runtime.InteropServices.CallingConvention]::Winapi,
            [Runtime.InteropServices.CharSet]::Unicode)
        $method.SetImplementationFlags([Reflection.MethodImplAttributes]::PreserveSig)
        $id = [int]$type.CreateType().GetMethod('GetUserDefaultUILanguage').Invoke($null, $null)
        if (($id -band 0x3FF) -eq 0) { return '' }
        return [Globalization.CultureInfo]::GetCultureInfo($id).Name
    } catch { return '' }
}

# The first string of a value under HKEY_CURRENT_USER (a multi-string's first), '' without it; through .NET, not a
# PowerShell drive.
function Get-UserRegistryFirst([string]$Key, [string]$Value) {
    try {
        $opened = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($Key)
        if ($null -eq $opened) { return '' }
        try {
            $found = @($opened.GetValue($Value))
            if ($found.Count -gt 0) { return [string]$found[0] }
            return ''
        } finally { $opened.Close() }
    } catch { return '' }
}

function Get-HostUiCulture { try { return [Globalization.CultureInfo]::CurrentUICulture.Name } catch { return '' } }

# The language tag of the first source above that gives one ('' when none does).
function Get-UiCulture {
    $sources = @(
        { Get-NativeUiLanguage },
        { Get-UserRegistryFirst 'Control Panel\Desktop' 'PreferredUILanguages' },
        { Get-UserRegistryFirst 'Control Panel\Desktop\MuiCached' 'MachinePreferredUILanguages' },
        { Get-UserRegistryFirst 'Control Panel\International\User Profile' 'Languages' },
        { Get-HostUiCulture })
    foreach ($source in $sources) {
        $tag = "$(& $source)".Trim()
        if ($tag -match '^[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8})*$') { return $tag }
    }
    return ''
}
# ---- end of this PC's display language

# A display language such as 'ja-JP' or 'zh-Hant-TW' as TASlation's language code: 'ja', 'zh-tw'.
function Get-LanguageCode([string]$Culture) {
    $c = "$Culture".Trim().ToLowerInvariant()
    if (-not $c) { return '' }
    if ($c -match '^zh-(tw|hk|mo|hant)') { return 'zh-tw' }
    return ($c -split '-')[0]
}

# The target language the window starts with in this display language (taslation/ui/constants.py WINDOW_TARGETS);
# $null for one that has none (Japanese among them).
function Get-WindowTarget([string]$Culture) {
    $targets = @{
        'en' = 'English'; 'es' = 'Spanish'; 'pt' = 'Portuguese (Brazil)'; 'fr' = 'French'; 'de' = 'German';
        'it' = 'Italian'; 'ru' = 'Russian'; 'pl' = 'Polish'; 'nl' = 'Dutch'; 'tr' = 'Turkish'; 'id' = 'Indonesian';
        'vi' = 'Vietnamese'; 'th' = 'Thai'; 'zh' = 'Chinese (Simplified)'; 'zh-tw' = 'Chinese (Traditional)'; 'ko' = 'Korean' }
    $code = Get-LanguageCode $Culture
    if ($code -and $targets.ContainsKey($code)) { return $targets[$code] }
    return $null
}

# The script's texts in this PC's display language, from installer-texts.json; English without it.
function Read-InstallerTexts {
    $script:TextLanguage = Get-LanguageCode (Get-UiCulture)
    $script:Texts = $null
    if (-not $script:TextLanguage -or $script:TextLanguage -eq 'en' -or -not (Test-Path -LiteralPath $TextsFile)) { return }
    try { $script:Texts = Get-Content -LiteralPath $TextsFile -Raw -Encoding UTF8 | ConvertFrom-Json } catch { $script:Texts = $null }
}

# The language offered for translating into: taslation.toml's, else the one last chosen in the window (ui.json),
# else the one the window starts with in this PC's language, else English.
function Get-TargetLanguage {
    $configured = Get-TomlValue 'target_language'
    if ($configured) { return [pscustomobject]@{ Name = $configured; Source = 'taslation.toml' } }
    $ui = Join-Path (Get-StateDir) 'ui.json'
    if (Test-Path -LiteralPath $ui) {
        try {
            $saved = (Get-Content -LiteralPath $ui -Raw -Encoding UTF8 | ConvertFrom-Json).translation.language
            if ($saved) { return [pscustomobject]@{ Name = [string]$saved; Source = 'the window' } }
        } catch { }
    }
    $pc = Get-WindowTarget (Get-UiCulture)
    if ($pc) { return [pscustomobject]@{ Name = $pc; Source = 'this PC' } }
    return [pscustomobject]@{ Name = 'English'; Source = 'built-in' }
}

# A language typed as an answer, as the window keeps it: a name of its list in that spelling, else a name another
# list here knows (not a code), else $null.
function Find-LanguageName([string]$Typed) {
    $key = (("$Typed" -split '\s+') | Where-Object { $_ }) -join ' '
    foreach ($name in $WindowLanguages) { if ($name -ieq $key) { return $name } }
    $known = @($PlamoLanguages + $QwenLanguages | Where-Object { $_.Length -gt 3 -and $_ -notmatch '-' })
    if ($known -contains $key.ToLowerInvariant()) { return (Get-Culture).TextInfo.ToTitleCase($key.ToLowerInvariant()) }
    return $null
}

# The first question: the language translated into, which decides the translation model (Get-Translator). The
# window's list by number, or a name; Enter takes the one offered. taslation.toml's is not asked about: the file
# decides. -Yes, a dry run and a run without a console take the one offered.
function Select-TargetLanguage($Offered) {
    if ($Offered.Source -eq 'taslation.toml') {
        Write-Info ((T 'Translating into {0} (set in taslation.toml).') -f $Offered.Name)
        return $Offered
    }
    $question = (T 'Translate into which language? A number or a name; Enter: {0}') -f $Offered.Name
    if ($Yes -or $DryRun -or -not $Interactive) {
        $why = (T 'no console to ask')
        if ($Yes) { $why = '-Yes' } elseif ($DryRun) { $why = (T 'dry run: would ask') }
        Write-Info ((T '{0} -> {1} ({2})') -f $question, $Offered.Name, $why)
        return $Offered
    }
    Write-Host ''
    Write-Info (T 'The language you translate into decides the translation model. The window lists these:')
    $half = [math]::Ceiling($WindowLanguages.Count / 2)
    for ($i = 0; $i -lt $half; $i++) {
        $line = ('    {0,2}. {1}' -f ($i + 1), $WindowLanguages[$i]).PadRight(34)
        if ($i + $half -lt $WindowLanguages.Count) { $line += '{0,2}. {1}' -f ($i + $half + 1), $WindowLanguages[$i + $half] }
        Write-Host $line
    }
    for ($try = 0; $try -lt 3; $try++) {
        $answer = Read-Host "  $question"
        $answer = "$answer".Trim()
        if (-not $answer) { return $Offered }
        $n = 0
        if ([int]::TryParse($answer, [ref]$n) -and $n -ge 1 -and $n -le $WindowLanguages.Count) {
            return [pscustomobject]@{ Name = $WindowLanguages[$n - 1]; Source = 'your answer' }
        }
        $named = Find-LanguageName $answer
        if ($named) { return [pscustomobject]@{ Name = $named; Source = 'your answer' } }
        Write-Info ((T '"{0}" is not a language TASlation knows. Type its number or its English name.') -f $answer)
    }
    Write-Info ((T 'Going on with {0}; the window can change it later.') -f $Offered.Name)
    return $Offered
}

# The language chosen kept for the window as its "To:" box keeps it (ui.json, by TASlation's own code), so that the
# window starts with the language whose model was installed. Whether it was kept.
function Save-TargetLanguage([string]$StateDir, [string]$Language) {
    if ($StateDir -match '[\\/]$' -and $StateDir -notmatch '^[A-Za-z]:\\$') { $StateDir = $StateDir.TrimEnd([char[]]'\/') }
    $code = 'import sys; from taslation.i18n import save_ui_entry; save_ui_entry(sys.argv[1], ''translation'', ''language'', sys.argv[2])'
    $r = Invoke-Captured $VenvPy @('-c', $code, $StateDir, $Language)
    return ($r.Code -eq 0)
}

# The taslation.toml TASlation reads its settings from (taslation.config.settings_file: this folder's, else the data
# folder's, made when the answer below is kept): where the answer about looking for a new version is.
function Get-SettingsFile {
    $here = Join-Path $Root 'taslation.toml'
    if (Test-Path -LiteralPath $here) { return $here }
    return (Join-Path (Get-StateDir) 'taslation.toml')
}

# update_check as that file sets it ('off' or 'daily'); $null while nobody has answered the question.
function Get-UpdateCheck {
    $file = Get-SettingsFile
    if (-not (Test-Path -LiteralPath $file)) { return $null }
    foreach ($line in Get-Content -LiteralPath $file -Encoding UTF8) {
        if ($line -match '^\s*update_check\s*=\s*["'']([^"'']*)["'']') { return $Matches[1] }
    }
    return $null
}

# The answer kept in *File* as the Settings dialog keeps a setting (taslation.config.write_settings: the file's notes
# and other lines stay; a new file is made from taslation.toml.example). Whether it was kept.
function Save-UpdateCheck([string]$File, [string]$Value) {
    $code = 'import sys; from taslation.config import write_settings; write_settings(sys.argv[1], {''update_check'': sys.argv[2]})'
    $r = Invoke-Captured $VenvPy @('-c', $code, $File, $Value)
    return ($r.Code -eq 0)
}

# The translation model a language needs (as taslation.translate.models.model_for_language decides), with where its
# file is kept under the models folder and its size (models.py's size_bytes, which the file must have).
function Get-Translator([string]$Language) {
    $key = (($Language -split '\s+') | Where-Object { $_ }) -join ' '
    if (($QwenLanguages -contains $key) -or -not ($PlamoLanguages -contains $key)) {
        return [pscustomobject]@{ Kind = 'qwen'; Name = $QwenName; Shown = 'Qwen3.5 4B'; GB = $SizeQwen
                                  Folder = $QwenFolder; File = $QwenFile; Bytes = $QwenBytes }
    }
    return [pscustomobject]@{ Kind = 'plamo'; Name = $PlamoName; Shown = 'PLaMo 3 Translate 2B'; GB = $SizePlamo
                              Folder = $PlamoFolder; File = $PlamoFile; Bytes = $PlamoBytes }
}

# Whether *Model*'s file is in place under *ModelsDir* with its size (as models.model_file finds it: a file of
# another size is a download that broke, which setup_models.py takes up again).
function Test-ModelFile([string]$ModelsDir, $Model) {
    $path = Join-Path (Join-Path (Join-Path $ModelsDir $TranslatorsDir) $Model.Folder) $Model.File
    try { return ((Get-Item -LiteralPath $path -ErrorAction Stop).Length -eq $Model.Bytes) } catch { return $false }
}

function Get-ModelsDir {
    foreach ($name in @('TASLATION_MODELS_DIR', 'SELFTRANS_MODELS_DIR')) {
        $v = [Environment]::GetEnvironmentVariable($name)
        if ($v) { return [pscustomobject]@{ Path = $v; Source = $name } }
    }
    $configured = Get-TomlValue 'models_dir'
    if ($configured) { return [pscustomobject]@{ Path = $configured; Source = 'taslation.toml' } }
    return [pscustomobject]@{ Path = (Join-Path $Root 'models'); Source = 'this folder' }
}

function Test-Files([string]$Dir, [string[]]$Names) {
    foreach ($f in $Names) {
        if (-not (Test-Path -LiteralPath (Join-Path $Dir $f))) { return $false }
    }
    return $true
}

# The model that reads alone: an install from before the three has only this one.
function Test-FirstOcrModel([string]$ModelsDir) {
    return Test-Files (Join-Path $ModelsDir 'manga-ocr-charspot-small') @('model.safetensors', 'vocab.json', 'config.json')
}

# The layout and inpainting models: TASlation works without them, as it did before them.
function Test-PageModels([string]$ModelsDir) {
    return ((Test-Files (Join-Path $ModelsDir 'comic-text-and-bubble-detector') @('model.safetensors', 'config.json')) -and
            (Test-Files (Join-Path $ModelsDir 'lama-manga') @('lama-manga.safetensors')))
}

function Test-OcrModel([string]$ModelsDir) {
    if (-not (Test-FirstOcrModel $ModelsDir)) { return $false }
    if (-not (Test-Files (Join-Path $ModelsDir 'manga-ocr-nar-small') @('model.safetensors', 'nar_vocabulary_6817.json', 'config.json'))) { return $false }
    return (Test-Files (Join-Path $ModelsDir 'manga-ocr-base-CPT') @('model.safetensors', 'vocab.txt', 'config.json'))
}

# The three an earlier version read with, its third reader manga-ocr-base-CPT-flex: TASlation reads with them until
# manga-ocr-base-CPT is there (taslation/config.py third_reader), so a no to the licence leaves it reading with three.
function Test-EarlierOcrModels([string]$ModelsDir) {
    if (-not (Test-FirstOcrModel $ModelsDir)) { return $false }
    foreach ($name in @('manga-ocr-nar-small', 'manga-ocr-base-CPT-flex')) {
        if (-not (Test-Files (Join-Path $ModelsDir $name) @('model.safetensors', 'nar_vocabulary_6817.json', 'config.json'))) { return $false }
    }
    return $true
}

# 'none', 'cpu', 'cuda', 'xpu' or 'rocm' (with the version) for the torch in the virtual environment: 'xpu' for
# PyTorch's build for Intel GPUs, whose version says "+xpu", 'rocm' for AMD's build for its GPUs, whose version says
# "+rocm" whatever its torch.version.cuda says (as TASlation itself tells them: taslation/torchdev.py xpu_build,
# rocm_build).
function Get-TorchBuild {
    if (-not (Test-Path -LiteralPath $VenvPy)) { return [pscustomobject]@{ Kind = 'none'; Version = '' } }
    $r = Invoke-Captured $VenvPy @('-c', "import torch; print(torch.__version__); print(torch.version.cuda or '')")
    if ($r.Code -ne 0 -or $r.Out.Count -lt 1) { return [pscustomobject]@{ Kind = 'none'; Version = '' } }
    $cuda = ''
    if ($r.Out.Count -ge 2) { $cuda = $r.Out[1].Trim() }
    $version = $r.Out[0].Trim()
    $kind = 'cpu'
    if ($version -like '*+rocm*') { $kind = 'rocm' }
    elseif ($cuda) { $kind = 'cuda' }
    elseif ($version -like '*+xpu*') { $kind = 'xpu' }
    return [pscustomobject]@{ Kind = $kind; Version = $version }
}

# nvidia-smi's line for a GPU ("NVIDIA GeForce GTX 1660 Ti, 6144 MiB, 610.88, 7.5": the name, the video memory, the
# driver's version, the compute capability) as Name, MemoryMb, Driver (a version, with DriverText as written) and
# Compute; $null (0 for the memory) for a field it lacks or does not give as a number; $null for a line without a name.
function ConvertTo-NvidiaGpu([string]$Line) {
    $parts = @("$Line" -split ',' | ForEach-Object { $_.Trim() })
    if (-not $parts[0]) { return $null }
    $memory = 0
    if ($parts.Count -ge 2 -and $parts[1] -match '^(\d+)\s*MiB$') { $memory = [int]$Matches[1] }
    $driver = $null
    $driverText = ''
    $compute = $null
    $v = $null
    if ($parts.Count -ge 3 -and [version]::TryParse($parts[2], [ref]$v)) { $driver = $v; $driverText = $parts[2] }
    $v = $null
    if ($parts.Count -ge 4 -and [version]::TryParse($parts[3], [ref]$v)) { $compute = $v }
    return [pscustomobject]@{ Name = $parts[0]; MemoryMb = $memory; Driver = $driver; DriverText = $driverText; Compute = $compute }
}

# nvidia-smi, which every NVIDIA display driver installs (into System32 since the DCH drivers, into NVSMI before
# them); $null when there is none.
function Find-NvidiaSmi {
    $found = @(Get-Command nvidia-smi -CommandType Application -ErrorAction SilentlyContinue)
    if ($found.Count -gt 0) { return $found[0].Source }
    if ($env:ProgramFiles) {
        $old = Join-Path $env:ProgramFiles 'NVIDIA Corporation\NVSMI\nvidia-smi.exe'
        if (Test-Path -LiteralPath $old) { return $old }
    }
    return $null
}

# Every NVIDIA GPU as nvidia-smi answers for it (ConvertTo-NvidiaGpu), in its order; none when there is no nvidia-smi
# or it does not answer: no NVIDIA GPU, or a driver that does not work, which a GPU build of PyTorch could not use
# either. An AMD or Intel GPU has no nvidia-smi: PyTorch's CUDA cannot use them. nvidia-smi rather than NVIDIA's
# library (NVML, which `devices.nvml_name` asks in the window): it is NVML's own front end, so the answer is the same;
# it runs before there is any Python, with nothing to compile; and it also says the driver's version and the compute
# capability, which choose the GPU build. A driver too old to know compute_cap is asked again without it. No network.
function Get-NvidiaGpus {
    $smi = Find-NvidiaSmi
    if (-not $smi) { return @() }
    foreach ($fields in @('name,memory.total,driver_version,compute_cap', 'name,memory.total,driver_version')) {
        $r = Invoke-Captured $smi @("--query-gpu=$fields", '--format=csv,noheader')
        if ($r.Code -ne 0) { continue }
        $gpus = @($r.Out | Where-Object { "$_".Trim() } | ForEach-Object { ConvertTo-NvidiaGpu $_ } | Where-Object { $_ })
        if ($gpus.Count -gt 0) { return $gpus }
    }
    return @()
}

# The first NVIDIA GPU of Get-NvidiaGpus (the one the GPU build of PyTorch is chosen for); $null without one.
function Get-NvidiaGpu($Gpus) {
    $all = @($Gpus)
    if ($null -eq $Gpus) { $all = @(Get-NvidiaGpus) }
    if ($all.Count -gt 0) { return $all[0] }
    return $null
}

# The display adapters Windows lists (Win32_VideoController; no network): Name, Maker (AdapterCompatibility, the maker
# of its driver as Windows has it: "(Standard display types)" for Windows' own stand-in), DeviceId (PNPDeviceID:
# "PCI\VEN_1002&DEV_..." for a card or an integrated GPU on the PCI bus; "ROOT\..." for an adapter a driver makes up,
# a virtual or indirect display; "SWD\..." for a remote session's, "VMBUS\..." for Hyper-V's, "USB\..." for a
# display on a USB dock) and Problem (ConfigManagerErrorCode: 0 while the device works). None when Windows cannot be
# asked.
function Get-DisplayAdapters {
    try {
        return @(Get-CimInstance -ClassName Win32_VideoController -ErrorAction Stop | ForEach-Object {
            [pscustomobject]@{ Name = [string]$_.Name; Maker = [string]$_.AdapterCompatibility
                               DeviceId = [string]$_.PNPDeviceID; Problem = $_.ConfigManagerErrorCode }
        })
    } catch { return @() }
}

# The GPU of another maker than NVIDIA that the translation program's Vulkan build is for, among *Adapters*
# (Get-DisplayAdapters): one on the PCI bus (DeviceId "PCI\VEN_xxxx"; an adapter of ROOT\, SWD\, VMBUS\, USB\ or
# anything else is a virtual, remote or indirect display and never one) of a vendor not in $NotVulkanVendors, that runs
# with its maker's own driver (not Windows' "Microsoft Basic Display Adapter" or "Microsoft Basic Render Driver", whose
# maker is "(Standard display types)" or Microsoft: a GPU without its driver has no Vulkan) and works (Problem 0 or not
# said). Name, Maker (AMD and Intel by their vendor, $GpuMakers; else the driver's maker; else the adapter's name) and
# Vendor; a GPU of another maker before Intel's (a card beside an integrated GPU); $null when there is none.
function Get-VulkanGpu([object[]]$Adapters) {
    $found = @(foreach ($a in @($Adapters)) {
        if ($null -eq $a -or "$($a.DeviceId)" -notlike 'PCI\VEN_????*') { continue }
        $vendor = "$($a.DeviceId)".Substring(8, 4).ToUpperInvariant()
        if ($vendor -notmatch '^[0-9A-F]{4}$') { continue }
        if ($NotVulkanVendors -contains $vendor) { continue }
        $maker = "$($a.Maker)".Trim()
        $name = "$($a.Name)".Trim()
        if ($maker -eq '(Standard display types)' -or $maker -like 'Microsoft*' -or $name -like 'Microsoft Basic *') { continue }
        if ($null -ne $a.Problem -and "$($a.Problem)" -ne '' -and [int]$a.Problem -ne 0) { continue }
        $shown = $GpuMakers[$vendor]
        if (-not $shown) { $shown = $maker }
        if (-not $shown) { $shown = $name }
        [pscustomobject]@{ Name = $name; Maker = $shown; Vendor = $vendor }
    })
    $first = @($found | Where-Object { $_.Vendor -ne '8086' }) + @($found | Where-Object { $_.Vendor -eq '8086' })
    if ($first.Count -eq 0) { return $null }
    return $first[0]
}

# The Intel GPU among *Adapters* (Get-DisplayAdapters) that PyTorch's build for Intel GPUs is offered for, an
# EXPERIMENTAL choice: one on the PCI bus of Intel's vendor (8086) whose name has the word Arc (Intel's Arc cards and
# the Arc graphics of its Core Ultra processors: "Intel(R) Arc(TM) A770 Graphics", "Intel(R) Arc(TM) Graphics"; the
# older integrated "UHD Graphics" and "Iris Xe Graphics" are not offered), with Intel's own driver and working, as
# Get-VulkanGpu has them. Name and Vendor of the first; $null when there is none.
function Get-IntelArcGpu([object[]]$Adapters) {
    foreach ($a in @($Adapters)) {
        if ($null -eq $a -or "$($a.DeviceId)" -notlike 'PCI\VEN_8086*') { continue }
        $maker = "$($a.Maker)".Trim()
        $name = "$($a.Name)".Trim()
        if ($maker -eq '(Standard display types)' -or $maker -like 'Microsoft*' -or $name -like 'Microsoft Basic *') { continue }
        if ($null -ne $a.Problem -and "$($a.Problem)" -ne '' -and [int]$a.Problem -ne 0) { continue }
        if ($name -notmatch '\bArc\b') { continue }
        return [pscustomobject]@{ Name = $name; Vendor = '8086' }
    }
    return $null
}

# The AMD GPU among *Adapters* (Get-DisplayAdapters) that AMD's build of PyTorch is offered for, an EXPERIMENTAL choice:
# one on the PCI bus of AMD's vendor (1002) whose name is in $AmdRocmFamilies, with AMD's own driver and working, as
# Get-VulkanGpu has them (nothing is fetched for it). Name, Vendor, Family, Discrete and Index (the address of the
# family's index on AMD's server, for Get-TorchPlan) of the first by $AmdRocmFamilies' order (a card before the
# processor's graphics); $null when there is none.
function Get-AmdRocmGpu([object[]]$Adapters) {
    $names = @(foreach ($a in @($Adapters)) {
        if ($null -eq $a -or "$($a.DeviceId)" -notlike 'PCI\VEN_1002*') { continue }
        $maker = "$($a.Maker)".Trim()
        $name = "$($a.Name)".Trim()
        if ($maker -eq '(Standard display types)' -or $maker -like 'Microsoft*' -or $name -like 'Microsoft Basic *') { continue }
        if ($null -ne $a.Problem -and "$($a.Problem)" -ne '' -and [int]$a.Problem -ne 0) { continue }
        $name
    })
    foreach ($f in $AmdRocmFamilies) {
        foreach ($name in $names) {
            if ($name -notmatch $f.Pattern) { continue }
            return [pscustomobject]@{ Name = $name; Vendor = '1002'; Family = $f.Family; Discrete = $f.Discrete
                                      Index = $TorchRocmBuild.IndexBase + $f.Family + '/' }
        }
    }
    return $null
}

# Which EXPERIMENTAL build the one question offers, of an AMD GPU of $AmdRocmFamilies (*Amd*, Get-AmdRocmGpu) and an
# Intel Arc GPU (*Arc*, Get-IntelArcGpu): 'rocm', 'xpu' or '' (neither). With both, one question at most, for the
# card where that can be told: the Intel GPU beside an AMD processor's graphics (a computer has one maker's processor,
# so that Arc is a card), else the AMD GPU (a Radeon card, or neither known for a card).
function Select-ExperimentalBuild($Amd, $Arc) {
    if ($Amd -and $Arc -and -not $Amd.Discrete) { return 'xpu' }
    if ($Amd) { return 'rocm' }
    if ($Arc) { return 'xpu' }
    return ''
}

# The build of the translation program for this computer: Variant 'vulkan' with a GPU of any maker - an NVIDIA GPU
# (*NvidiaGpu*, Get-NvidiaGpu; also beside a GPU of another maker) or a GPU of another maker (*VulkanGpu*,
# Get-VulkanGpu) -, else 'cpu' (since 2.13.0 Windows has no CUDA build of it: one translation program for every GPU);
# Maker, whose graphics driver the final check names when the build could not use the GPU ('' for 'cpu'), and Gpu, the
# GPU's name.
function Select-EngineVariant($NvidiaGpu, $VulkanGpu) {
    if ($NvidiaGpu) { return [pscustomobject]@{ Variant = 'vulkan'; Maker = 'NVIDIA'; Gpu = $NvidiaGpu.Name } }
    if ($VulkanGpu) { return [pscustomobject]@{ Variant = 'vulkan'; Maker = $VulkanGpu.Maker; Gpu = $VulkanGpu.Name } }
    return [pscustomobject]@{ Variant = 'cpu'; Maker = ''; Gpu = '' }
}

# TASlation's build of one file of the translation program for this computer's GPUs (engine-pin.json's gpu_builds,
# setup_models.py --engine-build): the name of the first one of *Variant* whose release is the pin's own, whose values
# are no placeholders (Test-EngineBuildPlaceholder) and that is for every computer of its variant (gpus "all": the
# Vulkan build's ggml-vulkan.dll) or for GPUs every NVIDIA GPU of *Gpus* (Get-NvidiaGpus) is (Test-EngineBuildFits);
# '' for none - the release's own files, as on every computer it is not for. Nothing is asked: in doubt (a GPU
# nvidia-smi gives no compute capability for, a name the build's list does not know, two GPUs of which one is not such
# a GPU) the release's own file.
function Select-EngineBuild($Pin, [string]$Variant, $Gpus) {
    $builds = Get-JsonField $Pin 'gpu_builds'
    if (-not $builds) { return '' }
    foreach ($p in $builds.PSObject.Properties) {
        $b = $p.Value
        if ([string](Get-JsonField $b 'variant') -eq $Variant -and [string](Get-JsonField $b 'tag') -eq [string]$Pin.tag -and
            -not (Test-EngineBuildPlaceholder $b) -and (Test-EngineBuildFits $b $Gpus)) {
            return $p.Name
        }
    }
    return ''
}

# The field *Name* of *Object* (read from JSON), $null where it has none (strict mode refuses a field that is not
# there).
function Get-JsonField($Object, [string]$Name) {
    if ($null -eq $Object -or -not $Name) { return $null }
    $field = $Object.PSObject.Properties[$Name]
    if ($field) { return $field.Value }
    return $null
}

# Whether the pin's build *Build* still holds placeholders where the build's values go (a field placeholder, or a
# SHA-256 of zeros): never installed then (setup_models.py's build_placeholder keeps the same rule).
function Test-EngineBuildPlaceholder($Build) {
    if ($null -ne (Get-JsonField $Build 'placeholder')) { return $true }
    $zeros = '0' * 64
    return ([string](Get-JsonField $Build 'sha256') -eq $zeros) -or ([string](Get-JsonField $Build 'dll_sha256') -eq $zeros)
}

# Whether every GPU of *Gpus* (ConvertTo-NvidiaGpu: Name, Compute) is one the build *Build* is for: its compute_cap,
# and a name one of its names matches (regular expressions, case as written); $false without a GPU or for a GPU
# without its compute capability. A build whose gpus is "all" is for every computer that gets its variant, whatever
# *Gpus* holds (taslation/llama_server.py's build_fits keeps the same rule).
function Test-EngineBuildFits($Build, $Gpus) {
    if ([string](Get-JsonField $Build 'gpus') -ceq 'all') { return $true }
    $all = @($Gpus | Where-Object { $_ })
    $names = @(Get-JsonField $Build 'names' | Where-Object { $_ })
    $cap = [string](Get-JsonField $Build 'compute_cap')
    if ($all.Count -eq 0 -or -not $cap -or $names.Count -eq 0) { return $false }
    foreach ($g in $all) {
        if ($null -eq $g.Compute -or "$($g.Compute)" -ne $cap) { return $false }
        $known = $false
        foreach ($n in $names) { if ([regex]::IsMatch(([string]$g.Name).Trim(), [string]$n)) { $known = $true; break } }
        if (-not $known) { return $false }
    }
    return $true
}

# The one line that says which build of the translation program this computer gets, and why.
function Show-EngineChoice($Choice) {
    if ($Choice.Variant -eq 'vulkan') {
        Write-Info ((T 'This computer has a GPU of {0} ({1}), so the translation program comes in its Vulkan build.') -f $Choice.Maker, $Choice.Gpu)
    } else {
        Write-Info (T 'This computer has no GPU the translation program can use, so it comes in its CPU build.')
    }
}

# The GPU build of PyTorch for *Gpu* (Get-NvidiaGpu): the last of $TorchCudaBuilds whose compute capability it reaches,
# the first when nvidia-smi does not say, as Build with Why ''; else Build $null and Why 'none' (no NVIDIA GPU), 'gpu'
# (older than any build has kernels for) or 'driver' (a driver older than the build needs). Need: the driver the build
# needs. A version nvidia-smi does not say is not held against the GPU: the check after the install decides then.
function Get-CudaBuild($Gpu) {
    if ($null -eq $Gpu) { return [pscustomobject]@{ Build = $null; Why = 'none'; Need = '' } }
    $build = $TorchCudaBuilds[0]
    if ($Gpu.Compute) {
        if ($Gpu.Compute -lt $TorchCudaBuilds[0].FromCompute) { return [pscustomobject]@{ Build = $null; Why = 'gpu'; Need = '' } }
        foreach ($b in $TorchCudaBuilds) { if ($Gpu.Compute -ge $b.FromCompute) { $build = $b } }
    }
    if ($Gpu.Driver -and $Gpu.Driver -lt [version]$build.MinDriver) {
        return [pscustomobject]@{ Build = $null; Why = 'driver'; Need = $build.MinDriver }
    }
    return [pscustomobject]@{ Build = $build; Why = ''; Need = $build.MinDriver }
}

# What the program files' PyTorch is to be, from what is there (Get-TorchBuild's *Torch*) and the GPU (*Gpu*): Build
# 'cuda', 'xpu', 'rocm' or 'cpu'; Action 'keep' (what is there stays), 'install' (nothing there) or 'replace' (the CPU
# build there makes way for the GPU build); Cuda, the GPU build for this GPU (Get-CudaBuild; $null when none runs on
# it); Xpu, the build for an Intel GPU ($TorchXpuBuild) where that is the one; Rocm, AMD's build for an AMD GPU where
# that is the one (Family, Index, DownloadGB, UnpackedGB; $TorchRocmBuild for one kept); UsesGpu, whether TASlation
# will run on this GPU, which makes yes the default of the page models' question; Note, what the person is told
# besides: 'driver', 'gpu' (why the CPU build) or 'update' (a CPU build an update keeps). A CUDA build there is kept,
# and so are the builds for an Intel GPU and for an AMD GPU; a CPU build is replaced where a GPU build runs, unless
# *FromUpdate*. *Intel*: a person's yes to the build for an Intel GPU; *Amd*: the AMD GPU (Get-AmdRocmGpu) after a
# person's yes to AMD's build for it (the one question in step 1, asked only without an NVIDIA GPU and without any GPU
# build there), which replaces the CPU build or comes in its place.
function Get-TorchPlan($Torch, $Gpu, [bool]$FromUpdate, [bool]$Intel = $false, $Amd = $null) {
    $cuda = Get-CudaBuild $Gpu
    $usable = $null -ne $cuda.Build
    $note = ''
    if ($cuda.Why -eq 'driver' -or $cuda.Why -eq 'gpu') { $note = $cuda.Why }
    $plan = [pscustomobject]@{ Build = 'cpu'; Action = 'install'; Cuda = $cuda.Build; Need = $cuda.Need; UsesGpu = $false; Note = $note
                               Xpu = $null; Rocm = $null }
    if ($Torch.Kind -eq 'rocm') {
        $plan.Build = 'rocm'; $plan.Action = 'keep'; $plan.Rocm = $TorchRocmBuild; $plan.UsesGpu = $true; $plan.Note = ''
    } elseif ($Torch.Kind -eq 'xpu') {
        $plan.Build = 'xpu'; $plan.Action = 'keep'; $plan.Xpu = $TorchXpuBuild; $plan.UsesGpu = $true; $plan.Note = ''
    } elseif ($Torch.Kind -eq 'cuda') {
        $plan.Build = 'cuda'; $plan.Action = 'keep'; $plan.UsesGpu = $usable; $plan.Note = ''
    } elseif ($Amd -and $null -eq $Gpu -and -not $FromUpdate) {
        $plan.Build = 'rocm'; $plan.UsesGpu = $true
        $plan.Rocm = [pscustomobject]@{ Family = $Amd.Family; Index = $Amd.Index; DownloadGB = $TorchRocmBuild.DownloadGB
                                        UnpackedGB = $TorchRocmBuild.UnpackedGB }
        if ($Torch.Kind -eq 'cpu') { $plan.Action = 'replace' }
    } elseif ($Intel -and $null -eq $Gpu -and -not $FromUpdate) {
        $plan.Build = 'xpu'; $plan.Xpu = $TorchXpuBuild; $plan.UsesGpu = $true
        if ($Torch.Kind -eq 'cpu') { $plan.Action = 'replace' }
    } elseif ($Torch.Kind -eq 'cpu') {
        $plan.Action = 'keep'
        if ($usable -and $FromUpdate) { $plan.Note = 'update' }
        elseif ($usable) { $plan.Build = 'cuda'; $plan.Action = 'replace'; $plan.UsesGpu = $true }
    } elseif ($usable) {
        $plan.Build = 'cuda'; $plan.UsesGpu = $true
    }
    return $plan
}

# What the person reads of *Plan* among the questions, before anything is downloaded: the GPU build and its download
# (the NVIDIA GPU's; the builds for an Intel GPU and an AMD GPU have their own lines with their question,
# Request-IntelBuild, Request-AmdBuild).
function Show-TorchPlan($Plan, $Gpu) {
    if ($Plan.Build -eq 'xpu' -or $Plan.Build -eq 'rocm') { return }
    if ($Plan.Action -eq 'install' -and $Plan.Build -eq 'cuda') {
        Write-Info ((T 'This computer has an NVIDIA GPU, so the program files come in their GPU build: about {0:N1} GB more to download.') -f ($Plan.Cuda.DownloadGB - $TorchCpuDownloadGB))
    } elseif ($Plan.Action -eq 'replace') {
        Write-Info ((T 'This computer has an NVIDIA GPU: the CPU build of the program files here is replaced by their GPU build (about {0:N1} GB to download).') -f $Plan.Cuda.DownloadGB)
    } elseif ($Plan.Note -eq 'update') {
        Write-Info (T 'This computer has an NVIDIA GPU, but the program files here are their CPU build, which an update keeps.')
        Write-Info ((T 'To use the GPU, run install.cmd: it fetches their GPU build (about {0:N1} GB).') -f $Plan.Cuda.DownloadGB)
    } elseif ($Plan.Note -eq 'driver') {
        Write-Info ((T 'The GPU build needs an NVIDIA driver of version {0} or newer, and this one is {1}: the program files use their CPU build.') -f $Plan.Need, $Gpu.DriverText)
        Write-Info (T 'To use the GPU, update the driver and run install.cmd again.')
    } elseif ($Plan.Note -eq 'gpu') {
        Write-Info (T 'This NVIDIA GPU is older than the GPU build supports: the program files use their CPU build.')
    }
}

# The one question on PyTorch's build for an Intel GPU, among the questions of step 1, and the person's answer: asked
# only by install.cmd (never in the run after update.cmd, *FromUpdate*) on a computer without an NVIDIA GPU (*Gpu*,
# Get-NvidiaGpu) with an Intel Arc GPU (Get-IntelArcGpu of *Adapters*), when the program files have neither GPU build
# (*Torch*, Get-TorchBuild: none there, or the CPU build). EXPERIMENTAL, and said so; Enter is no, and only a person
# answers it (-Yes, a dry run and a run without a console count no). $false without the question.
function Request-IntelBuild($Torch, $Gpu, [object[]]$Adapters, [bool]$FromUpdate) {
    if ($Gpu -or $FromUpdate -or ($Torch.Kind -ne 'none' -and $Torch.Kind -ne 'cpu')) { return $false }
    $arc = Get-IntelArcGpu $Adapters
    if (-not $arc) { return $false }
    Write-Host ''
    Write-Info ((T 'This computer has an Intel Arc GPU ({0}). TASlation can try to read pages on it with an EXPERIMENTAL build of the program files.') -f $arc.Name)
    Write-Info (T 'The project could not test it on an Intel GPU. It needs a current Intel graphics driver.')
    Write-Info ((T 'It is about {0:N1} GB to download instead of {1:N2} GB. When it does not work, TASlation reads pages on the processor, as without it.') -f $TorchXpuBuild.DownloadGB, $TorchCpuDownloadGB)
    return (Confirm-Choice (T 'Try the experimental build for the Intel GPU?') -PersonOnly)
}

# The one question on AMD's build of PyTorch for an AMD GPU, as Request-IntelBuild asks its own: only by install.cmd
# (never in the run after update.cmd, *FromUpdate*), on a computer without an NVIDIA GPU (*Gpu*) with an AMD GPU of
# $AmdRocmFamilies (Get-AmdRocmGpu of *Adapters*), when the program files have no GPU build (*Torch*: none there, or
# the CPU build). EXPERIMENTAL, a preview of AMD's from AMD's own server, and said so; Enter is no, and only a person
# answers it. The AMD GPU after a yes (Get-TorchPlan's *Amd*), else $null.
function Request-AmdBuild($Torch, $Gpu, [object[]]$Adapters, [bool]$FromUpdate) {
    if ($Gpu -or $FromUpdate -or ($Torch.Kind -ne 'none' -and $Torch.Kind -ne 'cpu')) { return $null }
    $amd = Get-AmdRocmGpu $Adapters
    if (-not $amd) { return $null }
    Write-Host ''
    Write-Info ((T 'This computer has an AMD GPU ({0}). TASlation can try to read pages on it with an EXPERIMENTAL build of the program files, made by AMD.') -f $amd.Name)
    Write-Info (T 'The project could not test it on an AMD GPU. It comes from AMD''s own server (repo.amd.com) as a preview, and it needs a current AMD graphics driver.')
    Write-Info ((T 'It is about {0:N1} GB to download instead of {1:N2} GB. When it does not work, TASlation reads pages on the processor, as without it.') -f $TorchRocmBuild.DownloadGB, $TorchCpuDownloadGB)
    if (Confirm-Choice (T 'Try the experimental build for the AMD GPU?') -PersonOnly) { return $amd }
    return $null
}

# Whether the torch in the virtual environment runs on the GPU: torch.cuda.is_available(), and one sum computed there
# (a GPU the build has no kernels for passes is_available and fails on its first kernel).
function Test-TorchCuda {
    $code = "import torch; ok = torch.cuda.is_available() and (torch.ones(2, device='cuda') + 1).sum().item() == 4; print('cuda ok' if ok else 'no cuda')"
    $r = Invoke-Captured $VenvPy @('-c', $code)
    return ($r.Code -eq 0 -and (@($r.Out | ForEach-Object { "$_".Trim() }) -contains 'cuda ok'))
}

# The same for the build for an Intel GPU: torch.xpu.is_available(), and one sum computed there (TASlation computes
# one at its start too before it puts anything there: taslation/torchdev.py).
function Test-TorchXpu {
    $code = "import torch; ok = torch.xpu.is_available() and (torch.ones(2, device='xpu') + 1).sum().item() == 4; print('xpu ok' if ok else 'no xpu')"
    $r = Invoke-Captured $VenvPy @('-c', $code)
    return ($r.Code -eq 0 -and (@($r.Out | ForEach-Object { "$_".Trim() }) -contains 'xpu ok'))
}

# The same for AMD's build: its version says "+rocm" (a torch from elsewhere is not it), torch.cuda.is_available() -
# AMD's build presents its GPU through torch's CUDA, the device "cuda" -, and one sum computed there (TASlation computes
# one at its start too: taslation/torchdev.py).
function Test-TorchRocm {
    $code = "import torch; ok = '+rocm' in torch.__version__ and torch.cuda.is_available() and (torch.ones(2, device='cuda') + 1).sum().item() == 4; print('rocm ok' if ok else 'no rocm')"
    $r = Invoke-Captured $VenvPy @('-c', $code)
    return ($r.Code -eq 0 -and (@($r.Out | ForEach-Object { "$_".Trim() }) -contains 'rocm ok'))
}

# PyTorch into the virtual environment as *Plan* says (Get-TorchPlan; not for 'keep'), pip run quietly with its
# progress as this script's line (Invoke-Quiet -Progress; else one line that it takes a while, Write-PipWait), each
# download tried again when it fails (Invoke-Attempts, what pip printed under its line) and the run stopped when it
# still fails: the network or the disk. The GPU build comes without pip's cache (it would keep a second copy of
# 2.6 GB) and is then tried on the GPU (Test-TorchCuda); when it installed and does not run there, the CPU build takes
# its place and one line says so: the GPU step never leaves the install broken. A GPU build that does not download
# stops the run like any other download (a CPU build there stays as it was). Returns the build installed: 'cuda', 'xpu',
# 'rocm' or 'cpu'. The EXPERIMENTAL builds for an Intel GPU (Build 'xpu') and an AMD GPU (Build 'rocm') go their own
# way: Install-TorchXpu, Install-TorchRocm.
function Install-Torch($Plan) {
    if ($Plan.Build -eq 'cpu') {
        Write-PipWait
        $cpuArgs = @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', '--index-url', $TorchCpuIndex)
        Invoke-Attempts {
            $pipCode = Invoke-Quiet $VenvPy $cpuArgs -Progress
            if ($pipCode -eq 0) { return $null }
            return (New-Failure ((T 'the program files did not download (exit code {0})') -f $pipCode) -Quiet $script:Quiet)
        }
        return 'cpu'
    }
    if ($Plan.Build -eq 'xpu') { return (Install-TorchXpu $Plan) }
    if ($Plan.Build -eq 'rocm') { return (Install-TorchRocm $Plan) }
    Write-Info ((T 'Downloading the GPU build of the program files (about {0:N1} GB).') -f $Plan.Cuda.DownloadGB)
    Write-PipWait
    $cudaArgs = @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-cache-dir')
    # A CPU build of the same version or a newer one counts as torch already there unless reinstalled; torch alone
    # (its dependencies are there, and the next step's pip install puts in what it lacks).
    if ($Plan.Action -eq 'replace') { $cudaArgs += @('--force-reinstall', '--no-deps') }
    Invoke-Attempts {
        param($attemptNo)
        # (an attempt that stopped half way through unpacking leaves what pip cannot install over: Clear-HalfInstalledTorch)
        if ($attemptNo -gt 1) { $null = Clear-HalfInstalledTorch }
        $pipCode = Invoke-Quiet $VenvPy ($cudaArgs + @('torch', '--index-url', $Plan.Cuda.Index)) -Progress
        if ($pipCode -eq 0) { return $null }
        return (New-Failure ((T 'the GPU build of the program files did not download (exit code {0})') -f $pipCode) -Quiet $script:Quiet)
    }
    if (Test-TorchCuda) { return 'cuda' }
    Write-Detail (T 'the GPU build: no CUDA after its install')
    return (Restore-TorchCpu)
}

# The CPU build in place of a GPU build that did not work here (Install-Torch, Install-TorchXpu, Install-TorchRocm),
# said as a warning: a CPU build still there stays; a torch pip still sees (the GPU build that does not run here, or one
# that does not import) is replaced, torch alone; with none there, pip brings what torch needs as always. Returns 'cpu'.
function Restore-TorchCpu {
    Write-Warn (T 'The GPU build did not work on this computer, so the program files come in their CPU build instead.')
    $there = (Get-TorchBuild).Kind
    if ($there -eq 'cpu') { return 'cpu' }
    $listed = Clear-HalfInstalledTorch
    $cpuArgs = @('-m', 'pip', 'install', '--disable-pip-version-check')
    # A torch pip still sees (the GPU build that does not run here, or one that does not import) counts as torch
    # already there unless reinstalled: torch alone again. With none there, pip brings what torch needs as always.
    if ($there -eq 'cuda' -or $there -eq 'xpu' -or $there -eq 'rocm' -or $listed) { $cpuArgs += @('--force-reinstall', '--no-deps') }
    Invoke-Attempts {
        $pipCode = Invoke-Quiet $VenvPy ($cpuArgs + @('torch', '--index-url', $TorchCpuIndex)) -Progress
        if ($pipCode -eq 0) { return $null }
        return (New-Failure ((T 'the program files did not download (exit code {0})') -f $pipCode) -Quiet $script:Quiet)
    }
    return 'cpu'
}

# The EXPERIMENTAL build for an Intel GPU (*Plan*'s Xpu, $TorchXpuBuild) as Install-Torch puts in the NVIDIA GPU's,
# without pip's cache, and then tried on the GPU (Test-TorchXpu). Unlike that build it brings Intel's runtime as
# packages of its own beside torch: in place of a CPU build ('replace') torch alone is put in first, as there, and a
# second pip run then adds what it needs besides (pip installs a package's missing requirements). Any failure, a
# download that still fails after its attempts too (no build for this Python is one), gives the CPU build back
# (Restore-TorchCpu): a person's yes to an experiment never stops the installation. Returns 'xpu' or 'cpu'.
function Install-TorchXpu($Plan) {
    $build = $Plan.Xpu
    Write-Info ((T 'Downloading the experimental build of the program files for the Intel GPU (about {0:N1} GB).') -f $build.DownloadGB)
    Write-PipWait
    $runs = @(, @())
    # (a CPU build of the same version or a newer one counts as torch already there unless reinstalled)
    if ($Plan.Action -eq 'replace') { $runs = @(@('--force-reinstall', '--no-deps'), @()) }
    $failed = (T 'the Intel GPU build of the program files did not download (exit code {0})')
    if ((Install-TorchRuns $build.Index $runs $failed) -and (Test-TorchXpu)) { return 'xpu' }
    if (-not $script:TorchRunsFailed) { Write-Detail (T 'the Intel GPU build: no XPU after its install') }
    return (Restore-TorchCpu)
}

# The EXPERIMENTAL build for an AMD GPU (*Plan*'s Rocm: its family's index on AMD's server) as Install-TorchXpu puts in
# the Intel GPU's, and then tried on the GPU (Test-TorchRocm). pip is given AMD's index alone, never PyPI beside it
# (with --extra-index-url a package of the same name on PyPI, torch too, could come in place of AMD's), so what torch
# needs that is not AMD's comes with the CPU build first where no torch is there yet (from download.pytorch.org, as
# always); then torch alone from AMD's index over it, and a second run that adds AMD's runtime packages torch requires
# from the same index (torch is there then, and pip keeps it). Any failure, a download that still fails after its
# attempts too, gives the CPU build back (Restore-TorchCpu): a person's yes to an experiment never stops the
# installation. Returns 'rocm' or 'cpu'.
function Install-TorchRocm($Plan) {
    $build = $Plan.Rocm
    if ($Plan.Action -eq 'install') { $null = Install-Torch ([pscustomobject]@{ Build = 'cpu' }) }
    Write-Info ((T 'Downloading the experimental build of the program files for the AMD GPU (about {0:N1} GB).') -f $build.DownloadGB)
    Write-PipWait
    $runs = @(@('--force-reinstall', '--no-deps'), @())
    $failed = (T 'the AMD GPU build of the program files did not download (exit code {0})')
    if ((Install-TorchRuns $build.Index $runs $failed) -and (Test-TorchRocm)) { return 'rocm' }
    if (-not $script:TorchRunsFailed) { Write-Detail (T 'the AMD GPU build: no GPU after its install') }
    return (Restore-TorchCpu)
}

# The pip runs of an EXPERIMENTAL build (Install-TorchXpu, Install-TorchRocm): each of *Runs* (its words before
# 'torch') puts torch in from *Index* alone, without pip's cache, a download that fails tried again (Invoke-Attempts);
# one that still fails after its last attempt is said (*Failed*, with pip's exit code: $script:TorchRunsFailed) with
# what pip printed, and ends the runs without stopping the installation. Whether every run worked.
function Install-TorchRuns([string]$Index, [object[]]$Runs, [string]$Failed) {
    $script:TorchRunsFailed = 0
    foreach ($extra in $Runs) {
        Invoke-Attempts {
            param($attemptNo)
            if ($attemptNo -gt 1) { $null = Clear-HalfInstalledTorch }
            $pipArgs = @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-cache-dir') + $extra
            $pipCode = Invoke-Quiet $VenvPy ($pipArgs + @('torch', '--index-url', $Index)) -Progress
            if ($pipCode -eq 0) { return $null }
            $failure = New-Failure ($Failed -f $pipCode) -Quiet $script:Quiet
            if ($attemptNo -lt $Attempts) { return $failure }
            # the last attempt: the CPU build instead of a stop, with what pip printed
            $script:TorchRunsFailed = $pipCode
            Write-Info $failure.What
            Write-QuietOut $failure.Quiet
            return $null
        }
        if ($script:TorchRunsFailed) { return $false }
    }
    return $true
}

# Whether pip still sees a torch in the virtual environment after the GPU build failed, with what is left of a GPU
# build whose unpacking stopped half way (the disk full) taken out first: that one has no RECORD file, from which pip
# would uninstall it, and pip refuses to put anything over it, so its folders are removed here as pip's uninstall
# would remove them. A torch with its RECORD is left to pip.
function Clear-HalfInstalledTorch {
    $site = Join-Path (Split-Path -Parent (Split-Path -Parent $VenvPy)) 'Lib\site-packages'
    $infos = @(Get-ChildItem -LiteralPath $site -Directory -Filter 'torch-*.dist-info' -ErrorAction SilentlyContinue)
    if ($infos.Count -eq 0) { return $false }
    if (@($infos | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'RECORD') }).Count -gt 0) { return $true }
    Write-Detail (T 'the GPU build was left half unpacked: its folders are removed')
    try {
        foreach ($name in @('torch', 'functorch', 'torchgen')) {
            $path = Join-Path $site $name
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction Stop }
        }
        foreach ($info in $infos) { Remove-Item -LiteralPath $info.FullName -Recurse -Force -ErrorAction Stop }
    } catch {
        Write-Detail ((T 'could not remove them: {0}') -f $_.Exception.Message)
        return $true  # pip then says why it cannot install over them
    }
    return $false
}

# Where the Start-menu shortcut points; $null when there is none (or it cannot be read).
function Get-ShortcutTarget {
    if (-not (Test-Path -LiteralPath $ShortcutPath)) { return $null }
    try { return (New-Object -ComObject WScript.Shell).CreateShortcut($ShortcutPath).TargetPath } catch { return $null }
}

# ---------------------------------------------------------------- the translation program
# engine-pin.json (setup_models.read_engine_pin reads the same file): the release (tag) and, by variant, its files with
# their sizes; $null when it is missing or cannot be read.
function Read-EnginePin {
    try {
        $pin = Get-Content -LiteralPath $EnginePin -Raw -Encoding UTF8 | ConvertFrom-Json
        if (-not $pin.tag -or -not $pin.variants) { return $null }
        return $pin
    } catch { return $null }
}

# The files of *Variant* the pin names (file, bytes, sha256); none for a variant it does not have.
function Get-EngineFiles($Pin, [string]$Variant) {
    $files = $Pin.variants.PSObject.Properties | Where-Object { $_.Name -eq $Variant } | Select-Object -First 1
    if ($null -eq $files) { return @() }
    return @($files.Value)
}

# What *Variant* takes on disk unpacked, in GB: the pin's disk_bytes (measured with its release), else its downloads
# (*DownloadGB*) times $EngineUnpackedFactor (setup_models.engine_disk_bytes reads it alike).
function Get-EngineDiskGB($Pin, [string]$Variant, [double]$DownloadGB) {
    try {
        $measured = $Pin.disk_bytes.PSObject.Properties | Where-Object { $_.Name -eq $Variant } | Select-Object -First 1
        if ($null -ne $measured -and [double]$measured.Value -gt 0) { return [double]$measured.Value / 1e9 }
    } catch { }
    return $DownloadGB * $EngineUnpackedFactor
}

# What the engine folder holds: Exe (llama-server.exe is at its top, as setup_models.py puts it), Tag and Variant (its
# stamp, empty without one), Build and BuildSha (the stamp's build of TASlation's own: its name and ZIP's SHA-256,
# empty for the release's own files) and Current: the pinned release in *Variant*, or in a GPU build (another variant
# the pin names) where the CPU build is wanted - a GPU build runs on the processor too, and is kept, as setup_models.py's
# engine_serves rules; a GPU build never stands in for another GPU's build (CUDA's for Vulkan's, or Vulkan's for
# CUDA's), and only where the pin still names the GPU build there (Windows' CUDA build, which the pin no longer names
# since 2.13.0, is replaced) -, in *Variant* itself with TASlation's build *Build* (Select-EngineBuild) where one is wanted and with none
# where none is (setup_models.py's engine_current). Switch: the release is there as Current asks, only its one file is
# not the one wanted (setup_models.py replaces that file alone, or installs the release anew for its own file).
function Get-EngineState($Pin, [string]$Variant, [string]$Build = '') {
    $state = [pscustomobject]@{ Exe = $false; Tag = ''; Variant = ''; Build = ''; BuildSha = ''; Current = $false; Switch = $false }
    $state.Exe = Test-Path -LiteralPath (Join-Path $EngineDir $EngineExe) -PathType Leaf
    try {
        $stamp = Get-Content -LiteralPath (Join-Path $EngineDir $EngineStamp) -Raw -Encoding UTF8 | ConvertFrom-Json
        $state.Tag = [string]$stamp.tag
        $state.Variant = [string]$stamp.variant
        $built = Get-JsonField $stamp 'build'
        if ($built) { $state.Build = [string](Get-JsonField $built 'name'); $state.BuildSha = [string](Get-JsonField $built 'sha256') }
    } catch { }
    $serves = ($state.Variant -eq $Variant) -or
              ($Variant -eq 'cpu' -and $state.Variant -and @(Get-EngineFiles $Pin $state.Variant).Count -gt 0)
    $release = $state.Exe -and $state.Tag -eq [string]$Pin.tag -and $serves
    $wantedSha = ''
    if ($Build) { $wantedSha = [string](Get-JsonField (Get-JsonField (Get-JsonField $Pin 'gpu_builds') $Build) 'sha256') }
    $sameBuild = ($state.Build -eq $Build) -and ($state.BuildSha -eq $wantedSha)
    $state.Current = $release -and ($state.Variant -ne $Variant -or $sameBuild)
    $state.Switch = $release -and $state.Variant -eq $Variant -and -not $sameBuild -and [bool]$Build
    return $state
}

# The processes that run a program in *Folder* (the translation program: TASlation's server, or one a TASlation that
# ended badly left running).
function Get-FolderProcesses([string]$Folder) {
    $prefix = [IO.Path]::GetFullPath($Folder).TrimEnd('\') + '\'
    return @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
        try { $_.Path -and $_.Path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) } catch { $false }
    })
}

# The running process *Id* as TASlation's record names one: Process, Path (its program) and Started (when it started,
# a FILETIME in UTC, as taslation/llama_server.py takes it from Windows); $null when no process runs under that number
# or it cannot be asked.
function Get-ProcessInfo([long]$Id) {
    if ($Id -le 0) { return $null }
    try {
        $p = Get-Process -Id $Id -ErrorAction Stop
        return [pscustomobject]@{ Process = $p; Path = [string]$p.Path; Started = [long]$p.StartTime.ToFileTimeUtc() }
    } catch { return $null }
}

# Whether *Entry* of the record (pid and started) is a process that still runs: the same number and the same start
# (a number is reused once its process has ended).
function Test-StillRuns($Entry) {
    try {
        $info = Get-ProcessInfo ([long]$Entry.pid)
        return ($null -ne $info -and $info.Started -eq [long]$Entry.started)
    } catch { return $false }
}

# The servers of the translation program that TASlation started and left running (a TASlation that crashed, or one
# whose end could not stop them; $EngineRecord in the data folder), stopped as TASlation itself stops them
# (taslation/llama_server.py): only while each is still the process that was started (its number, program and start)
# and no TASlation that used it still runs. The record goes when none of its servers runs any more. Whether a server
# of the record still runs.
function Stop-LeftEngines {
    $path = Join-Path (Get-StateDir) $EngineRecord
    if (-not (Test-Path -LiteralPath $path)) { return $false }
    $record = $null
    try { $record = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json } catch { return $false }
    $running = $false
    foreach ($server in @($record.servers)) {
        if ($null -eq $server) { continue }
        $info = $null
        try { $info = Get-ProcessInfo ([long]$server.pid) } catch { $info = $null }
        $same = $false
        try { $same = ($null -ne $info -and $info.Started -eq [long]$server.started -and $info.Path -ieq [string]$server.exe) } catch { $same = $false }
        if (-not $same) { continue }
        $users = @()
        try { $users = @($server.users | Where-Object { $_ -and (Test-StillRuns $_) }) } catch { $users = @() }
        if ($users.Count -gt 0) { $running = $true; continue }
        Stop-ProcessTree $info.Process ([long]$server.started)
        if (Get-ProcessInfo ([long]$server.pid)) {
            $running = $true
        } else {
            Write-Detail ((T 'stopped the translation program TASlation left running (process {0})') -f $server.pid)
        }
    }
    if (-not $running) { Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue }
    return $running
}

# A process this run ends - a translation program TASlation left running (Stop-LeftEngines) or the ollama serve this
# run started (Stop-OwnOllama) - ended with the processes it started, as TASlation ends its own
# (taslation/llama_server.py, stop_server): *Process*'s number opened and held first (Open-HeldProcess: while it is
# held, Windows gives that number to no other process, even once the process has ended), and ended only while it is
# still the process that started at *Started* (a FILETIME in UTC, as the record and Open-HeldProcess give it); of the
# processes Windows lists with it as their parent, and theirs, only those proven its own (Get-ProvenChildren), each
# through the handle that held it (Stop-HeldProcess). Never a tree of numbers alone (taskkill /T): an ended process's
# number is reused, and a process whose parent ended long ago still names that parent's old number, which may be this
# process's now. One more look after the end finds a child it started meanwhile. Up to 5 s waited for its end.
function Stop-ProcessTree($Process, [long]$Started) {
    if ($null -eq $Process -or $Started -eq 0) { return }
    $held = Open-HeldProcess ([long]$Process.Id)
    if ($null -eq $held) { return }
    $children = @()
    try {
        if ($held.Started -ne $Started) { return }
        $children = @(Get-ProvenChildren ([long]$Process.Id) $Started)
        foreach ($child in $children) { Stop-HeldProcess $child.Process $child.Started }
        Stop-HeldProcess $held.Process $Started
        try { $null = $held.Process.WaitForExit(5000) } catch { }
        $later = @(Get-ProvenChildren ([long]$Process.Id) $Started)
        foreach ($child in $later) { Stop-HeldProcess $child.Process $child.Started }
        $children += $later
    } finally {
        foreach ($one in @($children) + @($held)) { try { $one.Process.Dispose() } catch { } }
    }
}

# Process *Id* opened and held, with the start it has (Process, Started: a FILETIME in UTC, read through the handle
# that holds it - the handle taken first, so that the start is the held process's); $null when no process runs under
# that number or it cannot be opened.
function Open-HeldProcess([long]$Id) {
    if ($Id -le 0) { return $null }
    $p = $null
    try {
        $p = [System.Diagnostics.Process]::GetProcessById([int]$Id)
        $null = $p.Handle
        if ($p.HasExited) { $p.Dispose(); return $null }
        return [pscustomobject]@{ Process = $p; Started = [long]$p.StartTime.ToFileTimeUtc() }
    } catch {
        if ($null -ne $p) { try { $p.Dispose() } catch { } }
        return $null
    }
}

# The processes *Id* (held, the process that started at *Started*) started, and the ones they started, each held
# (Open-HeldProcess): taken only when it started at or after its parent and not after the moment the list was taken
# (taken before it), as taslation/llama_server.py's descendants takes them - a parent's number in the list may be an
# ended process's, reused, and a number opened after the list may be a process started since. None when Windows'
# list cannot be had.
function Get-ProvenChildren([long]$Id, [long]$Started) {
    $listedAt = [DateTime]::UtcNow.ToFileTimeUtc()
    $byParent = @{}
    try {
        foreach ($p in @(Get-CimInstance -ClassName Win32_Process -Property ProcessId, ParentProcessId -ErrorAction Stop)) {
            $parent = [long]$p.ParentProcessId
            if (-not $byParent.ContainsKey($parent)) { $byParent[$parent] = New-Object 'System.Collections.Generic.List[long]' }
            $byParent[$parent].Add([long]$p.ProcessId)
        }
    } catch { return @() }
    $seen = New-Object 'System.Collections.Generic.HashSet[long]'
    $null = $seen.Add($Id)
    $found = New-Object 'System.Collections.Generic.List[object]'
    $todo = New-Object 'System.Collections.Generic.Stack[object]'
    $todo.Push(@($Id, $Started))
    while ($todo.Count -gt 0) {
        $parent, $parentStarted = $todo.Pop()
        if (-not $byParent.ContainsKey($parent)) { continue }
        foreach ($child in $byParent[$parent]) {
            if (-not $seen.Add($child)) { continue }
            $held = Open-HeldProcess $child
            if ($null -eq $held) { continue }
            if ($held.Started -ge $parentStarted -and $held.Started -le $listedAt) {
                $found.Add($held)
                $todo.Push(@($child, $held.Started))
            } else {
                try { $held.Process.Dispose() } catch { }
            }
        }
    }
    return $found.ToArray()
}

# *Process* (held open: its number names it) ended, when it still runs and is the process that started at *Started*:
# its start as read through the handle that ends it.
function Stop-HeldProcess($Process, [long]$Started) {
    try {
        if ($Process.HasExited -or [long]$Process.StartTime.ToFileTimeUtc() -ne $Started) { return }
        $Process.Kill()
    } catch { }
}

# ---------------------------------------------------------------- the migration from TASlation 1.x (Ollama)
# A version written X.Y.Z (digits only) as a number to compare, else $null (as update.ps1 reads them).
function ConvertTo-Version([string]$Text) {
    if ("$Text" -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { return $null }
    try { return [version]$Text } catch { return $null }
}

# This folder's version, as its pyproject.toml writes it ('' without one).
function Get-VersionText {
    $project = Join-Path $Root 'pyproject.toml'
    if (-not (Test-Path -LiteralPath $project)) { return '' }
    foreach ($line in Get-Content -LiteralPath $project -Encoding UTF8) {
        if ($line -match '^\s*version\s*=\s*"([^"]+)"') { return $Matches[1] }
    }
    return ''
}

# Whether *Rel*, a path that the note in .previous names, is one of this folder's program files: inside it, with none
# of the names no update copies at its top (what is the person's or install.ps1's is never deleted).
function Test-ProgramPath([string]$Rel) {
    if (-not $Rel -or [IO.Path]::IsPathRooted($Rel) -or $Rel.Contains('/') -or $Rel.Contains(':')) { return $false }
    $parts = @($Rel -split '\\')
    foreach ($bad in @('..', '.', '', '__pycache__')) { if ($parts -contains $bad) { return $false } }
    return -not (($UpdateKeptNames -contains $parts[0]) -or ($parts[0] -like '*.egg-info'))
}

# The update from TASlation 1.x whose install this run is: the note that 1.x's update.ps1 wrote into .previous when it
# kept its own files there, before it copied this version's over them and ran this script (the format of update.ps1's
# Save-Previous, the same in 1.x: "version: X", "to: Y" and "added: <file>" for each file the update added). It counts
# in a run of an update ($FromUpdate) when the version kept is below $NoWayBackFrom and the update was to this version,
# which is not; $null otherwise (an update between versions of 2.x, a run of install.cmd).
function Get-OneXUpdate {
    if (-not $FromUpdate -or -not (Test-Path -LiteralPath $PreviousNote -PathType Leaf) -or
        -not (Test-Path -LiteralPath $PreviousFiles -PathType Container)) { return $null }
    $note = [pscustomobject]@{ Version = ''; To = ''; Added = @() }
    try {
        foreach ($line in Get-Content -LiteralPath $PreviousNote -Encoding UTF8) {
            if ($line -notmatch '^(version|to|added): (.+)$') { continue }
            $key = $Matches[1]
            $value = $Matches[2].Trim()
            if ($key -eq 'version') { $note.Version = $value }
            elseif ($key -eq 'to') { $note.To = $value }
            elseif (Test-ProgramPath $value) { $note.Added += $value }
        }
    } catch { return $null }
    $kept = ConvertTo-Version $note.Version
    $here = ConvertTo-Version (Get-VersionText)
    if ($null -eq $kept -or $null -eq $here -or $kept -ge $NoWayBackFrom -or $here -lt $NoWayBackFrom) { return $null }
    if ((ConvertTo-Version $note.To) -ne $here) { return $null }
    return $note
}

# Folders that held only files now deleted (and Python's cache of them) removed, up to this folder (update.ps1's).
function Remove-EmptyFolders([string[]]$Rels) {
    $folders = @($Rels | ForEach-Object { Split-Path -Parent $_ } | Where-Object { $_ } | Sort-Object -Unique |
        Sort-Object -Property Length -Descending)
    foreach ($rel in $folders) {
        $parts = @($rel -split '\\')
        for ($n = $parts.Count; $n -ge 1; $n--) {
            $dir = Join-Path $Root ($parts[0..($n - 1)] -join '\')
            if (-not (Test-Path -LiteralPath $dir -PathType Container)) { continue }
            $left = @(Get-ChildItem -LiteralPath $dir -Force | Where-Object { $_.Name -ne '__pycache__' })
            if ($left.Count -gt 0) { break }
            Remove-Item -LiteralPath $dir -Recurse -Force
        }
    }
}

# A stop before anything is changed, in the install of an update from 1.x ($script:OneX; $script:Changing is set where
# step 3 begins): the files of 1.x that the update kept in .previous are put back over this version's, the files it
# added are deleted and .previous goes, so that the installation of 1.x is as that update found it and starts as before
# (its Start-menu shortcut is left as it is). Without this, the files of this version would stay over a 1.x whose
# translation still goes through Ollama, and update.cmd -Back, this version's by then, refuses to go back to 1.x. The
# run says what it did and how to update later. $true when it put them back (or, in a dry run, would), and when it
# tried and said why it could not; $false when there is nothing of the kind to do.
function Restore-OneX {
    if ($null -eq $script:OneX -or $script:Changing) { return $false }
    $version = $script:OneX.Version
    $base = [IO.Path]::GetFullPath($PreviousFiles).TrimEnd('\') + '\'
    $kept = @(Get-ChildItem -LiteralPath $PreviousFiles -Recurse -File -Force -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName.Substring($base.Length) } | Where-Object { Test-ProgramPath $_ } | Sort-Object)
    $added = @($script:OneX.Added | Where-Object { Test-Path -LiteralPath (Join-Path $Root $_) -PathType Leaf } |
        Sort-Object)
    if ($DryRun) {
        Write-Plan ((T 'put back the {0} files of TASlation {1} kept in .previous, delete the {2} files the update added and remove .previous') -f $kept.Count, $version, $added.Count)
        return $true
    }
    $done = 0
    try {
        foreach ($rel in $kept) {
            $target = Join-Path $Root $rel
            $folder = Split-Path -Parent $target
            if (-not (Test-Path -LiteralPath $folder)) { $null = New-Item -ItemType Directory -Path $folder -Force }
            Copy-Item -LiteralPath (Join-Path $PreviousFiles $rel) -Destination $target -Force
            $done++
        }
        foreach ($rel in $added) { Remove-Item -LiteralPath (Join-Path $Root $rel) -Force }
        Remove-EmptyFolders $added
    } catch {
        Write-Host "  $(T 'error'): $($_.Exception.Message)" -ForegroundColor Red
        Write-Host ((T 'Only {0} of the {1} files of TASlation {2} were put back; the folder .previous\files still holds them all. Close what uses this folder and copy them over it.') -f $done, $kept.Count, $version) -ForegroundColor Red
        return $true
    }
    # (a .previous that stays holds what is in place now: harmless, and 1.x's next update replaces it)
    Remove-Item -LiteralPath $Previous -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host ((T 'The files of TASlation {0} that the update had replaced are put back from the folder .previous, and the files it added are deleted.') -f $version)
    Write-Host (T 'To update it later, run update.cmd yourself and answer its questions.')
    return $true
}

function Find-OllamaExe {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $user = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
    if (Test-Path -LiteralPath $user) { return $user }
    return $null
}

function Test-OllamaServer {
    try {
        $null = Invoke-RestMethod -Uri "$OllamaUrl/api/version" -TimeoutSec 3 -UseBasicParsing
        return $true
    } catch { return $false }
}

# $null when the server does not answer, else the installed model names.
function Get-OllamaModels {
    try {
        $tags = Invoke-RestMethod -Uri "$OllamaUrl/api/tags" -TimeoutSec 5 -UseBasicParsing
        return @($tags.models | ForEach-Object { $_.name })
    } catch { return $null }
}

# The models in Ollama's model folder ($OllamaStore), by the names Ollama gives them, from its manifests: what Ollama
# has while its server does not run. Ollama keeps them as <registry>\<namespace>\<model>\<tag> in two folders:
# manifests (its library is registry.ollama.ai\library there) and, since Ollama 0.40, manifests-v2 (ollama.com\library),
# where a model made with `ollama create` goes. Nothing when there is neither.
function Get-StoredModels {
    $store = $OllamaStore
    $names = @()
    foreach ($kind in 'manifests', 'manifests-v2') {
        $manifests = Join-Path $store $kind
        if (-not (Test-Path -LiteralPath $manifests)) { continue }
        foreach ($file in @(Get-ChildItem -LiteralPath $manifests -Recurse -File -ErrorAction SilentlyContinue)) {
            $parts = @($file.FullName.Substring($manifests.Length).TrimStart('\') -split '\\')
            if ($parts.Count -ne 4) { continue }
            $own = $parts[0] -eq 'registry.ollama.ai' -or $parts[0] -eq 'ollama.com'
            $name = "$($parts[0])/$($parts[1])/$($parts[2])"
            if ($own -and $parts[1] -eq 'library') { $name = $parts[2] }
            elseif ($own) { $name = "$($parts[1])/$($parts[2])" }
            $names += "${name}:$($parts[3])"
        }
    }
    $names | Select-Object -Unique
}

function Test-HasModel([object[]]$Installed, [string]$Name) {
    foreach ($m in $Installed) {
        if ($m -eq $Name -or $m -eq "${Name}:latest") { return $true }
    }
    return $false
}

# The record of the translation models (taslation/translator_install.py RECORD_FILE, in the data folder): the models
# TASlation 1.x installed into Ollama are the names of its table "installed" (none without the record or the table).
function Get-RecordedModels {
    $path = Join-Path (Get-StateDir) 'translator_models.json'
    if (-not (Test-Path -LiteralPath $path)) { return @() }
    try {
        $record = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
        if (-not $record.installed) { return @() }
        return @($record.installed.PSObject.Properties | ForEach-Object { $_.Name })
    } catch { return @() }
}

# The record without *Name* in its table "installed" (the model is gone from Ollama), written back as UTF-8 without a
# byte order mark, as Python reads it; the table goes with its last name.
function Remove-RecordedModel([string]$Name) {
    $path = Join-Path (Get-StateDir) 'translator_models.json'
    if (-not (Test-Path -LiteralPath $path)) { return }
    try {
        $record = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
        if (-not $record.installed) { return }
        $record.installed.PSObject.Properties.Remove($Name)
        if (@($record.installed.PSObject.Properties).Count -eq 0) { $record.PSObject.Properties.Remove('installed') }
        [IO.File]::WriteAllText($path, ($record | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding $false))
    } catch { Write-Detail ((T 'the record of the translation models could not be written: {0}') -f "$_") }
}

# TASlation's own models in Ollama, which the migration removes: PLaMo (a name only TASlation gives) and the ones its
# record says 1.x installed; a model of the same name that 1.x did not install is the person's and stays. *Listed*:
# what Ollama has (its server's list, or its model folder's).
function Get-OurOllamaModels([object[]]$Listed) {
    $ours = @()
    foreach ($name in @(@($PlamoName) + @(Get-RecordedModels) | Select-Object -Unique)) {
        if ($name -and (Test-HasModel $Listed $name)) { $ours += $name }
    }
    return $ours
}

function Get-UserEnv([string]$Name) { return [Environment]::GetEnvironmentVariable($Name, 'User') }
function Set-UserEnv([string]$Name, [string]$Value) { [Environment]::SetEnvironmentVariable($Name, $Value, 'User') }

# A variable TASlation 1.x's install set for this user (its *Marker* says so) cleared while it still has 1.x's *Value*;
# one changed since is the person's and stays. The marker goes either way.
function Clear-OldSetting([string]$Marker, [string]$Name, [string]$Value) {
    if (-not (Test-Path -LiteralPath $Marker)) { return }
    $now = Get-UserEnv $Name
    if ($DryRun) {
        if ($now -eq $Value) {
            Write-Plan ((T 'clear {0}={1} for this user, and delete {2}') -f $Name, $Value, $Marker)
        } else {
            Write-Plan ((T 'delete {0} ({1} is not {2}: left as it is)') -f $Marker, $Name, $Value)
        }
        return
    }
    if ($now -eq $Value) {
        Set-UserEnv $Name $null
        Write-Ok ((T 'cleared {0}={1}, which TASlation 1.x had set for Ollama') -f $Name, $Value)
    } elseif ($now) {
        Write-Detail ((T '{0} is {1}, not {2}: it is yours and stays') -f $Name, $now, $Value)
    }
    Remove-Item -LiteralPath $Marker -Force -ErrorAction SilentlyContinue
}

# Whether Ollama's server answers within $OllamaStartWaitS seconds of being started. The time counts, not the tries:
# asking an address nobody listens on takes Windows about 2 s, and on the install check's runner 30 tries took 90 s.
function Wait-OllamaServer {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    while ($clock.Elapsed.TotalSeconds -lt $OllamaStartWaitS) {
        Start-Sleep -Seconds 1
        if (Test-OllamaServer) { return $true }
    }
    return $false
}

# `ollama serve` itself in a hidden window (never Ollama's app: its first start would make Ollama start with Windows);
# the process, $null when it did not start. It is told not to use Ollama's cloud features (OLLAMA_NO_CLOUD=1, in this
# process's environment for the start alone, which the server inherits): without it, Ollama's server asks ollama.com
# by itself at its start. Its process object holds the process from its start (Start-HeldProcess), so that its
# number names it until it is stopped (Start-OwnOllama, Open-HeldProcess).
function Start-HiddenServe([string]$Exe) {
    $before = $env:OLLAMA_NO_CLOUD
    try {
        $env:OLLAMA_NO_CLOUD = '1'
        return (Start-HeldProcess $Exe 'serve' -Hidden)
    } catch {
        Write-Detail ((T 'ollama serve did not start: {0}') -f (Get-InnermostMessage $_))
        return $null
    } finally {
        $env:OLLAMA_NO_CLOUD = $before
    }
}

# Ollama's server for `ollama rm`, when it does not answer (the ollama command would start Ollama's app instead):
# started by this run (Start-HiddenServe) and stopped again once the models are removed (Stop-OwnOllama), so that the
# run leaves Ollama as it found it. Whether the server answers.
function Start-OwnOllama([string]$Exe) {
    if (Test-OllamaServer) { return $true }
    Write-Info (T 'Starting Ollama to remove TASlation''s models from it; it is stopped again afterwards.')
    $script:OwnServer = Start-HiddenServe $Exe
    $script:OwnServerHeld = $null
    if ($null -ne $script:OwnServer) { $script:OwnServerHeld = Open-HeldProcess ([long]$script:OwnServer.Id) }
    if ($null -ne $script:OwnServer -and (Wait-OllamaServer)) { return $true }
    Stop-OwnOllama
    return $false
}

# The server Start-OwnOllama started, stopped with the processes it started (Stop-ProcessTree: the process held since
# its start, and its start then); nothing when it started none.
function Stop-OwnOllama {
    if ($null -eq $script:OwnServer) { return }
    if ($null -ne $script:OwnServerHeld) {
        Stop-ProcessTree $script:OwnServerHeld.Process $script:OwnServerHeld.Started
        try { $script:OwnServerHeld.Process.Dispose() } catch { }
    }
    $script:OwnServer = $null
    $script:OwnServerHeld = $null
}

# The values of the Run key (name and command), which Windows runs at sign-in.
function Get-RunValues {
    try { $key = Get-Item -LiteralPath $RunKey -ErrorAction Stop } catch { return }
    foreach ($name in @($key.GetValueNames())) {
        if ($name) { [pscustomobject]@{ Name = $name; Data = [string]$key.GetValue($name) } }
    }
}
function Set-RunValue([string]$Name, [string]$Data) {
    if (-not (Test-Path -LiteralPath $RunKey)) { $null = New-Item -Path $RunKey -Force }
    Set-ItemProperty -LiteralPath $RunKey -Name $Name -Value $Data -ErrorAction Stop
}

# What 1.x's install removed of Ollama's start with Windows, as $AutostartMarker lists it: Kind 'shortcut' (Name: the
# shortcut's path, Data: what it pointed to) or 'run' (Name, Data: the Run key's value). Nothing without the marker.
function Read-AutostartMarker {
    if (-not (Test-Path -LiteralPath $AutostartMarker)) { return }
    foreach ($line in @(Get-Content -LiteralPath $AutostartMarker -Encoding UTF8)) {
        $parts = @($line -split "`t")
        if ($parts.Count -ge 2 -and $parts[0] -eq 'shortcut') {
            $target = ''
            if ($parts.Count -ge 3) { $target = $parts[2] }
            [pscustomobject]@{ Kind = 'shortcut'; Name = $parts[1]; Data = $target }
        } elseif ($parts.Count -ge 3 -and $parts[0] -eq 'run') {
            [pscustomobject]@{ Kind = 'run'; Name = $parts[1]; Data = ($parts[2..($parts.Count - 1)] -join "`t") }
        }
    }
}

# One shortcut of Ollama's start with Windows put back at *Path*: a copy of the one Ollama's app itself copies there
# (lib\Ollama.lnk beside the app), else a shortcut to *App*. Whether it is there now.
function Restore-OllamaShortcut([string]$Path, [string]$App) {
    if (Test-Path -LiteralPath $Path) { return $true }
    if (-not $App) { return $false }
    try {
        $template = Join-Path (Split-Path -Parent $App) 'lib\Ollama.lnk'
        if (Test-Path -LiteralPath $template) {
            Copy-Item -LiteralPath $template -Destination $Path -ErrorAction Stop
        } else {
            $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut($Path)
            $lnk.TargetPath = $App
            $lnk.WorkingDirectory = (Split-Path -Parent $App)
            $lnk.Save()
        }
        return (Test-Path -LiteralPath $Path)
    } catch { return $false }
}

# An Ollama that stays starts with Windows again as it did before 1.x's install removed that after the person's yes
# ($AutostartMarker): each shortcut and Run value the marker lists is put back, unless something is there under its
# name now. The marker goes once all is back.
function Restore-OllamaAutostart([string]$OllamaExe) {
    $before = @(Read-AutostartMarker)
    if ($before.Count -eq 0) {
        if (-not $DryRun) { Remove-Item -LiteralPath $AutostartMarker -Force -ErrorAction SilentlyContinue }
        return
    }
    if ($DryRun) {
        # (uninstall.ps1's texts: Read-AutostartMarker gives only these two kinds)
        foreach ($entry in $before) {
            if ($entry.Kind -eq 'shortcut') {
                Write-Plan ((T 'put back Ollama''s start with Windows: shortcut {0}') -f $entry.Name)
            } else {
                Write-Plan ((T 'put back Ollama''s start with Windows: run {0}') -f $entry.Name)
            }
        }
        return
    }
    $app = Join-Path (Split-Path -Parent $OllamaExe) 'ollama app.exe'
    if (-not (Test-Path -LiteralPath $app)) { $app = $null }
    $all = $true
    $names = @(Get-RunValues | ForEach-Object { $_.Name })
    foreach ($entry in $before) {
        if ($entry.Kind -eq 'shortcut') {
            $target = $entry.Data
            if (-not $target -or -not (Test-Path -LiteralPath $target)) { $target = $app }
            if (-not (Restore-OllamaShortcut $entry.Name $target)) { $all = $false }
        } elseif ($names -notcontains $entry.Name) {
            try { Set-RunValue $entry.Name $entry.Data } catch { $all = $false }
        }
    }
    if ($all) {
        Write-Ok (T 'Ollama starts with Windows again, as it did before TASlation 1.x''s install')
        Remove-Item -LiteralPath $AutostartMarker -Force -ErrorAction SilentlyContinue
    } else {
        Write-Warn (T 'Ollama''s start with Windows, which TASlation 1.x''s install had removed, could not be put back. To have Ollama start with Windows again: press Win+R, type shell:startup, and put a shortcut to "ollama app.exe" (in Ollama''s folder) there.')
    }
}

# The move from TASlation 1.x, which translated through Ollama, once the translation program and model are in place:
# * TASlation's own models (*OurModels*: Get-OurOllamaModels) removed from Ollama with `ollama rm`, through the Ollama
#   installed (its server started for that when it does not answer, and stopped again); a model that is not removed
#   is said, and the run goes on;
# * the variables 1.x set for this user cleared, each only while it still has 1.x's value (Clear-OldSetting);
# * Ollama uninstalled with winget when 1.x's install installed it ($OllamaMarker) or after the person's yes
#   (*RemoveOllama*); an Ollama that stays gets its start with Windows back (Restore-OllamaAutostart), and after the
#   person's no (*KeepOllama*) $KeptMarker keeps the question from coming again.
# Ollama's model folder itself is never deleted here.
function Invoke-Migration([string]$OllamaExe, [string[]]$OurModels, [bool]$RemoveOllama, [bool]$KeepOllama) {
    $ollamaOurs = Test-Path -LiteralPath $OllamaMarker
    if ($OurModels.Count -gt 0 -and $OllamaExe) {
        if ($DryRun) {
            foreach ($name in $OurModels) {
                Write-Plan ((T '{0} (with ollama serve started in a hidden window first when nothing answers, and stopped again)') -f "ollama rm $name")
            }
        } else {
            $answers = Start-OwnOllama $OllamaExe
            foreach ($name in $OurModels) {
                $code = 1
                if ($answers) { $code = (Invoke-Captured $OllamaExe @('rm', $name)).Code }
                if ($code -eq 0) {
                    Write-Ok ((T 'removed TASlation''s model {0} from Ollama') -f $name)
                    Remove-RecordedModel $name
                } elseif (-not $answers) {
                    Write-Warn ((T 'TASlation''s model {0} could not be removed from Ollama: Ollama''s server did not answer. To remove it yourself: ollama rm {0}') -f $name)
                } else {
                    Write-Warn ((T 'TASlation''s model {0} could not be removed from Ollama (exit code {1}). To remove it yourself: ollama rm {0}') -f $name, $code)
                }
            }
            Stop-OwnOllama  # the run leaves Ollama as it found it
        }
    } elseif ($OurModels.Count -gt 0) {
        Write-Info ((T 'Ollama is not installed any more; TASlation''s models in its model folder ({0}) can be deleted by hand.') -f $OllamaStore)
    }
    Clear-OldSetting $KvMarker 'OLLAMA_KV_CACHE_TYPE' $KvCacheValue
    Clear-OldSetting $CacheRamMarker 'LLAMA_ARG_CACHE_RAM' $CacheRamValue
    if (-not $OllamaExe) {
        # (it went meanwhile: nothing of it is left to undo)
        if (-not $DryRun) { foreach ($m in @($OllamaMarker, $AutostartMarker)) { Remove-Item -LiteralPath $m -Force -ErrorAction SilentlyContinue } }
        return
    }
    if ($ollamaOurs -or $RemoveOllama) {
        if ($DryRun) {
            $uninstall = 'winget ' + ($OllamaUninstallArgs -join ' ')
            Write-Plan ((T '{0}, then delete {1} and {2}') -f $uninstall, $OllamaMarker, $AutostartMarker)
            return
        }
        $winget = Get-Command winget -ErrorAction SilentlyContinue
        if (-not $winget) {
            Write-Warn (T 'Ollama could not be uninstalled: winget is not available. Remove it in Settings > Apps > Installed apps.')
            return
        }
        Write-Info (T 'Uninstalling Ollama.')
        $code = Invoke-Console $winget.Source $OllamaUninstallArgs
        if ($code -eq 0) {
            Write-Ok (T 'Ollama uninstalled')
            foreach ($m in @($OllamaMarker, $AutostartMarker)) { Remove-Item -LiteralPath $m -Force -ErrorAction SilentlyContinue }
        } else {
            Write-Warn ((T 'Ollama could not be uninstalled (winget''s exit code {0}). Remove it in Settings > Apps > Installed apps, or run install.cmd again.') -f $code)
        }
        return
    }
    Restore-OllamaAutostart $OllamaExe
    if ($KeepOllama) {
        if ($DryRun) {
            Write-Plan ((T 'write {0} (the question about Ollama is not asked again)') -f $KeptMarker)
        } else {
            # (the marker's own line is no text for a person, and stays English)
            $about = "Ollama was kept by the person's no to install.ps1's question on $(Get-Date -Format 'yyyy-MM-dd'): not asked again."
            try {
                Set-Content -LiteralPath $KeptMarker -Value $about -Encoding UTF8
            } catch { Write-Detail ((T 'no marker: {0}') -f "$_") }
        }
    }
}

function Get-FreeGB([string]$Path) {
    try {
        $rootPath = [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Path))
        $drive = New-Object System.IO.DriveInfo($rootPath)
        return [math]::Round($drive.AvailableFreeSpace / 1GB, 1)
    } catch { return $null }
}

function Get-DriveName([string]$Path) {
    try { return [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Path)).TrimEnd('\') } catch { return '?' }
}

function Test-LongPathsEnabled {
    try {
        $key = 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem'
        return ((Get-ItemProperty -LiteralPath $key -Name LongPathsEnabled -ErrorAction Stop).LongPathsEnabled -eq 1)
    } catch { return $false }
}

# Folders right inside this one that hold a whole other copy: what an update copied in one level too deep.
function Find-NestedCopies {
    return @(Get-ChildItem -LiteralPath $Root -Directory -Force -ErrorAction SilentlyContinue | Where-Object {
        (Test-Path -LiteralPath (Join-Path $_.FullName 'install.ps1')) -and (Test-Path -LiteralPath (Join-Path $_.FullName 'pyproject.toml'))
    } | ForEach-Object { $_.Name })
}

# The version, and the date of the program files, which tells an update that took from one that did not: the newest
# file of the whole package, as Help > About and update.ps1 give it.
function Get-VersionLine {
    $version = Get-VersionText
    if (-not $version) { $version = '?' }
    $newest = Get-ChildItem -LiteralPath (Join-Path $Root 'taslation') -Filter '*.py' -File -Recurse -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if ($newest) { return ((T '{0}, files dated {1}') -f $version, $newest.LastWriteTime.ToString('yyyy-MM-dd')) }
    return $version
}

function Show-PythonWay {
    Write-Info ((T 'Install it from {0}') -f $PythonPage)
    Write-Info (T '(the 64-bit Windows installer; tick ''Add python.exe to PATH''), then run install.cmd again.')
}

# ---- the Microsoft Visual C++ v14 Redistributable (x64) ($VcRuntimeDlls), looked at as Windows' loader finds it
# Where a 64-bit program's DLLs come from when Windows takes them from its own folder: System32. A 32-bit PowerShell
# (install.cmd started by a 32-bit program) is shown SysWOW64, the 32-bit runtime's folder, under that name; it reaches
# the 64-bit System32 as Sysnative.
function Get-VcRuntimeFolder {
    $windows = $env:SystemRoot
    if (-not $windows) { $windows = [Environment]::GetFolderPath('Windows') }
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        return (Join-Path $windows 'Sysnative')
    }
    return (Join-Path $windows 'System32')
}

# The version in a file's version resource (its four numbers), or $null where there is none.
function Get-FileVersion([string]$Path) {
    try {
        $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($Path)
        if ($info.FileMajorPart -eq 0 -and $info.FileMinorPart -eq 0) { return $null }
        return (New-Object Version $info.FileMajorPart, $info.FileMinorPart, $info.FileBuildPart, $info.FilePrivatePart)
    } catch { return $null }
}

# The version of the linker that made a DLL, as its PE header has it (MajorLinkerVersion.MinorLinkerVersion): the
# toolset it was built with (14.42 for Visual Studio 2022 17.12), or $null for a file that is not there or no PE file.
function Get-LinkerVersion([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    try {
        $head = New-Object byte[] 4096
        $stream = [IO.File]::OpenRead($Path)
        try { $read = $stream.Read($head, 0, $head.Length) } finally { $stream.Dispose() }
        if ($read -lt 64 -or $head[0] -ne 0x4D -or $head[1] -ne 0x5A) { return $null }
        $pe = [BitConverter]::ToInt32($head, 0x3C)
        if ($pe -lt 0 -or $pe + 28 -gt $read -or [BitConverter]::ToUInt32($head, $pe) -ne 0x4550) { return $null }
        return [version]('{0}.{1}' -f $head[$pe + 26], $head[$pe + 27])
    } catch { return $null }
}

# The oldest runtime that serves: $VcRuntimeMin, or the toolset of the PyTorch in .venv where that is newer (its
# torch_cpu.dll, which loads most of the runtime's DLLs; Microsoft's rule asks the runtime to be at least as new).
function Get-VcRuntimeNeed {
    $need = $VcRuntimeMin
    $linked = Get-LinkerVersion (Join-Path $Venv 'Lib\site-packages\torch\lib\torch_cpu.dll')
    if ($linked -and $linked -gt $need) { $need = $linked }
    return $need
}

# The runtime where Windows' loader takes it from: State 'ok'; 'missing', a DLL not there or without a version (Missing
# names them); or 'old', one older than *Need* (Oldest: the oldest version found). Folder: where it looked.
function Get-VcRuntimeState([version]$Need) {
    $folder = Get-VcRuntimeFolder
    $missing = @()
    $oldest = $null
    foreach ($name in $VcRuntimeDlls) {
        $path = Join-Path $folder $name
        $version = $null
        if (Test-Path -LiteralPath $path -PathType Leaf) { $version = Get-FileVersion $path }
        if ($null -eq $version) { $missing += $name; continue }
        if ($null -eq $oldest -or $version -lt $oldest) { $oldest = $version }
    }
    $state = 'ok'
    if ($missing.Count -gt 0) { $state = 'missing' } elseif ($oldest -lt $Need) { $state = 'old' }
    return [pscustomobject]@{ State = $state; Missing = $missing; Oldest = $oldest; Need = $Need; Folder = $folder }
}

# The files Windows renames at its next start (PendingFileRenameOperations): where an installer found a DLL in use, it
# puts the new one in its place then, and the old one is what programs load until the restart.
function Get-PendingRenames {
    try {
        $key = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
        return @((Get-ItemProperty -LiteralPath $key -Name PendingFileRenameOperations -ErrorAction Stop).PendingFileRenameOperations)
    } catch { return @() }
}

# Whether Windows wants a restart to finish putting the runtime in place: the exit code of winget's run (*Code*) says
# so, or one of the runtime's DLLs waits to be renamed at the next start.
function Test-VcRuntimeRestart([int]$Code) {
    if ($VcRuntimeRestartCodes -contains $Code) { return $true }
    foreach ($entry in @(Get-PendingRenames)) {
        if ($entry -and $VcRuntimeDlls -contains (($entry -split '\\')[-1])) { return $true }
    }
    return $false
}

# Microsoft's way to install the runtime by hand, for a run that does not install it.
function Show-VcRuntimeWay {
    Write-Info ((T 'Install it from {0}') -f $VcRuntimeUrl)
    Write-Info ((T '(Microsoft''s installer for 64-bit Windows, linked on {0})') -f $VcRuntimePage)
}

# The virtual environment, made quietly (Invoke-Quiet): what venv printed is shown when it failed.
function New-Venv {
    $cmd = $script:basePython.Command
    $code = Invoke-Quiet $cmd[0] (@($cmd | Select-Object -Skip 1) + @('-m', 'venv', $Venv))
    if ($code -ne 0 -or -not (Test-Path -LiteralPath $VenvPy)) {
        Stop-Install ((T 'could not create the program folder (exit code {0}).') -f $code) $script:Quiet
    }
}

# Closing the window while .venv is being made leaves it without pip, and every later run would blame the network.
function Repair-Pip {
    if ((Invoke-Captured $VenvPy @('-m', 'pip', '--version')).Code -eq 0) { return }
    Write-Info (T 'The program files were left unfinished. Repairing them.')
    $null = Invoke-Captured $VenvPy @('-m', 'ensurepip', '--default-pip')
    if ((Invoke-Captured $VenvPy @('-m', 'pip', '--version')).Code -eq 0) { return }
    $script:basePython = Find-BasePython
    if ($null -eq $script:basePython) { Show-PythonWay; Stop-Install (T 'Python is missing.') }
    Remove-Item -LiteralPath $Venv -Recurse -Force
    New-Venv
    $script:torch = Get-TorchBuild
}

# ---------------------------------------------------------------- start
# The texts in this PC's language before the first line (T).
Read-InstallerTexts
Write-Host (T 'TASlation installer') -ForegroundColor Cyan
# Python puts the current folder first on its path and TASlation reads taslation.toml from it: work in this folder.
Push-Location -LiteralPath $Root
$script:WasInstalled = (Test-Path -LiteralPath $VenvPy) -and ((Get-ShortcutTarget) -ieq $VenvPyw)
$script:OneX = Get-OneXUpdate
Write-Host ('  ' + ((T 'folder: {0}') -f $Root))
if ($DryRun) { Write-Host ('  ' + (T 'DRY RUN: nothing is installed, downloaded or changed.')) -ForegroundColor DarkYellow }
Write-Host ('  ' + (T 'The questions come first. After them you can leave it running.'))

# 1. this computer and the questions: nothing is downloaded before the last answer ---------------------------------
Write-Step (T 'This computer')
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
    Stop-Install (T 'TASlation runs on Windows 10 or 11 (window capture and page turning use Win32).')
}
if (-not [Environment]::Is64BitOperatingSystem) { Stop-Install (T 'a 64-bit Windows is needed (PyTorch has no 32-bit build).') }
Write-Ok ((T 'Windows {0}, 64-bit') -f [Environment]::OSVersion.Version.ToString())
if (-not (Test-Path -LiteralPath (Join-Path $Root 'pyproject.toml'))) {
    Stop-Install (T 'pyproject.toml is not next to this script; unpack the whole ZIP of TASlation and run install.cmd in that folder.')
}
if ($Root.Length -gt $MaxRootLength -and -not (Test-Path -LiteralPath $VenvPy) -and -not (Test-LongPathsEnabled)) {
    Stop-Install ((T 'this folder''s path is too long ({0} characters; {1} fit). Move the folder somewhere shorter, such as C:\TASlation.') -f $Root.Length, $MaxRootLength)
}
foreach ($name in (Find-NestedCopies)) {
    Write-Warn ((T 'The folder {0} inside this one holds another copy of TASlation, which is not the one installed. To update from it: run update.cmd and give it the folder {0} (or copy the files inside {0} over this folder, choose Replace and run install.cmd), then delete {0}.') -f $name)
}

# The first question: the language decides the translation model, and so which licence is asked about further on.
$offeredLanguage = Get-TargetLanguage
$language = Select-TargetLanguage $offeredLanguage

# Whether TASlation may look for a new version when it starts (update_check): asked once per installation, the answer
# kept in taslation.toml after step 4, and a file that has one already is not asked again. Enter is no, and -Yes does
# not answer it: only a person does, and a run without one keeps nothing (the window's default is off).
$updateAnswer = $null
$updateAsked = $false
$updateSet = Get-UpdateCheck
if (@('off', 'daily') -contains $updateSet) {
    Write-Detail ((T 'update_check is set already ({0} in {1}); not asked') -f $updateSet, (Get-SettingsFile))
} else {
    $updateAsked = $true
    Write-Host ''
    Write-Info (T 'TASlation can look for a new version when it starts, at most once a day.')
    Write-Info (T 'It then asks GitHub for one small file. Nothing about you or your books is sent;')
    Write-Info (T 'GitHub sees your IP address and the time, as any site you open does.')
    Write-Info (T 'Tools > System... in TASlation can change this later; Help > Check for updates... asks only when you choose it.')
    $wantCheck = Confirm-Choice (T 'Look for a new version when TASlation starts?') -PersonOnly
    if ($Interactive -and -not $Yes -and -not $DryRun) {
        $updateAnswer = 'off'
        if ($wantCheck) { $updateAnswer = 'daily' }
    }
}

# The OCR models' licence comes before anything is installed: without them TASlation cannot read pages, so a no ends
# the run here with nothing done (Stop-Declined). An install from before the three keeps reading with the one it has,
# so there a no only leaves the other two out; one whose third reader is the earlier manga-ocr-base-CPT-flex (an update)
# keeps reading with its three, so there a no only leaves the new third reader, manga-ocr-base-CPT, out. -Yes does not
# agree: a licence takes a person (an automated check's variable is that person's agreement: Get-LicenceConsent). Every
# other no after which TASlation could not work (Python, the translation model and PLaMo's licence) stops the run the
# same way, before any download.
$models = Get-ModelsDir
$ocrReady = Test-OcrModel $models.Path
if (-not $ocrReady) {
    Write-Host ''
    Write-Info (T 'TASlation reads pages with three OCR models (about 700 MB in all):')
    Write-Info '  manga-ocr-charspot-small, manga-ocr-nar-small, manga-ocr-base-CPT'
    Write-Info (T 'All three are free for NON-COMMERCIAL use only. Their licence is CC BY-NC-SA 4.0:')
    Write-Info "  $OcrLicenceUrl"
    Write-Info (T 'TASlation itself is MIT, but it cannot read pages without these models.')
    $licenceQuestion = (T 'Do you agree to the terms of the OCR models?')
    $ocrConsent = Get-LicenceConsent $OcrConsentVar $OcrConsentText
    $ocrAgreed = $true
    if ($ocrConsent -ne 'unset') {
        Write-LicenceConsent $licenceQuestion $ocrConsent $OcrConsentVar 'CC BY-NC-SA 4.0' @($OcrLicenceUrl)
        $ocrAgreed = $DryRun -or ($ocrConsent -eq 'agreed')
    } elseif ($DryRun) {
        Write-Info ((T '{0} {1} (dry run: would ask; counted as {2})') -f $licenceQuestion, '[y/N]', 'y')
    } elseif ($Yes) {
        Write-Info ((T '{0} [y/N] (-Yes does not agree to a licence; run install.cmd and answer it yourself)') -f $licenceQuestion)
        $ocrAgreed = $false
    } else {
        $ocrAgreed = Confirm-Choice $licenceQuestion
    }
    if (-not $ocrAgreed) {
        if (Test-EarlierOcrModels $models.Path) {
            Write-Info (T 'TASlation goes on reading with the models it has. To agree later, run install.cmd again.')
            $ocrReady = $true
        } elseif (Test-FirstOcrModel $models.Path) {
            Write-Info (T 'TASlation goes on reading with the one model it has. To agree later, run install.cmd again.')
            $ocrReady = $true
        } else {
            Stop-Declined (T 'Installation stopped: TASlation cannot read pages without the OCR models.') (T 'Nothing was installed. To agree later, run install.cmd again.')
        }
    }
}

# The GPU, and the PyTorch the program files get for it (Get-TorchPlan): no question, but said before any download.
$nvidiaGpus = @(Get-NvidiaGpus)
$gpu = Get-NvidiaGpu $nvidiaGpus
if ($gpu) {
    $shown = $gpu.Name
    if ($gpu.MemoryMb) { $shown += ", $($gpu.MemoryMb) MiB" }
    if ($gpu.DriverText) { $shown += ', ' + ((T 'driver {0}') -f $gpu.DriverText) }
    Write-Ok ((T 'NVIDIA GPU: {0}') -f $shown)
}
$torch = Get-TorchBuild
$torchPlan = Get-TorchPlan $torch $gpu $FromUpdate
Show-TorchPlan $torchPlan $gpu
# ... and the translation program's build for it: Vulkan's with an NVIDIA GPU or another maker's (Windows' list of
# display adapters, asked only without an NVIDIA GPU), else the CPU build
$vulkanGpu = $null
$adapters = @()
if (-not $gpu) { $adapters = @(Get-DisplayAdapters); $vulkanGpu = Get-VulkanGpu $adapters }
$engineChoice = Select-EngineVariant $gpu $vulkanGpu
Show-EngineChoice $engineChoice
# Without an NVIDIA GPU, an Intel Arc GPU or an AMD GPU of $AmdRocmFamilies among them: the one question on an
# EXPERIMENTAL build of PyTorch for it (Request-IntelBuild, Request-AmdBuild; with both, one of them:
# Select-ExperimentalBuild); a no, or no question, leaves everything as it was
$intelBuild = $false
$amdBuild = $null
$experimentalBuild = Select-ExperimentalBuild (Get-AmdRocmGpu $adapters) (Get-IntelArcGpu $adapters)
if ($experimentalBuild -eq 'rocm') { $amdBuild = Request-AmdBuild $torch $gpu $adapters $FromUpdate }
elseif ($experimentalBuild -eq 'xpu') { $intelBuild = Request-IntelBuild $torch $gpu $adapters $FromUpdate }
if ($intelBuild -or $amdBuild) { $torchPlan = Get-TorchPlan $torch $gpu $FromUpdate $intelBuild $amdBuild }

# The layout and inpainting models are a person's choice too, and a no leaves TASlation as it was before them. Where
# TASlation will run on this GPU it uses both by default (art_erase and detect_model "auto") - PyTorch's GPU build, or
# the translation program's Vulkan build with a GPU of any maker, through whose libraries the models run too -, so Enter
# means yes there; elsewhere it means no: without a GPU the layout model is not used by default (it would slow every page's first line
# on the processor) and LaMa only fills in after the page is shown. Without a console it is no all the same, and -Yes
# does not answer it: nobody agreed.
$pageReady = Test-PageModels $models.Path
if (-not $pageReady) {
    $pageDefault = [bool]$torchPlan.UsesGpu -or $engineChoice.Variant -eq 'vulkan'
    $pageHint = '[y/N]'
    if ($pageDefault) { $pageHint = '[Y/n]' }
    Write-Host ''
    Write-Info (T 'Two more models find lettering on the drawing and take it out (about 360 MB in all):')
    Write-Info (T '  comic-text-and-bubble-detector is tagged Apache-2.0, the inpainting model LaMa MIT.')
    Write-Info (T 'Neither says where its training images come from. TASlation works without them, as it did before them.')
    if ($pageDefault) { Write-Info (T 'With this computer''s GPU TASlation uses both models by default, so Enter here means yes.') }
    $pageQuestion = (T 'Download these two models?')
    if ($DryRun) {
        Write-Info ((T '{0} {1} (dry run: would ask; counted as {2})') -f $pageQuestion, $pageHint, 'y')
    } elseif ($Yes -or -not (Confirm-Choice $pageQuestion $pageDefault)) {
        if ($Yes) {
            Write-Info ((T '{0} {1} (-Yes does not answer this; run install.cmd and answer it yourself)') -f $pageQuestion, $pageHint)
        }
        Write-Info (T 'They are left out. To add them later, run install.cmd again.')
        $pageReady = $true
    }
}

$winget = Get-Command winget -ErrorAction SilentlyContinue
$basePython = $null
$wantPython = $false
$venvInfo = $null
if (Test-Path -LiteralPath $VenvPy) {
    $venvInfo = Get-PythonInfo @($VenvPy)
    if ($null -eq $venvInfo) {
        Stop-Install ((T '.venv exists but its Python does not run. Delete the folder {0} (or run uninstall.cmd) and run install.cmd again.') -f $Venv)
    }
    if ($venvInfo.Version -lt $MinPython) {
        Stop-Install ((T '.venv was made with Python {0}; TASlation needs {1} or newer. Delete {2} and run install.cmd again.') -f $venvInfo.Version, $MinPython, $Venv)
    }
    Write-Ok ((T 'program files found (Python {0})') -f $venvInfo.Version)
} else {
    $basePython = Find-BasePython
    if ($null -eq $basePython) {
        Write-Info ((T 'Python {0} or newer was not found.') -f $MinPython)
        Write-Detail ((T 'tried ''py -3'', ''python'' and {0}') -f $PythonUserExe)
        if ($winget) { Write-Info (T 'It is installed with winget, the package manager of Windows: a Y also accepts the terms winget shows for it.') }
        if (-not $winget) { Show-PythonWay; Stop-Install (T 'Python is missing.') }
        $wantPython = Confirm-Choice (T 'Install Python 3.13 now (about 30 MB to download; it stays after an uninstall)?') $true
        if (-not $wantPython) {
            Show-PythonWay
            Stop-Declined (T 'Installation stopped: TASlation cannot run without Python.') (T 'Nothing was installed. To install it later, run install.cmd again: it asks again.')
        }
        $basePython = [pscustomobject]@{ Command = @($PythonUserExe); Version = [version]'3.13'; Exe = $PythonUserExe }
    } else {
        Write-Ok ((T 'Python {0} found') -f $basePython.Version)
        Write-Detail "$($basePython.Command -join ' '): $($basePython.Exe)"  # (a command and its program: no words)
    }
}

# The Microsoft Visual C++ v14 Redistributable (x64), which PyTorch and the translation program load from Windows:
# asked for as Python is, where it is missing or older than they need, and installed after the last question (at the
# end of step 2, while the person who answered is there for Windows' own question); where it serves, nothing is said.
$vcName = (T 'Microsoft Visual C++ v14 Redistributable (x64)')
$vcNeed = Get-VcRuntimeNeed
$vcRuntime = Get-VcRuntimeState $vcNeed
$wantVcRuntime = $false
$vcRestart = $false
if ($vcRuntime.State -ne 'ok') {
    if ($vcRuntime.State -eq 'missing') {
        Write-Info ((T 'TASlation needs the {0}, and this computer does not have it.') -f $vcName)
        Write-Detail ((T '{0} not found in {1}') -f ($vcRuntime.Missing -join ', '), $vcRuntime.Folder)
    } else {
        Write-Info ((T 'TASlation needs the {0} in version {1} or newer, and this computer has version {2}.') -f $vcName, $vcNeed, $vcRuntime.Oldest)
    }
    if (-not $winget) {
        Show-VcRuntimeWay
        if ($vcRuntime.State -eq 'missing') { Stop-Install ((T 'the {0} is missing.') -f $vcName) }
        Stop-Install ((T 'the {0} is too old.') -f $vcName)
    }
    Write-Info (T 'It is installed with winget for the whole computer, so Windows asks for your permission; a Y also accepts the terms winget shows for it.')
    $wantVcRuntime = Confirm-Choice ((T 'Install the {0} now (about 19 MB to download; it stays after an uninstall)?') -f $vcName) $true
    if (-not $wantVcRuntime) {
        Show-VcRuntimeWay
        Stop-Declined ((T 'Installation stopped: TASlation cannot run without the {0}.') -f $vcName) (T 'Nothing was installed. To install it later, run install.cmd again: it asks again.')
    }
}

# what is already there: the translation program and the translation model
$pin = Read-EnginePin
if ($null -eq $pin) {
    Stop-Install (T 'engine-pin.json, which names the translation program to install, is missing or cannot be read. Unpack the whole ZIP of TASlation again and run install.cmd.')
}
# the build chosen in step 1 (on a driver too old for it, the translation program runs on the processor, which the
# final check says)
$engineVariant = $engineChoice.Variant
$engineFiles = @(Get-EngineFiles $pin $engineVariant)
if ($engineFiles.Count -eq 0) {
    Stop-Install ((T 'engine-pin.json names no {0} build of the translation program. Unpack the whole ZIP of TASlation again.') -f $engineVariant)
}
# ... and, for GPUs it is made for, TASlation's build of one of its files (Select-EngineBuild; '' for none): no
# question, but said
$engineBuild = Select-EngineBuild $pin $engineVariant $nvidiaGpus
$engineBuildGB = 0.0
$engineBuildDll = ''
if ($engineBuild) {
    $built = Get-JsonField (Get-JsonField $pin 'gpu_builds') $engineBuild
    $engineBuildGB = [math]::Round([double](Get-JsonField $built 'bytes') / 1e9, 2)
    $engineBuildDll = [string](Get-JsonField $built 'dll')
}
$engineDownloadGB = [math]::Round((($engineFiles | Measure-Object -Property bytes -Sum).Sum) / 1e9 + $engineBuildGB, 2)
$engine = Get-EngineState $pin $engineVariant $engineBuild
$engineShown = "llama.cpp $($pin.tag), $engineVariant"  # (names: the release and the build)
if ($engine.Switch) { $engineDownloadGB = $engineBuildGB }  # (the release is there: its one file alone comes)
if ($engineBuild -and -not $engine.Current) {
    Write-Info ((T 'One file of the translation program, {0}, comes from TASlation''s own build of llama.cpp {1}, from TASlation''s releases on GitHub (about {2:N2} GB); every other file is llama.cpp''s.') -f $engineBuildDll, $pin.tag, $engineBuildGB)
}
if ($engine.Current) {
    Write-Ok ((T 'translation program found (llama.cpp {0}, {1})') -f $engine.Tag, $engine.Variant)
    if ($engine.Build -and $engine.Variant -eq $engineVariant) {
        Write-Detail ((T 'its {0} is TASlation''s build for this GPU ({1})') -f $engineBuildDll, $engine.Build)
    }
} else {
    if ($engine.Switch) {
        Write-Detail ((T 'the engine folder holds llama.cpp {0} ({1})') -f $engine.Tag, $engine.Variant)
    } else {
        if ($engine.Exe) {
            Write-Info ((T 'The translation program is replaced by the one this version names ({0}).') -f $engineShown)
            Write-Detail ((T 'the engine folder holds llama.cpp {0} ({1})') -f $engine.Tag, $engine.Variant)
        }
        Write-Info ((T 'The translation program (llama.cpp''s server, MIT licence) is downloaded from llama.cpp''s releases on GitHub: {0}, about {1:N2} GB.') -f $engineShown, ($engineDownloadGB - $engineBuildGB))
    }
    # a server of it that runs holds its files: one TASlation left running goes, one that TASlation uses stops the run
    # (not where only TASlation's build of one file would come: the release there stays as it is then, which
    # setup_models.py says in one line)
    if ($engine.Exe -and @(Get-FolderProcesses $EngineDir).Count -gt 0) {
        if ($DryRun) {
            Write-Plan ((T 'stop the translation program TASlation left running ({0}), or stop here while TASlation uses it') -f $EngineDir)
        } else {
            $null = Stop-LeftEngines
            if (-not $engine.Switch -and @(Get-FolderProcesses $EngineDir).Count -gt 0) {
                Stop-Install ((T 'the translation program in {0} is running (TASlation uses it). Close TASlation and run install.cmd again.') -f $EngineDir)
            }
        }
    }
}
$model = Get-Translator $language.Name
$modelPresent = Test-ModelFile $models.Path $model

$wantModel = $false
$plamoAgreedWhere = 'install'  # where the agreement to PLaMo's licence was given, as setup_models.py records it
if ($modelPresent) {
    Write-Ok ((T 'translation model {0} found') -f $model.Shown)
} elseif ($model.Kind -eq 'qwen') {
    $wantModel = Confirm-Choice ((T 'Download the translation model {0} for {1} now (about {2:N1} GB)?') -f $model.Shown, $language.Name, $model.GB) $true
    if (-not $wantModel) {
        Stop-Declined ((T 'Installation stopped: TASlation cannot translate into {0} without the translation model {1}.') -f $language.Name, $model.Shown) (T 'Nothing was installed. To install it later, run install.cmd again: it asks again.')
    }
} else {
    # PLaMo's licence takes a person, as the OCR models' does (or an automated check's variable: Get-LicenceConsent); a
    # no stops the run as the OCR models' does: TASlation cannot translate without it.
    Write-Host ''
    Write-Info ((T 'TASlation translates into {0} with PLaMo 3 Translate 2B by Preferred Networks (about 1.8 GB).') -f $language.Name)
    Write-Info (T 'Its licence is the PLaMo Community License, as revised on November 17, 2026:')
    Write-Info (T '  - personal and other non-commercial use is free, with no registration;')
    Write-Info (T '    commercial use needs registering with Preferred Networks first (article 3);')
    Write-Info (T '  - you must be 18 or older (or of age where you live), or have a parent''s or guardian''s consent')
    Write-Info (T '    (article 2);')
    Write-Info (T '  - you are responsible for having the rights to what you put into it and to what comes out of it;')
    Write-Info (T '    the licence gives no rights to other people''s works (article 9);')
    Write-Info (T '  - a translation made with it may be published without a note that it is PLaMo''s output, but one')
    Write-Info (T '    published as all or a large part of a book or another long publication must say that PLaMo')
    Write-Info (T '    was used; when you give a translation to someone or make it public for training or in a form')
    Write-Info (T '    usable for training, you must tell them that models trained on it fall under this licence')
    Write-Info (T '    (article 5);')
    Write-Info (T '  - the model comes as is, without any warranty; how you use it is your responsibility (article 7).')
    Write-Info (T 'The full licence, in English and in Japanese:')
    foreach ($u in $PlamoLicenceUrls) { Write-Info "  $u" }
    $plamoQuestion = (T 'Do you agree to the PLaMo Community License (PLaMo is then downloaded)?')
    $plamoConsent = Get-LicenceConsent $PlamoConsentVar $PlamoConsentText
    if ($plamoConsent -ne 'unset') {
        $plamoLicence = (T 'The PLaMo Community License')  # (the licence's name, as the line of the agreement says it)
        Write-LicenceConsent $plamoQuestion $plamoConsent $PlamoConsentVar $plamoLicence $PlamoLicenceUrls
        $wantModel = $DryRun -or ($plamoConsent -eq 'agreed')
        if ($plamoConsent -eq 'agreed') { $plamoAgreedWhere = $PlamoConsentVar }
    } elseif ($DryRun) {
        Write-Info ((T '{0} {1} (dry run: would ask; counted as {2})') -f $plamoQuestion, '[y/N]', 'y')
        $wantModel = $true
    } elseif ($Yes) {
        Write-Info ((T '{0} [y/N] (-Yes does not agree to a licence; run install.cmd and answer it yourself)') -f $plamoQuestion)
    } else {
        $wantModel = Confirm-Choice $plamoQuestion
    }
    if (-not $wantModel) {
        Stop-Declined ((T 'Installation stopped: TASlation cannot translate into {0} without PLaMo.') -f $language.Name) (T 'Nothing was installed. To agree later, run install.cmd again.')
    }
}

# TASlation 1.x translated through Ollama (Invoke-Migration moves such an installation over in step 6): what of it is
# here. Ollama's server is not started for a look (its model folder says what it has), and only TASlation's own
# models count (Get-OurOllamaModels).
$ollamaExe = Find-OllamaExe
$oldModels = @()
if ($ollamaExe) {
    $listed = Get-OllamaModels
    if ($null -eq $listed) { $listed = @(Get-StoredModels) }
    $oldModels = @(Get-OurOllamaModels $listed)
} else {
    $oldModels = @(Get-OurOllamaModels @(Get-StoredModels))
}
$oldMarkers = @(@($KvMarker, $CacheRamMarker, $OllamaMarker, $AutostartMarker) | Where-Object { Test-Path -LiteralPath $_ })
$migrate = ($oldModels.Count -gt 0) -or ($oldMarkers.Count -gt 0)
$removeOllama = $false
$keepOllama = $false
# The move from 1.x cannot be undone (no version from 2.0.0 on goes back to 1.x), so it is a person's choice, asked
# before anything is changed, with what it removes, the downloads it needs and their sizes for this computer: with
# anything of 1.x found here, or in the install of an update from 1.x ($script:OneX). Enter is no, -Yes and a run
# without a console are a no (TASlation 1.x's Update now runs its update.cmd in a console window, where the person
# answers), and a no stops the run with nothing changed: in an update from 1.x, its files are put back (Stop-Declined,
# Restore-OneX). A dry run shows what a yes does.
if ($migrate -or $script:OneX) {
    Write-Host ''
    Write-Info (T 'TASlation 1.x translated through Ollama. This version has its own translation program and does not use Ollama.')
    if ($oldModels.Count -gt 0) {
        Write-Info ((T 'TASlation''s own models are removed from Ollama ({0}); your other models stay.') -f ($oldModels -join ', '))
    }
    if ($ollamaExe -and (Test-Path -LiteralPath $OllamaMarker)) {
        Write-Info (T 'Ollama was installed by TASlation''s install for TASlation alone, and is uninstalled (winget uninstall Ollama.Ollama).')
    }
    Write-Info ((T 'It needs the translation program for this computer ({0}, about {1:N2} GB) and the translation model {2} (about {3:N1} GB); what is not here yet is downloaded.') -f $engineShown, $engineDownloadGB, $model.Shown, $model.GB)
    Write-Info (T 'This cannot be undone: a TASlation updated to 2.0.0 or later cannot be put back to 1.x.')
    $moveQuestion = ((T 'Update this installation of TASlation 1.x to {0}?') -f (Get-VersionText))
    if ($DryRun) {
        Write-Info ((T '{0} {1} (dry run: would ask; counted as {2})') -f $moveQuestion, '[y/N]', 'y')
    } elseif (-not (Confirm-Choice $moveQuestion -PersonOnly)) {
        Stop-Declined (T 'Installation stopped: this installation of TASlation 1.x is not updated to this version.') (T 'Nothing was installed. To install it later, run install.cmd again: it asks again.')
    }
}
# (after a yes) an Ollama that was there before 1.x's install is the person's to keep or remove
if ($migrate -and $ollamaExe -and -not (Test-Path -LiteralPath $OllamaMarker)) {
    if (Test-Path -LiteralPath $KeptMarker) {
        Write-Detail ((T 'Ollama stays: a person said no to its removal before ({0})') -f $KeptMarker)
    } else {
        Write-Info (T 'Ollama was on this computer before TASlation''s install, and other programs may use it.')
        Write-Info (T 'Its uninstaller (winget uninstall Ollama.Ollama) may also delete the models in Ollama''s model folder.')
        $removeOllama = Confirm-Choice (T 'Uninstall Ollama too?') -PersonOnly
        # a person's no is kept (the question does not come again); a run without one asked nobody
        $keepOllama = (-not $removeOllama) -and $Interactive -and -not $Yes -and -not $DryRun
    }
}

# 2. disk ------------------------------------------------------------------
Write-Step (T 'Disk space')
# the GPU build in place of the CPU build's torch; pip keeps its download in the temporary folder while it installs
$venvGB = $SizeVenvCpu
# Two parts are named as the steps that install them are titled, with those titles' texts: a key of their own would
# differ from the title's in case alone, which installer-texts.json cannot hold (ConvertFrom-Json refuses two such
# keys, and T finds a text whatever its case). In English the name stays in lower case, as the list has it.
$venvWhat = (T 'Program files')
if ($venvWhat -ceq 'Program files') { $venvWhat = 'program files' }
$modelsWhat = (T 'Reading model and fonts')
if ($modelsWhat -ceq 'Reading model and fonts') { $modelsWhat = 'reading model and fonts' }
$gpuDownload = ($torchPlan.Build -eq 'cuda' -or $torchPlan.Build -eq 'xpu' -or $torchPlan.Build -eq 'rocm') -and
               ($torchPlan.Action -ne 'keep')
$gpuBuild = $torchPlan.Cuda
if ($torchPlan.Build -eq 'xpu') { $gpuBuild = $torchPlan.Xpu }
elseif ($torchPlan.Build -eq 'rocm') { $gpuBuild = $torchPlan.Rocm }
if ($gpuDownload) {
    $venvGB = [math]::Round($SizeVenvCpu - $TorchCpuUnpackedGB + $gpuBuild.UnpackedGB, 1)
    $venvWhat = (T 'program files, GPU build')
    if ($torchPlan.Build -eq 'xpu') { $venvWhat = (T 'program files, Intel GPU build (experimental)') }
    elseif ($torchPlan.Build -eq 'rocm') { $venvWhat = (T 'program files, AMD GPU build (experimental)') }
}
# the translation program unpacked (engine-pin.json's disk_bytes for the build; its downloads come beside it below:
# the room needed while it is installed is both, an engine there being moved aside, or into .previous\engine for
# update.cmd -Back, in this folder, where it takes no more room than now)
$engineGB = Get-EngineDiskGB $pin $engineVariant ($engineDownloadGB - $engineBuildGB)
if ($engine.Switch) { $engineGB = 2 * $engineBuildGB }  # (its one file, and a new folder of links to the others)
# (What: each part's name as the list below prints it, in this PC's language)
$parts = @(
    [pscustomobject]@{ What = $venvWhat; GB = $venvGB; Where = $Venv; Present = ($torch.Kind -ne 'none' -and -not $gpuDownload); Wanted = $true },
    [pscustomobject]@{ What = $modelsWhat; GB = $SizeModels; Where = $models.Path; Present = $ocrReady
                       Wanted = $true },
    [pscustomobject]@{ What = ((T 'translation program ({0})') -f $engineShown); GB = $engineGB; Where = $EngineDir
                       Present = $engine.Current; Wanted = $true },
    [pscustomobject]@{ What = ((T 'translation model {0}') -f $model.Shown); GB = $model.GB
                       Where = (Join-Path $models.Path $TranslatorsDir); Present = $modelPresent; Wanted = $wantModel }
)
if ($wantPython) {
    $parts += [pscustomobject]@{ What = 'Python 3.13'; GB = $SizePython; Where = (Split-Path $PythonUserExe -Parent); Present = $false; Wanted = $true }
}
if ($wantVcRuntime) {
    $parts += [pscustomobject]@{ What = $vcName; GB = $SizeVcRuntime; Where = $vcRuntime.Folder; Present = $false; Wanted = $true }
}
$total = ($parts | Measure-Object -Property GB -Sum).Sum
Write-Info ((T 'TASlation takes about {0:N1} GB in all:') -f $total)
$need = @{}
$downloadGB = 0.0
foreach ($p in $parts) {
    $state = (T 'to download')
    if ($p.Present) { $state = (T 'already there') }
    elseif (-not $p.Wanted) { $state = (T 'not now') }
    Write-Info ('  ' + ((T '{0,4:N1} GB  {1} ({2})') -f $p.GB, $p.What, $state))
    Write-Detail ((T '{0} goes to {1}') -f $p.What, $p.Where)
    if ($p.Wanted -and -not $p.Present) {
        $downloadGB += $p.GB
        $d = Get-DriveName $p.Where
        if (-not $need.ContainsKey($d)) { $need[$d] = [pscustomobject]@{ GB = 0.0; Path = $p.Where } }
        $need[$d].GB += $p.GB
    }
}
if (-not $engine.Current) {
    # the translation program's downloads wait beside this folder until they are unpacked (and what comes down is its
    # download, not the size unpacked)
    $d = Get-DriveName $Root
    if (-not $need.ContainsKey($d)) { $need[$d] = [pscustomobject]@{ GB = 0.0; Path = $Root } }
    $need[$d].GB += $engineDownloadGB
    $downloadGB += $engineDownloadGB - $engineGB
    Write-Detail ((T 'its downloads wait in {0} until they are unpacked into {1}') -f
        (Join-Path $Root $EngineWork[0]), (Join-Path $Root $EngineWork[1]))
}
if ($gpuDownload) {
    $temp = [IO.Path]::GetTempPath()
    $d = Get-DriveName $temp
    if (-not $need.ContainsKey($d)) { $need[$d] = [pscustomobject]@{ GB = 0.0; Path = $temp } }
    $need[$d].GB += $gpuBuild.DownloadGB
    Write-Detail ((T 'the GPU build''s download waits in {0} while pip installs it') -f $temp)
}
$tooFull = @()
if ($need.Count -eq 0) {
    Write-Ok (T 'nothing new to store')
} else {
    foreach ($d in $need.Keys) {
        $free = Get-FreeGB $need[$d].Path
        if ($null -eq $free) {
            Write-Info ((T '{0} about {1:N1} GB needed; free space unknown') -f $d, $need[$d].GB)
        } elseif ($free -lt $need[$d].GB) {
            $tooFull += ((T '{0} has {1:N1} GB free, and this needs about {2:N1} GB there') -f $d, $free, $need[$d].GB)
        } else {
            Write-Ok ((T '{0} about {1:N1} GB needed, {2:N1} GB free') -f $d, $need[$d].GB, $free)
        }
    }
}
if ($tooFull.Count -gt 0) {
    if ($DryRun) {
        foreach ($t in $tooFull) { Write-Plan ((T 'stop here unless a person goes on: {0}') -f $t) }
    } else {
        foreach ($t in $tooFull) { Write-Host "  $t" -ForegroundColor Yellow }
        # -Yes is no answer here: a run nobody watches should not fill the disk
        if ($Yes -or -not (Confirm-Choice (T 'There is too little disk space. Go on anyway?'))) {
            Stop-Install (T 'too little disk space. Free some space.')
        }
    }
}

# The Microsoft Visual C++ v14 Redistributable (x64) after the person's yes: before "No more questions", as Windows asks
# for its permission (the installer installs for the whole computer), and before anything else is installed. Looked at
# again afterwards with the same look as in step 1; what Windows still needs for it (a restart, its permission) stops
# the run with that said, and what failed is tried again as Python is.
if ($wantVcRuntime) {
    Write-Host ''
    if ($DryRun) {
        Write-PlanCommand ('winget ' + ($VcRuntimeWingetArgs -join ' '))
    } else {
        Write-Info ((T 'Installing the {0}: Windows asks for your permission.') -f $vcName)
        Invoke-Attempts {
            param($attemptNo)
            $wingetCode = Invoke-Console $winget.Source $VcRuntimeWingetArgs
            $script:vcRuntime = Get-VcRuntimeState $vcNeed
            if ($script:vcRuntime.State -eq 'ok') {
                $script:vcRestart = Test-VcRuntimeRestart $wingetCode
                return $null
            }
            if (Test-VcRuntimeRestart $wingetCode) {
                Stop-Install ((T 'Windows needs a restart to finish installing the {0}: restart the computer first.') -f $vcName)
            }
            if ($VcRuntimeCancelCodes -contains $wingetCode) {
                Show-VcRuntimeWay
                Stop-Declined ((T 'Installation stopped: Windows'' permission to install the {0} was not given.') -f $vcName) (T 'Nothing was installed. To install it later, run install.cmd again: it asks again.')
            }
            $done = $VcRuntimeDoneCodes -contains $wingetCode
            if ($attemptNo -ge $Attempts -or $done) { Show-VcRuntimeWay }  # (the other way, before the run stops)
            if ($done) {
                # winget installed it, or found it installed, and the files are still missing or old: another attempt
                # changes nothing (Microsoft's installer repairs it)
                Stop-Install ((T 'after winget (exit code {0}), the {1} in {2} is still missing or older than version {3}.') -f $wingetCode, $vcName, $script:vcRuntime.Folder, $vcNeed)
            }
            return (New-Failure ((T 'the {0} did not install (winget''s exit code {1})') -f $vcName, $wingetCode))
        }
        Write-Ok ((T '{0} installed (version {1})') -f $vcName, $vcRuntime.Oldest)
        if ($vcRestart) { Write-Info (T 'Windows wants a restart to finish it: restart the computer when this installation has ended.') }
    }
}

$timeText = (T 'a few minutes')
if ($downloadGB -ge 3) { $timeText = (T 'about 15 to 60 minutes') }
elseif ($downloadGB -ge 0.5) { $timeText = (T 'about 5 to 20 minutes') }
Write-Host ''
Write-Host ((T 'No more questions. The rest takes {0}, depending on your connection.') -f $timeText) -ForegroundColor Cyan
Write-Host (T 'You can leave it running.') -ForegroundColor Cyan

# 3. the program files: Python when it was agreed to, the environment, PyTorch --------------------------------------
# From here on the run changes things: a stop no longer puts the files of 1.x back (Restore-OneX).
$script:Changing = $true
Write-Step (T 'Program files')
if ($wantPython) {
    $wingetArgs = $PythonWingetArgs
    if ($DryRun) {
        Write-PlanCommand ('winget ' + ($wingetArgs -join ' '))
    } else {
        Write-Info (T 'Installing Python 3.13.')
        Invoke-Attempts {
            param($attemptNo)
            $wingetCode = Invoke-Console $winget.Source $wingetArgs
            $script:basePython = Find-BasePython
            if ($null -ne $script:basePython) { return $null }
            if ($attemptNo -ge $Attempts) { Show-PythonWay }  # (the other way, before the run stops)
            return (New-Failure ((T 'Python 3.13 did not install (winget''s exit code {0})') -f $wingetCode))
        }
        Write-Ok ((T 'Python {0} installed') -f $basePython.Version)
    }
}
if ($venvInfo) {
    if (-not $DryRun) { Repair-Pip }
} elseif ($DryRun) {
    Write-Plan ((T 'create {0} with {1}') -f $Venv, (($basePython.Command -join ' ') + ' -m venv'))
} else {
    New-Venv
}
$torchPlan = Get-TorchPlan $torch $gpu $FromUpdate $intelBuild $amdBuild  # (again: Repair-Pip may have made the folder anew)
if ($torchPlan.Action -eq 'keep') {
    if ($torch.Kind -eq 'cuda') {
        Write-Detail ((T 'CUDA build already installed (torch {0}); kept (it also runs on the CPU)') -f $torch.Version)
    } elseif ($torch.Kind -eq 'xpu') {
        Write-Detail ((T 'Intel GPU build (experimental) already installed (torch {0}); kept (it also runs on the CPU)') -f $torch.Version)
    } elseif ($torch.Kind -eq 'rocm') {
        Write-Detail ((T 'AMD GPU build (experimental) already installed (torch {0}); kept (it also runs on the CPU)') -f $torch.Version)
    } else {
        Write-Detail ((T 'CPU build already installed (torch {0}); kept') -f $torch.Version)
    }
    Write-Ok (T 'already there; kept')
} elseif ($DryRun -and $torchPlan.Build -eq 'cpu') {
    Write-PlanCommand ('python -m pip install --disable-pip-version-check torch --index-url ' + $TorchCpuIndex)
} elseif ($DryRun) {
    $force = ''
    if ($torchPlan.Action -eq 'replace') { $force = ' --force-reinstall --no-deps' }
    # (the two commands as they are, the words between them in this PC's language)
    $gpuCommand = ("python -m pip install --disable-pip-version-check --no-cache-dir$force torch" +
                   " --index-url $($torchPlan.Cuda.Index)")
    $cpuCommand = ('python -m pip install --disable-pip-version-check --force-reinstall --no-deps torch' +
                   " --index-url $TorchCpuIndex")
    Write-Plan ((T '{0} (driver {1} or newer), check torch.cuda on the GPU, and when it fails: {2}') -f $gpuCommand, $torchPlan.Need, $cpuCommand)
} else {
    $built = Install-Torch $torchPlan
    $torch = Get-TorchBuild
    if ($built -eq 'cuda') { Write-Ok (T 'program files ready, GPU build') }
    elseif ($built -eq 'xpu') { Write-Ok (T 'program files ready, Intel GPU build (experimental)') }
    elseif ($built -eq 'rocm') { Write-Ok (T 'program files ready, AMD GPU build (experimental)') }
    else { Write-Ok (T 'program files ready') }
}

# 4. TASlation -------------------------------------------------------------
Write-Step (T 'TASlation and its parts')
$spec = '{0}[backup]' -f $Root
if ($DryRun) {
    Write-PlanCommand "python -m pip install -e `"$spec`""
} else {
    # An older install has the headless OpenCV. windows-capture brings the other build, and the two share one cv2
    # folder: the old one goes first, so that nothing is left half overwritten.
    $r = Invoke-Captured $VenvPy @('-m', 'pip', 'show', '--disable-pip-version-check', 'opencv-python-headless')
    if ($r.Code -eq 0) {
        $pipCode = Invoke-Quiet $VenvPy @('-m', 'pip', 'uninstall', '-y', 'opencv-python-headless')
        if ($pipCode -ne 0) {  # (as before: the install goes on, and says what pip printed)
            Write-Info ((T 'The older OpenCV could not be removed (exit code {0}); the installation goes on.') -f $pipCode)
            Write-QuietOut $script:Quiet
        }
    }
    # (pip run quietly: its lines are shown only when it fails; its downloads' progress as this script's line)
    Write-PipWait
    Invoke-Attempts {
        $pipCode = Invoke-Quiet $VenvPy @('-m', 'pip', 'install', '--disable-pip-version-check', '-e', $spec) -Progress
        if ($pipCode -eq 0) { return $null }
        return (New-Failure ((T 'TASlation and its parts did not install (exit code {0})') -f $pipCode) -Quiet $script:Quiet)
    }
    $r = Invoke-Captured $VenvPy @('-c', 'import taslation, os; print(os.path.dirname(taslation.__file__))')
    if ($r.Code -ne 0) {
        # (what Python said follows as it said it)
        Stop-Install ((T 'TASlation does not import after the install: {0}') -f ($r.Out -join ' '))
    }
    Write-Ok (T 'installed')
}
# a language chosen other than the one offered: the window starts with it (the one whose model is installed)
if ($language.Name -ne $offeredLanguage.Name) {
    if ($DryRun) {
        Write-Plan ((T 'keep {0} as the window''s target language (ui.json)') -f $language.Name)
    } elseif (Save-TargetLanguage (Get-StateDir) $language.Name) {
        Write-Ok ((T 'the window will translate into {0}') -f $language.Name)
    } else {
        Write-Warn ((T 'The window could not be told the language {0}: choose it in its To: box.') -f $language.Name)
    }
}
# the answer about looking for a new version at the start, kept where TASlation reads its settings
if ($DryRun -and $updateAsked) {
    Write-Plan ((T 'keep a person''s answer about looking for a new version in {0} (update_check)') -f (Get-SettingsFile))
} elseif ($updateAnswer) {
    # (not a warning: TASlation works without it, the window's default is off, and the next run asks again)
    $settingsFile = Get-SettingsFile
    if (Save-UpdateCheck $settingsFile $updateAnswer) {
        Write-Ok ((T 'update_check = "{0}" kept in {1}') -f $updateAnswer, $settingsFile)
    } else {
        Write-Info (T 'The answer about looking for a new version could not be kept in taslation.toml: Tools > System... in TASlation can set it.')
    }
}

# 5. OCR model and fonts ---------------------------------------------------
Write-Step (T 'Reading model and fonts')
$setup = Join-Path $Root 'setup_models.py'
# What setup_models.py prints (its --brief lines) in this PC's language, when the texts are in another language than
# English (Read-InstallerTexts): it is given the same texts and the language, last on its command line; in English it
# is given neither and says everything as it always did.
$setupLanguageArgs = @()
if ($null -ne $script:Texts) { $setupLanguageArgs = @('--texts', $TextsFile, '--language', $script:TextLanguage) }
$setupArgs = @('-u', $setup, '--agreed', '--brief', '--font', '--fonts')
if ($ocrReady) { $setupArgs += '--skip-ocr' }
if ($pageReady) { $setupArgs += '--skip-page-models' }
$setupArgs += $setupLanguageArgs
if ($DryRun) {
    Write-PlanCommand ('python ' + ($setupArgs -join ' '))
} else {
    # (what setup_models.py downloaded stays as .part files, and its next attempt goes on from there; what it prints
    # reaches the console as it prints it, in this PC's language: its --brief lines)
    Invoke-Attempts {
        $setupCode = Invoke-Console $VenvPy $setupArgs
        if ($setupCode -eq 0) { return $null }
        if ($setupCode -eq $RefusedCode) { return (New-Failure (T 'the reading model or the fonts did not download') -Refused) }
        return (New-Failure ((T 'the reading model or the fonts did not download (exit code {0})') -f $setupCode))
    }
    Write-Ok (T 'reading model and fonts ready')
}

# 6. the translation program and the translation model, then the move from 1.x ------------------------------------
Write-Step (T 'The translation program and the translation model')
# setup_models.py --engine: the release engine-pin.json names, checked against its sizes and SHA-256 before anything
# is unpacked, put in place as the engine folder only when complete; with --keep-partial its downloads stay after a
# failure (not after a refusal), and the next attempt, or the next run, goes on from there. In the run after
# update.cmd, the translation program it replaces goes to .previous\engine (update.cmd -Back puts it back), when the
# update kept the earlier version's files there - not an engine of a build the pin no longer names (Windows' CUDA
# build, since 2.13.0: about 0.8 GB), which is deleted once the new one is in place, as outside an update.
$engineArgs = @('-u', $setup, '--engine', $engineVariant, '--brief', '--keep-partial')
if ($engineBuild) { $engineArgs += @('--engine-build', $engineBuild) }
$engineDropped = $engine.Exe -and $engine.Variant -and (@(Get-EngineFiles $pin $engine.Variant).Count -eq 0)
if ($FromUpdate -and (Test-Path -LiteralPath $PreviousNote) -and -not (Test-Path -LiteralPath $PreviousEngine) -and
    -not $engineDropped) {
    $engineArgs += @('--engine-keep', $PreviousEngine)
}
if ($engineDropped -and -not $engine.Current) {
    Write-Info ((T 'The translation program there ({0} build) is deleted once the new one is in place, and not kept for update.cmd -Back: this version no longer installs that build.') -f $engine.Variant)
}
$engineArgs += $setupLanguageArgs
if ($engine.Current) {
    Write-Ok ((T 'translation program already there (llama.cpp {0}, {1})') -f $engine.Tag, $engine.Variant)
} elseif ($DryRun) {
    Write-PlanCommand ('python ' + ($engineArgs -join ' '))
} else {
    Invoke-Attempts {
        $setupCode = Invoke-Console $VenvPy $engineArgs
        if ($setupCode -eq 0) { return $null }
        # the release this version names is gone: a newer TASlation names another
        if ($setupCode -eq $RefusedCode) { return (New-Failure (T 'the translation program did not download') -Refused) }
        return (New-Failure ((T 'the translation program did not install (exit code {0})') -f $setupCode))
    }
    Write-Ok ((T 'translation program ready ({0})') -f $engineShown)
}
# setup_models.py --translator-for: the model's file, checked against its size and SHA-256, in models\translators; it
# writes down that TASlation installed it (so that only it is ever removed again). A no to the model or its licence
# stopped the run among the questions: here it is wanted when it is missing.
$translatorArgs = @('-u', $setup, '--translator-for', $language.Name, '--brief', '--keep-partial')
if ($model.Kind -eq 'plamo') { $translatorArgs += @('--plamo-agreed', $plamoAgreedWhere) }
$translatorArgs += $setupLanguageArgs
if ($modelPresent) {
    Write-Ok ((T '{0} is already there') -f $model.Shown)
} elseif ($wantModel -and $DryRun) {
    Write-PlanCommand ('python ' + ($translatorArgs -join ' '))
} elseif ($wantModel) {
    Invoke-Attempts {
        $setupCode = Invoke-Console $VenvPy $translatorArgs
        if ($setupCode -eq 0) { return $null }
        # the file this version names is gone: a newer TASlation names the current one
        if ($setupCode -eq $RefusedCode) { return (New-Failure (T 'the translation model did not install') -Refused) }
        return (New-Failure ((T 'the translation model did not install (exit code {0})') -f $setupCode))
    }
    Write-Ok ((T '{0} installed') -f $model.Shown)
}
# (where the language came from, as Get-TargetLanguage and Select-TargetLanguage name it, in this PC's language;
# taslation.toml is a file's name)
$languageFrom = @{ 'the window' = (T 'the window'); 'this PC' = (T 'this PC'); 'built-in' = (T 'built-in')
                   'your answer' = (T 'your answer') }[$language.Source]
if (-not $languageFrom) { $languageFrom = $language.Source }
Write-Detail ((T 'translation model {0} for {1} (the language from {2})') -f $model.Name, $language.Name, $languageFrom)
# TASlation 1.x's Ollama, its models and its settings, once the new translation program and model are in place
if ($migrate) { Invoke-Migration $ollamaExe $oldModels $removeOllama $keepOllama }
# ... and the files of 1.x that its update kept in .previous: no version from 2.0.0 on goes back to them (update.ps1
# -Back refuses), so they go once the move is made (a few MB; a .previous that stays is refused all the same)
if ($script:OneX) {
    if ($DryRun) {
        Write-Plan ((T 'delete {0} (the files of TASlation {1}, which do not go back)') -f $Previous, $script:OneX.Version)
    } else {
        try {
            Remove-Item -LiteralPath $Previous -Recurse -Force -ErrorAction Stop
            Write-Ok ((T 'deleted the files of TASlation {0} kept in .previous: a TASlation updated to 2.0.0 does not go back to 1.x') -f $script:OneX.Version)
        } catch {
            Write-Detail ((T '{0} was not deleted: {1}') -f $Previous, $_.Exception.Message)
        }
    }
}

# 7. check and shortcut ----------------------------------------------------
Write-Step (T 'Final check')
$canTranslate = $false
if ($DryRun) {
    Write-Plan ((T 'run {0} (it starts the translation program for its check, and stops it again)') -f '.venv\Scripts\python -m taslation doctor')
} else {
    $r = Invoke-Captured $VenvPy @('-m', 'taslation', 'doctor')
    $canTranslate = ($r.Code -eq 0)
    if ($canTranslate) {
        Write-Ok (T 'ready')
    } else {
        # doctor's lines on what is missing (taslation/cli.py: ENGINE_MISSING, MODEL_MISSING_HOW, "it did not start"),
        # shown as the program prints them (in English: the patterns match its own words)
        $missing = @($r.Out | Where-Object { $_ -cmatch 'MISSING|NOT INSTALLED|it did not start:|Translation program: error' })
        if ($missing.Count -eq 0) { $missing = $r.Out }  # a crash: the details are all there is
        # PyTorch that does not import while the Microsoft Visual C++ v14 Redistributable (x64) is missing or older
        # than the PyTorch installed now needs (Get-VcRuntimeNeed): that cause, in this PC's language, in place of
        # doctor's lines on it (torch's "MISSING ([WinError 126] ...)" and its own on the runtime, cli.VC_RUNTIME_MISSING)
        $vcAfter = $null
        if (@($missing | Where-Object { $_ -cmatch '^\s*torch\s+MISSING' }).Count -gt 0) {
            $vcAfter = Get-VcRuntimeState (Get-VcRuntimeNeed)
            if ($vcAfter.State -eq 'ok') { $vcAfter = $null }
        }
        Write-Info (T 'Not ready yet:')
        if ($vcAfter) {
            $missing = @($missing | Where-Object { $_ -cnotmatch '^\s*torch\s+MISSING|^Microsoft Visual C\+\+ v14 Redistributable' })
            if ($vcAfter.State -eq 'missing') {
                Write-Info ('  ' + ((T 'The program files cannot start: the {0} is missing ({1} not in {2}).') -f $vcName, ($vcAfter.Missing -join ', '), $vcAfter.Folder))
            } else {
                Write-Info ('  ' + ((T 'The program files cannot start: they need the {0} in version {1} or newer, and this computer has version {2}.') -f $vcName, $vcAfter.Need, $vcAfter.Oldest))
            }
            Write-Info ('  ' + ((T 'Run install.cmd again, which offers to install it, or install it from {0}') -f $VcRuntimeUrl))
        }
        foreach ($line in $missing) { Write-Info "  $($line.Trim())" }
    }
    # the GPU build that could not use the GPU (doctor: "the GPU could not be used: <the error line>"): TASlation
    # translates on the processor meanwhile; said once, with what helps - the graphics driver of the GPU's maker for
    # the build in the engine folder (NVIDIA's for a CUDA build there, which this version replaces; the maker of the
    # GPU the Vulkan build was chosen for; "the GPU graphics driver" when the maker is not known)
    $gpuLine = @($r.Out | Where-Object { $_ -cmatch '^\s*the GPU could not be used:' }) | Select-Object -First 1
    if ($gpuLine) {
        $builtVariant = $engineVariant
        if ($engine.Current -and $engine.Variant) { $builtVariant = $engine.Variant }
        $driverOf = 'GPU'
        if ($builtVariant -eq 'cuda') { $driverOf = 'NVIDIA' }
        elseif ($builtVariant -eq $engineChoice.Variant -and $engineChoice.Maker) { $driverOf = $engineChoice.Maker }
        Write-Host ''
        Write-Host ('  ' + (T 'The translation program could not use the GPU:')) -ForegroundColor Yellow
        # (the error line as the translation program gave it)
        Write-Host ('    ' + ($gpuLine.Trim() -replace '^the GPU could not be used:\s*', '')) -ForegroundColor Yellow
        Write-Host ('  ' + ((T 'The {0} graphics driver may be too old for it. Until then TASlation translates on the processor, which is slower.') -f $driverOf)) -ForegroundColor Yellow
        Write-Host ('  ' + ((T 'Updating the {0} graphics driver lets it use the GPU; run install.cmd again afterwards to check.') -f $driverOf)) -ForegroundColor Yellow
    }
}
$hasShortcut = (Get-ShortcutTarget) -ieq $VenvPyw
if ($hasShortcut) {
    Write-Ok (T 'Start-menu shortcut already there')
} elseif ($DryRun) {
    Write-Plan ((T 'create the Start-menu shortcut {0}') -f $ShortcutPath)
    $hasShortcut = $true
} else {
    try {
        $shell = New-Object -ComObject WScript.Shell
        $lnk = $shell.CreateShortcut($ShortcutPath)
        $lnk.TargetPath = $VenvPyw
        $lnk.Arguments = '-m taslation gui'
        $lnk.WorkingDirectory = $Root
        $lnk.IconLocation = "$Icon,0"
        $lnk.Description = 'TASlation: offline manga translation for books you own'  # (the shortcut's own, in English)
        $lnk.Save()
        $hasShortcut = $true
        Write-Ok (T 'Start-menu shortcut made')
    } catch {
        Write-Warn ((T 'The Start-menu shortcut could not be made ({0}): run install.cmd again.') -f "$_")
    }
}

# A run that gets here ends with 0, also when TASlation cannot translate yet (what is done is kept: the final check
# finds something missing, or the translation program does not start); its last line then says so, after the warnings
# too. A run that stopped never gets here: a no among the questions, a refused download or one that still failed after
# its attempts ended it with its own last lines (Stop-Declined, Stop-Refused, Stop-Install).
$notReady = (T 'TASlation cannot translate yet: run install.cmd again.')
Write-Host ''
if ($DryRun) {
    Write-Host (T 'Dry run finished; nothing was changed.') -ForegroundColor Cyan
} elseif ($canTranslate) {
    Write-Host (T 'TASlation is installed.') -ForegroundColor Cyan
} else {
    Write-Host $notReady -ForegroundColor Yellow
}
Write-Host ('  ' + ((T 'Version: {0}') -f (Get-VersionLine)))
if ($hasShortcut) { Write-Host ('  ' + (T 'To start it: open the Start menu and choose TASlation.')) }
Write-Host ('  ' + (T 'To remove it: run uninstall.cmd.'))
if ($script:Warnings.Count -gt 0) {
    Write-Host ''
    Write-Host ((T '{0} warning(s):') -f $script:Warnings.Count) -ForegroundColor Yellow
    foreach ($w in $script:Warnings) { Write-Host "  - $w" -ForegroundColor Yellow }
    if (-not $DryRun -and -not $canTranslate) {
        Write-Host ''
        Write-Host $notReady -ForegroundColor Yellow
    }
}
Exit-Install 0

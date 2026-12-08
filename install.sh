#!/usr/bin/env bash
# TASlation's installer for Linux and macOS - EXPERIMENTAL: neither port is released (docs/DEVELOPMENT.md, "Other
# operating systems: where the port stands"), and this script says so as it starts. It does on Linux and on macOS what
# install.ps1 does on Windows, in English alone for now, from a clone of the repository (run it from anywhere: it works
# in its own folder). One script for both systems, as the most of it is the same: the program files, the models, the
# translation program and the final check are the same steps with the same words; what differs is the look at the
# system (step 1: `linux_system`, `macos_system`) and, on macOS, the words at the end (`macos_after`). It runs in the
# bash every Mac has (3.2, /bin/bash, which the macOS workflow runs it with): nothing of bash 4 in what runs there.
#
#   1. what the system has, never as root (nothing is installed into the system: everything goes into this folder) -
#      on Linux: an x86-64 or 64-bit Arm processor; Python 3.11 or newer with venv (and tkinter for the window); the
#      desktop session (the window's part needs X11; Wayland is said, the commands without a window work anywhere)
#      and, in an X11 session, a compositing manager (checked once the program files are there); the GPU, which
#      chooses the builds as install.ps1 chooses them; the system's libraries TASlation and the translation program
#      load. A missing package is never installed here - this script never runs sudo -: the distribution's own command
#      for all that lacks is printed (apt, dnf or pacman; else the libraries' file names), and the run goes on, the
#      final check saying what still lacks;
#      on macOS: a Mac with Apple silicon (an Intel Mac is refused: PyTorch has no build for it), a terminal that does
#      not run under Rosetta 2, macOS 14 or newer (`MACOS_FLOOR`: why that one), Python 3.11 or newer as a program for
#      Apple silicon - python.org's (the way recommended where none is found: its installer brings tkinter) or
#      Homebrew's (for who uses Homebrew already); never macOS's own /usr/bin/python3, which is 3.9 and, where Apple's
#      command line tools are not installed, brings up the system's offer to install them -, with certificates for
#      HTTPS (the downloads below need them) and tkinter (the window). Nothing is installed for it here, no Homebrew
#      command is run, no dialog of the system's is brought up: what lacks is said with where to get it, and the run
#      stops (tkinter's lack is said, and the run goes on);
#   2. the program files: .venv in this folder (kept when there), PyTorch - on Linux from PyTorch's own index: its CUDA
#      build where nvidia-smi answers for an NVIDIA GPU (cu126 from Maxwell to Ada, cu130 for Blackwell, as
#      install.ps1's $TorchCudaBuilds, with Linux's driver minimums), else its CPU build; a CPU build there is replaced
#      where a GPU build runs, any GPU build there is kept; on macOS from PyPI, its one build for Apple silicon (Metal's
#      MPS in it) -, then TASlation itself (pip install -e .[backup]; left out where `INSTALL_STAMP` says it was made
#      from this pyproject.toml with this Python - on macOS the pyobjc packages pyproject.toml pins come with it);
#   3. the models and fonts through setup_models.py, which shows each licence and asks for it as it asks on Windows
#      (the OCR models' CC BY-NC-SA, the page models' terms, the PLaMo Community License): nothing is agreed here;
#   4. the translation program through setup_models.py --engine, which downloads the build engine-pin.json names for
#      the system and checks it against its pinned size and SHA-256 before anything is unpacked - on Linux CUDA's
#      build with an NVIDIA GPU (x86-64 alone), Vulkan's with a GPU of another maker (AMD's with amdgpu, Intel's with
#      i915 or xe, another's with a driver of its own; NVIDIA's cards and those of virtual machines never), else the
#      CPU build - install.ps1's rule (Select-EngineVariant), the GPUs found in sysfs where Windows asks its display
#      adapters -; on macOS the pin's one build for Apple silicon (Metal in it; "cpu" in the pin), whose files lose
#      macOS's quarantine mark where they carry it - they alone, after the pin's check (setup_models.unquarantine) -;
#   5. the final check, `taslation doctor`, whose lines are shown; where the GPU build could not use the GPU, what
#      helps is said (the graphics driver, and for the CUDA build the driver CUDA's version needs). A run that changed
#      nothing (every file of this folder as it was: `fingerprint`) says so before it. On macOS then: the two
#      permissions TASlation's window needs (Screen Recording, Accessibility) and the program they go to (the terminal
#      it is started from), where in System Settings - nothing is opened or asked for here -, how to start the window
#      (by double-click: TASlation.command in this folder, which the Finder opens in Terminal; whether macOS asks
#      before its first start, by its quarantine mark: `LAUNCHER_MARKED`), and how to remove everything again.
#
# Options: --language NAME (the language to translate into: English unless asked at the console), --no-models (or
# TASLATION_INSTALL_NO_MODELS=1: no model, font or translation model is downloaded - the Linux and macOS workflows run
# the script so on a clean runner -; the translation program is still installed), --help. Not on Linux: the
# experimental PyTorch builds for Intel and AMD GPUs (Windows' install.ps1 offers them), arm64's CUDA build (not
# pinned), a shortcut in the desktop's menu (docs/DEVELOPMENT.md says what a .desktop file would take), the questions
# about updates. Not on macOS: an application bundle (TASlation.command starts the window by double-click for now:
# docs/DEVELOPMENT.md), the questions about updates.
# Nothing here reaches the network but pip, the package index and setup_models.py's downloads; nothing is sent
# anywhere.

set -u -o pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P) || exit 1
VENV="$ROOT/.venv"
VPY="$VENV/bin/python"
# what the program files were last made from (`install_stamp`): TASlation's packages are installed again only when it
# differs, so that a run over an installation that is whole changes nothing
INSTALL_STAMP="$VENV/taslation-install.stamp"
TORCH_INDEX="https://download.pytorch.org/whl"
# CUDA's minor version compatibility: the oldest NVIDIA driver for Linux a build of a CUDA major version runs on, as
# NVIDIA's compatibility table gives it (12: 525.60.13; 13: the 580 branch, as install.ps1 has it for Windows) - not
# verified on a machine of the project's
DRIVER_FOR_CUDA_12="525.60.13"
DRIVER_FOR_CUDA_13="580"
# the display adapters that are no GPU for the Vulkan build, by PCI vendor (install.ps1's $NotVulkanVendors): NVIDIA's
# (an NVIDIA GPU gets the CUDA build where nvidia-smi answers; one it does not answer for has no working driver), and
# those virtual machines make up (Hyper-V, VMware, VirtualBox, QEMU's, Red Hat's virtio, Parallels)
NOT_VULKAN_VENDORS=" 10DE 1414 15AD 80EE 1234 1B36 1AF4 1AB8 "
# the oldest macOS install.sh goes on with: 14 (Sonoma). The builds of PyTorch for Apple silicon on PyPI that TASlation
# is made and tested with are made for macOS 14 and newer (their wheels' tag macosx_14_0_arm64: torch 2.15 on the macOS
# workflow's runner, 2026-12), and so are NumPy's newest; below it pip would take older builds, which nothing here is
# tested with. (pyobjc's 13.1 wheels go back to macOS 10.13, and the calls of ScreenCaptureKit TASlation makes are
# macOS 12.3's: neither sets the floor.)
MACOS_FLOOR=14

# what step 1 finds (the system's own part sets them)
ARCH="" FAMILY="" SESSION="" PYBIN="" PYVER="" ENGINE=cpu TORCH_BUILD=cpu
NV_NAME="" NV_MIB="" NV_DRIVER="" NV_CC="" VK_MAKER="" VK_NAME=""
MACOS_MAJOR=0 PY_FROM=""

say() { printf '%s\n' "$*"; }
step() { printf '\n== %s\n' "$*"; }
ok() { printf '  ok  %s\n' "$*"; }
info() { printf '  ..  %s\n' "$*"; }
warn() { printf '  !!  %s\n' "$*"; }
stop() { # (its words given in parts are said as one line)
    printf '\n%s\n' "$*" >&2
    exit 1
}

usage() {
    cat << 'EOF'
Usage: ./install.sh [--language NAME] [--no-models]

Installs TASlation into this folder on Linux or macOS (EXPERIMENTAL): its program files in .venv, the reading models
and fonts (you are asked to agree to their licences), the translation program and the translation model for NAME
(English unless you answer otherwise at the console), then runs `taslation doctor`. Nothing is installed into the
system and sudo is never run: on Linux a missing system package is named with your distribution's command, on macOS
what is missing is named with where to get it (a Mac with Apple silicon and macOS 14 or newer is needed).

  --language NAME   the language to translate into (English, Spanish, Portuguese (Brazil), ...)
  --no-models       download no model, font or translation model (the translation program is still installed);
                    TASLATION_INSTALL_NO_MODELS=1 does the same
EOF
}

NO_MODELS=""
case "${TASLATION_INSTALL_NO_MODELS:-}" in "" | 0 | no | false) ;; *) NO_MODELS=1 ;; esac
LANGUAGE_NAME=""
while [ $# -gt 0 ]; do
    case "$1" in
        --no-models) NO_MODELS=1 ;;
        --language)
            shift
            [ $# -gt 0 ] || stop "--language needs the name of a language (English, Spanish, ...)."
            LANGUAGE_NAME=$1
            ;;
        --language=*) LANGUAGE_NAME=${1#*=} ;;
        -h | --help)
            usage
            exit 0
            ;;
        *)
            usage >&2
            exit 2
            ;;
    esac
    shift
done

# why the Python *path* cannot be TASlation's ("" where it can): its version, and on macOS a Python that runs as a
# program for Intel processors (under Rosetta 2: PyTorch has no build for it there)
py_fault() {
    "$1" -c 'import platform, sys
if sys.version_info < (3, 11): print("it is Python %d.%d, older than 3.11" % sys.version_info[:2])
elif sys.platform == "darwin" and platform.machine() != "arm64": print("it runs as a program for Intel processors")' \
        2> /dev/null || say "it does not start"
}

# ------------------------------------------------------------------ 1. what the system has: Linux
linux_system() {
    case "$(uname -m)" in
        x86_64 | amd64) ARCH=x64 ;;
        aarch64 | arm64) ARCH=arm64 ;;
        *) stop "There is no build of the translation program for this processor ($(uname -m))." ;;
    esac
    # the distribution's package manager, by /etc/os-release (its own family and those it names itself like), else by
    # the command that is there
    os_field() {
        [ -r /etc/os-release ] || return 0
        sed -n "s/^$1=//p" /etc/os-release | head -n 1 | tr -d "\"'"
    }
    FAMILY=""
    for id in $(os_field ID) $(os_field ID_LIKE); do
        case "$id" in
            debian | ubuntu) FAMILY=apt ;;
            fedora | rhel | centos) FAMILY=dnf ;;
            arch) FAMILY=pacman ;;
        esac
        [ -z "$FAMILY" ] || break
    done
    if [ -z "$FAMILY" ]; then
        for tool in apt-get:apt dnf:dnf pacman:pacman; do
            if command -v "${tool%%:*}" > /dev/null 2>&1; then
                FAMILY=${tool##*:}
                break
            fi
        done
    fi
    ok "$(os_field PRETTY_NAME || true) ($(uname -m)${FAMILY:+, packages by $FAMILY})"

    # a package by what it brings, as the distribution names it ("" where its name is not known here)
    pkg() {
        case "$FAMILY:$1" in
            apt:gomp) say libgomp1 ;; dnf:gomp) say libgomp ;; pacman:gomp) say gcc-libs ;;
            apt:ssl) say libssl3 ;; dnf:ssl) say openssl-libs ;; pacman:ssl) say openssl ;;
            apt:gl) say libgl1 ;; dnf:gl) say mesa-libGL ;; pacman:gl) say libglvnd ;;
            apt:glib) say libglib2.0-0 ;; dnf:glib) say glib2 ;; pacman:glib) say glib2 ;;
            apt:fontconfig) say libfontconfig1 ;; dnf:fontconfig) say fontconfig ;; pacman:fontconfig) say fontconfig ;;
            apt:x11) say libx11-6 ;; dnf:x11) say libX11 ;; pacman:x11) say libx11 ;;
            apt:xext) say libxext6 ;; dnf:xext) say libXext ;; pacman:xext) say libxext ;;
            apt:xcomposite) say libxcomposite1 ;; dnf:xcomposite) say libXcomposite ;;
            pacman:xcomposite) say libxcomposite ;;
            apt:xdamage) say libxdamage1 ;; dnf:xdamage) say libXdamage ;; pacman:xdamage) say libxdamage ;;
            apt:xrandr) say libxrandr2 ;; dnf:xrandr) say libXrandr ;; pacman:xrandr) say libxrandr ;;
            apt:xres) say libxres1 ;; dnf:xres) say libXres ;; pacman:xres) say libxres ;;
            apt:vulkan) say libvulkan1 ;; dnf:vulkan) say vulkan-loader ;; pacman:vulkan) say vulkan-icd-loader ;;
            apt:vulkan-AMD | apt:vulkan-Intel) say mesa-vulkan-drivers ;;
            dnf:vulkan-AMD | dnf:vulkan-Intel) say mesa-vulkan-drivers ;;
            pacman:vulkan-AMD) say vulkan-radeon ;; pacman:vulkan-Intel) say vulkan-intel ;;
            apt:tk) say python3-tk ;; dnf:tk) say python3-tkinter ;; pacman:tk) say tk ;;
            apt:python) say "python3 python3-venv python3-tk" ;; dnf:python) say "python3 python3-tkinter" ;;
            pacman:python) say "python tk" ;;
        esac
    }

    MISSING_PKGS=()
    MISSING_FILES=()
    lacking() { # what is missing (*key* for `pkg`, the file or thing, what it is for)
        local name
        name=$(pkg "$1")
        warn "missing: $2 ($3)"
        if [ -n "$name" ]; then
            case " ${MISSING_PKGS[*]-} " in *" $name "*) ;; *) MISSING_PKGS+=("$name") ;; esac
        else
            MISSING_FILES+=("$2")
        fi
    }

    LDCACHE=""
    lib_here() { # whether the system's dynamic loader finds the library *soname*
        local tool dir
        if [ -z "$LDCACHE" ]; then
            for tool in ldconfig /sbin/ldconfig /usr/sbin/ldconfig; do
                if command -v "$tool" > /dev/null 2>&1; then
                    LDCACHE=$("$tool" -p 2> /dev/null)
                    break
                fi
            done
            LDCACHE=${LDCACHE:-none}
        fi
        case "$LDCACHE" in *"$1 "*) return 0 ;; esac
        for dir in /usr/lib/x86_64-linux-gnu /usr/lib/aarch64-linux-gnu /usr/lib64 /usr/lib /lib64 /lib; do
            [ -e "$dir/$1" ] && return 0
        done
        return 1
    }
    need_lib() { lib_here "$1" || lacking "$2" "$1" "$3"; }

    version_ge() { # whether the version $1 is $2 or later
        [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n 1)" = "$2" ]
    }

    # Python: $PYTHON where named, else the newest of the usual names that is 3.11 or newer
    PYBIN=""
    if [ -n "${PYTHON:-}" ]; then
        PYBIN=$PYTHON
    else
        for name in python3.13 python3.12 python3.11 python3 python; do
            if command -v "$name" > /dev/null 2>&1 \
                && "$name" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2> /dev/null; then
                PYBIN=$(command -v "$name")
                break
            fi
        done
    fi
    if [ -z "$PYBIN" ] || ! "$PYBIN" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2> /dev/null; then
        hint=$(pkg python)
        case "$FAMILY" in
            apt) hint=${hint:+sudo apt-get install $hint} ;;
            dnf) hint=${hint:+sudo dnf install $hint} ;;
            pacman) hint=${hint:+sudo pacman -S --needed $hint} ;;
        esac
        stop "TASlation needs Python 3.11 or newer (with venv and tkinter)${hint:+: $hint}. An older release of" \
            "the distribution may need a newer Python from its own repositories; PYTHON=/path/to/python3" \
            "./install.sh names one."
    fi
    PYVER=$("$PYBIN" -c 'import sys; print("%d.%d" % sys.version_info[:2])')
    ok "Python $PYVER ($PYBIN)"
    if ! "$PYBIN" -c 'import tkinter' 2> /dev/null; then
        lacking tk "tkinter for Python $PYVER" "the window; the commands without a window work without it"
    fi

    # the desktop session (osys.display_session's rule)
    SESSION=${XDG_SESSION_TYPE:-}
    if [ "$SESSION" != x11 ] && [ "$SESSION" != wayland ]; then
        SESSION=""
        if [ -n "${WAYLAND_DISPLAY:-}" ]; then
            SESSION=wayland
        elif [ -n "${DISPLAY:-}" ]; then
            SESSION=x11
        fi
    fi
    case "$SESSION" in
        x11) ok "an X11 session (DISPLAY ${DISPLAY:-?}): TASlation's window can run here" ;;
        wayland)
            warn "a Wayland session: TASlation's window needs an X11 session (log in with one);"
            warn "the commands without a window work"
            ;;
        *) info "no desktop session here: the commands without a window work (taslation translate IMAGE)" ;;
    esac

    # the GPU: an NVIDIA GPU as nvidia-smi answers for it (its name, memory, driver and compute capability), else a GPU
    # of another maker for the Vulkan build, from sysfs
    NV_NAME="" NV_MIB="" NV_DRIVER="" NV_CC=""
    if command -v nvidia-smi > /dev/null 2>&1; then
        line=$(nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader,nounits \
            2> /dev/null | head -n 1) || line=""
        [ -n "$line" ] || line=$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits \
            2> /dev/null | head -n 1) || line=""
        if [ -n "$line" ]; then
            IFS=, read -r NV_NAME NV_MIB NV_DRIVER NV_CC <<< "$line"
            NV_NAME=$(printf '%s' "$NV_NAME" | sed 's/^ *//;s/ *$//')
            NV_MIB=${NV_MIB// /} NV_DRIVER=${NV_DRIVER// /} NV_CC=${NV_CC// /}
            case "$NV_CC" in [0-9]*.[0-9]*) ;; *) NV_CC="" ;; esac
            ok "NVIDIA GPU: $NV_NAME${NV_MIB:+, $NV_MIB MiB}${NV_DRIVER:+, driver $NV_DRIVER}"
        fi
    fi

    VK_MAKER="" VK_NAME=""
    find_vulkan_gpu() { # the first GPU of another maker than NVIDIA on the PCI bus with its maker's driver
        local card dev vendor driver maker slot name
        for card in /sys/class/drm/card*; do
            case "${card##*/}" in *-*) continue ;; esac # (a connector, not a card)
            dev=$(readlink -f "$card/device" 2> /dev/null) || continue
            [ -r "$dev/vendor" ] || continue
            case "$(readlink -f "$dev/subsystem" 2> /dev/null)" in */pci) ;; *) continue ;; esac
            vendor=$(tr '[:lower:]' '[:upper:]' < "$dev/vendor")
            vendor=${vendor#0X}
            case "$NOT_VULKAN_VENDORS" in *" $vendor "*) continue ;; esac
            [ -e "$dev/driver" ] || continue # (no driver bound: no Vulkan)
            driver=$(readlink -f "$dev/driver" 2> /dev/null) || continue
            driver=${driver##*/}
            case "$vendor:$driver" in
                1002:amdgpu) maker=AMD ;;
                1002:*) continue ;; # (the old radeon driver: no Vulkan)
                8086:i915 | 8086:xe) maker=Intel ;;
                8086:*) continue ;;
                *) maker="PCI vendor $vendor ($driver)" ;;
            esac
            slot=${dev##*/}
            name=""
            if command -v lspci > /dev/null 2>&1; then
                name=$(lspci -s "$slot" 2> /dev/null | head -n 1 | sed 's/^[^ ]* [^:]*: //')
            fi
            VK_MAKER=$maker
            VK_NAME=${name:-$maker GPU}
            return 0
        done
        return 1
    }

    # the translation program's build (install.ps1's Select-EngineVariant)
    ENGINE=cpu
    if [ -n "$NV_NAME" ]; then
        if [ "$ARCH" = x64 ]; then
            ENGINE=cuda
            info "This computer has an NVIDIA GPU, so the translation program comes in its CUDA build."
        else
            info "There is no CUDA build of the translation program for this processor: it comes in its CPU build."
        fi
    elif find_vulkan_gpu; then
        ENGINE=vulkan
        info "This computer has a GPU of $VK_MAKER ($VK_NAME), so the translation program comes in its Vulkan build."
    else
        info "This computer has no GPU the translation program can use, so it comes in its CPU build."
    fi

    # PyTorch's build (install.ps1's Get-CudaBuild): CUDA's for an NVIDIA GPU on x86-64 - cu126 from compute capability
    # 5.0, cu130 from 10.0 (Blackwell) - where the driver is new enough for it, else the CPU build
    TORCH_BUILD=cpu
    if [ -n "$NV_NAME" ] && [ "$ARCH" = x64 ]; then
        if [ -n "$NV_CC" ] && ! version_ge "$NV_CC" 5.0; then
            warn "This NVIDIA GPU is older than any GPU build of PyTorch has kernels for:"
            warn "the pages are read on the processor."
        else
            build=cu126 need=$DRIVER_FOR_CUDA_12
            if [ -n "$NV_CC" ] && version_ge "$NV_CC" 10.0; then build=cu130 need=$DRIVER_FOR_CUDA_13; fi
            if [ -n "$NV_DRIVER" ] && ! version_ge "$NV_DRIVER" "$need"; then
                warn "NVIDIA's driver $NV_DRIVER is older than PyTorch's GPU build for this GPU needs ($need or newer):"
                warn "the pages are read on the processor until it is updated; then run install.sh again."
            else
                TORCH_BUILD=$build
            fi
        fi
    fi

    # the system's libraries: the translation program's (every build), the program files' (OpenCV, the fonts), the
    # window's (the X libraries capture.x11 loads) and the Vulkan build's (the Vulkan loader and Mesa's driver)
    need_lib libgomp.so.1 gomp "the translation program"
    need_lib libssl.so.3 ssl "the translation program"
    need_lib libcrypto.so.3 ssl "the translation program"
    need_lib libGL.so.1 gl "OpenCV"
    need_lib libgthread-2.0.so.0 glib "OpenCV"
    need_lib libfontconfig.so.1 fontconfig "the lettering's fonts"
    need_lib libX11.so.6 x11 "the window"
    need_lib libXext.so.6 xext "the window"
    need_lib libXcomposite.so.1 xcomposite "the window: the viewer's pixels"
    need_lib libXdamage.so.1 xdamage "the window: the viewer's frames"
    need_lib libXrandr.so.2 xrandr "the window: the monitors"
    need_lib libXRes.so.1 xres "the window: the viewer's program"
    if [ "$ENGINE" = vulkan ]; then
        need_lib libvulkan.so.1 vulkan "the translation program's Vulkan build"
        case "$VK_MAKER" in
            AMD) icd="radeon_icd" ;;
            Intel) icd="intel_" ;;
            *) icd="" ;;
        esac
        # (Mesa's Vulkan drivers name themselves in the loader's folders: radeon_icd.x86_64.json; intel_icd.x86_64.json,
        # and intel_hasvk_icd.x86_64.json for Intel's GPUs before Skylake)
        if [ -n "$icd" ] && ! ls /usr/share/vulkan/icd.d/"$icd"*.json /etc/vulkan/icd.d/"$icd"*.json \
            > /dev/null 2>&1; then
            lacking "vulkan-$VK_MAKER" "Mesa's Vulkan driver for $VK_MAKER GPUs" "the translation program on the GPU"
        fi
    fi
    if [ ${#MISSING_PKGS[@]} -gt 0 ] || [ ${#MISSING_FILES[@]} -gt 0 ]; then
        say ""
        if [ ${#MISSING_PKGS[@]} -gt 0 ]; then
            case "$FAMILY" in
                apt) to_run="sudo apt-get install ${MISSING_PKGS[*]}" ;;
                dnf) to_run="sudo dnf install ${MISSING_PKGS[*]}" ;;
                *) to_run="sudo pacman -S --needed ${MISSING_PKGS[*]}" ;;
            esac
            warn "What TASlation needs from the system and lacks is installed with:"
            say "        $to_run"
        fi
        if [ ${#MISSING_FILES[@]} -gt 0 ]; then
            warn "Install these with your distribution's package manager: ${MISSING_FILES[*]}"
        fi
        info "install.sh never runs sudo itself. It goes on meanwhile; the final check says what still lacks."
    else
        ok "the system's libraries TASlation needs are there"
    fi
}

# ------------------------------------------------------------------ 1. what the system has: macOS
macos_system() {
    local version name path
    [ "$(sysctl -n hw.optional.arm64 2> /dev/null || true)" = 1 ] || stop "TASlation needs a Mac with Apple silicon" \
        "(M1 or newer): PyTorch publishes no build for Macs with an Intel processor since its version 2.3."
    [ "$(uname -m)" = arm64 ] || stop "This terminal runs as a program for Intel processors (under Rosetta 2): untick" \
        "\"Open using Rosetta\" in its Get Info window in the Finder, open it again and run install.sh again."
    version=$(sw_vers -productVersion 2> /dev/null || true)
    MACOS_MAJOR=${version%%.*}
    case "$MACOS_MAJOR" in "" | *[!0-9]*) MACOS_MAJOR=0 ;; esac
    [ "$MACOS_MAJOR" -ge "$MACOS_FLOOR" ] || stop "TASlation needs macOS $MACOS_FLOOR (Sonoma) or newer: this Mac" \
        "has macOS ${version:-of a version not known} (System Settings > General > Software Update)."
    ARCH=arm64
    ok "macOS $version on Apple silicon ($(sysctl -n machdep.cpu.brand_string 2> /dev/null || say arm64))"

    # Python: $PYTHON where named, else the newest of the usual names on the PATH that is 3.11 or newer and a program
    # for Apple silicon, then the places python.org's and Homebrew's installers put theirs (for a PATH the shell's
    # profile has not been given yet); never /usr/bin/python3 - macOS's stand-in for the command line tools' Python,
    # which, where the tools are not installed, brings up the system's offer to install them
    if [ -n "${PYTHON:-}" ]; then
        name=$(py_fault "$PYTHON")
        [ -z "$name" ] || stop "PYTHON names $PYTHON, which TASlation cannot use: $name."
        PYBIN=$PYTHON
    else
        for name in python3.13 python3.12 python3.11 python3 python; do
            path=$(command -v "$name" 2> /dev/null) || continue
            if [ "$path" != /usr/bin/python3 ] && [ -z "$(py_fault "$path")" ]; then
                PYBIN=$path
                break
            fi
        done
        for name in 3.13 3.12 3.11; do
            [ -z "$PYBIN" ] || break
            for path in "/opt/homebrew/bin/python$name" \
                "/Library/Frameworks/Python.framework/Versions/$name/bin/python$name"; do
                if [ -x "$path" ] && [ -z "$(py_fault "$path")" ]; then
                    PYBIN=$path
                    break
                fi
            done
        done
    fi
    # (the way recommended first: python.org's installer, which brings tkinter, and its one step for HTTPS - checked
    # below -; Homebrew's second, for who uses it already, with what its upgrades do to a Python a venv was made with)
    [ -n "$PYBIN" ] || stop "TASlation needs Python 3.11 or newer for Apple silicon (3.13 is the one it is tested" \
        "with), and none was found here (macOS's own /usr/bin/python3 is not used: it is 3.9). Recommended:" \
        "python.org's installer for macOS (https://www.python.org/downloads/macos/), which brings tkinter; then" \
        "double-click \"Install Certificates.command\" in /Applications/Python 3.13 once. If you already use" \
        "Homebrew: brew install python@3.13 python-tk@3.13 - a later brew upgrade can replace that Python, and" \
        "install.sh then has to be run again. Once one is installed, run install.sh again (PYTHON=/path/to/python3" \
        "./install.sh names one)."
    PYVER=$("$PYBIN" -c 'import sys; print("%d.%d" % sys.version_info[:2])')
    case "$("$PYBIN" -c 'import sys; print(sys.base_prefix)' 2> /dev/null)" in
        /Library/Frameworks/Python.framework/*) PY_FROM=python.org ;;
        /opt/homebrew/* | */Cellar/*) PY_FROM=Homebrew ;;
    esac
    ok "Python $PYVER ($PYBIN${PY_FROM:+, from $PY_FROM})"
    # (Python's own HTTPS - setup_models.py's downloads - trusts the certificates of the OpenSSL it was built with,
    # never macOS's keychain: python.org's Python has none until its "Install Certificates.command" has run once)
    if ! "$PYBIN" -c 'import os, ssl, sys
p = ssl.get_default_verify_paths()
sys.exit(not (p.cafile or (p.capath and os.listdir(p.capath))))' 2> /dev/null; then
        name="install its certificates (SSL_CERT_FILE may name a file of them)"
        [ "$PY_FROM" != python.org ] \
            || name="double-click \"Install Certificates.command\" in /Applications/Python $PYVER"
        stop "This Python has no certificates for HTTPS, so nothing could be downloaded: $name, then run install.sh" \
            "again."
    fi
    if ! "$PYBIN" -c 'import tkinter' 2> /dev/null; then
        warn "missing: tkinter for Python $PYVER (the window; the commands without a window work without it)"
        if [ "$PY_FROM" = Homebrew ]; then
            warn "it comes with: brew install python-tk@$PYVER (install.sh runs no Homebrew command itself);"
        else
            warn "python.org's installer for macOS brings it;"
        fi
        warn "run install.sh again afterwards"
    fi
    if [ -n "${SSH_CONNECTION:-}" ]; then
        info "a login over the network: TASlation's window needs the desktop of a person logged in at this Mac;"
        info "the commands without a window work here"
    fi

    # the translation program: the pin's one build for Apple silicon, Metal's GPU in it ("cpu" in the pin); PyTorch
    # from PyPI (its one build for Apple silicon: TORCH_BUILD stays "cpu", the name PyTorch's index gives no Mac)
    ENGINE=cpu
    info "The translation program comes in its build for Apple silicon, which uses the GPU through Metal."
}

# ------------------------------------------------------------------ the end's words on macOS
# The two permissions of Privacy & Security TASlation's window needs (`cli.macos_window_part_missing` says the same
# lacks): macOS gives them to the program that is responsible for the one that asks - started from a terminal, the
# terminal itself (TERM_PROGRAM names it), so that every program run in it has them too, and they count from its next
# start. Nothing is opened, nothing asked for: the person goes there, and `taslation doctor` (its preflights, which
# bring up no dialog) names what still lacks. Then how to start the window and how to remove everything again.
macos_after() {
    local app pane state also
    case "${TERM_PROGRAM:-}" in
        Apple_Terminal) app=Terminal ;;
        iTerm.app) app=iTerm ;;
        vscode) app="Visual Studio Code" ;;
        WarpTerminal) app=Warp ;;
        "") app="the terminal you start TASlation from" ;;
        *) app=$TERM_PROGRAM ;;
    esac
    pane="Screen & System Audio Recording" # (macOS 15's name; macOS 14 calls it Screen Recording)
    [ "$MACOS_MAJOR" -ge 15 ] || pane="Screen Recording"
    state=${TASLATION_STATE_DIR:-$HOME/.taslation}

    step "Before the first start: two permissions of macOS"
    say "  TASlation's window reads the viewer's pages from the screen and sees the page-turn keys first. macOS allows"
    say "  that with two permissions, given to the program TASlation runs in - started from a terminal, the terminal:"
    say "    1. System Settings > Privacy & Security > $pane: turn on $app"
    say "    2. System Settings > Privacy & Security > Accessibility: turn on $app"
    say "  (where it is not in a list, add it with the + button below the list). Then quit $app and open it again:"
    say "  a permission counts from a program's next start. Every program run in $app has them then."
    say '  install.sh opened no settings and asked for nothing; `taslation doctor` names what still lacks.'

    # (a start by double-click is TASlation.command, which the Finder opens in Terminal - whatever terminal install.sh
    # ran in -, so that the permissions are Terminal's then; macOS asks before its first start only where the copy
    # came with its quarantine mark: `LAUNCHER_MARKED`, looked at before this is said)
    step "Starting TASlation"
    also=" too (Terminal's own, beside $app's)"
    [ "$app" != Terminal ] && [ -n "${TERM_PROGRAM:-}" ] || also=""
    say "  By double-click: TASlation.command in this folder. The Finder opens it in Terminal, which then needs the"
    say "  two permissions above$also."
    if [ "${LAUNCHER_MARKED:-0}" = 1 ]; then
        say "  This copy carries macOS's quarantine mark (a download unpacked by the Finder), so macOS asks once before"
        say "  the first start whether to open TASlation.command: on macOS 15 and newer allow it in System Settings >"
        say "  Privacy & Security (Open Anyway), on macOS 14 Control-click the file and choose Open."
    fi
    say "  Or in $app:"
    say "    \"$VENV/bin/taslation\" gui"
    say "  Either way TASlation runs in that terminal window: keep it open while you use TASlation (closing it quits"
    say "  TASlation)."

    step "Removing TASlation again"
    say "  1. this folder, with the program files (.venv), the translation program (engine) and the models:"
    say "       $ROOT"
    [ -z "${TASLATION_MODELS_DIR:-}" ] || say "     and the models' folder TASLATION_MODELS_DIR names:" \
        "$TASLATION_MODELS_DIR"
    say "  2. TASlation's own folder, with its settings, translations, series sheets and logs:"
    say "       $state"
    say "     (move both to the Trash; in the Finder, Shift-Command-G opens a folder by its path)"
    say "  3. the key its saved files are sealed with, in your login keychain - in Keychain Access, or with"
    say "       security delete-generic-password -s \"TASlation saved-files key\""
    say "     repeated until it says that no such item could be found"
    say "  4. the two permissions, where nothing else run in $app needs them: select $app in each list and click -"
    [ -z "$also" ] || say "     (and Terminal in each list, where it got them for TASlation.command)"
    say "  5. if you want the space back, pip's downloads: ~/Library/Caches/pip"
}

# what this folder is made of, as one line: every file in it (but .git and Python's caches) and in the models' folder
# TASLATION_MODELS_DIR names - its path, size and time -, so that a run that changed nothing can say so ("" where it
# could not be read)
fingerprint() {
    "$PYBIN" -c 'import hashlib, os, sys
h = hashlib.sha256()
for top in sys.argv[1:]:
    for folder, dirs, files in os.walk(top):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__"))
        for name in sorted(files):
            path = os.path.join(folder, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            h.update(f"{path}\0{st.st_size}\0{st.st_mtime_ns}\n".encode("utf-8", "surrogateescape"))
print(h.hexdigest())' "$ROOT" ${TASLATION_MODELS_DIR:+"$TASLATION_MODELS_DIR"} 2> /dev/null || true
}

# ------------------------------------------------------------------ 1. what the system has
SYSTEM=$(uname -s)
case "$SYSTEM" in
    Linux)
        say "TASlation for Linux - installer (EXPERIMENTAL: the Linux port is not released yet, and this script is in"
        say "English alone; the window's part needs an X11 session)."
        ;;
    Darwin)
        say "TASlation for macOS - installer (EXPERIMENTAL: the macOS port is not released yet, and this script is in"
        say "English alone; it needs a Mac with Apple silicon)."
        ;;
    *) stop "install.sh is for Linux and macOS. On Windows run install.cmd." ;;
esac
step "This computer"
[ "$(id -u)" -ne 0 ] || stop "Run install.sh as yourself, not as root: it installs nothing into the system."
[ -f "$ROOT/setup_models.py" ] && [ -f "$ROOT/pyproject.toml" ] || stop "install.sh must lie in TASlation's folder."
if [ "$SYSTEM" = Darwin ]; then
    macos_system
else
    linux_system
fi
BEFORE=$(fingerprint)

# ------------------------------------------------------------------ 2. the program files
step "The program files"
if [ -x "$VPY" ] && "$VPY" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2> /dev/null; then
    ok "program files' Python already there ($VENV)"
else
    if ! "$PYBIN" -c 'import venv, ensurepip' 2> /dev/null; then
        how="your distribution's package manager"
        [ "$FAMILY" != apt ] || how="sudo apt-get install python$PYVER-venv"
        [ "$SYSTEM" != Darwin ] || how="python.org's installer or Homebrew's python@$PYVER"
        stop "Python's venv module is missing: install it ($how), then run install.sh again."
    fi
    "$PYBIN" -m venv "$VENV" || stop "The program files' Python could not be made in $VENV."
    ok "program files' Python made ($VENV)"
fi

# (what is there: "gpu" for any GPU build - CUDA's, AMD's ROCm, Intel's XPU -, "cpu", "" for none; on macOS PyPI's
# one build, Metal's MPS in it, which says "cpu" here)
have=$("$VPY" -c 'import torch; v = torch.version
print("gpu" if (v.cuda or getattr(v, "hip", None) or getattr(v, "xpu", None)) else "cpu")' 2> /dev/null) || have=""
pip_install() { "$VPY" -m pip install --disable-pip-version-check "$@"; }
if [ -z "$have" ] && [ "$SYSTEM" = Darwin ]; then
    info "PyTorch (its build for Apple silicon, from PyPI) ..."
    pip_install torch || stop "PyTorch did not install: run install.sh again."
elif [ -z "$have" ]; then
    info "PyTorch ($TORCH_BUILD build) ..."
    pip_install torch --index-url "$TORCH_INDEX/$TORCH_BUILD" || stop "PyTorch did not install: run install.sh again."
elif [ "$have" = cpu ] && [ "$TORCH_BUILD" != cpu ]; then
    info "PyTorch's CPU build makes way for its GPU build ($TORCH_BUILD) ..."
    pip_install --force-reinstall --no-deps torch --index-url "$TORCH_INDEX/$TORCH_BUILD" \
        && pip_install torch --index-url "$TORCH_INDEX/$TORCH_BUILD" \
        || stop "PyTorch's GPU build did not install: run install.sh again."
elif [ "$SYSTEM" = Darwin ]; then
    ok "PyTorch already there (its build for Apple silicon)"
else
    ok "PyTorch already there ($have build)"
fi
# (the stamp: the extras, pyproject.toml's SHA-256 and the Python's version - a pyproject.toml that changed, or a
# Python that did, installs the packages again; TASlation's own code needs no install: it is installed as editable)
install_stamp() {
    "$VPY" -c 'import hashlib, platform, sys
print("taslation[backup]", hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest(), platform.python_version())' \
        "$ROOT/pyproject.toml" 2> /dev/null
}
stamp=$(install_stamp) || stamp=""
if [ -n "$stamp" ] && [ "$(cat "$INSTALL_STAMP" 2> /dev/null)" = "$stamp" ] && [ -x "$VENV/bin/taslation" ] \
    && "$VPY" -c 'import taslation' 2> /dev/null; then
    ok "TASlation and its packages already there"
else
    info "TASlation and its packages ..."
    pip_install -e "$ROOT[backup]" || stop "TASlation's packages did not install: run install.sh again."
    [ -z "$stamp" ] || printf '%s\n' "$stamp" > "$INSTALL_STAMP"
fi
ok "program files ready"

# the compositing manager, in an X11 session: without one the see-through layer's clear pixels show black, and the
# window does not start its layer (capture.x11.overlay)
if [ "$SESSION" = x11 ]; then
    composited=$("$VPY" -c 'from taslation.capture.x11 import xlib
c = xlib.Connection()
with c.use():
    print("yes" if c.compositing() else "no")
c.close()' 2> /dev/null) || composited=""
    case "$composited" in
        yes) ok "a compositing manager runs" ;;
        no)
            warn "no compositing manager runs: TASlation's see-through window needs one"
            warn "(most desktops have one; with a plain window manager, picom)"
            ;;
        *) info "whether a compositing manager runs could not be asked of the X server" ;;
    esac
fi

# ------------------------------------------------------------------ 3. and 4. the models and the translation program
SETUP="$ROOT/setup_models.py"
# setup_models.py run with its arguments after *what* it installs; where it fails, what it printed says why and this
# says what to do (its exit codes, taslation/translator_install.py: 3 stopped, 4 too little disk space, 5 the server
# refused the file or no longer has it - running again does not help there; any other: run again, the files that
# came whole are kept, and the translation program's and the translation model's partial downloads too)
setup() {
    local what=$1 code
    shift
    "$VPY" -u "$SETUP" "$@"
    code=$?
    case "$code" in
        0) return 0 ;;
        3) stop "$what: stopped, nothing installed." ;;
        4) stop "$what: not installed - free some disk space, then run install.sh again." ;;
        5) stop "$what: not installed (the reason is above; running install.sh again will not help)." ;;
        *) stop "$what: not installed - run install.sh again." ;;
    esac
}

step "Reading models and fonts"
if [ -n "$NO_MODELS" ]; then
    info "left out (--no-models)"
else
    setup "The reading models and the fonts" --brief --font --fonts
fi

step "The translation program"
setup "The translation program" --engine "$ENGINE" --brief --keep-partial

if [ -z "$NO_MODELS" ]; then
    step "The translation model"
    if [ -z "$LANGUAGE_NAME" ] && [ -t 0 ]; then
        read -r -p "  Translate into which language? [English] " LANGUAGE_NAME || LANGUAGE_NAME=""
    fi
    LANGUAGE_NAME=${LANGUAGE_NAME:-English}
    setup "The translation model" --translator-for "$LANGUAGE_NAME" --brief --keep-partial
    [ "$LANGUAGE_NAME" = English ] || info "Choose $LANGUAGE_NAME in the To: box of TASlation's window."
fi

if [ -n "$BEFORE" ] && [ "$BEFORE" = "$(fingerprint)" ]; then
    say ""
    say "Nothing was changed: everything was already installed here."
fi

# ------------------------------------------------------------------ 5. the final check
step "Final check"
report=$("$VENV/bin/taslation" doctor 2>&1)
code=$?
printf '%s\n' "$report" | sed 's/^/    /'
gpu_line=$(printf '%s\n' "$report" | grep -m 1 '^[[:space:]]*the GPU could not be used:' || true)
if [ -n "$gpu_line" ]; then
    say ""
    warn "The translation program could not use the GPU: ${gpu_line#*the GPU could not be used:}"
    if [ "$SYSTEM" = Darwin ]; then
        warn "Metal is macOS's own: there is no graphics driver to install. Until it works TASlation translates on the"
        warn "processor; an update of macOS may help - run install.sh again afterwards to check."
    elif [ "$ENGINE" = cuda ]; then
        cuda=$("$VPY" -c 'import json, re, sys
pin = json.load(open(sys.argv[1], encoding="utf-8"))
name = pin["systems"]["linux-x64"]["variants"]["cuda"][0]["file"]
print(re.search(r"cuda-(\d+)\.", name).group(1))' "$ROOT/engine-pin.json" 2> /dev/null) || cuda=""
        case "$cuda" in
            12) need=$DRIVER_FOR_CUDA_12 ;;
            13) need=$DRIVER_FOR_CUDA_13 ;;
            *) need="" ;;
        esac
        # (no apostrophe inside ${...:+...}: bash's parser takes it for a quote there)
        warn "NVIDIA's driver${NV_DRIVER:+ ($NV_DRIVER)} may be too old for it${cuda:+: the build is of CUDA $cuda}"
        [ -z "$need" ] || warn "(it needs NVIDIA's driver $need or newer)."
        warn "Until the driver is updated (your distribution's NVIDIA driver packages) TASlation translates on the"
        warn "processor; run install.sh again afterwards to check."
    else
        warn "The graphics driver${VK_MAKER:+ of $VK_MAKER} may be missing or too old (for AMD and Intel GPUs: Mesa's"
        warn "Vulkan driver); until then TASlation translates on the processor. Run install.sh again after updating it."
    fi
fi
say ""
if [ "$SYSTEM" = Darwin ]; then
    # (whether the launcher carries macOS's quarantine mark - a copy downloaded by a browser and unpacked by the Finder
    # does, a clone made with git does not -, for `macos_after`'s words on the first start by double-click: only looked
    # at, with getxattr through the program files' Python; install.sh takes the mark off nothing of its own)
    LAUNCHER_MARKED=$("$VPY" -c 'import ctypes, os, sys
get = ctypes.CDLL(None).getxattr
get.restype = ctypes.c_ssize_t
get.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int]
print(int(get(os.fsencode(sys.argv[1]), b"com.apple.quarantine", None, 0, 0, 0) >= 0))' "$ROOT/TASlation.command" \
        2> /dev/null) || LAUNCHER_MARKED=0
    if [ "$code" -eq 0 ]; then
        say "TASlation is installed (EXPERIMENTAL on macOS)."
    else
        say "TASlation cannot translate yet: the check above says what is missing. Run install.sh again."
    fi
    macos_after
elif [ "$code" -eq 0 ]; then
    say "TASlation is installed (EXPERIMENTAL on Linux). Start its window with: $VENV/bin/taslation gui"
else
    say "TASlation cannot translate yet: the check above says what is missing. Run install.sh again."
fi
exit 0

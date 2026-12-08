#!/usr/bin/env bash
# TASlation's installer for Linux - EXPERIMENTAL: the Linux port is not released (docs/DEVELOPMENT.md, "Other
# operating systems: where the port stands"), and this script says so as it starts. It does on Linux what install.ps1
# does on Windows, in English alone for now, from a clone of the repository (run it from anywhere: it works in its
# own folder):
#
#   1. what the system has: Linux on an x86-64 or 64-bit Arm processor, never as root (nothing is installed into the
#      system: everything goes into this folder); Python 3.11 or newer with venv (and tkinter for the window); the
#      desktop session (the window's part needs X11; Wayland is said, the commands without a window work anywhere)
#      and, in an X11 session, a compositing manager (checked once the program files are there); the GPU, which
#      chooses the builds as install.ps1 chooses them; the system's libraries TASlation and the translation program
#      load. A missing package is never installed here - this script never runs sudo -: the distribution's own command
#      for all that lacks is printed (apt, dnf or pacman; else the libraries' file names), and the run goes on, the
#      final check saying what still lacks;
#   2. the program files: .venv in this folder (kept when there), PyTorch from PyTorch's own index - its CUDA build
#      where nvidia-smi answers for an NVIDIA GPU (cu126 from Maxwell to Ada, cu130 for Blackwell, as install.ps1's
#      $TorchCudaBuilds, with Linux's driver minimums), else its CPU build; a CPU build there is replaced where a GPU
#      build runs, any GPU build there is kept -, then TASlation itself (pip install -e .[backup]);
#   3. the models and fonts through setup_models.py, which shows each licence and asks for it as it asks on Windows
#      (the OCR models' CC BY-NC-SA, the page models' terms, the PLaMo Community License): nothing is agreed here;
#   4. the translation program through setup_models.py --engine: CUDA's build with an NVIDIA GPU (x86-64 alone),
#      Vulkan's with a GPU of another maker (AMD's with amdgpu, Intel's with i915 or xe, another's with a driver of its
#      own; NVIDIA's cards and those of virtual machines never), else the CPU build - install.ps1's rule
#      (Select-EngineVariant), the GPUs found in sysfs where Windows asks its display adapters;
#   5. the final check, `taslation doctor`, whose lines are shown; where the GPU build could not use the GPU, what
#      helps is said (the graphics driver, and for the CUDA build the driver CUDA's version needs).
#
# Options: --language NAME (the language to translate into: English unless asked at the console), --no-models (or
# TASLATION_INSTALL_NO_MODELS=1: no model, font or translation model is downloaded - the Linux workflow runs the
# script so on a clean runner -; the translation program is still installed), --help. Not on Linux: the
# experimental PyTorch builds for Intel and AMD GPUs (Windows' install.ps1 offers them), arm64's CUDA build (not
# pinned), a shortcut in the desktop's menu, the questions about updates. Nothing here reaches the network but pip,
# the package index and setup_models.py's downloads; nothing is sent anywhere.

set -u -o pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P) || exit 1
VENV="$ROOT/.venv"
VPY="$VENV/bin/python"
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

say() { printf '%s\n' "$*"; }
step() { printf '\n== %s\n' "$*"; }
ok() { printf '  ok  %s\n' "$*"; }
info() { printf '  ..  %s\n' "$*"; }
warn() { printf '  !!  %s\n' "$*"; }
stop() {
    printf '\n%s\n' "$*" >&2
    exit 1
}

usage() {
    cat << 'EOF'
Usage: ./install.sh [--language NAME] [--no-models]

Installs TASlation into this folder on Linux (EXPERIMENTAL): its program files in .venv, the reading models and
fonts (you are asked to agree to their licences), the translation program and the translation model for NAME
(English unless you answer otherwise at the console), then runs `taslation doctor`. Nothing is installed into the
system and sudo is never run: a missing system package is named with your distribution's command.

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

say "TASlation for Linux - installer (EXPERIMENTAL: the Linux port is not released yet, and this script is in English"
say "alone; the window's part needs an X11 session)."

# ------------------------------------------------------------------ 1. what the system has
step "This computer"
[ "$(uname -s)" = Linux ] || stop "install.sh is for Linux. On Windows run install.cmd."
[ "$(id -u)" -ne 0 ] || stop "Run install.sh as yourself, not as root: it installs nothing into the system."
[ -f "$ROOT/setup_models.py" ] && [ -f "$ROOT/pyproject.toml" ] || stop "install.sh must lie in TASlation's folder."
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
    stop "TASlation needs Python 3.11 or newer (with venv and tkinter)${hint:+: $hint}. An older release of the
distribution may need a newer Python from its own repositories; PYTHON=/path/to/python3 ./install.sh names one."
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

# ------------------------------------------------------------------ 2. the program files
step "The program files"
if [ -x "$VPY" ] && "$VPY" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2> /dev/null; then
    ok "program files' Python already there ($VENV)"
else
    if ! "$PYBIN" -c 'import venv, ensurepip' 2> /dev/null; then
        how="your distribution's package manager"
        [ "$FAMILY" != apt ] || how="sudo apt-get install python$PYVER-venv"
        stop "Python's venv module is missing: install it ($how), then run install.sh again."
    fi
    "$PYBIN" -m venv "$VENV" || stop "The program files' Python could not be made in $VENV."
    ok "program files' Python made ($VENV)"
fi

# (what is there: "gpu" for any GPU build - CUDA's, AMD's ROCm, Intel's XPU -, "cpu", "" for none)
have=$("$VPY" -c 'import torch; v = torch.version
print("gpu" if (v.cuda or getattr(v, "hip", None) or getattr(v, "xpu", None)) else "cpu")' 2> /dev/null) || have=""
pip_install() { "$VPY" -m pip install --disable-pip-version-check "$@"; }
if [ -z "$have" ]; then
    info "PyTorch ($TORCH_BUILD build) ..."
    pip_install torch --index-url "$TORCH_INDEX/$TORCH_BUILD" || stop "PyTorch did not install: run install.sh again."
elif [ "$have" = cpu ] && [ "$TORCH_BUILD" != cpu ]; then
    info "PyTorch's CPU build makes way for its GPU build ($TORCH_BUILD) ..."
    pip_install --force-reinstall --no-deps torch --index-url "$TORCH_INDEX/$TORCH_BUILD" \
        && pip_install torch --index-url "$TORCH_INDEX/$TORCH_BUILD" \
        || stop "PyTorch's GPU build did not install: run install.sh again."
else
    ok "PyTorch already there ($have build)"
fi
info "TASlation and its packages ..."
pip_install -e "$ROOT[backup]" || stop "TASlation's packages did not install: run install.sh again."
ok "program files ready"

# the compositing manager, in an X11 session: without one the see-through layer's clear pixels show black, and the
# window does not start its layer (capture.x11.overlay)
if [ "$SESSION" = x11 ]; then
    composited=$("$VPY" - 2> /dev/null << 'EOF'
from taslation.capture.x11 import xlib

c = xlib.Connection()
with c.use():
    print("yes" if c.compositing() else "no")
c.close()
EOF
    ) || composited=""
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

# ------------------------------------------------------------------ 5. the final check
step "Final check"
report=$("$VENV/bin/taslation" doctor 2>&1)
code=$?
printf '%s\n' "$report" | sed 's/^/    /'
gpu_line=$(printf '%s\n' "$report" | grep -m 1 '^[[:space:]]*the GPU could not be used:' || true)
if [ -n "$gpu_line" ]; then
    say ""
    warn "The translation program could not use the GPU: ${gpu_line#*the GPU could not be used:}"
    if [ "$ENGINE" = cuda ]; then
        cuda=$("$VPY" - "$ROOT/engine-pin.json" << 'EOF' 2> /dev/null
import json, re, sys

pin = json.load(open(sys.argv[1], encoding="utf-8"))
name = pin["systems"]["linux-x64"]["variants"]["cuda"][0]["file"]
print(re.search(r"cuda-(\d+)\.", name).group(1))
EOF
        ) || cuda=""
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
if [ "$code" -eq 0 ]; then
    say "TASlation is installed (EXPERIMENTAL on Linux). Start its window with: $VENV/bin/taslation gui"
else
    say "TASlation cannot translate yet: the check above says what is missing. Run install.sh again."
fi
exit 0

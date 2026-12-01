<#
Helpers of the GPU computer's checks on GitHub's runners (.github/workflows/gpu-checks.yml), dot-sourced by its steps
(PowerShell 7).

What a job's summary gives besides the tools' own reports (the machine, the screen, the times of the run, the sizes of
the caches) goes to facts.json in the checks' folder (RUNNER_TEMP\gpu-checks), which goes into the job's artifact: the
runner's own figures, nothing of a person and nothing of the dataset. The translation program and the translation
model are installed by setup_models.py, as install.ps1 installs them (the workflow's steps); what is read here is only
what they pin (engine-pin.json, taslation\translate\models.py), for the caches' keys, and what was installed (the
engine folder's stamp), for the facts. Nothing here downloads or starts a program.
#>
Set-StrictMode -Version 3.0

$ChecksDir = Join-Path $env:RUNNER_TEMP 'gpu-checks'
$null = New-Item -ItemType Directory -Force -Path $ChecksDir
$FactsFile = Join-Path $ChecksDir 'facts.json'
# where setup_models.py --engine puts the translation program
$EngineDir = Join-Path $(if ($env:GITHUB_WORKSPACE) { $env:GITHUB_WORKSPACE } else { $PWD.Path }) 'engine'
$ProgressPreference = 'SilentlyContinue'  # (Invoke-WebRequest's progress bar slows a large download down)
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }

function Get-Facts {
    if (-not (Test-Path -LiteralPath $FactsFile)) { return [ordered]@{} }
    $facts = Get-Content -LiteralPath $FactsFile -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
    if ($null -eq $facts) { return [ordered]@{} }
    return $facts
}

function Set-Fact([string]$Name, $Value) {
    $facts = Get-Facts
    $facts[$Name] = $Value
    Set-Content -LiteralPath $FactsFile -Value ($facts | ConvertTo-Json -Depth 8) -Encoding utf8
}

# The size of a folder or a file in GB; $null when there is none.
function Get-FolderGB([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return $null }
    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.PSIsContainer) { return [math]::Round($item.Length / 1GB, 2) }
    $sum = (Get-ChildItem -LiteralPath $Path -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
    if ($null -eq $sum) { $sum = 0 }
    return [math]::Round($sum / 1GB, 2)
}

# The screen: its size as Windows has it now, and the sizes the display offers, through user32 (no window is looked at).
if (-not ('GpuChecks.Display' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace GpuChecks {
    public static class Display {
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        struct DEVMODE {
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmDeviceName;
            public short dmSpecVersion, dmDriverVersion, dmSize, dmDriverExtra;
            public int dmFields;
            public int dmPositionX, dmPositionY, dmDisplayOrientation, dmDisplayFixedOutput;
            public short dmColor, dmDuplex, dmYResolution, dmTTOption, dmCollate;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmFormName;
            public short dmLogPixels;
            public int dmBitsPerPel, dmPelsWidth, dmPelsHeight, dmDisplayFlags, dmDisplayFrequency;
            public int dmICMMethod, dmICMIntent, dmMediaType, dmDitherType, dmReserved1, dmReserved2;
            public int dmPanningWidth, dmPanningHeight;
        }

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        static extern bool EnumDisplaySettingsW(string device, int mode, ref DEVMODE dm);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        static extern int ChangeDisplaySettingsW(ref DEVMODE dm, int flags);

        const int CurrentSettings = -1;
        const int PelsWidth = 0x80000, PelsHeight = 0x100000;

        static DEVMODE Blank() {
            DEVMODE dm = new DEVMODE();
            dm.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE));
            return dm;
        }

        // "WIDTHxHEIGHT at BITS bit, HZ Hz", or "" when Windows says nothing
        public static string Current() {
            DEVMODE dm = Blank();
            if (!EnumDisplaySettingsW(null, CurrentSettings, ref dm)) return "";
            return dm.dmPelsWidth + "x" + dm.dmPelsHeight + " at " + dm.dmBitsPerPel + " bit, " + dm.dmDisplayFrequency + " Hz";
        }

        // the sizes the primary display offers, "WIDTHxHEIGHT", each once
        public static string[] Modes() {
            List<string> seen = new List<string>();
            DEVMODE dm = Blank();
            for (int i = 0; EnumDisplaySettingsW(null, i, ref dm); i++) {
                string size = dm.dmPelsWidth + "x" + dm.dmPelsHeight;
                if (!seen.Contains(size)) seen.Add(size);
                dm = Blank();
            }
            return seen.ToArray();
        }

        // the primary display set to width x height for this session (not written to the registry): Windows' answer,
        // 0 when it was changed (DISP_CHANGE_SUCCESSFUL), -99 when the current settings could not be read
        public static int Change(int width, int height) {
            DEVMODE dm = Blank();
            if (!EnumDisplaySettingsW(null, CurrentSettings, ref dm)) return -99;
            dm.dmPelsWidth = width;
            dm.dmPelsHeight = height;
            dm.dmFields = PelsWidth | PelsHeight;
            return ChangeDisplaySettingsW(ref dm, 0);
        }
    }
}
'@
}

function Get-Screen {
    try { return [GpuChecks.Display]::Current() } catch { return "unknown ($($_.Exception.GetType().Name))" }
}

# The screen set to *Size* ("WIDTHxHEIGHT", or "as-is"), when the display offers that size; never fails the step (the
# run then says on which screen it ran). The runner is deleted after the job, and the change is not kept even there.
function Set-Screen([string]$Size) {
    $before = Get-Screen
    $result = [ordered]@{ asked = $Size; before = $before; after = $before; offered = @(); answer = $null }
    if ($Size -eq 'as-is') { return $result }
    if ($Size -notmatch '^(\d{3,4})x(\d{3,4})$') { $result.answer = 'not WIDTHxHEIGHT'; return $result }
    $width = [int]$Matches[1]
    $height = [int]$Matches[2]
    try {
        $result.offered = @([GpuChecks.Display]::Modes())
        if ($result.offered -notcontains "${width}x${height}") {
            $result.answer = 'not offered by the display'
        } else {
            $result.answer = [GpuChecks.Display]::Change($width, $height)
        }
    } catch {
        $result.answer = "failed ($($_.Exception.GetType().Name))"
    }
    $result.after = Get-Screen
    return $result
}

function Get-MachineFacts {
    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    $cpu = @(Get-CimInstance -ClassName Win32_Processor)
    return [ordered]@{
        os = "$($os.Caption) $($os.Version)"
        cpu = $cpu[0].Name.Trim()
        cores = ($cpu | Measure-Object -Property NumberOfCores -Sum).Sum
        logical_processors = ($cpu | Measure-Object -Property NumberOfLogicalProcessors -Sum).Sum
        ram_gb = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)  # (the size is in KB)
        gpus = @(Get-CimInstance -ClassName Win32_VideoController | ForEach-Object { $_.Name })
        session = (Get-Process -Id $PID).SessionId
        interactive = [Environment]::UserInteractive
        screen = Get-Screen
    }
}

# The translation program's pin (engine-pin.json in the checkout, the one file that names it, as install.ps1 and
# setup_models.py read it): its release's tag, checked to be one of llama.cpp's (b and a number).
function Get-EnginePin([string]$Path = 'engine-pin.json') {
    $pin = Get-Content -LiteralPath $Path -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
    $tag = "$($pin['tag'])"
    if ($tag -notmatch '^b\d+$') { throw "engine-pin.json names the release '$tag', not one of llama.cpp's" }
    if (-not $pin['variants'] -or -not $pin['variants']['cpu']) { throw 'engine-pin.json has no cpu variant' }
    return [ordered]@{ tag = $tag }
}

# PLaMo 3 Translate 2B's pinned SHA-256 (taslation\translate\models.py, `PLAMO`: what setup_models.py checks its file
# against), read from the source without running it.
function Get-PlamoPin([string]$Path = 'taslation/translate/models.py') {
    $source = Get-Content -LiteralPath $Path -Raw -Encoding utf8
    $m = [regex]::Match($source, '(?ms)^PLAMO = TranslatorModel\(.*?\bsha256="([0-9a-f]{64})"')
    if (-not $m.Success) { throw "no pinned SHA-256 of PLaMo in $Path" }
    return $m.Groups[1].Value
}

# What the translation program is here: the release and variant its stamp says (engine-installed.json, which
# setup_models.py writes; the program itself is not run) and its folder's size. Throws without the program or stamp.
function Get-EngineFacts([string]$Dir = $EngineDir) {
    $exe = Join-Path $Dir 'llama-server.exe'
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw "no $exe" }
    $stampFile = Join-Path $Dir 'engine-installed.json'
    if (-not (Test-Path -LiteralPath $stampFile -PathType Leaf)) { throw "no $stampFile" }
    $stamp = Get-Content -LiteralPath $stampFile -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
    return [ordered]@{ tag = "$($stamp['tag'])"; variant = "$($stamp['variant'])"; program_gb = Get-FolderGB $Dir }
}

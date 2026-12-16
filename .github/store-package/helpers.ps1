<#
Helpers of the trial MSIX package's check (.github/workflows/store-package.yml), dot-sourced by its steps
(PowerShell 7). As the install check's helpers do: every check a step makes is written down in results.jsonl in the
check folder (RUNNER_TEMP\store-package), and what the job summary gives besides in facts.json there; summary.py makes
the job summary from both, and the folder is the job's artifact (never the package itself, which is in
RUNNER_TEMP\store-build). The package's cmdlets (Add-AppxPackage and the others) run in Windows PowerShell 5.1, whose
Appx module is the system's own (Invoke-Appx). Nothing here installs anything by itself.
#>
Set-StrictMode -Version 3.0

$CheckDir = Join-Path $env:RUNNER_TEMP 'store-package'
$null = New-Item -ItemType Directory -Force -Path $CheckDir
$BuildDir = Join-Path $env:RUNNER_TEMP 'store-build'
$ResultsFile = Join-Path $CheckDir 'results.jsonl'
$FactsFile = Join-Path $CheckDir 'facts.json'
$PackageName = 'TASlation.Trial'          # tools/build_msix.py's IDENTITY_NAME
$Alias = 'taslation-trial-python.exe'     # tools/build_msix.py's ALIAS: python\python.exe run in the package
$AliasPath = Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps\$Alias"
$PkgDir = $env:PKG_DIR                    # set by the install step for the steps after it
$StateDir = Join-Path $env:USERPROFILE '.taslation'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }

function ConvertTo-CommandText([string]$Text, [switch]$Property) {
    $t = $Text.Replace('%', '%25').Replace("`r", '%0D').Replace("`n", '%0A')
    if ($Property) { $t = $t.Replace(':', '%3A').Replace(',', '%2C') }
    return $t
}

# One check of step *Step*: *Ok* $true (passed), $false (failed: Complete-Step then fails the step) or $null (cannot be
# shown on this runner, or a finding that fails nothing: said plainly, as a warning).
function Add-Check([string]$Step, [string]$What, $Ok, [string]$Detail = '') {
    if ($null -ne $Ok) { $Ok = [bool]$Ok }
    $mark = 'ok'
    if ($Ok -eq $false) { $mark = 'FAILED' } elseif ($null -eq $Ok) { $mark = 'not shown' }
    $line = '{0,-10} {1}' -f $mark, $What
    if ($Detail) { $line += " ($Detail)" }
    Write-Host $line
    $message = $What
    if ($Detail) { $message += " ($Detail)" }
    if ($Ok -eq $false) {
        Write-Host ('::error title={0}::{1}' -f (ConvertTo-CommandText $Step -Property), (ConvertTo-CommandText $message))
    } elseif ($null -eq $Ok) {
        Write-Host ('::warning title={0}::{1}' -f (ConvertTo-CommandText $Step -Property), (ConvertTo-CommandText "not shown: $message"))
    }
    $record = [ordered]@{ step = $Step; what = $What; ok = $Ok; detail = $Detail }
    Add-Content -LiteralPath $ResultsFile -Value ($record | ConvertTo-Json -Compress) -Encoding utf8
}

function Get-Results {
    if (-not (Test-Path -LiteralPath $ResultsFile)) { return @() }
    return @(Get-Content -LiteralPath $ResultsFile -Encoding utf8 | Where-Object { $_ } | ForEach-Object { $_ | ConvertFrom-Json })
}

# The end of a step: exit code 1 when one of its checks failed, else 0.
function Complete-Step([string]$Step) {
    $failed = @(Get-Results | Where-Object { $_.step -eq $Step -and $_.ok -eq $false })
    if ($failed.Count -gt 0) { exit 1 }
    exit 0
}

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

# A command of Windows PowerShell 5.1 (the Appx module's cmdlets), its output and exit code.
function Invoke-Appx([string]$Command) {
    $out = & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "`$ErrorActionPreference = 'Stop'; $Command" 2>&1
    return [pscustomobject]@{ Code = $LASTEXITCODE; Output = (@($out | ForEach-Object { "$_" }) -join "`n") }
}

# The installed trial package (Get-AppxPackage), $null when there is none.
function Get-TrialPackage {
    $r = Invoke-Appx "Get-AppxPackage -Name '$PackageName' | Select-Object Name, Version, PackageFullName, PackageFamilyName, InstallLocation, SignatureKind, Status | ConvertTo-Json -Compress"
    if ($r.Code -ne 0 -or -not $r.Output.Trim()) { return $null }
    try { return ($r.Output | ConvertFrom-Json) } catch { return $null }
}

# The size of a folder and everything in it, in MB; $null when there is no such folder.
function Get-FolderMB([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return $null }
    $sum = (Get-ChildItem -LiteralPath $Path -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
    if ($null -eq $sum) { $sum = 0 }
    return [math]::Round($sum / 1MB, 1)
}

# The processes whose program is in the installed package's folder, each with its package identity.
function Get-PackageProcesses {
    if (-not $PkgDir) { return @() }
    $prefix = $PkgDir.TrimEnd('\') + '\'
    return @(Get-CimInstance -ClassName Win32_Process | Where-Object {
        $_.ExecutablePath -and $_.ExecutablePath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)
    } | ForEach-Object {
        [pscustomobject]@{
            Id = [int]$_.ProcessId; Name = $_.Name; Parent = [int]$_.ParentProcessId
            Program = $_.ExecutablePath.Substring($prefix.Length); CommandLine = "$($_.CommandLine)"
            Package = [StoreTrial.Native]::PackageOf([int]$_.ProcessId)
        }
    })
}

# "the package's" / "none" / "another: NAME" / "not readable" for a package identity PackageOf gave.
function Format-Identity($Package) {
    if ($null -eq $Package) { return 'not readable' }
    if ($Package -eq '') { return 'none' }
    if ($Package -eq $env:PKG_FULL) { return "the package's" }
    return "another: $Package"
}

if (-not ('StoreTrial.Native' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

namespace StoreTrial {
    public class WindowInfo {
        public long Handle; public string Title; public string Class; public bool Visible;
        public int Left; public int Top; public int Right; public int Bottom;
    }

    public static class Native {
        [DllImport("kernel32.dll", SetLastError = true)] static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
        [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
        static extern int GetPackageFullName(IntPtr process, ref uint length, StringBuilder name);
        delegate bool EnumProc(IntPtr hwnd, IntPtr lparam);
        [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc callback, IntPtr lparam);
        [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
        [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hwnd);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int max);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr hwnd, StringBuilder text, int max);
        [StructLayout(LayoutKind.Sequential)] struct RECT { public int Left, Top, Right, Bottom; }
        [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr hwnd, out RECT rect);
        [DllImport("user32.dll")] static extern bool PostMessage(IntPtr hwnd, uint msg, IntPtr wparam, IntPtr lparam);
        [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
        [DllImport("user32.dll")] public static extern int GetSystemMetrics(int index);

        // The package full name of process pid: "" when it has none, null when it cannot be asked.
        public static string PackageOf(int pid) {
            IntPtr handle = OpenProcess(0x1000, false, pid);  // PROCESS_QUERY_LIMITED_INFORMATION
            if (handle == IntPtr.Zero) return null;
            try {
                uint length = 0;
                int rc = GetPackageFullName(handle, ref length, null);
                if (rc == 15700) return "";  // APPMODEL_ERROR_NO_PACKAGE
                if (rc != 122) return null;  // ERROR_INSUFFICIENT_BUFFER: the length is known now
                StringBuilder name = new StringBuilder((int)length);
                rc = GetPackageFullName(handle, ref length, name);
                return rc == 0 ? name.ToString() : null;
            } finally { CloseHandle(handle); }
        }

        // The top-level windows of process pid.
        public static List<WindowInfo> WindowsOf(int pid) {
            List<WindowInfo> found = new List<WindowInfo>();
            EnumWindows(delegate (IntPtr hwnd, IntPtr lparam) {
                uint owner;
                GetWindowThreadProcessId(hwnd, out owner);
                if (owner != (uint)pid) return true;
                StringBuilder title = new StringBuilder(512);
                GetWindowText(hwnd, title, 512);
                StringBuilder cls = new StringBuilder(256);
                GetClassName(hwnd, cls, 256);
                RECT r;
                GetWindowRect(hwnd, out r);
                found.Add(new WindowInfo { Handle = hwnd.ToInt64(), Title = title.ToString(), Class = cls.ToString(),
                                           Visible = IsWindowVisible(hwnd), Left = r.Left, Top = r.Top, Right = r.Right,
                                           Bottom = r.Bottom });
                return true;
            }, IntPtr.Zero);
            return found;
        }

        // WM_CLOSE to a window: what its close box does.
        public static bool Close(long hwnd) { return PostMessage(new IntPtr(hwnd), 0x0010, IntPtr.Zero, IntPtr.Zero); }
    }
}
'@
}

# A part of the screen as a PNG file (the screen's own pixels: what a person sees there).
function Save-ScreenPart([int]$Left, [int]$Top, [int]$Width, [int]$Height, [string]$Path) {
    Add-Type -AssemblyName System.Drawing
    $bitmap = [System.Drawing.Bitmap]::new($Width, $Height)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    try {
        $graphics.CopyFromScreen($Left, $Top, 0, 0, [System.Drawing.Size]::new($Width, $Height))
        $bitmap.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $graphics.Dispose()
        $bitmap.Dispose()
    }
}

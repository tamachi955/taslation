<#
Helpers of the trial MSIX package's check (.github/workflows/store-package.yml), dot-sourced by its steps
(PowerShell 7). As the install check's helpers do: every check a step makes is written down in results.jsonl in the
check folder (RUNNER_TEMP\store-package), and what the job summary gives besides in facts.json there; summary.py makes
the job summary from both, and the folder is the job's artifact (never the packages themselves, which are in
RUNNER_TEMP\store-build). The package's cmdlets (Add-AppxPackage and the others) run in Windows PowerShell 5.1, whose
Appx module is the system's own (Invoke-Appx). Nothing here installs anything unless a step asks (Install-Package).

Both forms tools/build_msix.py packs have one identity (build.json's): the trial form, with the alias the checks run
through, is installed first and removed; then the store form, with the Start entry alone.
#>
Set-StrictMode -Version 3.0

$CheckDir = Join-Path $env:RUNNER_TEMP 'store-package'
$null = New-Item -ItemType Directory -Force -Path $CheckDir
$BuildDir = Join-Path $env:RUNNER_TEMP 'store-build'
$ResultsFile = Join-Path $CheckDir 'results.jsonl'
$FactsFile = Join-Path $CheckDir 'facts.json'
$BuildFacts = Join-Path $BuildDir 'build.json'
$PackageName = 'TASlation.Trial'          # tools/build_msix.py's IDENTITY_NAME, the placeholder; the build's own below
if (Test-Path -LiteralPath $BuildFacts) {
    try { $named = (Get-Content -LiteralPath $BuildFacts -Raw -Encoding utf8 | ConvertFrom-Json).identity.name; if ($named) { $PackageName = "$named" } } catch { }
}
$Publisher = 'CN=TASlation trial'         # tools/build_msix.py's PUBLISHER, the placeholder; the build's own below
if (Test-Path -LiteralPath $BuildFacts) {
    try { $named = (Get-Content -LiteralPath $BuildFacts -Raw -Encoding utf8 | ConvertFrom-Json).identity.publisher; if ($named) { $Publisher = "$named" } } catch { }
}
$Alias = 'taslation-trial-python.exe'     # tools/build_msix.py's ALIAS: python\python.exe run in the package
$AliasPath = Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps\$Alias"
$GuiParameters = '-I -m taslation gui'    # tools/build_msix.py's GUI_PARAMETERS: the Start entry's
$NoticeTitle = 'Before you start'         # taslation.notice.TITLES['en']: the legal notice, the window's first
$PkgDir = $env:PKG_DIR                    # set by an install step for the steps after it
# TASlation's state folder as the probe step found it from outside the package (the program names it: the place it
# writes may be redirected into the package's own data folder); before that, the place it had when it was not
$StateDir = if ($env:STATE_OUTSIDE) { $env:STATE_OUTSIDE } else { Join-Path $env:USERPROFILE '.taslation' }
# Microsoft's C++ runtime as its redistributable puts it into System32 (the framework package holds the same names)
$CppRuntimeFiles = @('msvcp140.dll', 'msvcp140_1.dll', 'msvcp140_2.dll', 'msvcp140_atomic_wait.dll',
    'msvcp140_codecvt_ids.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'vcruntime140_threads.dll', 'concrt140.dll',
    'vccorlib140.dll')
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

# Python modules that leave a mark when imported, in folder *Into*: torch.py, numpy.py, a taslation package, a
# sitecustomize and a usercustomize, each of which makes the empty file <Markers>\<Label>-<its name> and nothing else.
# The files made.
function New-MarkingModules([string]$Into, [string]$Markers, [string]$Label) {
    $null = New-Item -ItemType Directory -Force -Path (Join-Path $Into 'taslation'), $Markers
    $made = @()
    foreach ($rel in @('torch.py', 'numpy.py', 'taslation\__init__.py', 'sitecustomize.py', 'usercustomize.py')) {
        $mark = Join-Path $Markers "$Label-$($rel.Replace('\', '-'))"
        $path = Join-Path $Into $rel
        Set-Content -LiteralPath $path -Value "open(r'$mark', 'w').close()" -Encoding ascii
        $made += $path
    }
    return $made
}

# The marks New-MarkingModules' modules left in *Markers* (their names).
function Get-Marks([string]$Markers) {
    return @(Get-ChildItem -LiteralPath $Markers -File -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
}

# The installed package (Get-AppxPackage: either form, the one name), $null when there is none.
function Get-InstalledPackage {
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

# Where a path the package's program named is, seen from outside the package: a file a packaged program writes
# under LocalAppData or AppData is put in the package's own data folder (LocalAppData\Packages\<family>\LocalCache\
# Local or ...\Roaming); that place when the file is there, else the path as named.
function Resolve-PackagePath([string]$Path) {
    if (-not $Path -or -not $env:PKG_FAMILY) { return $Path }
    $own = Join-Path $env:LOCALAPPDATA "Packages\$($env:PKG_FAMILY)"
    if ($Path.StartsWith($own.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) { return $Path }
    foreach ($pair in @(@($env:LOCALAPPDATA, 'LocalCache\Local'), @($env:APPDATA, 'LocalCache\Roaming'))) {
        $base = "$($pair[0])".TrimEnd('\')
        if ($base -and $Path.StartsWith($base + '\', [StringComparison]::OrdinalIgnoreCase)) {
            $redirected = Join-Path (Join-Path $own $pair[1]) $Path.Substring($base.Length + 1)
            if (Test-Path -LiteralPath $redirected) { return $redirected }
        }
    }
    return $Path
}

# The installed package *Package* (Get-InstalledPackage's) as the one this step's helpers act on: PKG_DIR, PKG_FULL
# and PKG_FAMILY for this step (Get-PackageProcesses, Remove-Package, Start-EntryWindow).
function Use-Package($Package) {
    $script:PkgDir = $Package.InstallLocation
    $env:PKG_DIR = $Package.InstallLocation
    $env:PKG_FULL = $Package.PackageFullName
    $env:PKG_FAMILY = $Package.PackageFamilyName
}

# One form of the package installed (Add-AppxPackage): checks under *Step*, PKG_DIR, PKG_FULL and PKG_FAMILY set for
# this step and written for the steps after it; the package (Get-InstalledPackage's, with Seconds) or $null.
function Install-Package([string]$Step, [string]$Msix) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $r = Invoke-Appx "Add-AppxPackage -Path '$Msix'"
    if ($r.Output) { Write-Host $r.Output }
    Add-Check $Step "Add-AppxPackage installed $(Split-Path -Leaf $Msix)" ($r.Code -eq 0) "exit code $($r.Code), $([math]::Round($clock.Elapsed.TotalSeconds)) s"
    $pkg = Get-InstalledPackage
    Add-Check $Step "Get-AppxPackage lists $PackageName" ($null -ne $pkg)
    if (-not $pkg) { return $null }
    "PKG_DIR=$($pkg.InstallLocation)" >> $env:GITHUB_ENV
    "PKG_FULL=$($pkg.PackageFullName)" >> $env:GITHUB_ENV
    "PKG_FAMILY=$($pkg.PackageFamilyName)" >> $env:GITHUB_ENV
    Use-Package $pkg
    Add-Member -InputObject $pkg -NotePropertyName Seconds -NotePropertyValue ([math]::Round($clock.Elapsed.TotalSeconds, 1))
    Add-Check $Step 'the marker is in its program folder' (Test-Path -LiteralPath (Join-Path $pkg.InstallLocation 'app\taslation-packaged.txt'))
    return $pkg
}

# The C++ runtime DLLs a process held (compare-torch.py's inner reading *Seen*: its census), each with where it came
# from - 'framework' (the framework package in use, VCLIBS_DIR), 'package' (the installed package's own folder),
# 'System32', or 'other' - and its version; and the versions of the runtime's own names among them (numpy's renamed
# copy, msvcp140-<hash>.dll, is numpy's own and not counted).
function Get-RuntimeHeld($Seen) {
    $held = @()
    $census = $Seen['census']
    $paths = if ($census -and $census['vc_runtime']) { @($census['vc_runtime']) } else { @() }
    foreach ($path in $paths) {
        $from = 'other'
        foreach ($pair in @(@($env:VCLIBS_DIR, 'framework'), @($env:PKG_DIR, 'package'), @([Environment]::SystemDirectory, 'System32'))) {
            if ($pair[0] -and "$path".StartsWith("$($pair[0])".TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) { $from = $pair[1]; break }
        }
        $version = '?'
        try { $v = (Get-Item -LiteralPath $path -ErrorAction Stop).VersionInfo; $version = "$($v.FileMajorPart).$($v.FileMinorPart).$($v.FileBuildPart).$($v.FilePrivatePart)" } catch { }
        $held += [ordered]@{ name = (Split-Path -Leaf $path).ToLowerInvariant(); from = $from; version = $version; path = "$path" }
    }
    $own = @($held | Where-Object { $_['name'] -in $CppRuntimeFiles } | ForEach-Object { $_['version'] } | Sort-Object -Unique)
    return [ordered]@{ held = $held; versions = $own }
}

# The installed package removed (Remove-AppxPackage), with checks under *Step*: no longer listed, its folder, its
# alias and its own data folder gone.
function Remove-Package([string]$Step) {
    foreach ($p in @(Get-PackageProcesses)) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
    $r = Invoke-Appx "Remove-AppxPackage -Package '$($env:PKG_FULL)'"
    if ($r.Output) { Write-Host $r.Output }
    Add-Check $Step "Remove-AppxPackage removed $($env:PKG_FULL)" ($r.Code -eq 0) "exit code $($r.Code)"
    Add-Check $Step "Get-AppxPackage no longer lists $PackageName" ($null -eq (Get-InstalledPackage))
    $gone = $false
    for ($i = 0; $i -lt 60 -and -not $gone; $i++) { $gone = -not (Test-Path -LiteralPath $env:PKG_DIR); if (-not $gone) { Start-Sleep -Seconds 1 } }
    Add-Check $Step 'its installed folder is gone' $gone $env:PKG_DIR
    Add-Check $Step 'its alias is not there' (-not (Test-Path -LiteralPath $AliasPath)) $AliasPath
    $own = Join-Path $env:LOCALAPPDATA "Packages\$($env:PKG_FAMILY)"
    Add-Check $Step 'its own data folder (LocalAppData\Packages\<family>) is gone' (-not (Test-Path -LiteralPath $own)) $own
}

# The names of what TASlation's state folder holds now (the settings, the licence record, the logs, translations).
function Get-StateEntries {
    return @(Get-ChildItem -LiteralPath $StateDir -Force -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
}

# What stays of TASlation's state folder after a removal (the settings, the licence record, the logs, the translations
# kept: the models are in the package's own data folder, which goes with it): names and sizes only, as the fact *Name*.
function Save-WhatStays([string]$Name) {
    $entries = @(Get-ChildItem -LiteralPath $StateDir -Force -ErrorAction SilentlyContinue | ForEach-Object {
        $size = if ($_.PSIsContainer) { Get-FolderMB $_.FullName } else { [math]::Round($_.Length / 1MB, 1) }
        [ordered]@{ name = $_.Name; mb = $size } })
    Set-Fact $Name ([ordered]@{ folder = $StateDir; mb = (Get-FolderMB $StateDir); entries = $entries })
    Write-Host "What stays in $StateDir ($(Get-FolderMB $StateDir) MB): $(($entries | ForEach-Object { "$($_.name) ($($_.mb) MB)" }) -join ', ')"
}

# The window as a click on the Start menu's entry starts it - the shell activates the package's application
# TASlation - with checks under *Step*: python\pythonw.exe started with the manifest's parameters and the package
# identity, then its window as Watch-Window looks at it (*Picture*, *Expect*). Its facts, or $null when no process came.
function Start-EntryWindow([string]$Step, [string]$Picture, [string]$Expect = '') {
    $null = [StoreTrial.Native]::SetProcessDPIAware()
    foreach ($p in @(Get-PackageProcesses)) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
    $entry = "shell:AppsFolder\$($env:PKG_FAMILY)!TASlation"
    Write-Host "activating $entry"
    Start-Process -FilePath 'explorer.exe' -ArgumentList $entry
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $gui = $null
    while (-not $gui -and $clock.Elapsed.TotalSeconds -lt 120) {
        $gui = @(Get-PackageProcesses | Where-Object { $_.Program -eq 'python\pythonw.exe' }) | Select-Object -First 1
        if (-not $gui) { Start-Sleep -Seconds 1 }
    }
    Add-Check $Step 'the Start entry started python\pythonw.exe from the installed package' ($null -ne $gui) "$([math]::Round($clock.Elapsed.TotalSeconds)) s"
    if (-not $gui) { return $null }
    Add-Check $Step "with the manifest's parameters, $GuiParameters" ($gui.CommandLine.Contains($GuiParameters)) $gui.CommandLine
    Add-Check $Step 'and the package identity' ($gui.Package -eq $env:PKG_FULL) (Format-Identity $gui.Package)
    return (Watch-Window $Step $gui $clock $Picture $Expect)
}

# `python -m taslation gui` started through the trial form's alias with this step's environment (what a person's
# shell would pass on: a step's own variables reach it), with checks under *Step*: the package's python\python.exe
# running it with the package identity, then its window as Watch-Window looks at it (*Expect*; no picture). What it
# wrote to its console goes to *Console* and is shown when no window came. Its facts, or $null when no process came.
function Start-AliasWindow([string]$Step, [string]$Console, [string]$Expect = '') {
    $null = [StoreTrial.Native]::SetProcessDPIAware()
    foreach ($p in @(Get-PackageProcesses)) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
    Write-Host "starting $Alias -m taslation gui"
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $started = Start-Process -FilePath $AliasPath -ArgumentList @('-m', 'taslation', 'gui') -PassThru `
        -RedirectStandardOutput $Console -RedirectStandardError "$Console.err"
    $gui = $null
    while (-not $gui -and $clock.Elapsed.TotalSeconds -lt 120) {
        $gui = @(Get-PackageProcesses | Where-Object { $_.Program -eq 'python\python.exe' -and $_.CommandLine -like '*-m taslation gui*' }) | Select-Object -First 1
        if (-not $gui) {
            if ($started -and $started.HasExited) { break }
            Start-Sleep -Seconds 1
        }
    }
    Add-Check $Step "the alias started the package's python\python.exe with -m taslation gui" ($null -ne $gui) "$([math]::Round($clock.Elapsed.TotalSeconds)) s$(if ($started -and $started.HasExited) { ", it ended with exit code $($started.ExitCode)" })"
    $facts = $null
    if ($gui) {
        Add-Check $Step 'and the package identity' ($gui.Package -eq $env:PKG_FULL) (Format-Identity $gui.Package)
        $facts = Watch-Window $Step $gui $clock '' $Expect
    }
    if (-not $facts -or $facts['shown'] -eq 0) {
        foreach ($file in @($Console, "$Console.err")) {
            if (Test-Path -LiteralPath $file) { Get-Content -LiteralPath $file -Tail 40 -Encoding utf8 | ForEach-Object { Write-Host "  > $_" } }
        }
    }
    return $facts
}

# The window of the package's process *Gui* (Get-PackageProcesses'), the time from *Clock*, with checks under *Step*:
# a visible Tk top-level window of it (a message box of its own, class #32770, would be the start failing), titled
# *Expect* when that is given, its DPI awareness, a picture of it in *Picture* when that is given. Its windows are then
# closed as their close boxes close them and whatever of the package is left is ended. Its facts (shown: how many
# windows it showed).
function Watch-Window([string]$Step, $Gui, $Clock, [string]$Picture = '', [string]$Expect = '') {
    # (a list always: PowerShell gives $null for a script block that finds none, which has no Count under strict mode)
    $tk = { @([StoreTrial.Native]::WindowsOf($Gui.Id) | Where-Object { $_.Visible -and $_.Class -eq 'TkTopLevel' -and ($_.Right - $_.Left) -gt 40 -and ($_.Bottom - $_.Top) -gt 40 }) }
    $shown = @()
    while ($shown.Count -eq 0 -and $Clock.Elapsed.TotalSeconds -lt 240 -and $null -ne (Get-Process -Id $Gui.Id -ErrorAction SilentlyContinue)) {
        $shown = @(& $tk)
        if ($shown.Count -eq 0) { Start-Sleep -Seconds 1 }
    }
    $visible = @([StoreTrial.Native]::WindowsOf($Gui.Id) | Where-Object { $_.Visible })
    Add-Check $Step 'a window of TASlation is on the screen (a visible Tk top-level window of that process)' ($shown.Count -gt 0) (($visible | ForEach-Object { "'$($_.Title)' ($($_.Class))" }) -join ', ')
    $facts = [ordered]@{ seconds = [math]::Round($Clock.Elapsed.TotalSeconds, 1); shown = $shown.Count
        windows = @($visible | ForEach-Object { [ordered]@{ title = $_.Title; class = $_.Class; width = $_.Right - $_.Left; height = $_.Bottom - $_.Top } }) }
    if ($shown.Count -gt 0) {
        Start-Sleep -Seconds 5  # (drawn)
        $shown = @(& $tk)
        if ($Expect) {
            $titles = @($shown | ForEach-Object { $_.Title })
            Add-Check $Step "it is the legal notice, '$Expect', as at every start until it is dismissed" ($titles -contains $Expect) ($titles -join ', ')
        }
        # The kit's DPIAwarenessValidation reads the program's manifest alone (python.org's pythonw.exe declares
        # none); TASlation sets per-monitor awareness at its start (taslation.capture.enable_dpi_awareness): what its
        # windows have. Not shown when Windows does not say.
        $dpi = @($shown | ForEach-Object { [StoreTrial.Native]::DpiAwarenessOf($_.Handle) })
        $facts['dpi_awareness'] = $dpi
        $aware = $null
        if ($dpi.Count -gt 0 -and @($dpi | Where-Object { $_ -eq 'unknown' }).Count -eq 0) {
            $aware = @($dpi | Where-Object { $_ -notlike 'per-monitor*' }).Count -eq 0
        }
        Add-Check $Step 'its windows are per-monitor DPI aware (set by TASlation at its start)' $aware ($dpi -join ', ')
        if ($Picture -and $shown.Count -gt 0) {
            $left = [math]::Max(($shown | Measure-Object -Property Left -Minimum).Minimum, [StoreTrial.Native]::GetSystemMetrics(76))
            $top = [math]::Max(($shown | Measure-Object -Property Top -Minimum).Minimum, [StoreTrial.Native]::GetSystemMetrics(77))
            $right = [math]::Min(($shown | Measure-Object -Property Right -Maximum).Maximum, [StoreTrial.Native]::GetSystemMetrics(76) + [StoreTrial.Native]::GetSystemMetrics(78))
            $bottom = [math]::Min(($shown | Measure-Object -Property Bottom -Maximum).Maximum, [StoreTrial.Native]::GetSystemMetrics(77) + [StoreTrial.Native]::GetSystemMetrics(79))
            try { Save-ScreenPart $left $top ($right - $left) ($bottom - $top) $Picture } catch { Write-Host "no picture: $_" }
            Add-Check $Step "a picture of it is kept ($(Split-Path -Leaf $Picture))" (Test-Path -LiteralPath $Picture) "$($right - $left) x $($bottom - $top)"
        }
    } else {
        # TASlation's own log of the window's start (what went wrong and on what, never what it read)
        $state = $StateDir
        if ($env:STATE_INSIDE) { $state = Resolve-PackagePath $env:STATE_INSIDE }
        $log = Join-Path $state 'log.txt'
        if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 40 -Encoding utf8 | ForEach-Object { Write-Host "  | $_" } }
    }
    # what the window started besides, with the identity each has (the translation program, when it loads its model)
    $others = @(Get-PackageProcesses | Where-Object { $_.Id -ne $Gui.Id })
    $facts['processes'] = @($others | ForEach-Object { [ordered]@{ program = $_.Program; parent = $_.Parent; package = (Format-Identity $_.Package) } })
    foreach ($w in $shown) { $null = [StoreTrial.Native]::Close($w.Handle) }
    $ended = $false
    for ($i = 0; $i -lt 30 -and -not $ended; $i++) { $ended = $null -eq (Get-Process -Id $Gui.Id -ErrorAction SilentlyContinue); if (-not $ended) { Start-Sleep -Seconds 1 } }
    Write-Host "the window's process ended within 30 s of its windows' close: $ended"
    foreach ($p in @(Get-PackageProcesses)) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
    Add-Check $Step 'no process of the package is left running after it' (@(Get-PackageProcesses).Count -eq 0)
    return $facts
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
        [DllImport("user32.dll")] static extern IntPtr GetWindowDpiAwarenessContext(IntPtr hwnd);
        [DllImport("user32.dll")] static extern int GetAwarenessFromDpiAwarenessContext(IntPtr context);
        [DllImport("user32.dll")] static extern bool AreDpiAwarenessContextsEqual(IntPtr a, IntPtr b);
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

        // The DPI awareness of window hwnd: "per-monitor v2", "per-monitor", "system", "unaware" or "unknown".
        public static string DpiAwarenessOf(long hwnd) {
            IntPtr context = GetWindowDpiAwarenessContext(new IntPtr(hwnd));
            if (context == IntPtr.Zero) return "unknown";
            if (AreDpiAwarenessContextsEqual(context, new IntPtr(-4))) return "per-monitor v2";  // ..._PER_MONITOR_AWARE_V2
            switch (GetAwarenessFromDpiAwarenessContext(context)) {
                case 0: return "unaware";
                case 1: return "system";
                case 2: return "per-monitor";
                default: return "unknown";
            }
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

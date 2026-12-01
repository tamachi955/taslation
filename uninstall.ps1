<#
.SYNOPSIS
Removes what install.ps1 put in place: the virtual environment, the translation
program, the downloaded models and fonts, the Start-menu shortcut; your data
only when you say so.

.DESCRIPTION
Double-click uninstall.cmd in the TASlation folder, which runs this script, or
from a PowerShell window:

    powershell -ExecutionPolicy Bypass -File uninstall.ps1

It first lists what goes and asks once (default: no). Then it deletes:
  * .venv, engine (the translation program, with its licence files) and
    models\ (the OCR, layout and inpainting models, the fonts and the
    translation models) in this folder, the folders ".engine-download",
    ".engine-new" and ".engine-old" a stopped installation may have left,
    and ".previous" (the earlier version an update kept for update.cmd -Back);
  * the Start-menu shortcut "TASlation", only when it points into this folder;
  * your data folder ~/.taslation (or TASLATION_STATE_DIR), only after your Y:
    it holds the translation caches (the translations your reading made;
    re-reading the books takes that time again), the reader's annotations,
    series sheets (glossary), translator's notes, the capture profiles, the
    window's settings and the legal-notice state. Kept by default.

The translation program's lifetime: a server TASlation started and left running
(a TASlation that ended badly; the file engine-started.json in the data folder
names it) is stopped before its folder is deleted, unless a TASlation that uses
it still runs.

What TASlation 1.x's install did for Ollama, when an installation from before
2.0 was never run through install.cmd of 2.0 (which undoes it): when it set
LLAMA_ARG_CACHE_RAM (the file .cache-ram-by-install says so) and it is still 0,
or OLLAMA_KV_CACHE_TYPE (the file .kv-cache-by-install) and it is still q8_0,
it clears that variable for your user; a value you set yourself stays. When it
stopped an Ollama of yours from starting with Windows after your yes (its file
".ollama-autostart-by-install" lists what it removed), that is put back. Ollama
itself and the models in it are never removed here: the last lines say what is
left there and how to remove it. It never touches anything else: this folder's
own files, Python (also when install.cmd installed it; it says how to remove
it) and pip's download cache stay.

.PARAMETER Yes
For unattended runs and checks; uninstall.cmd asks instead. Answers Y to the
first question. It answers no about your data folder: a run nobody watches does
not destroy a person's translations.

.PARAMETER DryRun
For checks: print what would be deleted and what would be left; delete nothing.
#>
[CmdletBinding()]
param(
    [switch]$Yes,
    [switch]$DryRun
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$Root = $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$Models = Join-Path $Root 'models'
$EngineDir = Join-Path $Root 'engine'  # the translation program (taslation/llama_server.py ENGINE_FOLDER)
# where setup_models.py fetches and unpacks it, and puts the one it replaces until it is deleted
$EngineWork = @('.engine-download', '.engine-new', '.engine-old')
$Previous = Join-Path $Root '.previous'  # the earlier version an update kept (update.ps1 -Back), its engine too
$EngineRecord = 'engine-started.json'  # in the data folder: the servers TASlation started (taslation/llama_server.py)
# What TASlation 1.x's install did for Ollama (install.ps1 of 2.0 undoes it and deletes these files): the variables it
# set for the user, the Ollama it installed, the start with Windows it removed after the person's yes; and the
# person's no to removing their Ollama, which 2.0's install keeps.
$KvMarker = Join-Path $Root '.kv-cache-by-install'
$CacheRamMarker = Join-Path $Root '.cache-ram-by-install'
$OllamaMarker = Join-Path $Root '.ollama-by-install'
$AutostartMarker = Join-Path $Root '.ollama-autostart-by-install'
$KeptMarker = Join-Path $Root '.ollama-kept-by-install'
$StartupFolder = [Environment]::GetFolderPath('Startup')
$RunKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
# TASlation's own model in Ollama: a name only TASlation 1.x gave (taslation/translate/models.py PLAMO), and the ones
# 1.x's record says it installed. Its model folder: OLLAMA_MODELS, else Ollama's default.
$PlamoName = 'taslation-plamo3-translate-2b'
$OllamaStore = $env:OLLAMA_MODELS
if (-not $OllamaStore) { $OllamaStore = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'User') }
if (-not $OllamaStore) { $OllamaStore = Join-Path $env:USERPROFILE '.ollama\models' }
$ShortcutPath = Join-Path ([Environment]::GetFolderPath('Programs')) 'TASlation.lnk'
$Interactive = (-not [Console]::IsInputRedirected) -and [Environment]::UserInteractive
$script:Deleted = New-Object System.Collections.Generic.List[string]
$script:Left = New-Object System.Collections.Generic.List[string]
$script:Failed = $false

function Write-Step([string]$Text) { Write-Host ''; Write-Host $Text -ForegroundColor Cyan }
function Write-Info([string]$Text) { Write-Host "  $Text" }
function Write-Plan([string]$Text) { Write-Host "  dry run, would: $Text" -ForegroundColor DarkYellow }

# With -YesKeeps the question is one -Yes answers no: what a run nobody watches must not destroy.
function Confirm-Choice([string]$Question, [bool]$YesKeeps = $false) {
    if ($Yes -and $YesKeeps) { Write-Info "$Question [y/N] n (-Yes keeps this)"; return $false }
    if ($Yes) { Write-Info "$Question [y/N] y (-Yes)"; return $true }
    if ($DryRun) { Write-Info "$Question [y/N] (dry run: would ask; counted as n)"; return $false }
    if (-not $Interactive) { Write-Info "$Question [y/N] n (no console to ask)"; return $false }
    $answer = Read-Host "  $Question [y/N]"
    # also what a Japanese input method gives: full-width y and yes, hai
    return ($answer -match '^\s*(y|yes|\uFF59|\uFF59\uFF45\uFF53|\u306F\u3044)\s*$')
}

function Get-SizeText([string]$Path) {
    try {
        $sum = (Get-ChildItem -LiteralPath $Path -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
        if ($null -eq $sum) { $sum = 0 }
        if ($sum -ge 1GB) { return '{0:N1} GB' -f ($sum / 1GB) }
        return '{0:N0} MB' -f ($sum / 1MB)
    } catch { return '? MB' }
}

function Get-FullPath([string]$Path) {
    return [IO.Path]::GetFullPath($Path).TrimEnd('\')
}

# A folder this script may delete: not a drive root, not the user folder, not the TASlation folder itself.
function Test-SafeTarget([string]$Path) {
    $full = Get-FullPath $Path
    if ($full.Length -le 3) { return $false }
    if ($full -ieq (Get-FullPath $env:USERPROFILE)) { return $false }
    if ($full -ieq (Get-FullPath $Root)) { return $false }
    if ((Get-FullPath $Root).StartsWith($full + '\', [StringComparison]::OrdinalIgnoreCase)) { return $false }
    return $true
}

function Remove-Target([string]$What, [string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) {
        Write-Info "$What`: not there ($Path)"
        return
    }
    if (-not (Test-SafeTarget $Path)) {
        Write-Info "$What`: $Path is not a folder this script deletes; left"
        $script:Left.Add("$What ($Path)")
        return
    }
    $size = Get-SizeText $Path
    if ($DryRun) {
        Write-Plan "delete $What ($Path, $size)"
        $script:Deleted.Add("$What ($Path, $size)")
        return
    }
    try {
        Remove-Item -LiteralPath $Path -Recurse -Force -ErrorAction Stop
        Write-Info "deleted $What ($Path, $size)"
        $script:Deleted.Add("$What ($Path, $size)")
    } catch {
        Write-Host "  could not delete $Path`: $_" -ForegroundColor Red
        $script:Left.Add("$What ($Path; deletion failed, close what uses it and run uninstall.cmd again)")
        $script:Failed = $true
    }
}

function Get-TomlValue([string]$Key) {
    $toml = Join-Path $Root 'taslation.toml'
    if (-not (Test-Path -LiteralPath $toml)) { return $null }
    foreach ($line in Get-Content -LiteralPath $toml -Encoding UTF8) {
        if ($line -match ('^\s*' + $Key + '\s*=\s*["'']([^"'']+)["'']')) { return $Matches[1] }
    }
    return $null
}

function Find-OllamaExe {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $user = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
    if (Test-Path -LiteralPath $user) { return $user }
    return $null
}

# The data folder: TASLATION_STATE_DIR (or its old name), else ~/.taslation; and which of the two it came from.
function Get-StateDir {
    foreach ($name in @('TASLATION_STATE_DIR', 'SELFTRANS_STATE_DIR')) {
        $v = [Environment]::GetEnvironmentVariable($name)
        if ($v) { return $v }
    }
    return (Join-Path $env:USERPROFILE '.taslation')
}

# The models TASlation 1.x installed into Ollama, as the record of the translation models names them (its table
# "installed"), and PLaMo by its name; read before the data folder may go.
function Get-OldModelNames([string]$StateDir) {
    $names = @($PlamoName)
    $path = Join-Path $StateDir 'translator_models.json'
    if (Test-Path -LiteralPath $path) {
        try {
            $record = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($record.installed) { $names += @($record.installed.PSObject.Properties | ForEach-Object { $_.Name }) }
        } catch { }
    }
    return @($names | Select-Object -Unique)
}

# Whether Ollama's model folder holds *Name* (a model of Ollama's library, or one made with `ollama create`: its
# manifest is <registry>\library\<model>\<tag> in manifests or manifests-v2). Nothing is started for a look.
function Test-StoredModel([string]$Name) {
    $model = $Name
    $tag = 'latest'
    if ($Name.Contains(':')) { $model = $Name.Split(':')[0]; $tag = $Name.Split(':')[1] }
    foreach ($kind in 'manifests', 'manifests-v2') {
        foreach ($registry in 'registry.ollama.ai', 'ollama.com') {
            if (Test-Path -LiteralPath (Join-Path $OllamaStore "$kind\$registry\library\$model\$tag") -PathType Leaf) { return $true }
        }
    }
    return $false
}

function Get-UserEnv([string]$Name) { return [Environment]::GetEnvironmentVariable($Name, 'User') }
function Set-UserEnv([string]$Name, [string]$Value) { [Environment]::SetEnvironmentVariable($Name, $Value, 'User') }

# A variable the install set for this user (its *Marker* says so) cleared while it still has the install's *Value*;
# one changed since is the person's and stays. The marker goes either way.
function Clear-InstallSetting([string]$Marker, [string]$Name, [string]$Value) {
    if (-not (Test-Path -LiteralPath $Marker)) { return }
    if ((Get-UserEnv $Name) -eq $Value) {
        if ($DryRun) {
            Write-Plan "clear $Name for this user"
        } else {
            Set-UserEnv $Name $null
        }
        $script:Deleted.Add("the Ollama setting TASlation 1.x's install made ($Name=$Value)")
    }
    if (-not $DryRun) { Remove-Item -LiteralPath $Marker -Force -ErrorAction SilentlyContinue }
}

# A process this run stops ended with the processes it started (taskkill /T), while it is still that process.
function Stop-ProcessTree($Process) {
    if ($null -eq $Process -or $Process.HasExited) { return }
    $null = & "$env:SystemRoot\System32\taskkill.exe" /PID $Process.Id /T /F 2>&1
    try { $null = $Process.WaitForExit(5000) } catch { }
}

# The running process *Id* as TASlation's record names one: Process, Path (its program) and Started (when it
# started, a FILETIME in UTC, as Windows gives it to taslation/llama_server.py); $null when no process runs under that
# number or it cannot be asked.
function Get-ProcessInfo([long]$Id) {
    if ($Id -le 0) { return $null }
    try {
        $p = Get-Process -Id $Id -ErrorAction Stop
        return [pscustomobject]@{ Process = $p; Path = [string]$p.Path; Started = [long]$p.StartTime.ToFileTimeUtc() }
    } catch { return $null }
}

# Whether *Entry* (an object with pid and started, from the record) is a process that still runs: the same number and
# the same start (a number is reused once its process has ended).
function Test-StillRuns($Entry) {
    try {
        $info = Get-ProcessInfo ([long]$Entry.pid)
        return ($null -ne $info -and $info.Started -eq [long]$Entry.started)
    } catch { return $false }
}

# The record of the translation program's servers TASlation started ($EngineRecord in *StateDir*: servers, each with
# pid, exe, started and users); $null when there is none or it cannot be read. Read before the data folder may go.
function Get-EngineRecord([string]$StateDir) {
    $path = Join-Path $StateDir $EngineRecord
    if (-not (Test-Path -LiteralPath $path)) { return $null }
    try { return (Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json) } catch { return $null }
}

# Each server of the translation program TASlation started and left running (a TASlation that crashed, or one whose
# end could not stop it), stopped as TASlation itself would stop it (taslation/llama_server.py): only while it is
# still the process that was started (its number, program and start) and no TASlation that uses it still runs.
# Otherwise it is left running, and the run says why. The record goes when none of its servers runs any more.
# Nothing when there is no record.
function Stop-LeftEngines($Record, [string]$StateDir) {
    if ($null -eq $Record) { return }
    $path = Join-Path $StateDir $EngineRecord
    $running = $false
    foreach ($server in @($Record.servers)) {
        if ($null -eq $server) { continue }
        $info = $null
        try { $info = Get-ProcessInfo ([long]$server.pid) } catch { $info = $null }
        $same = $false
        try { $same = ($null -ne $info -and $info.Started -eq [long]$server.started -and $info.Path -ieq [string]$server.exe) } catch { $same = $false }
        if (-not $same) { continue }  # it ended long ago: the record alone is left
        $users = @()
        try { $users = @($server.users | Where-Object { $_ -and (Test-StillRuns $_) }) } catch { $users = @() }
        if ($users.Count -gt 0) {
            Write-Info "The translation program TASlation started (process $($server.pid)) is left running: a TASlation that uses it still runs, and stops it when it ends."
            $running = $true
            continue
        }
        if ($DryRun) {
            Write-Plan "stop the translation program TASlation started and left running (process $($server.pid))"
            continue
        }
        Stop-ProcessTree $info.Process
        if (Get-ProcessInfo ([long]$server.pid)) {
            Write-Info "The translation program TASlation started (process $($server.pid)) did not stop; it ends when you sign out."
            $script:Left.Add('the translation program TASlation started, still running (it ends when you sign out)')
            $running = $true
        } else {
            Write-Info "stopped the translation program TASlation had started and left running (process $($server.pid))"
            $script:Deleted.Add('the translation program TASlation had left running (stopped)')
        }
    }
    if (-not $running -and -not $DryRun -and (Test-Path -LiteralPath $path)) {
        Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
    }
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

# What 1.x's install removed of Ollama's start with Windows, as its *Marker* lists it: Kind 'shortcut' (Name: the
# shortcut's path, Data: what it pointed to) or 'run' (Name, Data: the Run key's value). Nothing without the marker.
function Read-AutostartMarker([string]$Marker) {
    if (-not (Test-Path -LiteralPath $Marker)) { return }
    foreach ($line in @(Get-Content -LiteralPath $Marker -Encoding UTF8)) {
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

# Ollama's app as *OllamaExe*'s folder has it (what its start with Windows runs).
function Get-OllamaApp([string]$OllamaExe) {
    if (-not $OllamaExe) { return $null }
    $app = Join-Path (Split-Path -Parent $OllamaExe) 'ollama app.exe'
    if (Test-Path -LiteralPath $app) { return $app }
    return $null
}

# One shortcut of Ollama's start with Windows put back at *Path*: a copy of the one Ollama's app itself copies there
# (lib\Ollama.lnk beside the app), else a shortcut to the app. Whether it is there now.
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

# What 1.x's install changed about Ollama's start with Windows, said, and undone where that is sure:
# * after the person's yes (.ollama-autostart-by-install), an Ollama that is still installed starts with Windows again
#   as before: each shortcut and Run value the marker lists is put back, unless something is there under its name now;
# * an Ollama 1.x's install installed for TASlation (.ollama-by-install) never started with Windows for this person:
#   it is left so, and the run says how to remove it.
# Nothing is put back when Ollama itself is gone (its uninstaller removes its start with Windows). The markers go.
function Undo-AutostartChange([string]$OllamaExe) {
    $app = Get-OllamaApp $OllamaExe
    $before = @(Read-AutostartMarker $AutostartMarker)
    if ($OllamaExe -and $before.Count -gt 0 -and $DryRun) {
        foreach ($entry in $before) { Write-Plan "put back Ollama's start with Windows: $($entry.Kind) $($entry.Name)" }
    } elseif ($OllamaExe -and $before.Count -gt 0) {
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
            Write-Info 'Ollama starts with Windows again, as it did before TASlation 1.x''s install (to change that: Task Manager > Startup apps).'
            $script:Deleted.Add('TASlation 1.x''s change to Ollama''s start with Windows (put back)')
        } else {
            Write-Info 'TASlation 1.x''s install had stopped Ollama from starting with Windows, and that could not be put back.'
            Write-Info 'To have Ollama start with Windows again: press Win+R, type shell:startup, and put a shortcut to "ollama app.exe" (in Ollama''s folder) there.'
            $script:Left.Add('Ollama not starting with Windows (to change that, see above)')
        }
    }
    if ($OllamaExe -and (Test-Path -LiteralPath $OllamaMarker)) {
        Write-Info 'Ollama was installed by TASlation 1.x''s install for TASlation alone; TASlation 2 does not use it.'
        $script:Left.Add('Ollama, which TASlation 1.x installed (remove it: winget uninstall Ollama.Ollama, or Settings > Apps)')
    }
    if (-not $DryRun) {
        foreach ($m in @($AutostartMarker, $OllamaMarker)) { Remove-Item -LiteralPath $m -Force -ErrorAction SilentlyContinue }
    }
}

# ---------------------------------------------------------------- start
Write-Host 'TASlation uninstaller' -ForegroundColor Cyan
# out of the folders it deletes
Push-Location -LiteralPath $Root
Write-Host "  folder: $Root"
if ($DryRun) { Write-Host '  DRY RUN: nothing is deleted.' -ForegroundColor DarkYellow }

# Python running from the environment (the window, a batch) would hold its files open.
$running = @()
try {
    $prefix = (Get-FullPath $Venv) + '\'
    $running = @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
        try { $_.Path -and $_.Path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) } catch { $false }
    })
} catch { $running = @() }
if ($running.Count -gt 0) {
    $list = ($running | ForEach-Object { "$($_.ProcessName) (pid $($_.Id))" }) -join ', '
    if ($DryRun) {
        Write-Info "note: TASlation is running ($list); close it before the real run."
    } else {
        Write-Host "  TASlation is running from this folder: $list. Close it (and any batch) and run uninstall.cmd again." -ForegroundColor Red
        Pop-Location
        exit 1
    }
}

# Double-clicking is no agreement: what goes is listed, and Enter leaves everything.
Write-Host ''
Write-Info 'This removes:'
Write-Info '  - the program files (.venv in this folder)'
Write-Info '  - the translation program (engine in this folder)'
Write-Info '  - the models and fonts (models in this folder: reading, layout, inpainting and translation models)'
if (Test-Path -LiteralPath $Previous) { Write-Info '  - the earlier version an update kept (.previous in this folder)' }
Write-Info '  - the Start-menu shortcut'
Write-Info 'Your translations and notes stay, unless you say otherwise after this.'
if ($DryRun) {
    Write-Info 'Remove TASlation? [y/N] (dry run: would ask; counted as y)'
} elseif (-not (Confirm-Choice 'Remove TASlation?')) {
    Write-Info 'Nothing was removed.'
    Pop-Location
    exit 0
}

# the servers of the translation program TASlation started, and the models 1.x put into Ollama: read before the data
# folder may go
$stateDir = Get-StateDir
$startedServers = Get-EngineRecord $stateDir  # (not $engineRecord: PowerShell's names ignore case, $EngineRecord is the file's)
$oldNames = @(Get-OldModelNames $stateDir)

# 1. the environment, the translation program and the models -----------------
Write-Step 'Program files, translation program and models in this folder'
# a server TASlation left running holds the translation program's files
Stop-LeftEngines $startedServers $stateDir
Remove-Target 'the virtual environment' $Venv
Remove-Target 'the translation program' $EngineDir
foreach ($name in $EngineWork) {
    $work = Join-Path $Root $name
    if (Test-Path -LiteralPath $work) { Remove-Target "what an installation of the translation program left ($name)" $work }
}
Remove-Target 'the models and fonts' $Models
if (Test-Path -LiteralPath $Previous) { Remove-Target 'the earlier version an update kept' $Previous }
foreach ($name in @('TASLATION_MODELS_DIR', 'SELFTRANS_MODELS_DIR')) {
    $v = [Environment]::GetEnvironmentVariable($name)
    if ($v) { $script:Left.Add("models in $v (set by $name; delete by hand if you want)") }
}
$tomlModels = Get-TomlValue 'models_dir'
if ($tomlModels) { $script:Left.Add("models in $tomlModels (models_dir in taslation.toml; delete by hand if you want)") }
$tomlEngine = Get-TomlValue 'engine_path'
if ($tomlEngine) { $script:Left.Add("the translation program at $tomlEngine (engine_path in taslation.toml; not this folder's)") }

# 2. the shortcut ----------------------------------------------------------
Write-Step 'Start-menu shortcut'
if (Test-Path -LiteralPath $ShortcutPath) {
    $ours = $false
    try {
        $shell = New-Object -ComObject WScript.Shell
        $lnk = $shell.CreateShortcut($ShortcutPath)
        $rootPrefix = (Get-FullPath $Root) + '\'
        $ours = ($lnk.TargetPath -and $lnk.TargetPath.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase))
    } catch { $ours = $false }
    if (-not $ours) {
        Write-Info "$ShortcutPath points elsewhere (another copy of TASlation?); left"
        $script:Left.Add("the Start-menu shortcut $ShortcutPath (not this folder's)")
    } elseif ($DryRun) {
        Write-Plan "delete the Start-menu shortcut $ShortcutPath"
        $script:Deleted.Add("the Start-menu shortcut ($ShortcutPath)")
    } else {
        try {
            Remove-Item -LiteralPath $ShortcutPath -Force -ErrorAction Stop
            Write-Info "deleted $ShortcutPath"
            $script:Deleted.Add("the Start-menu shortcut ($ShortcutPath)")
        } catch {
            Write-Host "  could not delete $ShortcutPath`: $_" -ForegroundColor Red
            $script:Failed = $true
        }
    }
} else {
    Write-Info 'none'
}

# 3. the data --------------------------------------------------------------
Write-Step 'Your data (translation caches, notes, settings)'
$stateSource = '~/.taslation'
foreach ($name in @('TASLATION_STATE_DIR', 'SELFTRANS_STATE_DIR')) {
    if ([Environment]::GetEnvironmentVariable($name) -and $stateSource -eq '~/.taslation') { $stateSource = $name }
}
$tomlState = Get-TomlValue 'state_dir'
if ($tomlState) { $script:Left.Add("data in $tomlState (state_dir in taslation.toml; delete by hand if you want)") }
if (-not (Test-Path -LiteralPath $stateDir)) {
    Write-Info "no data folder ($stateDir)"
} else {
    Write-Info "$stateDir ($stateSource, $(Get-SizeText $stateDir)) holds your translations, notes and settings."
    if (Confirm-Choice "Delete $stateDir and everything in it? This cannot be undone" $true) {
        Remove-Target 'your data folder' $stateDir
    } else {
        Write-Info 'kept'
        $script:Left.Add("your data ($stateDir); a later install finds it again")
    }
}

# 4. what TASlation 1.x did for Ollama ---------------------------------------
# (install.cmd of 2.0 undoes it; an installation it never ran over still has it)
$ollamaExe = Find-OllamaExe
$oldMarkers = @(@($KvMarker, $CacheRamMarker, $OllamaMarker, $AutostartMarker) | Where-Object { Test-Path -LiteralPath $_ })
$oldModels = @($oldNames | Where-Object { Test-StoredModel $_ })
if ($oldMarkers.Count -gt 0 -or $oldModels.Count -gt 0) {
    Write-Step 'What TASlation 1.x left for Ollama'
    Clear-InstallSetting $KvMarker 'OLLAMA_KV_CACHE_TYPE' 'q8_0'
    Clear-InstallSetting $CacheRamMarker 'LLAMA_ARG_CACHE_RAM' '0'
    Undo-AutostartChange $ollamaExe
    foreach ($name in $oldModels) { $script:Left.Add("the Ollama model $name, which TASlation 1.x installed (remove it: ollama rm $name)") }
}
if (-not $DryRun) { Remove-Item -LiteralPath $KeptMarker -Force -ErrorAction SilentlyContinue }

# summary ------------------------------------------------------------------
$script:Left.Add("this folder itself ($Root): delete it by hand when you no longer want it")
$script:Left.Add('Python, never removed here: other programs may use it (Settings > Apps > Installed apps, or winget uninstall Python.Python.3.13 if the installer put it there)')
Write-Host ''
if ($DryRun) { Write-Host 'Dry run: would delete' -ForegroundColor Cyan } else { Write-Host 'Deleted' -ForegroundColor Cyan }
if ($script:Deleted.Count -eq 0) { Write-Host '  nothing' }
foreach ($d in $script:Deleted) { Write-Host "  - $d" }
Write-Host 'Left in place' -ForegroundColor Cyan
foreach ($l in $script:Left) { Write-Host "  - $l" }
Pop-Location
if ($script:Failed) { exit 1 }
exit 0

<#
.SYNOPSIS
Updates TASlation in this folder to a newer version: one downloaded from GitHub
when you agree to it, or a copy you downloaded yourself (the ZIP of the
repository or the folder you unpacked it into). Then it runs install.ps1, which
asks before any download of its own, as on the first install. That run keeps
the PyTorch of the program files as it is: a CPU build on a computer with an
NVIDIA GPU stays (install.cmd replaces it with the GPU build, about 2.6 GB), so
that an update never starts that download unasked.

.DESCRIPTION
Close TASlation, then double-click update.cmd in this folder. It first asks
whether to look on GitHub for the newest version and download it. A yes runs
check_update.py beside this script with the program files' Python: it asks
GitHub for one small file (the project's CHANGELOG.md), and this script shows
both versions and what changed and asks once more before anything is
downloaded; then check_update.py downloads that version's ZIP (about 5 MB) into
a temporary folder. A no goes on as before: give it the ZIP or the folder you
downloaded yourself (on GitHub: Code > Download ZIP), dragged into the window.
In TASlation, Help > Check for updates... starts update.cmd the same way when
you choose Update now (-Download -Version -WaitFor -Confirmed -Restart).
From a PowerShell window:

    powershell -ExecutionPolicy Bypass -File update.ps1 -From <the ZIP or folder>
    powershell -ExecutionPolicy Bypass -File update.ps1 -Download

It finds the new copy in the ZIP or the folder (at the top or one folder down,
as in GitHub's ZIP), shows both versions and dates and asks once. Before it
copies the new files over these, it keeps the files they replace or delete in
the folder .previous, with a note of their version and of the files the update
adds: one earlier version only, which the next update replaces. When the
installation that follows replaces the translation program (the new version
names another release of llama.cpp in engine-pin.json), the one it replaces is
kept there too, as .previous\engine - not a build the new version no longer
installs (the CUDA build of TASlation 2.12 and before, which 2.13.0 replaces
with the Vulkan build): its files are deleted. update.cmd -Back puts it all back. What is
yours stays: taslation.toml, the folders .venv, models and engine and the
files install.ps1 leaves here are never copied over, and your
data folder (~/.taslation, or TASLATION_STATE_DIR) is not touched. The program
folder taslation\ is made the same as the new one (a file the new version no
longer has goes); nothing else is deleted. A ZIP is unpacked into a temporary
folder, which is removed afterwards.
When the installation then stops (after a no to a question, or a download that
failed three times), the new files are already in place; the last lines say
how to go on (update.cmd again with the same ZIP: a ZIP downloaded from GitHub
is kept for it, and its place is said) and how to go back (update.cmd -Back).
The Start-menu shortcut stays only if TASlation starts as it is; the exit code
is install.ps1's (0 when it got to its end).
Only check_update.py uses the network, and only after a yes to the first
question or with -Download. A folder that is a git clone (.git beside this
script) is never updated from GitHub's ZIP nor taken back by -Back: use git
there.
An update from TASlation 1.x to 2.0.0 or later cannot be undone: 2.0.0 does
not translate through Ollama, and its installation removes TASlation's models
from Ollama. Such an update says so and asks a person first, before anything
is changed (Enter is no, -Confirmed does not answer it, -Yes and a run without
a console count as no, and a no stops it with nothing changed), and install.ps1
asks again with
the sizes of the downloads for this computer. -Back never puts a version below
2.0.0 back over 2.0.0 or later; between versions of 2.x it works as above.
(An installation of 1.x runs 1.x's own update.ps1, which copies the new files
and then runs the new install.ps1: that one asks there, and a stop of it before
anything is changed puts the files of 1.x back.)
What this script says, its questions and its lines, is in this PC's display
language where installer-texts.json has it (English otherwise), and so is what
check_update.py says (why GitHub could not be asked, the download's own lines:
its progress, its tries), which is given the same texts and language. The
changes listed stay as CHANGELOG.md has them (in English); the commands a dry
run names, the paths and the version numbers stay as they are.

.PARAMETER From
The new copy: a .zip file or a folder. Without it (and without -Download) the
script asks, offering the newest taslation*.zip in your Downloads folder.

.PARAMETER Yes
For unattended runs and checks (with -From or -Download): no question, and
install.ps1 runs with -Yes too. It never answers the question about an update
from 1.x to 2.0.0 or later (a no: see the description).

.PARAMETER DryRun
For checks: print what would be copied, deleted and run; change nothing, run
nothing and ask GitHub nothing.

.PARAMETER Download
Look on GitHub for the newest version (or take -Version), show what changed,
ask, download that version's ZIP and update from it. Only a version newer than
this one.

.PARAMETER Version
With -Download: the version to download, as X.Y.Z, without asking GitHub which
is the newest. The ZIP must hold that version.

.PARAMETER WaitFor
The process number of a TASlation that is closing for this update: the update
waits up to 60 seconds for it to end, else it says so and stops.

.PARAMETER Restart
Start TASlation again, as its Start-menu shortcut does, when the installation
got to its end.

.PARAMETER Confirmed
The update was agreed to already (TASlation's Update now, after it showed both
versions): it is not asked again. install.ps1's own questions still are, and
so is the one about an update from 1.x to 2.0.0 or later.

.PARAMETER Back
Go back to the version kept in .previous by the last update: its files are put
back, and its translation program when the installation after the update
replaced it, and the files that update added are deleted. What the
installation added to .venv stays. A version below 2.0.0 kept there is not put
back over 2.0.0 or later: it says why and changes nothing.
#>
[CmdletBinding()]
param(
    [string]$From = '',
    [switch]$Yes,
    [switch]$DryRun,
    [switch]$Download,
    [string]$Version = '',
    [int]$WaitFor = 0,
    [switch]$Restart,
    [switch]$Confirmed,
    [switch]$Back
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$Root = $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$VenvPy = Join-Path $Venv 'Scripts\python.exe'
$VenvPyw = Join-Path $Venv 'Scripts\pythonw.exe'
$StartCommand = '.venv\Scripts\pythonw.exe -m taslation gui'  # TASlation started again, as a dry run names it
$CheckScript = Join-Path $Root 'check_update.py'
$Interactive = (-not [Console]::IsInputRedirected) -and [Environment]::UserInteractive
# Never copied over (at the top of the folder): the person's settings, what install.ps1 made (the program files, the
# models, the translation program and the folders it is fetched and unpacked in, the notes of what TASlation 1.x's
# install did for Ollama, which the next install.ps1 run undoes, and of the person's answer about Ollama), the clone's
# own history and the repository's checks (.github: GitHub's ZIP leaves it out, a clone has it), the earlier version
# kept. A copy that is itself an installation (given as the new copy) brings none of its own.
$KeptNames = @('taslation.toml', '.venv', 'models', 'engine', '.engine-download', '.engine-new', '.engine-old', '.git',
               '.github', '.kv-cache-by-install', '.cache-ram-by-install', '.ollama-by-install',
               '.ollama-autostart-by-install', '.ollama-kept-by-install', '.previous')
# The files an update replaces or deletes, kept for -Back (one earlier version), and the note of that version; the
# translation program the install after the update replaces is kept beside them (install.ps1 puts it there when it
# replaces it), and -Back puts it back.
$Previous = Join-Path $Root '.previous'
$PreviousFiles = Join-Path $Previous 'files'
$PreviousNote = Join-Path $Previous 'previous-version.txt'
$PreviousEngine = Join-Path $Previous 'engine'
$EngineDir = Join-Path $Root 'engine'
$EngineAside = Join-Path $Root '.engine-old'
$IsClone = Test-Path -LiteralPath (Join-Path $Root '.git')
$WaitForS = 60  # how long -WaitFor waits for TASlation to close
$StartWatchS = 10  # how long a TASlation started again is watched for an end at once
$UpdateVariables = @('TASLATION_UPDATING', 'TASLATION_UPDATE_PAUSE')  # the update's own: not given to that TASlation
$Downloads = Join-Path $env:USERPROFILE 'Downloads'
# The first version that does not translate through Ollama: its installation removes TASlation's models from Ollama,
# so an installation of an earlier version updated to it never goes back (a person's choice before the update, and
# -Back refuses it afterwards: Test-NoWayBack).
$NoWayBackFrom = [version]'2.0.0'
# The texts this script prints, in this PC's language, as install.ps1 has its own (T): the English text, then its
# translation by TASlation's language code. The file is this folder's, the version installed now.
$TextsFile = Join-Path $Root 'installer-texts.json'
$script:Texts = $null
$script:TextLanguage = ''
$script:Temp = $null
$script:DownloadDir = $null
$script:KeepDownload = $false

# The output helpers: *Text* comes through T already (the caller's), and their own words go through T too.
function Write-Step([string]$Text) { Write-Host ''; Write-Host $Text -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "  $(T 'ok'): $Text" -ForegroundColor Green }
function Write-Info([string]$Text) { Write-Host "  $Text" }
# (Every plan of this script says in words what it would do: a command or a path in it is a value of its text.)
function Write-Plan([string]$Text) { Write-Host "  $(T 'dry run, would'): $Text" -ForegroundColor DarkYellow }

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

# A display language such as 'ja-JP' or 'zh-Hant-TW' as TASlation's language code: 'ja', 'zh-tw' (install.ps1's).
function Get-LanguageCode([string]$Culture) {
    $c = "$Culture".Trim().ToLowerInvariant()
    if (-not $c) { return '' }
    if ($c -match '^zh-(tw|hk|mo|hant)') { return 'zh-tw' }
    return ($c -split '-')[0]
}

# The texts in this PC's display language, from installer-texts.json; English without it (install.ps1's).
function Read-InstallerTexts {
    $script:TextLanguage = Get-LanguageCode (Get-UiCulture)
    $script:Texts = $null
    if (-not $script:TextLanguage -or $script:TextLanguage -eq 'en' -or -not (Test-Path -LiteralPath $TextsFile)) {
        return
    }
    try { $script:Texts = Get-Content -LiteralPath $TextsFile -Raw -Encoding UTF8 | ConvertFrom-Json }
    catch { $script:Texts = $null }
}

# A text in this PC's language (Read-InstallerTexts), else as it is. Always called in parentheses, with the English text
# itself: the tests check installer-texts.json against these calls and install.ps1's.
function T([string]$Text) {
    try {
        $value = $script:Texts.PSObject.Properties[$Text].Value.PSObject.Properties[$script:TextLanguage].Value
        if ($value) { return [string]$value }
    } catch { }
    return $Text
}

# The window of update.cmd stays open to read the result (update.cmd says so), unless nobody watches.
function Exit-Update([int]$Code) {
    try { Pop-Location } catch { }
    if ($script:Temp -and (Test-Path -LiteralPath $script:Temp)) {
        Remove-Item -LiteralPath $script:Temp -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($script:DownloadDir -and -not $script:KeepDownload -and (Test-Path -LiteralPath $script:DownloadDir)) {
        Remove-Item -LiteralPath $script:DownloadDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($env:TASLATION_UPDATE_PAUSE -eq '1' -and $Interactive -and -not $Yes) {
        Write-Host ''
        [void](Read-Host (T 'Press Enter to close this window'))
    }
    exit $Code
}

function Stop-Update([string]$Text) {
    Write-Host "  $(T 'error'): $Text" -ForegroundColor Red
    Write-Host ''
    Write-Host (T 'Nothing was changed.')
    Exit-Update 1
}

# Asks a yes/no question (*Question* comes through T already); -Yes and a dry run answer it without a prompt, a run
# without a console answers no. With -PersonOnly only a person answers it: -Yes answers no. The answers (y, n), the
# hint ([y/N], [Y/n]) and -Yes stay as they are in every language.
function Confirm-Choice([string]$Question, [bool]$DefaultYes = $false, [switch]$PersonOnly) {
    $hint = '[y/N]'
    if ($DefaultYes) { $hint = '[Y/n]' }
    if ($Yes -and $PersonOnly) {
        Write-Info ((T '{0} {1} n (-Yes does not answer this: only a person does)') -f $Question, $hint)
        return $false
    }
    if ($Yes) { Write-Info ((T '{0} {1} y (-Yes)') -f $Question, $hint); return $true }
    if ($DryRun) {
        Write-Info ((T '{0} {1} (dry run: would ask; counted as {2})') -f $Question, $hint, 'y')
        return $true
    }
    if (-not $Interactive) { Write-Info ((T '{0} {1} n (no console to ask)') -f $Question, $hint); return $false }
    $answer = Read-Host "  $Question $hint"
    # also what a Japanese input method gives: full-width y and yes, hai
    $words = 'y|yes|\uFF59|\uFF59\uFF45\uFF53|\u306F\u3044'
    if ($DefaultYes) { return ($answer -match "^\s*($words)?\s*$") }
    return ($answer -match "^\s*($words)\s*$")
}

function Get-FullPath([string]$Path) { return [IO.Path]::GetFullPath($Path).TrimEnd('\') }

# A folder that holds a whole TASlation: its install script, its project file naming it, its package.
function Test-Copy([string]$Folder) {
    $project = Join-Path $Folder 'pyproject.toml'
    if (-not (Test-Path -LiteralPath (Join-Path $Folder 'install.ps1'))) { return $false }
    if (-not (Test-Path -LiteralPath (Join-Path $Folder 'taslation\__init__.py'))) { return $false }
    if (-not (Test-Path -LiteralPath $project)) { return $false }
    foreach ($line in Get-Content -LiteralPath $project -Encoding UTF8) {
        if ($line -match '^\s*name\s*=\s*"taslation"') { return $true }
    }
    return $false
}

# The copy in *Folder*: the folder itself, or the one folder in it that is one (GitHub's ZIP holds taslation-main).
function Find-Copy([string]$Folder) {
    if (Test-Copy $Folder) { return $Folder }
    $inside = @(Get-ChildItem -LiteralPath $Folder -Directory -Force -ErrorAction SilentlyContinue | Where-Object { Test-Copy $_.FullName })
    if ($inside.Count -eq 1) { return $inside[0].FullName }
    return $null
}

# The version line of the pyproject.toml in *Folder*, as it is written ('' when there is none).
function Get-VersionText([string]$Folder) {
    $project = Join-Path $Folder 'pyproject.toml'
    if (-not (Test-Path -LiteralPath $project)) { return '' }
    foreach ($line in Get-Content -LiteralPath $project -Encoding UTF8) {
        if ($line -match '^\s*version\s*=\s*"([^"]+)"') { return $Matches[1] }
    }
    return ''
}

# A version written X.Y.Z (digits only) as a number to compare, else $null.
function ConvertTo-Version([string]$Text) {
    if ("$Text" -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { return $null }
    try { return [version]$Text } catch { return $null }
}

# Whether *Older* (a version below $NoWayBackFrom) and *Newer* (that one or later) are on the two sides of the line
# that no installation goes back over: an update from the one to the other is asked about first, and -Back from the
# other to the one is refused. Versions that cannot be read are on neither side.
function Test-NoWayBack([string]$Older, [string]$Newer) {
    $old = ConvertTo-Version $Older
    $new = ConvertTo-Version $Newer
    return ($null -ne $old) -and ($null -ne $new) -and ($old -lt $NoWayBackFrom) -and ($new -ge $NoWayBackFrom)
}

# The version, and the date of the newest program file (as Help > About shows it).
function Get-VersionLine([string]$Folder) {
    $version = Get-VersionText $Folder
    if (-not $version) { $version = '?' }
    $newest = Get-ChildItem -LiteralPath (Join-Path $Folder 'taslation') -Filter '*.py' -File -Recurse -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if ($newest) {
        $text = ((T '{0}, files dated {1}') -f $version, $newest.LastWriteTime.ToString('yyyy-MM-dd'))
        return [pscustomobject]@{ Text = $text; Date = $newest.LastWriteTime; Version = $version }
    }
    return [pscustomobject]@{ Text = $version; Date = $null; Version = $version }
}

# The newest taslation*.zip in the Downloads folder, offered when nothing is given; $null when there is none.
function Find-DownloadedZip {
    if (-not (Test-Path -LiteralPath $Downloads)) { return $null }
    $zip = Get-ChildItem -LiteralPath $Downloads -Filter 'taslation*.zip' -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if ($zip) { return $zip.FullName }
    return $null
}

# What the person gave: -From, else asked for (a file dragged into the window comes in quotes).
function Get-Source {
    if ($From) { return $From }
    $offered = $null
    if ($Interactive -and -not $Yes) { $offered = Find-DownloadedZip }
    if ($Yes -or $DryRun -or -not $Interactive) {
        Write-Info (T 'Give the new copy with -From <the ZIP or folder>, or -Download for the newest version on GitHub, or run update.cmd and answer its questions.')
        Exit-Update 1
    }
    $question = (T 'Where is the new TASlation? A ZIP file or its folder (drag it here)')
    if ($offered) {
        $question = ((T 'Where is the new TASlation? A ZIP file or its folder (drag it here); Enter: {0}') -f $offered)
    }
    $answer = Read-Host "  $question"
    $answer = "$answer".Trim().Trim('"').Trim()
    if (-not $answer -and $offered) { return $offered }
    if (-not $answer) { Stop-Update (T 'no new copy given.') }
    return $answer
}

# Files of *Folder* by their path in it, with the kept names at the top and Python's caches left out.
function Get-Files([string]$Folder) {
    $base = (Get-FullPath $Folder) + '\'
    $files = @{}
    foreach ($f in Get-ChildItem -LiteralPath $Folder -Recurse -File -Force -ErrorAction SilentlyContinue) {
        $rel = $f.FullName.Substring($base.Length)
        $top = ($rel -split '\\')[0]
        if ($KeptNames -contains $top -or $top -like '*.egg-info') { continue }
        if (($rel -split '\\') -contains '__pycache__') { continue }
        $files[$rel] = $f.FullName
    }
    return $files
}

# The processes running from the program files (the window, a batch): they run the old files.
function Get-Running {
    try {
        $prefix = (Get-FullPath $Venv) + '\'
        return @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
            try { $_.Path -and $_.Path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) } catch { $false }
        })
    } catch { return @() }
}

# A TASlation that closes for this update (-WaitFor): its end waited for, at most $WaitForS seconds.
function Wait-ForTaslation([int]$Id) {
    $p = Get-Process -Id $Id -ErrorAction SilentlyContinue
    if ($null -eq $p) { return }
    Write-Info ((T 'Waiting for TASlation (process {0}) to close ...') -f $Id)
    $done = $true
    try { $done = $p.WaitForExit($WaitForS * 1000) } catch { $done = $true }
    if (-not $done) {
        Stop-Update ((T 'TASlation (process {0}) did not close within {1} seconds. Close it and run update.cmd again.') -f $Id, $WaitForS)
    }
}

# Whether the program files' Python runs: check_update.py needs it.
function Test-VenvPython {
    if (-not (Test-Path -LiteralPath $VenvPy)) { return $false }
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $ok = $false
    try {
        $out = @(& $VenvPy -I -c 'print(6 * 7)' 2>$null)
        $ok = ($LASTEXITCODE -eq 0) -and ((($out | ForEach-Object { "$_" }) -join '').Trim() -eq '42')
    } catch {
        $ok = $false
    } finally {
        $ErrorActionPreference = $old
    }
    return $ok
}

# What check_update.py is told of this PC's language after its command: its installer-texts.json and the language,
# when the texts are in another language than English (Read-InstallerTexts), so that what it says comes in that
# language too; nothing in English, where it says everything as it always did.
function Get-CheckLanguageArgs {
    if ($null -eq $script:Texts) { return @() }
    return @('--texts', $TextsFile, '--language', $script:TextLanguage)
}

# What check_update.py says of the newest version on GitHub (its one line of JSON); $null when it gave none. Nothing it
# prints is shown as it is: its other lines are dropped, and of the answer the version, its date, the changes and the
# reason are shown in the lines of Get-FromGitHub (the reason in this PC's language, as check_update.py gives it with
# Get-CheckLanguageArgs; the changes as the changelog has them).
function Invoke-Check {
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $languageArgs = @(Get-CheckLanguageArgs)
        $out = @(& $VenvPy -I $CheckScript check @languageArgs 2>$null)
    } catch {
        $out = @()
    } finally {
        $ErrorActionPreference = $old
    }
    $line = @($out | ForEach-Object { "$_".Trim() } | Where-Object { $_.StartsWith('{') }) | Select-Object -Last 1
    if (-not $line) { return $null }
    try { return ($line | ConvertFrom-Json) } catch { return $null }
}

# The ZIP of *Target* downloaded by check_update.py into a temporary folder of its own; $null when it did not come.
# Its own lines (stderr: that it downloads, its progress, its tries, why it did not come) reach the console as it
# writes them, in this PC's language (Get-CheckLanguageArgs); the path it prints at its end is not shown.
function Invoke-Download([string]$Target) {
    $script:DownloadDir = Join-Path ([IO.Path]::GetTempPath()) ('taslation-download-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
    $null = New-Item -ItemType Directory -Path $script:DownloadDir -Force
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $code = -1
    try {
        $languageArgs = @(Get-CheckLanguageArgs)
        $null = & $VenvPy -I $CheckScript download --version $Target --to $script:DownloadDir @languageArgs
        $code = $LASTEXITCODE
    } catch {
        Write-Info ((T 'check_update.py did not run: {0}') -f $_.Exception.Message)
    } finally {
        $ErrorActionPreference = $old
    }
    $zip = Join-Path $script:DownloadDir "taslation-$Target.zip"
    if ($code -ne 0 -or -not (Test-Path -LiteralPath $zip -PathType Leaf)) { return $null }
    return $zip
}

# The newest version on GitHub (or -Version), agreed to and downloaded: the ZIP's path. $script:Announced is the
# version it must hold.
function Get-FromGitHub {
    if ($IsClone) {
        Stop-Update (T 'this folder is a git clone: update it with git (git pull), not from GitHub''s ZIP.')
    }
    $nowText = Get-VersionText $Root
    $now = ConvertTo-Version $nowText
    if ($null -eq $now) {
        Stop-Update ((T 'the version of this TASlation could not be read from pyproject.toml ({0}).') -f $nowText)
    }
    if ($DryRun) {
        # (the commands as a real run would run them, with a value in words for what is known only then)
        $check = '.venv\Scripts\python.exe -I check_update.py check'
        $download = ('.venv\Scripts\python.exe -I check_update.py download --version {0} --to {1}' -f
            (T '<that version>'), (T '<that folder>'))
        if ($null -ne $script:Texts) {  # (Get-CheckLanguageArgs)
            $languageText = ' --texts installer-texts.json --language ' + $script:TextLanguage
            $check += $languageText
            $download += $languageText
        }
        if ($Version) {
            Write-Plan ((T 'take version {0}, without asking GitHub which is the newest (only if it is newer than {1})') -f $Version, $nowText)
        } else {
            Write-Plan ((T 'ask GitHub for the newest version: {0} (one small file, CHANGELOG.md)') -f $check)
            Write-Plan (T 'show both versions and what changed')
        }
        if (-not $Confirmed) {
            Write-Plan ((T 'ask: Update this TASlation from {0} to {1}?') -f $nowText, (T '<that version>'))
        }
        Write-Plan ((T 'download its ZIP into a temporary folder: {0}') -f $download)
        Write-Plan (T 'check that the ZIP holds that version, then update from it as with -From:')
        Write-Plan (T 'keep the files the update replaces or deletes in .previous, with a note of this version (update.cmd -Back)')
        Write-Plan (T 'copy the new files over these and run install.ps1')
        if ($Restart) {
            Write-Plan ((T 'start TASlation again when the installation got to its end: {0}') -f $StartCommand)
        }
        Write-Host ''
        Write-Host (T 'Dry run finished; nothing was changed.') -ForegroundColor Cyan
        Exit-Update 0
    }
    if (-not (Test-Path -LiteralPath $CheckScript)) {
        Stop-Update (T 'check_update.py is not in this folder. Download the ZIP yourself and give it to update.cmd.')
    }
    if (-not (Test-VenvPython)) {
        Stop-Update (T 'looking on GitHub needs the program files'' Python (.venv\Scripts\python.exe), which does not run here. Download the ZIP yourself and give it to update.cmd.')
    }
    $target = $Version
    $asked = $false
    if (-not $target) {
        Write-Info (T 'Asking GitHub for the newest version (one small file) ...')
        $answer = Invoke-Check
        if ($null -eq $answer) {
            Stop-Update (T 'check_update.py gave no answer. Download the ZIP yourself and give it to update.cmd.')
        }
        if ("$($answer.result)" -eq 'could not ask') {
            # (the reason is check_update.py's own sentence, in this PC's language: Get-CheckLanguageArgs)
            Stop-Update ((T 'GitHub could not be asked: {0} Download the ZIP yourself and give it to update.cmd.') -f $answer.reason)
        }
        # (each language lines up its own labels)
        Write-Info ((T 'this one:   {0}') -f $nowText)
        Write-Info ((T 'the newest: {0}, of {1}') -f $answer.newest, $answer.date)
        if ("$($answer.result)" -ne 'newer') {
            Write-Host ''
            Write-Host (T 'This TASlation is the newest version. Nothing was changed.') -ForegroundColor Cyan
            Exit-Update 0
        }
        Write-Info (T 'What changed since this one:')
        # (the changelog's entries as GitHub has them, in English)
        foreach ($line in ("$($answer.changes)" -split "`n")) { Write-Host "    $line" }
        $target = "$($answer.newest)"
        if (-not $Confirmed -and
            -not (Confirm-Choice ((T 'Update this TASlation from {0} to {1}?') -f $nowText, $target) $true)) {
            Write-Host ''
            Write-Host (T 'Nothing was changed.')
            Exit-Update 1
        }
        $asked = $true
    }
    $next = ConvertTo-Version $target
    if ($null -eq $next) { Stop-Update ((T '{0} is no version number (X.Y.Z).') -f $target) }
    if ($next -le $now) {
        Stop-Update ((T 'TASlation {0} is not newer than this one ({1}): there is nothing to update.') -f $target, $nowText)
    }
    if (-not $asked -and -not $Confirmed -and
        -not (Confirm-Choice ((T 'Update this TASlation from {0} to {1}?') -f $nowText, $target) $true)) {
        Write-Host ''
        Write-Host (T 'Nothing was changed.')
        Exit-Update 1
    }
    Write-Step ((T 'Downloading TASlation {0} from GitHub') -f $target)
    $zip = Invoke-Download $target
    if (-not $zip) {
        Stop-Update (T 'the ZIP did not download (what went wrong is said above). Download it yourself and give it to update.cmd.')
    }
    Write-Ok (T 'downloaded')
    $script:Announced = $target
    return $zip
}

# A path the note of .previous names: inside this folder, never one of the kept names.
function Test-SafePath([string]$Rel) {
    if (-not $Rel -or [IO.Path]::IsPathRooted($Rel) -or $Rel.Contains('/') -or $Rel.Contains(':')) { return $false }
    $parts = $Rel -split '\\'
    if ($parts -contains '..' -or $parts -contains '.' -or $parts -contains '') { return $false }
    return -not ($KeptNames -contains $parts[0])
}

# The files the update replaces or deletes (*Replaced*) kept in .previous, with a note of this version and of the
# files it adds (*Added*), so that -Back can put this version back. One earlier version only: the last one goes.
function Save-Previous([string[]]$Replaced, [string[]]$Added, $Now, [string]$NextVersion) {
    if (Test-Path -LiteralPath $Previous) { Remove-Item -LiteralPath $Previous -Recurse -Force }
    $null = New-Item -ItemType Directory -Path $PreviousFiles -Force
    foreach ($rel in $Replaced) {
        $target = Join-Path $PreviousFiles $rel
        $folder = Split-Path -Parent $target
        if (-not (Test-Path -LiteralPath $folder)) { $null = New-Item -ItemType Directory -Path $folder -Force }
        Copy-Item -LiteralPath (Join-Path $Root $rel) -Destination $target -Force
    }
    $when = Get-Date -Format 'yyyy-MM-dd HH:mm'
    # the first two lines for a person, in this PC's language; the lines after them for Read-PreviousNote, as they are
    $lines = @(((T 'TASlation {0}, kept on {1} before the update to {2}.') -f $Now.Text, $when, $NextVersion),
               (T 'update.cmd -Back puts these files back and deletes the files that update added.'),
               "version: $($Now.Version)", "kept: $when", "to: $NextVersion")
    foreach ($rel in $Added) { $lines += "added: $rel" }
    Set-Content -LiteralPath $PreviousNote -Value $lines -Encoding UTF8
}

# The note of .previous: the version kept, when, before which update, the files that update added; $null for none.
function Read-PreviousNote {
    if (-not (Test-Path -LiteralPath $PreviousNote -PathType Leaf) -or -not (Test-Path -LiteralPath $PreviousFiles)) { return $null }
    $note = [pscustomobject]@{ Version = ''; Kept = ''; To = ''; Added = @() }
    foreach ($line in Get-Content -LiteralPath $PreviousNote -Encoding UTF8) {
        if ($line -notmatch '^(version|kept|to|added): (.+)$') { continue }
        $key = $Matches[1]
        $value = $Matches[2].Trim()
        if ($key -eq 'version') { $note.Version = $value }
        elseif ($key -eq 'kept') { $note.Kept = $value }
        elseif ($key -eq 'to') { $note.To = $value }
        elseif (Test-SafePath $value) { $note.Added += $value }
    }
    if (-not $note.Version) { return $null }
    return $note
}

# How to go back, after an update that did not get to its end or a TASlation that does not start after it; nothing for a
# version kept that -Back does not put back (1.x under 2.0.0 or later: Test-NoWayBack).
function Write-GoBack {
    $note = Read-PreviousNote
    if ($null -eq $note) { return }
    if (Test-NoWayBack $note.Version (Get-VersionText $Root)) { return }
    Write-Host ''
    Write-Host ((T 'To go back to TASlation {0}, close this window and run this in a Command Prompt:') -f $note.Version)
    Write-Host "  `"$(Join-Path $Root 'update.cmd')`" -Back"
    Write-Host (T 'It puts back the program files kept in the folder .previous.')
}

# Folders that held only files now deleted (and Python's cache of them) removed, up to this folder.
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

# *Exe* started with the command line *Arguments* (one string, as Start-Process -ArgumentList passed it on) in *Folder*
# (else the current folder, as Start-Process takes it): -Console on this console, which it shares as with
# Start-Process -NoNewWindow (its output where this script's goes, Ctrl+C to both), else as Windows starts a program
# (ShellExecute, as Start-Process without -NoNewWindow; -Hidden: in a hidden window), with this process's environment
# either way. The process object holds its handle from the start, so that its exit code is there whenever it has ended:
# Windows PowerShell 5.1's Start-Process -PassThru gives an object without the handle, whose ExitCode stays empty when
# the program ended before the handle was taken (a test's stand-in that ended at once did, now and then).
# (install.ps1 has the same function.)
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

# TASlation started as its Start-menu shortcut starts it; whether it did not end at once with an error.
function Start-Taslation {
    Write-Step (T 'Starting TASlation again')
    if ($DryRun) { Write-Plan ((T '{0}, in this folder') -f $StartCommand); return $true }
    if (-not (Test-Path -LiteralPath $VenvPyw)) {
        Write-Host ('  ' + (T 'TASlation could not be started: .venv\Scripts\pythonw.exe is not there.')) -ForegroundColor Red
        return $false
    }
    # started without the update's own variables (install.ps1's TASLATION_UPDATING, update.cmd's pause), as its
    # Start-menu shortcut starts it; this window keeps them for its own end
    $own = @{}
    foreach ($name in $UpdateVariables) {
        $own[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
    try {
        $p = Start-HeldProcess $VenvPyw '-m taslation gui' $Root
    } catch {
        Write-Host ('  ' + ((T 'TASlation could not be started: {0}') -f (Get-InnermostMessage $_))) -ForegroundColor Red
        return $false
    } finally {
        foreach ($name in $UpdateVariables) { [Environment]::SetEnvironmentVariable($name, $own[$name], 'Process') }
    }
    if ($p.WaitForExit($StartWatchS * 1000) -and $p.ExitCode -ne 0) {
        Write-Host ('  ' + ((T 'TASlation did not start: it ended at once (exit code {0}).') -f $p.ExitCode)) -ForegroundColor Red
        return $false
    }
    Write-Ok (T 'TASlation started')
    return $true
}

# -Back: the version kept in .previous put back. Not a version of 1.x under 2.0.0 or later (Test-NoWayBack): 1.x
# translated through Ollama, whose models of TASlation the update to 2.0.0 removes, so it could not translate any more;
# its files stay in .previous only until that installation removes them (or after a stop of it, until the next run).
function Invoke-Back {
    Write-Step (T 'Going back to the earlier version')
    if ($IsClone) {
        Stop-Update (T 'this folder is a git clone: go back to an earlier version with git (git checkout), not with -Back.')
    }
    $note = Read-PreviousNote
    if ($null -eq $note) {
        Stop-Update (T 'no earlier version is kept here (no .previous folder from an update): there is nothing to go back to.')
    }
    $now = Get-VersionLine $Root
    if (Test-NoWayBack $note.Version $now.Version) {
        Stop-Update ((T 'TASlation {0} is not put back: it translated through Ollama, and the update to 2.0.0 removes TASlation''s models from Ollama, so it could not translate any more.') -f $note.Version)
    }
    $kept = Get-Files $PreviousFiles
    $added = @($note.Added | Where-Object { Test-Path -LiteralPath (Join-Path $Root $_) -PathType Leaf } | Sort-Object)
    # (each language lines up its own labels)
    Write-Info ((T 'this one: {0}') -f $now.Text)
    Write-Info ((T 'kept:     {0}, kept on {1} before the update to {2}') -f $note.Version, $note.Kept, $note.To)
    Write-Info ((T '{0} files to put back; {1} files that update added to delete.') -f $kept.Count, $added.Count)
    $engineBack = Test-Path -LiteralPath (Join-Path $PreviousEngine 'llama-server.exe') -PathType Leaf
    if ($engineBack) { Write-Info (T 'The translation program that update replaced is put back too.') }
    Write-Info (T 'Kept as they are: taslation.toml, .venv (what the newer version installed into it stays), models and your data folder.')
    if (-not $Confirmed -and -not (Confirm-Choice ((T 'Go back to TASlation {0}?') -f $note.Version) $true)) {
        Write-Host ''
        Write-Host (T 'Nothing was changed.')
        Exit-Update 1
    }
    if ($DryRun) {
        foreach ($rel in ($kept.Keys | Sort-Object)) { Write-Plan ((T 'put back {0}') -f $rel) }
        foreach ($rel in $added) { Write-Plan ((T 'delete {0}') -f $rel) }
        if ($engineBack) {
            Write-Plan ((T 'put back the translation program kept in {0} as {1}') -f $PreviousEngine, $EngineDir)
        }
        Write-Plan (T 'remove the folder .previous')
        if ($Restart) { Write-Plan ((T 'start TASlation again: {0}') -f $StartCommand) }
        Write-Host ''
        Write-Host (T 'Dry run finished; nothing was changed.') -ForegroundColor Cyan
        Exit-Update 0
    }
    $done = 0
    try {
        foreach ($rel in ($kept.Keys | Sort-Object)) {
            $target = Join-Path $Root $rel
            $folder = Split-Path -Parent $target
            if (-not (Test-Path -LiteralPath $folder)) { $null = New-Item -ItemType Directory -Path $folder -Force }
            Copy-Item -LiteralPath $kept[$rel] -Destination $target -Force
            $done++
        }
        foreach ($rel in $added) { Remove-Item -LiteralPath (Join-Path $Root $rel) -Force }
        Remove-EmptyFolders $added
        # the translation program: the newer one moved aside first (back in place when the kept one cannot take it),
        # then deleted
        if ($engineBack) {
            if (Test-Path -LiteralPath $EngineAside) { Remove-Item -LiteralPath $EngineAside -Recurse -Force }
            $aside = $false
            if (Test-Path -LiteralPath $EngineDir) { Move-Item -LiteralPath $EngineDir -Destination $EngineAside; $aside = $true }
            try {
                Move-Item -LiteralPath $PreviousEngine -Destination $EngineDir
            } catch {
                if ($aside) { Move-Item -LiteralPath $EngineAside -Destination $EngineDir }
                throw
            }
            if ($aside) { Remove-Item -LiteralPath $EngineAside -Recurse -Force -ErrorAction SilentlyContinue }
            Write-Ok (T 'translation program put back')
        }
    } catch {
        Write-Host "  $(T 'error'): $($_.Exception.Message)" -ForegroundColor Red
        Write-Host ('  ' + ((T '{0} files were put back before it stopped; .previous is kept. Close what uses this folder and run update.cmd -Back again.') -f $done)) -ForegroundColor Red
        Exit-Update 1
    }
    Remove-Item -LiteralPath $Previous -Recurse -Force -ErrorAction SilentlyContinue
    Write-Ok ((T '{0} files put back, {1} deleted; .previous removed') -f $done, $added.Count)
    Write-Host ''
    Write-Host ((T 'TASlation is back at {0}.') -f $note.Version) -ForegroundColor Cyan
    Write-Info (T 'What the newer version''s installation added to .venv stays. If TASlation does not start, run install.cmd.')
    if ($Restart -and -not (Start-Taslation)) { Exit-Update 1 }
    Exit-Update 0
}

# ---------------------------------------------------------------- start
# The texts in this PC's language first: every line from the title on goes through T.
Read-InstallerTexts
Write-Host (T 'TASlation update') -ForegroundColor Cyan
Push-Location -LiteralPath $Root
Write-Host ('  ' + ((T 'folder: {0}') -f $Root))
if ($DryRun) {
    Write-Host ('  ' + (T 'DRY RUN: nothing is copied, deleted, run or asked of GitHub.')) -ForegroundColor DarkYellow
}
if (-not (Test-Copy $Root)) {
    Stop-Update (T 'this folder holds no TASlation to update. Run update.cmd in the TASlation folder.')
}
$ways = 0
foreach ($way in @([bool]$From, [bool]$Download, [bool]$Back)) { if ($way) { $ways++ } }
if ($ways -gt 1) { Stop-Update (T 'give one of -From, -Download and -Back.') }
if ($Version -and -not $Download) { Stop-Update (T '-Version goes with -Download.') }
if ($Version -and $null -eq (ConvertTo-Version $Version)) {
    Stop-Update ((T '-Version must be written X.Y.Z (digits only), not {0}.') -f $Version)
}
$script:Announced = ''

# Python running from the environment (the window, a batch) runs the old files: it is closed first. A TASlation that
# closes for this update (-WaitFor) is waited for; the launcher of its Python ends a moment after it.
if ($WaitFor -gt 0) {
    if ($DryRun) {
        Write-Plan ((T 'wait up to {0} seconds for TASlation (process {1}) to close') -f $WaitForS, $WaitFor)
    } else {
        Wait-ForTaslation $WaitFor
    }
}
$running = @(Get-Running)
if ($WaitFor -gt 0 -and -not $DryRun) {
    for ($i = 0; $i -lt 10 -and $running.Count -gt 0; $i++) { Start-Sleep -Milliseconds 500; $running = @(Get-Running) }
}
if ($running.Count -gt 0 -and -not $DryRun) {
    $list = ($running | ForEach-Object { ((T '{0} (pid {1})') -f $_.ProcessName, $_.Id) }) -join ', '
    Stop-Update ((T 'TASlation is running from this folder: {0}. Close it (and any batch) and run update.cmd again.') -f $list)
}

if ($Back) { Invoke-Back }

Write-Step (T 'The new copy')
$fromGitHub = [bool]$Download
if (-not $Download -and -not $From -and $Interactive -and -not $Yes -and -not $DryRun) {
    if ($IsClone) {
        Write-Info (T 'This folder is a git clone: update it with git (git pull), or give a copy you downloaded yourself.')
    } elseif (-not (Test-Path -LiteralPath $CheckScript) -or -not (Test-VenvPython)) {
        Write-Info (T 'Looking on GitHub needs the program files'' Python (.venv), which does not run here: give a copy you downloaded yourself.')
    } else {
        $fromGitHub = Confirm-Choice (T 'Look on GitHub for the newest version and download it?')
    }
}
if ($fromGitHub) { $source = Get-FromGitHub } else { $source = Get-Source }
if (-not (Test-Path -LiteralPath $source)) { Stop-Update ((T 'there is no file or folder {0}.') -f $source) }
$source = Get-FullPath (Resolve-Path -LiteralPath $source).ProviderPath
$where = $source
if (Test-Path -LiteralPath $source -PathType Leaf) {
    if ($source -notmatch '\.zip$') { Stop-Update ((T '{0} is neither a ZIP file nor a folder.') -f $source) }
    $script:Temp = Join-Path ([IO.Path]::GetTempPath()) ('taslation-update-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($source, $script:Temp)
    } catch {
        Stop-Update ((T 'the ZIP could not be unpacked: {0}') -f $_.Exception.Message)
    }
    $where = $script:Temp
}
$new = Find-Copy $where
if ($null -eq $new) {
    Stop-Update ((T '{0} holds no TASlation (no install.ps1, pyproject.toml and taslation folder in it).') -f $source)
}
$new = Get-FullPath $new
$here = Get-FullPath $Root
if ($new -ieq $here) {
    Stop-Update (T 'that is this folder itself. Give the ZIP you downloaded, or the folder you unpacked it into.')
}
if ($here.StartsWith($new + '\', [StringComparison]::OrdinalIgnoreCase)) {
    Stop-Update ((T '{0} holds this folder; give the new copy itself.') -f $new)
}
$nested = $new.StartsWith($here + '\', [StringComparison]::OrdinalIgnoreCase)

$now = Get-VersionLine $Root
$next = Get-VersionLine $new
# (each language lines up its own labels)
Write-Info ((T 'this one: {0}') -f $now.Text)
Write-Info ((T 'the new:  {0}') -f $next.Text)
if ($script:Announced -and $next.Version -ne $script:Announced) {
    Stop-Update ((T 'the ZIP from GitHub holds version {0}, not {1} as GitHub said.') -f $next.Version, $script:Announced)
}
$older = ($null -ne $now.Date) -and ($null -ne $next.Date) -and ($next.Date.Date -lt $now.Date.Date)
if ($older) { Write-Info (T 'The new copy is OLDER than this one.') }

$newFiles = Get-Files $new
$oldFiles = @{}
foreach ($pair in (Get-Files $Root).GetEnumerator()) {
    if ($pair.Key -like 'taslation\*') { $oldFiles[$pair.Key] = $pair.Value }
}
$gone = @($oldFiles.Keys | Where-Object { -not $newFiles.ContainsKey($_) } | Sort-Object)
$replaced = @(@($newFiles.Keys | Where-Object { Test-Path -LiteralPath (Join-Path $Root $_) -PathType Leaf }) + $gone | Sort-Object)
$added = @($newFiles.Keys | Where-Object { -not (Test-Path -LiteralPath (Join-Path $Root $_)) } | Sort-Object)
# The same version again (an update that stopped, run again): the earlier version kept stays the one to go back to.
$keepPrevious = ($now.Version -ne $next.Version)
# An update from 1.x to 2.0.0 or later, which cannot be undone (Test-NoWayBack)
$noWayBack = Test-NoWayBack $now.Version $next.Version
Write-Info ((T '{0} files to copy over these; {1} program files the new version no longer has to delete.') -f $newFiles.Count, $gone.Count)
Write-Info (T 'Kept as they are: taslation.toml, .venv, models and your data folder.')
if ($keepPrevious -and $noWayBack) {
    Write-Info ((T 'The {0} files it replaces or deletes are kept in the folder .previous first, until the installation has moved this one from 1.x (a stop of it before it changes anything puts them back).') -f $replaced.Count)
} elseif ($keepPrevious) {
    Write-Info ((T 'The {0} files it replaces or deletes are kept in the folder .previous first (update.cmd -Back goes back to {1}).') -f $replaced.Count, $now.Version)
} else {
    Write-Info (T 'The new copy is the same version as this one: the earlier version kept in .previous, if any, stays as it is.')
}
# The update from 1.x is a person's choice, asked before anything is changed and in place of the question below:
# -Confirmed (an Update now of 1.x would have given it: 1.x runs its own update.ps1, though) does not answer it,
# -Yes and a run without a console are a no, Enter is no. The sizes of the downloads are install.ps1's to say,
# which knows this computer's GPU and the language, and which asks again before anything is changed.
if ($noWayBack) {
    Write-Host ''
    Write-Info ((T 'TASlation {0} translates through Ollama; {1} has its own translation program and does not use Ollama: the installation that follows removes TASlation''s models from Ollama (your other models stay).') -f $now.Version, $next.Version)
    Write-Info (T 'It needs new downloads, the translation program and the translation model: the installation that follows says their sizes for this computer and asks once more before it changes anything.')
    Write-Info (T 'This cannot be undone: a TASlation updated to 2.0.0 or later cannot be put back to 1.x.')
    if (-not (Confirm-Choice ((T 'Update this installation of TASlation 1.x to {0}?') -f $next.Version) -PersonOnly)) {
        Write-Host ''
        Write-Host (T 'Nothing was changed.')
        Write-Host (T 'To update it later, run update.cmd yourself and answer its questions.')
        Exit-Update 1
    }
} elseif (-not $fromGitHub -and -not $Confirmed -and
          -not (Confirm-Choice ((T 'Update this TASlation to {0}?') -f $next.Text) (-not $older))) {
    Write-Host ''
    Write-Host (T 'Nothing was changed.')
    Exit-Update 1
}

Write-Step (T 'Copying')
if ($DryRun) {
    if ($keepPrevious) {
        Write-Plan ((T 'keep the {0} files it replaces or deletes in .previous, with a note of {1} and of the {2} files it adds (the .previous of an earlier update goes)') -f $replaced.Count, $now.Version, $added.Count)
    }
    foreach ($rel in ($newFiles.Keys | Sort-Object)) { Write-Plan ((T 'copy {0}') -f $rel) }
    foreach ($rel in $gone) { Write-Plan ((T 'delete {0}') -f $rel) }
    Write-Plan (T 'run install.ps1')
    if ($Restart) {
        Write-Plan ((T 'start TASlation again when the installation got to its end: {0}') -f $StartCommand)
    }
    Write-Host ''
    Write-Host (T 'Dry run finished; nothing was changed.') -ForegroundColor Cyan
    Exit-Update 0
}
if ($keepPrevious) {
    try {
        Save-Previous $replaced $added $now $next.Version
    } catch {
        $why = $_.Exception.Message
        Remove-Item -LiteralPath $Previous -Recurse -Force -ErrorAction SilentlyContinue
        Stop-Update ((T 'the files of this version could not be kept in .previous: {0}') -f $why)
    }
    Write-Ok ((T '{0} files of {1} kept in .previous') -f $replaced.Count, $now.Version)
}
$copied = 0
try {
    foreach ($rel in ($newFiles.Keys | Sort-Object)) {
        $target = Join-Path $Root $rel
        $folder = Split-Path -Parent $target
        if (-not (Test-Path -LiteralPath $folder)) { New-Item -ItemType Directory -Path $folder -Force | Out-Null }
        Copy-Item -LiteralPath $newFiles[$rel] -Destination $target -Force
        $copied++
    }
    foreach ($rel in $gone) { Remove-Item -LiteralPath (Join-Path $Root $rel) -Force }
} catch {
    Write-Host "  $(T 'error'): $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ('  ' + ((T '{0} files were copied before it stopped. Close what uses this folder and run update.cmd again.') -f $copied)) -ForegroundColor Red
    if ($fromGitHub) {
        $script:KeepDownload = $true
        Write-Host ('  ' + ((T 'The ZIP downloaded from GitHub is kept for it: {0}') -f $source))
    }
    Write-GoBack
    Exit-Update 1
}
Write-Ok ((T '{0} files copied, {1} deleted') -f $copied, $gone.Count)
if ($nested) {
    Write-Info ((T 'The folder {0} inside this one is not needed any more; you can delete it.') -f (Split-Path -Leaf $new))
}

# install.ps1's own lines follow, in this PC's language as it has them
Write-Step (T 'Install')
Write-Info (T 'install.ps1 now checks what the new version needs, and asks before any download.')
$shell = (Get-Process -Id $PID).Path
$installArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $Root 'install.ps1'))
if ($Yes) { $installArgs += '-Yes' }
# install.ps1 then keeps the program files' PyTorch as it is (a CPU build on a computer with an NVIDIA GPU too)
$env:TASLATION_UPDATING = '1'
& $shell @installArgs
$code = $LASTEXITCODE
if ($null -eq $code) { $code = 0 }
if ($code -ne 0) {
    if ($fromGitHub) {
        $script:KeepDownload = $true
        Write-Host ''
        Write-Host ((T 'The ZIP downloaded from GitHub is kept for that: {0}') -f $source)
    }
    if ($Restart) { Write-Host (T 'TASlation is not started again: the installation did not get to its end.') }
    Write-GoBack
    Exit-Update $code
}
if ($Restart -and -not (Start-Taslation)) {
    Write-GoBack
    Exit-Update 1
}
Exit-Update 0

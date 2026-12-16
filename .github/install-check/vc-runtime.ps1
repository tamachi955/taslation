<#
Helpers of the C++ runtime check (.github/workflows/vc-runtime-check.yml), dot-sourced after checks.ps1 by each of
its steps (PowerShell 7). They look; the one step that removes the runtime from the runner does that itself.
#>

# The DLLs of the Microsoft Visual C++ v14 Redistributable (x64) that install.ps1 looks for ($VcRuntimeDlls), and
# where Windows' loader takes them from for a 64-bit program.
$VcDlls = @('msvcp140.dll', 'msvcp140_atomic_wait.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'vcruntime140_threads.dll')
$System32 = Join-Path $env:SystemRoot 'System32'
# The PATH without the runner's tool folders that bring a copy of the runtime (written by the step that removes it):
# a computer without the runtime has none either, and a program that does not find a DLL in System32 looks there.
$CleanPathFile = Join-Path $env:RUNNER_TEMP 'clean-path.txt'
# install.ps1's oldest runtime that serves (its $VcRuntimeMin), as the installer in the checkout has it
$VcRuntimeMin = $null
if ((Get-Content -LiteralPath (Join-Path $env:GITHUB_WORKSPACE 'install.ps1') -Raw) -match "(?m)^\`$VcRuntimeMin = \[version\]'([\d.]+)'") {
    $VcRuntimeMin = [version]$Matches[1]
}

function Use-CleanPath {
    if (Test-Path -LiteralPath $CleanPathFile) { $env:PATH = (Get-Content -LiteralPath $CleanPathFile -Raw).Trim() }
}

# Each of the runtime's DLLs in System32: its version, or 'missing'.
function Get-VcDllVersions {
    $found = [ordered]@{}
    foreach ($name in $VcDlls) {
        $path = Join-Path $System32 $name
        $found[$name] = 'missing'
        if (Test-Path -LiteralPath $path -PathType Leaf) {
            $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($path)
            $found[$name] = '{0}.{1}.{2}.{3}' -f $info.FileMajorPart, $info.FileMinorPart, $info.FileBuildPart, $info.FilePrivatePart
        }
    }
    return $found
}

# The runtime's own DLLs as its x64 package puts them into System32 (not .NET Framework's msvcp140_clr0400.dll and
# vcruntime140_clr0400.dll there, which Windows PowerShell needs).
$VcPackageDll = '^(msvcp140(_1|_2|_atomic_wait|_codecvt_ids)?|vcruntime140(_1|_threads)?|concrt140|vccorlib140)\.dll$'

# The entries of Apps and Features for the v14 runtime's x64 packages (version 14.*): Microsoft's bundles ("...
# Redistributable (x64)") and the MSI packages in them, which Visual Studio installs too ("... X64 Minimum Runtime",
# "Additional Runtime", "Debug Runtime").
function Get-VcEntries {
    $keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall'
    return @(Get-ChildItem -Path $keys -ErrorAction SilentlyContinue | ForEach-Object {
        $p = Get-ItemProperty -LiteralPath $_.PSPath
        $name = $null
        if ($p.PSObject.Properties['DisplayName']) { $name = [string]$p.DisplayName }
        if ($name -and $name -match '^Microsoft Visual C\+\+ ' -and $name -match '\bx64\b|\bX64\b|\(x64\)' -and $name -match 'Redistributable|Runtime') {
            $quiet = $null
            if ($p.PSObject.Properties['QuietUninstallString']) { $quiet = [string]$p.QuietUninstallString }
            $version = $null
            if ($p.PSObject.Properties['DisplayVersion']) { $version = [string]$p.DisplayVersion }
            $msi = $p.PSObject.Properties['WindowsInstaller'] -and $p.WindowsInstaller -eq 1
            if ($version -match '^14\.') {
                [pscustomobject]@{ Name = $name; Version = $version; Key = $_.PSChildName; Msi = [bool]$msi; Quiet = $quiet }
            }
        }
    })
}

# The Python install.ps1 finds first (its Find-BasePython: `py -3`, then `python`), on the PATH as it is now.
function Find-InstallerPython {
    foreach ($candidate in @(@('py', '-3'), @('python'))) {
        if (-not (Get-Command $candidate[0] -CommandType Application -ErrorAction SilentlyContinue)) { continue }
        $exe = "$(& $candidate[0] @($candidate | Select-Object -Skip 1) -c 'import sys; print(sys.executable)' 2>$null)".Trim()
        if ($LASTEXITCODE -eq 0 -and $exe) { return $exe }
    }
    return $null
}

# Whether a plain 64-bit process loads each DLL by its name in Windows' standard search order (its own folder,
# System32, the Windows folder, the current folder, the PATH): Python's LoadLibrary with winmode=0, in a process of
# its own. Lines "name: loads from <path>" or "name: <the error>".
function Test-DllLoads([string]$Python, [string[]]$Names) {
    $probe = @'
import ctypes, ctypes.wintypes, sys
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.wintypes.DWORD]
for name in sys.argv[1:]:
    try:
        dll = ctypes.WinDLL(name, winmode=0)
    except OSError as e:
        print(f"{name}: {e}")
        continue
    buf = ctypes.create_unicode_buffer(32768)
    kernel32.GetModuleFileNameW(ctypes.c_void_p(dll._handle), buf, 32768)
    print(f"{name}: loads from {buf.value}")
'@
    $file = Join-Path $env:RUNNER_TEMP 'dll-loads.py'
    Set-Content -LiteralPath $file -Value $probe -Encoding utf8
    return @(& $Python -I $file @Names 2>&1 | ForEach-Object { "$_" })
}

# *Program* (a .cmd: install.cmd) with *Arguments*, run in *Folder* through cmd with its output read line by line
# (stderr with it: cmd's 2>&1) and no console to answer on (stdin closed: install.ps1 sees no console, install.cmd's
# pause returns at once). Each line goes to the log *Log* and to the job's output; when a line matches *StopAt*, the
# program and everything it started are ended there. Returns the exit code ($null when it was ended), whether it was
# ended, and the seconds it took.
function Invoke-Lines([string]$Folder, [string]$Program, [string]$Arguments, [string]$Log, [string]$StopAt = '') {
    $psi = [Diagnostics.ProcessStartInfo]::new('cmd.exe', "/d /s /c `"`"$Program`" $Arguments 2>&1`"")
    $psi.WorkingDirectory = $Folder
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardInput = $true
    $writer = [IO.StreamWriter]::new($Log, $false, [Text.UTF8Encoding]::new($false))
    $writer.AutoFlush = $true
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $ended = $false
    try {
        $p = [Diagnostics.Process]::Start($psi)
        $p.StandardInput.Close()
        while ($null -ne ($line = $p.StandardOutput.ReadLine())) {
            $writer.WriteLine($line)
            Write-Host $line
            if ($StopAt -and $line -match $StopAt) {
                $ended = $true
                $p.Kill($true)  # (the whole tree: cmd, Windows PowerShell, pip)
                break
            }
        }
        $p.WaitForExit()
        $code = $null
        if (-not $ended) { $code = $p.ExitCode }
    } finally {
        $writer.Dispose()
    }
    return [pscustomobject]@{ Code = $code; Ended = $ended; Seconds = [math]::Round($clock.Elapsed.TotalSeconds, 1) }
}

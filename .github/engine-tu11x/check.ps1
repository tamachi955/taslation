# What the DLL build.ps1 built holds (.github/workflows/engine-tu11x.yml), after its artifact is kept: machine code
# for sm_75 and PTX for compute_75 and nothing else (cuobjdump, of the pinned CUDA parts), and a linker no newer than
# the C++ runtime install.ps1 asks for ($VcRuntimeMin: Microsoft asks for a runtime at least as new as the newest
# toolset that built any part of a program). The job fails when either is not so.
param([string] $Work = 'C:\tu11x')

$ErrorActionPreference = 'Stop'

$dll = Join-Path $Work 'build\bin\Release\ggml-cuda.dll'
$log = Join-Path $Work 'logs\cuobjdump.txt'
$elf = @(& cuobjdump --list-elf $dll 2>&1 | ForEach-Object { "$_" })
$ptx = @(& cuobjdump --list-ptx $dll 2>&1 | ForEach-Object { "$_" })
($elf + $ptx) | Set-Content -LiteralPath $log -Encoding utf8
$elfArchs = @($elf | ForEach-Object { if ($_ -match '\.(sm_\d+[af]?)\.cubin') { $Matches[1] } } | Sort-Object -Unique)
$ptxArchs = @($ptx | ForEach-Object { if ($_ -match '\.(sm_\d+[af]?)\.ptx') { $Matches[1] } } | Sort-Object -Unique)
$line = "machine code: $($elf.Count) files for $($elfArchs -join ', '); PTX: $($ptx.Count) files for $($ptxArchs -join ', ')"
$line | Tee-Object -FilePath $log -Append

$bytes = [IO.File]::ReadAllBytes($dll)
$pe = [BitConverter]::ToInt32($bytes, 0x3C)
$linker = [version]('{0}.{1}' -f $bytes[$pe + 26], $bytes[$pe + 27])
$install = Join-Path $PSScriptRoot '..\..\install.ps1'
$wanted = [regex]::Match((Get-Content -Raw -LiteralPath $install), "\`$VcRuntimeMin = \[version\]'([0-9.]+)'")
if (-not $wanted.Success) { throw 'install.ps1 names no $VcRuntimeMin' }
$runtime = [version]$wanted.Groups[1].Value
"linker $linker; the C++ runtime install.ps1 asks for: $runtime or newer" | Tee-Object -FilePath $log -Append

$problems = @()
if (($elfArchs -join ',') -ne 'sm_75') { $problems += "machine code for '$($elfArchs -join ',')', sm_75 alone was built for" }
if (($ptxArchs -join ',') -ne 'sm_75') { $problems += "PTX for '$($ptxArchs -join ',')', compute_75 alone was built for" }
if ($linker -gt $runtime) { $problems += "linked by $linker, newer than the C++ runtime install.ps1 asks for ($runtime)" }
if ($problems.Count -gt 0) { throw ($problems -join '; ') }
exit 0

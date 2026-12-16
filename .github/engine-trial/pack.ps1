# The artifact of one leg of the trial build (.github/workflows/engine-trial.yml): the programs and libraries built
# (build\bin), llama.cpp's licence texts (MIT, LICENSE, and licenses\ for the code it bundles), and BUILD-INFO.txt
# (the leg, llama.cpp's commit and tree, the patches applied with their SHA-256, the CUDA parts compiled with, the
# CMake options, every file's size and SHA-256). No file of NVIDIA's: CUDA's runtime libraries are never copied by the
# build, and the job stops if one is found in what would be kept.
param(
    [Parameter(Mandatory = $true)][string] $Work,
    [Parameter(Mandatory = $true)][string] $Out,
    [Parameter(Mandatory = $true)][string] $Leg,
    [Parameter(Mandatory = $true)][string] $Commit,
    [Parameter(Mandatory = $true)][string] $Tree,
    [string] $Patches = ''
)

$ErrorActionPreference = 'Stop'

$source = Join-Path $Work 'llama.cpp'
$bin = Join-Path $Work 'build\bin'
New-Item -ItemType Directory -Force -Path $Out | Out-Null

$files = @(Get-ChildItem -File -LiteralPath $bin | Where-Object { $_.Extension -in '.exe', '.dll' })
$nvidia = @($files | Where-Object { $_.Name -match '^(cudart|cublas|cublasLt|nvrtc|nvJitLink|nvml|nvvm|cufft|curand|cusparse|cudnn)' })
if ($nvidia.Count -gt 0) { throw "NVIDIA's files in the build's output, never kept: $($nvidia.Name -join ', ')" }
foreach ($f in $files) { Copy-Item -LiteralPath $f.FullName -Destination $Out }
Copy-Item -LiteralPath (Join-Path $source 'LICENSE') -Destination (Join-Path $Out 'LICENSE-llama.cpp.txt')
if (Test-Path -LiteralPath (Join-Path $source 'licenses')) {
    Copy-Item -Recurse -LiteralPath (Join-Path $source 'licenses') -Destination (Join-Path $Out 'licenses')
}

$cuda = Get-Content -Raw -Path (Join-Path $PSScriptRoot 'cuda-13.5.0-windows-x86_64.json') | ConvertFrom-Json
$info = [Collections.Generic.List[string]]::new()
$info.Add("leg: $Leg")
$info.Add("llama.cpp: https://github.com/ggml-org/llama.cpp commit $Commit (tree $Tree)")
$names = @($Patches -split '\s+' | Where-Object { $_ })
if ($names.Count -eq 0) { $info.Add('patches: none (upstream as released)') }
foreach ($name in $names) {
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $PSScriptRoot $name)).Hash.ToLowerInvariant()
    $info.Add("patch: $name sha256 $hash")
}
$info.Add("built by: $env:GITHUB_REPOSITORY $env:GITHUB_REF_NAME $env:GITHUB_SHA, run $env:GITHUB_RUN_ID, $env:RUNNER_OS $env:ImageOS $env:ImageVersion")
$info.Add("CUDA $($cuda.toolkit): " + (($cuda.components | ForEach-Object { "$($_.name) $($_.version)" }) -join ', '))
$info.Add('CMake options: ' + (Get-Content -Raw -LiteralPath (Join-Path $Work 'logs\cmake-options.txt')).Trim())
$info.Add('files (bytes, SHA-256):')
foreach ($f in Get-ChildItem -File -Recurse -LiteralPath $Out | Sort-Object FullName) {
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $f.FullName).Hash.ToLowerInvariant()
    $info.Add(('  {0} {1} {2}' -f $f.FullName.Substring($Out.Length + 1), $f.Length, $hash))
}
$info | Set-Content -LiteralPath (Join-Path $Out 'BUILD-INFO.txt') -Encoding utf8
$info

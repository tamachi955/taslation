# The CUDA parts of cuda-windows-x86_64.json for TASlation's build of ggml-cuda
# (.github/workflows/engine-tu11x.yml): each archive downloaded from NVIDIA's redist, its size and SHA-256 checked
# against the list, unpacked, and merged into one folder as upstream's release workflow does
# (.github/actions/windows-setup-cuda); that folder's bin goes onto the job's PATH, and CUDA_PATH and CUDA_PATH_V13_5
# name it. Used on the runner alone; nothing of it is kept.
param([Parameter(Mandatory = $true)][string] $Root)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$list = Get-Content -Raw -Path (Join-Path $PSScriptRoot 'cuda-windows-x86_64.json') | ConvertFrom-Json
$downloads = Join-Path $env:RUNNER_TEMP 'cuda-redist'
New-Item -ItemType Directory -Force -Path $downloads, $Root | Out-Null

foreach ($c in $list.components) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $url = $list.base_url + $c.path
    $file = Join-Path $downloads (Split-Path -Leaf $c.path)
    & curl.exe --fail --silent --show-error --location --retry 3 --output $file $url
    if ($LASTEXITCODE -ne 0) { throw "download failed: $url" }
    $size = (Get-Item -LiteralPath $file).Length
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()
    if ($size -ne [int64] $c.size -or $hash -ne $c.sha256) {
        throw "$($c.name): $size bytes, SHA-256 $hash; the list says $($c.size) bytes, $($c.sha256)"
    }
    $unpacked = Join-Path $downloads $c.name
    & 7z x -y -bso0 -bsp0 "-o$unpacked" $file
    if ($LASTEXITCODE -ne 0) { throw "could not unpack $file" }
    # (each archive holds one folder, <name>-windows-x86_64-<version>-archive)
    $top = @(Get-ChildItem -Directory -LiteralPath $unpacked)
    if ($top.Count -ne 1) { throw "$($c.name): $($top.Count) folders at the archive's top, 1 expected" }
    & robocopy $top[0].FullName $Root /E /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "could not merge $($c.name) into $Root (robocopy $LASTEXITCODE)" }
    Remove-Item -Recurse -Force -LiteralPath $unpacked, $file
    '{0,-26} {1,-12} {2,13:N0} bytes, SHA-256 as listed, {3:N1} s' -f $c.name, $c.version, $size, $clock.Elapsed.TotalSeconds
}

Join-Path $Root 'bin' | Out-File -FilePath $env:GITHUB_PATH -Encoding utf8 -Append
"CUDA_PATH=$Root" | Out-File -FilePath $env:GITHUB_ENV -Encoding utf8 -Append
"CUDA_PATH_V13_5=$Root" | Out-File -FilePath $env:GITHUB_ENV -Encoding utf8 -Append
& (Join-Path $Root 'bin\nvcc.exe') --version
exit $LASTEXITCODE

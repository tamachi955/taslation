# A TEST build of llama.cpp's test-backend-ops with TASlation's CUDA backend for Turing GPUs without tensor cores
# (.github/workflows/engine-vulkan.yml, job windows-cuda-tests), to time the same ops on the CUDA backend and on the
# Vulkan trial on one GPU (README.md, "The same ops on CUDA and on Vulkan"): llama.cpp's source at the pinned commit
# (fetched by its id; the commit and its tree checked), ../engine-tu11x/tu11x.patch (the patch of TASlation's
# ggml-cuda.dll) and test-cases.patch (the trial's test cases, with the ops of one generated token in the perf mode),
# each checked with `git apply --check` and applied (tu11x.patch must be the one for the same llama.cpp release as
# the trial's patch: where it does not apply, this job fails with an error line that says so, and the trial's
# other jobs, which do not use it, still run), and built as ../engine-tu11x/build.ps1 builds ggml-cuda (Visual
# Studio 2022, Ninja Multi-Config, CMAKE_CUDA_ARCHITECTURES=75, the CUDA parts install-cuda.ps1 put in place) but as
# shared libraries with the CPU backend linked in (-DGGML_BACKEND_DL=OFF), the targets test-backend-ops and
# test-tas-decode. Output in -Work: llama.cpp (the source), build (build\bin\Release\test-backend-ops.exe,
# test-tas-decode.exe and the DLLs they were linked with), logs (source.log, patch.log, tools.log, configure.log,
# build.log, cmake-options.txt, tools.txt). That ggml-cuda.dll is linked to that ggml.dll and goes nowhere else; the
# CUDA runtime's DLLs are not part of it (they come from the engine folder, README.md).
param(
    [Parameter(Mandatory = $true)][string] $Commit,
    [Parameter(Mandatory = $true)][string] $Tree,
    [string] $Work = 'C:\cudat'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$source = Join-Path $Work 'llama.cpp'
$build = Join-Path $Work 'build'
$logs = Join-Path $Work 'logs'
if (Test-Path -LiteralPath $source) { throw "$source is there already: the build starts from an empty folder" }
New-Item -ItemType Directory -Force -Path $source, $logs | Out-Null

function Invoke-Native([string] $Log, [scriptblock] $Command) {
    # a native command's output to the console and to a log; stops the script when it fails
    $ErrorActionPreference = 'Continue'
    & $Command 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $Log -Append
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($code -ne 0) { throw "failed ($code), see $(Split-Path -Leaf $Log)" }
}

# --- the source, by commit id (a shallow fetch of one commit), with git's own checks of its content
$git = Join-Path $logs 'source.log'
Invoke-Native $git { git -C $source init -q }
Invoke-Native $git { git -C $source config core.autocrlf false }
Invoke-Native $git { git -C $source config core.longpaths true }
Invoke-Native $git { git -C $source remote add origin https://github.com/ggml-org/llama.cpp }
Invoke-Native $git { git -C $source fetch --quiet --depth 1 origin $Commit }
Invoke-Native $git { git -C $source checkout --quiet --detach FETCH_HEAD }
$head = (git -C $source rev-parse 'HEAD').Trim()
$headTree = (git -C $source rev-parse 'HEAD^{tree}').Trim()
if ($head -ne $Commit -or $headTree -ne $Tree) {
    throw "llama.cpp at $head (tree $headTree), pinned $Commit (tree $Tree)"
}
"llama.cpp $head, tree $headTree, as pinned" | Tee-Object -FilePath $git -Append

# --- the patches: LF as upstream's files, each checked before it is applied
$patchLog = Join-Path $logs 'patch.log'
foreach ($patch in (Join-Path $PSScriptRoot '..\engine-tu11x\tu11x.patch'), (Join-Path $PSScriptRoot 'test-cases.patch')) {
    if ([IO.File]::ReadAllText($patch).Contains("`r")) {
        throw "$(Split-Path -Leaf $patch) holds a carriage return: it would not apply to upstream's files"
    }
    $ErrorActionPreference = 'Continue'
    & git -C $source apply --check --verbose $patch 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $patchLog -Append
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($code -ne 0) {
        $what = "$(Split-Path -Leaf $patch) does not apply to llama.cpp $Commit"
        if ((Split-Path -Leaf $patch) -eq 'tu11x.patch') {
            $what += ' (the CUDA patch of engine-tu11x is for another llama.cpp release: it has to be raised with the trial)'
        }
        "::error::$what" | Tee-Object -FilePath $patchLog -Append
        throw $what
    }
    Invoke-Native $patchLog { git -C $source apply --verbose $patch }
}
Invoke-Native $patchLog { git -C $source diff --stat }

# --- the compiler: Visual Studio 2022's x64 developer environment in this session, as ../engine-tu11x/build.ps1
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = (& $vswhere -latest -products '*' -version '[17.0,18.0)' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath).Trim()
if (-not $vs) { throw 'no Visual Studio 2022 with the x64 C++ tools on this runner' }
Import-Module (Join-Path $vs 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vs -DevCmdArguments '-arch=x64 -host_arch=x64' -SkipAutomaticLocation | Out-Null
$tools = Join-Path $logs 'tools.log'
if (-not (Get-Command ninja -ErrorAction SilentlyContinue)) {
    Invoke-Native $tools { choco install ninja -y --no-progress }
}
Invoke-Native $tools { where.exe cl link cmake ninja nvcc }
Invoke-Native $tools { nvcc --version }
$toolLines = @(
    "Runner image: $env:ImageOS $env:ImageVersion",
    "Visual Studio: $(& $vswhere -path $vs -property catalog_productDisplayVersion) ($vs)",
    "MSVC toolset: $env:VCToolsVersion",
    "CMake: $(((cmake --version) | Select-Object -First 1) -replace '^cmake version ', '')",
    "Ninja: $(ninja --version)",
    "nvcc: $(((nvcc --version) | Select-String -Pattern 'release' | Select-Object -First 1).Line.Trim())"
)
$toolLines | Set-Content -LiteralPath (Join-Path $logs 'tools.txt') -Encoding utf8
$toolLines

$options = @(
    '-G', 'Ninja Multi-Config',
    '-DGGML_CUDA=ON', '-DGGML_NATIVE=OFF', '-DGGML_CPU=ON', '-DGGML_BACKEND_DL=OFF', '-DBUILD_SHARED_LIBS=ON',
    '-DCMAKE_CUDA_ARCHITECTURES=75',
    "-DCMAKE_CUDA_COMPILER=$($env:CUDA_PATH -replace '\\', '/')/bin/nvcc.exe",
    '-DLLAMA_BUILD_BORINGSSL=OFF', '-DLLAMA_OPENSSL=OFF', '-DLLAMA_BUILD_UI=OFF', '-DLLAMA_USE_PREBUILT_UI=OFF',
    '-DLLAMA_BUILD_TESTS=ON', '-DLLAMA_BUILD_EXAMPLES=OFF', '-DLLAMA_BUILD_SERVER=OFF'
)
($options -join ' ') | Out-File -FilePath (Join-Path $logs 'cmake-options.txt') -Encoding utf8
Invoke-Native (Join-Path $logs 'configure.log') { cmake -S $source -B $build @options }
$archs = Select-String -LiteralPath (Join-Path $logs 'configure.log') -Pattern 'Using CMAKE_CUDA_ARCHITECTURES=(\S*)'
if (-not $archs -or $archs.Matches[0].Groups[1].Value -ne '75') {
    throw "the configuration did not take CMAKE_CUDA_ARCHITECTURES=75: $($archs.Line)"
}

$clock = [Diagnostics.Stopwatch]::StartNew()
$targets = @('test-backend-ops', 'test-tas-decode')
Invoke-Native (Join-Path $logs 'build.log') {
    cmake --build $build --config Release -j $env:NUMBER_OF_PROCESSORS --target @targets '--' -k 0
}
'built in {0:N1} min' -f $clock.Elapsed.TotalMinutes | Tee-Object -FilePath (Join-Path $logs 'build.log') -Append

foreach ($product in 'bin\Release\test-backend-ops.exe', 'bin\Release\test-tas-decode.exe', 'bin\Release\ggml-cuda.dll') {
    $built = Join-Path $build $product
    if (-not (Test-Path -LiteralPath $built)) { throw "no $built" }
}
exit 0

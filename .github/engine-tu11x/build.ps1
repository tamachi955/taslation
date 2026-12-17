# TASlation's build of llama.cpp's CUDA backend, ggml-cuda.dll, for Turing GPUs without tensor cores
# (.github/workflows/engine-tu11x.yml): llama.cpp's source at the commit engine-pin.json's release was made from
# (fetched by its id; the commit and its tree checked against the pins), tu11x.patch applied, and ggml-cuda built as
# upstream's release workflow builds it for its Windows x64 CUDA 13.5 package (release.yml at that commit: Visual
# Studio 2022, Ninja Multi-Config, GGML_BACKEND_DL=ON, GGML_NATIVE=OFF, GGML_CPU=OFF, GGML_CUDA=ON, the target
# ggml-cuda alone) with two differences: CMAKE_CUDA_ARCHITECTURES=75 (machine code for compute capability 7.5, and its
# PTX, which the driver compiles for a later GPU), and /Brepro for the compiler and the linker (no time stamp in the
# DLL: two builds of the same inputs can give the same bytes). The folder is the same in every build (-Work, C:\tu11x
# by default): the source's paths the DLL holds in its assertions' messages are then the same too.
# Output in -Work: llama.cpp (the source), build (the DLL: build\bin\Release\ggml-cuda.dll), logs (source.log,
# patch.log, tools.log, configure.log, build.log, cmake-options.txt, tools.txt). check.ps1 looks at the DLL after it.
param(
    [Parameter(Mandatory = $true)][string] $Commit,
    [Parameter(Mandatory = $true)][string] $Tree,
    [string] $Work = 'C:\tu11x'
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
Invoke-Native $git { git -C $source remote add origin https://github.com/ggml-org/llama.cpp }
Invoke-Native $git { git -C $source fetch --quiet --depth 1 origin $Commit }
Invoke-Native $git { git -C $source checkout --quiet --detach FETCH_HEAD }
$head = (git -C $source rev-parse 'HEAD').Trim()
$headTree = (git -C $source rev-parse 'HEAD^{tree}').Trim()
if ($head -ne $Commit -or $headTree -ne $Tree) {
    throw "llama.cpp at $head (tree $headTree), pinned $Commit (tree $Tree)"
}
"llama.cpp $head, tree $headTree, as pinned" | Tee-Object -FilePath $git -Append

# --- the patch (LF as upstream's files: .gitattributes keeps it so in every checkout)
$patch = Join-Path $PSScriptRoot 'tu11x.patch'
if ([IO.File]::ReadAllText($patch).Contains("`r")) {
    throw "tu11x.patch holds a carriage return: it would not apply to upstream's files"
}
Invoke-Native (Join-Path $logs 'patch.log') { git -C $source apply --verbose $patch }

# --- the compiler: Visual Studio 2022's x64 developer environment in this session, as upstream's vcvarsall x64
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
Invoke-Native $tools { cmake --version }
Invoke-Native $tools { ninja --version }
Invoke-Native $tools { nvcc --version }
$toolLines = @(
    "Visual Studio: $(& $vswhere -path $vs -property catalog_productDisplayVersion) ($vs)",
    "MSVC toolset: $env:VCToolsVersion",
    "Windows SDK: $env:WindowsSDKVersion".TrimEnd('\'),
    "CMake: $(((cmake --version) | Select-Object -First 1) -replace '^cmake version ', '')",
    "Ninja: $(ninja --version)",
    "nvcc: $(((nvcc --version) | Select-String -Pattern 'release' | Select-Object -First 1).Line.Trim())"
)
$toolLines | Set-Content -LiteralPath (Join-Path $logs 'tools.txt') -Encoding utf8
$toolLines

# --- configure and build. The flags go in through the variables CMake starts each language's flags from (beside its
# own defaults, as -DCMAKE_CXX_FLAGS would replace them): /Brepro for cl, for nvcc's host compiler and for link.
$env:CFLAGS = '/Brepro'
$env:CXXFLAGS = '/Brepro'
$env:CUDAFLAGS = '-Xcompiler=/Brepro'
$env:LDFLAGS = '/Brepro'
$options = @(
    '-G', 'Ninja Multi-Config',
    '-DGGML_BACKEND_DL=ON', '-DGGML_NATIVE=OFF', '-DGGML_CPU=OFF', '-DGGML_CUDA=ON',
    '-DCMAKE_CUDA_ARCHITECTURES=75',
    "-DCMAKE_CUDA_COMPILER=$($env:CUDA_PATH -replace '\\', '/')/bin/nvcc.exe",
    # (nothing of these is in ggml-cuda.dll; off, the configuration fetches nothing: no BoringSSL, no web UI)
    '-DLLAMA_BUILD_BORINGSSL=OFF', '-DLLAMA_OPENSSL=OFF', '-DLLAMA_BUILD_UI=OFF', '-DLLAMA_USE_PREBUILT_UI=OFF',
    '-DLLAMA_BUILD_TESTS=OFF', '-DLLAMA_BUILD_EXAMPLES=OFF'
)
(@($options) + @('CFLAGS=/Brepro', 'CXXFLAGS=/Brepro', 'CUDAFLAGS=-Xcompiler=/Brepro', 'LDFLAGS=/Brepro') -join ' ') |
    Out-File -FilePath (Join-Path $logs 'cmake-options.txt') -Encoding utf8
Invoke-Native (Join-Path $logs 'configure.log') { cmake -S $source -B $build @options }
$archs = Select-String -LiteralPath (Join-Path $logs 'configure.log') -Pattern 'Using CMAKE_CUDA_ARCHITECTURES=(\S*)'
if (-not $archs -or $archs.Matches[0].Groups[1].Value -ne '75') {
    throw "the configuration did not take CMAKE_CUDA_ARCHITECTURES=75: $($archs.Line)"
}

$clock = [Diagnostics.Stopwatch]::StartNew()
Invoke-Native (Join-Path $logs 'build.log') {
    cmake --build $build --config Release -j $env:NUMBER_OF_PROCESSORS --target ggml-cuda '--' -k 0
}
'built in {0:N1} min' -f $clock.Elapsed.TotalMinutes | Tee-Object -FilePath (Join-Path $logs 'build.log') -Append

exit 0

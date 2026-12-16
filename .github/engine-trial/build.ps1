# One leg of the trial build (.github/workflows/engine-trial.yml): llama.cpp's source at a pinned commit (fetched by
# its id; the commit and its tree checked against the pins), the leg's patches from this folder applied in order, and
# a build of what the measurements on the developer's computer need: ggml-cuda (CUDA 13.5, compute capability 7.5
# only, as PTX that the driver compiles, as in the release, whose list of architectures holds 75-virtual and nothing
# else this GPU can run), ggml-cpu (AVX2, for test-backend-ops' reference), llama-server, llama-bench,
# test-backend-ops and test-export-graph-ops. Ninja keeps going past an error, so one run shows every compile error.
# Output in -Work: llama.cpp (the source), build, logs (configure.log, build.log, the patches' output).
param(
    [Parameter(Mandatory = $true)][string] $Commit,
    [Parameter(Mandatory = $true)][string] $Tree,
    [Parameter(Mandatory = $true)][string] $BuildNumber,
    [string] $Patches = '',
    [Parameter(Mandatory = $true)][string] $Work
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$source = Join-Path $Work 'llama.cpp'
$build = Join-Path $Work 'build'
$logs = Join-Path $Work 'logs'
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

# --- the patches, in the order named
foreach ($name in ($Patches -split '\s+' | Where-Object { $_ })) {
    $patch = Join-Path $PSScriptRoot $name
    if ([IO.File]::ReadAllText($patch).Contains("`r")) {
        throw "$name holds a carriage return: it would not apply to upstream's files (check out with core.autocrlf false)"
    }
    Invoke-Native (Join-Path $logs 'patches.log') { git -C $source apply --verbose $patch }
}

# --- the compiler: Visual Studio 2022's x64 developer environment in this session
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = (& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath).Trim()
Import-Module (Join-Path $vs 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vs -DevCmdArguments '-arch=x64 -host_arch=x64' -SkipAutomaticLocation | Out-Null
$tools = Join-Path $logs 'tools.log'
if (-not (Get-Command ninja -ErrorAction SilentlyContinue)) {
    Invoke-Native $tools { choco install ninja -y --no-progress }
}
Invoke-Native $tools { where.exe cl cmake ninja nvcc }
Invoke-Native $tools { cmake --version }
Invoke-Native $tools { ninja --version }
Invoke-Native $tools { nvcc --version }

# --- configure and build
$options = @(
    '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release',
    "-DCMAKE_CUDA_COMPILER=$($env:CUDA_PATH -replace '\\', '/')/bin/nvcc.exe",
    '-DGGML_BACKEND_DL=ON', '-DGGML_NATIVE=OFF',
    '-DGGML_CPU=ON', '-DGGML_AVX=ON', '-DGGML_AVX2=ON', '-DGGML_FMA=ON', '-DGGML_F16C=ON', '-DGGML_BMI2=ON',
    '-DGGML_CUDA=ON', '-DCMAKE_CUDA_ARCHITECTURES=75-virtual',
    '-DLLAMA_BUILD_TESTS=ON', '-DLLAMA_BUILD_EXAMPLES=OFF',
    '-DLLAMA_BUILD_UI=OFF', '-DLLAMA_USE_PREBUILT_UI=OFF', '-DLLAMA_OPENSSL=OFF',
    "-DLLAMA_BUILD_NUMBER=$BuildNumber", "-DLLAMA_BUILD_COMMIT=$($Commit.Substring(0, 8))"
)
($options -join ' ') | Out-File -FilePath (Join-Path $logs 'cmake-options.txt') -Encoding utf8
Invoke-Native (Join-Path $logs 'configure.log') { cmake -S $source -B $build @options }

$targets = @('ggml-cuda', 'ggml-cpu', 'llama-server', 'llama-bench', 'test-backend-ops', 'test-export-graph-ops')
$clock = [Diagnostics.Stopwatch]::StartNew()
Invoke-Native (Join-Path $logs 'build.log') {
    cmake --build $build --config Release -j $env:NUMBER_OF_PROCESSORS --target @targets '--' -k 0
}
'built in {0:N1} min' -f $clock.Elapsed.TotalMinutes | Tee-Object -FilePath (Join-Path $logs 'build.log') -Append
exit 0

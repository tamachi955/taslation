# The trial build of llama.cpp's Vulkan backend, ggml-vulkan.dll, with vulkan-small-n.patch
# (.github/workflows/engine-vulkan.yml): llama.cpp's source at the commit of the release engine-pin.json pins (fetched
# by its id; the commit and its tree checked), the patch checked with `git apply --check` and applied, and ggml-vulkan
# built as upstream's release.yml at that commit builds its win-vulkan-x64 package: CMake's default generator (Visual
# Studio), -DGGML_VULKAN=ON -DGGML_NATIVE=OFF -DGGML_CPU=OFF -DGGML_BACKEND_DL=ON, the target ggml-vulkan alone, with
# the Vulkan SDK install-vulkan-sdk.ps1 put in place (its headers and loader: the shaders are no longer compiled by
# the SDK's glslc but at run time by the Shaderc built into ggml-vulkan.dll, whose sources the configuration fetches
# as ggml/src/ggml-vulkan/cmake/shaderc/sources.json pins them, by URL and SHA-256). The options that only switch off
# parts nothing of ggml-vulkan.dll holds (BoringSSL, the web UI, tests, examples) are off, so the configuration
# fetches nothing else.
# Output in -Work: llama.cpp (the source), build (build\bin\Release\ggml-vulkan.dll), logs (source.log, patch.log,
# configure.log, build.log, cmake-options.txt, tools.txt).
#
# With -TestBackendOps (the windows-tests job): the same patched tree with test-cases.patch applied too, built as
# shared libraries with the CPU backend linked in (-DGGML_BACKEND_DL=OFF, the CPU backend's generic x64 build), the
# targets test-backend-ops and test-tas-decode: build\bin\Release\test-backend-ops.exe and test-tas-decode.exe with
# the DLLs they were linked with. That ggml-vulkan.dll is not the one of the trial's package (it is linked to that
# ggml.dll) and goes nowhere else.
param(
    [Parameter(Mandatory = $true)][string] $Commit,
    [Parameter(Mandatory = $true)][string] $Tree,
    [string] $Work = 'C:\vk',
    [switch] $TestBackendOps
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

# --- the patch: LF as upstream's files, checked before it is applied
$patch = Join-Path $PSScriptRoot 'vulkan-small-n.patch'
if ([IO.File]::ReadAllText($patch).Contains("`r")) {
    throw "vulkan-small-n.patch holds a carriage return: it would not apply to upstream's files"
}
$patchLog = Join-Path $logs 'patch.log'
Invoke-Native $patchLog { git -C $source apply --check --verbose $patch }
Invoke-Native $patchLog { git -C $source apply --verbose $patch }
if ($TestBackendOps) {
    $cases = Join-Path $PSScriptRoot 'test-cases.patch'
    if ([IO.File]::ReadAllText($cases).Contains("`r")) {
        throw "test-cases.patch holds a carriage return: it would not apply to upstream's files"
    }
    Invoke-Native $patchLog { git -C $source apply --check --verbose $cases }
    Invoke-Native $patchLog { git -C $source apply --verbose $cases }
}
Invoke-Native $patchLog { git -C $source diff --stat }

# --- the tools
$tools = Join-Path $logs 'tools.log'
Invoke-Native $tools { where.exe cmake }
Invoke-Native $tools { cmake --version }
$shadercPins = Join-Path $source 'ggml\src\ggml-vulkan\cmake\shaderc\sources.json'
if (-not (Test-Path -LiteralPath $shadercPins)) { throw "no ${shadercPins}: llama.cpp at this commit does not build its own Shaderc" }

$options = @(
    '-DGGML_VULKAN=ON', '-DGGML_NATIVE=OFF', '-DGGML_CPU=OFF', '-DGGML_BACKEND_DL=ON',
    '-DLLAMA_BUILD_BORINGSSL=OFF', '-DLLAMA_OPENSSL=OFF', '-DLLAMA_BUILD_UI=OFF', '-DLLAMA_USE_PREBUILT_UI=OFF',
    '-DLLAMA_BUILD_TESTS=OFF', '-DLLAMA_BUILD_EXAMPLES=OFF'
)
$targets = @('ggml-vulkan')
$products = @('bin\Release\ggml-vulkan.dll')
if ($TestBackendOps) {
    $options = @(
        '-DGGML_VULKAN=ON', '-DGGML_NATIVE=OFF', '-DGGML_CPU=ON', '-DGGML_BACKEND_DL=OFF', '-DBUILD_SHARED_LIBS=ON',
        '-DLLAMA_BUILD_BORINGSSL=OFF', '-DLLAMA_OPENSSL=OFF', '-DLLAMA_BUILD_UI=OFF', '-DLLAMA_USE_PREBUILT_UI=OFF',
        '-DLLAMA_BUILD_TESTS=ON', '-DLLAMA_BUILD_EXAMPLES=OFF', '-DLLAMA_BUILD_SERVER=OFF'
    )
    $targets = @('test-backend-ops', 'test-tas-decode')
    $products = @('bin\Release\test-backend-ops.exe', 'bin\Release\test-tas-decode.exe')
}
($options -join ' ') | Out-File -FilePath (Join-Path $logs 'cmake-options.txt') -Encoding utf8
Invoke-Native (Join-Path $logs 'configure.log') { cmake -S $source -B $build @options }

$clock = [Diagnostics.Stopwatch]::StartNew()
Invoke-Native (Join-Path $logs 'build.log') {
    cmake --build $build --config Release --target @targets -j $env:NUMBER_OF_PROCESSORS
}
'built in {0:N1} min' -f $clock.Elapsed.TotalMinutes | Tee-Object -FilePath (Join-Path $logs 'build.log') -Append

# --- what built it, for BUILD-INFO.txt
$cache = Get-Content -LiteralPath (Join-Path $build 'CMakeCache.txt')
function Get-CacheValue([string] $Name) {
    $line = $cache | Where-Object { $_ -like "${Name}:*" } | Select-Object -First 1
    if ($line) { return ($line -split '=', 2)[1] } else { return '-' }
}
$compilerInfo = Get-ChildItem -LiteralPath $build -Recurse -Filter 'CMakeCXXCompiler.cmake' | Select-Object -First 1
$compilerVersion = '-'
if ($compilerInfo) {
    $m = Select-String -LiteralPath $compilerInfo.FullName -Pattern 'set\(CMAKE_CXX_COMPILER_VERSION "([^"]+)"\)'
    if ($m) { $compilerVersion = $m.Matches[0].Groups[1].Value }
}
$toolLines = @(
    "Runner image: $env:ImageOS $env:ImageVersion",
    "CMake: $(((cmake --version) | Select-Object -First 1) -replace '^cmake version ', '')",
    "CMake generator: $(Get-CacheValue 'CMAKE_GENERATOR') $(Get-CacheValue 'CMAKE_GENERATOR_INSTANCE')",
    "C++ compiler: $(Get-CacheValue 'CMAKE_CXX_COMPILER') $compilerVersion",
    "Vulkan SDK: $env:VULKAN_SDK",
    "Shaderc: built from the sources ggml/src/ggml-vulkan/cmake/shaderc/sources.json pins (" +
        (((Get-Content -LiteralPath $shadercPins -Raw | ConvertFrom-Json).PSObject.Properties |
            ForEach-Object { "$($_.Name) $(($_.Value.url -split '/')[-1])" }) -join ', ') + ")"
)
$toolLines | Set-Content -LiteralPath (Join-Path $logs 'tools.txt') -Encoding utf8
$toolLines

foreach ($product in $products) {
    $built = Join-Path $build $product
    if (-not (Test-Path -LiteralPath $built)) { throw "no $built" }
}
exit 0

# The Vulkan SDK for the trial build of ggml-vulkan.dll (.github/workflows/engine-vulkan.yml): the installer
# vulkan-sdk.json names, downloaded, checked against its size and SHA-256 before it runs, and installed as upstream's
# release.yml installs it (--accept-licenses --default-answer --confirm-command install); VULKAN_SDK and its bin folder
# go to the job's later steps. Output: the SDK under C:\VulkanSDK\<version>.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$pin = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'vulkan-sdk.json') -Raw | ConvertFrom-Json
$item = $pin.windows
$installer = Join-Path $env:RUNNER_TEMP (Split-Path -Leaf $item.url)
Invoke-WebRequest -Uri $item.url -OutFile $installer -UseBasicParsing
$bytes = (Get-Item -LiteralPath $installer).Length
$sha = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
if ($bytes -ne [int64]$item.bytes -or $sha -ne $item.sha256) {
    throw "$(Split-Path -Leaf $installer): $bytes bytes, SHA-256 $sha; pinned $($item.bytes) bytes, $($item.sha256)"
}
"$(Split-Path -Leaf $installer): $bytes bytes, SHA-256 as pinned"

$process = Start-Process -FilePath $installer -ArgumentList @('--accept-licenses', '--default-answer', '--confirm-command', 'install') -Wait -PassThru
if ($process.ExitCode -ne 0) { throw "the Vulkan SDK installer failed ($($process.ExitCode))" }
$sdk = "C:\VulkanSDK\$($pin.version)"
# (the build takes the SDK's headers and loader; its shaders are compiled by the Shaderc llama.cpp builds itself)
foreach ($part in 'Include\vulkan\vulkan.h', 'Lib\vulkan-1.lib') {
    if (-not (Test-Path -LiteralPath (Join-Path $sdk $part))) { throw "no $part in $sdk" }
}
Add-Content -LiteralPath $env:GITHUB_ENV -Value "VULKAN_SDK=$sdk"
Add-Content -LiteralPath $env:GITHUB_PATH -Value "$sdk\Bin"
"Vulkan SDK $($pin.version) in $sdk"

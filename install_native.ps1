# Generated from tools/intelliforge/bootstrap; PowerShell 5.1+ on Windows x64.
$ErrorActionPreference = 'Stop'
$installerArgs = @($args)
$OutputEncoding = [Text.UTF8Encoding]::new($false)
$apply = $installerArgs -contains '--apply'
if ($apply -and ($installerArgs -contains '--dry-run')) { throw '--apply and --dry-run are exclusive' }
if (($installerArgs -contains '--help') -or ($installerArgs -contains '-h')) {
    Write-Output 'Usage: install_native.ps1 --agent codex|claude|both (--all | --only IDS) [--with-mcp IDS] [--apply]'
    return
}
if (-not $apply) {
    Write-Output 'PREVIEW: Git is required; missing uv/Python 3.12/Node.js 24/selected host CLIs are prepared in the user directory.'
    Write-Output 'Then: prepare selected kits, register through official host CLIs, diagnose. No OS packages, login or OAuth.'
    Write-Output 'Use --all or --only and --apply to install. No downloads or settings changed.'
    return
}
if (($installerArgs -contains '--all') -eq ($installerArgs -contains '--only')) { throw 'Choose exactly one of --all or --only' }
$flags = @('--all','--apply','--dry-run','--json','--no-modify-path')
$values = @('--state-dir','--marketplace-ref','--agent','--only','--with-mcp','--memory-project','--memory-dir')
for ($index=0; $index -lt $installerArgs.Count; $index++) {
    $option = $installerArgs[$index]
    if ($option -in $flags) { continue }
    if ($option -notin $values -or $index+1 -ge $installerArgs.Count -or $installerArgs[$index+1] -like '--*') { throw 'Invalid bootstrap option; use --help' }
    $index++
    if ($option -eq '--agent' -and $installerArgs[$index] -notin @('codex','claude','both')) { throw 'Unknown agent' }
    if ($option -eq '--only') {
        foreach ($id in ($installerArgs[$index] -split ',')) {
            if ($id -notin @('workgraph','ux-stack','repository-director','design-research','ecc','office','kotonoha')) { throw 'Unknown/non-Plugin kit' }
        }
    }
}
$git = Get-Command git -CommandType Application -ErrorAction SilentlyContinue
if (-not $git) { throw 'Git is required: https://git-scm.com/install/windows (no changes made)' }
& $git.Source --version | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Git is unavailable: https://git-scm.com/install/windows' }
if ([Environment]::OSVersion.Version.Build -lt 22000 -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString() -ne 'X64') {
    throw 'Automatic Windows installation requires Windows 11 x64 or a compatible server; no changes made'
}
function Get-NativeSha256([string]$Path) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($Path)
        try { return ([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-','').ToLowerInvariant() }
        finally { $stream.Dispose() }
    } finally { $sha.Dispose() }
}
$state = $env:INTELLIFORGE_STATE_DIR
if (-not $state) { $state = Join-Path $env:LOCALAPPDATA 'AgentIntelliforge' }
$ref = $env:INTELLIFORGE_BOOTSTRAP_REF
for ($index=0; $index -lt $installerArgs.Count; $index++) {
    if ($installerArgs[$index] -in @('--state-dir','--marketplace-ref')) {
        if ($index+1 -ge $installerArgs.Count) { throw 'Missing bootstrap option value' }
        if ($installerArgs[$index] -eq '--state-dir') { $state = $installerArgs[$index+1] }
        else { $ref = $installerArgs[$index+1] }
        $index++
    }
}
if (-not $ref) {
    $ref = ((& $git.Source -c http.lowSpeedLimit=1024 -c http.lowSpeedTime=30 ls-remote --exit-code https://github.com/Mak-GIBA/agent-intelliforge.git HEAD) -split '\s+')[0]
    if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve the distribution commit' }
}
if ($ref -notmatch '^[0-9a-fA-F]{40}$') { throw 'Expected an exact 40-character Git commit SHA' }
$state = [IO.Path]::GetFullPath($state)
$base = Join-Path $state 'bootstrap/seed'
$cursor = $base
while ($cursor) {
    if ((Test-Path -LiteralPath $cursor) -and ((Get-Item -LiteralPath $cursor -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Linked bootstrap destination preserved'
    }
    $cursor = [IO.Path]::GetDirectoryName($cursor)
}
$marker = Join-Path $base '.native-bootstrap-owner'
if (Test-Path -LiteralPath $marker) {
    if ((Get-Item -LiteralPath $marker -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked bootstrap marker preserved' }
    if ((Get-Content -Raw -LiteralPath $marker).Trim() -ne 'agent-intelliforge/native-bootstrap') { throw 'Foreign bootstrap directory preserved' }
} elseif ((Test-Path -LiteralPath $base) -and (Get-ChildItem -LiteralPath $base -Force)) {
    throw 'Unmanaged bootstrap directory preserved'
} else {
    New-Item -ItemType Directory -Force -Path $base | Out-Null
    Set-Content -LiteralPath $marker -Value 'agent-intelliforge/native-bootstrap' -Encoding UTF8
}
$keys = @('PATH','UV_PYTHON_INSTALL_DIR','UV_PYTHON_BIN_DIR','UV_CACHE_DIR','UV_TOOL_DIR','UV_TOOL_BIN_DIR','UV_NO_MODIFY_PATH','UV_PYTHON_PREFERENCE','PYTHONUTF8','PYTHONDONTWRITEBYTECODE','INTELLIFORGE_STATE_DIR')
$previous = @{}
foreach ($key in $keys) { $previous[$key] = [Environment]::GetEnvironmentVariable($key,'Process') }
try {
    $uv = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue
    if ($uv) { $uvbin = $uv.Source }
    else {
        $uvbin = Join-Path $base 'uv.exe'
        $hashPath = Join-Path $base 'uv.sha256'
        if ((Test-Path -LiteralPath $hashPath) -and ((Get-Item -LiteralPath $hashPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Linked prepared uv hash preserved' }
        if (Test-Path -LiteralPath $uvbin) {
            if ((Get-Item -LiteralPath $uvbin).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked prepared uv preserved' }
            if ((Get-NativeSha256 $uvbin) -ne (Get-Content -Raw -LiteralPath $hashPath).Trim()) { throw 'Edited prepared uv preserved' }
        } else {
            $stage = Join-Path $base ([Guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory -Path $stage | Out-Null
            try {
                $archive = Join-Path $stage 'uv.zip'
                Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/astral-sh/uv/releases/download/0.13.1/uv-x86_64-pc-windows-msvc.zip' -OutFile $archive -TimeoutSec 180
                if ((Get-NativeSha256 $archive) -ne '3b2661a463a5baea7f5076ea2b25ab71d77f36a6c0d809e5350651792f80a672') { throw 'uv SHA-256 mismatch' }
                # .NET also works in Windows PowerShell launched from pwsh,
                # whose inherited PSModulePath can hide script-based cmdlets.
                $null = [Reflection.Assembly]::LoadWithPartialName('System.IO.Compression.FileSystem')
                [IO.Compression.ZipFile]::ExtractToDirectory($archive,(Join-Path $stage 'files'))
                $binary = Get-ChildItem (Join-Path $stage 'files') -Recurse -Filter uv.exe | Select-Object -First 1
                if (-not $binary) { throw 'uv executable missing' }
                Copy-Item -LiteralPath $binary.FullName -Destination $uvbin
                Set-Content -LiteralPath $hashPath -Value (Get-NativeSha256 $uvbin) -Encoding ASCII
            } finally { Remove-Item -Recurse -Force -LiteralPath $stage }
        }
    }
    $env:PATH = (Split-Path -Parent $uvbin) + [IO.Path]::PathSeparator + $env:PATH
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $base 'python'
    $env:UV_PYTHON_BIN_DIR = Join-Path $base 'python-bin'
    $env:UV_CACHE_DIR = Join-Path $base 'uv-cache'
    $env:UV_TOOL_DIR = Join-Path $base 'tools'
    $env:UV_TOOL_BIN_DIR = Join-Path $base 'cli-bin'
    $env:UV_NO_MODIFY_PATH = '1'
    $env:UV_PYTHON_PREFERENCE = 'only-managed'
    $env:PYTHONUTF8 = '1'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    & $uvbin python install 3.12
    if ($LASTEXITCODE -ne 0) { throw 'Python provisioning failed' }
    $python = (& $uvbin python find 3.12).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Python lookup failed' }
    & $uvbin tool install --python $python --reinstall "git+https://github.com/Mak-GIBA/agent-intelliforge.git@$ref"
    if ($LASTEXITCODE -ne 0) { throw 'CLI installation failed' }
    $env:INTELLIFORGE_STATE_DIR = $state
    & (Join-Path $env:UV_TOOL_BIN_DIR 'intelliforge.exe') install --host-managed @installerArgs --marketplace-ref $ref --state-dir $state
    if ($LASTEXITCODE -ne 0) { throw "Installation incomplete (exit $LASTEXITCODE); inspect the reported stages and retry" }
} finally {
    foreach ($key in $keys) { [Environment]::SetEnvironmentVariable($key,$previous[$key],'Process') }
}

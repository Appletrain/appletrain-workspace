[CmdletBinding()]
param(
    [string[]]$GradleArgs = @()
)

$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) { $pyCmd = Get-Command python3 }
$plan = & $pyCmd.Source (Join-Path $RootDir 'scripts/build_order.py') (Join-Path $RootDir 'workspace.manifest.json')
if ($LASTEXITCODE -ne 0) { throw "Invalid workspace build order" }
$DistDir = Join-Path $RootDir 'dist'
if (-not (Test-Path -LiteralPath $DistDir)) { New-Item -ItemType Directory -Path $DistDir | Out-Null }

foreach ($row in $plan) {
    $modId, $modDir, $layer, $hasMaven = $row -split '\|'
    $modPath = Join-Path $RootDir $modDir
    if ($hasMaven -eq '1') {
        Write-Host "=== [L$layer] Building & publishing $modId ($modDir) ==="
        $gradleTasks = @('build', 'publishToMavenLocal')
    } else {
        Write-Host "=== [L$layer] Building $modId ($modDir) (L4 leaf, no maven-publish) ==="
        $gradleTasks = @('build')
    }
    Push-Location $modPath
    try {
        & .\gradlew.bat @gradleTasks --no-daemon @GradleArgs
        if ($LASTEXITCODE -ne 0) {
            throw "Build failed for $modId with exit code $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
    if ($hasMaven -eq '1' -and [int]$layer -le 3) {
        & $pyCmd.Source (Join-Path $RootDir 'scripts/purge_loom_cache.py') --workspace $RootDir --published $modId
        if ($LASTEXITCODE -ne 0) { throw "Loom cache cleanup failed for $modId" }
    }
}

Write-Host "=== Built release JARs in $DistDir ==="
Get-ChildItem -LiteralPath $DistDir -Filter '*.jar' | Select-Object Name, Length, LastWriteTime

$VerifyScript = Join-Path $RootDir 'scripts\verify-dist.py'
if (Test-Path -LiteralPath $VerifyScript) {
    Write-Host "=== Verifying workspace.manifest.json <-> dist/ release JARs ==="
    & $pyCmd.Source $VerifyScript
    if ($LASTEXITCODE -ne 0) { throw "dist verification failed with exit code $LASTEXITCODE" }
}

[CmdletBinding()]
param(
    [string[]]$GradleArgs = @()
)

$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Manifest = Get-Content -LiteralPath (Join-Path $RootDir 'workspace.manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$DistDir = Join-Path $RootDir 'dist'
if (-not (Test-Path -LiteralPath $DistDir)) { New-Item -ItemType Directory -Path $DistDir | Out-Null }

$activeMods = $Manifest.mods | Where-Object { $_.status -eq 'active' -and $_.build -ne $false } | Sort-Object layer, id
foreach ($mod in $activeMods) {
    $modPath = Join-Path $RootDir ($mod.dir -replace '/', '\')
    $hasMaven = [bool]$mod.PSObject.Properties['maven'] -and -not [string]::IsNullOrWhiteSpace($mod.maven)
    if ($hasMaven) {
        Write-Host "=== [L$($mod.layer)] Building & publishing $($mod.id) ($($mod.dir)) ==="
        $gradleTasks = @('build', 'publishToMavenLocal')
    } else {
        Write-Host "=== [L$($mod.layer)] Building $($mod.id) ($($mod.dir)) (L4 leaf, no maven-publish) ==="
        $gradleTasks = @('build')
    }
    Push-Location $modPath
    try {
        & .\gradlew.bat @gradleTasks --no-daemon @GradleArgs
        if ($LASTEXITCODE -ne 0) {
            throw "Build failed for $($mod.id) with exit code $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
}

Write-Host "=== Built release JARs in $DistDir ==="
Get-ChildItem -LiteralPath $DistDir -Filter '*.jar' | Select-Object Name, Length, LastWriteTime

$VerifyScript = Join-Path $RootDir 'scripts\verify-dist.py'
if (Test-Path -LiteralPath $VerifyScript) {
    Write-Host "=== Verifying workspace.manifest.json <-> dist/ release JARs ==="
    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pyCmd) { $pyCmd = Get-Command python3 -ErrorAction SilentlyContinue }
    if ($pyCmd) {
        & $pyCmd.Source $VerifyScript
        if ($LASTEXITCODE -ne 0) {
            throw "dist verification failed with exit code $LASTEXITCODE"
        }
    } else {
        Write-Warning "Python not found on PATH; skipping scripts/verify-dist.py."
    }
}

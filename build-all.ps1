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
    Write-Host "=== [L$($mod.layer)] Building & publishing $($mod.id) ($($mod.dir)) ==="
    Push-Location $modPath
    try {
        & .\gradlew.bat build publishToMavenLocal --no-daemon @GradleArgs
        if ($LASTEXITCODE -ne 0) {
            throw "Build failed for $($mod.id) with exit code $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
}

Write-Host "=== Built release JARs in $DistDir ==="
Get-ChildItem -LiteralPath $DistDir -Filter '*.jar' | Select-Object Name, Length, LastWriteTime

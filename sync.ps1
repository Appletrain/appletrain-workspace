[CmdletBinding()]
param(
    [switch]$ConfigureMaven,
    [switch]$UseSsh,
    [switch]$SkipVendor,
    [switch]$Build
)

$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ManifestPath = Join-Path $RootDir 'workspace.manifest.json'

function Invoke-GitCapture {
    param([string[]]$GitArgs)
    $prevEap = $ErrorActionPreference
    $PSNativeCommandUseErrorActionPreference = $false
    try {
        $ErrorActionPreference = 'Continue'
        $output = @(& git @GitArgs 2>$null)
        return [pscustomobject]@{
            ExitCode = [int]$LASTEXITCODE
            Output   = ($output -join "`n").Trim()
        }
    } catch {
        return [pscustomobject]@{
            ExitCode = 1
            Output   = ''
        }
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

function Invoke-Git {
    param([string[]]$GitArgs)
    $prevEap = $ErrorActionPreference
    $PSNativeCommandUseErrorActionPreference = $false
    try {
        $ErrorActionPreference = 'Continue'
        & git @GitArgs | Out-Host
        return [int]$LASTEXITCODE
    } catch {
        return 1
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

if (Test-Path -LiteralPath (Join-Path $RootDir '.git')) {
    $wsOrigin = Invoke-GitCapture @('-C', $RootDir, 'remote', 'get-url', 'origin')
    if ($wsOrigin.ExitCode -eq 0 -and $wsOrigin.Output) {
        $wsDirty = Invoke-GitCapture @('-C', $RootDir, 'status', '--porcelain')
        if ($wsDirty.ExitCode -eq 0 -and -not $wsDirty.Output) {
            Write-Host '[workspace] pulling latest appletrain-workspace...'
            $wsPullRc = Invoke-Git @('-C', $RootDir, 'pull', '--ff-only')
            if ($wsPullRc -ne 0) {
                Write-Host '[workspace] warning: pull skipped or offline'
            }
        } else {
            Write-Host '[workspace] local edits present; skipping workspace pull'
        }
    }
}

# Load manifest after pulling L0 so newly added mod repositories are synced in the same run.
$Manifest = Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json

if ($ConfigureMaven) {
    $gh = Get-Command gh -ErrorAction SilentlyContinue
    if ($gh) {
        $ghUser = $null
        $ghToken = $null
        $prevEap = $ErrorActionPreference
        $hadNativeEap = Test-Path Variable:PSNativeCommandUseErrorActionPreference
        $prevNativeEap = if ($hadNativeEap) { $PSNativeCommandUseErrorActionPreference } else { $null }
        try {
            $ErrorActionPreference = 'Continue'
            $PSNativeCommandUseErrorActionPreference = $false
            $ghUser = (& gh api user --jq .login 2>$null)
            $ghToken = (& gh auth token 2>$null)
        } catch {
            $ghUser = $null
            $ghToken = $null
        } finally {
            $ErrorActionPreference = $prevEap
            if ($hadNativeEap) {
                $PSNativeCommandUseErrorActionPreference = $prevNativeEap
            }
        }
        if ($ghUser -and $ghToken) {
            $gradleDir = Join-Path $HOME '.gradle'
            $gradleProps = Join-Path $gradleDir 'gradle.properties'
            if (-not (Test-Path -LiteralPath $gradleDir)) { New-Item -ItemType Directory -Path $gradleDir | Out-Null }
            $existing = if (Test-Path -LiteralPath $gradleProps) {
                Get-Content -LiteralPath $gradleProps -Encoding UTF8 | Where-Object {
                    $_ -notmatch '^gpr\.user=' -and $_ -notmatch '^gpr\.key='
                }
            } else { @() }
            $updated = @($existing) + @("gpr.user=$ghUser", "gpr.key=$ghToken")
            Set-Content -LiteralPath $gradleProps -Value $updated -Encoding UTF8
            Write-Host "[maven] configured gpr.user=$ghUser in $gradleProps"
        }
    } else {
        Write-Host '[maven] gh CLI not found; set gpr.user and gpr.key in ~/.gradle/gradle.properties manually'
    }
}

if (-not $SkipVendor) {
    $sharedDir = Join-Path $RootDir 'shared-libs'
    if (-not (Test-Path -LiteralPath $sharedDir)) { New-Item -ItemType Directory -Path $sharedDir | Out-Null }
    $existingJars = Get-ChildItem -LiteralPath $sharedDir -Filter '*.jar' | Where-Object {
        $_.Name -notlike 'geckolib-*.jar' -and $_.Name -notlike 'simplebedrockmodel-*.jar' -and $_.Name -notlike 'mae-*.jar'
    }
    if (-not $existingJars) {
        $vendorRepo = $Manifest.vendor_release_repo
        $vendorTag = $Manifest.vendor_release_tag
        $vendorOk = $false

        if (Get-Command gh -ErrorAction SilentlyContinue) {
            $ghAuthed = $false
            $prevEap = $ErrorActionPreference
            try {
                $ErrorActionPreference = 'Continue'
                & gh auth status 2>$null | Out-Null
                $ghAuthed = ($LASTEXITCODE -eq 0)
            } catch {
                $ghAuthed = $false
            } finally {
                $ErrorActionPreference = $prevEap
            }
            if ($ghAuthed) {
                Write-Host "[vendor] downloading from $vendorRepo ($vendorTag) via gh..."
                $prevEap = $ErrorActionPreference
                try {
                    $ErrorActionPreference = 'Continue'
                    & gh release download $vendorTag -R $vendorRepo -D $sharedDir --clobber
                    $vendorOk = ($LASTEXITCODE -eq 0)
                } catch {
                    $vendorOk = $false
                } finally {
                    $ErrorActionPreference = $prevEap
                }
                if (-not $vendorOk) {
                    Write-Host '[vendor] gh download failed; falling back to direct HTTPS download...'
                }
            }
        }

        if (-not $vendorOk) {
            Write-Host "[vendor] downloading from $vendorRepo ($vendorTag) via GitHub Releases API..."
            $oldProgress = $ProgressPreference
            try {
                try {
                    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
                } catch {}
                $ProgressPreference = 'SilentlyContinue'
                $apiUrl = "https://api.github.com/repos/$vendorRepo/releases/tags/$vendorTag"
                $release = Invoke-RestMethod -Uri $apiUrl -Headers @{ 'User-Agent' = 'appletrain-sync' }
                $assets = @($release.assets | Where-Object { $_.name -like '*.jar' })
                if ($assets.Count -eq 0) {
                    throw "No .jar assets found in release $vendorRepo@$vendorTag"
                }
                foreach ($asset in $assets) {
                    $destPath = Join-Path $sharedDir $asset.name
                    $partPath = "$destPath.part"
                    $sizeMb = [math]::Round($asset.size / 1MB, 1)
                    Write-Host "[vendor] downloading $($asset.name) ($sizeMb MB)..."
                    try {
                        Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $partPath -Headers @{ 'User-Agent' = 'appletrain-sync' } -UseBasicParsing
                        Move-Item -LiteralPath $partPath -Destination $destPath -Force
                    } catch {
                        if (Test-Path -LiteralPath $partPath) { Remove-Item -LiteralPath $partPath -Force }
                        throw
                    }
                }
                Write-Host "[vendor] downloaded $($assets.Count) vendor JARs into $sharedDir"
            } catch {
                Write-Host "[vendor] warning: automatic download failed ($($_.Exception.Message)); download JARs manually from https://github.com/$vendorRepo/releases/tag/$vendorTag into shared-libs/"
            } finally {
                $ProgressPreference = $oldProgress
            }
        }
    }
    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pyCmd) { $pyCmd = Get-Command python3 }
    & $pyCmd.Source (Join-Path $RootDir 'scripts/sync_geckolib.py') $sharedDir
    if ($LASTEXITCODE -ne 0) { throw "Unable to verify shared GeckoLib" }
    & $pyCmd.Source (Join-Path $RootDir 'scripts/sync_pifu_vendor.py') $sharedDir
    if ($LASTEXITCODE -ne 0) { throw "Unable to verify shared Pifu vendor dependencies" }
}

$clonedMods = [System.Collections.Generic.List[string]]::new()
$syncedMods = [System.Collections.Generic.List[string]]::new()
$skippedMods = [System.Collections.Generic.List[string]]::new()
$failedMods = [System.Collections.Generic.List[string]]::new()

foreach ($entry in $Manifest.mods) {
    $modDir = Join-Path $RootDir ($entry.dir -replace '/', '\')
    $repo = $entry.repo
    $branch = if ($entry.branch) { $entry.branch } else { 'main' }
    $url = if ($UseSsh) { "git@github.com:$repo.git" } else { "https://github.com/$repo.git" }

    if ($entry.status -eq 'placeholder') {
        if (Test-Path -LiteralPath (Join-Path $modDir '.git')) {
            Write-Host "[PLACEHOLDER-WITH-GIT] $($entry.dir) ($repo)"
            continue
        }
        if (-not (Test-Path -LiteralPath $modDir)) { New-Item -ItemType Directory -Path $modDir -Force | Out-Null }
        $deps = if ($entry.depends_on -and $entry.depends_on.Count -gt 0) { $entry.depends_on -join ', ' } else { 'none' }
        $phPath = Join-Path $modDir 'PLACEHOLDER.md'
        $phText = @(
            "# $($entry.id) (Placeholder)"
            ""
            "- **Target Repo**: ``$repo`` (branch ``$branch``)"
            "- **Layer**: L$($entry.layer)"
            "- **Mod ID**: ``$($entry.mod_id)`` (``$($entry.version)``)"
            "- **Depends On**: $deps"
            "- **Status**: Pending GitHub repository creation and clean snapshot import."
            "- **Notes**: $($entry.notes)"
        ) -join "`n"
        Set-Content -LiteralPath $phPath -Value $phText -Encoding UTF8
        Write-Host "[PLACEHOLDER] $($entry.dir) -> $repo"
        continue
    }

    if (-not (Test-Path -LiteralPath (Join-Path $modDir '.git'))) {
        $phPath = Join-Path $modDir 'PLACEHOLDER.md'
        if (Test-Path -LiteralPath $phPath) { Remove-Item -LiteralPath $phPath -Force }
        if ((Test-Path -LiteralPath $modDir) -and (Get-ChildItem -LiteralPath $modDir -Force | Select-Object -First 1)) {
            Write-Host "[SKIP-NONEMPTY] $($entry.dir) exists without .git"
            $skippedMods.Add("$($entry.dir) (non-empty without .git)")
            continue
        }
        $modParent = Split-Path -Parent $modDir
        if (-not (Test-Path -LiteralPath $modParent)) { New-Item -ItemType Directory -Path $modParent -Force | Out-Null }
        Write-Host "[CLONE] $repo -> $($entry.dir) (branch $branch)"
        $cloneRc = Invoke-Git @('clone', '--branch', $branch, $url, $modDir)
        if ($cloneRc -ne 0) {
            Write-Host "[ERROR] failed to clone $repo ($url, branch $branch)"
            $failedMods.Add("$($entry.dir) ($repo): clone failed")
        } else {
            $clonedMods.Add($entry.dir)
        }
        continue
    }

    $originRes = Invoke-GitCapture @('-C', $modDir, 'remote', 'get-url', 'origin')
    if ($originRes.ExitCode -ne 0 -or -not $originRes.Output) {
        Write-Host "[LOCAL-ONLY] $($entry.dir) (no origin remote configured yet -> target $repo)"
        $skippedMods.Add("$($entry.dir) (no origin)")
        continue
    }

    $dirtyRes = Invoke-GitCapture @('-C', $modDir, 'status', '--porcelain')
    if ($dirtyRes.ExitCode -ne 0) {
        Write-Host "[ERROR] failed to inspect git status for $($entry.dir)"
        $failedMods.Add("$($entry.dir) ($repo): git status failed")
        continue
    }
    if ($dirtyRes.Output) {
        Write-Host "[DIRTY-SKIP] $($entry.dir) has uncommitted changes; skipping pull"
        $skippedMods.Add("$($entry.dir) (dirty)")
        continue
    }

    Write-Host "[SYNC] $($entry.dir) ($branch)"
    $fetchRc = Invoke-Git @('-C', $modDir, 'fetch', 'origin', $branch)
    if ($fetchRc -ne 0) {
        Write-Host "[ERROR] failed to fetch $($entry.dir) ($branch)"
        $failedMods.Add("$($entry.dir) ($repo): fetch failed")
        continue
    }
    $checkoutRc = Invoke-Git @('-C', $modDir, 'checkout', $branch)
    if ($checkoutRc -ne 0) {
        Write-Host "[ERROR] failed to checkout $branch in $($entry.dir)"
        $failedMods.Add("$($entry.dir) ($repo): checkout failed")
        continue
    }
    $pullRc = Invoke-Git @('-C', $modDir, 'pull', '--ff-only', 'origin', $branch)
    if ($pullRc -ne 0) {
        Write-Host "[ERROR] failed to pull $($entry.dir) ($branch)"
        $failedMods.Add("$($entry.dir) ($repo): pull --ff-only failed")
        continue
    }
    $syncedMods.Add($entry.dir)
}

$activeCount = @($Manifest.mods | Where-Object { $_.status -ne 'placeholder' }).Count
Write-Host "[summary] active=$activeCount cloned=$($clonedMods.Count) synced=$($syncedMods.Count) skipped=$($skippedMods.Count) failed=$($failedMods.Count)"
if ($skippedMods.Count -gt 0) {
    Write-Host "[summary] skipped: $($skippedMods -join ', ')"
}
if ($failedMods.Count -gt 0) {
    Write-Host '[summary] failed repositories:'
    foreach ($item in $failedMods) {
        Write-Host "  - $item"
    }
    Write-Host '[summary] tip: private repos require GitHub auth (gh auth login / Git Credential Manager, or rerun with -UseSsh)'
    throw "Failed to sync $($failedMods.Count) mod repository(ies)"
}

if ($Build) {
    Write-Host '[workspace] running build-all.ps1...'
    & (Join-Path $RootDir 'build-all.ps1')
}

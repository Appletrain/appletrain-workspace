[CmdletBinding()]
param(
    [switch]$ConfigureMaven,
    [switch]$UseSsh,
    [switch]$SkipVendor
)

$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ManifestPath = Join-Path $RootDir 'workspace.manifest.json'
$Manifest = Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json

if ((Test-Path -LiteralPath (Join-Path $RootDir '.git')) -and (git -C $RootDir remote get-url origin 2>$null)) {
    $wsDirty = git -C $RootDir status --porcelain
    if (-not $wsDirty) {
        Write-Host '[workspace] pulling latest appletrain-workspace...'
        git -C $RootDir pull --ff-only
    } else {
        Write-Host '[workspace] local edits present; skipping workspace pull'
    }
}

if ($ConfigureMaven) {
    $gh = Get-Command gh -ErrorAction SilentlyContinue
    if ($gh) {
        $ghUser = (& gh api user --jq .login 2>$null)
        $ghToken = (& gh auth token 2>$null)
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
    $existingJars = Get-ChildItem -LiteralPath $sharedDir -Filter '*.jar' -ErrorAction SilentlyContinue
    if (-not $existingJars -and (Get-Command gh -ErrorAction SilentlyContinue)) {
        Write-Host "[vendor] attempting download from $($Manifest.vendor_release_repo) ($($Manifest.vendor_release_tag))..."
        try {
            & gh release download $Manifest.vendor_release_tag -R $Manifest.vendor_release_repo -D $sharedDir --clobber
        } catch {
            Write-Host "[vendor] release $($Manifest.vendor_release_tag) not published yet; place vendor JARs in shared-libs/"
        }
    }
}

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
            continue
        }
        Write-Host "[CLONE] $repo -> $($entry.dir) (branch $branch)"
        git clone --branch $branch $url $modDir
        continue
    }

    $origin = git -C $modDir remote get-url origin 2>$null
    if (-not $origin) {
        Write-Host "[LOCAL-ONLY] $($entry.dir) (no origin remote configured yet -> target $repo)"
        continue
    }

    $dirty = git -C $modDir status --porcelain
    if ($dirty) {
        Write-Host "[DIRTY-SKIP] $($entry.dir) has uncommitted changes; skipping pull"
        continue
    }

    Write-Host "[SYNC] $($entry.dir) ($branch)"
    git -C $modDir fetch origin $branch
    git -C $modDir checkout $branch
    git -C $modDir pull --ff-only origin $branch
}

# Appletrain Team Workspace

Unified ASCII/English multi-repo workspace for the `Appletrain` GitHub organization (`Minecraft 1.21.1 / Fabric Loader 0.18.2+ / Java 21`).

## Quick Start

1. **Sync all repositories and placeholders**:
   - Linux / macOS: `./sync.sh`
   - Windows PowerShell: `.\sync.ps1`
2. **Build & publish locally (`L1 -> L2 -> L3 -> L4` via Maven Local)**:
   - Linux / macOS: `./build-all.sh`
   - Windows PowerShell: `.\build-all.ps1`
3. **Final server JAR outputs** are automatically collected into `./dist/`.

## Dependency Resolution (Scheme A: Maven)

- Internal upstream mods (`star_rail_express`, `habitrain_core`, `habitrain_lottery`) are consumed via Maven (`mavenLocal()` first, falling back to `Appletrain` GitHub Packages).
- External third-party JARs live once in `./shared-libs/` instead of being duplicated across 15 Git repositories.
- To fetch prebuilt upstream packages from GitHub Packages without building L1-L3 locally, configure `gpr.user` and `gpr.key` (GitHub PAT with `read:packages`) in `~/.gradle/gradle.properties`, or pass `-ConfigureMaven` to `sync.ps1` / `--configure-maven` to `sync.sh` when `gh` is logged in.

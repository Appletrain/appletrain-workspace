# Appletrain Team Workspace

Unified ASCII/English multi-repo workspace for the `Appletrain` GitHub organization (`Minecraft 1.21.1 / Fabric Loader 0.18.2+ / Java 21`).

## Automated builds

[Download the latest bundle](https://github.com/Appletrain/appletrain-workspace/releases/latest/download/Appletrain-mods.zip) or browse [individual JARs and previous builds](https://github.com/Appletrain/appletrain-workspace/releases).
Every push to workspace `main` or a mod's default branch (`main` or `master`) requests a separate build. Mod workflows send `mod-updated` using the existing `APPLETRAIN_CI_TOKEN` secret, which needs Contents write permission on this workspace. The triggering commit is pinned on its declared branch. Other modules use the branch heads at checkout.

The workflow requires public access to every active mod. During migration the visibility job lists inaccessible repositories and skips publication. Making a formerly private mod public also requests a build. To retry after a permission change, run **Appletrain full build and release** on `main`.

After the full verification passes, the workflow creates `build-YYYYMMDD-HHMMSS-RUN-ATTEMPT` in UTC+8. Each release keeps its own runtime JARs, `Appletrain-mods.zip`, `SHA256SUMS.txt` and source links. These builds do not certify in-game acceptance. The historical `latest-build` and dependency release `vendor-libs-v1` remain untouched.

## Quick Start

> **Prerequisites**: `Git`, `Java 21`, and an **ASCII-only directory path** (no spaces or CJK characters). Use Python 3.9+ on all platforms. On Linux and macOS install PowerShell 7 (`pwsh`) for the `pifu-mod` verification tasks. GitHub CLI (`gh`) is optional; when absent, `sync` falls back to direct HTTPS download from GitHub Releases.

### One-Command Setup (Clone + Sync All Mods & Shared JARs)

- **Linux / macOS**:
  ```bash
  git clone https://github.com/Appletrain/appletrain-workspace.git && cd appletrain-workspace && ./sync.sh
  ```
- **Windows PowerShell**:
  ```powershell
  git clone https://github.com/Appletrain/appletrain-workspace.git; cd appletrain-workspace; .\sync.ps1
  ```
  *(Append `--build` on Linux/macOS or `-Build` on Windows to immediately run `build-all` and populate `mavenLocal()` + `./dist/`.)*

### Step-by-Step Commands

1. **Sync all repositories and `shared-libs/*.jar`**:
   - Linux / macOS: `./sync.sh` (optional: `--build`, `--ssh`, `--configure-maven`, `--skip-vendor`)
   - Windows PowerShell: `.\sync.ps1` (optional: `-Build`, `-UseSsh`, `-ConfigureMaven`, `-SkipVendor`)
2. **Build & publish locally (`L1 -> L2 -> L3 -> L4` via Maven Local)**:
   - Linux / macOS: `./build-all.sh`
   - Windows PowerShell: `.\build-all.ps1`
3. **Final server JAR outputs** are automatically collected into `./dist/`.

For server and client profiling, see the [QA probe and benchmark instructions](verification/performance/README.md) and [performance review](docs/performance/paired/README.md) (中文).

## Dependency Resolution (Scheme A: Maven)

- Internal upstream mods (`star_rail_express`, `habitrain_core`, `habitrain_lottery`, `habi_role_port`, `western_cowboy`) are consumed via Maven (`mavenLocal()` first, falling back to `Appletrain` GitHub Packages).
- External third-party JARs live once in `./shared-libs/` instead of being duplicated across 19 Git repositories.
- To fetch prebuilt upstream packages from GitHub Packages without building L1-L3 locally, configure `gpr.user` and `gpr.key` (GitHub PAT with `read:packages`) in `~/.gradle/gradle.properties`, or pass `-ConfigureMaven` to `sync.ps1` / `--configure-maven` to `sync.sh` when `gh` is logged in.

For the proposed architecture changes, module evidence, and implementation handoff, see the [architecture review](docs/architecture/l1-l2-architecture.md) (中文) and the [docs index](docs/README.md).

## Role extensions

All role IDs come from SRE V3 data packs. Pair each role with its client assets. Bind code through `sre:role_bootstrap` and `sre:role_client_bootstrap`. Core services live in `com.habitrain.core.api.role.v3`. Rebuild and deploy Core and its consumers together. See the [V3 guide](mods/habitrain-core/docs/role-registry-v3.md) and [compilable example](mods/habitrain-core/src/roleExample).

Run `python3 -B scripts/verify_workspace.py` after the build to compare all manifests, role files and release bytecode. The role inventory is written to `build/verification/role-inventory.json`.

## Phase 1 checks

Install SRE 5.1.0 and Core 2.2.0 together. Both main JARs include their public contracts. Use the `:api` classifiers for compilation only. The [Phase 1 verification record](docs/phases/phase1/verification.md) lists the mixed-version checks and rollback pair.

Both build scripts use `workspace.manifest.json` to order all 20 modules, including same-layer dependencies. After each L1–L3 local publish they invalidate the matching Loom remaps in direct downstream workspaces. To preview the affected directories run `python3 scripts/purge_loom_cache.py --workspace . --dry-run`.

```bash
python3 scripts/verify-dist.py --strict-drift
python3 scripts/check-upgrade-hotspots.py --all --strict
python3 scripts/check_mixin_ratchet.py --workspace . --phase 1 --all
python3 -m unittest discover -s scripts -p 'test_*.py'
```

Use `--report-only` for inventory or `--phase 1 --mod <id>` for a single module. See the [Phase 0 verification record](docs/phases/phase0/verification.md) for the release groups, local baseline and open checks.

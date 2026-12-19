# Appletrain Workspace Agent Rules

## Hard Rules

- Keep all directory paths and filenames inside this workspace ASCII-only (no spaces or CJK characters) so Gradle/Loom and Java Properties encoding never break on Windows, macOS, or Linux.
- Never hardcode OS- or user-specific absolute paths (such as `/home/<user>/...` or `C:\Users\<user>\...`) in docs, configs, or scripts; always use workspace-relative paths (`mods/<id>`, `shared-libs/`, `dist/`) and cross-platform commands.
- Build every Gradle module using the repo wrapper with `--no-daemon` (`./gradlew` on Linux/macOS, `.\gradlew.bat` on Windows; add `--no-watch-fs` on Windows if file watching errors occur), and verify no leftover Java/Gradle daemon processes remain afterward (never batch-kill unrelated `java` processes).
- Build and publish upstream layers in topological order (`L1 -> L2 -> L3 -> L4`) using `publishToMavenLocal` when testing cross-layer changes locally (or run `./build-all.sh` / `.\build-all.ps1`).
- Never commit `libs/*.jar`, `shared-libs/*.jar`, `dist/*.jar`, `build/`, `.gradle/`, `run/`, `logs/`, personal absolute paths, or server credentials/keys.
- Never run `git push` without explicit confirmation from the user.
- Respect multi-repo ownership in this 6-person team workspace: only modify the target mod repo(s) for the current task and never touch unrelated `mods/*` repositories unprompted.

## Toolchain, Build & Verification

- **Shared baseline**: Minecraft `1.21.1` (Official Mojang Mappings), Java `21` (`options.release = 21`), Fabric Loom `1.17.13`, Fabric Loader `0.18.2+`, Fabric API `0.116.13+1.21.1`.
- **Dependency resolution (Scheme A)**:
  - Internal upstream mods (`L1 -> L3`) resolve via Maven (`mavenLocal()` first, falling back to Appletrain GitHub Packages; `star-rail-express` publishes a `:dev` classifier for development environments, and L1 and L2 publish remapped `:api` classifiers for compile-only use).
  - Shared third-party vendor JARs live once in workspace `shared-libs/` (populated by the sync script; overridable via `-PappletrainSharedLibs=<dir>` or `APPLETRAIN_SHARED_LIBS`) instead of being duplicated or committed under individual `mods/*/libs/`.
- **Cross-platform commands** (Linux/macOS · Windows PowerShell):
  - Sync repos & vendor JARs (workspace root): `./sync.sh` · `.\sync.ps1` (pass `--configure-maven` / `-ConfigureMaven` to configure GitHub Packages via `gh`).
  - Full topological build, local Maven publish & `dist/` delivery (workspace root): `./build-all.sh` · `.\build-all.ps1`.
  - Single-module build & tests (inside `mods/<id>`): `./gradlew build --no-daemon` · `.\gradlew.bat build --no-daemon` (append `publishToMavenLocal` for L1–L3 upstream changes; pass `-Ponline` when offline-by-default mods need remote dependency resolution).
  - Launch dev client (inside `mods/<id>`): `./gradlew runClient --no-daemon` · `.\gradlew.bat runClient --no-daemon`.
- **Outputs & verification**: Active mod `assemble` / `build` tasks automatically collect release JARs into workspace `dist/` (override via `-PappletrainDistDir=<dir>`; standalone builds fall back to each module's `build/release/`). Verify changes with module Gradle builds/tests plus necessary in-game runtime checks.

## Workspace Layout & Active Mods

All mod repositories live as independent Git repos under `mods/<id>/` (the 19 active mods and their build dependencies are declared in `workspace.manifest.json`):

| Relative Path | Layer | Mod ID & Version | Role / Notes |
| --- | :---: | --- | --- |
| `mods/star-rail-express` | L1 | `starrailexpress` `5.1.0` | Upstream StarRailExpress team edition (`org.agmas:star_rail_express:5.1.0`, + `:api`, `:dev`) |
| `mods/habitrain-core` | L2 | `habitrain_core` `2.2.0` | Core framework with `:api` classifier, task/role extension API (`2.5` / Role `3.0`), game mode bridge, scene/vote/replay |
| `mods/habitrain-lottery` | L3 | `habitrain_lottery` `1.3.0` | Lottery & feature extensions (Skin v3 / Player v2 / Daily v2) |
| `mods/habi-role-port` | L3 | `habi_role_port` `1.1.0` | Ported custom roles addon (`Appletrain/habi-role-port`, `com.habi.roleport:habi_role_port:1.1.0`) |
| `mods/train-double-kghua` | L3 | `western_cowboy` `3.5.2` | Western Cowboy & NPC AI addon (`Appletrain/Train-double-kghua`) |
| `mods/habitrain-skins` | L4 | `habitrain_skins` `1.1.0` | 21 cosmetics + offline workbench |
| `mods/paths-role` | L4 | `pathsrole` `1.1.0` | 6 roles, `SparseRoleSlotKey`, single-branch `main` |
| `mods/pifu-mod` | L4 | `pifu` `1.21.1-1.0.0` | Skin & cosmetic addon (`Appletrain/pifu-mod`) |
| `mods/vanilla-override` | L4 | `vanilla_override` `1.1.0` | Vanilla role overrides & enhancements (`Appletrain/vanilla-override`) |
| `mods/cheese-role-pack` | L4 | `cheeserolepack` `1.1.0` | Cheese Role Pack (`Appletrain/CheeseRolePack`, branch `master`) |
| `mods/qihai` | L4 | `qihai` `2.3` | 11 roles, custom firearms, training ground, admin panel (`Appletrain/Train-Military-Technology-Invasion-DLC`, artifact `qihai3.4.1.jar`) |
| `mods/bing` | L4 | `b_js` `1.0.3` | Ibuki Suika role addon (`Appletrain/Bing`) |
| `mods/fengliang` | L4 | `fengliang` `1.1.0` | FengLiang role & modifier addon (`Appletrain/fengliang`; 12 roles incl. Better Dream + 3 modifiers, L4 leaf build -> `dist/fengliang-1.1.0.jar`) |
| `mods/xiaoyu` | L4 | `xiaoyu` `1.1.0` | 8 roles, gomoku, tombstone/revive, traitor list, GeckoLib fox model (`Appletrain/xiaoyu-addon`) |
| `mods/tulpa-addon` | L4 | `tulpaaddon` `1.0.0` | Tulpa & Devil neutral role addon (`Appletrain/TulpaAddon`, artifact `TulpaAddon-1.0.0.jar`) |
| `mods/wofen` | L4 | `wofen` `1.0.0` | Wofen killer role & TaCZ-style weapons addon (`Appletrain/wofen`, branch `master`, private) |
| `mods/projektred` | L4 | `projektred` `1.0.0` | Projekt Red killer role addon (`Appletrain/projektred`, branch `master`, private) |
| `mods/legion` | L4 | `legion` `1.0.0` | Legion & Fake Magical Girl role addon (`Appletrain/legion`, branch `master`, private) |
| `mods/morpheus` | L4 | `morpheus` `1.0.0` | Morpheus dream-puppeteer killer role addon (`Appletrain/morpheus`, private) |

## Shared Specifications (`.trellis/spec/`)

This workspace maintains a tool-agnostic, layered shared specification library under `.trellis/spec/` (pure Markdown; personal Trellis runtime/tasks/journals and OS-specific AI platform folders are gitignored).

Read **on demand** before modifying code:

- **Spec index & routing**: `.trellis/spec/index.md`
- **Shared guides** (`.trellis/spec/guides/`):
  - `index.md` — cross-mod triggers, pre-development & quality checklists
  - `workspace-rules.md` — ASCII paths, `sync`/`build-all`, Maven/`shared-libs/`/`dist/`, Java cleanup, Git rules
  - `cross-mod-boundaries.md` — L1→L4 19-mod DAG, Scheme A Maven & `:dev` classifier, public API & singleplayer JVM isolation
  - `fabric-1.21.1-pitfalls.md` — server/client isolation, Mixins, `RoleData`/`SparseRoleSlotKey` vs CCA, shops/HUDs/lang, cross-platform pitfalls
  - `code-reuse-thinking-guide.md` — single-source-of-truth & shared guard reuse checklist
  - `cross-layer-thinking-guide.md` — L1→L4, S2C/C2S wire, 2-phase JSON ledger & production Mixin boundary checklist
  - `spec-contribution-guide.md` — how the 6-person team maintains `.trellis/spec/` without conflicts
- **Active mod layered specs** (`.trellis/spec/<mod-id>/<layer>/index.md`, matching `workspace.manifest.json` IDs):
  - `star-rail-express` (`api/`, `common/`, `client/`)
  - `habitrain-core` (`api/`, `common/`, `client/`)
  - `habitrain-lottery` (`common/`, `client/`, `prelaunch/`)
  - `habi-role-port` (`common/`)
  - `habitrain-skins` (`common/`, `client/`)
  - `paths-role` (`common/`, `client/`)
  - `qihai` (`common/`, `client/`)
  - `xiaoyu` (`common/`, `client/`)

# Appletrain Workspace Agent Rules

## Hard Rules

- Keep all directory paths and filenames inside this workspace ASCII-only (no spaces or CJK characters) so Gradle/Loom and Java Properties encoding never break on Windows or Linux.
- Build every Gradle module with `./gradlew build --no-daemon` (or `.\gradlew.bat build --no-daemon` on Windows), and verify no leftover Java/Gradle daemon processes remain afterward (never batch-kill unrelated `java` processes).
- Build and publish upstream layers in topological order (`L1 -> L2 -> L3 -> L4`) using `publishToMavenLocal` when testing cross-layer changes locally (or run `./build-all.sh` / `.\build-all.ps1`).
- Never commit `libs/*.jar`, `shared-libs/*.jar`, `dist/*.jar`, `build/`, `.gradle/`, `run/`, `logs/`, personal absolute paths, or server credentials/keys.
- Never run `git push` without explicit confirmation from the user.
- Respect multi-repo ownership in this 6-person team workspace: only modify the target mod repo(s) for the current task and never touch unrelated `mods/*` repositories unprompted.

## Shared Specifications (`.trellis/spec/`)

This workspace maintains a tool-agnostic, layered shared specification library under `.trellis/spec/` (pure Markdown; personal Trellis runtime/tasks/journals and OS-specific AI platform folders are gitignored).

Read **on demand** before modifying code:

- **Spec index & routing**: `.trellis/spec/index.md`
- **Shared guides** (`.trellis/spec/guides/`):
  - `index.md` — cross-mod triggers, pre-development & quality checklists
  - `workspace-rules.md` — ASCII paths, `sync`/`build-all`, Maven/`shared-libs/`/`dist/`, Java cleanup, Git rules
  - `cross-mod-boundaries.md` — L1→L4 15-mod DAG, Scheme A Maven & `:dev` classifier, public API & singleplayer JVM isolation
  - `fabric-1.21.1-pitfalls.md` — server/client isolation, Mixins, `RoleData`/`SparseRoleSlotKey` vs CCA, shops/HUDs/lang, cross-platform pitfalls
  - `code-reuse-thinking-guide.md` — single-source-of-truth & shared guard reuse checklist
  - `cross-layer-thinking-guide.md` — L1→L4, S2C/C2S wire, 2-phase JSON ledger & production Mixin boundary checklist
  - `spec-contribution-guide.md` — how the 6-person team maintains `.trellis/spec/` without conflicts
- **Active mod layered specs** (`.trellis/spec/<mod-id>/<layer>/index.md`, matching `workspace.manifest.json` IDs):
  - `star-rail-express` (`api/`, `common/`, `client/`) — L1 v5.0.0 (`org.agmas:star_rail_express:5.0.0`, + `:dev`)
  - `habitrain-core` (`api/`, `common/`, `client/`) — L2 v2.1.2 (Public API `2.5` / Role API `2.0`)
  - `habitrain-lottery` (`common/`, `client/`, `prelaunch/`) — L3 v1.2.1 (Skin API v3 / Player v2 / Daily v2)
  - `habitrain-skins` (`common/`, `client/`) — L4 v1.1.0 (21 cosmetics + offline workbench)
  - `paths-role` (`common/`, `client/`) — L4 v1.1.0 (6 roles, `SparseRoleSlotKey`, single-branch `main`)
  - `xiaoyu` (`common/`, `client/`) — L4 v1.1.0 (8 roles, gomoku, tombstone/revive, traitor list, GeckoLib fox model)

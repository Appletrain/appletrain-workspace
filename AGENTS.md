# Appletrain Workspace Agent Rules

- Keep all directory paths inside this workspace ASCII-only (no spaces or CJK characters) so Gradle/Loom and Java Properties encoding never break on Windows or Linux.
- Build every Gradle module with `./gradlew build --no-daemon` (or `.\gradlew.bat build --no-daemon` on Windows), and verify no leftover Java/Gradle daemon processes remain afterward.
- Build and publish upstream layers in topological order (`L1 -> L2 -> L3 -> L4`) using `publishToMavenLocal` when testing cross-layer changes locally.
- Never commit `libs/*.jar`, `shared-libs/*.jar`, `dist/*.jar`, `build/`, `.gradle/`, `run/`, `logs/`, or server credentials/keys.
- Never run `git push` without explicit confirmation from Mike.

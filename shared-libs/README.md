# Shared Third-Party Vendor JARs (`shared-libs/`)

External mod JARs (not maintained as source repos under `Appletrain`) live here once instead of being duplicated into each mod's `libs/` directory or committed to Git.

Required for active workspace mods (L1–L4):
- `architectury-13.0.11-fabric.jar`
- `automodpack-mc1.21.1-fabric-4.0.6.jar`
- `exposure-fabric-1.21.1-1.9.11.jar`
- `fabric-carpet-1.21-1.4.147+v240613.jar`
- `ForgeConfigAPIPort-v21.1.6-1.21.1-Fabric.jar`
- `geckolib-fabric-1.21.1-4.9.2.jar` (the sync scripts verify its SHA-256 and can restore it from the Gradle cache or upstream Maven repository)
- `lambdynamiclights-api-4.8.10+1.21.1.jar`
- `ratatouille-1.4.3-1.21.1.jar`
- `sodium-fabric-0.8.12+mc1.21.1.jar`
- `sre-lib-1.0.3.jar`
- `TACZ-Refabricated-1.21.1-0.7.0-forge1.1.8-hotfix.jar`
- `voicechat-fabric-1.21.1-2.6.18.jar`
- `wathe-1.3.2.jar`

For `pifu-mod`, also supply `simplebedrockmodel-fabric-2.3.0.1+mc1.21.1.jar` and its nested `META-INF/jars/mae-1.1.1.jar` as separate compile-time files. These can come from the local mod pack if the vendor release lacks them. The module also accepts its own existing `libs/` copies.

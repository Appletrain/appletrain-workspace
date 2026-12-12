# Cross-Mod Boundaries（跨模组依赖链与隔离铁律）

> `Appletrain` 的 15 个模组按 **L1 → L2 → L3 → L4** 构成严格单向有向无环图（DAG）。严禁循环依赖、越层引用实现包或跨端静态状态污染。

---

## 1. 四层依赖拓扑（Scheme A: Maven）

```text
L1  star-rail-express (starrailexpress, org.agmas:star_rail_express:5.0.0)
     ├─ 发布重映射主 JAR + `:dev` (named 映射) classifier + sourcesJar
     ├─ 聚合 SRE / HarpyModLoader / NoellesRoles / StupidExpress / Exmo / WatheBlocker
     │
     ▼
L2  habitrain-core (habitrain_core, com.habitrain.core:habitrain_core:2.1.2)
     ├─ 公开 API 2.5（17 项能力键）/ Role Extension API 2.0
     ├─ 消费 SRE `:dev` classifier（implementation）
     │
     ▼
L3  habitrain-lottery (habitrain_lottery, com.habitrain.lottery:habitrain_lottery:1.2.1)
     ├─ 消费 SRE 主 JAR + habitrain_core 2.1.2（仅 com.habitrain.core.api.*，不含 api.spi）
     ├─ 对外提供 skin_api v3 / skin_effects v1 / player_api v2 / daily_api v2
    habi-role-port (habi_role_port, com.habi.roleport:habi_role_port:1.1.0)
    train-double-kghua [sync-only, pending Scheme A] (western_cowboy, 3.5.2)
     │
     ▼
L4  habitrain-skins (habitrain_skins, com.mike.habitrainskins:habitrain_skins:1.1.0)
     ├─ 依赖 habitrain_lottery (>=1.2.0) + player-animator (>=2.0.4) + SRE `:dev` (compileOnly)
    paths-role (pathsrole, org.agmas:pathsrole:1.1.0 / Paths-Role-1.1.0.jar)
     ├─ 强依赖 SRE (>=5.0.0) + wathe + CCA (>=6.1.3) + GeckoLib (>=4.6.3)
     ├─ 软依赖 habitrain_core (>=2.1.0, HabiCoreTargetGuardCompat)、habi_role_port、western_cowboy、voicechat、skinlayers3d
    tulpa-addon (tulpaaddon, org.agmas:TulpaAddon:1.0.0 / TulpaAddon-1.0.0.jar)
     ├─ 强依赖 SRE (>=5.0.0, `:dev` Maven) + CCA (>=6.0.0) + wathe (compileOnly via `shared-libs/`)
    pifu-mod / qihai / xiaoyu / vanilla-override / fengliang [active, L4 leaf] · cheese-role-pack / bing [sync-only, pending Scheme A]
```

依赖解析优先级统一为：**`mavenLocal()` 优先，回退至 `Appletrain` GitHub Packages**；第三方外部 JAR 统一走顶层 `shared-libs/`。

---

## 2. 跨层强约束

1. **禁止逆向与越层依赖**：
   - L1 (`star-rail-express`) 不依赖任何 L2–L4 模组。
   - L2 (`habitrain-core`) 不依赖任何 L3–L4 模组；客户端候车/局内动态入口统一由下游调用 Core API `2.5` 的 `InventoryMenuClientApi` 注册。
   - L3 (`habitrain-lottery`) 消费 `habitrain_core` 时，**只允许调用 `com.habitrain.core.api.*`（不含 `api.spi`）**，严禁引用 `com.habitrain.core.game.*`、`config.*`、`role.*` 等内部包（`MatchDetailRecordMixinsTargetTest` 与 `MixinPackagePurityTest` 字节码守卫）。
   - `habitrain-lottery` 的独立皮肤子系统（`api/skin`、`skin`）受 `verifyIndependentSkins` 源码 + `.class` 常量池双重守卫，**严禁**引用任何 `io.wifi` / `org.agmas` / `pro.fazeclan` / `net.exmo.sre` / `dev.doctor4t` 类。
   - L4 (`paths-role`) 接入 `habitrain_core` 的 `SkillTargetGuardApi` 时必须通过 `FabricLoader.isModLoaded("habitrain_core")` + 嵌套懒加载类隔离，确保未装 `habitrain_core` 时零 `ClassNotFoundException`。
2. **为何部分模组消费 `star_rail_express` 的 `:dev` classifier**：
   - `habitrain-core` 与 `paths-role`（Maven 回退路径）使用 `implementation("org.agmas:star_rail_express:${sre_version}:dev")`（named 映射），避免 Fabric Loom 重映射成品时漏掉继承静态方法（如 `Block.simpleCodec`）导致 `NoSuchMethodError`。
   - `habitrain-skins` 使用 `compileOnly("org.agmas:star_rail_express:${sre_version}:dev")`，为 Loom 生产重映射器补齐 `@Pseudo` Mixin 目标类层级，同时保持运行期可选兼容。
   - 修改 `star-rail-express` 后务必运行 `./gradlew build publishToMavenLocal --no-daemon` 同时更新主 JAR 与 `:dev` classifier。
3. **版本升级联动清单**：
   - 修改上游公开 API / 破坏性签名时：
     1. 先在上游更新版本、构建并 `publishToMavenLocal`；
     2. 同步更新下游 `gradle.properties`（`sre_version`、`core_version`、`lottery_version`）与 `fabric.mod.json` 的 `depends` / `suggests`；
     3. 同步更新 `workspace.manifest.json`（若登记版本号变动）与对应 `.trellis/spec/`，再运行 `./build-all.sh` / `.\build-all.ps1` 全链路验证。
   - 不要擅自修改模组版本号（尤其是 `star-rail-express`），版本号变更由维护者确认。
4. **网络协议同步升级**：
   - 改动自定义 Payload 编解码格式、`SceneProtocol`、回放帧结构、`HBRC v1` 或分页协议时，客户端与服务端必须向后兼容或同步升级，并在变更说明中显式标注双端更新要求。
5. **工作区级自动化门禁脚本（`scripts/`）**：
   - **发布包对账（门禁 #4）**：`python3 scripts/verify-dist.py`（亦已集成到 `./build-all.sh` / `.\build-all.ps1` 末尾）——校验 `workspace.manifest.json` 全部可构建活跃模组与 `dist/*.jar` 内嵌 `fabric.mod.json` 的 `id`/`version` 一一匹配，拦截漏打、残留旧版本 JAR、`maven-publish` 缺失及过期 `build: false` 漂移。
   - **上游升级热点审计（门禁 #5）**：`python3 scripts/check-upgrade-hotspots.py`——盘点跨模组 `@Redirect` / `ordinal=` 脆弱注入与高变动 SRE Mixin 目标（`GunShootPayload`、`ShopComponent`、`LimitedInventoryScreen`、`HandCuffsItem`、`SniperRifleItem`），校验受保护模组零 `@Redirect`、`defaultRequire >= 1` 与关键客户端按键接线。

---

## 3. 单机集成服务器（双端同 JVM）隔离铁律

在 Minecraft 单人世界与局域网联机中，客户端 Render 线程与 `IntegratedServer` 线程运行在**同一个 JVM 和 ClassLoader** 下，共享全部 `static` 字段：

- **禁止**客户端 `ClientPlayConnectionEvents.DISCONNECT` 回调清空或重置服务端在 `SERVER_STOPPING` 期间仍在读写/落盘的权威静态状态（配置、账本、角色目录、投票会话、命中去重表等）。
- 单机房主断线时（`Minecraft.getInstance().getSingleplayerServer() != null`），客户端禁止重载本地服务端配置文件覆盖集成服务端内存权威配置。
- 客户端缓存必须放在独立的 `client` 状态持有类中，与服务端静态状态彻底隔离；持有 `ClientLevel` / `LocalPlayer` / `Screen` 等重型对象时须在 `DISCONNECT` / 世界切换释放或使用 `WeakReference`。
- 服务端 `SERVER_STOPPING` 清理回调必须使用外层 `try/catch` + 独立子步隔离（如 `LifecycleCleanup` / `runQuietly`），防止单个模组报错中断其他模组的存档与状态回收。

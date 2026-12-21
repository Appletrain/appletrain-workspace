# Cross-Mod Boundaries（跨模组依赖链与隔离铁律）

> `Appletrain` 的 19 个模组按 **L1 → L2 → L3 → L4** 构成严格单向有向无环图（DAG）。严禁循环依赖、越层引用实现包或跨端静态状态污染。

---

## 1. 四层依赖拓扑（Scheme A: Maven）

```text
L1  star-rail-express (starrailexpress, org.agmas:star_rail_express:5.1.0)
     ├─ 发布重映射主 JAR + `:api` + `:role-api` + `:dev` (named 映射) classifier + sourcesJar
     ├─ 聚合 SRE / HarpyModLoader / NoellesRoles / StupidExpress / Exmo / WatheBlocker
     │
     ▼
L2  habitrain-core (habitrain_core, com.habitrain.core:habitrain_core:2.2.0)
     ├─ 公开 API 2.5（17 项能力键）/ Role Extension API 3.0
     ├─ 主实现和测试用 SRE `:dev`，API、roleRules 和 roleExample 用 SRE `:api` 与 `:role-api`
     │
     ▼
L3  habitrain-lottery (habitrain_lottery, com.habitrain.lottery:habitrain_lottery:1.3.0)
     ├─ 编译使用 SRE 5.1.0 的 `:api` 和 `:role-api` + habitrain_core 2.2.0 的 `:api`（仅 com.habitrain.core.api.*，不含 api.spi）
     ├─ 对外提供 skin_api v3 / skin_effects v1 / player_api v2 / daily_api v2
    habi-role-port (habi_role_port, com.habi.roleport:habi_role_port:1.1.0)
    train-double-kghua (com.kghua.doubletrain:western_cowboy:3.5.2) ← habitrain-lottery
     │
     ▼
L4  habitrain-skins (habitrain_skins, com.mike.habitrainskins:habitrain_skins:1.1.0)
     ├─ 依赖 habitrain_lottery (>=1.2.0) + player-animator (>=2.0.4) + SRE `:api` (modCompileOnly)
    paths-role (pathsrole, org.agmas:pathsrole:1.1.0 / Paths-Role-1.1.0.jar)
     ├─ 强依赖 SRE (>=5.0.0) + wathe + CCA (>=6.1.3) + GeckoLib (>=4.6.3)
     ├─ 软依赖 habitrain_core (>=2.1.0, HabiCoreTargetGuardCompat)、habi_role_port、western_cowboy、voicechat、skinlayers3d
    tulpa-addon (tulpaaddon, org.agmas:TulpaAddon:1.0.0 / TulpaAddon-1.0.0.jar)
     ├─ 强依赖 SRE 5.1.0 的 `:api` 和 `:role-api` + CCA (>=6.0.0) + wathe (compileOnly via `shared-libs/`)
    pifu-mod / qihai / xiaoyu / vanilla-override / fengliang / cheese-role-pack / bing
    wofen / projektred / legion / morpheus
```

依赖解析优先级统一为：**`mavenLocal()` 优先，回退至 `Appletrain` GitHub Packages**；第三方外部 JAR 统一走顶层 `shared-libs/`。

---

### Phase 0 跨仓兼容

- L1 提供 `noellesroles`、`stupid_express`、`starrailexpress_coin_api` 别名。风凉的模组 ID、组件和自有资源使用 `fengliang`。旧出生配置通过 `starrailexpress:legacy_spawn_ids` 迁移 12 个角色和 3 个词条，保留 L1 原生 ID。L1 和风凉同批升级和回退。
- 命途调用 L1 的 `TrainVoicePlugin.resetPlayerVoiceState(ServerPlayer)`。牛仔通过 Lottery 的 `LotteryPublicQueryAndSkinApi` 获取箱子、配额、每日任务与商店快照，提交购买时仍由服务端校验报价。衣柜动作通过客户端工厂注册。更新这些仓时先重新发布同版本上游，再构建使用新方法的附属包。

### Phase 1 兼容边界

- 运行时同步升级或回退 SRE 5.1.0 和 Core 2.2.0。本次下游编译接口已变化，同版本号也须按整组校验和核对。SRE 网络协议标记仍为 5.0.0。
- 两仓 `src/api/java` 独立编译，主 JAR 含同一套类。`:api` 只供 Loom `modCompileOnly`，清单保留 `Fabric-Loom-Remap: true`。不要另装接口包。SRE 旧版角色类、组件和具体实现仍从完整依赖获取。
- 改动结算须保留 `GameUtils.finalizeGame` 中 `RoleMethodDispatcher.onEndGame` 先于 `MatchRecordService.recordFinishedMatch` 的直接调用。Lottery 在角色重置前冻结账本，由战绩存储提供者补齐玩家摘要。参见 [Phase 1 验收](../../../docs/phases/phase1/verification.md)。

### Phase 2 兼容边界

- SRE 5.1.0 与 Core 2.2.0 保持原坐标，第三步增加了运行时入口。按拓扑顺序发布本地 Maven，更新下游 Loom 缓存后再构建。部署时核对整组制品校验值。
- Lottery 1.3.0 的皮肤 API 和客户端渲染管线由两个皮肤包共用。升级和回退均保持 Lottery、habitrain-skins 与 pifu-mod 同批，复核调用新接口的牛仔仓。
- SRE 和 Lottery 已停止生成旧的全量签名。17 个 L3、L4 模组都以 `modCompileOnly`、`transitive = false` 使用 SRE `:api`。原生角色扩展另用 SRE `:role-api`，仅包含 `src/roleApi/*.api` 显式列出的类型和成员。两个皮肤仓只需基础契约。所有编译接口包都不得装入游戏。
- 新扩展优先写入 `src/api/java`。原生继承、事件和组件键须保持类型身份时，按 SRE `src/roleApi/README.md` 逐成员声明，运行 `verifyRoleApi` 比对成品。L2 Core 仍以 SRE `:dev` 开发，L3、L4 禁止使用该坐标或实现包编译。
- 联编附加 `scripts/compile-isolation.init.gradle`，记录实际编译输入。Loom 可能合并同坐标分类包的类，按类路径并集检查。编译后执行 `python3 -B scripts/audit_api_consumers.py --require-isolation`，缺报告、依赖声明变化或未公开类型均失败。

### 换角、档案与可选巨化

- SRE `:role-api` 的 `RoleChangeGuard.BEFORE_CHANGE` 接收服务端玩家、原角色与目标 ID、操作和原因。移除时目标为空。监听器只读，返回首条非空拒绝理由即停止。原生最终重载与 Core 事务入口各检查一次，Core 拒绝返回 `SAFETY_CHECK`。SRE、Core、七海须按同一批产物部署或回退。
- Core `RoleArchiveVisibility` 只过滤玩家档案，先过滤再搜索和计数，直达和置顶也须检查。管理目录由各扩展按服务端授权建立。
- 奶酪只编译依赖 SRE、Core。牛仔自行注册 `western_cowboy:gigantism`，奶酪在服务端启动后按 ID 查询。每次肥宅分配持有独立授予 UUID，锻炼和换角只释放这次授予。牛仔命令、原生命令和七海面板共用管理员来源。管理员撤销查询该来源，不能依据最终生效状态推断归属。
- Core 从 `SingleMatchGate` 派生局次，通过 `CoreRoundRules.modifierRound` 提供给 SRE。纯 SRE 按世界实例与清局代次隔离。服务端来源表只存内存，客户端和 NBT 沿用最终状态。升级或回退前先结束当前局，将 SRE、Core、原版覆盖、奶酪、牛仔和七海按同一批次切换。
- `verification/closeout/run.py` 同时覆盖无牛仔和全模组场景。前者仅加载 SRE、Core、奶酪和第三方依赖，后者额外验证身份锁、救赎、训练假人存档和巨化归属。

## 2. 跨层强约束

1. **禁止逆向与越层依赖**：
   - L1 (`star-rail-express`) 不依赖任何 L2–L4 模组。
   - L2 (`habitrain-core`) 不依赖任何 L3–L4 模组；客户端候车/局内动态入口统一由下游调用 Core API `2.5` 的 `InventoryMenuClientApi` 注册。
   - L3 (`habitrain-lottery`) 消费 `habitrain_core` 时，**只允许调用 `com.habitrain.core.api.*`（不含 `api.spi`）**，严禁引用 `com.habitrain.core.game.*`、`config.*`、`role.*` 等内部包（`MatchDetailRecordMixinsTargetTest` 与 `MixinPackagePurityTest` 字节码守卫）。
   - `habitrain-lottery` 的独立皮肤子系统（`api/skin`、`skin`）受 `verifyIndependentSkins` 源码 + `.class` 常量池双重守卫，**严禁**引用任何 `io.wifi` / `org.agmas` / `pro.fazeclan` / `net.exmo.sre` / `dev.doctor4t` 类。
   - L4 (`paths-role`) 接入 `habitrain_core` 的 `SkillTargetGuardApi` 时必须通过 `FabricLoader.isModLoaded("habitrain_core")` + 嵌套懒加载类隔离，确保未装 `habitrain_core` 时零 `ClassNotFoundException`。
2. **SRE 编译边界**
   - Core 使用 SRE `:dev` 的 named 映射。L3 和 L4 禁止引入 SRE `:dev`。新增公开契约写在 `:api`，旧签名依赖见 `python3 -B scripts/audit_api_consumers.py` 的输出。
   - 修改 SRE 后运行 `./gradlew build publishToMavenLocal --no-daemon` 更新主包和各 classifier，随后按工作区拓扑重建。完整验收见 [第四步本地记录](../../../docs/phases/phase3/verification.md)。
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

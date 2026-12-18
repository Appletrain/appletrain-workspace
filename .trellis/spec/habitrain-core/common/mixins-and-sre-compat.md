# Mixins & SRE Compatibility (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/resources/habitrain_core*.mixins.json`、`src/main/java/com/habitrain/core/mixin/HabiMixinPlugin.java`、`role/extension/SreRoleCatalog.java`、`game/sre/match/MatchLifecycleHooks.java`、`src/test/java/com/habitrain/core/mixin/S8MixinOwnershipTest.java`、`game/sre/mixin/SafetyMixinInjectionPointTest.java`、`verification/{NativeGuardVerifier,ProductionMixinVerifier,ProductionMixinVerifierTest}.java`。

---

## 1. 三份 Mixin 清单

Core `2.2.0` 的 `fabric.mod.json` 注册 42 项。三份配置均启用 `required: true`、`compatibilityLevel: JAVA_21` 与 `defaultRequire: 1`，共用 `com.habitrain.core.mixin.HabiMixinPlugin`。

| 清单文件 | 声明键 / Package | 数量 | 主要功能域 |
| --- | --- | ---: | --- |
| `habitrain_core.mixins.json` | `mixins` / `com.habitrain.core.game.sre.mixin` | 10 | 休息区攻击拦截、回放地图写入与声音、冷传端口、绑定道具、无人机电池、躯体锁定与贪婪收纳袋 |
| `habitrain_core.rest_area.mixins.json` | `mixins` / `com.habitrain.core.mixin.rest` | 1 | 按接收者改写玩家信息（`RestAreaPlayerInfoPacketMixin`） |
| `habitrain_core.client.mixins.json` | `client`（`environment: client`） / `com.habitrain.core.client.mixin` | 31 | 无人机视角与输入、回放渲染/导出/语音、移动场景、标题与进服、加载及音频兼容 |

**与 2.1.2 对照**　原四份配置共 236 项。旧 `habitrain_core.guards.mixins.json` 已移除。攻击原版入口的两项移入主清单，其余守卫由 SRE 原生调用和 Core 策略执行。第三步将同一原版目标的处理方法集中到对应的适配器，部分跨仓逻辑改由 RoundRules 和客户端事件分发。计数按生产清单中的类统计，单个适配器可有多个处理方法。

| 原功能 | 现行入口 |
| --- | --- |
| 开局确认、结算重入与维修排除 | `GameLifecycleEvents`、`MatchLifecycleHooks`、`MatchEventBridge`、`PlayerParticipationFilter` |
| 休息区、非对局击杀、近战与复活 | `GameUtils.killPlayer`、`PlayerEliminationEvents` 和[休息区状态机](./role-runtime-and-sre-roles.md) |
| 任务生成与地图索引 | `TaskGenerationPolicy`、`CoreTaskGeneration` 和[任务派发](./network-config-task-vote.md) |
| 角色覆写、可见池、旧角色登记 | `RoleExtensionServiceImpl.install()` 安装 `SreRoleCatalog`，由引擎在读写时查询 |
| 介绍层冲突 | 客户端设置 `ClientUiFeatureFlags`，已停止用 `HabiUpstreamUiMixinCanceller` 取消上游 Mixin |

第四步将复活握手与玩家状态并入 CoreServerPlayerAdapterMixin。背包与商店由 SRE 的界面工厂、面板和商品按钮回调接入。附魔、任务、死亡和结算等逻辑应优先由原生调用与契约承担。修改生产清单后重新执行全仓严格检查、生产包转换与回放切换测试。

### 原版访问权限

`fabric.mod.json` 的 `accessWidener` 和 Loom 的 `accessWidenerPath` 指向 `src/main/resources/habitrain_core.accesswidener`（`v2 named`）。只开放原版成员，自研目标继续通过上游契约处理。

- 命令鉴权读取 `CommandSourceStack.source`，避免 `/execute as` 改变对原始来源的判断。休息区只为新建的玩家信息包赋值 `copy.entries = List.copyOf(rewritten)`，保留原包供其他接收者使用。
- 回放读取及恢复 `ItemInHandRenderer` 主副手的当前和上一帧高度，使用 `Level.tickBlockEntities()`、`Frustum.cubeInFrustum(DDDDDD)Z` 和带 RGBA 的 `GuiGraphics.innerBlit`。不得误配无颜色参数的重载。
- 启动音频直接读取 `SoundManager.soundEngine`。结算预览在世界可用后创建 `RemotePlayer`，只给预览实体设置 `Player.DATA_PLAYER_MODE_CUSTOMISATION`，避免无头加载匿名玩家子类触发原版实体注册表。

## 2. `HabiMixinPlugin` 与受管包红线

来源：`src/main/java/com/habitrain/core/mixin/HabiMixinPlugin.java`（同时实现 `IMixinConfigPlugin` 与 `IMixinErrorHandler`）：

1. **绝不在 Mixin 插件或早于入口加载的 Mixin 类中引用 `HabiTrainCore`**：
   - `HabiMixinPlugin` 必须持有独立 `LoggerFactory.getLogger("habitrain_core")`；引用 `HabiTrainCore` 会在 Mixin apply 阶段过早触发静态 `SoundEvent` 初始化导致崩服。
2. **可选兼容目标按需跳过**：
   - `shouldApplyMixin(targetClassName, mixinClassName)` 仅当 `targetClassName` 以 `dev.doctor4t.trainmurdermystery.` 或 `org.agmas.harpymodloader.` 开头**且** classpath 缺少对应 `.class` 资源时返回 `false`；其余目标全部强制参与注入。
3. **归属精确判定与不吞错（`S8MixinOwnershipTest`）**：
   - `onPrepareError` / `onApplyError` 优先按 `mixin.getClassName().startsWith("com.habitrain.core.")` 判归属（`IMixinInfo == null` 时回退比对 3 份配置名），**绝不**按 `targetClassName` 误判劫持第三方 Mod 错误；仅记日志并原样返回 `ErrorAction`，保留 `required: true` 快速失败语义。
4. **受管 Mixin 包纯净原则**：
   - 禁止将普通工具类、渲染辅助类或 `IMixinConfigPlugin` 放入受管 Mixin 包（`game.sre.mixin`、`client.mixin`、`mixin.rest`）；严禁在 `@Mixin` 类内定义非 `private` 的 `static` 工具方法（会触发 `InvalidMixinException`）。

---

## 3. 技能目标守卫与非定向技能

原 `SkillTargetGuardServerMixin` 的 11 个内部类与 `SkillTargetGuardClientMixin` 的 2 个内部类已退役。Core 使用 `RoleCatalogBridgeSpi.registerTargetValidator` 接入现有 `SkillTargetGuardApi`，旧附属包继续注册 UUID 或实体谓词。

- 服务端 `RoleSkill.beginUse` 委托 `SkillExecutionService`。统一技能先按 Shift 状态和槽位选出定义，再按 `withTarget()` 决定是否需要目标。旧技能通过 `SkillExtensions.hasTargetHandler` 识别定向入口。即使当前维度找不到实体，也要校验目标 UUID。
- 目标受保护时，定向技能返回 `INVALID_TARGET`。非定向或自施放技能清空目标后继续执行一次，防止准星扫过休息玩家时误吞技能。独立选择组件与 C2S 入口也调用同一校验器。
- 客户端预览调用 `isClientTargetEntityBlocked`，覆盖实体谓词和 UUID 谓词。最终技能授权仍由服务端执行。

---

## 4. 上游资源覆写与双层语言补丁

- **根目录 `assets/` 显式打包**：`mods/habitrain-core/assets/starrailexpress/lang/{en_us,zh_cn}.json` 位于仓库根目录而非 `src/main/resources/`，`build.gradle` 的 `processResources` 显式将其打入 JAR 的 `assets/`。
- **内置强制启用资源包**：`HabiTrainCoreClient#onInitializeClient` 注册 `ResourceManagerHelper.registerBuiltinResourcePack("habitrain_core:language_fixes", ALWAYS_ENABLED)`（位于 `src/main/resources/resourcepacks/language_fixes`），返回 `false` 直接抛 `IllegalStateException`，确保覆写文本压过上游 SRE 语言文件。
- 修改上游文本覆写时需同时核对根目录 `assets/starrailexpress/lang/` 与 `src/main/resources/resourcepacks/language_fixes/`。

---

## 5. 两级 Mixin 验收（静态预检 + 生产字节码导出校验）

1. **命名环境静态预检（随 `./gradlew build --no-daemon` 自动执行）**：
   - `guardrails/MixinPackagePurityTest` 按受管包核对类清单。`RoleFixMixinCompatibilityTest` 从 `fabric.mod.json` 读取所有清单，逐项核对目标与选择器，再将配置与主输出全部 `@Mixin` 类精确对比，拒绝空清单、重复或漏项。每份配置须满足 `defaultRequire >= 1`。
   - 在工作区根目录运行 `python3 scripts/check_mixin_ratchet.py --workspace . --phase 1 --mod habitrain-core`，检查预算和原版访问器。
   - `SafetyMixinInjectionPointTest` 核验两项攻击守卫和两项休息区状态 Mixin 的实际注入点（`require != 0`、`slice == null`），并调用 `NativeGuardVerifier` 检查 SRE 的原生调用。
   - `DroneClientMixinContractTest`：ASM 核验无人机/道具服务端与客户端 Mixin 注册完整且 `@Shadow`/注入目标字节码存在。
2. **生产重映射字节码校验（`ProductionMixinVerifier`）**：
   - 在隔离的生产映射环境加载重映射成品并开启 `-Dmixin.debug.export=true`。`s0Server` / `s0Client` 可用于开发调试，生产验收要求实际成品和对应导出。将下方路径换成该运行目录，客户端使用 `-Ps0Dedicated=false`。
     ```bash
     cd mods/habitrain-core
     ./gradlew verifyProductionMixins -Ps0RuntimeDir=../../build/phase1/production-all -Ps0Dedicated=true --no-daemon
     ```
   - 生产校验条件（`ProductionMixinVerifierTest` 覆盖专用服依赖分支）：
     1. `-Ps0Dedicated=true` 时扫描运行目录 `mods/`，必须找到服务端可用的 `starrailexpress`。当前 SRE 仅建议安装 `modmenu`。若退回硬依赖且缺少服务端可用的提供方，立即失败；
     2. 强检 `<runtimeDir>/.mixin.out/class` 存在；
     3. 强检 `<runtimeDir>/mods/` 中恰好存在 1 个 SHA-256 精确匹配当前 `remapJar` 产物的 JAR；
     4. 对 `RestAreaAttackMixin`、`RestAreaAttackActionMixin` 和两项休息区状态 Mixin，逐项核对导出的目标类及处理器名称和描述符。缺少目标导出或处理器即失败；
     5. 从运行目录唯一包含 `GameUtils` 的 SRE JAR 检查原生钩子。已有转换后导出的类优先检查导出，未被 Mixin 处理的原生类允许直接读已安装的重映射字节码。`@WrapMethod` 移动的方法体只接受 `<原名>$mixinextras$wrapped$<数字>` 形式的私有方法，且须保留同描述符、同静态性的原入口。击杀与复活还要核对具体事件字段，防止同类回调掩盖遗漏。

Step 2 生产字节码验证覆盖 **57 处原生调用和 5 个转换后的 Mixin 处理器**。这是调用点与处理器的检查数。仍须单独核验开局失败回滚、休息玩家复活、技能定向和结算重入等实际行为。

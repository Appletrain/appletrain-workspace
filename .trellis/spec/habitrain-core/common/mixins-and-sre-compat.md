# Mixins & SRE Compatibility (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/resources/habitrain_core*.mixins.json`、`src/main/java/com/habitrain/core/mixin/HabiMixinPlugin.java`、`game/sre/mixin/SkillTargetGuardServerMixin.java`、`src/test/java/com/habitrain/core/mixin/S8MixinOwnershipTest.java`、`game/sre/mixin/SafetyMixinInjectionPointTest.java`、`verification/{ProductionMixinVerifier,ProductionMixinVerifierTest}.java`。

---

## 1. 四份 Mixin 清单（总计 232 项，全部 `required: true`）

`fabric.mod.json` 注册四份 Mixin 配置，**全部**开启 `"required": true`、`"compatibilityLevel": "JAVA_21"`、`"defaultRequire": 1` 并共用 `com.habitrain.core.mixin.HabiMixinPlugin`：

| 清单文件 | 声明键 / Package | 数量 | 主要功能域 |
| --- | --- | ---: | --- |
| `habitrain_core.mixins.json` | `mixins` / `com.habitrain.core.game.sre.mixin` | **112** | 回放录制/服务端音效/`ReplayColdPortMultiplexMixin` · 角色替换/绑定道具/躯体锁定/无人机电池 · 七宗罪/七美德（含 `HumilityTaskCompleteMixin`、`TemperanceShopMixin`、`VirtueEffectImmunityMixin`）· 地图扫描/任务索引/小游戏 · 角色扩展/抽选/商店/皮肤文本 · `SkillTargetGuardServerMixin$*`（11 个内部类） |
| `habitrain_core.guards.mixins.json` | `mixins` / `com.habitrain.core.game.sre.mixin` | **11** | 安全护栏：`GenerateTaskMixin`、`MeleeImmuneKillMixin`、`OutOfGameKillMixin`、`PlayerJoinUtilsMixin`、`RestAreaKillMixin`、`RestAreaAttackMixin`、`RestAreaAttackActionMixin`、`SRERepairModeProtectMixin`、`SRERepairGameWorldTickMixin`、`SRERepairResetPlayerMixin`、`SRERepairTeamJoinMixin` |
| `habitrain_core.rest_area.mixins.json` | `mixins` / `com.habitrain.core.mixin.rest` | **1** | 淘汰休息区复活握手与玩家状态（`RestAreaServerPlayerMixin`） |
| `habitrain_core.client.mixins.json` | `client`（`environment: client`） / `com.habitrain.core.client.mixin` | **108** | 人偶裁缝/角色道具 · 无人机视角/输入/HUD · 回放展板/POV/导出/语音 · 移动场景/渲染/透视 · 标题/动效启动与三幕进服 · 车票背包/商店/菜单注入 · `SkillTargetGuardClientMixin${ClientAbility,Pointer}` |

---

## 2. `HabiMixinPlugin` 与受管包红线

来源：`src/main/java/com/habitrain/core/mixin/HabiMixinPlugin.java`（同时实现 `IMixinConfigPlugin` 与 `IMixinErrorHandler`）：

1. **绝不在 Mixin 插件或早于入口加载的 Mixin 类中引用 `HabiTrainCore`**：
   - `HabiMixinPlugin` 必须持有独立 `LoggerFactory.getLogger("habitrain_core")`；引用 `HabiTrainCore` 会在 Mixin apply 阶段过早触发静态 `SoundEvent` 初始化导致崩服。
2. **可选兼容目标按需跳过**：
   - `shouldApplyMixin(targetClassName, mixinClassName)` 仅当 `targetClassName` 以 `dev.doctor4t.trainmurdermystery.` 或 `org.agmas.harpymodloader.` 开头**且** classpath 缺少对应 `.class` 资源时返回 `false`；其余目标全部强制参与注入。
3. **归属精确判定与不吞错（`S8MixinOwnershipTest`）**：
   - `onPrepareError` / `onApplyError` 优先按 `mixin.getClassName().startsWith("com.habitrain.core.")` 判归属（`IMixinInfo == null` 时回退比对 4 份配置名），**绝不**按 `targetClassName` 误判劫持第三方 Mod 错误；仅记日志并原样返回 `ErrorAction`，保留 `required: true` 快速失败语义。
4. **受管 Mixin 包纯净原则**：
   - 禁止将普通工具类、渲染辅助类或 `IMixinConfigPlugin` 放入受管 Mixin 包（`game.sre.mixin`、`client.mixin`、`mixin.rest`）；严禁在 `@Mixin` 类内定义非 `private` 的 `static` 工具方法（会触发 `InvalidMixinException`）。

---

## 3. `SkillTargetGuardServerMixin` 非定向技能防误吞约定

- `SkillTargetGuardServerMixin$RoleSkillGate` 在 `RoleSkill.beginUse` 的 `HEAD` 拦截指向受保护/休息区目标的技能。
- 当 `target != null` 命中 `SkillTargetGuardApi.isServerTargetBlocked` 时，必须调用 `habitrain$requiresTarget(player, slot, shifted)` 检查该技能是否为定向技能（校验 `RoleSkill.getDefinitions(role)` 的 `withTarget()` 及 `EXAMPLER_ID`/`IMITATOR_ID`）：
  - 定向技能 → 返回 `false` 拦截；
  - 非定向/自施放技能 → 以 `target = null` 重新调用 `RoleSkill.beginUse(...)`，避免准星扫过受保护目标时吞掉自身技能。

---

## 4. 上游资源覆写与双层语言补丁

- **根目录 `assets/` 显式打包**：`mods/habitrain-core/assets/starrailexpress/lang/{en_us,zh_cn}.json` 位于仓库根目录而非 `src/main/resources/`，`build.gradle` 的 `processResources` 显式将其打入 JAR 的 `assets/`。
- **内置强制启用资源包**：`HabiTrainCoreClient#onInitializeClient` 注册 `ResourceManagerHelper.registerBuiltinResourcePack("habitrain_core:language_fixes", ALWAYS_ENABLED)`（位于 `src/main/resources/resourcepacks/language_fixes`），返回 `false` 直接抛 `IllegalStateException`，确保覆写文本压过上游 SRE 语言文件。
- 修改上游文本覆写时需同时核对根目录 `assets/starrailexpress/lang/` 与 `src/main/resources/resourcepacks/language_fixes/`。

---

## 5. 两级 Mixin 验收（静态预检 + 生产字节码导出校验）

1. **命名环境静态预检（随 `./gradlew build --no-daemon` 自动执行）**：
   - `SafetyMixinInjectionPointTest`：核验 `guards.mixins.json` 与 `rest_area.mixins.json` 全部 `@Inject` / `@Redirect` 注入点（`require != 0`、`slice == null`）。
   - `DroneClientMixinContractTest`：ASM 核验无人机/道具服务端与客户端 Mixin 注册完整且 `@Shadow`/注入目标字节码存在。
2. **生产重映射字节码校验（`ProductionMixinVerifier`）**：
   - `build.gradle` 提供 `s0Server` / `s0Client` 调试配置（开启 `-Dmixin.debug.export=true`）与 `verifyProductionMixins` 任务：
     ```bash
     cd mods/habitrain-core
     ./gradlew verifyProductionMixins -Ps0RuntimeDir=<isolated-run-dir> -Ps0Dedicated=false --no-daemon
     ```
   - 四条硬门禁（`ProductionMixinVerifierTest` 守卫，严禁把未导出文件当作通过）：
     1. `-Ps0Dedicated=true` 时扫描运行目录 `mods/`，若 `starrailexpress` 依赖 `modmenu` 但只装了 client-only `modmenu`，立即失败；
     2. 强检 `<runtimeDir>/.mixin.out/class` 存在；
     3. 强检 `<runtimeDir>/mods/` 中恰好存在 1 个 SHA-256 精确匹配当前 `remapJar` 产物的 JAR；
     4. 逐项检查 `guards.mixins.json`、`rest_area.mixins.json` 及关键生命周期/任务索引 Mixin 是否真实落入导出 `.class` 字节码。

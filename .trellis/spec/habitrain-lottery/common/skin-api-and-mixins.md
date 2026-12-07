# Skin API & Mixin Guardrails (`habitrain-lottery`)

> 源码与文档依据：`mods/habitrain-lottery/build.gradle`、`src/main/java/com/habitrain/lottery/mixinplugin/HabiLotteryMixinPlugin.java`、`src/main/resources/habitrain_lottery*.mixins.json`、`docs/architecture-guardrails.md`、`src/test/java/com/habitrain/lottery/mixin/{MixinPackagePurityTest,AccountCoinRewardMixinsTargetTest}.java`。

---

## 1. 独立皮肤组件零上游依赖铁律（`verifyIndependentSkins`）

`habitrain_lottery` 提供完全独立于上游 SRE 的皮肤目录（API v3）、特效/音效/卡片文字（API v1）：

- **构建期双重硬校验**（`build.gradle` 的 `verifyIndependentSkins`，挂接在 `check` 上）：
  - 扫描 `src/main/java/com/habitrain/lottery/{api/skin,skin}/**/*.java` 源码与编译后的 `.class` 常量池（`CONSTANT_Utf8`），**严禁**任何 import、全限定名、方法描述符或字段类型引用以下前缀：
    - `io.wifi.*`
    - `org.agmas.*`
    - `pro.fazeclan.*`
    - `net.exmo.sre.*`
    - `dev.doctor4t.*`
  - 禁止在 `src/main/resources/` 出现已退役路径：`assets/starrailexpress`、`assets/itemskins`、`data/habitrain_lottery/defaults/skins.json`、`data/habitrain_lottery/defaults/skins_list.txt`。
- 与 SRE / Core 的桥接逻辑必须放在 `com.habitrain.lottery.bridge` 或 `mixin`，严禁渗入 `api/skin` 或 `skin`。
- 扩展皮肤按提供方 mod ID 字典序调用 `habitrain_lottery_skins` 入口点，单扩展异常触发 `SkinRegistrationTransaction` 原子回滚，确保双端皮肤整数 ID 序列一致。

---

## 2. Mixin 受管包零普通类铁律（`MixinPackagePurityTest`）

- **规则**：凡在 `habitrain_lottery.mixins.json`（`com.habitrain.lottery.mixin`）或 `habitrain_lottery.client.mixins.json`（`com.habitrain.lottery.mixin.client`）声明为 `"package"` 的包及其所有子包，运行期完全由 Sponge `MixinTransformer` 接管。
- **严禁**放入任何非 `@Mixin` 普通工具类、常量类、数据类、内部 `$` 辅助类或 `IMixinConfigPlugin`（`HabiLotteryMixinPlugin` 独立置于 `com.habitrain.lottery.mixinplugin`）。
- **原因**：JUnit 单测不挂载 `MixinTransformer`，违规类会单测全绿却在真实启动时立刻抛出 `IllegalClassLoadError` 崩服。
- **自动化守卫**：`MixinPackagePurityTest` 同时核验两份 JSON 清单、源码树与编译产物，并验证 `RolePoolVisibility` 委托 Core `RoleVisibilityApi.filterVisible`。

---

## 3. Mixin 非致命降级策略与 25 个 Common Mixin

两份 Mixin 清单均声明 `"required": false`，由 `HabiLotteryMixinPlugin`（同时实现 `IMixinConfigPlugin` 与 `IMixinErrorHandler`）统一兜底：

1. **己方 Mixin 失败只降级不崩服**：
   - `onPrepareError` 按配置前缀 `habitrain_lottery`、`onApplyError` 按类名前缀 `com.habitrain.lottery.` 判归属。
   - 失败时 `LOGGER.error(...)` 打出完整堆栈并返回 **`ErrorAction.WARN`**（**严禁**改为 `ErrorAction.ERROR`——在 Sponge Mixin 中 `ERROR` 代表致命终止启动）。
2. **绝不干预其他模组**：非 `habitrain_lottery` 归属的错误原样返回传入的 `action`。
3. **25 个 Common Mixin 分组（`habitrain_lottery.mixins.json`）**：
   - 访问器（1）：`StoredUserEntryAccessor`
   - 对局记录与经济记账（14）：`MatchRecordStoreMixin`、`MatchRecordServiceMixin`、`MatchRecordNetworkMixin`、`GameReplayManagerDetailMixin`、`ShopCoinLedgerMixin`、`TaskCoinRecordMixin`、`MinigameTaskRecordMixin`、`NaturalEconomyRecordMixin`、`MagnateIncomeRecordMixin`、`AccountantIncomeRecordMixin`、`AvariciousIncomeRecordMixin`、`ModifierEffectsRecordMixin`、`KillCoinRecordMixin`、`GoldPickupRecordMixin`
   - 角色卡/进度/每日任务（5）：`BackpackManagerMixin`、`FactionCardTypeRoleIdMixin`、`ProgressionDataManagerMixin`、`DailyTaskProgressionMixin`、`MurderFactionCardRefundMixin`
   - 称号/铭牌（4）：`NameTagInventoryPersistMixin`、`NameTagGenerateLiteralMixin`、`NameTagSyncVisibilityMixin`、`ServerPlayerTabTitleMixin`
   - 皮肤爆炸特效（1）：`GrenadeImpactEffectMixin`（目标 `io.wifi.starrailexpress.content.entity.GrenadeEntity`）
4. **字节码目标守卫**：改动上述 Mixin 或升级上游 SRE/Core 后，必须通过 `AccountCoinRewardMixinsTargetTest` 与 `MatchDetailRecordMixinsTargetTest`（均直接校验 Maven 解析的上游 JAR 字节码）。

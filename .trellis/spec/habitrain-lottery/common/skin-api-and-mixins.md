# Skin API & Mixin Guardrails (`habitrain-lottery`)

> 源码与文档依据：`mods/habitrain-lottery/build.gradle`、`src/main/java/com/habitrain/lottery/mixinplugin/HabiLotteryMixinPlugin.java`、`src/main/resources/habitrain_lottery*.mixins.json`、`docs/architecture-guardrails.md`、`src/test/java/com/habitrain/lottery/{guardrails/MixinPackagePurityTest,mixin/AccountCoinRewardMixinsTargetTest}.java`。

---

## 1. 独立皮肤组件零上游依赖铁律（`verifyIndependentSkins`）

`habitrain_lottery` 提供完全独立于上游 SRE 的皮肤目录（API v3）、特效/音效/卡片文字（API v1）：

- **构建期双重硬校验**（`build.gradle` 的 `verifyIndependentSkins`，挂接在 `check` 上）：
  - 扫描 `src/{api,main}/java/com/habitrain/lottery/{api/skin,skin}/**/*.java` 源码与编译后的 `.class` 常量池（`CONSTANT_Utf8`），**严禁**任何 import、全限定名、方法描述符或字段类型引用以下前缀：
    - `io.wifi.*`
    - `org.agmas.*`
    - `pro.fazeclan.*`
    - `net.exmo.sre.*`
    - `dev.doctor4t.*`
  - 禁止在 `src/main/resources/` 出现已退役路径：`assets/starrailexpress`、`assets/itemskins`、`data/habitrain_lottery/defaults/skins.json`、`data/habitrain_lottery/defaults/skins_list.txt`。
- 与 SRE / Core 的桥接逻辑必须放在 `com.habitrain.lottery.bridge` 或 `mixin`，严禁渗入 `api/skin` 或 `skin`。
- `SkinStateCoordinator` 每刻检查背包。仅对已核验的原版 1.21.1 背包和标准 36/4/1 分区使用连续槽号索引。背包子类、分区类型或大小变化时继续调用 `getItem`。更换整合包或新增改变原版取槽语义的 Mixin 时，须先复测新旧指纹。未核验时可用 `-Dhabitrain.perf.skin.legacy=true` 回到逐槽路径。诊断参数 `-Dhabitrain.perf.skin=true` 会逐刻打印汇总，正式计时关闭。
- 扩展皮肤按提供方 mod ID 字典序调用 `habitrain_lottery_skins` 入口点，单扩展异常触发 `SkinRegistrationTransaction` 原子回滚，确保双端皮肤整数 ID 序列一致。

---

## 2. Mixin 受管包零普通类铁律（`MixinPackagePurityTest`）

- **规则**：凡在 `habitrain_lottery.mixins.json`（`com.habitrain.lottery.mixin`）或 `habitrain_lottery.client.mixins.json`（`com.habitrain.lottery.mixin.client`）声明为 `"package"` 的包及其所有子包，运行期完全由 Sponge `MixinTransformer` 接管。
- **严禁**放入任何非 `@Mixin` 普通工具类、常量类、数据类、内部 `$` 辅助类或 `IMixinConfigPlugin`（`HabiLotteryMixinPlugin` 独立置于 `com.habitrain.lottery.mixinplugin`）。
- **原因**：JUnit 单测不挂载 `MixinTransformer`，违规类会单测全绿却在真实启动时立刻抛出 `IllegalClassLoadError` 崩服。
- `guardrails/MixinPackagePurityTest` 同时核验两份 JSON 清单、源码树与编译产物，要求两份清单的 `injectors.defaultRequire >= 1`，并验证 `RolePoolVisibility` 委托 Core `RoleVisibilityApi.filterVisible`。
- `habitrain_lottery.accesswidener` 开放原版 `StoredUserEntry.getUser()`、`GameProfileCache.GameProfileInfo` 与 `profilesByName`、`profilesByUUID`。`ProfileCacheLookup` 按在线名单、白名单、内存索引的顺序查找，未命中返回空值。禁止回退到 `GameProfileCache.get(String)`，避免在服务端主线程发起阻塞式网络请求。

---

## 3. Mixin 非致命降级策略与事件边界

两份 Mixin 清单均声明 `"required": false`，由 `HabiLotteryMixinPlugin`（同时实现 `IMixinConfigPlugin` 与 `IMixinErrorHandler`）统一兜底：

1. **己方 Mixin 失败只降级不崩服**：
   - `onPrepareError` 按配置前缀 `habitrain_lottery`、`onApplyError` 按类名前缀 `com.habitrain.lottery.` 判归属。
   - 失败时 `LOGGER.error(...)` 打出完整堆栈并返回 **`ErrorAction.WARN`**（**严禁**改为 `ErrorAction.ERROR`——在 Sponge Mixin 中 `ERROR` 代表致命终止启动）。
2. **绝不干预其他模组**：非 `habitrain_lottery` 归属的错误原样返回传入的 `action`。
3. Common 清单为空。[5 个客户端 Mixin](../client/state-isolation-and-ui.md) 只适配原版类。称号、手雷、阵营卡、进度与战绩由上游扩展点分发。
4. `MatchDetailRecorder` 在 `BALANCE_COMMITTED` 读取实际差额和最终余额。购买与任务完成事件只增加次数，免费购买也计数。角色重置前冻结，写入战绩后清理，回放回滚需恢复同一检查点。
5. 改动结算后运行 `MatchDetailRecorderTest` 覆盖全部 13 类交易，并在完整客户端核对持久化战绩的 `ECON_SUMMARY`。保留 Maven 字节码测试，核对上游事件入口和回调顺序。

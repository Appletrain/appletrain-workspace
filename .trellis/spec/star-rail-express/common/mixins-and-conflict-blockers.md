# Mixins & Conflict Blockers (`star-rail-express`)

> 源码依据：`mods/star-rail-express/src/main/resources/*.mixins.json`、`src/main/java/io/wifi/{WatheBlocker,WatheMixinBlocker,SodiumExtraLightOptionMixinBlocker}.java`、`io/wifi/starrailexpress/compat/SREMixinPlugin.java`、`org/agmas/noellesroles/client/NRMixinPlugin.java`。

---

## 1. 五份 Mixin 配置总览

以 `fabric.mod.json` 实际引用的配置为准。5.1.0 共 160 项，双端 68 项、客户端 92 项，全部为 `required: true`、`defaultRequire: 1`。条件插件是否在当前运行环境启用某项，不影响清单计数。

| 配置文件 | Package | Compat | Plugin | 数量（Common / Client） | 关键作用域 |
| --- | --- | :---: | --- | :---: | --- |
| `starrailexpress.mixins.json` | `io.wifi.starrailexpress.mixin` | `JAVA_21` | `SREMixinPlugin` | 41 / 55 | `NetworkStatisticsMixin`、实体区块快速路径、登录版本与白名单、Sodium/SodiumExtra/Carpet 兼容、客户端操作限制与光照 |
| `noellesroles.mixins.json` | `org.agmas.noellesroles.mixin` | `JAVA_21` | `NRMixinPlugin` | 20 / 24 | 角色、时停、词条、皮肤、LambDynLights 与 Exposure 兼容 |
| `stupid_express.mixins.json` | `pro.fazeclan.river.stupid_express.mixin` | `JAVA_21` | 无 | 2 / 4 | 过敏者、双重人格输入阻断和客户端视角 |
| `starrailexpress_exmo.mixins.json` | `net.exmo.mixin` | `JAVA_21` | `SREMixinPlugin` | 0 / 5 | Iris 重载、夜视、资源包重载、音量、窗口标题 |
| `wathe_blocker.mixins.json` | `io.wifi.mixins` | `JAVA_17` | 无 | 5 / 4 | Wathe 类、组件与模型层屏蔽，`CCAHttpBlocker`、`CCAWatheBlockMixin` 与 MixinSquared `@TargetHandler` 实体 CCA 条件 tick 抑制 |

**与 5.0.0 对照**　原六份清单共 269 项。同仓自注入由 63 处降至 0，按目标类是否位于同一个成品 JAR 判定，涵盖同仓不同根包。原 `harpymodloader.mixins.json` 的断线权重清理转入 `PlayerConnectionHooks`，`/kill` 由 `SRECommandRegister` 通过 Fabric 命令注册事件处理。角色面板走 `BuiltinInventoryPanels`，内置介绍层遵守 `ClientUiFeatureFlags`，角色、战斗和结算扩展见[引擎扩展边界](./architecture-and-subsystems.md)。

第四步将相同侧、相同目标、同优先级的输入、声音、渲染和角色处理器按目标归并。类数按配置计，原有处理方法可能仍在同一个适配器中。修改切片、表达式或条件插件时，检查 Knot 对生产包的类转换，并用完整开发客户端覆盖音效、光照、手持物和背包。

### CCA 发送与统计边界

`ComponentKey.syncWith` 必须由原生 CCA 执行。旧 `CCASyncSatMixin` 已移除，不得在 `HEAD` 取消后重做判断、写包、断连或释放。CCA 6.1.1 缺必选通道立即断连；6.1.3 经 `MinecraftServer.tell` 调度。缺可选通道、空载荷和拒绝同步均不计组件发送；零字节有效包计 1 包 0 字节。

`NetworkStatisticsMixin` 在 `Connection.sendPacket(Packet, PacketSendListener, boolean)`（1.21.1 intermediary `method_10764`）用非取消的 `require=0` 观察 `ComponentUpdatePayload`。只在统计开启时读取 `buf().readableBytes()`，通用二参 `send` 跳过该载荷。统计异常或采集点失配只能丢明细，不能改动缓冲区、回调或原生同步。`ComponentSyncGameTest` 用内存连接核对接收者、字节、一次释放、统计开关、统计异常与断连时机；默认使用 CCA `6.1.3` 跑 `./gradlew runServer -PlifecycleGameTest --no-daemon`。独立服对照旧版本时才追加 `-Pcca_version=6.1.1`。

## 2. 冲突阻断器与条件 Mixin 插件（排查启动/兼容冲突必查）

1. **`io.wifi.WatheBlocker`（`preLaunch` 入口）**：
   - 通过反射接管 Fabric Knot 类加载器的 `MixinTransformer#transformClassBytes`，用 ASM 剥离全部 `dev.doctor4t.wathe.*` 类的 `<clinit>`（**白名单保留**：`WatheModelLayers`、`Wathe` 与 `dev.doctor4t.wathe.util.*`）。
   - 清空 `wathe` 的 `entrypoints`、`accessWidener` 及 `custom` 中的 `loom:injected_interfaces` 与 `cardinal-components`。
   - **含义**：整合包虽保留 `wathe-1.3.2.jar` 满足依赖与资源/工具类引用，但 Wathe 原生运行期逻辑与 CCA 已被 SRE 完整接管；下游绝不可假设 Wathe 自身 entrypoint 或 CCA 会初始化。
2. **`io.wifi.WatheMixinBlocker`（`mixinsquared` `MixinCanceller`）**：
   - 取消所有类名前缀为 `dev.doctor4t.wathe` 的 Mixin。
3. **`io.wifi.SodiumExtraLightOptionMixinBlocker`（`mixinsquared` `MixinCanceller`）**：
   - 取消 Sodium Extra 的 `MixinLevelLightEngine` 以及所有含 `sodiumextra.mixin.fog` / `sodiumextra.mixin.render.entity` 的 Mixin（避免与 SRE 停电/真黑夜及实体渲染冲突）。
4. **`io.wifi.starrailexpress.compat.SREMixinPlugin`（`IMixinConfigPlugin`）**
   - 两份配置共同引用此插件。插件类必须位于受管 Mixin 包外，避免运行时触发 `IllegalClassLoadError`。
   - 未装对应模组时自动禁用 `compat.sodium_extra`、`compat.sodium.`/`net.exmo.mixin.client.side`、`compat.carpet`。
   - **装有 Lithium 时自动禁用** `.EntitySectionStorageFastMixin` 与 `.EntitySectionFastMixin`，避免与 Lithium 实体区块优化冲突。
5. **`NRMixinPlugin`（`IMixinConfigPlugin`）**：
   - 未装 `lambdynlights` 时自动禁用 `*LamBugFix`。

---

## 3. 写下游 Mixin 注入 L1 时的注意点

- 从工作区根目录执行 `python3 scripts/check_mixin_ratchet.py --workspace . --phase 1 --mod star-rail-express`。原版访问优先用公开接口，其余需求见[访问权限与依赖约束](./architecture-and-subsystems.md)。
- 先直接查阅 `mods/star-rail-express/src/main/java` 核实目标方法描述符与继承链，勿凭旧 4.x 经验猜测。
- 留意热点碰撞/规则路径（`CollisionPerformanceOptimizationTest` 要求热点路径零 `Stream#anyMatch`）与 `CCAManager` 条件 tick 抑制逻辑。
- 下游若使用 `@Pseudo` 注入 SRE 类（如 `habitrain-skins`），编译期消费 `:dev` classifier 并确保涉及原版参数类型的方法级 `@Inject` 显式标 `remap = true`。

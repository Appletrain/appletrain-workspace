# Mixins & Conflict Blockers (`star-rail-express`)

> 源码依据：`mods/star-rail-express/src/main/resources/*.mixins.json`、`src/main/java/io/wifi/{WatheBlocker,WatheMixinBlocker,SodiumExtraLightOptionMixinBlocker}.java`、`io/wifi/starrailexpress/mixin/SREMixinPlugin.java`、`org/agmas/noellesroles/client/NRMixinPlugin.java`。

---

## 1. 六份 Mixin 配置总览（全部 `required: true`）

| 配置文件 | Package | Compat | Plugin | 数量（Common / Client） | 关键作用域 |
| --- | --- | :---: | --- | :---: | --- |
| `starrailexpress.mixins.json` | `io.wifi.starrailexpress.mixin` | `JAVA_21` | `SREMixinPlugin` | 44 / 59 | `NetworkStatisticsMixin`（只读组件发送统计）、空间/实体区块快速路径、登录版本与白名单、箱庭剔除与 Sodium/SodiumExtra/Carpet 兼容、11 项客户端操作/调试限制、真黑夜光照 |
| `noellesroles.mixins.json` | `org.agmas.noellesroles.mixin` | `JAVA_21` | `NRMixinPlugin` | 69 / 75 | 角色专属 Mixin、时停（`time_stop.*`）、词条、皮肤覆写、`LamBugFix`（LambDynLights）、Exposure 兼容 |
| `stupid_express.mixins.json` | `pro.fazeclan.river.stupid_express.mixin` | `JAVA_21` | *(无)* | 5 / 7 | 过敏者、亡命徒、守密人、任务大师（目标 `RoleMethodDispatcher`）、双重人格输入阻断与客户端视角 |
| `harpymodloader.mixins.json` | `org.agmas.harpymodloader.mixin` | `JAVA_21` | *(无)* | 1 / 0 | `PlayerWeightResetMixin`（`PlayerList` 断线清理） |
| `starrailexpress_exmo.mixins.json` | `net.exmo.mixin` | `JAVA_21` | `SREMixinPlugin` | 0 / 5 | Iris 重载、夜视、资源包重载、音量、窗口标题 |
| `wathe_blocker.mixins.json` | `io.wifi.mixins` | `JAVA_17` | *(无)* | 6 / 7 | Wathe 类/组件/模型层屏蔽、`/kill` 权限覆写、`CCAHttpBlocker`（拦截 `datasync` HTTP 请求）、`CCAWatheBlockMixin`、基于 MixinSquared `@TargetHandler` 的实体 CCA 条件 tick 抑制（`CCAManager`） |

---

### CCA 发送与统计边界

`ComponentKey.syncWith` 必须由原生 CCA 执行。旧 `CCASyncSatMixin` 已移除，不得在 `HEAD` 取消后重做判断、写包、断连或释放。CCA 6.1.1 缺必选通道立即断连；6.1.3 经 `MinecraftServer.tell` 调度。缺可选通道、空载荷和拒绝同步均不计组件发送；零字节有效包计 1 包 0 字节。

`NetworkStatisticsMixin` 在 `Connection.sendPacket(Packet, PacketSendListener, boolean)`（1.21.1 intermediary `method_10764`）用非取消的 `require=0` 观察 `ComponentUpdatePayload`。只在统计开启时读取 `buf().readableBytes()`，通用二参 `send` 跳过该载荷。统计异常或采集点失配只能丢明细，不能改动缓冲区、回调或原生同步。`ComponentSyncGameTest` 用内存连接核对接收者、字节、一次释放、统计开关、统计异常与断连时机；两版均跑 `runServer -PlifecycleGameTest`，Core 联调用 `-Pcca_version=6.1.3`。

## 2. 冲突阻断器与条件 Mixin 插件（排查启动/兼容冲突必查）

1. **`io.wifi.WatheBlocker`（`preLaunch` 入口）**：
   - 通过反射接管 Fabric Knot 类加载器的 `MixinTransformer#transformClassBytes`，用 ASM 剥离全部 `dev.doctor4t.wathe.*` 类的 `<clinit>`（**白名单保留**：`WatheModelLayers`、`Wathe` 与 `dev.doctor4t.wathe.util.*`）。
   - 清空 `wathe` 的 `entrypoints`、`accessWidener` 及 `custom` 中的 `loom:injected_interfaces` 与 `cardinal-components`。
   - **含义**：整合包虽保留 `wathe-1.3.2.jar` 满足依赖与资源/工具类引用，但 Wathe 原生运行期逻辑与 CCA 已被 SRE 完整接管；下游绝不可假设 Wathe 自身 entrypoint 或 CCA 会初始化。
2. **`io.wifi.WatheMixinBlocker`（`mixinsquared` `MixinCanceller`）**：
   - 取消所有类名前缀为 `dev.doctor4t.wathe` 的 Mixin。
3. **`io.wifi.SodiumExtraLightOptionMixinBlocker`（`mixinsquared` `MixinCanceller`）**：
   - 取消 Sodium Extra 的 `MixinLevelLightEngine` 以及所有含 `sodiumextra.mixin.fog` / `sodiumextra.mixin.render.entity` 的 Mixin（避免与 SRE 停电/真黑夜及实体渲染冲突）。
4. **`SREMixinPlugin`（`IMixinConfigPlugin`）**：
   - 未装对应模组时自动禁用 `compat.sodium_extra`、`compat.sodium.`/`net.exmo.mixin.client.side`、`compat.carpet`。
   - **装有 Lithium 时自动禁用** `.EntitySectionStorageFastMixin` 与 `.EntitySectionFastMixin`，避免与 Lithium 实体区块优化冲突。
5. **`NRMixinPlugin`（`IMixinConfigPlugin`）**：
   - 未装 `lambdynlights` 时自动禁用 `*LamBugFix`。

---

## 3. 写下游 Mixin 注入 L1 时的注意点

- 先直接查阅 `mods/star-rail-express/src/main/java` 核实目标方法描述符与继承链，勿凭旧 4.x 经验猜测。
- 留意热点碰撞/规则路径（`CollisionPerformanceOptimizationTest` 要求热点路径零 `Stream#anyMatch`）与 `CCAManager` 条件 tick 抑制逻辑。
- 下游若使用 `@Pseudo` 注入 SRE 类（如 `habitrain-skins`），编译期消费 `:dev` classifier 并确保涉及原版参数类型的方法级 `@Inject` 显式标 `remap = true`。

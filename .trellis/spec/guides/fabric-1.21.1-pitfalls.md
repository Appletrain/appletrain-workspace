# Fabric 1.21.1 Common Pitfalls（跨模组高频踩坑库）

> 汇总团队在 `star-rail-express`、`habitrain-*` 与 `paths-role` 开发中已实证的高频坑点；任何人踩到新的通用坑，都应补充到这里。

---

## 1. 服务端 / 客户端类隔离（`NoClassDefFoundError`）

- **硬红线**：物理服务端（Dedicated Server）不存在 `net.minecraft.client.*` 等客户端类。所有客户端逻辑必须隔离在 `client` 入口点、显式客户端包或由客户端初始化期注入的回调槽中，不得被 `main` / 服务端路径直接静态引用。
- **`@Environment(EnvType.CLIENT)` 的 Lambda 陷阱**：
  - 标注在方法上的 `@Environment(EnvType.CLIENT)` 不会自动继承到编译器生成的 `lambda$...` 合成方法；若方法体内 Lambda 引用了客户端类，专用服加载或字节码扫描时仍会触发 `NoClassDefFoundError`（`PathsRoleAuditTest` 与 `SREDlcCodeReviewRegressionTest` 均自动拦截此问题）。
  - **正确做法**：把客户端引用彻底移到独立的客户端类，或采用 `PathsRoleModClient` 的静态回调注入模式。
- **公共客户端 API 门面谨慎标 `@Environment(EnvType.CLIENT)`**：若客户端门面类型签名可能被公共代码引用（如 `RoleStateClientApi`、`RoleActionClientApi`、`RoleScreenClientApi`），类本身不标 `@Environment`，而在 `instance()` 处检测环境并快失败。
- **可选软依赖隔离**：消费可选模组（如 `habitrain_core`、`iris`、`firstperson`、`skinlayers3d`）时，先判 `FabricLoader.getInstance().isModLoaded(...)`，再将直接引用该模组符号的代码放进独立的静态内部类（如 `HabiCoreTargetGuardCompat$Impl`、`McsKnifeAnimation$UpstreamCharge`）或纯反射，防止类验证阶段崩溃。

---

## 2. Mixin 工程红线

- **`required: true` 零容忍**：`star-rail-express`（6 份）、`habitrain-core`（4 份）、`habitrain-skins` 公共配置与 `paths-role` 主配置均启用了 `required: true`，任何注入点失效都会导致启动直接崩溃。改动 Mixin 后必须做构建检查 + 生产重映射/真实运行验证。
- **`ErrorAction.ERROR` 不是“打错误日志”**：在 Sponge Mixin `IMixinErrorHandler` 中，`ErrorAction.ERROR` 表示**致命终止启动**；若策略是优雅降级（如 `HabiLotteryMixinPlugin`），应先 `LOGGER.error(...)` 再返回 `ErrorAction.WARN`，且严禁改变非己方模组的 `ErrorAction`。
- **禁止将非 `@Mixin` 普通类放入 Mixin 受管包**：受管 `"package"` 下只放 `@Mixin` 类与 `@Accessor`/`@Invoker` 接口，普通工具类、`IMixinConfigPlugin` 必须放包外，且不要在 `@Mixin` 类内放非 `private` `static` 工具方法（JUnit 单测不挂 `MixinTransformer`，上线才会瞬间 `IllegalClassLoadError` 崩服）。
- **禁止在 Mixin Plugin / 早期 Mixin 中触发主类静态初始化**：例如 `HabiMixinPlugin` 与 `ReplayColdPortMultiplexMixin` 绝不能引用 `HabiTrainCore`，防止过早触发 `SoundEvent` / 注册表 `<clinit>`。
- **渲染方法慎在 `HEAD` 直接 `ci.cancel()`**：如 `CustomHeadLayerMixin` 若在 `HEAD` 取消会跳过 `pose.popPose()` 污染全局矩阵，应使用 MixinExtras `@WrapOperation` 仅包裹目标调用。
- **`@Pseudo` 目标含原版参数类型时显式标 `remap = true`**：类级 `@Mixin(targets = "...", remap = false)` 下，若 `@Inject` 描述符包含 `Lnet/minecraft/...;`，方法级必须加 `remap = true`，并用生产重映射校验脚本核验无明文 `Lnet/minecraft/world/` 残留。
- **留意 L1 `WatheBlocker` 屏蔽**：`star-rail-express` 在 `preLaunch` 剥离了绝大多数 `dev.doctor4t.wathe.*` 的 `<clinit>`、entrypoint 与 CCA，并经 `WatheMixinBlocker` 取消所有 Wathe Mixin；写针对 SRE/Wathe 的 Mixin 前务必先查 `mods/star-rail-express/src/main/java`。

---

## 3. 玩家职业数据与网络同步（`RoleData` / `SparseRoleSlotKey` vs CCA）

- **SRE 5.0 优先 `RoleData`，次选 `SparseRoleSlotKey`，少增独立 CCA**：
  - `RoleData`：通过 `SRERole#setRoleData(MyRoleData::new)` 绑定，便捷基类在 **`io.wifi.starrailexpress.api.impl.SimpleRoleData`**（注意：`mods/star-rail-express/CreateExtention.md` 误写为 `api.data.SimpleRoleData`）；读取用 `RoleData.getNullable(...)` / `RoleData.getOptional(...)`。
  - `SparseRoleSlotKey`：双端初始化均需预加载静态键；**高频坑点**——`get(player)` 与 `maybeGet(player)` 在槽位缺失时会**隐式分配并插入槽位**，只读查询必须用 `getNullable(player)` 或 `maybePeek(player)`。
- **拒绝每秒高频同步冷却**：严禁每 tick / 每秒全量发包同步 `cooldown--`；推荐记录目标游戏刻 `level.getGameTime() + durationTicks` 仅在触发和状态变化时同步（必须同步倒计时时降频至约每 10 秒）。
- **C2S 服务端权威与线缆防 OOM**：
  - 所有 C2S 接收器必须切回服务端主线程，先做权限/存活/限流校验再解析或执行；
  - 字节数组/字符串解码在 `new byte[len]` 之前必须同时校验 `len <= MAX` 且 `len <= buf.readableBytes()`（防止截断超大包 OOM）。
- **S2C 连接代次校验**：客户端收包切回渲染线程后先核对当前 `ClientPacketListener` 仍与收包连接一致且已连接，防止切服/退服瞬间 NPE 或污染新会话。

---

## 4. SRE 角色、商店、HUD 与翻译键约定

- **角色商店抗 `customEntries.clear()`**：上游 `RoleShopHandler#shopRegister()` 在初始化与 `SERVER_STARTED` 均会清空/重建 `ShopContent.customEntries` 后触发 `io.wifi.starrailexpress.event.OnShopRegister.EVENT`；自定义角色商店应覆写 `SRERole#getShopEntries()` 或订阅 `OnShopRegister.EVENT`。
- **角色/词条翻译键只用 `path`（不含命名空间）**：例如 `announcement.star.role.<path>`、`announcement.star.goals.<path>`、`info.screen.roleid.<path>`、`announcement.star.modifier.<path>`；严禁凭本地化文本反推角色 ID。
- **右下角 HUD 避让协同**：SRE 5.0.0 团队版引入 `CommonClientHudRenderer.BOTTOM_RIGHT_HUD_LIFT = 34` 统一抬升右下角角色 HUD；下游绘制右下角 HUD 时注意同步偏移（如 `habitrain-core` 暴怒 HUD 底部已抬至 `guiHeight - 54`）。
- **颜色值与语言文件**：跨端/API 颜色统一 `int ARGB`（禁 `java.awt.Color`）；新增文本一律用翻译键、优先补全 `zh_cn.json`、UTF-8 无 BOM。
- **按键绑定**：声明为静态常量、优先复用语义相近按键（避免与 SRE 19 个既有绑定冲突，例如 SRE 5.0.0 已将 `fool_prayer` 改为 `K` 避开 `J` 线索档案）；冷门功能优先用小键盘或 `SREClientCommand`。

---

## 5. Windows / Linux 跨平台开发注意

- **Windows 控制台中文乱码**：PowerShell 直接输出中文源码可能受代码页影响，阅读文件请使用 UTF-8 编辑器/工具，勿凭终端乱码判断源码。
- **Gradle 文件监听与文件锁**：Windows 若遇 watch-fs 报错附加 `--no-watch-fs`；写完缓存文件做原子 `rename` 前必须先 `close()` 文件句柄（Windows 不允许重命名已打开文件）。
- **行尾与脚本权限**：Linux 下运行 `.sh` / `./gradlew` 前确保可执行权限；`.bat`/`.cmd` 严禁写中文。

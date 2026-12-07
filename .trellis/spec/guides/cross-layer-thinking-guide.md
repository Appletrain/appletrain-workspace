# Cross-Layer Thinking Guide（Appletrain 跨层边界思考指南）

> **目标**：绝大多数线上崩服、刷物、串号与重映射故障都发生在**层与层的交界处**，而非单层内部。改动跨越多层前，先画清数据流与不变量。

---

## 1. Appletrain 五大典型跨层边界

```text
[L1 SRE] ──Maven/:dev──▶ [L2 Core] ──Public API──▶ [L3 Lottery] ──Skin API──▶ [L4 Skins / Paths-Role]
                                │                        │
    [Client Render/UI] ◀──S2C/C2S Payload──▶ [Server Tick/Events] ──Atomic JSON──▶ [World/Config Disk]
                                │
                    [Dev Named Env] ──Loom Remap──▶ [Prod Intermediary + Mixin]
```

| 边界 | 高发故障模式 | 必须明确的不变量 |
| --- | --- | --- |
| **L1 ↔ L2 ↔ L3 ↔ L4** | 上游改签名/拆包导致下游编译或运行期 `NoSuchMethodError`；越层引用内部包 | 严格遵守 DAG 方向与公开 API 包边界；上游变更必跑 `publishToMavenLocal` 并回归下游构建 |
| **Client ↔ Wire ↔ Server** | 伪造 C2S 包绕过权限/冷却；截断超大包 OOM；切服后旧连接迟到 S2C 污染新会话 | C2S 主线程权威校验 + 分配前长度/可读字节双检；S2C 切回渲染线程前校验连接代次（`ClientConnectionSession`） |
| **Server Memory ↔ Multi-File JSON** | 扣币成功但发奖崩服导致吞币或刷物；写坏主文件覆写唯一好 `.bak` | 无 DB 跨文件写入强制遵守两阶段（前置纯校验 → 主账本原子预扣立单 → 幂等收据投递 + 重连门禁恢复）；读坏隔离 `.corrupt-*` |
| **Client Render ↔ IntegratedServer（同 JVM）** | 单人/局域网退服时客户端 `DISCONNECT` 清空或覆盖同 JVM 服务端静态单例/配置 | 客户端状态独立持有；单机房主断线禁止重载服务端权威配置；`SERVER_STOPPING` 外层与子步独立隔离异常 |
| **Named Dev ↔ Production Intermediary** | 单测全绿（无 `MixinTransformer` / named 映射），实机生产环境 `IllegalClassLoadError` 或 `@Pseudo` 注入失败 | 受管 Mixin 包零普通类；`@Pseudo` 含原版类型显式 `remap = true`；运行生产 Mixin 字节码校验（`verifyProductionMixins` / `verify-release-mixins`） |

---

## 2. 跨层改动前四步法

1. **画清端到端数据流**：`触发源 → 校验/门控 → 内存/账本变更 → 磁盘落盘 → 网络同步 → 客户端缓存/渲染 → 断线/停服清理`。
2. **明确信任边界**：哪一端是权威真相源（服务端配置、账本、对局阶段、命中判定），哪一端只是展示投影（客户端缓存、UI 预览、`MenuGateClientApi`）。
3. **核对异常与重连路径**：
   - 若请求在写盘后、网络广播前失败怎么办？
   - 若玩家在对局中掉线重连、切换维度或处于淘汰休息区怎么办？
   - 若该能力桥接尚未装配或抛异常，默认是否 **fail-closed**（宁可保守拒绝，绝不放行越权/误伤）？
4. **同步更新所有消费者与守卫测试**：新增能力键、Payload、皮肤、角色或 Mixin 时，同步更新契约测试与 `.trellis/spec/`。

---

## 3. 跨层自检清单

- [ ] **上游/下游联动**：是否检查了全部下游模组（含占位模组契约）与 `gradle.properties` / `fabric.mod.json` 版本下限？
- [ ] **双端隔离**：公共代码是否零 `net.minecraft.client.*` 引用（含 `@Environment` 方法内 Lambda）？
- [ ] **线缆安全**：编解码是否有显式上限与 `readableBytes()` 前置校验？字符串是否显式 UTF-8？
- [ ] **生命周期成对**：新增缓存/线程池/监听器/GL 或 OpenAL 资源是否都接入了 `DISCONNECT` / `SERVER_STOPPING` / `CLIENT_STOPPING` 清理？
- [ ] **重映射与实机边界**：改动 Mixin 后是否通过对应字节码守卫测试（`SafetyMixinInjectionPointTest`、`MixinPackagePurityTest`、`PathsRoleAuditTest`、`verify-release-mixins` 等）？

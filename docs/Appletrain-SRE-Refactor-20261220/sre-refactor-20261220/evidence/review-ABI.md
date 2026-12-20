# E01、E04 公开声明独立复核

2026-12-20，独立子代理 Audit 使用 JDK 21.0.12 对两个隔离构建的已有产物执行编译和字节码检查。FR01 对应 `build/sre-20261220/full`，FR02 对应 `build/sre-20261220/full2`。下文仅评价本次 L1 角色声明变更。未发起 Gradle、客户端或服务器运行，也未签署阶段或发布决定。

**FR02 补齐三种类型、五个公开成员，原有头包类字节未变。** 两份主包和两份通用 API 包与 FR01 相同。L1 角色头包的摘要改变，E04 必须按新组合重新核验，不能直接沿用 FR01 的冻结结论。

## 从失败引用到编译用例

原始 `build/sre-20261220/logs/full-build.log` 第 4516 至 4522 行有七条新增的 `main/impl` 引用。对照 Core 的实际调用与 `mods/star-rail-express/src/roleApi/gameplay.api`，本轮需求如下。

| 新公开类型 | 需要的成员 | Core 的实际用途 |
| --- | --- | --- |
| `WinnerIds` | 静态 `translationKey(String, String)` 返回 String | GameEndTransitionScreen 与 ReplayBoardTexts 生成展示和回放的本地化键 |
| `OfferKey` | `role()` 返回 ResourceLocation，`id()` 返回 String | AppleShopComponent 对照角色与商品 ID 两项 |
| `StoreOfferBuyPayload` | 静态常量 `CODEC` 的类型为 `StreamCodec<FriendlyByteBuf, StoreOfferBuyPayload>`，`key()` 返回 OfferKey | AppleShopBuyPayload.Bound 编解码原订单，TicketShopItem 转发，C2SReceiverRegistrar 投递，AppleShopComponent 读取键 |

两轮 `scripts/check_l1_l2.py`、`scripts/audit_api_consumers.py` 和 `scripts/l1_l2_baseline.json` 的字节分别相同。独立执行 `check_l1_l2.py --dist --strict-api --json` 后，FR01 退出码 1、七条错误，FR02 退出码 0、零条错误。两次既有地图探针均通过。七条引用全部从 `main/impl` 移入 `main/role-api`，前者由 113 种类型、190 条调用关系减至 110 种、183 条。后者由 189 种、1018 条增至 192 种、1025 条。

该检查器按目标类归组，不能独自证明每个成员都公开。例如 TicketShopItem 继承的 `StoreItemWidget.displayedOrder(boolean)` 仍来自既有实现，基线已列出这一关系。独立正例从收到原订单或缓冲区开始，覆盖新增的公开操作。现有 Core 全部 UI 能否只用头包编译不在本结论内。

## 命名头包正反验证

新增的 `verification/sre-refactor/abi/check.py` 运行 `javac --release 21 -proc:none -Xlint:unchecked -Werror`，指定空源码路径与新的临时输出。类路径只有 L1 两个命名头包和原生映射的 Minecraft JAR，没有 L1、Core 的主包、开发包或实现类目录。另用 Core 的 Loom 缓存中转换回命名空间的两份包复验。缓存中部分声明可能合并至一份 JAR，按两份的类名并集与原生头包核对。

| 检查 | FR01 | FR02 |
| --- | --- | --- |
| 命名头包并集 | 676 类 | 679 类 |
| `QuoteAndWinnerProbe.java` | 两条路径均报告三个类型缺失 | 两条路径均能编译键查询、翻译方法及带完整泛型的编解码 |
| `javap -public` 检查新增类的直接公开声明 | 无这三个类 | 两条路径均恰好五个成员 |
| `ForbiddenMembers.java.in` | 缺类，不能证明单个成员是否隔离 | 两条路径均按目标成员名准确拒绝十项 |

十项反例包含 `WinnerIds.bind`、`canonical`、`resolve`、`OfferKey` 构造、`cooldown`、`StoreOfferBuyPayload` 构造、`receive`、`ID`、`displayedPrice` 与 `token`。检查器按方法、构造器和字段分别核对 javac 的缺成员诊断，其他失败不能充当通过证据。故意互换两轮的预期也分别以退出码 2 拒绝。

这是 Java 编译面约束。完整运行时类中仍存在构造器和其他公开成员，编解码器也能处理外部输入。服务端仍须核对票据、价格、角色、权限和当前状态。头包审计无法证明交易合法或消息在真实连接上可用。

## 产物差异

逐项读取命名及重映射后的角色头包，两套的类数均从 447 增至 450。每套原有 447 个 class 文件逐字节相同，无删除，增加项恰好为上表三类。通用 API 的 229 个类无变动。主执行者的 `logs/full2-build.log` 第 52 行记录了 `verifyRoleApi`，第 69、145 行分别为 L1 与 Core 构建成功。本表只记录这两层的五个候选文件及一份编译辅助包。

| 产物 | FR01 SHA-256 | FR02 SHA-256 |
| --- | --- | --- |
| L1 主包 | `780eb2945483f91675f63601c92bcd1d0ca0f4abc9bfc6a993a627934ae8d749` | 相同 |
| L1 `:api` | `47b91713ed668c77fca1066890a49a3d42205d990e53dab596dfc52604427191` | 相同 |
| L1 `:role-api` | `689afa2906dfff5c06fe2f85b06921b0b4c512eca1d52dc9e8417732ed688679` | `9253b2e34bd009f6157de8d4acbdeb9810373f84bfa0a3db297e791395e7ee0d` |
| Core 主包 | `f6e59c4958bad93109678f5e91131455a10d815b7596df3d10f969adc018243f` | 相同 |
| Core `:api` | `4d5cf842a5b47da15992a5615a9056f63e3e4da5c5f099270e4cba0ade167e4c` | 相同 |
| L1 命名角色头包 `-role-api-raw.jar` | `e6f2dd5e9f9a144777a2f4bf8a9b6cdffc9525d82f3c1f1c87682a3fceeee481` | `4b2d6efb0238a23dcf32b0ca4673e14f47822bec6072263ab8016321a2df90bc` |

## 离线复现

从工作区根目录运行以下命令。每次输出用于编译的三份 JAR 的摘要。`--expect-missing` 只用于 FR01 反例。

```bash
python3 -B verification/sre-refactor/abi/check.py build/sre-20261220/full --expect-missing
python3 -B verification/sre-refactor/abi/check.py build/sre-20261220/full --core-cache --expect-missing
python3 -B verification/sre-refactor/abi/check.py build/sre-20261220/full2
python3 -B verification/sre-refactor/abi/check.py build/sre-20261220/full2 --core-cache
```

两个隔离副本内可各执行一次 `python3 -B scripts/check_l1_l2.py --dist --strict-api --json` 核对边界统计。以上记录补足 E01 的新增成员检查，未另行验证旧插件启动、两个挑战的最终冻结或完整 20 项正式范围。

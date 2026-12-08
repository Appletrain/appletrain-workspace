# `xiaoyu` — Build & Testing（Common）

> 只写「照做就能复现」的构建/校验/交付事实。本机环境相关的绝对路径**不入库**，用环境变量与相对路径描述。

---

## 1. 环境与依赖矩阵

- JDK **21**（`JAVA_HOME` 必须显式指向 21；系统 PATH 里的 java 不保证是 21）。
- Gradle 用 **wrapper**（`gradlew.bat` / `./gradlew`），本机已缓存 Gradle 9.6.1 + Loom 1.17.13 + MC 1.21.1 映射。
- `libs/`（本地放，**不入库**）：

| jar | 用途 |
| --- | --- |
| `star_rail_express-5.0.0.jar` | 编译基线（L1，`compileOnly` + `modImplementation` 视配置） |
| `habitrain_core-2.1.2.jar`（编译也可用 2.1.0） | L2 宿主 API（`>=2.1.0` 硬依赖） |
| `geckolib-fabric-1.21.1-4.9.2.jar` | Loom `include` **打进 jar**（`META-INF/jars/geckolib-...jar`） |
| `wathe-1.3.2.jar` / `ratatouille-1.4.3-1.21.1.jar` / `sre-lib-1.0.3.jar` / `voicechat-api-2.6.0.jar` | 源 Mod 生态依赖；`voicechat` 是软依赖（编译 optional） |
| 旧版 `4.3.0` / `core 2.0.26` / `2.0.39` | 只用于回滚对比，**不要**混进 `build.gradle` 的正式依赖 |

> `fabric.mod.json` 的 `depends`：`starrailexpress >= 5.0.0`、`habitrain_core >= 2.1.0`、`geckolib >= 4.9.2`、`wathe`、`cloth-config`、`fabricloader >= 0.18.2`。换基线必须同步改这里 + `gradle.properties`。

---

## 2. 构建

```bash
# Windows
.\gradlew.bat build --no-daemon
# Linux/macOS
./gradlew build --no-daemon
```

`build` 依赖链：`check` → `test` → `verify` → `assemble`。**verify 是 test 的 finalizer，不会跳过**。

产物：`build/libs/xiaoyu-<version>.jar`（当前 `1.1.0`），同步复制到 `dist/`。

---

## 3. 校验（`verify`）

- 脚本：`tools/verify_xiaoyu_jar.py`（当前 **62 项断言 + 1 skip**，覆盖架构/字节码/注册/文案/资源四层）。
- Python 解析顺序（`build.gradle::resolvePython3`）：环境变量 `XIAOYU_PYTHON` → `tools/python-path.txt`（本地文件，不入库）→ `python3` → `python` → `py`。**找不到就明确报错**，旧的 PowerShell 校验器（`verify_xiaoyu_jar.ps1`，803 条断言）已停在拆包前的路径上，**不要拿来兜底**。
- 新增类/改包名后，若字节码层断言报「找不到类」，先确认断言里的类路径有没有跟着改（拆包时批量替换过 `.java` 与 class 路径）。

## 4. 单元测试（7 个类 / 19 个用例）

| 测试类 | 覆盖 |
| --- | --- |
| `HostOccupancyTest` | 附身宿主占用/释放/多酒狐抢占 |
| `FalseRealmRollbackTest` | 里世界状态回滚 |
| `AddonSpawnInfoConfigTest` | 刷新配置 v2 迁移与幂等 |
| `DispatchCodecTest` / `DispatchTerminalLayoutTest` | 装填终端编解码与布局 |
| `TaiyuanDetachCodecTest` | 脱离包 `Action` 编解码 |
| `ChanghongBowEnchantmentsTest` | 长虹仙弓附魔表 |

测试是**纯 JVM** 的，不需要起游戏；新增行为尽量先补一个测试再改代码。

---

## 5. 交付与推送纪律

1. `build --no-daemon` 全绿；
2. `git commit`（Conventional Commits + 中文）；
3. **征求用户同意**后 `git push origin main`；
4. 打 tag `vX.Y.Z` → **再次征求同意** → `git push origin vX.Y.Z`。
   **AI Agent 不得自行 push**；没推送的版本不算交付，但推送时机由用户决定。

## 6. 部署注意

- 整合包 `mods/` 里**必须删掉独立 geckolib**（我们 jar 已内嵌，同 id 会重复）。
- 整合包/服端的 `star_rail_express` 与 `habitrain_core` 必须满足 `>=5.0.0` / `>=2.1.0`，否则 Fabric 直接拒载。
- 服端：服务器**停机**后才能上传 jar（运行中传会得到损坏 zip），上传后由服主在面板重启；`tools/sftp_*.ps1` 里的服务器凭据已在本仓库清理，**不要**把任何密码或密钥写回仓库。

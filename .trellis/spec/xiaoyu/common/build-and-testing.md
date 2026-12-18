# `xiaoyu` — Build & Testing（Common）

> 只写「照做就能复现」的构建/校验/交付事实。本机环境相关的绝对路径**不入库**，用环境变量与相对路径描述。

---

## 1. 环境与依赖矩阵

- 使用 JDK **21**。若系统默认 Java 版本不同，请将 `JAVA_HOME` 指向 JDK 21。
- 使用子仓 wrapper（`gradlew.bat` / `./gradlew`）、Loom `1.17.13` 和 Minecraft `1.21.1`。
- 检测到 `../../workspace.manifest.json` 时，L1 与 L2 统一从 Maven 解析。先按层执行 `publishToMavenLocal`，配置凭据后也可以使用 Appletrain GitHub Packages。
- `resolveVendorJar` 按 `-PappletrainSharedLibs`、`APPLETRAIN_SHARED_LIBS`、`libs/`、`../../shared-libs/` 顺序逐个查找第三方 JAR，缺失时构建报错。手工放置的依赖文件不入库。

| 依赖 | 编译和打包方式 |
| --- | --- |
| `org.agmas:star_rail_express:5.0.0:dev` | L1 使用 `implementation` 加载开发映射 |
| `com.habitrain.core:habitrain_core:2.1.2` | L2 使用 `modImplementation` 加载宿主 API |
| `geckolib-fabric-1.21.1-4.9.2.jar` | `modImplementation` 加载，通过 `remapJar.nestedJars` 嵌入 `META-INF/jars/` |
| `wathe-1.3.2.jar`、`ratatouille-1.4.3-1.21.1.jar`、`sre-lib-1.0.3.jar` | `modImplementation` 加载 |
| `voicechat-fabric-1.21.1-2.6.18.jar` | `compileOnly` 加载语音 API，运行时可选 |

独立构建时若找不到工作区清单，可优先使用 `libs/` 下的 `star_rail_express-5.0.0.jar`、`habitrain_core-2.1.2.jar` 和 `voicechat-api-2.6.0.jar`。

> `fabric.mod.json` 的 `depends`：`starrailexpress >= 5.0.0`、`habitrain_core >= 2.1.0`、`geckolib >= 4.9.2`、`wathe`、`cloth-config`、`fabricloader >= 0.18.2`。换基线必须同步改这里 + `gradle.properties`。

---

## 2. 构建

```bash
# Windows
.\gradlew.bat build --no-daemon
# Linux/macOS
./gradlew build --no-daemon
```

`test` 结束后通过 `finalizedBy` 运行 `verify`，后者依赖 `assemble`。`assemble` 通过 `copyDistJar` 将 `build/libs/xiaoyu-1.1.0.jar` 复制到已有的工作区 `dist/`，否则写入 `build/release/`。可用 `-PappletrainDistDir` 覆盖。

---

## 3. 校验（`verify`）

- Gradle 执行 `tools/verify_xiaoyu_jar.py`。使用 `SRE_SRC_DIR` 或默认的 `../star-rail-express` 提供上游源码后，工作区执行 **66 项**检查，结果写入 `build/test-results/test/TEST-xiaoyu-verifier.xml`。
- 发布 JAR 的 `fabric.mod.json` 要指向已重映射为 `accessWidener v2 intermediary` 的 `xiaoyu.accesswidener`，并检查 `KeyMappingAccessor` 和 `ScreenInvoker` 均已移除。
- `resolvePython3` 按 `XIAOYU_PYTHON`、`tools/python-path.txt`（本地文件，不入库）、`python3`、`python`、`py`（仅 Windows）顺序查找 Python 3。找不到时构建报错。旧 `tools/verify_xiaoyu_jar.ps1` 仍有拆包前的路径和旧版本断言，Gradle 不使用该脚本兜底。
- 新增类/改包名后，若字节码层断言报「找不到类」，先确认断言里的类路径有没有跟着改（拆包时批量替换过 `.java` 与 class 路径）。

## 4. 单元测试（14 个类 / 34 个用例）

| 测试类 | 覆盖 |
| --- | --- |
| `HostOccupancyTest` | 附身宿主占用/释放/多酒狐抢占 |
| `FalseRealmRollbackTest` | 里世界状态回滚 |
| `AddonSpawnInfoConfigTest` | 刷新配置 v2 迁移与幂等 |
| `DispatchCodecTest` / `DispatchTerminalLayoutTest` | 装填终端编解码与布局 |
| `TaiyuanDetachCodecTest` | 脱离包 `Action` 编解码 |
| `ChanghongBowEnchantmentsTest` | 长虹仙弓附魔表 |
| `ExternalDeathCauseTest` / `ForceDeathContextTest` | 外部死因与强制死亡上下文 |
| `MixinVisibilityTest` / `RoleVisibilityContractTest` | Mixin 与角色可见性约束 |
| `TaiyuanDeathGuardMixinTest` / `TraitorHooksTest` | 太渊死亡保护与倒戈者钩子 |
| `BloodRulesTest` | 真血规则 |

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

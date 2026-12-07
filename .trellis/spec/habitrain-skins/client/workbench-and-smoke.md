# Offline Skin Workbench & Client Smoke Testing (`habitrain-skins`)

> 源码与文档依据：`mods/habitrain-skins/docs/{skin-workbench,emerald-claw-animation}.md`、`tools/*.gradle`、`tools/workbench/`、`tools/preview_*.py`。

---

## 1. 隔离原则

- `mods/habitrain-skins/tools/` 下的工作台界面、5 个调试 Mixin（`habitrain_workbench.mixins.json`）、冒烟世界与校验脚本均通过 Gradle init script（`-I tools/*.gradle`）以独立 `smoke` sourceSet 注入开发客户端，**绝不进入发布 JAR**。
- 所有一次性 Gradle 命令均使用 `./gradlew` 且加 `--no-daemon`，执行后确认 Java 子进程自然退出；交互式工作台会话仅在开发者显式要求时保持运行。
- `tools/client-smoke.gradle` 会按需复用同工作区上游构建输出（并剥离核心 dev JAR 的 `voicechat` entrypoint 防止 SPI 时序冲突）。

---

## 2. 离线皮肤工作台（`tools/workbench.gradle`）

工作台复用真实 Minecraft 1.21.1 客户端、皮肤渲染器、动画状态机与资源重载管线，运行目录隔离在 `build/workbench-run/`（1440×900）：

```bash
cd mods/habitrain-skins

# 默认离线启动（缓存齐备时）
./gradlew -I tools/workbench.gradle runClient --no-daemon --offline

# 联合检查 FirstPerson Model 兼容
./gradlew -I tools/workbench.gradle runClient --no-daemon --offline \
  -PwithFirstPerson -PfirstPersonJar='<path-to-firstperson-jar>'

# 全自动验收、截图、导出并退出（成功标志：build/workbench-client-result.txt 含 WORKBENCH_CLIENT_OK）
./gradlew -I tools/workbench.gradle runClient --no-daemon --offline -PworkbenchSmoke

# 与正式模组一起跑测试与构建（额外执行 AssetWorkspaceTest）
./gradlew -I tools/workbench.gradle test build --no-daemon --offline
```

- **热重载与撤销**：每秒轮询 `src/main/resources/assets/`，校验通过后重载（失败保留上一可用资源）；面板写回源文件前在 `build/workbench-history/` 保留快照；导出动作 JSON 到 `assets/habitrain_skins/motion/` 时已有非空轨道会拒绝覆盖。

---

## 3. 专项客户端冒烟与慢动作复查命令

在 `mods/habitrain-skins` 下执行（均开启 `-Dmixin.debug.export=true`，便于事后跑 `verifyPistolMixinOrder`）：

```bash
# 综合与分项冒烟（build/client-smoke-run/）
./gradlew -I tools/client-smoke.gradle runClient --no-daemon
./gradlew -I tools/client-smoke.gradle -PhatSmoke runClient --no-daemon
./gradlew -I tools/client-smoke.gradle -PimportedSmoke runClient --no-daemon
./gradlew -I tools/client-smoke.gradle -PuspSmoke runClient --no-daemon
./gradlew -I tools/client-smoke.gradle -PdeagleSmoke runClient --no-daemon
./gradlew -I tools/client-smoke.gradle -PclawSmoke -PclawReview runClient --no-daemon
./gradlew -I tools/client-smoke.gradle -PwandSmoke -PwandReview runClient --no-daemon

# 独立场景冒烟
./gradlew -I tools/awp-smoke.gradle runClient --no-daemon --offline
./gradlew -I tools/elytra-smoke.gradle runClient --no-daemon
./gradlew -I tools/knife-smoke.gradle runClient --no-daemon --offline
./gradlew -I tools/knife-smoke.gradle -PknifeThirdPersonSmoke runClient --no-daemon --offline
```

- **Python 离线预览/合成工具**：`tools/preview_claw_{review,attack,first_person}.py`、`tools/preview_wand_review.py`、`tools/preview_{emerald_claw,black_hole_model,spring_hat,traffic_cone}.py`（改 `SpringHatPhysics.java` 常量时同步维护 `preview_spring_hat.py`）。

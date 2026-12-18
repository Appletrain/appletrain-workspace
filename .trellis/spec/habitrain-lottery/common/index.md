# `habitrain-lottery` — Common / Server Layer Index

> **模块**：`habitrain-lottery`（Mod ID：`habitrain_lottery`）· 目录 `mods/habitrain-lottery` · 版本 `1.3.0` · Maven `com.habitrain.lottery:habitrain_lottery:1.3.0` · 许可证 `MIT`
> **对外能力（`fabric.mod.json` `provides`）**：`habitrain_lottery_skin_api`（v3，entrypoint `habitrain_lottery_skins`）、`habitrain_lottery_skin_effects`（v1）、`habitrain_lottery_player_api`（v2）、`habitrain_lottery_daily_api`（v2）
> **上游依赖**：`org.agmas:star_rail_express:5.0.0`、`com.habitrain.core:habitrain_core:2.1.2`（`depends >= 2.1.1`）+ 顶层 `shared-libs/`

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Architecture & Storage](./architecture-and-storage.md) | 包结构与已退役功能、公开 API（`api.player`/`api.skin`/`api.daily`/`api.bridge`）、世界 JSON 目录、无 DB 多文件两阶段账本范式、fail-closed 门禁、`SERVER_STOPPING` 异常隔离与命令 | 改绿苹果/邮箱/开箱/仓库/角色卡/称号/每日任务/对局记录或生命周期时 |
| [Skin API & Mixins](./skin-api-and-mixins.md) | 独立皮肤零上游依赖守卫（`verifyIndependentSkins`）、受管包纯净性、原版访问加宽、`HabiLotteryMixinPlugin` 降级策略与 5 个原版客户端适配器 | 改皮肤 API/特效、新增 Mixin 或排查 Mixin 冲突前必读 |
| [Build & Testing](./build-and-testing.md) | Maven + `shared-libs/` 依赖、自动离线与死亡 `.pid` 清理、按 PID 隔离的测试暂存、`verifyIndependentSkins`、无客户端初始化与字节码目标校验、CI 与 `dist/` | 构建、发本地 Maven 包或新增测试前 |

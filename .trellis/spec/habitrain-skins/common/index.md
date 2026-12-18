# `habitrain-skins` — Common / Server Layer Index

> **模块**：`habitrain-skins`（Mod ID：`habitrain_skins`）· 目录 `mods/habitrain-skins` · 版本 `1.1.0` · Maven `com.mike.habitrainskins:habitrain_skins:1.1.0` · 许可证 `MIT`
> **上游依赖**：Lottery 1.3.0 的 :api，SRE 5.1.0 的 :api 与 :legacy-api。运行时由完整模组提供实现。

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Registration & Asset Pipeline](./registration-and-assets.md) | 3 入口分工与注册纯净性、21 款皮肤全量清单（`StaticSkinSpecs.REGISTERED_OWN_KEYS`）、非盔甲 `VirtualHatItem` 与法棍 `CUSTOM_DATA` 契约、`tools/` 资产生成流水线与翻译三件套 | 新增皮肤、修改模型/音频/翻译或排查注册顺序时必读 |
| [Mixins, Networking & Effects](./mixins-networking-and-effects.md) | 共享皮肤渲染管线、镜头适配器、纯 S2C 网络协议与同 tick 去重命中特效、`/habitrain_skins` 调试指令 | 修改 Mixin、命中粒子/磨损/击杀特效或网络同步前必读 |
| [Build & Testing](./build-and-testing.md) | Maven API 分类包 依赖、`verifySkinAssets` 六重资源闸门、26 项 JUnit 契约测试（含 `SkinAuditRegressionTest`）、`verify-release-mixins` / `verify-pistol-mixins` 生产重映射校验、`dist/` 与 CI | 构建、升级 SRE/Lottery 版本或做发版校验前 |

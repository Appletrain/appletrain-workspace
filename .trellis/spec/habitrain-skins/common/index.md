# `habitrain-skins` — Common / Server Layer Index

> **模块**：`habitrain-skins`（Mod ID：`habitrain_skins`）· 目录 `mods/habitrain-skins` · 版本 `1.1.0` · Maven `com.mike.habitrainskins:habitrain_skins:1.1.0` · 许可证 `MIT`
> **上游依赖**：`com.habitrain.lottery:habitrain_lottery:1.2.1`（`modImplementation`，`depends >= 1.2.0`）+ `org.agmas:star_rail_express:5.0.0:dev`（`compileOnly`，补齐 `@Pseudo` 父类层级）+ `player-animation-lib:2.0.4+1.21.1`（JiJ）

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Registration & Asset Pipeline](./registration-and-assets.md) | 3 入口分工与注册纯净性、21 款皮肤全量清单（`StaticSkinSpecs.REGISTERED_OWN_KEYS`）、非盔甲 `VirtualHatItem` 与法棍 `CUSTOM_DATA` 契约、`tools/` 资产生成流水线与翻译三件套 | 新增皮肤、修改模型/音频/翻译或排查注册顺序时必读 |
| [Mixins, Networking & Effects](./mixins-networking-and-effects.md) | 21 个 Mixin 清单与优先级（含 `@Pseudo` 上游钩子与 `remap = true` 铁律）、`CustomHeadLayerMixin` `@WrapOperation` 护栏、纯 S2C 网络协议与同 tick 去重命中特效、`/habitrain_skins` 调试指令 | 修改 Mixin、命中粒子/磨损/击杀特效或网络同步前必读 |
| [Build & Testing](./build-and-testing.md) | Maven + `:dev` `compileOnly` 依赖、`verifySkinAssets` 六重资源闸门、26 项 JUnit 契约测试（含 `SkinAuditRegressionTest`）、`verify-release-mixins` / `verify-pistol-mixins` 生产重映射校验、`dist/` 与 CI | 构建、升级 SRE/Lottery 版本或做发版校验前 |

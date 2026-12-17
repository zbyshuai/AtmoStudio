# AtmoStudio 功能规划 (Roadmap)

## v0.1.0（当前初版）
- [x] 拉取 Atmosphère（含 `fusee.bin`）、Hekate、sys-patch 最新官方版本
- [x] 生成纯净基础整合包（可选 `payload.bin`、`hekate_ipl.ini`、屏蔽 `hosts`、ZIP 打包）
- [x] TF 卡自动识别当前版本与个人目录状态，支持勾选组件安全更新与更新前自动备份
- [x] GitHub 下载镜像前缀与 HTTP/HTTPS 代理支持
- [x] 四层分离目录架构（`src/`、`presets/`、`docs/`、`runtime/`）

## 后续个性化功能方向（待按需迭代）
- [ ] `runtime/custom/` 个人叠加层支持：打包整合包时自动混入自己的常用自制软件、插件或配置
- [ ] `atmosphere/contents` 后台插件（`boot2.flag`）可视化开关与一键排查管理
- [ ] 常用第三方插件/自制软件清单（如 Tesla、MissionControl、DBI、JKSV 等）按需勾选下载
- [ ] `hekate_ipl.ini` 与 `atmosphere/config` 可视化编辑
- [ ] 历史版本选择（不仅限于 Latest Release）

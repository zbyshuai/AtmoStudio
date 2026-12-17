# AtmoStudio

Windows 下的 Nintendo Switch 大气层（Atmosphère）自定义整合包制作与 TF 卡安全更新工作台（纯 Python 标准库 + `tkinter`，无需额外第三方依赖）。

## 核心功能

1. **整合包制作**
   - 自动拉取 `Atmosphere-NX/Atmosphere`（含 `fusee.bin`）、`CTCaer/hekate`、`impeeza/sys-patch` 最新版本。
   - 一键组装可直接拖入 TF 卡的整合包，支持可选生成根目录 `payload.bin`、基础 `hekate_ipl.ini`、任天堂屏蔽 `hosts` 以及打包 `.zip`。
2. **TF 卡识别与安全更新**
   - 自动扫描移动盘符或手动选择 TF 卡路径，识别当前已安装版本及 `atmosphere/contents`、`switch`、`config`、`hekate_ipl.ini` 状态。
   - 支持组件勾选更新与更新前自动备份，**严格保护个人配置与自制软件/插件目录不被覆盖**。
3. **Git 友好的目录隔离**
   - 所有源码在 `src/atmostudio/`，公开预设在 `presets/`，文档在 `docs/`。
   - 运行 `run.bat` 产生的所有缓存、成品、备份、日志与个人配置（`settings.json`）统一保存在 `runtime/` 下并被 `.gitignore` 忽略。

## 快速开始

直接双击根目录的 `run.bat` 即可启动：
- 自动检测系统中的 Python 3.8+（含 `tkinter`），绕过 Windows 应用商店空壳占位符；
- 若未安装 Python，自动通过 `winget` 或官方安装包部署 Python 3.12（无需手动勾选 PATH）；
- 自动检查 `requirements.txt` 并安装缺失依赖，随后启动主界面。

更多目录与架构说明见 [docs/architecture.md](docs/architecture.md)，后续规划见 [docs/roadmap.md](docs/roadmap.md)。

## 特别鸣谢 (Special Thanks)

本项目仅作为工作流编排与安全更新工具，核心系统与插件均来自以下优秀开源项目与社区作者（排名不分先后）：

- **Atmosphère**：[SciresM / Atmosphere-NX](https://github.com/Atmosphere-NX/Atmosphere)
- **Hekate & Nyx**：[CTCaer](https://github.com/CTCaer/hekate)
- **Hekate 中文版**：[easyworld](https://github.com/easyworld/hekate)
- **sys-patch**：[impeeza](https://github.com/impeeza/sys-patch)
- **Switch 社区自制软件与 Payload**：DBI、JKSV (J-D-K)、HekateToolbox (WerWolv)、ldn_mitm (spacemeowx2)、sys-botbase (olliz0r)、sys-agent、Lockpick_RCM (shchmue)、TegraExplorer (suchmememanyskill) 等。

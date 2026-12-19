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

## 使用方法

AtmoStudio 支持 **直接运行** 和 **自行编译为 Windows 单文件 EXE** 两种方式：

### 方式一：直接运行（推荐开发/源码使用）

双击根目录的 **`run.bat`**（或在终端执行 `run.bat`）即可启动：
- 自动检测系统中的 Python 3.8+（含 `tkinter`），自动绕过 Windows 应用商店空壳占位符；
- 若未安装 Python，自动通过 `winget` 或官方安装包部署 Python 3.12（无需手动勾选 PATH）；
- 自动检查 `requirements.txt` 并安装缺失依赖（`Pillow`、`requests`），随后启动主界面。

### 方式二：自行编译为 Windows 免安装绿色版 EXE（推荐分发给小白）

双击根目录的 **`build.bat`**（或在终端执行 `build.bat`）：
- 自动检测/安装 Python 与 `requirements.txt`、`requirements-build.txt`（含 `pyinstaller`）；
- 显示实时中文进度条，完整构建日志保存至 `build/build.log`；
- 打包完成后输出单文件绿色版 **`dist/AtmoStudio_v{版本号}.exe`**（已排除 Anaconda 无关大包，体积约 17 MB），双击即可直接运行，无需目标电脑预先安装 Python；
- 可选参数：`build.bat --onedir`（便携目录模式）、`build.bat --no-clean`（跳过清理缓存加快重打）。

更多目录与架构说明见 [docs/architecture.md](docs/architecture.md)，打包与版本规范见 [docs/build_and_release.md](docs/build_and_release.md)，后续规划见 [docs/roadmap.md](docs/roadmap.md)。

## 常见问题：遇到 GitHub 限流 (403 rate limit exceeded) 怎么办？

使用公共代理节点时，多个用户共用同一个出口 IP 容易触发 GitHub API 每小时 60 次的匿名限流。**AtmoStudio 已内置三层应对机制：**

1. **自动免限流通道（默认开启）**：当官方 API 返回 `403` / `429` 限流时，软件会自动切换为 `github.com` 网页直读兜底获取最新版本与下载链接，**小白无需任何配置即可继续使用**。
2. **本地缓存兜底**：若网络暂时受限但本地已有版本缓存（`runtime/cache/releases_cache.json`），软件会保留上次缓存版本以便继续打包。
3. **可选填写 GitHub Token**：重度用户可在左下角 **「⚙ 代理与缓存设置」→「GitHub 专属通道令牌 (Token · 选填)」** 中填入个人 Token（仅存在本地，绝不上传 Git），可将 API 配额从 60 次/小时提升至 5,000 次/小时。

## 特别鸣谢 (Special Thanks)

本项目仅作为工作流编排与安全更新工具，核心系统与插件均来自以下优秀开源项目与社区作者（排名不分先后）：

- **Atmosphère**：[SciresM / Atmosphere-NX](https://github.com/Atmosphere-NX/Atmosphere)
- **Hekate & Nyx**：[CTCaer](https://github.com/CTCaer/hekate)
- **Hekate 中文版**：[easyworld](https://github.com/easyworld/hekate)
- **sys-patch**：[impeeza](https://github.com/impeeza/sys-patch)

# AtmoStudio 架构与目录规范

## 四层分离原则

1. **`src/atmostudio/`（Git 追踪）**：所有 Python 源码，核心逻辑与 UI 分离，UI 按标签页拆分到 `gui/` 子包。
2. **`presets/`（Git 追踪）**：官方默认源清单与配置文件模板，随代码一起发布与更新。
3. **`scripts/`（Git 追踪）**：版本号管理与 PyInstaller 打包编排脚本（`bump_version.py`、`build_exe.py`）。
4. **`docs/`（Git 追踪）**：架构说明、构建发布规范与迭代路线图。
5. **`runtime/`、`build/`、`dist/`（Git 忽略）**：
   - `runtime/`：运行后产生的所有动态文件与个人配置（EXE 冻结模式下位于 `.exe` 同级目录）。
   - `build/`、`dist/`：PyInstaller 中间产物与 Windows `.exe` 成品。
   - `runtime/config/settings.json`：本地代理、镜像、输出路径与自定义源配置。
   - `runtime/custom/`：个人自定义叠加文件（`switch` / `contents` / `payloads` / `config` / `boot`）。
   - `runtime/cache/`：GitHub Release 压缩包下载缓存。
   - `runtime/output/`：生成的整合包目录与 `.zip` 成品。
   - `runtime/backups/`：更新 TF 卡前的自动备份。
   - `runtime/logs/`：程序运行日志。

## 核心模块职责

- `app_config.py`：路径常量（兼容源码与 PyInstaller 冻结模式 `sys._MEIPASS` / `sys.executable`）、`runtime/` 自动初始化、读取 `presets/` 模板与读写 `runtime/config/settings.json`。
- `env_bootstrap.py`：EXE 运行时系统级 Python 3.8+（含 `tkinter`）与 `requirements.txt` 依赖检测引导；缺失时通过 `AllocConsole()` 显式弹出终端提示并自动安装。
- `check_deps.py`：命令行依赖检测与安装工具（供 `run.bat` / `build.bat` 调用，支持多个 `--requirements`）。
- `github_client.py`：基于标准库 `urllib.request` 的 GitHub Releases 查询与流式下载（支持镜像前缀、代理、本地缓存）。
- `tf_detector.py`：扫描 Windows 移动盘符，检测 TF 卡当前 Atmosphère / Hekate / sys-patch 版本以及个人目录（`contents`、`switch`、`config`、`hekate_ipl.ini`）。
- `packager.py`：整合包组装与 TF 卡安全合并更新（严格保护用户配置目录，支持更新前备份）。
- `gui/`：`main_window.py` 管理主框架与公共任务调度，各业务标签页独立维护。

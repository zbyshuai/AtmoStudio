# 版本号规范与 Windows EXE 打包指南

## 1. 版本号规范

项目使用语义化版本（SemVer `MAJOR.MINOR.PATCH`），唯一数据源为 `src/atmostudio/__init__.py` 中的 `APP_VERSION`。

| 类型 | 命令 | 适用场景 |
| --- | --- | --- |
| 修订号 `PATCH` | `python scripts/bump_version.py patch --note "..."` | Bug 修复、文案微调、脚本或依赖维护 |
| 次版本 `MINOR` | `python scripts/bump_version.py minor --note "..."` | 新增向后兼容的功能 |
| 主版本 `MAJOR` | `python scripts/bump_version.py major --note "..."` | 破坏性架构变更或正式大版本 |

其他常用参数：
- `--print`：仅打印当前版本号（不修改文件）。
- `--dry-run`：预览变更结果（不修改文件）。
- `--note`：可重复传入多条，自动追加到 `CHANGELOG.md` 顶部。

版本号联动范围：
- 主窗口标题、`AppUserModelID` 与关于信息；
- Windows EXE 右键属性中的 `FileVersion` / `ProductVersion`；
- 构建产物文件名 `dist/AtmoStudio_v{APP_VERSION}.exe`。

## 2. 一键打包 Windows EXE

直接双击根目录的 **`build.bat`**，或在终端执行：

```bat
build.bat
```

可选参数（透传给 `scripts/build_exe.py`）：
- `build.bat --onedir`：生成便携目录模式（默认 `--onefile` 生成单文件 EXE）。
- `build.bat --no-clean`：跳过 PyInstaller 缓存清理，加快重复打包速度。

### `build.bat` 执行流程
1. 自动检测本机 Python 3.8+（含 `tkinter`），跳过 Windows Store 空壳占位符。
2. 若未检测到 Python，自动通过 `winget` 或官方 Python 3.12 安装包部署。
3. 调用 `atmostudio.check_deps` 检查并自动安装 `requirements.txt` 与 `requirements-build.txt`（含 `pyinstaller`）。
4. 调用 `scripts/build_exe.py` 生成 `build/version_info.txt` 并执行 PyInstaller，最终输出 `dist/AtmoStudio_v{APP_VERSION}.exe`。

## 3. EXE 运行时系统级 Python 引导（面向小白）

打包后的 `AtmoStudio_v{APP_VERSION}.exe` 内置 `src/atmostudio/env_bootstrap.py` 与 `requirements.txt`：
- **环境已就绪时**：本机已有系统级 Python 3.8+（含 `tkinter`）且依赖齐全 → **无黑框**，直接进入主界面。
- **未安装系统 Python 或缺少依赖时**：显式调用 Windows `AllocConsole()` 弹出 UTF-8 终端窗口，明确提示即将自动下载安装 Python 3.12 及依赖包，实时输出 `winget` / 官方安装包 / `pip install` 进度；完成后自动关闭临时终端并启动 AtmoStudio 主界面。
- 若下载或安装失败，终端会保留并显示原因与手动下载指引，等待用户按回车后再退出。

## 4. 目录与 Git 忽略规范

- `scripts/`（Git 追踪）：`bump_version.py`、`build_exe.py`。
- `build/`（Git 忽略）：PyInstaller 中间产物、`.spec`、`version_info.txt`。
- `dist/`（Git 忽略）：打包生成的 `.exe` 成品。
- `runtime/`（Git 忽略）：EXE 同级生成的用户配置、预设、缓存、输出包、备份与日志。

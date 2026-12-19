# Changelog

## v0.2.4 (2026-12-19)
- 修复 TF 卡安全弹出不稳定与假成功问题：改用 Windows 原生 DeviceIoControl（刷缓存、重试锁定、卸载、弹出）并校验实际结果。
- 更新 README.md 使用方法，明确支持 run.bat 直接运行与 build.bat 自行编译 EXE。

## v0.2.3 (2026-12-19)
- build_exe.py 新增实时中文进度条与耗时显示，完整构建日志输出至 build/build.log。

## v0.2.2 (2026-12-19)
- 修复 build.bat 中 echo 行未转义 & 导致的无限递归死循环问题。

## v0.2.1 (2026-12-19)
- 优化 EXE 打包为真正的免安装绿色版：移除启动时系统级 Python 强制检查，并排除 Anaconda 无关科学计算库以大幅瘦身。

## v0.2.0 (2026-12-19)
- 新增自定义 atmosphere/config 预设功能，支持新建、编辑、导入与打包复用。
- 新增 SemVer 版本号自动化工具 scripts/bump_version.py 与协作规范 AGENTS.md。
- 新增 build.bat 与 scripts/build_exe.py 一键打包 Windows EXE，支持 EXE 文件属性版本信息。
- 新增 env_bootstrap.py：EXE 运行时缺失系统级 Python 或依赖时显式弹出终端提示并自动安装，完成后自动启动软件。

## v0.1.0
- 初始化 AtmoStudio 项目，采用 `src/`、`presets/`、`docs/`、`tests/`、`runtime/` 分层目录结构。
- 实现纯净/基础整合包一键拉取与构建（Atmosphère + fusee.bin + Hekate + sys-patch）。
- 实现 Switch TF 卡版本识别、个人配置保护、更新前自动备份与组件可选更新。
- 支持 GitHub 下载加速镜像与 HTTP 代理配置。

# AtmoStudio 开发与协作规范

## 版本号自动更新规则（SemVer `MAJOR.MINOR.PATCH`）

- **单一数据源**：`src/atmostudio/__init__.py` 中的 `APP_VERSION`。
- 禁止在代码、启动器或构建脚本中硬编码版本号；所有展示与文件属性均从 `APP_VERSION` 动态读取。
- **每次完成功能新增、Bug 修复或构建/行为变更后**，必须调用版本脚本自动递增版本号并同步更新 `CHANGELOG.md`（仅纯错别字/临时草稿除外）：
  - `python scripts/bump_version.py patch --note "修复说明"`：Bug 修复、文案/样式微调、依赖或脚本维护。
  - `python scripts/bump_version.py minor --note "新功能说明"`：向后兼容的新功能。
  - `python scripts/bump_version.py major --note "重大变更说明"`：破坏性重构或正式大版本里程碑。
- 任务完成后，在回复中明确报告本次版本号变更（例如 `0.1.0 -> 0.2.0`）。

## 构建与目录边界

- 运行时产生的用户数据、缓存、输出包、备份和日志必须严格落在 `runtime/`（已被 `.gitignore` 忽略）。
- 构建产物必须落在 `build/` 与 `dist/`（已被 `.gitignore` 忽略），不要在根目录留下 `.spec` 或临时版本资源文件。
- 涉及 PyInstaller 打包时，通过 `build.bat` 或 `scripts/build_exe.py` 执行，并保持 `requirements.txt`（运行依赖）与 `requirements-build.txt`（构建依赖）分离。
- 提交或完成修改前运行 `python -m unittest discover -s tests -v`。

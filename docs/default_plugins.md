# 默认自用插件清单与说明

本文档记录本地预留的常用自制软件与系统模块清单（对应本地不上传 Git 的 `预设插件/` 目录），可在 **AtmoStudio 第 2 步「自定义插件」** 中直接按需添加：

---

## 一、相册插件（`预设插件/相册插件/` → `switch/`）

| 名称 | 文件名 | 用途说明 |
| :--- | :--- | :--- |
| **DBI** | `DBI.nro` | 游戏安装、MTP 连接电脑传文件、清理冗余必备 |
| **JKSV** | `JKSV.nro` | 游戏存档备份、恢复与管理 |
| **HekateToolbox** | `HekateToolbox.nro` | 开关 `atmosphere/contents` 后台模块、查看系统信息 |
| **ldnmitm_config** | `ldnmitm_config.nro` | 配合 `ldn_mitm` 切换局域网联机开关（无需浮层） |
| **switch-frame-tap** | `switch-frame-tap.nro` | 配合 `Switch Frame Tap` 模块使用 |
| **reboot_to_hekate** | `reboot_to_hekate.nro` | 在系统相册内一键重启回到 Hekate 引导界面 |

> **如何添加**：在软件第 2 步「自定义插件」→「1. 自定义初始 switch 相册插件」中，点击 **`+ 添加 .nro`**，全选这 6 个 `.nro` 文件即可一键批量导入。

---

## 二、Content 后台插件（`预设插件/content插件/` → `atmosphere/contents/`）

| 名称 | TitleID | 开机自启 (`boot2`) | 用途说明 |
| :--- | :--- | :---: | :--- |
| **ldn_mitm** | `4200000000000010` | 否（按需启） | 局域网伪联机系统模块 |
| **sys-BotBase** | `430000000000000B` | ✓ 是 | 远程自动化 / 内存读写服务模块 |
| **Switch Frame Tap** | `0100000000000C21` | ✓ 是 | 帧率采集 / 画面辅助系统模块 |
| **sys-agent** | `00FF535941474E54` | ✓ 是 | 系统代理服务模块（`sys-agent`） |

> **如何添加**：在软件第 2 步「自定义插件」→「2. 自定义初始 atmosphere/contents 插件」中，点击 **`+ 导入插件 ZIP`** 选择 `预设插件/content插件/预设_content插件合集.zip` 即可一次性全部导入；也可点击 **`+ 添加 TitleID 目录`** 单独添加某一个目录。

---

## 三、Payload 工具（`预设插件/payload/` → `bootloader/payloads/`）

| 文件名 | 用途说明 |
| :--- | :--- |
| **`Lockpick_RCM.bin`** | 提取主机密钥 (`prod.keys` / `title.keys`) |
| **`TegraExplorer.bin`** | 底层文件管理器与救急脚本工具 |
| **`CommonProblemResolver.bin`** | 常见问题一键修复器 |
| **`hwfly_toolbox.bin`** | HWFLY 硬破芯片工具箱 |
| **`picofly_toolbox.bin`** | Picofly (RP2040) 硬破芯片工具箱 |

> **如何添加**：在软件第 2 步「自定义插件」→「3. 自定义初始 Payload (.bin)」中，点击 **`+ 添加 .bin`** 全选即可批量导入（注：`fusee.bin` 由软件自动下载最新版，无需手动添加）。

---

## 四、关于 `.overlays/` 浮层插件与究极手（Ultrahand）

- `.overlays/*.ovl` 是 **Ultrahand（究极手）** 或 **Tesla** 浮层菜单的专用插件（游戏内按组合键呼出）。
- **如果不需要究极手，就完全不需要 `.overlays/` 文件夹**。你选择的 `ldnmitm_config` 和 `switch-frame-tap` 本身都有独立的相册 `.nro` 程序，不依赖究极手即可正常使用。

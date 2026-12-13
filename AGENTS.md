# AGENTS.md — 项目工作指引

## 1. 项目概览

这是一个面向 Windows 11 的本地历史剪贴板桌面软件（简体中文、草莓奶油淡粉风格），采用 Python 3.13 + PySide6 (Qt 6) + SQLite + PyInstaller 单进程常驻架构，打包为免环境单文件 `.exe`。

## 2. 文档索引

| 文档 | 用途 |
| --- | --- |
| `AGENTS.md`（本文件） | 开发者与 AI Agent 的工作指引、模块地图与常用命令 |
| `README.md` | 面向终端用户的使用说明与开发/打包入门 |
| `docs/设计说明.md` | 产品功能、系统架构、数据模型、视觉规范与手工验收清单（唯一事实源） |
| `docs/开发日志.md` | 按迭代倒序记录的关键里程碑与技术决策 |

## 3. 代码结构

```text
app/
├── main.py                  # 程序入口：AppUserModelID、单实例守卫、托盘、监听、热键与退出清理
├── constants.py             # 纯标准库共享常量（保留天数、图片后缀、记录模式文案/图标与时间格式化）
├── single_instance.py       # 基于 QLocalServer 的单实例保护与二次启动唤醒
├── storage.py               # 纯标准库数据层：SQLite 存储、分页统计、去重、图片管理、设置、过期清理、轮转日志
├── clipboard_watcher.py     # 剪贴板监听、图片文件识别、写回剪贴板与自写回抑制
├── cleanup.py               # 启动与每小时定时清理调度
├── hotkey.py                # 基于 Windows 原生 RegisterHotKey 的 Ctrl+Alt+V 全局快捷键管理
├── tray.py                  # 系统托盘图标与右键菜单
├── autostart.py             # Windows HKCU Run 注册表开机自启管理
├── main_window.py           # 主窗口：键盘效率流、清晰筛选、模式警示横幅、搜索防抖、增量分页与多选
├── card_widget.py           # 单条历史卡片：LRU 缩略图缓存、精确行高省略、快捷置顶与「更多」菜单
├── image_preview_dialog.py  # 图片与 GIF 动图预览弹窗（小图不拉伸，超屏等比缩小）
├── settings_dialog.py       # 设置弹窗：保留天数、记录模式与开机自启
├── theme.py                 # 草莓奶油全量 Token、矢量控件样式、粉色复选框、备注弹窗与自适配 Toast
└── icons.py                 # 带内存缓存的线性功能图标与 16–256px 同源应用图标 / ICO 生成
tests/
├── test_storage.py          # 数据层、迁移、去重、清理与日志单测
├── test_background.py       # 剪贴板监听、自复制抑制、单实例、热键与定时清理单测
├── test_autostart.py        # 开机自启命令逻辑单测
└── test_ui.py               # 主窗、卡片、预览、设置、主题与图标单测（offscreen）
assets/
├── app.ico                  # 多尺寸应用图标（由 app/icons.py 生成）
└── version_info.txt         # Windows EXE 版本与产品元数据
```

## 4. 常用命令

注意：本机 `python` 命令可能指向 Windows 商店占位符，请统一使用 `py` 启动器。

```powershell
# 安装运行依赖 / 含 PyInstaller 的开发依赖
py -m pip install -r requirements.txt
py -m pip install -r requirements-dev.txt

# 运行全量单元测试
py -m unittest discover -s tests -t . -v

# 开发模式启动（或双击「启动软件.bat」）
py -m app.main

# 打包单文件 exe（输出至 dist\历史剪贴板.exe）
py -m PyInstaller --onefile --noconsole --name 历史剪贴板 --icon assets/app.ico --version-file assets/version_info.txt --clean --noconfirm app/main.py
```

## 5. 工作约定

1. **文档同步**：功能、架构或界面规范变更时，同步更新 `docs/设计说明.md`（及面向用户可见改动时同步 `README.md`），并在完成节点于 `docs/开发日志.md` 追加简明条目。
2. **数据层解耦**：`app/constants.py` 与 `app/storage.py` 只依赖 Python 标准库，不引入 PySide6，确保可脱离界面独立测试。
3. **测试优先**：修改代码后必须运行全量单元测试并全部通过；修复 Bug 或新增能力须附带回归测试，测试不得依赖本地未入库的 `dist/` 产物或污染宿主环境。
4. **中文引号规范**：文档、界面文案与注释中的中文引号统一使用「」和『』，不使用弯双引号或弯单引号。
5. **行尾规范**：遵循 `.gitattributes`（源码与 Markdown 为 LF，`.bat` 为 CRLF）。
6. **Git 规范**：开发分支统一使用 `codex/` 前缀；提交信息使用简洁中文；未经用户明确要求不得执行 `git reset --hard` 等破坏性操作，也不擅自推送远程。
7. **运行数据位置**：软件运行数据存于 `%APPDATA%\ClipboardHistory`（数据库、图片、设置、日志），严禁纳入仓库。

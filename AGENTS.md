# AGENTS.md — 项目工作指引

## 1. 项目简介

这是一个 Windows 11 历史剪贴板软件项目：后台常驻记录用户复制过的文字和图片（支持图片文件与 GIF 动图），支持查看、搜索、置顶、删除、永久保存、图片备注、四种记录模式、保留天数自动清理，最终打包为可双击运行的 exe。目标用户是不懂代码的普通用户，界面为中文、简洁、淡蓝色主题。

当前状态：阶段 4 完成（打包与验收），后续功能迭代（图片文件/GIF、四种记录模式持久化、永久保存与筛选）均已完成并重新打包。当前分支 `codex/fix-record-mode-persist`（线性历史，旧分支已清理），工作区干净。

## 2. 重要文件路径

| 用途 | 路径 |
| --- | --- |
| 工作指引（本文件） | `AGENTS.md` |
| 开发日志总说明 | `devlog/README.md` |
| 开发日志（按日期） | `devlog/YYYY-MM-DD.md` |
| 日志模板 | `devlog/_模板.md` |
| 日志辅助脚本 | `scripts/update-devlog.ps1` |
| 需求文档 | `docs/需求文档.md` |
| 技术方案 | `docs/技术方案.md` |
| 设计规范 | `docs/设计规范.md` |
| 执行步骤 | `docs/执行步骤.md` |
| 测试规范 | `docs/测试规范.md` |
| 使用说明 | `README.md` |

## 3. 标准阅读顺序

开始任何任务前，按以下顺序阅读：

1. `AGENTS.md`（本文件）
2. `docs/执行步骤.md`（当前阶段与完成标准）
3. `docs/需求文档.md`（要做什么）
4. `docs/技术方案.md`（怎么做）
5. `docs/设计规范.md`（界面怎么做）
6. `docs/测试规范.md`（怎么验证）

## 4. 工作规则

1. 严格按 `docs/执行步骤.md` 的阶段顺序推进，不跳阶段、不擅自扩大范围。
2. 任务开始前阅读相关标准文档；需求或方案变化时，先更新文档再改代码。
3. 每完成一个任务或阶段，必须更新当天开发日志：
   - 手动编辑 `devlog/YYYY-MM-DD.md`，或
   - 运行 `.\scripts\update-devlog.ps1 -Title "标题" -Body "事项1", "事项2"`
4. 代码改动必须通过对应测试，确认满足该阶段“完成标准”后才算完成。
5. 分支统一使用 `codex/` 前缀，例如 `codex/stage1-data-layer`。
6. 提交信息用中文，格式：`[阶段X] 简要描述`。
7. 每阶段结束需提交 git，并确认工作区干净。
8. 不得使用破坏性命令（如 `git reset --hard`）除非用户明确要求。

## 5. 常用命令

```powershell
# 安装依赖（阶段 1 开始使用）
py -m pip install -r requirements.txt

# 运行单元测试
py -m unittest discover -s tests -t . -v

# 运行软件（开发模式）
py -m app.main

# 或双击项目根目录的“启动软件.bat”

# 打包 exe（阶段 4 使用）
py -m PyInstaller --onefile --noconsole --name 历史剪贴板 --icon assets/app.ico --version-file assets/version_info.txt --clean --noconfirm app/main.py
# 若 dist 下的 exe 正在运行导致覆盖失败，可加 --distpath dist_new 输出到新目录

# 更新开发日志
.\scripts\update-devlog.ps1 -Title "完成阶段 1" -Body "数据层完成"
```

注意：本机 `python` 命令可能指向 Windows 商店占位符，请统一使用 `py` 启动器。

## 6. 数据位置

软件运行数据保存在 `%APPDATA%\ClipboardHistory`（数据库、图片、设置、运行日志），不属于项目仓库。

# 项目重构与优化路线图（临时追踪文档）

> **说明**：本文档用于分 4 轮对话推进项目代码、界面、工程与文档的系统性优化。每轮对话仅执行 1 个步骤，完成后勾选进度并提交记录；**全部 4 步完成并验收后删除本文件**。

---

## 总进度一览

| 步骤 | 主题 | 状态 | 核心交付 |
| --- | --- | --- | --- |
| 第 1 步 | 止血修 Bug + 工程基线规范化 | `[x] 已完成` | 修复高危 Bug、加固存储与生命周期、统一 Git/行尾/依赖/测试基线 |
| 第 2 步 | Markdown 文档体系大瘦身与事实对齐 | `[x] 已完成` | 13 份冗余文档收拢为 4 份准确文档，消除过时与冲突描述 |
| 第 3 步 | 性能优化 + 架构解耦 + 去重依赖 | `[x] 已完成` | 图标/缩略图缓存、防抖、分页减负、抽离共享常量、原生热键替换 `keyboard` |
| 第 4 步 | 体验与视觉打磨 + 打包验收与收尾 | `[ ] 待开始` | 补齐键盘效率流、状态警示、高 DPI 排版、主题 Token 收口、打包并删除本文件 |

---

## 执行约定

1. **一轮一步**：每轮对话只完成当前步骤，不提前跨步修改，避免改动面失控。
2. **先验后改，改完必测**：每步开始前核对当前最新代码，改动后运行 `py -m unittest discover -s tests -t . -v` 全量通过后再进入下一步。
3. **保持克制**：遵循 KISS / YAGNI，只解决清单内明确存在的问题，不凭空堆砌无需求的功能。
4. **中文标点**：所有文档、界面文案与注释中的中文引号统一使用「」和『』。
5. **进度同步**：每步完成后更新本文件总进度表、勾选对应子项，并在底部「执行记录」记下提交号与验证结果。

---

## 第 1 步：止血修 Bug + 工程基线规范化

**目标**：消除会造成数据误删、重复入库、多开冲突的真实 Bug，同时把 Git 分支、行尾与单元测试修回干净健康的基线。

### 1.1 高危 Bug 修复

- [x] **修复自定义保留天数可填 `0` 导致误清空临时记录**（`app/settings_dialog.py`、`app/storage.py`）
  - 自定义模式下 `QSpinBox` 有效值限定在 `MIN_RETENTION_DAYS..MAX_RETENTION_DAYS`（`1..3650`），禁止保存 `0` 天；
  - `Storage.cleanup_expired` 与 `Settings` 构造阶段同步防御 `retention_days < 1`，避免异常参数误删全部临时数据。
- [x] **修复点击「复制」触发剪贴板自监听回环与图片重复入库**（`app/main_window.py`、`app/clipboard_watcher.py`）
  - 写回剪贴板时通知 `ClipboardWatcher` 抑制自身触发的本次变化事件，避免文字无故跳顶重绘、避免非 PNG 图片重新编码后因哈希变化产生重复卡片；
  - 修复 GIF 复制到剪贴板的格式：同时写入本地文件列表（`QUrl.fromLocalFile`，对应 Windows `CF_HDROP`）与兜底图像/MIME，提升微信、浏览器等主流应用粘贴兼容性。
- [x] **修复小图 / 小 GIF 预览被强行放大糊图**（`app/image_preview_dialog.py`）
  - 调整 `_scaled_size`：仅当原图宽或高超过屏幕可用上限时才等比缩小，小图保持原始尺寸居中展示，不拉伸像素。
- [x] **修复多选模式下筛选/刷新后的「幽灵选中」与缩略图误触**（`app/main_window.py`、`app/card_widget.py`）
  - `refresh()` 时将 `self._selection` 与当前可见卡片 ID 取交集，重置 `self._anchor_idx` 并同步刷新多选计数栏与删除按钮状态；
  - 多选模式下点击图片缩略图应切换该卡片的选中状态（支持 `Shift` 连选），不再意外弹出大图预览。
- [x] **补齐单实例保护与优雅退出清理**（`app/main.py`、`app/hotkey.py`、`app/tray.py`）
  - 启动时通过 Windows 命名互斥量或 `QLocalServer` 防止重复启动多个托盘实例，若已有实例在运行则唤醒已有窗口并退出新进程；
  - 退出时统一执行 `hotkey.stop()`、`tray.hide()`、`window.request_quit()`、`app.quit()`；
  - `HotkeyManager.start()` 增加异常捕获并写入运行日志，避免快捷键被占用时直接导致应用崩溃。
- [x] **修复设置窗口自启状态不同步**（`app/settings_dialog.py`）
  - 打开设置时以 `autostart.is_enabled()` 真实注册表状态为准；
  - 保存时先写注册表，写入失败时提示用户且不把错误的 `auto_start` 状态写入 `settings.json`。
- [x] **加固存储层与日志**（`app/storage.py`、`app/main_window.py`）
  - 为 `items(content_hash)` 新增索引 `idx_items_content_hash`；
  - `PRAGMA journal_mode=WAL` 仅在 `_init_db()` 执行一次，避免每次 SQL 连接重复执行；
  - `delete_items` 改为单事务 + 分批处理（避免超过 SQLite 参数上限）；
  - 搜索 `LIKE` 对 `%`、`_`、`\` 转义并配合 `ESCAPE '\'`；
  - 复制本地图片文件时限制单文件体积上限（如 20 MB），超限时记录日志并跳过，避免内存溢出；
  - `configure_logging` 改用 `RotatingFileHandler`（如单文件 2 MB，保留 3 份），避免 `runtime.log` 无限增长；
  - 防御异常图片记录 `image_path` 为空时的路径拼接异常。

### 1.2 工程基线与测试修复

- [x] **修复脆弱及污染环境的测试**
  - `tests/test_autostart.py`：移除对本地未入库文件 `dist/历史剪贴板.exe` 的硬依赖，改用临时目录/mock 验证；
  - `tests/test_ui.py`：将 `assets/app.ico` 逐字节对比改为结构化校验（ICO 头、7 种尺寸完整且可解码），避免因 Qt 小版本渲染差异误报；
  - `tests/test_background.py`：减少对真实系统剪贴板的依赖或测试后还原剪贴板，并为本步修复的全部 Bug 补齐回归用例。
- [x] **规范仓库卫生**
  - 新增 `.gitattributes` 统一行尾（源码与 Markdown 使用 LF，`.bat`/`.ps1` 使用 CRLF），消除现有 6 个文件的 LF/CRLF 混用；
  - 梳理 `requirements.txt`（锁定合理版本下限，将打包工具 `pyinstaller` 拆至 `requirements-dev.txt` 或明确标注）；
  - [x] 与用户确认后整理分支：将 `codex/pink-cute-ui` 合回 `main`，清理已合并的旧分支 `codex/fix-record-mode-persist`。

### 1.3 完成标准与边界

- **完成标准**：全量单元测试在干净环境（无 `dist/` 目录）下 100% 通过；所有 7 项 Bug 均有对应单测覆盖；`git ls-files --eol` 无 `w/mixed` 文件。
- **本步不做**：不大改文档内容、不做 UI 视觉重构、不拆解 `MainWindow` 架构、不替换 `keyboard` 库。

---

## 第 2 步：Markdown 文档体系大瘦身与事实对齐

**目标**：把当前 13 份互相重复、已有多处漂移的 Markdown 文档收拢为 **4 份职责清晰、零重复、与代码 100% 一致的文档**。

### 2.1 文档收拢方案

| 目标文件 | 定位 | 来源与处理方式 |
| --- | --- | --- |
| `README.md` | 纯粹面向用户的产品说明 + 简要开发与打包命令 | 精简重写：删掉 `dist_new` 等开发者本机权宜路径，补齐快捷键、功能一览与下载使用说明 |
| `AGENTS.md` | 面向 AI Agent 与开发者的极简工作指引 | 精简重写：只保留项目现状、模块地图、常用命令、核心代码约定与文档索引；删掉过时的「阶段 0–4 严格不跳阶段」脚手架与本机私有路径 `D:\Documents\ChatGPT\pdf分页器` |
| `docs/设计说明.md` | 唯一的产品/架构/视觉/验收参考文档 | 合并精炼原 `需求文档.md`、`技术方案.md`、`设计规范.md`、`测试规范.md` 中的有效事实；全部按最新源码核对，附精简「手工验收清单」 |
| `docs/开发日志.md` | 单文件连续迭代日志 | 归档精炼原 `devlog/2026-08-07~14.md` 的里程碑与关键技术决策，删掉空模板段落与 Git 改名/邮箱等非开发流水账 |

### 2.2 具体清单

- [x] 精简重写 `README.md`
- [x] 精简重写 `AGENTS.md`
- [x] 新建 `docs/设计说明.md`，彻底修正现有漂移项：
  - 图片文件名改为如实说明（UUID + 原扩展名，非记录 ID、非纯 PNG）；
  - 卡片管理动作如实说明（置顶、永久保存、编辑备注、删除均在「更多」菜单，无旧版绿色按钮）；
  - 修正「完全暂停状态下已存内容仍可查看/搜索/复制」的语义错误；
  - 补全 `cleanup.py` 等真实模块结构，移除过时的「阶段 1 开始前创建 requirements.txt」等历史痕迹；
  - 移除所有本机私有路径引用（如 `pdf分页器`）。
- [x] 新建 `docs/开发日志.md`，收录简洁的历史版本与关键决策
- [x] 删除冗余旧文件：
  - `docs/需求文档.md`、`docs/技术方案.md`、`docs/设计规范.md`、`docs/执行步骤.md`、`docs/测试规范.md`
  - `devlog/` 整个目录（含 `README.md`、`_模板.md` 及 5 篇按天日志）
  - `scripts/update-devlog.ps1`（若 `scripts/` 变空则移除目录）
- [x] 全局核查：所有 Markdown 统一使用直角引号「」和『』；检查所有文内路径与链接均真实有效。

### 2.3 完成标准与边界

- **完成标准**：仓库内除本临时路线图外仅有 4 份核心 Markdown 文档，相互不重复、无死链、与当前代码事实完全一致。
- **本步不做**：不修改任何 `.py` 业务代码或测试代码。

---

## 第 3 步：性能优化 + 架构解耦 + 去重外部依赖

**目标**：解决记录增多后的滚动与搜索卡顿，清理历史代码债务，消除常量与文案三处漂移，并用 Windows 原生热键 API 替换 `keyboard` 依赖。

### 3.1 性能优化

- [x] **图标渲染缓存**（`app/icons.py`）
  - 按 `(name, color)` 缓存 `make_action_icon` 结果，按需缓存 `make_app_icon`，消除列表刷新时数千次重复 `QPainter` 绘图。
- [x] **图片缩略图缓存**（`app/card_widget.py` 或新增轻量缓存辅助）
  - 按 `(image_path, mtime, target_size)` 缓存已缩放的 `QPixmap`（带容量上限如 LRU 200 张），避免每次刷新主线程重复读盘解码与平滑缩放。
- [x] **搜索防抖**（`app/main_window.py`）
  - `_search_edit.textChanged` 接入 150–200ms 单次 `QTimer` 防抖，避免连续键入时每字重建列表。
- [x] **滚动区渲染减负与分页加载**（`app/main_window.py`、`app/card_widget.py`、`app/storage.py`）
  - 移除每张 `CardWidget` 单独挂载的 `QGraphicsDropShadowEffect`（卡片视觉改用柔和双层边框/清晰对比底色保持轻盈层次，仅在工具栏/弹窗保留少量阴影）；
  - `Storage.get_items` 支持 `offset` 分页查询；主列表默认加载首批（如 100 条），底部按需显示「加载更多」按钮，解决超过 500 条旧记录不可见且一次创建 500 个 Widget 卡顿的问题。

### 3.2 架构解耦与代码清理

- [x] **抽离单一事实源常量**（新增 `app/constants.py` 或集中管理）
  - 统一 `IMAGE_EXTENSIONS`、`RECORD_MODES` 与四种模式的中文文案及图标映射，`storage.py`、`clipboard_watcher.py`、`tray.py`、`main_window.py`、`settings_dialog.py` 全部从同一处读取，彻底消除「暂停记录 / 完全暂停记录」等文案漂移。
- [x] **拆分 `MainWindow` 过重职责**
  - 抽离剪贴板写回与自监听抑制协作逻辑，减少 `main_window.py` 耦合；
  - 抽离独立 `Toast` 提示组件，并在主窗 `resizeEvent` 时自动居中重定位。
- [x] **清理历史死代码与命名债务**
  - 删除 `app/theme.py` 中无人使用的 `#pin_active`、`#permanent_active`、`QCheckBox::indicator` 规则；
  - 修正 `app/card_widget.py` 中 `_permanent_btn` 命名（实际为 `QAction`）及过时注释；
  - 清理已无业务引用的 `Settings.paused` 兼容属性及多余的 6 行 `app/utils.py`（并入合适模块）；
  - 减少 `tests/test_ui.py` 对组件私有属性的脆弱耦合，改用公开方法/信号或稳定接口测试。
- [x] **用 Windows 原生 `RegisterHotKey` 替换 `keyboard` 库**（`app/hotkey.py`、`requirements.txt`）
  - 使用 `ctypes.windll.user32.RegisterHotKey / UnregisterHotKey` 配合 Qt `QAbstractNativeEventFilter` 监听 `WM_HOTKEY`；
  - 零后台线程、无全局键盘钩子、显著降低杀软误报并兼容高权限窗口焦点场景；
  - 从 `requirements.txt` 移除 `keyboard` 依赖，并补充热键管理单元测试。

### 3.3 完成标准与边界

- **完成标准**：全量单元测试通过；插入 300+ 条含图测试数据时搜索与滚动响应流畅无卡顿；`keyboard` 依赖完全移除；无常量重复定义与已知死代码。
- **本步不做**：不调整整体交互布局与视觉设计风格（留到第 4 步）。

---

## 第 4 步：体验与视觉打磨 + 打包验收与收尾

**目标**：把剪贴板工具从「能用」打磨到「顺手、清晰、统一」，完成最终单文件打包验收，并删除本临时路线图。

### 4.1 键盘效率流

- [ ] **呼出自动聚焦搜索**：通过快捷键或托盘打开主窗口时自动聚焦搜索框（若已有内容则全选，方便直接输入覆盖）。
- [ ] **快捷键闭环**：
  - `Esc`：若在多选模式则退出多选；否则若搜索框有字则清空搜索；否则隐藏主窗口；
  - `Ctrl+F`：聚焦搜索框；
  - `↑` / `↓`：在当前列表卡片间移动键盘焦点；`Enter`：复制当前焦点卡片内容；
  - 多选模式下支持 `Ctrl+A` 全选当前可见项、`Delete` 触发删除所选确认。

### 4.2 信息清晰度与布局优化

- [ ] **区分工具栏两个「全部」筛选框**：文案明确为「全部类型 / 仅文字 / 仅图片」与「全部保存 / 仅临时 / 仅永久」，避免视觉混淆。
- [ ] **非正常记录模式显眼提示**：当处于「暂停记录」「仅记录文字」「仅记录图片」模式时，在工具栏下方显示一条柔和的提示横幅（附一键「恢复正常记录」按钮），防止用户忘记暂停而漏记。
- [ ] **修复高 DPI 文字折叠「腰斩」**：替换 `CardWidget` 中硬编码 `setMaximumHeight(64)`，改按当前字体行高（`fontMetrics().lineSpacing()` × 目标行数）或规范折行省略计算折叠高度。
- [ ] **优化卡片密度与高频操作**：适度收紧短文本卡片垂直高度与按钮留白，提升单屏可见条目数；评估将高频「置顶」以轻量方式前置或保持清晰一致的操作层次。

### 4.3 视觉统一与 Token 收口

- [ ] **收口散落硬编码色值**：将 `app/theme.py`、`app/icons.py` 中剩余硬编码色值统一收敛进 `COLORS` 字典。
- [ ] **补齐原生控件割裂细节**：
  - 为 `QComboBox` 下拉按钮和 `QSpinBox` 上下箭头提供与草莓奶油风格统一的自定义样式；
  - 将图片「编辑备注」从原生 `QInputDialog` 升级为统一粉系圆角弹窗，与设置窗和预览窗保持一致质感。

### 4.4 最终打包、文档同步与收尾清理

- [ ] 运行全量单元测试，并在真机 Windows 环境下检查 100% / 125% / 150% DPI、820px 最小宽度及核心交互流程；
- [ ] 使用 PyInstaller 重新打包单文件 `dist/历史剪贴板.exe` 并验证独立启动、记录、热键、自启与重启保留；
- [ ] 清理本地冗余的 `dist_new/` 目录；
- [ ] 将第 3、4 步的变更同步更新到 `docs/设计说明.md`、`docs/开发日志.md`、`README.md`；
- [ ] **删除本临时文档 `OPTIMIZATION_PLAN.md`**，确认工作区干净后提交最终版本。

---

## 执行记录

- **2026-12-12**：完成只读全量审计，创建 `OPTIMIZATION_PLAN.md`，规划 4 步分轮优化方案。
- **2026-12-12（第 1 步）**：完成全部 7 项高危 Bug 修复与工程/测试基线规范化；全量单元测试从 72 项扩充至 91 项并全部通过（5.95s），行尾混用全部清零；已将 `codex/pink-cute-ui` 快进合回 `main`，清理旧分支，并在 `codex/refactor-cleanup` 提交第 1 步。
- **2026-12-13（第 2 步）**：完成 Markdown 文档大瘦身与事实对齐，将 13 份旧文档及日志脚本收拢为 `README.md`、`AGENTS.md`、`docs/设计说明.md`、`docs/开发日志.md` 4 份准确文档，全仓统一中文直角引号且零死链。
- **2026-12-13（第 3 步）**：完成性能优化与架构解耦（图标缓存、LRU 200 缩略图缓存、180ms 搜索防抖、移除卡片阴影、100 条/页增量加载、新增 `app/constants.py` 统一常量与文案、抽离剪贴板写回与自适配 `ToastBanner`、清理死代码并删除 `app/utils.py`），用 Windows 原生 `RegisterHotKey` 替换 `keyboard`（实机 `WM_HOTKEY` 验证通过）；全量测试扩充至 100 项全通，300 条含图数据搜索耗时 19.9ms。

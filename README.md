# Windows 7 模拟器（独立云端版 · V2.22）

纯 Python + tkinter 单文件桌面模拟器，从《Windows XP 模拟器》中单独拆分的 Windows 7 独立版本，拥有独立仓库、独立更新通道与独立存储位置；V2.1 扩充为 **≈10.96 GB（10.21 GiB）完整资源包**（最低空间要求 9 GB）。

## 运行

```bash
python win7.py
```

首次启动会要求选择存储位置，并在所选位置创建「Win7存储点位」文件夹；配置写入 `win7_config.json`，存档写入 `win7_save.json`，模拟系统的文档、下载文件、回收站位于 `Win7_Sim` 文件夹。

可选参数：

- `--windowed` 窗口模式（默认）
- `--size 1024x768` 指定窗口大小
- `--fullscreen` 全屏运行
- `--classic` 使用自绘矢量素材
- `--no-splash` 跳过启动画面
- `--upd` 启动后检查云端更新

## V2.22 更新（额外库全部随包 · 每次启动自动检测安装）

- `wheels/` 文件夹补齐全部额外库：PyQt6、PyQt6-WebEngine、PyQt6-sip、PyQt6-Qt6、WebEngine Qt6 二进制、unicorn，以及 wxPython 4.2.2/4.3.2/4.4.0（覆盖 Windows amd64 Python 3.8/3.10/3.11/3.12/3.13）。
- 每次启动自动检测当前 Python 是否已安装 PyQt6/WebEngine、wxPython、unicorn；缺少任意一项时后台自动从 `wheels/` 离线 pip 安装，不再弹窗询问，安装完成后自动刷新真 IE 内核缓存。
- 优先完全离线安装；只有离线安装失败时才回退在线 PyPI 源重试。非 Windows 系统不执行自动安装。
- 手动“安装真 IE 内核”和 WIN7-X86 缺库安装也会优先使用同一份 `wheels/`。

## V2.21 更新（右键新建快捷方式 / 文件夹与重命名）

- 桌面空白处右键“新建”新增“文件夹”和“快捷方式”（保留“文本文档”）。
- 快捷方式以 `.lnk` 文件保存，可填写程序名（如 notepad、计算器、画图、记事本）、文件/文件夹路径或网址；双击即可打开，并拥有独立快捷方式图标。
- 桌面图标右键新增“重命名”；新建的文件夹、快捷方式和桌面已有文件都可重命名，重命名快捷方式会保留 `.lnk` 扩展名并更新显示名称。
- 双击桌面上的文件夹或快捷方式，打开文件夹窗口；文件夹窗口支持新建文件夹/快捷方式/文本文档、重命名、删除、属性、刷新与向上返回。
- 删除文件/文件夹支持进入回收站；系统项目不能重命名或删除。

## V2.20 更新（图片查看器支持下载图片与本地图片）

- 图片查看器新增“打开图片”按钮，可直接选择电脑上的任意 PNG/JPG/JPEG/GIF/BMP 查看。
- 自动收录模拟系统 `C:\下载` 中通过 IE 下载的图片（显示为“文件名（下载）”），无需手动复制。
- 在“我的电脑 → C:\下载”或桌面双击下载的图片，直接交给内置图片查看器打开；下载的音频/视频直接交给 Windows Media Player。
- 保留原有“我的图片”文件夹、系统壁纸、缩放/旋转/上一张/下一张/设为壁纸功能。

## V2.19 更新（真实本地媒体播放器）

- Windows Media Player 改为真正可用的本地媒体播放器：自动扫描「音乐」「视频」文件夹，支持打开本地文件与文件夹。
- 音频：Windows 使用系统 winmm/MCI 播放 WAV 与 MP3（暂停/继续/停止/拖动进度/上一首/下一首），MCI 不可用时 WAV 回退 winsound；其他系统有 FFplay 时使用 FFplay。
- 视频：默认调用系统默认播放器；可在播放器内切换“视频：Qt内核”，在已安装 PyQt6 QtMultimedia 时用内置 Qt 视频窗口播放。
- 图片查看器继续保留，资源管理器中双击“我的图片”直接打开图片查看器，播放器内也有“打开图片”入口。
- 兼容旧截图脚本：空播放列表时点击播放只提示，不再弹出文件对话框阻塞。

## V2.18 更新（稳定性与商店体验大更新）

- 看门狗与诊断：主界面超时无响应会自动导出全部线程堆栈到数据目录“诊断/卡死日志_*.txt”，达到阈值自动退出并在下次启动提示进入安全模式；异常和启动/退出写入 `诊断/win7.log`；新增 `--safe` 安全模式。
- 模型下载支持暂停/继续与取消：进度保存在 `Win7_Sim/应用商店/_downloads/<id>/`，退出或断线后再次下载自动断点续传；界面新增“暂停/继续”“取消”按钮。
- 模型分片改为多镜像同时供片：每个分片可在最快镜像失败后自动换下一个镜像，单源限速时仍可由其他镜像补位。
- 更新采用原子替换：应用和模型先安装到临时目录，旧版本保留为备份，替换成功后才清理；失败自动回滚，不再出现更新失败旧应用也没了。
- 商店新增“全部更新”队列（自动依次更新所有可更新项并汇总结果）和“应用体检”（检查已安装应用的入口、语法与模型目录完整性）。
- 主程序更新补丁地址增加 jsDelivr 版本标签地址（`@v版本`），绕过 `@main` 缓存滞后。

## V2.17 更新（应用商店下载提速）

- 云端应用清单改为 4 个镜像同时请求，谁先返回有效列表就用谁，不再按顺序等 GitHub Raw 超时再切 jsDelivr。
- 应用安装改为多镜像并发下载、各自校验大小与 SHA256，最快完成的源直接安装，坏源/慢源不再拖住整体速度。
- AI 模型下载：先并行测速选最快镜像；支持 Range 的源自动 4 线程分片并行下载，失败分片独立重试，不支持时自动回退单线程。

## V2.16 更新（修复启动卡死）

- 修复启动后约 1 秒界面卡死的问题：原来会在 Tk 主线程同步探测本机 wxPython / PyQt6 内核，逐个候选 Python 最长各等待 25 秒，多个解释器时会长时间无响应；现在改为后台线程探测，界面保持可操作。
- 探测结果缓存，避免重复启动子进程；单个解释器探测超时从 25 秒缩短到 8 秒，安装完成后再刷新缓存。

## V2.15 更新（应用独立图标）

- 修复天气查询、IP 查询、二维码生成器、飞机大战 4 款应用显示成 IE 浏览器图标的问题，分别改为独立绘制的天气、IP、二维码、飞机大战图标。
- 应用商店条目中的 `icon` 改为各自独立的图标名，桌面快捷方式和窗口标题栏同步生效。
- 后续新增应用必须使用独立图标，不再复用浏览器图标或其他已有应用图标。

## V2.14 更新（每个 AI 模型独立桌面快捷方式）

- **10 个 AI 各一个桌面快捷方式**：桌面直接显示 BERT 中文、BERT 英文、DistilBERT、DistilGPT-2、GPT-2 124M、GPT-2 Medium、Whisper Small、FLAN-T5 Base、Qwen2.5 0.5B、Qwen2.5 Coder 0.5B 共 10 个独立图标。
- **双击直接启动对应模型**：双击某个 AI 快捷方式会打开「AI 模型启动器」，自动选中该模型并开始加载，无需再手动从列表选择；启动器已打开时会切换并启动对应模型。
- **应用商店安装模型后同步刷新桌面**：从应用商店下载模型完成后自动刷新桌面快捷方式；55 款应用仍各自拥有独立的桌面快捷方式。
- **原有入口保留**：桌面「AI 模型」图标可打开启动器总览；开始菜单、左侧菜单、控制面板、应用商店入口不变。

## V2.13 更新（内置 AI 模型启动器）

- **新增内置「AI 模型启动器」（内置应用共 30 个）**：入口包括开始菜单 → 系统 → AI 模型启动器、左侧固定菜单「AI 模型」、桌面「AI 模型」图标、控制面板，以及应用商店按钮「AI 模型启动器」。
- **自动发现模型**：同时扫描完整资源包的 `Win7/models/` 与应用商店下载的 `Win7_Sim/模型/`，共 10 个离线模型可直接选择。
- **启动与运行**：点击「启动模型」后在后台线程加载本地模型，不阻塞界面；文本模型支持提示词生成（GPT-2 / DistilGPT-2 / GPT-2 Medium / Qwen2.5 / Qwen2.5 Coder），FLAN-T5 支持指令生成，BERT / DistilBERT 支持两段文本语义相似度，Whisper Small 支持输入音频路径进行语音识别。
- **缺失运行库处理**：未安装 torch / transformers 或版本不兼容时给出明确提示，不会崩溃；模型启动与运行结果统一显示在输出区。

## V2.12 更新（应用商店新增 10 个 AI 模型）

- **应用商店新增「AI 模型」分类**：10 个离线 AI 模型全部进入应用商店，共 **65 个条目（55 款应用 + 10 个 AI 模型）**，独立云端仓库 `aohu20/win7-apps` 的 Release `models-v1` 提供模型包下载。
- **模型列表**：DistilBERT Base（约 257 MB）、DistilGPT-2（约 340 MB）、BERT 中文 Base（约 393 MB）、BERT 英文 Base（约 421 MB）、GPT-2 124M（约 526 MB）、Whisper Small（约 927 MB）、FLAN-T5 Base（约 948 MB）、Qwen2.5 0.5B Instruct（约 954 MB）、Qwen2.5 Coder 0.5B（约 954 MB）、GPT-2 Medium 355M（约 1.5 GB）。
- **模型下载与安装**：在应用商店「AI 模型」分类中选择模型，点击「下载模型」即可从独立云端按需下载；支持大文件下载进度、文件大小校验和 SHA256 校验，解压安装到 `Win7存储点位/Win7_Sim/模型/<模型目录>`，支持卸载；模型不创建桌面快捷方式。
- **客户端增强**：模型包允许 `.bin` / `.safetensors` / `.model` 等模型文件类型，包大小上限提升到 2.3 GB；支持模型专属的下载进度、安装状态与「查看模型位置」。
- **桌面快捷方式**：应用商店下载的 55 款应用继续自动创建桌面快捷方式，双击打开，卸载同步移除。

## V2.11 更新（应用商店 · 独立应用云端）

- **新增「Win7 应用商店」内置应用（共 29 个内置应用）**：开始菜单 → 系统 → Win7 应用商店；左侧固定菜单「应用商店」；桌面「应用商店」图标；控制面板与应用中心也提供入口。
- **独立应用云端仓库**：应用包与清单放在独立仓库 `aohu20/win7-apps`（`store.json` + `apps/*.w7app` + `README.md`），不随 Win7 主包分发，与 Win7 主仓库分开更新。客户端依次尝试 raw.githubusercontent、jsDelivr（带缓存刷新参数）、ghfast、GitHub API，下载后校验文件大小与 SHA256。
- **应用商店共 55 款应用**：工具 17、游戏 9、效率 9、学习 7、系统 5、编程 3、娱乐 2、网络 2、生活 1。支持分类筛选、搜索、应用详情、下载进度条、一键下载安装、打开、卸载，以及离线缓存列表。
- **桌面快捷方式**：任意应用从应用商店下载安装成功后，自动在桌面创建对应快捷方式，双击即可打开（也可从开始菜单「应用商店」打开商店后点「打开应用」）；卸载应用会同步移除桌面快捷方式。
- **修复与增强**：商店清单与安装包改为优先直连最新 GitHub raw，避免 CDN 旧缓存导致 403/SHA256 不一致；修正 6 款应用启动异常；修复多个应用控件事件绑定与窗口布局细节。

## V2.1 大更新（再增约 5.3 GB，总计约 10.96 GB / 10.21 GiB）

### 新增素材（全部来自官方/开源渠道）

- **离线 AI 模型 +5（共 10 个，约 7.0 GB）**：`qwen2.5-0.5b-instruct`（Qwen2.5 0.5B 中英对话）、`qwen2.5-coder-0.5b-instruct`（代码生成）、`flan-t5-base`（指令理解）、`distilbert-base-uncased`、`gpt2-medium`；连同原有 GPT-2、DistilGPT-2、BERT 中英文、Whisper Small。均取自 Hugging Face 官方模型仓库（hf-mirror.com 镜像）。
- **真实桌面应用 +2（共 6 款，约 1.0 GB）**：`Audacity 4.0.2`（音频编辑，GitHub 官方 Release）、`Notepad++ 8.9.9.1 便携版`（GitHub 官方 Release）；连同 Blender 4.2.3、OBS Studio 33.0.3、Shotcut 26.11.15、FFmpeg GPL。
- **离线 Python 库 +5（共 198 个 wheels，约 2.0 GB）**：新增 `paddlepaddle`、`onnxruntime-gpu`、`jaxlib`、`pyarrow`、`polars`（PyPI 官方 Windows amd64 / CPython 3.10）。
- **Win7 高清壁纸 +31（共 36 张）**：来自 gfdgd-xi/windows7-wallpapers，在「显示属性」中直接切换。
- **壁纸素材与启动/登录/关机界面重做**：启动画面改为黑色背景 + “正在启动 Windows” + 发光四色旗动画 + 环绕星点 + 三点进度；登录/注销欢迎页改为 Win7 压暗壁纸 + 品牌 + Administrator 磁贴 + 登录按钮；关机/重启画面改四色旗光晕，不再使用 XP Logo。
- **剩余 XP 文案清理**：winver → Windows 7 Build 7601；systeminfo → 6.1.7601 / 4096 MB；记事本 → 版本 6.1；Windows Media Player 12；Win7-X86 真内核；UAA 与添加/删除程序列表同步更新。
- **系统最低空间要求提升为 9 GB（9216 MB）**，内存显示 8192 MB；应用中心目标 ≥ 9 GB（实测 10.00+ GB ✓）。

### 新增「系统备份与还原」（备份 10 天后自动删除）

- 入口：开始菜单 → 系统 → 系统备份与还原；控制面板 → 备份和还原；桌面「备份和还原」图标。
- 一键创建系统还原点：打包 `win7_save.json` 与 `Win7_Sim`（我的文档 / 桌面 / 图片 / 音乐等）到「Win7存储点位/系统备份/Win7备份_YYYYmmdd-HHMMSS.zip」，内含 `backup_meta.json`。
- 备份自动保留 **10 天**：列表显示剩余天数与到期时间；程序启动、自动保存周期（15 秒）以及备份管理器中都会自动清理到期备份。
- 支持选中备份后还原（还原前自动创建“还原前自动备份”安全快照），还原完成后即时重载存档与 Win7_Sim。
- 测试已验证：创建、ZIP 内容、还原文档与存档、到期备份自动清理、应用全部 28 个打开无异常。

### 分卷下载

GitHub Release `v2.1` 提供 **6 个分卷 ZIP**（单个 <2 GB），全部解压到同一目录合并成 `Win7/`。详见 `使用说明.txt`。

## V2.0 大更新（≥5 GB）

### 新增 11 个内置应用（共 27 个）

写字板、表格（支持 `=SUM/AVG/MIN/MAX/COUNT` 公式与 CSV 导入导出）、演示（多页编辑 + 全屏放映 + JSON 保存）、任务管理器（CPU/内存曲线与结束任务）、图片查看器（缩放/旋转/设为壁纸）、压缩管理器（文档备份 ZIP / 解压 / 删除）、日历（时钟与每日备忘录）、2048、俄罗斯方块、控制面板、应用中心（资源统计与真实软件入口）。

### 附带的真实 Windows 开源应用（`Win7/apps/`，约 1.0 GB）

- Blender 4.2.3（3D 建模/渲染，便携 ZIP）
- OBS Studio 33.0.3（录屏/直播，便携 ZIP）
- Shotcut 26.11.15（视频剪辑，便携 ZIP）
- FFmpeg GPL（音视频转码，便携 ZIP）

### 离线 Python 库（`Win7/wheels_extra/`，193 个文件，约 1.7 GB）

面向 Windows amd64 / CPython 3.10 的 wheels：torch、tensorflow-cpu、PySide6、PyQt6 / WebEngine、OpenCV、Pandas、SciPy、Matplotlib、Pillow、PyGame、ONNX Runtime、scikit-learn、XGBoost、LightGBM、CatBoost、Transformers、Diffusers、Playwright、PyInstaller、PyWin32 等。

离线安装示例：

```bash
python -m pip install --no-index --find-links wheels_extra numpy pandas pillow opencv-python
```

### 离线 AI 模型（`Win7/models/`，约 2.7 GB）

- `gpt2`、`distilgpt2`：英文文本生成
- `bert-base-chinese`、`bert-base-uncased`：中英文语义理解
- `whisper-small`：语音识别

配合 `wheels_extra` 中的 torch / transformers 可离线加载。

### 5 GB 空间要求

- 系统属性显示：**硬盘空间: 最低 5 GB（已用 5120 MB）**，内存 4096 MB。
- 应用中心显示资源总计（≥5 GB 目标进度条）与分类明细。
- 完整 Win7 文件夹约 **5.26 GiB（5.65 GB）**，完整包分 4 个分卷（每个 <2 GB，详见 `使用说明.txt`）。

## 分卷完整包

GitHub Release `v2.0` 提供 4 个分卷 ZIP，解压到同一目录合并成 `Win7/`：

1. `Win7-2.0-part1.zip`：程序、素材、真 IE 内核 wheels、`apps/` 真实应用
2. `Win7-2.0-part2.zip`：`wheels_extra/` 离线 Python 库
3. `Win7-2.0-part3.zip`：`models/`（gpt2、distilgpt2、bert-base-chinese）
4. `Win7-2.0-part4.zip`：`models/`（bert-base-uncased、whisper-small）

V1.0 → V2.0 小补丁：`updates/Win7-1.0-to-2.0-patch.zip`（仅程序与说明，约 0.5 MB，V1.0 内 Windows Update 可直接下载；≥5 GB 资源需下载分卷完整包）。

## 功能

- Windows 7 玻璃任务栏与开始菜单（真实开始球素材）、Windows 7 系统属性、显示属性
- 36 张 Windows 7 壁纸（官方 Harmony、雪湖日出、山涧瀑布、繁花、晨曦 + 31 张高清壁纸）
- 真实 Windows 7 图标集（53 类图标，16/24/32/48/64 多尺寸）
- Windows 7 开机动画（正在启动 Windows + 发光四色旗 + 环绕星点 + 三点进度）与登录/关机动效
- 记事本、写字板、表格、演示、画图、计算器、扫雷、纸牌、2048、俄罗斯方块、命令提示符、资源管理器、Internet Explorer、Windows Media Player 12、图片查看器、压缩管理器、日历、任务管理器、控制面板、应用中心、系统备份与还原、回收站
- 首次启动选择存储位置，固定创建「Win7存储点位」
- 桌面右键菜单、右键删除文件/图标、新建文本文档、更换壁纸
- 云端更新：GitHub 仓库 `aohu20/win7` 的 `update.json`、Release 完整包与补丁包；jsDelivr / raw / ghfast 多源

## 素材来源

- Windows 7 图标：B00merang Artwork / Windows-7（GPL-3.0）
- Windows 7 开始球：B00merang Project / windows-7
- Windows 7 壁纸：gfdgd-xi / windows7-wallpapers（Harmony 等）
- 真实应用：Blender、OBS Studio、Shotcut、FFmpeg、Audacity、Notepad++ 官方发布包
- 离线库与模型：PyPI、Hugging Face 官方模型仓库
详见 `assets/CREDITS.txt`。

## 发布与更新

- 仓库：https://github.com/aohu20/win7
- Release：https://github.com/aohu20/win7/releases/latest
- 更新清单：https://raw.githubusercontent.com/aohu20/win7/main/update.json（镜像：jsDelivr / ghfast）
- 云端更新包下载后暂存，关机或重启时安装，不覆盖 `win7_save.json`

## 更新日志

### V2.0（2026-12-29）

- 新增 11 个内置应用，内置应用总数 27 个
- 新增 4 款真实 Windows 开源应用、193 个离线 Python 库 wheels、5 个离线 AI 模型
- 完整资源包 ≥5 GB（4 个分卷），系统属性与空间要求改为 5 GB（5120 MB）
- 新增应用中心、控制面板、任务管理器等系统组件
- 修复演示放映叠层、字体与按钮回调问题

### V1.0（2026-12-29）

- 从 Windows XP 模拟器 V2.0 拆分出的独立 Windows 7 版本
- 独立数据目录与独立仓库 `aohu20/win7`，独立更新清单
- 默认即进入 Windows 7：Win7 壁纸、Win7 图标、Win7 开始菜单、Win7 任务栏、Win7 系统属性、Win7 开机动画

### V2.1（2026-12-29）

- 再增约 5.3 GB 官方开源资源：+5 模型（Qwen2.5 0.5B / Coder 0.5B、FLAN-T5 Base、DistilBERT、GPT-2 Medium）、+2 真实应用（Audacity 4.0.2、Notepad++ 8.9.9.1）、+5 离线库（paddlepaddle、onnxruntime-gpu、jaxlib、pyarrow、polars），总包约 10.96 GB（10.21 GiB）。
- 新增 31 张 Win7 高清壁纸，显示属性壁纸列表 36 张。
- 重做启动画面、登录欢迎画面、关机画面为 Windows 7 风格，清理剩余 XP 文案。
- 新增「系统备份与还原」应用（含控制面板/开始菜单/桌面入口），备份自动保留 10 天后删除。
- 最低空间要求 9 GB（9216 MB），应用中心目标 ≥ 9 GB。

### V2.11（2026-12-29）

- 新增内置「Win7 应用商店」（内置应用共 29 个）：开始菜单/左侧菜单/桌面/控制面板/应用中心均可进入。
- 应用商店接入独立云端仓库 `aohu20/win7-apps`，共 55 款应用，分类筛选、搜索、详情、进度条、SHA256 校验、安装/打开/卸载、离线缓存。
- 从应用商店下载安装的应用自动创建桌面快捷方式，双击打开；卸载同步移除快捷方式。
- 云端下载优先直连 GitHub raw，支持 jsDelivr/ghfast/API 回退并绕过 CDN 旧缓存，修复 6 款应用启动异常。

### V2.12（2026-12-29）

- 应用商店新增「AI 模型」分类，10 个 AI 模型全部进入应用商店（共 55 款应用 + 10 个模型）。
- 模型包托管于独立云端仓库 `aohu20/win7-apps` 的 Release `models-v1`，在应用商店按需下载、SHA256 校验并安装到 `Win7_Sim/模型`。
- 模型支持下载进度、安装状态、重新下载、查看模型位置与卸载。

### V2.13（2026-12-29）

- 新增内置「AI 模型启动器」，桌面、开始菜单、左侧菜单、控制面板与应用商店均可打开。
- 自动读取 `Win7/models` 与 `Win7_Sim/模型` 中的 10 个模型，一键启动后运行文本生成、指令生成、语义相似度或语音识别。
- 模型加载与推理在后台线程执行，界面保持响应；缺少运行库或版本不兼容时输出明确提示。

### V2.14（2026-12-29）

- 每个 AI 模型独立创建桌面快捷方式（共 10 个），双击后打开 AI 模型启动器并自动选择、加载该模型。
- 启动器已打开时通过快捷方式可切换模型并重新启动；应用商店安装模型后自动刷新桌面图标。

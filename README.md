# Windows 7 模拟器（独立云端版 · V2.0）

纯 Python + tkinter 单文件桌面模拟器，从《Windows XP 模拟器》中单独拆分的 Windows 7 独立版本，拥有独立仓库、独立更新通道与独立存储位置；V2.0 扩充为 **≥5 GB 完整资源包**。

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
- 5 张 Windows 7 主题壁纸（官方 Harmony、雪湖日出、山涧瀑布、繁花、晨曦）
- 真实 Windows 7 图标集（53 类图标，16/24/32/48/64 多尺寸）
- Windows 7 开机动画（正在启动 Windows + 四色旗）
- 记事本、写字板、表格、演示、画图、计算器、扫雷、纸牌、2048、俄罗斯方块、命令提示符、资源管理器、Internet Explorer、Windows Media Player、图片查看器、压缩管理器、日历、任务管理器、控制面板、应用中心、回收站
- 首次启动选择存储位置，固定创建「Win7存储点位」
- 桌面右键菜单、右键删除文件/图标、新建文本文档、更换壁纸
- 云端更新：GitHub 仓库 `aohu20/win7` 的 `update.json`、Release 完整包与补丁包；jsDelivr / raw / ghfast 多源

## 素材来源

- Windows 7 图标：B00merang Artwork / Windows-7（GPL-3.0）
- Windows 7 开始球：B00merang Project / windows-7
- Windows 7 壁纸：gfdgd-xi / windows7-wallpapers（Harmony 等）
- 真实应用：Blender、OBS Studio、Shotcut、FFmpeg 官方发布包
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
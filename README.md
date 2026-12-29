# Windows 7 模拟器（独立云端版）

纯 Python + tkinter 单文件桌面模拟器，从《Windows XP 模拟器》中单独拆分出的 Windows 7 独立版本，拥有独立仓库、独立更新通道与独立存储位置。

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

## 功能

- Windows 7 玻璃任务栏与开始菜单（真实开始球素材）、Windows 7 系统属性、显示属性
- 5 张 Windows 7 主题壁纸（官方 Harmony、雪湖日出、山涧瀑布、繁花、晨曦）
- 真实 Windows 7 图标集（53 类图标，16/24/32/48/64 多尺寸）
- Windows 7 开机动画（正在启动 Windows + 四色旗）
- 记事本、画图、计算器、扫雷、纸牌、命令提示符、资源管理器、Internet Explorer、Windows Media Player、回收站
- 首次启动选择存储位置，固定创建「Win7存储点位」
- 桌面右键菜单、右键删除文件/图标、新建文本文档、更换壁纸
- 云端更新：GitHub 仓库 `aohu20/win7` 的 `update.json`、Release 完整包与补丁包；jsDelivr / raw / ghfast 多源

## V1.0

- 从 Windows XP 模拟器 V2.0 拆分出的独立 Windows 7 版本
- 独立数据目录与独立仓库 `aohu20/win7`，独立更新清单
- 默认即进入 Windows 7：Win7 壁纸、Win7 图标、Win7 开始菜单、Win7 任务栏、Win7 系统属性、Win7 开机动画
- 壁纸列表仅保留 Windows 7 主题壁纸

## 素材来源

- Windows 7 图标：B00merang Artwork / Windows-7（GPL-3.0）
- Windows 7 开始球：B00merang Project / windows-7
- Windows 7 壁纸：gfdgd-xi / windows7-wallpapers（Harmony 等）
详见 `assets/CREDITS.txt`。

## 发布与更新

- 仓库：https://github.com/aohu20/win7
- Release：https://github.com/aohu20/win7/releases/latest
- 更新清单：https://raw.githubusercontent.com/aohu20/win7/main/update.json（镜像：jsDelivr / ghfast）
- 云端更新包下载后暂存，关机或重启时安装，不覆盖 `win7_save.json`

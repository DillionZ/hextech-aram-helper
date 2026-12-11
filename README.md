# 海克斯大乱斗助手（个人自用版）

一个完全开源、无商业授权模块的 Windows 海克斯大乱斗（Hextech ARAM）桌面悬浮窗助手，用于个人娱乐与版本查询参考。

## 下载使用（Windows）

前往本仓库的 [Releases 页面](https://github.com/DillionZ/hextech-aram-helper/releases) 下载最新版本：
- **安装版**（`HextechAramHelper-Setup-x.x.x.exe`）：双击按向导安装即可，自动创建桌面快捷方式。
- **绿色便携版**（`HextechAramHelper-win64-portable.zip`）：解压整个文件夹到固定目录，运行其中的 `HextechAramHelper.exe`。

## 核心功能

- **自动识别英雄（LCU API）**：通过英雄联盟客户端本地接口（`LeagueClientUx.exe` 命令行参数或 `lockfile`）实时感知当前选人阶段英雄，并支持局内 Live Client Data API 兜底识别。
- **海克斯三选一屏幕识别（DXGI + RapidOCR）**：按下 `F8` 或点击识别按钮，自动截取三张海克斯强化卡片区域并做本地 OCR 识别，结合当前英雄标签给出评级（`S+ / S / A / B`）与推荐选择。
- **官方数据热同步**：支持一键从 Riot 官方 Data Dragon 与 CommunityDragon 拉取最新版本的中文英雄、装备与海克斯强化数据，缓存至本地 `~/.hextech_aram_helper/cache/`，离线可用。
- **无边框悬浮窗与单按 Alt 热键**：海克斯暗金风格置顶悬浮窗，支持单按 `Alt` 收起/展开（`Alt+Tab`、`Alt+Q` 等组合键不会误触），并附带系统托盘控制。
- **完全可自定义攻略**：内置精选海克斯与英雄一图流模板，支持在 `~/.hextech_aram_helper/custom_guides.json` 中覆盖或扩展自己的出装与海克斯偏好。

## Windows 本地运行

1. 安装 Python 3.11（64 位）。
2. 安装依赖并启动：
   ```bat
   pip install -r requirements.txt
   python main.py
   ```
3. **游戏视频设置**：将英雄联盟游戏内「设置 -> 视频 -> 窗口模式」设置为 **无边框**，否则全屏模式下游戏画面会遮挡悬浮窗。
4. **管理员权限提示**：如果英雄联盟客户端以管理员身份运行，请同样以管理员身份运行本助手，否则游戏窗口处于焦点时单按 `Alt` 全局热键可能无法触发。

## 自定义配置与数据

- 主配置文件：`~/.hextech_aram_helper/config.json`（包含窗口位置、透明度、热键与三张海克斯卡片的归一化截图区域 `ocr_card_regions`）。
- 攻略与评级文件：
  - 内置数据：`src/hextech_aram/data/guides.json` 与 `src/hextech_aram/data/augment_tiers.json`
  - 个人覆盖：`~/.hextech_aram_helper/custom_guides.json`（格式与 `guides.json` 一致，更新程序时不会被覆盖）。

## 打包为 Windows `.exe`

- **本地 Windows 打包**：运行 `packaging\build_windows.bat`，会在 `dist\HextechAramHelper\` 生成绿色免安装目录，配合 `packaging\installer.iss`（Inno Setup）可生成安装包。
- **GitHub Actions 自动打包**：推送代码到 GitHub 后，Workflow `.github/workflows/build-windows.yml` 会在 `windows-latest` 环境自动构建并上传 Windows 可执行包产物。

## 合规说明

本工具仅读取英雄联盟客户端公开的本地 LCU / Live Client 接口及屏幕图像，**不读取游戏内存、不注入游戏进程、不拦截或自动发送游戏按键**，仅供个人学习与对局信息查询使用。

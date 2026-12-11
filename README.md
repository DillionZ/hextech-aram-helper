# 海克斯大乱斗助手（个人自用版）

一个完全开源、无任何商业授权模块的 Windows 海克斯大乱斗（Hextech ARAM）桌面悬浮窗助手，用于个人娱乐与版本查询参考。

## 下载使用（Windows）

前往本仓库的 [Releases 页面](https://github.com/DillionZ/hextech-aram-helper/releases) 下载最新版本：
- **安装版**（`HextechAramHelper-Setup-x.x.x.exe`）：双击按向导安装即可，自动创建桌面快捷方式。
- **绿色便携版**（`HextechAramHelper-win64-portable.zip`）：解压整个文件夹到固定目录，运行其中的 `HextechAramHelper.exe`（不要把 `.exe` 单独拖出，需与 `_internal` 文件夹放在一起）。

> 首次打开若 Windows 提示「已保护你的电脑」，点击 **更多信息 → 仍要运行** 即可。

## 核心功能（v0.2）

- **选人胜率与候补席排行（LCU API）**：选人阶段自动读取当前英雄与候补席（`benchChampions`）列表，实时展示胜率与梯度（`T1~T4`）排行、推荐召唤师技能及多流派出装。
- **海克斯三选一自动识别与「留 / 刷」决策（DXGI + RapidOCR）**：
  - 对局中支持后台自动检测三选一画面（也可随时按 `F8` 手动触发），点击「选这张」即可记录已选海克斯并推进轮次（第 1~4 轮）。
  - 综合 **已选海克斯组合联动**、**冲突屏蔽**（如选「返璞归真」后屏蔽大招强化）、**第 1~4 轮阶段权重**、**贝叶斯小样本平滑** 与 **当前流派协同度** 算分，并在同品质剩余卡池中计算刷出更好海克斯的概率（>60% 建议「刷」，否则「留」）。
- **局内流派自动判定与关键海克斯实时换装**：
  - 通过 Riot Live Client Data API（`127.0.0.1:2999`）实时读取已购装备与当前技能急速，按概率判定当前流派（达到 80% 从「暂定」转为「已判定」）。
  - 拿到「命运之武器」（限 0 件传说装前）、「物理转魔法」、「终极九头蛇」（自动标出三把九头蛇前置）时自动切换推荐出装，并锁定首次触发的换装方案。
- **海斗骚套路、大法师急速差值与锻体碎片推荐**：
  - 刷出「英雄 + 核心海克斯」（如女枪/艾希+大法师、亚索/剑圣+秘术冲拳、卡牌+回响施放、女警+亮出你的剑等）且成装数 < 3 时自动展开骚套路思路。
  - 拿到「大法师」时实时计算还差多少技能急速成型；内置「锻体碎片」推荐（拿到「物理转魔法」时优先留攻击力）。
- **官方数据 + GitHub 远程 JSON 热同步**：
  - 点击「同步版本数据」一键从 Riot 官方 Data Dragon、CommunityDragon 及本仓库 `main` 分支拉取最新中文英雄、装备、海克斯与攻略规则，缓存至本地 `~/.hextech_aram_helper/cache/`，无需重装 `.exe`。
- **无边框悬浮窗与单按 Alt 热键**：海克斯暗金风格置顶悬浮窗，支持单按 `Alt` 收起/展开（`Alt+Tab`、`Alt+Q` 等组合键不会误触），并附带系统托盘控制。

## Windows 本地运行（源码开发）

1. 安装 Python 3.11（64 位）。
2. 安装依赖并启动：
   ```bat
   pip install -r requirements.txt
   python main.py
   ```
3. **游戏视频设置**：将英雄联盟游戏内「设置 -> 视频 -> 窗口模式」设置为 **无边框**，否则全屏模式下游戏画面会遮挡悬浮窗。
4. **管理员权限提示**：如果英雄联盟客户端以管理员身份运行，请同样以管理员身份运行本助手，否则游戏窗口处于焦点时单按 `Alt` 全局热键可能无法触发。

## 自定义配置、数据与排障

- **主配置文件**：`~/.hextech_aram_helper/config.json`（包含窗口位置、透明度、热键、远程规则仓库地址 `remote_data_base_url` 以及三张海克斯卡片的归一化截图区域 `ocr_card_regions`）。
- **内置攻略与联动规则**：
  - `src/hextech_aram/data/guides.json`（英雄胜率与多流派出装）
  - `src/hextech_aram/data/augment_tiers.json`（海克斯评级、胜率与阶段权重）
  - `src/hextech_aram/data/synergies.json`（组合联动、冲突、换装规则与骚套路）
- **个人最高优先级覆盖**：`~/.hextech_aram_helper/custom_guides.json`（格式与 `guides.json` 一致，更新程序或同步远程数据时不会被覆盖）。
- **排障日志**：如遇到任何异常，可查看 `~/.hextech_aram_helper/app.log`。

## 打包与自动发布

- **本地 Windows 打包**：运行 `packaging\build_windows.bat`，会在 `dist\HextechAramHelper\` 生成绿色免安装目录，配合 `packaging\installer.iss`（Inno Setup）可生成安装包。
- **GitHub Actions 自动发布**：推送代码到 `main` 会在 Actions 上传构建产物；推送 `v*` 版本标签（如 `git tag v0.2.1 && git push origin v0.2.1`）会自动打包便携 `.zip` 与 Inno Setup 安装包并发布到 **Releases**。

## 合规说明

本工具仅读取英雄联盟客户端公开的本地 LCU / Live Client 接口及屏幕图像，**不读取游戏内存、不注入游戏进程、不拦截或自动发送游戏按键**，仅供个人学习与对局信息查询使用。

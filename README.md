# 海克斯助手（英雄联盟海克斯大乱斗个人版）

一个完全开源、无任何商业授权模块的 Windows 英雄联盟「海克斯大乱斗（Hextech ARAM）」桌面悬浮窗助手，用于个人娱乐与版本查询参考。

## 下载与安装（Windows）

前往本仓库的 [Releases 页面](https://github.com/DillionZ/hextech-aram-helper/releases) 下载最新版本：

- **安装版（推荐）**：`HextechAramHelper-Setup-x.x.x.exe` — 双击按向导安装即可，自动在桌面与开始菜单创建「海克斯助手」快捷方式；升级新版时直接覆盖安装即可，如需卸载可在安装目录运行 `unins000.exe` 或通过系统「应用和功能」卸载。
- **绿色便携版**：`HextechAramHelper-win64-portable.zip` — 解压整个文件夹到固定目录，运行其中的 `HextechAramHelper.exe`（不要把 `.exe` 单独拖出，需与 `_internal` 文件夹放在一起）。

> **使用前必看**：
> 1. **SmartScreen 提示**：首次打开若 Windows 提示「已保护你的电脑」，点击 **更多信息 → 仍要运行** 即可。
> 2. **管理员权限**：安装包已默认配置 UAC 提权，以便英雄联盟游戏窗口处于焦点时，全局 `Alt` / `F8` 热键依然能稳定响应。
> 3. **游戏视频模式**：请将英雄联盟游戏内「设置 → 视频 → 窗口模式」设为 **无边框（Borderless）**，避免全屏模式遮挡悬浮窗。

## 快捷键与日常使用

- **`单按 Alt`**：显示 / 隐藏悬浮窗（`Alt+Tab`、`Alt+Q` 等组合键不会误触；采用只读按键状态轮询，绝不阻塞键盘打字）。
- **`F8`**：手动立即识别当前屏幕上的海克斯 3 选 1（悬浮窗已开启防截屏穿透，即使窗口压在卡片上方也能正常识别）。
- **全自动对局流程**：
  - 选人阶段自动读取当前英雄与候补席胜率，并自动清空上一局的已选海克斯、轮次与流派锁定。
  - 对局中开启「自动识别」后，后台仅在成功匹配到 **≥ 2 张真实海克斯强化卡** 时才会刷新推荐（团战飘字、击杀播报与玩家 ID 不会误触发）。
  - 点击卡片旁的「选这张」，即可记录已选海克斯、推进轮次（第 1～4 轮）并触发组合联动与换装判断。

## 核心功能（v0.4）

- **腾讯官方国服数据直连 + 离线全量内置**：
  - 对接 `101.qq.com` 国服海克斯大乱斗每日榜单与分英雄攻略接口，实时获取官方 `S/A/B/C/D` 海克斯评级、胜率与热门三件套出装。
  - 安装包内置完整国服官方快照（**242 个**海克斯强化、**173 位**英雄胜率与资料、**706 件**中文装备字典），冷启动与弱网环境下也能秒出准确数据，不出现「暂未收录」。
- **选人胜率与候补席排行（LCU API）**：
  - 选人阶段自动读取当前英雄与候补席（`benchChampions`）列表，实时展示胜率与梯度（`T1~T4`）排行、推荐召唤师技能及多流派出装，支持中文名与常见外号快速搜索切换。
- **海克斯三选一自动识别与「留 / 刷」决策（DXGI + RapidOCR）**：
  - 采用单条带三栏标题提取与严格模糊匹配，精准识别海克斯卡片标题。
  - 综合 **国服英雄专属评级与胜率**、**已选海克斯组合联动**、**冲突屏蔽**（如选「返璞归真」后屏蔽大招强化）、**第 1～4 轮阶段权重**、**贝叶斯小样本平滑** 与 **当前流派协同度** 算分，并在同品质剩余卡池中计算刷出更好海克斯的概率（>60% 建议「刷」，否则「留」）。
- **局内流派自动判定与关键海克斯实时换装**：
  - 通过 Riot Live Client Data API（`127.0.0.1:2999`）实时读取已购装备与当前技能急速（兼容国服 `名字#编号` Riot ID），按概率判定当前流派（达到 80% 从「暂定」转为「已判定」）。
  - 拿到「命运之武器」（限 0 件传说装前）、「物理转魔法」、「终极九头蛇」（自动标出三把九头蛇前置）时自动切换推荐出装，并锁定首次触发的换装方案。
- **海斗骚套路、大法师急速差值与锻体碎片**：
  - 刷出「英雄 + 核心海克斯」（如女枪/艾希+大法师、亚索/剑圣+秘术冲拳、卡牌+回响施放、女警+亮出你的剑等）且成装数 < 3 时自动展开骚套路思路。
  - 拿到「大法师」时实时计算还差多少技能急速成型；内置「锻体碎片」推荐（拿到「物理转魔法」时优先留攻击力）。
- **一键版本数据热同步**：
  - 点击「同步版本数据」一键刷新最新国服 101 每日榜单、Riot 官方 Data Dragon / CommunityDragon 数据及远程规则，缓存至本地 `~/.hextech_aram_helper/cache/`，无需重装客户端。

## Windows 本地运行（源码开发）

1. 安装 Python 3.11+（64 位）。
2. 安装依赖并启动：
   ```bat
   pip install -r requirements.txt
   python main.py
   ```
3. 运行单元测试：
   ```bat
   set PYTHONPATH=src
   python -m unittest discover -s tests -v
   ```

## 自定义配置、数据与排障

- **主配置文件**：`~/.hextech_aram_helper/config.json`（包含窗口位置、透明度、热键、远程规则仓库地址 `remote_data_base_url` 以及单条带归一化截图区域 `ocr_scan_band`）。
- **内置国服快照与联动规则**：
  - `src/hextech_aram/data/augments_101.json`（242 个国服海克斯强化与胜率快照）
  - `src/hextech_aram/data/hero_ranks_101.json`（173 位英雄大乱斗胜率快照）
  - `src/hextech_aram/data/champions_101.json`（173 位英雄基础资料快照）
  - `src/hextech_aram/data/items_101.json`（706 件中文装备字典快照）
  - `src/hextech_aram/data/guides.json`（英雄胜率与多流派出装模板）
  - `src/hextech_aram/data/synergies.json`（组合联动、冲突、换装规则与骚套路）
- **个人最高优先级覆盖**：`~/.hextech_aram_helper/custom_guides.json`（格式与 `guides.json` 一致，更新程序或同步远程数据时不会被覆盖）。
- **排障日志与识别快照**：
  - 运行日志：`~/.hextech_aram_helper/app.log`
  - 最近一次 OCR 截图与识别详情：`~/.hextech_aram_helper/debug/last_scan.png` 与 `~/.hextech_aram_helper/debug/last_scan.json`

## 打包与自动发布

- **本地 Windows 打包**：运行 `packaging\build_windows.bat`，会在 `dist\HextechAramHelper\` 生成绿色免安装目录，配合 `packaging\installer.iss`（Inno Setup）可生成安装包。
- **GitHub Actions 自动发布**：推送代码到 `main` 会自动运行单元测试、无头 GUI + RapidOCR 冒烟测试并上传构建产物；推送 `v*` 版本标签（如 `git tag v0.4.2 && git push origin v0.4.2`）会自动打包便携 `.zip` 与 Inno Setup 安装包并发布到 **Releases**。

## 合规说明

本工具仅通过只读方式访问英雄联盟客户端公开的本地 LCU / Live Client 接口、执行只读屏幕截图及只读 `GetAsyncKeyState` 按键状态轮询，**不读取游戏内存、不注入游戏进程、不使用键盘钩子拦截输入、不自动发送任何游戏按键**，且不包含任何商业授权模块，仅供个人学习与对局信息查询使用。

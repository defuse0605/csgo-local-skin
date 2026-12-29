# CSGO-Local-Skin

**CS:GO 独立版本地换肤 / 第一人称外观预览工具。仅用于本机人机对局。**

仓库：<https://github.com/defuse0605/csgo-local-skin>  
发布页：<https://github.com/defuse0605/csgo-local-skin/releases>  
安装与测试教程：[docs/安装与测试教程.md](docs/安装与测试教程.md)

当前版本：**v1.0.2**（2026-12）  
平台：Windows 10/11 x64  
目标游戏：独立版 CS:GO（Steam AppID **4465480**，非 CS2）  
界面语言：简体中文

> **警告 / WARNING**
>
> **仅限本机人机对局。把改过的游戏文件带进联机、社区服务器或 VAC 保护的对局，可能导致账号被封禁或触发 VAC。崩溃或断电后，先完整退出游戏，再运行恢复；若恢复失败，请在 Steam 中对 CS:GO 使用“验证游戏文件完整性”。本工具不保证账号安全。**
>
> **Local bot matches only. Taking modified game files into online play, community servers, or VAC-secured matches may get the account banned or trigger VAC. After a crash or power loss, fully quit the game first, then run restore. If restore fails, use Steam’s “Verify integrity of game files” for CS:GO. Account safety is not guaranteed.**

> 这是一个本地单机工具，不是在线皮肤修改器。它不会修改 Steam 真实库存，不连接任何服务器，也不包含人机增强插件。
> 仅限本机人机对局；请勿在联机或社区服务器中使用。使用前请阅读[安全与限制](#安全与限制)。

---

## 功能

- **530 款枪械 / 刀具涂装**：全部使用游戏自带的成品贴图（样式 7/9），按武器筛选，不提供生成式枪刀贴图。
- **72 款手套**：沿用本地色板、分区和图案生成的第一人称近似预览，未模拟原生全部磨损、反光和花纹细节。
- **T / CT / 双方** 三套外观方案；双方共享枪型使用同一涂装，支持 18 种枪型的推荐款。
- **本地模拟库存**：新增、编辑、搜索、批量操作、备份、VDF 导入导出；仅操作本地 JSON，不接触 Steam 库存。
- **CT 默认武器**：可选将 CT 出生手枪切换为 USP-S、默认步枪切换为 M4A1-S（退出后恢复）。
- **默认刀预览**：通过临时第一人称模型别名显示选定的默认刀型。
- **安全恢复**：临时修改游戏资源索引/物品定义前完整备份，退出后校验恢复；支持异常中断后的手工恢复。
- **便携发布包**：自带 Python、numpy、Pillow、Tk；解压到本机可写目录后运行。

不包含：

- 生成 / 近似贴图的枪械和刀具涂装；
- 与游戏原生完全一致的涂装材质（种子、磨损、全部反光细节）；
- 人机增强（AI）功能；
- 第三人称皮肤、击杀图标、武器名称、贴纸、挂件、音乐盒；
- CS2、在线服务器、真实 Steam 库存或账户数据修改。

## 为什么只有 530 款枪刀？

游戏内置成品贴图的 530 个枪刀组合可以直接复用游戏贴图；其余 1,000 多款依赖游戏原生材质系统（`CustomWeapon`）。当前版本没有可靠地复现原生渲染，因此**没有把这些款式用近似贴图放进来**。以后如果原生渲染方案可靠，再通过更新提供。

## 安装与运行

### 发布包（推荐）

1. 从 [GitHub Releases](https://github.com/defuse0605/csgo-local-skin/releases/tag/v1.0.2) 下载 `CSGO-Local-Skin-v1.0.2.zip`。
2. 解压到本机可写目录；**不要在 ZIP 内直接启动**。
3. 登录 Steam，完整退出 CS:GO。
4. 双击 **`启动换肤.cmd`**。首次使用可先双击 `自检.cmd`。
5. 在界面中选择外观，点击「启动预览」，从主菜单进入**本地人机**模式。

发布包内置 Python 运行时，不需要额外安装 Python。

### 从源码运行

需要：

- Windows 10/11 x64
- Python 3.12（含 Tkinter）
- `numpy`、`Pillow`（见 `requirements.txt`）
- Steam 已登录，独立版 CS:GO 已安装

```bat
py -3.12 -m pip install -r requirements.txt
启动换肤.cmd
```

源目录没有 `runtime` 时，`启动换肤.cmd` 会自动使用系统 `pythonw`/`python`。`自检.cmd`、`恢复原版.cmd` 同样兼容。

> 如果命令行里的 `python` 指向 Microsoft Store 占位符、而真实 Python 排在 PATH 后面，请把真实 Python 移到前面或直接使用便携发布包。当前回退会跳过不可运行的 `python`/`python3` 并尝试 `py -3`，但不会枚举同一命令的其他 PATH 条目。

首次运行会用 `04-local-inventory/samples/final.vdf` 创建本地示例库存（4 件内置成品贴图饰品：AK-47 黄金藤蔓、M4A1-S 印花集、AWP 巨龙传说、爪子刀 传说）。示例库存可以随意修改；删除 `04-local-inventory/local` 后重新运行可重置。

`package.json` **不是 npm 配置文件**。它是启动器使用的完整性清单，记录源码/发布包内程序文件的 SHA-256。请用 `python tools/write_manifest.py` 重新生成，不要手改哈希，也不要把它改名或当成 Node 项目配置。只验证文件完整性、不需要游戏时，可以运行 `python start.py integrity`。

## 使用

完整界面说明见 [`08-player/先读我.md`](08-player/先读我.md)。

基本流程：

1. 打开「启动换肤」，选择枪、刀、手套和 T/CT/双方；
2. 点「启动预览」；程序备份并临时替换资源索引；
3. 进入本地人机对局，正常购买/拾取武器查看外观；
4. 退出游戏到桌面，等待启动状态窗口完成校验还原；
5. 异常中断、崩溃或断电时：先**完整退出游戏**，再运行 `恢复原版.cmd`（或 `08-player/restore.cmd`）。若恢复失败，打开 Steam → CS:GO → 属性 → 已安装文件 → **验证游戏文件完整性**。

注意：

- 默认 1400×1050 全屏；显示器不支持时自动改用 1280×720 窗口。
- 手套、USP-S、M4A1-S 开关每次打开默认关闭，按需勾选。
- 不要同时运行两份预览工具。预览准备、预览运行和恢复共用一把进程锁；第二份工具会提示占用，进程退出后锁会自动释放。
- 双阵营外观的保存在独立配置锁中完成；两个主窗口同时保存时，后保存者会收到“另一个窗口正在保存…”或“双阵营设置已变化”，不会静默覆盖已保存的设置。

## 安全与限制

### 本地使用边界

- 启动游戏时传入 `-insecure`、`-ip 127.0.0.1`、`-port 27065`、`+sv_lan 1`，只适合本地人机。
- **不要加入任何在线/社区服务器。** 把改过的文件带进联机可能被封禁或触发 VAC。`-insecure` 不是账号安全保证；修改游戏文件、使用本地资源替换存在账号风险，本工具不保证账号安全。
- 只在游戏客户端和本地目录中临时改动以下内容：`pak01_dir.vpk`、可选 `items_game.txt`、`cfg/gamemode_*_server.cfg`、临时 overlay 文件。退出后按记录校验恢复。
- 不修改 Steam 库存、不发起网络请求、不安装驱动、不读取账号凭据。

### 外观范围

- 530 款枪刀使用游戏内置成品贴图；但材质是简化的 `VertexLitGeneric` 预览，未复刻原生全部磨损、模板花纹、贴纸、反射和光影。
- 手套为近似预览。
- 只改第一人称外观；第三人称、击杀图标、名称、价格和 Steam 库存保持原样。
- 第一人称材质按模型共用，拾取/观战/换边时也可能看到；换阵营后请按实际游戏行为判断。

### 版本与系统

- 绑定独立版 CS:GO **AppID 4465480**、游戏构建 **22100934** 和本机文件哈希；游戏更新后需要重新适配，否则会拒绝启动。
- 只支持 Windows x64。仅安装 CS2 无法使用。
- 默认仅支持简体中文界面。
- 与 Valve、Steam、AlliedModders 等无关联；`CS:GO` 及相关名称/数据归 Valve 所有。

## 故障排查

| 现象 | 处理 |
| --- | --- |
| 提示游戏版本不匹配 / 文件校验失败 | 确认是独立版 CS:GO 4465480、构建匹配；完全退出游戏后重试 |
| 启动后一直停在等待 Steam | 在 Steam 停止启动；确认游戏已停止后在状态窗口取消等待并恢复 |
| 异常退出，游戏仍能启动但外观未恢复 | 完全退出游戏，运行 `恢复原版.cmd`。若仍失败，用 Steam 验证 CS:GO 游戏文件完整性 |
| 崩溃或断电 | 先完整退出游戏，再运行恢复；不要在游戏仍开着时恢复 |
| 提示另一份预览或恢复正在运行 | 关掉另一份工具后重试。残留的 `preview.lock` 不会在进程已退出后永久卡住 |
| 自检失败 | 看提示路径/权限；确认游戏目录可写、Steam 已登录；保留 `08-player/active-session.json` 与 `.backup` 文件 |
| 界面/功能异常 | 删除 `04-local-inventory/local` 会重置本地库存和设置；先备份需要的 JSON |
| 源码 clone 后完整性失败 | 确认使用 Git 并保留 `.gitattributes`；不要用会改写换行的方式重新保存 `.cmd` 或其他文本 |

## 卸载与重置

本工具不安装系统服务、驱动或 Steam 组件。卸载或重置时：

1. 完整退出 CS:GO 和本工具。
2. 运行 `恢复原版.cmd`，确认游戏能按原版启动。若恢复失败，用 Steam 验证游戏文件完整性。
3. 如需清空本地模拟库存和双阵营方案，先自行复制备份，再删除：
   - `04-local-inventory/local/`
   - `08-player/shared-looks.json`
   - `08-player/local-records/`
4. 删除整个程序文件夹即可移除工具本身。
5. **备份不会自动删除。** 本版本不提供静默清理。若以后增加保留策略，必须是显式、可选，并且先完成备份。

## 从源码打包发布包

需要已准备好的便携 `runtime` 目录（内含 `python.exe` 与 `pythonw.exe`），该目录不提交到 Git。

```bat
py -3.12 tools/write_manifest.py
py -3.12 tools/build_release.py --runtime "D:\path\to\runtime" --version 1.0.1
```

打包脚本只收录 Git 跟踪的源码文件（或明确白名单），并排除 `*.backup`、`*.log`、`*.stage`、`*.tmp`、本地状态和临时文件。不要把本机运行后留下的库存、会话或备份打进 ZIP。

## 仓库结构

```text
.
├─ 启动换肤.cmd / 恢复原版.cmd / 自检.cmd
├─ start.py                  # 启动器与完整性校验
├─ requirements.txt
├─ 08-player/                # 换肤预览主程序、资源映射、恢复逻辑
├─ 04-local-inventory/       # 本地库存数据与编辑器
├─ runtime/                  # 发布包内置 Python 运行时（不提交到 Git）
├─ package.json              # 完整性哈希清单（不是 npm 配置；由 tools/write_manifest.py 生成）
├─ docs/                     # 安装与测试教程
├─ README.md / LICENSE / THIRD_PARTY_NOTICES.md
└─ 使用说明.txt
```

`04-local-inventory` 既可以作为主程序的本地库存后端，也可以单独运行 `app.py` 管理本地数据；独立运行时同样只提供内置枪刀与手套目录。

## 数据与许可

- 本项目**原创代码**采用 [MIT License](LICENSE)。
- `catalog.json`、`paint.json`、`gloves.json` 等是由本机 CS:GO 物品定义/本地化数据整理出的映射数据（不含游戏纹理、模型、音频或可执行文件），不视为 MIT 许可覆盖的原创代码；`CS:GO` 及相关内容归 Valve 所有。
- 发布包内置 Python、numpy、Pillow、Tcl/Tk 及其运行库依赖（OpenSSL、zlib、libffi、expat、XZ、SQLite、bzip2 等）；对应许可文本集中在 `runtime/licenses/`，详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 本项目与 Valve、Steam、AlliedModders 无关联，也未获得其认可或赞助。

## 开发与致谢

- 开发过程中使用了 AI 编程助手（GPT、Grok、DeepSeek）进行实现、测试和文档辅助；最终代码与发布内容由维护者审阅和负责。
- 感谢 Valve 的 CS:GO 与其社区工具生态。
- 原生全量涂装渲染（`CustomWeapon`）尚未解决；相关实验未包含在本版本中。欢迎在真正可靠的方案成熟后提交改进。

## English summary

CSGO-Local-Skin is a Windows-only, offline, first-person cosmetic preview tool for stand-alone **CS:GO (AppID 4465480)**, not CS2. It exposes **530 gun/knife finishes that use complete in-game textures** and **72 approximated glove kits**, plus a local simulated inventory and safe backup/restore. It does not use SourceMod, does not modify Steam inventory, and must not be used on online servers. **Local bot matches only. Taking modified files online may get the account banned or trigger VAC. After a crash, restore before launching from Steam. Account safety is not guaranteed.** Generated/approximated gun and knife finishes and native paint-kit rendering are intentionally not included. Code is MIT-licensed; CS:GO data and Valve assets remain Valve's property. `package.json` is an integrity manifest, not an npm config. See [README.md](README.md) and [`08-player/先读我.md`](08-player/先读我.md).

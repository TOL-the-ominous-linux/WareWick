# WareWick

[![CI](https://github.com/TOL-the-ominous-linux/WareWick/actions/workflows/ci.yml/badge.svg)](https://github.com/TOL-the-ominous-linux/WareWick/actions/workflows/ci.yml)

**你的 Android。你的 Linux。你的游戏中心。**

WareWick 是一个在 Linux 上管理 Android Runtime（Android 运行时）的平台。你无需直接输入 Waydroid 命令：所有操作都通过 CLI 以及一个可替换的 Runtime Backend（运行时后端）层完成。

> **当前状态：Phase 1 → 8（全部完成）。**
> 版本 **0.8.0**。完整的核心系统、Android Runtime、Google Play 工作流、Gaming Hub GUI、Key Mapping 配置/编辑器、Game Profiles、性能、备份/恢复、插件、手柄检测、自我更新以及发布工具均已实现。实时输入注入（键盘/手柄）为**选择性启用**，并且刻意保持保守：需要通过 `ware keymap <app> --inject <button-id> --allow-sudo --focused` 开启，需要明确的焦点断言，并且只支持简单的 tap/keyevent 动作。WareWick 会如实报告限制，而不是呈现伪造的界面或伪造的结果。

官方仓库：<https://github.com/TOL-the-ominous-linux/WareWick>

---

## 1. 要求

- Linux（Ubuntu、Debian、Linux Mint、Fedora、Arch、Manjaro 或兼容发行版）。
- Python 3.9 或更高版本。
- x86_64 或 ARM64 CPU。
- 为 `~/.warewick` 和 Android Runtime 预留足够磁盘空间。
- 只有当你想运行真正的 Android 应用时才需要 Waydroid。WareWick 绝不会用 `sudo` 替你安装 Waydroid。
- X11 或 Wayland 桌面（由 `ware doctor` 识别；Phase 1/2 不需要输入注入）。

Phase 1/2 仅使用 Python 标准库。Phase 4 需要 `PySide6`（已在 `requirements.txt` 中声明；在 Arch/CachyOS 上安装 `pyside6` 软件包）。安装器仍会创建虚拟环境并从 `requirements.txt` 安装依赖。

---

## 2. 安装

```bash
git clone https://github.com/TOL-the-ominous-linux/WareWick.git WareWick
cd WareWick
./install.sh
```

安装器会：

- 拒绝以 root 身份运行。
- 在 `~/.local/share/warewick/.venv` 创建虚拟环境。
- 将源码复制到 `~/.local/share/warewick`。
- 创建符号链接 `~/.local/bin/ware`。
- 初始化 `~/.warewick`。
- 可以多次重复运行，不会产生重复安装。

如果 `~/.local/bin` 尚未加入 PATH：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

卸载：

```bash
./uninstall.sh                 # 保留 ~/.warewick
./uninstall.sh --purge-data    # 同时删除 ~/.warewick（必须输入 DELETE）
```

卸载器**不会**移除 Waydroid 或 Android 应用。

直接从源码运行（无需安装）：

```bash
python3 ware.py --version
python3 -m warewick --version   # 需设置 PYTHONPATH=src
```

---

## 3. `.warewick` 存储布局

```text
~/.warewick/
├── config/
│   ├── settings.json
│   ├── runtime.json
│   └── preferences.json
├── apps/<slug>/
│   ├── app.json
│   ├── icon.png
│   ├── manifest.json
│   ├── keymap/ config/ logs/ cache/ backups/ apk/
├── runtime/{metadata,profiles,logs}/
├── downloads/
├── cache/
├── database/warewick.db
├── logs/
├── backups/
└── temp/
```

可以通过 `WAREWICK_HOME=/another/path` 或 `settings.json` 中的 `storage.directory` 修改位置。

---

## 4. 基础 CLI

```bash
ware                       # 帮助
ware --version             # 版本
ware list                  # 已注册到程序库中的应用
ware status                # 真实的 Runtime 状态
ware start                 # 启动 Runtime
ware stop                  # 停止 Runtime
ware restart               # 重新启动
ware doctor                # 只读诊断
ware runtime               # 管理后端
ware logs                  # WareWick 日志
ware logs --errors         # 错误日志
ware logs --runtime        # Runtime 日志
ware clean                 # 清理由 WareWick 创建的旧缓存/临时文件
ware update                # 从当前源码检出覆盖已安装版本
```

每个错误都带有错误码（`WW001` … `WW999`）、描述、原因、建议和日志路径。退出码遵循 `docs/COMMANDS.md`（英文版：`docs/en/COMMANDS.md`）。

---

## 5. Android Runtime（Phase 2）

WareWick 使用 `RuntimeBackend` 层。GUI 和 CLI 从不直接调用 Waydroid 命令。

状态会被如实上报；除非 session/container 已得到确认，否则绝不显示 `RUNNING`：

```text
NOT_INSTALLED | NOT_INITIALIZED | STOPPED | STARTING | RUNNING | STOPPING | ERROR
```

有用的命令：

```bash
ware doctor
ware runtime backends
ware runtime install     # 仅给出指引；绝不暗中调用 sudo
ware runtime init        # 需要明确权限；通常为：sudo waydroid init
ware start
ware status
ware stop
```

如果 Waydroid 尚未安装，WareWick 会打印适合你发行版的命令（pacman/apt/dnf），而不会暗中安装。

---

## 5.1 Google Play（Phase 3）

```bash
ware install google.play
ware search "Free Fire"
ware install path "Free Fire"
```

- `install google.play` 会检查当前 image。如果活动 image 是 VANILLA，它会打印确切命令 `sudo waydroid init -f -s GAPPS`，先备份配置，并且只有当你添加 `--allow-sudo` 时才会执行。
- `search` 使用 `market://` 打开正确的 Google Play 搜索页面；WareWick **不抓取**页面，也不显示伪造结果。如果没有 `--allow-sudo`，Store 会被打开，你需要用 Store 自带的搜索框进行搜索。
- `install path/play` 会打开 Store，等待你真正完成安装，检测 Runtime 中的新 package，并将其注册到 `.warewick`。它会以真实状态写入 `downloads` 表，绝不写入伪造的百分比。
- Play Protect 由 Google 在登录后处理；WareWick 不会绕过身份验证。

---

## 5.2 Gaming Hub（Phase 4）

```bash
ware hub
ware settings
```

一个深色主题的 PySide6 GUI，包含：Home（Runtime 状态、最近使用的应用）、My Games、My Apps、Google Play、Downloads 和 Settings。Key Mapping/Performance 按钮处于禁用状态，并有提示说明对应 phase——没有假按钮。耗时操作在 QThread 中执行，以免 UI 冻结。

---

## 5.3 Key Mapping 与 Game Profiles（Phase 5 + 6）

```bash
ware keymap "Free Fire"                       # 在 Hub 中打开编辑器
ware keymap "Free Fire" --list
ware keymap "Free Fire" --apply-preset freefire
ware keymap "Free Fire" --export ~/keymap.json
ware keymap "Free Fire" --import ~/keymap.json --profile custom
```

- 配置保存在 `~/.warewick/apps/<slug>/keymap/*.json`。
- 坐标是相对于屏幕宽/高的 `0..1` 范围比例值，可适配任意分辨率。
- 编辑器支持拖拽按钮、修改 type/key/label、添加/删除按钮，以及 Save/Apply 预设。
- 示例预设位于源码之外：`game_profiles/freefire/default.json` 和 `game_profiles/lienquan/default.json`；添加新游戏无需修改代码。
- **实时输入注入为选择性启用**（见下方 5.3.1 节）。默认仍仅限配置/编辑器——除非你显式选择启用，否则不会向桌面或游戏发送任何事件，也不提供机器人/反作弊绕过功能。

### 5.3.1 实时输入注入（选择性启用）

实时键盘/手柄注入默认关闭。这是一项刻意设计、范围受限的功能，使用 Waydroid 官方的 `input` 命令：

```bash
ware keymap <app> --inject <button-id> --allow-sudo --focused
```

例如：

```bash
ware keymap "Free Fire" --inject jump --allow-sudo --focused
```

护栏与限制：

- 必须提供 `--allow-sudo`：没有它时，注入会因权限错误被拒绝。只会运行一条范围受限的特权命令，绝不会以 root 身份运行整个程序。
- `--focused` 用于断言游戏窗口确实拥有焦点；没有它时，注入会被拒绝。
- 只支持**简单的 tap/keyevent** 动作。诸如 `joystick`、`aim`、`camera`、`scroll` 和 `multi` 等控制类型会明确报出"未实现"错误，而不是假装可以工作；它们需要一个支持 `uinput` 的后端。
- 如需持续捕获键盘/鼠标/手柄输入，请使用 evdev listener（选择性启用）：

```bash
./scripts/setup_input.sh --yes       # 一次性：python-evdev + input 用户组 + uinput 规则
ware keymap <app> --listen --allow-sudo --focused --timeout 30
```

  主机的 `/dev/uinput` 在 Waydroid 容器内不可见，因此该 listener 会捕获主机的 evdev 事件，并通过 Waydroid 官方的 `input` 命令进行分发。它不会全局抓取（grab）输入设备，并且除非显式断言焦点，否则会忽略所有事件。运行 `setup_input.sh` 后请注销/重新登录，以使 `input` 用户组生效。

实际操作流程：

```bash
kosudo                                             # 为范围受限的命令提供临时 sudo 凭据
ware keymap "Free Fire" --apply-preset freefire    # 先注册一个配置
ware keymap "Free Fire" --listen --allow-sudo --focused --timeout 30
```

- **在游戏窗口拥有焦点时**运行最后一条命令。按 Ctrl-C 可提前停止。
- `--focused` 是一个断言（assertion），而非检测器：当其他窗口拥有焦点时不要传入它。
- 映射的按键会发送 `keyevent`；WASD 以较小的偏移量移动虚拟摇杆；鼠标按钮变为 tap 动作；手柄的绝对轴会移动摇杆位置。
- 此输出路径不支持模拟摇杆的瞄准/视角（analog aim/camera）以及真正的鼠标视角（mouse-look）；WareWick 会如实报告这些情况，而不是伪造支持。
- 不会触碰游戏内存，也没有机器人/反作弊绕过。

---

## 5.4 Android 与主机共用局域网

```bash
ware runtime network status
ware runtime network plan --interface wlan0 --mode auto
ware runtime network enable --allow-sudo --yes
ware runtime network disable --allow-sudo --yes
```

- 默认情况下 Waydroid 通过 `waydroid0` 使用 NAT `192.168.240.0/24`。
- shared-LAN 模式通过主机接口上的 `macvlan` 替换容器 NIC；如果 Wi-Fi 拒绝 `macvlan`，则回退到 `ipvlan l2`。
- Android 会获得与主机同一子网中的静态 IP（WareWick 挑选空闲 IP 并设置网关/DNS），然后在**真实 ping 通网关**后才报告成功。
- 为了让主机 ↔ Android 能够通信（ipvlan/macvlan 按设计与父接口隔离），WareWick 会在主机上额外创建 shim 接口 `ww-host0`，添加双向路由，并用 ping 验证两个方向。
- `waydroid shell` 不会返回子命令的退出码，因此 WareWick 直接读取 `ping` 输出，而不是信任伪造的退出码。
- 每次变更都会备份配置、保存状态，并在连通性失败时自动回滚（包括 shim/路由）。
- 在开发机器上 `macvlan` 被 Wi-Fi 阻止；`ipvlan l2` 工作正常并被自动选用。
- 绝不会隐式运行 sudo：必须提供 `--allow-sudo`。

---

## 6. 安装 APK

```bash
ware install apk ~/Downloads/game.apk
ware install apk ~/Downloads/game.apk --keep-apk
ware install apk ~/Downloads/game.apk --icon ~/Pictures/game.png --yes
```

流程：

1. 验证文件、ZIP/APK 结构、`AndroidManifest.xml`、签名、ABI 和 SHA-256。
2. 如果有 `aapt`/`apksigner`，则使用它获取 package name/version 并验证签名。如果缺失，WareWick 会**明确说明**，而不是猜测。
3. 请求确认。
4. 通过 Runtime 的 Android Package Manager 安装。
5. 创建 `~/.warewick/apps/<slug>/` 并写入 `app.json` 和 `manifest.json`。
6. 将该应用注册到 SQLite。

你的原始 APK **绝不会被删除**；`--keep-apk` 只是在程序库中创建一个副本。

---

## 7. 运行与卸载应用

```bash
ware run "Demo Game"
ware list
ware uninstall "Demo Game"
ware unistall "Demo Game"       # 兼容性别名
```

如果 Waydroid 无法通过用户级命令删除 package，WareWick 会报出 `WW015` 并附上具体命令。只有当你显式添加 `--allow-sudo` 时，WareWick 才会执行恰好一条特权命令：`sudo waydroid shell pm uninstall <package>`。Sudo 绝不会作用于整个程序。

`ware uninstall` 会显示计划：将移除哪个 package、将删除哪个 WareWick 目录、将保留哪些数据。需要确认。WareWick 只删除 `~/.warewick/apps/<slug>` 内的内容；绝不删除任意目录或符号链接。

### 7.1 完整移除

```bash
ware unistall -all --dry-run                       # 仅显示计划
kosudo                                             # 临时 sudo 凭据
ware unistall -all --allow-sudo --yes              # 移除除 Waydroid 之外的所有内容
ware unistall -all -waydroid --allow-sudo --yes    # 同时移除 Waydroid + binder 模块
```

此命令会移除所有受管理的 Android 应用、`~/.warewick`、已安装的程序文件以及 `~/.local/bin/ware`。Waydroid 默认**保留**；`-waydroid` 还会针对 `waydroid`/`binder_linux-dkms-git` 运行范围受限的 `pacman -Rns`，并删除 Waydroid 的系统/用户数据。该命令拒绝从源码检出中运行（请在其中使用 `./uninstall.sh`），并在删除前验证每个路径。WareWick 的 udev 规则会被移除，但 Linux 用户组资格（`input`）仍然存在，直到你注销/重新登录或由管理员移除。

---

## 8. Phase 状态

| Phase | 内容 | 状态 |
|---|---|---|
| 1 | 项目结构、安装器、CLI、数据库、配置、日志、`.warewick` | ✅ 完成 |
| 2 | Runtime 检测、Waydroid 后端、start/stop/status、APK 安装/启动/卸载 | ✅ 完成（已在真实 Runtime 上验证） |
| 3 | Google Play、GAPPS 切换、Store 搜索/安装（不抓取） | ✅ 完成（CLI；使用 Play 需要 GAPPS image） |
| 4 | Gaming Hub GUI（Home/My Games/My Apps/Google Play/Downloads/Settings） | ✅ 完成（已做离屏 smoke 测试） |
| 5 | Key Mapping 配置 + 编辑器 + overlay | ✅ 完成；实时注入通过 `--inject ... --allow-sudo --focused` 选择性启用（仅限简单 tap/keyevent） |
| 6 | Free Fire / Liên Quân 配置 | ✅ 完成（JSON 数据库、应用预设） |
| 7 | 性能、备份/恢复、插件、手柄、更新 | ✅ 完成（手柄仅检测；注入需要独立后端） |
| 8 | 安全审计、文档、安装器校验、发布包、GPG 签名 | ✅ 完成（`scripts/validate_release.sh`、`scripts/package_release.sh`） |

### 自我更新已安装版本

在源码目录中运行：

```bash
cd ~/Dự\ án/pear
ware update          # 或：ware update --source ~/Dự\ án/pear
```

`ware update` 会：

- 比较每个文件的哈希，只覆盖有差异的文件；
- 将旧的程序文件备份到 `~/.warewick/backups/warewick-update-<timestamp>.tar.gz`；
- 写入对应的 SHA-256 manifest；
- 覆盖后运行 compile 检查；
- **不触碰** `~/.warewick/config`、数据库、应用库或日志；
- 不影响已在运行的进程——重启 CLI/GUI 后使用新代码。

使用 `--yes` 跳过确认，使用 `--no-backup` 表示你确定不需要备份。

---

## 9. 测试

开发环境中没有 pytest；使用 `unittest`（标准库）：

```bash
python3 -m unittest discover -s tests -t . -v
```

测试使用 mock 后端：不需要真实 Waydroid。覆盖范围包括数据库/迁移、配置、路径安全、APK inspector、Waydroid 状态解析、安装 → 启动 → 卸载、CLI 退出码、日志脱敏、shell 语法，以及离屏 GUI smoke 测试（缺少 PySide6 时跳过）。

> 真实 Runtime 已验证：`ware doctor`、`ware start`、`ware status`、`ware install apk`、`ware run`、`ware uninstall`。Google Play 只有切换到 GAPPS image 后才能使用；测试环境仍使用 VANILLA。

---

## 10. 安全

- 不要以 root 身份运行 WareWick；绝不要使用 `sudo pip`。
- 子进程始终使用参数列表——不使用 `shell=True`。
- 不保存密码/token；日志经过脱敏处理。
- 不抓取 Google Play，不使用未授权 API，不分发受版权保护的 APK。
- 不干预游戏内存，不做机器人/反作弊绕过。
- 仅在 WareWick 管理的目录内删除数据，且必须确认。

发布产物使用 WareWick 发布密钥签名。其指纹为：

```text
73E610FACCA417B8EFB98FB86EC0CEB330D3D6B1
WareWick Release <warewick-release@users.noreply.github.com>
```

另见 `docs/ARCHITECTURE.md` 和 `docs/TROUBLESHOOTING.md`（英文版：`docs/en/ARCHITECTURE.md` 和 `docs/en/TROUBLESHOOTING.md`）。

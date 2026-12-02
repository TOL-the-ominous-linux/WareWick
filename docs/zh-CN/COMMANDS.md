# 命令（Phase 1 + 2 + 3 + 4）

| 命令 | 含义 | 已实现 |
|---|---|---|
| `ware` | 打印帮助 | ✅ |
| `ware --version` | 打印版本 | ✅ |
| `ware list` | 列出程序库中的应用以及 Runtime 是否存在 | ✅ |
| `ware status` | 真实的 Runtime 状态 | ✅ |
| `ware start` / `stop` / `restart` | 生命周期管理 | ✅ |
| `ware start -r` / `ware start -root` | 启动 Runtime 后，通过主机上的 `sudo waydroid shell` 打开 Android-root shell；显式选择启用（explicit opt-in）；不存储任何密码 | ✅ |
| `ware runtime start -r` / `ware runtime start -root` | 与上面相同：启动 Runtime 后，通过主机上的 `sudo waydroid shell` 打开 Android-root shell；显式选择启用；不存储任何密码 | ✅ |
| `ware -r` / `ware -root` | `ware start -r` 的便捷别名；启动 Runtime 后，通过主机上的 `sudo waydroid shell` 打开 Android-root shell；显式选择启用；不存储任何密码 | ✅ |
| `ware doctor` | 只读诊断 | ✅ |
| `ware performance` | 实时 CPU/RAM/GPU/存储指标（不伪造 FPS） | ✅ |
| `ware gamepad` | 检测主机手柄（不做注入） | ✅ |
| `ware plugin {list,enable,disable,info}` | 基于 manifest 的插件管理 | ✅ |
| `ware logs [--errors\|--runtime] [--lines N]` | 查看日志尾部 | ✅ |
| `ware clean [--days N] [--yes]` | 删除旧的缓存/临时文件 | ✅ |
| `ware runtime {status,install,init,start,stop,restart,backends,doctor}` | 后端管理 | ✅ |
| `ware install apk <path> [--keep-apk] [--icon] [--yes]` | 安装本地 APK | ✅ |
| `ware run <app>` | 启动已注册的应用 | ✅ |
| `ware uninstall <app> [--keep-data] [--keep-backups] [--keep-keymap] [--allow-sudo] [--yes]` | 安全卸载 | ✅ |
| `ware unistall <app>` | uninstall 的别名 | ✅ |
| `ware unistall -all [--dry-run] [--allow-sudo] [--yes] [-waydroid]` | 移除所有应用、WareWick 文件和 CLI；除非使用 `-waydroid`，否则保留 Waydroid | ✅ |
| `ware search <app> [--allow-sudo]` | 打开 Google Play 搜索（不抓取） | ✅ |
| `ware install google.play [--yes] [--allow-sudo]` | 引导式切换 GAPPS image | ✅ |
| `ware install path <app>` / `ware install play <app>` | 打开 Store、检测真实安装、注册 | ✅ |
| `ware hub` | Gaming Hub GUI | ✅ |
| `ware settings` | 设置 GUI | ✅ |
| `ware keymap <app> [--list] [--apply-preset SLUG] [--export F] [--import F]` | Key Mapping 编辑器/配置 | ✅ |
| `ware keymap <app> --inject <button-id> --allow-sudo --focused` | 选择性实时注入（仅限简单 tap/keyevent；需要焦点断言和 `--allow-sudo`） | ✅ |
| `ware keymap <app> --listen --allow-sudo --focused [--timeout N]` | 通过 `scripts/setup_input.sh` 进行选择性 evdev 捕获（不全局抓取设备） | ✅ |
| `ware connect [-r\|-root] [--adb\|--shell] [--no-start] [command...]` | 通过 ADB 连接主机与 Waydroid/Android VM，不需要物理 USB；在 Android 信任提示中点击允许；运行可选的一次性命令；`-r`/`-root` 请求 Android-root shell；`--adb` 默认且需要 `android-tools`；`--shell` 强制 `sudo waydroid shell`；`--no-start` 不自动启动 | ✅ |
| `ware android-root status` | 显示 Waydroid overlay 中是否安装了 setuid `su` | ✅ |
| `ware android-root enable --allow-sudo [--yes]` | 选择性启用（opt-in）Android root 供应用使用：setuid `su` 放入 Waydroid overlay；打印强烈警告；移除 `lxc.no_new_privs`、安装 `su` 并重启容器 | ✅ |
| `ware android-root disable --allow-sudo [--yes]` | 移除 `su`（关闭 Android root）并重启容器 | ✅ |
| `ware runtime network {status,plan,enable,disable}` | 通过 macvlan→ipvlan 实现共享 LAN、静态 IP、ping 验证 | ✅（需要 `--allow-sudo`） |
| `ware update [--source PATH] [--yes] [--no-backup]` | 从源码检出覆盖已安装文件 | ✅ |
| `ware backup` / `ware restore` | 高级功能 | ❌ Phase 7（`WW021`） |

> 实时键盘/手柄注入为选择性启用且保持保守：使用 Waydroid 官方的 `input` 命令，需要同时提供 `--allow-sudo` 和 `--focused`，并且只支持简单的 tap/keyevent 动作。不支持的类型会以 `WW021` 明确报错，而不是伪造成功。

## 退出码

| 码 | 含义 |
|---|---|
| 0 | 成功 |
| 1 | 内部错误 |
| 2 | 无效输入 / argparse 用法错误 |
| 3 | 程序库中找不到应用 |
| 4 | 应用未安装在 Runtime 中 |
| 5 | Runtime 问题 |
| 6 | 权限被拒绝 |
| 7 | 需要确认 / 拒绝清理 |
| 8 | 数据库错误 |
| 9 | 应用已注册 |
| 10 | APK/package 问题 |
| 20 | 当前 phase 未实现该功能 |

## 错误格式

```text
[WareWick] ERROR [WW010] Application not found in WareWick library.
  Detail: No managed application matches 'foo'.
  Possible cause: The name/slug/package was never registered, or was uninstalled.
  Suggested solution: Run 'ware list' ...
  Log: ~/.warewick/logs/errors.log
```

没有任何命令会返回光秃秃的 "Unknown Error"。

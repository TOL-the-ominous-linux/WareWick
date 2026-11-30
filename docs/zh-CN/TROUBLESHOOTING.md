# 故障排查

从以下命令开始：

```bash
ware doctor
ware logs --errors
```

## `WW001 Android Runtime 未安装`

`waydroid` 不在 PATH 中。请使用你的包管理器安装：

- Arch/CachyOS/Manjaro：`pacman -S waydroid`
- Ubuntu/Debian/Mint：`apt install waydroid`
- Fedora：`dnf install waydroid`

然后重新运行 `ware doctor`。WareWick 不会暗中执行带特权的包安装。

## `WW002 Runtime 未初始化`

请自行运行 `sudo waydroid init`，然后执行 `ware status`。`ware runtime init` 只有在已具备足够权限运行时才会继续；它不会替你调用 `sudo`。

## `WW003 Runtime 未能进入 RUNNING`

检查：

```bash
ware status
ware logs --runtime
journalctl -u waydroid-container -n 100 --no-pager
```

container 可能需要内核模块（`binder`、`ashmem`）或受支持的图形栈。Waydroid 是宿主内核特性，而非用户空间模拟器。

## `WW008 APK 无效`

该文件不是 ZIP APK，或缺少 `AndroidManifest.xml`。请重新下载。要获得完整的安装前元数据，请安装 `aapt`；要验证签名，请安装 `apksigner`。

## `WW010 找不到应用`

运行 `ware list`。名称会与已注册的名称、slug 或 package name 匹配。只有通过以上 WareWick 安装的应用才会被注册。

## `WW011 应用未安装`

数据库记录存在，但 Runtime 未报告该 package。请用 `ware install apk <path>` 重新安装。

## `WW015 权限被拒绝`

WareWick 有意避免使用 root。请执行错误消息中所示的那一步具体特权操作，然后重试 WareWick 命令。

## `WW020 清理被拒绝`

目标位于 `~/.warewick/apps/<slug>` 之外，或者是一个符号链接。这是安全护栏；请勿手动绕过它。

## `WW005 Google Play 未安装`

当前 image 是 vanilla。运行 `ware install google.play`；它会打印确切的特权命令，并且只有在 `--allow-sudo` 下才会执行。Play Protect 认证由 Google 在登录后显示。WareWick 绝不绕过它。

## Android 没有 IP / Google Play 提示“无网络”

在此主机上，UFW 一直在 `waydroid0` 上阻止 Waydroid 的 DHCP/DNS 流量。检查：

```bash
waydroid status
sudo waydroid shell ifconfig eth0
cat /var/lib/misc/dnsmasq.waydroid0.leases
```

如果 `eth0` 没有 IPv4 且 lease 文件为空，请允许 Waydroid 通过 UFW：

```bash
sudo ufw allow in on waydroid0 to any port 67 proto udp
sudo ufw allow in on waydroid0 to any port 53
sudo ufw route allow in on waydroid0
sudo ufw route allow out on waydroid0
sudo waydroid container restart
```

然后在 Android 内确认 `ping google.com`。WareWick 不会禁用 UFW；它只记录具有特定范围的规则。如果你需要 LAN IP 而不是 NAT，请使用 `ware runtime network enable`，但请注意此 image 中的 Android 13 无法从当前基于 shell 的静态 IP 路径获取 DNS —— 建议为 Google 登录使用 NAT。

## 共享 LAN 失败并报 `WW016`

Macvlan 通常在 Wi-Fi 上失败，因为 AP 拒绝第二个 MAC 地址。WareWick 会自动回退到 `ipvlan l2`。如果两者都失败，它会恢复已保存的 NAT 配置并报告确切原因。可用以下命令验证：

```bash
ware runtime network status
sudo waydroid shell -- ip route
sudo waydroid shell -- ping -c 1 192.168.1.1
```

始终向 `waydroid shell` 传递 `--`，以免 `-c` 之类的选项被 Waydroid 自身解析。

## `WW021 功能未实现`

该命令属于 Phase 3–7。参见 `README.md` → Phase 状态。WareWick 会如实报告，而不是显示伪造的 UI 或伪造的结果。

## 日志与轮转

日志位于 `~/.warewick/logs/`，达到 1 MB 时轮转并保留 3 个备份，且会对 token/密码类值进行脱敏。敏感凭据绝不应放入 WareWick 配置或示例中使用的 APK 路径。

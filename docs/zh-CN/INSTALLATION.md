# 安装

## 从源码安装

```bash
cd WareWick
./install.sh
```

安装器是用户级的、幂等的：

| 项目 | 位置 |
|---|---|
| 程序文件 | `~/.local/share/warewick` |
| 虚拟环境 | `~/.local/share/warewick/.venv` |
| CLI 符号链接 | `~/.local/bin/ware` |
| 数据程序库 | `~/.warewick` |

可通过 `WAREWICK_INSTALL_DIR`、`WAREWICK_BIN_DIR` 或 `WAREWICK_HOME` 覆盖上述位置。

安装器拒绝以 root 身份运行。它从不执行 `sudo pip install`。如果缺少 Waydroid，它会针对检测到的发行版打印正确的包管理器命令；不会替你安装。

## 直接从源码运行

```bash
python3 ware.py --version
PYTHONPATH=src python3 -m warewick --version
```

## 卸载

```bash
./uninstall.sh                 # 保留 ~/.warewick
./uninstall.sh --purge-data    # 输入 DELETE 后删除 ~/.warewick
```

该脚本绝不会移除 Waydroid 或 Android 应用。

## 首次设置

```bash
ware doctor
ware runtime backends
ware runtime init     # 仅在已安装 Waydroid 之后；可能需要 sudo waydroid init
ware start
ware status
```

当 `ware doctor` 报告缺少依赖时，请参阅 `TROUBLESHOOTING.md`。

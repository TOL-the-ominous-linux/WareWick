# 发布检查清单（Phase 8）

## 校验

```bash
./scripts/validate_release.sh
```

它会运行：

- 对源码、脚本、测试执行 `compileall`
- 完整的 `unittest` 测试套件
- 对安装/卸载脚本执行 `bash -n`
- 静态安全审计（`scripts/security_audit.py`）
- 在临时 HOME 中进行 安装器 → CLI → GUI（离屏）→ 卸载器 的 smoke 测试

不使用 root/sudo，也不会触及任何真实用户数据。

## 安全审计规则

审计会在以下情况失败：

- `shell=True`
- `eval()`、`exec()`、`os.system()`
- 安装器/卸载器中出现 `sudo pip`
- 无法解析的源码文件

## 打包

```bash
./scripts/package_release.sh
```

输出：

```text
dist/WareWick-<version>.tar.gz
dist/SHA256SUMS
```

tarball 会排除缓存、`.warewick`、凭据和构建产物。

## 发布前的手动检查

1. 阅读 `git diff` / 完整文件列表（如果使用 Git 仓库）。
2. 确认文档/示例中没有 secret、token 或个人路径。
3. 确认安装/卸载只触及文档所记录的位置。
4. 确认 `README.md` 中的 Phase 状态表与现实一致。
5. 在一个干净的 Linux 用户账户上：安装、运行 `ware doctor`、`ware start`、安装 APK、启动、卸载，然后移除。

## 签名

`SHA256SUMS` 由打包脚本生成，并在 `~/.warewick/secrets/gnupg` 存在时使用 WareWick 发布密钥签名。公钥已提交在 `docs/warewick-release.asc`。

指纹：

```text
73E610FACCA417B8EFB98FB86EC0CEB330D3D6B1
WareWick Release <warewick-release@users.noreply.github.com>
```

验证下载到的发布包：

```bash
gpg --import docs/warewick-release.asc
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum -c SHA256SUMS
```

私钥保存在仓库之外，权限为 `600`，并受口令短语保护。若需非交互签名，请将口令短语写入 `/tmp/opencode/gpg.pass`（在 fish 中运行 `gopass`），然后执行 `WAREWICK_GPG_PASSPHRASE_FILE=/tmp/opencode/gpg.pass ./scripts/package_release.sh`。用完后删除该口令文件。

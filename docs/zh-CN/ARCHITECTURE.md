# 架构

## 原则

WareWick 从不实现 Android 模拟器。它封装了一个可替换的 Android Runtime 后端。Phase 2 提供 `WaydroidBackend`；CLI 和应用服务只依赖 `RuntimeBackend`。

```text
CLI -> Application services -> RuntimeManager -> RuntimeBackend -> Waydroid CLI
                 |                 |
           SQLite + JSON      RuntimeStatus / InstalledApp
```

## 源码地图

```text
src/warewick/
├── cli.py, main.py, bootstrap.py
├── core/        paths, config, database, logger, errors, application_manager
├── runtime/     base, runtime_detector, runtime_manager, waydroid_backend
├── apps/        apk_inspector, install/launch/uninstall/search/play_install, metadata
├── stores/      base + 官方 Google Play UI 集成
├── keymapping/  profiles, mapping_manager, overlay, editor, input_manager
├── gaming/      game_profiles 仓库（数据位于 game_profiles/*.json）
├── gui/         main_window, home, games, apps, play, keymap, downloads, settings, workers
├── storage/     library, cleanup
├── security/    validator
└── utils/       process, system_info, helpers
```

## Runtime 状态契约

`RuntimeStatus.state` 是以下值之一：

`NOT_INSTALLED`、`NOT_INITIALIZED`、`STOPPED`、`STARTING`、`RUNNING`、`STOPPING`、`ERROR`。

`RUNNING` 要求已确认的 session 加上正在运行或冻结的 container。Waydroid 1.6 的状态输出会与 `waydroid-container` 的 systemd 状态一起解析。缺少证据时返回 `ERROR`，绝不返回虚假成功。`ware uninstall` 先尝试用户级删除，并且只有明确的 `--allow-sudo` 才允许执行那一条特权回退命令。

## 数据库

迁移是单向向前的，并在 `core/database.py` 中进行版本管理。

表：`applications`、`keymaps`、`downloads`、`runtime`、`settings`、`schema_meta`。已启用外键；使用 WAL 日志模式；所有取值都使用参数化。

## 安全边界

- `security.validator.ensure_contained()` 阻止路径穿越以及指向受管根目录之外的符号链接目标。
- `utils.process.run_command()` 只接受参数列表，不使用 `shell=True`。
- `storage.library.remove_app_dir()` 只删除 `~/.warewick/apps/<validated-slug>`。
- 日志经过脱敏过滤器；不保存凭据。
- 破坏性命令始终需要确认/显示计划。

## 扩展

实现 `RuntimeBackend` 并在 `RuntimeManager` 中注册即可添加新后端。无需修改 CLI、数据库或 GUI。Google Play、GUI、key mapping 和 game profiles 是独立的未来模块，目前只暴露诚实的"未实现"错误。

# Kiến trúc

## Nguyên tắc

WareWick không bao giờ tự triển khai một emulator Android. Phần mềm bao bọc (wrap) một backend Android Runtime có thể thay thế được. Phase 2 cung cấp `WaydroidBackend`; CLI và các service của ứng dụng chỉ phụ thuộc vào `RuntimeBackend`.

```text
CLI -> Application services -> RuntimeManager -> RuntimeBackend -> Waydroid CLI
                |                 |
          SQLite + JSON      RuntimeStatus / InstalledApp
```

## Bản đồ source

```text
src/warewick/
├── cli.py, main.py, bootstrap.py
├── core/        paths, config, database, logger, errors, application_manager
├── runtime/     base, runtime_detector, runtime_manager, waydroid_backend
├── apps/        apk_inspector, install/launch/uninstall/search/play_install, metadata
├── stores/      base + official Google Play UI integration
├── keymapping/  profiles, mapping_manager, overlay, editor, input_manager
├── gaming/      game_profiles repository (data lives in game_profiles/*.json)
├── gui/         main_window, home, games, apps, play, keymap, downloads, settings, workers
├── storage/     library, cleanup
├── security/    validator
└── utils/       process, system_info, helpers
```

## Contract trạng thái Runtime

`RuntimeStatus.state` là một trong các giá trị:

`NOT_INSTALLED`, `NOT_INITIALIZED`, `STOPPED`, `STARTING`, `RUNNING`, `STOPPING`, `ERROR`.

`RUNNING` yêu cầu một session đã được xác nhận cùng với container đang chạy hoặc bị đóng băng (frozen). Kết quả trạng thái của Waydroid 1.6 được phân tích cùng với trạng thái systemd của `waydroid-container`. Thiếu bằng chứng sẽ trả về `ERROR`, tuyệt đối không báo thành công giả. `ware uninstall` ưu tiên gỡ bỏ ở mức người dùng (user-level) và yêu cầu `--allow-sudo` rõ ràng cho lệnh dự phòng duy nhất cần quyền.

## Cơ sở dữ liệu

Migration chỉ đi về phía trước (forward-only) và được đánh phiên bản trong `core/database.py`.

Các bảng: `applications`, `keymaps`, `downloads`, `runtime`, `settings`, `schema_meta`. Foreign key được bật; dùng chế độ WAL journaling; mọi giá trị đều được tham số hóa (parameterized).

## Ranh giới an toàn

- `security.validator.ensure_contained()` chặn path traversal và các symlink trỏ ra ngoài thư mục gốc được quản lý.
- `utils.process.run_command()` chỉ nhận danh sách đối số, không dùng `shell=True`.
- `storage.library.remove_app_dir()` chỉ xóa `~/.warewick/apps/<validated-slug>`.
- Log đi qua bộ lọc redaction; không lưu trữ credential.
- Các lệnh phá hủy luôn yêu cầu hiển thị plan/xác nhận.

## Mở rộng

Thêm backend mới bằng cách implement `RuntimeBackend` và đăng ký trong `RuntimeManager`. Không cần thay đổi CLI, database hay GUI. Google Play, GUI, key mapping và game profiles là các module tương lai riêng biệt và hiện chỉ trả về lỗi "chưa triển khai" (not implemented) một cách trung thực.

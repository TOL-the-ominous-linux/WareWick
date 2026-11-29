# WareWick

**Your Android. Your Linux. Your Gaming Hub.**

WareWick là nền tảng quản lý Android Runtime trên Linux. Người dùng không cần gõ trực tiếp lệnh Waydroid: mọi thao tác được đi qua CLI và lớp Runtime Backend có thể thay thế được trong tương lai.

> **Trạng thái hiện tại: Phase 1 → 8.**
> Đầy đủ core system, Android Runtime, Google Play workflow, Gaming Hub GUI, Key Mapping profiles/editor, Game Profiles, Performance, Backup/Restore, Plugin, Gamepad detection, self-update và release tooling. Live input injection (keyboard/gamepad) vẫn tắt có chủ đích vì chưa có backend được chọn rõ ràng; WareWick báo rõ thay vì tạo giao diện/kết quả giả.

---

## 1. Yêu cầu

- Linux (Ubuntu, Debian, Linux Mint, Fedora, Arch, Manjaro hoặc tương thích).
- Python 3.9 trở lên.
- CPU x86_64 hoặc ARM64.
- Đủ dung lượng cho `~/.warewick` và cho Android Runtime.
- Waydroid chỉ cần thiết nếu bạn muốn chạy ứng dụng Android thật. WareWick không tự cài Waydroid bằng sudo.
- Desktop X11 hoặc Wayland (được nhận diện bởi `ware doctor`; Phase 1/2 không cần input injection).

Phase 1/2 chỉ dùng stdlib. Phase 4 cần `PySide6` (`requirements.txt` có khai báo; trên Arch/CachyOS cài gói `pyside6`). Installer vẫn tạo venv và cài dependencies từ `requirements.txt`.

---

## 2. Cài đặt

```bash
git clone <repository-url> WareWick
cd WareWick
./install.sh
```

Installer:

- Từ chối chạy bằng root.
- Tạo venv tại `~/.local/share/warewick/.venv`.
- Copy source vào `~/.local/share/warewick`.
- Tạo symlink `~/.local/bin/ware`.
- Khởi tạo `~/.warewick`.
- Có thể chạy lại nhiều lần mà không tạo bản cài trùng.

Nếu `~/.local/bin` chưa có trong PATH:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Gỡ cài đặt:

```bash
./uninstall.sh                 # giữ ~/.warewick
./uninstall.sh --purge-data    # xóa cả ~/.warewick (cần gõ DELETE)
```

Uninstaller **không** gỡ Waydroid hay app Android.

Chạy trực tiếp từ source (không cần cài):

```bash
python3 ware.py --version
python3 -m warewick --version   # với PYTHONPATH=src
```

---

## 3. Cấu trúc lưu trữ `.warewick`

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

Có thể đổi vị trí bằng `WAREWICK_HOME=/đường/dẫn/khác` hoặc `storage.directory` trong `settings.json`.

---

## 4. CLI cơ bản

```bash
ware                       # help
ware --version             # phiên bản
ware list                  # app đã đăng ký trong thư viện
ware status                # trạng thái Runtime thật
ware start                 # khởi động Runtime
ware stop                  # dừng Runtime
ware restart               # khởi động lại
ware doctor                # chẩn đoán read-only
ware runtime               # quản lý backend
ware logs                  # log WareWick
ware logs --errors         # log lỗi
ware logs --runtime        # log Runtime
ware clean                 # dọn cache/temp cũ do WareWick tạo
ware update                # ghi đè bản cài từ source checkout hiện tại
```

Mọi lỗi đều có mã (`WW001` … `WW999`), mô tả, nguyên nhân, gợi ý và đường dẫn log. exit code tuân theo `docs/COMMANDS.md`.

---

## 5. Android Runtime (Phase 2)

WareWick dùng lớp `RuntimeBackend`. GUI/CLI không gọi lệnh Waydroid trực tiếp.

Trạng thái được báo chính xác, không hiển thị `RUNNING` khi session/container chưa được xác nhận:

```text
NOT_INSTALLED | NOT_INITIALIZED | STOPPED | STARTING | RUNNING | STOPPING | ERROR
```

Lệnh hữu ích:

```bash
ware doctor
ware runtime backends
ware runtime install     # chỉ hướng dẫn; không sudo âm thầm
ware runtime init        # yêu cầu quyền rõ ràng; thường chạy: sudo waydroid init
ware start
ware status
ware stop
```

Nếu Waydroid chưa cài, WareWick sẽ in lệnh phù hợp với distro (pacman/apt/dnf) thay vì tự ý cài.

---

## 5.1 Google Play (Phase 3)

```bash
ware install google.play
ware search "Free Fire"
ware install path "Free Fire"
```

- `install google.play` kiểm tra image hiện tại. Nếu đang dùng VANILLA, lệnh đưa ra đúng lệnh `sudo waydroid init -f -s GAPPS`, sao lưu config trước và chỉ tự chạy khi bạn thêm `--allow-sudo`.
- `search` mở đúng trang tìm kiếm trong Google Play bằng `market://`; WareWick **không scrape** và không hiển thị kết quả giả. Nếu không cấp `--allow-sudo`, Store được mở và bạn tìm kiếm bằng ô tìm kiếm của Store.
- `install path/play` mở Store, chờ bạn cài thật, phát hiện package mới trong Runtime rồi đăng ký vào `.warewick`. Ghi nhận vào bảng `downloads` với trạng thái thật, không giả phần trăm.
- Play Protect do Google xử lý sau khi đăng nhập; WareWick không bỏ qua xác thực.

## 5.2 Gaming Hub (Phase 4)

```bash
ware hub
ware settings
```

Giao diện PySide6 dark theme gồm: Home (trạng thái Runtime, app gần đây), My Games, My Apps, Google Play, Downloads, Settings. Các nút Key Mapping/Performance bị vô hiệu hóa có tooltip báo phase tương ứng — không có nút giả. Các thao tác nặng chạy trong QThread để không treo UI.

## 5.3 Key Mapping & Game Profiles (Phase 5 + 6)

```bash
ware keymap "Free Fire"                       # mở editor trong Hub
ware keymap "Free Fire" --list
ware keymap "Free Fire" --apply-preset freefire
ware keymap "Free Fire" --export ~/keymap.json
ware keymap "Free Fire" --import ~/keymap.json --profile custom
```

- Profile lưu trong `~/.warewick/apps/<slug>/keymap/*.json`.
- Tọa độ là tỷ lệ `0..1` theo chiều rộng/cao màn hình, tự thích nghi mọi độ phân giải.
- Editor kéo thả được nút, đổi type/key/label, thêm/xóa, Save/Apply preset.
- Preset mẫu nằm ngoài source code tại `game_profiles/freefire/default.json` và `game_profiles/lienquan/default.json`; thêm game mới không cần sửa code.
- **Live input injection chưa bật**: Phase 5 chỉ làm profile/editor. Không gửi sự kiện vào desktop hay game khi chưa có backend được chọn rõ ràng; không bot/anti-cheat bypass.

## 5.4 Android dùng chung mạng LAN với host

```bash
ware runtime network status
ware runtime network plan --interface wlan0 --mode auto
ware runtime network enable --allow-sudo --yes
ware runtime network disable --allow-sudo --yes
```

- Mặc định Waydroid dùng NAT `192.168.240.0/24` qua `waydroid0`.
- Chế độ shared-LAN thay NIC của container bằng `macvlan` trên interface host, fallback `ipvlan l2` nếu Wi-Fi từ chối macvlan.
- Android nhận IP tĩnh cùng subnet với host (WareWick chọn IP trống, đặt gateway/DNS) rồi **ping gateway thật** mới tính là thành công.
- Để host ↔ Android nói chuyện được (ipvlan/macvlan vốn cô lập với interface cha), WareWick tạo thêm interface shim `ww-host0` trên host, thêm route hai chiều và ping kiểm tra cả hai hướng.
- `waydroid shell` không trả exit code của lệnh con, nên WareWick đọc trực tiếp kết quả `ping` để xác minh — không tin exit code giả.
- Mọi thay đổi đều backup config, lưu state và tự rollback (kể cả shim/route) nếu không thông.
- Trên máy này `macvlan` bị Wi-Fi chặn; `ipvlan l2` đã hoạt động và được chọn tự động.
- Không tự chạy sudo: phải có `--allow-sudo`.

## 6. Cài APK

```bash
ware install apk ~/Downloads/game.apk
ware install apk ~/Downloads/game.apk --keep-apk
ware install apk ~/Downloads/game.apk --icon ~/Pictures/game.png --yes
```

Quy trình:

1. Kiểm tra file, ZIP/APK, `AndroidManifest.xml`, chữ ký, ABI, SHA-256.
2. Dùng `aapt`/`apksigner` nếu có để lấy package name/version và verify signature. Nếu thiếu, WareWick **nói rõ** thay vì đoán.
3. Yêu cầu xác nhận.
4. Cài qua Android Package Manager của Runtime.
5. Tạo `~/.warewick/apps/<slug>/`, ghi `app.json`, `manifest.json`.
6. Đăng ký vào SQLite.

APK gốc của người dùng **không bị xóa**; `--keep-apk` chỉ tạo bản copy trong thư viện.

---

## 7. Chạy và gỡ app

```bash
ware run "Demo Game"
ware list
ware uninstall "Demo Game"
ware unistall "Demo Game"       # alias tương thích
```

Nếu Waydroid không xóa được package qua lệnh user-level, WareWick sẽ báo `WW015` kèm lệnh cụ thể. Chỉ khi bạn chủ động thêm `--allow-sudo`, WareWick mới chạy đúng một lệnh có quyền：`sudo waydroid shell pm uninstall <package>`. Không dùng sudo cho toàn bộ chương trình.

`ware uninstall` hiển thị plan: package nào sẽ bị xóa, thư mục WareWick nào sẽ bị xóa, dữ liệu nào được giữ. Phải xác nhận. WareWick chỉ xóa trong `~/.warewick/apps/<slug>`; không xóa thư mục tùy ý hoặc symlink.

---

## 8. Phase status

| Phase | Nội dung | Trạng thái |
|---|---|---|
| 1 | Project structure, installer, CLI, DB, config, logging, `.warewick` | ✅ Xong |
| 2 | Runtime detection, Waydroid backend, start/stop/status, APK install/launch/uninstall | ✅ Xong (đã test runtime thật) |
| 3 | Google Play, GAPPS switch, Store search/install (không scrape) | ✅ Xong (CLI; cần GAPPS image để dùng Play) |
| 4 | Gaming Hub GUI (Home/My Games/My Apps/Google Play/Downloads/Settings) | ✅ Xong (smoke-tested offscreen) |
| 5 | Key Mapping profiles + editor + overlay | ✅ Xong; live injection vẫn tắt (chưa chọn backend) |
| 6 | Free Fire / Liên Quân profiles | ✅ Xong (JSON database, apply preset) |
| 7 | Performance, Backup/Restore, Plugin, Gamepad, Update | ✅ Xong (gamepad chỉ detection; injection cần backend riêng) |
| 8 | Security audit, docs, installer validation, release package | ✅ Xong (`scripts/validate_release.sh`, `scripts/package_release.sh`) |

### Tự cập nhật bản cài

Chạy từ thư mục source:

```bash
cd ~/Dự\ án/pear
ware update          # hoặc: ware update --source ~/Dự\ án/pear
```

`ware update` sẽ:

- so sánh hash từng file, chỉ ghi đè file khác;
- backup program files cũ vào `~/.warewick/backups/warewick-update-<timestamp>.tar.gz`;
- ghi manifest SHA-256 tương ứng;
- compile-check sau khi ghi đè;
- **không đụng** `~/.warewick/config`, DB, app library hay log;
- không ảnh hưởng tiến trình đang chạy — restart CLI/GUI để dùng code mới.

Dùng `--yes` để bỏ qua xác nhận, `--no-backup` nếu bạn chắc chắn không cần backup.

---

## 9. Kiểm thử

Không có pytest trong môi trường phát triển; dùng `unittest` (stdlib):

```bash
python3 -m unittest discover -s tests -t . -v
```

Bài test dùng mock backend: không cần Waydroid thật. Bao gồm DB/migration, config, path safety, APK inspector, Waydroid status parsing, install → launch → uninstall, CLI exit code, log redaction, shell syntax và GUI smoke test (offscreen, bỏ qua nếu thiếu PySide6).

> Runtime thật đã được kiểm chứng: `ware doctor`, `ware start`, `ware status`, `ware install apk`, `ware run`, `ware uninstall`. Google Play chỉ chạy được sau khi đổi sang GAPPS image; môi trường test hiện vẫn dùng VANILLA.

---

## 10. Bảo mật

- Không chạy WareWick bằng root; không `sudo pip`.
- Subprocess luôn dùng danh sách đối số, không `shell=True`.
- Không lưu mật khẩu/token; log được redact.
- Không scrape Google Play, không API trái phép, không phân phối APK có bản quyền.
- Không can thiệp bộ nhớ game, không bot/anti-cheat bypass.
- Xóa dữ liệu chỉ trong thư mục WareWick quản lý và có xác nhận.

Xem thêm trong `docs/ARCHITECTURE.md` và `docs/TROUBLESHOOTING.md`.

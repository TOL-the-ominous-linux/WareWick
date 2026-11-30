# WareWick

[![CI](https://github.com/TOL-the-ominous-linux/WareWick/actions/workflows/ci.yml/badge.svg)](https://github.com/TOL-the-ominous-linux/WareWick/actions/workflows/ci.yml)

**Android của bạn. Linux của bạn. Trung tâm chơi game của bạn.**

WareWick là nền tảng quản lý Android Runtime trên Linux. Bạn không cần gõ trực tiếp lệnh Waydroid: mọi thao tác đều đi qua CLI và một lớp Runtime Backend có thể thay thế trong tương lai.

> **Trạng thái hiện tại: Phase 1 → 8 (tất cả hoàn tất).**
> Phiên bản **0.8.0**. Toàn bộ core system, Android Runtime, Google Play workflow, Gaming Hub GUI, Key Mapping profiles/editor, Game Profiles, Performance, Backup/Restore, Plugin, Gamepad detection, self-update và release tooling đều đã được triển khai. Live input injection (bàn phím/gamepad) là **tính năng chọn tham gia (opt-in)** và rất thận trọng theo chủ đích: tính năng này được bật qua `ware keymap <app> --inject <button-id> --allow-sudo --focused`, yêu cầu xác nhận rõ ràng rằng cửa sổ game thực sự có focus và chỉ hỗ trợ các thao tác chạm/phím (tap/keyevent) đơn giản. WareWick báo rõ các hạn chế thay vì trình bày giao diện hoặc kết quả giả.

Kho chính thức: <https://github.com/TOL-the-ominous-linux/WareWick>

---

## 1. Yêu cầu

- Linux (Ubuntu, Debian, Linux Mint, Fedora, Arch, Manjaro hoặc tương thích).
- Python 3.9 trở lên.
- CPU x86_64 hoặc ARM64.
- Đủ dung lượng đĩa cho `~/.warewick` và cho Android Runtime.
- Waydroid chỉ cần thiết nếu bạn muốn chạy các ứng dụng Android thật. WareWick không bao giờ tự cài Waydroid cho bạn bằng `sudo`.
- Môi trường desktop X11 hoặc Wayland (được nhận diện bởi `ware doctor`; Phase 1/2 không cần input injection).

Phase 1/2 chỉ dùng Python standard library. Phase 4 cần `PySide6` (đã khai báo trong `requirements.txt`; trên Arch/CachyOS hãy cài gói `pyside6`). Installer vẫn tạo virtualenv và cài dependencies từ `requirements.txt`.

---

## 2. Cài đặt

```bash
git clone https://github.com/TOL-the-ominous-linux/WareWick.git WareWick
cd WareWick
./install.sh
```

Installer:

- Từ chối chạy bằng root.
- Tạo virtualenv tại `~/.local/share/warewick/.venv`.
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
./uninstall.sh                 # keep ~/.warewick
./uninstall.sh --purge-data    # also delete ~/.warewick (you must type DELETE)
```

Uninstaller **không** gỡ Waydroid hay các ứng dụng Android.

Chạy trực tiếp từ source (không cần cài đặt):

```bash
python3 ware.py --version
python3 -m warewick --version   # with PYTHONPATH=src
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

Có thể đổi vị trí bằng `WAREWICK_HOME=/another/path` hoặc `storage.directory` trong `settings.json`.

---

## 4. CLI cơ bản

```bash
ware                       # help
ware --version             # version
ware list                  # apps registered in the library
ware status                # real Runtime state
ware start                 # start the Runtime
ware stop                  # stop the Runtime
ware restart               # restart
ware doctor                # read-only diagnostics
ware runtime               # manage backends
ware logs                  # WareWick logs
ware logs --errors         # error logs
ware logs --runtime        # Runtime logs
ware clean                 # clean old cache/temp files created by WareWick
ware update                # overwrite the installation from the current source checkout
```

Mọi lỗi đều có mã (`WW001` … `WW999`), mô tả, nguyên nhân, gợi ý và đường dẫn log. Exit code tuân theo `docs/COMMANDS.md` (tiếng Anh: `docs/en/COMMANDS.md`; tiếng Việt: `docs/vi/COMMANDS.md`).

---

## 5. Android Runtime (Phase 2)

WareWick dùng lớp `RuntimeBackend`. GUI và CLI không bao giờ gọi trực tiếp lệnh Waydroid.

Trạng thái được báo chính xác; `RUNNING` không bao giờ được hiển thị khi session/container chưa được xác nhận:

```text
NOT_INSTALLED | NOT_INITIALIZED | STOPPED | STARTING | RUNNING | STOPPING | ERROR
```

Lệnh hữu ích:

```bash
ware doctor
ware runtime backends
ware runtime install     # guidance only; never silent sudo
ware runtime init        # requires explicit privileges; typically: sudo waydroid init
ware start
ware status
ware stop
```

Nếu Waydroid chưa được cài, WareWick sẽ in lệnh phù hợp với distro của bạn (pacman/apt/dnf) thay vì tự cài một cách âm thầm.

---

## 5.1 Google Play (Phase 3)

```bash
ware install google.play
ware search "Free Fire"
ware install path "Free Fire"
```

- `install google.play` kiểm tra image hiện tại. Nếu image đang dùng là VANILLA, lệnh sẽ in đúng câu lệnh `sudo waydroid init -f -s GAPPS`, sao lưu config trước và chỉ tự chạy khi bạn thêm `--allow-sudo`.
- `search` mở đúng trang tìm kiếm của Google Play qua `market://`; WareWick **không scrape** và không hiển thị kết quả giả. Nếu không cấp `--allow-sudo`, Store sẽ được mở và bạn tự tìm kiếm bằng ô tìm kiếm của Store.
- `install path/play` mở Store, chờ bạn cài app thật, phát hiện package mới trong Runtime rồi đăng ký vào `.warewick`. App được ghi vào bảng `downloads` với trạng thái thật, không bao giờ là phần trăm giả.
- Play Protect do Google xử lý sau khi đăng nhập; WareWick không bỏ qua xác thực.

---

## 5.2 Gaming Hub (Phase 4)

```bash
ware hub
ware settings
```

Giao diện PySide6 chủ đề tối với các trang: Home (trạng thái Runtime, các app gần đây), My Games, My Apps, Google Play, Downloads và Settings. Các nút Key Mapping/Performance bị vô hiệu hóa kèm tooltip nêu rõ phase tương ứng — không có nút nào chỉ để làm giả. Các thao tác nặng chạy trong QThread để UI không bị treo.

---

## 5.3 Key Mapping & Game Profiles (Phase 5 + 6)

```bash
ware keymap "Free Fire"                       # open the editor in the Hub
ware keymap "Free Fire" --list
ware keymap "Free Fire" --apply-preset freefire
ware keymap "Free Fire" --export ~/keymap.json
ware keymap "Free Fire" --import ~/keymap.json --profile custom
```

- Profile được lưu trong `~/.warewick/apps/<slug>/keymap/*.json`.
- Tọa độ là tỷ lệ trong khoảng `0..1` theo chiều rộng/cao của màn hình, nhờ đó tự thích nghi với mọi độ phân giải.
- Editor cho phép kéo thả nút, đổi type/key/label, thêm/xóa nút và Save/Apply preset.
- Preset mẫu nằm ngoài source code tại `game_profiles/freefire/default.json` và `game_profiles/lienquan/default.json`; thêm game mới không cần sửa code.
- **Live input injection là opt-in** (xem Mục 5.3.1 bên dưới). Mặc định chỉ có profile/editor — không sự kiện nào được gửi tới desktop hay game trừ khi bạn chủ động chọn tham gia, và không có tính năng bot/anti-cheat bypass.

### 5.3.1 Live input injection (opt-in)

Live keyboard/gamepad injection bị tắt theo mặc định. Đây là tính năng có chủ đích, phạm vi hẹp, dùng lệnh `input` chính thức của Waydroid:

```bash
ware keymap <app> --inject <button-id> --allow-sudo --focused
```

Ví dụ:

```bash
ware keymap "Free Fire" --inject jump --allow-sudo --focused
```

Các điều kiện bảo vệ và giới hạn:

- Bắt buộc `--allow-sudo`: nếu thiếu, injection bị từ chối với lỗi quyền. Chỉ một lệnh có quyền ở phạm vi hẹp được chạy, không bao giờ chạy toàn bộ chương trình bằng root.
- `--focused` xác nhận cửa sổ game thực sự đang có focus; nếu thiếu, injection bị từ chối.
- Chỉ hỗ trợ thao tác **tap/keyevent đơn giản**. Các loại điều khiển như `joystick`, `aim`, `camera`, `scroll` và `multi` sẽ báo lỗi "not implemented" rõ ràng thay vì giả vờ hoạt động; chúng cần một backend hỗ trợ `uinput`.
- Để ghi nhận liên tục từ bàn phím/chuột/gamepad, hãy dùng evdev listener (opt-in):

```bash
./scripts/setup_input.sh --yes       # one-time: python-evdev + input group + uinput rule
ware keymap <app> --listen --allow-sudo --focused --timeout 30
```

  `/dev/uinput` của host không nhìn thấy được bên trong container Waydroid, nên listener này ghi nhận các sự kiện evdev từ host và chuyển chúng qua lệnh `input` chính thức của Waydroid. Nó không chiếm (grab) thiết bị đầu vào một cách toàn cục và bỏ qua mọi sự kiện trừ khi focus được xác nhận rõ ràng. Hãy đăng xuất/đăng nhập lại sau khi chạy `setup_input.sh` để nhóm `input` được áp dụng.

Trình tự thực tế:

```bash
kosudo                                             # thông tin sudo tạm thời cho các lệnh có phạm vi hẹp
ware keymap "Free Fire" --apply-preset freefire    # đăng ký một profile trước
ware keymap "Free Fire" --listen --allow-sudo --focused --timeout 30
```

- Chạy lệnh cuối **khi cửa sổ game đang có focus**. Nhấn Ctrl-C để dừng sớm.
- `--focused` là một khẳng định (assertion), không phải công cụ dò phát hiện: đừng truyền nó khi cửa sổ khác đang có focus.
- Các phím được ánh xạ gửi `keyevent`; WASD di chuyển joystick ảo với các độ lệch nhỏ; nút chuột trở thành thao tác chạm (tap); các trục tuyệt đối của gamepad di chuyển vị trí joystick.
- Ngắm/điều khiển camera analog và mouse-look thật sự không được hỗ trợ bởi đường đầu ra này; WareWick báo rõ các trường hợp đó thay vì giả vờ hỗ trợ.
- Không can thiệp vào bộ nhớ game và không có bot/anti-cheat bypass.

---

## 5.4 Android dùng chung mạng LAN của host

```bash
ware runtime network status
ware runtime network plan --interface wlan0 --mode auto
ware runtime network enable --allow-sudo --yes
ware runtime network disable --allow-sudo --yes
```

- Mặc định Waydroid dùng NAT `192.168.240.0/24` qua `waydroid0`.
- Chế độ shared-LAN thay NIC của container bằng `macvlan` trên một interface của host, chuyển sang `ipvlan l2` nếu Wi-Fi từ chối `macvlan`.
- Android nhận IP tĩnh trong cùng subnet với host (WareWick chọn một IP trống và đặt gateway/DNS), rồi **ping gateway thật** trước khi báo thành công.
- Để host ↔ Android có thể liên lạc (ipvlan/macvlan vốn bị cô lập với interface cha theo thiết kế), WareWick tạo thêm một interface shim `ww-host0` trên host, thêm route hai chiều và kiểm tra cả hai hướng bằng ping.
- `waydroid shell` không trả về exit code của lệnh con, nên WareWick đọc trực tiếp kết quả `ping` thay vì tin vào exit code giả.
- Mọi thay đổi đều sao lưu config, lưu state và tự rollback (kể cả shim/route) nếu kết nối thất bại.
- Trên máy phát triển, `macvlan` bị Wi-Fi chặn; `ipvlan l2` hoạt động và được chọn tự động.
- Sudo không bao giờ được chạy ngầm: bắt buộc phải có `--allow-sudo`.

---

## 6. Cài APK

```bash
ware install apk ~/Downloads/game.apk
ware install apk ~/Downloads/game.apk --keep-apk
ware install apk ~/Downloads/game.apk --icon ~/Pictures/game.png --yes
```

Quy trình:

1. Kiểm tra file, cấu trúc ZIP/APK, `AndroidManifest.xml`, chữ ký, ABI và SHA-256.
2. Dùng `aapt`/`apksigner` nếu có để lấy package name/version và xác minh chữ ký. Nếu thiếu, WareWick **nói rõ** thay vì đoán.
3. Yêu cầu xác nhận.
4. Cài qua Android Package Manager của Runtime.
5. Tạo `~/.warewick/apps/<slug>/` và ghi `app.json` cùng `manifest.json`.
6. Đăng ký app vào SQLite.

APK gốc của bạn **không bao giờ bị xóa**; `--keep-apk` chỉ tạo một bản sao bên trong thư viện.

---

## 7. Chạy và gỡ app

```bash
ware run "Demo Game"
ware list
ware uninstall "Demo Game"
ware unistall "Demo Game"       # compatibility alias
```

Nếu Waydroid không xóa được package bằng lệnh user-level, WareWick sẽ báo `WW015` kèm lệnh cụ thể. Chỉ khi bạn chủ động thêm `--allow-sudo`, WareWick mới chạy đúng một lệnh có quyền: `sudo waydroid shell pm uninstall <package>`. Sudo không bao giờ được áp dụng cho toàn bộ chương trình.

`ware uninstall` hiển thị plan: package nào sẽ bị xóa, thư mục WareWick nào sẽ bị xóa và dữ liệu nào được giữ lại. Bắt buộc xác nhận. WareWick chỉ xóa bên trong `~/.warewick/apps/<slug>`; nó không bao giờ xóa thư mục tùy ý hay symlink.

### 7.1 Gỡ bỏ hoàn toàn

```bash
ware unistall -all --dry-run                       # chỉ hiển thị plan
kosudo                                             # thông tin sudo tạm thời
ware unistall -all --allow-sudo --yes              # gỡ mọi thứ trừ Waydroid
ware unistall -all -waydroid --allow-sudo --yes    # cũng gỡ Waydroid + module binder
```

Lệnh này gỡ tất cả các app Android được quản lý, `~/.warewick`, các file chương trình đã cài và `~/.local/bin/ware`. Waydroid được **giữ lại theo mặc định**; `-waydroid` còn chạy lệnh `pacman -Rns` có phạm vi hẹp cho `waydroid`/`binder_linux-dkms-git` và xóa dữ liệu hệ thống/người dùng của Waydroid. Lệnh từ chối chạy từ một source checkout (hãy dùng `./uninstall.sh` ở đó) và xác thực từng đường dẫn trước khi xóa. Rule udev của WareWick bị gỡ, nhưng tư cách thành viên nhóm Linux (`input`) vẫn còn cho đến khi bạn đăng xuất/đăng nhập lại hoặc quản trị viên gỡ bỏ nó.

---

## 8. Trạng thái các Phase

| Phase | Nội dung | Trạng thái |
|---|---|---|
| 1 | Cấu trúc project, installer, CLI, DB, config, logging, `.warewick` | ✅ Hoàn tất |
| 2 | Phát hiện Runtime, backend Waydroid, start/stop/status, cài/chạy/gỡ APK | ✅ Hoàn tất (đã kiểm chứng với runtime thật) |
| 3 | Google Play, chuyển GAPPS, tìm kiếm/cài qua Store (không scrape) | ✅ Hoàn tất (CLI; cần image GAPPS để dùng Play) |
| 4 | Gaming Hub GUI (Home/My Games/My Apps/Google Play/Downloads/Settings) | ✅ Hoàn tất (smoke-tested offscreen) |
| 5 | Key Mapping profiles + editor + overlay | ✅ Hoàn tất; live injection là opt-in qua `--inject ... --allow-sudo --focused` (chỉ tap/keyevent đơn giản) |
| 6 | Profile Free Fire / Liên Quân | ✅ Hoàn tất (JSON database, apply preset) |
| 7 | Performance, Backup/Restore, Plugin, Gamepad, Update | ✅ Hoàn tất (gamepad chỉ detection; injection cần backend riêng) |
| 8 | Kiểm tra bảo mật, docs, installer validation, release package, ký GPG | ✅ Hoàn tất (`scripts/validate_release.sh`, `scripts/package_release.sh`) |

### Tự cập nhật bản cài

Chạy từ thư mục source:

```bash
cd ~/Dự\ án/pear
ware update          # or: ware update --source ~/Dự\ án/pear
```

`ware update` sẽ:

- so sánh hash của từng file và chỉ ghi đè các file khác nhau;
- sao lưu các file chương trình cũ vào `~/.warewick/backups/warewick-update-<timestamp>.tar.gz`;
- ghi manifest SHA-256 tương ứng;
- chạy compile check sau khi ghi đè;
- **không đụng** `~/.warewick/config`, database, app library hay log;
- không ảnh hưởng tới tiến trình đang chạy — hãy khởi động lại CLI/GUI để dùng code mới.

Dùng `--yes` để bỏ qua xác nhận và `--no-backup` nếu bạn chắc chắn không cần bản sao lưu.

---

## 9. Kiểm thử

Không có pytest trong môi trường phát triển; hãy dùng `unittest` (stdlib):

```bash
python3 -m unittest discover -s tests -t . -v
```

Các bài test dùng mock backend: không cần Waydroid thật. Phạm vi bao gồm DB/migration, config, path safety, APK inspector, phân tích trạng thái Waydroid, install → launch → uninstall, exit code của CLI, log redaction, shell syntax và smoke test GUI offscreen (bỏ qua nếu không có PySide6).

> Runtime thật đã được kiểm chứng: `ware doctor`, `ware start`, `ware status`, `ware install apk`, `ware run`, `ware uninstall`. Google Play chỉ chạy được sau khi chuyển sang image GAPPS; môi trường test hiện vẫn dùng VANILLA.

---

## 10. Bảo mật

- Không chạy WareWick bằng root; tuyệt đối không `sudo pip`.
- Subprocess luôn dùng danh sách đối số — không dùng `shell=True`.
- Không lưu mật khẩu/token; log được redact.
- Không scrape Google Play, không dùng API trái phép và không phân phối APK có bản quyền.
- Không can thiệp bộ nhớ game và không có bot/anti-cheat bypass.
- Dữ liệu chỉ bị xóa bên trong các thư mục do WareWick quản lý và chỉ khi có xác nhận.

Các artifact phát hành được ký bằng khóa phát hành WareWick. Dấu vân tay (fingerprint) của khóa là:

```text
73E610FACCA417B8EFB98FB86EC0CEB330D3D6B1
WareWick Release <warewick-release@users.noreply.github.com>
```

Xem thêm `docs/ARCHITECTURE.md` và `docs/TROUBLESHOOTING.md` (bản tiếng Anh: `docs/en/ARCHITECTURE.md` và `docs/en/TROUBLESHOOTING.md`; bản tiếng Việt: `docs/vi/ARCHITECTURE.md` và `docs/vi/TROUBLESHOOTING.md`).

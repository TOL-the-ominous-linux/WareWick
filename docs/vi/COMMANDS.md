# Lệnh (Phase 1 + 2 + 3 + 4)

| Lệnh | Ý nghĩa | Đã triển khai |
|---|---|---|
| `ware` | In trợ giúp | ✅ |
| `ware --version` | In phiên bản | ✅ |
| `ware list` | Liệt kê app trong thư viện và sự hiện diện của Runtime | ✅ |
| `ware status` | Trạng thái Runtime thực tế | ✅ |
| `ware start` / `stop` / `restart` | Vòng đời (lifecycle) | ✅ |
| `ware start -r` / `ware start -root` | Khởi động Runtime rồi mở Android-root shell qua `sudo waydroid shell` trên host; explicit opt-in (chỉ bật khi chủ động chọn); không lưu mật khẩu nào | ✅ |
| `ware runtime start -r` / `ware runtime start -root` | Giống hệt như trên: khởi động Runtime rồi mở Android-root shell qua `sudo waydroid shell` trên host; explicit opt-in; không lưu mật khẩu nào | ✅ |
| `ware -r` / `ware -root` | Bí danh tiện lợi cho `ware start -r`; khởi động Runtime rồi mở Android-root shell qua `sudo waydroid shell` trên host; explicit opt-in; không lưu mật khẩu nào | ✅ |
| `ware doctor` | Chẩn đoán chỉ đọc (read-only) | ✅ |
| `ware performance` | Chỉ số CPU/RAM/GPU/storage theo thời gian thực (không có FPS giả) | ✅ |
| `ware gamepad` | Phát hiện gamepad trên host (không injection) | ✅ |
| `ware plugin {list,enable,disable,info}` | Quản lý plugin dựa trên manifest | ✅ |
| `ware logs [--errors\|--runtime] [--lines N]` | Xem đuôi log (tail) | ✅ |
| `ware clean [--days N] [--yes]` | Xóa các file cache/temp cũ | ✅ |
| `ware runtime {status,install,init,start,stop,restart,backends,doctor}` | Quản lý backend | ✅ |
| `ware install apk <path> [--keep-apk] [--icon] [--yes]` | Cài APK từ máy | ✅ |
| `ware run <app>` | Chạy app đã đăng ký | ✅ |
| `ware uninstall <app> [--keep-data] [--keep-backups] [--keep-keymap] [--allow-sudo] [--yes]` | Gỡ cài đặt an toàn | ✅ |
| `ware unistall <app>` | Bí danh (alias) của lệnh uninstall | ✅ |
| `ware unistall -all [--dry-run] [--allow-sudo] [--yes] [-waydroid]` | Gỡ toàn bộ app, file của WareWick và CLI; Waydroid được giữ trừ khi dùng `-waydroid` | ✅ |
| `ware search <app> [--allow-sudo]` | Mở tìm kiếm trên Google Play (không scrape) | ✅ |
| `ware install google.play [--yes] [--allow-sudo]` | Chuyển sang image GAPPS có hướng dẫn | ✅ |
| `ware install path <app>` / `ware install play <app>` | Mở Store, phát hiện cài đặt thật, đăng ký | ✅ |
| `ware hub` | GUI Gaming Hub | ✅ |
| `ware settings` | GUI Cài đặt | ✅ |
| `ware keymap <app> [--list] [--apply-preset SLUG] [--export F] [--import F]` | Editor/profile Key Mapping | ✅ |
| `ware keymap <app> --inject <button-id> --allow-sudo --focused` | Truyền đầu vào trực tiếp theo lựa chọn (chỉ tap/keyevent đơn giản; yêu cầu xác nhận focus và `--allow-sudo`) | ✅ |
| `ware keymap <app> --listen --allow-sudo --focused [--timeout N]` | Ghi evdev theo lựa chọn qua `scripts/setup_input.sh` (không chiếm thiết bị toàn cục) | ✅ |
| `ware connect [-r\|-root] [--adb\|--shell] [--no-start] [command...]` | Kết nối máy host ↔ Waydroid/Android VM qua ADB, không cần cáp USB vật lý; bấm Allow khi Android hỏi tin tưởng; chạy lệnh một lần tùy chọn; `-r`/`-root` yêu cầu Android-root shell; `--adb` mặc định/cần `android-tools`; `--shell` ép `sudo waydroid shell`; `--no-start` không tự khởi động | ✅ |
| `ware android-root status` | Hiển thị liệu `su` setuid đã được cài trong overlay của Waydroid hay chưa | ✅ |
| `ware android-root enable --allow-sudo [--yes]` | Bật Android root cho app theo lựa chọn (opt-in) qua `su` setuid trong overlay Waydroid; in cảnh báo mạnh trước khi bật; cài `su` vào overlay và khởi động lại container | ✅ |
| `ware android-root disable --allow-sudo [--yes]` | Gỡ `su` (tắt Android root) và khởi động lại container | ✅ |
| `ware runtime network {status,plan,enable,disable}` | Chia sẻ LAN qua macvlan→ipvlan, IP tĩnh, xác minh bằng ping | ✅ (cần `--allow-sudo`) |
| `ware update [--source PATH] [--yes] [--no-backup]` | Ghi đè các file đã cài từ source checkout | ✅ |
| `ware backup` / `ware restore` | Tính năng nâng cao | ❌ Phase 7 (`WW021`) |

> Truyền đầu vào trực tiếp bằng bàn phím/gamepad là tính năng chọn tham gia và rất thận trọng: dùng lệnh `input` chính thức của Waydroid, yêu cầu cả `--allow-sudo` lẫn `--focused`, và chỉ hỗ trợ các thao tác chạm/phím (tap/keyevent) đơn giản. Các loại không được hỗ trợ sẽ báo lỗi rõ ràng với `WW021` thay vì giả vờ thành công.

## Mã exit

| Mã | Ý nghĩa |
|---|---|
| 0 | Thành công |
| 1 | Lỗi nội bộ |
| 2 | Input không hợp lệ / dùng argparse sai |
| 3 | Không tìm thấy app trong thư viện |
| 4 | App chưa được cài trong Runtime |
| 5 | Vấn đề về Runtime |
| 6 | Từ chối quyền (permission denied) |
| 7 | Cần xác nhận / từ chối dọn dẹp |
| 8 | Lỗi database |
| 9 | App đã được đăng ký |
| 10 | Vấn đề về APK/package |
| 20 | Tính năng chưa được triển khai ở phase hiện tại |

## Định dạng lỗi

```text
[WareWick] ERROR [WW010] Application not found in WareWick library.
  Detail: No managed application matches 'foo'.
  Possible cause: The name/slug/package was never registered, or was uninstalled.
  Suggested solution: Run 'ware list' ...
  Log: ~/.warewick/logs/errors.log
```

Không có lệnh nào trả về lỗi trơn "Unknown Error" (lỗi không xác định).

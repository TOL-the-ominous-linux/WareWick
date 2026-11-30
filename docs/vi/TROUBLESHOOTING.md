# Khắc phục sự cố

Bắt đầu với:

```bash
ware doctor
ware logs --errors
```

## `WW001 Android Runtime is not installed` — Runtime Android chưa được cài đặt

`waydroid` không có trong PATH. Hãy cài bằng package manager của bạn:

- Arch/CachyOS/Manjaro: `pacman -S waydroid`
- Ubuntu/Debian/Mint: `apt install waydroid`
- Fedora: `dnf install waydroid`

Sau đó chạy lại `ware doctor`. WareWick không tự động chạy cài đặt có quyền (privileged) một cách âm thầm.

## `WW002 Runtime is not initialized` — Runtime chưa được khởi tạo

Hãy tự chạy `sudo waydroid init`, rồi chạy `ware status`. `ware runtime init` chỉ tiếp tục khi đã đang chạy với đủ quyền; nó sẽ không tự gọi `sudo` thay bạn.

## `WW003 Runtime failed to reach RUNNING` — Runtime không đạt được trạng thái RUNNING

Kiểm tra:

```bash
ware status
ware logs --runtime
journalctl -u waydroid-container -n 100 --no-pager
```

Container có thể cần một kernel module (`binder`, `ashmem`) hoặc một stack đồ họa được hỗ trợ. Waydroid là tính năng của kernel host, không phải emulator chạy ở userspace.

## `WW008 APK is invalid` — APK không hợp lệ

File này không phải APK dạng ZIP hoặc thiếu `AndroidManifest.xml`. Hãy tải lại. Để có đầy đủ metadata trước khi cài, hãy cài `aapt`; để xác minh chữ ký, hãy cài `apksigner`.

## `WW010 Application not found` — Không tìm thấy ứng dụng

Chạy `ware list`. Tên được đối chiếu với tên đã đăng ký, slug hoặc package name. Chỉ các app được cài thông qua WareWick mới được đăng ký.

## `WW011 Application is not installed` — Ứng dụng chưa được cài đặt

Bản ghi trong database tồn tại nhưng Runtime không báo package đó. Hãy cài lại bằng `ware install apk <path>`.

## `WW015 Permission denied` — Từ chối quyền

WareWick cố tình tránh chạy bằng root. Hãy thực hiện đúng bước cần quyền được nêu trong thông báo lỗi, rồi chạy lại lệnh WareWick.

## `WW020 Cleanup was refused` — Từ chối dọn dẹp

Đối tượng nằm ngoài `~/.warewick/apps/<slug>` hoặc là một symlink. Đây là cơ chế bảo vệ an toàn; đừng tự ý bypass nó.

## `WW005 Google Play is not installed` — Chưa cài Google Play

Image đang dùng là VANILLA. Chạy `ware install google.play`; lệnh sẽ in đúng lệnh cần quyền và chỉ tự chạy khi có `--allow-sudo`. Chứng nhận Play Protect do Google hiển thị sau khi đăng nhập. WareWick không bao giờ bỏ qua việc xác thực này.

## Android không có IP / Google Play báo "không có mạng"

Trên host này, UFW đang chặn lưu lượng DHCP/DNS của Waydroid trên `waydroid0`. Kiểm tra:

```bash
waydroid status
sudo waydroid shell ifconfig eth0
cat /var/lib/misc/dnsmasq.waydroid0.leases
```

Nếu `eth0` không có IPv4 và file lease rỗng, hãy cho phép Waydroid đi qua UFW:

```bash
sudo ufw allow in on waydroid0 to any port 67 proto udp
sudo ufw allow in on waydroid0 to any port 53
sudo ufw route allow in on waydroid0
sudo ufw route allow out on waydroid0
sudo waydroid container restart
```

Sau đó xác nhận `ping google.com` bên trong Android. WareWick không tắt UFW; nó chỉ ghi lại các rule có phạm vi cụ thể. Nếu bạn cần IP LAN thay vì NAT, hãy dùng `ware runtime network enable`, nhưng lưu ý Android 13 trong image này không thể lấy DNS từ đường dẫn IP tĩnh dựa trên shell hiện tại — NAT được khuyến nghị để đăng nhập Google.

## Chia sẻ LAN thất bại với `WW016`

Macvlan thường thất bại trên Wi-Fi vì AP từ chối địa chỉ MAC thứ hai. WareWick tự động chuyển sang `ipvlan l2`. Nếu cả hai đều thất bại, WareWick sẽ khôi phục cấu hình NAT đã lưu và báo đúng lý do. Xác minh bằng:

```bash
ware runtime network status
sudo waydroid shell -- ip route
sudo waydroid shell -- ping -c 1 192.168.1.1
```

Luôn truyền `--` cho `waydroid shell` để các tùy chọn như `-c` không bị chính Waydroid tự phân tích.

## `WW021 Feature not implemented` — Tính năng chưa được triển khai

Lệnh này thuộc Phase 3–7. Xem `README.md` → phần trạng thái các Phase. WareWick báo lỗi này thay vì hiển thị giao diện hoặc kết quả giả.

## Log và xoay vòng (rotation)

Log nằm trong `~/.warewick/logs/`, được xoay ở mức 1 MB với 3 bản sao lưu và redact các giá trị trông như token/mật khẩu. Không bao giờ đặt credential nhạy cảm vào config của WareWick hay vào đường dẫn APK dùng trong ví dụ.

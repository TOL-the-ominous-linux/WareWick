# Cài đặt

## Từ source

```bash
cd WareWick
./install.sh
```

Installer chạy ở phạm vi người dùng (user-local) và có tính idempotent (có thể chạy lại nhiều lần mà không tạo bản cài trùng):

| Hạng mục | Vị trí |
|---|---|
| File chương trình | `~/.local/share/warewick` |
| Virtualenv | `~/.local/share/warewick/.venv` |
| Symlink CLI | `~/.local/bin/ware` |
| Thư viện dữ liệu | `~/.warewick` |

Có thể ghi đè bằng `WAREWICK_INSTALL_DIR`, `WAREWICK_BIN_DIR` hoặc `WAREWICK_HOME`.

Installer từ chối chạy bằng root. Nó không bao giờ chạy `sudo pip install`. Nếu thiếu Waydroid, installer sẽ in lệnh đúng của package manager cho distro được phát hiện; nó không tự cài Waydroid cho bạn.

## Chạy trực tiếp từ source

```bash
python3 ware.py --version
PYTHONPATH=src python3 -m warewick --version
```

## Gỡ cài đặt

```bash
./uninstall.sh                 # keep ~/.warewick
./uninstall.sh --purge-data    # delete ~/.warewick after typing DELETE
```

Script này không bao giờ gỡ Waydroid hay các ứng dụng Android. (Lệnh đầu giữ lại `~/.warewick`; lệnh thứ hai xóa `~/.warewick` sau khi bạn gõ `DELETE`.)

## Thiết lập lần đầu

```bash
ware doctor
ware runtime backends
ware runtime init     # only after installing Waydroid; may require sudo waydroid init
ware start
ware status
```

(`ware runtime init` chỉ được chạy sau khi đã cài Waydroid; lệnh này có thể cần `sudo waydroid init`.)

Xem `TROUBLESHOOTING.md` khi `ware doctor` báo thiếu dependency.

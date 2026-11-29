# Checklist phát hành (Phase 8)

## Xác thực (Validate)

```bash
./scripts/validate_release.sh
```

Script chạy:

- `compileall` trên source, scripts và tests;
- toàn bộ bộ test `unittest`;
- `bash -n` trên các script install/uninstall;
- kiểm tra bảo mật tĩnh (`scripts/security_audit.py`);
- smoke test installer → CLI → GUI (offscreen) → uninstaller trong một `HOME` tạm thời.

Không dùng root/sudo và không đụng vào dữ liệu thật của người dùng.

## Quy tắc kiểm tra bảo mật

Buổi kiểm tra (audit) sẽ thất bại nếu có:

- `shell=True`
- `eval()`, `exec()`, `os.system()`
- `sudo pip` trong installer/uninstaller
- file source không thể phân tích cú pháp (parse)

## Đóng gói (Package)

```bash
./scripts/package_release.sh
```

Kết quả:

```text
dist/WareWick-<version>.tar.gz
dist/SHA256SUMS
```

Tarball loại trừ cache, `.warewick`, credential và các build artifact.

## Kiểm tra thủ công trước khi công bố

1. Đọc `git diff` / danh sách đầy đủ các file (nếu dùng repo Git).
2. Xác nhận không có secret, token hay đường dẫn cá nhân trong docs/ví dụ.
3. Xác nhận install/uninstall chỉ đụng vào các vị trí được ghi trong tài liệu.
4. Xác nhận bảng trạng thái Phase trong `README.md` khớp với thực tế.
5. Trên một tài khoản Linux sạch, hãy cài đặt, chạy `ware doctor`, `ware start`, cài một APK, chạy app, gỡ cài đặt rồi xóa bỏ.

## Ký (Signing)

`SHA256SUMS` được tạo bởi script đóng gói và được ký bằng khóa phát hành WareWick khi tồn tại `~/.warewick/secrets/gnupg`. Khóa công khai được lưu trong repo tại `docs/warewick-release.asc`.

Dấu vân tay (fingerprint):

```text
73E610FACCA417B8EFB98FB86EC0CEB330D3D6B1
WareWick Release <warewick-release@users.noreply.github.com>
```

Xác minh bản phát hành đã tải về:

```bash
gpg --import docs/warewick-release.asc
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum -c SHA256SUMS
```

Khóa riêng nằm ngoài repo với quyền `600` và được bảo vệ bằng passphrase. Để ký không tương tác, lưu passphrase vào `/tmp/opencode/gpg.pass` (trong fish chạy `gopass`), rồi chạy `WAREWICK_GPG_PASSPHRASE_FILE=/tmp/opencode/gpg.pass ./scripts/package_release.sh`. Xóa file passphrase sau khi dùng.

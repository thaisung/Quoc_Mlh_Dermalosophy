VPS : 45.251.115.154
      3z8f2cTEUuA9

# Hướng dẫn deploy Dermalosophy lên VPS

Tình huống: VPS **đã chạy sẵn 1 dự án Django khác**. Dự án Dermalosophy chạy **song song, tách riêng hoàn toàn** (thư mục, venv, database, gunicorn, nginx riêng) và dùng **2 tên miền**.

Quy ước trong file này (thay bằng giá trị thật của bạn):

| Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| `IP-VPS` | Địa chỉ IP của VPS | `103.x.x.x` |
| `sleekproject` | User Linux đang dùng trên VPS | (user hiện tại của bạn) |
| `TEN-MIEN-CHINH.vn` | Tên miền chính, website hiển thị ở đây | `dermalosophy.vn` |
| `TEN-MIEN-PHU.vn` | Tên miền phụ, tự chuyển về tên miền chính | `dermalosophy.com.vn` |
| Thư mục dự án | `/home/sleekproject/dermalosophy/sleeksoft` | (chứa `manage.py`) |

> **Vì sao tên miền phụ chuyển về tên miền chính?** Nếu 2 tên miền cùng hiển thị một nội dung, Google coi là trùng lặp và chia nhỏ điểm SEO. Chuyển hướng 301 dồn toàn bộ về 1 địa chỉ. Nếu bạn vẫn muốn cả 2 cùng hiển thị, xem mục 13.

---

## 1. Trỏ DNS 2 tên miền về VPS

Vào trang quản lý tên miền (nơi mua tên miền), tạo bản ghi cho **cả 2 tên miền**:

| Loại | Tên | Giá trị |
|---|---|---|
| A | `@` | `IP-VPS` |
| A | `www` | `IP-VPS` |

Kiểm tra (đợi vài phút đến vài giờ để DNS cập nhật):

```bash
ping TEN-MIEN-CHINH.vn
ping www.TEN-MIEN-CHINH.vn
ping TEN-MIEN-PHU.vn
ping www.TEN-MIEN-PHU.vn
```

Cả 4 phải ra đúng `IP-VPS` trước khi làm bước HTTPS (mục 10).

---

## 2. Xem dự án Django đang chạy (KHÔNG sửa gì của nó)

Đăng nhập VPS: `ssh sleekproject@IP-VPS`, rồi xem dự án cũ đang dùng những tên gì để tránh trùng:

```bash
ls /etc/nginx/sites-enabled/                              # file nginx của dự án cũ
grep -h server_name /etc/nginx/sites-enabled/*            # tên miền dự án cũ đang dùng
systemctl list-units --type=service | grep -i gunicorn    # tên service gunicorn của dự án cũ
ls /run/*.sock                                            # socket đang dùng
sudo -u postgres psql -c "\l"                             # database đang có
python3 --version                                          # cần 3.10 trở lên
```

Dự án Dermalosophy dùng các tên dưới đây. **Không được trùng** với dự án cũ:

| Thành phần | Dermalosophy |
|---|---|
| Thư mục | `/home/sleekproject/dermalosophy/` |
| Virtualenv | `/home/sleekproject/dermalosophy/venv` |
| Database / user DB | `dermalosophy` / `dermalosophy_user` |
| Service gunicorn | `dermalosophy.service`, `dermalosophy.socket` |
| Socket | `/run/dermalosophy.sock` |
| File nginx | `/etc/nginx/sites-available/dermalosophy` |
| Tên miền | `TEN-MIEN-CHINH.vn`, `TEN-MIEN-PHU.vn` (+ `www`) |

Nếu `python3 --version` thấp hơn 3.10, cài thêm Python 3.11 (Ubuntu): `sudo apt install python3.11 python3.11-venv`, rồi ở mục 4 dùng `python3.11` thay cho `python3`.

---

## 3. Đưa code lên VPS

**Cách A: dùng Git** (nếu code đã đẩy lên GitHub/GitLab):

```bash
cd /home/sleekproject
git clone <dia-chi-repo> dermalosophy
```

Repo có thư mục `sleeksoft/` bên trong, nên thư mục dự án là `/home/sleekproject/dermalosophy/sleeksoft`.

**Cách B: copy từ máy tính** (không dùng Git). Trên máy tính, nén thư mục `sleeksoft` **trừ** `.env`, `staticfiles/`, `__pycache__/`. Thư mục `upload/` chỉ cần mang theo nếu làm mục 7B. Sau đó:

```bash
# trên máy tính (PowerShell / Git Bash)
scp sleeksoft.zip sleekproject@IP-VPS:/home/sleekproject/
# trên VPS
mkdir -p /home/sleekproject/dermalosophy
cd /home/sleekproject/dermalosophy && unzip ../sleeksoft.zip
```

---

## 4. Tạo môi trường Python riêng

```bash
cd /home/sleekproject/dermalosophy
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r sleeksoft/requirements.txt
```

---

## 5. Tạo database riêng

```bash
sudo -u postgres psql -c "CREATE USER dermalosophy_user WITH PASSWORD 'DAT-MAT-KHAU-MANH';"
sudo -u postgres psql -c "CREATE DATABASE dermalosophy OWNER dermalosophy_user ENCODING 'UTF8';"
sudo -u postgres psql -c "ALTER USER dermalosophy_user CREATEDB;"   # để chạy được bộ test
```

---

## 6. Tạo file `.env`

```bash
cd /home/sleekproject/dermalosophy/sleeksoft
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"    # copy chuỗi này làm SECRET_KEY
nano .env
```

Điền như sau (giữ nguyên các dòng khác có sẵn trong file):

```ini
PROJECT_NAME=dermalosophy
DEBUG=False
SECRET_KEY=<chuoi-vua-tao, KHONG dung chung voi du an cu>

ALLOWED_HOSTS=TEN-MIEN-CHINH.vn,www.TEN-MIEN-CHINH.vn,TEN-MIEN-PHU.vn,www.TEN-MIEN-PHU.vn
CSRF_TRUSTED_ORIGINS=https://TEN-MIEN-CHINH.vn,https://www.TEN-MIEN-CHINH.vn
DOMAIN=https://TEN-MIEN-CHINH.vn

SECURE_COOKIES=False          # đổi True sau khi có HTTPS (mục 10)
SECURE_SSL_REDIRECT=False     # đổi True sau khi có HTTPS
SECURE_HSTS_SECONDS=0

NAME_DB=dermalosophy
USER_DB=dermalosophy_user
PASSWORD_DB=DAT-MAT-KHAU-MANH
HOST_DB=localhost
PORT_DB=5432

EMAIL_HOST=smtp.gmail.com
EMAIL_USE_TLS=True
EMAIL_PORT=587
EMAIL_HOST_USER=email-gui-thu@gmail.com
EMAIL_HOST_PASSWORD=<App Password 16 ký tự của Gmail>
```

Lưu: **Ctrl + O**, Enter, **Ctrl + X**. Bảo vệ file: `chmod 600 .env`

---

## 7. Khởi tạo dự án

```bash
cd /home/sleekproject/dermalosophy/sleeksoft
source ../venv/bin/activate

python manage.py deploy_info      # PHẢI thấy: Dự án = dermalosophy, Database = dermalosophy
python manage.py check
python manage.py migrate
```

Chọn **một** trong hai cách nạp nội dung:

**7A. Dùng nội dung mẫu** (từ thiết kế):

```bash
python manage.py seed_dermalosophy
python manage.py createsuperuser          # tạo tài khoản admin
```

**7B. Mang nguyên nội dung đã nhập ở máy tính lên** (sản phẩm, bài viết, ảnh, tài khoản admin):

```bash
# --- trên máy tính, trong thư mục sleeksoft:
pg_dump -h localhost -U <user_db_may_tinh> -d dermalosophy --no-owner --no-acl -Fc -f dermalosophy.dump
scp dermalosophy.dump sleekproject@IP-VPS:/home/sleekproject/dermalosophy/sleeksoft/
scp -r upload sleekproject@IP-VPS:/home/sleekproject/dermalosophy/sleeksoft/

# --- trên VPS (thay cho "migrate" ở trên nếu database còn trống):
pg_restore -h localhost -U dermalosophy_user -d dermalosophy --no-owner --no-acl dermalosophy.dump
python manage.py migrate
python manage.py optimize_images          # chuyển ảnh PNG/JPG cũ (nếu có) sang WebP
```

Sau đó (cả 7A và 7B):

```bash
python manage.py collectstatic --noinput
python manage.py test sleekweb            # phải báo: OK

# quyền thư mục ảnh: gunicorn (sleekproject) ghi được, nginx (www-data) đọc được
mkdir -p upload
sudo chown -R sleekproject:www-data upload staticfiles
sudo chmod -R g+rX upload staticfiles

# kiểm tra nginx (user www-data) đọc được file tĩnh và ảnh - phải in ra "OK"
sudo -u www-data test -r staticfiles/dermalosophy/assets/union.svg && echo OK
# nếu KHÔNG in ra OK: cho phép đi qua các thư mục cha rồi kiểm tra lại
sudo chmod o+x /home/sleekproject /home/sleekproject/dermalosophy /home/sleekproject/dermalosophy/sleeksoft
```

---

## 8. Chạy gunicorn bằng systemd

File mẫu nằm trong `deploy/`. Nếu thư mục hoặc user **khác** quy ước ở đầu file, sửa đường dẫn và `User=` trong `deploy/dermalosophy.service` trước.

```bash
cd /home/sleekproject/dermalosophy/sleeksoft
sudo cp deploy/dermalosophy.socket deploy/dermalosophy.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now dermalosophy.socket
sudo systemctl enable --now dermalosophy.service
sudo systemctl status dermalosophy --no-pager      # phải thấy: active (running)
```

Kiểm tra gunicorn trả lời (chưa qua nginx):

```bash
curl -s -o /dev/null -w "%{http_code}\n" --unix-socket /run/dermalosophy.sock -H "Host: TEN-MIEN-CHINH.vn" http://localhost/
# kết quả mong đợi: 200
```

---

## 9. Cấu hình nginx cho 2 tên miền

```bash
sudo cp deploy/nginx-dermalosophy.conf /etc/nginx/sites-available/dermalosophy
sudo sed -i 's/TEN-MIEN-CHINH.vn/dermalosophy.vn/g; s/TEN-MIEN-PHU.vn/dermalosophy.com.vn/g' /etc/nginx/sites-available/dermalosophy
#                     ^ thay "dermalosophy.vn" và "dermalosophy.com.vn" bằng 2 tên miền thật của bạn
sudo ln -s /etc/nginx/sites-available/dermalosophy /etc/nginx/sites-enabled/
sudo nginx -t                    # phải báo: syntax is ok / test is successful
sudo systemctl reload nginx
sudo ufw allow 'Nginx Full'      # nếu VPS bật tường lửa ufw
```

`nginx -t` kiểm tra cả cấu hình của dự án cũ. Chỉ `reload` khi kết quả là "successful", để không làm gián đoạn dự án cũ.

Kiểm tra trên trình duyệt:
- `http://TEN-MIEN-CHINH.vn` → hiện website
- `http://www.TEN-MIEN-CHINH.vn`, `http://TEN-MIEN-PHU.vn`, `http://www.TEN-MIEN-PHU.vn` → tự chuyển về `TEN-MIEN-CHINH.vn`
- Website của **dự án cũ** vẫn chạy bình thường

---

## 10. Bật HTTPS (miễn phí, Let's Encrypt)

Chỉ làm khi cả 4 tên ở mục 1 đã trỏ đúng IP:

```bash
sudo apt install certbot python3-certbot-nginx     # nếu chưa có (dự án cũ có thể đã cài)
sudo certbot --nginx \
  -d TEN-MIEN-CHINH.vn -d www.TEN-MIEN-CHINH.vn \
  -d TEN-MIEN-PHU.vn -d www.TEN-MIEN-PHU.vn
```

Khi certbot hỏi có chuyển HTTP sang HTTPS không, chọn **Redirect**.

Sau khi `https://TEN-MIEN-CHINH.vn` chạy được, bật bảo mật trong `.env`:

```ini
SECURE_COOKIES=True
SECURE_SSL_REDIRECT=True
```

```bash
sudo systemctl restart dermalosophy
python manage.py check --deploy
```

Vài ngày sau, khi chắc chắn HTTPS ổn định, đặt thêm `SECURE_HSTS_SECONDS=31536000` rồi restart. Chứng chỉ tự gia hạn; kiểm tra bằng `sudo certbot renew --dry-run`.

---

## 11. Kiểm tra sau khi deploy

- [ ] `https://TEN-MIEN-CHINH.vn` hiện trang chủ đầy đủ ảnh
- [ ] 3 tên còn lại tự chuyển về `https://TEN-MIEN-CHINH.vn`
- [ ] Mở trang Sản phẩm, 1 trang chi tiết sản phẩm, Kiến thức, Đối tác, Liên hệ
- [ ] `https://TEN-MIEN-CHINH.vn/admin/login` đăng nhập được
- [ ] Trong admin: sửa 1 sản phẩm, tải 1 ảnh PNG, bấm Lưu → thấy thông báo "Đã tự động tối ưu ... sang WebP"
- [ ] Gửi thử form Liên hệ → có trong admin mục Liên hệ và có email báo về
- [ ] Đăng ký email ở footer → có trong admin mục Email đăng ký
- [ ] `https://TEN-MIEN-CHINH.vn/sitemap.xml` và `/robots.txt` mở được
- [ ] **Website dự án cũ vẫn chạy bình thường**
- [ ] Khai báo sitemap với Google Search Console cho tên miền chính

---

## 12. Cập nhật code về sau

```bash
cd /home/sleekproject/dermalosophy && git pull          # hoặc copy file mới lên như mục 3B
source venv/bin/activate && cd sleeksoft
python manage.py deploy_info          # xác nhận đúng dự án
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check
sudo systemctl restart dermalosophy
```

---

## 13. (Tuỳ chọn) Cho cả 2 tên miền cùng hiển thị website

Không khuyến khích vì ảnh hưởng SEO. Nếu vẫn cần, sửa `/etc/nginx/sites-available/dermalosophy`:

1. Xoá khối `server { ... }` của tên miền phụ (khối có `return 301`).
2. Ở khối tên miền chính, thêm tên miền phụ vào `server_name`, và xoá đoạn `if ($host = www...) {...}`:
   ```nginx
   server_name TEN-MIEN-CHINH.vn www.TEN-MIEN-CHINH.vn TEN-MIEN-PHU.vn www.TEN-MIEN-PHU.vn;
   ```
3. Thêm tên miền phụ vào `CSRF_TRUSTED_ORIGINS` trong `.env`:
   ```ini
   CSRF_TRUSTED_ORIGINS=https://TEN-MIEN-CHINH.vn,https://www.TEN-MIEN-CHINH.vn,https://TEN-MIEN-PHU.vn,https://www.TEN-MIEN-PHU.vn
   ```
4. `sudo nginx -t && sudo systemctl reload nginx && sudo systemctl restart dermalosophy`

---

## 14. Xem log và xử lý sự cố

```bash
sudo journalctl -u dermalosophy -n 100 --no-pager      # log Django / gunicorn của dự án này
sudo tail -n 50 /var/log/nginx/dermalosophy.error.log  # log nginx của dự án này
sudo systemctl restart dermalosophy                     # khởi động lại dự án này (không ảnh hưởng dự án cũ)
```

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| **502 Bad Gateway** | gunicorn chưa chạy / sai đường dẫn | `systemctl status dermalosophy`, xem log; kiểm tra đường dẫn trong `dermalosophy.service` |
| **400 Bad Request** | tên miền chưa có trong `ALLOWED_HOSTS` | thêm vào `.env`, restart |
| **403 CSRF** khi đăng nhập / lưu | thiếu `CSRF_TRUSTED_ORIGINS` (https) | thêm tên miền dạng `https://...` vào `.env`, restart |
| Website **không có CSS / ảnh thiết kế** | chưa `collectstatic` hoặc nginx không đọc được | chạy `collectstatic`, làm lại phần quyền ở mục 7 |
| **Không tải ảnh lên được** | thư mục `upload/` không có quyền ghi | `sudo chown -R sleekproject:www-data upload` |
| **413 Request Entity Too Large** | ảnh quá lớn so với giới hạn nginx | tăng `client_max_body_size` trong file nginx |
| Lỗi `.env không phải .env của dự án` | dùng nhầm `.env` | kiểm tra dòng `PROJECT_NAME=dermalosophy` |
| Hiện **website của dự án cũ** khi vào tên miền mới | DNS chưa trỏ đúng / nginx chưa reload | kiểm tra mục 1 và `sudo nginx -t && sudo systemctl reload nginx` |
| Form liên hệ không gửi email | sai mật khẩu Gmail | dùng **App Password** của Gmail; liên hệ vẫn được lưu trong admin |

---

## 15. Sao lưu định kỳ

```bash
cd /home/sleekproject/dermalosophy/sleeksoft
pg_dump -h localhost -U dermalosophy_user -d dermalosophy -Fc -f ~/backup_dermalosophy_$(date +%F).dump
tar -czf ~/backup_upload_$(date +%F).tar.gz upload
```

Tải 2 tệp backup về máy hoặc lưu lên Google Drive định kỳ (ví dụ mỗi tuần).

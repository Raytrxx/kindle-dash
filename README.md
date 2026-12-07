# Kindle Dashboard – Thời tiết · Google Calendar · Google Tasks

Mỗi 30 phút (5:00–23:59 giờ VN), GitHub Actions vẽ một ảnh cho Kindle Paperwhite 4 (mặc định **nằm ngang 1448×1072**, có thể đổi sang dọc) và đăng lên GitHub Pages.
Plugin TRMNL trong KOReader tải ảnh đó về hiển thị. Hoàn toàn miễn phí, không cần máy chạy 24/7.

```
GitHub Actions (30 phút/lần) ──► dashboard.py ──► GitHub Pages
   ├ Open-Meteo (thời tiết, AQI)                    ├ <DASH_TOKEN>/api/display  (JSON)
   └ Apps Script của bạn (Calendar + Tasks)         └ <DASH_TOKEN>/dash.png
                                              Kindle (KOReader + TRMNL) ◄── tải ảnh
```

## Các file

| File | Vai trò |
|---|---|
| `dashboard.py` | Lấy dữ liệu và vẽ ảnh |
| `config.json` | Vị trí, múi giờ, lịch / danh sách task muốn hiện |
| `fonts/` | Be Vietnam Pro (giấy phép OFL) – hiển thị tiếng Việt chuẩn. Workflow tự tải font nếu thư mục trống |
| `.github/workflows/dashboard.yml` | Lịch chạy tự động |
| `apps-script/` | Code dán vào Google Apps Script để đọc Calendar + Tasks |

---

## Bước 1 – Tạo Apps Script đọc Calendar + Tasks (làm 1 lần, ~10 phút)

Apps Script chạy ngay trong tài khoản Google của bạn nên không cần OAuth client, không có token hết hạn.

1. Đăng nhập **đúng tài khoản Google chứa lịch và task** → mở <https://script.google.com> → **New project** → đổi tên thành `Kindle Dash`.
2. **Project Settings** (bánh răng bên trái) → tick **Show "appsscript.json" manifest file in editor**.
3. Quay lại **Editor** (biểu tượng `< >`):
   - Mở `appsscript.json` → xoá hết, dán nội dung file `apps-script/appsscript.json`.
   - Mở `Code.gs` → xoá hết, dán nội dung file `apps-script/Code.gs`.
   - Ở dòng `const KEY = 'DOI_CHUOI_NAY';` thay bằng chuỗi bí mật **chỉ gồm chữ và số**, 24–40 ký tự. Ghi lại chuỗi này.
   - Bấm **Save** (Ctrl+S).
4. Chọn hàm **`test`** trên thanh công cụ → **Run** → **Review permissions** → chọn tài khoản → màn hình *"Google hasn't verified this app"* → **Advanced → Go to Kindle Dash (unsafe)** → **Allow**.
   (Cảnh báo này bình thường vì script do chính bạn viết; quyền chỉ là **đọc** lịch và task.)
   Execution log hiện "Sự kiện: …, task: …" là đọc được dữ liệu.
5. **Deploy → New deployment** → bánh răng cạnh *Select type* → **Web app**:
   - Execute as: **Me**
   - Who has access: **Anyone**
   → **Deploy** → chép **Web app URL** (kết thúc bằng `/exec`).
6. Kiểm tra: mở trên trình duyệt `<Web app URL>?key=<KEY>` → thấy JSON có `events` và `tasks`.

> Sau này nếu sửa `Code.gs`: **Deploy → Manage deployments → ✏️ → Version: New version → Deploy** để URL giữ nguyên.

---

## Bước 2 – Đưa code lên GitHub

1. Tạo repo mới trên GitHub, đặt tên `kindle-dash`, chọn **Public** (GitHub Pages miễn phí yêu cầu repo public; trong repo chỉ có code, không có dữ liệu cá nhân).
2. **Add file → Upload files** → kéo thả `dashboard.py`, `config.json`, `requirements.txt`, `README.md`, `.gitignore`, thư mục `apps-script` (thư mục `fonts` không bắt buộc – workflow tự tải font) → **Commit**.
3. File workflow nằm trong thư mục ẩn nên tạo tay cho chắc: **Add file → Create new file** → gõ tên
   `.github/workflows/dashboard.yml` → dán nội dung file `dashboard.yml` → **Commit**.

### 2.1 Thêm Secrets
**Settings → Secrets and variables → Actions → New repository secret**, tạo 3 secret:

| Tên | Giá trị |
|---|---|
| `APPS_SCRIPT_URL` | Web app URL ở bước 1.5 (…/exec) |
| `APPS_SCRIPT_KEY` | Chuỗi KEY bạn đặt trong `Code.gs` |
| `DASH_TOKEN` | Chuỗi ngẫu nhiên **chỉ gồm chữ và số**, 24–40 ký tự (dùng trình tạo mật khẩu, tắt ký tự đặc biệt). Đây là "mật khẩu" nằm trong đường dẫn ảnh. |

### 2.2 Bật GitHub Pages
**Settings → Pages → Build and deployment → Source: GitHub Actions.**

### 2.3 Chạy thử
**Actions → Kindle dashboard → Run workflow.** Chờ khoảng 1 phút đến khi có dấu ✓ xanh, rồi mở trên trình duyệt:

```
https://<tên-github>.github.io/kindle-dash/<DASH_TOKEN>/dash.png
```

Thấy ảnh dashboard là phía server đã xong.

---

## Bước 3 – Cấu hình Kindle (KOReader + plugin TRMNL)

**Tools → TRMNL Display → Configure TRMNL**

| Mục | Giá trị |
|---|---|
| Base URL | `https://<tên-github>.github.io/kindle-dash/<DASH_TOKEN>` (không có `/` ở cuối) |
| API Key | gõ bất kỳ, ví dụ `github` (plugin bắt buộc có, GitHub Pages không dùng) |
| Refresh Interval | `1800` (30 phút) |
| E-ink refresh type | `Full` nếu thấy bóng mờ, ngược lại để `UI (balanced)` |

Bấm **Fetch screen now** để thử, sau đó:
1. **Tools → More tools → Keep alive**: bật.
2. **Settings → Device → Auto suspend timeout**: tắt.
3. **Tools → TRMNL Display → Enable auto-refresh**, để nguyên màn hình đó.
4. Nếu màn hình khoá Amazon vẫn hiện: **Tools → More tools → Terminal emulator**, chạy
   `lipc-set-prop com.lab126.powerd preventScreenSaver 1` (chạy lại sau mỗi lần khởi động lại Kindle).

### Xoay màn hình (bản nằm ngang)
Plugin vẽ ảnh vừa khít kích thước màn hình hiện tại của KOReader, nên **phải xoay KOReader sang ngang**, nếu không ảnh sẽ bị bóp méo:
- Trong KOReader: **menu trên cùng → bánh răng → Screen → Rotation** → chọn hướng ngang (landscape), rồi mở lại TRMNL Display.
- Nếu không muốn xoay KOReader (hoặc thấy lỗi hiển thị): để KOReader **dọc**, sửa `config.json` thành `"rotate_output": 90`. Script sẽ xoay sẵn ảnh, bạn chỉ cần đặt Kindle nằm ngang. Nếu chữ bị ngược, đổi thành `270`.

Nên cắm sạc nếu đặt Kindle cố định trên bàn.

---

## Tuỳ chỉnh – `config.json`

| Khoá | Ý nghĩa |
|---|---|
| `location_name`, `latitude`, `longitude` | Vị trí thời tiết (mặc định trung tâm Hà Nội) |
| `orientation` | `"landscape"` (ngang, mặc định) hoặc `"portrait"` (dọc) |
| `rotate_output` | `0` khi KOReader đã xoay đúng hướng; `90` hoặc `270` để script tự xoay ảnh (xem Bước 3) |
| `screen` | Kích thước màn hình dọc của máy: `[1072, 1448]` cho Paperwhite 4 |
| `calendar_ids` | Để `[]` = các lịch đang được tick hiện trong Google Calendar. Muốn chỉ định: `["email@gmail.com", "id-lịch-khác@group.calendar.google.com"]` (ID lấy trong Settings của từng lịch) |
| `calendar_days` | Số ngày lịch hiển thị (mặc định 3: hôm nay + 2 ngày tới) |
| `task_lists` | Để `[]` = mọi danh sách. Hoặc ghi tên, ví dụ `["Công việc", "Dashboard"]` |
| `refresh_seconds` | Giá trị gửi cho Kindle khi bật *Use server refresh interval* |

Đổi lịch chạy: sửa dòng `cron` trong `.github/workflows/dashboard.yml` (giờ **UTC** = giờ VN − 7).

Xem trước trên máy tính (cần Python): `pip install -r requirements.txt` rồi
`python dashboard.py --demo --preview preview.png`.

---

## Lưu ý

- **Quyền riêng tư:** ảnh nằm ở đường dẫn công khai nhưng không đoán được (nhờ `DASH_TOKEN`). Ai có đường dẫn đều xem được tên sự kiện và task, nên đừng chia sẻ link. Muốn đổi link: đổi secret `DASH_TOKEN` và cập nhật Base URL trên Kindle. Log Actions chỉ ghi số lượng, không ghi nội dung.
- **Giờ chạy không chính xác tuyệt đối:** lịch chạy của GitHub có thể trễ vài phút đến hơn 10 phút lúc cao điểm.
- **Khi ảnh báo lỗi:** dòng chân trang ghi "Lỗi: lịch, tasks…".
  - *"sai APPS_SCRIPT_KEY"*: KEY trong `Code.gs` và secret không khớp.
  - *"không trả JSON"*: Web app chưa để *Who has access: Anyone*, hoặc URL sai.
  - *"Tasks is not defined"*: chưa dán đúng `appsscript.json` (thiếu dịch vụ Tasks).
- **Giữ jailbreak:** tránh để Kindle tự cập nhật firmware (bật chế độ máy bay khi không cần Wi-Fi ngoài KOReader).

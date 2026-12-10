# Cloudflare Tunnel cho Media2API (chỉ `/v1` và `/health`)

Dùng khi một agent chạy trong sandbox chỉ ra được cổng 443 (ví dụ `HTTP 403: Port 8000 not allowed for HTTP`) và bạn muốn nó gọi gateway mà không phải copy-paste. Tunnel nối `https://flow.<domain-của-bạn>` tới `localhost:8000` trên máy chạy gateway.

## Cái gì ra Internet

Luật `path` trong cấu hình tunnel chỉ chuyển tiếp `^/(v1/|health$)`. Còn lại trả 404 ngay tại `cloudflared`, không tới gateway.

| Đường dẫn | Qua tunnel | Ghi chú |
|---|---|---|
| `/v1/models`, `/v1/jobs`, `/v1/chat/completions` | có | Cần API key |
| `/health` | có | Công khai; lộ số tài khoản, số tài khoản sắp hết hạn, kiểu captcha |
| `/manage`, `/login`, `/api/*`, `/static/*` | không | Trang quản trị và API quản trị |
| `/tmp/*` | không | File kết quả đã cache (xem "Giới hạn") |
| `/v1beta/*` | không | Giao thức Gemini; script media2api không dùng |

Đã kiểm bằng `cloudflared tunnel ingress rule <url>` (không cần tài khoản): `/v1/*` và `/health` khớp luật 0; `/manage`, `/login`, `/api/tokens`, `/tmp/x.png`, `/v1beta/models`, `/healthz`, `/v1` (không có dấu `/` cuối) và `/` khớp luật 404. Luật path chỉ so chuỗi, nên `/v1/../manage` vẫn khớp luật 0; gateway trả 404 cho mọi dạng traversal đã thử (`/v1/../manage`, `/v1/%2e%2e/manage`, `/v1/..%2fmanage`, `/v1/../api/tokens`), và mọi endpoint `/v1` đều đòi API key.

## Dựng tunnel

```bash
brew install cloudflared
cloudflared tunnel login                         # mở trình duyệt; chọn ĐÚNG zone chứa hostname (chứng chỉ gắn với một zone)
cloudflared tunnel create media2api             # in ra <TUNNEL_ID>
cloudflared tunnel route dns media2api flow.<domain-của-bạn>   # xem dòng "Added CNAME ..." phải đúng hostname; nếu thấy hostname.<zone-khác> thì đã chọn nhầm zone: xoá bản ghi đó và tạo tay CNAME trong đúng zone trỏ tới <TUNNEL_ID>.cfargotunnel.com (Proxied)
cp docs/cloudflared.example.yml ~/.cloudflared/config.yml   # sửa <TUNNEL_ID>, <USER>, hostname
cloudflared tunnel ingress validate
cloudflared tunnel run media2api                # thử chạy; Ctrl+C để dừng
cloudflared service install                      # LaunchAgent của người dùng (không sudo); chỉ chạy khi đã đăng nhập máy
# Plist sinh ra thiếu tham số: thêm "tunnel", "run", "media2api" vào ProgramArguments của
# ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist, rồi launchctl bootout/bootstrap lại.
```

Tên tunnel chỉ là nhãn. `cloudflared` không có lệnh đổi tên một tunnel đã tạo; tunnel dựng trước khi dự án đổi tên vẫn có thể tên `flow2api` và chạy bình thường (thay `media2api` bằng tên đó trong các lệnh trên).

Dùng tunnel có tên và domain cố định. Quick tunnel `trycloudflare.com` đổi URL mỗi lần chạy lại.

Kiểm tra từ bên ngoài: `curl https://flow.<domain>/health` ra JSON; `curl -i https://flow.<domain>/manage` ra 404.

## Key riêng cho agent

Qua tunnel, API key là thứ duy nhất chặn người lạ gen tốn credit. Trong trang quản trị tạo một key riêng cho agent, đặt hạn mức credit tháng thấp, và thu hồi riêng khi cần. Đổi mật khẩu admin sang mật khẩu mạnh, vì dù `/manage` bị chặn ở tunnel nó vẫn mở ở `localhost:8000`.

## Cấu hình phía client

`~/.config/media2api/env` (quyền 600) của môi trường chạy agent (file cũ `~/.config/flow2api/env` và tiền tố `FLOW2API_` vẫn được đọc khi chưa có bản mới):

```
MEDIA2API_BASE_URL=https://flow.<domain-của-bạn>
MEDIA2API_API_KEY=<key riêng của agent>
```

Nếu bạn đặt thêm Cloudflare Access (service token) trước hostname này, thêm:

```
MEDIA2API_EXTRA_HEADERS=CF-Access-Client-Id: <id>; CF-Access-Client-Secret: <secret>
```

Script gửi các header này tới gateway ở mọi request, che giá trị trong thông báo lỗi, không in ra, và không mang chúng sang host khác khi bị chuyển hướng. `media2api.py check` chỉ in tên header. Không đặt `Authorization`, `Host`, `Content-*`, `Accept` ở đây (script từ chối).

## Giới hạn

- **File kết quả:** tunnel không chuyển `/tmp/*`. Khi cache của gateway tắt (`cache_enabled = 0`, trạng thái máy này), gateway trả liên kết ảnh chính thức của Flow (domain của Google), nên sandbox của agent phải tải được domain đó; tunnel không liên quan. Khi bật cache, script tải file từ `https://flow.<domain>/tmp/...` và sẽ nhận 404; lúc đó phải thêm `/tmp/` vào luật path (file có tên ngẫu nhiên, không đòi key). Chưa kiểm đường tải kết quả từ sandbox với một lần gen thật (tốn credit).
- **User-Agent:** Cloudflare chặn User-Agent mặc định của Python (`Python-urllib`, lỗi 1010, HTTP 403) trước khi request tới gateway. Script media2api gửi `media2api-client/1.0`; client khác (curl, SDK, script tự viết) có thể cần tự đặt User-Agent. Lỗi này do Cloudflare sinh ra, không phải do key.
- **Timeout:** Cloudflare cắt kết nối proxy sau khoảng 100 giây không có dữ liệu (lỗi 524). Script dùng job API và poll nên video dài vẫn ổn; luồng stream cũ trên `/v1/chat/completions` có thể bị cắt.
- **`X-Forwarded-*`:** gateway chưa được cấu hình tin proxy; URL dựng từ `Host`. Không ảnh hưởng `/v1`.

## Gỡ

```bash
cloudflared service uninstall
cloudflared tunnel delete media2api
```
Rồi xoá bản ghi CNAME `flow` trong DNS của Cloudflare.

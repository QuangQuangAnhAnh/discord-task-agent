# discord-task-agent

**Bị tag ở Discord → agent tự xử lý → bạn duyệt bằng ❤️ → giao lại + tag người nhờ.**

Một khung (framework) để ai cũng dựng được "trợ lý cá nhân" trên Discord: người khác tag bạn kèm 1 yêu cầu, agent tự làm ra bản xem trước, DM cho bạn duyệt, bạn thả ❤️ là nó giao kết quả về đúng chỗ + tag đúng người.

Phần **"làm gì với yêu cầu"** được tách thành **plugin** — ai có nhu cầu gì thì tự viết plugin ráp vào. Khung lo hết phần Discord.

---

## Luồng hoạt động

```
  Người order @tag bạn ở channel  ─┐
                                   │  (listener nghe)
        ┌──────────────────────────┘
        ▼
   [intake]  ──►  plugin.process(req)  ──►  DM CHỦ: bản xem trước + ❤️
                     (làm bản preview)                 │
                                                       │ bạn thả ❤️ duyệt
                                                       ▼
                                          plugin.deliver(req, preview)
                                                (làm thật: up/ghi...)
                                                       │
                                                       ▼
                                   post kết quả về channel + tag người order
```

- **Chỉ 🚀 khi có yêu cầu** (không tự động trả lời lung tung).
- **Bạn luôn là người duyệt cuối** (❤️) trước khi bất cứ gì được giao/đăng.

---

## Kiến trúc

2 tiến trình + 1 hàng đợi file (không cần DB):

| Thành phần | Vai trò | Token |
|---|---|---|
| `agent/listener.py` | Nghe channel, bắt @tag → `intake`; post kết quả trả về channel | Tài khoản đi nghe (selfbot **hoặc** bot) |
| `agent/bot.py` | Nạp plugin, DM bạn duyệt, bắt ❤️, chạy `process`/`deliver` | 1 bot Discord thường |
| `data/` | Hàng đợi: `intake → awaiting → outbound → done` | — |
| `plugins/…` | **Việc của bạn** — implement `Handler` | — |

> Vì sao 2 tiến trình? Listener nghe/đăng **ngay trong channel bạn có mặt** (bằng acc bạn), còn bot lo DM + nút duyệt. Chúng nói chuyện qua thư mục `data/`.

---

## Điểm "ráp vào" — viết plugin của bạn

Chỉ cần 1 class kế thừa `Handler` với **2 hàm** (`agent/plugin.py`):

```python
from agent.plugin import Handler, Request, Preview, Result

class MyHandler(Handler):
    def process(self, req: Request) -> Preview:
        # req.text, req.requester_name, req.channel_name ...
        # làm bản xem trước (gọi API, tạo file...) rồi trả về:
        return Preview(summary="tôi định làm thế này...", files=["out.png"], data={...})

    def deliver(self, req: Request, preview: Preview) -> Result:
        # sau khi CHỦ thả ❤️ → làm thật (upload, ghi sheet...) rồi trả nội dung post:
        return Result(message="xong rồi nhé", files=[])
```

`Request / Preview / Result` là các dataclass thuần Python — **plugin không cần biết gì về Discord**.

Bật plugin trong `.env`:
```
PLUGIN=plugins.my_plugin.handler        # hoặc  plugins.my_plugin.handler:MyHandler
```

Ví dụ có sẵn:
- `plugins/echo/handler.py` — tối giản, chạy ngay, không phụ thuộc gì. **Copy cái này để bắt đầu.**
- `plugins/content_order/handler.py` — ví dụ nâng cao (gen thumbnail/video → CMS → Google Sheet), có chú thích `# TODO` chỗ cắm API + key riêng.

---

## Cài đặt & chạy

**1. Tạo bot "bộ não"** tại https://discord.com/developers/applications → Bot → Reset Token → copy.
Mời bot vào server của bạn (chỉ cần quyền gửi/đọc + reactions). Bật Developer Mode để lấy `OWNER_ID` (User ID của bạn).

**2. Cấu hình**
```bash
cp .env.example .env      # rồi điền BOT_TOKEN, OWNER_ID, LISTENER_TOKEN, WATCH_CHANNELS, PLUGIN
```

**3. Cài (2 venv riêng vì discord.py và discord.py-self trùng tên `discord`)**
```bash
# venv cho bot
python -m venv .venv-bot && . .venv-bot/Scripts/activate && pip install -r requirements-bot.txt

# venv cho listener
python -m venv .venv-listener && . .venv-listener/Scripts/activate && pip install -r requirements-listener.txt
```

**4. Chạy (2 cửa sổ)**
```bash
.venv-bot/Scripts/python -m agent.bot
.venv-listener/Scripts/python -m agent.listener
```

Xong. Nhờ ai đó tag bạn ở channel đã khai báo → bạn sẽ nhận DM bản xem trước → thả ❤️ → kết quả được giao.

---

## ⚠️ Về selfbot

`LISTENER_IS_SELFBOT=true` chạy listener bằng **tài khoản cá nhân của bạn** (thư viện `discord.py-self`). Điều này **vi phạm Điều khoản Discord**, có rủi ro **khoá tài khoản** — chỉ chạy local, tự chịu trách nhiệm.

An toàn hơn: đặt `LISTENER_IS_SELFBOT=false` và dùng **1 bot thường** làm listener (add vào server, người ta tag bot). Khi đó bắt tag theo chính bot listener — chỉnh `OWNER_ID`/logic tuỳ nhu cầu.

---

## Bảo mật
- Mọi khoá/token đọc từ `.env` — **không hardcode**. `.env` đã bị `.gitignore`.
- `data/` chứa nội dung yêu cầu → cũng bị `.gitignore`.

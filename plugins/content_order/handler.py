"""
Plugin VÍ DỤ NÂNG CAO (tham khảo) — "content order": người order tag ở channel app,
agent gen thumbnail/video → chủ duyệt → đẩy lên CMS + ghi Google Sheet + báo người order.

Đây là SKELETON minh hoạ CÁCH RÁP 1 pipeline nặng vào framework (đúng use-case gốc của tác giả).
Phần gọi API thật (fal.ai gen, CMS import, Google Sheet) để trống có chú thích `# TODO` —
bạn cắm code + key riêng (qua .env) vào. KHÔNG có secret nào trong file này.

Bật: .env -> PLUGIN=plugins.content_order.handler
Cần thêm biến .env riêng cho plugin: FAL_KEY, CMS_EMAIL, CMS_PASSWORD, SHEET_ID, ORDER_WRITEBACK_URL...
"""
from __future__ import annotations

import os
import re

from agent.plugin import Handler, Request, Preview, Result

UPDATE_KW = ("update", "content", "style", "thumbnail", "gen", "tạo", "làm")


class ContentOrderHandler(Handler):
    name = "content_order"

    def should_handle(self, req: Request) -> bool:
        return any(k in req.text.lower() for k in UPDATE_KW)

    # ---- BƯỚC 1: gen preview để chủ duyệt -----------------------------------
    def process(self, req: Request) -> Preview:
        info = self._parse(req)
        if not info["rows"] and not info["count"]:
            return Preview(ok=False, error="Không đọc được số dòng/số lượng từ yêu cầu.")

        gen_files = []
        try:
            # TODO cắm code gen thật của bạn:
            #   1) đọc Google Sheet (SHEET_ID) lấy ref/prompt các dòng info["rows"]
            #   2) tải Link REF (ảnh/Drive/reel) — video thì trích frame
            #   3) gen: fal gpt-image-2 (ảnh) / kling motion-control (video) với os.environ["FAL_KEY"]
            #   4) ghép banner + thu poster; gen_files = [banner.png, *mp4...]
            #   (bản gốc: order_reader / order_gen / banner_util)
            summary = (f"App `{info['app']}` · {len(info['rows']) or info['count']} style — "
                       f"đã gen xong, xem file đính kèm.")
            return Preview(summary=summary, files=gen_files,
                           data={"app": info["app"], "rows": info["rows"], "pron": info["pron"]})
        except Exception as e:
            return Preview(ok=False, error=str(e)[:200])

    # ---- BƯỚC 2: chủ đã ❤️ → up CMS + ghi sheet + soạn tin báo người order ----
    def deliver(self, req: Request, preview: Preview) -> Result:
        try:
            # TODO cắm code giao thật:
            #   1) upload asset → CMS media; tạo style (import app mode=update) với CMS_EMAIL/PASSWORD
            #   2) ghi link + trạng thái "delivered" lên Google Sheet (ORDER_WRITEBACK_URL)
            #   (bản gốc: order_cms / webhook n8n)
            pron = preview.data.get("pron")            # 'em' | 'chi' | ''
            reply = "anh" if pron == "em" else "em"     # xưng hô ngược lại người order
            return Result(message=f"check hộ {reply} content nhá")
        except Exception as e:
            return Result(ok=False, error=str(e)[:200])

    # ---- parse yêu cầu -------------------------------------------------------
    @staticmethod
    def _parse(req: Request) -> dict:
        t = req.text.lower()
        m = re.search(r"aap\s*0*?(\d{3})", req.channel_name.lower() + " " + t)
        app = f"AAP{m.group(1)}" if m else ""
        rows = []
        rng = re.search(r"(?:d[òo]ng|t[ừu]|style|row)\s*(\d+)\s*(?:->|-|đến|to)\s*(\d+)", t)
        if rng:
            a, b = int(rng.group(1)), int(rng.group(2))
            rows = list(range(min(a, b), max(a, b) + 1))
        cnt = int((re.search(r"(\d+)\s*style", t) or [0, 0])[1]) if re.search(r"(\d+)\s*style", t) else 0
        pron = "em" if re.search(r"\b(giúp em|cho em|em cần|của em|em nhờ)\b", t) else \
               ("chi" if "chị" in t else "")
        return {"app": app, "rows": rows, "count": cnt, "pron": pron}

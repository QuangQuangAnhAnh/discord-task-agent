"""
Plugin interface — TRÁI TIM của framework.

Ai có nhu cầu gì thì viết 1 class kế thừa `Handler`, cài 2 hàm:
  - process(req)  -> Preview        : nhận yêu cầu → làm ra bản xem trước để chủ DUYỆT
  - deliver(req, preview) -> Result  : sau khi chủ ❤️ duyệt → làm thật + trả nội dung post lại

Framework lo hết phần còn lại (nghe Discord, gom yêu cầu, DM chủ duyệt, post trả người order).
Plugin KHÔNG cần biết gì về Discord.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass, field


@dataclass
class Request:
    """1 yêu cầu đến từ Discord (ai đó tag bạn ở channel)."""
    id: str                      # id duy nhất
    text: str                    # nội dung tin nhắn yêu cầu
    requester_id: int            # Discord user id người order
    requester_name: str          # tên người order
    channel_id: int              # channel xảy ra
    channel_name: str
    jump_url: str = ""           # link tới tin gốc
    extra: dict = field(default_factory=dict)  # plugin tự parse thêm (rows, category...)


@dataclass
class Preview:
    """Bản xem trước gửi cho CHỦ duyệt (❤️)."""
    summary: str                 # text mô tả (hiện trong DM)
    files: list = field(default_factory=list)   # path file đính kèm (ảnh/video) để chủ xem
    data: dict = field(default_factory=dict)     # dữ liệu chuyển sang bước deliver
    ok: bool = True              # False = process fail (báo chủ, không cho duyệt)
    error: str = ""


@dataclass
class Result:
    """Kết quả sau khi chủ duyệt — framework post về channel, tag người order."""
    message: str                 # text post (framework tự thêm <@người_order> phía trước)
    files: list = field(default_factory=list)    # file đính kèm khi post trả
    ok: bool = True
    error: str = ""


class Handler:
    """Kế thừa class này để làm plugin của riêng bạn."""

    #: tên hiển thị
    name: str = "handler"

    def should_handle(self, req: Request) -> bool:
        """Có nhận yêu cầu này không? (mặc định: nhận hết). Override để lọc theo keyword..."""
        return True

    def process(self, req: Request) -> Preview:
        """Xử lý yêu cầu → tạo Preview để chủ duyệt. BẮT BUỘC override."""
        raise NotImplementedError

    def deliver(self, req: Request, preview: Preview) -> Result:
        """Sau khi chủ ❤️ → làm thật + trả nội dung post. BẮT BUỘC override."""
        raise NotImplementedError


def load_handler(dotted: str) -> Handler:
    """Nạp plugin từ đường dẫn 'package.module:ClassName' hoặc 'package.module' (tìm class Handler con)."""
    mod_path, _, cls_name = dotted.partition(":")
    mod = importlib.import_module(mod_path)
    if cls_name:
        return getattr(mod, cls_name)()
    # không chỉ định class → tìm subclass Handler đầu tiên trong module
    for v in vars(mod).values():
        if isinstance(v, type) and issubclass(v, Handler) and v is not Handler:
            return v()
    raise ValueError(f"Không tìm thấy Handler trong {mod_path}")

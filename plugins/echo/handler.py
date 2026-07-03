"""
Plugin VÍ DỤ tối giản — không phụ thuộc gì ngoài framework.
Copy thư mục này thành plugin của bạn, sửa 2 hàm process() + deliver().

Bật plugin này: đặt trong .env  ->  PLUGIN=plugins.echo.handler
"""
from agent.plugin import Handler, Request, Preview, Result


class EchoHandler(Handler):
    name = "echo"

    # (tuỳ chọn) lọc yêu cầu nào mới nhận. Mặc định nhận hết.
    def should_handle(self, req: Request) -> bool:
        return True

    # BƯỚC 1: nhận yêu cầu → làm ra bản xem trước cho CHỦ duyệt.
    #   Ở plugin thật: gọi API gen ảnh/video, tạo file, dựng banner... rồi trả Preview.
    def process(self, req: Request) -> Preview:
        return Preview(
            summary=f"(echo) Mình sẽ gửi lại nguyên văn yêu cầu này cho người order.",
            files=[],                       # nếu có ảnh/video xem trước → list path ở đây
            data={"text": req.text},        # dữ liệu chuyển sang bước deliver
        )

    # BƯỚC 2: sau khi CHỦ thả ❤️ duyệt → làm THẬT + trả nội dung post lại channel.
    #   Ở plugin thật: upload S3/CMS, ghi Google Sheet, ... rồi trả Result.
    def deliver(self, req: Request, preview: Preview) -> Result:
        return Result(
            message=f"đã xử lý xong yêu cầu của bạn: “{preview.data.get('text', '')}” ✅",
            files=[],                       # file gửi kèm khi post trả (nếu có)
        )

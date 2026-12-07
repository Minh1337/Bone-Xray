# OpenRouter trả phí cho chat chữ và ảnh

Cấu hình mặc định mới dùng [Google Gemini API](GEMINI_CHATBOT_SETUP_VI.md). Nếu chọn tuyến OpenRouter bằng tay, BoneScope có thể dùng Gemini 3.5 Flash-Lite hoặc Gemini 3.1 Flash-Lite để trò chuyện, tạo bản nháp theo tài liệu và mô tả ảnh. Model hỗ trợ ảnh đầu vào và gọi công cụ tra cứu cục bộ. Mỗi lần gọi AI chỉ gửi yêu cầu tới model này. Chế độ **Tra cứu cục bộ** chạy trên máy và không phát sinh phí OpenRouter.

OpenRouter tính phí theo token. Ảnh cũng được tính vào đầu vào. Xem [bảng giá của model](https://openrouter.ai/google/gemini-3.5-flash-lite) và [chi phí thực tế](https://openrouter.ai/activity).

## Thiết lập

1. Tạo API key tại [OpenRouter](https://openrouter.ai/settings/keys) và kiểm tra tín dụng của tài khoản.
2. Sao chép `.env.example` thành `.env`, điền API key trên máy và lưu cấu hình dưới đây.

~~~dotenv
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=your-key-here
OPENROUTER_MODEL=google/gemini-3.5-flash-lite
OPENROUTER_VISION_MODEL=google/gemini-3.5-flash-lite
OPENROUTER_TIMEOUT_SECONDS=35
OPENROUTER_MAX_OUTPUT_TOKENS=1600
~~~

3. Có thể đổi cả hai ID model thành `google/gemini-3.1-flash-lite` để giảm chi phí. Khởi động lại máy chủ BoneScope và tải lại trang. Nhãn giao diện hiển thị **OpenRouter · Gemini 3.5 Flash-Lite**.

Luồng chat ảnh gửi ảnh và nội dung câu hỏi tới OpenRouter. Ảnh không lưu vào SQLite. Phân loại bằng Swin chạy trên máy. Khi yêu cầu AI giải thích kết quả Swin, ứng dụng gửi bản tóm tắt do máy chủ tạo.

| Mã lỗi | Cách xử lý |
| --- | --- |
| `openrouter_key_missing` | Điền `OPENROUTER_API_KEY` và khởi động lại. |
| `openrouter_credits` | Kiểm tra tín dụng và giới hạn chi tiêu của API key. |
| `openrouter_config_invalid` | Đối chiếu ID model và các giới hạn trong `.env.example`. |
| `openrouter_rate_limit` | Thử lại sau khoảng chờ hiển thị hoặc kiểm tra hạn mức. |
| `openrouter_relay_unavailable` | OpenRouter chưa chuyển tiếp được yêu cầu. Thử lại sau hoặc xem [trang trạng thái](https://status.openrouter.ai/). |
| `openrouter_timeout` | Thử câu hỏi ngắn hơn hoặc thử lại sau. |

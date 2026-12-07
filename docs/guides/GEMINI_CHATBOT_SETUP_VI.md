# Google Gemini API cho BoneScope

BoneScope gọi trực tiếp Google Gemini API. Với `GEMINI_MODEL_STRATEGY=random` (xoay ngẫu nhiên) hoặc `priority` (ưu tiên theo thứ tự), mặc định hệ thống dùng nhóm Flash-Lite hạn mức cao và chi phí thấp (`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`) để tận dụng RPD lớn trên tầng miễn phí và giá thấp nhất khi bật thanh toán. Khi một model trả lỗi **429** (hết hạn mức), **503** (quá tải tạm thời) hoặc **504** (quá thời gian chờ), BoneScope tự động chuyển ngay sang model còn dùng được trong `GEMINI_MODEL_POOL` ngay trong lượt hiện tại và tạm đưa model lỗi vào trạng thái nghỉ (`Retry-After` hoặc 60–120 giây).

Các model được phép dùng cho Gemini API gồm: `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3.5-flash`, `gemini-3.6-flash`, `gemini-3.7-flash` và `gemini-3.8-flash`. Có thể tùy biến danh sách dự phòng qua `GEMINI_MODEL_POOL` (phân tách bằng dấu phẩy), hoặc đặt `GEMINI_MODEL_STRATEGY=fixed` để chỉ dùng cố định `GEMINI_MODEL` (chat chữ) và `GEMINI_VISION_MODEL` (chat ảnh). BoneScope mặc định dùng Standard để giảm thời gian chờ; `GEMINI_SERVICE_TIER=flex` chọn tuyến Flex để giảm chi phí nếu chấp nhận thời gian phản hồi thay đổi. Hạn mức và thanh toán thực tế do dự án Google quyết định. Xem [giá của model](https://aistudio.google.com/docs/pricing) và [cách hoạt động của Flex](https://aistudio.google.com/docs/flex-inference).

Sao chép `.env.example` thành `.env` nếu chưa có. Dùng API key từ [Google AI Studio](https://aistudio.google.com/api-keys).

~~~dotenv
LLM_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_VISION_MODEL=gemini-3.5-flash-lite
GEMINI_SERVICE_TIER=standard
GEMINI_MODEL_STRATEGY=random
GEMINI_MODEL_POOL=gemini-3.5-flash-lite,gemini-3.1-flash-lite
GEMINI_TIMEOUT_SECONDS=35
GEMINI_MAX_OUTPUT_TOKENS=1600
~~~

Giữ API key trong `.env` trên máy. Sau khi lưu, khởi động lại BoneScope và tải lại trang.

Chế độ **Tra cứu cục bộ** và luồng phân loại Swin chạy trên máy. Khi hỏi AI theo tài liệu, các đoạn liên quan được gửi tới Google để soạn bản nháp. Khi đính kèm ảnh vào chat, ảnh và câu hỏi được gửi tới Google. Dùng ảnh học tập mà bạn có quyền chia sẻ.

| Mã lỗi | Cách xử lý |
| --- | --- |
| `gemini_key_missing` hoặc `gemini_auth` | Kiểm tra `GEMINI_API_KEY` trong `.env` rồi khởi động lại. |
| `gemini_permission` hoặc `gemini_credits` | Kiểm tra quyền API, thanh toán và tín dụng của dự án Google. |
| `gemini_rate_limit` hoặc `gemini_timeout` | Kiểm tra hạn mức dự án hoặc thử lại sau. Nếu đang dùng Flex, có thể chọn Standard. |

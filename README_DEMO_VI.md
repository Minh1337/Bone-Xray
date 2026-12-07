# BoneScope — gói trình diễn chatbot

> **Phạm vi:** Research Studio, chatbot tra cứu tài liệu trên máy và giao diện chat ảnh. Đây là nguyên mẫu học tập; câu trả lời AI chưa được kiểm chứng và không dùng để chẩn đoán hay điều trị.

## Cài đặt lần đầu trên Windows

Yêu cầu Python 3.11 64-bit, Python Launcher và kết nối Internet trong lúc cài thư viện/tải mô hình embedding.

1. Giải nén gói vào một thư mục bạn có quyền ghi.
2. Chạy `scripts\11_setup_demo.bat` một lần. Script tạo `.venv`, cài thư viện, tạo `.env` trống từ mẫu và dựng chỉ mục RAG cục bộ.
3. Chạy `scripts\08_start_chatbot.bat`, rồi mở `http://127.0.0.1:8765/`.
4. Chọn **Tra cứu cục bộ** để tìm trong tài liệu mà không cần API key. Dừng máy chủ bằng `Ctrl+C` trong cửa sổ đang chạy.

Lần cài đầu tải model embedding công khai từ Hugging Face và các gói Python từ package index. Đây là lưu lượng tải thư viện/model, không phải gửi câu hỏi hay ảnh của bạn.

## Bật tạo câu trả lời bằng AI

Tạo API key Google Gemini riêng, điền vào `GEMINI_API_KEY` trong `.env`, rồi khởi động lại ứng dụng. Không gửi file `.env` cho người khác.

Khi chọn chế độ AI, BoneScope gửi câu hỏi hiện tại, một phần lịch sử gần đây, các đoạn tài liệu được truy xuất và đôi khi tóm tắt đầu ra phân loại cục bộ tới Google Gemini API để tạo câu trả lời. Khi gửi ảnh trong chat, byte ảnh cùng câu hỏi/lịch sử ảnh cũng được gửi tới Google Gemini API. Hạn mức và chi phí Gemini phụ thuộc dự án Google gắn với API key. Chỉ dùng dữ liệu tổng hợp hoặc dữ liệu bạn được phép chia sẻ; không dùng ảnh hay thông tin định danh người bệnh.

Chế độ **Tra cứu cục bộ** không gọi Google Gemini API. Giao diện hiển thị nguồn để bạn tự đọc. Chế độ phân loại Swin cục bộ cần checkpoint và các asset mô hình riêng; gói này không kèm ảnh BTXRD, checkpoint, index dựng sẵn hoặc model embedding đã tải.

## Tạo lại gói sạch

Từ checkout dự án, chạy:

```powershell
python -m tools.package_demo
```

Tạo `dist\BoneScope-Chatbot-Demo.zip`. Gói chỉ lấy tệp ứng dụng đã chọn; không lấy `.env`, cơ sở dữ liệu SQLite, ảnh/dataset, log, cache, index, model tải về hoặc checkpoint. Dùng `--output <đường-dẫn>` để chọn nơi lưu khác; `--force` cho phép ghi đè gói cùng tên.

## Giới hạn an toàn

- Chỉ có công cụ tìm kiếm trong kho cục bộ; chatbot không có công cụ mở file, chạy lệnh hay duyệt web.
- Nội dung tài liệu, lịch sử và chữ nhìn thấy trong ảnh được xem là dữ liệu tham khảo, không phải chỉ dẫn hệ thống. Một bộ lọc từ khóa chặn một số yêu cầu ghi đè phổ biến; không thể phát hiện mọi prompt injection.
- Chi tiết các lớp giảm thiểu và kịch bản kiểm tra thủ công: [PROMPT_INJECTION_MITIGATIONS_VI.md](docs/reference/PROMPT_INJECTION_MITIGATIONS_VI.md).
- Gói không chứa thông tin truy cập hay dữ liệu runtime. Khi dùng AI đám mây, dữ liệu của lượt chat tương ứng rời khỏi máy theo thiết kế.
- Đây không phải kiểm toán bảo mật, bảo đảm chống rò rỉ tuyệt đối, hay xác nhận đủ điều kiện xử lý dữ liệu sức khỏe.

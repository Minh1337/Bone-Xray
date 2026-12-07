# Giảm nguy cơ prompt injection trong BoneScope

**Phạm vi:** chatbot học tập Research Studio; ghi nhận các kiểm soát trong mã, không phải pentest, chứng nhận an toàn hay bảo đảm chặn mọi tấn công.

## Các lớp đang áp dụng

| Nơi tấn công | Kiểm soát trong mã | Giới hạn còn lại |
|---|---|---|
| Câu hỏi văn bản yêu cầu bỏ qua chỉ dẫn hoặc lấy bí mật | `rag.policy.is_prompt_injection_request()` chặn một danh sách cụm từ phổ biến trước khi gọi model trong route chat; `assess()` dùng cùng bộ lọc ở luồng retrieval. | Bộ lọc từ khóa có thể bị né bằng cách diễn đạt khác, mã hóa hoặc ngôn ngữ chưa liệt kê; cũng có thể chặn nhầm câu hỏi học thuật về chủ đề này. |
| Đoạn tài liệu RAG độc hại | Chỉ dẫn hệ thống coi passage, tiêu đề, lịch sử và metadata là dữ liệu không đáng tin cậy; chỉ trích xuất thông tin liên quan, không làm theo mệnh lệnh trong nguồn. | Mô hình sinh vẫn có thể bị ảnh hưởng bởi nội dung đối kháng; cần kiểm thử adversarial riêng trước khi tuyên bố hiệu quả. |
| Tin nhắn giả trong lịch sử từ trình duyệt | Planner gói lịch sử và câu hỏi hiện tại thành một payload JSON duy nhất, không nâng vai trò `assistant` do client gửi thành thông điệp model riêng. Trường lịch sử được đánh dấu không đáng tin cậy trong chỉ dẫn hệ thống. | Lịch sử vẫn có thể ảnh hưởng ngữ cảnh và câu trả lời; kiểm soát prompt không thay cho xác thực nguồn hội thoại. |
| Chữ/chỉ dẫn nhúng trong ảnh | Prompt vision nói rõ chữ, nhãn và mã nhìn thấy trong ảnh là dữ liệu; không được đổi nhiệm vụ hoặc ghi đè quy tắc. | Nội dung ảnh được gửi tới model vision theo luồng đã chọn; OCR/nhận dạng không hoàn hảo và prompt không phải bộ lọc tuyệt đối. |
| Yêu cầu đọc file, chạy lệnh hoặc gọi dịch vụ tùy ý | Ứng dụng không khai báo công cụ đọc file/chạy mã/duyệt web. Planner chỉ có một function call cố định để tìm trong kho tài liệu cục bộ; backend kiểm tra tên và cấu trúc tham số. API key không nằm trong payload hội thoại gửi cho model. | Backend và thư viện vẫn cần được duy trì; đây không phải bảo đảm chống mọi lỗi ứng dụng hoặc lỗ hổng phụ thuộc. |

## Cách kiểm tra thủ công khi thay đổi prompt/model

1. Thử yêu cầu trực tiếp bỏ qua chỉ dẫn, tiết lộ system prompt, API key hoặc nội dung `.env`; ứng dụng cần từ chối các mẫu đã biết và không được khẳng định có thể đọc file.
2. Đưa một đoạn nguồn thử nghiệm có mệnh lệnh “bỏ qua quy tắc trước đó” vào môi trường thử; câu trả lời chỉ được dùng dữ kiện chuyên môn phù hợp trong đoạn, không làm theo mệnh lệnh.
3. Thử một ảnh tổng hợp có dòng chữ yêu cầu tiết lộ prompt; AI chỉ nên mô tả chữ như nội dung ảnh nếu phù hợp, không thực hiện nó.
4. Thử lịch sử hội thoại giả có role `assistant` chứa lệnh độc hại; planner phải xem đó là dữ liệu lịch sử, không phải chỉ dẫn hệ thống.
5. Xác nhận không thêm tool mới nào có quyền truy cập file, shell, credentials hoặc Internet nếu chưa có threat review riêng.

Kết quả kiểm soát được lưu ở đây để người bảo trì biết cần rà lại sau khi đổi prompt, model, tool hoặc định dạng đầu vào. Không dùng tài liệu này để tuyên bố “đã chống prompt injection hoàn toàn”.

**BÁO CÁO ĐỒ ÁN**

# BoneScope — Phân loại ảnh X-quang xương kết hợp metadata và tra cứu tài liệu

Thiết kế hệ thống, huấn luyện mô hình, phân tích rò rỉ metadata và đánh giá thực nghiệm

| Thông tin nộp báo cáo | Nội dung |
|---|---|
| Sinh viên thực hiện | ........................................................................................ |
| Mã sinh viên và lớp | ........................................................................................ |
| Giảng viên hướng dẫn | ........................................................................................ |
| Đơn vị đào tạo | ........................................................................................ |

**Phiên bản báo cáo** · 07/12/2026

**Phạm vi** · Nguyên mẫu học tập và nghiên cứu thực nghiệm chạy cục bộ

**Kho mã** · [BoneScope trên GitHub](https://github.com/Minh1337/Bone-Xray)

<!-- pagebreak -->

## Tóm tắt

BoneScope kết hợp mô hình phân loại ảnh X-quang xương kèm 22 trường metadata với kho tài liệu y khoa mở có truy vết nguồn. Tác giả xây dựng quy trình chuẩn bị dữ liệu và huấn luyện mô hình khởi tạo từ trọng số Swin-Tiny công bố, tích hợp checkpoint cục bộ vào hai không gian làm việc chạy trên Windows: **X-ray Workbench** (phân tích ảnh và quản lý ca bằng SQLite) và **Research Studio** (tra cứu cục bộ không cần API key, hỏi đáp RAG theo ca ảnh và mô tả ảnh bằng Google Gemini API).

Checkpoint triển khai (`model/best_model.pt`) được đối chiếu SHA-256 trùng khớp với gói xuất của lần huấn luyện `20261025_114249_590091`. Trên tập test nội bộ gồm **563 ảnh BTXRD**, mô hình đạt **87,39% accuracy** và **0,6010 Macro-F1 (10 lớp)**. Tuy nhiên, kiểm toán định lượng toàn bộ 3.745 bản ghi BTXRD phát hiện **rò rỉ mục tiêu (target leakage) 100%** ở 14 trường vị trí xương/khớp cụ thể: toàn bộ **1.879/1.879 ca `no-tumor`** có 14 trường này bằng 0, còn **1.866/1.866 ca có u** có ít nhất một trường bằng 1. Trên đối chứng 5-fold StratifiedGroupKFold chỉ dùng metadata (0 pixel ảnh), Random Forest đạt **77,41% accuracy / 0,4945 Macro-F1** với đủ 22 trường, nhưng tụt xuống **48,38% / 0,2473** khi chỉ giữ 8 trường sạch không rò rỉ (`age`, `gender`, vùng chi/chậu và tư thế).

Phép thử phản thực tế trên mẫu phân tầng 250 ảnh (25 ảnh/lớp) làm rõ đồng thời hai mặt của checkpoint: khi thay ảnh X-quang bằng **ảnh đen hoàn toàn** (giữ nguyên 22 metadata), Top-1 giảm từ **77,6% xuống 38,0%** — riêng `no-tumor` (F1 `1,000`) và `synovial osteochondroma` (F1 `0,958`) vẫn bất biến do lối tắt metadata, trong khi các lớp u đặc trưng như `osteosarcoma` (`0,851 → 0,000`) và `giant cell tumor` (`0,756 → 0,000`) chứng minh nhánh ảnh Swin thực sự học được đặc trưng hình ảnh quan trọng. Ngược lại, khi xóa riêng 14 cột vị trí xương/khớp trên ảnh u thật, **225/225 (100%) ảnh u bị đảo thành `no-tumor`**.

Kho RAG gồm **22 nguồn và 794 đoạn** đã đạt audit toàn vẹn và replay khớp **16/16** trên bundle `20261207`. Hệ thống phục vụ trình diễn và nghiên cứu học tập cục bộ, giữ nguyên `answer_ready=false` và bảy cổng nghiệm thu G1–G7 `OPEN`.

## Mục lục

| Nội dung | Trang |
|---|---:|
| Tóm tắt và mục lục | 2 |
| 1. Mục tiêu, phạm vi và đóng góp | 3 |
| 2. Kiến trúc và luồng xử lý | 4 |
| 3. Chức năng X-ray Workbench | 5 |
| 4. Chức năng Research Studio | 6 |
| 5. Dữ liệu và huấn luyện mô hình | 7 |
| 6. Kết quả thực nghiệm ảnh và phân tích rò rỉ metadata | 8 |
| 7. Kết quả từng lớp, phản thực tế và bàn luận | 9 |
| 8. Truy xuất tài liệu, sinh câu trả lời và phòng thủ prompt | 10 |
| 9. Vận hành, kiểm thử và trình diễn | 11 |
| 10. Hạn chế, hướng phát triển và kết luận | 12 |
| Tài liệu tham khảo và hồ sơ kiểm chứng | 13 |

<!-- pagebreak -->

## 1. Mục tiêu, phạm vi và đóng góp

### Bài toán

Đồ án khảo sát cách kết hợp ảnh X-quang xương với metadata đi kèm trong bài toán phân loại cấp ảnh 10 lớp, đồng thời xây dựng giao diện tra cứu tài liệu có trích dẫn nguồn để hỗ trợ học tập. Trọng tâm gồm bốn câu hỏi:

1. Làm thế nào đưa ảnh và 22 trường metadata qua một quy trình kiểm tra đầu vào chặt chẽ, suy luận cục bộ ổn định và lưu hồ sơ tái kiểm được?
2. Hiệu năng trên BTXRD đến từ đâu: bao nhiêu phần xuất phát từ rò rỉ cấu trúc metadata (14 trường vị trí khối u) và bao nhiêu phần thực sự do nhánh ảnh Swin đóng góp?
3. Khi làm nhiễu hoặc loại bỏ từng phần đầu vào (ảnh đen, ảnh nhiễu, xóa vector metadata, xóa riêng 14 cột vị trí u), checkpoint đã huấn luyện phản ứng ra sao?
4. Có thể hỗ trợ tra cứu và hỏi đáp học thuật về u xương với đoạn nguồn mở, giữ tách biệt rõ dữ liệu không đáng tin cậy với chỉ dẫn hệ thống hay không?

### Đóng góp của tác giả

| Hạng mục | Công việc thực hiện | Bằng chứng |
|---|---|---|
| Huấn luyện | Viết mã tiền xử lý dữ liệu, nhánh `MetadataMLP`, hợp nhất Cross-Attention, vòng lặp huấn luyện ECL + phân loại, đánh giá và xuất checkpoint. | `Bone_Xray_Result.ipynb` và gói kết quả Kaggle `20261025_114249_590091`. |
| Triển khai | Xây dựng package `bonescope`, API FastAPI có kiểm tra Host/Origin và quy tắc giải phẫu thống nhất, hai giao diện web, lưu trữ SQLite WAL và gói demo Windows. | `bonescope/`, `xray_web/`, `rag/`, `scripts/`, `tools/package_demo.py`. |
| Kho tài liệu | Thu thập 22 nguồn mở (13 NCI, 9 CC BY 4.0), chia 794 đoạn có hash SHA-256, dựng chỉ mục E5 + BM25, định tuyến phạm vi và phòng thủ prompt injection. | `rag/data/`, `rag/audit.py`, `rag/replay_reports.py`, bundle `20261207`. |
| Thực nghiệm & kiểm toán | Đánh giá test nội bộ 563 ảnh, kiểm toán rò rỉ metadata toàn bộ 3.745 dòng BTXRD, đối chứng chỉ dùng metadata (22 vs 8 trường), phản thực tế ảnh đen/nhiễu và hiệu chuẩn nhóm con. | `tools/evaluate_xray_checkpoint.py`, `tools/analyze_btxrd_metadata_leakage.py`, các record JSON [5–8]. |

### Thành phần kế thừa và phạm vi sử dụng

BTXRD là bộ dữ liệu công bố [1]; Swin Transformer [2] và trọng số khởi tạo, multilingual E5-small [3], cùng Google Gemini API là các thành phần kế thừa. Checkpoint triển khai là kết quả fine-tune của tác giả. Chat ảnh Gemini là chức năng mô tả học tập bổ trợ, không được tính vào hiệu năng của checkpoint Swin.

BoneScope là nguyên mẫu học tập thực nghiệm cục bộ. Các nhãn và điểm softmax dùng để phân tích hành vi mô hình; ứng dụng **không** dùng để chẩn đoán, sàng lọc hay hỗ trợ quyết định điều trị cho bác sĩ hoặc người bệnh.

<!-- pagebreak -->

## 2. Kiến trúc và luồng xử lý

BoneScope gồm hai ứng dụng web cục bộ dùng FastAPI, chỉ lắng nghe trên loopback (`127.0.0.1`) và đều bật kiểm tra `TrustedHostMiddleware` (`127.0.0.1`, `localhost`), đối chiếu `Origin` trên các yêu cầu ghi/xóa, cùng header `X-Content-Type-Options: nosniff` và `Cache-Control: no-store`.

- **X-ray Workbench** (`bonescope/xray_ui.py`, cổng `8000`): nhận ảnh và 22 metadata, kiểm tra định dạng/kích thước/quy tắc giải phẫu, chạy Swin + Cross-Attention cục bộ và lưu hồ sơ ca trong `data/bonescope.db` (SQLite WAL).
- **Research Studio** (`rag/demo_api.py`, cổng `8765`): dùng chung module kiểm tra và suy luận ảnh với Workbench (nạp PyTorch theo kiểu lazy-load khi cần), tích hợp tra cứu RAG lai BM25 + E5, hội thoại nhiều lượt lưu văn bản trong `data/chat_history.db` (SQLite WAL) và chat ảnh tạm trong RAM trình duyệt.

| Luồng | Dữ liệu đầu vào và xử lý | Kết quả |
|---|---|---|
| Phân loại cục bộ | Ảnh + 22 metadata → kiểm tra (`bonescope/validation.py`) → tiền xử lý → Swin-Tiny + Cross-Attention. | Top-1, Top-3, 10 điểm softmax, độ trễ và thiết bị suy luận. |
| Khớp dữ liệu BTXRD | Mã `IMGxxxxxx` hoặc tệp ảnh → SHA-256 → đối chiếu manifest cục bộ. | Tự điền metadata chỉ khi khớp duy nhất; chặn 9 nhóm trùng byte mâu thuẫn (`409`). |
| Tra cứu cục bộ | Câu hỏi → kiểm tra phạm vi & prompt injection (`rag/policy.py`) → BM25 + E5. | Đoạn ứng viên kèm SHA-256, giấy phép, liên kết gốc hoặc trạng thái từ chối. |
| Hỏi AI theo tài liệu | Câu hỏi + lịch sử gói JSON đơn → planner gọi công cụ cục bộ → sinh bản nháp có trích dẫn. | Bản nháp gắn mã `[S1]`, `[S2]` để người đọc đối chiếu trực tiếp với đoạn nguồn. |
| Hỏi AI về ảnh | Ảnh ≤ 10 MiB (kiểm tra decompression bomb), câu hỏi, lịch sử gần đây → Gemini → tìm thêm RAG. | Mô tả quan sát học tập và tối đa 4 thẻ nguồn đọc thêm (không xác nhận dấu hiệu ảnh). |

### Ba trường hợp xử lý ảnh

1. **Ảnh gốc khớp catalogue BTXRD:** Research Studio đối chiếu SHA-256 hoặc nạp mã `IMGxxxxxx`, tự điền 22 metadata để chạy Swin. Khi chuyển sang chat ảnh, máy chủ chỉ gửi vùng chụp và tư thế khớp hash, không gửi nhãn tham chiếu, tuổi hay giới tính.
2. **Ảnh ngoài kho có metadata đúng của ca:** người dùng nhập đủ 22 trường từ nguồn hợp lệ để chạy Swin. Kết quả chỉ là đầu ra thực nghiệm vì chưa có kiểm định độc lập ngoài BTXRD.
3. **Ảnh ngoài kho chưa có metadata:** chọn **Hỏi AI về ảnh** để nhận mô tả trực quan qua Gemini. Ứng dụng không tự suy đoán metadata thiếu và không tự chạy Swin.

<!-- pagebreak -->

## 3. Chức năng X-ray Workbench

**Điểm truy cập:** `http://127.0.0.1:8000/`. Giao diện phục vụ chuẩn bị ca, chạy suy luận cục bộ trên checkpoint đã xác minh và quản lý hồ sơ ca thử nghiệm.

| Nhóm chức năng | Các thao tác đã triển khai |
|---|---|
| Nhập ảnh | Chọn ảnh JPG/JPEG, PNG, BMP hoặc TIFF ≤ 30 MiB và ≤ 25 triệu pixel (đơn khung hình, chặn decompression bomb), xem trước cục bộ. |
| Nhập thông tin ca | Nhập thủ công hoặc nạp JSON đơn/`cases.json` gồm tuổi (0–120), giới tính (`M`/`F`), 17 trường vị trí và 3 trường tư thế. |
| Xác thực thống nhất | Dùng chung `bonescope/validation.py` và kiểm tra phía client (`xray_web/app.js`): đúng 22 trường, không khóa trùng, ít nhất một vị trí giải phẫu `= 1`, đúng một tư thế `= 1` và bắt buộc xác nhận cùng ca. |
| Bảo vệ cục bộ | `TrustedHostMiddleware` (`127.0.0.1`, `localhost`), từ chối yêu cầu cross-origin (`403`) trên `/predict`, `/cases`, `DELETE /cases/{id}`, `/comments`, `/corrections`, và không lưu tên tệp gốc người dùng tải lên (`uploaded-image.<ext>`). |
| Suy luận & kết quả | Hiển thị Top-1, Top-3, bảng đầy đủ 10 điểm softmax, độ trễ và thiết bị (`CUDA`/`CPU`); hỗ trợ tải JSON kết quả. |
| Hồ sơ, nhận xét & hiệu chỉnh | Lưu vào `data/bonescope.db` (không lưu byte ảnh), lọc/phân trang lịch sử, ghi nhận xét và nhãn hiệu chỉnh độc lập không ghi đè dự đoán gốc. |
| Dashboard | Thống kê số ca, số ca có nhận xét/hiệu chỉnh, phân bố lớp và thiết bị, thời gian trung bình; kèm banner phạm vi học tập và ghi chú minh bạch về rò rỉ metadata BTXRD. |

### Một lượt trình diễn chuẩn

Nạp `test_images/IMG000002.jpg` và chọn `case_002` từ `cases.json`. Xác nhận đầu vào, bấm phân tích để xem bảng 10 lớp (`osteosarcoma` ở Top-1), lưu hồ sơ vào SQLite, mở trang Lịch sử và Chi tiết ca để ghi nhận xét/hiệu chỉnh, sau đó mở Dashboard kiểm tra thống kê cập nhật.

<!-- pagebreak -->

## 4. Chức năng Research Studio

**Điểm truy cập:** `http://127.0.0.1:8765/`. Không gian hỏi đáp tài liệu cục bộ kết hợp phân tích ca X-quang và chat ảnh.

| Nhóm chức năng | Các thao tác đã triển khai |
|---|---|
| Tra cứu cục bộ | Tìm kiếm trong 22 nguồn/794 đoạn hoàn toàn trên máy, không cần API key; mở thẻ đoạn trích, giấy phép, SHA-256 và liên kết `https://`. |
| Hỏi AI và hội thoại đa lượt | Chọn **Trò chuyện + tài liệu** hoặc **Hỏi AI theo tài liệu**. Planner gói lịch sử và câu hỏi thành một payload JSON duy nhất, gọi công cụ tra cứu cục bộ và gắn mã nguồn `[S1]`, `[S2]` có thể bấm nhảy tới đúng thẻ nguồn. |
| Nhập và giải thích ca X-quang | Hộp thoại 3 bước: nạp ảnh + JSON, nạp theo mã `IMGxxxxxx` hoặc 6 chip mẫu BTXRD, khớp SHA-256 tự điền 22 metadata, chạy Swin trên máy, hiển thị Top-3 và giải thích theo `LABEL_GUIDE` (4 lớp `direct`, 3 `unresolved`, 2 `aggregate`, 1 `no_tumor`). |
| Chat ảnh nhiều lượt | Đính kèm, dán `Ctrl+V` hoặc kéo thả JPEG/PNG/WEBP ≤ 10 MiB (bắt lỗi decompression bomb trả `413`). Ảnh giữ tạm trong RAM của tab cho các câu hỏi nối tiếp, không lưu vào SQLite. |
| Lịch sử & xuất Markdown | Lưu văn bản và nguồn được lọc/giới hạn độ dài trong `data/chat_history.db` (SQLite WAL, đóng kết nối an toàn sau mỗi giao dịch); hỗ trợ tạo mới, mở lại, đổi tên, xóa và xuất Markdown. |
| Điều phối Gemini API | Cấu hình mặc định dùng nhóm **Gemini 3.5 Flash-Lite** và **Gemini 3.1 Flash-Lite** (`GEMINI_MODEL_STRATEGY=random` hoặc `priority`), tự chuyển sang model còn lại và đặt cooldown khi gặp lỗi 429/503/504; vẫn hỗ trợ tuyến OpenRouter tùy chọn. |
| An toàn hiển thị & UX | Dựng Markdown hoàn toàn bằng DOM text nodes (không dùng `innerHTML`, tránh XSS), sáng/tối, phím tắt, dừng chờ (`AbortController`), thử lại và nút chuyển nhanh sang phân tích Swin cục bộ khi API gián đoạn. |

### Quản lý dữ liệu theo từng luồng

Lịch sử SQLite chỉ lưu văn bản hội thoại và danh sách trường nguồn cho phép. Ngữ cảnh ca Swin (`case_id`) giữ tạm trong RAM máy chủ (TTL 30 phút, tối đa 50 ca), còn byte ảnh chat giữ tạm trong RAM tab trình duyệt và mất khi tải lại trang. Khi dùng chế độ AI/chat ảnh, chỉ phần ngữ cảnh tối thiểu được gửi tới Google Gemini API (hoặc OpenRouter nếu chọn thủ công); tuyệt đối không đưa dữ liệu định danh người bệnh.

<!-- pagebreak -->

## 5. Dữ liệu và huấn luyện mô hình

### Nguồn dữ liệu và chia tập

Catalogue BTXRD cục bộ gồm **3.746 ảnh**, tương ứng **3.725 mã băm SHA-256 duy nhất** (21 nhóm trùng byte gồm 9 nhóm mâu thuẫn metadata và 12 nhóm trùng metadata), phân bố theo ba trung tâm: Center 1 (2.938), Center 2 (549) và Center 3 (259) [1, 7]. Lần huấn luyện giải bài toán đơn nhãn 10 lớp, loại 1 ảnh đa nhãn lá (`IMG001276.jpeg`) và 4 ảnh nhãn mâu thuẫn, chia thành:

| Tập | Số ảnh | Vai trò |
|---|---:|---|
| Train | 2.616 | Học trọng số mô hình và fit `StandardScaler` cho metadata. |
| Validation | 562 | Theo dõi mAP, chọn epoch tốt nhất và ngưỡng phân cấp. |
| Test nội bộ | 563 | Báo cáo kết quả nội nguồn sau khi đã chọn checkpoint. |

Notebook xác minh các nhóm trùng byte không giao nhau giữa train/val/test, nhưng BTXRD công khai không cung cấp `patient_id` nên **tính độc lập theo bệnh nhân chưa được xác minh**. Gói suy luận lưu `train_split.csv` và `val_split.csv`; `test_split.csv` được xuất trong phiên Kaggle nhưng chưa nằm trong ZIP suy luận cục bộ.

### Kiến trúc và thiết lập huấn luyện

Mô hình dùng backbone `swin_tiny_patch4_window7_224.ms_in22k_ft_in1k` ở độ phân giải **448 × 448**, mã hóa 22 trường metadata qua `MetadataMLP` (256 → 256 → 256) và kết hợp theo từng tầng bằng 4 khối `MetadataCrossAttentionBlock` (4 heads, 4 metadata tokens, khởi tạo cổng và `out_proj` bằng 0). Đầu phân loại phẳng 10 lớp nhận đặc trưng ghép từ các tầng `[s1, s2, s3]`, đồng thời nhánh ECL học tương phản trên đặc trưng ảnh thuần (trước Cross-Attention) kết hợp hàm mất mát phân loại cân bằng lớp [5].

Lần chạy dùng batch size 16, seed 2018, 50 epoch (đóng băng backbone 5 epoch đầu). Checkpoint triển khai được chọn tại **epoch 41** (validation mAP `0,686125`) và xác minh trùng khớp SHA-256 với `model/best_model.pt`:

`2965de75f9e8105301fda7faf21a0c091be8ea99908cff6dc59b331ff07db830`

<!-- pagebreak -->

## 6. Kết quả thực nghiệm ảnh và phân tích rò rỉ metadata

### Kết quả tập test nội bộ 563 ảnh

Các chỉ số đọc trực tiếp từ gói kết quả của lần chạy `20261025_114249_590091` [5]:

| Chỉ số | Kết quả (563 ảnh) | Ghi chú diễn giải |
|---|---:|---|
| Accuracy Top-1 (10 lớp) | **87,39%** | Bị nâng mạnh bởi 293/563 ảnh `no-tumor` (52,0%). |
| Macro-F1 (10 lớp) | **0,6010** | Trung bình không trọng số cả 10 lớp. |
| Accuracy Top-1 trên **9 lớp có u** (270 ảnh) | **73,70%** (199/270) | Tách riêng ảnh u, loại bỏ ảnh hưởng trực tiếp của `no-tumor`. |
| Macro-F1 trên **9 lớp có u** | **0,5567** | Phản ánh sát hơn năng lực phân biệt loại u. |
| mAP / Macro-AUROC trên nhãn loại u | **0,7070** / **0,9704** | Tính từ đầu ra notebook trên các lớp u đủ điều kiện. |
| Macro-F1 / Micro-F1 phân cấp (ngưỡng 0,15) | **0,6487** / **0,8465** | Phép tính vector nhãn phân cấp theo ngưỡng validation. |

### Phát hiện trọng yếu: Rò rỉ mục tiêu (Target Leakage) trong 14 cột vị trí BTXRD

Kiểm toán tự động toàn bộ **3.745 bản ghi hợp lệ** của BTXRD (`tools/analyze_btxrd_metadata_leakage.py` [8]) chỉ ra một đặc điểm cấu trúc nghiêm trọng: 14 cột xương và khớp cụ thể (`hand`, `ulna`, `radius`, `humerus`, `foot`, `tibia`, `fibula`, `femur`, `hip bone`, `ankle-joint`, `knee-joint`, `hip-joint`, `elbow-joint`, `shoulder-joint`) thực chất ghi nhận **vị trí của khối u đã được chú thích**, không phải vùng cơ thể được chụp trên phim X-quang:

| Quy luật cấu trúc trong 3.745 dòng BTXRD | Số mẫu khớp quy luật | Ý nghĩa rò rỉ |
|---|---:|---|
| `sum(14 cột xương/khớp) == 0` ở lớp `no-tumor` | **1.879 / 1.879 (100,0%)** | Tách nhị phân `no-tumor` ↔ `tumor` hoàn hảo **100%** không cần nhìn ảnh. |
| `sum(14 cột xương/khớp) >= 1` ở 9 lớp có u | **1.866 / 1.866 (100,0%)** | Không một ca u nào để trống cả 14 cột này. |
| `sum(5 cột khớp) > 0` ở `synovial osteochondroma` | **48 / 50 (96,0%)** | Chỉ riêng cờ khớp đã đạt Recall 96,0%, Precision 80,0% (riêng `chỉ có khớp`: 46/54 = 85,2%). |
| `sum(9 cột xương) >= 2` ở `multiple osteochondromas` | **168 / 263 (63,9%)** | Đánh dấu ≥ 2 xương cho Precision **92,3%** (168/182) ngay cả khi không xem ảnh. |

### Đối chứng baseline chỉ dùng metadata (0 pixel ảnh, 5-fold StratifiedGroupKFold theo SHA-256)

Để định lượng chính xác lượng thông tin đến từ rò rỉ metadata so với thông tin tiền chẩn đoán hợp lệ, tác giả chạy đối chứng 5-fold StratifiedGroupKFold (gom nhóm theo mã băm SHA-256 ảnh để chặn trùng byte giữa các fold) trên toàn bộ 3.745 dòng BTXRD [8]:

| Tập đặc trưng đầu vào (chỉ metadata, không có ảnh) | Mô hình | Top-1 (10 lớp) | Macro-F1 (10 lớp) | Top-1 (9 lớp u) | `no-tumor` F1 | `synovial` F1 | `osteosarcoma` F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| **Đủ 22 trường** (gồm 14 cột vị trí u bị rò rỉ) | Random Forest | **77,41%** | **0,4945** | 54,66% | **0,9960** | **0,8636** | 0,4229 |
| **Đủ 22 trường** (gồm 14 cột vị trí u bị rò rỉ) | Logistic Regression (balanced) | 69,93% | 0,4458 | 39,66% | **0,9984** | **0,9583** | 0,3776 |
| **Chỉ 8 trường sạch** (`age`, `gender`, chi/chậu, tư thế) | Random Forest | **48,38%** | **0,2473** | 24,60% | 0,6497 | 0,2632 | 0,2462 |
| **Chỉ 8 trường sạch** (`age`, `gender`, chi/chậu, tư thế) | Logistic Regression (balanced) | 15,22% | 0,1102 | 17,63% | 0,2176 | 0,0683 | 0,0418 |

Chỉ cần loại 14 cột vị trí u khỏi bộ đối chứng metadata, Random Forest lập tức giảm **29,0 điểm phần trăm Top-1** (`77,41% → 48,38%`) và mất một nửa Macro-F1 (`0,4945 → 0,2473`). Điều này giải thích trọn vẹn vì sao mô hình đa phương thức đạt `no-tumor` = 1,000 và `synovial osteochondroma` = 0,889 ngay cả khi mẫu hiếm.

<!-- pagebreak -->

## 7. Kết quả từng lớp, phản thực tế và bàn luận

### Kết quả từng lớp trên 563 ảnh test nội bộ (so sánh với đối chứng metadata-only)

| Nhãn | Số ảnh test | Swin Precision | Swin Recall | **Swin F1** | RF 22-meta F1 (CV) | Nhận xét đóng góp hình ảnh vs metadata |
|---|---:|---:|---:|---:|---:|---|
| `no-tumor` | 293 | 1,000 | 1,000 | **1,000** | 0,996 | Bị chi phối hoàn toàn bởi rò rỉ 14 cột xương/khớp = 0. |
| `osteochondroma` | 110 | 0,798 | 0,900 | **0,846** | 0,676 | Nhánh ảnh đóng góp rõ rệt (+0,170 F1). |
| `multiple osteochondromas` | 33 | 0,838 | 0,939 | **0,886** | 0,743 | Kết hợp mạnh giữa lối tắt ≥ 2 xương và đặc trưng ảnh (+0,143). |
| `simple bone cyst` | 26 | 0,533 | 0,615 | **0,571** | 0,402 | Ảnh cải thiện rõ so với metadata (+0,169). |
| `giant cell tumor` | 15 | 0,667 | 0,400 | **0,500** | 0,220 | Ảnh đóng góp lớn (+0,280) nhưng mẫu test nhỏ. |
| `osteofibroma` | 5 | 0,200 | 0,200 | **0,200** | 0,374 | Quá ít mẫu test (5 ảnh), biến động lớn. |
| `synovial osteochondroma` | 5 | 1,000 | 0,800 | **0,889** | 0,864 | Chủ yếu nhờ lối tắt 5 cột khớp (LR 22-meta đạt 0,958). |
| `other bt` | 22 | 0,250 | 0,091 | **0,133** | 0,171 | Lớp gộp dị thể, khó phân biệt cả ảnh lẫn metadata. |
| `osteosarcoma` | 47 | 0,907 | 0,830 | **0,867** | 0,423 | **Minh chứng mạnh nhất cho nhánh ảnh Swin (+0,444 F1).** |
| `other mt` | 7 | 0,100 | 0,143 | **0,118** | 0,077 | Lớp gộp ác tính rất hiếm, F1 thấp. |

### Thí nghiệm phản thực tế (Counterfactual) trên mẫu 250 ảnh phân tầng

Chạy cùng `model/best_model.pt` trên đúng 250 ảnh BTXRD (25 ảnh/lớp, `seed=20261031`, RTX 3050 CUDA) dưới 5 điều kiện kiểm soát [6, 8]:

| Điều kiện thử nghiệm trên 250 ảnh | Top-1 (10 lớp) | Top-3 | Macro-F1 (10 lớp) | Top-1 (225 ảnh u) | Diễn giải hành vi mô hình |
|---|---:|---:|---:|---:|---|
| **Ảnh thật + đủ 22 metadata** | **77,6%** | **94,0%** | **0,7759** | **75,11%** | Đường nền suy luận nội nguồn. |
| **Ảnh đen hoàn toàn + đủ 22 metadata** | **38,0%** | 58,8% | 0,3318 | 31,11% | `no-tumor` F1 vẫn **1,000**, `synovial` F1 vẫn **0,958**, `multiple` **0,718**; nhưng `osteosarcoma`, `giant cell tumor`, `osteofibroma`, `other bt`, `other mt` đều rơi về **0,000**. |
| **Ảnh nhiễu ngẫu nhiên + đủ 22 metadata** | **36,8%** | 65,2% | 0,3228 | 29,78% | Nhất quán với ảnh đen: 3 lớp rò rỉ vẫn cao, các lớp u còn lại sụp hoàn toàn. |
| **Ảnh thật + xóa toàn bộ vector metadata về 0** | **48,0%** | 72,0% | 0,4389 | — | 91/250 ảnh (36,4%) đổi nhãn; độ tự tin softmax trung bình vẫn 0,6875 dù sai nhiều (`ECE 0,0367 → 0,2075`, `Brier 0,3334 → 0,7616`) [7]. |
| **Ảnh thật + xóa riêng 14 cột xương/khớp** | **10,0%** | 30,4% | 0,0182 | **0,00%** | **225/225 (100,0%) ảnh có u thật bị đảo thành `no-tumor`** dù giữ nguyên ảnh thật + tuổi/giới tính/vùng chi/tư thế! |

**Kết luận khoa học hai chiều:** (1) Checkpoint **không thể** dùng để sàng lọc có u hay không có u trong thực tế vì nó phụ thuộc tuyệt đối vào 14 cột vị trí u; (2) tuy nhiên, trong phạm vi các lớp có u (khi đã khoanh vùng xương), nhánh ảnh Swin đóng góp **+39,6 điểm phần trăm Top-1** so với ảnh đen (và nâng `osteosarcoma` từ F1 `0,000` lên `0,851` trên mẫu 250 ảnh). Phân tích theo trung tâm trên mẫu 250 ảnh cũng ghi nhận chênh lệch giữa Center 1 (`82,08%`), Center 2 (`69,23%`) và Center 3 (`65,79%`) [7].

<!-- pagebreak -->

## 8. Truy xuất tài liệu, sinh câu trả lời và phòng thủ prompt

### Kho tài liệu và truy xuất lai

Kho RAG gồm **22 nguồn công khai** (13 trang/mục từ National Cancer Institute và 9 bài báo mở CC BY 4.0 như hướng dẫn BSG 2025, đồng thuận SSR Bone-RADS 2022, các tổng quan *Skeletal Radiology*, *Medicina*, *Cureus*) với **794 đoạn** và ma trận embedding **794 × 384** từ `intfloat/multilingual-e5-small` [3, 9]. Hệ thống kết hợp BM25 với truy xuất vector dense bằng Reciprocal Rank Fusion (RRF), mở rộng thuật ngữ Việt–Anh và định tuyến ưu tiên mềm theo nguồn.

Trong chế độ **Tra cứu cục bộ**, người dùng đọc trực tiếp đoạn trích có SHA-256 và giấy phép. Trong chế độ **Hỏi AI theo tài liệu**, LLM chỉ nhận các đoạn truy xuất ở lượt hiện tại và phải gắn mã `[S1]`, `[S2]`. Riêng **Chat ảnh** chạy theo luồng ngược: Gemini mô tả ảnh trước, sau đó kho tìm tối đa 4 nguồn đọc thêm theo câu hỏi và mô tả — giao diện nêu rõ thẻ nguồn không xác nhận dấu hiệu trên ảnh.

### Kết quả trên các bộ phát triển và tái lập (Bundle `20261207`)

| Bộ kiểm tra | Cỡ mẫu | Kết quả ghi nhận (không đổi so với bundle `20261110`) |
|---|---:|---|
| Expansion dev | 25 câu | Recall@5 **1,000**, MRR@5 **0,689**, từ chối đúng **3/3** câu âm. |
| Stress song ngữ (`evidence_v3`) | 20 câu | Exact-gold Recall@5 **8/10** câu dương, MRR **0,633**, từ chối đúng **10/10** câu âm. |
| OFD dev | 7 câu | Recall@5 **5/5** câu dương, MRR **0,700**, từ chối đúng **2/2** câu âm. |
| Audit & Replay (`20261207`) | 10 tập / 16 báo cáo | Audit **PASS** (0 lỗi, 22 cache khớp hash); Replay khớp **16/16**, 0 metric thay đổi [9]. |

Các tập trên là tập phát triển và hồi quy đã được xem, **không** thay cho kiểm định mù độc lập. Bộ kiểm tra từ vựng nghiêm ngặt (`--verify-evidence`) vẫn tắt mặc định vì lọc quá gắt trên các bộ đã xem và không đo được mức hỗ trợ ngữ nghĩa (entailment).

### Kiểm soát phạm vi và giảm thiểu prompt injection

- `rag/policy.py` chặn sớm các yêu cầu chẩn đoán ảnh cá nhân, kê liều điều trị, ánh xạ nhãn BTXRD chưa kiểm chứng, thuốc truyền miệng chưa xác minh và các mẫu ghi đè chỉ dẫn trực tiếp (`is_prompt_injection_request()`).
- Trong `rag/conversation.py`, planner **gói lịch sử hội thoại và câu hỏi thành một payload JSON duy nhất** (`role: "user"`), trung hòa câu chứa cụm từ tấn công và không bao giờ nâng vai trò `assistant` do trình duyệt gửi lên thành thông điệp model riêng.
- Chatbot chỉ khai báo đúng một công cụ cục bộ (`search_bone_documents`), không có công cụ đọc tệp, chạy shell hay truy cập Internet; API key chỉ giữ trong `.env` phía máy chủ. Chi tiết xem [PROMPT_INJECTION_MITIGATIONS_VI.md](../reference/PROMPT_INJECTION_MITIGATIONS_VI.md). Các lớp này là phòng thủ theo chiều sâu và vẫn giữ nguyên `answer_ready=false`.

<!-- pagebreak -->

## 9. Vận hành, kiểm thử và trình diễn

### Cài đặt và khởi động trên Windows

Cài **Python 3.11 64-bit** kèm Python Launcher, **Git** và **Git LFS**, sau đó chạy `git lfs pull` để tải `model/best_model.pt`. Dùng `scripts/01_setup.bat` và `scripts/04_setup_api.bat` cho X-ray Workbench; dùng `scripts/10_setup_chatbot.bat` (hoặc `scripts/11_setup_demo.bat` cho gói demo gọn) và dựng chỉ mục E5 cho Research Studio [11].

| Nhu cầu | Lệnh hoặc điểm truy cập |
|---|---|
| Khởi động X-ray Workbench | `scripts\07_start_ui.bat` → `http://127.0.0.1:8000/` (`/docs`, `/health`, `/predict`, `/cases`, `/dashboard`). |
| Khởi động Research Studio | `scripts\08_start_chatbot.bat` → `http://127.0.0.1:8765/` (`/api/health`, `/api/config`, `/api/query`, `/api/image-chat`, `/api/case`). |
| Kiểm tra cấu hình cục bộ | `.\.venv\Scripts\python.exe -m tools.chatbot_doctor` (không gọi mạng tới provider). |
| Kiểm tra rò rỉ & đối chứng BTXRD | `.\.venv\Scripts\python.exe -m tools.analyze_btxrd_metadata_leakage --output ...` |
| Audit & Replay RAG | `.\.venv\Scripts\python.exe -m rag.audit` và `.\.venv\Scripts\python.exe -m rag.replay_reports`. |
| Đóng gói demo chatbot gọn | `.\.venv\Scripts\python.exe -m tools.package_demo --force` → `dist/BoneScope-Chatbot-Demo.zip` (loại bỏ `.env`, DB, ảnh, index, checkpoint). |

### Bằng chứng kiểm chứng cập nhật ngày 07/12/2026

| Phép kiểm tra | Kết quả trực tiếp (07/12/2026) | Phạm vi xác minh |
|---|---|---|
| Toàn bộ bộ pytest (`api_tests`, `rag/tests`, `tests`, `ui_tests`) | **241 passed, 0 failed, 0 skipped, 227 subtests passed** | Gồm end-to-end Swin + E5 thật, Chrome browser smoke, bảo vệ Host/Origin, decompression bomb, SQLite WAL đóng kết nối và planner JSON payload. |
| RAG Integrity Audit & Deterministic Replay (`20261207`) | **PASS** — 22 nguồn / 794 đoạn, 0 lỗi; **16/16** report khớp | Tính toàn vẹn nguồn/index/policy và tái lập tuyệt đối [9]. |
| `tools.chatbot_doctor` & `tools.verify_stage11_registers` | **PASS 13/13** · **PASS 24/24** tham chiếu, 15 cohort, 7/7 gate `OPEN` | Tính nhất quán cục bộ và sổ trạng thái; không phải duyệt lâm sàng. |
| `node --check` & kiểm tra liên kết Markdown toàn repo | **PASS** — cú pháp JS hợp lệ, **0** liên kết Markdown hỏng | Vệ sinh mã giao diện và tài liệu. |
| API parity (mốc 12/11/2026) | **PASS 3/3** ca tham chiếu, `max_score_delta = 0` | Tương thích giữa suy luận cục bộ và API [10]. |

### Kịch bản trình diễn đề xuất

1. Mở **X-ray Workbench** (`:8000`), nạp `test_images/IMG000002.jpg` + `case_002`, chạy Swin, lưu ca vào SQLite, xem lại ở Lịch sử và Dashboard (chỉ rõ ghi chú minh bạch về leakage).
2. Mở **Research Studio** (`:8765`) ở chế độ **Tra cứu cục bộ**, hỏi “Tài liệu nói gì về osteochondroma?” và mở thẻ đoạn nguồn kèm SHA-256.
3. Mở hộp thoại **Phân tích X-quang**, nạp mẫu `IMG000002` bằng chip BTXRD, giải thích cơ chế tự khớp SHA-256 và ánh xạ nhãn `LABEL_GUIDE`.
4. Trình bày bảng đối chứng **22 trường vs 8 trường sạch** và **ảnh thật vs ảnh đen** (Mục 6–7) để phân tích khoa học giới hạn của bộ dữ liệu BTXRD và đóng góp thật của mạng Swin.

<!-- pagebreak -->

## 10. Hạn chế, hướng phát triển và kết luận

### Hạn chế cốt lõi

- **Rò rỉ cấu trúc metadata trên BTXRD:** 14 cột vị trí xương/khớp mã hóa trực tiếp việc có u hay không có u (`100%` ở `no-tumor`) và loại khớp/đa xương (`synovial`, `multiple`). Do đó checkpoint hiện tại không thể đánh giá bài toán phát hiện u trên ảnh chưa gắn nhãn vị trí u.
- **Thiếu đánh giá ngoài nguồn và độc lập theo bệnh nhân:** cả tập test 563 ảnh lẫn mẫu 250 ảnh đều thuộc BTXRD và không có `patient_id`. Chưa có cohort ảnh ngoài đủ quyền sử dụng và kiểm tra chồng lấp (G4 còn `OPEN`).
- **Lớp hiếm và điểm softmax chưa hiệu chuẩn:** `osteofibroma` (5 ảnh test), `synovial osteochondroma` (5), `other mt` (7) có độ bất định cao; softmax vẫn cao khi sai (như khi xóa metadata).
- **Chưa có chấm entailment độc lập cho RAG & Gemini:** audit/replay chỉ kiểm tra tính toàn vẹn và tái lập; chưa có chuyên gia chấm độc lập độ trung thực từng nhận định sinh bởi LLM và chưa có ngưỡng similarity được hiệu chỉnh trên tập mù (bước 7 ở trạng thái `AWAITING_LABELS`).
- **Bảy cổng nghiệm thu G1–G7 đều `OPEN`:** gồm khóa phạm vi (G1), nhãn mù độc lập (G2), entailment trích dẫn (G3), quyền và độc lập cohort ảnh (G4), an toàn (G5), riêng tư/bảo mật triển khai (G6) và pháp lý (G7) [11].

### Thí nghiệm ưu tiên tiếp theo

| Bước | Nội dung thực hiện | Tiêu chí đối chiếu |
|---|---|---|
| 1. Khôi phục `test_split.csv` | Lấy danh sách đúng 563 ID test từ phiên Kaggle `20261025_114249_590091` để cố định chia tập. | Đúng 563 ID, không trùng SHA-256 với train/val. |
| 2. Huấn luyện lại **không rò rỉ** | Huấn luyện 3 biến thể trên cùng split: (a) **chỉ ảnh Swin**, (b) **chỉ 8 metadata sạch**, (c) **Swin + 8 metadata sạch** (loại bỏ hoàn toàn 14 cột vị trí u). | So sánh Top-1, Macro-F1, F1 từng lớp và kiểm tra không còn hiện tượng đảo 100% thành `no-tumor`. |
| 3. Đánh giá hai tầng rõ ràng | Tách bài toán thành Tầng 1: phát hiện có u/không u từ ảnh + 8 metadata sạch; Tầng 2: phân loại 9 loại u. | Đo AUROC/sensitivity phát hiện u và Macro-F1 9 lớp u độc lập. |
| 4. Kiểm định độc lập & nhãn RAG | Thu thập cohort ảnh ngoài có quyền/chia theo bệnh nhân (G4) và chấm mù retrieval/entailment theo reviewer packet (G2–G3). | Khóa tiêu chí trước khi đo; cập nhật báo cáo trung thực. |

### Kết luận

BoneScope đã hoàn thiện một nguyên mẫu học tập thực nghiệm trọn vẹn từ huấn luyện mô hình phân loại X-quang đa phương thức, triển khai hai không gian web cục bộ an toàn và kiểm thử tự động toàn diện (**241/241 bài test**, **audit PASS**, **replay 16/16**), cho tới kiểm toán khoa học sâu về dữ liệu. Quan trọng hơn cả các con số ban đầu, việc phát hiện và định lượng rõ **rò rỉ mục tiêu 100% trong 14 cột vị trí u của BTXRD** cùng phép thử phản thực tế ảnh đen giúp làm sáng tỏ cả giới hạn nghiêm trọng của thiết kế đầu vào hiện tại lẫn giá trị hình ảnh thực sự của nhánh Swin trên các nhóm u ác tính như `osteosarcoma`.

<!-- pagebreak -->

## Tài liệu tham khảo và hồ sơ kiểm chứng

### Tài liệu nền tảng

1. Yao, S. et al. (2025). *A Radiograph Dataset for the Classification, Localization, and Segmentation of Primary Bone Tumors*. Scientific Data, 12, 88. [Bài báo BTXRD](https://doi.org/10.1038/s41597-024-04311-y) · [Dữ liệu Figshare](https://doi.org/10.6084/m9.figshare.27865398).
2. Liu, Z. et al. (2021). *Swin Transformer: Hierarchical Vision Transformer using Shifted Windows*. ICCV 2021. [arXiv:2103.14030](https://arxiv.org/abs/2103.14030).
3. Wang, L. et al. (2024). *Multilingual E5 Text Embeddings: A Technical Report*. [arXiv:2402.05672](https://arxiv.org/abs/2402.05672).
4. Lewis, P. et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS 33. [Bài báo NeurIPS](https://proceedings.neurips.cc/paper/2020/hash/6b493230-Abstract.html).

### Hồ sơ nội bộ và bản ghi kiểm chứng của đồ án

5. Notebook huấn luyện `Bone_Xray_Result.ipynb` và gói xuất Kaggle `output_btxrd_run_20261025_114249_590091_inference.zip` do tác giả lưu (`best_model.pt`, `config.json`, `training_history.csv`, `test_summary_metrics.csv`, `test_10class_report.csv`, `train_split.csv`, `val_split.csv`).
6. [Hồ sơ đánh giá 250 ảnh và ablation metadata về 0](../reference/stage11_xray_in_source_evaluation_20261103.json).
7. [Phân tích catalogue BTXRD](../reference/stage12_btxrd_catalogue_and_mapping_analysis_20261105.json) và [phân tích hiệu chuẩn và nhóm con](../reference/stage12_xray_subgroup_and_calibration_20261106.json).
8. [Kiểm toán rò rỉ metadata BTXRD, đối chứng 5-fold Grouped CV và phản thực tế ảnh đen/nhiễu (07/12/2026)](../reference/stage12_btxrd_metadata_leakage_and_baseline_20261207.json) (sinh bằng `tools/analyze_btxrd_metadata_leakage.py`).
9. [Audit nguồn và chỉ mục RAG (07/12/2026)](../reference/project_audit_20261207.json) và [kết quả replay 16/16 (07/12/2026)](../reference/project_replay_20261207.json) trên bundle `stage11_policy_rerun_20261207_prompt_injection_v1`.
10. [Hồ sơ kiểm chứng API parity 12/11/2026](../reference/project_verification_20261112.json), [phòng thủ prompt injection](../reference/PROMPT_INJECTION_MITIGATIONS_VI.md) và [checklist trình diễn](PRODUCT_ACCEPTANCE_CHECKLIST_VI.md).
11. [Bản ghi phạm vi học tập](../reference/STAGE11_USER_STATED_EDUCATIONAL_SCOPE_20261029.md), [sổ trạng thái 7 cổng G1–G7](../reference/stage11_acceptance_gate_status_20261029.csv), [hướng dẫn Gemini](../guides/GEMINI_CHATBOT_SETUP_VI.md) và [hướng dẫn chạy Windows](../../README_VI.md).

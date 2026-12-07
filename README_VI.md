# BoneScope — Hướng dẫn cài đặt và sử dụng trên Windows

> **Phạm vi học tập và thực nghiệm cục bộ (`answer_ready=false`, 7 cổng G1–G7 `OPEN`).**
> BoneScope là nguyên mẫu đồ án kết hợp mô hình phân loại X-quang xương Swin-Tiny + Cross-Attention, quản lý ca SQLite và không gian tra cứu tài liệu RAG có truy vết nguồn. Kết quả là đầu ra thực nghiệm chưa hiệu chuẩn cho lâm sàng và **không** dùng để chẩn đoán, sàng lọc hay điều trị. Không nhập dữ liệu định danh người bệnh.

[English README](README.md) · [Gói trình diễn gọn](README_DEMO_VI.md) · [Báo cáo đồ án (Markdown)](docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.md) · [Báo cáo đồ án (Word DOCX)](docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.docx) · [Checklist trình diễn](docs/reports/PRODUCT_ACCEPTANCE_CHECKLIST_VI.md)

---

## 1. Hai không gian làm việc chính

| Giao diện | Địa chỉ cục bộ | Chức năng chính |
|---|---|---|
| **X-ray Workbench** | `http://127.0.0.1:8000/` | Tải ảnh X-quang + 22 trường metadata, xác thực thống nhất (≥ 1 vị trí giải phẫu và đúng 1 tư thế chụp), chạy suy luận Swin cục bộ (GPU/CPU), lưu hồ sơ ca/nhận xét/hiệu chỉnh trong `data/bonescope.db` và xem Dashboard. |
| **Research Studio** | `http://127.0.0.1:8765/` | **Tra cứu cục bộ** (không cần API key) trên 22 nguồn mở / 794 đoạn bằng BM25 + E5-small; **Phân tích ca X-quang** có tự khớp SHA-256 BTXRD và ánh xạ nhãn `LABEL_GUIDE`; **Hội thoại AI & Chat ảnh nhiều lượt** qua Google Gemini API (hoặc OpenRouter tùy chọn), lưu lịch sử văn bản và nguồn trong `data/chat_history.db`. |

Cả hai máy chủ chỉ bind `127.0.0.1`, bật `TrustedHostMiddleware` (`127.0.0.1`, `localhost`), kiểm tra `Origin` trên các thao tác ghi/xóa (`403` với yêu cầu cross-origin) và kiểm soát định dạng/kích thước/decompression bomb của ảnh tải lên.

---

## 2. Yêu cầu và cài đặt trên Windows

Cài **Python 3.11 64-bit** (bật Python Launcher `py -3.11`), **Git** và **Git LFS**, sau đó chạy trong PowerShell:

```powershell
git lfs install
git clone https://github.com/Minh1337/Bone-Xray.git
cd Bone-Xray
git lfs pull
```

Checkpoint `model/best_model.pt` được tải qua Git LFS. Không commit `.env`, database runtime (`data/*.db`), ảnh người bệnh hay log.

### Cài môi trường cho X-ray Workbench

```powershell
.\scripts\01_setup.bat
.\scripts\04_setup_api.bat
```

Không sao chép `.venv` giữa các máy khác nhau; hãy chạy lại script cài đặt trên từng máy.

### Cài môi trường cho Research Studio & chỉ mục RAG

```powershell
.\scripts\10_setup_chatbot.bat
.\.venv\Scripts\python.exe -m rag.build_index --download-model
.\.venv\Scripts\python.exe -m tools.chatbot_doctor
```

> Nếu chỉ muốn chạy bản chatbot gọn không cần checkpoint Swin/BTXRD, xem [README_DEMO_VI.md](README_DEMO_VI.md) và chạy một lượt bằng `scripts\11_setup_demo.bat`.

---

## 3. Khởi động ứng dụng

### X-ray Workbench (cổng 8000)

```powershell
.\scripts\07_start_ui.bat
```

- Trang phân tích: `http://127.0.0.1:8000/`
- Lịch sử ca: `http://127.0.0.1:8000/history`
- Dashboard thống kê: `http://127.0.0.1:8000/dashboard`
- Tài liệu API: `http://127.0.0.1:8000/docs`

*(Không chạy đồng thời `scripts\05_start_api.bat` và `scripts\07_start_ui.bat` vì cả hai dùng cổng 8000.)*

### Research Studio & Chatbot (cổng 8765)

```powershell
.\scripts\08_start_chatbot.bat
```

Hoặc chạy trong VS Code bằng cấu hình **💬 BoneScope: Chatbot tra cứu tài liệu** (`F5`), rồi mở `http://127.0.0.1:8765/`.

- **Tra cứu cục bộ:** hoạt động hoàn toàn trên máy, không cần API key; hiển thị đoạn trích có SHA-256, giấy phép và liên kết gốc.
- **Bật chế độ AI & Chat ảnh:** sao chép `.env.example` thành `.env`, điền `GEMINI_API_KEY` rồi khởi động lại máy chủ. BoneScope mặc định xoay nhóm **Gemini 3.5 Flash-Lite** và **Gemini 3.1 Flash-Lite** (`GEMINI_MODEL_POOL`) qua Google Gemini API, tự chuyển model còn lại và đặt cooldown khi gặp lỗi 429/503/504. Xem [hướng dẫn Gemini](docs/guides/GEMINI_CHATBOT_SETUP_VI.md) hoặc [hướng dẫn OpenRouter](docs/guides/OPENROUTER_CHATBOT_SETUP_VI.md).

---

## 4. Tóm tắt kết quả thực nghiệm & kiểm toán rò rỉ BTXRD

- **Tập test nội bộ 563 ảnh BTXRD** (`20261025_114249_590091`): Top-1 **87,39%**, Macro-F1 **0,6010** (riêng 270 ảnh có u: **73,70%** Top-1, **0,5567** Macro-F1 9 lớp u).
- **Phát hiện rò rỉ mục tiêu 100% trong 14 cột vị trí xương/khớp của BTXRD** ([record kiểm toán 07/12](docs/reference/stage12_btxrd_metadata_leakage_and_baseline_20261207.json)): toàn bộ **1.879/1.879 ca `no-tumor`** có 14 cột này bằng 0, còn **1.866/1.866 ca u** có ít nhất 1 cột bằng 1.
- **Đối chứng 5-fold StratifiedGroupKFold chỉ dùng metadata (0 pixel):** Random Forest đạt **77,41% / 0,4945** với đủ 22 trường nhưng giảm còn **48,38% / 0,2473** khi chỉ dùng **8 trường sạch** (`age`, `gender`, chi/chậu, tư thế).
- **Phản thực tế trên mẫu 250 ảnh phân tầng (`seed=20261031`):** ảnh thật đạt **77,6%** Top-1; ảnh đen đạt **38,0%** (`no-tumor` 1,000 và `synovial` 0,958 không đổi, còn `osteosarcoma` rơi từ `0,851 → 0,000`, chứng minh đóng góp hình ảnh thật của Swin); xóa riêng 14 cột xương/khớp đảo **225/225 (100%) ảnh u thành `no-tumor`**.

Xem phân tích đầy đủ trong [Báo cáo đồ án hiện hành (07/12/2026)](docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.md).

---

## 5. Kiểm thử, Audit và Replay

Cài dependency phát triển và chạy toàn bộ kiểm chứng cục bộ:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements_dev.txt
.\.venv\Scripts\python.exe -m pytest api_tests rag/tests tests ui_tests -q
.\.venv\Scripts\python.exe -m rag.audit
.\.venv\Scripts\python.exe -m rag.replay_reports
.\.venv\Scripts\python.exe -m tools.chatbot_doctor
.\.venv\Scripts\python.exe -m tools.verify_stage11_registers
node --check xray_web/app.js
node --check rag/demo_web/app.js
```

**Kết quả xác minh ngày 07/12/2026:**
- Full pytest: **241 passed, 0 failed, 0 skipped, 227 subtests passed** (gồm end-to-end Swin + E5 thật và Chrome browser smoke).
- RAG Audit & Replay (`stage11_policy_rerun_20261207_prompt_injection_v1`): **PASS** 22 nguồn / 794 đoạn, **16/16** báo cáo khớp ([audit](docs/reference/project_audit_20261207.json), [replay](docs/reference/project_replay_20261207.json)).
- `tools.chatbot_doctor`: **13/13 PASS** · `tools.verify_stage11_registers`: **24/24 PASS** (7/7 gate `OPEN`, `answer_ready=false`).
- API parity (mốc 12/11/2026): **3/3 ca tham chiếu đạt**, `max_score_delta = 0` ([record](docs/reference/project_verification_20261112.json)).

---

## 6. Danh mục tài liệu

- **Báo cáo chính:** [Báo cáo đồ án 07/12/2026 (MD)](docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.md) · [Báo cáo đồ án (DOCX)](docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.docx) · [Báo cáo kiến thức, kỹ năng & tiến độ](docs/reports/BAO_CAO_KIEN_THUC_KY_NANG_VA_TIEN_DO_BONESCOPE_20261114_VI.md) · [Checklist nghiệm thu demo](docs/reports/PRODUCT_ACCEPTANCE_CHECKLIST_VI.md)
- **Hướng dẫn kỹ thuật:** [Chỉ mục tài liệu `docs/`](docs/README.md) · [Cấu hình Gemini API](docs/guides/GEMINI_CHATBOT_SETUP_VI.md) · [Giao diện Research Studio](docs/guides/README_CHATBOT_UI_VI.md) · [Hội thoại chatbot](docs/guides/CHATBOT_CONVERSATION_VI.md) · [Kho nguồn RAG](docs/guides/README_RAG_CORPUS_VI.md) · [Chỉ mục RAG](docs/guides/README_RAG_INDEX_VI.md) · [Quy trình thực nghiệm](docs/guides/RESEARCH_WORKFLOW_VI.md) · [Hệ quy chiếu BTXRD](docs/guides/README_IMAGE_REFERENCE_VI.md)
- **Hồ sơ nghiên cứu & quản trị:** [Bàn giao kỹ thuật (`START_HERE_NEXT_CODEX_VI.md`)](START_HERE_NEXT_CODEX_VI.md) · [Trạng thái dự án](docs/PROJECT_STATUS_VI.md) · [Phòng thủ prompt injection](docs/reference/PROMPT_INJECTION_MITIGATIONS_VI.md) · [Phạm vi học tập](docs/reference/STAGE11_USER_STATED_EDUCATIONAL_SCOPE_20261029.md) · [Sổ trạng thái 7 cổng G1–G7](docs/reference/stage11_acceptance_gate_status_20261029.csv) · [Hồ sơ reviewer](docs/reference/STAGE11_REVIEWER_PACKET_VI.md)

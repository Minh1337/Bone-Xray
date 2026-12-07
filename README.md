<div align="center">

<img src="rag/demo_web/bonescope.svg" alt="BoneScope logo" width="64" height="64">

# BoneScope

**Multimodal Bone X-Ray Classification & Source-Backed Research Studio**

An educational local research platform combining a Swin-Tiny + Cross-Attention classifier with a provenance-checked hybrid RAG workspace, SQLite case/chat persistence, and empirical dataset-leakage diagnostics.

<p>
  <img alt="Scope: Educational Prototype" src="https://img.shields.io/badge/scope-educational%20prototype-0F766E">
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white">
  <img alt="PyTorch + FastAPI" src="https://img.shields.io/badge/stack-PyTorch%20%7C%20FastAPI%20%7C%20SQLite-1E293B">
  <img alt="Platform: Windows" src="https://img.shields.io/badge/platform-Windows-475569">
  <img alt="Tests: 241 Passing" src="https://img.shields.io/badge/tests-241%20passed%20%28227%20subtests%29-15803D">
  <img alt="RAG: 22 Sources / 794 Passages" src="https://img.shields.io/badge/RAG-22%20sources%20%2F%20794%20chunks-0369A1">
  <img alt="Status: answer_ready=false" src="https://img.shields.io/badge/answer__ready-false%20%28G1--G7%20OPEN%29-B45309">
</p>

<p>
  <a href="README_VI.md">Hướng dẫn tiếng Việt</a> ·
  <a href="README_DEMO_VI.md">Demo Package Guide</a> ·
  <a href="docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.md">Coursework Report (MD)</a> ·
  <a href="docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.docx">Coursework Report (DOCX)</a> ·
  <a href="docs/reports/BAO_CAO_KIEN_THUC_KY_NANG_VA_TIEN_DO_BONESCOPE_20261114_VI.md">Skills & Timeline</a> ·
  <a href="docs/reports/PRODUCT_ACCEPTANCE_CHECKLIST_VI.md">Demo Checklist</a>
</p>

</div>

> [!IMPORTANT]
> **Educational & experimental scope only (`answer_ready=false`, acceptance gates G1–G7 OPEN).**
> BoneScope is a local coursework prototype for studying multimodal X-ray models, metadata shortcut/leakage behavior, and verifiable RAG retrieval. Classifier outputs are uncalibrated softmax scores—not disease probabilities—and **must not** be used for diagnosis, screening, triage, or clinical care. Never upload identifiable patient data.

<div align="center">
  <img src="docs/media/bonescope-research-studio.webp" alt="BoneScope Research Studio dark mode interface showing local chat history, X-ray case entry point, and source-backed retrieval" width="920">
  <br>
  <em>BoneScope Research Studio running locally on Windows (port 8765).</em>
</div>

---

## Key Capabilities

BoneScope ships two loopback-only FastAPI workspaces backed by shared validation, SHA-256 provenance checks, and SQLite WAL storage:

| Workspace | Endpoint | Core Capabilities |
|---|---|---|
| **X-ray Workbench** | `http://127.0.0.1:8000/` | Upload authorized bone X-rays (JPG/PNG/BMP/TIFF ≤ 30 MiB, ≤ 25 MP) + 22 metadata fields; run local Swin-Tiny + Cross-Attention inference (CUDA/CPU); inspect Top-1/Top-3/all-10 softmax scores; persist cases, independent corrections, and notes in `data/bonescope.db`; view operational statistics dashboard. |
| **Research Studio** | `http://127.0.0.1:8765/` | **Offline Local Lookup** (no API key required) over 22 license-verified sources / 794 passages using hybrid BM25 + multilingual E5-small; **Swin Case Analysis** with exact SHA-256 BTXRD autofill (blocking ambiguous duplicate hashes) and transparent 10-class `LABEL_GUIDE` mapping; **Multi-Turn AI Chat & Vision Chat** via Google Gemini API (or optional OpenRouter) with `[S#]` source jump citations and text-only SQLite history (`data/chat_history.db`). |

---

## System Architecture

```mermaid
flowchart LR
    subgraph Local["Local Windows Machine (127.0.0.1 only)"]
        UI1["X-ray Workbench<br/>:8000 (xray_web/)"] --> API1["FastAPI X-ray & Case API<br/>(bonescope/)"]
        UI2["Research Studio<br/>:8765 (rag/demo_web/)"] --> API2["FastAPI RAG & Studio API<br/>(rag/demo_api.py)"]

        API1 --> VAL["Unified Validation<br/>(bonescope/validation.py)"]
        API2 --> VAL
        VAL --> SWIN["Swin-Tiny + Cross-Attention<br/>(model/best_model.pt)"]
        API1 --> DB1[("SQLite WAL<br/>data/bonescope.db")]

        API2 --> POL["Scope & Prompt Policy<br/>(rag/policy.py)"]
        POL --> RET["Hybrid Retriever<br/>BM25 + E5-small (794x384)"]
        API2 --> DB2[("SQLite WAL<br/>data/chat_history.db<br/>text + citations only")]
    end

    API2 -. "Optional AI / Vision modes<br/>(minimal context or ephemeral image)" .-> LLM["Google Gemini API<br/>(Flash-Lite pool + failover)<br/>or optional OpenRouter"]
```

---

## Experimental Results & Scientific Audit

All quantitative results below come from **in-source experiments on BTXRD** (the checkpoint's declared training source, where `patient_id` is absent and the original split cannot be reconstructed independently). Full reproducible records live in [stage11_xray_in_source_evaluation_20261103.json](docs/reference/stage11_xray_in_source_evaluation_20261103.json), [stage12_xray_subgroup_and_calibration_20261106.json](docs/reference/stage12_xray_subgroup_and_calibration_20261106.json), and [stage12_btxrd_metadata_leakage_and_baseline_20261207.json](docs/reference/stage12_btxrd_metadata_leakage_and_baseline_20261207.json).

### 1. Internal Training Split vs. Metadata Target-Leakage Audit

On the training run's internal 563-image BTXRD test split (`20261025_114249_590091`), the deployed checkpoint achieved **87.39% Top-1 accuracy** and **0.6010 Macro-F1** across 10 classes (**73.70% Top-1** and **0.5567 Macro-F1** across the 270 tumor images alone).

However, an automated audit of all **3,745 labeled BTXRD rows** (`tools/analyze_btxrd_metadata_leakage.py`) revealed **100% deterministic target leakage** in the 14 specific bone/joint columns (`femur`, `tibia`, `knee-joint`, …), which encode post-hoc *tumor location* rather than pre-diagnosis imaged anatomy:

- **1,879 / 1,879 (100.0%)** `no-tumor` rows have all 14 specific bone/joint columns set to `0` (only coarse `upper limb` / `lower limb` / `pelvis` is `1`).
- **1,866 / 1,866 (100.0%)** tumor rows have `>= 1` specific bone or joint column set to `1`.
- **48 / 50 (96.0%)** `synovial osteochondroma` rows have a joint flag (`sum_joints > 0`), and **168 / 263 (63.9%)** `multiple osteochondromas` rows mark `>= 2` bones (92.3% precision).

### 2. Metadata-Only Grouped-CV Baselines (0 Pixels, 5-Fold `StratifiedGroupKFold` by SHA-256)

| Metadata Feature Set (No X-Ray Image) | Model | Top-1 (10-class) | Macro-F1 (10-class) | Top-1 (9 tumor classes) | `no-tumor` F1 | `synovial` F1 | `osteosarcoma` F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| **All 22 fields** *(includes 14 leaky tumor-location cols)* | Random Forest | **77.41%** | **0.4945** | 54.66% | **0.9960** | **0.8636** | 0.4229 |
| **All 22 fields** *(includes 14 leaky tumor-location cols)* | Logistic Regression (balanced) | 69.93% | 0.4458 | 39.66% | **0.9984** | **0.9583** | 0.3776 |
| **8 leak-free fields only** *(age, gender, coarse region, view)* | Random Forest | **48.38%** | **0.2473** | 24.60% | 0.6497 | 0.2632 | 0.2462 |
| **8 leak-free fields only** *(age, gender, coarse region, view)* | Logistic Regression (balanced) | 15.22% | 0.1102 | 17.63% | 0.2176 | 0.0683 | 0.0418 |

### 3. Controlled Counterfactual Probes on the Deployed Swin Checkpoint (250 Stratified Images, 25/Class, `seed=20261031`)

| Evaluation Condition | Top-1 (10-class) | Top-3 | Macro-F1 | Top-1 (225 tumor imgs) | Key Diagnostic Insight |
|---|---:|---:|---:|---:|---|
| **Real X-ray + true 22 metadata** | **77.6%** | **94.0%** | **0.7759** | **75.11%** | In-source baseline (`osteosarcoma` F1 = **0.851**, `giant cell tumor` F1 = **0.756**). |
| **Real X-ray + zeroed metadata vector** | 48.0% | 72.0% | 0.4389 | — | 91/250 images change Top-1; calibration degrades (`ECE 0.0367 → 0.2075`). |
| **Pure black image (0 px) + true 22 metadata** | 38.0% | 58.8% | 0.3318 | 31.11% | `no-tumor` (**1.000**) & `synovial` (**0.958**) stay invariant; `osteosarcoma` & `GCT` collapse to **0.000**. |
| **Random noise image + true 22 metadata** | 36.8% | 65.2% | 0.3228 | 29.78% | Confirms +39.6 pts Top-1 true visual contribution from Swin on tumor subtypes. |
| **Real X-ray + only 14 bone/joint cols zeroed** | **10.0%** | 30.4% | 0.0182 | **0.00%** | **225 / 225 (100%)** real tumor X-rays flip to `no-tumor` when post-hoc tumor locations are omitted. |

**Takeaway:** The checkpoint **cannot** be used for tumor-vs-normal screening due to the BTXRD metadata schema leak, yet within tumor subtypes the Swin image branch delivers large genuine visual gains (`osteosarcoma` F1 **0.867** on internal test vs **0.423** metadata-only RF; **0.851** real image vs **0.000** black image on the 250-image probe). Future retraining should drop the 14 tumor-location columns and evaluate image-only vs. 8-feature leak-free fusion.

---

## Security, Provenance & Privacy Controls

- **Loopback & CSRF Hardening:** Both workspaces bind strictly to `127.0.0.1`, enforce `TrustedHostMiddleware` (`127.0.0.1`, `localhost`), validate `Origin` on mutating endpoints (`403` on cross-origin requests), and send `X-Content-Type-Options: nosniff` + `Cache-Control: no-store`.
- **Upload & Parser Safety:** Strict file-type, size, single-frame, pixel-count (≤ 25 MP), and Pillow `DecompressionBombWarning`/`DecompressionBombError` (`413`) validation on both X-ray and vision-chat endpoints; uploaded filenames are minimized to generic `uploaded-image.<ext>`.
- **Prompt-Injection Defense in Depth:** Keyword guard (`rag/policy.py`), single-JSON-payload history packing in `rag/conversation.py` (client-supplied `assistant` messages are never elevated into model turns), DOM text-node Markdown rendering without `innerHTML` (XSS-safe), and a single fixed local retrieval tool with zero shell/file/web tools. See [PROMPT_INJECTION_MITIGATIONS_VI.md](docs/reference/PROMPT_INJECTION_MITIGATIONS_VI.md).
- **Cryptographic Provenance:** SHA-256 verification spans `model/best_model.pt`, `bonescope/inference.py`, 22 RAG sources (13 NCI + 9 CC BY 4.0 papers), 794 chunks, the `794×384` E5 index, and BTXRD manifest rows.
- **Minimal External Data Flow:** Offline X-ray inference and **Tra cứu cục bộ** never leave the machine. Optional AI modes send only the prompt, bounded recent history, retrieved passages, or a minimal server-built Top-3 case summary (never X-ray pixels or age/sex/site metadata); Vision Chat sends only the ephemeral image for that request and never stores image bytes in SQLite.

---

## Quick Start on Windows

### Prerequisites

- **Windows 10/11 (64-bit)**
- **Python 3.11 (64-bit)** with Python Launcher (`py -3.11`)
- **Git** and **Git LFS** (required to pull `model/best_model.pt`)

### 1. Clone & Install Base Environment

```powershell
git lfs install
git clone https://github.com/Minh1337/Bone-Xray.git
cd Bone-Xray
git lfs pull
.\scripts\01_setup.bat
```

### 2. Launch X-ray Workbench (Port 8000)

```powershell
.\scripts\04_setup_api.bat
.\scripts\07_start_ui.bat
```

Open `http://127.0.0.1:8000/` (Interactive Swagger docs at `http://127.0.0.1:8000/docs`).

### 3. Launch Research Studio & RAG Chatbot (Port 8765)

```powershell
.\scripts\10_setup_chatbot.bat
.\.venv\Scripts\python.exe -m rag.build_index --download-model
.\.venv\Scripts\python.exe -m tools.chatbot_doctor
.\scripts\08_start_chatbot.bat
```

Open `http://127.0.0.1:8765/` and choose **Tra cứu cục bộ** to search all 22 sources offline with zero API key.

To enable optional AI drafting and Vision Chat, copy [`.env.example`](.env.example) to `.env`, add your `GEMINI_API_KEY`, and restart the server. By default, BoneScope rotates the high-quota Flash-Lite pool (`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`) via the direct Google Gemini API with automatic failover and cooldown on `429`/`503`/`504`. See [GEMINI_CHATBOT_SETUP_VI.md](docs/guides/GEMINI_CHATBOT_SETUP_VI.md) (or [OPENROUTER_CHATBOT_SETUP_VI.md](docs/guides/OPENROUTER_CHATBOT_SETUP_VI.md) for optional OpenRouter routing).

### 4. Build a Compact Chatbot-Only Demo Package

```powershell
.\.venv\Scripts\python.exe -m tools.package_demo --force
```

Generates `dist/BoneScope-Chatbot-Demo.zip` from a strict source allowlist (excluding `.env`, SQLite databases, datasets, caches, index, and checkpoints). See [README_DEMO_VI.md](README_DEMO_VI.md).

---

## Verification & Reproducibility

Install test dependencies (`pip install -r requirements_dev.txt`) and run the verification suite:

```powershell
.\.venv\Scripts\python.exe -m pytest api_tests rag/tests tests ui_tests -q
.\.venv\Scripts\python.exe -m rag.audit
.\.venv\Scripts\python.exe -m rag.replay_reports
.\.venv\Scripts\python.exe -m tools.chatbot_doctor
.\.venv\Scripts\python.exe -m tools.verify_stage11_registers
```

| Verification Suite (Last Run: 2026-12-07) | Result | Record |
|---|---|---|
| Full Regression + Browser Smoke + Real Swin/E5 E2E | **241 passed, 0 failed, 0 skipped** (227 subtests) | Verified locally with mocked LLM traffic |
| RAG Provenance & Integrity Audit | **PASS** — 22 sources / 794 chunks, 0 errors | [project_audit_20261207.json](docs/reference/project_audit_20261207.json) |
| RAG Deterministic Replay (`20261207` bundle) | **PASS** — 16/16 reports match, 0 metric drift | [project_replay_20261207.json](docs/reference/project_replay_20261207.json) |
| BTXRD Leakage & Counterfactual Diagnostic | **OK** — 3,745 rows + 250-image CUDA probe | [stage12_btxrd_metadata_leakage_and_baseline_20261207.json](docs/reference/stage12_btxrd_metadata_leakage_and_baseline_20261207.json) |
| Stage 11 Register QA & Local Doctor | **PASS** — 24/24 refs (7/7 gates OPEN) · 13/13 checks | `tools.verify_stage11_registers` · `tools.chatbot_doctor` |
| API vs. Local Inference Parity (2026-11-12) | **PASS** — 3/3 reference cases (`max_delta = 0`) | [project_verification_20261112.json](docs/reference/project_verification_20261112.json) |

---

## Repository Map

| Path | Responsibility |
|---|---|
| [`bonescope/`](bonescope/) · [`xray_web/`](xray_web/) | Swin + Cross-Attention inference, unified metadata validation, FastAPI X-ray/Case API, SQLite persistence, and Workbench UI |
| [`rag/`](rag/) · [`rag/demo_web/`](rag/demo_web/) | Corpus builder, E5 + BM25 hybrid retrieval, scope/prompt policy, Gemini/OpenRouter generation, SQLite chat history, and Research Studio UI |
| [`tools/`](tools/) · [`scripts/`](scripts/) | Windows setup/launch scripts, checkpoint evaluation, BTXRD leakage/calibration analytics, DOCX exporter, demo packager, and local diagnostics |
| [`api_tests/`](api_tests/) · [`rag/tests/`](rag/tests/) · [`tests/`](tests/) · [`ui_tests/`](ui_tests/) | 241 automated unit, API, security, provenance, end-to-end, and Chrome browser regression tests |
| [`docs/reports/`](docs/reports/) · [`docs/guides/`](docs/guides/) · [`docs/reference/`](docs/reference/) | Coursework reports (MD/DOCX), Windows/provider guides, frozen RAG replay bundles, and Stage 11 governance registers |

---

## Documentation Index

- **Reports:** [Coursework Report (07/12/2026, MD)](docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.md) · [Coursework Report (DOCX)](docs/reports/BAO_CAO_DO_AN_BONESCOPE_20261207_VI.docx) · [Skills & Timeline Report](docs/reports/BAO_CAO_KIEN_THUC_KY_NANG_VA_TIEN_DO_BONESCOPE_20261114_VI.md) · [Demo Acceptance Checklist](docs/reports/PRODUCT_ACCEPTANCE_CHECKLIST_VI.md)
- **Setup & Usage:** [Vietnamese Guide (`README_VI.md`)](README_VI.md) · [Demo Package Guide](README_DEMO_VI.md) · [Google Gemini API Setup](docs/guides/GEMINI_CHATBOT_SETUP_VI.md) · [Research Studio UI Guide](docs/guides/README_CHATBOT_UI_VI.md) · [RAG Index Guide](docs/guides/README_RAG_INDEX_VI.md)
- **Governance & Handoff:** [Handoff Notes (`START_HERE_NEXT_CODEX_VI.md`)](START_HERE_NEXT_CODEX_VI.md) · [Project Status](docs/PROJECT_STATUS_VI.md) · [Source Registry (`sources.json`)](rag/data/sources.json) · [Prompt Injection Mitigations](docs/reference/PROMPT_INJECTION_MITIGATIONS_VI.md) · [Stage 11 Gate Register](docs/reference/stage11_acceptance_gate_status_20261029.csv)

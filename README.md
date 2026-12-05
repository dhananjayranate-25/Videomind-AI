<div align="center">

<!-- Animated Wave Header -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:4f46e5,50:06b6d4,100:10b981&height=210&section=header&text=VideoMind%20AI&fontSize=58&fontColor=ffffff&animation=fadeIn&fontAlignY=38&desc=Don%27t%20Watch%20the%20Entire%20Video.%20Learn%20Everything%20That%20Matters.&descAlignY=62&descSize=18" width="100%" alt="VideoMind AI Animated Banner" />

<!-- Animated Typing Tagline -->
<a href="https://git.io/typing-svg">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=21&duration=3000&pause=900&color=38BDF8&center=true&vCenter=true&multiline=false&width=780&lines=15-Hour+YouTube+Videos+%E2%86%92+Word-to-Word+Summaries+in+Seconds;English+%E2%86%94+Marathi+%E2%86%94+Hindi+%E2%86%94+Gujarati+%E2%86%94+15%2B+Languages;Dual-LLM+Auto-Failover%3A+Gemini+3.1+%E2%86%94+OpenAI+GPT-4o-mini;One-Click+DOCX+%E2%80%A2+Unicode+PDF+%E2%80%A2+Code+ZIP+%E2%80%A2+RAG+AI+Chat" alt="Typing SVG" />
</a>

<br/>

<!-- Tech Stack Badges -->
![Next.js](https://img.shields.io/badge/Next.js_15-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![React](https://img.shields.io/badge/React_19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python_3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini_3.1-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI_GPT--4o--mini-412991?style=for-the-badge&logo=openai&logoColor=white)

<br/>

[Features](#-key-features) • [Architecture](#-system-architecture) • [Quick Start](#-quick-start) • [AI Failover](#-dual-llm-routing--auto-failover) • [Exports](#-multilingual-exports)

</div>

---

## ✨ Key Features

| Module | What It Does |
| :--- | :--- |
| 🎬 **Long-Video Ingestion (Up to 15+ Hours)** | Chunked segmentation (`Chunk Size` & `Frame Interval` controls), YouTube caption extraction, FFmpeg audio/frame windowing, and checkpointed background workers. |
| 🧠 **8-Mode AI Understanding** | Generates **Quick Summary**, **Detailed Summary**, **Start-to-End Chronological Summary**, **Chapter-wise Notes**, **Topic Grouping**, **Study Notes**, **Key Concepts**, and **Interview Q&A** — formatted in clean ~4-line readable paragraphs. |
| 🌐 **True Multilingual Translation** | Convert summaries, chapters, transcripts, and documents across **Marathi (`mr`), Hindi (`hi`), English (`en`), Gujarati (`gu`), Kannada (`kn`), Tamil (`ta`), Telugu (`te`), Bengali (`bn`), French, Spanish, Japanese**, and more while preserving technical terms (`AI`, `DSA`, `RAG`, `API`). |
| 🤖 **Dual-LLM Auto-Failover & Admin Monitor** | Switch between **Gemini First → Auto-shift OpenAI** or **OpenAI First → Auto-shift Gemini** from `/admin`, run a **1-click Live API Health Test**, and track daily tokens, requests, and remaining quota. |
| 💬 **RAG Video AI Chatbot** | Ask any question in any language (`Ask AI Chat`) and get instant grounded answers with **clickable video timestamps** that jump straight to the exact moment. |
| 📄 **Instant Document Exports** | Download **Summary DOCX**, **Complete DOCX**, **Unicode Devanagari/Indic PDF** (`Nirmala.ttc`), **Full Transcript (`.txt`)**, **Code Bundle (`.zip`)**, and **Markdown (`.md`)** notes with embedded visuals & ~4-line paragraphs. |
| 💻 **Code & Visual Extraction** | Detects IDE code blocks, PPT slides, diagrams, flowcharts, and charts with line-by-line explanations and syntax-highlighted diffs. |

---

## 🏗 System Architecture

```mermaid
flowchart LR
    U["YouTube Link / Video Upload"] --> S1["Section 1: Chunked Ingestion<br/>FFmpeg + Captions + Segments"]
    S1 --> S2["Section 2: AI Understanding<br/>Chapters + 8 Summaries + Teaching Style"]
    S2 --> TR["Multilingual Engine<br/>Parallel Chunking + Term Preservation"]
    TR -->|"Primary"| GM["Gemini 3.1 Flash Lite"]
    GM -.->|"Auto-Failover on Error/Timeout"| OA["OpenAI GPT-4o-mini"]
    S2 --> S3["Section 3: Code & Visual Extractor<br/>OCR + Slides + Diagrams"]
    S2 --> S4["Section 4: RAG Vector QA & Exports"]
    S4 --> CHAT["AI Chat + Timestamps"]
    S4 --> EXP["DOCX • Unicode PDF • ZIP • MD • TXT"]
```

<details>
<summary><b>📁 Click to expand full repository structure</b></summary>

```text
VIDEO MIND AI/
├── .env.example
├── docker-compose.yml
├── backend/
│   ├── alembic/                      # Database migrations (0001–0006)
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py               # JWT auth & query token support for downloads
│   │   │   └── routes/
│   │   │       ├── admin.py          # API usage, quota limits, AI routing & live API test
│   │   │       ├── analysis.py       # Section 2 summaries, chapters & on-demand translation
│   │   │       ├── auth.py           # Register, login, profile
│   │   │       ├── chat.py           # RAG video Q&A & saved study notes
│   │   │       ├── code_visuals.py   # Code blocks & extracted visual slides/diagrams
│   │   │       ├── exports.py        # DOCX, Unicode PDF, TXT, Code ZIP, Markdown exports
│   │   │       ├── health.py         # DB, Redis, FFmpeg health checks
│   │   │       ├── jobs.py           # Live progress & checkpointed retry
│   │   │       └── videos.py         # YouTube validation & video pipeline trigger
│   │   ├── core/                     # Config, SQLAlchemy WAL/Postgres DB, JWT security
│   │   ├── models/                   # Video, VideoAnalysis, TranscriptSegment, APIUsageLog, etc.
│   │   ├── services/
│   │   │   ├── ai/                   # llm_client (Gemini↔OpenAI), translator, pipeline, summarizer
│   │   │   ├── code/                 # Code detector & line-by-line explainer
│   │   │   ├── export/               # docx_generator & pdf_generator (Nirmala.ttc Unicode)
│   │   │   ├── frames/               # Frame & visual analyzer
│   │   │   └── rag/                  # Knowledge chunk indexer & QA service
│   │   └── workers/                  # Celery + local_background_worker fallback
│   └── tests/                        # Automated E2E tests (Sections 1–4 & Admin)
└── frontend/
    └── src/
        ├── app/
        │   ├── page.tsx              # Home (YouTube URL / Upload / Quick Overview)
        │   ├── dashboard/page.tsx    # KPI Dashboard
        │   ├── analyzer/page.tsx     # Video Analyzer
        │   ├── videos/[id]/page.tsx  # Live progress, player & 12-tab AI workspace
        │   ├── admin/page.tsx        # AI Model Switcher, Live API Test & Usage Quota
        │   ├── history/page.tsx      # Searchable Video History
        │   ├── projects/page.tsx     # Project Management
        │   └── settings/page.tsx     # Theme & Pipeline Preferences
        └── components/               # AIAnalysisWorkspace, AIChatPanel, DownloadDocumentsPanel, etc.
```

</details>

---

## 🚀 Quick Start

<details open>
<summary><b>1. Backend Setup (FastAPI + Python 3.11)</b></summary>

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# Configure API keys in backend/.env
# GEMINI_API_KEY=your_gemini_key
# OPENAI_API_KEY=your_openai_key   # Optional: used as primary or auto-failover

uvicorn app.main:app --port 8000 --workers 2
```

</details>

<details open>
<summary><b>2. Frontend Setup (Next.js 15 Production Mode)</b></summary>

```powershell
cd frontend
npm install
npm run build
npm run start
```

Open **[http://localhost:3000](http://localhost:3000)** in your browser.

</details>

---

## 🔄 Dual-LLM Routing & Auto-Failover

Go to **`/admin`** in the web app to configure live AI routing without restarting the server:

* **Provider Priority**:
  * `Gemini First → Auto-shift OpenAI` *(default)*
  * `OpenAI First → Auto-shift Gemini`
  * `Gemini Only` / `OpenAI Only`
* **Live Health Check**: Click **`Test Both APIs`** to ping both Gemini and OpenAI in real time with latency (`ms`) and quota status.
* **Quota Tracking**: View daily requests, input/output tokens, errors, and remaining daily limits per provider.

---

## 📚 Multilingual Exports

* **Website Reading**: Switch `Summary Language` anytime — all summaries auto-format into clean **~4-line paragraphs** and persist in local storage + SQLite/PostgreSQL for instant reopening.
* **Summary PDF / DOCX**: 1-click download from the workspace header (`Summary PDF (MR)`, `Summary DOCX (MR)`) or custom section builder in **Download Documents**.
* **Indic Script Support**: PDF generator automatically loads Windows `Nirmala.ttc` / Noto Devanagari with HarfBuzz text shaping so **Marathi, Hindi, Gujarati, Kannada, Tamil**, and **Telugu** render crisply with zero `???` placeholders.

---

<details>
<summary><b>🧪 Running Automated Tests</b></summary>

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v tests/test_section2_ai.py tests/test_section4_rag_exports_e2e.py tests/test_admin_usage.py
```

</details>

<div align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:10b981,50:06b6d4,100:4f46e5&height=100&section=footer" width="100%" alt="Footer Wave" />
</div>

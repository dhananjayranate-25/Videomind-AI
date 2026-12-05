<div align="center">

<!-- Animated Wave Hero Banner -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:4f46e5,50:06b6d4,100:10b981&height=230&section=header&text=VideoMind%20AI&fontSize=62&fontColor=ffffff&animation=twinkling&fontAlignY=36&desc=Watch%20Less.%20Understand%20Everything.%20(15-Hour%20Videos%20%E2%86%92%20Structured%20Notes)&descAlignY=62&descSize=17" width="100%" alt="VideoMind AI Animated Banner" />

<!-- Animated Typing Headline -->
<a href="https://github.com/dhananjayranate-25/Videomind-AI">
  <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=700&size=21&duration=2800&pause=850&color=38BDF8&center=true&vCenter=true&multiline=false&width=840&lines=%F0%9F%9A%80+15-Hour+YouTube+Videos+%E2%86%92+Word-to-Word+Summaries+in+Seconds;%F0%9F%8C%90+English+%E2%86%94+Marathi+%E2%86%94+Hindi+%E2%86%94+Gujarati+%E2%86%94+Kannada+%E2%86%94+15%2B+Languages;%E2%9A%A1+Dual-LLM+Auto-Failover%3A+Gemini+3.1+%E2%86%94+OpenAI+GPT-4o-mini;%F0%9F%93%84+4-Line+Paragraph+UI+%E2%80%A2+Unicode+PDF+%E2%80%A2+DOCX+%E2%80%A2+Code+ZIP+%E2%80%A2+RAG+Chat" alt="Animated Typing Tagline" />
</a>

<br/><br/>

<!-- Tech Stack & Repo Badges -->
[![Next.js](https://img.shields.io/badge/Next.js_15-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React_19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript_5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python_3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Gemini](https://img.shields.io/badge/Gemini_3.1-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![OpenAI](https://img.shields.io/badge/OpenAI_GPT--4o--mini-412991?style=for-the-badge&logo=openai&logoColor=white)](https://platform.openai.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge)](https://opensource.org/licenses/MIT)

<br/>

[Overview](#-project-overview) • [Highlights](#-standout-highlights) • [Features](#-complete-feature-matrix) • [Workflow](#-end-to-end-workflow) • [Architecture](#-system-architecture) • [Setup](#-installation--setup) • [Dependencies](#-dependencies) • [Author](#-author--license)

</div>

<!-- Animated Section Divider -->
<img src="https://capsule-render.vercel.app/api?type=rect&color=0:4f46e5,50:06b6d4,100:10b981&height=3" width="100%" alt="divider" />

## 📖 Project Overview

**VideoMind AI** is a full-stack SaaS platform engineered to transform **short tutorials or 15-hour YouTube courses** into structured, multilingual study guides, code repositories, and interactive Q&A — **without watching the entire video**.

Even if an original video is in **English, Hindi, or Marathi**, VideoMind AI ingests the full timeline via chunked processing, detects chapters, extracts code & visual slides, formats summaries into crisp **~4-line paragraphs**, translates everything into your preferred language (preserving technical terms like `AI`, `DSA`, `RAG`, `API`), and exports ready-to-read **DOCX & Unicode PDF** documents in seconds.

<!-- Animated Live Pipeline Preview -->
<div align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=15&duration=2600&pause=1200&color=10B981&background=0F172A&center=true&vCenter=true&width=780&height=46&lines=%24+videomind+analyze+%22https%3A%2F%2Fyoutu.be%2F15hr-python-course%22+--lang+mr;%E2%9C%94+10%2C317+Captions+%E2%80%A2+183+Chapters+%E2%80%A2+100%25+Coverage+%E2%80%A2+Ready+in+22.3s!+%F0%9F%8E%89" alt="Animated Pipeline Preview" />
</div>

---

## 🌟 Standout Highlights

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🎬 15-Hour Video Scale</h3>
      <p>Handles 10-minute clips to <b>15+ hour courses</b> without crashing using configurable <code>Chunk Size</code> & <code>Frame Interval</code> controls and checkpointed background workers.</p>
    </td>
    <td width="50%" valign="top">
      <h3>📖 4-Line Paragraph Readability</h3>
      <p>No giant walls of text — every summary on the website, DOCX, and PDF is cleanly split into <b>~4-line paragraphs</b> with balanced spacing.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🌐 15+ Languages & Unicode PDF</h3>
      <p>Convert summaries & notes into <b>Marathi, Hindi, Gujarati, Kannada, Tamil, Telugu, Bengali, English</b> & more with HarfBuzz-shaped <code>Nirmala.ttc</code> PDF rendering.</p>
    </td>
    <td width="50%" valign="top">
      <h3>⚡ Dual-LLM Auto-Failover</h3>
      <p>Switch between <b>Gemini First → OpenAI</b> or <b>OpenAI First → Gemini</b> in <code>/admin</code>, run a <b>1-click Live API Test</b>, and monitor daily token quotas.</p>
    </td>
  </tr>
</table>

---

## ✨ Complete Feature Matrix

| Module | Capabilities |
| :--- | :--- |
| 🧠 **8-Mode AI Understanding** | **Quick Summary**, **Detailed Summary**, **Start-to-End Chronological Summary**, **Chapter-wise Notes**, **Topic Grouping**, **Study Notes**, **Important Points**, and **Interview Q&A**. |
| 💬 **RAG AI Video Chatbot** | Ask questions in any language (`Ask AI Chat`) and get grounded answers with **clickable video timestamps** that jump directly to the exact moment. |
| 💻 **Code & Visual Extraction** | Detects IDE code blocks (with line-by-line explanations) plus PPT slides, diagrams, flowcharts, and charts from video frames. |
| 📄 **One-Click Exports** | **Summary DOCX**, **Complete DOCX**, **Summary PDF**, **Complete PDF**, **Full Transcript (`.txt`)**, **Code Bundle (`.zip`)**, and **Markdown (`.md`)** notes. |
| ⚡ **0ms Instant Workspace** | Keep-mounted 12-tab UI + `localStorage` & SQLite WAL caching so reopening videos and switching tabs is instantaneous. |
| 🛡 **Admin Quota & Health** | Live daily requests, input/output tokens, error tracking, adjustable quota limits, model switcher, and **Test Both APIs** ping tool. |

---

## 🔄 End-to-End Workflow

```mermaid
sequenceDiagram
    actor User
    participant UI as Next.js 15 UI (localhost:3000)
    participant API as FastAPI Backend (127.0.0.1:8000)
    participant AI as Gemini 3.1 ↔ OpenAI Failover
    participant Out as DOCX / Unicode PDF / RAG Chat

    User->>UI: Paste YouTube URL + Pick Language & Chunk Size
    UI->>API: POST /api/v1/videos/youtube
    API->>API: Section 1: Chunked Captions / Audio / Frames
    API->>AI: Section 2: Chapters + 8 Summaries + Parallel Translation
    AI-->>API: Structured Multilingual JSON (Auto-Failover Protected)
    API-->>UI: 100% Complete (Saved in DB + localStorage)
    User->>UI: Read 4-Line Paragraphs / Switch Language / Ask AI Chat
    User->>Out: Click Summary PDF / Summary DOCX / Complete Bundle
    Out-->>User: Instant Unicode Document Download
```

---

## 🛠 Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React 19, TypeScript 5.7, Tailwind CSS, Lucide Icons |
| **Backend** | FastAPI, Python 3.11+, SQLAlchemy 2.0, Alembic, Pydantic v2, Uvicorn (Multi-Worker) |
| **AI & Translation** | Google Gemini (`gemini-3.1-flash-lite`), OpenAI (`gpt-4o-mini` / `gpt-4o`), Dual-LLM Auto-Failover, Parallel Chunk Translator, RAG Vector Search (`pgvector`) |
| **Media & OCR** | `ffmpeg` (`imageio-ffmpeg`), `youtube-transcript-api`, `pytesseract`, `Pillow` |
| **Document Engines** | `python-docx` (DOCX), `fpdf2` + `uharfbuzz` (Unicode Devanagari/Indic PDF via `Nirmala.ttc`) |
| **Queue & Storage** | Celery + Redis (with automatic `local_background_worker` fallback), SQLite (WAL mode) / PostgreSQL, Local / S3-MinIO |

---

## 🏗 System Architecture

```mermaid
flowchart TB
    FE["Next.js 15 Production UI<br/>localhost:3000"] -->|"REST + JWT Bearer / Query Token"| API["FastAPI 2-Worker Server<br/>127.0.0.1:8000"]
    API --> AUTH["Auth & Preferences"]
    API --> VID["Video Ingestion & Jobs<br/>Celery / Local Worker"]
    API --> AI["AI Pipeline & Parallel Translator<br/>Gemini ↔ OpenAI Auto-Failover"]
    API --> RAG["RAG Chatbot & Saved Notes"]
    API --> EXP["DOCX / Unicode PDF / ZIP / MD"]
    API --> ADM["Admin Quota, Routing & Live Health Test"]
    AI --> DB[("SQLite WAL / PostgreSQL")]
    VID --> ST[("Local / S3 Storage")]
```

<details>
<summary><b>📁 Click to expand full folder structure</b></summary>

```text
VIDEO MIND AI/
├── .env.example                      # Sample environment configuration
├── .gitignore                        # Excludes .env, *.db, .venv, node_modules, .next
├── docker-compose.yml                # Multi-container Postgres, Redis, Backend, Frontend setup
├── README.md                         # Project documentation
├── backend/
│   ├── alembic/                      # Database migrations (0001–0006)
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py               # JWT auth & query token support for file downloads
│   │   │   └── routes/
│   │   │       ├── admin.py          # API usage, quota limits, AI routing & live API test
│   │   │       ├── analysis.py       # Summaries, chapters, transcript & on-demand translation
│   │   │       ├── auth.py           # User registration, login & profile
│   │   │       ├── chat.py           # RAG video Q&A & personal saved notes
│   │   │       ├── code_visuals.py   # Extracted code blocks & visual slides/diagrams
│   │   │       ├── exports.py        # DOCX, Unicode PDF, TXT, Code ZIP & Markdown exports
│   │   │       ├── files.py          # Authenticated artifact file streaming
│   │   │       ├── health.py         # Database, Redis & FFmpeg health checks
│   │   │       ├── jobs.py           # Live job status & checkpointed retry
│   │   │       ├── preferences.py    # Theme, default language & chunk settings
│   │   │       ├── projects.py       # Project CRUD
│   │   │       └── videos.py         # YouTube URL validation & processing pipeline
│   │   ├── core/                     # Config, SQLAlchemy DB, security, rate limiting, errors
│   │   ├── models/                   # SQLAlchemy ORM models (Video, VideoAnalysis, APIUsageLog, etc.)
│   │   ├── schemas/                  # Pydantic v2 schemas
│   │   ├── services/
│   │   │   ├── ai/                   # llm_client (Gemini↔OpenAI), translator, pipeline, summarizer
│   │   │   ├── audio/                # FFmpeg audio extraction & segmentation
│   │   │   ├── code/                 # Code detector & line-by-line explainer
│   │   │   ├── export/               # docx_generator & pdf_generator (Nirmala.ttc Unicode)
│   │   │   ├── frames/               # Frame extraction, OCR & visual analyzer
│   │   │   ├── jobs/                 # Job manager & ETA calculation
│   │   │   ├── rag/                  # Embeddings, indexer & QA chatbot
│   │   │   ├── storage/              # Local & S3/MinIO storage backend
│   │   │   └── usage_tracker.py      # Non-blocking API usage logger
│   │   └── workers/                  # Celery tasks & local_background_worker fallback
│   ├── requirements.txt              # Python dependencies
│   └── tests/                        # Automated E2E & unit tests
└── frontend/
    ├── package.json                  # Node.js dependencies & scripts
    └── src/
        ├── app/
        │   ├── page.tsx              # Home page
        │   ├── dashboard/page.tsx    # KPI Dashboard
        │   ├── analyzer/page.tsx     # YouTube Analyzer & Upload
        │   ├── videos/[id]/page.tsx  # Live progress, video player & 12-tab AI workspace
        │   ├── admin/page.tsx        # AI Model Switcher, Live API Test & Usage Quota
        │   ├── history/page.tsx      # Searchable Video History
        │   ├── projects/page.tsx     # My Projects
        │   ├── settings/page.tsx     # Theme & Pipeline Settings
        │   ├── login/page.tsx        # Login
        │   ├── register/page.tsx     # Register
        │   └── global-error.tsx      # Global client error boundary
        ├── components/               # AIAnalysisWorkspace, AIChatPanel, DownloadDocumentsPanel, etc.
        ├── context/AppContext.tsx    # Auth & theme context
        └── lib/                      # Typed API client & TypeScript interfaces
```

</details>

---

## 🚀 Installation & Setup

### Prerequisites
* **Python** `3.11+`
* **Node.js** `20+` and **npm**
* **FFmpeg** (auto-resolved from `PATH` or bundled via `imageio-ffmpeg`)
* **Gemini API Key** (and optionally **OpenAI API Key** for dual-LLM auto-failover)

### 1. Clone & Configure Environment

```bash
git clone https://github.com/dhananjayranate-25/Videomind-AI.git
cd Videomind-AI
```

Create `.env` and `backend/.env` from `.env.example`:

```env
GEMINI_API_KEY=your_gemini_api_key_here
OPENAI_API_KEY=your_openai_api_key_here   # Optional: primary or auto-failover
JWT_SECRET_KEY=change-this-to-a-secure-secret
```

### 2. Run Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000 --workers 2
```

Swagger API Docs: **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**

### 3. Run Frontend (Next.js 15 Production Mode)

```powershell
cd frontend
npm install
npm run build
npm run start
```

Open **[http://localhost:3000](http://localhost:3000)** in your browser.

<details>
<summary><b>🐳 Optional: Run with Docker Compose</b></summary>

```bash
docker compose up --build
```

</details>

---

## 📦 Dependencies

<details>
<summary><b>🐍 Backend Python Dependencies (backend/requirements.txt)</b></summary>

| Package | Purpose |
| :--- | :--- |
| `fastapi>=0.115.0`, `uvicorn[standard]>=0.32.0` | High-performance async REST API server |
| `sqlalchemy==2.0.36`, `alembic>=1.14.0`, `psycopg[binary]>=3.2.0` | ORM, database migrations, SQLite/PostgreSQL support |
| `pydantic>=2.9.0`, `pydantic-settings>=2.6.0`, `email-validator>=2.2.0` | Request/response validation & env config |
| `PyJWT>=2.9.0`, `bcrypt>=4.2.0` | JWT authentication & password hashing |
| `celery>=5.4.0`, `redis>=5.2.0` | Distributed background job queue |
| `httpx>=0.27.2`, `python-multipart>=0.0.12`, `boto3>=1.35.0` | HTTP LLM/translation client, file uploads & S3 storage |
| `imageio-ffmpeg>=0.5.1`, `pillow>=10.4.0`, `pytesseract>=0.3.13` | Audio/frame extraction & OCR visual analysis |
| `python-docx>=1.1.2`, `fpdf2>=2.8.1`, `uharfbuzz>=0.40.0` | DOCX & Unicode Indic/Devanagari PDF export |
| `youtube-transcript-api>=1.2.0`, `pgvector>=0.3.6`, `pytest>=8.3.0` | YouTube captions, vector RAG & automated testing |

</details>

<details>
<summary><b>⚛️ Frontend Node Dependencies (frontend/package.json)</b></summary>

| Package | Version | Purpose |
| :--- | :--- | :--- |
| `next` | `^15.1.6` | React App Router framework & production server |
| `react`, `react-dom` | `^19.0.0` | UI rendering |
| `lucide-react` | `^0.468.0` | Clean vector icons |
| `typescript` | `^5.7.2` | Type safety |
| `tailwindcss`, `postcss`, `autoprefixer` | `^3.4.17` | Responsive dark/light UI styling |

</details>

<details>
<summary><b>🔌 Key API Endpoints & 🧪 Automated Tests</b></summary>

* `POST /api/v1/auth/register` & `POST /api/v1/auth/login` — JWT authentication
* `POST /api/v1/videos/youtube` & `GET /api/v1/videos/{id}` — Ingest YouTube video & check progress
* `GET /api/v1/videos/{id}/analysis?summary_lang=mr` — Fetch/translate 8-mode summaries & chapters
* `GET /api/v1/videos/{id}/transcript?lang=mr` — Word-to-word original + translated transcript
* `GET /api/v1/videos/{id}/export/docx` & `/export/pdf` & `/export/code` & `/export/summary` — Document exports
* `POST /api/v1/videos/{id}/chat` — Multilingual RAG AI Q&A with timestamp citations
* `GET /api/v1/admin/api-usage`, `PUT /api/v1/admin/ai-routing`, `POST /api/v1/admin/test-apis` — Admin usage, model failover & live API health test

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v tests/test_section2_ai.py tests/test_section4_rag_exports_e2e.py tests/test_admin_usage.py
```

</details>

---

## 👤 Author & 📄 License

<div align="center">

**Built with ❤️ by [Dhananjay Ranate (@dhananjayranate-25)](https://github.com/dhananjayranate-25)**

[![GitHub Profile](https://img.shields.io/badge/GitHub-dhananjayranate--25-181717?style=for-the-badge&logo=github)](https://github.com/dhananjayranate-25)
[![Repository](https://img.shields.io/badge/Repo-Videomind--AI-4f46e5?style=for-the-badge&logo=github)](https://github.com/dhananjayranate-25/Videomind-AI)
[![MIT License](https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge)](https://opensource.org/licenses/MIT)

*Distributed under the **MIT License** — free to use, modify, and build upon with attribution.*

<br/>

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:10b981,50:06b6d4,100:4f46e5&height=115&section=footer&animation=twinkling" width="100%" alt="Footer Wave" />

</div>

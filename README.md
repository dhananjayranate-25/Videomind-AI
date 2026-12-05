<div align="center">

<!-- Animated Wave Header -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:4f46e5,50:06b6d4,100:10b981&height=210&section=header&text=VideoMind%20AI&fontSize=58&fontColor=ffffff&animation=fadeIn&fontAlignY=38&desc=Don%27t%20Watch%20the%20Entire%20Video.%20Learn%20Everything%20That%20Matters.&descAlignY=62&descSize=18" width="100%" alt="VideoMind AI Animated Banner" />

<!-- Animated Typing Tagline -->
<a href="https://git.io/typing-svg">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=20&duration=3000&pause=900&color=38BDF8&center=true&vCenter=true&multiline=false&width=820&lines=15-Hour+YouTube+Videos+%E2%86%92+Word-to-Word+Summaries+in+Seconds;English+%E2%86%94+Marathi+%E2%86%94+Hindi+%E2%86%94+Gujarati+%E2%86%94+Kannada+%E2%86%94+15%2B+Languages;Dual-LLM+Auto-Failover%3A+Gemini+3.1+%E2%86%94+OpenAI+GPT-4o-mini;One-Click+DOCX+%E2%80%A2+Unicode+PDF+%E2%80%A2+Code+ZIP+%E2%80%A2+RAG+AI+Chat" alt="Typing SVG" />
</a>

<br/>

<!-- Badges -->
![Next.js](https://img.shields.io/badge/Next.js_15-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![React](https://img.shields.io/badge/React_19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript_5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python_3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini_3.1-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI_GPT--4o--mini-412991?style=for-the-badge&logo=openai&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge)

<br/>

[Overview](#-project-overview) • [Features](#-key-features) • [Workflow](#-how-it-works-workflow) • [Tech Stack](#-tech-stack) • [Architecture](#-system-architecture) • [Setup](#-installation--setup) • [Dependencies](#-dependencies) • [Author](#-author--license)

</div>

---

## 📖 Project Overview

**VideoMind AI** is a full-stack SaaS platform built to turn **short lectures or 15-hour YouTube courses** into structured, readable, multilingual study material — **without watching the entire video**.

Whether a video is in **English, Hindi, or Marathi**, VideoMind AI ingests the full timeline using chunked processing, extracts transcripts, chapters, code blocks, and visual slides, translates everything into your chosen language (while preserving technical terms like `AI`, `DSA`, `RAG`, `API`), and lets you **chat with the video** or **export ready-to-read DOCX & Unicode PDF documents** formatted in clean ~4-line paragraphs.

---

## ✨ Key Features

| Category | Capabilities |
| :--- | :--- |
| 🎬 **Long-Duration Video Engine** | Processes short clips up to **15+ hour courses** (`Chunk Size` & `Frame Interval` controls) with checkpointed background jobs and live progress ETA. |
| 🧠 **8-Mode AI Understanding** | Generates **Quick Summary**, **Detailed Summary**, **Start-to-End Chronological Summary**, **Chapter-wise Notes**, **Topic Grouping**, **Study Notes**, **Important Points**, and **Interview Q&A**. |
| 📖 **Clean 4-Line Paragraph Formatting** | Long walls of text are automatically split every ~4 lines across the website UI, DOCX, and PDF exports for effortless reading. |
| 🌐 **True Multilingual Conversion** | Switch output language anytime (**Marathi, Hindi, English, Gujarati, Kannada, Tamil, Telugu, Bengali, French, Spanish, Japanese**, etc.) with parallel chunked translation and local DB + browser caching. |
| 🤖 **Dual-LLM Auto-Failover & Admin** | Configure **Gemini First → Auto-shift OpenAI** or **OpenAI First → Auto-shift Gemini** in `/admin`, run a **1-click Live API Health Test**, and monitor daily tokens, requests, and remaining quota. |
| 💬 **RAG AI Video Chatbot** | Ask any question in any language (`Ask AI Chat`) and receive grounded answers with **clickable video timestamps** that jump directly to that moment in the player. |
| 💻 **Code & Visual Extraction** | Extracts IDE programming code (with line-by-line explanations) plus PPT slides, diagrams, flowcharts, and charts from video frames. |
| 📄 **Instant Exports** | One-click **Summary DOCX**, **Complete DOCX**, **Unicode Indic PDF** (`Nirmala.ttc` + HarfBuzz shaping), **Full Transcript (`.txt`)**, **Code Bundle (`.zip`)**, and **Markdown (`.md`)** notes. |

---

## 🔄 How It Works (Workflow)

```mermaid
flowchart LR
    A["1. Paste YouTube URL or Upload Video"] --> B["2. Choose Target Language, Chunk Size & Frame Interval"]
    B --> C["3. Section 1: Chunked Ingestion & Captions"]
    C --> D["4. Section 2: Chapters, 8 Summaries & Teaching Style"]
    D --> E["5. Read 4-Line Paragraph Summaries on Web"]
    D --> F["6. Ask Questions in AI Chat (Timestamped Answers)"]
    D --> G["7. Download Multilingual DOCX / Unicode PDF / ZIP / MD"]
```

1. **Submit Video**: Paste a YouTube link (or upload an authorized video) on `/` or `/analyzer` and pick your **Target Language**, **Chunk Size (sec)**, and **Frame Interval (sec)**.
2. **Automated Processing**: Section 1 extracts captions/audio segments & visual frames; Section 2 builds chapters, 8 summary modes, and instructor teaching reconstruction.
3. **Instant Reading & Language Switching**: Open the video workspace (`/videos/[id]`), switch `Summary Language` anytime, and browse 12 instant-switch tabs (`Overview`, `Quick Summary`, `Detailed Summary`, `Complete Summary`, `Full Transcript`, `Chapter-wise Notes`, `Instructor Teaching Style`, `Code Extraction`, `Image Gallery`, `Image Explanations`, `AI Chat`, `Download Documents`).
4. **Export & Share**: Click **`Summary DOCX`**, **`Summary PDF`**, or use **`Download Documents`** for custom sections, full transcripts, code ZIPs, and personal saved notes.

---

## 🛠 Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router), React 19, TypeScript 5.7, Tailwind CSS, Lucide Icons |
| **Backend** | FastAPI, Python 3.11+, SQLAlchemy 2.0, Alembic, Pydantic v2, Uvicorn |
| **AI & Translation** | Google Gemini (`gemini-3.1-flash-lite`), OpenAI (`gpt-4o-mini` / `gpt-4o`), Dual-LLM Auto-Failover, Parallel Chunk Translator, RAG Vector Search (`pgvector`) |
| **Media & OCR** | `ffmpeg` (`imageio-ffmpeg`), `youtube-transcript-api`, `pytesseract`, `Pillow` |
| **Document Generation** | `python-docx` (DOCX), `fpdf2` + `uharfbuzz` (Unicode Indic/Devanagari PDF via `Nirmala.ttc`) |
| **Queue & Storage** | Celery + Redis (with automatic `local_background_worker` fallback), SQLite (WAL mode) / PostgreSQL, Local / S3-MinIO Storage |

---

## 🏗 System Architecture & Folder Structure

```mermaid
flowchart TB
    FE["Next.js 15 Frontend<br/>localhost:3000"] -->|"REST + JWT Bearer / Query Token"| API["FastAPI Backend<br/>127.0.0.1:8000"]
    API --> AUTH["Auth & Preferences"]
    API --> VID["Video Ingestion & Jobs<br/>Celery / Local Worker"]
    API --> AI["AI Pipeline & Translator<br/>Gemini ↔ OpenAI Failover"]
    API --> RAG["RAG Chatbot & Notes"]
    API --> EXP["DOCX / Unicode PDF / ZIP / MD"]
    API --> ADM["Admin Quota & Live API Health"]
    AI --> DB[("SQLite WAL / PostgreSQL")]
    VID --> ST[("Local / S3 Storage")]
```

<details>
<summary><b>📁 Click to expand complete folder structure</b></summary>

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

### 1. Clone the Repository

```bash
git clone https://github.com/dhananjayranate-25/Videomind-AI.git
cd Videomind-AI
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and `backend/.env`, then add your API keys:

```env
GEMINI_API_KEY=your_gemini_api_key_here
OPENAI_API_KEY=your_openai_api_key_here   # Optional: primary or auto-failover
JWT_SECRET_KEY=change-this-to-a-secure-secret
```

### 3. Start the Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000 --workers 2
```

Backend API & Swagger Docs: **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**

### 4. Start the Frontend (Next.js 15 Production Mode)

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

---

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

* **Author**: **Dhananjay Ranate** ([@dhananjayranate-25](https://github.com/dhananjayranate-25))
* **Repository**: [github.com/dhananjayranate-25/Videomind-AI](https://github.com/dhananjayranate-25/Videomind-AI)
* **License**: Distributed under the **MIT License**. Free to use, modify, and build upon with attribution.

<div align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:10b981,50:06b6d4,100:4f46e5&height=100&section=footer" width="100%" alt="Footer Wave" />
</div>

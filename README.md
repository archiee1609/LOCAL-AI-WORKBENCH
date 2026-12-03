<p align="left">
  <img src="Logo.png" alt="LenAI Logo" width="88" />
</p>

# LenAI – Your Intelligence. Your Way

[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen.svg)]()
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Frontend-Streamlit-FF4B4B.svg)](https://streamlit.io/)
[![Ollama](https://img.shields.io/badge/Ollama-Local%20LLM-black.svg)](https://ollama.com/)

**LenAI – Your Intelligence. Your Way** (`LOCAL-AI-WORKBENCH`) is a local-first AI workspace built with **Ollama**, **FastAPI**, and **Streamlit** across **Windows**, **macOS**, and **Linux**.

---

## Key Features

* **Unified Chat Workspace (`💬 Chat`)**:
  * Real-time streaming with locally hosted Ollama models and an active model selector docked inside the chat input bar.
  * Persistent per-user conversation history via the **Recent Chats** popover (`New Chat`, inline rename, pin/unpin, search filter, and delete).
  * Native `+` multi-file attachments in the chat input (up to 5 files: PDF, DOCX, spreadsheets, code, and images).
  * **Topic-Aware Context Routing**: Automatically isolates follow-up requests across different topics inside a single chat session so unrelated tasks (such as drafting emails) do not pull in previous device lookups.
* **Lenovo Field & Technical Integrations**:
  * **Automatic PSREF Spec Lookup**: Entering a Lenovo Machine Type (`MT`, e.g. `83J2`) or Machine Type Model (`MTM`, e.g. `83J2003NIN`) in chat automatically fetches and cites official specifications from `psref.lenovo.com` with local SQLite caching (or query directly with `/psref`).
  * **Lenovo Tips & Issues (`📚 Lenovo Tips & Issues`)**: Full-text indexed knowledge base (`Tips & Resources/`) covering workbooks, periodic CSV/Markdown updates, and inline part-removal video playback. Surfaced automatically when explicitly requested (`/tips` or asking for tips/known issues/removal videos).
  * **SOPs & Policies Knowledge Base**: Automatically indexes PDFs and policy images with OCR from `SOPs & Policies/` and injects relevant snippets strictly for policy/process questions or `/sop`.
* **In-Chat Commands & Agents**:
  * `/report` — Synthesizes structured executive reports with downloadable **PDF**, **DOCX**, **XLSX**, **PPTX**, **HTML**, and **ZIP** bundles.
  * `/code` — Workspace inspection, unified diffs, approval-based file edits, and sandboxed `pytest` runs.
  * `/search` — Live web search & Wikipedia lookup (respects privacy toggle).
  * `/pull <model>` — Pull Ollama models directly inside chat with live progress tracking.
* **Multi-User Auth, RBAC & Admin Console**:
  * Directory sync from `Account Management.xlsx` into SQLite with strict per-user chat isolation and separate per-user workspaces (`workspace/<username>/`).
  * Admin tabs for **👥 Account Management** (users, password management, hardware-tuned model advisor & downloader, Settings, SQLite hot backups, AI Tool Memory Hub) and **📊 Audit & Analytics** (token usage, active users, and event logs).
* **Dynamic Hardware Load Balancing & Voice**:
  * Live CPU, RAM, and GPU telemetry (NVIDIA, AMD, Intel, Apple Silicon, Qualcomm) that automatically tunes Ollama thread allocation and safe context limits.
  * Voice transcription & offline TTS endpoints (`/api/voice`) with PyAV audio resampling.

---

## Quick Start

### Prerequisites
* **Python**: `3.10+`
* **Ollama**: Installed locally from [ollama.com](https://ollama.com) (listens on `http://127.0.0.1:11434`)
* **Node.js `18+`** *(optional, only needed if building the React SPA in `frontend/`)*

### Installation

#### Windows
```powershell
scripts\install.bat
```
*(Or install Python dependencies directly with `pip install -r requirements.txt`.)*

#### macOS & Linux
```bash
chmod +x scripts/*.sh
./scripts/install.sh
```

### Launching LenAI

#### Streamlit Studio (Recommended — `http://127.0.0.1:8501`)
* **Windows**: Run `start_streamlit.bat`, `.\scripts\start_streamlit.ps1`, or:
  ```powershell
  python streamlit_app.py
  ```
* **macOS / Linux**:
  ```bash
  ./scripts/start_streamlit.sh
  ```

#### FastAPI Backend Server (`http://127.0.0.1:8000`)
* **Windows**: `start.bat` or `.\scripts\start.ps1`
* **macOS / Linux**: `./scripts/start.sh`

#### Stopping Services
* **Windows**: `stop.bat` or `scripts\stop.bat`
* **macOS / Linux**: `./scripts/stop.sh`

---

## Project Structure

```text
LOCAL-AI-WORKBENCH/
├── backend/
│   ├── app/
│   │   ├── main.py                       # FastAPI server & lifespan initialization
│   │   ├── api/                          # REST API routers (chat, psref, kb, coding, accounts, reports, voice, etc.)
│   │   ├── core/                         # Config, workspace security, command runner, telemetry & load balancer
│   │   ├── database/                     # WAL-mode SQLite connection & schema migrations (incl. FTS5)
│   │   ├── schemas/                      # Pydantic validation schemas
│   │   └── services/                     # Ollama client, context router, PSREF, Lenovo KB, SOPs, coding, reports
│   ├── tests/                            # Pytest test suite
│   ├── requirements.txt                  # Python dependencies
│   └── run.py                            # Standalone Uvicorn launcher
├── frontend/                             # Optional React + TypeScript SPA
├── scripts/                              # Windows (.bat/.ps1) & Unix (.sh) install/start/stop helpers
├── docs/
│   ├── OLLAMA_GUIDE.md
│   ├── SECURITY_GUIDE.md
│   └── BACKUP_GUIDE.md
├── Tips & Resources/                     # Lenovo Known Tips workbooks, CSV/Markdown updates & video links
├── SOPs & Policies/                      # Policy PDFs and images indexed automatically with OCR
├── data/                                 # Local SQLite database (workbench.db) & hot backups
├── workspace/                            # Per-user sandboxed coding/file workspaces
├── Account Management.xlsx               # Multi-user directory source for RBAC & workspace provisioning
├── streamlit_app.py                      # Main Streamlit application & launcher
├── start_streamlit.bat / start.bat / stop.bat
├── requirements.txt
└── .env.example
```

---

## Running Tests

Run all offline backend, security, service, and headless Streamlit UI tests:
```bash
python -m pytest backend/tests --ignore=backend/tests/test_live_ollama.py -v
```

Run the full test suite (requires a running local Ollama instance with installed models):
```bash
python -m pytest backend/tests -v
```

Build check for the optional React frontend:
```bash
cd frontend && npm run build
```

---

## Security & Privacy Highlights

1. **Loopback Binding (`127.0.0.1`)**: Services bind to loopback by default with CORS restricted to local origins.
2. **Per-User Workspace Sandboxing**: File tools resolve canonical paths and reject parent traversal (`../`), null bytes, and oversized payloads outside `workspace/<username>/`.
3. **Controlled Command Execution**: Terminal commands run non-elevated inside the workspace, block destructive system commands, enforce execution timeouts, and log to SQLite (`command_audit_log`).
4. **Offline-First Defaults**: Local prompts, memories, and files stay local (`ENABLE_WEB_SEARCH=false` by default in `.env.example`), with hot SQLite backups under `data/backups/`.

---

## Additional Documentation
* [Ollama Integration Guide](docs/OLLAMA_GUIDE.md)
* [Security & Permissions Guide](docs/SECURITY_GUIDE.md)
* [Database Backup & Recovery Guide](docs/BACKUP_GUIDE.md)

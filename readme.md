# StudyDesk · SmartStudy AI

![Python](https://img.shields.io/badge/Python-3.11%E2%80%933.13%20(3.12%20tested)-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1.3-000000?logo=flask&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.8.0-F7931E?logo=scikit-learn&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Local%20Storage-003B57?logo=sqlite&logoColor=white)

An explainable, local-first study planner and revision assistant for **DBMS**, **Operating Systems (OS)**, **Computer Networks (CN)**, and **Machine Learning (ML)**.

Choose a subject, select topics, enter your available study time in minutes or hours, and optionally attach a PDF of your own notes. **StudyDesk** builds a feasible schedule, generates time-sized revision notes with worked examples and a separate practice answer key, and runs a live countdown timer—completely locally with no external AI APIs.

---

## Table of Contents

- [Key Features](#key-features)
- [StudyDesk Dashboard](#studydesk-dashboard)
- [How Study Time & Scheduling Work](#how-study-time--scheduling-work)
- [PDF Retrieval (NLP) & Privacy](#pdf-retrieval-nlp--privacy)
- [Tech Stack & Project Structure](#tech-stack--project-structure)
- [Getting Started](#getting-started)
- [Running Tests](#running-tests)
- [Contributors](#contributors)
- [References](#references)

---

## Key Features

- **4 Core CS Subject Catalogues (SQLite + Editable JSON):**
  - **DBMS**, **Operating Systems (OS)**, **Computer Networks (CN)**, and **Machine Learning (ML)** seeded from structured JSON data files.
- **Topic Search & Selection:** Search by topic name, unit, or abbreviation; select up to 12 topics per plan or launch a dedicated session directly from **Subjects**.
- **Flexible Time Budget:** Enter study time in **Minutes** or **Hours** (fractional hours are rounded to the nearest minute).
- **Time-Sized Rich Notes:** Automatically adapts note depth to your allocated time, featuring authored explanations, stepped worked examples, common mistakes, formulas, answered practice questions, and a final recap.
- **Optional PDF Sentence Retrieval (TF-IDF + Cosine Similarity):** Upload your own text-based PDF (up to 20 MiB, first 180 pages) to extract page-cited excerpts alongside built-in notes.
- **Session Timer & Progress Tracking:** Live countdown timer (retains the same deadline across page refreshes), per-topic completion checkboxes, local student profiles, and important-topic bookmarks.
- **Offline Exports:** Export complete study packs as **Markdown** or **HTML** (dark screen theme + light print theme for saving to PDF).

---

## StudyDesk Dashboard

- Navy sidebar navigation with pastel subject cards and quick access to saved notes, PDF upload, and topic bookmarks.
- Dedicated **Subjects** library showing full authored topic material before starting a timed plan.
- **Adjust inputs** workflow to regenerate a new plan while preserving previous plan snapshots and study history.
- Confirmed session deletion that cleanly removes a saved session's notes and progress.

---

## How Study Time & Scheduling Work

### 1. Transparent Priority Rules

For each selected topic, the planner computes urgency from confidence and configured difficulty:

```text
need = (5 - self_reported_confidence) / 4
difficulty = (configured_difficulty - 1) / 4
priority = 0.75 × need + 0.25 × difficulty
```

- The dashboard supplies a neutral confidence value of `3` to the planner.
- Selected topics receive their study time first; longer blocks include related catalogue material, and separate prerequisite refreshers are added when the time budget allows.
- Spare minutes are distributed toward configured duration targets within the total budget; topics that do not fit appear under **For later** in the saved plan.

### 2. Automatic Note Sizing

| Topic Time | Generated Material |
| --- | --- |
| **1–4 minutes** | Definition and essential points |
| **5–7 minutes** | Short revision pack with an example where available |
| **8–19 minutes** | More explanation and practice |
| **20–39 minutes** | Fuller notes, with related concepts from 25 minutes |
| **40–120 minutes** | Full topic notes, plus progressively more related concepts, examples, and practice |

> Open **Subjects** anytime to view the full catalogue notes regardless of session length.

---

## PDF Retrieval (NLP) & Privacy

1. `pypdf` extracts selectable text while preserving original PDF page numbers (up to **20 MiB** and the first **180 pages**).
2. Candidate sentences are matched against meaningful topic names and aliases.
3. `TfidfVectorizer` learns vocabulary and word weights from the query and candidate sentences.
4. **Cosine similarity** ranks relevant sentences, with a small redundancy penalty to avoid repeating the same idea.
5. Selected excerpts are clearly labelled with source filename and page numbers, separate from authored catalogue notes.

**Important Notes:**
- Unsupervised, document-specific retrieval only—no external API keys, cloud inference, pretrained LLM downloads, or invented accuracy figures.
- Image-only scanned PDFs do not undergo OCR; password-protected or malformed files show a clear error and allow continuing with built-in notes.
- Raw PDF files are **not** stored in SQLite; only selected excerpts, filenames, and page numbers are saved in the plan snapshot.
- Local profiles are convenience workspaces (no authentication or production access control); do not deploy publicly with private user data.

---

## Tech Stack & Project Structure

- **Backend:** Python, Flask (`3.1.3`)
- **NLP & PDF Processing:** `scikit-learn` (`TfidfVectorizer`, `cosine_similarity`), `pypdf`
- **Persistence:** SQLite (`var/smartstudy.sqlite3`) with numbered, additive migrations (`Students`, `Subjects`, `Topics`, `StudyPlans`, `PlanItems`, `Bookmarks`, `SchemaMigrations`)
- **Frontend:** Jinja2 HTML templates, CSS, Vanilla JavaScript

```text
smartstudy_AI/
├── app.py                        # Local Flask server, routes, and CLI entry point
├── smartstudy/
│   ├── catalog.py                # Catalogue validation, cycle detection & search
│   ├── planner.py                # Prerequisite graph, priority & time allocation
│   ├── notes.py                  # PDF extraction, TF-IDF retrieval & note sizing
│   ├── db.py                     # SQLite migrations, profiles, plans & sessions
│   └── exports.py                # Offline HTML and Markdown study packs
├── data/                         # Editable JSON catalogues (DBMS, OS, CN, ML)
├── templates/ & static/          # StudyDesk UI templates, CSS, JS, and assets
├── tests/                        # Engine, catalogue, storage, notes & UI tests
├── docs/
│   ├── IMPLEMENTATION_REPORT.md  # Verified features, test results & limitations
│   ├── PRESENTATION_GUIDE.md     # Demo sequence and viva preparation
│   └── TOPIC_CATALOG.md          # Topic catalogue overview
├── requirements.txt
├── requirements-dev.txt
├── run_windows.bat               # Windows one-click launcher
└── run.sh                        # macOS / Linux launcher
```

> **Note:** To use a separate test database, set `SMARTSTUDY_DB_PATH` before launching. To extend a subject, add a valid topic entry to `data/*.json` and restart the app.

---

## Getting Started

### Windows (Recommended Launcher)

1. Install **Python 3.12** (Python 3.11–3.13 supported) with the Python launcher (`py`) or **Add Python to PATH** enabled.
2. Clone or extract the repository into a local folder.
3. Double-click **`run_windows.bat`**.

The launcher creates `.venv`, installs dependencies on first run (internet required for first setup), and opens **http://127.0.0.1:8501**. Press `Ctrl+C` in the terminal window to stop the server.

*(If `py -3.12` is missing, run `py install 3.12` in Command Prompt and verify with `py -3.12 --version`.)*

### Manual Windows Setup

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py --open-browser
```

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Then open **http://127.0.0.1:8501** in your browser.

---

## Running Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Tests run against temporary databases and do not affect your `var/smartstudy.sqlite3` study history.

---

## Contributors

| Contributor | GitHub | Role & Key Contributions |
| --- | --- | --- |
| **Vaibhav Chaurasia** | [@chaurasiavaibhav7842-coder](https://github.com/chaurasiavaibhav7842-coder) | Repository Owner & Initial Project Architecture |
| **Krish Agrawal** | [@krishagrawal07](https://github.com/krishagrawal07) | Core Contributor — Replaced Streamlit with the StudyDesk Flask dashboard (`app.py`, `templates/`, `static/`, `docs/`), improved topic selection, practice sets & progress tracking, and scaled time-sized notes/practice with session duration (`smartstudy/`, `tests/`) |
| **Abhishek Singh** | [@abhisheksinghml85-stack](https://github.com/abhisheksinghml85-stack) | Contributor — Project Documentation, README Structuring, Local Setup & Verification |

---

## References

- [scikit-learn `TfidfVectorizer`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [scikit-learn `cosine_similarity`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html)
- [pypdf Text Extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html)

*Built-in notes and self-checks are original educational summaries intended for revision and should be cross-checked with your course syllabus where exact terminology matters.*

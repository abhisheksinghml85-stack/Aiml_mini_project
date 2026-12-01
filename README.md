# SmartStudy AI

**A simple, explainable study assistant for DBMS, Operating Systems, Computer Networks and Machine Learning.**

On the StudyDesk dashboard, open a subject card to browse topics, or select topics directly in **Create Study Session**. Enter the time you have in minutes or hours. **Start Study** opens your first topic and starts a live countdown for the full time you entered. Notes are sized to each topic's study block, and very short sessions can start with a quick overview. Tick **Mark topic complete** to add it to Progress. You can add a PDF from Quick Access or use the built-in notes offline.

## What's new in 2.1

- A StudyDesk dashboard with a navy sidebar, pastel subject cards and quick access to notes and PDFs.
- Expanded topic material: explanations, worked examples with steps, common mistakes, answered practice questions, formulas where useful, and a final recap.
- Three note-depth options: **Match my time**, **Quick revision**, and **More detailed**.
- A live session countdown, a completion checkbox, and a Progress page listing completed topics.
- Complete HTML and Markdown exports. The HTML pack uses a dark screen theme and a light print theme for saving as PDF.

### Update your existing copy

1. Stop the running app with **Ctrl+C** in its terminal window.
2. Extract the new ZIP into a temporary folder. Copy the **contents of its `smartstudy_ai` folder** into your existing project folder, replacing matching files. Include `.streamlit` and `ui` for the dashboard theme and styles.
3. Keep your existing **`var` folder** (saved study history) and **`.venv` folder** (installed environment). The release ZIP does not contain either folder.
4. Double-click `run_windows.bat` again, then refresh the browser.
5. Create a new plan to see expanded notes. For an older plan, open **Study Plan → Adjust inputs → Start Study**. Older plans retain their original notes and session history.

If you prefer a fresh copy, extract and run it in a new folder; that copy starts with empty history. You can keep the old folder as a backup.

## Start on Windows

1. Install **Python 3.12** with the Python launcher or **Add Python to PATH** enabled.
2. **Extract the whole ZIP** into a folder on your computer.
3. Open that folder and **double-click `run_windows.bat`**.

The launcher creates the project environment, installs the required packages on first use, and starts the app at **http://localhost:8501** with browser auto-open enabled. **The first setup needs internet.** Later launches reuse the installed packages; installation runs again only if `requirements.txt` changes.

Keep the launcher window open while using the app. Press **Ctrl+C** to stop it. If the browser does not open automatically, enter **http://localhost:8501** in your browser after the server starts. If Streamlit asks for an optional email address, press Enter to skip it.

Python is required. The launcher accepts Python 3.11–3.13 and prefers the tested Python 3.12. It binds the server to your own computer at `127.0.0.1:8501`.

### Python runtime not found

If the terminal says `No runtime installed that matches 3.12`, the Python install manager is available but that runtime is missing. Open Command Prompt and run:

```bat
py install 3.12
py -3.12 --version
```

After the version command prints Python 3.12, run `run_windows.bat` again. Installing the manager alone does not install every Python version. See the [official Windows Python instructions](https://docs.python.org/3/using/windows.html).

The launcher now requires a real interpreter response and catches all nonzero command statuses, including negative exit codes. It never deletes an existing environment or study database automatically.

### Manual Windows setup

If you prefer a terminal, open one in the extracted project folder and run:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless false
```

If your Python launcher does not recognize `-3.12`, install Python 3.12 or use the equivalent `python` command for your supported Python installation. The tested runtime is Python 3.12.

## Start on macOS or Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Internet is needed for the first dependency installation. The installed app, built-in notes, planning and PDF processing work locally. Opening reference links requires internet.

## What works

- Four subject catalogues, stored in SQLite and seeded from editable JSON data files.
- Search by topic name, unit or abbreviation. Select up to twelve topics for one plan.
- A separate confidence rating from 1 to 5 for each selected topic.
- A hard study-time budget, with reasons for recommendations and deferred topics.
- Prerequisite refreshers before dependent topics, unless the learner explicitly marks prerequisite basics as familiar.
- Time-sized notes with explanations, complete worked examples, common mistakes, answered practice and recaps. Choose additional detail explicitly when needed.
- Optional PDF sentence retrieval using scikit-learn TF-IDF and cosine similarity.
- Page citations for PDF excerpts, with a clear distinction between uploaded excerpts and built-in support.
- Saved study sessions, with one checkbox per topic to record or undo completion.
- Profile and subject separation; history survives an application restart.
- Downloadable offline HTML study packs and Markdown notes. HTML packs can be printed to PDF in the browser.

## The five inputs

| Input | Meaning |
| --- | --- |
| Subject | DBMS, OS, CN or ML |
| Topics | One or more searchable catalogue topics |
| Confidence | Optional familiarity rating from 1 to 5 in **Study options**, defaulting to 3 |
| Study time | The maximum time for study blocks, entered in minutes or hours |
| Optional PDF | The learner's text-based subject notes; not required |

The original synopsis is reference material. This implementation follows the revised confidence-first mini-project scope. It does not require quiz marks, fabricate missing scores, or claim that the new PDF feature was part of the original approved synopsis. The original quiz-score formula is not applied when there are no quiz scores.

### Choose the amount of detail

| Setting | Behaviour |
| --- | --- |
| Match my time | Allocated blocks up to 7 minutes receive a compact pack; 8–19 minutes receive more explanation; blocks of 20 minutes or more receive fuller notes |
| Quick revision | Keeps essential explanation and an example, with a smaller selection of support |
| More detailed | Includes every available structured explanation, example, formula, practice answer and recap for the topic |

The usual content budgets are about 250, 450 and 650 study words for the three automatic time tiers. These are soft caps: complete examples or explanations are not cut mid-sentence, and short source material is never padded to a target length. Lower confidence favours explanatory support; higher confidence favours practice when space is limited. The detailed setting overrides the note-length cap, but never changes the study schedule's hard time budget.

Reading estimates use **180 words per minute** and include practice answers. This is a stated estimate, not a measured reading speed; solving examples and recalling material take additional time. Every topic's full material can also be opened in **Topic library** before creating a plan.

## The ML and planning explanation

### PDF relevance uses basic NLP

1. pypdf reads selectable text and keeps its PDF page numbers.
2. Candidate sentences must contain a meaningful topic name or alias.
3. `TfidfVectorizer` learns vocabulary and word importance from the query and candidate sentences.
4. Cosine similarity ranks sentences by topic relevance.
5. A small redundancy penalty avoids repeatedly selecting the same idea.
6. The time budget controls how many excerpts and supporting points are shown.

This is document-specific, unsupervised text retrieval. It is not a generative language model or a supervised predictor of student performance. There is no external API key, cloud inference call, pretrained model download or invented accuracy figure.

Without a PDF, the app selects from original built-in topic notes. PDF retrieval can miss diagrams, formulas, synonyms and surrounding context. A similarity score is not a fact-check or a confidence score about truth.

### Scheduling uses transparent rules

For a selected topic:

```text
need = (5 - self_reported_confidence) / 4
difficulty = (configured_difficulty - 1) / 4
priority = 0.75 × need + 0.25 × difficulty
```

Prerequisites inherit the urgency of their selected dependents. The planner validates the dependency graph, tries to fit complete topic and prerequisite groups, then allocates remaining time to foundation blocks. The standard minimum is five minutes for a selected topic and three minutes for a prerequisite refresher. When none of the selected topics fit, the app uses the available time for an overview of one selected topic. Configured smaller topic durations remain respected.

Spare minutes are distributed toward configured duration targets, with more emphasis on the selected topics. Every block is divided into learning, practice and recall. Their minutes sum exactly to the block duration. The total allocation never exceeds the supplied budget; unused time and deferred topics are shown explicitly. The algorithm is a deterministic heuristic, not a guarantee of an optimal schedule.

Unknown prerequisite confidence remains unassessed. Studying a prerequisite does not prove mastery. If you already know the prerequisite basics, select the explicit checkbox; the app records that assumption with the plan.

## PDF behaviour

- Maximum file size: 20 MiB. At most the first 180 pages are processed.
- Text extraction is bounded; truncated or skipped pages produce feedback.
- Password-protected or malformed files produce a clear error. Remove the upload to continue without it.
- Image-only scans do not undergo OCR. The app falls back to built-in notes when no selectable relevant text is available.
- Definitions, explanations, worked examples, formulas, practice answers and recaps are authored catalogue material, even when key points include PDF excerpts. The two sources remain clearly labelled.
- PDF text is escaped for HTML display and exports. It is treated as content, not instructions or executable code.
- Raw PDF files are not saved to the application database. Selected excerpts, source filename and page numbers are retained in the saved plan.

## Data and persistence

The app creates its own database at `var/smartstudy.sqlite3` on first launch. It does not connect to or overwrite an old SmartStudy database. The repository listed in the supplied synopsis contained only a README when inspected; there was no existing application or data migration to preserve.

`smartstudy/db.py` contains an additive, numbered schema migration. Catalogue records are upserted; saved plans and session history are not reset during startup. SQL is parameterized, writes are transactional, and composite foreign keys prevent a plan item from referencing another subject's topic.

The core tables are Students, Subjects, Topics, StudyPlans and PlanItems, plus SchemaMigrations. Each plan stores its original inputs and note content. Progress lists each completed topic once per profile. If a topic is completed in more than one saved session, clearing one checkmark leaves it in Progress until all of its checkmarks are cleared.

Profiles are local convenience profiles, not secure user accounts. The prototype does not implement authentication or production access control. Do not deploy it publicly with private student information.

For a separate test database, set `SMARTSTUDY_DB_PATH` before launching. Do not point this new schema at an unrelated existing application database.

## Project structure

| File or folder | Purpose |
| --- | --- |
| `app.py` | Streamlit pages and interactions |
| `ui/dashboard.css` | Dashboard styling and responsive layout |
| `smartstudy/catalog.py` | Catalogue validation and search |
| `smartstudy/planner.py` | Prerequisite graph, priority and time allocation |
| `smartstudy/notes.py` | PDF extraction, TF-IDF retrieval and time-sized notes |
| `smartstudy/db.py` | SQLite migrations, profiles, plans and sessions |
| `smartstudy/exports.py` | Offline HTML and Markdown study packs |
| `data/*.json` | Editable subjects, topics, aliases, notes and prerequisites |
| `tests/` | Engine, database, catalogue and Streamlit integration tests |
| `docs/PRESENTATION_GUIDE.md` | Demo sequence and viva preparation |
| `docs/IMPLEMENTATION_REPORT.md` | Verified features, test results and limitations |

The UI loads subjects from SQLite. To extend a subject, add a correctly structured topic to its data file and restart the app. Every topic needs real notes and valid same-subject prerequisite IDs. Catalogue validation rejects missing IDs and cycles. The initial catalogues cover broad undergraduate material; they do not claim to include every possible university syllabus. Duration and difficulty settings are editable demonstration estimates.

Rich content uses `explanations` (heading/body sections), `worked_example` (problem/steps/answer), `common_mistakes`, `practice_questions` (question/answer pairs), `recap`, and optional `formulas` (label/expression/explanation). Legacy fields remain supported so older saved plans and custom catalogue entries still work. New plans save `note_depth` and notes with `content_version=3`; startup never rewrites historical plan snapshots.

## Run the tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Use the interpreter from your virtual environment in the commands above. Tests use temporary databases; they do not reset your study history. The core engine and storage tests also run with Python's standard unittest runner.

## References

Topic references are recorded in each subject JSON file and shown in the app. Implementation references:

- [Streamlit widgets](https://docs.streamlit.io/develop/api-reference/widgets)
- [Streamlit theming](https://docs.streamlit.io/develop/concepts/configuration/theming)
- [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)
- [scikit-learn TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [scikit-learn cosine similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html)
- [pypdf text extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html)

Built-in notes and self-checks are original educational summaries. They are intended for revision and should be checked against your course material when exact terminology or syllabus boundaries matter.

# StudyDesk · SmartStudy AI

**A simple, explainable study assistant for DBMS, Operating Systems, Computer Networks and Machine Learning.**

Choose a subject, select topics, and enter your study time in minutes or hours. Selecting a topic from Subjects opens a dedicated session setup. Start Study opens time-sized notes, a Practice Set with a separate answer key, and a live countdown. You can attach a PDF for cited excerpts.

## Live demo

Try StudyDesk in your browser: [Open the deployed app](https://smartstudy-ai-eta.vercel.app/).

The hosted app opens with a Demo Student profile. Please avoid entering private student information or uploading sensitive files.

## StudyDesk dashboard

- A navy sidebar, pastel subject cards, quick access to saved notes and PDF upload, and a topic bookmark list.
- Expanded topic material: explanations, worked examples with steps, common mistakes, answered practice questions, formulas where useful, and a final recap.
- Notes sized automatically to the study time, with full notes available in Subjects.
- A live session countdown and one completion checkbox per topic.
- Complete HTML and Markdown exports. The HTML pack uses a dark screen theme and a light print theme for saving as PDF.

### Update your existing copy

1. Stop the running app with **Ctrl+C** in its terminal window.
2. Update the project files and keep your existing `var` folder. The launchers use the same SQLite database for profiles, plans and study history.
3. Double-click `run_windows.bat` again. The launcher installs updated dependencies and opens StudyDesk in your browser.
4. To regenerate an older plan, choose **Adjust inputs**, then **Start Study**. Saved plans retain their original notes and history.

If you prefer a fresh copy, extract and run it in a new folder; that copy starts with empty history. You can keep the old folder as a backup.

## Start on Windows

1. Install **Python 3.12** with the Python launcher or **Add Python to PATH** enabled.
2. **Extract the whole ZIP** into a folder on your computer.
3. Open that folder and **double-click `run_windows.bat`**.

The launcher creates the project environment, installs the required packages on first use, and starts the app at **http://localhost:8501** with browser auto-open enabled. **The first setup needs internet.** Later launches reuse the installed packages; installation runs again only if `requirements.txt` changes.
After setup, built-in study features work locally; internet is needed only for external reference links.

Keep the launcher window open while using the app. Press **Ctrl+C** to stop it. If the browser does not open automatically, open **http://127.0.0.1:8501** after the server starts.

Python is required. The launcher accepts Python 3.11–3.13 and prefers the tested Python 3.12. It binds the server to your own computer at `127.0.0.1:8501`.
The `127.0.0.1` address is local to this computer and is not reachable from other devices on your network.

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
.venv\Scripts\python app.py --open-browser
```

If your Python launcher does not recognize `-3.12`, install Python 3.12 or use the equivalent `python` command for your supported Python installation. The tested runtime is Python 3.12.

## Start on macOS or Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Internet is needed for the first dependency installation. The installed app, built-in notes, planning and PDF processing work locally. Opening reference links requires internet.

## What works

- Four subject catalogues, stored in SQLite and seeded from editable JSON data files.
- Search by topic name, unit, abbreviation or a study question. Select up to twelve topics for one plan.
- A study-time budget in minutes or hours. Fractional hours are rounded to the nearest minute.
- Prerequisite refreshers in longer plans where time allows. Quick reviews cover the selected topics directly.
- Time-sized notes with key ideas, explanations and practice as time allows.
- Optional PDF sentence retrieval using TF-IDF and a locally fitted latent semantic model.
- Page citations for PDF excerpts, with a clear distinction between uploaded excerpts and built-in support.
- Session progress with completed and pending topics, plus a confirmed option to delete a saved session.
- Profiles with their own study history and important-topic bookmarks. Filter plans and notes by subject.
- Downloadable offline HTML study packs and Markdown notes. HTML packs can be printed to PDF in the browser.

## Study session inputs

| Input | Meaning |
| --- | --- |
| Subject | DBMS, OS, CN or ML |
| Topics | One or more searchable catalogue topics |
| Study Time | A number with Minutes or Hours selected |
| Optional PDF | The learner's text-based subject notes; not required |

The countdown starts when the timed reader opens and keeps the same deadline after refresh. At zero, the notes stay available. Progress lists all planned topics, and ticking a topic marks it completed.

### How the notes use your time

| Topic time | Notes |
| --- | --- |
| 1–4 minutes | Definition and essential points |
| 5–7 minutes | A short revision pack with an example where available |
| 8–19 minutes | More explanation and practice |
| 20–39 minutes | Fuller notes, with related concepts from 25 minutes |
| 40–120 minutes | Full topic notes, plus progressively more related concepts, examples and practice |

Open **Subjects** for the full catalogue notes before creating a plan.

## The ML and planning explanation

### Supervised topic search

In **Subjects → ML**, choose **Random Forest** in **Search model** and try `separate categories with a maximum margin`. The model ranks **Support Vector Machines** first. You can run the same search with Decision Tree or Logistic Regression. The selected model runs for queries without a direct name, alias, or unit match.

Each training row pairs a study question with a candidate topic from the same subject. The topic that supplied the question gets label 1 and the others get label 0. Eight features measure similarity to names and aliases, summaries and key points, complete explanations, and the best matching explanation section. The index uses explanatory text and excludes the labelled prompts. Logistic Regression learns feature weights, Decision Tree learns threshold rules, and Random Forest averages relevance scores from 48 trees.

The evaluation used 775 training questions and 204 held-out catalogue questions. Every question from a held-out source topic stayed out of the evaluation model's training set. All topics remained searchable so the models could rank the same candidates.

| Model | Top 1 | Top 3 | Top 3 after search cutoff |
| --- | ---: | ---: | ---: |
| TF-IDF baseline | 51.0% | 68.6% | — |
| Logistic Regression | 69.61% | 87.75% | 81.86% |
| Decision Tree | 67.16% | 81.86% | 76.47% |
| Random Forest | 70.10% | 87.25% | 74.02% |

Logistic Regression is the default because it returned the correct topic in the first three after the cutoff most often. Random Forest had the highest unfiltered Top-1 score. On the same holdout, the previous Logistic Regression scored 62.25% Top-1 and 77.94% Top-3. A three-fold, source-topic-grouped comparison inside the training data also favored the expanded feature set. The shipped models were refitted on all 979 labelled questions covering 245 topics. The table measures catalogue questions. Real student queries may perform differently. [Training results](smartstudy/topic_model.json)

To retrain after editing the catalogue, run the command below with the app's Python environment and restart the app. Training uses the bundled data and runs locally.

```bash
python -m smartstudy.train_topic_model
```

### PDF relevance uses latent semantic analysis

1. pypdf reads selectable text and keeps its PDF page numbers.
2. Candidate sentences must contain a meaningful topic name or alias.
3. `TfidfVectorizer` learns vocabulary and word importance from the query and candidate sentences.
4. When there are enough candidate sentences, scikit-learn's `TruncatedSVD` fits a latent semantic analysis (LSA) model to the sentence vectors. Cosine similarity in the learned space contributes to the ranking alongside direct word matches. Short inputs use TF-IDF similarity alone.
5. A minimum direct-match score and a redundancy penalty keep excerpts focused on the selected topic and reduce repetition.
6. The time budget controls how many excerpts and supporting points are shown, and each excerpt keeps its original page number.

This unsupervised model fits locally during PDF-based study plan generation using text from the upload. It requires no API key or pretrained model download.

Without a PDF, the app selects from original built-in topic notes. PDF retrieval can miss diagrams, formulas, synonyms and surrounding context. A similarity score is not a fact-check or a confidence score about truth.

### Scheduling uses transparent rules

For a selected topic:

```text
need = (5 - self_reported_confidence) / 4
difficulty = (configured_difficulty - 1) / 4
priority = 0.75 × need + 0.25 × difficulty
```

The dashboard supplies a neutral confidence value of 3 to the planner. The planner gives selected topics their study time first. Longer blocks include related material from the catalogue. Separate prerequisite blocks are added when the budget can fit them alongside the selected topics' extended blocks.

Spare minutes are distributed toward configured duration targets, with more emphasis on the selected topics. The total allocation stays within the chosen session time. Topics that do not fit appear under For later in the saved plan.

## PDF behaviour

On Home, click **Study Material (PDF)**, choose a file, and click **Start PDF Notes** under the file picker. Full PDF Notes collects the study notes, extracted page text, and practice questions in page order. Select **Study lesson by lesson** for the guided reader. Resources also has a separate upload page. PDF study works locally and does not require a subject, topic, or study time.

- Maximum file size: 20 MiB. At most the first 180 pages are processed.
- Text extraction is bounded; truncated or skipped pages produce feedback.
- Frequency tables and readable datasets in PDF exercises can produce histograms, frequency polygons, ogives, scatter plots and time-series graphs. Each generated graph has a table of the values used. Original diagrams and scans remain visible through their page previews.
- Image-only PDFs can show page previews. Text-based notes require selectable text. Password-protected or malformed files need a readable copy.
- Attaching a PDF to a regular plan adds matching excerpts to built-in catalogue material.
- PDF text is escaped for HTML display and exports. It is treated as content, not instructions or executable code.
- The local database saves extracted PDF lessons and available visual previews for the current profile, plus cited excerpts for regular plans. The original PDF file is discarded after processing.

## Data and persistence

The app opens `var/smartstudy.sqlite3` on launch and creates it if needed. It applies additive bookmark and timer migrations to existing project databases.
To back up study history, stop the app before copying this database file. Keep a copy of the `var` folder when updating the project.

`smartstudy/db.py` contains additive, numbered schema migrations. Startup updates catalogue records and preserves saved plans and session history. SQL is parameterized, writes are transactional, and composite foreign keys prevent a plan item from referencing another subject's topic.

The core tables are Students, Subjects, Topics, StudyPlans, PlanItems and Bookmarks, plus SchemaMigrations. Each plan stores its original inputs and note content. The completion checkbox can be ticked or unticked. Deleting a session also deletes its saved notes and progress.

Profiles are local convenience profiles, not secure user accounts. The prototype does not implement authentication or production access control. Do not deploy it publicly with private student information.

For a separate test database, set `SMARTSTUDY_DB_PATH` before launching. Do not point this new schema at an unrelated existing application database.

## Project structure

| File or folder | Purpose |
| --- | --- |
| `app.py` | Local Flask server and routes |
| `templates/` and `static/` | HTML pages, styles and topic picker |
| `smartstudy/catalog.py` | Catalogue validation and search |
| `smartstudy/planner.py` | Prerequisite graph, priority and time allocation |
| `smartstudy/notes.py` | PDF extraction, TF-IDF retrieval and time-sized notes |
| `smartstudy/db.py` | SQLite migrations, profiles, plans and sessions |
| `smartstudy/exports.py` | Offline HTML and Markdown study packs |
| `data/*.json` | Editable subjects, topics, aliases, notes and prerequisites |
| `tests/` | Engine, database, catalogue and web route integration tests |
| `docs/PRESENTATION_GUIDE.md` | Demo sequence and viva preparation |
| `docs/IMPLEMENTATION_REPORT.md` | Verified features, test results and limitations |

The UI loads subjects from SQLite. To extend a subject, add a correctly structured topic to its data file and restart the app. Every topic needs real notes and valid same-subject prerequisite IDs. Catalogue validation rejects missing IDs and cycles. The initial catalogues cover broad undergraduate material; they do not claim to include every possible university syllabus. Duration and difficulty settings are editable demonstration estimates.

Rich content uses `explanations` (heading/body sections), `worked_example` (problem/steps/answer), `common_mistakes`, `practice_questions` (question/answer pairs), `recap`, and optional `formulas` (label/expression/explanation). Legacy fields remain supported so older saved plans and custom catalogue entries still work. New plans save `note_depth` and notes with `content_version=3`; startup never rewrites historical plan snapshots.

## Run the tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Use the interpreter from your virtual environment in the commands above (for example, `.venv\Scripts\python -m pytest -q` on Windows). Tests use temporary databases; they do not reset your study history. The core engine and storage tests also run with Python's standard unittest runner.

## References

Topic references are recorded in each subject JSON file and shown in the app. Implementation references:

- [scikit-learn TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [scikit-learn cosine similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html)
- [pypdf text extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html)

Built-in notes and self-checks are original educational summaries. They are intended for revision and should be checked against your course material when exact terminology or syllabus boundaries matter.

## Contributors

- [Abhishek](https://github.com/abhisheksinghml85-stack)
- [Harsh-Verma-01](https://github.com/Harsh-Verma-01/smartstudy_AI)
- [Vaibhav Chaurasia (@chaurasiavaibhav7842-coder)](https://github.com/chaurasiavaibhav7842-coder)

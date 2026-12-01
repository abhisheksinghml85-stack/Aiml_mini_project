# SmartStudy AI implementation report

Version: 2.1.0 · Date: 29 November 2026

## Delivered scope

A runnable local mini project based on the revised requirements: subject selection, searchable topics, per-topic confidence, an available study-time budget, an optional subject PDF, short notes, and a feasible study schedule. The synopsis served as reference material. Quiz marks and a supervised learning-gap classifier are not compulsory features of this version.

The repository URL in the synopsis was inspected at commit `cfb655294b7f3368830fecfdf03081394a8a7ff8`. It contained only a README and no application, database, model artifacts or screenshots. This deliverable is therefore a separate complete implementation. No existing repository or database was changed, and no compatibility with an unavailable old backend is claimed.

## Working features

| Feature | Verified behaviour |
| --- | --- |
| Subject selection | DBMS, OS, CN and ML load their own topic catalogues from SQLite |
| Topic search | Names, units and aliases are searchable; library selections can be added to a plan |
| Confidence input | 1–5 self-ratings, separated by learner and topic |
| Available time | Whole-minute budget; allocations never exceed it |
| Prerequisites | Same-subject graph validation, cycle detection and feasible ordering |
| Optional PDF | Real upload widget, bounded extraction, relevance filtering and original PDF page citations |
| No PDF | Built-in topic notes remain usable without any API |
| Dark interface | Native dark theme with navy surfaces, mint/violet accents, readable note cards and coordinated charts |
| Expanded notes | Every topic has explanations, a stepped worked example, common mistakes, answered practice and recap |
| Note depth | Match my time, Quick revision and More detailed; the saved choice is restored by Adjust inputs |
| Reading estimate | Complete study-content word count and a labelled 180-words/minute estimate, separate from practice time |
| Saving | Original inputs, notes and source references are retained as plan snapshots |
| Sessions | Start, explicit completion, actual minutes, optional confidence after studying, completion progress and next unfinished topic |
| Progress | Uses only saved completion actions; no fabricated activity or mastery |
| Plan adjustment | Restores previous inputs, creates a new plan, preserves the original |
| Exports | Complete offline HTML and Markdown packs, including formulas and answers; dark screen and light print theme |
| Presentation support | In-app Project guide and separate Hinglish viva guide |

## Topic coverage

| Subject | Topics | Units |
| --- | ---: | ---: |
| DBMS | 58 | 9 |
| Operating Systems | 58 | 9 |
| Computer Networks | 63 | 14 |
| Machine Learning | 66 | 17 |
| Total | 245 | 49 |

Actual complete **More detailed** packs, measured without a PDF at confidence 3 (study words include answers and authored section headings):

| Subject | Detailed study words per topic |
| --- | ---: |
| DBMS | 380–470 |
| OS | 368–530 |
| CN | 364–445 |
| ML | 403–511 |

Automatic shorter blocks select fewer sections; the full topic pack remains available through More detailed or the topic library. These counts describe the shipped content, not an estimate of mastery.

Every topic retains its original definition, key points, example, reminder, self-check, aliases, duration, difficulty and prerequisite metadata. The upgrade adds three explanatory sections, a worked example with at least three steps, at least two common mistakes, two further answered practice questions and a three-point recap. Relevant formulas include definitions and assumptions. Across the catalogue, this provides 735 explanation sections, 245 worked examples and at least 490 additional answered practice questions.

All pre-existing catalogue fields were compared against the previous release archive and remain unchanged. The richer fields extend the material without removing topic IDs or changing dependency relationships. The coverage is broad undergraduate revision material, not a promise to contain every university syllabus. Times and difficulty levels remain editable demonstration estimates.

The new content received targeted arithmetic checks and independent concept reviews. Reviewed DBMS topics include BCNF, decomposition, 2PL, conflict serializability, WAL and CAP. Reviewed OS topics include scheduling metrics, SRTF, round robin, MLFQ, Peterson, EDF, producer-consumer and Banker's algorithm. Reviewed ML topics include Bayes, logistic regression, Naive Bayes, classification metrics, ROC AUC, cross-validation, leakage and DBSCAN. No material errors were found in those samples. These checks are not an exhaustive academic review of every statement.

## Note selection and compatibility

Automatic note depth uses soft word budgets of 250 words for blocks up to 7 minutes, 450 for 8–19 minutes and 650 for 20 minutes or more. It preserves complete explanations and worked examples, so a necessary whole section can exceed a soft cap. It never manufactures text to fill a target. Low confidence gives explanatory material preference over optional practice when space is limited; higher confidence can reverse that selection preference.

Quick revision uses the compact selection irrespective of scheduled duration. More detailed includes the full available structured catalogue material. The schedule's hard minute budget is unchanged by the selected note depth. Reading time is an estimate using 180 words per minute and includes answers; it is not a measured reading speed or a prediction of how quickly a learner will solve the exercises.

New notes carry `content_version=3`, while the application version is 2.1.0. Existing saved snapshots still render and export through their legacy fields. An older-plan notice points to Adjust inputs for creating a new plan with the expanded content; the old snapshot and its session history are preserved. The optional PDF remains extractive: only source-labelled, page-cited bullets come from the upload; explanations and practice are catalogue material.

## ML and scheduling decisions

The genuine NLP component is document-specific TF-IDF feature extraction and cosine-similarity sentence retrieval. It learns a vocabulary and inverse-document-frequency weights from the available text, ranks topic-relevant sentences, removes highly redundant excerpts and retains page citations. It does not generate new factual answers or predict student mastery.

Scheduling uses an explicit confidence/difficulty formula, a prerequisite graph and bounded whole-minute allocation. It does not pretend that a missing quiz score equals zero. Since the revised user inputs omit quiz marks, the earlier synopsis formula that required quiz scores was not applied with invented values.

Confidence remains a self-report. Session completion records effort. No model accuracy, learning-outcome improvement or examination-score gain is claimed.

## Verification results

**61 automated tests passed** in the final implementation suite:

| Test area | Tests | Main checks |
| --- | ---: | --- |
| Engine | 19 | Valid inputs, cycles, dependency order, many budgets, real PDF extraction, blank/encrypted/malformed PDFs, source relevance and page citations |
| Rich notes and exports | 8 | Depth override, complete sections, exact content counts, PDF/source separation, safe complete exports and legacy compatibility |
| SQLite persistence | 14 | Versioned startup, preserved history, immutable snapshots, rollback, profile/subject isolation, idempotency and valid completion |
| Catalogue | 4 | Every shipped topic has the complete rich schema and a substantive detailed pack; valid dependency graphs and alias/unit searches |
| Streamlit UI | 16 | Existing journeys plus note-depth persistence, rich-note rendering, legacy-plan refresh and next unfinished topic navigation |

Command:

```bash
python -m pytest -q
```

Install `requirements-dev.txt` before running the suite. Tests use temporary databases and do not change a learner's saved history.

A real headless Streamlit server was started. Its health endpoint returned HTTP 200 with `ok`, and the application HTML shell returned HTTP 200. Application interactions were exercised using Streamlit's actual AppTest interface, including the file uploader.

Native configuration was checked as `base=dark`, with the requested navy background and matching widget colours. Calculated contrast ratios for the selected solid text/surface pairs range from 8.96:1 for captions to 15.33:1 for main text; primary-button text is 10.25:1. These token checks support readability but are not a claim of a complete accessibility audit.

**Visual QA limitation:** the available browser environment could not reach the local test server. Browser screenshot and viewport review were not completed. The application is not described as visually verified. Windows launcher execution was not tested on a Windows host; Python application and UI integration tests ran on Linux with Python 3.12.

## Runtime

| Dependency | Tested version |
| --- | --- |
| Python | 3.12.14 |
| Streamlit | 1.67.0 |
| scikit-learn | 1.8.0 |
| NumPy | 2.3.5 |
| pandas | 2.2.3 |
| Plotly | 6.9.0 |
| pypdf | 6.21.4 |
| pytest | 9.2.0 |

Direct dependencies are pinned. No external AI account or API key is required. Initial dependency installation needs internet; installed local functionality does not.

## Files

The main interface is `app.py`. Processing is separated into `catalog.py`, `planner.py`, `notes.py`, `db.py` and `exports.py` under `smartstudy/`. Four JSON catalogues live under `data/`. Tests live under `tests/`. README contains setup and run commands; PRESENTATION_GUIDE contains a demo sequence and viva answers; TOPIC_CATALOG lists all configured topics.

The release archive excludes temporary databases, test histories, caches, virtual environments and internal QA material. On first run the application creates a fresh local database with the catalogue and an empty Demo Student profile.

## Remaining limitations

- Text-based PDFs only; OCR is not included. Processing has file-size, page and text limits.
- TF-IDF retrieval may miss synonyms, diagrams, formulas or context; it is not semantic understanding or fact-checking.
- Very small budgets can fit only prerequisite refreshers, or no useful block; deferred topics are explained.
- Very large budgets can leave unused minutes after duration targets are met; spare time is shown honestly.
- Profiles are local convenience profiles and do not provide secure authentication.
- No supervised student-performance classifier, automatic quiz grading or production hosting is included in this revised mini-project scope.
- Notes are expanded revision material with worked support. Full textbook coverage and teacher-reviewed timings remain outside the delivered dataset.

## Run

Create a Python 3.12 virtual environment, install `requirements.txt`, then run:

```bash
python -m streamlit run app.py
```

Use the virtual environment's Python executable. Detailed Windows and macOS/Linux commands are in README.md.

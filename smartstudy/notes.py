"""Time-sized built-in notes and optional local PDF sentence retrieval.

PDF retrieval combines TF-IDF word matches with a latent semantic model fitted
to candidate sentences from the uploaded document.
"""

from __future__ import annotations

import re
from io import BytesIO

from pypdf import PdfReader
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from smartstudy.planner import FULL_MATERIAL_MINUTES

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_PDF_PAGES = 180
MAX_TEXT_CHARACTERS = 500_000
MAX_PAGE_TEXT_CHARACTERS = 30_000
MAX_PAGE_CONTENT_BYTES = 3_000_000
MAX_SENTENCES = 5000
RELATED_NOTE_THRESHOLDS = (25, 40, 60, 90, 120)


def _clean_text(text: str) -> str:
    text = re.sub(r"([A-Za-z])-\s*\n\s*([A-Za-z])", r"\1\2", text)
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return text.strip()


def extract_pdf(data: bytes, filename: str) -> dict:
    """Extract bounded selectable text with one-based PDF page numbers.

    Password-protected and malformed files give a readable ValueError. Blank or
    image-only PDFs return warnings so the caller can still use built-in notes.
    No PDF scripts, links, or attachments are executed.
    """
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise ValueError("The PDF is empty. Choose a readable PDF or continue without it.")
    if len(data) > MAX_PDF_BYTES:
        raise ValueError("The PDF exceeds 20 MB. Upload a smaller chapter or continue without it.")
    if b"%PDF-" not in data[:1024]:
        raise ValueError("This file is not a readable PDF.")
    clean_filename = str(filename).replace("\\", "/").split("/")[-1].strip() or "Uploaded PDF"
    try:
        reader = PdfReader(BytesIO(data), strict=False)
    except Exception as exc:
        raise ValueError("The PDF could not be read. It may be damaged; try another PDF or continue without it.") from exc
    if reader.is_encrypted:
        raise ValueError("Password-protected PDFs are not supported. Upload an unlocked copy or continue without a PDF.")
    try:
        page_count = len(reader.pages)
    except Exception as exc:
        raise ValueError("The PDF page structure could not be read. Try another PDF or continue without it.") from exc

    warnings: list[str] = []
    if page_count > MAX_PDF_PAGES:
        warnings.append(f"Only the first {MAX_PDF_PAGES} of {page_count} PDF pages are processed. Upload the relevant chapter for better coverage.")
    pages: list[dict] = []
    total_characters = 0
    empty_pages = 0
    for page_index in range(min(page_count, MAX_PDF_PAGES)):
        if total_characters >= MAX_TEXT_CHARACTERS:
            warnings.append("The extracted-text limit was reached; later pages were not processed.")
            break
        try:
            page = reader.pages[page_index]
            contents = page.get_contents()
            if contents is not None and len(contents.get_data()) > MAX_PAGE_CONTENT_BYTES:
                warnings.append(f"PDF page {page_index + 1} has an unusually large content stream and was skipped.")
                continue
            text = _clean_text(page.extract_text() or "")
        except Exception:
            warnings.append(f"Text could not be extracted from PDF page {page_index + 1}; that page was skipped.")
            continue
        available = min(MAX_PAGE_TEXT_CHARACTERS, MAX_TEXT_CHARACTERS - total_characters)
        if len(text) > available:
            text = text[:available].rsplit(" ", 1)[0]
            warnings.append(f"PDF page {page_index + 1} was shortened to stay within text limits.")
        if not text:
            empty_pages += 1
        pages.append({"page": page_index + 1, "text": text})
        total_characters += len(text)
    if not total_characters:
        warnings.append("No selectable text was found. This may be a scanned or blank PDF. Built-in notes remain available; OCR is not included.")
    elif empty_pages:
        warnings.append(f"{empty_pages} processed page(s) had no selectable text; diagrams or scanned pages may not appear in the extracted notes.")
    return {"filename": clean_filename, "pages": pages, "warnings": warnings, "text_characters": total_characters}


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text))


def _normalized(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


# Single broad words should not make an unrelated document look relevant.
_BROAD_WORDS = {
    "a", "an", "and", "or", "the", "of", "to", "in", "for", "with", "by",
    "introduction", "intro", "basic", "basics", "overview", "concept", "concepts",
    "data", "system", "systems", "computer", "network", "networks", "method",
    "methods", "model", "models", "algorithm", "algorithms", "learning", "process",
    "processing", "management", "analysis", "technique", "techniques", "types",
}


def _anchors(topic: dict) -> list[str]:
    values = [topic["name"], *topic.get("aliases", [])]
    result = []
    for value in values:
        normalized = _normalized(str(value))
        if normalized and (" " in normalized or normalized not in _BROAD_WORDS):
            result.append(normalized)
    return list(dict.fromkeys(result))


def _has_topic_anchor(text: str, anchors: list[str]) -> bool:
    normalized = _normalized(text)
    padded = f" {normalized} "
    words = set(normalized.split())
    for anchor in anchors:
        if f" {anchor} " in padded:
            return True
        meaningful = {word for word in anchor.split() if word not in _BROAD_WORDS}
        if len(meaningful) >= 2 and meaningful.issubset(words):
            return True
    return False


def _sentences(document: dict) -> list[dict]:
    result: list[dict] = []
    seen: set[str] = set()
    for page in document.get("pages", []):
        page_number = page.get("page")
        if not isinstance(page_number, int) or page_number < 1:
            continue
        text = _clean_text(str(page.get("text", "")))
        # Keep page boundaries; merge wrapped lines before sentence splitting.
        paragraphs = re.split(r"\n\s*\n", text)
        for paragraph in paragraphs:
            paragraph = re.sub(r"\s+", " ", paragraph).strip()
            for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(])|\s*[•●▪]\s*", paragraph):
                sentence = sentence.strip(" \t-•●▪")
                words = _word_count(sentence)
                key = _normalized(sentence)
                if 6 <= words <= 95 and key not in seen:
                    seen.add(key)
                    result.append({"text": sentence, "page": page_number, "position": len(result)})
                    if len(result) >= MAX_SENTENCES:
                        return result
    return result


def _retrieve(topic: dict, document: dict, point_limit: int, word_budget: int) -> list[dict]:
    anchors = _anchors(topic)
    candidates = [sentence for sentence in _sentences(document) if _has_topic_anchor(sentence["text"], anchors)]
    if not candidates:
        return []
    query = " ".join([topic["name"]] * 3 + list(topic.get("aliases", [])) * 2 + [topic.get("summary", "")])
    try:
        vectorizer = TfidfVectorizer(
            lowercase=True, strip_accents="unicode", stop_words="english",
            ngram_range=(1, 2), max_features=14_000, sublinear_tf=True,
        )
        vectors = vectorizer.fit_transform([query] + [row["text"] for row in candidates])
        lexical_scores = cosine_similarity(vectors[0:1], vectors[1:]).ravel()
    except ValueError:
        return []
    eligible = {index for index, score in enumerate(lexical_scores) if score >= 0.045}
    scores = lexical_scores
    components = min(24, len(candidates) // 2, vectors.shape[1] - 1)
    if len(eligible) > 1 and components >= 2:
        model = TruncatedSVD(n_components=components, random_state=0)
        sentence_embeddings = model.fit_transform(vectors[1:])
        query_embedding = model.transform(vectors[0:1])
        semantic_scores = cosine_similarity(query_embedding, sentence_embeddings).ravel()
        scores = 0.70 * lexical_scores + 0.30 * semantic_scores

    chosen: list[int] = []
    used_words = 0
    while eligible and len(chosen) < point_limit:
        best_index = None
        best_value = -1.0
        similarities = None
        if chosen:
            similarities = cosine_similarity(vectors[1:], vectors[[x + 1 for x in chosen]]).max(axis=1)
        for index in sorted(eligible):
            words = _word_count(candidates[index]["text"])
            if used_words + words > word_budget:
                continue
            redundancy = float(similarities[index]) if similarities is not None else 0.0
            if redundancy > 0.86:
                continue
            value = 0.80 * float(scores[index]) - 0.20 * redundancy
            if value > best_value:
                best_index, best_value = index, value
        if best_index is None:
            break
        chosen.append(best_index)
        used_words += _word_count(candidates[best_index]["text"])
        eligible.remove(best_index)
    # Restore document order after relevance ranking for more readable excerpts.
    return [
        {"text": candidates[index]["text"], "page": candidates[index]["page"], "source": "Uploaded PDF"}
        for index in sorted(chosen, key=lambda x: candidates[x]["position"])
    ]


def _plain(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _structured_rows(topic: dict, field: str, required: tuple[str, ...]) -> list[dict]:
    """Keep complete authored sections; never manufacture missing explanations."""
    result = []
    for row in topic.get(field, []) or []:
        if isinstance(row, dict) and all(_plain(row.get(key)) for key in required):
            result.append({key: _plain(row[key]) for key in required})
    return result


def _content_words(notes: dict) -> int:
    """Count displayed study content, including headings, formulas and answers.

    Interface labels, provenance notices and the reading estimate are metadata,
    not part of the study-text count.
    """
    texts = [notes.get(key, "") for key in ("summary", "example", "remember", "check_question", "check_answer")]
    texts.extend(point["text"] for point in notes.get("bullets", []))
    for section in notes.get("explanations", []):
        texts.extend([section["heading"], section["body"]])
    worked = notes.get("worked_example", {})
    if worked:
        texts.extend([worked["problem"], *worked["steps"], worked["answer"]])
    for question in notes.get("practice_questions", []):
        texts.extend([question["question"], question["answer"]])
    texts.extend(notes.get("common_mistakes", []))
    texts.extend(notes.get("recap", []))
    for formula in notes.get("formulas", []):
        texts.extend([formula["label"], formula["expression"], formula["explanation"]])
    for section in notes.get("related_notes", []):
        texts.extend([section["name"], section["summary"], *section["key_points"], section["example"]])
    return sum(_word_count(text) for text in texts)


def practice_set(notes: dict, topic: dict | None = None) -> list[dict]:
    """Keep saved questions and fill short sets from the authored catalogue."""
    if "practice_set" in notes:
        return notes["practice_set"]

    questions = {}
    for source in (notes, topic or {}):
        rows = _structured_rows(source, "practice_questions", ("question", "answer"))
        if source.get("check_question") and source.get("check_answer"):
            rows.append({"question": source["check_question"], "answer": source["check_answer"]})
        target = max(2, len(rows)) if source is notes else 2
        for row in rows:
            questions.setdefault(_normalized(row["question"]), row)
            if len(questions) >= target:
                break
        if len(questions) >= 2:
            break
    return list(questions.values())


def build_notes(
    topic: dict,
    minutes: int,
    confidence: int | None,
    pdf_document: dict | None = None,
    detail_level: str = "auto",
    *,
    related: list[dict] | None = None,
) -> dict:
    """Create a complete, time-aware study pack from authored material.

    Auto selects essentials at 1–4 minutes, up to about 250 words at 5–7
    minutes, 450 at 8–19 minutes, and 650 at 20–39 minutes. From 40
    minutes it includes all available authored sections.
    Complete explanations/examples are preserved rather than cut mid-sentence.
    Explicit detailed mode includes all provided support, regardless of time.
    PDF excerpts retain their own source and page; support remains built-in.
    """
    if isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= 1440:
        raise ValueError("Note duration must be between 1 and 1440 whole minutes.")
    if confidence is not None and (isinstance(confidence, bool) or not isinstance(confidence, int) or not 1 <= confidence <= 5):
        raise ValueError("Confidence must be 1 to 5, or unassessed for a prerequisite.")
    if detail_level not in ("auto", "quick", "detailed"):
        raise ValueError("Choose auto, quick or detailed note depth.")
    if not isinstance(topic, dict) or not topic.get("name"):
        raise ValueError("Choose a configured topic before creating notes.")
    builtin_points = [_plain(point) for point in topic.get("key_points", []) if _plain(point)]
    if not builtin_points:
        raise ValueError("This topic does not have configured study notes yet.")

    explanations = _structured_rows(topic, "explanations", ("heading", "body"))
    practice = _structured_rows(topic, "practice_questions", ("question", "answer"))
    formulas = _structured_rows(topic, "formulas", ("label", "expression", "explanation"))
    mistakes = [_plain(value) for value in topic.get("common_mistakes", []) if _plain(value)]
    recap = [_plain(value) for value in topic.get("recap", []) if _plain(value)]
    worked = topic.get("worked_example") or {}
    worked = {
        "problem": _plain(worked.get("problem")),
        "steps": [_plain(step) for step in worked.get("steps", []) if _plain(step)],
        "answer": _plain(worked.get("answer")),
    } if isinstance(worked, dict) else {}
    if not worked or not all((worked["problem"], worked["steps"], worked["answer"])):
        worked = {}

    detailed = detail_level == "detailed" or (detail_level == "auto" and minutes >= FULL_MATERIAL_MINUTES)
    essentials = detail_level == "auto" and minutes <= 4
    tier = "detailed" if detailed else "quick" if detail_level == "quick" or minutes <= 7 else "focused" if minutes < 20 else "full"
    caps = {
        "quick": 250 if detail_level == "quick" else 225 + (minutes - 5) * 12,
        "focused": min(450, 315 + (minutes - 8) * 13),
        "full": min(650, 465 + (minutes - 20) * 16),
        "detailed": None,
    }
    cap = 70 + minutes * 30 if essentials else caps[tier]
    point_limit = {"quick": 4, "focused": 6, "full": 8, "detailed": len(builtin_points) + 8}[tier]
    explanation_limit = {
        "quick": 1, "focused": 1 if minutes < 12 else 2,
        "full": len(explanations), "detailed": len(explanations),
    }[tier]
    practice_limit = {"quick": 1, "focused": 2, "full": len(practice), "detailed": len(practice)}[tier]
    note_level = {"quick": "Quick revision", "focused": "Focused study notes", "full": "Fuller study notes", "detailed": "More detailed notes"}[tier]
    notes = {
        "source": "Built-in notes", "source_name": "Built-in catalogue",
        "support_source": "Built-in catalogue", "summary": _plain(topic.get("summary")),
        "bullets": [], "example": "" if worked else _plain(topic.get("example")),
        "check_question": "", "check_answer": "", "remember": "",
        "explanations": [], "worked_example": worked, "common_mistakes": [],
        "practice_questions": [], "recap": [], "formulas": [],
        "note_level": note_level, "detail_level": detail_level, "content_version": 3,
        "reading_words_per_minute": 180,
    }
    if essentials:
        notes.update(note_level="Essentials", worked_example={}, example="")
    elif detailed and detail_level == "auto":
        notes["note_level"] = "Full topic notes"

    def add(field: str, value: object, required: bool = False) -> bool:
        notes[field].append(value)
        if cap is not None and not required and _content_words(notes) > cap:
            notes[field].pop()
            return False
        return True

    if explanations and not essentials:
        add("explanations", explanations[0], required=True)
    pdf_points = []
    if pdf_document is not None:
        pdf_limit = 1 if essentials else 8 if detailed else 2 if tier == "quick" else 4 if tier == "focused" else 6
        pdf_points = _retrieve(topic, pdf_document, pdf_limit, 600 if detailed else 350)
        if pdf_points:
            # Keep at least one relevant cited excerpt when a PDF genuinely matched.
            add("bullets", pdf_points[0], required=True)
            notes["source"] = "PDF + built-in support"
            notes["source_name"] = str(pdf_document.get("filename", "Uploaded PDF"))

    seen = {_normalized(point["text"]) for point in notes["bullets"]}
    original_points = [
        {"text": point, "page": None, "source": "Built-in notes"}
        for point in builtin_points if _normalized(point) not in seen
    ]
    if essentials:
        for point in original_points[:min(3, minutes + 1)]:
            add("bullets", point, required=not notes["bullets"])
        if minutes >= 3:
            notes["example"] = _plain(topic.get("example"))
            if _content_words(notes) > cap:
                notes["example"] = ""
    elif detailed:
        for point in [*original_points, *pdf_points[1:]]:
            if _normalized(point["text"]) not in seen:
                add("bullets", point)
                seen.add(_normalized(point["text"]))
        notes["explanations"] = explanations
        notes["practice_questions"] = practice
        notes["common_mistakes"] = mistakes
        notes["recap"] = recap
        notes["formulas"] = formulas
    else:
        # Whole sections are considered in a useful teaching order. Budgeting
        # selects sections, never slices an explanation or a formula expression.
        for formula in formulas:
            add("formulas", formula)
        if original_points and len(notes["bullets"]) < point_limit:
            add("bullets", original_points[0], required=not notes["bullets"])
        # Lower confidence favours explanations; higher confidence favours practice.
        extra_explanations = explanations[1:explanation_limit]
        first_practice = practice[:1]
        first_groups = [("explanations", extra_explanations), ("practice_questions", first_practice)]
        if confidence is not None and confidence >= 4:
            first_groups.reverse()
        for field, values in first_groups:
            for value in values:
                add(field, value)
        candidates = [*pdf_points[1:], *original_points[1:]]
        for point in candidates:
            if len(notes["bullets"]) >= point_limit:
                break
            if _normalized(point["text"]) not in {_normalized(row["text"]) for row in notes["bullets"]}:
                add("bullets", point)
        for question in practice[1:practice_limit]:
            add("practice_questions", question)
        for value in mistakes[:1 if tier == "quick" else 2 if tier == "focused" else len(mistakes)]:
            add("common_mistakes", value)
        for value in recap[:2 if tier == "quick" else 3 if tier == "focused" else len(recap)]:
            add("recap", value)

    # Rich examples/questions replace their shorter legacy versions, so both
    # the displayed pack and its word count avoid duplicate material.
    if not notes["practice_questions"]:
        question, answer = _plain(topic.get("check_question")), _plain(topic.get("check_answer"))
        notes["check_question"], notes["check_answer"] = question, answer
        if cap is not None and _content_words(notes) > cap and (explanations or essentials):
            notes["check_question"], notes["check_answer"] = "", ""
    if not notes["common_mistakes"] and not notes["recap"]:
        notes["remember"] = _plain(topic.get("remember"))
        if cap is not None and _content_words(notes) > cap and (explanations or essentials):
            notes["remember"] = ""

    if pdf_document is None:
        notice = "Original built-in study material. Explanations, examples, formulas and practice answers come from the catalogue."
    elif pdf_points:
        notice = (
            "PDF-tagged points are selected original sentences with PDF page numbers. "
            "All explanations, examples, formulas, practice answers and other support are built-in catalogue material. "
            "Keyword similarity can miss context, diagrams and formulas; review the cited pages."
        )
    else:
        notice = (
            "No sufficiently close, readable topic match was found in the processed PDF text. "
            "Built-in notes are shown instead; a relevant text-based chapter may give better results."
        )
    if detail_level == "detailed":
        notice += " More detailed includes all available built-in sections regardless of the scheduled block; extra reading and practice may need more time."
    elif cap is not None and _content_words(notes) > cap:
        notice += " A complete explanation or worked example was retained rather than cut short, so this pack exceeds the usual length for this setting."
    notes["notice"] = notice
    supporting = []
    if detail_level == "auto" and related:
        supporting = [(other, threshold) for other, threshold in zip(related, RELATED_NOTE_THRESHOLDS) if minutes >= threshold]
    if supporting:
        notes["related_notes"] = [
            {
                "name": other["name"],
                "summary": other["summary"],
                "key_points": other["key_points"][:2],
                "example": other["example"] if minutes >= threshold + 20 else "",
            }
            for other, threshold in supporting
        ]
    notes["word_count"] = _content_words(notes)
    notes["estimated_reading_minutes"] = max(1, (notes["word_count"] + 179) // 180)
    notes["reading_estimate_note"] = "Reading estimate uses 180 words per minute and includes answers. Working through examples, formulas and recall can take longer."
    notes["source_counts"] = {
        "pdf_excerpts": sum(point["page"] is not None for point in notes["bullets"]),
        "built_in_points": sum(point["page"] is None for point in notes["bullets"]),
        "built_in_explanations": len(notes["explanations"]),
    }
    notes["practice_set"] = practice_set(notes, topic)
    for other, threshold in supporting:
        if minutes >= threshold + 15:
            notes["practice_set"].append({
                "question": other["check_question"], "answer": other["check_answer"], "topic": other["name"],
            })
    return notes

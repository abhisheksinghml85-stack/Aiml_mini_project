"""Turn PDF text into organized notes, source reading and active recall."""

import re
from collections import Counter
from textwrap import wrap

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from smartstudy.pdf_charts import build_pdf_charts


LESSON_CHARACTERS = 3600
PARAGRAPH_CHARACTERS = 950
SENTENCE_END = re.compile(r"(?<=[.!?।])\s+(?=[^\W_a-z])")
LIST_ITEM = re.compile(r"^(?:[-•▪●–]\s*|(?:\d{1,2}|[a-zA-Z])[.)]\s+)(?=\S)")
TERM = re.compile(r"[^\W\d_]{4,}|\b[A-Z][A-Z0-9]{1,7}\b")
DEFINITION = re.compile(r"^(?P<term>[^.!?]{2,65}?)\s+(?:is defined as|refers to|means|is an?|are a)\b", re.IGNORECASE)
EXAMPLE = re.compile(r"\b(?:examples?|for instance|such as|e\.g\.)\b", re.IGNORECASE)
METHOD = re.compile(r"\b(?:steps?|first|then|finally|versus|whereas|unlike|compared (?:with|to)|in contrast)\b", re.IGNORECASE)
FIGURE_REFERENCE = re.compile(r"\b(?:fig\.|(?:figures?|graphs?|charts?|diagrams?|[xy][ -]axis|axes|legend)\b)", re.IGNORECASE)


def _is_heading(line):
    words = line.split()
    if not words or len(words) > 10 or len(line) > 90 or line.endswith((".", "?", "!", ";")):
        return False
    significant = [word for word in words if word.casefold() not in ENGLISH_STOP_WORDS]
    return line.endswith(":") or bool(significant and all(word[0].isupper() for word in significant))


def _source_blocks(text):
    paragraph = []
    kind = "text"
    for line in (line.strip() for line in text.splitlines()):
        item = LIST_ITEM.match(line)
        heading = not item and _is_heading(line)
        if paragraph and (not line or item or heading):
            yield kind, " ".join(paragraph)
            paragraph = []
            kind = "text"
        if item:
            kind = "list"
            paragraph.append(line)
        elif heading:
            yield "heading", line
        elif line:
            paragraph.append(line)
    if paragraph:
        yield kind, " ".join(paragraph)


def _readable_blocks(text):
    for kind, block in _source_blocks(text):
        sentences = SENTENCE_END.split(block) if kind == "text" else [block]
        paragraph = ""
        for sentence in sentences:
            for part in wrap(sentence, width=PARAGRAPH_CHARACTERS, break_on_hyphens=False):
                if paragraph and len(paragraph) + len(part) + 1 > PARAGRAPH_CHARACTERS:
                    yield {"kind": kind, "text": paragraph}
                    paragraph = ""
                paragraph = f"{paragraph} {part}" if paragraph else part
        if paragraph:
            yield {"kind": kind, "text": paragraph}


def _lesson_chunks(blocks):
    chunk = []
    size = 0
    for block in blocks:
        length = len(block["text"])
        if chunk and (size + length > LESSON_CHARACTERS or block["kind"] == "heading" and size > LESSON_CHARACTERS // 2):
            yield chunk
            chunk, size = [], 0
        chunk.append(block)
        size += length
    if chunk:
        yield chunk


def _terms(text):
    return [match for match in TERM.finditer(text) if match.group().casefold() not in ENGLISH_STOP_WORDS]


def _study_notes(blocks):
    candidates = []
    seen = set()
    for block_number, block in enumerate(blocks):
        if block["kind"] == "heading":
            continue
        for sentence in SENTENCE_END.split(block["text"]):
            sentence = LIST_ITEM.sub("", sentence).strip()
            key = " ".join(sentence.casefold().split())
            if len(sentence.split()) < 3 or key in seen:
                continue
            seen.add(key)
            if EXAMPLE.search(sentence):
                category = "Examples"
            elif DEFINITION.match(sentence):
                category = "Definitions"
            elif block["kind"] == "list" or METHOD.search(sentence):
                category = "Steps, comparisons and other details"
            else:
                category = "Main ideas"
            candidates.append((block_number, category, sentence))

    counts = Counter(term.group().casefold() for _, _, sentence in candidates for term in _terms(sentence))
    covered = set()
    scores = []
    for block_number, category, sentence in candidates:
        words = {term.group().casefold() for term in _terms(sentence)}
        recurrence = sum(min(counts[word] - 1, 3) for word in words) / max(len(words), 1)
        scores.append(recurrence + (category != "Main ideas") + (block_number not in covered))
        covered.add(block_number)
    target = min(14, max(6, (len(candidates) * 2 + 2) // 3))
    selected = set(sorted(range(len(candidates)), key=scores.__getitem__, reverse=True)[:target])
    groups = {name: [] for name in ("Main ideas", "Definitions", "Steps, comparisons and other details", "Examples")}
    for index in sorted(selected):
        _, category, sentence = candidates[index]
        definition = DEFINITION.match(sentence) if category == "Definitions" else None
        if definition:
            end = definition.end("term")
            groups[category].append({"term": sentence[:end], "explanation": sentence[end:].lstrip()})
        else:
            groups[category].append(sentence)
    return [{"title": name, "points": points} for name, points in groups.items() if points], candidates, counts


def _practice(candidates, counts):
    questions = []
    used_terms = set()
    priority = {"Definitions": 0, "Examples": 1, "Main ideas": 2, "Steps, comparisons and other details": 2}
    for _, category, sentence in sorted(candidates, key=lambda item: priority[item[1]]):
        definition = DEFINITION.match(sentence)
        matches = _terms(sentence)
        terms_in_sentence = Counter(match.group().casefold() for match in matches)
        options = [match for match in matches if terms_in_sentence[match.group().casefold()] == 1 and match.group().casefold() not in used_terms]
        if definition and category == "Definitions":
            term = definition["term"].strip()
            question = f"How does the PDF define {term}?"
        elif options and len(sentence.split()) >= 5:
            match = max(options, key=lambda item: (counts[item.group().casefold()], len(item.group())))
            term = match.group()
            question = f"Fill in the blank.\n{sentence[:match.start()]}____{sentence[match.end():]}"
        else:
            continue
        if term.casefold() in used_terms:
            continue
        used_terms.add(term.casefold())
        questions.append({"question": question, "answer": sentence})
        if len(questions) == 5:
            break
    if not questions and candidates:
        questions.append({"question": "Explain the main idea in your own words.", "answer": candidates[0][2]})
    return questions


def _lesson(page, blocks):
    groups, candidates, counts = _study_notes(blocks)
    heading = next((block["text"].rstrip(":") for block in blocks[:2] if block["kind"] == "heading"), "")
    return {
        "page": page, "title": heading, "blocks": blocks, "groups": groups,
        "practice": _practice(candidates, counts),
    }


def build_pdf_lessons(pages: list[dict], visual_pages=()) -> list[dict]:
    lessons = []
    for page in pages:
        number = page["page"]
        blocks = list(_readable_blocks(page["text"]))
        page_lessons = [_lesson(number, chunk) for chunk in _lesson_chunks(blocks)]
        if number in visual_pages:
            if not page_lessons:
                page_lessons.append(_lesson(number, []))
            captions = dict.fromkeys(
                sentence for block in blocks for sentence in SENTENCE_END.split(block["text"])
                if 8 <= len(sentence) <= 260 and FIGURE_REFERENCE.search(sentence)
            )
            page_lessons[0]["visual"] = {"captions": list(captions)[:5]}
        lessons.extend(page_lessons)
    return lessons


def upgrade_pdf_lesson(lesson: dict) -> dict:
    if "blocks" in lesson:
        return lesson
    return _lesson(lesson["page"], list(_readable_blocks(lesson["passage"])))


def pdf_reading_lessons(lessons: list[dict]) -> list[dict]:
    lessons = [upgrade_pdf_lesson(lesson) for lesson in lessons]
    source_by_page = {}
    for lesson in lessons:
        source_by_page.setdefault(lesson["page"], []).extend(block["text"] for block in lesson["blocks"])
    pages = [{"page": page, "text": "\n".join(blocks)} for page, blocks in source_by_page.items()]
    charts = build_pdf_charts(pages)
    return [{**lesson, "charts": charts.pop(lesson["page"], [])} for lesson in lessons]

"""Plot frequency distributions and paired observations supplied in PDF exercises."""

import calendar
import math
import re
from bisect import bisect_right
from itertools import accumulate


NUMBER = r"[+\-−]?(?:\d{1,12}(?:\.\d{1,8})?|\.\d{1,8})"
INTERVAL = rf"(?P<low>{NUMBER})\s*[-–—−]\s*(?P<high>{NUMBER})"
FREQUENCY_ROW = re.compile(rf"(?<![\w.]){INTERVAL}\s+(?P<count>\d{{1,9}})(?=\s|$)")
RANGE = re.compile(rf"(?<![\w.]){INTERVAL}")
NUMBERS = re.compile(rf"(?<![\w.]){NUMBER}(?:(?:\s*[,;]\s*|\s+){NUMBER}){{4,}}")
QUESTION = re.compile(r"(?m)^[ \t]*(\d{1,3})\.[ \t]+(?=[A-Z])")
SAMPLE_SIZE = re.compile(r"\b(\d{1,5})\s+(?:students|participants|employees|individuals|observations|respondents)\b", re.I)
CLASS_WIDTH = re.compile(r"\b(?:width|length)\s*(?:of\s+)?(\d{1,8}(?:\.\d+)?)\b", re.I)
MONTH_NAMES = list(calendar.month_name)[1:]
MONTH_NUMBER = {month.lower(): index for index, month in enumerate(MONTH_NAMES, 1)}
MONTH_VALUE = re.compile(rf"\b({'|'.join(MONTH_NAMES)})\s+({NUMBER})", re.I)
CHARTS = {
    "histogram": r"\bhistograms?\b", "polygon": r"\bfrequency polygons?\b", "ogive": r"\bogives?\b",
    "scatter": r"\bscatter (?:plots?|graphs?|diagrams?)\b", "series": r"\btime[\s-]+series (?:plots?|graphs?|charts?)\b",
}


def _num(value):
    return float(value.replace("−", "-"))


def _label(value):
    return f"{value:.6g}"


def _requested(text):
    instructions = re.findall(r"\b(?:draw|plot|construct|create|make)\b[^.!?;:]{0,120}", " ".join(text.split()), re.I)
    return [kind for kind, pattern in CHARTS.items() if any(re.search(pattern, line, re.I) for line in instructions)]


def _question_sources(pages):
    texts = [page["text"].strip() for page in pages]
    starts = list(accumulate([0, *(len(text) + 1 for text in texts)]))
    document = "\n".join(texts)
    questions = list(QUESTION.finditer(document))
    if not questions:
        yield from ((page["page"], None, text) for page, text in zip(pages, texts))
        return
    if questions[0].start():
        for index, page in enumerate(pages):
            if starts[index] >= questions[0].start():
                break
            yield page["page"], None, document[starts[index]:min(starts[index + 1], questions[0].start())]
    for index, question in enumerate(questions):
        end = questions[index + 1].start() if index + 1 < len(questions) else len(document)
        text = document[question.end():end]
        instruction = list(re.finditer(r"\b(?:draw|plot|construct|create|make)\b", text, re.I))
        position = question.end() + (instruction[-1].start() if instruction else 0)
        page_index = min(bisect_right(starts, position) - 1, len(pages) - 1)
        yield pages[page_index]["page"], int(question[1]), text


def _frequency_rows(text, size):
    matches = list(FREQUENCY_ROW.finditer(text))
    if not 2 <= len(matches) <= 50:
        return []
    rows = [(_num(match["low"]), _num(match["high"]), int(match["count"])) for match in matches]
    rows = _continuous(rows)
    if not rows or (size is not None and sum(row[2] for row in rows) != size):
        return []
    return rows


def _continuous(rows):
    pairs = list(zip(rows, rows[1:]))
    if any(low > high for low, high, _ in rows):
        return []
    if all(math.isclose(high, low, abs_tol=1e-8) for (_, high, _), (low, _, _) in pairs):
        return rows if all(low < high for low, high, _ in rows) else []
    if all(boundary.is_integer() for row in rows for boundary in row[:2]) and all(
        high + 1 == low for (_, high, _), (low, _, _) in pairs
    ):
        return [(low - .5, high + .5, count) for low, high, count in rows]
    return []


def _numeric_run(text, expected_size, page):
    candidates = [(match.start(), [_num(value.group()) for value in re.finditer(NUMBER, match.group())]) for match in NUMBERS.finditer(text)]
    for start, numbers in sorted(candidates, key=lambda entry: len(entry[1]), reverse=True):
        if expected_size is None or len(numbers) in expected_size:
            return start, numbers
        if numbers[-1] in {page, page - 1} and len(numbers) - 1 in expected_size:
            return start, numbers[:-1]
    return 0, []


def _group_observations(text, size, page):
    _, values = _numeric_run(text, {size} if size else None, page)
    if not 5 <= len(values) <= 5000:
        return [], ""
    first, last = min(values), max(values)
    explicit = [(_num(match["low"]), _num(match["high"]), 0) for match in RANGE.finditer(text)]
    rows = _continuous(explicit) if 2 <= len(explicit) <= 50 else []
    note = "Class intervals given in the PDF, expressed as continuous boundaries."
    if not rows:
        width_match = CLASS_WIDTH.search(text)
        width = _num(width_match[1]) if width_match else _nice_step((last - first) / 7 or 1)
        if not width or (last - first) / width >= 49:
            return [], ""
        offset = .5 if width.is_integer() and all(value.is_integer() for value in values) else 0
        left = math.floor(first / width) * width - offset
        count = max(1, math.floor((last - left) / width) + 1)
        rows = [(left + i * width, left + (i + 1) * width, 0) for i in range(count)]
        note = f"Grouped the original observations into classes of width {_label(width)}."
        if not width_match:
            note = f"The PDF leaves the class width open. This graph groups the observations in classes of width {_label(width)}."
    edges = [row[0] for row in rows] + [rows[-1][1]]
    counts = [0] * len(rows)
    for value in values:
        if not edges[0] <= value <= edges[-1]:
            return [], ""
        counts[min(bisect_right(edges, value) - 1, len(counts) - 1)] += 1
    return [(low, high, count) for (low, high, _), count in zip(rows, counts)], note


def _axis_labels(header):
    header = header.rsplit(":", 1)[-1]
    columns = re.findall(r"[A-Za-z][A-Za-z ]{0,36}\([^()\n]{1,26}\)", header)
    labels = list(dict.fromkeys(re.sub(r"^Student\s+", "", item.strip(), flags=re.I).strip() for item in columns))
    if len(labels) >= 2:
        return labels[0], labels[1]
    if labels and re.search(r"\bmarks\b", header, re.I):
        return labels[0], "Marks"
    return "X value", "Y value"


def _nice_step(value):
    scale = 10 ** math.floor(math.log10(max(value, 1e-12)))
    return float(next(step * scale for step in (1, 2, 2.5, 5, 10) if step * scale >= value))


def _plot(title, x_label, y_label, points=(), bars=(), marker="line", x_names=None, zero_y=False):
    """Calculate a responsive chart's geometry using the actual numeric scale."""
    xs = [x for x, _ in points] + [edge for low, high, _ in bars for edge in (low, high)]
    ys = [y for x, y in points] + [height for _, _, height in bars]
    x_min, x_max = min(xs), max(xs)
    if x_min == x_max:
        x_min, x_max = x_min - .5, x_max + .5
    y_min, y_max = (0 if zero_y else min(ys)), max(ys)
    y_step = _nice_step((y_max - y_min) / 5 or 1)
    y_min = math.floor(y_min / y_step) * y_step
    y_max = max(y_min + y_step, math.ceil(y_max / y_step) * y_step)
    left, right, top, bottom = 79, 611, 20, 252

    def x_px(value):
        return round(left + (value - x_min) / (x_max - x_min) * (right - left), 2)

    def y_px(value):
        return round(bottom - (value - y_min) / (y_max - y_min) * (bottom - top), 2)

    if x_names:
        x_ticks = [(x_px(value), label) for value, label in x_names.items()]
    else:
        x_step = _nice_step((x_max - x_min) / 8)
        x_ticks = [(x_px(index * x_step), _label(index * x_step)) for index in range(math.ceil(x_min / x_step), math.floor(x_max / x_step) + 1)]
    y_ticks = [(y_px(y_min + i * y_step), _label(y_min + i * y_step)) for i in range(round((y_max - y_min) / y_step) + 1)]
    return {
        "title": title, "x_label": x_label, "y_label": y_label, "x_ticks": x_ticks, "y_ticks": y_ticks,
        "marker": marker, "points": [(x_px(x), y_px(y), _label(x), _label(y)) for x, y in points],
        "bars": [(x_px(low), y_px(height), x_px(high) - x_px(low), bottom - y_px(height), _label(low), _label(high), _label(height)) for low, high, height in bars],
    }


def _frequency_exercise(text, kinds, size, page):
    rows = _frequency_rows(text, size)
    note = "Class intervals and counts come from the PDF table."
    if not rows:
        rows, note = _group_observations(text, size, page)
    if not rows or not any(count for _, _, count in rows):
        return None
    widths = [high - low for low, high, _ in rows]
    unequal = any(not math.isclose(width, widths[0], abs_tol=1e-8) for width in widths[1:])
    use_density = unequal or bool(re.search(r"\bfrequency density\b", text, re.I))
    cumulative = list(accumulate(count for _, _, count in rows))
    data = [(low, high, count, width, count / width, total) for (low, high, count), width, total in zip(rows, widths, cumulative)]
    unit_match = re.search(r"(?:in|time\s*\()\s*(?:in\s+)?(hours|minutes|seconds)\b", text, re.I)
    x_label = f"Time ({unit_match[1].lower()})" if unit_match else "Class value"
    plots = []
    if "histogram" in kinds:
        plots.append(_plot("Histogram", x_label, "Frequency density" if use_density else "Frequency", bars=[(low, high, density if use_density else count) for low, high, count, _, density, _ in data], zero_y=True))
    if "polygon" in kinds:
        plots.append(_plot("Frequency polygon", x_label, "Frequency", points=[((low + high) / 2, count) for low, high, count in rows], zero_y=True))
    if "ogive" in kinds:
        plots.append(_plot("Ogive", x_label, "Cumulative frequency", points=[(rows[0][0], 0), *((high, total) for _, high, _, _, _, total in data)], zero_y=True))
    first = data[0]
    return {
        "plots": plots, "note": note, "total": cumulative[-1],
        "density_example": f"{first[2]} ÷ ({_label(first[1])} − {_label(first[0])}) = {_label(first[4])}" if use_density else "",
        "columns": ["Class interval", "Frequency", "Class midpoint", "Frequency density", "Relative frequency", "Cumulative frequency"],
        "rows": [[f"{_label(low)}–{_label(high)}", count, _label((low + high) / 2), _label(density), f"{count / cumulative[-1]:.1%}", total] for low, high, count, _, density, total in data],
    }


def _paired_exercise(text, kind, size, page):
    month_rows = [(MONTH_NUMBER[month.lower()], _num(value)) for month, value in MONTH_VALUE.findall(text)] if kind == "series" else []
    x_names = None
    if len(month_rows) >= 3 and len({x for x, _ in month_rows}) == len(month_rows):
        pairs = sorted(month_rows)
        x_names = {x: MONTH_NAMES[x - 1][:3] for x, _ in pairs}
        x_label, y_label = "Month", "Sales (units)" if "sales" in text.lower() else "Value"
    else:
        start, values = _numeric_run(text, {size * 2, size * 3} if size else None, page)
        if size and len(values) == size * 3 and values[::3] == list(range(1, size + 1)):
            values = [value for index, value in enumerate(values) if index % 3]
        if len(values) % 2 or not 6 <= len(values) <= 400 or (size and len(values) != size * 2):
            return None
        pairs = list(zip(values[::2], values[1::2]))
        x_label, y_label = _axis_labels(text[:start])
        if kind == "series":
            if len({x for x, _ in pairs}) != len(pairs) or not all(x.is_integer() and 1900 <= x <= 2200 for x, _ in pairs):
                return None
            pairs.sort()
            x_label = "Year"
            if re.search(r"\bsales\b", text, re.I):
                y_label = "Sales (lakh rupees)" if "lakh" in text.lower() else "Sales"
    title = "Scatter plot" if kind == "scatter" else "Time-series plot"
    rows = [[x_names[x] if x_names else _label(x), _label(y)] for x, y in pairs]
    return {"plots": [_plot(title, x_label, y_label, points=pairs, marker="dots" if kind == "scatter" else "line", x_names=x_names)],
            "total": len(pairs), "note": "Each point uses the paired values from the PDF.", "columns": [x_label, y_label], "rows": rows}


def build_pdf_charts(pages):
    result = {}
    for page, question, text in _question_sources(pages):
        kinds = _requested(text)
        if not kinds:
            continue
        match = SAMPLE_SIZE.search(text)
        size = int(match[1]) if match else None
        exercise = _frequency_exercise(text, kinds, size, page) if any(kind in kinds for kind in ("histogram", "polygon", "ogive")) else _paired_exercise(text, kinds[0], size, page)
        if exercise:
            exercise["question"] = question
            result.setdefault(page, []).append(exercise)
    return result

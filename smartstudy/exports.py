"""Export complete current or legacy saved study packs without external services."""

from __future__ import annotations

import re
from html import escape
from urllib.parse import quote, urlsplit

from smartstudy.notes import practice_set

def time_range(offset: int, minutes: int) -> str:
    def clock(value):
        return f"{value // 60:02d}:{value % 60:02d}"
    return f"{clock(offset)}–{clock(offset + minutes)}"


def _md(value: object) -> str:
    """Keep source text as text when a downloaded Markdown file is rendered."""
    text = escape(str(value), quote=False)
    return re.sub(r"([\\`*_\[\]{}#|!])", r"\\\1", text)


def _safe_url(value: object) -> str | None:
    url = str(value)
    parsed = urlsplit(url)
    if parsed.scheme not in ("https", "http") or not parsed.netloc or any(ord(char) < 32 for char in url):
        return None
    return quote(url, safe="/:#?&=%+@,;~.!$*-_")


def _formula_markdown(expression: str) -> list[str]:
    longest = max((len(part) for part in re.findall(r"`+", expression)), default=0)
    fence = "`" * max(3, longest + 1)
    return [fence + "text", expression, fence]


def _point_source(notes: dict, point: dict) -> str:
    if point.get("page") is not None:
        return f"{notes.get('source_name', 'Uploaded PDF')}, p. {point['page']}"
    return "Built-in catalogue"


def _markdown_notes(notes: dict) -> list[str]:
    lines = ["", "### Definition", "", _md(notes.get("summary", "")), "", "Study support source: Built-in catalogue."]
    if notes.get("word_count") is not None:
        reading = f" · approximately {notes['estimated_reading_minutes']} min reading at 180 words/min" if notes.get("estimated_reading_minutes") else ""
        lines.extend(["", f"{notes['word_count']} study words{reading}. Practice may take longer."])
    if notes.get("bullets"):
        lines.extend(["", "### Key ideas and cited excerpts", ""])
        for point in notes["bullets"]:
            lines.append(f"- {_md(point.get('text', ''))} *({_md(_point_source(notes, point))})*")
    for section in notes.get("explanations", []):
        lines.extend(["", f"### {_md(section.get('heading', 'Explanation'))}", "", _md(section.get("body", ""))])
    worked = notes.get("worked_example") or {}
    if worked:
        lines.extend(["", "### Worked example", "", f"**Problem:** {_md(worked.get('problem', ''))}", ""])
        lines.extend(f"{index}. {_md(step)}" for index, step in enumerate(worked.get("steps", []), 1))
        lines.extend(["", f"**Answer:** {_md(worked.get('answer', ''))}"])
    elif notes.get("example"):
        lines.extend(["", "### Example", "", _md(notes["example"])])
    for formula in notes.get("formulas", []):
        lines.extend(["", f"### {_md(formula.get('label', 'Formula'))}", ""])
        lines.extend(_formula_markdown(str(formula.get("expression", ""))))
        lines.extend(["", _md(formula.get("explanation", ""))])
    if notes.get("common_mistakes"):
        lines.extend(["", "### Common mistakes", ""])
        lines.extend(f"- {_md(value)}" for value in notes["common_mistakes"])
    if notes.get("related_notes"):
        lines.extend(["", "### Related concepts"])
        for item in notes["related_notes"]:
            lines.extend(["", f"#### {_md(item['name'])}", "", _md(item["summary"]), ""])
            lines.extend(f"- {_md(point)}" for point in item["key_points"])
            if item["example"]:
                lines.extend(["", _md(item["example"])])
    if notes.get("recap"):
        lines.extend(["", "### Final recap", ""])
        lines.extend(f"- {_md(value)}" for value in notes["recap"])
    if notes.get("remember"):
        lines.extend(["", f"**Remember:** {_md(notes['remember'])}"])
    if notes.get("notice"):
        lines.extend(["", f"Source and depth note: {_md(notes['notice'])}"])
    questions = practice_set(notes)
    if questions:
        lines.extend(["", "### Practice Set", ""])
        lines.extend(f"{index}. {_md(item['question'])}" for index, item in enumerate(questions, 1))
        lines.extend(["", "### Answers", ""])
        lines.extend(f"{index}. {_md(item['answer'])}" for index, item in enumerate(questions, 1))
    return lines


def plan_to_markdown(plan: dict) -> str:
    lines = [
        "# SmartStudy AI study pack", "", f"Subject: {_md(plan['subject_code'])}",
        f"Available time: {plan['budget_minutes']} minutes", f"Allocated: {plan['allocated_minutes']} minutes",
        f"Remaining: {plan['remaining_minutes']} minutes", f"Saved at: {_md(plan.get('created_at', ''))} (UTC)",
        "", "Times below are elapsed from your session start.", "", "## Schedule", "",
        "| Time | Topic | Minutes | Focus |", "| --- | --- | ---: | --- |",
    ]
    offset = 0
    for item in plan["items"]:
        lines.append(f"| {time_range(offset, item['minutes'])} | {_md(item['name'])} | {item['minutes']} | {_md(item.get('depth', 'Revision'))} |")
        offset += item["minutes"]
    for index, item in enumerate(plan["items"], 1):
        notes = item.get("notes", {})
        lines.extend([
            "", f"## {item.get('sequence', index)}. {_md(item['name'])}", "",
            f"{item['minutes']} minutes · {_md(item.get('depth', 'Revision'))} · {_md(notes.get('source', 'Built-in notes'))}",
            "", _md(item.get("reason", "")),
        ])
        lines.extend(_markdown_notes(notes))
    if plan.get("deferred"):
        lines.extend(["", "## Deferred topics", ""])
        lines.extend(f"- {_md(item['name'])}: {_md(item['reason'])}" for item in plan["deferred"])
    lines.extend(["", "## Planning assumptions", ""])
    lines.extend(f"- {_md(assumption)}" for assumption in plan.get("assumptions", []))
    lines.extend(["", "Confidence is self-reported. Planned or completed study time does not prove mastery.", "", "## References", ""])
    for source in plan.get("references", []):
        url = _safe_url(source.get("url", ""))
        lines.append(f"- [{_md(source['label'])}]({url})" if url else f"- {_md(source.get('label', 'Reference'))}: {_md(source.get('url', ''))}")
    return "\n".join(lines)


def _h(value: object) -> str:
    return escape(str(value)).replace("\n", "<br>")


def _html_notes(notes: dict) -> str:
    chunks = [f"<h3>Definition</h3><p>{_h(notes.get('summary', ''))}</p>", "<p class='source'>Study support source: Built-in catalogue.</p>"]
    if notes.get("word_count") is not None:
        estimate = f" · approximately {notes['estimated_reading_minutes']} min reading at 180 words/min" if notes.get("estimated_reading_minutes") else ""
        chunks.append(f"<p class='muted'>{notes['word_count']} study words{estimate}. Practice may take longer.</p>")
    if notes.get("bullets"):
        points = "".join(f"<li>{_h(point.get('text', ''))}<span class='source'>{_h(_point_source(notes, point))}</span></li>" for point in notes["bullets"])
        chunks.append(f"<h3>Key ideas and cited excerpts</h3><ul>{points}</ul>")
    for section in notes.get("explanations", []):
        chunks.append(f"<h3>{_h(section.get('heading', 'Explanation'))}</h3><p>{_h(section.get('body', ''))}</p>")
    worked = notes.get("worked_example") or {}
    if worked:
        steps = "".join(f"<li>{_h(step)}</li>" for step in worked.get("steps", []))
        chunks.append(f"<h3>Worked example</h3><p><strong>Problem:</strong> {_h(worked.get('problem', ''))}</p><ol>{steps}</ol><p class='answer'><strong>Answer:</strong> {_h(worked.get('answer', ''))}</p>")
    elif notes.get("example"):
        chunks.append(f"<h3>Example</h3><p>{_h(notes['example'])}</p>")
    for formula in notes.get("formulas", []):
        expression = escape(str(formula.get("expression", "")))
        chunks.append(f"<h3>{_h(formula.get('label', 'Formula'))}</h3><pre class='formula'><code>{expression}</code></pre><p>{_h(formula.get('explanation', ''))}</p>")
    if notes.get("common_mistakes"):
        chunks.append("<h3>Common mistakes</h3><ul>" + "".join(f"<li>{_h(value)}</li>" for value in notes["common_mistakes"]) + "</ul>")
    if notes.get("related_notes"):
        chunks.append("<h3>Related concepts</h3>")
        for item in notes["related_notes"]:
            chunks.append(f"<h4>{_h(item['name'])}</h4><p>{_h(item['summary'])}</p>")
            chunks.append("<ul>" + "".join(f"<li>{_h(point)}</li>" for point in item["key_points"]) + "</ul>")
            if item["example"]:
                chunks.append(f"<p>{_h(item['example'])}</p>")
    if notes.get("recap"):
        chunks.append("<h3>Final recap</h3><ul>" + "".join(f"<li>{_h(value)}</li>" for value in notes["recap"]) + "</ul>")
    if notes.get("remember"):
        chunks.append(f"<p><strong>Remember:</strong> {_h(notes['remember'])}</p>")
    if notes.get("notice"):
        chunks.append(f"<p class='muted notice'>{_h(notes['notice'])}</p>")
    questions = practice_set(notes)
    if questions:
        chunks.append("<h3>Practice Set</h3><ol>" + "".join(f"<li>{_h(item['question'])}</li>" for item in questions) + "</ol>")
        chunks.append("<h3>Answers</h3><ol>" + "".join(f"<li>{_h(item['answer'])}</li>" for item in questions) + "</ol>")
    return "".join(chunks)


def plan_to_html(plan: dict) -> str:
    """Export complete notes with a dark screen theme and light printable pages.

    New structured fields are optional so previously saved study packs still
    export correctly. PDF/user text is escaped and reference links allow only
    HTTP(S); the document contains no scripts or external asset requirements.
    """
    sections, rows = [], []
    offset = 0
    for index, item in enumerate(plan["items"], 1):
        rows.append(f"<tr><td>{time_range(offset, item['minutes'])}</td><td><a href='#topic-{index}'>{_h(item['name'])}</a></td><td>{item['minutes']}</td><td>{_h(item.get('depth', 'Revision'))}</td></tr>")
        offset += item["minutes"]
        notes = item.get("notes", {})
        sections.append(f"<article id='topic-{index}'><p class='eyebrow'>STUDY BLOCK {item.get('sequence', index)}</p><h2>{_h(item['name'])}</h2><p class='muted'>{item['minutes']} minutes · {_h(item.get('depth', 'Revision'))} · {_h(notes.get('source', 'Built-in notes'))}</p><p>{_h(item.get('reason', ''))}</p>{_html_notes(notes)}</article>")
    deferred = "".join(f"<li><strong>{_h(item['name'])}</strong>: {_h(item['reason'])}</li>" for item in plan.get("deferred", []))
    assumptions = "".join(f"<li>{_h(value)}</li>" for value in plan.get("assumptions", []))
    references = []
    for source in plan.get("references", []):
        url = _safe_url(source.get("url", ""))
        link = f"<a href='{escape(url, quote=True)}'>{_h(source.get('url', ''))}</a>" if url else _h(source.get("url", ""))
        references.append(f"<li>{_h(source.get('label', 'Reference'))}: {link}</li>")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>SmartStudy AI Study Pack</title><style>
:root{{color-scheme:dark}}*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{font-family:Arial,Helvetica,sans-serif;max-width:960px;margin:48px auto;padding:0 26px;background:#0d1220;color:#e5eaf5;line-height:1.75;font-size:16px}}h1,h2,h3{{line-height:1.3;letter-spacing:-.025em}}h1{{font-size:38px;margin:10px 0 18px}}h2{{font-size:28px;margin:5px 0 16px}}h3{{font-size:19px;margin:30px 0 12px;color:#e8e4ff}}.eyebrow{{color:#b6a8ff;font-weight:700;letter-spacing:2px;font-size:11px}}.muted,.source{{color:#aebad0;font-size:13px}}.source{{display:block;margin-top:5px}}article{{padding:30px;border:1px solid #2e3850;border-radius:18px;background:#141d2f;margin:32px 0;scroll-margin-top:20px}}table{{border-collapse:collapse;width:100%;margin:24px 0;font-size:14px}}td,th{{padding:13px;border:1px solid #34405b;text-align:left}}th{{background:#202a42;color:#edf0ff}}li{{margin:10px 0}}a{{color:#bcafff;text-underline-offset:3px;overflow-wrap:anywhere}}.formula{{white-space:pre-wrap;overflow-wrap:anywhere;padding:18px;border:1px solid #394766;background:#0d1525;color:#e2efff;border-radius:10px;font:14px/1.65 Consolas,monospace}}.answer{{border-left:3px solid #64bca9;padding-left:14px}}.practice{{margin:22px 0}}.notice{{border-top:1px solid #34405b;padding-top:18px;margin-top:28px}}footer{{margin:38px 0}}@media(max-width:650px){{body{{padding:0 16px;margin:24px auto}}article{{padding:20px 16px}}h1{{font-size:30px}}td,th{{padding:8px;font-size:12px}}}}@media(prefers-reduced-motion:reduce){{html{{scroll-behavior:auto}}}}@media print{{:root{{color-scheme:light}}body{{margin:0;max-width:none;padding:0;background:#fff;color:#172033;font-size:11pt;line-height:1.5}}article{{border:0;border-top:1px solid #b7c0d0;border-radius:0;background:#fff;padding:16px 0;margin:20px 0}}h1{{font-size:24pt}}h2{{font-size:19pt}}h3{{color:#172033;font-size:13pt}}h2,h3{{break-after:avoid}}p,li{{orphans:3;widows:3}}.muted,.source,.eyebrow{{color:#47536a}}a{{color:#243a65}}table{{font-size:10pt}}td,th{{border-color:#b7c0d0}}th{{background:#edf0f5;color:#172033}}.formula{{background:#f4f6fa;color:#172033;border-color:#c9d0dc;break-inside:avoid}}.practice{{break-inside:avoid}}.answer{{border-color:#487e70}}.notice{{border-color:#c9d0dc}}@page{{size:auto;margin:16mm}}}}
</style></head><body><header><p class="eyebrow">SMARTSTUDY AI · YOUR STUDY PACK</p><h1>Make your study time count.</h1><p>{_h(plan['subject_code'])} · {plan['budget_minutes']} minutes available · {plan['allocated_minutes']} allocated · {plan['remaining_minutes']} remaining</p><p class="muted">Elapsed schedule times begin at 00:00. Confidence is self-reported; completing a session does not prove mastery.</p></header><h2>Study schedule</h2><p class="muted">Select a topic in the schedule to jump to its complete notes.</p><table><thead><tr><th>Elapsed time</th><th>Topic</th><th>Minutes</th><th>Focus</th></tr></thead><tbody>{''.join(rows)}</tbody></table>{''.join(sections)}<section><h2>Deferred topics</h2><ul>{deferred or '<li>None.</li>'}</ul><h2>Planning assumptions</h2><ul>{assumptions}</ul><h2>References</h2><ul>{''.join(references)}</ul></section><footer class="muted">This study pack works offline. Use your browser's Print command to save light-background PDF pages. Reading estimates assume 180 words per minute; practice and equations may take longer.</footer></body></html>"""

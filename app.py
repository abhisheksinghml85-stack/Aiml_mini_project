"""Run with: python -m streamlit run app.py"""

from __future__ import annotations

import html
import logging
import math
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

from smartstudy import db
from smartstudy.catalog import load_catalog, search_topics
from smartstudy.exports import plan_to_html, plan_to_markdown
from smartstudy.notes import build_notes, extract_pdf
from smartstudy.planner import MAX_STUDY_MINUTES, build_plan

ROOT = Path(__file__).resolve().parent
PAGES = {
    "Study desk": ("home", "Home"),
    "Topic library": ("menu_book", "Subjects"),
    "Notes": ("description", "Notes"),
    "My plan": ("calendar_month", "Study Plan"),
    "My progress": ("task_alt", "Progress"),
}
SUBJECT_ICONS = {"DBMS": "laptop_mac", "OS": "monitor", "CN": "lan", "ML": "bar_chart"}
NOTE_DEPTH = {"auto": "Match my time", "quick": "Quick revision", "detailed": "More detailed"}
IST = ZoneInfo("Asia/Kolkata")

st.set_page_config(page_title="StudyDesk", page_icon="📚", layout="wide", initial_sidebar_state="auto")


@st.cache_resource
def bootstrap(path: str, signature: tuple):
    db.initialize(load_catalog(), path)


@st.cache_data(show_spinner=False, max_entries=8)
def parse_pdf(data: bytes, filename: str):
    return extract_pdf(data, filename)


def icon(name: str) -> str:
    return f'<span class="desk-icon" aria-hidden="true">{name}</span>'


def duration(minutes: int) -> str:
    hours, mins = divmod(minutes, 60)
    if not hours:
        return f"{mins} min"
    return f"{hours} hr {mins} min" if mins else f"{hours} hr"


def go(page: str):
    st.session_state["page"] = page


def switch_subject(code: str):
    st.session_state["active_subject"] = code
    go("Topic library")


def open_notes(plan_id: str, topic_id: str):
    st.session_state["active_plan_id"] = plan_id
    st.session_state[f"note_topic_{plan_id}"] = topic_id
    go("Notes")


def selection_key(student_id: int, subject: str):
    return f"topics_{student_id}_{subject}"


def revise_plan(plan: dict, student_id: int):
    subject = plan["subject_code"]
    st.session_state["active_subject"] = subject
    st.session_state[selection_key(student_id, subject)] = list(plan.get("selected_ids", []))
    st.session_state[f"known_{student_id}_{subject}"] = plan.get("known_prerequisites", False)
    st.session_state["study_budget"] = plan["budget_minutes"]
    sync_hour_entry()
    st.session_state[f"notes_depth_{student_id}_{subject}"] = plan.get("note_depth", "auto")
    for topic_id, rating in plan.get("confidence_inputs", {}).items():
        st.session_state[f"confidence_{student_id}_{topic_id}"] = rating
    if plan.get("pdf_name"):
        st.session_state["pdf_reminder"] = True
    go("Study desk")


def choose_topic(student_id: int, subject: str, topic_id: str):
    key = selection_key(student_id, subject)
    chosen = list(st.session_state.get(key, []))
    if topic_id not in chosen and len(chosen) < 12:
        st.session_state[key] = [*chosen, topic_id]
    go("Study desk")


def safe_error(error: Exception):
    if isinstance(error, ValueError):
        st.error(str(error))
    else:
        logging.exception("StudyDesk operation failed")
        st.error("The change could not be saved. Check that the study database is writable and try again.")


def empty(message: str):
    st.html(f'<p class="empty">{html.escape(message)}</p>')


def subject_picker(subjects: list[dict]):
    labels = {row["subject_code"]: row["name"] for row in subjects}
    return st.selectbox("Subject", list(labels), key="active_subject", format_func=lambda code: f"{code} · {labels[code]}")


def render_note_body(notes: dict):
    """Render the same source-labelled content in the reader and topic library.

    Older snapshots without the richer fields remain readable.
    """
    if notes.get("summary"):
        st.html(f"<div class='note-summary'>{html.escape(notes['summary'])}</div>")
    if notes.get("bullets"):
        st.markdown("### Key ideas")
        for point in notes["bullets"]:
            if point.get("page") is not None:
                source = f"{notes.get('source_name') or 'Uploaded PDF'} · page {point['page']}"
                citation = f"<div class='source-note'>{html.escape(source)}</div>"
            else:
                citation = ""
            st.html(f"<div class='point'>{html.escape(point['text'])}{citation}</div>")
    if notes.get("explanations"):
        st.markdown("### Understand the concept")
        for section in notes["explanations"]:
            st.markdown(f"**{section['heading']}**")
            st.write(section["body"])
    worked = notes.get("worked_example")
    if worked:
        st.markdown("### Worked example")
        st.write(worked["problem"])
        for number, step in enumerate(worked.get("steps", []), 1):
            st.markdown(f"**{number}.** {step}")
        if worked.get("answer"):
            st.html(f"<div class='answer-card'><strong>Result</strong><br>{html.escape(worked['answer'])}</div>")
    elif notes.get("example"):
        st.markdown("### A quick example")
        st.write(notes["example"])
    if notes.get("formulas"):
        st.markdown("### Useful formulas & rules")
        for formula in notes["formulas"]:
            st.markdown(f"**{formula['label']}**")
            st.code(formula["expression"], language=None, wrap_lines=True)
            st.write(formula["explanation"])
    if notes.get("common_mistakes"):
        st.markdown("### Common mistakes to avoid")
        for mistake in notes["common_mistakes"]:
            st.markdown(f"- {mistake}")
    questions = list(notes.get("practice_questions", []))
    if not questions and notes.get("check_question"):
        questions = [{"question": notes["check_question"], "answer": notes.get("check_answer", "")}]
    if questions:
        st.markdown("### Practice & self-check")
        st.caption("Try answering from memory, then check the explanation.")
        for number, question in enumerate(questions, 1):
            st.markdown(f"**{number}. {question['question']}**")
            with st.expander(f"Reveal answer {number}"):
                st.write(question["answer"])
    if notes.get("recap"):
        st.markdown("### Your last-minute recap")
        for point in notes["recap"]:
            st.markdown(f"- {point}")
    elif notes.get("remember"):
        st.info(notes["remember"])


def sidebar():
    if "pending_page" in st.session_state:
        go(st.session_state.pop("pending_page"))
    if "pending_profile" in st.session_state:
        st.session_state["student_id"] = st.session_state.pop("pending_profile")
    profiles = {p["student_id"]: p["display_name"] for p in db.students()}
    with st.sidebar:
        st.html(f'<div class="brand">{icon("school")}<div><strong>StudyDesk</strong><span>My Study Space</span></div></div>')
        st.radio(
            "Workspace", list(PAGES), key="page", label_visibility="collapsed", width="stretch",
            format_func=lambda page: f":material/{PAGES[page][0]}: {PAGES[page][1]}",
        )
        with st.container(key="settings"):
            with st.expander("Settings", icon=":material/settings:"):
                student_id = st.selectbox("Study profile", list(profiles), format_func=profiles.get, key="student_id")
                with st.form("new_profile", clear_on_submit=True, border=False):
                    name = st.text_input("Display name", max_chars=50)
                    if st.form_submit_button("Create profile"):
                        try:
                            st.session_state["pending_profile"] = db.add_student(name)
                            st.session_state.pop("active_plan_id", None)
                            st.rerun()
                        except (ValueError, sqlite3.Error) as error:
                            safe_error(error)
    return student_id, profiles[student_id]


def home_header(profile: str):
    today = datetime.now(IST).strftime("%a, %d %b %Y")
    st.html(f"""
        <div class="home-heading">
          <div><h1>Hi, {html.escape(profile)} <span aria-hidden="true">👋</span></h1>
          <p>Stay consistent, keep learning!</p></div>
          <div class="date-pill">{icon("calendar_month")} {today}</div>
        </div>
        <div class="study-banner">
          <div class="book-art" aria-hidden="true">
            <i class="book book-bottom"></i><i class="book book-top"></i>
            <div class="pencil-cup"><i></i><i></i><i></i><b></b></div>
          </div>
          <div class="banner-steps"><span>Plan</span>{icon("chevron_right")}<span>Study</span>{icon("chevron_right")}<span>Revise</span>{icon("chevron_right")}<span>Practice</span></div>
          <div class="sticky-note" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
        </div>
    """)


def render_subject_cards(subjects: list[dict]):
    for column, record in zip(st.columns(len(subjects)), subjects):
        code = record["subject_code"]
        with column, st.container(key=f"subject_{code}"):
            st.button(
                f"**{code}**  \n{record['topic_count']} Topics",
                icon=f":material/{SUBJECT_ICONS[code]}:", help=record["name"],
                key=f"choose_{code}", on_click=switch_subject, args=(code,), width="stretch",
            )


def sync_hour_entry():
    st.session_state["study_hours"] = round(st.session_state["study_budget"] / 60, 2)


def time_unit_picker():
    st.session_state.setdefault("study_budget", 45)
    st.session_state.setdefault("study_hours", 0.75)
    return st.selectbox("Study time", ["Minutes", "Hours"], key="time_unit", on_change=sync_hour_entry)


def session_time_form(unit: str, has_topics: bool):
    with st.form("study_session", border=False):
        amount, action = st.columns([1, 2], vertical_alignment="bottom", gap="small")
        if unit == "Hours":
            hours = amount.number_input("Hours", 0.02, MAX_STUDY_MINUTES / 60, step=0.01, format="%.2f", key="study_hours")
            budget = max(1, round(hours * 60))
        else:
            budget = amount.number_input("Minutes", 1, MAX_STUDY_MINUTES, step=1, key="study_budget")
        start = action.form_submit_button(
            "Start Study", type="primary", icon=":material/play_arrow:", key="generate_plan", disabled=not has_topics,
        )
    if start and unit == "Hours":
        st.session_state["study_budget"] = budget
    return budget, start


def render_desk(subjects: list[dict], student_id: int, profile: str):
    home_header(profile)
    render_subject_cards(subjects)
    left, right = st.columns([1.75, 1], gap="medium")
    with left, st.container(border=True, key="create_session"):
        st.html(f'<h2 class="panel-title">{icon("my_location")} Create Study Session</h2><p class="panel-intro">Select a subject, topics and time to start studying.</p>')
        subject_col, topic_col, time_col = st.columns([1, 1.05, 1.15], gap="medium")
        with subject_col:
            subject = subject_picker(subjects)
        topics = db.topics(subject)
        by_id = {topic["id"]: topic for topic in topics}

        def topic_label(topic_id):
            topic = by_id[topic_id]
            aliases = [alias for alias in topic["aliases"] if alias.casefold() not in topic["name"].casefold()]
            return f"{topic['name']} · {', '.join(aliases[:2])}" if aliases else topic["name"]

        selected = topic_col.multiselect(
            "Topic(s)", list(by_id), key=selection_key(student_id, subject), format_func=topic_label,
            placeholder="Select topics…", max_selections=12,
        )
        with time_col:
            unit = time_unit_picker()
        budget, start = session_time_form(unit, bool(selected))
        with st.expander("Study options"):
            known = st.checkbox("I already know the prerequisite basics", key=f"known_{student_id}_{subject}")
            depth = st.selectbox("Note detail", list(NOTE_DEPTH), format_func=NOTE_DEPTH.get, key=f"notes_depth_{student_id}_{subject}")
            confidence = {}
            for topic_id in selected:
                key = f"confidence_{student_id}_{topic_id}"
                st.session_state.setdefault(key, 3)
                confidence[topic_id] = st.slider(by_id[topic_id]["name"], 1, 5, key=key, help="Your confidence before studying")
    with right, st.container(border=True, key="quick_access"):
        st.html(f'<h2 class="panel-title">{icon("article")} Quick Access</h2>')
        st.button("My Notes", icon=":material/description:", on_click=go, args=("Notes",), width="stretch")
        with st.expander("Study Material (PDF)", icon=":material/picture_as_pdf:", expanded=st.session_state.pop("pdf_reminder", False)):
            upload = st.file_uploader("Add your PDF", type=["pdf"], key=f"pdf_{student_id}_{subject}", max_upload_size=20)
        st.button("Browse Topics", icon=":material/bookmark:", on_click=go, args=("Topic library",), width="stretch")

    if start:
        try:
            with left, st.spinner("Preparing your notes…"):
                document = parse_pdf(upload.getvalue(), upload.name) if upload is not None else None
                plan = build_plan(topics, selected, confidence, budget, known_prerequisites=known, allow_quick_review=True)
                for item in plan["items"]:
                    item["notes"] = build_notes(by_id[item["topic_id"]], item["minutes"], item["confidence"], document, detail_level=depth)
                plan.update(
                    selected_ids=selected, confidence_inputs=confidence, known_prerequisites=known, note_depth=depth,
                    pdf_name=upload.name if upload is not None else None, pdf_warnings=document.get("warnings", []) if document else [],
                    references=next(record["sources"] for record in subjects if record["subject_code"] == subject),
                )
                plan_id = db.save_plan(student_id, plan)
                st.session_state["active_plan_id"] = plan_id
                st.session_state["pending_page"] = "Notes"
                st.rerun()
        except (ValueError, sqlite3.Error) as error:
            with left:
                safe_error(error)


def render_library(subject: str, student_id: int):
    st.caption("Choose a topic to set its study time.")
    topics = db.topics(subject)
    col1, col2 = st.columns([2, 1])
    query = col1.text_input("Search topics", placeholder="Topic name or abbreviation", key=f"library_search_{subject}")
    unit = col2.selectbox("Unit", ["All units", *dict.fromkeys(topic["unit"] for topic in topics)], key=f"library_unit_{subject}")
    filtered = search_topics(topics, query, unit)
    if not filtered:
        empty("No matching topics.")
        return
    pages = (len(filtered) + 7) // 8
    page = st.number_input("Results page", 1, pages, 1, key=f"catalog_page_{subject}_{query}_{unit}") if pages > 1 else 1
    for topic in filtered[(page - 1) * 8:page * 8]:
        with st.container(border=True):
            left, right = st.columns([4, 1])
            left.subheader(topic["name"])
            left.caption(topic["unit"])
            right.button("Choose topic", key=f"add_{topic['id']}", on_click=choose_topic, args=(student_id, subject, topic["id"]), width="stretch")
            st.write(topic["summary"])
            with st.expander("Read topic notes"):
                preview = build_notes(topic, topic["full_minutes"], 3, detail_level="detailed")
                render_note_body(preview)


def saved_plan(student_id: int, subject: str, show_picker: bool = False):
    rows = db.list_plans(student_id, subject)
    if not rows:
        empty(f"No saved study sessions for {subject}.")
        st.button("Create a session", on_click=go, args=("Study desk",), type="primary")
        return None

    plans = {row["plan_id"]: row for row in rows}
    plan_id = st.session_state.get("active_plan_id")
    if plan_id not in plans:
        plan_id = rows[0]["plan_id"]
    if show_picker and len(rows) > 1:
        key = f"saved_plan_{student_id}_{subject}"
        numbers = {row["plan_id"]: len(rows) - i for i, row in enumerate(rows)}

        def label(id_to_format):
            row = plans[id_to_format]
            saved = datetime.fromisoformat(row["created_at"]).astimezone(IST).strftime("%d %b, %I:%M %p")
            return f"Session {numbers[id_to_format]} · {saved} · {duration(row['budget_minutes'])}"

        def select_plan():
            st.session_state["active_plan_id"] = st.session_state[key]

        st.session_state[key] = plan_id
        plan_id = st.selectbox("Saved session", list(plans), format_func=label, key=key, on_change=select_plan)
    st.session_state["active_plan_id"] = plan_id
    return db.get_plan(student_id, plan_id)


def render_plan(plan: dict, student_id: int):
    plan_id = plan["plan_id"]
    items = plan["items"]
    completed = sum(item["status"] == "completed" for item in items)
    st.caption(f"{duration(plan['budget_minutes'])} session · {duration(plan['allocated_minutes'])} planned for topics · {completed} of {len(items)} completed")
    if any(item["notes"].get("content_version", 1) < 3 for item in items):
        st.info("This plan uses its saved earlier notes. Adjust inputs to create a plan with the current notes.")
    for item in items:
        with st.container(border=True):
            detail, action = st.columns([4, 1.3], vertical_alignment="center")
            detail.subheader(item["name"])
            note = " · Completed" if item["status"] == "completed" else " · Prerequisite" if item["is_prerequisite"] else ""
            detail.caption(f"{duration(item['minutes'])}{note}")
            action.button(
                "Review notes" if item["status"] == "completed" else "Study topic", key=f"study_{plan_id}_{item['topic_id']}",
                on_click=open_notes, args=(plan_id, item["topic_id"]), width="stretch",
            )
    if plan["deferred"]:
        with st.expander("Topics that did not fit"):
            for item in plan["deferred"]:
                st.write(item["name"])
    st.button("Adjust inputs", on_click=revise_plan, args=(plan, student_id))
    with st.expander("Download notes"):
        filename = f"StudyDesk_{plan['subject_code']}_{plan_id[:6]}"
        left, right = st.columns(2)
        left.download_button("HTML study pack", plan_to_html(plan), f"{filename}.html", "text/html")
        right.download_button("Markdown notes", plan_to_markdown(plan), f"{filename}.md", "text/markdown")


def timer_display(seconds: int):
    mins, secs = divmod(seconds, 60)
    st.html(f'<div class="timer" role="timer" aria-label="Time remaining">{mins:02d}:{secs:02d}</div>')
    st.caption("Time’s up" if seconds == 0 else "Time remaining")


def seconds_until(deadline: datetime) -> int:
    return max(0, math.ceil((deadline - datetime.now(timezone.utc)).total_seconds()))


@st.fragment(run_every=1)
def live_timer(deadline: datetime):
    seconds = seconds_until(deadline)
    if seconds == 0:
        st.rerun(scope="app")
    timer_display(seconds)


def change_completion(student_id: int, plan_id: str, topic_id: str, key: str):
    try:
        db.set_topic_completion(student_id, plan_id, topic_id, st.session_state[key])
    except (ValueError, sqlite3.Error) as error:
        st.session_state["completion_error"] = error


def render_notes(plan: dict, student_id: int):
    plan_id = plan["plan_id"]
    items = {item["topic_id"]: item for item in plan["items"]}
    first_unfinished = next((key for key, item in items.items() if item["status"] != "completed"), next(iter(items)))
    selected_key = f"note_topic_{plan_id}"
    if st.session_state.get(selected_key) not in items:
        st.session_state[selected_key] = first_unfinished
    topic_id = st.selectbox("Topic", list(items), format_func=lambda key: items[key]["name"], key=selected_key)
    item = items[topic_id]
    if item["status"] == "planned":
        db.start_session(student_id, plan_id, topic_id)
        plan = db.get_plan(student_id, plan_id)
        items = {row["topic_id"]: row for row in plan["items"]}
        item = items[topic_id]
    completed = item["status"] == "completed"
    unfinished = [key for key, row in items.items() if row["status"] != "completed"]
    notes = item["notes"]
    main, side = st.columns([2.5, 1], gap="medium")
    with side, st.container(border=True, key="session_panel"):
        st.subheader(f"{duration(plan['budget_minutes'])} study session")
        starts = [datetime.fromisoformat(row["started_at"]) for row in items.values() if row.get("started_at")]
        if unfinished and starts:
            deadline = min(starts) + timedelta(minutes=plan["budget_minutes"])
            if seconds_until(deadline):
                live_timer(deadline)
            else:
                timer_display(0)
        st.caption(f"{duration(item['minutes'])} for this topic · {notes['note_level']}")
        key = f"complete_topic_{plan_id}_{topic_id}"
        st.session_state[key] = completed
        st.checkbox("Mark topic complete", key=key, on_change=change_completion, args=(student_id, plan_id, topic_id, key))
        if error := st.session_state.pop("completion_error", None):
            safe_error(error)
        if completed:
            if unfinished:
                st.button("Next topic", type="primary", on_click=open_notes, args=(plan_id, unfinished[0]), width="stretch")
            else:
                st.button("View progress", on_click=go, args=("My progress",), width="stretch")
    with main, st.container(border=True, key="note_reader"):
        st.subheader(item["name"])
        st.caption(notes["source"])
        for warning in plan.get("pdf_warnings", []):
            st.info(warning)
        render_note_body(notes)
        if notes.get("notice") and plan.get("pdf_name"):
            st.caption(notes["notice"])


def render_progress(student_id: int):
    topics = {}
    for row in db.activity(student_id):
        topics.setdefault(row["topic_id"], row)
    if not topics:
        empty("No completed topics yet. Tick a topic after studying it to see it here.")
        return
    st.caption(f"{len(topics)} completed {'topic' if len(topics) == 1 else 'topics'}")
    for row in topics.values():
        name, subject = html.escape(row["name"]), html.escape(row["subject_code"])
        st.html(f'<div class="completed-topic">{icon("check_circle")}<strong>{name}</strong><span class="completed-subject">{subject}</span></div>')


def main():
    st.html(ROOT / "ui" / "dashboard.css")
    signature = tuple((path.name, path.stat().st_mtime_ns) for path in sorted((ROOT / "data").glob("*.json")))
    try:
        bootstrap(str(db.database_path()), signature)
        subjects = db.subjects()
        for key in ("active_subject", "study_budget", "study_hours", "time_unit", "page"):
            if key in st.session_state:
                st.session_state[key] = st.session_state[key]
        if st.session_state.get("page") not in PAGES:
            st.session_state["page"] = "Study desk"
        student_id, name = sidebar()
        page = st.session_state["page"]
        if page == "Study desk":
            render_desk(subjects, student_id, name)
        else:
            st.title(PAGES[page][1])
            if page == "My progress":
                render_progress(student_id)
                return
            picker, _ = st.columns([1, 2])
            with picker:
                subject = subject_picker(subjects)
            if page == "Topic library":
                render_library(subject, student_id)
            elif plan := saved_plan(student_id, subject, show_picker=page == "My plan"):
                if page == "My plan":
                    render_plan(plan, student_id)
                else:
                    render_notes(plan, student_id)
    except (ValueError, sqlite3.Error) as error:
        safe_error(error)


if __name__ == "__main__":
    main()

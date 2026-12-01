"""Run with: python -m streamlit run app.py"""

from __future__ import annotations

import html
import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import streamlit as st

from smartstudy import __version__, db
from smartstudy.catalog import load_catalog, search_topics
from smartstudy.exports import plan_to_html, plan_to_markdown, time_range
from smartstudy.notes import build_notes, extract_pdf
from smartstudy.planner import build_plan

ROOT = Path(__file__).resolve().parent
PAGES = ["Study desk", "Topic library", "My plan", "My progress", "Project guide"]
COLORS = {"DBMS": "#B6A3FF", "OS": "#64DDC5", "CN": "#87BDFF", "ML": "#F6BD8C"}
CONFIDENCE = {1: "Starting out", 2: "Need help", 3: "Somewhat familiar", 4: "Fairly confident", 5: "Ready to revise"}
NOTE_DEPTH = {"auto": "Match my time", "quick": "Quick revision", "detailed": "More detailed"}
IST = ZoneInfo("Asia/Kolkata")

st.set_page_config(page_title="SmartStudy AI", page_icon="📘", layout="wide", initial_sidebar_state="expanded")


def styles():
    st.html("""<style>
    :root{color-scheme:dark;--ink:#eef4ff;--muted:#adbed6;--accent:#64ddc5;--violet:#b6a3ff;--border:#2a3e59;--surface:#101d30}
    .stApp{background:radial-gradient(ellipse at 85% 0%,#15233e 0,transparent 43%),#09111e;color:var(--ink)}
    .block-container{max-width:1260px;padding-top:2.2rem;padding-bottom:3rem}
    [data-testid='stHeader']{background:#09111ee8}
    [data-testid='stSidebar']{background:#0d1829;border-right:1px solid var(--border)}
    [data-testid='stSidebar'] .block-container{padding-top:1.7rem}
    h1,h2,h3{letter-spacing:-.035em;color:var(--ink)}
    h1{font-weight:750!important} h3{font-size:1.18rem!important}
    [data-testid='stCaptionContainer']{color:var(--muted)}
    [data-testid='stVerticalBlockBorderWrapper']{border-color:var(--border)!important;border-radius:18px!important}
    [data-testid='stMetric']{background:linear-gradient(145deg,#15243a,#101c2e);padding:18px 20px;border:1px solid var(--border);border-radius:16px}
    [data-testid='stMetricValue']{font-size:1.75rem;font-weight:750;color:var(--ink)}
    [data-testid='stMetricLabel']{color:var(--muted)}
    .stButton>button,.stDownloadButton>button{border-radius:10px;min-height:44px;font-weight:650;border-color:#344b68}
    .stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--accent);color:var(--accent)}
    .stButton>button[kind='primary']{background:var(--accent);color:#09201f;border-color:var(--accent);box-shadow:0 4px 20px #64ddc51a}
    .stButton>button[kind='primary']:hover{background:#8cebd8;color:#09201f}
    .stButton>button:focus-visible,.stDownloadButton>button:focus-visible{outline:2px solid #a9f2e4;outline-offset:3px}
    .brand{display:flex;gap:10px;align-items:center;margin:0 0 26px}
    .brand-symbol{height:42px;width:42px;background:linear-gradient(135deg,#64ddc5,#8aa9f8);border-radius:13px;color:#09201f;display:flex;align-items:center;justify-content:center;font-weight:850;font-size:25px;box-shadow:0 5px 24px #64ddc523}
    .brand-name{font-weight:800;font-size:21px;letter-spacing:-.7px;color:var(--ink)}
    .brand-sub{font-size:9px;font-weight:650;letter-spacing:1.5px;color:var(--muted);margin-top:3px}
    .hero{display:flex;justify-content:space-between;gap:28px;align-items:center;padding:30px 34px;margin:0 0 20px;border:1px solid #314560;border-radius:24px;background:radial-gradient(ellipse at 100% 0%,#38306188,transparent 58%),linear-gradient(120deg,#142b39,#152039);box-shadow:0 18px 50px #03081330}
    .eyebrow{font-size:11px;font-weight:750;letter-spacing:1.7px;color:var(--accent);margin-bottom:10px}
    .hero h1{font-size:44px;line-height:1.12;margin:0 0 15px;letter-spacing:-1.8px}
    .hero h1 span{color:#8cebd8}.hero p{font-size:15px;color:#c0cee3;max-width:530px;line-height:1.75;margin:0}
    .hero-meta{display:flex;flex-wrap:wrap;gap:8px;margin-top:20px}
    .hero-meta span{font-size:11px;font-weight:600;color:#cee0f4;border:1px solid #415372;border-radius:50px;padding:5px 10px;background:#0b14265c}
    .hero-art{width:195px;height:156px;position:relative;flex-shrink:0;background:radial-gradient(ellipse,#7265bf4d 0,transparent 70%)}
    .book{position:absolute;height:44px;width:132px;border-radius:6px 12px 12px 6px;box-shadow:0 12px 22px #02081080;border-left:8px solid #ffffff33}
    .book.one{background:#7b8ee8;left:30px;top:91px;transform:rotate(-9deg)}
    .book.two{background:#60bfae;left:44px;top:53px;transform:rotate(5deg)}
    .book.three{background:#a28ae6;left:28px;top:15px;transform:rotate(-6deg)}
    .book:after{content:'';position:absolute;right:9px;top:14px;width:70px;height:14px;background:#e5edffed;border-radius:4px}
    .subject-code{font-size:24px;font-weight:750;letter-spacing:-.6px;margin-bottom:4px}
    .subject-name{font-size:13px;min-height:36px;color:var(--muted);line-height:1.5}
    .quiet{color:var(--muted);font-size:12px;line-height:1.7}
    .tag{display:inline-block;border:1px solid #514877;border-radius:7px;background:#302a49;color:#d4c7ff;font-size:11px;font-weight:650;padding:4px 8px;margin:3px 6px 3px 0}
    .tag.teal{background:#123b3a;border-color:#2a6760;color:#94e7d5}.tag.gray{background:#1c2c43;border-color:#354b65;color:#c1d0e5}
    .step{display:inline-flex;align-items:center;justify-content:center;background:#293451;border:1px solid #445779;color:#d1c3ff;width:35px;height:35px;border-radius:11px;font-weight:750;margin-bottom:8px}
    .time-label{color:var(--accent);font-size:12px;font-weight:650;letter-spacing:.3px}
    .topic-heading{color:var(--ink);font-size:20px;font-weight:700;letter-spacing:-.5px;line-height:1.4;margin:5px 0 10px;overflow-wrap:anywhere}
    .source-note{font-size:12px;color:var(--muted);margin-top:5px}
    .point{font-size:16px;line-height:1.8;margin:0 0 17px;padding-left:16px;border-left:3px solid #6c64a0;color:#dce7f8;overflow-wrap:anywhere}
    .note-summary{padding:19px 21px;background:#172c3c;border:1px solid #2c5261;border-radius:13px;font-size:17px;line-height:1.8;color:#e5f5ff;margin:8px 0 22px;overflow-wrap:anywhere}
    .answer-card{padding:14px 17px;background:#113532;border:1px solid #286157;border-radius:10px;line-height:1.75;color:#bdf5e7;margin:10px 0 18px;overflow-wrap:anywhere}
    .notes-panel [data-testid='stMarkdownContainer'] p,.notes-panel [data-testid='stMarkdownContainer'] li{line-height:1.8}
    .empty{padding:32px;background:var(--surface);border:1px dashed #3e5573;border-radius:18px;text-align:center;color:var(--muted);margin:18px 0}
    .empty strong{display:block;font-size:20px;color:var(--ink);margin-bottom:10px}
    .budget-card{padding:22px;background:linear-gradient(135deg,#123c3c,#202d49);border:1px solid #2e5b60;border-radius:15px;margin-top:12px}
    .budget-number{font-size:44px;font-weight:750;letter-spacing:-2px;color:#8cebd8;line-height:1}
    .budget-unit{font-size:13px;color:#bfdedc;margin-top:10px}
    .st-key-focus_inputs,.st-key-time_inputs,.st-key-note_reader,.st-key-session_panel{background:#101d30;border-radius:18px;border-color:var(--border)!important}
    .st-key-subject_DBMS,.st-key-subject_OS,.st-key-subject_CN,.st-key-subject_ML{background:linear-gradient(145deg,#17243b,#101d30);border-radius:16px}
    .st-key-note_reader [data-testid='stMarkdownContainer'] p,.st-key-note_reader [data-testid='stMarkdownContainer'] li{line-height:1.8}
    @media(max-width:800px){.block-container{padding:1.1rem}.hero{padding:25px 22px;gap:12px}.hero h1{font-size:34px}.hero-art{display:none}.subject-name{min-height:0}.hero-meta{gap:6px}.note-summary{padding:16px;font-size:16px}}
    @media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;animation:none!important}}
    </style>""")


@st.cache_resource
def bootstrap(path: str, signature: tuple):
    catalogs = load_catalog()
    db.initialize(catalogs, path)
    return True


@st.cache_data(show_spinner=False, max_entries=8)
def parse_pdf(data: bytes, filename: str):
    return extract_pdf(data, filename)


def local_time(value: str | None) -> str:
    if not value:
        return "—"
    return datetime.fromisoformat(value).astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")


def go(page: str, plan_id: str | None = None):
    st.session_state["page"] = page
    if plan_id:
        st.session_state["active_plan_id"] = plan_id


def switch_subject(code: str):
    st.session_state["active_subject"] = code
    st.session_state.pop("active_plan_id", None)
    st.session_state["page"] = "Study desk"


def open_notes(plan_id: str, topic_id: str):
    st.session_state[f"plan_view_{plan_id}"] = "Short notes"
    st.session_state[f"note_topic_{plan_id}"] = topic_id


def selection_key(student_id: int, subject: str):
    return f"topics_{student_id}_{subject}"


def revise_plan(plan: dict, student_id: int):
    """Prefill inputs for a new version; never change the saved original."""
    subject = plan["subject_code"]
    st.session_state["active_subject"] = subject
    st.session_state[selection_key(student_id, subject)] = list(plan.get("selected_ids", []))
    st.session_state[f"known_{student_id}_{subject}"] = plan.get("known_prerequisites", False)
    st.session_state["study_budget"] = plan["budget_minutes"]
    st.session_state[f"notes_depth_{student_id}_{subject}"] = plan.get("note_depth", "auto")
    for topic_id, rating in plan.get("confidence_inputs", {}).items():
        st.session_state[f"confidence_{student_id}_{topic_id}"] = rating
    if plan.get("pdf_name"):
        st.session_state["pdf_reminder"] = "To use your PDF in the new plan, upload it again. The original plan still retains its notes and page citations."
    go("Study desk")


def choose_topic(student_id: int, subject: str, topic_id: str):
    key = selection_key(student_id, subject)
    chosen = list(st.session_state.get(key, []))
    if topic_id not in chosen and len(chosen) < 12:
        chosen.append(topic_id)
    st.session_state[key] = chosen
    go("Study desk")


def safe_error(error: Exception):
    if isinstance(error, ValueError):
        st.error(str(error))
    else:
        logging.exception("SmartStudy operation failed")
        st.error("The operation could not be saved. Check that the local database folder is writable, then try again.")


def empty(title: str, description: str):
    st.html(f"<div class='empty'><strong>{html.escape(title)}</strong>{html.escape(description)}</div>")


def render_note_body(notes: dict, *, answer_toggle_key: str | None = None):
    """Render the same source-labelled content in the reader and topic library.

    A toggle avoids nested expanders inside library cards. Old plan snapshots
    without the richer fields remain readable without changing their content.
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
        show_answers = st.checkbox("Show practice answers", key=answer_toggle_key) if answer_toggle_key else False
        for number, question in enumerate(questions, 1):
            st.markdown(f"**{number}. {question['question']}**")
            if answer_toggle_key:
                if show_answers:
                    st.write(question["answer"])
            else:
                with st.expander(f"Reveal answer {number}"):
                    st.write(question["answer"])
    if notes.get("recap"):
        st.markdown("### Your last-minute recap")
        for point in notes["recap"]:
            st.markdown(f"- {point}")
    elif notes.get("remember"):
        st.info(notes["remember"])
    if notes.get("notice"):
        st.caption(notes["notice"])


def sidebar(subjects: list[dict]):
    if "pending_page" in st.session_state:
        st.session_state["page"] = st.session_state.pop("pending_page")
    if "pending_profile" in st.session_state:
        st.session_state["student_id"] = st.session_state.pop("pending_profile")
    with st.sidebar:
        st.html("<div class='brand'><div class='brand-symbol'>S</div><div><div class='brand-name'>SmartStudy <span style='color:#64ddc5'>AI</span></div><div class='brand-sub'>YOUR TIME. YOUR LEARNING.</div></div></div>")
        st.radio("Workspace", PAGES, key="page", label_visibility="collapsed")
        st.divider()
        subject_map = {s["subject_code"]: s for s in subjects}
        subject = st.selectbox("Active subject", list(subject_map), key="active_subject", format_func=lambda code: f"{code} · {subject_map[code]['name']}")
        profiles = db.students()
        profile_map = {profile["student_id"]: profile["display_name"] for profile in profiles}
        student_id = st.selectbox("Study profile", list(profile_map), format_func=profile_map.get, key="student_id")
        with st.expander("Add a profile"):
            with st.form("new_profile", clear_on_submit=True):
                display_name = st.text_input("Display name", max_chars=50)
                if st.form_submit_button("Create profile"):
                    try:
                        new_id = db.add_student(display_name)
                        st.session_state["pending_profile"] = new_id
                        st.session_state.pop("active_plan_id", None)
                        st.rerun()
                    except (ValueError, sqlite3.Error) as error:
                        safe_error(error)
        st.caption("Local demo profiles · no sign-in system")
        st.divider()
        st.html("<span class='tag teal'>Ready to learn</span><p class='quiet' style='margin-top:12px'>Learn smarter. Focus better.<br>One useful session at a time.</p>")
        st.caption(f"SmartStudy AI {__version__}")
    return subject, student_id, profile_map[student_id]


def render_desk(subjects: list[dict], subject: str, student_id: int, profile_name: str):
    st.html("<div class='hero'><div><div class='eyebrow'>YOUR PERSONAL STUDY SPACE</div><h1>A little focus.<br><span>A lot more clarity.</span></h1><p>Understand the concept. Work through an example. Make a little progress, in the time you have.</p><div class='hero-meta'><span>4 core subjects</span><span>Notes + practice</span><span>Your PDF is optional</span></div></div><div class='hero-art' aria-hidden='true'><div class='book one'></div><div class='book two'></div><div class='book three'></div></div></div>")
    for column, record in zip(st.columns(len(subjects), gap="small"), subjects):
        code = record["subject_code"]
        with column, st.container(border=True, key=f"subject_{code}"):
            st.html(f"<div class='subject-code' style='color:{COLORS.get(code,'#b6a3ff')}'>{html.escape(code)}</div><div class='subject-name'>{html.escape(record['name'])}</div>")
            st.caption(f"{record['topic_count']} topics with notes")
            st.button("Selected" if code == subject else "Choose subject", key=f"choose_{code}", on_click=switch_subject, args=(code,), disabled=code == subject, width="stretch")
    st.write("")
    topics = db.topics(subject)
    by_id = {t["id"]: t for t in topics}
    if st.session_state.get("pdf_reminder"):
        st.info(st.session_state.pop("pdf_reminder"))
    left, right = st.columns([1.7, 1], gap="large")
    with left, st.container(border=True, key="focus_inputs"):
        st.subheader("01  Pick your focus")
        st.caption(f"Search {len(topics)} {subject} topics by name or abbreviation. Choose up to 12.")

        def label(topic_id):
            topic = by_id[topic_id]
            aliases = [a for a in topic["aliases"] if a.casefold() not in topic["name"].casefold()]
            suffix = f" · {', '.join(aliases[:2])}" if aliases else ""
            return topic["name"] + suffix

        selected = st.multiselect("Search and select topics", list(by_id), key=selection_key(student_id, subject), format_func=label, placeholder="Type a topic, abbreviation or concept…", max_selections=12)
        confidence = {}
        if selected:
            st.markdown("**How confident do you feel?**")
            st.caption("1 = starting out · 3 = somewhat familiar · 5 = ready to revise")
            for topic_id in selected:
                confidence_key = f"confidence_{student_id}_{topic_id}"
                if confidence_key not in st.session_state:
                    st.session_state[confidence_key] = 3
                confidence[topic_id] = st.slider(by_id[topic_id]["name"], 1, 5, key=confidence_key)
        else:
            st.caption("Your topics and confidence sliders will appear here.")
        known = st.checkbox("I already know the prerequisite basics", key=f"known_{student_id}_{subject}", help="Leave unchecked to include prerequisite refreshers. This is your self-assessment, not a test result.")
    with right, st.container(border=True, key="time_inputs"):
        st.subheader("02  Make some time")
        if "study_budget" not in st.session_state:
            st.session_state["study_budget"] = 45
        budget = st.number_input("Available study time (minutes)", min_value=1, max_value=480, step=5, key="study_budget")
        st.html(f"<div class='budget-card'><div class='budget-number'>{budget}<span style='font-size:18px;letter-spacing:0'> min</span></div><div class='budget-unit'>A plan shaped around your time</div></div>")
        st.write("")
        st.caption("Shorter sessions focus on key ideas. More time adds examples, practice and recall.")
        depth_key = f"notes_depth_{student_id}_{subject}"
        if depth_key not in st.session_state:
            st.session_state[depth_key] = "auto"
        note_depth = st.selectbox("How detailed should your notes be?", list(NOTE_DEPTH), format_func=NOTE_DEPTH.get, key=depth_key)
        if note_depth == "detailed":
            st.caption("Includes the full available explanation and practice. Reading it all may need more time than a short study block.")
        elif note_depth == "quick":
            st.caption("A compact revision pack with the essential explanation and an example.")
        else:
            st.caption("Balances explanations, examples and practice with each topic's allocated minutes.")
        st.caption("Confidence is a self-rating, not measured mastery.")
    with st.expander("03  Add your subject PDF  ·  optional", expanded=False):
        st.write("Have your own class notes? Add them here. Without a PDF, the built-in topic notes work on their own.")
        upload = st.file_uploader("Upload text-based PDF notes", type=["pdf"], key=f"pdf_{student_id}_{subject}", max_upload_size=20)
        st.caption("Up to 20 MB and the first 180 pages. Image-only scans need OCR first; built-in notes remain available. Files are processed locally.")
    if st.button("Build my study plan", type="primary", width="stretch", key="generate_plan", disabled=not selected):
        try:
            with st.spinner("Finding a useful order and preparing your notes…"):
                document = parse_pdf(upload.getvalue(), upload.name) if upload is not None else None
                plan = build_plan(topics, selected, confidence, int(budget), known_prerequisites=known)
                if not plan["items"]:
                    st.warning("There is not enough time for a feasible study block. Increase the budget or choose fewer topics.")
                    for item in plan["deferred"]:
                        st.caption(f"{item['name']}: {item['reason']}")
                    return
                for item in plan["items"]:
                    item["notes"] = build_notes(by_id[item["topic_id"]], item["minutes"], item["confidence"], document, detail_level=note_depth)
                plan["selected_ids"] = selected
                plan["confidence_inputs"] = confidence
                plan["known_prerequisites"] = known
                plan["note_depth"] = note_depth
                plan["pdf_name"] = upload.name if upload is not None else None
                plan["pdf_warnings"] = document.get("warnings", []) if document else []
                plan["references"] = next(s["sources"] for s in subjects if s["subject_code"] == subject)
                plan_id = db.save_plan(student_id, plan)
                st.session_state["active_plan_id"] = plan_id
                st.session_state["pending_page"] = "My plan"
                st.rerun()
        except (ValueError, sqlite3.Error) as error:
            safe_error(error)
    st.caption("Your plan is saved locally. Generating a plan does not count as completed study.")
    recent = db.list_plans(student_id, subject)
    if recent:
        st.write("")
        st.subheader("Pick up where you left off")
        for plan in recent[:2]:
            with st.container(border=True):
                text, action = st.columns([3, 1])
                with text:
                    st.markdown(f"**{subject} · {plan['budget_minutes']}-minute plan**")
                    st.caption(f"{plan['completed']}/{plan['blocks']} blocks completed · {local_time(plan['created_at'])}")
                action.button("Open plan", key=f"recent_{plan['plan_id']}", on_click=go, args=("My plan", plan["plan_id"]), width="stretch")


def render_library(subject: str, student_id: int):
    st.html("<div class='eyebrow'>BROWSE. FIND. LEARN.</div>")
    st.title("Your topic library")
    st.write("Explore explanations, worked examples and practice questions before adding a topic to your plan. Search by name, unit or abbreviation.")
    topics = db.topics(subject)
    col1, col2 = st.columns([2, 1])
    query = col1.text_input("Search topics", placeholder="Try an abbreviation or concept…", key=f"library_search_{subject}")
    unit = col2.selectbox("Unit", ["All units", *dict.fromkeys(t["unit"] for t in topics)], key=f"library_unit_{subject}")
    filtered = search_topics(topics, query, unit)
    st.caption(f"{len(filtered)} of {len(topics)} {subject} topics")
    if not filtered:
        empty("No matching topics", "Try another name or abbreviation, or choose All units.")
        return
    pages = max(1, (len(filtered) + 7) // 8)
    page = st.number_input("Results page", 1, pages, 1, key=f"catalog_page_{subject}_{query}_{unit}") if pages > 1 else 1
    for topic in filtered[(int(page)-1)*8:int(page)*8]:
        with st.container(border=True):
            left, right = st.columns([4, 1])
            left.markdown(f"### {topic['name']}")
            left.caption(f"{topic['unit']} · difficulty {topic['difficulty']}/5 · suggested full revision {topic['full_minutes']} min")
            right.button("Add to plan", key=f"add_{topic['id']}", on_click=choose_topic, args=(student_id, subject, topic["id"]), width="stretch")
            st.write(topic["summary"])
            with st.expander("Read detailed topic notes"):
                preview = build_notes(topic, topic["full_minutes"], 3, detail_level="detailed")
                st.caption(f"{preview['word_count']} words · built-in topic reference")
                render_note_body(preview, answer_toggle_key=f"lib_answer_{topic['id']}")
    st.caption("Broad undergraduate coverage. University syllabi vary; the editable catalogues can be extended in data/.")


def render_plan(subject: str, student_id: int):
    active_id = st.session_state.get("active_plan_id")
    plan = db.get_plan(student_id, active_id) if active_id else None
    if plan is None or plan["subject_code"] != subject:
        saved = db.list_plans(student_id, subject)
        if saved:
            plan = db.get_plan(student_id, saved[0]["plan_id"])
            st.session_state["active_plan_id"] = saved[0]["plan_id"]
    if plan is None or plan["subject_code"] != subject:
        st.title("Your study plan")
        empty("A clearer next step starts here", "Choose your topics, confidence and time to create your first plan.")
        st.button("Create a plan", type="primary", on_click=go, args=("Study desk",))
        return
    plan_id = plan["plan_id"]
    st.html(f"<div class='eyebrow'>{html.escape(subject)} · YOUR PERSONAL STUDY PLAN</div>")
    st.title(f"Make these {plan['budget_minutes']} minutes count.")
    st.caption(f"Saved {local_time(plan['created_at'])} · Notes and inputs are preserved with this plan.")
    stats = st.columns(4)
    for column, label, value in zip(stats, ["Time budget", "Planned study", "Unallocated time", "Study blocks"], [f"{plan['budget_minutes']} min", f"{plan['allocated_minutes']} min", f"{plan['remaining_minutes']} min", str(len(plan["items"]))]):
        column.metric(label, value)
    completed = sum(item["status"] == "completed" for item in plan["items"])
    st.progress(completed / max(1, len(plan["items"])), text=f"{completed} of {len(plan['items'])} study blocks completed")
    if any(item["notes"].get("content_version", 1) < 3 for item in plan["items"]):
        st.info("This saved plan keeps its earlier notes. Choose Adjust inputs, then build a new plan to use the expanded explanations and practice.")
    st.write("")
    view_key = f"plan_view_{plan_id}"
    if view_key not in st.session_state:
        st.session_state[view_key] = "Schedule"
    view = st.segmented_control("Plan view", ["Schedule", "Short notes", "Plan details"], key=view_key, label_visibility="collapsed")
    for warning in plan.get("pdf_warnings", []):
        st.info(warning)
    if view == "Schedule":
        st.caption("Times are elapsed from your session start. Follow the order so prerequisite refreshers come first.")
        offset = 0
        for item in plan["items"]:
            with st.container(border=True):
                index, detail, action = st.columns([0.35, 3.4, 1.2], gap="medium")
                index.html(f"<div class='step'>{item['sequence']}</div>")
                with detail:
                    st.html(f"<div class='time-label'>{time_range(offset,item['minutes'])} · {item['minutes']} MINUTES</div><div class='topic-heading'>{html.escape(item['name'])}</div><span class='tag'>{html.escape(item['depth'])}</span>" + ("<span class='tag gray'>Prerequisite refresher</span>" if item["is_prerequisite"] else ""))
                    st.write(item["reason"])
                    parts = item["parts"]
                    st.caption(f"Learn {parts['learn']} min · Practice {parts['practice']} min · Recall {parts['recall']} min")
                with action:
                    st.caption({"planned": "Ready to start", "in_progress": "In progress", "completed": "Completed"}[item["status"]])
                    st.button("Review notes" if item["status"] == "completed" else "Study this topic", key=f"study_{plan_id}_{item['topic_id']}", on_click=open_notes, args=(plan_id, item["topic_id"]), width="stretch")
                    if item["status"] == "completed":
                        st.caption(f"{item['actual_minutes']} actual min recorded")
            offset += item["minutes"]
        if plan["deferred"]:
            with st.expander(f"Deferred topics ({len(plan['deferred'])})", expanded=True):
                for item in plan["deferred"]:
                    st.markdown(f"**{item['name']}**")
                    st.write(item["reason"])
        if len(plan["items"]) > 1:
            chart_data = pd.DataFrame([{"Topic": item["name"], "Minutes": item["minutes"], "Kind": "Prerequisite" if item["is_prerequisite"] else "Selected topic"} for item in plan["items"]])
            fig = px.bar(chart_data, x="Minutes", y="Topic", color="Kind", orientation="h", color_discrete_map={"Prerequisite": "#91A4CB", "Selected topic": "#64DDC5"})
            fig.update_layout(height=max(230, 45*len(plan["items"])), margin=dict(l=0,r=0,t=10,b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#C5D5ED"), legend=dict(orientation="h", y=1.15), yaxis=dict(autorange="reversed",title=None), xaxis=dict(gridcolor="#263C56",zerolinecolor="#3A516D"))
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    elif view == "Short notes":
        render_notes(plan, student_id)
    else:
        st.subheader("What shaped this plan")
        for value in plan.get("assumptions", []):
            st.write(f"• {value}")
        st.write("Confidence is self-reported. Completing a session records effort, not mastery. A short block is a revision overview, not a promise to cover the whole topic.")
        st.caption(f"Note depth: {NOTE_DEPTH.get(plan.get('note_depth', 'auto'), 'Match my time')}. Reading-time estimates use 180 words per minute; examples and practice take additional time.")
        rows = [{"Topic": item["name"], "Confidence": f"{item['confidence']}/5" if item["confidence"] is not None else "Not provided", "Source": item["notes"]["source"], "Full revision estimate": f"{item['estimated_full_minutes']} min"} for item in plan["items"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if plan.get("pdf_name"):
            st.caption(f"Optional PDF supplied: {plan['pdf_name']}. A supplied PDF is used only where relevant text is found.")
        st.subheader("Topic references")
        for reference in plan.get("references", []):
            st.link_button(reference["label"], reference["url"])
    st.divider()
    left, middle, right = st.columns(3)
    filename = f"SmartStudy_{subject}_{plan_id[:6]}"
    left.download_button("Download study pack", data=plan_to_html(plan), file_name=filename+".html", mime="text/html", width="stretch")
    middle.download_button("Download text notes", data=plan_to_markdown(plan), file_name=filename+".md", mime="text/markdown", width="stretch")
    right.button("Adjust inputs", on_click=revise_plan, args=(plan, student_id), width="stretch")
    st.caption("The HTML study pack opens offline. Use Print → Save as PDF in your browser.")


def render_notes(plan: dict, student_id: int):
    items = {item["topic_id"]: item for item in plan["items"]}
    topic_id = st.selectbox("Choose a study block", list(items), format_func=lambda key: f"{items[key]['sequence']}. {items[key]['name']} · {items[key]['minutes']} min", key=f"note_topic_{plan['plan_id']}")
    item = items[topic_id]
    notes = item["notes"]
    main, side = st.columns([2.4, 1], gap="large")
    with main, st.container(border=True, key="note_reader"):
        st.html(f"<div class='eyebrow'>{html.escape(notes['note_level'])}</div>")
        st.subheader(item["name"])
        reading = f" · about {notes['estimated_reading_minutes']} min to read" if notes.get("estimated_reading_minutes") else ""
        st.caption(f"{notes['word_count']} words · {notes['source']}{reading}")
        if notes.get("estimated_reading_minutes"):
            st.caption("Reading estimate assumes 180 words/minute. Allow extra time to work examples and practise.")
        if notes["source"] == "PDF + built-in support":
            st.caption("PDF excerpts carry page citations. Explanations, examples and practice come from the built-in catalogue.")
        render_note_body(notes)
    with side, st.container(border=True, key="session_panel"):
        st.subheader("Your study session")
        st.html(f"<div class='budget-card'><div class='budget-number'>{item['minutes']}<span style='font-size:18px;letter-spacing:0'> min</span></div><div class='budget-unit'>{html.escape(item['depth'])}</div></div>")
        st.write("")
        parts = item["parts"]
        st.caption(f"Learn {parts['learn']} · Practice {parts['practice']} · Recall {parts['recall']} min")
        for index, label in enumerate(["Read the key ideas and explanation", "Try the worked example or practice", "Recall the main points without notes"]):
            st.checkbox(label, key=f"check_{plan['plan_id']}_{topic_id}_{index}", disabled=item["status"] == "completed")
        if item["status"] == "completed":
            st.success(f"Completed · {item['actual_minutes']} minutes recorded")
            if item.get("confidence_after") is not None:
                st.caption(f"Your confidence after studying: {item['confidence_after']}/5")
            remaining = [block for block in plan["items"] if block["status"] != "completed"]
            if remaining:
                next_item = remaining[0]
                st.caption(f"Up next: {next_item['name']}")
                st.button("Next unfinished topic", key=f"next_{plan['plan_id']}_{topic_id}", on_click=open_notes, args=(plan["plan_id"], next_item["topic_id"]), width="stretch")
            else:
                st.success("Every block in this plan is complete.")
                st.button("See my progress", key=f"progress_{plan['plan_id']}", on_click=go, args=("My progress",), width="stretch")
            st.caption("Create a new plan when you want to record another session.")
        else:
            if item["status"] == "planned" and st.button("Start session", width="stretch", key=f"start_{topic_id}"):
                try:
                    db.start_session(student_id, plan["plan_id"], topic_id)
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    safe_error(error)
            if item["status"] == "in_progress":
                st.caption(f"Started {local_time(item['started_at'])}")
            with st.form(f"complete_{plan['plan_id']}_{topic_id}"):
                minutes = st.number_input("Actual minutes studied", 1, 1440, item["minutes"], key=f"actual_{plan['plan_id']}_{topic_id}")
                after = st.selectbox("Confidence now (optional)", [None, 1, 2, 3, 4, 5], format_func=lambda value: "Not recorded" if value is None else f"{value}/5 · {CONFIDENCE[value]}")
                if st.form_submit_button("Complete session", type="primary", width="stretch"):
                    try:
                        db.complete_session(student_id, plan["plan_id"], topic_id, int(minutes), after)
                        st.rerun()
                    except (ValueError, sqlite3.Error) as error:
                        safe_error(error)
            st.caption("Enter the time you actually studied. This records effort, not a test score.")


def render_progress(subject: str, student_id: int):
    st.html("<div class='eyebrow'>YOUR LEARNING RECORD</div>")
    st.title("Small sessions. Real progress.")
    st.caption(f"Showing saved activity for {subject} and the selected profile.")
    plans = db.list_plans(student_id, subject)
    sessions = db.activity(student_id, subject)
    columns = st.columns(3)
    columns[0].metric("Study plans saved", len(plans))
    columns[1].metric("Sessions completed", len(sessions))
    columns[2].metric("Actual minutes studied", sum(row["actual_minutes"] for row in sessions))
    activity_tab, plans_tab = st.tabs(["Study activity", "Saved plans"])
    with activity_tab:
        if not sessions:
            empty("Your first session starts the story", "Completed study sessions will appear here. Creating a plan alone does not add progress.")
        else:
            data = pd.DataFrame([{"Day": datetime.fromisoformat(row["completed_at"]).astimezone(IST).strftime("%Y-%m-%d"), "Minutes": row["actual_minutes"]} for row in sessions]).groupby("Day", as_index=False)["Minutes"].sum()
            fig = px.bar(data, x="Day", y="Minutes", color_discrete_sequence=["#64DDC5"])
            fig.update_layout(height=260, margin=dict(l=0,r=0,t=10,b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#C5D5ED"), xaxis=dict(gridcolor="#263C56"), yaxis=dict(gridcolor="#263C56",zerolinecolor="#3A516D"))
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            for session in sessions:
                with st.container(border=True):
                    st.markdown(f"**{session['name']}** · {session['actual_minutes']} minutes")
                    st.caption(local_time(session["completed_at"]))
                    if session["confidence_after"] is not None:
                        before = session["confidence_before"]
                        st.caption(f"Self-rated confidence: {before if before is not None else 'not provided'} → {session['confidence_after']}/5. This is not an objective test result.")
        st.caption("Time totals use the minutes you entered when completing each session.")
    with plans_tab:
        if not plans:
            empty("No saved plans yet", "Create your first plan on the Study desk.")
        for plan in plans:
            with st.container(border=True):
                detail, action = st.columns([3, 1])
                detail.markdown(f"**{subject} · {plan['budget_minutes']}-minute plan**")
                detail.caption(f"{local_time(plan['created_at'])} · {plan['completed']}/{plan['blocks']} sessions completed")
                detail.progress(plan["completed"] / max(1, plan["blocks"]))
                action.button("Open saved plan", key=f"history_{plan['plan_id']}", on_click=go, args=("My plan", plan["plan_id"]), width="stretch")


def render_guide(subjects: list[dict]):
    st.html("<div class='eyebrow'>BUILT TO UNDERSTAND</div>")
    st.title("How SmartStudy works")
    st.write("A focused mini project: searchable subject notes, transparent planning, and local NLP for optional PDF material.")
    overview, viva, references = st.tabs(["The method", "Presentation & viva", "References"])
    with overview:
        st.subheader("Five inputs. One useful study pack.")
        st.write("Subject, topics, confidence, available minutes, and an optional PDF. The app returns an ordered schedule and notes with explanations, worked examples, common mistakes, practice answers and a recap. Quiz marks are not required for this version.")
        st.write("Choose Match my time for a balanced reading pack, Quick revision for a shorter refresher, or More detailed to include the full available topic explanation. Extra detail does not increase the schedule budget; the app flags when reading may need longer.")
        st.dataframe(pd.DataFrame([
            {"Part": "Interface", "Technology": "Streamlit", "Purpose": "Search topics, enter inputs, read notes and record sessions"},
            {"Part": "Text features", "Technology": "scikit-learn TF-IDF", "Purpose": "Learn a vocabulary and word importance from available PDF sentences"},
            {"Part": "Retrieval", "Technology": "Cosine similarity", "Purpose": "Rank sentences by relevance to the selected topic"},
            {"Part": "Planning", "Technology": "Python rules and dependency graph", "Purpose": "Order prerequisites, prioritize need and enforce the time budget"},
            {"Part": "Persistence", "Technology": "SQLite", "Purpose": "Save catalogue, local profiles, plan snapshots and actual study activity"},
        ]), hide_index=True, width="stretch")
        st.subheader("Where the ML/NLP part is")
        st.write("TF-IDF converts the topic query and PDF sentences into numeric vectors. Cosine similarity compares their direction. The app selects relevant, non-duplicate excerpts and retains the PDF page number. This is an unsupervised text-retrieval pipeline; it is not a generative chatbot or a trained predictor of student performance.")
        st.code("vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))\nvectors = vectorizer.fit_transform(sentences + [topic_query])\nscores = cosine_similarity(vectors[-1], vectors[:-1]).ravel()", language="python")
        st.write("Without a PDF, original built-in notes provide the content. Confidence and time determine study emphasis and note length using understandable rules. Low confidence means more support, not a diagnosed learning gap.")
        st.subheader("What this prototype does not measure")
        st.write("It does not infer mastery from confidence, guarantee syllabus completion in a short session, or claim improved marks. A completed session means the student recorded study effort. No invented model accuracy is shown.")
        st.write("Text extraction works with text-based PDFs. Scans without a text layer need OCR. Uploaded text is treated as source material; selected excerpts are not independently fact-checked.")
        st.caption("Catalogue duration estimates are editable demo estimates, not teacher-validated timings.")
    with viva:
        st.subheader("A simple explanation you can present")
        st.write("SmartStudy AI ek personalized study assistant hai. User subject, topic, confidence aur available time deta hai. PDF optional hai. System relevant notes choose karta hai, prerequisites ko sahi order mein rakhta hai aur available minutes ke andar study schedule deta hai.")
        questions = [
            ("Is project mein ML kahan hai?", "PDF sentences ko TF-IDF vectors mein convert karte hain, phir cosine similarity se selected topic ke relevant sentences rank karte hain. Ye basic unsupervised NLP hai; student performance ka trained classifier nahi hai."),
            ("PDF na ho to?", "Har catalogue topic ke liye built-in definition, detailed explanation, worked example, common mistakes, practice questions aur recap stored hain. Isliye PDF optional hai."),
            ("Confidence aur quiz score same hain?", "Nahi. Confidence user ki self-rating hai. Is version mein quiz marks compulsory nahi hain aur confidence ko actual knowledge ka proof nahi maante."),
            ("Schedule ML banata hai?", "Schedule transparent Python rules se banta hai. Dependency graph order set karta hai; priority aur time allocation rules budget enforce karte hain. ML/NLP ka role PDF relevance hai."),
            ("Model ki accuracy kitni hai?", "Supervised classification accuracy is task ka metric nahi hai. Hum retrieval relevance, page-citation correctness, prerequisite ordering, budget compliance aur saved-history correctness test karte hain."),
            ("Database kyun?", "SQLite subject/topic data, profiles, exact saved plans aur completed sessions ko app restart ke baad bhi retain karta hai."),
            ("Original synopsis se kya change hai?", "Updated user scope mein quiz-score entry ki jagah confidence-first study planning, optional PDF notes, aur four subject catalogues focus hain. Synopsis ek reference hai, final requirements nahi."),
        ]
        for question, answer in questions:
            with st.expander(question):
                st.write(answer)
        st.subheader("A four-minute demo")
        st.write("1. Choose a subject and search a topic. 2. Set confidence and time. 3. Generate without a PDF. 4. Open notes and show schedule order. 5. Complete a session with actual minutes. 6. Show saved history. 7. Repeat with a relevant text PDF and point to the page citations.")
    with references:
        st.write("Built-in notes are original concise summaries. These primary references guided topic coverage and technical checks; the catalogue is broad undergraduate coverage, not a claim to include every university syllabus.")
        for subject in subjects:
            st.subheader(f"{subject['subject_code']} · {subject['name']}")
            for source in subject["sources"]:
                st.link_button(source["label"], source["url"])
        st.subheader("Implementation references")
        for title, url in [("Streamlit widgets", "https://docs.streamlit.io/develop/api-reference/widgets"), ("scikit-learn TF-IDF", "https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html"), ("scikit-learn cosine similarity", "https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html"), ("pypdf text extraction", "https://pypdf.readthedocs.io/en/stable/user/extract-text.html")]:
            st.link_button(title, url)


def main():
    styles()
    signature = tuple((p.name, p.stat().st_mtime_ns) for p in sorted((ROOT / "data").glob("*.json")))
    try:
        bootstrap(str(db.database_path()), signature)
        subjects = db.subjects()
        subject, student_id, name = sidebar(subjects)
        page = st.session_state.get("page", "Study desk")
        if page == "Study desk":
            render_desk(subjects, subject, student_id, name)
        elif page == "Topic library":
            render_library(subject, student_id)
        elif page == "My plan":
            render_plan(subject, student_id)
        elif page == "My progress":
            render_progress(subject, student_id)
        else:
            render_guide(subjects)
    except (ValueError, sqlite3.Error) as error:
        safe_error(error)


if __name__ == "__main__":
    main()

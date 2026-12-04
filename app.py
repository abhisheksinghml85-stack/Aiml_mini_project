"""Local StudyDesk web application."""

from __future__ import annotations

import argparse
import re
import secrets
import webbrowser
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from threading import Timer
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo

from flask import Flask, Response, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.serving import make_server

from smartstudy import db
from smartstudy.catalog import load_catalog, related_topics, search_topics
from smartstudy.exports import plan_to_html, plan_to_markdown
from smartstudy.notes import MAX_PDF_BYTES, MAX_PDF_PAGES, build_notes, extract_pdf, practice_set
from smartstudy.pdf_study import build_pdf_lessons, pdf_reading_lessons
from smartstudy.pdf_visuals import render_pdf_visuals
from smartstudy.planner import MAX_STUDY_MINUTES, build_plan
from smartstudy.topic_model import DEFAULT_TOPIC_MODEL, TOPIC_MODELS

INDIA_TIME = ZoneInfo("Asia/Kolkata")
TOPICS_PER_PAGE = 12
RAPID_REVIEW_MINUTES = 7


def display_date(value: str) -> str:
    return datetime.fromisoformat(value).astimezone(INDIA_TIME).strftime("%d %b %Y, %I:%M %p")


def safe_link(value: str) -> str | None:
    return value if urlsplit(value).scheme in ("https", "http") else None


def study_minutes(value: str, unit: str) -> int:
    if unit == "minutes" and re.fullmatch(r"[0-9]{1,4}", value):
        minutes = int(value)
    elif unit == "hours" and re.fullmatch(r"(?:[0-9]{1,2}(?:\.[0-9]{1,4})?|\.[0-9]{1,4})", value):
        hours = Decimal(value)
        if hours > Decimal(MAX_STUDY_MINUTES) / 60:
            raise ValueError("Choose a study time of up to 24 hours.")
        minutes = int((hours * 60).to_integral_value(rounding=ROUND_HALF_UP))
    else:
        raise ValueError("Enter whole minutes or a number of hours such as 0.5 or 1.5.")
    if not 1 <= minutes <= MAX_STUDY_MINUTES:
        raise ValueError("Choose a study time between 1 minute and 24 hours.")
    return minutes


def timer_deadline(started_at: str, minutes: int) -> str:
    return (datetime.fromisoformat(started_at) + timedelta(minutes=minutes)).isoformat()


def create_app(database_path=None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_bytes(32),
        MAX_CONTENT_LENGTH=MAX_PDF_BYTES + 1024 * 1024,
        TRUSTED_HOSTS=["localhost", "127.0.0.1"],
        SESSION_COOKIE_SAMESITE="Lax",
    )
    database = database_path if database_path is not None else db.database_path()
    db.initialize(load_catalog(), database)
    app.jinja_env.filters.update(localdate=display_date, safe_link=safe_link)
    app.jinja_env.globals.update(max_study=MAX_STUDY_MINUTES, max_hours=MAX_STUDY_MINUTES // 60)

    @app.before_request
    def load_profile():
        if request.endpoint == "static":
            return
        g.profiles = db.students(database)
        g.profile = next(
            (profile for profile in g.profiles if profile["student_id"] == session.get("profile_id")),
            g.profiles[0],
        )
        g.student_id = g.profile["student_id"]
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        if request.method == "POST":
            token = request.form.get("csrf_token", "")
            if not secrets.compare_digest(token.encode(), session["csrf_token"].encode()):
                abort(400, "This form expired. Reload the page and try again.")

    def subject_list():
        return db.subjects(database)

    def choose_subject(code=None):
        subjects = subject_list()
        return next((entry for entry in subjects if entry["subject_code"] == code), subjects[0])

    def get_topic(code, topic_id):
        if code != choose_subject(code)["subject_code"]:
            abort(404)
        topic = next((topic for topic in db.topics(code, database) if topic["id"] == topic_id), None)
        if topic is None:
            abort(404)
        return topic

    def get_plan(plan_id):
        plan = db.get_plan(g.student_id, plan_id, database)
        if plan is None:
            abort(404)
        return plan

    def get_block(plan, topic_id):
        block = next((item for item in plan["items"] if item["topic_id"] == topic_id), None)
        if block is None:
            abort(404)
        return block

    def dashboard(code, *, draft=None, error=None, standalone=False):
        subjects = subject_list()
        subject = choose_subject(code)["subject_code"]
        options = {
            entry["subject_code"]: [
                {key: topic[key] for key in ("id", "name", "unit", "aliases")}
                for topic in db.topics(entry["subject_code"], database)
            ]
            for entry in subjects
        }
        return render_template(
            "session_setup.html" if standalone else "home.html",
            active="plans" if standalone else "home",
            page_title="Create Study Session" if standalone else "Home",
            subjects=subjects, subject=subject, options=options, standalone=standalone,
            draft=draft or {}, error=error, request_key=uuid4().hex,
            today=datetime.now(INDIA_TIME).strftime("%a, %d %b %Y"),
        )

    @app.get("/")
    def home():
        code = request.args.get("subject") or session.get("subject") or "ML"
        topic_id = request.args.get("topic")
        return dashboard(code, draft={"selected_ids": [topic_id]} if topic_id else None)

    @app.get("/study/new")
    def setup_study():
        code = request.args.get("subject") or session.get("subject") or "ML"
        topic_id = request.args.get("topic")
        if topic_id:
            get_topic(code, topic_id)
        return dashboard(code, draft={"selected_ids": [topic_id]} if topic_id else None, standalone=True)

    def pdf_upload_form(error=None):
        return render_template(
            "pdf_study.html", active="resources", page_title="Study Material (PDF)", error=error,
            start=request.args.get("start") == "1",
        )

    @app.route("/study/pdf", methods=["GET", "POST"])
    def upload_pdf():
        if request.method == "GET":
            return pdf_upload_form()
        upload = request.files.get("pdf")
        if not upload:
            return pdf_upload_form("Choose a PDF to upload."), 400
        try:
            data = upload.read(MAX_PDF_BYTES + 1)
            document = extract_pdf(data, upload.filename)
        except ValueError as error:
            return pdf_upload_form(str(error)), 400
        pages = document["pages"]
        visuals, visual_warnings = render_pdf_visuals(data, [page["page"] for page in pages])
        lessons = build_pdf_lessons(pages, visuals)
        if not lessons:
            return pdf_upload_form("No readable text was found. If this is a scanned PDF, upload a copy with selectable text."), 400
        warnings = document["warnings"]
        if not document["text_characters"]:
            warnings = [warning for warning in warnings if not warning.startswith("No selectable text was found.")]
            warnings.append("This PDF has no selectable text. The notes show available page images. Searchable text requires OCR.")
        material_id = db.save_pdf_study(
            g.student_id, document["filename"], warnings + visual_warnings, lessons, database, visuals=visuals,
        )
        if request.args.get("start") == "1":
            return redirect(url_for("pdf_full_notes", material_id=material_id), code=303)
        return redirect(url_for("pdf_ready", material_id=material_id), code=303)

    def get_pdf_material(material_id):
        material = db.get_pdf_study(g.student_id, material_id, database)
        if material is None:
            abort(404)
        return material

    @app.get("/study/pdf/<uuid:material_id>")
    def pdf_ready(material_id):
        material = get_pdf_material(material_id)
        return render_template(
            "pdf_study.html", active="resources", page_title="PDF ready", material=material,
        )

    @app.get("/study/pdf/<uuid:material_id>/notes")
    def pdf_full_notes(material_id):
        material = get_pdf_material(material_id)
        lessons = pdf_reading_lessons(material["lessons"])
        return render_template(
            "pdf_full_notes.html", active="resources", page_title="Full PDF Notes", material=material, lessons=lessons,
        )

    @app.get("/study/pdf/<uuid:material_id>/visual/<int:page>")
    def pdf_visual(material_id, page):
        if not 1 <= page <= MAX_PDF_PAGES:
            abort(404)
        image = db.get_pdf_visual(g.student_id, material_id, page, database)
        if image is None:
            abort(404)
        return Response(image, mimetype="image/jpeg", headers={"Cache-Control": "private, no-store"})

    @app.get("/study/pdf/<uuid:material_id>/lesson/<int:number>")
    def pdf_lesson(material_id, number):
        material = get_pdf_material(material_id)
        lessons = material["lessons"]
        if not 1 <= number <= len(lessons):
            abort(404)
        lessons = pdf_reading_lessons(lessons)
        return render_template(
            "pdf_lesson.html", active="resources", page_title=f"PDF lesson {number}", material=material,
            lesson=lessons[number - 1], number=number, total=len(lessons),
        )

    @app.post("/plans")
    def create_plan():
        form = request.form
        subject = choose_subject(form.get("subject"))
        code = subject["subject_code"]
        selected = form.getlist("topic")
        time_value = form.get("time_value", "").strip()
        time_unit = form.get("time_unit", "minutes")
        upload = request.files.get("pdf")
        draft = {
            "selected_ids": selected, "time_value": time_value, "time_unit": time_unit, "pdf_open": bool(upload),
        }
        try:
            if form.get("subject") != code:
                raise ValueError("Choose a configured subject.")
            if len(selected) > 12:
                raise ValueError("Choose up to 12 topics per study session.")
            minutes = study_minutes(time_value, time_unit)
            topics = db.topics(code, database)
            confidence = dict.fromkeys(selected, 3)
            plan = build_plan(
                topics, selected, confidence, minutes,
                rapid_review=minutes <= RAPID_REVIEW_MINUTES, cover_full_material=True,
            )
            document = extract_pdf(upload.read(MAX_PDF_BYTES + 1), upload.filename) if upload else None
            topic_by_id = {topic["id"]: topic for topic in topics}
            selected_ids = set(selected)
            for block in plan["items"]:
                topic = topic_by_id[block["topic_id"]]
                block["notes"] = build_notes(
                    topic, block["minutes"], block["confidence"], document,
                    related=related_topics(topics, topic, selected_ids) if not block["is_prerequisite"] else None,
                )
            plan.update(
                selected_ids=selected, confidence_inputs=confidence, known_prerequisites=False,
                note_depth="auto", time_value=time_value, time_unit=time_unit,
                pdf_name=document["filename"] if document else None,
                pdf_warnings=document["warnings"] if document else [], references=subject["sources"],
            )
            request_key = form.get("request_key", "")
            if not re.fullmatch(r"[a-f0-9]{32}", request_key):
                request_key = None
            plan_id = db.save_plan(g.student_id, plan, request_key, database)
        except ValueError as error:
            return dashboard(code, draft=draft, error=str(error), standalone=form.get("standalone") == "yes"), 400
        session["subject"] = code
        return redirect(url_for("read_plan", plan_id=plan_id, study=1), code=303)

    def requested_topic_model() -> str:
        name = request.args.get("model", DEFAULT_TOPIC_MODEL)
        return name if name in TOPIC_MODELS else DEFAULT_TOPIC_MODEL

    @app.get("/subjects")
    def library():
        subjects = subject_list()
        subject = choose_subject(request.args.get("subject") or session.get("subject") or "ML")
        code = subject["subject_code"]
        topics = db.topics(code, database)
        query = request.args.get("q", "").strip()
        unit = request.args.get("unit", "All units")
        search_model = requested_topic_model()
        matches = search_topics(topics, query, unit, model=search_model)
        pages = max(1, (len(matches) + TOPICS_PER_PAGE - 1) // TOPICS_PER_PAGE)
        page = min(pages, max(1, request.args.get("page", 1, type=int)))
        start = (page - 1) * TOPICS_PER_PAGE
        return render_template(
            "library.html", active="library", page_title="Subjects", subjects=subjects, subject=subject,
            topics=matches[start:start + TOPICS_PER_PAGE], units=list(dict.fromkeys(t["unit"] for t in topics)),
            query=query, unit=unit, page=page, pages=pages, count=len(matches),
            search_model=search_model, search_models=TOPIC_MODELS,
        )

    @app.get("/api/subjects/<code>/suggestions")
    def topic_suggestions(code):
        if code != choose_subject(code)["subject_code"]:
            abort(404)
        query = request.args.get("q", "").strip()[:120]
        if not query:
            return jsonify([])
        matches = search_topics(db.topics(code, database), query, model=requested_topic_model())
        return jsonify([{key: topic[key] for key in ("name", "unit")} for topic in matches[:8]])

    @app.get("/subjects/<code>/<topic_id>")
    def topic_notes(code, topic_id):
        topic = get_topic(code, topic_id)
        saved = any(item["id"] == topic_id for item in db.bookmarked_topics(g.student_id, database))
        return render_template(
            "reader.html", active="library", page_title=topic["name"], topic=topic, saved=saved,
            notes=build_notes(topic, topic["full_minutes"], 3, detail_level="detailed"),
        )

    @app.get("/important-topics")
    def important():
        topics = db.bookmarked_topics(g.student_id, database)
        return render_template("library.html", active="library", page_title="Important topics", topics=topics, important=True)

    @app.post("/subjects/<code>/<topic_id>/bookmark")
    def bookmark(code, topic_id):
        get_topic(code, topic_id)
        db.set_bookmark(g.student_id, topic_id, request.form.get("saved") == "yes", database)
        return redirect(url_for("topic_notes", code=code, topic_id=topic_id), code=303)

    @app.get("/plans")
    @app.get("/notes", endpoint="notes_history")
    def history():
        show_notes = request.path == "/notes"
        code = request.args.get("subject")
        subjects = subject_list()
        subject = next((entry["subject_code"] for entry in subjects if entry["subject_code"] == code), None)
        if show_notes:
            plans = db.list_plans(g.student_id, subject, database)
            completed_count = pending_count = 0
        else:
            plans = db.list_plan_progress(g.student_id, subject, database)
            completed_count = sum(plan["completed"] for plan in plans)
            pending_count = sum(len(plan["topics"]) for plan in plans) - completed_count
        return render_template(
            "history.html", active="notes" if show_notes else "plans", show_notes=show_notes,
            page_title="My notes" if show_notes else "Study plan", subjects=subjects, subject=subject,
            plans=plans, completed_count=completed_count, pending_count=pending_count,
        )

    @app.post("/plans/<plan_id>/delete")
    def remove_plan(plan_id):
        if not db.delete_plan(g.student_id, plan_id, database):
            abort(404)
        flash("Study session deleted.")
        return redirect(url_for("history", subject=request.form.get("subject_filter") or None), code=303)

    @app.get("/plans/<plan_id>")
    def view_plan(plan_id):
        plan = get_plan(plan_id)
        done = sum(item["status"] == "completed" for item in plan["items"])
        return render_template(
            "plan.html", active="plans", page_title="Study plan", plan=plan, done=done,
            next_block=next((item for item in plan["items"] if item["status"] != "completed"), None),
        )

    @app.get("/plans/<plan_id>/adjust")
    def adjust(plan_id):
        plan = get_plan(plan_id)
        return dashboard(plan["subject_code"], draft=plan, standalone=True)

    @app.get("/plans/<plan_id>/notes")
    @app.get("/plans/<plan_id>/notes/<topic_id>")
    def read_plan(plan_id, topic_id=None):
        plan = get_plan(plan_id)
        studying = request.args.get("study") == "1"
        unfinished = [item for item in plan["items"] if item["status"] != "completed"]
        default_block = unfinished[0] if studying and unfinished else plan["items"][0]
        block = get_block(plan, topic_id) if topic_id else default_block
        next_block = next((item for item in unfinished if item != block), None)
        started_at = plan["timer_started_at"]
        notes = block.get("notes", {}).copy()
        if "practice_set" not in notes:
            notes["practice_set"] = practice_set(notes, get_topic(plan["subject_code"], block["topic_id"]))
        return render_template(
            "reader.html", active="notes", page_title=block["name"], plan=plan, block=block,
            notes=notes, next_block=next_block, studying=studying,
            deadline=timer_deadline(started_at, plan["budget_minutes"]) if started_at else None,
        )

    @app.post("/plans/<plan_id>/timer")
    def start_timer(plan_id):
        plan = get_plan(plan_id)
        started_at = db.start_plan_timer(g.student_id, plan_id, database)
        if started_at is None:
            abort(404)
        return jsonify(deadline=timer_deadline(started_at, plan["budget_minutes"]))

    @app.post("/plans/<plan_id>/notes/<topic_id>/session")
    def record_session(plan_id, topic_id):
        plan = get_plan(plan_id)
        get_block(plan, topic_id)
        checked = request.form.get("completed")
        if checked not in ("yes", "no"):
            abort(400, "Choose whether this topic is complete.")
        try:
            db.set_topic_completed(g.student_id, plan_id, topic_id, checked == "yes", database)
        except ValueError:
            abort(404)
        if request.form.get("from_plan") == "yes":
            return redirect(url_for("view_plan", plan_id=plan_id, _anchor=topic_id), code=303)
        study = "1" if request.form.get("study") == "1" else None
        return redirect(url_for("read_plan", plan_id=plan_id, topic_id=topic_id, study=study, _anchor="topic-check"), code=303)

    @app.get("/plans/<plan_id>/export/<file_type>")
    def export(plan_id, file_type):
        plan = get_plan(plan_id)
        formats = {
            "html": (plan_to_html, "text/html; charset=utf-8"),
            "md": (plan_to_markdown, "text/markdown; charset=utf-8"),
        }
        if file_type not in formats:
            abort(404)
        if any("practice_set" not in item.get("notes", {}) for item in plan["items"]):
            topics = {topic["id"]: topic for topic in db.topics(plan["subject_code"], database)}
            for item in plan["items"]:
                notes = item.setdefault("notes", {})
                notes["practice_set"] = practice_set(notes, topics.get(item["topic_id"]))
        renderer, mime_type = formats[file_type]
        return Response(renderer(plan), content_type=mime_type, headers={
            "Content-Disposition": f'attachment; filename="study-pack-{plan_id}.{file_type}"',
        })

    @app.get("/resources")
    def resources():
        return render_template("resources.html", active="resources", page_title="Resources", subjects=subject_list())

    @app.get("/settings")
    @app.post("/settings")
    def settings():
        if request.method == "POST":
            try:
                if request.form.get("action") == "create":
                    profile_id = db.add_student(request.form.get("display_name", ""), database)
                    flash("Profile created.")
                else:
                    profile_id = request.form.get("profile", type=int)
                    if not any(item["student_id"] == profile_id for item in g.profiles):
                        raise ValueError("Choose an existing profile.")
                    flash("Profile switched.")
                session["profile_id"] = profile_id
                session.pop("subject", None)
            except ValueError as error:
                flash(str(error), "error")
            return redirect(url_for("settings"), code=303)
        return render_template("settings.html", active="settings", page_title="Settings")

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def show_error(error):
        message = "The PDF is too large. Choose a file under 20 MB." if error.code == 413 else error.description
        if error.code == 413 and request.endpoint == "upload_pdf":
            return pdf_upload_form(message), 413
        return render_template("error.html", page_title=error.name, message=message), error.code

    return app


def main():
    parser = argparse.ArgumentParser(description="Start StudyDesk on your computer.")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    with make_server("127.0.0.1", args.port, create_app(), threaded=True) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"StudyDesk is running at {url}", flush=True)
        if args.open_browser:
            timer = Timer(0.4, webbrowser.open, args=(url,))
            timer.daemon = True
            timer.start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

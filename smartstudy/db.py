"""Small SQLite repository. Each saved plan retains its original notes and inputs."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

DEFAULT_DB = Path(__file__).resolve().parents[1] / "var" / "smartstudy.sqlite3"

MIGRATIONS = {
    1: [
        "CREATE TABLE IF NOT EXISTS Students (student_id INTEGER PRIMARY KEY, display_name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS Subjects (subject_code TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, sources_json TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS Topics (topic_id TEXT PRIMARY KEY, subject_code TEXT NOT NULL REFERENCES Subjects(subject_code), name TEXT NOT NULL, unit TEXT NOT NULL, metadata_json TEXT NOT NULL, UNIQUE(topic_id,subject_code))",
        "CREATE TABLE IF NOT EXISTS StudyPlans (plan_id TEXT PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES Students(student_id), subject_code TEXT NOT NULL REFERENCES Subjects(subject_code), created_at TEXT NOT NULL, budget_minutes INTEGER NOT NULL CHECK(budget_minutes>0), request_key TEXT NOT NULL, payload_json TEXT NOT NULL, UNIQUE(student_id,request_key), UNIQUE(plan_id,subject_code))",
        "CREATE TABLE IF NOT EXISTS PlanItems (plan_id TEXT NOT NULL, subject_code TEXT NOT NULL, topic_id TEXT NOT NULL, sequence INTEGER NOT NULL CHECK(sequence>0), status TEXT NOT NULL DEFAULT 'planned' CHECK(status IN ('planned','in_progress','completed')), actual_minutes INTEGER CHECK(actual_minutes>0), confidence_after INTEGER CHECK(confidence_after BETWEEN 1 AND 5), started_at TEXT, completed_at TEXT, payload_json TEXT NOT NULL, PRIMARY KEY(plan_id,topic_id), UNIQUE(plan_id,sequence), FOREIGN KEY(plan_id,subject_code) REFERENCES StudyPlans(plan_id,subject_code), FOREIGN KEY(topic_id,subject_code) REFERENCES Topics(topic_id,subject_code))",
        "CREATE INDEX IF NOT EXISTS idx_plans_student_subject ON StudyPlans(student_id,subject_code,created_at)",
    ],
    2: [
        "CREATE TABLE IF NOT EXISTS Bookmarks (student_id INTEGER NOT NULL REFERENCES Students(student_id), topic_id TEXT NOT NULL REFERENCES Topics(topic_id), PRIMARY KEY(student_id,topic_id))"
    ],
    3: ["ALTER TABLE StudyPlans ADD COLUMN timer_started_at TEXT"],
    4: [
        "CREATE TABLE IF NOT EXISTS PdfStudyMaterials (material_id TEXT PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES Students(student_id), filename TEXT NOT NULL, warnings_json TEXT NOT NULL, lessons_json TEXT NOT NULL)",
    ],
    5: [
        "CREATE TABLE IF NOT EXISTS PdfStudyVisuals (material_id TEXT NOT NULL REFERENCES PdfStudyMaterials(material_id) ON DELETE CASCADE, page INTEGER NOT NULL CHECK(page>0), image BLOB NOT NULL, PRIMARY KEY(material_id,page))",
    ],
}


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def database_path() -> Path:
    return Path(os.environ.get("SMARTSTUDY_DB_PATH", str(DEFAULT_DB)))


@contextmanager
def connection(path: Path | str | None = None):
    target = Path(path) if path is not None else database_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def initialize(catalogs: list[dict], path: Path | str | None = None) -> None:
    """Apply additive, versioned migrations and upsert catalogue data, never history."""
    with connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS SchemaMigrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        applied = {row[0] for row in conn.execute("SELECT version FROM SchemaMigrations")}
        if any(version not in MIGRATIONS for version in applied):
            raise ValueError("This database was created by a newer app version.")
        for version, statements in sorted(MIGRATIONS.items()):
            if version not in applied:
                for sql in statements:
                    conn.execute(sql)
                conn.execute("INSERT INTO SchemaMigrations VALUES (?,?)", (version, now_utc()))
        for catalog in catalogs:
            subject = catalog["subject"]
            conn.execute("INSERT INTO Subjects VALUES (?,?,?,?) ON CONFLICT(subject_code) DO UPDATE SET name=excluded.name,description=excluded.description,sources_json=excluded.sources_json", (subject["code"], subject["name"], subject["description"], json.dumps(subject.get("sources", []))))
            for topic in catalog["topics"]:
                if topic.get("subject") != subject["code"]:
                    raise ValueError("Topic metadata must match its containing subject.")
                existing = conn.execute("SELECT subject_code FROM Topics WHERE topic_id=?", (topic["id"],)).fetchone()
                if existing and existing[0] != subject["code"]:
                    raise ValueError("An existing topic ID cannot be moved to another subject.")
                conn.execute("INSERT INTO Topics VALUES (?,?,?,?,?) ON CONFLICT(topic_id) DO UPDATE SET name=excluded.name,unit=excluded.unit,metadata_json=excluded.metadata_json", (topic["id"], subject["code"], topic["name"], topic["unit"], json.dumps(topic, ensure_ascii=False)))
        conn.execute("INSERT OR IGNORE INTO Students(student_id,display_name,created_at) VALUES (1,?,?)", ("Demo Student", now_utc()))


def students(path=None) -> list[dict]:
    with connection(path) as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM Students ORDER BY student_id")]


def add_student(display_name: str, path=None) -> int:
    name = display_name.strip()
    if not 1 <= len(name) <= 50:
        raise ValueError("Use a profile name with 1–50 characters.")
    with connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM Students WHERE lower(display_name)=lower(?)", (name,)).fetchone():
            raise ValueError("That profile name already exists.")
        cursor = conn.execute("INSERT INTO Students(display_name,created_at) VALUES (?,?)", (name, now_utc()))
        return int(cursor.lastrowid)


def subjects(path=None) -> list[dict]:
    with connection(path) as conn:
        rows = [dict(row) for row in conn.execute("SELECT s.*,COUNT(t.topic_id) AS topic_count FROM Subjects s LEFT JOIN Topics t USING(subject_code) GROUP BY s.subject_code")]
    order = {code: index for index, code in enumerate(("DBMS", "OS", "CN", "ML"))}
    for row in rows:
        row["sources"] = json.loads(row.pop("sources_json"))
    return sorted(rows, key=lambda row: order.get(row["subject_code"], 99))


def topics(subject_code: str, path=None) -> list[dict]:
    with connection(path) as conn:
        if not conn.execute("SELECT 1 FROM Subjects WHERE subject_code=?", (subject_code,)).fetchone():
            raise ValueError("Choose a configured subject.")
        return [json.loads(row[0]) for row in conn.execute("SELECT metadata_json FROM Topics WHERE subject_code=? ORDER BY rowid", (subject_code,))]


def bookmarked_topics(student_id: int, path=None) -> list[dict]:
    with connection(path) as conn:
        rows = conn.execute(
            "SELECT metadata_json FROM Topics JOIN Bookmarks USING(topic_id) WHERE student_id=? ORDER BY name",
            (student_id,),
        )
        return [json.loads(row[0]) for row in rows]


def set_bookmark(student_id: int, topic_id: str, saved: bool, path=None) -> None:
    with connection(path) as conn:
        if saved:
            conn.execute("INSERT OR IGNORE INTO Bookmarks VALUES (?,?)", (student_id, topic_id))
        else:
            conn.execute("DELETE FROM Bookmarks WHERE student_id=? AND topic_id=?", (student_id, topic_id))


def save_pdf_study(student_id: int, filename: str, warnings: list[str], lessons: list[dict], path=None, *, visuals=None) -> str:
    material_id = str(uuid4())
    with connection(path) as conn:
        conn.execute(
            "INSERT INTO PdfStudyMaterials (material_id, student_id, filename, warnings_json, lessons_json) VALUES (?,?,?,?,?)",
            (material_id, student_id, filename, json.dumps(warnings, ensure_ascii=False), json.dumps(lessons, ensure_ascii=False)),
        )
        if visuals:
            conn.executemany(
                "INSERT INTO PdfStudyVisuals (material_id, page, image) VALUES (?,?,?)",
                ((material_id, page, image) for page, image in visuals.items()),
            )
    return material_id


def get_pdf_study(student_id: int, material_id, path=None) -> dict | None:
    with connection(path) as conn:
        row = conn.execute(
            "SELECT filename, warnings_json, lessons_json FROM PdfStudyMaterials WHERE student_id=? AND material_id=?",
            (student_id, str(material_id)),
        ).fetchone()
    if row is None:
        return None
    return {
        "id": str(material_id), "filename": row["filename"],
        "warnings": json.loads(row["warnings_json"]), "lessons": json.loads(row["lessons_json"]),
    }


def get_pdf_visual(student_id: int, material_id, page: int, path=None) -> bytes | None:
    with connection(path) as conn:
        row = conn.execute(
            "SELECT image FROM PdfStudyVisuals JOIN PdfStudyMaterials USING (material_id) WHERE student_id=? AND material_id=? AND page=?",
            (student_id, str(material_id), page),
        ).fetchone()
    return row["image"] if row is not None else None


def save_plan(student_id: int, plan: dict, request_key: str | None = None, path=None) -> str:
    if not plan.get("items"):
        raise ValueError("A plan with no feasible study blocks cannot be saved.")
    budget = plan["budget_minutes"]
    if type(budget) is not int or budget < 1:
        raise ValueError("Budget must be a positive integer.")
    if any(type(item["minutes"]) is not int or item["minutes"] < 1 for item in plan["items"]):
        raise ValueError("Every study block needs a positive whole-minute duration.")
    allocated = sum(item["minutes"] for item in plan["items"])
    if allocated > budget or plan["allocated_minutes"] != allocated or plan["remaining_minutes"] != budget - allocated:
        raise ValueError("The saved plan does not match its time budget.")
    if len({item["topic_id"] for item in plan["items"]}) != len(plan["items"]):
        raise ValueError("A topic can appear only once in a plan.")
    if [item.get("sequence") for item in plan["items"]] != list(range(1, len(plan["items"]) + 1)):
        raise ValueError("Study block sequence must match the saved learning order.")
    request_key = request_key or uuid4().hex
    with connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        previous = conn.execute("SELECT plan_id FROM StudyPlans WHERE student_id=? AND request_key=?", (student_id, request_key)).fetchone()
        if previous:
            return previous[0]
        plan_id = uuid4().hex
        saved_at = now_utc()
        payload = {**plan, "plan_id": plan_id, "created_at": saved_at}
        conn.execute(
            "INSERT INTO StudyPlans(plan_id,student_id,subject_code,created_at,budget_minutes,request_key,payload_json) VALUES (?,?,?,?,?,?,?)",
            (plan_id, student_id, plan["subject_code"], saved_at, budget, request_key, json.dumps(payload, ensure_ascii=False)),
        )
        for index, item in enumerate(plan["items"], 1):
            conn.execute("INSERT INTO PlanItems(plan_id,subject_code,topic_id,sequence,payload_json) VALUES (?,?,?,?,?)", (plan_id, plan["subject_code"], item["topic_id"], index, json.dumps(item, ensure_ascii=False)))
        return plan_id


def get_plan(student_id: int, plan_id: str, path=None) -> dict | None:
    with connection(path) as conn:
        conn.execute("BEGIN")
        row = conn.execute("SELECT payload_json,timer_started_at FROM StudyPlans WHERE student_id=? AND plan_id=?", (student_id, plan_id)).fetchone()
        if not row:
            return None
        plan = json.loads(row[0])
        plan["timer_started_at"] = row["timer_started_at"]
        state = {row["topic_id"]: dict(row) for row in conn.execute("SELECT topic_id,status,actual_minutes,confidence_after,started_at,completed_at FROM PlanItems WHERE plan_id=? ORDER BY sequence", (plan_id,))}
        for item in plan["items"]:
            item.update(state[item["topic_id"]])
        return plan


def list_plans(student_id: int, subject_code: str | None = None, path=None) -> list[dict]:
    with connection(path) as conn:
        sql = "SELECT p.plan_id,p.subject_code,p.created_at,p.budget_minutes,COUNT(i.topic_id) AS blocks,SUM(CASE WHEN i.status='completed' THEN 1 ELSE 0 END) AS completed,SUM(CASE WHEN i.status='completed' THEN i.actual_minutes ELSE 0 END) AS actual_minutes FROM StudyPlans p LEFT JOIN PlanItems i USING(plan_id) WHERE p.student_id=?"
        args: list = [student_id]
        if subject_code:
            sql += " AND p.subject_code=?"
            args.append(subject_code)
        sql += " GROUP BY p.plan_id ORDER BY p.created_at DESC,p.rowid DESC"
        return [dict(row) for row in conn.execute(sql, args)]


def list_plan_progress(student_id: int, subject_code: str | None = None, path=None) -> list[dict]:
    with connection(path) as conn:
        sql = """SELECT p.plan_id,p.subject_code,p.created_at,p.budget_minutes,
            i.topic_id,i.status,json_extract(i.payload_json,'$.name') AS name,
            json_extract(i.payload_json,'$.minutes') AS minutes
            FROM StudyPlans p JOIN PlanItems i USING(plan_id) WHERE p.student_id=?"""
        args = [student_id]
        if subject_code:
            sql += " AND p.subject_code=?"
            args.append(subject_code)
        rows = conn.execute(sql + " ORDER BY p.created_at DESC,p.rowid DESC,i.sequence", args)
        plans = {}
        for row in rows:
            plan = plans.setdefault(row["plan_id"], {
                **{key: row[key] for key in ("plan_id", "subject_code", "created_at", "budget_minutes")},
                "topics": [], "completed": 0,
            })
            plan["topics"].append({key: row[key] for key in ("topic_id", "status", "name", "minutes")})
            plan["completed"] += row["status"] == "completed"
        return list(plans.values())


def delete_plan(student_id: int, plan_id: str, path=None) -> bool:
    with connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "DELETE FROM PlanItems WHERE plan_id IN (SELECT plan_id FROM StudyPlans WHERE plan_id=? AND student_id=?)",
            (plan_id, student_id),
        )
        return conn.execute(
            "DELETE FROM StudyPlans WHERE plan_id=? AND student_id=?", (plan_id, student_id),
        ).rowcount == 1


def start_plan_timer(student_id: int, plan_id: str, path=None) -> str | None:
    with connection(path) as conn:
        row = conn.execute(
            """UPDATE StudyPlans SET timer_started_at=COALESCE(timer_started_at,?)
            WHERE student_id=? AND plan_id=? RETURNING timer_started_at""",
            (now_utc(), student_id, plan_id),
        ).fetchone()
        return row["timer_started_at"] if row else None


def _owned_item(conn, student_id: int, plan_id: str, topic_id: str):
    row = conn.execute("SELECT i.* FROM PlanItems i JOIN StudyPlans p USING(plan_id) WHERE p.student_id=? AND i.plan_id=? AND i.topic_id=?", (student_id, plan_id, topic_id)).fetchone()
    if row is None:
        raise ValueError("This study block does not belong to the selected profile.")
    return row


def set_topic_completed(student_id: int, plan_id: str, topic_id: str, completed: bool, path=None) -> None:
    with connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        item = _owned_item(conn, student_id, plan_id, topic_id)
        if completed and item["status"] != "completed":
            conn.execute(
                "UPDATE PlanItems SET status='completed',completed_at=? WHERE plan_id=? AND topic_id=?",
                (now_utc(), plan_id, topic_id),
            )
        elif not completed and item["status"] == "completed":
            conn.execute(
                """UPDATE PlanItems SET status=CASE WHEN started_at IS NULL THEN 'planned' ELSE 'in_progress' END,
                completed_at=NULL,actual_minutes=NULL,confidence_after=NULL WHERE plan_id=? AND topic_id=?""",
                (plan_id, topic_id),
            )


def start_session(student_id: int, plan_id: str, topic_id: str, path=None) -> None:
    with connection(path) as conn:
        item = _owned_item(conn, student_id, plan_id, topic_id)
        if item["status"] == "planned":
            conn.execute("UPDATE PlanItems SET status='in_progress',started_at=? WHERE plan_id=? AND topic_id=? AND status='planned'", (now_utc(), plan_id, topic_id))


def complete_session(student_id: int, plan_id: str, topic_id: str, actual_minutes: int, confidence_after: int | None = None, path=None) -> bool:
    if type(actual_minutes) is not int or not 1 <= actual_minutes <= 1440:
        raise ValueError("Record actual study time between 1 and 1,440 minutes.")
    if confidence_after is not None and (type(confidence_after) is not int or confidence_after not in range(1, 6)):
        raise ValueError("Confidence must be 1–5.")
    with connection(path) as conn:
        item = _owned_item(conn, student_id, plan_id, topic_id)
        if item["status"] == "completed":
            return False
        timestamp = now_utc()
        updated = conn.execute("UPDATE PlanItems SET status='completed',actual_minutes=?,confidence_after=?,started_at=COALESCE(started_at,?),completed_at=? WHERE plan_id=? AND topic_id=? AND status!='completed'", (actual_minutes, confidence_after, timestamp, timestamp, plan_id, topic_id))
        return updated.rowcount == 1


def activity(student_id: int, subject_code: str | None = None, path=None) -> list[dict]:
    with connection(path) as conn:
        sql = "SELECT i.*,p.created_at AS plan_created_at FROM PlanItems i JOIN StudyPlans p USING(plan_id) WHERE p.student_id=? AND i.status='completed'"
        args: list = [student_id]
        if subject_code:
            sql += " AND p.subject_code=?"
            args.append(subject_code)
        sql += " ORDER BY i.completed_at DESC,p.rowid DESC,i.sequence"
        result = []
        for row in conn.execute(sql, args):
            item = dict(row)
            original = json.loads(item.pop("payload_json"))
            item["name"] = original["name"]
            item["confidence_before"] = original["confidence"]
            result.append(item)
        return result

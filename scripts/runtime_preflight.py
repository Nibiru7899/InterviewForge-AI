"""Read-only runtime/database identity checks. Never emits candidate content or secrets."""

import json
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402


def quoted(value):
    return '"' + value.replace('"', '""') + '"'


def database_identity(value, cwd):
    url = make_url(value)
    if url.get_backend_name() == "sqlite":
        return str((cwd / url.database).resolve())
    return {
        "backend": url.get_backend_name(),
        "host": url.host,
        "port": url.port,
        "database": url.database,
    }


def inspect_database(path, fernet):
    result = {"path": str(path), "size_bytes": path.stat().st_size}
    # mode=ro refuses absent files and prohibits DDL/DML; never use create_all/startup.
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        columns = {
            name: {r[1] for r in db.execute(f"PRAGMA table_info({quoted(name)})")} for name in names
        }
        result["revision"] = (
            [r[0] for r in db.execute("SELECT version_num FROM alembic_version")]
            if "alembic_version" in names
            else []
        )
        result["counts"] = {
            name: db.execute(f"SELECT count(*) FROM {quoted(name)}").fetchone()[0]
            for name in sorted(names)
            if name != "sqlite_sequence"
        }
        result["integrity_ok"] = db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        result["foreign_key_violations"] = len(db.execute("PRAGMA foreign_key_check").fetchall())
        decrypt_ok = decrypt_failed = 0
        for name in sorted(names):
            for column in sorted(columns[name]):
                if column.startswith("encrypted_"):
                    for (value,) in db.execute(
                        f"SELECT {quoted(column)} FROM {quoted(name)} "
                        f"WHERE {quoted(column)} IS NOT NULL"
                    ):
                        if not value:
                            continue
                        try:
                            fernet.decrypt(value.encode() if isinstance(value, str) else value)
                            decrypt_ok += 1
                        except Exception:
                            decrypt_failed += 1
        result["key_check"] = {"decryptable_fields": decrypt_ok, "failed_fields": decrypt_failed}
        checks = {}
        if "consents" in names:
            checks["duplicate_consent_candidates"] = db.execute(
                "SELECT count(*) FROM (SELECT user_id FROM consents "
                "GROUP BY user_id HAVING count(*)>1)"
            ).fetchone()[0]
        required = {
            "assessment_sessions": (
                "mode",
                "active_seconds",
                "question_budget",
                "time_budget_seconds",
            ),
            "competency_evidence": ("criterion_id",),
            "evidence_contradictions": ("session_id",),
            "interview_turns": (
                "question_source",
                "question_intent",
                "difficulty",
                "generation_validation",
                "follow_up_signals",
            ),
            "question_selection_decisions": ("exclusions",),
            "resume_projects": ("extraction_source", "extraction_validation"),
            "session_competency_states": ("coverage_status", "highest_difficulty"),
        }
        checks["required_null_counts"] = {
            f"{name}.{column}": db.execute(
                f"SELECT count(*) FROM {quoted(name)} WHERE {quoted(column)} IS NULL"
            ).fetchone()[0]
            for name, fields in required.items()
            if name in names
            for column in fields
            if column in columns[name]
        }
        if "interview_turns" in names and "follow_up_signals" in columns["interview_turns"]:
            invalid = 0
            for (value,) in db.execute("SELECT follow_up_signals FROM interview_turns"):
                try:
                    invalid += not isinstance(json.loads(value), dict)
                except (TypeError, ValueError):
                    invalid += 1
            checks["invalid_signal_objects"] = invalid
        if {"assessment_sessions", "resume_projects", "resume_versions", "resumes"} <= names:
            checks["selected_project_ownership_or_version_mismatches"] = db.execute("""
                SELECT count(*) FROM assessment_sessions s
                LEFT JOIN resume_projects p ON p.id=s.selected_project_id
                LEFT JOIN resume_versions v ON v.id=p.resume_version_id
                LEFT JOIN resumes r ON r.id=v.resume_id
                WHERE s.selected_project_id IS NOT NULL AND
                (p.id IS NULL OR r.user_id IS NULL OR r.user_id<>s.user_id
                 OR p.resume_version_id<>s.resume_version_id)
            """).fetchone()[0]
            checks["selected_projects_unconfirmed_or_missing"] = db.execute(
                "SELECT count(*) FROM assessment_sessions s LEFT JOIN resume_projects p "
                "ON p.id=s.selected_project_id WHERE s.selected_project_id IS NOT NULL "
                "AND (p.id IS NULL OR p.is_confirmed=0)"
            ).fetchone()[0]
        result["migration_preflight"] = checks
    return result


if __name__ == "__main__":
    settings = get_settings()
    env = dotenv_values(ROOT / ".env")
    variable = "INTERVIEWFORGE_DATABASE_URL"
    identity = database_identity(settings.database_url, Path.cwd())
    report = {
        "working_directory": str(Path.cwd()),
        "env_file": str(ROOT / ".env"),
        "database_setting_source": "process environment"
        if variable in os.environ
        else "root .env"
        if env.get(variable)
        else "application default",
        "selected_database": identity,
        "selection_if_started_in_backend": database_identity(
            settings.database_url, ROOT / "backend"
        ),
        "encryption_key_source": "process environment"
        if "INTERVIEWFORGE_FERNET_KEY" in os.environ
        else "root .env"
        if env.get("INTERVIEWFORGE_FERNET_KEY")
        else "development default",
        "provider_key_configured": bool(settings.deepseek_api_key),
        "configured_models_all_deepseek": all(
            getattr(settings, "model_" + role) in {"deepseek-flash", "deepseek-v4-pro"}
            for role in ("profile", "planner", "interviewer", "evaluator", "report")
        ),
        "databases": [],
    }
    paths = sorted(
        {
            path.resolve()
            for directory in (ROOT, ROOT / "backend", ROOT / "data", ROOT / "backend" / "data")
            if directory.exists()
            for path in directory.glob("*.db")
        }
    )
    if isinstance(identity, str) and Path(identity).is_file() and Path(identity) not in paths:
        paths.append(Path(identity))
    for path in paths:
        try:
            report["databases"].append(inspect_database(path, settings.fernet()))
        except Exception as failure:
            report["databases"].append(
                {"path": str(path), "inspection_error_type": type(failure).__name__}
            )
    print(json.dumps(report, indent=2))

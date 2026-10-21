"""One-time, explicitly approved 0009-to-0013 maintenance with verified backup."""

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from runtime_preflight import ROOT, get_settings, inspect_database, quoted
from sqlalchemy.engine import make_url


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_only(path):
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    return db


def snapshot(db):
    result = {}
    names = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    for (name,) in names:
        if name in {"sqlite_sequence", "alembic_version"}:
            continue
        columns = db.execute(f"PRAGMA table_info({quoted(name)})").fetchall()
        primary = [r[1] for r in sorted(columns, key=lambda r: r[5]) if r[5]]
        require(primary, "Unexpected table without primary key; stop for review")
        rows = [dict(row) for row in db.execute(f"SELECT * FROM {quoted(name)}")]
        result[name] = {tuple(row[key] for key in primary): row for row in rows}
    return result


def digest(rows):
    content = json.dumps(
        sorted(rows.values(), key=lambda row: json.dumps(row, sort_keys=True)), sort_keys=True
    )
    return hashlib.sha256(content.encode()).hexdigest()


def orphan_references(db):
    return db.execute("""
        SELECT a.id, a.resume_version_id FROM agent_calls a
        LEFT JOIN resume_versions v ON v.id=a.resume_version_id
        WHERE a.resume_version_id IS NOT NULL AND v.id IS NULL
        ORDER BY a.id
    """).fetchall()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply-approved-migration", action="store_true", required=True)
    parser.parse_args()
    settings = get_settings()
    url = make_url(settings.database_url)
    path = Path(url.database).resolve()
    require(url.get_backend_name() == "sqlite", "This approval covers SQLite only")
    require(path == ROOT / "interviewforge.db" and path.is_file(), "Database identity changed")
    env_digest = hashlib.sha256((ROOT / ".env").read_bytes()).hexdigest()
    checks = inspect_database(path, settings.fernet())
    require(checks["revision"] == ["0009_phase3_targeting"], "Unexpected migration revision")
    require(checks["integrity_ok"], "Integrity check failed")
    require(checks["key_check"]["failed_fields"] == 0, "Encryption key check failed")
    expected_counts = {
        "users": 5,
        "resumes": 9,
        "resume_versions": 8,
        "resume_projects": 20,
        "assessment_sessions": 15,
        "assessment_reports": 6,
        "interview_turns": 76,
        "agent_calls": 133,
    }
    require(
        all(checks["counts"][t] == n for t, n in expected_counts.items()),
        "Record counts changed since approval; stop for review",
    )
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = ROOT / f"interviewforge.pre-0013-{stamp}-{uuid4().hex[:8]}.db"
    manifest = ROOT / "docs" / "verification" / f"real-database-upgrade-{stamp}.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    state = {"backup": str(backup), "database": str(path), "stage": "preflight"}
    try:
        with read_only(path) as source:
            source.execute("BEGIN")
            before = snapshot(source)
            orphans = [tuple(row) for row in orphan_references(source)]
            violations = source.execute("PRAGMA foreign_key_check").fetchall()
            require(len(orphans) == 2 and len(violations) == 2, "Approved orphan count changed")
            require(
                all(r[0] == "agent_calls" and r[2] == "resume_versions" for r in violations),
                "Unapproved foreign-key violation",
            )
            backup.touch(exist_ok=False)
            with sqlite3.connect(backup) as destination:
                source.backup(destination)
        with read_only(backup) as saved:
            archived = snapshot(saved)
            require(archived == before, "Backup content verification failed")
        backup_checks = inspect_database(backup, settings.fernet())
        require(
            backup_checks
            == {**checks, "path": str(backup), "size_bytes": backup_checks["size_bytes"]},
            "Backup integrity or encryption verification failed",
        )
        state.update(
            stage="backup_verified",
            before_counts=checks["counts"],
            before_table_digests={t: digest(rows) for t, rows in before.items()},
            backup_sha256=hashlib.sha256(backup.read_bytes()).hexdigest(),
        )
        manifest.write_text(json.dumps(state, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {
                    "backup_verified": str(backup),
                    "encrypted_fields_verified": checks["key_check"]["decryptable_fields"],
                }
            ),
            flush=True,
        )

        with sqlite3.connect(path) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN EXCLUSIVE")
            require(snapshot(db) == before, "Database changed after backup; stop for review")
            require(
                [tuple(row) for row in orphan_references(db)] == orphans,
                "Orphan identities changed",
            )
            for call_id, version_id in orphans:
                changed = db.execute(
                    "UPDATE agent_calls SET resume_version_id=NULL "
                    "WHERE id=? AND resume_version_id=?",
                    (call_id, version_id),
                ).rowcount
                require(changed == 1, "Unexpected repair row count")
            require(
                not db.execute("PRAGMA foreign_key_check").fetchall(),
                "Additional foreign-key violation; abort repair",
            )
        state["stage"] = "two_references_repaired"
        manifest.write_text(json.dumps(state, indent=2), encoding="utf-8")

        from alembic import command
        from alembic.config import Config

        command.upgrade(Config(str(ROOT / "alembic.ini")), "0013_session_project_snapshot")
        state["stage"] = "migrated"
        manifest.write_text(json.dumps(state, indent=2), encoding="utf-8")
        from app.infrastructure.crypto import decrypt_bound

        with read_only(path) as db:
            after = snapshot(db)
        repaired = {call_id for call_id, _ in orphans}
        for table, old_rows in before.items():
            require(set(after[table]) == set(old_rows), "Historical record identities changed")
            for identity, old in old_rows.items():
                new = after[table][identity]
                for column, value in old.items():
                    if (
                        table == "agent_calls"
                        and column == "resume_version_id"
                        and old["id"] in repaired
                    ):
                        require(new[column] is None, "Approved repair did not persist")
                    elif table == "assessment_reports" and column == "facts":
                        facts = json.loads(
                            decrypt_bound(
                                new["encrypted_facts"],
                                f"report:{old['id']}:{old['session_id']}:facts",
                            )
                        )
                        require(facts == json.loads(value), "Historical report facts changed")
                        require(json.loads(new[column]) == {}, "Report plaintext was not cleared")
                    elif table == "interview_turns" and column == "follow_up_signals":
                        signals = json.loads(
                            decrypt_bound(
                                new["encrypted_follow_up_signals"],
                                f"turn:{old['id']}:{old['session_id']}:signals",
                            )
                        )
                        require(signals == json.loads(value), "Historical answer signals changed")
                        require(json.loads(new[column]) == {}, "Signal plaintext was not cleared")
                    else:
                        require(new[column] == value, "Unapproved historical value change")
        after_checks = inspect_database(path, settings.fernet())
        require(after_checks["revision"] == ["0013_session_project_snapshot"], "Wrong final head")
        require(
            after_checks["integrity_ok"] and after_checks["foreign_key_violations"] == 0,
            "Post-migration integrity failed",
        )
        require(after_checks["key_check"]["failed_fields"] == 0, "Post-migration key failure")
        require(
            after_checks["migration_preflight"]["selected_project_ownership_or_version_mismatches"]
            == 0,
            "Project ownership mismatch",
        )
        for session in after["assessment_sessions"].values():
            if session["selected_project_id"]:
                frozen = json.loads(
                    decrypt_bound(
                        session["encrypted_project_snapshot"],
                        f"project:{session['user_id']}:{session['id']}:{session['selected_project_id']}",
                    )
                )
                require(
                    frozen["snapshot_origin"] == "legacy_current_at_upgrade",
                    "Unexpected legacy project context",
                )
        require(
            hashlib.sha256((ROOT / ".env").read_bytes()).hexdigest() == env_digest,
            "Runtime configuration changed",
        )
        state.update(
            stage="verified",
            after_counts=after_checks["counts"],
            integrity_ok=True,
            foreign_key_violations=0,
            repaired_references=2,
            original_fields_preserved=True,
            report_and_signal_facts_preserved=True,
            encryption=after_checks["key_check"],
            configuration_unchanged=True,
        )
        manifest.write_text(json.dumps(state, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {
                    "migration": "0013_session_project_snapshot",
                    "verification": "passed",
                    "repaired_references": 2,
                    "counts": expected_counts,
                    "manifest": str(manifest),
                }
            ),
            flush=True,
        )
    except Exception as failure:
        state.update(error_type=type(failure).__name__)
        manifest.write_text(json.dumps(state, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {
                    "verification": "stopped",
                    "stage": state["stage"],
                    "error_type": type(failure).__name__,
                    "backup": str(backup),
                }
            )
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

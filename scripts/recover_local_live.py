"""User-approved one-slot policy transition; retain all financial counters/holds."""

import json
import os
import subprocess
import time
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import dotenv_values
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "build/local-live"
API = "interviewforge-local-live-api-repaired"
WEB = "interviewforge-local-live-web"


def docker(*args, check=True):
    return subprocess.run(
        ["docker", "--context", "desktop-linux", *args],
        check=check,
        capture_output=True,
        text=True,
        timeout=90,
    )


def main():
    old = dict(dotenv_values(PRIVATE / "runtime.env"))
    assert old["INTERVIEWFORGE_INFERENCE_BUDGET_REQUESTS"] == "30"
    assert old["INTERVIEWFORGE_INFERENCE_BUDGET_TOKENS"] == "2000000"
    assert old["INTERVIEWFORGE_INFERENCE_BUDGET_MICRO_USD"] == "0"
    assert old["INTERVIEWFORGE_INFERENCE_GLOBAL_CONCURRENCY"] == "1"
    assert old["INTERVIEWFORGE_INFERENCE_CANDIDATE_CONCURRENCY"] == "1"
    os.environ.update(old)
    from app.agents.budget import policy_hash
    from app.config import get_settings
    from app.infrastructure.database import SessionLocal
    from app.infrastructure.models import InferenceBudget, InferenceReservation, InterviewOperation

    get_settings.cache_clear()
    old_hash = policy_hash()
    with SessionLocal() as db:
        assert not db.scalar(
            select(func.count())
            .select_from(InterviewOperation)
            .where(InterviewOperation.active_slot == 1)
        )
        row = db.get(InferenceBudget, "application")
        assert row.policy_hash == old_hash and not row.frozen
        counters = (row.requests, row.tokens, row.micro_usd)
        holds = [
            (r.id, r.state, r.tokens, r.micro_usd, r.reason)
            for r in db.scalars(select(InferenceReservation))
        ]
        assert len(holds) == 1 and holds[0][1] == "unknown"
    old_api = json.loads(docker("inspect", "interviewforge-local-live-api").stdout)[0]
    assert old_api["Config"]["Labels"]["interviewforge.scope"] == "local-live"
    assert not old_api["HostConfig"]["AutoRemove"]
    docker("stop", "--time", "65", "interviewforge-local-live-api")
    cipher = Fernet(old["INTERVIEWFORGE_FERNET_KEY"].encode())
    (PRIVATE / "runtime-before-recovery.fernet").write_bytes(
        cipher.encrypt((PRIVATE / "runtime.env").read_bytes())
    )
    new = {
        **old,
        "INTERVIEWFORGE_INFERENCE_GLOBAL_CONCURRENCY": "2",
        "INTERVIEWFORGE_INFERENCE_CANDIDATE_CONCURRENCY": "2",
        "INTERVIEWFORGE_MODEL_TIMEOUT_SECONDS": "45",
    }
    os.environ.update(new)
    get_settings.cache_clear()
    new_hash = policy_hash()
    with SessionLocal.begin() as db:
        row = db.scalar(
            select(InferenceBudget).where(InferenceBudget.id == "application").with_for_update()
        )
        assert row.policy_hash == old_hash and not row.frozen
        assert counters == (row.requests, row.tokens, row.micro_usd)
        row.policy_hash = new_hash
    (PRIVATE / "runtime.env").write_text(
        "\n".join(f"{k}={v}" for k, v in new.items()) + "\n", encoding="utf-8"
    )
    container_env = {
        **new,
        "INTERVIEWFORGE_DATABASE_URL": make_url(new["INTERVIEWFORGE_DATABASE_URL"])
        .set(host="interviewforge-local-live-db", port=5432)
        .render_as_string(hide_password=False),
    }
    envfile = PRIVATE / "runtime-docker.env"
    envfile.write_text(
        "\n".join(f"{k}={v}" for k, v in container_env.items()) + "\n", encoding="utf-8"
    )
    cache = Path.home() / ".cache/huggingface"
    docker(
        "create",
        "--pull=never",
        "--name",
        API,
        "--label",
        "interviewforge.scope=local-live",
        "--network",
        "interviewforge-local-review-edge",
        "--network-alias",
        "backend-live-repaired",
        "--env-file",
        str(envfile),
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--tmpfs",
        "/tmp:rw,size=64m",
        "--memory",
        "2g",
        "--cpus",
        "1",
        "--pids-limit",
        "128",
        "--mount",
        f"type=bind,source={ROOT / 'backend'},target=/app/backend,readonly",
        "--mount",
        f"type=bind,source={cache},target=/home/interviewforge/.cache/huggingface,readonly",
        "interviewforge-stage8b1-voice-repro-b",
    )
    docker("network", "connect", "interviewforge-local-live-db", API)
    docker("start", API)
    for _ in range(40):
        result = docker(
            "exec",
            API,
            "python",
            "-c",
            "import json,urllib.request;"
            "r=json.load(urllib.request.urlopen('http://127.0.0.1:8000/readiness'));"
            "assert r['ready'] and r['hosted']['budget_admission']=='available';"
            "print(json.dumps(r))",
            check=False,
        )
        if result.returncode == 0:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("Repaired API readiness failed")
    nginx = PRIVATE / "frontend.conf"
    nginx.write_text(
        nginx.read_text().replace("backend-live:8000", "backend-live-repaired:8000"),
        encoding="utf-8",
    )
    docker("exec", WEB, "nginx", "-t")
    docker("exec", WEB, "nginx", "-s", "reload")
    with SessionLocal() as db:
        row = db.get(InferenceBudget, "application")
        assert counters == (row.requests, row.tokens, row.micro_usd)
        after = [
            (r.id, r.state, r.tokens, r.micro_usd, r.reason)
            for r in db.scalars(select(InferenceReservation))
        ]
        assert after == holds
    evidence = dict(
        counters_unchanged=True,
        reservations_unchanged=True,
        requests=counters[0],
        tokens=counters[1],
        micro_usd=counters[2],
        global_slots=2,
        candidate_slots=2,
        unknown_slots=1,
        available_slots=1,
        configured_timeout_seconds=45,
        operation_deadline_seconds=60,
        before_policy_hash=old_hash,
        after_policy_hash=new_hash,
        old_api_stopped_not_removed=True,
        new_api=API,
        readiness=json.loads(result.stdout),
    )
    (ROOT / "docs/verification/stage8b1/local-live-recovery.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )
    print(json.dumps(evidence))


if __name__ == "__main__":
    main()

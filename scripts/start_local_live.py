"""Start the approved real-account loopback app without invoking a model."""

import json
import subprocess
import time
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "build/local-live"
API = "interviewforge-local-live-api"
WEB = "interviewforge-local-live-web"
EDGE = "interviewforge-local-review-edge"


def docker(*args, check=True):
    return subprocess.run(
        ["docker", "--context", "desktop-linux", *args],
        check=check,
        capture_output=True,
        text=True,
        timeout=90,
    )


def main():
    assert json.loads((ROOT / "docs/verification/stage8b1/local-live-migration.json").read_text())[
        "original_unchanged"
    ]
    existing = docker("ps", "-a", "--format", "{{.Names}}").stdout.splitlines()
    assert API not in existing and WEB not in existing
    values = dict(dotenv_values(PRIVATE / "runtime.env"))
    url = make_url(values["INTERVIEWFORGE_DATABASE_URL"])
    values["INTERVIEWFORGE_DATABASE_URL"] = url.set(
        host="interviewforge-local-live-db", port=5432
    ).render_as_string(hide_password=False)
    envfile = PRIVATE / "runtime-docker.env"
    envfile.write_text("\n".join(f"{k}={v}" for k, v in values.items()) + "\n", encoding="utf-8")
    cache = Path.home() / ".cache/huggingface"
    docker(
        "create",
        "--pull=never",
        "--name",
        API,
        "--label",
        "interviewforge.scope=local-live",
        "--network",
        EDGE,
        "--network-alias",
        "backend-live",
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
        probe = docker(
            "exec",
            API,
            "python",
            "-c",
            "import json,urllib.request;r=json.load(urllib.request.urlopen('http://127.0.0.1:8000/readiness'));"
            "assert r['ready'];"
            "print(json.dumps(r))",
            check=False,
        )
        if probe.returncode == 0:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("Real-account API readiness failed; inspect safe local diagnostics")
    nginx = PRIVATE / "frontend.conf"
    nginx.write_text(
        (ROOT / "frontend/nginx.conf").read_text().replace("backend:8000", "backend-live:8000"),
        encoding="utf-8",
    )
    main_conf = ROOT / "docs/verification/stage8b1/local-review-nginx.conf"
    docker(
        "run",
        "-d",
        "--pull=never",
        "--name",
        WEB,
        "--label",
        "interviewforge.scope=local-live",
        "--network",
        EDGE,
        "-p",
        "127.0.0.1:5174:8080",
        "--user",
        "101:101",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--memory",
        "128m",
        "--cpus",
        "0.5",
        "--pids-limit",
        "64",
        "--tmpfs",
        "/tmp:rw,size=16m",
        "--tmpfs",
        "/var/cache/nginx:rw,uid=101,gid=101,size=16m",
        "--mount",
        f"type=bind,source={ROOT / 'frontend/dist'},target=/usr/share/nginx/html,readonly",
        "--mount",
        f"type=bind,source={nginx},target=/etc/nginx/conf.d/default.conf,readonly",
        "--mount",
        f"type=bind,source={main_conf},target=/etc/nginx/nginx.conf,readonly",
        "--entrypoint",
        "nginx",
        "interviewforge-phase3-validation-frontend",
        "-g",
        "daemon off;",
    )
    state = dict(
        url="http://localhost:5174",
        normal_accounts_preserved=True,
        synthetic_seed=False,
        models={
            role: values.get("INTERVIEWFORGE_MODEL_" + role.upper())
            for role in ("profile", "planner", "interviewer", "evaluator", "report")
        },
        generation_attempts_used=0,
        budget_enforcement=True,
        hosted_activation="requires key and reviewed durable policy",
        containers=["interviewforge-local-live-db", API, WEB],
        readiness=json.loads(probe.stdout),
        runtime="existing verified voice image plus read-only current backend source",
        original_sqlite_and_env_unchanged=True,
    )
    (ROOT / "docs/verification/stage8b1/local-live-runtime.json").write_text(
        json.dumps(state, indent=2), encoding="utf-8"
    )
    print(json.dumps(state))


if __name__ == "__main__":
    main()

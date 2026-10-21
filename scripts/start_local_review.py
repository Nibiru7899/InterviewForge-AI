"""Start an isolated user-review app with synthetic persistence and no hosted access."""

import json
import subprocess
import tempfile
import time
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]
NETWORK = "interviewforge-local-review"
DB = "interviewforge-local-review-db"
API = "interviewforge-local-review-api"
WEB = "interviewforge-local-review-web"


def docker(*args, check=True):
    return subprocess.run(
        ["docker", "--context", "desktop-linux", *args],
        check=check, capture_output=True, text=True, timeout=90,
    )


def main():
    assert (ROOT / "frontend/dist/index.html").is_file()
    cache = Path.home() / ".cache/huggingface"
    assert (cache / "hub/models--Systran--faster-whisper-base.en").is_dir()
    existing = docker("ps", "-a", "--format", "{{.Names}}").stdout.splitlines()
    assert not set((DB, API, WEB)) & set(existing), "Review containers already exist"
    docker("network", "create", "--internal", "--label", "interviewforge.scope=local-review", NETWORK)
    edge = NETWORK + "-edge"
    docker("network", "create", "--label", "interviewforge.scope=local-review", edge)
    docker(
        "run", "-d", "--pull=never", "--name", DB,
        "--label", "interviewforge.scope=local-review", "--network", NETWORK,
        "--network-alias", "review-db", "--memory", "512m", "--cpus", "1",
        "--pids-limit", "128", "--tmpfs", "/var/lib/postgresql/data:rw,size=512m",
        "-e", "POSTGRES_USER=review_synthetic", "-e", "POSTGRES_PASSWORD=review-synthetic-only",
        "-e", "POSTGRES_DB=review_synthetic", "postgres:16-alpine",
        "-c", "max_connections=20", "-c", "shared_buffers=16MB", "-c", "max_wal_size=64MB",
    )
    for _ in range(40):
        if docker("exec", DB, "pg_isready", "-U", "review_synthetic", check=False).returncode == 0:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("Synthetic PostgreSQL not ready")
    with tempfile.TemporaryDirectory(prefix="review-", dir=ROOT / "docs/verification/stage8b1") as temp:
        env = Path(temp) / "synthetic.env"
        env.write_text("\n".join([
            "INTERVIEWFORGE_ENVIRONMENT=production",
            "INTERVIEWFORGE_DATABASE_URL=postgresql+psycopg://review_synthetic:review-synthetic-only@review-db:5432/review_synthetic",
            "INTERVIEWFORGE_FERNET_KEY=" + Fernet.generate_key().decode(),
            "INTERVIEWFORGE_SESSION_SECRET=local-synthetic-review-secret-more-than-32-characters",
            'INTERVIEWFORGE_ALLOWED_HOSTS=["localhost","127.0.0.1","backend"]',
            "INTERVIEWFORGE_DEEPSEEK_API_KEY=", "INTERVIEWFORGE_INFERENCE_BUDGET_REQUESTS=0",
            "INTERVIEWFORGE_ASR_ENGINE=faster-whisper", "INTERVIEWFORGE_ASR_MODEL=base.en",
            "INTERVIEWFORGE_ASR_MEMORY_LIMIT_MB=1024", "PYTHONPATH=/app/backend",
            "OMP_NUM_THREADS=1", "OPENBLAS_NUM_THREADS=1", "MKL_NUM_THREADS=1",
        ]) + "\n", encoding="utf-8")
        limits = [
            "--pull=never", "--network", NETWORK, "--read-only", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp:rw,size=64m",
            "--memory", "2g", "--cpus", "1", "--pids-limit", "128", "--env-file", str(env),
            "--mount", f"type=bind,source={cache},target=/home/interviewforge/.cache/huggingface,readonly",
        ]
        image = "interviewforge-stage8b1-voice-repro-b"
        migration = docker("run", "--rm", *limits, image, "alembic", "upgrade", "head")
        assert migration.returncode == 0
        docker("run", "-d", "--name", API, "--label", "interviewforge.scope=local-review",
               "--network-alias", "backend", *limits, image)
    for _ in range(40):
        result = docker("exec", API, "python", "-c",
                        "import json,urllib.request; r=json.load(urllib.request.urlopen("
                        "'http://127.0.0.1:8000/readiness')); assert r['ready'];print(json.dumps(r))",
                        check=False)
        if result.returncode == 0:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("Local review API not ready")
    main_config = ROOT / "docs/verification/stage8b1/local-review-nginx.conf"
    assert main_config.is_file()
    docker(
        "create", "--pull=never", "--name", WEB,
        "--label", "interviewforge.scope=local-review", "--network", edge,
        "--user", "101:101",
        "-p", "127.0.0.1:5173:8080", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true", "--memory", "128m", "--cpus", "0.5",
        "--pids-limit", "64", "--tmpfs", "/tmp:rw,size=16m",
        "--tmpfs", "/var/cache/nginx:rw,uid=101,gid=101,size=16m",
        "--mount", f"type=bind,source={ROOT / 'frontend/dist'},target=/usr/share/nginx/html,readonly",
        "--mount", f"type=bind,source={ROOT / 'frontend/nginx.conf'},target=/etc/nginx/conf.d/default.conf,readonly",
        "--mount", f"type=bind,source={main_config},target=/etc/nginx/nginx.conf,readonly",
        "--entrypoint", "nginx", "interviewforge-phase3-validation-frontend", "-g", "daemon off;",
    )
    docker("network", "connect", NETWORK, WEB)
    docker("start", WEB)
    state = dict(url="http://localhost:5173", containers=[DB, API, WEB],
                 hosted_disabled=True, synthetic_database=True,
                 note="Fresh account required. Database is tmpfs; stopping DB loses review data.",
                 readiness=json.loads(result.stdout))
    (ROOT / "docs/verification/stage8b1/local-review.json").write_text(
        json.dumps(state, indent=2), encoding="utf-8"
    )
    print(json.dumps(state))


if __name__ == "__main__":
    main()

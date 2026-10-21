"""Opt-in LIVE evaluator calibration (paid, about $0.003 per call).

Run inside the API container so it uses the real adapter, ledger and consent:
  docker exec -i <api> sh -c 'cat > /tmp/calib_cases.json' \
    < backend/app/evals/fixtures/evaluator_calibration.json
  docker exec -i -e PYTHONPATH=/app/backend <api> python - <label> <repeats> \
    [levels] < scripts/calibrate_evaluator.py
Prints each case's aggregate score against its expected band and an IN BAND total.
"""

import json
import sys
import time
from types import SimpleNamespace

from app.agents.contracts import EvaluatorOutput
from app.agents.provider import get_agent_adapter, owned_adapter
from app.agents.services import evaluate_answer
from app.application.interviews import _normalize_evaluation
from app.assessment.questions import RubricCriterion
from app.infrastructure.database import SessionLocal
from sqlalchemy import select

SP = "/tmp/calib"
label = sys.argv[1]
repeats = int(sys.argv[2])
levels = sys.argv[3] if len(sys.argv) > 3 else "ABCDEF"
cases = json.load(open("/tmp/calib_cases.json"))
with SessionLocal() as db:
    from app.infrastructure.models import Consent

    uid = db.scalar(select(Consent.user_id).where(Consent.hosted_processing))
adapter = owned_adapter(get_agent_adapter(), uid, f"calib:{label}:{time.time()}")
rows = []
for case in cases:
    if case["level"] not in levels:
        continue
    q = SimpleNamespace(
        rubric=[
            RubricCriterion(id=r["id"], weight=r["weight"], description=r["description"])
            for r in case["rubric"]
        ]
    )
    rubric_json = json.dumps(
        [{"id": r["id"], "description": r["description"]} for r in case["rubric"]]
    )
    for rep in range(repeats):
        t0 = time.time()
        r = evaluate_answer(
            adapter, case["question"], case["answer"], rubric_json, "[]", "", "[]", "{}"
        )
        row = {
            "id": case["id"],
            "level": case["level"],
            "rep": rep,
            "outcome": r.outcome,
            "failure": r.failure_code,
            "secs": round(time.time() - t0, 1),
            "band": case["band"],
        }
        out = r.payload
        if isinstance(out, EvaluatorOutput):
            norm = _normalize_evaluation(out, q, case["answer"])
            row["normalized"] = norm is not None
            use = norm or out
            weights = {x["id"]: x["weight"] for x in case["rubric"]}
            obs = [c for c in use.criteria if c.score is not None]
            row["criteria"] = {
                c.criterion_id: [c.evidence_status, None if c.score is None else round(c.score, 2)]
                for c in use.criteria
            }
            row["reliability"] = use.reliability
            if obs:
                ow = sum(weights[c.criterion_id] for c in obs)
                row["agg"] = round(sum(c.score * weights[c.criterion_id] for c in obs) / ow, 3)
                row["coverage"] = round(ow / sum(weights.values()), 2)
            else:
                row["agg"] = None
                row["coverage"] = 0
        rows.append(row)
json.dump(rows, open(f"/tmp/calib_{label}.json", "w"))


def lo(b):
    return b[0]


inband = 0
total = 0
for row in rows:
    total += 1
    low_cov = row.get("coverage", 0) < 0.6 and row["level"] in "CDEF"
    ok = (
        (row.get("agg") is None and row["band"][0] <= 0.15)
        or low_cov
        or (row.get("agg") is not None and row["band"][0] <= row["agg"] <= row["band"][1])
    )
    inband += ok
    print(
        row["id"],
        row["rep"],
        "agg",
        row.get("agg"),
        "cov",
        row.get("coverage"),
        "rel",
        row.get("reliability"),
        "OK" if ok else "MISS",
        {k: v[1] for k, v in row.get("criteria", {}).items()},
        row["failure"] or "",
        row["secs"],
    )
print("IN BAND", inband, "/", total)

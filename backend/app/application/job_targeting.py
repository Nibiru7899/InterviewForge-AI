"""Inspectable local JD mapping. Unmapped text is not invented competency evidence."""

import hashlib
import json
import re
from typing import cast

from app.roles.catalog import RoleDefinition
from app.roles.topics import topics_for


def map_job_description(text: str, role: RoleDefinition) -> dict[str, object]:
    requirements: list[dict[str, object]] = []
    responsibilities: list[str] = []
    technologies: set[str] = set()
    weights: dict[str, float] = {}
    # Headings can occur on the same line. Retain their scope across subsequent
    # bullets, and map individual comma-separated requirements independently.
    segmented = re.sub(
        r"\b(required|preferred|must have|nice to have|bonus|requirements|qualifications)\s*:",
        r"\n\1:\n",
        text,
        flags=re.I,
    )
    scope = "ambiguous"
    for line in re.split(r"[\n;,]+", segmented):
        line = line.strip(" •-\t")
        if not line:
            continue
        if re.fullmatch(r"(?:required|must have|requirements|qualifications):", line, re.I):
            scope = "required"
            continue
        if re.fullmatch(r"(?:preferred|nice to have|bonus):", line, re.I):
            scope = "preferred"
            continue
        if re.search(
            r"\b(design|build|develop|maintain|deploy|monitor|implement|support)\b", line, re.I
        ):
            responsibilities.append(line[:1000])
        kind = (
            "contextual"
            if re.search(r"\b(we use|our stack|our team|our company|about us)\b", line, re.I)
            else "preferred"
            if re.search(r"\b(preferred|nice to have|bonus|desirable)\b", line, re.I)
            else "required"
            if re.search(r"\b(must|required|essential)\b", line, re.I)
            else scope
        )
        if re.search(r"\b(may|might|possibly|or equivalent)\b", line, re.I):
            kind = "ambiguous"
        matches = []
        for competency in role.competencies:
            topic_ids = [
                topic.id
                for topic in topics_for(competency.id)
                if any(
                    re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", line, re.I)
                    for alias in (topic.name, *topic.aliases)
                )
            ]
            if topic_ids:
                matches.extend(topic_ids)
                if kind in {"required", "preferred"}:
                    weights[competency.id] = max(
                        weights.get(competency.id, 1.0), 1.15 if kind == "preferred" else 1.35
                    )
            for topic in topics_for(competency.id):
                technologies.update(
                    alias
                    for alias in topic.aliases
                    if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", line, re.I)
                )
        requirements.append(
            {
                "text": line[:1000],
                "kind": kind,
                "disposition": "mapped" if matches else "unmapped",
                "topic_ids": matches,
                "mapped": bool(matches),
            }
        )
    depths: dict[str, str] = {}
    for item in requirements:
        if item["kind"] in {"required", "preferred"}:
            for topic_id in cast(list[str], item["topic_ids"]):
                if item["kind"] == "required" or topic_id not in depths:
                    depths[topic_id] = "application" if item["kind"] == "required" else "mechanism"
    snapshot: dict[str, object] = {
        "version": "jd.v2",
        "requirements": requirements[:100],
        "multipliers": weights,
        "required_topic_ids": sorted(
            {
                topic
                for item in requirements
                if item["kind"] == "required"
                for topic in cast(list[str], item["topic_ids"])
            }
        ),
        "preferred_topic_ids": sorted(
            {
                topic
                for item in requirements
                if item["kind"] == "preferred"
                for topic in cast(list[str], item["topic_ids"])
            }
        ),
        "responsibilities": responsibilities[:100],
        "recognized_terms": sorted(technologies),
        "seniority": re.findall(r"\b(?:junior|senior|lead|entry.level|\d+\+? years)\b", text, re.I),
        "limitations": [item["text"] for item in requirements if not item["mapped"]][:100],
        "method": "Candidate-reviewed keyword mapping; no mastery inference.",
        "target_depths": depths,
    }
    snapshot["digest"] = hashlib.sha256(
        json.dumps({"role_id": role.id, "text": text, "mapping": snapshot}, sort_keys=True).encode()
    ).hexdigest()
    return snapshot

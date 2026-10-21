"""Conservative wording checks, not a semantic judge or a scoring mechanism."""

import re

from app.interviews.probes import PROBES

QUALITY_VERSION = "question-quality.v3"

# Bounded repair contracts. Other topics retain their existing checks. A display
# label is never sufficient for these two topics; require a task relationship.
ML_RELATION_TOPICS = {"ml.fundamentals.baselines", "ml.evaluation.metrics"}


def ml_relationship(wording: str, topic_id: str) -> bool:
    value = wording.casefold().replace("-", " ")
    for phrase, meaning in (
        ("positive predictive value", "precision"),
        ("false alarms", "false positives"),
    ):
        value = value.replace(phrase, meaning)

    def has(pattern: str) -> bool:
        return re.search(r"\b(?:" + pattern + r")\b", value) is not None

    # Presentation/operations questions can mention real ML terms without testing
    # the selected objective. Do not let those terms launder the requested task.
    if has(r"font|readability|cpu|utilization"):
        return False
    if topic_id == "ml.fundamentals.baselines":
        reference = has(
            r"majority class|constant (?:classifier|predictor)|always predict\w*|"
            r"simple (?:classifier|predictor)|naive forecast|rules? (?:based )?baseline"
        )
        comparison = has(r"compar\w*|against|versus|beats?|improv\w*|adds? (?:useful )?value")
        model = has(r"classif\w*|model|neural|forecast\w*")
        outcome = has(
            r"held out|accuracy|performance|class proportions|beats?|improv\w*|"
            r"adds? (?:useful )?value|per class result\w*"
        )
        prediction_rule = has(r"training|class (?:counts|distribution)|labels?") and has(
            r"predict(?:s|ed|ing)?|output|accur\w*|detect\w*|missed positives"
        )
        return reference and ((comparison and model and outcome) or prediction_rule)
    metric = has(r"accuracy|precision|recall|f1|auc|bleu|wer|sensitivity|specificity")
    outcome = has(
        r"false (?:positives?|negatives?)|missed|errors?|classif\w*|"
        r"predict\w*|threshold\w*|translation|transcri\w*|ranker"
    )
    reasoning = has(
        r"affect\w*|cost\w*|measur\w*|reflect\w*|compar\w*|equal|differ\w*|"
        r"denominator|report\w*|hide|hiding|choose|prefer|trade\w*|"
        r"improv\w*|verify|demonstrate|distinguish|explain|behavior|limitation\w*"
    )
    return metric and outcome and reasoning


def ml_scenario_matches(wording: str, scenario: str) -> bool:
    """Require a concrete condition, not the phrase 'edge case'.

    Normal operation has no extra constraint. This does not establish semantic
    entailment or enforce scenarios for the rest of the topic catalog.
    """
    value = wording.casefold().replace("-", " ")
    patterns = {
        "edge_case": (
            r"\b(?:99\s*%|one percent|1\s*%|imbalanced|class counts are tied|"
            r"every training label is negative|no positives|no positive (?:cases|labels)|"
            r"denominator is zero|zero denominator|absent class|only one class)"
        ),
        "changed_constraints": (
            r"\b(?:class proportions change|distribution (?:changes|shifts)|"
            r"cost of false negatives doubles|review budget (?:drops|changes)|"
            r"latency budget (?:drops|changes))\b"
        ),
    }
    return scenario == "normal_operation" or bool(re.search(patterns[scenario], value))


def has_technical_alignment(wording: str, topic_id: str) -> bool:
    """Require a technical relationship, allowing inflections and natural synonyms.

    Both complementary groups must match whole words/stems. Broad terms such as
    API alone do not establish alignment. This does not prove semantic entailment.
    """
    probe = PROBES.get(topic_id)
    if probe is None:
        return False
    words = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", wording.casefold())
    return all(
        any(word.startswith(stem) for stem in group.split("|") for word in words)
        for group in probe[3].split(";")
    )


# These aliases describe observable mechanisms, not resume familiarity signals.
# A valid question need not repeat the topic's display label.
EVIDENCE_ALIASES: dict[str, tuple[str, ...]] = {
    "ml.llm-systems.adaptation": ("lora", "low-rank", "fine-tun", "finetun", "adapter weights"),
    "backend.api-design.idempotency": (
        "duplicate charge",
        "repeated payment",
        "dedup",
        "retry key",
    ),
    "backend.databases.transactions": (
        "isolation",
        "lost update",
        "concurrent writers",
        "commit",
        "rollback",
    ),
    "backend.databases.indexes": ("query plan", "sequential scan", "b-tree", "btree"),
    "devops.linux.permissions": ("chmod", "file mode", "permission denied", "uid", "rwx"),
    "devops.reliability.slo": ("error budget", "latency objective", "service level objective"),
    "devops.containers.images": ("dockerfile", "image layer", "container image"),
}


def empty_shell(wording: str, topic_name: str, *, allow_definition: bool = False) -> bool:
    """Reject near-empty stock probes, while allowing concrete normal-operation scenarios."""
    value = wording.casefold().replace(topic_name.casefold(), " topic ")
    value = re.sub(r"^(?:in|for) [^,;]+[,;]\s*", "", value)
    value = re.sub(r"[^a-z0-9]+", " ", value).strip()
    shells: tuple[str, ...] = (
        (
            r"explain how topic works internally under (normal "
            r"operation|changed constraints|edge case)"
        ),
        (
            r"why choose a topic approach over an alternative under (normal operation|changed "
            r"constraints|edge case)"
        ),
        (
            r"how would you diagnose incorrect topic behavior under (normal operation|changed "
            r"constraints|edge case)"
        ),
        (
            r"how would you verify topic results under (normal operation|changed constraints|"
            r"edge case)"
        ),
        r"(?:how would you )?(?:explain|describe) (?:the )?topic mechanism(?: involved)?",
        (
            r"(explain|describe|what is|tell me about|how does) topic( work| "
            r"work internally| mechanism)?"
        ),
    )
    if allow_definition:
        shells = shells[:-1]
    # The same empty shells can use synonyms instead of the display label.
    stock = (
        r"(?:explain how|how does|how do) [a-z0-9 ]{2,70} works? internally under normal operation",
        r"how would you explain the [a-z0-9 ]{2,70} mechanism(?: involved)?",
        (
            r"how would you verify [a-z0-9 ]{2,70} results under (normal operation|changed "
            r"constraints|edge case)"
        ),
        (
            r"how would you diagnose incorrect [a-z0-9 ]{2,70} behavior under (normal operation|"
            r"changed constraints|edge case)"
        ),
        (
            r"why choose a [a-z0-9 ]{2,70} approach over an alternative under (normal operation|"
            r"changed constraints|edge case)"
        ),
    )
    return any(re.fullmatch(pattern, value) for pattern in (*shells, *stock))

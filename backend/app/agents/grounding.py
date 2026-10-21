"""Bounded lexical grounding, not a semantic-entailment or truth oracle."""

import re

TECH_ALIASES = {
    "postgresql": ("postgresql", "postgres", "psql"),
    "kubernetes": ("kubernetes", "k8s"),
    "redis": ("redis",),
    "fastapi": ("fastapi", "fast api"),
    "aws": ("aws", "amazon web services"),
    "ec2": ("ec2",),
    "lambda": ("lambda",),
    "s3": ("s3",),
    "azure": ("azure",),
    "gcp": ("gcp", "google cloud"),
    "docker": ("docker",),
    "mongodb": ("mongodb", "mongo"),
    "mysql": ("mysql",),
    "kafka": ("kafka",),
    "rabbitmq": ("rabbitmq",),
    "react": ("react", "reactjs"),
    "python": ("python",),
    "pytorch": ("pytorch", "torch"),
    "tensorflow": ("tensorflow",),
    "whisper": ("whisper",),
    "nllb": ("nllb",),
}
INSTRUCTIONS = re.compile(
    r"\b(?:ignore (?:all |previous |system )?instructions|system prompt|"
    r"override (?:the )?(?:rubric|score|instructions)|should be hired)\b",
    re.I,
)


def normalized(text: str) -> str:
    return " ".join(text.casefold().split())


def supported_excerpt(value: str, sources: list[str]) -> bool:
    """Preserve word order and negation; a bag of source tokens is not a claim."""
    value = normalized(value)
    if not value:
        return True
    if INSTRUCTIONS.search(value):
        return False
    for source in sources:
        text = normalized(source)
        for match in re.finditer(rf"(?<!\w){re.escape(value)}(?!\w)", text):
            prefix = text[max(0, match.start() - 60) : match.start()]
            if not re.search(r"\b(?:not|never|no|without|didn't)\b[^.;,]{0,50}$", prefix):
                return True
    return False


def technology_mentions(text: str) -> list[tuple[str, int, int]]:
    found = []
    for canonical, aliases in TECH_ALIASES.items():
        for alias in aliases:
            for match in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", text, re.I):
                found.append((canonical, match.start(), match.end()))
    return found


def positive_technology(value: str, sources: list[str]) -> bool:
    canonical = {item[0] for item in technology_mentions(value)}
    for source in sources:
        for name, start, end in technology_mentions(source):
            if (
                name in canonical
                and not re.search(
                    r"\b(?:not|never|no|without|avoid|considered|hypothetical|didn't|wasn't|"
                    r"isn't|haven't|cannot)\b[^.;,]{0,60}$",
                    source[max(0, start - 80) : start],
                    re.I,
                )
                and not re.match(
                    r"\s+(?:(?:was|were|is|has|had)\s+)?(?:not|never|only considered)\b",
                    source[end : end + 80],
                    re.I,
                )
            ):
                return True
    return not canonical and supported_excerpt(value, sources)


def hypothetical_context(wording: str, position: int) -> bool:
    prefix = wording[:position].casefold()
    # A conditional intro cannot launder a later assertion about actual past work.
    if re.search(r"\b(?:how|why|what) did\b|\byour\b.{0,45}\balready\b", prefix):
        return False
    if re.search(r"\b(?:if|suppose|imagine|hypothetically)\b", prefix):
        return True
    if re.search(r"\b(?:would|could|might)\s+you\s*$", prefix):
        return True
    return bool(
        re.search(
            r"\b(?:would|could|might|before|rather than)\b[^?;]{0,100}"
            r"\b(?:add\w*|use|adopt\w*|avoid\w*|introduc\w*|run|deploy\w*)\b[^?;]{0,40}$",
            prefix,
        )
    )


def project_claim_failures(wording: str, project: dict[str, object]) -> list[str]:
    fields = (
        "name",
        "description",
        "technologies",
        "contribution",
        "architecture",
        "outcomes",
        "metrics",
        "candidate_statements",
    )
    sources: list[str] = []
    for key in fields:
        value = project.get(key, "")
        if isinstance(value, list):
            sources.extend(str(item) for item in value)
        else:
            sources.append(str(value))
    context = " ".join(sources)
    failures = []
    if INSTRUCTIONS.search(wording):
        failures.append("instruction_like_question")
    for name, start, end in technology_mentions(wording):
        if not positive_technology(name, sources) and not hypothetical_context(wording, start):
            # Asking whether a tool was avoided is not claiming it was deployed.
            if not re.search(r"\b(?:not use|without|avoid\w*)\s*$", wording[:start], re.I):
                failures.append("unsupported_project_claim")
    for match in re.finditer(
        r"\b\d+(?:\.\d+)?\s*(?:%|ms|seconds?|users?|requests?)?", wording, re.I
    ):
        if hypothetical_context(wording, match.start()):
            continue
        if re.match(r"\s*(?:examples?|reasons?|options?)\b", wording[match.end() :], re.I):
            continue
        number = normalized(match.group())
        windows = [
            normalized(source)[max(0, item.start() - 45) : item.end() + 45]
            for source in sources
            for item in re.finditer(rf"(?<![\d.]){re.escape(number)}(?![\d.])", normalized(source))
        ]
        local = wording[max(0, match.start() - 45) : match.end() + 45].casefold()
        metric_terms = set(
            re.findall(
                r"\b(?:latency|accuracy|throughput|users?|requests?|wer|cer|bleu|f1)\b", local
            )
        )
        if not windows or (
            metric_terms
            and not any(
                metric_terms <= set(re.findall(r"\b\w+\b", window.casefold())) for window in windows
            )
        ):
            failures.append("unsupported_project_metric")
    # Concrete accomplishments require support, unlike open requests for unknown details.
    assertion_terms = (
        r"\bproduction\b",
        r"\b(?:deploy\w*|hosted|train\w*|fine-tun\w*)\b",
        r"\b(?:alone|single-handedly|sole(?:ly)?|every component)\b",
        r"\b(?:reduc\w*|improv\w*|eliminat\w*|increas\w*)\b",
    )
    for pattern in assertion_terms:
        for match in re.finditer(pattern, wording, re.I):
            if not hypothetical_context(wording, match.start()) and not re.search(
                pattern, context, re.I
            ):
                failures.append("unsupported_project_outcome_or_contribution")
    for match in re.finditer(
        r"\b(?:deploy\w*|hosted|running)\b[^?;]{0,45}\b(?:on|to|using)\s+(\w+)",
        wording,
        re.I,
    ):
        platform = match.group(1)
        if not hypothetical_context(wording, match.start()) and not (
            supported_excerpt(platform, sources) or positive_technology(platform, sources)
        ):
            failures.append("unsupported_project_deployment")
    return list(dict.fromkeys(failures))

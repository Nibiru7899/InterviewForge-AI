"""Offline checks for the explicit DeepSeek model-list preflight; never inference."""

from typing import Any

SUPPORTED_MODELS = frozenset({"deepseek-flash", "deepseek-v4-pro"})


def validate_model(
    model_id: str,
    catalog: dict[str, Any],
    endpoints: dict[str, Any] | None = None,
    *,
    strict: bool,
) -> list[str]:
    """Model-list presence is availability metadata, not price/billing certification.

    ``strict`` is retained for the two existing JSON-contract callers. All current
    supported DeepSeek models provide JSON output; local schema validation remains
    mandatory, including when a model appears in this list.
    """
    failures = []
    if model_id not in SUPPORTED_MODELS:
        failures.append("unsupported_deepseek_model")
    if not any(
        isinstance(model, dict) and model.get("id") == model_id for model in catalog.get("data", [])
    ):
        failures.append("model_absent_from_catalog")
    if endpoints:
        failures.append("unexpected_provider_endpoint_metadata")
    return failures

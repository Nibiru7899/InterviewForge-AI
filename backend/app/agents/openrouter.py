import json
import time
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings


class AgentRole(StrEnum):
    PROFILE = "profile"
    PLANNER = "planner"
    INTERVIEWER = "interviewer"
    EVALUATOR = "evaluator"
    REPORT = "report"


@dataclass(frozen=True)
class InvocationResult:
    payload: BaseModel | None
    model_id: str
    outcome: str
    failure_code: str | None
    latency_ms: int | None


class AgentAdapter(Protocol):
    def invoke(
        self,
        role: AgentRole,
        system_prompt: str,
        user_prompt: str,
        output_type: type[BaseModel],
        strict_schema: bool,
    ) -> InvocationResult: ...


CAPABILITIES = {
    AgentRole.PROFILE: {"format": "json", "repair": True},
    AgentRole.PLANNER: {"format": "json_schema", "repair": False},
    AgentRole.INTERVIEWER: {"format": "text", "repair": False},
    AgentRole.EVALUATOR: {"format": "json_schema", "repair": False},
    AgentRole.REPORT: {"format": "json", "repair": True},
}


def model_readiness() -> dict[str, object]:
    settings = get_settings()
    return {
        "configured": bool(settings.openrouter_api_key),
        "agents": {role.value: {"ready": True, **CAPABILITIES[role]} for role in AgentRole},
    }


def configured_model(role: AgentRole) -> str:
    settings = get_settings()
    return {
        AgentRole.PROFILE: settings.model_profile,
        AgentRole.PLANNER: settings.model_planner,
        AgentRole.INTERVIEWER: settings.model_interviewer,
        AgentRole.EVALUATOR: settings.model_evaluator,
        AgentRole.REPORT: settings.model_report,
    }[role]


class OpenRouterAdapter:
    def invoke(
        self,
        role: AgentRole,
        system_prompt: str,
        user_prompt: str,
        output_type: type[BaseModel],
        strict_schema: bool,
    ) -> InvocationResult:
        settings = get_settings()
        model_id = configured_model(role)
        if not settings.openrouter_api_key:
            return InvocationResult(None, model_id, "fallback", "missing_api_key", None)
        body: dict[str, object] = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.25 if role is AgentRole.INTERVIEWER else 0.1,
            "stream": False,
        }
        if strict_schema:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": output_type.__name__,
                    "strict": True,
                    "schema": output_type.model_json_schema(),
                },
            }
            body["provider"] = {"require_parameters": True}
        elif role in {AgentRole.PROFILE, AgentRole.REPORT}:
            # Gemma can return JSON, but its provider does not enforce a schema.
            body["response_format"] = {"type": "json_object"}
        started = time.perf_counter()
        try:
            response = httpx.post(
                f"{settings.openrouter_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                json=body,
                timeout=20.0,
            )
            if response.status_code == 400 and role in {AgentRole.PROFILE, AgentRole.REPORT}:
                # Some free providers advertise JSON mode but reject response_format at runtime.
                body.pop("response_format", None)
                response = httpx.post(
                    f"{settings.openrouter_base_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                    json=body,
                    timeout=20.0,
                )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            try:
                payload = output_type.model_validate_json(content)
            except ValidationError:
                if role is AgentRole.INTERVIEWER and content.strip():
                    payload = output_type(question=content.strip())
                else:
                    repaired = _extract_json_object(content)
                    if repaired is None:
                        raise
                    payload = output_type.model_validate(repaired)
            return InvocationResult(
                payload, model_id, "success", None, int((time.perf_counter() - started) * 1000)
            )
        except httpx.TimeoutException:
            failure_code = "timeout"
        except httpx.HTTPStatusError as error:
            failure_code = (
                "rate_limited"
                if error.response.status_code == 429
                else "model_unavailable"
                if error.response.status_code in {404, 410, 502, 503}
                else "provider_rejected"
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError):
            failure_code = "invalid_output"
        return InvocationResult(
            None,
            model_id,
            "fallback",
            failure_code,
            int((time.perf_counter() - started) * 1000),
        )


def parse_non_strict_json(content: str, output_type: type[BaseModel]) -> BaseModel | None:
    try:
        return output_type.model_validate(json.loads(content))
    except (ValidationError, ValueError, TypeError):
        return None


def _extract_json_object(content: str) -> dict[str, object] | None:
    start = content.find("{")
    end = content.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(content[start : end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None

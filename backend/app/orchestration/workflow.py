import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from contextvars import copy_context
from dataclasses import replace
from hashlib import sha256
from threading import BoundedSemaphore
from typing import Any, TypedDict, cast

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from app.agents.deepseek import (
    AgentAdapter,
    AgentRole,
    DeepSeekAdapter,
    InvocationResult,
    configured_model,
    deadline_seconds,
)
from app.agents.telemetry import AttemptJournal, journal


class WorkflowState(TypedDict):
    agent: str
    result: InvocationResult | None


# Only pure transports run here: late calls cannot write assessment state.
_transports = ThreadPoolExecutor(max_workers=8, thread_name_prefix="agent-transport")
_transport_slots = BoundedSemaphore(16)


def _node(state: WorkflowState, config: RunnableConfig) -> dict[str, InvocationResult]:
    started = time.perf_counter()
    call = config["configurable"]["invoke"]
    role = AgentRole(state["agent"])
    if deadline_seconds(role) <= 0 or not _transport_slots.acquire(blocking=False):
        return {
            "result": InvocationResult(
                None, configured_model(role), "fallback", "transport_busy", 0, request_count=0
            )
        }
    try:
        future = _transports.submit(copy_context().run, call)
    except Exception:
        _transport_slots.release()
        raise
    future.add_done_callback(lambda _: _transport_slots.release())
    try:
        result = future.result(timeout=deadline_seconds(role))
    except TimeoutError:
        future.cancel()
        result = InvocationResult(
            None, configured_model(role), "fallback", "timeout", None, request_count=1
        )
    except Exception:
        # Provider exception strings may contain candidate content. Never retain them.
        result = InvocationResult(
            None, configured_model(role), "fallback", "transport_error", None, request_count=1
        )
    return {"result": replace(result, latency_ms=int((time.perf_counter() - started) * 1000))}


def build_workflow() -> Any:
    graph = StateGraph(WorkflowState)
    for role in AgentRole:
        graph.add_node(role.value, cast(Any, _node))
        graph.add_edge(role.value, END)
    graph.add_conditional_edges(START, lambda state: state["agent"])
    return graph.compile()


WORKFLOW = build_workflow()


def run_agent(
    adapter: AgentAdapter,
    role: AgentRole,
    system_prompt: str,
    user_prompt: str,
    output_type: type[BaseModel],
    strict_schema: bool,
) -> InvocationResult:
    # Prompt closures are runtime-only, never graph state or persisted traces.
    active_journal = AttemptJournal()
    token = journal.set(active_journal)
    try:
        return _run_agent(
            adapter, role, system_prompt, user_prompt, output_type, strict_schema, active_journal
        )
    finally:
        journal.reset(token)


def _run_agent(
    adapter: AgentAdapter,
    role: AgentRole,
    system_prompt: str,
    user_prompt: str,
    output_type: type[BaseModel],
    strict_schema: bool,
    active_journal: AttemptJournal,
) -> InvocationResult:
    result = WORKFLOW.invoke(
        {"agent": role.value, "result": None},
        config={
            "configurable": {
                "invoke": lambda: adapter.invoke(
                    role, system_prompt, user_prompt, output_type, strict_schema
                )
            }
        },
    )
    invocation = cast(InvocationResult, result["result"])
    attempts = active_journal.snapshot()
    # No invented HTTP attempts for custom/fake adapters. Their legacy request_count
    # remains adapter-reported; production attempts are observed at the HTTP boundary.
    return replace(
        invocation,
        prompt_version=f"{role.value}.s4v1.{sha256(system_prompt.encode()).hexdigest()[:12]}",
        prompt_characters=attempts[0].prompt_characters
        if attempts
        else len(system_prompt) + len(user_prompt),
        request_bytes=attempts[0].request_bytes if attempts else None,
        attempts=attempts,
        request_count=len(attempts)
        if isinstance(adapter, DeepSeekAdapter)
        else invocation.request_count,
    )

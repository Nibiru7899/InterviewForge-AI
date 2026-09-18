from collections.abc import Callable
from typing import Any, TypedDict, cast

from langgraph.graph import END, START, StateGraph


class WorkflowState(TypedDict):
    session_id: str
    phase: str
    turn_id: str | None
    visited: list[str]


def _visit(name: str) -> Callable[[WorkflowState], dict[str, list[str]]]:
    def node(state: WorkflowState) -> dict[str, list[str]]:
        relevant = {
            "setup": {"profile", "planner", "interviewer"},
            "answer": {"evaluator", "interviewer"},
            "report": {"report"},
        }
        visited = [*state["visited"]]
        if name in relevant.get(state["phase"], set()):
            visited.append(name)
        return {"visited": visited}

    return node


def build_workflow() -> Any:
    graph = StateGraph(WorkflowState)
    for name in ("profile", "planner", "interviewer", "evaluator", "report"):
        graph.add_node(name, cast(Any, _visit(name)))
    graph.add_edge(START, "profile")
    graph.add_edge("profile", "planner")
    graph.add_edge("planner", "interviewer")
    graph.add_edge("interviewer", "evaluator")
    graph.add_edge("evaluator", "report")
    graph.add_edge("report", END)
    return graph.compile()


WORKFLOW = build_workflow()


def trace_workflow(session_id: str, phase: str, turn_id: str | None = None) -> list[str]:
    result = WORKFLOW.invoke(
        {"session_id": session_id, "phase": phase, "turn_id": turn_id, "visited": []}
    )
    return cast(list[str], result["visited"])

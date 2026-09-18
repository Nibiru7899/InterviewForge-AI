from collections.abc import Callable

from app.agents.openrouter import AgentAdapter, OpenRouterAdapter

_factory: Callable[[], AgentAdapter] = OpenRouterAdapter


def get_agent_adapter() -> AgentAdapter:
    """Return the configured transport; tests can replace the factory with an offline fake."""
    return _factory()


def set_agent_adapter_factory(factory: Callable[[], AgentAdapter]) -> None:
    global _factory
    _factory = factory

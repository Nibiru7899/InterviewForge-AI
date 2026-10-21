from collections.abc import Callable
from threading import Lock

from app.agents.budget import Identity, identity
from app.agents.deepseek import AgentAdapter, DeepSeekAdapter
from app.infrastructure.leases import worker_lease

_default: AgentAdapter | None = None
_adapter_lock = Lock()


def _shared_adapter() -> AgentAdapter:
    global _default
    with _adapter_lock:
        if _default is None:
            _default = DeepSeekAdapter()
        return _default


_factory: Callable[[], AgentAdapter] = _shared_adapter


def get_agent_adapter() -> AgentAdapter:
    """Keep the existing injectable factory; fake agents cannot spend hosted funds."""
    return _factory()


def owned_adapter(adapter: AgentAdapter, user_id: str, work_id: str) -> AgentAdapter:
    if isinstance(adapter, DeepSeekAdapter):
        return _OwnedAdapter(adapter, user_id, work_id)
    return adapter


class _OwnedAdapter:
    def __init__(self, adapter: DeepSeekAdapter, user_id: str, work_id: str) -> None:
        self.adapter, self.user_id, self.work_id = adapter, user_id, work_id
        self.ordinal = 0

    def invoke(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        self.ordinal += 1
        token = identity.set(
            Identity(self.user_id, f"{self.work_id}:{self.ordinal}", worker_lease.get())
        )
        try:
            return self.adapter.invoke(*args, **kwargs)
        finally:
            identity.reset(token)


def set_agent_adapter_factory(factory: Callable[[], AgentAdapter]) -> None:
    global _factory
    _factory = factory


def close_default_adapter() -> None:
    global _default
    if isinstance(_default, DeepSeekAdapter):
        _default.close()
    _default = None

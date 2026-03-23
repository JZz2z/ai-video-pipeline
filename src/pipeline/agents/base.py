"""Base agent — all agents inherit from this."""

from __future__ import annotations

from abc import ABC, abstractmethod

from pipeline.core.events import EventBus
from pipeline.core.models import Project


class BaseAgent(ABC):
    """Base class for all pipeline agents."""

    name: str = "base"

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self.event_bus = event_bus or EventBus()

    @abstractmethod
    async def run(self, project: Project, **kwargs) -> dict:
        """Execute the agent's task. Returns result data dict."""
        ...

    async def emit(self, event_name: str, data: dict | None = None) -> None:
        from pipeline.core.events import Event
        await self.event_bus.emit(Event(name=event_name, data=data or {}, source=self.name))

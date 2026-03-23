"""Lightweight event bus for decoupled agent communication."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine


@dataclass
class Event:
    name: str
    data: dict = field(default_factory=dict)
    source: str = ""


Listener = Callable[[Event], Coroutine[Any, Any, None]]


class EventBus:
    """Pub/sub event bus — agents publish events, other agents/stages subscribe."""

    def __init__(self) -> None:
        self._listeners: dict[str, list[Listener]] = {}

    def on(self, event_name: str, listener: Listener) -> None:
        self._listeners.setdefault(event_name, []).append(listener)

    def off(self, event_name: str, listener: Listener) -> None:
        listeners = self._listeners.get(event_name, [])
        if listener in listeners:
            listeners.remove(listener)

    async def emit(self, event: Event) -> None:
        for listener in self._listeners.get(event.name, []):
            await listener(event)
        # Also notify wildcard listeners
        for listener in self._listeners.get("*", []):
            await listener(event)

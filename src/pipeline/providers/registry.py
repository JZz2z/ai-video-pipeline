"""Provider registry — resolve provider names to implementations."""

from __future__ import annotations

from typing import Any


class ProviderRegistry:
    """Maps config names (e.g. 'claude', 'flux') to provider instances."""

    def __init__(self) -> None:
        self._providers: dict[str, dict[str, Any]] = {
            "llm": {},
            "image": {},
            "video": {},
            "tts": {},
        }

    def register(self, category: str, name: str, provider: Any) -> None:
        if category not in self._providers:
            raise ValueError(f"Unknown provider category: {category}")
        self._providers[category][name] = provider

    def get(self, category: str, name: str) -> Any:
        providers = self._providers.get(category, {})
        if name not in providers:
            available = list(providers.keys())
            raise KeyError(
                f"Provider '{name}' not found in '{category}'. Available: {available}"
            )
        return providers[name]

    def list_providers(self, category: str) -> list[str]:
        return list(self._providers.get(category, {}).keys())

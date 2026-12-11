"""Immutable requests, action declarations, and outcomes for all command origins."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from threading import Event
from types import MappingProxyType
from typing import Callable, Mapping, TypeAlias

Scalar: TypeAlias = str | int | float | bool


class Risk(StrEnum):
    LOW = 'low'
    MEDIUM = 'medium'
    HIGH = 'high'


class Origin(StrEnum):
    TEXT = 'text'
    VOICE = 'voice'
    WAKE = 'wake'
    API = 'api'
    AI = 'ai'
    SCHEDULE = 'schedule'
    MACRO = 'macro'
    PLUGIN = 'plugin'


@dataclass(frozen=True, slots=True)
class Action:
    intent: str
    slots: Mapping[str, Scalar] = field(default_factory=dict)
    confidence: float = 1.0

    def __post_init__(self) -> None:
        object.__setattr__(self, 'slots', MappingProxyType(dict(self.slots)))


@dataclass(frozen=True, slots=True)
class Outcome:
    status: str
    message: str = ''
    token: str | None = None


@dataclass(frozen=True, slots=True)
class Execution:
    language: str
    origin: Origin
    cancelled: Event


Handler: TypeAlias = Callable[[Execution, Mapping[str, Scalar]], Outcome]


@dataclass(frozen=True, slots=True)
class Slot:
    kind: type
    required: bool = True
    minimum: int | float | None = None
    maximum: int | float | None = None


@dataclass(frozen=True, slots=True)
class Spec:
    intent: str
    risk: Risk
    slots: Mapping[str, Slot]
    handler: Handler | None = None
    origins: frozenset[Origin] = frozenset({Origin.TEXT, Origin.VOICE, Origin.WAKE})
    preview_only: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, 'slots', MappingProxyType(dict(self.slots)))

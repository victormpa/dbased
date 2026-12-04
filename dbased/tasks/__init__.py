from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from croniter import croniter


@dataclass(frozen=True)
class RegisteredTask:
    name: str
    cron: str
    func: Callable[[], Any]


# Populated as task modules are imported; a task exists only if its module has been imported.
registry: dict[str, RegisteredTask] = {}


def task(name: str, cron: str):
    """Register the decorated function to run on `cron` (UTC). Returns the function unchanged."""
    if not croniter.is_valid(cron):
        raise ValueError(f"invalid cron expression for task {name!r}: {cron!r}")
    if name in registry:
        raise ValueError(f"task {name!r} is already registered")

    def decorator(func: Callable[[], Any]) -> Callable[[], Any]:
        registry[name] = RegisteredTask(name, cron, func)
        return func

    return decorator

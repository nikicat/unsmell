from collections.abc import Callable, Hashable
from typing import TypeVar

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


def memo(compute: Callable[[K], V]) -> Callable[[K], V]:
    """Remembers each invoice's computed total, so that reprinting an invoice
    does not add its lines up again."""
    seen: dict[K, V] = {}

    def get(key: K) -> V:
        if key not in seen:
            seen[key] = compute(key)
        return seen[key]

    return get

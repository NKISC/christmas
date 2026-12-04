from __future__ import annotations

import secrets
from typing import Sequence, TypeVar

T = TypeVar("T")


class MatchingError(ValueError):
    """Raised when a valid derangement cannot be produced."""


def generate_derangement(items: Sequence[T]) -> list[tuple[T, T]]:
    """
    Generate a uniformly random derangement mapping each item to a different item.

    Every participant gives one gift to someone else and receives one gift from
    someone else (no fixed points: giver != receiver). Local 2-cycles (A <-> B)
    are explicitly permitted as requested.
    """
    n = len(items)
    if n < 2:
        raise MatchingError("至少需要 2 位审核通过的参与者才能进行配对。")

    pool = list(items)
    rng = secrets.SystemRandom()

    if n == 2:
        return [(pool[0], pool[1]), (pool[1], pool[0])]

    # Rejection sampling yields an exact uniform distribution over all derangements
    # with expected e (~2.718) attempts for any n >= 3.
    receivers = list(pool)
    for _ in range(1000):
        rng.shuffle(receivers)
        if all(g != r for g, r in zip(pool, receivers)):
            return list(zip(pool, receivers))

    # Deterministic fallback (Sattolo single cycle) if rejection sampling somehow misses.
    receivers = list(pool)
    for i in range(n - 1, 0, -1):
        j = rng.randrange(i)
        receivers[i], receivers[j] = receivers[j], receivers[i]
    return list(zip(pool, receivers))

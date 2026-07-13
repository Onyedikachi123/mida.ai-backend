import random
import uuid
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


class SeededRng:
    """Deterministic PRNG keyed by an arbitrary string seed.

    Mirrors the frontend's `seededRng(key)` pattern (lib/mock/rng.ts) so mock
    AI results are stable for a given key (e.g. an image id or job type) across
    repeated runs, instead of producing fresh noise every time.
    """

    def __init__(self, seed_key: str):
        self._random = random.Random(seed_key)

    def float(self, min_value: float = 0.0, max_value: float = 1.0) -> float:
        return self._random.uniform(min_value, max_value)

    def int(self, min_value: int, max_value: int) -> int:
        return self._random.randint(min_value, max_value)

    def bool(self, probability_true: float = 0.5) -> bool:
        return self._random.random() < probability_true

    def pick(self, items: Sequence[T]) -> T:
        return self._random.choice(items)

    def pick_many(self, items: Sequence[T], count: int) -> list[T]:
        count = min(count, len(items))
        return self._random.sample(list(items), count)

    def uuid(self) -> str:
        return str(uuid.UUID(int=self._random.getrandbits(128)))


def seeded_rng(seed_key: str) -> SeededRng:
    return SeededRng(seed_key)

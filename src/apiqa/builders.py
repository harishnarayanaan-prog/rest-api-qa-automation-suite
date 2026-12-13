"""Seeded synthetic test data builders."""

import random


class SeededDataBuilder:
    """Deterministic generator for synthetic users, products, and orders."""

    def __init__(self, seed: int = 42) -> None:
        self._rng = random.Random(seed)
        self._seq = 0

    def user_payload(self, prefix: str = "user") -> dict[str, str]:
        self._seq += 1
        suffix = self._rng.randint(1000, 9999)
        return {
            "email": f"{prefix}.{self._seq}.{suffix}@example.com",
            "username": f"{prefix}_{self._seq}",
            "password": f"TestPass!{suffix}Ab",
        }

    def product_payload(
        self,
        *,
        name: str | None = None,
        category: str = "Electronics",
        price_cents: int | None = None,
        stock: int = 10,
    ) -> dict[str, object]:
        self._seq += 1
        return {
            "name": name or f"Demo Sensor {self._seq}",
            "category": category,
            "price_cents": price_cents or self._rng.randint(500, 9500),
            "stock": stock,
        }

"""Deterministic CRC32-seeded constraint permutation and template selection."""

from __future__ import annotations

import zlib
from collections.abc import Callable, Sequence
from typing import TypeVar

T = TypeVar("T")


def canonical_seed(theory_name: str, parts: Sequence[str]) -> str:
    """Build a canonical, input-order-independent seed string for a theory spec."""
    return "|".join([theory_name, *sorted(parts)])


def crc32_index(key: str, pool_size: int) -> int:
    """Select a deterministic template pool index in [0, pool_size) via CRC32."""
    if pool_size <= 0:
        raise ValueError(f"pool_size must be >= 1, got {pool_size}")
    return zlib.crc32(key.encode()) % pool_size


def crc32_permute(
    items: Sequence[T],
    seed_material: str,
    item_key_fn: Callable[[T], str],
) -> list[T]:
    """Permute items deterministically from seed_material without mutating inputs."""
    base_seed = zlib.crc32(seed_material.encode()) & 0xFFFFFFFF
    keyed: list[tuple[str, T]] = [(item_key_fn(item), item) for item in items]
    # Canonical pre-sort makes occurrence tie-breaking independent of raw input list order.
    keyed.sort(key=lambda pair: pair[0])
    seen_counts: dict[str, int] = {}
    ranked: list[tuple[int, str, int, T]] = []
    for key, item in keyed:
        occ = seen_counts.get(key, 0)
        seen_counts[key] = occ + 1
        tag = zlib.crc32(f"{base_seed}:{key}:{occ}".encode()) & 0xFFFFFFFF
        ranked.append((tag, key, occ, item))
    ranked.sort(key=lambda row: (row[0], row[1], row[2]))
    return [row[3] for row in ranked]

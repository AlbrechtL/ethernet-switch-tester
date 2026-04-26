from __future__ import annotations

from ethernet_tester.config import PairConfig


def auto_generate_pairs(interfaces: list[str]) -> list[tuple[str, str]]:
    """Pair interfaces in sorted order: first half with second half."""
    unique = sorted(set(interfaces))
    if len(unique) % 2 != 0:
        raise ValueError("Interface count must be even for auto-pairing")

    half = len(unique) // 2
    left = unique[:half]
    right = unique[half:]
    return list(zip(left, right))


def expected_pair_count(pairs: list[PairConfig]) -> int:
    return len(pairs)

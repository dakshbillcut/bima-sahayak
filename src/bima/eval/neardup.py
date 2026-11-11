"""Near-duplicate detection by text similarity, not by filename.

The November plan's experiment protocol (2.0, item 2) requires deduplication
by text similarity. A filename or id says nothing about whether two texts are
the same award: the A3 health leak (212 of 353 test examples) was one book
held twice under different casing.

Method: lower-cased word ``k``-shingles; MinHash signatures (``num_perm``
universal hashes, fixed seed) with LSH banding to find candidate pairs; every
candidate is then checked on its **exact** shingle Jaccard, and only pairs at
or above ``threshold`` are reported. The MinHash estimate is used to find
candidates, never to decide. With 32 bands of 4 rows a pair at Jaccard 0.8 is
a candidate with probability 1 - (1 - 0.8**4)**32 > 0.9999.

Pure numpy; no third-party dedup library (none is installed on the lab PC).
"""
from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

#: Mersenne prime 2**31 - 1: a*x + b < 2**63, so the hash is exact in uint64.
_PRIME = (1 << 31) - 1
_WORD = re.compile(r"\w+", re.UNICODE)


def shingles(text: str, k: int = 5) -> set[int]:
    """Set of hashed word k-grams, case- and whitespace-insensitive."""
    words = _WORD.findall(text.lower())
    if len(words) < k:
        words = words + [""] * (k - len(words))
    return {int.from_bytes(hashlib.blake2b(" ".join(words[i:i + k]).encode(),
                                           digest_size=8).digest(), "little") % _PRIME
            for i in range(len(words) - k + 1)}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def _signature(sh: set[int], a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x = np.fromiter(sh, dtype=np.uint64, count=len(sh)) if sh else np.zeros(1, np.uint64)
    return ((a[:, None] * x[None, :] + b[:, None]) % np.uint64(_PRIME)).min(axis=1)


@dataclass(frozen=True, order=True)
class Pair:
    a: str
    b: str
    jaccard: float


def near_duplicate_pairs(texts: dict[str, str], *, threshold: float = 0.8, k: int = 5,
                         num_perm: int = 128, bands: int = 32, seed: int = 20261111
                         ) -> list[Pair]:
    """Every pair of keys whose texts share at least ``threshold`` shingle Jaccard."""
    if num_perm % bands:
        raise ValueError("num_perm must be a multiple of bands")
    rows = num_perm // bands
    rng = np.random.default_rng(seed)
    a = rng.integers(1, _PRIME, size=num_perm, dtype=np.uint64)
    b = rng.integers(0, _PRIME, size=num_perm, dtype=np.uint64)
    keys = sorted(texts)
    sh = {key: shingles(texts[key], k) for key in keys}
    sig = {key: _signature(sh[key], a, b) for key in keys}
    candidates: set[tuple[str, str]] = set()
    for band in range(bands):
        buckets: dict[tuple, list[str]] = defaultdict(list)
        for key in keys:
            buckets[tuple(sig[key][band * rows:(band + 1) * rows])].append(key)
        for members in buckets.values():
            for i in range(len(members)):
                for j in range(i + 1, len(members)):
                    candidates.add((members[i], members[j]))
    out = []
    for x, y in sorted(candidates):
        jac = jaccard(sh[x], sh[y])
        if jac >= threshold:
            out.append(Pair(x, y, round(jac, 6)))
    return out


def clusters(keys: list[str], pairs: list[tuple[str, str]]) -> list[list[str]]:
    """Connected components (union-find), each sorted, sorted by first member."""
    parent = {k: k for k in keys}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for x, y in pairs:
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[max(rx, ry)] = min(rx, ry)
    groups: dict[str, list[str]] = defaultdict(list)
    for k in keys:
        groups[find(k)].append(k)
    return sorted(sorted(g) for g in groups.values())

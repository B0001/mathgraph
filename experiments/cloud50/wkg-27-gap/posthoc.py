"""Standard-library check of posthoc.json: each stored packing is feasible and exceeds r*mu.

So none of the preregistered UNRESOLVED sets is a hit (ratio = 2r*mu/PACK < 2).
"""
from collections import deque
import json
from pathlib import Path


def mu(points, r):
    gens, dist, queue = [s | 1 << r for s in points], {0: 0}, deque([0])
    while queue:
        v = queue.popleft()
        for g in gens:
            if v ^ g not in dist:
                dist[v ^ g] = dist[v] + 1
                queue.append(v ^ g)
    return dist.get(1 << r)


for case in json.loads(Path(__file__).with_name('posthoc.json').read_text())['cases']:
    r, P, hs = case['r'], case['points'], case['h']
    assert all(sum(1 - (h & s).bit_count() % 2 for h in hs) <= 2 * r for s in P)
    m = mu(P, r)
    assert len(hs) > r * m
    print(f"{case['cell']}: |P|={len(P)} mu={m} PACK>={len(hs)} > r*mu={r * m}; ratio <= {2 * r * m / len(hs):.3f}")

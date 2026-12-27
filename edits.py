"""Conservative perturbations of observed links, never of event times."""
from itertools import combinations
import random

from replay import CREATE, SEND, CANCEL, linked

BASE = (CREATE, 'O_Created')
ALLOWED = {BASE, BASE + (CANCEL,)} | {
    BASE + (send,) + tail for send in SEND for tail in [(), (CANCEL,), ('O_Returned',)]}


def legal(path):
    return (tuple(n for _, n in path) in ALLOWED and
            all(a[0] < b[0] for a, b in zip(path, path[1:])))


def alternatives(state, cap=100):
    paths = state.paths
    original = linked(paths, state.t)
    valid, changed = set(), []
    if len(paths) < 2 or not all(map(legal, paths)):
        return 0, 0, [], False
    moving = sorted((e, i) for i, path in enumerate(paths) for e in path
                    if e[1] in (*SEND, CANCEL))
    if len({a for path in paths for a, _ in path}) < sum(map(len, paths)):
        return 0, 0, [], False
    edits = [(a, (), i, j) for a, i in moving for j in range(len(paths)) if j != i]
    edits += [(a, b, i, j) for (a, i), (b, j) in combinations(moving, 2) if i != j]
    for a, b, i, j in sorted(edits)[:cap]:
        first, second = list(paths[i]), list(paths[j])
        first.remove(a)
        second.append(a)
        if b:
            second.remove(b)
            first.append(b)
        first.sort()
        second.sort()
        if not legal(first) or not legal(second):
            continue
        new = list(paths)
        new[i], new[j] = tuple(first), tuple(second)
        new = tuple(sorted(new))
        if new in valid:
            continue
        valid.add(new)
        if linked(new, state.t) != original:
            changed.append(new)
    return min(len(edits), cap), len(valid), changed, len(edits) > cap


def sample(state, options, rng: random.Random):
    return linked(rng.choice(options) if options else state.paths, state.t)

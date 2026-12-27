"""Event-time replay. Nothing below snapshot needs a trace suffix."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, UTC
from itertools import groupby
from typing import NamedTuple
import gzip
import xml.etree.ElementTree as ET

H = timedelta(hours=1)
DAY = 24 * H
END = datetime(2017, 1, 31, tzinfo=UTC)
CREATE = 'O_Create Offer'
SEND = ('O_Sent (online only)', 'O_Sent (mail and online)')
CANCEL = 'O_Cancelled'
TARGET = 'A_Incomplete'
EXCLUDE = {TARGET, 'A_Pending', 'A_Denied', 'A_Cancelled'}
BOUND = [(datetime(2016, m, 1, tzinfo=UTC), s) for m, s in
         [(7, 'train'), (9, 'tune'), (10, 'cal')]]


class Event(NamedTuple):
    at: datetime
    name: str
    life: str = 'complete'
    ref: str | None = None

    @property
    def token(self):
        return self.name + '|' + self.life


def attrs(node):
    return {c.get('key'): c.get('value') for c in node if c.get('key')}


def traces(path):
    with gzip.open(path) as src:
        parser = ET.iterparse(src, events=('start', 'end'))
        root = next(parser)[1]
        for action, node in parser:
            if action != 'end' or node.tag.split('}')[-1] != 'trace':
                continue
            events = []
            for child in node:
                if child.tag.split('}')[-1] != 'event':
                    continue
                d = attrs(child)
                at = datetime.fromisoformat(d['time:timestamp'])
                if at.tzinfo is None:
                    raise ValueError('Missing offset')
                name = d['concept:name']
                events.append(Event(at.astimezone(UTC), name, d['lifecycle:transition'],
                                    d.get('EventID' if name == CREATE else 'OfferID')))
            yield attrs(node)['concept:name'], events
            root.clear()


def origin(events, delay=48):
    dispatch = min((e.at for e in events if e.name in SEND), default=None)
    if dispatch is None:
        return None
    due = dispatch + delay * H
    floor = due.replace(hour=0, minute=0, second=0, microsecond=0)
    return floor if due == floor else floor + DAY


def split(t):
    if t is None:
        return 'no dispatch'
    if t.year != 2016:
        return 'outside'
    for boundary, name in BOUND:
        if t < boundary:
            return name if t + 14 * DAY < boundary else 'purged ' + name
    return 'test'


def label(future, t, coverage_end):
    if t + 14 * DAY > coverage_end:
        raise ValueError('Incomplete calendar')
    return int(any(t < e.at <= t + 14 * DAY and e.name == TARGET for e in future))


def batches(events):
    return [(at, tuple(sorted(e.token for e in group)))
            for at, group in groupby(events, key=lambda e: e.at)]


class State(NamedTuple):
    events: tuple
    t: datetime
    paths: tuple


def snapshot(events, t):
    prefix = tuple(sorted((e for e in events if e.at <= t),
                          key=lambda e: (e.at, e.token)))
    if any(e.name in EXCLUDE for e in prefix):
        return 'status'
    if not any(e.name in SEND for e in prefix):
        return 'no dispatch'
    paths = defaultdict(list)
    for e in prefix:
        if e.name.startswith('O_'):
            if not e.ref:
                return 'missing key'
            paths[e.ref].append((e.at, e.name))
    for path in paths.values():
        if sum(n == CREATE for _, n in path) != 1 or (path[0][0], CREATE) not in path:
            return 'key conflict'
    return State(prefix, t, tuple(sorted(tuple(p) for p in paths.values())))


def flat(state, length):
    events, t, paths = state
    groups = batches(events)
    apps = [g for _, g in groups if any(x.startswith('A_') for x in g)]
    sends = [(a, tuple(x for x in g if x.split('|')[0] in SEND)) for a, g in groups]
    sent = [(a, g) for a, g in sends if g]
    channel = '+'.join(sorted(set(x.split('|')[0] for x in sent[0][1])))
    x = {'r.elapsed': (t - events[0].at) / H, 'r.offers': len(paths),
         'r.dispatches': sum(len(g) for _, g in sent),
         'r.cancel': sum(e.name == CANCEL for e in events),
         's.weekday.' + str(t.weekday()): 1, 's.channel.' + channel: 1}
    for tok, n in Counter(x for x in apps[-1] if x.startswith('A_')).items() if apps else []:
        x['r.last.' + tok] = n
    for e in events:
        key = 'r.count.' + e.token
        x[key] = x.get(key, 0) + 1
        x['s.age.' + e.token] = (t - e.at) / H
    for (_, a), (_, b) in zip(groups, groups[1:]):
        if len(a) == len(b) == 1:
            key = 's.pair.' + a[0] + '>' + b[0]
            x[key] = x.get(key, 0) + 1
    for i, (at, group) in enumerate(reversed(groups[-length:])):
        key = f'b{i}.'
        x[key + 'gap'] = ((t if i == 0 else groups[-i][0]) - at) / H
        x.update({key + tok: n for tok, n in Counter(group).items()})
    for name in [CREATE, *SEND, CANCEL, 'any send']:
        ages = [(t - e.at) / H for e in events
                if (e.name in SEND if name == 'any send' else e.name == name)]
        pool(x, 'm.' + name, ages)
    return x


def pool(x, key, vals):
    x[key + '.missing'] = int(not vals)
    if vals:
        x[key + '.min'] = min(vals)
        # Round far below the source's millisecond resolution. Equal totals
        # after swapping two sends must not count as a new representation.
        x[key + '.mean'] = round(sum(sorted(vals)) / len(vals), 10)
        x[key + '.max'] = max(vals)


def linked(paths, t):
    delays, counts, active, early = [], [], [], []
    x = {}
    for path in paths:
        born = path[0][0]
        sends = [a for a, n in path if n in SEND]
        cancelled = any(n == CANCEL for _, n in path)
        if born == paths[0][0][0]:
            early.append(cancelled)
        if sends:
            delays.append((min(sends) - born) / H)
            if not cancelled:
                active.append((t - max(sends)) / H)
        counts.append(len(sends))
        key = 'l.last.' + '+'.join(sorted({n for a, n in path if a == path[-1][0]}))
        x[key] = x.get(key, 0) + 1
    pool(x, 'l.delay', delays)
    pool(x, 'l.count', counts)
    x['c.early'] = sum(early) / len(early)
    x['c.latest_missing'] = int(not active)
    x['c.latest'] = min(active, default=0)
    return x

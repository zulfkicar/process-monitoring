import hashlib
import json
from pathlib import Path
import pickle
import time
from replay import *

P = Path('private')
SOURCE = json.loads(Path('source.json').read_text())
RAW = P / SOURCE['file']


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def check():
    if RAW.stat().st_size != SOURCE['bytes'] or sha(RAW) != SOURCE['sha256']:
        raise ValueError('Source mismatch')


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + '\n')


def record(c, s):
    groups = batches(s.events)
    c['multi'] += int(len(s.paths) > 1)
    c['tied'] += int(any(len(g) > 1 for _, g in groups))
    c['projection repeats'] += len(s.events) - len(set(s.events))
    c['quiet after dispatch'] += int(s.events[-1].at == min(e.at for e in s.events if e.name in SEND))
    if len(s.paths) > 1:
        c['cancel'] += int(any(e.name == CANCEL for e in s.events))
        c['coexistent'] += int(any(e.name in (*SEND, CANCEL) and e.at >= s.paths[1][0][0]
                                   for e in s.events))


def audit():
    check()
    start = time.process_time()
    counts, days, names, paths, reopens = (Counter() for _ in range(5))
    seen = set()
    detail = defaultdict(Counter)
    with (P / 'cases.pkl').open('wb') as out:
        for key, events in traces(RAW):
            if key in seen:
                raise ValueError('Repeated application')
            seen.add(key)
            days.update(e.at.date() for e in events)
            names.update(e.token for e in events if e.name.startswith('O_Sent'))
            t = origin(events)
            part = split(t)
            if part not in ('train', 'tune', 'cal', 'test'):
                counts[part] += 1
                continue
            state = snapshot(events, t)
            if part != 'test':
                for status in EXCLUDE:
                    first = min((e.at for e in events if e.name == status), default=None)
                    if first and any(e.at > first and e.name.startswith('A_') and
                                     e.name not in EXCLUDE for e in events):
                        reopens[status] += 1
            if isinstance(state, str):
                counts[state] += 1
                continue
            counts[part] += 1
            record(detail[part], state)
            y = None
            if part != 'test':
                y = label(events, t, END)
                if len(state.paths) > 1:
                    detail[part]['multi positives'] += y
                detail[part]['no future activity'] += int(max(e.at for e in events) <= t)
            if part == 'train':
                paths.update('>'.join(n for _, n in path) for path in state.paths)
            pickle.dump((key, part, state, y), out, protocol=5)
    start_day = datetime(2016, 1, 1, tzinfo=UTC).date()
    missing = [str(start_day + i * DAY) for i in range((END.date()-start_day).days + 1)
               if not days[start_day + i * DAY]]
    report = dict(funnel=counts, detail=detail, applications=len(seen), events=sum(days.values()),
                  training_paths=paths, lifecycle=names, gaps=missing, first=str(min(days)),
                  last=str(max(days)), development_nonexcluded_status_after_exclusion=reopens)
    save('audit.json', report)
    print(report, 'cpu', time.process_time()-start)
    if missing or max(days) < END.date():
        raise ValueError('Investigate coverage')
    save(P / 'audit.json', dict(cache=sha(P / 'cases.pkl'), source=sha(RAW), audit=sha(Path('audit.json')),
                                parser=sha(Path('replay.py')),runner=sha(Path('audit.py')),sentinel=-1))


def cases():
    check()
    manifest = json.loads((P / 'audit.json').read_text())
    if (sha(P / 'cases.pkl') != manifest['cache'] or sha(Path('audit.json')) != manifest['audit']
            or manifest['source']!=sha(RAW) or manifest['parser']!=sha(Path('replay.py'))
            or manifest['runner']!=sha(Path('audit.py')) or manifest['sentinel']!=-1):
        raise ValueError('Rerun audit')
    with (P / 'cases.pkl').open('rb') as f:
        while True:
            try:
                yield pickle.load(f)
            except EOFError:
                return


if __name__ == '__main__':
    audit()

"""Local-only deterministic experiment runner."""
import os
for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[var] = '1'

import argparse
from itertools import product
import sys
import platform
import numpy as np
import lightgbm as lgb
import sklearn
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy.special import logit
import psutil
from audit import *
from edits import alternatives, sample, random

CFG = json.loads(Path('protocol.json').read_text())
SEEDS = CFG['alternative_seeds']
ALT = ['edited' + str(i) for i in SEEDS]
ARMS = ['sequence', 'matched', 'ablation', 'linked']
MATRIX = P / 'features.npz'
PRED = P / 'predictions.npz'


def manifest(files):
    return {str(p): sha(Path(p)) for p in files}


def verify(files):
    if manifest(files) != files:
        raise ValueError('Manifest mismatch')


def replay():
    counts = defaultdict(Counter)
    rows, vectors = [], []
    rngs = [random.Random(i) for i in SEEDS]
    for key, part, state, y in cases():
        a, v, changed, capped = alternatives(state, CFG['max_edits'])
        if len(state.paths) > 1:
            counts[part].update(dict(attempted=int(a>0), valid=int(v>0),
                                     changed=int(bool(changed)), capped=int(capped),
                                     edits=a, valid_edits=v, changed_edits=len(changed)))
        x = flat(state, 24)
        channel = next(n[10:] for n in x if n.startswith('s.channel.'))
        rows.append((key, part, state.t.date().isoformat(), len(state.paths)>1,
                     channel, bool(x['r.cancel']), bool(changed), -1 if y is None else y))
        vectors.append((x, linked(state.paths, state.t),
                        *(sample(state, changed, rng) for rng in rngs)))
    meta = {k: np.array(col) for k, col in zip(
        'key part day multi channel cancel editable y'.split(), zip(*rows))}
    train = meta['part'] == 'train'
    tune = (meta['part'] == 'tune') & meta['multi']
    if (len(set(meta['key'])) != len(rows) or
            not np.array_equal(meta['part']=='test', meta['y']==-1) or
            tune.sum() < 200 or min(np.bincount(meta['y'][tune], minlength=2)) < 40 or
            meta['editable'][tune].mean() < .1):
        raise ValueError('Cohort gate')
    for i, name in enumerate(['flat','linked', *ALT]):
        dv = DictVectorizer(sparse=False, dtype=np.float64)
        dv.fit(row[i] for row, use in zip(vectors, train) if use)
        meta[name] = dv.transform(row[i] for row in vectors)
        meta[name+'_names'] = dv.get_feature_names_out().astype(str)
    for name in ALT:
        if (not np.array_equal(meta['linked_names'],meta[name+'_names']) or
                not np.array_equal(np.any(meta['linked']!=meta[name],axis=1),meta['editable'])):
            raise ValueError('Edit did not survive vectorization')
    np.savez(MATRIX, **meta)
    save('support.json', counts)
    save(P/'replay.json', manifest([P/'audit.json', P/'cases.pkl', RAW,
                                   'audit.json','source.json','protocol.json','PROTOCOL.md',
                                   'replay.py','edits.py','audit.py','ppm.py',MATRIX,'support.json']))
    print(counts, meta['flat'].shape)


def design(data, arm, length):
    prefixes = ['r.']
    if arm != 'logistic':
        prefixes += ['s.'] + [f'b{i}.' for i in range(length)]
    if arm not in ('logistic','sequence'):
        prefixes += ['m.']
    x = data['flat'][:,[n.startswith(tuple(prefixes)) for n in data['flat_names']]]
    if arm in ('linked','ablation',*ALT):
        name = arm if arm in ALT else 'linked'
        z = data[name]
        if arm == 'ablation':
            z = z[:,[n.startswith('l.') for n in data[name+'_names']]]
        x = np.column_stack([x,z])
    return x


def tree(depth, iterations):
    return lgb.LGBMClassifier(n_estimators=iterations, max_depth=depth,
            num_leaves=2**depth, learning_rate=CFG['learning_rate'], verbosity=-1,
            n_jobs=CFG['threads'], random_state=CFG['seed'], deterministic=True,
            force_col_wise=True)


def load():
    verify(json.loads((P/'replay.json').read_text()))
    with np.load(MATRIX) as f:
        data = dict(f)
    if not np.array_equal(data['part']=='test', data['y']==-1):
        raise ValueError('Test labels must be absent')
    return data


def benchmark():
    d = load()
    train = d['part']=='train'
    x = design(d,'linked',24)
    start = time.process_time()
    tree(5,300).fit(x[train],d['y'][train])
    cpu = time.process_time()-start
    save('benchmark.json',dict(cpu_seconds=cpu, widths=x.shape[1], n=int(train.sum())))
    print(cpu)


def fit():
    if PRED.exists():
        raise ValueError('Existing lock. Use a fresh private directory for replication.')
    d = load()
    train, tune, cal, test = [d['part']==k for k in ('train','tune','cal','test')]
    pooled, val = train | tune, tune & d['multi']
    y = d['y']
    if not np.all(y[test]==-1):
        raise ValueError('Unsealed')
    choices, grid = {}, {}
    for arm in ARMS:
        trials = []
        for length in CFG['length']:
            x = design(d,arm,length)
            for depth, n in product(CFG['depth'],CFG['trees']):
                model = tree(depth,n).fit(x[train],y[train])
                prob = model.predict_proba(x[val], validate_features=False)[:,1]
                trials.append((float(np.mean((prob-y[val])**2)),length,depth,n))
        choices[arm] = min(trials)[1:]
        grid[arm] = trials
        print(arm, min(trials), flush=True)
    out = {k:d[k][test] for k in 'key day multi channel cancel editable'.split()}
    out['prevalence'] = np.full(test.sum(), y[pooled].mean())
    calibration = {}
    for arm in ['logistic', *ARMS, *ALT]:
        if arm == 'logistic':
            x = design(d,arm,0).astype(float)
            x = StandardScaler().fit(x[train]).transform(x)
            model = LogisticRegression(max_iter=2000)
        else:
            length, depth, n = choices['linked' if arm in ALT else arm]
            x = design(d,arm,length)
            model = tree(depth,n)
        model.fit(x[pooled], y[pooled])
        def logits(mask):
            return logit(np.clip(model.predict_proba(x[mask])[:,1],1e-10,1-1e-10))[:,None]
        sigmoid = LogisticRegression(C=np.inf, tol=1e-10).fit(logits(cal),y[cal])
        out[arm] = sigmoid.predict_proba(logits(test))[:,1]
        calibration[arm] = [float(sigmoid.intercept_[0]),float(sigmoid.coef_[0,0])]
        if not np.isfinite(out[arm]).all():
            raise ValueError('Nonfinite scores')
    save('development.json',dict(grid=grid, choices=choices, calibration=calibration,
          versions=[platform.python_version(),sklearn.__version__,lgb.__version__,np.__version__]))
    np.savez(PRED,**out)
    frozen = manifest([PRED,P/'replay.json','development.json','evaluation.py','test_pipeline.py',
                       'pilot.py','pilot.json','requirements.txt'])
    save(P/'freeze.json',frozen)
    save('lock.json',dict(manifest_sha256=sha(P/'freeze.json'), protocol=sha(Path('PROTOCOL.md')),
                          config=sha(Path('protocol.json')), test_n=int(test.sum())))


if __name__ == '__main__':
    from evaluation import evaluate
    commands = dict(audit=audit,replay=replay,benchmark=benchmark,fit=fit,evaluate=evaluate)
    parser = argparse.ArgumentParser()
    parser.add_argument('command',choices=commands)
    args = parser.parse_args()
    commands[args.command]()
    mem = psutil.Process().memory_info()
    print('CPU seconds',time.process_time(),
          'peak working set bytes' if hasattr(mem,'peak_wset') else 'current RSS bytes',
          getattr(mem,'peak_wset',mem.rss))

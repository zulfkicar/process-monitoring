"""Outcome access is confined to evaluate(), after lock and review checks."""
import numpy as np
from sklearn.metrics import average_precision_score
from audit import *


def allocate(p, days):
    share = np.zeros(len(p))
    for day in np.unique(days):
        idx = np.flatnonzero(days==day)
        score = p[idx]
        k = (len(idx)+9)//10
        cut = np.partition(score,-k)[-k]
        tied = score==cut
        share[idx] = (score>cut) + tied*((k-(score>cut).sum())/tied.sum())
        if abs(share[idx].sum()-k)>1e-8:
            raise ValueError('Daily allocation')
    return share


def align(keys, truth):
    if len(set(keys))!=len(keys) or set(keys)!=set(truth):
        raise ValueError('Different keys')
    return np.array([truth[k] for k in keys])


class Weeks:
    def __init__(self, days, cfg):
        dates = np.array(days,dtype='datetime64[D]')
        monday = dates - (dates.astype(int)+3)%7
        week, self.i = np.unique(monday,return_inverse=True)
        self.names = week.astype(str).tolist()
        n = len(week)
        self.draw = np.random.default_rng(cfg['seed']).multinomial(n,np.full(n,1/n),cfg['resamples'])

    def totals(self, x):
        return np.bincount(self.i,weights=x)

    def interval(self, x, den):
        a,b = self.totals(x),self.totals(den)
        ratios = self.draw@a / (self.draw@b)
        return [float(a.sum()/b.sum()),*np.percentile(ratios,[2.5,97.5]).tolist()]


def capacity(days,y,multi,base,new,w):
    slots = allocate(base,days)
    delta = y*(allocate(new,days)-slots)
    ans = {'slots':int(round(slots.sum())), 'baseline_hits':float(y@slots)}
    for name,mask in [('all',np.ones(len(y),bool)),('multi',multi),('single',~multi)]:
        d = delta*mask
        ans[name] = {k:w.interval(100*x,slots) for k,x in
                     [('net',d),('gain',d.clip(min=0)),('loss',(-d).clip(min=0))]}
    ans['weekly'] = dict(zip(w.names,zip(w.totals(slots).tolist(),w.totals(delta).tolist(),
                                        w.totals(delta*multi).tolist(),w.totals(delta*~multi).tolist())))
    return ans


def analyze(d,y,cfg):
    m, days = d['multi'],d['day']
    w = Weeks(days,cfg)
    p,q = d['linked'],d['matched']
    delta = (p-y)**2-(q-y)**2
    a,b = w.totals(delta*m),w.totals(m)
    result = dict(primary=w.interval(delta*m,m),
                  omit_week=dict(zip(w.names,((a.sum()-a)/(b.sum()-b)).tolist())),
                  full=capacity(days,y,m,q,p,w),
                  replacement=capacity(days,y,m,q,np.where(m,p,q),w))
    groups = dict(all=np.ones(len(m),bool),multi=m,single=~m)
    arms = ['prevalence','logistic','sequence','matched','ablation','linked'] + [
        'edited'+str(s) for s in cfg['alternative_seeds']]
    metrics = {}
    for group,mask in groups.items():
        target = y[mask]
        metrics[group] = dict(n=len(target), prevalence=float(target.mean()))
        for arm in arms:
            scores = d[arm][mask]
            bins = {}
            for j in range(10):
                keep = np.minimum((scores*10).astype(int),9)==j
                if keep.sum()>=cfg['small_cell']:
                    bins[str(j)] = [int(keep.sum()),float(scores[keep].mean()),float(target[keep].mean())]
            metrics[group][arm] = dict(brier=float(np.mean((scores-target)**2)),
                ap=float(average_precision_score(target,scores)), bins=bins)
    result['metrics'] = metrics
    result['edits'] = {arm:{k:w.interval(((p-y)**2-(d[arm]-y)**2)*g,g)
                            for k,g in {**groups,'editable':d['editable'] & m}.items()}
                       for arm in arms if arm.startswith('edited')}
    errors = {}
    for factor,values in [('month',np.array([s[:7] for s in days])),
                          ('channel',d['channel']),('cancel',d['cancel'])]:
        for value in np.unique(values):
            for name,mask in groups.items():
                g = mask & (values==value)
                if g.sum()>=cfg['small_cell']:
                    errors[f'{name} {factor} {value}'] = [
                        int(g.sum()),float(y[g].mean()),float(((p[g]-y[g])**2).mean()),
                        float(((q[g]-y[g])**2).mean()),float(delta[g].mean())]
    result['errors'] = errors
    result['trial_gate'] = bool(result['primary'][2]<0 and
        all(result['replacement'][g]['net'][1]>0 for g in ('all','multi')) and
        all(v['editable'][0]<0 for v in result['edits'].values()))
    return result


def plot(metrics):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="460" font-family="sans-serif">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<text x="36" y="24">Observed frequency vs predicted probability · decile counts below</text>']
    for i,(group,values) in enumerate(metrics.items()):
        svg.append(f'<g transform="translate({42+314*i},60)"><text y="-8">{group}</text>')
        svg.append('<path d="M0 0V250H250 M0 250L250 0" stroke="#aaa" fill="none"/>')
        for tick in (0,.5,1):
            svg.append(f'<text x="{250*tick}" y="270">{tick}</text><text x="-27" y="{250*(1-tick)}">{tick}</text>')
        for j,(arm,color) in enumerate([('matched','#1463ac'),('linked','#bc4410')]):
            bins = values[arm]['bins']
            svg.append(f'<text y="{302+45*j}" fill="{color}">{arm}</text>')
            for k,(count,x,y) in bins.items():
                svg.append(f'<circle cx="{250*x}" cy="{250*(1-y)}" r="4" fill="{color}"/>')
                svg.append(f'<text x="{25*int(k)}" y="{320+45*j}" font-size="10" fill="{color}">{count}</text>')
        svg.append('</g>')
    Path('reliability.svg').write_text(''.join(svg)+'</svg>',encoding='utf8')


def evaluate():
    from ppm import verify, CFG, PRED
    lock = json.loads(Path('lock.json').read_text())
    digest = sha(P/'freeze.json')
    if digest!=lock['manifest_sha256'] or (P/'reviewed.txt').read_text().strip()!=digest:
        raise ValueError('Independent review required')
    verify(json.loads((P/'freeze.json').read_text()))
    verify(json.loads((P/'replay.json').read_text()))
    check()
    with np.load(PRED) as f:
        data = dict(f)
    truth = {}
    seen = set()
    for key,events in traces(RAW):
        if key in seen:
            raise ValueError('Duplicate key at scoring')
        seen.add(key)
        t = origin(events)
        if split(t)=='test' and isinstance(snapshot(events,t),State):
            truth[key] = label(events,t,END)
    report = analyze(data,align(data['key'],truth),CFG)
    save('results.json',report)
    plot(report['metrics'])

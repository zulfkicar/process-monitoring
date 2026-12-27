import pytest
from ppm import CFG, ALT
from replay import *
from edits import alternatives, legal
from evaluation import allocate, analyze, align, np

T = datetime(2016,5,5,tzinfo=UTC)
M = timedelta(milliseconds=1)


def fixture():
    return [Event(T+h*H,name,ref=ref) for h,name,ref in [
        (-85,'A_Create Application',None),(-80,CREATE,'a'),(-79,'O_Created','a'),
        (-78,CREATE,'b'),(-77,'O_Created','b'),(-63,SEND[0],'a'),
        (-61,SEND[1],'b'),(-60,CANCEL,'a')]]


def fingerprint(events):
    state = snapshot(events,origin(events))
    return (state.t,len(state.paths),flat(state,8),flat(state,24),
            linked(state.paths,state.t),alternatives(state))


def test_suffix_and_ties():
    events = fixture()+[Event(T,'W_Task'),Event(T,'W_Task','start')]
    base = fingerprint(events)
    for name in [TARGET,'A_Denied',CREATE,SEND[0],CANCEL,'unknown']:
        for ref in ['a',None,'unknown']:
            assert fingerprint(events+[Event(T+M,name,ref=ref)])==base
    assert fingerprint([e._replace(ref={'a':'x','b':'q'}.get(e.ref)) for e in reversed(events)])==base
    assert fingerprint(events[:-2]+[Event(T,CREATE,ref='c'),Event(T,CREATE,ref='d')]) == fingerprint(
        events[:-2]+[Event(T,CREATE,ref='d'),Event(T,CREATE,ref='c')])


def test_edit_controls():
    events = fixture()
    other = events[:-1]+[events[-1]._replace(ref='b')]
    a,b = fingerprint(events),fingerprint(other)
    assert a[:4]==b[:4] and a[4]!=b[4] and a[5][2]
    assert snapshot(other,T).paths in a[5][2]
    path = snapshot(events,T).paths[0]
    assert not legal(path+((T,CANCEL),))
    assert all(legal(p) for option in a[5][2] for p in option)
    assert alternatives(snapshot(events,T),0)==(0,0,[],True)


def test_boundaries():
    events = fixture()
    assert origin(events)==T
    assert origin([Event(T-48*H,SEND[0])])==T
    assert origin([Event(T-48*H+M,SEND[0])])==T+DAY
    assert snapshot(events+[Event(T,TARGET)],T)=='status'
    assert snapshot(events+[Event(T,CANCEL,ref='x')],T)=='key conflict'
    assert snapshot(events+[Event(T,CREATE,ref='a')],T)=='key conflict'
    assert snapshot(events+[Event(T-90*H,SEND[1],ref='a')],T)=='key conflict'
    assert snapshot(events+[Event(T,SEND[1])],T)=='missing key'
    assert label([Event(T,TARGET)],T,END)==0
    assert label([Event(T+336*H,TARGET)],T,END)==1
    assert label([Event(T+336*H+M,TARGET)],T,END)==0
    with pytest.raises(ValueError):
        label([],T,T+336*H-M)
    assert split(BOUND[0][0]-14*DAY)=='purged train'
    assert split(BOUND[0][0]-15*DAY)=='train'


def test_keys():
    for keys in [['a'],['a','b','b'],['a','b','c'],['a','c']]:
        with pytest.raises(ValueError):
            align(keys,{'a':1,'b':0})
    assert align(['b','a'],{'a':1,'b':0}).tolist()==[0,1]


def test_synthetic_replay_to_score(tmp_path):
    import gzip
    path = tmp_path/'demo.gz'
    with gzip.open(path,'wt') as f:
        f.write('<log xmlns="urn:demo"><trace><string key="concept:name" value="X"/>')
        for e in fixture()+[Event(T+DAY,TARGET)]:
            attrs = {'concept:name':e.name,'lifecycle:transition':e.life,
                     'time:timestamp':e.at.astimezone(__import__('datetime').timezone(2*H)).isoformat(),
                     'EventID' if e.name==CREATE else 'OfferID':e.ref or ''}
            f.write('<event>'+''.join(f'<string key="{k}" value="{v}"/>' for k,v in attrs.items())+'</event>')
        f.write('</trace></log>')
    key,events = next(traces(path))
    assert key=='X' and fingerprint(events)==fingerprint(fixture())
    target = label(events,origin(events),END)
    days = np.repeat(['2016-10-01','2016-10-10'],4)
    m = np.array([True,False,True,False]*2)
    base = np.array([.5,.5,.1,.1]*2)
    new = np.array([.7,.5,.1,.1]*2)
    y = np.array([target,1,0,0]*2)
    d = dict(multi=m,editable=m,day=days,cancel=m,channel=days,
             **{k:base for k in ['matched','sequence','logistic','prevalence','ablation',*ALT]},
             linked=new)
    report = analyze(d,y,CFG)
    assert allocate(base,days).tolist()==[.5,.5,0,0]*2
    assert np.isclose(allocate(np.ones(11),np.ones(11)).sum(),2)
    for arm in ['full','replacement']:
        assert report[arm]['multi']['gain'][0]==50
        assert report[arm]['single']['loss'][0]==50
        assert report[arm]['all']['net'][0]==0
    assert not report['trial_gate']

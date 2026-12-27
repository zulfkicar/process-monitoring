"""Independent raw trace reconstruction, stratified for difficult development cases."""
import re
from math import ceil
from audit import *
from edits import alternatives, legal


def verify_case(xml, state, y):
    rows = []
    for event in re.findall(rb'<event>(.*?)</event>',xml,re.S):
        fields = dict(re.findall(r'key="([^"]+)" value="([^"]+)"',event.decode()))
        stamp = datetime.fromisoformat(fields['time:timestamp']).timestamp()
        name = fields['concept:name']
        ref = fields.get('EventID' if name == 'O_Create Offer' else 'OfferID')
        rows.append((stamp,name,fields['lifecycle:transition'],ref))
    first = min(a for a,n,_,_ in rows if n.startswith('O_Sent '))
    t = (ceil(first/86400)+2)*86400
    visible = sorted(r for r in rows if r[0]<=t)
    assert state.t.timestamp()==t
    assert visible == [(e.at.timestamp(),e.name,e.life,e.ref) for e in state.events]
    assert y == any(n=='A_Incomplete' and 0 < a-t <= 1209600 for a,n,_,_ in rows)
    births = [ref for _,n,_,ref in visible if n=='O_Create Offer']
    expected = sorted([(a,n) for a,n,_,k in visible if k==ref and n.startswith('O_')]
                      for ref in births)
    assert expected == [[(a.timestamp(),n) for a,n in path] for path in state.paths]
    assert not set(n for _,n,_,_ in visible) & EXCLUDE
    for option in alternatives(state)[2]:
        assert all(map(legal,option))
        assert sorted(sum(option,())) == sorted(sum(state.paths,()))
    suffix = [Event(state.t+H,n,ref=state.paths and state.events[0].ref)
              for n in (TARGET,CREATE,CANCEL,'A_Cancelled')]
    for trace in (state.events, state.events+tuple(suffix)):
        again = snapshot(trace,origin(trace))
        assert again == state
        assert flat(again,24)==flat(state,24)
        assert linked(again.paths,again.t)==linked(state.paths,state.t)


def main():
    chosen, strata = {}, Counter()
    for key,part,s,y in cases():
        if part=='test':
            continue
        category = ('single' if len(s.paths)==1 else
                    'cancel' if any(e.name==CANCEL for e in s.events) else
                    'editable' if alternatives(s)[2] else 'unresolved')
        if strata[category] < {'single':5,'cancel':10,'editable':10,'unresolved':5}[category]:
            chosen[key]=(s,y)
            strata[category]+=1
        if len(chosen)==30:
            break
    assert len(chosen)==30
    buf = b''
    with gzip.open(RAW) as f:
        while chosen and (chunk := f.read(1<<20)):
            buf += chunk
            if b'<trace>' not in buf:
                buf = buf[-10:]
                continue
            while b'</trace>' in buf:
                xml, buf = buf.split(b'</trace>',1)
                xml = xml.split(b'<trace>',1)[1]
                key = re.search(rb'key="concept:name" value="([^"]+)"',xml).group(1).decode()
                if key in chosen:
                    verify_case(xml,*chosen.pop(key))
                    if not chosen:
                        break
    assert not chosen
    save('pilot.json',dict(strata=strata,verified=sum(strata.values()),exceptions=0))


if __name__=='__main__':
    main()

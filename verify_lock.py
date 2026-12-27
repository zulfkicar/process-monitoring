"""Read-only cross-check. Never access the outcome extraction function."""
import ppm
from ppm import np, json, P, PRED, Path, sha
from evaluation import allocate, Weeks

lock = json.loads(Path('lock.json').read_text())
assert lock['manifest_sha256']==sha(P/'freeze.json')
ppm.verify(json.loads((P/'freeze.json').read_text()))
d = ppm.load()
test = d['part']=='test'
assert test.sum()==7806 and d['multi'][test].sum()==1276
assert set(d['y'][test])=={-1} and set(d['y'][~test])=={0,1}
assert len(set(d['key']))==26206
with np.load(PRED) as pred:
    assert set(pred.files)==set('key day multi channel cancel editable prevalence logistic'.split()+ppm.ARMS+ppm.ALT)
    for field in 'key day multi channel cancel editable'.split():
        np.testing.assert_array_equal(pred[field],d[field][test])
    years = pred['day']
    slots = sum((int(n)+9)//10 for n in np.unique(years,return_counts=True)[1])
    for arm in ['prevalence','logistic',*ppm.ARMS,*ppm.ALT]:
        scores = pred[arm]
        assert len(scores)==7806 and np.all((scores>=0)&(scores<=1))
        assert np.isclose(allocate(scores,years).sum(),slots)
    print('days',len(set(years)),'weeks',len(Weeks(years,ppm.CFG).names),'slots',slots)
print('Verified manifest, rows, sentinels, probability bounds and daily allocations')

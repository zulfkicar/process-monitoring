"""Post-score checks independent of the frozen files."""
import pytest
from report import rates, weekly, json, Path


def test_constant_arm_collision():
    baseline = {'ap':0.3,'bins':{'4':[100,0.47,0.3]}}
    r = {'metrics':{'multi':{'prevalence':baseline,'n':100}}}
    assert rates(r)=={'multi':{'n':100,'observed_rate':0.3}}
    baseline['ap'] = 0.4
    with pytest.raises(AssertionError):
        rates(r)
    baseline['ap'] = 0.3
    baseline['bins']['4'][0] = 99
    with pytest.raises(AssertionError):
        rates(r)


def test_weekly_and_group_totals():
    if not Path('results.json').exists():
        pytest.skip('Aggregate results absent')
    r = json.loads(Path('results.json').read_text())
    weekly(r)
    g = rates(r)
    assert g['all']['n']==g['multi']['n']+g['single']['n']
    hits = {k:round(v['observed_rate']*v['n']) for k,v in g.items()}
    assert hits['all']==hits['multi']+hits['single']


def test_weekly_totals_reproduce_net_intervals():
    """Recompute all six net intervals using the public totals alone."""
    import numpy as np

    cfg = json.loads(Path("protocol.json").read_text())
    data = json.loads(Path("results.json").read_text())
    dates = sorted(data["omit_week"])
    weeks = len(dates)
    rng = np.random.default_rng(cfg["seed"])
    counts = rng.multinomial(weeks, np.full(weeks, 1 / weeks), cfg["resamples"])
    for policy in ("full", "replacement"):
        result = data[policy]
        rows = np.array([result["weekly"][day] for day in dates])
        bootstrap = counts @ rows
        for col, key in enumerate(("all", "multi", "single"), 1):
            rate = 100 * rows[:, col].sum() / rows[:, 0].sum()
            ratios = 100 * bootstrap[:, col] / bootstrap[:, 0]
            lower, upper = np.percentile(ratios, [2.5, 97.5])
            np.testing.assert_allclose([rate, lower, upper], result[key]["net"],
                                       rtol=0, atol=1e-10)

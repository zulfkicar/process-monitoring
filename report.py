"""Render aggregate output from the frozen evaluator."""
from pathlib import Path
import json
from charts import capacity, calibration, weekly, probability


def interval(values, places=5):
    point, lo, hi = values
    return f'{point:+.{places}f} [{lo:+.{places}f}, {hi:+.{places}f}]'


def prevalence(g):
    # The frozen JSON uses the same key for the scalar and constant arm.
    # Its single occupied bin spans every row and carries the empirical rate.
    (n, _, rate), = g['prevalence']['bins'].values()
    assert n == g['n'] and abs(rate-g['prevalence']['ap']) < 1e-12
    return rate


def rates(r):
    return {name:dict(n=g['n'],observed_rate=prevalence(g)) for name,g in r['metrics'].items()}


def render(r):
    groups = [r['metrics'][g] for g in ('multi', 'single', 'all')]
    names = {'all': 'All files', 'multi': 'Multiple offers', 'single': 'One offer'}
    policies = {'full': 'All scores', 'replacement': 'Multiple offers only'}
    models = {
        'prevalence': 'Same risk for every file',
        'logistic': 'Logistic regression',
        'sequence': 'Event sequence',
        'matched': 'Events and timing',
        'ablation': 'Offer links without the first and last offer features',
        'linked': 'With offer links',
        'edited421': 'Shuffle 1',
        'edited577': 'Shuffle 2',
        'edited809': 'Shuffle 3',
    }
    multi = groups[0]
    net = r['full']['all']['net']
    lines = [
        '# Predicting Incomplete Loan Applications: Results', '',
        f"From October to December 2016, {prevalence(groups[2]):.1%} of the {groups[2]['n']:,} test applications "
        "were marked incomplete within 14 days. I compared two ways to choose which files to review.", '',
        '## The daily review list', '',
        f"I kept the number of reviews the same: {r['full']['slots']:,} over the three months. "
        f"Tracking each offer added **{net[0]:.2f} incomplete applications per 100 reviews** on average. "
        f"The 95% interval ran from {abs(net[1]):.2f} fewer to {net[2]:.2f} more. "
        "That is too uncertain to recommend changing the list.", '',
        '![Incomplete files that left or joined the daily list](capacity.svg)', '',
        'I also tried changing scores only for files with multiple offers. The overall result improved, '
        'mostly because different single-offer files now made the list.', '',
        '<details>', '<summary>Files added and dropped per 100 reviews</summary>', '',
        'Tied files shared the last places. All rows use the same total number of reviews. Brackets show 95% intervals.', '',
        '| Scores changed | Files counted | Added | Dropped | Net change |', '|---|---|---:|---:|---:|']
    for policy in policies:
        for group in names:
            lines.append(f'| {policies[policy]} | {names[group]} | ' + ' | '.join(
                interval(r[policy][group][k], 3) for k in ('gain', 'loss', 'net')) + ' |')
    lines += ['', '</details>', '', '## Prediction accuracy', '',
              'The Brier score measures how close the predicted probabilities were to the outcomes. Lower is better. '
              f"On the {multi['n']:,} applications with multiple offers, the score fell slightly, "
              f"from **{multi['matched']['brier']:.5f} to {multi['linked']['brier']:.5f}**.", '',
              '![Prediction error with real offer links compared with no links or shuffled links](probability.svg)', '',
              'I shuffled which events belonged to which offer and trained the model again. '
              'Two of the three shuffles did slightly better than the original links on the 875 files I could change. '
              'So it is hard to tell whether the correct links caused the improvement.', '',
              '<details>', '<summary>Scores for all models</summary>', '',
              'Each cell shows Brier score / average precision. Higher average precision means '
              'the model did better at ranking incomplete files near the top.', '',
              '| Model | Multiple offers | One offer | All files |', '|---|---:|---:|---:|']
    for arm, name in models.items():
        lines.append('| ' + name + ' | ' + ' | '.join(
            f"{g[arm]['brier']:.6f} / {g[arm]['ap']:.4f}" for g in groups) + ' |')
    lines += ['', 'Share marked incomplete: ' + ', '.join(
        f"{prevalence(g):.2%} for {label} ({g['n']:,} files)"
        for label, g in zip(['multiple offers', 'one offer', 'all applications'], groups)) + '.',
        '', 'The difference in Brier score with and without links was '
        f"**{interval(r['primary'], 6)}** for multiple offers. Brackets show 95% intervals.", '',
        'The table below compares the original links with each shuffle. Negative values favour the original links.', '',
        '| Comparison | All files with multiple offers | Only files I could change |', '|---|---:|---:|']
    for arm, v in r['edits'].items():
        lines.append(f"| {models[arm]} | {interval(v['multi'], 6)} | {interval(v['editable'], 6)} |")
    lines += ['', '</details>', '', '## Predicted risk and actual outcomes', '',
              'Most predictions fell between 30% and 50%. A point above the diagonal means more '
              'applications were marked incomplete than the model predicted.', '',
              '![Predicted risk and observed rates, with counts for each risk range](calibration.svg)', '',
              '## Weekly results', '',
              'The review list picked up more incomplete files in some weeks and fewer in others. '
              'The small drop in prediction error remained when I left out any one week.', '',
              '![Weekly change in files selected, and prediction error with each week left out](weekly.svg)', '',
              '<details>', '<summary>Weekly counts and results by group</summary>', '',
              'The dates are Mondays. The first and last weeks include only days in the test period. '
              'The last column compares the two models after leaving out that week.', '',
              '| Week of | Reviews | Change: all scores | Change: multiple offers only | Brier difference |',
              '|---|---:|---:|---:|---:|']
    for k, v in r['omit_week'].items():
        slots, net_files, *_ = r['full']['weekly'][k]
        lines.append(f"| {k} | {slots:.0f} | {net_files:+.2f} | {r['replacement']['weekly'][k][1]:+.2f} | {v:+.6f} |")
    labels = {'cancel False': 'No earlier offer cancellation', 'cancel True': 'Earlier offer cancellation',
              'channel O_Sent (mail and online)': 'Mail and online', 'channel O_Sent (online only)': 'Online only',
              'month 2016-10': 'October', 'month 2016-11': 'November', 'month 2016-12': 'December'}
    lines += ['', 'Brier scores for applications with multiple offers:', '',
              '| Group | Files | Marked incomplete | With links | Without links | Difference |',
              '|---|---:|---:|---:|---:|---:|']
    for key, (n, prev, p, q, d) in r['errors'].items():
        if key.startswith('multi '):
            lines.append(f'| {labels.get(key[6:], key[6:])} | {n} | {prev:.2%} | {p:.6f} | {q:.6f} | {d:+.6f} |')
    lines += ['', 'Groups and risk ranges with fewer than 20 files are not shown.', '', '</details>', '',
              '[Methods](METHODS.md) · [Observed rates](rates.json) · [Results data](results.json) · [Study plan](PROTOCOL.md)']
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    r = json.loads(Path('results.json').read_text())
    Path('rates.json').write_text(json.dumps(rates(r),indent=2)+'\n')
    Path('probability.svg').write_text(probability(r, json.loads(Path('support.json').read_text())), encoding='utf8')
    Path('calibration.svg').write_text(calibration(r),encoding='utf8')
    Path('capacity.svg').write_text(capacity(r),encoding='utf8')
    Path('weekly.svg').write_text(weekly(json.loads(Path('results.json').read_text())),encoding='utf8')
    Path('RESULTS.md').write_text(render(json.loads(Path('results.json').read_text())),encoding='utf8')

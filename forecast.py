"""One-week-ahead forecasts of first incomplete statuses. Run from this directory."""
import os
for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[var] = "1"

from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import json
import sys

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from audit import RAW, check, save
from replay import CANCEL, CREATE, DAY, EXCLUDE, SEND, TARGET, traces

START = date(2016, 1, 3)  # Sunday through Saturday, 52 complete weeks
TEST = date(2016, 10, 2)
WEEK = 7 * DAY
FEATURES = ("first", "new", "sent", "cancelled", "open", "mean4", "multi")
NAMES = ("Previous week", "Four-week mean", "Linear regression", "Random forest")
OUTPUT = Path("forecast.json")


def daily_counts(stream):
    days = defaultdict(Counter)
    seen = set()
    for key, events in stream:
        if key in seen or not events:
            raise ValueError("Duplicate or empty trace")
        seen.add(key)
        first = min(e.at for e in events)
        days[first.date()]["new"] += 1
        days[first.date()]["open_delta"] += 1
        exit_at = min((e.at for e in events if e.name in EXCLUDE), default=None)
        if exit_at:
            days[exit_at.date()]["open_delta"] -= 1
        target = min((e.at for e in events if e.name == TARGET), default=None)
        if target:
            days[target.date()]["first"] += 1
        offers = set()
        for e in sorted(events, key=lambda event: event.at):
            d = days[e.at.date()]
            d["events"] += 1
            d["sent"] += int(e.name in SEND)
            d["cancelled"] += int(e.name == CANCEL)
            if e.name == CREATE:
                if not e.ref or e.ref in offers:
                    raise ValueError("Ambiguous creation")
                offers.add(e.ref)
                if len(offers) == 2 and (exit_at is None or e.at < exit_at):
                    d["multi_delta"] += 1
                    if exit_at:
                        days[exit_at.date()]["multi_delta"] -= 1
    return days


def aggregate(days):
    weeks = []
    active = multiple = 0
    for day in sorted(d for d in days if d < START):
        active += days[day]["open_delta"]
        multiple += days[day]["multi_delta"]
    for i in range(52):
        start = START + i * WEEK
        counts = Counter()
        for j in range(7):
            row = days.get(start + j * DAY)
            if not row or not row["events"]:
                raise ValueError("Missing calendar coverage")
            counts.update(row)
            active += row["open_delta"]
            multiple += row["multi_delta"]
            if not 0 <= multiple <= active:
                raise ValueError("Invalid outstanding counts")
        weeks.append(dict(start=start.isoformat(), first=counts["first"], new=counts["new"],
                          sent=counts["sent"], cancelled=counts["cancelled"],
                          open=active, multi=multiple))
    return weeks


def inputs(past):
    last = past[-1]
    return [last[k] for k in FEATURES[:5]] + [
        sum(w["first"] for w in past[-4:]) / 4, last["multi"]]


def predict(past):
    x = np.array([inputs(past[:i]) for i in range(4, len(past)+1)])
    y = [w["first"] for w in past[4:]]
    predictions = dict(zip(NAMES[:2], (x[-1, 0], x[-1, 5])))
    for name, model in zip(NAMES[2:], (
            LinearRegression(),
            RandomForestRegressor(n_estimators=200, min_samples_leaf=3, random_state=351, n_jobs=1))):
        for suffix, width in (("", 7), (" without multi", 6)):
            model.fit(x[:-1, :width], y)
            predictions[name+suffix] = max(0., float(model.predict(x[-1:, :width])[0]))
    return predictions


def scores(rows):
    result = {}
    for name in rows[0]["predictions"]:
        err = np.array([r["predictions"][name]-r["actual"] for r in rows])
        result[name] = dict(mae=float(np.mean(abs(err))), rmse=float(np.sqrt(np.mean(err**2))))
    return result


def backtest(weeks):
    rows = []
    for i, week in enumerate(weeks):
        if week["start"] >= TEST.isoformat():
            pred = predict(weeks[:i])
            rows.append(dict(start=week["start"], actual=week["first"], predictions=pred))
    return dict(history=[w["first"] if w["first"] >= 20 else None for w in weeks],
                weeks=rows, scores=scores(rows))


if __name__ == "__main__":
    if sys.argv[1:] == ["--charts"]:
        report = json.loads(OUTPUT.read_text())
    elif not sys.argv[1:]:
        check()
        days = daily_counts(traces(RAW))
        if sum(d["new"] for d in days.values()) != 31509 or sum(d["events"] for d in days.values()) != 1202267:
            raise ValueError("Unexpected log totals")
        weeks = aggregate(days)
        save(Path("private/forecast_inputs.json"), weeks)
        report = backtest(weeks)
        save(OUTPUT, report)
        print(report["scores"],flush=True)
    else:
        raise SystemExit("Usage: python forecast.py [--charts]")
    from forecast_charts import draw
    draw(report)

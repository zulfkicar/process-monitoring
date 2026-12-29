from datetime import UTC, datetime, timedelta
from pathlib import Path
import json
from xml.etree import ElementTree as ET

import pytest
from forecast import START, TEST, DAY, WEEK, aggregate, backtest, daily_counts, scores
from forecast_charts import timeline, errors
from replay import Event, TARGET, CREATE, SEND


def test_first_status_and_outstanding_counts():
    t = datetime(2016,1,10,tzinfo=UTC)
    events = [Event(t-DAY,CREATE,ref="a"),Event(t-DAY,CREATE,ref="b"),
              Event(t-timedelta(seconds=1),SEND[0],ref="b")]
    coverage = [Event(t+(i-7)*DAY,"other") for i in range(364)]
    def run(trace):
        return aggregate(daily_counts([("background",coverage),("case",trace)]))
    full = run([Event(t+WEEK,TARGET),Event(t,TARGET)]+events)
    assert full[0]==run(events)[0]
    assert full[0]["open"]==2 and full[0]["multi"]==1 and full[0]["sent"]==1
    assert full[1]["open"]==1 and full[1]["multi"]==0
    assert [w["first"] for w in full[:3]]==[0,1,0]
    with pytest.raises(ValueError,match="coverage"):
        run_days = daily_counts([("background",coverage[1:])])
        aggregate(run_days)


def test_future_cannot_change_prediction():
    weeks = [dict(start=(START+i*WEEK).isoformat(),first=20+i,new=i,sent=2*i,
                  cancelled=1,open=4,multi=1) for i in range(40)]
    assert weeks[-1]["start"]==TEST.isoformat()
    a = backtest(weeks)["weeks"][0]["predictions"]
    weeks[-1].update(first=900,new=999,sent=12,multi=0,open=200,cancelled=99)
    assert a==backtest(weeks)["weeks"][0]["predictions"]
    assert a["Previous week"]==58 and a["Four-week mean"]==56.5


def test_aggregate_outputs():
    r = json.loads(Path("forecast.json").read_text())
    assert len(r["history"])==52 and len(r["weeks"])==13
    assert r["scores"]==scores(r["weeks"])
    for i,w in enumerate(r["weeks"],39):
        assert w["start"]==(START+i*WEEK).isoformat()
        assert w["actual"]==r["history"][i]
        assert w["predictions"]["Previous week"]==r["history"][i-1]
        assert w["predictions"]["Four-week mean"]==sum(r["history"][i-4:i])/4
    for name,chart in [("weekly",timeline(r,True)),("errors",errors(r)),("history",timeline(r,False))]:
        assert chart==Path(f"forecast_{name}.svg").read_text(encoding="utf8")
        assert ET.fromstring(chart).get("role")=="img"

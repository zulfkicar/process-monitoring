"""Aggregate-only charts, using the same graphic conventions as the study."""
from pathlib import Path
from datetime import date, timedelta
from vector import Panel, INK, SIGNAL, SUB


def timeline(r, detail):
    title = ("First incomplete statuses per week" if not detail else
             "Weekly forecasts compared with recorded counts")
    f = Panel(335, title, "Weeks start on Sunday in 2016. Counts include each application once.")
    f.text(24, 30, title, size=20, bold=True)
    if detail:
        f.text(690, 30, "●  Recorded", size=16, bold=True)
        f.text(815, 30, "○  Linear regression", size=16, bold=True, color=SIGNAL)
        values = [w["actual"] for w in r["weeks"]]
        start = date.fromisoformat(r["weeks"][0]["start"])
    else:
        values = r["history"]
        start = date(2016, 1, 3)
    def x(i):
        return 70 + i * 880 / (len(values)-1)
    def y(v):
        return 255 - v * 0.4
    if not detail:
        f.box(x(38.5), 55, 963-x(38.5), 200, "#fbecef")
    for tick in range(0,501,100):
        f.rule(60,y(tick),965,y(tick),"#dedee1",1)
        f.text(48,y(tick)+5,tick,"end",15,color=SUB)
    for i in range(len(values)):
        day = start + timedelta(weeks=i)
        if detail or day.day<=7:
            f.text(x(i),281,day.strftime("%d %b" if detail else "%b"),"middle",14)
    series = [(values, INK)]
    if detail:
        series.append(([w["predictions"]["Linear regression"] for w in r["weeks"]],SIGNAL))
    for numbers, color in series:
        for i,v in enumerate(numbers):
            if v is None:
                continue
            if i and numbers[i-1] is not None:
                f.rule(x(i-1),y(numbers[i-1]),x(i),y(v),color,2.6,
                       "7 4" if color==SIGNAL else "")
        if detail:
            for i,v in enumerate(numbers):
                f.parts.append(f'<circle cx="{x(i)}" cy="{y(v)}" r="5" fill="{color if color==INK else "white"}" stroke="{color}" stroke-width="2"/>')
    note = ("Dates mark the start of each forecast week. Each forecast uses only earlier weeks."
            if detail else "Shading marks the 13 forecast weeks. The first week had fewer than 20 cases and is hidden.")
    f.text(24,318,note,size=15,color=SUB)
    return f.svg()


def errors(r):
    f = Panel(270,"Weekly forecast errors","Shorter bars indicate smaller errors in applications per week.")
    for left,metric,label in [(225,"mae","Mean absolute error"), (616,"rmse","Root mean squared error")]:
        f.text(left,32,label,size=18,bold=True)
        for i,name in enumerate(("Previous week","Four-week mean","Linear regression","Random forest")):
            value = r["scores"][name][metric]
            top = 58+44*i
            if metric=="mae":
                f.text(24,top+15,name,size=16)
            width = value * 2.7
            f.box(left,top,width,19,SIGNAL if name=="Linear regression" else SUB)
            f.text(left+width+10,top+15,f"{value:.1f}",size=16,bold=True)
    f.text(24,252,"Errors are measured in applications per week. Lower is better for both measures.",size=15,color=SUB)
    return f.svg()


def draw(r):
    for name,svg in [("history",timeline(r,False)),("weekly",timeline(r,True)),("errors",errors(r))]:
        Path(f"forecast_{name}.svg").write_text(svg,encoding="utf8")

"""Editable study figures. Only aggregate results enter the graphics."""

from datetime import date
from math import ceil, floor, isclose
from vector import Panel, INK, SUB, SIGNAL

MONTH = {10: "Oct", 11: "Nov", 12: "Dec"}
NAMES = {"all": "All applications", "multi": "Multiple offers", "single": "One offer"}


def scale(low, high, left, right):
    def project(x):
        if not low <= x <= high:
            raise ValueError(f"Value {x} outside [{low}, {high}]")
        return left + (x - low) * (right - left) / (high - low)

    return project


def signed(x, places=2):
    return f"{x:+.{places}f}".replace("-", "−") if x else "0"


def probability(r, support):
    main = r["primary"]
    altered = [
        (key.removeprefix("edited"), row["editable"])
        for key, row in sorted(r["edits"].items())
    ]
    if len(altered) != 3:
        raise ValueError("Expected the three prespecified reassignment seeds.")
    f = Panel(
        500,
        "How tracking each offer affects prediction error",
        "Below zero, tracking the original offers helped. "
        "Changing the links at random gave mixed results.",
    )
    f.text(95, 28, "Without offer links", size=16, bold=True)
    f.text(95, 50, f"{r['metrics']['multi']['n']:,} multiple-offer cases", color=SUB)
    f.text(395, 28, "With shuffled offer links", size=16, bold=True)
    f.text(
        395,
        50,
        f"The same {support['test']['changed']:,} applications in each test",
        color=SUB,
    )
    f.rule(344, 18, 344, 425, "#c3c3c5", 1)
    y = scale(-1.2, 0.9, 334, 75)
    f.rule(91, 75, 91, 334, INK)
    for i in range(-4, 4):
        v = i * 0.3
        f.rule(85, y(v), 91, y(v), INK)
        f.text(78, y(v) + 5, signed(v, 1), "end", 13)
    f.text(24, 204, "Change in Brier score (× 1,000)", "middle", 14, rotate=True)
    f.rule(91, y(0), 965, y(0), SUB, 1.25)
    f.rule(91, 334, 965, 334, INK)
    for i, (label, values) in enumerate(
        [("Events only", main)] + [("Shuffle " + str(i), v) for i, (_, v) in enumerate(altered, 1)]
    ):
        x = [219, 453, 663, 873][i]
        point, lo, hi = [v * 1000 for v in values]
        if not lo <= point <= hi:
            raise ValueError("Review interval placement")
        ink = SIGNAL if i == 0 else INK
        f.rule(x, y(lo), x, y(hi), ink, 2.4)
        for end in (lo, hi):
            f.rule(x - 10, y(end), x + 10, y(end), ink, 2)
        f.box(x - 7, y(point) - 4.5, 14, 9, ink)
        f.text(
            x + 17,
            y(point) + (18 if abs(point) < 0.09 else 5),
            signed(point, 3),
            color=ink,
            bold=True,
        )
        f.rule(x, 334, x, 341, INK)
        f.text(x, 363, label, "middle", 15, bold=True)
        f.text(x, 398, f"[{signed(lo, 3)}, {signed(hi, 3)}]", "middle")
    f.text(24, 398, "95% CI", bold=True)
    f.rule(24, 432, 976, 432, "#9b9c9f")
    f.text(
        24,
        457,
        "Below zero, the model with the original offer links made better predictions.",
    )
    f.text(
        24,
        480,
        f"The lines show 95% intervals based on 2,000 resamples of the same {len(r['omit_week'])} weeks.",
        size=13,
        color=SUB,
    )
    return f.svg()


def capacity(r):
    f = Panel(
        434,
        "How offer links change the review list",
        "The bars count applications later marked incomplete. "
        "The model added some to the list and dropped others.",
    )
    f.text(18, 26, "Scores changed", size=15, bold=True)
    f.text(324, 26, "Left the list", "middle", 15, bold=True)
    f.text(593, 26, "Joined the list", "middle", 15, bold=True)
    f.text(785, 26, "Net", "end", 15, bold=True)
    f.text(902, 26, "95% interval", "middle", 15, bold=True)
    extent = max(
        group[k][0]
        for a in ("full", "replacement")
        for g in NAMES
        for group in [r[a][g]]
        for k in ("loss", "gain")
    )
    bound = 2 * ceil(extent / 2)
    x = scale(-bound, bound, 235, 687)
    f.rule(x(0), 41, x(0), 323, INK, 1.2)
    for i, (arm, title) in enumerate(
        [
            ("full", "All scores"),
            ("replacement", "Only files with multiple offers"),
        ]
    ):
        top = 61 + i * 143
        f.text(18, top, title, bold=True)
        for j, (key, name) in enumerate(NAMES.items()):
            y = top + 25 + 33 * j
            row = r[arm][key]
            left, right = row["loss"][0], row["gain"][0]
            f.box(x(-left), y - 8, x(0) - x(-left), 16, "#4d5055")
            f.box(x(0), y - 8, x(right) - x(0), 16, SIGNAL)
            f.text(34, y + 5, name, bold=not j)
            f.text(x(-left) - 8, y + 5, f"{left:.2f}", "end", 13)
            f.text(x(right) + 8, y + 5, f"{right:.2f}", size=13)
            net, lo, hi = row["net"]
            f.text(785, y + 5, signed(net), "end", bold=not j)
            f.text(902, y + 5, f"[{signed(lo)}, {signed(hi)}]", "middle", bold=not j)
        if not i:
            f.rule(18, 176, 976, 176, "#bbbcc0")
    f.rule(x(-bound), 323, x(bound), 323, INK)
    for k in range(-bound, bound + 1, 2):
        f.rule(x(k), 323, x(k), 329, INK)
        f.text(x(k), 346, abs(k), "middle", 13)
    f.text(x(0), 369, "Incomplete applications per 100 review slots", "middle", 14)
    f.text(
        18,
        396,
        f"The list had {r['full']['slots']:,} places in total. Tied applications shared the last places.",
    )
    f.text(
        18,
        418,
        "Net change = files added − files dropped, per 100 reviews. The interval applies to the net change.",
        size=13,
        color=SUB,
    )
    return f.svg()


def calibration(r):
    """Plot actual bin means rather than bin midpoints; never invent a connecting curve."""
    bands = sorted(
        {
            int(k)
            for g in r["metrics"].values()
            for m in ("matched", "linked")
            for k in g[m]["bins"]
        }
    )
    if not bands or len(bands) > 4:
        raise ValueError(
            "Review the study layout for a different number of occupied bins"
        )
    points = [
        value
        for g in r["metrics"].values()
        for m in ("matched", "linked")
        for triple in g[m]["bins"].values()
        for value in triple[1:]
    ]
    low = min(25, 5 * floor(min(points) * 20))
    high = max(75, 5 * ceil(max(points) * 20))
    ticks = list(range(low, high + 1, 10))
    if high != ticks[-1]:
        ticks.append(high)
    f = Panel(
        593,
        "Predicted and actual rates of incomplete applications",
        "The closer a point is to the diagonal, the closer the prediction was to the actual rate.",
    )
    f.round(86, 21, INK)
    f.text(103, 26, "Events only")
    f.triangle(268, 21, SIGNAL)
    f.text(284, 26, "With offer links")
    f.rule(449, 21, 482, 21, SUB, 1.6, "6 5")
    f.text(493, 26, "Predicted = actual")
    f.text(968, 26, "October–December 2016", "end", color=SUB)
    for i, (name, label) in enumerate(NAMES.items()):
        left = 78 + 319 * i
        g = r["metrics"][name]
        f.text(left + 113, 65, f"{label}  (n = {g['n']:,})", "middle", 15, bold=True)
        x = scale(low, high, left, left + 226)
        y = scale(low, high, 313, 87)
        f.rule(left, 87, left, 313, INK)
        f.rule(left, 313, left + 226, 313, INK)
        f.rule(left, 313, left + 226, 87, SUB, 1.5, "6 5")
        for value in ticks:
            f.rule(left - 5, y(value), left, y(value), INK)
            f.text(left - 10, y(value) + 5, value, "end", 13)
            f.rule(x(value), 313, x(value), 318, INK)
            f.text(x(value), 336, value, "middle", 13)
        if i == 0:
            f.text(18, 200, "Marked incomplete (%)", "middle", 14, rotate=True)
            f.text(18, 416, "Share of cases (%)", "middle", 14, rotate=True)
        f.text(left + 113, 358, "Predicted risk (%)", "middle")
        height = scale(0, 60, 461, 381)
        f.rule(left, 381, left, 461, INK)
        f.rule(left, 461, left + 226, 461, INK)
        for k in [0, 30, 60]:
            f.rule(left - 5, height(k), left, height(k), INK)
            f.text(left - 10, height(k) + 4, k, "end", 13)
        for j, band in enumerate(bands):
            center = left + (j + 0.5) * 226 / len(bands)
            f.text(center, 480, f"{band * 10}–{10 * (band + 1)}", "middle", 13)
            for offset, method in enumerate(["matched", "linked"]):
                record = g[method]["bins"].get(str(band))
                n, p, q = record or (None, None, None)
                ycount = 502 + offset * 19
                if not j:
                    if offset:
                        f.triangle(left - 9, ycount - 5, SIGNAL)
                    else:
                        f.round(left - 9, ycount - 5, INK)
                f.text(center, ycount, f"{n:,}" if record else "–", "middle", 13)
                if record is None:
                    continue
                if n < 20 or not 0 <= q <= 1 or min(int(10 * p), 9) != band:
                    raise ValueError("Suppressed, out-of-range or misclassified bin")
                if offset:
                    f.triangle(x(100 * p), y(100 * q), SIGNAL)
                else:
                    f.round(x(100 * p), y(100 * q), INK)
                base = height(100 * n / g["n"])
                f.box(
                    center - 18 + offset * 19,
                    base,
                    17,
                    461 - base,
                    SIGNAL if offset else "white",
                    SIGNAL if offset else INK,
                    1.25,
                )
    f.rule(23, 538, 975, 538)
    f.text(
        24,
        560,
        "The bars show the share of applications in each risk range. The numbers below count applications.",
        size=13,
    )
    f.text(
        24,
        581,
        "Only a few predictions fell in the 50–60% range. Ranges with fewer than 20 applications are hidden.",
        size=13,
        color=SUB,
    )
    return f.svg()


def weekly(r):
    keys = sorted(r["omit_week"])
    for arm in ("full", "replacement"):
        block = r[arm]
        values = block["weekly"]
        assert sorted(values) == keys
        assert isclose(sum(v[0] for v in values.values()), block["slots"])
        assert all(isclose(v[1], v[2] + v[3], abs_tol=1e-9) for v in values.values())
        for j, label in enumerate(NAMES, 1):
            metric = block[label]
            assert isclose(
                metric["gain"][0] - metric["loss"][0], metric["net"][0], abs_tol=1e-9
            )
            assert isclose(
                sum(v[j] for v in values.values()) * 100 / block["slots"],
                metric["net"][0],
                abs_tol=1e-9,
            )
    f = Panel(
        617,
        "Weekly changes in reviews and prediction error",
        "Some weeks the review list included more files later marked incomplete. Other weeks it included fewer. "
        "The prediction error stayed lower whichever week was left out.",
    )
    if len(keys) != 14:
        raise ValueError("The locked study spans 14 calendar weeks.")

    def x(i):
        return 110 + 65 * i

    y = scale(-4.5, 4.5, 273, 63)
    f.text(68, 26, "Change in incomplete applications found each week", size=16, bold=True)
    f.box(583, 15, 14, 12, INK)
    f.text(605, 26, "All scores")
    f.box(770, 15, 14, 12, SIGNAL)
    f.text(792, 26, "Multiple offers only")
    f.rule(71, y(0), 980, y(0), INK, 1.2)
    f.rule(71, y(-4), 71, y(4), INK)
    for tick in [-4, -2, 0, 2, 4]:
        f.rule(66, y(tick), 71, y(tick), INK)
        f.text(60, y(tick) + 4, signed(tick, 0), "end", 13)
    f.text(21, 169, "Net change (files)", "middle", 14, rotate=True)
    f.text(
        68,
        310,
        "Change in prediction error with one week left out",
        size=16,
        bold=True,
    )
    f.rule(757, 306, 793, 306, SUB, 1.6, "6 4")
    f.text(802, 310, "All weeks included")
    lower = scale(-0.75, 0, 478, 343)
    f.rule(71, 343, 71, 478, INK)
    f.rule(71, 343, 980, 343, INK)
    f.rule(71, 478, 980, 478, INK)
    for tick in [-0.75, -0.50, -0.25, 0]:
        f.rule(66, lower(tick), 71, lower(tick), INK)
        f.text(61, lower(tick) + 5, "0" if not tick else f"{tick:.2f}", "end", 13)
    f.text(19, 410, "Brier change (× 1,000)", "middle", 14, rotate=True)
    ref = lower(1000 * r["primary"][0])
    f.rule(71, ref, 980, ref, SUB, 1.7, "6 4")
    prev = None
    for i, key in enumerate(keys):
        cx = x(i)
        for j, (arm, col) in enumerate([("full", INK), ("replacement", SIGNAL)]):
            change = r[arm]["weekly"][key][1]
            f.box(
                cx - 20 + 21 * j, min(y(0), y(change)), 19, abs(y(change) - y(0)), col
            )
            if not change:
                f.rule(cx - 20 + 21 * j, y(0), cx - 1 + 21 * j, y(0), col, 3)
        cy = lower(1000 * r["omit_week"][key])
        if prev:
            f.rule(*prev, cx, cy, SIGNAL, 2.1)
        f.box(cx - 4, cy - 4, 8, 8, SIGNAL)
        prev = (cx, cy)
        day = max(date(2016, 10, 1), date.fromisoformat(key))
        f.rule(cx, 478, cx, 483, INK)
        f.text(cx, 500, f"{day.day} {MONTH[day.month]}", "middle", 13)
        f.text(cx, 527, round(r["full"]["weekly"][key][0]), "middle", 13)
    f.text(68, 500, "Start", "end", 13, bold=True)
    f.text(68, 527, "Slots", "end", 13, bold=True)
    f.rule(23, 546, 980, 546)
    f.text(
        23,
        571,
        "October–December 2016. The first and last weeks are partial. Tied files shared a place.",
    )
    f.text(
        23,
        595,
        "Every point stays below zero. No single week explains the drop in prediction error.",
        size=13,
        color=SUB,
    )
    return f.svg()

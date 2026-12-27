"""Check the published aggregate results without the loan log or ML packages."""
import hashlib
from itertools import product
import json
from math import isclose
from pathlib import Path

import report

ROOT = Path(__file__).resolve().parent
GROUPS = ("all", "multi", "single")


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def equal(a, b, message):
    require(isclose(a, b, rel_tol=1e-11, abs_tol=1e-11), f"{message}: {a} != {b}")


def check_snapshot():
    checks = load("checksums.json")
    for name, expected in checks.items():
        require(Path(name).name == name, "Unexpected manifest path")
        actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        require(expected == actual, f"{name} differs from the published study")
    lock = load("lock.json")
    require(checks["PROTOCOL.md"] == lock["protocol"], "Protocol changed")
    require(checks["protocol.json"] == lock["config"], "Configuration changed")
    require(lock["test_n"] == load("audit.json")["funnel"]["test"], "Test size changed")


def check_cohort(scores, audit, support):
    counts = audit["funnel"]
    require(sum(counts.values()) == audit["applications"], "Application count")
    require(not audit["gaps"], "Recording gaps")
    for part in ("train", "tune", "cal", "test"):
        edits = support[part]
        require(0 <= edits["changed"] <= edits["valid"] <= edits["attempted"]
                <= audit["detail"][part]["multi"] <= counts[part], "Edit support")
    expected = {"all": counts["test"], "multi": audit["detail"]["test"]["multi"]}
    expected["single"] = expected["all"] - expected["multi"]
    for key, n in expected.items():
        require(scores["metrics"][key]["n"] == n, f"{key}: wrong group size")


def check_models(scores, config, development):
    expected = set(product(config["length"], config["depth"], config["trees"]))
    for arm, trials in development["grid"].items():
        require({tuple(t[1:]) for t in trials} == expected and len(trials) == len(expected),
                f"{arm}: tuning grid")
        require(min(trials)[1:] == development["choices"][arm], f"{arm}: tuning winner")

    metrics = scores["metrics"]
    edits = {"edited" + str(s) for s in config["alternative_seeds"]}
    require(set(scores["edits"]) == edits, "Missing edit trial")
    arms = {"prevalence", "logistic", "sequence", "matched", "ablation", "linked"} | edits
    positives = {}
    for group in GROUPS:
        m = metrics[group]
        require(set(m) == arms | {"n"}, f"{group}: model list")
        n = m["n"]
        rate = report.prevalence(m)
        positives[group] = round(rate * n)
        equal(positives[group], rate * n, "Positive count")
        for arm in arms:
            spec = m[arm]
            require(0 <= spec["brier"] <= 1 and 0 <= spec["ap"] <= 1, "Invalid score")
            shown = 0
            for key, (size, pred, obs) in spec["bins"].items():
                low = int(key) / 10
                require(config["small_cell"] <= size <= n and 0 <= obs <= 1
                        and 0 <= low <= 0.9 and low <= pred <= low + 0.1, "Risk bin")
                equal(size * obs, round(size * obs), "Bin positives")
                shown += size
            # Bins below the protocol's count threshold were not released.
            omitted_bins = 10 - len(spec["bins"])
            require(0 <= n - shown <= omitted_bins * (config["small_cell"]-1), "Bin sizes")
        for arm in edits:
            equal(m["linked"]["brier"] - m[arm]["brier"],
                  scores["edits"][arm][group][0], "Edited contrast")
        for factor in ("month", "channel", "cancel"):
            rows = [v for k, v in scores["errors"].items() if k.startswith(f"{group} {factor} ")]
            for size, obs, linked, matched, diff in rows:
                require(size >= config["small_cell"], "Suppressed slice")
                equal(linked - matched, diff, "Slice contrast")
            if sum(v[0] for v in rows) == n:
                equal(sum(v[0] * v[1] for v in rows), positives[group], "Slice positives")
                for i, label in ((2, "linked"), (3, "matched")):
                    equal(sum(v[0] * v[i] for v in rows) / n, m[label]["brier"], label)
            else:
                require(factor == "cancel" and 0 < n-sum(v[0] for v in rows) < config["small_cell"],
                        "Missing slice")
    require(positives["all"] == positives["single"] + positives["multi"], "Outcome totals")
    for arm in arms:
        total = sum(metrics[g]["n"] * metrics[g][arm]["brier"] for g in ("multi", "single"))
        equal(total / metrics["all"]["n"], metrics["all"][arm]["brier"], f"{arm} Brier")
    m = metrics["multi"]
    equal(m["linked"]["brier"] - m["matched"]["brier"], scores["primary"][0], "Primary")


def check_reviews(scores):
    for policy in ("full", "replacement"):
        table = scores[policy]
        weekly = table["weekly"]
        require(set(weekly) == set(scores["omit_week"]), "Missing week")
        equal(sum(v[0] for v in weekly.values()), table["slots"], "Weekly slots")
        for slots, added, multi, single in weekly.values():
            equal(multi + single, added, "Weekly review total")
            require(slots > 0 and abs(added) <= slots + 1e-10, "Impossible weekly count")
        for col, key in enumerate(GROUPS, 1):
            item = table[key]
            equal(item["gain"][0] - item["loss"][0], item["net"][0], "Gain minus loss")
            net = sum(row[col] for row in weekly.values()) * 100 / table["slots"]
            equal(net, item["net"][0], f"{policy}: {key} review change")
    for k in ("slots", "baseline_hits"):
        equal(scores["full"][k], scores["replacement"][k], "Different baseline")
    for week, row in scores["full"]["weekly"].items():
        equal(row[0], scores["replacement"]["weekly"][week][0], "Different week size")
    # Require all three pre-specified conditions, including multi-offer gains.
    advance = (scores["primary"][2] < 0 and
               all(scores["replacement"][g]["net"][1] > 0 for g in ("all", "multi")) and
               all(entry["editable"][0] < 0 for entry in scores["edits"].values()))
    require(scores["trial_gate"] is advance, "Conclusion differs from protocol")


def check_rendering(scores, support):
    generated = {
        "RESULTS.md": report.render(scores),
        "probability.svg": report.probability(scores, support),
        "capacity.svg": report.capacity(scores),
        "calibration.svg": report.calibration(scores),
        "weekly.svg": report.weekly(scores),
    }
    require(report.rates(scores) == load("rates.json"), "Observed rates")
    for name, text in generated.items():
        require((ROOT / name).read_text(encoding="utf-8") == text, f"Stale {name}")


def main():
    check_snapshot()
    scores = load("results.json")
    support = load("support.json")
    check_cohort(scores, load("audit.json"), support)
    check_models(scores, load("protocol.json"), load("development.json"))
    check_reviews(scores)
    check_rendering(scores, support)
    print("Published checksums, counts, model scores, review lists and figures agree.")
    print(f'{scores["metrics"]["all"]["n"]:,} applications, {scores["full"]["slots"]} slots, '
          f'{len(scores["omit_week"])} weeks. Criteria for a further trial met: {scores["trial_gate"]}.')


if __name__ == "__main__":
    main()

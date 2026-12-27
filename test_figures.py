"""Check edits, uncertainty markers, source sensitivity and vector integrity."""

from pathlib import Path
import json
from copy import deepcopy
from xml.etree import ElementTree as ET
import pytest

import charts


def test_publication_figures():
    r = json.loads(Path("results.json").read_text())
    support = json.loads(Path("support.json").read_text())
    for name, fn in [
        ("probability", lambda d: charts.probability(d, support)),
        ("capacity", charts.capacity),
        ("weekly", charts.weekly),
        ("calibration", charts.calibration),
    ]:
        svg = fn(r)
        assert svg == Path(name + ".svg").read_text(encoding="utf8")
        root = ET.fromstring(svg)
        assert root.get("role") == "img"
        assert root.find("{*}title").text and root.find("{*}desc").text
        assert not root.findall(".//{*}image") and not root.findall(".//{*}script")
    other = deepcopy(r)
    other["primary"][0] = -0.0007
    assert charts.probability(other, support) != charts.probability(r, support)
    assert charts.weekly(other) != charts.weekly(r)
    other["full"]["all"]["net"][0] = 0.32
    assert charts.capacity(other) != charts.capacity(r)
    other["metrics"]["all"]["matched"]["bins"]["4"][0] = 3
    with pytest.raises(ValueError):
        charts.calibration(other)

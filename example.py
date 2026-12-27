"""Replay an invented application using the feature functions from the study."""
import argparse
import csv
from datetime import UTC, datetime
import json
from pathlib import Path

from edits import alternatives
from replay import Event, flat, linked, origin, snapshot

EXAMPLE = Path(__file__).with_name("example.csv")


def read_events(stream):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != ["time", "activity", "offer"]:
        raise ValueError("Expected header: time,activity,offer")
    events = []
    for row in reader:
        if len(row) != 3:
            raise ValueError(f"Line {reader.line_num}: expected three columns")
        stamp, name, ref = map(str.strip, row)
        try:
            at = datetime.fromisoformat(stamp)
        except ValueError as err:
            raise ValueError(f"Line {reader.line_num}: invalid timestamp") from err
        if at.utcoffset() is None:
            raise ValueError(f"Line {reader.line_num}: include a UTC offset or Z")
        if not name.startswith(("O_", "A_", "W_")):
            raise ValueError(f"Line {reader.line_num}: expected a BPI activity name")
        events.append(Event(at.astimezone(UTC), name, ref=ref or None))
    return events


def features(events):
    review = origin(events)
    if review is None:
        raise ValueError("No offer was sent")
    state = snapshot(events, review)
    if isinstance(state, str):
        raise ValueError("Ineligible history: " + state)
    base = flat(state, 8)
    per_offer = linked(state.paths, review)
    return state, base, per_offer


def describe(events):
    state, base, per_offer = features(events)
    return {
        "review_utc": state.t.isoformat(),
        "offers": base["r.offers"],
        "sends": base["r.dispatches"],
        "cancellations": base["r.cancel"],
        "hours_since_last_uncancelled_send": (
            None if per_offer["c.latest_missing"] else per_offer["c.latest"]
        ),
        "earliest_offer_cancelled_fraction": per_offer["c.early"],
    }


def demonstration(events):
    """Change only which offer the noon cancellation belongs to."""
    state, base, first = features(events)
    other = [event._replace(ref="B") if event.name == "O_Cancelled" else event
             for event in events]
    alt, comparison, second = features(other)
    if (base != comparison or first == second or
            alt.paths not in alternatives(state)[2]):
        raise ValueError("The example must isolate one valid change of link")
    return {"cancel_A": describe(events), "cancel_B": describe(other),
            "same_event_and_timing_features": True,
            "different_offer_features": sorted(k for k in first.keys() | second.keys()
                                               if first.get(k) != second.get(k))}


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("file", nargs="?", type=Path,
                         help="CSV for one application. Omit for both example histories.")
    args = command.parse_args()
    try:
        with (args.file or EXAMPLE).open(encoding="utf-8-sig", newline="") as stream:
            events = read_events(stream)
        result = describe(events) if args.file else demonstration(events)
    except (ValueError, OSError, csv.Error, OverflowError) as exc:
        command.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

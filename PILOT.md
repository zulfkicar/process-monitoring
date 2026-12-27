# Prefix audit

The [pinned source](source.json) matched the expected 29,658,747 bytes and SHA-256. The [official description](https://research.tue.nl/p/en/datasets/bpi-challenge-2017) places the end of observation on 1 February 2017. At least one event appears on every UTC date through 31 January. This checks global recording, without ruling out local omissions. Earlier whole-log profiling and structural diagnostics had already been seen.

The [experiment commands](METHODS.md#reproduce-the-results) used Python 3.13.7 and [pinned packages](requirements.txt). Streaming XML yielded 1,202,267 events and 31,509 distinct applications. Both dispatch spellings matched, with complete lifecycle only. There were 147 without dispatch, 313 outside 2016, 4,045 purged and 798 excluded by status. No retained prefix had conflicting keys, timestamp ties or repeats in the projected fields. A later non-exclusion application activity followed A_Incomplete in 7,017 development traces before status filtering. That observation alone cannot classify formal reopenings.

| Review | Purged | Retained | Multiple | Multi positives | Attempted cases | Valid cases | Changed cases |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train | 1,318 | 12,002 | 1,911 | 703 | 1,911 | 1,254 | 1,246 |
| Tune | 1,279 | 4,695 | 838 | 317 | 838 | 625 | 618 |
| Calibrate | 1,448 | 1,703 | 204 | 74 | 204 | 137 | 134 |
| Locked | 0 | 7,806 | 1,276 | sealed at pilot | 1,276 | 878 | 875 |

All supplied split counts matched. Tuning contained 317 positives and 521 negatives. Feature changes in 618/838 cases exceed the 84-case threshold. One locked prefix reached the edit cap. The training census supports eight offer paths, with institutional validity still uncertain. A timing pass over the cached cohort, including edit enumeration, took 0.73 CPU seconds. The final depth-5, 300-tree benchmark used 1.95 CPU seconds.

[Independent reconstruction](pilot.py) parsed raw XML fragments with a separate field extractor, Unix-day ceiling and direct joins. The first qualifying development examples comprised ten cancellations, ten editable non-cancellations, five unresolved multi cases and five singletons. All 30 matched visible events, review time, offer histories and label. Suffix substitutions preserved inputs. This was an automated check. No human adjudication took place. Synthetic tests supply tied events absent from the retained data and exercise scoring through a daily cutoff.

There were enough examples to compare the two models. The [main study](RESULTS.md) tests whether the original links help more than plausible alternative links, then counts which files move on and off the daily review list.

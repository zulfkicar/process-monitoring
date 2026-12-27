# Checks before scoring

This note describes the point at which the predictions were fixed, before October–December outcomes were extracted. [Results](RESULTS.md) are now available.

The [prediction manifest](lock.json) had SHA-256 `d14f2a38a242e976316c6c6a9c0da2ea6fcf39a1e3e3bb32cdefb47909a187d1`. The original files remain private. The [read-only check](verify_lock.py) matched the application keys across all nine prediction columns and verified that test outcomes were absent. The 7,806 cases covered 79 review days in 14 calendar weeks, giving 812 slots. Of the 1,276 applications with multiple offers, 875 could be given a different plausible history.

All four LightGBM models selected eight event batches, depth three and 100 trees. Here are their uncalibrated errors on the July–August applications with multiple offers.

| Inputs | Brier score |
|---|---:|
| Event sequence | 0.223220 |
| Events and timing | 0.223731 |
| Links without the earliest cancellation and latest active dispatch summaries | 0.224249 |
| Full offer links | 0.224249 |

On those months, adding links did not improve the scores. The three experiments with reassigned events used the same settings as the full offer model.

[Settings and scores](development.json) · [Protocol](PROTOCOL.md) · [Run record](RUN.md)

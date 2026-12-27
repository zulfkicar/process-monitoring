# Predicting Incomplete Loan Applications: Results

From October to December 2016, 41.5% of the 7,806 test applications were marked incomplete within 14 days. I compared two ways to choose which files to review.

## The daily review list

I kept the number of reviews the same: 812 over the three months. Tracking each offer added **0.70 incomplete applications per 100 reviews** on average. The 95% interval ran from 1.35 fewer to 2.46 more. That is too uncertain to recommend changing the list.

![Incomplete files that left or joined the daily list](capacity.svg)

I also tried changing scores only for files with multiple offers. The overall result improved, mostly because different single-offer files now made the list.

<details>
<summary>Files added and dropped per 100 reviews</summary>

Tied files shared the last places. All rows use the same total number of reviews. Brackets show 95% intervals.

| Scores changed | Files counted | Added | Dropped | Net change |
|---|---|---:|---:|---:|
| All scores | All files | +7.147 [+5.411, +8.881] | +6.445 [+4.970, +7.912] | +0.702 [-1.351, +2.463] |
| All scores | Multiple offers | +2.340 [+1.408, +3.334] | +2.463 [+1.442, +3.580] | -0.123 [-1.473, +1.088] |
| All scores | One offer | +4.807 [+3.421, +5.989] | +3.982 [+2.810, +5.143] | +0.825 [-0.920, +2.383] |
| Multiple offers only | All files | +4.228 [+3.237, +5.285] | +2.943 [+1.937, +3.946] | +1.285 [+0.563, +1.994] |
| Multiple offers only | Multiple offers | +2.833 [+1.934, +3.726] | +2.463 [+1.536, +3.457] | +0.369 [-0.617, +1.345] |
| Multiple offers only | One offer | +1.396 [+0.853, +1.904] | +0.480 [+0.149, +0.848] | +0.915 [+0.379, +1.422] |

</details>

## Prediction accuracy

The Brier score measures how close the predicted probabilities were to the outcomes. Lower is better. On the 1,276 applications with multiple offers, the score fell slightly, from **0.24048 to 0.23996**.

![Prediction error with real offer links compared with no links or shuffled links](probability.svg)

I shuffled which events belonged to which offer and trained the model again. Two of the three shuffles did slightly better than the original links on the 875 files I could change. So it is hard to tell whether the correct links caused the improvement.

<details>
<summary>Scores for all models</summary>

Each cell shows Brier score / average precision. Higher average precision means the model did better at ranking incomplete files near the top.

| Model | Multiple offers | One offer | All files |
|---|---:|---:|---:|
| Same risk for every file | 0.246427 / 0.4240 | 0.243843 / 0.4135 | 0.244266 / 0.4152 |
| Logistic regression | 0.244990 / 0.3777 | 0.242735 / 0.3883 | 0.243103 / 0.3863 |
| Event sequence | 0.240485 / 0.4865 | 0.241086 / 0.4491 | 0.240988 / 0.4560 |
| Events and timing | 0.240480 / 0.4885 | 0.241101 / 0.4483 | 0.240999 / 0.4558 |
| Offer links without the first and last offer features | 0.239955 / 0.4947 | 0.241029 / 0.4485 | 0.240854 / 0.4574 |
| With offer links | 0.239955 / 0.4947 | 0.241029 / 0.4485 | 0.240854 / 0.4574 |
| Shuffle 1 | 0.240107 / 0.4904 | 0.241012 / 0.4479 | 0.240864 / 0.4564 |
| Shuffle 2 | 0.239714 / 0.4954 | 0.240984 / 0.4483 | 0.240776 / 0.4580 |
| Shuffle 3 | 0.239988 / 0.4951 | 0.241016 / 0.4474 | 0.240848 / 0.4571 |

Share marked incomplete: 42.40% for multiple offers (1,276 files), 41.35% for one offer (6,530 files), 41.52% for all applications (7,806 files).

The difference in Brier score with and without links was **-0.000525 [-0.001067, -0.000043]** for multiple offers. Brackets show 95% intervals.

The table below compares the original links with each shuffle. Negative values favour the original links.

| Comparison | All files with multiple offers | Only files I could change |
|---|---:|---:|
| Shuffle 1 | -0.000152 [-0.000584, +0.000335] | -0.000022 [-0.000460, +0.000459] |
| Shuffle 2 | +0.000241 [-0.000020, +0.000534] | +0.000387 [+0.000167, +0.000585] |
| Shuffle 3 | -0.000033 [-0.000380, +0.000285] | +0.000216 [-0.000184, +0.000610] |

</details>

## Predicted risk and actual outcomes

Most predictions fell between 30% and 50%. A point above the diagonal means more applications were marked incomplete than the model predicted.

![Predicted risk and observed rates, with counts for each risk range](calibration.svg)

## Weekly results

The review list picked up more incomplete files in some weeks and fewer in others. The small drop in prediction error remained when I left out any one week.

![Weekly change in files selected, and prediction error with each week left out](weekly.svg)

<details>
<summary>Weekly counts and results by group</summary>

The dates are Mondays. The first and last weeks include only days in the test period. The last column compares the two models after leaving out that week.

| Week of | Reviews | Change: all scores | Change: multiple offers only | Brier difference |
|---|---:|---:|---:|---:|
| 2016-09-26 | 27 | +0.00 | +0.00 | -0.000531 |
| 2016-10-03 | 63 | -3.00 | +0.00 | -0.000458 |
| 2016-10-10 | 65 | +1.00 | +0.00 | -0.000620 |
| 2016-10-17 | 65 | +3.00 | +0.00 | -0.000522 |
| 2016-10-24 | 71 | +3.00 | +2.00 | -0.000622 |
| 2016-10-31 | 68 | +0.33 | +0.50 | -0.000488 |
| 2016-11-07 | 64 | +1.20 | +0.60 | -0.000539 |
| 2016-11-14 | 59 | -2.00 | +2.00 | -0.000588 |
| 2016-11-21 | 60 | -4.00 | -0.67 | -0.000625 |
| 2016-11-28 | 64 | -1.00 | +1.00 | -0.000487 |
| 2016-12-05 | 58 | +1.17 | +2.00 | -0.000330 |
| 2016-12-12 | 64 | +1.00 | +1.00 | -0.000542 |
| 2016-12-19 | 49 | +3.00 | +1.00 | -0.000513 |
| 2016-12-26 | 35 | +2.00 | +1.00 | -0.000487 |

Brier scores for applications with multiple offers:

| Group | Files | Marked incomplete | With links | Without links | Difference |
|---|---:|---:|---:|---:|---:|
| No earlier offer cancellation | 1007 | 41.21% | 0.237395 | 0.237701 | -0.000306 |
| Earlier offer cancellation | 269 | 46.84% | 0.249541 | 0.250885 | -0.001344 |
| Mail and online | 1246 | 42.62% | 0.240410 | 0.241014 | -0.000604 |
| Online only | 30 | 33.33% | 0.221072 | 0.218309 | +0.002763 |
| October | 470 | 41.06% | 0.238619 | 0.238674 | -0.000055 |
| November | 442 | 42.08% | 0.240793 | 0.241102 | -0.000309 |
| December | 364 | 44.51% | 0.240664 | 0.242057 | -0.001394 |

Groups and risk ranges with fewer than 20 files are not shown.

</details>

[Methods](METHODS.md) · [Observed rates](rates.json) · [Results data](results.json) · [Study plan](PROTOCOL.md)

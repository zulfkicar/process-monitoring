# Forecasting weekly counts of incomplete applications

Each Sunday, how many applications will the bank mark incomplete for the first time over the next seven days? I used the [same application log](source.json) as the [classification study](README.md). This extension counts first notices across all 31,509 application histories. The earlier study only considered files eligible for a scheduled review. One application can generate several notices, so the forecast captures just one part of the team's workload.

## Weekly history

![Weekly counts rise during the summer and fluctuate through the last quarter.](forecast_history.svg)

I grouped the first recorded `A_Incomplete` in each application by UTC date, then added up the daily counts from Sunday through Saturday. A status at midnight on Sunday belongs to the new week. I used 52 complete weeks from 3 January through 31 December 2016. Events on 1–2 January still contribute to the opening balance. I excluded January 2017 because the log stops adding new applications after 2016. The low count at the start of the year may reflect the missing backlog from 2015.

## What the models knew on Sunday morning

I made 13 forecasts, starting on 2 October and ending on 25 December. Each week I refitted the models using only earlier completed weeks. Four weeks of history were needed to make the first training example, leaving 35 training examples at the first forecast and 47 at the last.

- **Previous week** repeats the latest weekly count.
- **Four-week mean** takes the average count over the previous 28 days.
- **Linear regression** uses those two values, last week's counts of new applications, sends and offer cancellations, and two counts of outstanding files.
- **Random forest** uses the same inputs with 200 trees, at least three training weeks per leaf and seed 351. Both regression forecasts have a floor of zero. I scored the forecasts without rounding.

I counted a file as new at its first event. For the outstanding counts, I counted files that had yet to reach any of `A_Incomplete`, `A_Denied`, `A_Pending` or `A_Cancelled` by the end of Saturday. I also counted how many of those files had at least two distinct offers created by then. These are simple estimates of the backlog. They ignore reopenings. First incomplete notices still count toward the target even if another status came first.

## Forecasts and errors

![The regression forecast underestimates the peaks and overestimates several quieter weeks.](forecast_weekly.svg)

The bank recorded 4,252 first notices in the 13 weeks, about 327 per week. For the week beginning 2 October, linear regression predicted 340 and the bank recorded 464. On 25 December the forecast went the other way, predicting 248 against 178 recorded.

![Comparison of mean absolute and root mean squared errors for the four forecasting methods.](forecast_errors.svg)

| Method | Mean absolute error | Root mean squared error |
|---|---:|---:|
| Previous week | 90.23 | 102.28 |
| Four-week mean | 62.23 | 77.75 |
| Linear regression | 60.14 | 71.22 |
| Random forest | 65.34 | 77.25 |

Mean absolute error measures the average size of a miss in applications. Root mean squared error gives larger misses more weight. Linear regression had the lowest errors among the four methods, yet beat the four-week average in only five weeks. Its lower average error came from the size of the misses.

### Did the multiple-offer count help?

I repeated each regression without the count of outstanding files with multiple offers. This tests the usefulness of a weekly count. The earlier reassignment study tested whether individual events were linked to the right offers.

| Input removed | Mean absolute error | Root mean squared error |
|---|---:|---:|
| Linear regression without multiple-offer count | 59.65 | 70.73 |
| Random forest without multiple-offer count | 65.88 | 78.25 |

The count changed average error by less than one application per week in opposite directions. I would use the four-week average as a simple planning baseline. Thirteen forecasts from one institution give little reason to expect a lasting advantage from either regression model. I had already seen this period in the earlier classification study, so this is an exploratory backtest. One year cannot establish an annual seasonal pattern.

## Reproduce

Use Python 3.13 and the [project dependencies](requirements.txt) from the project directory. The [weekly results](forecast.json) contain aggregate forecasts and counts. Historical counts below 20 are hidden in the public series and retained locally for fitting.

- Run `python -B forecast.py --charts` to rebuild the three figures from the included results.
- To rerun the backtest, follow the [source instructions](METHODS.md) and run `python -B forecast.py` with the pinned application log in `private/BPI2017.xes.gz`. The script checks the fingerprint, trace total, event total and daily coverage. Weekly inputs stay in `private/forecast_inputs.json`.
- Run `python -B -m pytest -q test_forecast.py` to check Sunday boundaries, repeated statuses, missing dates, future-data isolation, baselines and figure reproducibility.

[Forecast code](forecast.py) · [Chart code](forecast_charts.py) · [Original study](README.md)

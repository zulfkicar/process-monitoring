# Predicting an incomplete application

## An example

Suppose a bank sends its first offer online at 9 am and its second one by post and online at 11 am. At noon, one offer is cancelled.

The first model sees both send times and the cancellation. The second also knows which offer was cancelled. This lets it tell how long the remaining offer has been active.

Run `python example.py` to compare both histories. To replay one of your own, use `python example.py example.csv` with a different filename. Supply one application per file with the header `time,activity,offer`. Use an ISO timestamp with a UTC offset, the original activity name and a stable offer code. Leave the code empty for application events.

The example treats every event as complete. Each offer needs an `O_Create Offer` record before its send or cancellation. The output describes what is known at review, not a risk prediction. A missing age means no uncancelled send was visible. Changing an event after review has no effect on the output.

## Data and models

I used Boudewijn van Dongen’s [BPI Challenge 2017 loan records](https://doi.org/10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b). Each record covers one application and the events associated with it. I set the review time to the first midnight UTC at least 48 hours after the first offer was sent. The outcome was whether the status `A_Incomplete` appeared in the next 14 days.

Both main models used LightGBM. The first used the events, their order and their timing. The second added information about each offer, such as how long it took to send. I trained the models on January–June 2016, chose settings on July–August, then fitted them on both periods. I used September to adjust the predicted probabilities and October–December to test them. I dropped cases whose 14-day follow-up reached the next development period, so an outcome used for training could not come from the period used for tuning.

| Review period | Eligible applications | Multiple offers | Purpose |
|---|---:|---:|---|
| January–June | 12,002 | 1,911 | Train |
| July–August | 4,695 | 838 | Select settings |
| September | 1,703 | 204 | Calibrate probabilities |
| October–December | 7,806 | 1,276 | Evaluate |

[Model selection](development.json) compared histories of 8 or 24 event batches, depths of 3 or 5, and 100 or 300 trees. All four variants selected 8 batches, depth 3 and 100 trees. Each nonconstant model had its own logistic calibration on September predictions.

For a separate check, I moved a dispatch or cancellation to a different offer or swapped two events within the same application. I kept the times and activity sequence unchanged. The new histories had to follow one of the eight offer paths seen in training. I trained another model for each set of changes using the same settings. I could do this for [875 test applications](support.json) while keeping the sequence of events plausible. The three shuffles used seeds 421, 577 and 809.

## Scoring

- **Prediction error:** the Brier score is the average squared difference between the predicted probability and the outcome (1 for incomplete, 0 otherwise). Lower is better.
- **Review list:** each day, rank the applications by predicted risk and take the top 10%, rounded up. Files tied for the last spot share it. Count how many selected applications were later marked incomplete.
- **Uncertainty:** I sampled the 14 weeks with replacement 2,000 times. I used the same weeks for both models and kept each day’s list together. The middle 95% of the results give the intervals in the [report](RESULTS.md).

The records tell us which cases staff might have noticed earlier. They do not tell us whether a review would have prevented an incomplete application.

## Reproduce the results

### Without the event log

Use Python 3.13, from the repository root:

```sh
python example.py
python -m unittest -q test_public
python verify_results.py
```

The verifier checks the [published file hashes](checksums.json), split sizes, model selection, group-weighted error, review counts, decision rule and rendered report. With NumPy and pytest installed, `python -m pytest -q test_report.py` also reproduces all six intervals for net changes from the weekly totals. The test does not refit models or recover individual outcomes. Run `python report.py` to rebuild the report and the four [charts](charts.py) from [results.json](results.json) and [support.json](support.json). No raw loan records are needed for this step.

### With the original event log

Use a separate, fresh copy and Python 3.13.7. A full run writes new results and hashes. Run the published snapshot checks above **before** repeating the experiment. Get the application log from the [BPI Challenge 2017 archive](https://doi.org/10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b), not the offers-only log. Create a `private` folder here and save the version 1 compressed file as `private/BPI2017.xes.gz`. Check it against [source.json](source.json). Keep the raw log and individual predictions private.

```sh
python -m pip install -r requirements.txt
python -B -m pytest -q -p no:cacheprovider
python -B ppm.py audit
python -B pilot.py
python -B ppm.py replay
python -B ppm.py benchmark
python -B ppm.py fit
python -B verify_lock.py
```

Have a reviewer check the input timings, test rows and probability vectors against [the protocol](PROTOCOL.md) before evaluating. Only after those checks pass, copy the **new** run’s `manifest_sha256` from `lock.json` to `private/reviewed.txt` as plain ASCII. Then run:

```sh
python -B ppm.py evaluate
python -B report.py
```

Compare the new results with [the original run](RUN.md). A fresh fit creates its own manifest, so the published-snapshot verifier is not the check for a new experiment.

[Study plan](PROTOCOL.md) · [Initial checks](PILOT.md) · [Data counts](audit.json) · [Model settings](development.json) · [Run record](RUN.md)

## Further reading

- [Teinemaa et al.](https://arxiv.org/abs/1707.06766) compare ways of predicting outcomes from an unfinished process.
- [The BPI 2017 event graph](https://research.tue.nl/p/en/datasets/event-graph-of-bpi-challenge-2017) and [HOEG](https://arxiv.org/abs/2404.05316) show ways to keep track of related events.
- [Calibration plots](https://scikit-learn.org/stable/auto_examples/calibration/plot_calibration_curve.html) compare predicted probabilities with observed rates. [Dimitriadis et al.](https://doi.org/10.1073/pnas.2016191118) discuss how grouping the predictions can affect the chart. [Abstract on PubMed](https://pubmed.ncbi.nlm.nih.gov/33597296/).

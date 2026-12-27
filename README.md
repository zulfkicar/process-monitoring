# Predicting Incomplete Loan Applications from Event Logs

A bank may issue several offers for one loan application. Its event log can show that two offers went out on Monday and one was cancelled at noon. If we know which offer was cancelled, we can also tell how long the remaining offer has been open.

I studied whether that extra information helps identify applications that will be marked incomplete in the next 14 days. I also tested a practical constraint: if staff can check only about one in ten applications each morning, would they pick up more incomplete files?

![Two offers were sent at 09:00 and 11:00 on Monday. At Thursday midnight, the remaining offer has been open for 61 or 63 hours, depending on which offer was cancelled.](method.svg)

## Try the example

Run these commands from the project folder with Python 3.13. Neither needs the original loan records or any extra packages.

```sh
python example.py
python verify_results.py
```

The first command runs the two histories in the figure through the [same code used in the study](replay.py). It changes just one link. The event times are identical, but the open offer is **61 hours old in one case and 63 in the other**. To try a different history, edit a copy of [example.csv](example.csv) and run `python example.py your_file.csv`.

The second command checks the published tables and figures against the saved [aggregate results](results.json).

## How I tested it

The [BPI Challenge 2017 log](https://doi.org/10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b) contains 1.2 million events from 31,509 applications. I replayed each application up to the first midnight at least 48 hours after its first offer went out. Nothing after that time went into the prediction.

Both LightGBM models saw the same events, order and timing. One could also group the events by offer. I used January–September 2016 for training, model selection and calibration, then tested on **7,806 applications from October–December**.

## What changed

On the 1,276 applications with more than one offer, the average squared error of the predicted probabilities fell from **0.24048 to 0.23996**. The decrease was small. When I reassigned events to other offers in the same application, two of three runs did slightly better on the 875 files I could change. The scores alone don’t show that correct links made the difference.

For the daily review list I kept the same 812 places across both models. The table counts applications later marked incomplete, per 100 places.

| Which scores changed | Net change | 95% interval |
|---|---:|---:|
| All applications | +0.70 | −1.35 to +2.46 |
| Only applications with multiple offers | +1.28 | +0.56 to +1.99 |

Changing only the multiple-offer scores also moved other files across the daily cutoff. Most of the second row’s gain came from **single-offer** applications. The evidence for the multiple-offer group itself was inconclusive. I wouldn’t recommend changing the review list on these results.

![How many incomplete applications entered or left the review list under each scoring rule.](capacity.svg)

[Full results and weekly comparisons](RESULTS.md) · [Methods and reproduction](METHODS.md) · [Study protocol](PROTOCOL.md) · [Run record](RUN.md)

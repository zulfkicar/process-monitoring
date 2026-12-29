# The Predictive Value of Offer-Level Information in Loan Applications

**Course Project · AI-351 Intro to Machine Learning**

A bank sends two offers for the same loan application, then cancels one. **Does knowing which offer was cancelled help predict whether the application will be marked incomplete in the next 14 days?**

I tested this in two steps. First, I gave one model the events and their timing, and another the same information plus the links between events and offers. Then I deliberately changed some of those links and retrained the second model. That extra test asks whether the model needs the **correct** links to make better predictions.

The model with offer links made slightly better predictions. But two of three runs with altered links did better still on the applications where I could change them. **I found little evidence that the model needed the original assignments.**

[Model comparison](RESULTS.md) · [Weekly forecasts](FORECAST.md) · [Reproduce the analysis](METHODS.md)

## Linking events to individual offers

Suppose the bank sends offer A at 9 am and offer B at 11 am. At noon, one is cancelled. Either way, the sequence reads “sent, sent, cancelled.” Only the offer links tell us how long the surviving offer has been open.

![On Monday two offers go out at 09:00 and 11:00. Which one was cancelled changes the surviving offer’s age at review by two hours.](method.svg)

## Experimental design

I used 1.2 million events from 31,509 applications in the [BPI Challenge 2017 loan records](https://doi.org/10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b). I reconstructed what the log showed at the first midnight UTC at least 48 hours after the bank sent its first offer. Each eligible application entered the review queue once.

Both models used LightGBM. Both knew how many offers existed, when the bank created, sent or cancelled them, and how recently each activity occurred. Only the second model could [pair events within an offer](replay.py) to calculate things like the time from creation to dispatch.

I used January through September 2016 to train, tune and calibrate the models. I held October through December aside for testing. Among the **1,276 test applications with multiple offers**, the average squared error of the predicted probabilities (Brier score) fell from 0.24048 to 0.23996. Lower is better.

## Offer reassignment experiment

The second model gained both the recorded links and extra summaries calculated from them. To separate those effects, I kept the calculations the same and changed which offer an event belonged to.

Here’s an invented example. Both offers existed before either was sent, so either one could have gone out first. Swapping the two sends changes the shortest and longest wait while preserving every event and timestamp.

![Offer A was created at 8 am and B at 9 am. Assigning the 10 am send to A and the noon send to B gives waits of 2 and 3 hours. Swapping the assignments gives waits of 4 and 1 hours.](reassignment.svg)

I only changed links within the same application. I [checked each proposed edit](edits.py) against offer histories seen in training, rejecting changes such as sending an offer before it existed or cancelling it twice. I found at least one plausible change that affected the model inputs for **875 of the 1,276** test applications.

I retrained the model three times, each time drawing a new set of plausible assignments. On those same 875 applications, the original links beat one alternative and lost to two. The extra summaries may be useful even when the links behind them are wrong.

## Daily review simulation

I simulated a team with time to check about one in ten applications each morning. Across 7,806 test applications, that gave the team **812 review slots**. Ranking by the model with offer links would have put about **six more files later marked incomplete** on the list. Some weeks it found fewer.

I also changed the scores only for applications with multiple offers. Most of the gain came from single-offer applications moving onto the list as other files changed rank. For the multiple-offer group itself, the estimated gain was 0.37 files per 100 slots, with a 95% interval from −0.62 to +1.35.

![Files that entered or left the review list when the model used offer information](capacity.svg)

## Forecasting next week’s workload

I extended the course project to ask a planning question. How many applications will the bank mark incomplete for the first time next week?

Each Sunday for 13 weeks, I forecast the next seven days using only earlier records. I counted first notices across the whole log, including applications outside the morning review queue. I compared linear regression and a random forest with two simple forecasts, last week’s count and the average of the last four weeks.

![Weekly counts of applications first marked incomplete compared with forecasts from linear regression.](forecast_weekly.svg)

Linear regression missed by **60 applications per week** on average, compared with 62 for the four-week average. It beat that average in only five of the 13 weeks and missed several busy weeks by a wide margin. Adding the number of outstanding files with multiple offers changed the average error by less than one application per week for either regression model.

[Weekly history, forecast errors and methods](FORECAST.md)

## Conclusions and limitations

I wouldn’t change the review queue on this evidence. The small improvement in probability estimates didn’t reliably translate into finding more incomplete files among applications with multiple offers. The study covers one institution and three test months, and the log can’t tell us whether an earlier review would have prevented a problem.

[Study plan](PROTOCOL.md) · [Run record](RUN.md)

## Run the offer example

With Python 3.13, run `python example.py` to see how changing one cancellation changes the age of the remaining offer. Edit a copy of [example.csv](example.csv) to try a different sequence. Run `python verify_results.py` to check the saved classification results. Neither command needs the original loan records or extra packages.

With the [dependencies](requirements.txt) installed, `python report.py` rebuilds the classification figures and `python forecast.py --charts` redraws the weekly forecasts.

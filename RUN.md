# Reproducing the loan study

The experiment ran on 27 December 2026 on a local CPU with Python 3.13.7 and the [listed packages](requirements.txt). The [methods](METHODS.md#reproduce-the-results) separate the checks anyone can run from the steps that need the original event log.

## Before scoring

The application log matched [the recorded source](source.json). A separate parser checked 30 applications against the original XML. A precision check found that some different histories became identical in 32-bit arrays. I used 64-bit features for all fits and checked that the selected edits still changed the input.

I evaluated 32 combinations of features and tree settings. After refitting and calibration, I saved nine sets of predictions over the same 7,806 applications. The [pre-scoring checks](READY_FOR_LOCK.md) confirmed that outcomes were still absent. The SHA-256 of the prediction manifest was `d14f2a38a242e976316c6c6a9c0da2ea6fcf39a1e3e3bb32cdefb47909a187d1`.

## After scoring

I scored those predictions once, without fitting the models again. The [aggregate results](results.json) have SHA-256 `1eb3d2a5789f25dff132a36c7d9e01377927dfdcb3bb399c314668d31fe52467`.

The original evaluator used the name `prevalence` for both the observed rate and a model that makes the same prediction for everyone. The model record took the place of the rate in the JSON. The [report](report.py) reads the observed rate from that model’s single risk group and checks that it covers every file and agrees with the model’s average precision. This leaves the original results unchanged.

The [published checksums](checksums.json) cover the files from the original input and prediction manifests that can be shared, plus the lock and aggregate results. Running `python verify_results.py` checks these files, the tuning choices and the totals behind the four results figures. Individual events and predictions are not part of this download.

The records describe one calendar quarter. They show which applications would have appeared on each list, not what an earlier review would have changed.

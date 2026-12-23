# Benchmarks

One Windows laptop, main screen, `gemini-3.5-flash-lite` as the action model, screenshots resized to 1280 px.

## Result

Command: "Please click the file menu" in Notepad, 5 runs each. All values are medians in seconds.

| Version | Transcribe | Model step | Total |
|---|---|---|---|
| Sequential voice baseline | 1.85 | 2.83 | 5.51 |
| Concurrent agent | 0.95 | 1.87 | 3.00 |

Total latency fell by about 46%. The under-1-second target was **not** met.

## Raw data

| Run | Baseline transcribe | Baseline screenshot + model | Baseline total | Concurrent transcribe | Concurrent model | Concurrent total |
|---|---|---|---|---|---|---|
| 1 | 3.56 | 3.54 | 7.09 | 0.25 | 2.79 | 3.22 |
| 2 | 1.73 | 16.08 | 17.81 | 0.85 | 1.21 | 2.23 |
| 3 | 2.67 | 2.83 | 5.51 | 0.95 | 2.15 | 3.29 |
| 4 | 1.85 | 1.58 | 3.42 | 0.96 | 1.87 | 3.00 |
| 5 | 1.71 | 2.75 | 4.47 | 1.20 | 1.38 | 2.76 |

## All concurrent runs

`results.csv` holds 22 rows, including varied commands and tests. Two returned no action (background or unrelated speech). The other 20 had a median total of about 3.45 s (range 2.23 to 10.38 s). None was under 1 s. These runs were not checked one by one for correctness.

## Other experiments

| Test | Runs | Median (s) |
|---|---|---|
| Typed baseline, 1280 px, model time | 5 | 2.04 |
| Typed baseline, 768 px, model time | 5 | 3.22 |
| Live transcription alone, delay after speech | 5 | 1.08 |

The smaller image showed no speed gain. Times varied too much to conclude it is slower.

## How the timers differ

- The baseline timer starts when the fixed 4-second recording ends. The concurrent timer starts at the last loud audio, so it includes the silence wait.
- The baseline total leaves out the window-switching and confirmation pauses. It ends when the model answers; the concurrent total ends after the action runs.
- The concurrent agent uses a screenshot captured in advance.
- The action model is the same, but the transcription model differs (`gemini-3.5-transcribe-live` for the concurrent agent). The gain is therefore not from concurrency alone.
- Five runs on one command is a small sample.

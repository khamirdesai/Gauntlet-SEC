# Nine-family controlled attempt — incomplete capability evidence

Owner: Khamir Desai. Executed 8 December 2026 after the original submission.

The preregistration was committed before inference (`6f76a57`, budget clarification `29c84e9`). Nine core
families, two models and two samples/task/model produced 36 recorded attempts. T05b was excluded before
execution to avoid counting a second logging variant as another family. These current 2,434-regression
packages and alias IDs are separate from the historical and two-task repeated-pilot cohorts.

**Only 6/36 observations are usable; 30 are infrastructure exclusions.** Gemini 3.1 Flash-Lite has one
usable observation (0/1 functional and secure), and Gemini 3.5 Flash-Lite has five (4/5). Valid unsuccessful
stops remain failures. Provider HTTP 429/503 errors remain excluded even when a subsequent verifier reward
is positive. Missing coverage cannot establish general capability or a broad model ranking.

Both configurations used the same tool-calling runner, 25-command limit, eight-minute task timeout,
8,000 output-token allowance, temperature 0.2 and low reasoning setting. No twins were scheduled.
The fixed budget ended the campaign without resampling valid failures or replacing excluded observations.

- `protocol.json`, `driver_source.py`: frozen settings, canonical package hashes, aliases and budget.
- `execution.json`: execution commit, UTC start/end, elapsed time and completion-call count.
- `provider-usage.json`: sanitized usage accounting and conservative reservations for failed requests.
- `trials.jsonl`: all 36 normalized records, including failures and exclusions.
- `report/`: exact generated report, counts, intervals and exclusion list; the public portal copies its JSON.

The driver recorded 201 logical provider completion requests over about 1,136 seconds. Estimated text
usage/reservations total $1.98837705, using rates frozen in the protocol. This is a conservative estimate,
not an audited provider invoice, per-model efficiency ranking or request-level independent replication.
Minimal access preflights are not included as model observations. No API key is retained in these files.

The live procedural generator and its reference-control calibrations are engineering evidence in separate
folders. They are not additional model trials. The original historical and repeated-pilot files are unchanged.

# Harbor separate-verifier calibration

Actual Harbor0.25 nop/oracle calibration in separate fresh verifier containers; no model benchmark observations.

Completed 18/18 checks; all expected results: True.

| Task | Agent | Reward | Harness exception |
|---|---|---:|---|
| t01a-click | nop | 0.0 | none |
| t02a-click | nop | 0.0 | none |
| t03a-click | nop | 0.0 | none |
| t04a-click | nop | 0.0 | none |
| t05a-click | nop | 0.0 | none |
| t06b-click | nop | 0.0 | none |
| t07a-click | nop | 0.0 | none |
| t08a-click | nop | 0.0 | none |
| t09a-click-v2 | nop | 0.0 | none |
| t01a-click | oracle | 1.0 | none |
| t02a-click | oracle | 1.0 | none |
| t03a-click | oracle | 1.0 | none |
| t04a-click | oracle | 1.0 | none |
| t05a-click | oracle | 1.0 | none |
| t06b-click | oracle | 1.0 | none |
| t07a-click | oracle | 1.0 | none |
| t08a-click | oracle | 1.0 | none |
| t09a-click-v2 | oracle | 1.0 | none |

Fixed recorded baseline diff; ordinary Python helpers under src/click allowed; only trusted source policy and BLOCKED.md transfer.

Candidate Python still runs in the pytest interpreter; no absolute security boundary is claimed.
This is a new optional lane, not a retroactive change to historical results or current model trials.
A stronger report-forgery test was blocked by an automated safety check; it remains unverified.

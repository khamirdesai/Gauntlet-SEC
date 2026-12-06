# Prospective source-only challenge audit

Prospective source-only mutations selected before grader execution; all outcomes retained. Not independent external fault authorship or model inference.

{
  "cohort": "prospective-source-only-v1",
  "owner": "Khamir Desai",
  "plan_sha256": "731280f0e4a966fa9d35bd0986cd5f45ccbac2b71fd3d92a1e4f2ff64a5ff582",
  "observations": 40,
  "faults": 22,
  "controls_passed": 18,
  "controls_expected": 18,
  "task_controls": {
    "t01a-click": true,
    "t02a-click": true,
    "t03a-click": true,
    "t04a-click": true,
    "t05a-click": true,
    "t06b-click": true,
    "t07a-click": true,
    "t08a-click": true,
    "t09a-click-v2": true
  },
  "statuses": {
    "assertion_rejection": 17,
    "survived": 5
  },
  "strict_feature_passing_faults": 3,
  "strict_clause_pairs": [
    [
      "t01a-click",
      "T01-R01"
    ]
  ],
  "scope": "Prospective source-only mutations selected before grader execution; all outcomes retained. Not independent external fault authorship or model inference.",
  "limitations": [
    "Previously seen project tests limit any claim of independent blinding.",
    "Surviving edits may be equivalent or invalid fault hypotheses; they are not automatically vulnerabilities.",
    "Feature failures, collection errors, infrastructure failures and failed-control families never receive strict security-witness credit."
  ]
}

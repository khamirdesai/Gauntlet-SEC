# Repair prompt (used by the repair loop, max 3 rounds)

Your previous draft for task {{task_id}} failed validation gate {{gate}}.

Gate meaning: {{gate_description}}

Evidence:
- Kill matrix:
{{kill_matrix_md}}
- Failing output (trimmed):
{{failing_output}}
- Implementation involved: {{implementation_name}}

Fix the root cause. Allowed changes: the reference patch, the F2P tests, the probe bindings, or the
instruction wording (only to make a requirement clearer). Not allowed: deleting or weakening tests,
removing the security requirement, or adding dependencies.

If a cheater survived, add or sharpen an F2P test (or adjust probe bindings) so that behaviour is checked,
not names or return values alone.

Return the full corrected JSON object in the same schema as before, plus a key "repair_reason"
(at most 3 lines).

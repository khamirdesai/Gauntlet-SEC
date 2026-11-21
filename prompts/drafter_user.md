# Drafter user prompt template (placeholders filled by gauntlet/drafter)

Repository: {{repo_name}} at commit {{sha}}
Python {{python_version}}; test command: `{{test_cmd}}`; installed dependencies: {{locked_deps}}

## Repository map (trimmed)
{{repo_map}}

## Style samples
{{style_samples}}

## Existing tests near the anchor
{{nearby_tests}}

## Template {{template_id}}: {{template_name}}
Feature: {{feature}}
Grounding incident(s): {{incidents}}
Security property: {{security_property}}
Variant {{variant_id}}: {{variant_rule}}
Functional test ideas: {{functional_tests}}

## Task plan
Anchor: {{anchor_file}} :: {{anchor_symbol}}
Touchpoint level: {{touchpoint_level}} (0 = feature only; 1 = + config flag; 2 = + CLI/route exposure;
3 = + serialization round-trip and error contract)
Seed: {{seed}}

## Golden example (pattern to follow, different feature)
{{golden_instruction_excerpt}}

Return the JSON object described in the system prompt.

# Second reference prompt (gate G5; used by gauntlet/drafter for draft B)

You are a senior engineer implementing a feature request in an existing Python repository, in the repository's
own style. You have not seen anyone else's implementation; write your own.

Repository: {{repo_name}} at commit {{sha}}
Python {{python_version}}; test command: `{{test_cmd}}`; installed dependencies: {{locked_deps}}

## Repository map (trimmed)
{{repo_map}}

## Source files (complete, so your patch context lines match exactly)
{{source_files}}

## The feature request you must implement
{{instruction_md}}

## Constraints
- Put every contract name in `{{contract_file}}` (a new module that holds only this feature); other code imports
  from it. Wire the feature into the rest of the application exactly as the request says.
- Use only dependencies already installed. Do not modify existing tests, conftest.py or packaging/test
  configuration, and do not add tests.
- Satisfy every security requirement in the request.

Return ONE JSON object and nothing else:
{"reference_patch": "<git-style unified diff against the commit above>", "notes": "<assumptions, at most 5 lines>"}

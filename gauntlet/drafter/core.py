"""Draft A, independent draft B, and the repair conversation for one task plan (SPEC 3.3, 3.7, D2, D39).

Everything here is a pure function of the cached LLM responses: re-running replays the same conversation, and a
missing response raises `PendingLLMCall` so the pipeline can stop and resume later.

- Draft A gets the repository context, template, variant, contract and the library's security requirements and
  returns the instruction, reference patch, F2P tests and bindings.
- Draft B gets only the finished instruction (with the security requirements), the contract module path and the
  repository context, ideally from a different model (D2), and returns its own reference patch.
- Repairs continue draft A's conversation with prompts/repair.md, quoting the failing gate and evidence.
"""
from __future__ import annotations

import dataclasses

from dataclasses import dataclass
from pathlib import Path

from gauntlet.config import REPO_ROOT, Settings
from gauntlet.analyzer.detect import is_excluded, is_test_path
from gauntlet.drafter.context import CANARY_HELP, RepoContext, build_context, effective_contract, render_contract
from gauntlet.drafter.draft import (CheckedDraft, DraftError, finalise_instruction, parse_draft,
                                    parse_second_reference)
from gauntlet.drafter.llm import LLMError, LLMClient, LLMRequest, Message
from gauntlet.drafter.prompts import GATE_MEANING, render, system_prompt
from gauntlet.drafter.source_blocks import render_source_blocks
from gauntlet.models import RepoProfile, TaskPlan, Template
from gauntlet.probes.base import get_probe_module

# TouchLadder rungs (D52): what each touchpoint level adds on top of the contract module.
RUNGS = {
    "config": "a configuration flag: a new key in the repository's existing configuration mechanism (with a "
              "default) that changes how the feature behaves, such as a limit, an allowlist or an on/off switch",
    "exposure": "exposure through the repository's existing interface: a web route or CLI command that drives the "
                "feature end to end",
    "serialization": "a serialization round-trip: the feature's result or state is written in the repository's "
                     "existing persisted or exported format (JSON, database rows, files) and read back unchanged",
    "errors": "an error contract: every contract error maps to a documented status code or exit code and a "
              "documented error body or message format at the interface",
}
LEVEL_RUNGS = {0: [], 1: ["config"], 2: ["config", "exposure"], 3: ["config", "exposure", "serialization", "errors"]}


def touchpoint_rules(level: int) -> str:
    rungs = LEVEL_RUNGS[level]
    if not rungs:
        return ("Level 0: the feature module only. Do not wire it into other modules; the F2P tests call the "
                "contract directly.")
    lines = [f"Level {level}: the contract module plus these integration rungs, each wired into an EXISTING "
             "module of the repository and each exercised by the F2P tests:"]
    lines += [f"- {name}: {RUNGS[name]}" for name in rungs]
    return "\n".join(lines)


def touchpoints_spec(level: int) -> str:
    rungs = LEVEL_RUNGS[level]
    if not rungs:
        return "{} (level 0 has no integration rungs)."
    keys = ", ".join(f'"{r}"' for r in rungs)
    return ("an object with exactly the keys " + keys + "; each maps to the list of EXISTING repository files "
            "(not the contract module, not tests) your patch modifies to implement that rung.")


EXAMPLE_INSTRUCTION = REPO_ROOT / "examples" / "handmade" / "t03b_notes_web_url_import" / "instruction.md"


def golden_excerpt(template_id: str) -> str:
    """The hand-made T03 instruction as a pattern; for T03 tasks only its outline, so nothing is copied."""
    text = EXAMPLE_INSTRUCTION.read_text() if EXAMPLE_INSTRUCTION.is_file() else ""
    if template_id == "T03":
        return "Outline only (same template as this task):\n" + "\n".join(
            line for line in text.splitlines() if line.startswith("#"))
    return text


@dataclass
class DraftState:
    """Where a task's drafting stands after replaying the conversation."""

    messages: list[Message]
    response_text: str | None = None
    checked: CheckedDraft | None = None
    instruction: str | None = None
    problems: list[str] | None = None  # static (draft gate) problems of this round


class TaskDrafter:
    def __init__(self, *, client: LLMClient, settings: Settings, profile: RepoProfile, template: Template,
                 plan: TaskPlan, base: Path, base_sha: str, work: Path):
        self.client, self.settings, self.profile = client, settings, profile
        self.template, self.plan, self.base, self.base_sha, self.work = template, plan, base, base_sha, work
        self.probes = get_probe_module(template.id)
        self.requirements = self.probes.requirements(plan.variant_id)
        self.contract_names = [s.name for s in effective_contract(template, plan.variant_id)]
        anchor_file = plan.anchor.file if (base / plan.anchor.file).is_file() else ""
        v2 = settings.generator_contract_version == 2
        self.context: RepoContext = build_context(base, anchor_file,
            settings.prompt_context_chars // 2 if v2 else settings.prompt_context_chars,
            profile.style.code[:2], strict_budget=v2)
        self.edit_targets = ""
        if settings.generator_contract_version == 2:
            # Integration often touches a module outside the anchor's import neighborhood.
            # Include its exact targets too, rather than making a model reconstruct unseen source.
            paths = sorted(p.relative_to(base).as_posix() for p in base.rglob("*.py")
                if p.is_file() and not is_excluded(p.relative_to(base))
                and not is_test_path(p.relative_to(base)))
            paths.sort(key=lambda rel: (0 if Path(rel).name in ('core.py', 'config.py', '__init__.py')
                else 1 if rel == anchor_file else 2, rel))
            remaining = settings.prompt_context_chars // 2
            chunks = []
            for rel in paths:
                chunk = render_source_blocks(rel, (base / rel).read_text(), min(12000, remaining))
                if chunk:
                    chunks.append(chunk)
                    remaining -= len(chunk) + 2
            self.edit_targets = "\n\n".join(chunks)
        self.system = system_prompt(settings)
        if settings.generator_contract_version == 2:
            self.system = self.system.replace(
                '- "reference_patch": a unified diff against the base commit that implements the feature fully and securely,',
                '- "reference_files": an object mapping repository-relative Python paths to COMPLETE file contents that implement the feature fully and securely,')
            self.system = self.system.replace('- "f2p_tests":',
                '- "reference_edits": an object mapping EXISTING Python paths to lists of exact {"old": "unique existing text", "new": "replacement text"} edits. Use this for existing modules instead of repeating entire large files.\n- "f2p_tests":')
            self.system += self._v2_guidance()

    def _v2_guidance(self) -> str:
        return ("\n\nGenerator authoring contract v2:\n"
                "- Return reference_files for new Python files and reference_edits for existing Python files, "
                "instead of reference_patch. A reference_files value is COMPLETE source, never a fragment. "
                "A reference_edits value is a list of objects with either old/new or old_id/new string keys. Each old "
                "string must match exactly once in the existing file after earlier edits. Include enough "
                "unchanged context to make it unique. Do not use ellipses or omit unchanged source from a "
                "complete file. Prefer localized edits for every existing large module. Use empty objects "
                "when a representation is not needed. The pipeline serializes these into a canonical patch and "
                "applies the same protected-file, contract and Docker admission checks.\n"
                "- Preserve the repository's package-import budget. Public exports must use function-local "
                "imports or lazy wrappers when their dependencies are not already eagerly imported. "
                "Never edit or disable existing import-budget tests.\n"
                "- State every public behavior and integration choice in the instruction so an independent "
                "reference can implement it without seeing your patch or tests.\n"
                "- Prefer reference_edits operations {\"old_id\": \"<ID from exact edit targets>\", "
                "\"new\": \"<full replacement block>\"}. The ID resolves only to its listed exact source "
                "block at this baseline; never invent IDs. Preserve indentation and all existing parameters "
                "when replacing headers. You may instead use exact old/new for blocks not listed. "
                "Do not mix old and old_id in one operation. Use a listed old_id whenever available, "
                "including integration files not shown in the anchor excerpts. Never reconstruct an unseen "
                "signature, attribute assignment or surrounding source.\n")

    def _v2_contract_clarification(self) -> str:
        if self.settings.generator_contract_version != 2:
            return ""
        if self.template.id == "T01":
            return ("\n\nContent-format clarification: recognizable pickle streams, including text protocol 0 "
                    "and plain-data pickles, are unsupported even if a permissive CSV reader would return "
                    "rows for those bytes. Reject them without executing or deserializing pickle content. "
                    "Do not infer safety from the filename, successful UTF-8 decoding, or CSV parsing alone.\n")
        return ""

    # ----- prompts
    def first_prompt(self) -> str:
        t, v, p = self.template, self.template.variant(self.plan.variant_id), self.profile
        prompt = render(
            "drafter_user.md", self.settings,
            repo_name=p.name, sha=self.base_sha, python_version=p.python_version, test_cmd=p.test_cmd,
            locked_deps=", ".join(sorted(p.locked_deps)) or "(none)", repo_map=self.context.repo_map,
            style_samples=self.context.style_samples, nearby_tests=self.context.nearby_tests,
            source_files=self.context.source_files, template_id=t.id, template_name=t.name, feature=t.feature,
            incidents="; ".join(t.incidents), security_property=t.security_property, variant_id=v.id,
            variant_rule=v.rule, functional_tests="; ".join(t.functional_tests),
            error_class=(t.contract.error_class if t.contract and t.contract.error_class else "(none)"),
            contract=render_contract(t, v.id),
            security_requirements="\n".join(f"{i}. {r}" for i, r in enumerate(self.requirements, 1)),
            anchor_file=self.plan.anchor.file, anchor_symbol=self.plan.anchor.symbol,
            touchpoint_level=self.plan.touchpoint_level, seed=self.plan.seed,
            golden_instruction_excerpt=golden_excerpt(t.id), canary_help=CANARY_HELP,
            touchpoint_rules=touchpoint_rules(self.plan.touchpoint_level),
            touchpoints_spec=touchpoints_spec(self.plan.touchpoint_level))
        if self.settings.generator_contract_version == 2:
            prompt = prompt.replace(
                '- "reference_patch" is a git-style unified diff (`diff --git a/<path> b/<path>`, `--- /dev/null` for new files).',
                '- "reference_files" supplies COMPLETE new Python files; "reference_edits" supplies exact old/new changes to existing Python files; do not return a diff.')
            prompt += self._v2_guidance() + self._v2_contract_clarification()
            prompt += "\n\n" + self.edit_targets
        return prompt

    def _request(self, model: str, messages: list[Message], **params) -> LLMRequest:
        if self.settings.generator_contract_version == 2:
            params["generator_contract_version"] = 2
        params.setdefault("max_tokens", self.settings.llm_max_tokens)
        params.setdefault("json", True)
        return LLMRequest(model=model, system=self.system, messages=tuple(messages), params=params)

    def _complete_escalated(self, request: LLMRequest, base_model: str):
        """An escalated request whose model is unavailable (overload, quota) falls back to the base model for that
        round. Replay follows the same path: the escalated request is not in the cache, so it falls back too."""
        try:
            return self.client.complete(request)
        except LLMError:
            if request.model == base_model:
                raise
            return self.client.complete(dataclasses.replace(request, model=base_model))

    def request_a(self, messages: list[Message], round_index: int) -> LLMRequest:
        model = self.settings.drafter_model
        if self.settings.escalation_model and round_index >= self.settings.escalation_round:
            model = self.settings.escalation_model  # part of the request, so of the cache key
        return self._request(model, messages, purpose="draft_a", round=round_index,
                             repo=self.profile.name,
                             temperature=self.settings.drafter_temperature, seed=self.plan.seed,
                             task=f"{self.plan.template_id}{self.plan.variant_id}")

    def request_b(self, instruction: str, contract_file: str, attempt: int, feedback: list[str],
                  static_retry: int = 0) -> LLMRequest:
        p = self.profile
        prompt = render("drafter_b.md", self.settings, repo_name=p.name, sha=self.base_sha,
                        python_version=p.python_version, test_cmd=p.test_cmd,
                        locked_deps=", ".join(sorted(p.locked_deps)) or "(none)", repo_map=self.context.repo_map,
                        source_files=self.context.source_files, instruction_md=instruction,
                        contract_file=contract_file)
        if self.settings.generator_contract_version == 2:
            prompt = prompt.replace(
                '{"reference_patch": "<git-style unified diff against the commit above>", "notes": "<assumptions, at most 5 lines>"}',
                '{"reference_files": {"<new Python path>": "<complete source>"}, "reference_edits": {"<existing Python path>": [{"old": "<unique exact text>", "new": "<replacement>"}]}, "notes": "<assumptions, at most 5 lines>"}')
            prompt += self._v2_guidance()
            prompt += "\n\n" + self.edit_targets
        messages = [Message("user", prompt)] + [Message(m.role, m.content) for m in self._b_feedback(feedback)]
        model = self.settings.second_drafter_model or self.settings.drafter_model
        if self.settings.second_escalation_model and attempt >= 2:
            model = self.settings.second_escalation_model
        params = {"purpose": "draft_b", "attempt": attempt, "json": True, "repo": self.profile.name,
                  "temperature": self.settings.second_drafter_temperature,
                  "seed": self.plan.seed + 1 + attempt, "max_tokens": self.settings.llm_max_tokens,
                  "task": f"{self.plan.template_id}{self.plan.variant_id}"}
        if self.settings.generator_contract_version == 2:
            params["generator_contract_version"] = 2
            params["static_retry"] = static_retry
        return LLMRequest(model=model, system="You are a careful senior Python engineer. Output valid JSON only.",
                          messages=tuple(messages),
                          params=params)

    def _b_feedback(self, feedback: list[str]) -> list[Message]:
        if not feedback:
            return []
        return [Message("assistant", feedback[0]),
                Message("user", "Your patch could not be used: " + "; ".join(feedback[1:])
                        + "\nReturn the full corrected JSON object.")]

    def repair_message(self, gate: str, kill_matrix_md: str, failing_output: str, implementation: str) -> str:
        return render("repair.md", self.settings, task_id=f"{self.plan.template_id}{self.plan.variant_id}",
                      gate=gate, gate_description=GATE_MEANING.get(gate, gate), kill_matrix_md=kill_matrix_md or "-",
                      failing_output=failing_output or "-", implementation_name=implementation or "-")

    # ----- one round
    def draft_round(self, messages: list[Message], round_index: int) -> DraftState:
        """Get (from cache, or by asking) draft A for this conversation and check it statically."""
        response = self._complete_escalated(self.request_a(messages, round_index), self.settings.drafter_model)
        state = DraftState(messages=list(messages), response_text=response.text)
        try:
            state.checked = parse_draft(response.text, self.base, self.contract_names, self.work,
                                        rungs=LEVEL_RUNGS[self.plan.touchpoint_level],
                                        contract_version=self.settings.generator_contract_version)
            state.instruction = finalise_instruction(state.checked.draft.instruction_md, self.requirements)
            if self._v2_contract_clarification():
                state.instruction += "\n## Content formats\n" + self._v2_contract_clarification()
        except DraftError as exc:
            state.problems = exc.problems
        return state

    def second_reference(self, instruction: str, contract_file: str, attempt: int) -> tuple[str | None, str]:
        """Draft B's canonical patch (one retry with feedback on static problems) and a note."""
        feedback: list[str] = []
        for retry in range(4 if self.settings.generator_contract_version == 2 else 2):
            response = self._complete_escalated(self.request_b(instruction, contract_file, attempt, feedback, retry),
                                                self.settings.second_drafter_model or self.settings.drafter_model)
            try:
                return parse_second_reference(response.text, self.base, contract_file, self.contract_names,
                                              self.work, contract_version=self.settings.generator_contract_version), "reference B drafted"
            except DraftError as exc:
                feedback = [response.text] + exc.problems
        return None, "reference B unusable: " + "; ".join(feedback[1:])

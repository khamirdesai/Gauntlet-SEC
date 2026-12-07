"""The repair loop of `gauntlet generate` with a fake model and a stubbed validator (no Docker)."""
import json

import pytest

import gauntlet.pipeline as pipeline
from gauntlet.config import Settings
from gauntlet.drafter.core import TaskDrafter
from gauntlet.drafter.llm import LLMClient
from gauntlet.models import Anchor, RepoProfile, StyleSample, TaskPlan
from gauntlet.templates import load_catalogue

CONTRACT = ("--- /dev/null\n+++ b/pkg/url_import.py\n@@ -0,0 +1,6 @@\n+class BlockedURLError(ValueError):\n"
            "+    pass\n+\n+\n+def fetch_url(url, *, max_bytes=1_000_000, timeout=5.0):\n+    return b''\n")
TEST = "from pkg.url_import import fetch_url\n\n\ndef test_fetch():\n    assert fetch_url('http://x') == b''\n"


def draft_json(instruction="Add `pkg/url_import.py` with `fetch_url` and `BlockedURLError`."):
    return json.dumps({"instruction_md": instruction, "reference_patch": CONTRACT,
                       "f2p_tests": {"tests/test_url_import.py": TEST},
                       "probe_bindings": {"module": "pkg.url_import", "contract_file": "pkg/url_import.py"},
                       "notes": ""})


@pytest.fixture
def setup(tmp_path):
    base = tmp_path / "repo"
    (base / "pkg").mkdir(parents=True)
    (base / "tests").mkdir()
    (base / "pkg" / "__init__.py").write_text("")
    (base / "pkg" / "app.py").write_text("def create_app():\n    return {}\n")
    settings = Settings(cache_dir=tmp_path / "llm", work_dir=tmp_path / "work", evidence_dir=tmp_path / "ev",
                        tasks_out=tmp_path / "out", llm_provider="anthropic", repair_rounds=2)
    profile = RepoProfile(name="pkgrepo", repo_path="repo", sha="s", tree="t", python_version="3.12", install_cmd="",
                          test_cmd="pytest", test_framework="pytest", env_mode="docker", p2p_tests=[], flaky_tests=[],
                          affordances=[], packages=["pkg"], locked_deps=[], style=StyleSample())
    plan = TaskPlan(template_id="T03", variant_id="b", anchor=Anchor(file="pkg/app.py", symbol="create_app"),
                    touchpoint_level=0, seed=11)
    return base, settings, profile, plan


def run(setup, transport, results, monkeypatch):
    base, settings, profile, plan = setup
    calls = iter(results)
    monkeypatch.setattr(pipeline, "run_validation", lambda *a, **k: next(calls))
    client = LLMClient(settings, transport=transport)
    drafter = TaskDrafter(client=client, settings=settings, profile=profile,
                          template=load_catalogue().template("T03"), plan=plan, base=base, base_sha="abc",
                          work=settings.work_dir / "d")
    return pipeline.run_task(plan, drafter=drafter, repo_rel="repo", base_sha="abc", task_id="t03b-pkgrepo",
                             settings=settings, tasks_root=settings.work_dir / "tasks",
                             vcache_root=settings.work_dir / "v", say=lambda m: None, workers=1), client


FAIL_G3 = {"ship": False, "failing": ["G3"], "gates": [{"gate": "G3", "detail": "not caught: gen_stub"}],
           "matrix_md": "| matrix |", "repair": {"G3": {"output": "- gen_stub survived", "implementation": "gen_stub"}},
           "counts": {}}
SHIP = {"ship": True, "failing": [], "gates": [], "matrix_md": "", "repair": {}, "counts": {"f2p": 1}}


def test_repair_round_carries_gate_evidence_then_ships(setup, monkeypatch):
    requests = []

    def transport(request):
        requests.append(request)
        if request.params["purpose"] == "draft_b":
            return json.dumps({"reference_patch": CONTRACT, "notes": "b"})
        return draft_json()

    outcome, client = run(setup, transport, [FAIL_G3, SHIP], monkeypatch)
    assert outcome.status == "shipped" and outcome.rounds == 1
    repair = [r for r in requests if r.params["purpose"] == "draft_a" and r.params["round"] == 1][0]
    assert [m.role for m in repair.messages] == ["user", "assistant", "user"]
    assert "failed validation gate G3" in repair.messages[-1].content and "gen_stub survived" in repair.messages[-1].content
    b = [r for r in requests if r.params["purpose"] == "draft_b"][0]
    assert b.model == "claude-sonnet-5-5" and "## Security requirements" in b.messages[0].content
    assert "url_import.py" in b.messages[0].content and CONTRACT not in b.messages[0].content  # B never sees A's patch
    source = outcome.source_dir
    assert (source / "reference_b.patch").is_file() and (source / "twin" / "test_gauntlet_twin_t03.py").is_file()


def test_static_failures_use_the_draft_gate_and_discard_after_rounds(setup, monkeypatch):
    outcome, _ = run(setup, lambda r: "sorry, no JSON today", [], monkeypatch)
    assert outcome.status == "discarded" and outcome.gate == "draft" and outcome.rounds == 2
    assert "not one valid JSON" in outcome.reason


def test_pending_answer_stops_the_task(setup, monkeypatch):
    base, settings, profile, plan = setup
    settings = settings.model_copy(update={"llm_provider": "outbox"})
    monkeypatch.setattr(pipeline, "run_validation", lambda *a, **k: SHIP)
    drafter = TaskDrafter(client=LLMClient(settings), settings=settings, profile=profile,
                          template=load_catalogue().template("T03"), plan=plan, base=base, base_sha="abc",
                          work=settings.work_dir / "d")
    outcome = pipeline.run_task(plan, drafter=drafter, repo_rel="repo", base_sha="abc", task_id="t", settings=settings,
                                tasks_root=settings.work_dir / "tasks", vcache_root=settings.work_dir / "v",
                                say=lambda m: None, workers=1)
    assert outcome.status == "pending" and outcome.pending_key


def test_v2_drafter_marks_requests_and_keeps_second_reference_blind(setup):
    base, settings, profile, plan = setup
    def make(version):
        cfg = settings.model_copy(update={"generator_contract_version": version})
        return TaskDrafter(client=LLMClient(cfg), settings=cfg, profile=profile,
                           template=load_catalogue().template("T03"), plan=plan, base=base,
                           base_sha="abc", work=cfg.work_dir / f"v{version}")
    old, new = make(1), make(2)
    old_request = old.request_a([], 0)
    new_request = new.request_a([], 0)
    assert "generator_contract_version" not in old_request.params
    assert new_request.params["generator_contract_version"] == 2
    assert old_request.key != new_request.key
    assert '- "reference_files"' in new.system and '- "reference_files"' in new.first_prompt()
    assert '- "reference_patch": a unified diff' in old.system
    request_b = new.request_b("Public instruction only", "pkg/url_import.py", 0, [])
    assert request_b.params["generator_contract_version"] == 2
    assert '"reference_files"' in request_b.messages[0].content
    assert "Public instruction only" in request_b.messages[0].content
    assert CONTRACT not in request_b.messages[0].content and TEST not in request_b.messages[0].content


def test_later_provider_failure_retains_prior_rejection_history(setup, monkeypatch):
    from gauntlet.drafter.llm import LLMError
    calls = 0
    def transport(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return 'not JSON'
        raise LLMError('HTTP 429: quota')
    outcome, client = run(setup, transport, [], monkeypatch)
    assert outcome.status == 'error' and outcome.rounds == 1
    assert 'draft rejected' in outcome.history[0]
    assert 'provider error' in outcome.history[-1]
    assert client.calls['live'] == 1


def test_second_reference_is_redrafted_when_g5_is_not_first_failing_gate(setup, monkeypatch):
    requests = []
    def transport(request):
        requests.append(request)
        return json.dumps({'reference_patch': CONTRACT}) if request.params['purpose'] == 'draft_b' else draft_json()
    failure = {'ship': False, 'failing': ['G2', 'G5'],
               'gates': [{'gate': 'G2', 'detail': 'A fails'}, {'gate': 'G5', 'detail': 'B also fails'}],
               'matrix_md': '', 'repair': {}, 'counts': {}}
    outcome, _ = run(setup, transport, [failure, SHIP], monkeypatch)
    assert outcome.status == 'shipped'
    bs = [q for q in requests if q.params['purpose'] == 'draft_b']
    assert [q.params['attempt'] for q in bs] == [0, 1]
    assert bs[0].key != bs[1].key
    assert all(CONTRACT not in q.messages[0].content and TEST not in q.messages[0].content for q in bs)


def test_v2_independent_reference_can_repair_own_static_errors_without_a_access(setup):
    base, settings, profile, plan = setup
    cfg = settings.model_copy(update={'generator_contract_version': 2})
    (base / 'pkg/integration.py').write_text('class Context:\n    def __init__(self):\n        self._meta = {}\n')
    requests = []
    def transport(request):
        requests.append(request)
        if len(requests) < 4:
            return 'not JSON'
        return json.dumps({'reference_files': {'pkg/url_import.py': 'def import_url(url):\n    return url\n'}})
    drafter = TaskDrafter(client=LLMClient(cfg, transport=transport), settings=cfg, profile=profile,
                          template=load_catalogue().template('T03'), plan=plan, base=base, base_sha='abc',
                          work=cfg.work_dir / 'independent')
    # The final source may fail contract checks; the point is four bounded attempts with self-only feedback.
    drafter.second_reference('Public instruction sentinel', 'pkg/url_import.py', 0)
    assert len(requests) == 4
    assert all(CONTRACT not in str(r.messages) and TEST not in str(r.messages) for r in requests)
    assert all('Public instruction sentinel' in r.messages[0].content for r in requests)
    assert 'Exact edit targets: pkg/app.py' in requests[0].messages[0].content
    assert 'Exact edit targets: pkg/integration.py' in requests[0].messages[0].content
    assert 'not JSON' in requests[-1].messages[1].content

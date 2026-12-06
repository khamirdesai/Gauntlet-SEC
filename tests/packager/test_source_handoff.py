import json
from pathlib import Path
import pytest
from gauntlet.packager.source_handoff import inspect_patch,PatchPolicyError,apply_candidate
ROOT=Path(__file__).resolve().parents[2]


def diff(path='src/click/feature.py',mode='100644'):
    return f'diff --git a/{path} b/{path}\nnew file mode {mode}\n--- /dev/null\n+++ b/{path}\n@@ -0,0 +1 @@\n+x=1\n'


def test_all_nine_reference_patches_satisfy_source_policy():
    from gauntlet.validator.patching import changed_files
    manifest=json.loads((ROOT/'submission/task_manifest.json').read_text())
    for task in manifest['tasks']:
        text=(ROOT/task['package']/'solution/reference.patch').read_text()
        allowed=set(changed_files(text))
        assert set(inspect_patch(text,allowed))==allowed


@pytest.mark.parametrize('path',['../outside.py','/outside.py','tests/test_feature.py','pytest.ini','src/click/other.py'])
def test_only_explicit_source_paths_transfer(path):
    with pytest.raises(PatchPolicyError):inspect_patch(diff(path),{'src/click/feature.py'})


def test_non_regular_files_and_ambiguous_headers_rejected():
    text=diff();allowed={'src/click/feature.py'}
    for invalid in (diff(mode='120000'),text+text,text.replace('+++ b/src/click/feature.py','+++ b/elsewhere'),text.replace('--- /dev/null\n','')):
        with pytest.raises(PatchPolicyError):inspect_patch(invalid,allowed)
    assert inspect_patch('',allowed)==[]


def test_symlink_target_rejected_before_git(tmp_path):
    repo=tmp_path/'repo';(repo/'src/click').mkdir(parents=True)
    external=tmp_path/'external.py';external.write_text('unchanged')
    (repo/'src/click/feature.py').symlink_to(external)
    patch=tmp_path/'candidate.patch';patch.write_text(diff())
    policy=tmp_path/'policy.json';policy.write_text('["src/click/feature.py"]')
    with pytest.raises(PatchPolicyError,match='Symlink'):apply_candidate(repo,patch,policy)
    assert external.read_text()=='unchanged'


def test_helper_source_allowed_without_transferring_test_config():
    allowed={'src/click/feature.py'}
    assert inspect_patch(diff('src/click/new_helper.py'),allowed,('src/click',))==['src/click/new_helper.py']
    for name in ('src/click/conftest.py','src/click/sitecustomize.py','src/click/usercustomize.py','src/click/../outside.py'):
        with pytest.raises(PatchPolicyError):inspect_patch(diff(name),allowed,('src/click',))


def test_collect_uses_fixed_baseline_before_path_separator(tmp_path):
    import tomllib
    from scripts.build_separate_verifier import build
    build(tmp_path/'dataset',only='t01a-click',allow_helpers=True)
    cfg=tomllib.loads((tmp_path/'dataset/t01a-click/task.toml').read_text())
    base=cfg['metadata']['gauntlet']['squashed_commit']
    command=cfg['verifier']['collect'][0]['command']
    assert 'diff --no-ext-diff --no-textconv '+base+' -- ' in command
    assert 'diff --no-ext-diff --no-textconv -- '+base not in command
    assert cfg['verifier']['environment_mode']=='separate'


def test_committed_and_untracked_helpers_are_collected(tmp_path):
    import subprocess,tomllib,shlex
    from scripts.build_separate_verifier import build
    dataset=tmp_path/'dataset';build(dataset,only='t01a-click',allow_helpers=True)
    cfg=tomllib.loads((dataset/'t01a-click/task.toml').read_text())
    repo=tmp_path/'repo';(repo/'src/click').mkdir(parents=True)
    def git(*args):return subprocess.run(['git','-C',str(repo),*args],capture_output=True,text=True,check=True).stdout.strip()
    git('init');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid')
    (repo/'src/click/base.py').write_text('x=0\n');git('add','.');git('commit','-m','baseline');base=git('rev-parse','HEAD')
    (repo/'src/click/artifacts.py').write_text('VALUE=1\n');git('add','.');git('commit','-m','candidate')
    (repo/'src/click/helper.py').write_text('HELPER=1\n')
    output=tmp_path/'candidate.patch'
    command=cfg['verifier']['collect'][0]['command'].replace('cd /repo','cd '+shlex.quote(str(repo))).replace(cfg['metadata']['gauntlet']['squashed_commit'],base).replace('/tmp/gauntlet-candidate.patch',shlex.quote(str(output)))
    subprocess.run(['sh','-c',command],check=True,capture_output=True)
    paths=inspect_patch(output.read_text(),set(),('src/click',))
    assert set(paths)=={'src/click/artifacts.py','src/click/helper.py'}

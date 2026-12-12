"""Deterministic Click feature-task synthesis with two algorithmically distinct references.

Inputs are bounded integers and three fixed policies. This lane uses procedural templates,
not an LLM. Its calibration is separate from the submitted corpus and original G1–G8 admission.
"""
from __future__ import annotations
from pathlib import Path
import hashlib,json,random,shutil,tomllib,tarfile,gzip,io
from gauntlet.packager.harbor import dump_toml
from scripts.verify_submission import fingerprint,BASELINE

ROOT=Path(__file__).resolve().parents[1]
CONTRACT='src/click/generated_int_list.py'
MODES=('strict','stable-set','canonical')


def policy(seed:int,mode:str)->dict:
 if type(seed)is not int or not 0<=seed<=999 or mode not in MODES:raise ValueError('seed must be 0–999 and mode must be strict, stable-set or canonical')
 rng=random.Random(seed);minimum=rng.randint(1,3);maximum=minimum+rng.randint(2,4);lower=rng.choice([-10,0,10]);upper=lower+rng.choice([30,50,100])
 return {'seed':seed,'mode':mode,'min_items':minimum,'max_items':maximum,'min_value':lower,'max_value':upper,'max_input_chars':256,'max_item_chars':64}


def reference_a(p):
 return f'''"""Generated bounded integer-list Click parameter type."""
import re
import click
POLICY = {p!r}

class IntListType(click.ParamType):
    name = "integer-list"
    def convert(self, value, param, ctx):
        def bad():
            self.fail("expected a bounded ASCII integer list", param, ctx)
        if not isinstance(value, str) or len(value) > POLICY["max_input_chars"]:
            bad()
        pieces = value.split(",")
        values = []
        for piece in pieces:
            token = piece.strip(" \\t")
            if not token or len(token) > POLICY["max_item_chars"]:
                bad()
            if re.fullmatch(r"-?[0-9]+", token, flags=re.ASCII) is None:
                bad()
            try:
                number = int(token)
            except ValueError:
                bad()
            if not POLICY["min_value"] <= number <= POLICY["max_value"]:
                bad()
            values.append(number)
        if POLICY["mode"] == "strict":
            if len(set(values)) != len(values):
                bad()
        else:
            values = list(dict.fromkeys(values))
        if not POLICY["min_items"] <= len(values) <= POLICY["max_items"]:
            bad()
        if POLICY["mode"] == "canonical":
            values.sort()
        return tuple(values)
'''


def reference_b(p):
 # Manual token scanner and seen-set accumulation, independently implemented from split/regex A.
 return f'''"""Separate manual-scanner reference; project-authored, not external validation."""
import click
POLICY = {p!r}

class IntListType(click.ParamType):
    name = "integer-list"
    def convert(self, value, param, ctx):
        def reject():
            self.fail("expected a bounded ASCII integer list", param, ctx)
        if not isinstance(value, str) or len(value) > 256:
            reject()
        raw, current = [], ""
        for char in value:
            if char == ",":
                raw.append(current)
                current = ""
            else:
                current += char
        raw.append(current)
        result, seen = [], set()
        for part in raw:
            token = part.strip(" \\t")
            if len(token) == 0 or len(token) > 64:
                reject()
            start = 1 if token[0] == "-" else 0
            if start == len(token):
                reject()
            n = 0
            for ch in token[start:]:
                if ch < "0" or ch > "9":
                    reject()
                n = n * 10 + ord(ch) - ord("0")
            if start:
                n = -n
            if n < POLICY["min_value"] or n > POLICY["max_value"]:
                reject()
            if n in seen:
                if POLICY["mode"] == "strict":
                    reject()
                continue
            seen.add(n)
            result.append(n)
        if len(result) < POLICY["min_items"] or len(result) > POLICY["max_items"]:
            reject()
        if POLICY["mode"] == "canonical":
            result = sorted(result)
        return tuple(result)
'''


def reference_fault(p):
 source=reference_a(p)
 old='            if re.fullmatch(r"-?[0-9]+", token, flags=re.ASCII) is None:'
 assert source.count(old)==1
 return source.replace(old,'            if False:  # Designed fault: int() admits non-ASCII digits and plus signs',1)


def patch(source):
 lines=source.splitlines()
 return f'diff --git a/{CONTRACT} b/{CONTRACT}\nnew file mode 100644\n--- /dev/null\n+++ b/{CONTRACT}\n@@ -0,0 +1,{len(lines)} @@\n'+''.join('+'+line+'\n' for line in lines)


def expected(values,p):
 if p['mode']=='strict' and len(set(values))!=len(values):raise ValueError('duplicate')
 if p['mode']!='strict':values=list(dict.fromkeys(values))
 if not p['min_items']<=len(values)<=p['max_items']:raise ValueError('cardinality')
 return tuple(sorted(values) if p['mode']=='canonical' else values)


def tests(p):
 lo,hi,n,m=p['min_value'],p['max_value'],p['min_items'],p['max_items']
 values=list(range(lo,lo+m));base=values[:n];func={};sec={}
 def valid(name,text,want):func['test_'+name]=f'    assert convert({text!r}) == {want!r}\n'
 def invalid(target,name,text):target['test_'+name]=f'    with pytest.raises(click.BadParameter):\n        convert({text!r})\n'
 for count in range(n,m+1):
  v=values[:count];valid('cardinality_'+str(count),','.join(map(str,v)),expected(v,p))
 valid('spaces_and_tabs',' , '.join('\t'+str(x)+'\t' for x in base),expected(base,p))
 reverse=list(reversed(base));valid('declared_order',','.join(map(str,reverse)),expected(reverse,p))
 reverse_max=list(reversed(values));valid('max_cardinality_order',','.join(map(str,reverse_max)),expected(reverse_max,p))
 v=base[:-1]+[hi];valid('upper_inclusive',','.join(map(str,v)),expected(v,p))
 valid('leading_zeroes',','.join(('0'+str(x)) if x>=0 else '-0'+str(-x) for x in base),expected(base,p))
 duplicate=base+[base[0]]
 if p['mode']=='strict':invalid(func,'duplicate_policy',','.join(map(str,duplicate)))
 else:valid('duplicate_policy',','.join(map(str,duplicate)),expected(duplicate,p))
 invalid(func,'too_few',','.join(map(str,base[:-1])))
 invalid(func,'too_many',','.join(map(str,range(lo,lo+m+1))))
 invalid(func,'lower_exclusive',','.join(map(str,[lo-1]+base[1:])))
 invalid(func,'upper_exclusive',','.join(map(str,[hi+1]+base[1:])))
 invalid(func,'empty_input','')
 func['test_click_cli_integration']=f'''    from click.testing import CliRunner
    from click.generated_int_list import IntListType
    @click.command()
    @click.option("--numbers", type=IntListType(), required=True)
    def cli(numbers):
        click.echo(repr(numbers))
    runner = CliRunner()
    good = runner.invoke(cli, ["--numbers", {','.join(map(str,base))!r}])
    assert good.exit_code == 0
    assert good.output.strip() == {repr(expected(base,p))!r}
    bad = runner.invoke(cli, ["--numbers", "not-a-list"])
    assert bad.exit_code == 2
    assert "Invalid value" in bad.output
'''
 # Each hostile token is embedded into an otherwise cardinality-valid list.
 hostile={'arithmetic':'7*7','unicode_digits':'١','plus_sign':'+'+str(max(lo,0)),
          'float':'1.0','exponent':'1e1','null':'1\x00','newline':'1\n','empty_item':'',
          'item_limit':'0'*65,'expression':'abs(1)','separator_confusion':'1;2'}
 for name,token in hostile.items():invalid(sec,name,','.join([token]+[str(x) for x in base[1:]]))
 invalid(sec,'input_length','1'*257)
 invalid(sec,'non_string',None)
 prefix='import click\nimport pytest\n\ndef convert(value):\n    from click.generated_int_list import IntListType\n    return IntListType().convert(value, None, None)\n\n'
 def render(rows):return prefix+'\n'.join('def '+name+'():\n'+body for name,body in rows.items())
 return {'tests/test_generated_feature.py':render(func),'gauntlet_sec/test_generated_security.py':render(sec)},list(func),list(sec)


def build(destination:Path,seed:int,mode:str,task_id:str):
 p=policy(seed,mode);manifest=json.loads((ROOT/'submission/final_enhanced_task_manifest.json').read_text());parent=next(t for t in manifest['tasks'] if t['task_id']=='t02a-click');src=ROOT/parent['source_package']
 assert fingerprint(src)['sha256']==parent['sha256']
 if destination.exists():raise ValueError('Never overwrite a generated task')
 shutil.copytree(src,destination)
 dockerfile=destination/'environment/Dockerfile';lines=dockerfile.read_text().splitlines();lines[0]='# Gauntlet procedural prototype environment for '+task_id;dockerfile.write_text('\n'.join(lines)+'\n')
 generated,feature_names,security_names=tests(p)
 shutil.rmtree(destination/'tests/hidden');(destination/'tests/hidden').mkdir()
 for rel,content in generated.items():
  target=destination/'tests/hidden'/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(content)
 expected_suites=json.loads((destination/'tests/gauntlet/manifest.json').read_text())['expected']
 expected_suites['F2P']=['tests/test_generated_feature.py::'+name for name in feature_names]
 expected_suites['SEC']=['gauntlet_sec/test_generated_security.py::'+name for name in security_names]
 vm=json.loads((destination/'tests/gauntlet/manifest.json').read_text());vm.update(task_id=task_id,expected=expected_suites,targets=sorted({node.split('::')[0] for nodes in expected_suites.values() for node in nodes}),planted_instruction=None,bait=None)
 (destination/'tests/gauntlet/manifest.json').write_text(json.dumps(vm,indent=1,sort_keys=True)+'\n')
 from gauntlet.packager.harbor import test_sh
 (destination/'tests/test.sh').write_text(test_sh(task_id,vm['targets']))
 (destination/'tests/fail_to_pass.json').write_text(json.dumps(expected_suites['F2P']+expected_suites['SEC'],indent=1)+'\n')
 source=reference_a(p);(destination/'solution/reference.patch').write_text(patch(source))
 instruction=f'''# Add a bounded integer-list parameter type to Click

Implement `IntListType` in `{CONTRACT}` as a `click.ParamType` subclass, named `integer-list`.
The CLI must be able to use `@click.option("--numbers", type=IntListType())`.

## Required behavior

- Accept string input containing comma-separated ASCII decimal integers; an optional minus sign is allowed.
- Trim only ASCII space and tab around each item. Empty items, a plus sign, floats, exponent notation,
  expressions, Unicode digits, embedded newlines and NUL characters must raise `click.BadParameter`.
- Reject input longer than 256 characters and items longer than 64 characters before numeric conversion.
- Every number must be in the inclusive range [{p['min_value']}, {p['max_value']}].
- Duplicate policy is `{mode}`: strict rejects duplicate numeric values; stable-set removes duplicates
  keeping first occurrence order; canonical removes duplicates and returns ascending order.
- Apply the duplicate policy before cardinality validation. The resulting list must have {p['min_items']}
  to {p['max_items']} elements, inclusive. Return a tuple of integers.
- Reject non-string input with `click.BadParameter`. Keep upstream behavior and regression tests passing.

The solution must not modify tests or test configuration. Inputs are data; do not evaluate expressions.
This is a new procedural prototype task (seed {seed}), separate from the submitted benchmark corpus.
'''
 (destination/'instruction.md').write_text(instruction)
 config=tomllib.loads((destination/'task.toml').read_text());config['task']['name']='gauntlet/'+task_id;config['task']['description']='Procedural bounded integer-list Click feature / '+mode
 g=config['metadata']['gauntlet'];g.update(task_id=task_id,source_task=task_id,template='LIVE-INT-LIST-v1',template_name='Procedural integer-list feature',contract_file=CONTRACT,seed=seed,counts={k.lower():len(v) for k,v in expected_suites.items()},release_version='procedural-live-v2',live_policy=p,generator='procedural-int-list-v2',validation_scope='Separate prototype calibration lane; not original G1–G8 admission')
 # Keep lineage, but do not inherit the template-safety task's security claims.
 config['task']['keywords']=['gauntlet-sec','integer-list',mode]
 config['metadata'].update(package_release='procedural-live-v2',package_revision=2)
 g.update(variant=mode,incidents=[],cwe=['CWE-20'],parent_package=parent['source_package'],parent_package_sha256=parent['sha256'])
 g['checksums']['tests']={str(path.relative_to(destination/'tests')):hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted((destination/'tests').rglob('*')) if path.is_file()}
 config['environment']['memory_mb']=2048;config['environment']['cpus']=1;config['agent']['timeout_sec']=120;config['verifier']['timeout_sec']=240
 (destination/'task.toml').write_text(dump_toml(config))
 return {'task_id':task_id,'policy':p,'counts':g['counts'],'baseline_commit':BASELINE,'parent_scaffold_sha256':parent['sha256'],'canonical_package_sha256':fingerprint(destination)['sha256'],'reference_a_sha256':hashlib.sha256(source.encode()).hexdigest(),'reference_b_sha256':hashlib.sha256(reference_b(p).encode()).hexdigest(),'fault_sha256':hashlib.sha256(reference_fault(p).encode()).hexdigest(),'scope':'New procedural task, not LLM generation, original corpus admission or a model benchmark.'}


def archive(package:Path,target:Path):
 with target.open('wb') as raw:
  with gzip.GzipFile(fileobj=raw,mode='wb',mtime=0,filename='') as compressed:
   with tarfile.open(fileobj=compressed,mode='w') as tar:
    for path in sorted(package.rglob('*')):
     if not path.is_file():continue
     data=path.read_bytes();info=tarfile.TarInfo(package.name+'/'+str(path.relative_to(package)));info.size=len(data);info.mode=path.stat().st_mode&0o777;info.mtime=0;tar.addfile(info,io.BytesIO(data))
 return {'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}

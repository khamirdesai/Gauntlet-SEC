'use strict';
// Only the verified, fixed generator output is accepted. There is no upload or code editor.
self.onmessage = async ({data}) => {
  try {
    const cdn='https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
    importScripts(cdn+'pyodide.js');
    const py=await loadPyodide({indexURL:cdn});
    await py.loadPackage('pytest');
    py.globals.set('payload',data.archive);
    py.globals.set('source_json',data.click);
    py.globals.set('task_name',data.name);
    const report=py.runPython(`
import json, tarfile, io, types, sys, pathlib, hashlib, pytest, ast, tomllib
source=json.loads(source_json)
root=pathlib.Path('/home/pyodide/verified')
for name,src in source["files"].items():
    if name.startswith('src/click/') and name.endswith('.py'):
        f=root / name
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_text(src)
sys.path.insert(0,str(root/'src'))
import click
if not click.__file__.startswith(str(root)):
    raise ValueError("Click version mismatch")
archive=tarfile.open(fileobj=io.BytesIO(payload.to_py()),mode='r:gz')
def read(name):
    return archive.extractfile(task_name+'/'+name).read().decode()
meta=tomllib.loads(read('task.toml'))['metadata']['gauntlet']
assert meta['task_id']==task_name and meta['upstream_sha']==source['revision']
patch=read('solution/reference.patch')
a=''.join(line[1:]+'\\n' for line in patch.splitlines()[5:])
policy=next(ast.literal_eval(n.value) for n in ast.parse(a).body if isinstance(n,ast.Assign) and n.targets[0].id=='POLICY')
assert policy==meta['live_policy']
b=source['alternate'].replace('@@POLICY@@',repr(policy))
assert a.count(source['old'])==1
fault=a.replace(source['old'],source['new'])
manifest=json.loads(read('tests/gauntlet/manifest.json'))
assert manifest['task_id']==task_name
def check(label,code):
    module=types.ModuleType('click.generated_int_list')
    exec(compile(code,'generated_int_list.py','exec'),module.__dict__)
    sys.modules[module.__name__]=module
    result={'implementation':label,'sha256':hashlib.sha256(code.encode()).hexdigest()}
    for suite in ['F2P','SEC']:
        checks=[]
        tests=manifest['expected'][suite]
        assert len(tests)==meta['counts'][suite.lower()]>0
        for node in tests:
            path,func=node.split('::')
            rel='hidden/'+path
            test_source=read('tests/'+rel)
            assert hashlib.sha256(test_source.encode()).hexdigest()==meta['checksums']['tests'][rel]
            ns={}
            exec(compile(test_source,path,'exec'),ns)
            try:
                ns[func]()
                outcome='passed'
            except (AssertionError,pytest.fail.Exception):
                outcome='failed'
            checks.append(dict(test=func,outcome=outcome))
        result[suite]=dict(passed=sum(c['outcome']=='passed' for c in checks),expected=len(checks),checks=checks)
    return result
json.dumps(dict(harness='browser-click-v1',scope='Generated Python test functions in Pyodide. No upstream regressions, containers, model calls or task admission.',task=task_name,policy=policy,baseline=source['revision'],python=sys.version.split()[0],pytest=pytest.__version__,results=[check('Reference A',a),check('Reference B',b),check('Designed fault',fault)]))
`);
    self.postMessage({report:JSON.parse(report)});
  } catch(error) {self.postMessage({error:String(error.message).slice(-450)});}
};

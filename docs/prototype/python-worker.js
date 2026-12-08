'use strict';
let runtime;
const ready = (async () => {
  importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');
  const [meta, python] = await Promise.all([fetch('python/reference.json').then(r=>{if(!r.ok)throw Error('Reference metadata unavailable');return r.json();}),loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'})]);
  const response = await fetch('python/'+meta.file); if(!response.ok)throw Error('Reference source unavailable');
  const bytes = await response.arrayBuffer();
  const hash = [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
  if(hash!==meta.sha256)throw Error('Python reference hash mismatch');
  runtime = python;
  runtime.globals.set('__reference_source',new TextDecoder().decode(bytes));
  runtime.runPython(`import types, json, re
reference = types.ModuleType('gauntlet_archived_template_reference')
exec(compile(__reference_source, 'archived_t02_reference.py', 'exec'), reference.__dict__)
def call_reference(template, user, mode):
    if len(template)>1000 or len(user)>100:
        raise ValueError('Input limit exceeded')
    if mode=='fault':
        template=re.sub(r'\\{([0-9]{1,3})\\*([0-9]{1,3})\\}',lambda m:str(int(m[1])*int(m[2])),template)
    return reference.render_template(template, {'user':user})
def handle_request():
    request=json.loads(__request_json)
    if request['kind']=='render':
        try:
            return json.dumps({'output':call_reference(request['template'],request['user'],request['mode']), 'rejected':False})
        except reference.TemplateError as error:
            return json.dumps({'output':'TemplateError: '+str(error), 'rejected':True})
    results=[]
    for name,kind,template,user,expected in request['cases']:
        rejected=False
        try:
            observed=call_reference(template,user,request['mode'])
            passed=observed==template if expected is None else observed==expected
        except reference.TemplateError as error:
            observed='TemplateError: '+str(error)
            rejected=True
            passed=expected is None
        results.append(dict(name=name,type=kind,template=template,user=user,expected='Literal input or TemplateError' if expected is None else expected,observed=observed,rejected=rejected,passed=passed))
    return json.dumps({'implementation':request['mode'],'functional':sum(c['passed'] for c in results if c['type']=='Feature'),'security':sum(c['passed'] for c in results if c['type']=='Security'),'checks':results})
`);
  self.postMessage({kind:'ready',sha256:hash,python:runtime.runPython('import sys; sys.version.split()[0]')});
})();
ready.catch(error=>self.postMessage({kind:'failed',error:error.message}));
self.onmessage=async ({data})=>{
  try{await ready;runtime.globals.set('__request_json',JSON.stringify(data));const result=JSON.parse(runtime.runPython('handle_request()'));self.postMessage({id:data.id,ok:true,result});}
  catch(error){self.postMessage({id:data.id,ok:false,error:error.message});}
};

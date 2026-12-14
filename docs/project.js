'use strict';
const id = key => document.getElementById(key);
const buttons = Array.from(document.querySelectorAll('.choices button'));
const notes = ['Three distinct integers satisfy the rule. Both parsers return the same values.', 'A leading plus sign breaks the input rule. The faulty parser silently accepts it.', 'Strict mode rejects repeated numbers. Both parsers catch the duplicate 4.'];
async function read(path){
 const r = await fetch(path);
 if(!r.ok)throw Error(path);
 return r.json();
}
read('examples.json').then(({examples})=>{
 const describe = v=>v===null?'Reject':'Accept';
 function show(i){
   const row=examples[i];
   buttons.forEach((b,n)=>b.setAttribute('aria-pressed',String(i===n)));
   id('ref').textContent=describe(row.reference);
   id('fault').textContent=describe(row.fault);
   id('fault').classList.toggle('different',describe(row.fault)!==describe(row.reference));
   id('why').textContent=notes[i];
 }
 buttons.forEach((b,i)=>b.onclick=()=>show(i));
 show(1);
}).catch(()=>{buttons.forEach(b=>b.disabled=true);id('why').textContent='The input examples could not load. Reload to retry.'});
read('prototype/hosted/strict.json').then(({controls})=>{
 for (const [k,name] of [['nop','Baseline'],['reference-a','Reference A'],['reference-b','Reference B'],['designed-fault','Designed fault']]){
  const v=controls[k].verifier,row=id('controls').insertRow();
  row.insertCell().textContent=name;
  for(const key of ['F2P','SEC','P2P']){
   const {passed,expected}=v.suites[key],cell=row.insertCell();
   if(key!=='P2P'){
    const bar=document.createElement('span');bar.className='cells';bar.setAttribute('aria-hidden','true');
    for(let i=0;i<expected;i++)bar.appendChild(document.createElement('i')).className=i<passed?'':k==='nop'?'empty':'miss';
    cell.append(bar);
   }
   cell.append(passed+' / '+expected);
  }
  row.insertCell().textContent=v.rewards.all_pass?'Accept':'Reject';
 }
}).catch(()=>id('controls').insertRow().insertCell().textContent='Report unavailable. Open the raw report below.');

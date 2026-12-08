'use strict';
let packageCatalog=null,packageCatalogPromise=null,packageRequest=0,packageFileRequest=0,activePackage=null,verifiedPackageURL=null;
async function loadPackageCatalog(){
 if(packageCatalog)return packageCatalog;
 if(!packageCatalogPromise)packageCatalogPromise=fetch('packages.json?v=1').then(async response=>{
  if(!response.ok)throw Error(`Package catalog HTTP ${response.status}`);
  const data=await response.json();if(!Array.isArray(data.tasks)||data.tasks.length!==10)throw Error('Invalid package catalog');packageCatalog=data;return data;
 }).catch(error=>{packageCatalogPromise=null;throw error;});
 return packageCatalogPromise;
}
async function digestBytes(bytes){return[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');}
function clearPackageDownload(){if(verifiedPackageURL)URL.revokeObjectURL(verifiedPackageURL);verifiedPackageURL=null;$('download-package').disabled=true;}
async function previewPackageFile(file){
 const request=++packageFileRequest,owner=packageRequest;
 $('package-file-name').textContent=file.path;$('package-file-content').textContent='';$('package-file-status').textContent='Fetching and verifying original bytes…';$('package-file-source').removeAttribute('href');
 document.querySelectorAll('#package-files button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.path===file.path)));
 try{
  const response=await fetch(file.url);if(!response.ok)throw Error(`HTTP ${response.status}`);const bytes=await response.arrayBuffer();
  if(await digestBytes(bytes)!==file.sha256)throw Error('Component SHA-256 mismatch');
  if(request!==packageFileRequest||owner!==packageRequest)return;
  $('package-file-content').textContent=new TextDecoder().decode(bytes);$('package-file-status').textContent=`Verified original bytes · ${bytes.byteLength.toLocaleString()} bytes · SHA-256 ${file.sha256}`;$('package-file-source').href=repo+file.source;
 }catch(error){if(request===packageFileRequest&&owner===packageRequest)$('package-file-status').textContent='Component could not be verified: '+error.message;}
}
async function openPackage(id){
 const request=++packageRequest;packageFileRequest++;activePackage=null;clearPackageDownload();
 $('package-title').textContent=id;$('package-scope').textContent='Loading complete package manifest…';$('package-files').replaceChildren();$('package-file-content').textContent='';$('package-file-name').textContent='Select a component';$('package-file-status').textContent='';$('package-bundle-status').textContent='';$('verify-package').disabled=true;$('download-package-manifest').disabled=true;$('package-controls').disabled=true;
 if(!$('package-dialog').open)$('package-dialog').showModal();
 try{
  const data=await loadPackageCatalog();if(request!==packageRequest)return;
  const item=data.tasks.find(t=>t.task_id===id);if(!item)throw Error('Task package is unavailable');activePackage=item;
  $('package-title').textContent=id+' / '+item.name;
  $('package-scope').textContent=`${item.file_count} archived files · ${(item.bundle.bytes/1048576).toFixed(2)} MB compressed · ${item.counts.f2p} feature tests / ${item.counts.sec} security assertions / ${item.counts.p2p} regression tests. Preview key components below; download the full manifest for every file and digest.`;
  for(const file of item.previews){const button=document.createElement('button');button.textContent=file.path;button.dataset.path=file.path;button.onclick=()=>previewPackageFile(file);$('package-files').append(button);}
  $('verify-package').disabled=false;$('download-package-manifest').disabled=false;$('package-controls').disabled=false;await previewPackageFile(item.previews[0]);
 }catch(error){if(request===packageRequest)$('package-scope').textContent='Package workspace unavailable: '+error.message+'. Use the repository or release archive.';}
}
$('verify-package').onclick=async()=>{
 if(!activePackage)return;const item=activePackage,request=packageRequest;clearPackageDownload();$('verify-package').disabled=true;$('package-bundle-status').textContent='Fetching complete archive and checking SHA-256…';
 try{
  const response=await fetch(item.bundle.url);if(!response.ok)throw Error(`HTTP ${response.status}`);const bytes=await response.arrayBuffer();if(await digestBytes(bytes)!==item.bundle.sha256)throw Error('Bundle SHA-256 mismatch');if(request!==packageRequest)return;
  verifiedPackageURL=URL.createObjectURL(new Blob([bytes],{type:'application/gzip'}));$('download-package').disabled=false;$('package-bundle-status').textContent=`Verified complete archive: ${item.file_count} source files; ${bytes.byteLength.toLocaleString()} compressed bytes. No Docker execution performed.`;
 }catch(error){if(request===packageRequest)$('package-bundle-status').textContent='Bundle verification failed: '+error.message;}
 finally{if(request===packageRequest)$('verify-package').disabled=false;}
};
$('download-package').onclick=()=>{if(!activePackage||!verifiedPackageURL)return;const a=document.createElement('a');a.href=verifiedPackageURL;a.download=activePackage.task_id+'.tar.gz';a.click();};
$('download-package-manifest').onclick=()=>{if(activePackage)download(JSON.stringify({baseline_commit:packageCatalog.baseline_commit,...activePackage},null,2),activePackage.task_id+'-file-manifest.json','application/json');};
$('close-package').onclick=()=>$('package-dialog').close();
$('package-dialog').addEventListener('close',()=>{if($('package-dialog').open)return;packageRequest++;packageFileRequest++;activePackage=null;clearPackageDownload();});

$('featured-package').onclick=()=>openPackage('t02a-click');

$('package-controls').onclick=()=>{if(!activePackage)return;const id=activePackage.task_id;$('package-dialog').close();$('proof-task').value=id;populateArtifacts();$('artifact').value='oracle-results.json';invalidateArtifact();tab('proof');$('verify').click();};

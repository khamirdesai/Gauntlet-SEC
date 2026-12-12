'use strict';
const video = document.getElementById('walkthrough');
const status = document.getElementById('playback-status');
const chapterButtons = document.querySelectorAll('[data-time]');
chapterButtons.forEach(button => button.disabled = video.readyState < 1);
video.addEventListener('loadedmetadata', () => chapterButtons.forEach(button => button.disabled = false));
let buffered, selection=0;
// Static development servers sometimes ignore byte ranges. Give the browser
// a seekable source on the first chapter request in that case.
async function ensureSeekable(time) {
  if (!time || (video.seekable.length && video.seekable.end(0) >= time)) return;
  if (!buffered) buffered=(async()=>{
    const source=new URL(video.currentSrc);source.searchParams.set("seek","1");
    const response=await fetch(source);
    if (!response.ok) throw Error('Media unavailable');
    const url=URL.createObjectURL(await response.blob());
    await new Promise((resolve,reject)=>{
      video.addEventListener('loadedmetadata',resolve,{once:true});
      video.addEventListener('error',reject,{once:true});
      video.preload="auto";video.src=url;video.load();
    });
  })().catch(e=>{buffered=null;throw e;});
  return buffered;
}
chapterButtons.forEach(button => {
  button.addEventListener('click', async () => {
    const time = Number(button.dataset.time);
    const current=++selection;
    status.textContent='Loading chapter…';
    try {await ensureSeekable(time);} catch {status.textContent='Chapter unavailable. Try the MP4 download.';return;}
    if(current!==selection)return;
    video.currentTime = time;
    status.textContent = 'Playing ' + button.innerText.replace(/\s+/g,' ');
    try { await video.play(); } catch { status.textContent += '. Press play to start playback.'; }
    video.focus({preventScroll:true});
  });
});
video.addEventListener('error', () => {status.textContent = 'Video could not load. Use the download link or open the working prototype.';});
function markChapter(){
  const buttons=Array.from(chapterButtons);
  const current=buttons.filter(b=>Number(b.dataset.time)<=video.currentTime).pop();
  for(const b of buttons)b.setAttribute('aria-current',String(b===current));
}
video.addEventListener('timeupdate',markChapter);
markChapter();

'use strict';
const video = document.getElementById('walkthrough');
const status = document.getElementById('playback-status');
const chapterButtons = document.querySelectorAll('[data-time]');
chapterButtons.forEach(button => button.disabled = video.readyState < 1);
video.addEventListener('loadedmetadata', () => chapterButtons.forEach(button => button.disabled = false));
chapterButtons.forEach(button => {
  button.addEventListener('click', async () => {
    const time = Number(button.dataset.time);
    video.currentTime = time;
    status.textContent = 'Selected chapter: ' + button.textContent;
    try { await video.play(); } catch { status.textContent += '. Press play to start playback.'; }
    video.focus({preventScroll:true});
  });
});
video.addEventListener('error', () => {status.textContent = 'Video could not load. Use the download link or open the working prototype.';});

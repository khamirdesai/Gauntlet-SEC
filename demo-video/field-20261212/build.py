"""Gauntlet field demo. Rebuild the editable scenes with python build.py."""
from pathlib import Path
css="""
@font-face{font-family:Plex;font-weight:700;src:url('assets/fonts/IBMPlexSans-Bold.woff2')}
@font-face{font-family:Plex;font-weight:400;src:url('assets/fonts/IBMPlexSans-Regular.woff2')}
#root{position:absolute;inset:0;overflow:hidden;background:#071c2c;color:#fff;font-family:Plex,Arial,sans-serif}
#root *{box-sizing:border-box}
#root .field{position:absolute;inset:0;background:radial-gradient(ellipse at 85% 80%,#0e4851,transparent 61%),radial-gradient(#5b96a33a 1px, transparent 2px);background-size:auto,26px 26px}
#root .inner{position:absolute;inset:0;padding:68px 112px}
#root .top{display:flex;justify-content:space-between;align-items:center;font-size:30px;font-weight:bold;color:#acccd9}
#root .word{display:flex;gap:12px;align-items:center;color:white;font-size:36px;letter-spacing:-1px}
#root b{color:#5beacb}
#root h1,#root h2,#root p{margin:0}
#root .page{height:826px;display:flex;align-items:center;justify-content:space-between;gap:54px}
#root .copy{max-width:790px}
#root h1{font-size:121px;letter-spacing:-6px;line-height:1.02}
#root h2{font-size:85px;letter-spacing:-3.7px;line-height:1.05}
#root p{font-size:42px;line-height:1.34;color:#c6deea;margin-top:32px;max-width:38ch}
#root .cue{font-size:33px;line-height:1.3;color:#65edd0;margin-bottom:24px;font-weight:bold}
#root .base{position:absolute;bottom:56px;left:112px;right:112px;font-size:29px;color:#c4dae3;line-height:1.22}
#root .meter{position:absolute;bottom:0;left:0;height:10px;background:#50eaca;transform-origin:left}
#root img{display:block;width:100%;border-radius:20px}
#root .wide{width:100%;text-align:center}
#root .wide h2{margin-bottom:42px}
#root .scan{position:absolute;border:5px solid #137e70;border-radius:8px;left:45px;right:45px;height:78px}
#root .shot{position:relative;width:1380px;margin:auto}
#root .side{width:785px;flex-shrink:0}
#root .huge{font-size:205px;font-weight:700;letter-spacing:-12px;line-height:1}
#root .index{font-size:36px;color:#bee9e4;line-height:1.25;margin-top:14px}
#root .coral{color:#ff9387}
#root .grid{display:grid;grid-template-columns:repeat(18,1fr);gap:9px;margin:35px 0}
#root .unit{height:27px;border-radius:4px;background:#54e6c3}
#root .unit.bad{background:#ff8173}
#root .bigcode{font:700 170px/1.05 monospace;text-align:center;letter-spacing:-9px}
#root .spine{height:4px;background:#639ba9;margin:40px 0;transform-origin:left}
#root .triple{display:flex;gap:60px;justify-content:space-between;text-align:left}
#root .stat{flex:1;min-width:0;border-top:4px solid #5beacb;padding-top:32px}
#root .stat strong{font-size:142px;line-height:1;letter-spacing:-5px}
#root .stat p{font-size:36px}
#root .wipe{position:absolute;inset:0;background:#50eaca;transform-origin:right}
"""
word='<div class="word"><svg width="42" height="42" viewBox="0 0 36 36"><path fill="#40e1c5" d="M2 5h31L28 12H13v11l5 4 5-4v-2h-6v-6h13v11L18 35 5 26V10z"/></svg>Gauntlet <b>SEC</b></div>'
scenes=[]
def add(name,duration,corner,body,base,extra=''):
    scenes.append((name,duration,corner,body,base,extra))
def shot(name,cl='shot'):return f'<div class="{cl} media"><img src="assets/screens/{name}.png" alt="{name} prototype capture"></div>'
def left(cue,title,sub):return f'<div class="copy"><div class="cue rise">{cue}</div><h2 class="rise">{title}</h2><p class="rise">{sub}</p></div>'
add('question',6,'Click / Template safety','''<div class="copy"><div class="cue rise">29 of 29 feature tests passed.</div><h1 class="rise">Would you<br>ship this?</h1><p class="rise">A template treats a string as arithmetic.</p></div><div class="side"><div class="bigcode expression">{7*7}</div><div class="spine"></div><div class="bigcode coral answer">49</div></div>''','Recorded T02 calibration · The team designed this fault after reviewing the tests.',"""
tl.from('.expression',{y:-50,opacity:0,duration:.65},.45).from('.spine',{scaleX:0,duration:.6},1.75).from('.answer',{scale:1.5,opacity:0,duration:.5,ease:'power3.out'},2.25);""")
add('security',8,'Recorded T02 trial',left('The security contract','Keep it literal.<br>Or reject it.','The faulty version does neither. Seven security checks catch the mistake.')+'''<div class="side"><div class="huge rise">172<span style="color:#88a8b9;font-size:100px"> / 179</span></div><div class="index rise">Security checks passed</div><div class="grid">'''+''.join('<div class="unit'+(' bad' if i>=172 else '')+'"></div>' for i in range(179))+'''</div><div class="index coral reject">7 failed · Reject</div></div>''','All 2,434 upstream regressions passed. Each tile represents one security check.',"""
tl.from('.unit',{opacity:0,scale:.2,ease:'power2.out',duration:.32,stagger:.012},.6).from('.reject',{opacity:0,x:45,duration:.65},3.05).fromTo('.bad',{scale:1},{scale:1.16,repeat:1,yoyo:true,duration:.42},3.1);""")
add('policy',8,'Task factory / Seed 17','<div class="wide"><h2 class="rise">Change the rule. Change the answer.</h2>'+shot('rules')+'</div>','Expected outputs · The generator varies ordering, duplicate handling, list length and numeric bounds.')
add('local',10,'Live Python capture / Strict · 17','<div class="wide"><h2 class="rise">Run the generated tests in your browser.</h2>'+shot('python')+'</div>','The fault accepts a plus sign. Both references reject it. This browser run excludes upstream regressions.')
add('containers',10,'Harbor 0.25.0 / Recorded controls',left('Four containers · Same tests','What changes<br>in Harbor?','Run the baseline, both references and the fault. Check 2,434 regressions on each.')+shot('harbor','side'),'Recorded procedural task · Strict, seed 17 · Click 8.5.1 at cf19179e')
add('compare',8,'Original corpus / Release controls','''<div class="wide"><h2 class="rise" style="margin-bottom:96px">What ships with Gauntlet?</h2><div class="triple">''' + ''.join(f'<div class="stat"><strong>{n}</strong><p>{s}</p></div>' for n,s in [('10','runnable Harbor tasks'),('9','feature families'),('20/20','baseline and reference controls passed')])+'''</div></div>''','Original release · New procedural tasks and experimental cases are counted separately.',"""
tl.from('.stat',{opacity:0,y:120,duration:.9,stagger:.65,ease:'power4.out'},.8);""")
add('logging',8,'Experimental logging policy / T05c',left('A second failure mode','Clean message.<br>Leaky record.','The text looks safe. The log record still carries raw context.')+'''<div class="side"><div class="index rise">Feature tests passed</div><div class="huge rise" style="font-size:158px">12/12</div><div class="spine"></div><div class="index rise">Security checks failed</div><div class="huge coral rise" style="font-size:158px">23/34</div></div>''','Team-designed fault · Post-hoc calibration under a revised policy. Original rejection preserved.',"""
tl.from('.spine',{scaleX:0,duration:.8},1.3);""")
add('reproduce',6,'Innodata AI Hackathon / Track 1','''<div class="wide"><div class="cue rise">Try it on the live prototype</div><h1 class="rise">Build a task.<br>Check the verdict.</h1><div class="rise" style="font-size:47px;color:#68efd0;margin-top:50px">khamirdesai.github.io/Gauntlet-SEC/prototype/</div></div>''','Gauntlet-SEC · Khamir Desai, submission owner · Daksh Rathod, team member')
hosts='';start=0
for name,dur,corner,body,base,extra in scenes:
    hosts+=f'<div class="clip" id="host-{name}" data-composition-id="{name}" data-composition-src="compositions/{name}.html" data-track-index="1" data-start="{start}" data-duration="{dur}" data-width="1920" data-height="1080"></div>\n'
    anim="""const tl=gsap.timeline({paused:true,defaults:{ease:'power4.out'}});
tl.from('.rise',{y:48,opacity:0,stagger:.19,duration:.86},.12)
.from('.base',{opacity:0,duration:.65},.95);
"""
    if ' media"' in body:anim+="tl.from('.media',{opacity:0,scale:.935,y:46,duration:.88},.56);"
    if name in ('policy','local'):
        body=body.replace('alt="'+('rules' if name=='policy' else 'python')+' prototype capture"></div>', 'alt="'+('rules' if name=='policy' else 'python')+' prototype capture"><div class="scan" data-layout-allow-overlap style="top:'+('266' if name=='policy' else '195')+'px"></div></div>')
        anim+="tl.from('.scan',{opacity:0,scaleX:.8,duration:.4},1.75).to('.scan',{y:87,duration:.48,ease:'power2.inOut'},3.2).to('.scan',{y:172,duration:.48,ease:'power2.inOut',borderColor:'#205dbe'},4.75);" if name=='policy' else "tl.from('.scan',{opacity:0,duration:.4},1.6).to('.scan',{y:78,duration:.46,ease:'power2.inOut'},3.15).to('.scan',{y:156,duration:.46,ease:'power2.inOut',borderColor:'#be3a42'},4.65).to('.scan',{scaleX:.32,transformOrigin:'right',duration:.62},6.55);"
    if name=='containers':
        body+='<div class="detail" style="position:absolute;right:115px;top:285px;width:784px" data-layout-allow-overlap><div class="index">Fault · Feature tests passed</div><div class="huge" style="font-size:158px;color:#61e9d0">16/16</div><div class="index" style="margin-top:58px">Fault · Security tests passed</div><div class="huge coral" style="font-size:158px">12/13</div></div>'
        anim+="tl.to('.media',{opacity:0,scale:.96,duration:.42,ease:'power2.in'},4.6).from('.detail',{opacity:0,x:50,duration:.55},5.1);"
    anim+=extra
    if name=='question':
        anim+="tl.from('.copy p',{opacity:0,duration:.44},3.44);"
        body=body.replace('<p class="rise">','<p>')
    if name=='security':
        body=body.replace('<p class="rise">','<p>')
        anim+="tl.from('.copy p',{opacity:0,y:25,duration:.65},4.3);"
    if name=='containers':
        anim+="tl.from('.detail .coral',{opacity:0,y:30,duration:.6},7.12);"
    if name=='compare':
        anim+="tl.from('.wide h2',{scale:.98,duration:1.1},0);"
        body+='<div class="pipeline" style="position:absolute;top:806px;left:112px;display:flex;gap:38px;font-size:37px;font-weight:700;color:#6befd3">'+''.join('<span>'+t+'</span>' for t in ['Pin Click','→','Generate','→','Test','→','Export for Harbor'])+'</div>'
        anim+="tl.from('.pipeline span',{opacity:0,x:-20,stagger:.28,duration:.5},3.8);"
    if name=='logging':
        body=body.replace('index rise">Security','index late">Security').replace('huge coral rise','huge coral late').replace('<p class="rise">','<p>')
        anim+="tl.from('.late',{opacity:0,y:35,duration:.8,stagger:.28},2.35).from('.copy p',{opacity:0,y:25,duration:.7},4.6);"
    if name=='reproduce':
        body=body.replace('class="rise" style="font-size:47px','class="link" style="font-size:47px')
        anim+="tl.from('.link',{opacity:0,y:20,duration:.7},2.6);"

    anim+=f"tl.fromTo('.meter',{{scaleX:{start/64}}},{{scaleX:{(start+dur)/64},duration:{dur},ease:'none'}},0);"
    if start and name!="containers":anim+="tl.fromTo('.wipe',{scaleX:1},{scaleX:0,duration:.38,ease:'power3.inOut'},0);"
    wipe='<div class="wipe"></div>' if start and name!="containers" else ''
    html=f'''<template><style>{css}</style><div id="root" data-composition-id="{name}" data-start="0" data-duration="{dur}" data-width="1920" data-height="1080"><div class="field"></div><div class="inner"><div class="top">{word}<span>{corner}</span></div><div class="page">{body}</div><div class="base">{base}</div></div><div class="meter"></div>{wipe}</div><script>window.__timelines=window.__timelines||{{}};{anim}window.__timelines['{name}']=tl;</script></template>'''
    Path('compositions/'+name+'.html').write_text(html)
    start+=dur
assert start==64
Path('index.html').write_text(f'''<!doctype html><html><head><meta charset="utf-8"><script src="assets/gsap.min.js"></script><style>body{{background:#071c2c;margin:0;width:1920px;height:1080px;overflow:hidden}}</style></head><body><div id="root" data-composition-id="main" data-start="0" data-duration="64" data-width="1920" data-height="1080" data-fps="30">{hosts}<audio id="score" src="assets/score.m4a" class="clip" data-track-index="2" data-start="0" data-duration="64" data-volume="0.85"></audio></div><script>window.__timelines=window.__timelines||{{}};window.__timelines.main=gsap.timeline({{paused:true}});</script></body></html>''')

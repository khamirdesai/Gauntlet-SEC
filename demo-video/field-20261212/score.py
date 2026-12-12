"""Original 120 BPM instrumental and synchronized interface cues."""
import numpy as np
import wave
sr=48000
track=np.zeros((sr*64,2))
rng=np.random.default_rng(817)
def note(sec,length,key,volume,pan=0,sound='key'):
    t=np.arange(int(sr*length))/sr
    tau=np.pi*2
    f=440*2**((key-69)/12)
    if sound=='drum': wavelet=np.sin(tau*(44*t+2.8*(1-np.exp(-35*t))))*np.exp(-15*t)
    elif sound=='noise': wavelet=np.diff(rng.standard_normal(len(t)+1))*np.exp(-t*45)
    elif sound=='air': wavelet=np.convolve(rng.standard_normal(len(t)),np.ones(12)/12,'same')*np.sin(np.pi*t/length)**3
    else:
        a=tau*f*t
        wavelet=(np.sin(a+.42*np.sin(2*a)*np.exp(-t*8))+.14*np.sin(a*2.003)+.045*np.sin(a*3.006))*np.exp(-t*(3 if sound=='key' else .8))
        if sound=='pad':wavelet*=np.sin(np.pi*t/length)**2
    wavelet*=np.minimum(1,t*330)*np.minimum(1,(length-t)*24)
    start=int(sr*sec);v=track[start:start+len(t)]
    v+=volume*wavelet[:len(v),None]*np.array([1-pan,1+pan])
for bar in range(32):
    chord=[[38,57,60,65,69],[34,53,57,60,65],[41,57,60,64,67],[36,55,58,62,67]][bar%4]
    s=bar*2
    for i,n in enumerate(chord[1:]):note(s,3.55,n,.048,(i-1.5)*.23,'pad')
    note(s,1.95,chord[0],.105,0,'bass')
    if bar<30 and bar not in (0,1,11,23):
        for x in (0,1.25):note(s+x,.33,40,.215,0,'drum')
        for x in (.25,.75,1,1.75):note(s+x,.12,50,.023 if x!=1 else .045,.13,'noise')
    for j,at in enumerate([0,.75,1.5] if bar%4!=3 else [0,.5,1.25,1.5]):
        n=chord[1+(bar+j*3)%4]+12
        if bar in (11,23,31) and j:continue
        note(s+at,1.2,n,.078,(-1)**j*.2)
        note(s+at+.375,.76,n,.024,(-1)**(j+1)*.4)
for c in [6,14,22,32,42,50,58]:
    note(c-.6,.78,0,.125,0,'air')
    note(c,.8,86,.10,.1)
    note(c+.105,.67,93,.055,-.15)
track[-sr:]*=np.linspace(1,0,sr)[:,None]
with wave.open('assets/score.wav','wb') as w:
    w.setparams((2,2,sr,0,'NONE','none'))
    w.writeframes((np.tanh(track*1.6)*30000).astype('<i2').tobytes())

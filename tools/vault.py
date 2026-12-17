#!/usr/bin/env python3
"""Historical bank generator for A/B only. The current bank uses vocalset.py."""
from pathlib import Path
import numpy as np
from scipy import signal, ndimage
import parselmouth as pm
from scipy.io.wavfile import read, write
import hashlib,subprocess,sys
D=Path(sys.argv[1])
raw=[('442571_5426702-hq.mp3','82726621bc76f461dc6f03829c13a18199b95e18ddd54d8809aa0cad8562df0d'),
     ('Female-vibrato-1.wav','b023f0094e62f8c3b7c94fd649261b454923e030a0beb42ca32eaf31f2b61d10')]
FS=24000;N=19200; LOOP=3600; TAIL=1199
def load(pair):
    fn,expected=pair
    assert hashlib.sha256((D/fn).read_bytes()).hexdigest()==expected
    b=subprocess.check_output(['ffmpeg','-loglevel','error','-i',D/fn,'-ac','1','-ar',str(FS),'-f','f32le','-'])
    return np.frombuffer(b,dtype='<f4').astype(float)
sc,vi=map(load,raw)
# Collect pitch-synchronous grains. Each output grain is picked from
# the closest measured pulse, not a resampled note shifted up an octave.
def pulses(src,offset,high=False):
    x=src[int(offset*FS):int(offset*FS)+FS]
    x=signal.sosfiltfilt(signal.butter(2,100,fs=FS,btype='high',output='sos'),x)
    s=pm.Sound(x,sampling_frequency=FS)
    p=pm.praat.call(s,'To PointProcess (periodic, cc)',350. if high else 155.,1250. if high else 420.)
    t=np.array([pm.praat.call(p,'Get time from index',i+1) for i in range(pm.praat.call(p,'Get number of points'))])
    assert len(t)>150
    return x,t*FS,1/np.median(np.diff(t))
scale=[pulses(sc,t) for t in (0.,2.,4.,6.,8.,10.,12.,14.,16.)]
vib=[pulses(vi,t) for t in (.61,1.42,2.77,4.14)]
s1,s2,s3=map(load,[
    ('216500.mp3','b3e255f6768ea07787a40341e3f064140570d74d8b0aa729b09eb395b13f6c22'),
    ('216501.mp3','34149510c6b312920546cba1ea42abc35c6ef8b99b1dfd21e7815f84ff3d5f40'),
    ('216502.mp3','4ccb3948b448d14af387ed1c42e5b0fb1b8d1c995d2520f8e820120d14731d6d')])
hi=[pulses(s,offset,True) for s,offset in [(s1,4.51),(s2,1.79),(s2,3.54),(s3,1.19),(s1,2.31),(s3,3.91)]]
def shift(source,target,throat,is_la):
    x,ts,f0=source
    # Tapered overlap/add; the cap improves phase consistency at high f0.
    half=int(min(1.7*FS/target,1.12*FS/f0/throat))
    half=max(half,int(1.05*FS/target))
    g=np.arange(-half,half+1)
    win=np.cos(np.pi*.5*g/half)**2
    count=N+TAIL+1
    # 0.65 s of sustain looped at a whole number of target periods.
    pitch=round(target*(N-LOOP)/FS)*FS/(N-LOOP)
    out=np.zeros(count+half*2+1);env=out.copy()
    # Retain part of the measured note-to-note motion; constrain long-term
    # tuning and make the loop period integral to avoid a reset pop.
    periods=np.diff(ts)
    contour=ndimage.gaussian_filter1d(np.interp(np.linspace(.1,.94,count)*FS,ts[:-1],FS/periods),FS*.006)
    cents=np.clip(1200*np.log2(contour/f0),-58,58)*.28
    cents-=np.mean(cents[LOOP:N]); steps=np.cumsum(pitch/FS*2**(cents/1200))
    for pos in np.interp(np.arange(0,steps[-1]),steps,np.arange(count)):
        start=.012 if is_la else .185
        tau=FS*(start+pos/count*(.929-start))
        k=np.searchsorted(ts,tau);k=np.clip(k,0,len(ts)-1)
        if k and abs(ts[k-1]-tau)<abs(ts[k]-tau):k-=1
        j=int(np.round(pos))
        frag=np.interp(ts[k]+(g+j-pos)*throat,np.arange(len(x)),x)
        out[j:j+len(win)]+=frag*win;env[j:j+len(win)]+=win
    y=out[half:half+count]/np.maximum(env[half:half+count],.01)
    return y,pitch
# Broadly match sung vowel envelopes while retaining the articulation,
# the measured spectral texture and micro-movement of the two sources.
formants=[
    [(870,175,0),(1300,200,-4),(2870,235,-14),(3580,270,-20)],
    [(650,125,-1),(1940,185,-2),(2750,220,-9),(3550,210,-17)],
    [(360,95,0),(2480,160,1),(3070,170,-4),(3610,230,-15)],
    [(545,125,0),(905,125,-3),(2580,235,-18),(3390,295,-23)],
    [(370,105,0),(790,95,-7),(2350,190,-19),(3340,245,-25)]]
def color(y,pitch,vowel,throat):
    f=np.fft.rfftfreq(len(y),1/FS)
    Y=np.fft.rfft(y)
    amps=np.convolve(np.abs(Y)**2,np.hanning(int(.8*pitch*len(y)/FS)+1),mode='same')**.5
    h=np.arange(pitch,9900,pitch)
    actual=20*np.log10(1e-6+np.interp(h,f,amps));actual-=max(actual)
    target=10*np.log10(0.002*(350/h)**1.85+sum(10**(db*.1)/(1+((h-c*throat)/b)**2) for c,b,db in formants[vowel]))
    target-=np.clip(7.5*np.log2(h/450),0,44)
    target-=np.clip(14*np.log2(h/3310),0,40)
    target-=max(target)
    blend=.42 if vowel==0 else .82
    gain=10**(np.interp(f,h,np.clip((target-actual)*blend,-19,16))*.05)
    gain[f>7800]*=np.clip((10500-f[f>7800])/2700,0,1)
    z=np.fft.irfft(Y*gain,n=len(y));z*=.125/np.std(z[LOOP:N])
    # Crossfade the loop before quantizing. Attack is never looped.
    mix=np.sin(np.linspace(0,np.pi/2,TAIL,endpoint=True))**2
    z[LOOP:LOOP+TAIL]=z[LOOP:LOOP+TAIL]*mix+z[N:N+TAIL]*(1-mix)
    z[:144]*=np.linspace(0,1,144)
    return np.clip(np.round(z[:N]*32767),-32767,32767).astype('<i2')
out=D/'voices-legacy.pcm'
with open(out,'wb') as bank:
    for root in range(48,85,3):
        target=440*2**((root-69)/12)
        i=int(np.clip(np.round((root-57)/2),0,4))
        takes=[scale[i],scale[8-min(3,i)],vib[0 if root>62 else 2],vib[1 if root>62 else 3]]
        if root>=78: takes=[hi[4],hi[5],hi[3],hi[2]]
        elif root>=72: takes=[hi[0],hi[1],hi[2],hi[3]]
        elif root>=66: takes=[scale[4],hi[0],vib[1],hi[1]]
        elif i==0: takes[1]=scale[7]
        for j,take in enumerate(takes):
            throat=[.978,1.046,1.001,1.072][j]
            y,p=shift(take,target,throat,False)
            for k in range(5): bank.write(color(y,p,k,throat).tobytes())
            z,p=shift(scale[[i,8-min(3,i),max(0,i-1),min(8,9-max(1,i))][j]],target,throat,True)
            bank.write(color(z,p,0,throat).tobytes())
        print(root,p,flush=True)
print(out.stat().st_size, hashlib.sha256(out.read_bytes()).hexdigest())

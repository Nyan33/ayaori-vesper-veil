#!/usr/bin/env python3
"""Build a multi-singer sustained vowel bank from VocalSet originals (CC BY 4.0)."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib, json, os, struct, subprocess, sys
import numpy as np
from scipy import signal
from scipy.ndimage import uniform_filter1d
import parselmouth as pm

D=24000; XF=960; PITCHES=[51,57,63,69,75,81,84]; VOWELS='aeiou'
def rm(x):return np.sqrt(np.mean(np.square(x)))
def pot(x):return np.maximum(x,1e-10)
def hz(m):return 440.*2**((m-69)/12.)
def audio(path):
    b=subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-i',path,'-ac','1','-ar',str(D),'-f','f32le','-'])
    return np.frombuffer(b,dtype='<f4').astype(float)
def shift(y,semitones):
    if abs(semitones)<.22:return y
    ratio=2**(semitones/12.)
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-f','f32le','-ac','1','-ar',str(D),'-i','-',
        '-af',f'rubberband=pitch={ratio:.10f}:formant=preserved:pitchq=quality:transients=smooth:detector=soft',
        '-f','f32le','-']
    z=np.frombuffer(subprocess.check_output(cmd,input=y.astype('<f4').tobytes()),'<f4').astype(float)
    if len(z)<len(y)-D*.07:raise RuntimeError('Pitch render shortened the take')
    return z
def pitch(y,freq):
    p=pm.Sound(y,sampling_frequency=D).to_pitch(time_step=.01,pitch_floor=max(85.,.68*freq),pitch_ceiling=min(1800.,1.62*freq))
    v=p.selected_array['frequency'].copy()
    keep=v[v>0]
    if len(keep)<.36*len(v):raise RuntimeError('Invalid pitch track')
    return float(np.median(keep))
def find_splice(y,part,vowel):
    # Find a pair with the same waveform phase, spectral center and level,
    # choosing a different preferred period for every singer. 40 ms overlap,
    # and choose a held region (not the breath or the release).
    n=len(y); low=max(round(.15*D),1280)
    preferred=(.80,.70,.61,.90)[part]+(vowel-2)*.018
    horizon=n-low
    best=(-1e9,None)
    frame=(1024,180)
    for end in np.linspace(n-round(.25*D),n-XF-32,8,dtype=int):
        latest=min(end-round(.66*D),int(low+horizon*.48))
        if latest<=low:continue
        ref=y[end:end+XF];ref_r=rm(ref)
        sea=y[low:latest+XF];part_r=np.sqrt(signal.fftconvolve(sea*sea,np.ones(XF)/XF,mode='valid').clip(1e-13))
        correlations=signal.correlate(sea,ref,mode='valid')/(pot(part_r)*pot(ref_r)*XF)
        rmsDb=20*np.log10(pot(part_r)/pot(ref_r))
        length=(end-np.arange(len(correlations))-low)/horizon
        scores=correlations-.012*abs(rmsDb)-.31*abs(length-preferred)
        candidates=signal.find_peaks(scores,distance=max(2,int(D*.009)))[0]
        if len(candidates)==0:candidates=np.array([np.argmax(scores)])
        for k in sorted(candidates,key=lambda i:scores[i],reverse=True)[:11]:
            t=k+low
            a=y[t:t+XF];b=ref
            # Inter-harmonic broadband or phase grabbing across a voiced
            # transition is discouraged by derivative and log-band agreement.
            df=np.diff(a);dg=np.diff(b)
            deriv=np.clip(np.dot(df,dg)/(pot(rm(df))*pot(rm(dg))*len(df)),-1.,1.)
            freq=np.fft.rfftfreq(XF,1./D)
            def spectral(one):
                s=abs(np.fft.rfft(one*np.hanning(XF)))**2
                return np.array([s[(freq>=f0)&(freq<f1)].sum() for f0,f1 in
                    [(80,400),(400,900),(900,1700),(1700,2900),(2900,5300),(5300,8200)]])
            peak=pot(spectral(b)); near=pot(spectral(a))
            band=np.average(np.clip(abs(10*np.log10(near/peak)),0,18),weights=np.sqrt(peak))
            merit=float(scores[k]+.09*deriv-.006*band)
            if merit>best[0]:best=(merit,(t,end,float(correlations[k]),float(rmsDb[k])))
    if best[1] is None:raise RuntimeError((part,vowel,len(y),'No stable loop candidate'))
    return best[1]
def take(spec):
    (root,part,vowel,y,start,end,source,f0,name)=spec
    a=max(0,int((start-.027)*D));b=min(len(y),int((end-.04)*D))
    z=y[a:b].copy()
    z=signal.sosfiltfilt(signal.butter(2,[80,10100],btype='bandpass',fs=D,output='sos'),z)
    z=shift(z,root-source)
    if len(z)<D*.96:raise RuntimeError((root,part,vowel,name,len(z)/D))
    f=pitch(z,hz(root))
    n=np.arange(len(z))
    z*=.112/pot(rm(z[int(.32*len(z)):int(.84*len(z))]))
    # Clean only the cut onset (no time-slicing/pitch granulation).
    z[:200]*=np.sin(np.linspace(0,np.pi/2,200))**2
    stage,yEnd,corr,dBrms=find_splice(z,part,vowel)
    u=np.sin(np.linspace(0,np.pi/2,XF))**2
    tail=z[yEnd:yEnd+XF]
    body=z[stage:stage+XF].copy()
    # Correlation-aware blend: no +3dB jump for aligned waveforms, and
    # no energy dip if remaining texture is decorrelated. Small trim
    # returns naturally to unity by the end of the fade.
    ra=pot(rm(tail));rb=pot(rm(body))
    r=float(np.clip(corr,0,.9998))
    envelope=((1-u)*ra+u*rb)/np.sqrt((ra*(1-u))**2+(rb*u)**2+2*u*(1-u)*ra*rb*r)
    z[stage:stage+XF]=((1-u)*tail+u*body)*envelope
    pcm=np.rint(np.clip(z[:yEnd],-.9999,.9999)*32767).astype('<i2')
    return pcm,stage,int(round(f*1000)),dict(root=root,part=part,vowel=VOWELS[vowel],source=name,source_note=source,
        length=len(pcm)/D,loop=(yEnd-stage)/D,phase=corr,spliceRms=dBrms,sampleHz=f,
        beginSeconds=a/D,endSeconds=b/D)
def main():
 d=Path(sys.argv[1]);o=Path(sys.argv[2])
 sources=json.loads((Path(__file__).parent/'vocalset-segments.json').read_text())
 pins=json.loads((Path(__file__).parent/'vocalset-pins.json').read_text())
 samples={}
 for name,sha in pins.items():
    if name.endswith('.wav'):
        path=d/name
        assert hashlib.sha256(path.read_bytes()).hexdigest()==sha
        samples[path.stem]=audio(path)
 work=[]
 for root in PITCHES:
  for part in range(4):
   for vi,v in enumerate(VOWELS):
    preference=[4,9,3,8]
    if root<=63 and part==2:preference[2]=6
    if root<=63 and part==3:preference[3]=5
    req=f'f{preference[part]}_long_straight_{v}'
    choices=[]
    for name in samples:
        if not name.endswith('_'+v):continue
        # Prefer the same singer across registers; the two lower
        # parts may borrow a neighbouring singer if no low take exists.
        if part<2 and name!=req:continue
        if part>=2 and name!=req and (part==2 and name.startswith(('f4','f9','f5','f8')) or
             part==3 and name.startswith(('f4','f9','f3','f6'))):continue
        for reg in sources[name]:
            duration=reg['end']-reg['start']
            if duration<1.10:continue
            move=abs(root-reg['pitch'])
            cost=move+(0 if name==req else (2.6 if root<=63 else 5.2))+.48*reg['pitch_spread']-.20*min(duration,3.8)
            choices.append((cost,reg['start'],reg['end'],reg['pitch'],name))
    _,a,b,base,name=min(choices)
    work.append((root,part,vi,samples[name],a,b,base,hz(base),name))
 with ThreadPoolExecutor(int(os.environ.get('VESPER_JOBS','6'))) as pool:
    rows=list(pool.map(take,work))
    off=16+len(rows)*16
    with o.open('wb') as bank:
        bank.write(struct.pack('<4sIII',b'VSU2',len(PITCHES),4,len(VOWELS)))
        for data,begin,f,m in rows:
            bank.write(struct.pack('<IIII',off,len(data),begin,f));off+=data.nbytes
        for data,begin,f,m in rows:bank.write(data.tobytes())
    records=[a[3] for a in rows]
    (o.with_suffix('.seams.json')).write_text(json.dumps(records,indent=2))
    print(o,o.stat().st_size,hashlib.sha256(o.read_bytes()).hexdigest())
    for k in ('length','loop','phase','spliceRms'):
        print(k,np.percentile([m[k] for m in records],[0,10,50,90,100]).round(3))
if __name__=='__main__':main()

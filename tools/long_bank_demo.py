#!/usr/bin/env python3
"""Measure and audition old/new native processor binaries with the same MIDI."""
import re
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy import signal
from scipy.io.wavfile import write
d=Path(sys.argv[1]).resolve(); samplerate=48000
runner=d/'out/tests/vesper_audio'
current=d/'out/VesperVeil.ayplug/VesperVeil.so'
archive=Path(sys.argv[2]).resolve()
out=Path(sys.argv[3]).resolve()
out.mkdir(parents=True,exist_ok=True)
def lufs(series):
    cmd=['ffmpeg','-hide_banner','-f','f32le','-ar','48000','-ac','2','-i','-','-filter:a','ebur128=peak=true','-f','null','-']
    p=subprocess.run(cmd,input=series.astype('<f4').tobytes(),stderr=subprocess.PIPE,check=True)
    return float(re.findall(rb'I:\s+(-?[\d.]+) LUFS',p.stderr)[-1])
def render(lib,clips,params,seconds):
    events=[]
    for i,x in enumerate(params):
        events.append(f'p 0 {6501+i} {x} 0')
    j=1
    for t,w,len_,keys,vel in clips:
        for key in [12+w]+keys:
            b=round(t*48000); e=b+(4200 if key<48 else round(len_*48000))
            events += [f'n {b} {j} {key} {vel}',f'r {e} {j} 0 0']
            j+=1
    length=round(seconds*48000)
    (d/'sustain_example.txt').write_text(str(length)+'\n'+'\n'.join(events))
    subprocess.run([runner,lib,d/'sustain_example.txt',d/'sustain_example.f32'],stdout=subprocess.DEVNULL,check=True)
    return np.fromfile(d/'sustain_example.f32','<f4').reshape(-1,2).astype(float)
def norm(x,target=-20.):
    y=x*10**((target-lufs(x))/20)
    assert abs(y).max()<.995
    print(f'{len(y)/samplerate:.3f}s: {lufs(y):.1f} LUFS, peak {abs(y).max():.4f}',flush=True)
    return y
def save(name,y,source,prior=False,plosive=False):
    credit='VocalSet: A Singing Voice Dataset, Julia Wilkins, Prem Seetharaman, Alison Wahl & Bryan Pardo (2018), doi:10.5281/zenodo.1442513, CC BY 4.0, adapted (trimmed, pitch-transposed, looped).'
    if prior:credit+=' Prior build: tweedledee3 (Freesound 216500, 216501, 216502), CC BY 3.0, adapted.'
    if plosive:credit+=' P/T: Peter Isotalo (Commons: Voiceless bilabial plosive.ogg and Voiceless alveolar plosive.ogg), CC BY-SA 3.0, adapted. Demo CC BY-SA 4.0.'
    command=['ffmpeg','-n','-loglevel','error','-f','f32le','-ac','2','-ar','48000','-i','-',
      '-c:a','pcm_s24le','-metadata','title='+name,
      '-metadata','artist=Vesper Veil / Ayaori',
      '-metadata','comment='+source,'-metadata','copyright='+credit,str(out/(name+'.wav'))]
    subprocess.run(command,input=y.astype('<f4').tobytes(),check=True)
dry=(.28,0,.46,.39,.2,0,.76,.76,0,0)
pair=[norm(render(lib,[(.17,0,4.30,[60],.87),(4.85,4,4.25,[77],.87)],dry,9.55)) for lib in (archive,current)]
save('Vesper-Veil-Sustain-Before-After',np.concatenate((pair[0],np.zeros((24000,2)),pair[1])),
     'Dry, same MIDI, -20 LUFS each. Old at 0: C4 Ah and F5 Oh. New at 10.05 s: same notes. The old bank wraps first at roughly 0.96 s and then every 0.65 s; the new singers wrap individually.',prior=True)
clip=[
    (.11,0,3.98,[57,64,69,72],.66),
    (2.5,4,1.56,[76],.68),
    (4.39,4,3.55,[53,60,65,69],.71),
    (6.2,0,1.63,[72],.70),
    (8.26,6,.47,[55,62,67,71],.92),
    (9.17,6,.57,[55,62,67,74],.95),
    (10.0,6,.76,[55,62,67,77],.97),
    (11.32,0,4.18,[57,60,64,69],.68),
    (12.52,4,2.95,[72],.66),
]
save('Vesper-Veil-Lantern-Hymn',norm(render(current,clip,(.34,.0,.40,.48,.46,.29,.80,.74,0,1.0),18.5)),
     'Original music demo; held chords, a moving soprano, three Pa accents, and natural decay from the instrument.',plosive=True)
def mod_repeat(x):
    # Median of the energy-envelope autocorrelation near the old 650 ms
    # period; exclude the entrance/release so transient air is not measured.
    lp=signal.sosfiltfilt(signal.butter(4,17,fs=samplerate,output='sos'),np.mean(x*x,axis=1))
    v=10*np.log10(np.maximum(lp[::480],1e-8))
    # Remove very slow fades, preserving events around the old seam period.
    v=signal.detrend(v)
    return max(np.corrcoef(v[:-k],v[k:])[0,1] for k in range(63,68))
checks=[]
for w,key in [(w,k) for w in [0,2,4,5] for k in [54,60,69,77,83]]:
  pair=[render(lib,[(.1,w,7.10,[key],.83)],dry,7.60) for lib in (archive,current)]
  start=int(1.05*samplerate);end=7*samplerate
  pair=[y[start:end] for y in pair]
  stats=tuple(round(mod_repeat(v),3) for v in pair);checks.append(stats)
  print('0.65s raw envelope correlation:',w,key,stats)
print('0.65s median old/new and >0.50 count',np.median(checks,axis=0),np.sum(np.array(checks)>.50,axis=0))

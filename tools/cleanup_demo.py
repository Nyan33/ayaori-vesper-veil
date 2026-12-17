#!/usr/bin/env python3
"""Regenerate the matched Vesper Veil comparison against the archived DSP."""
import re
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy.io.wavfile import read

d=Path(sys.argv[1]).resolve(); samplerate=48000
runner=d/'out/tests/vesper_audio'
current=d/'out/VesperVeil.ayplug/VesperVeil.so'
archive=Path(sys.argv[2]).resolve()
proof=Path(sys.argv[3]).resolve()
out=Path(sys.argv[4]).resolve()
out.mkdir(parents=True,exist_ok=True)
def lufs(series):
    cmd=['ffmpeg','-hide_banner','-f','f32le','-ar','48000','-ac','2','-i','-','-filter:a','ebur128=peak=true','-f','null','-']
    p=subprocess.run(cmd,input=series.astype('<f4').tobytes(),stderr=subprocess.PIPE,check=True)
    return float(re.findall(rb'I:\s+(-?[\d.]+) LUFS',p.stderr)[-1])
def render(lib,chords,accent):
    events=[]
    for i,x in enumerate((.32,.42,.46,.39,.45,.32,.76,.76,0,accent)):
        events.append(f'p 0 {6501+i} {x} 0')
    j=1
    for t,w,len_,keys in chords:
        for key in [12+w]+keys:
            b=round(t*48000); e=b+(4200 if key<48 else round(len_*48000))
            events += [f'n {b} {j} {key} .96',f'r {e} {j} 0 0']
            j+=1
    length=round((t+len_+1.25)*48000)
    (d/'example-clean.txt').write_text(str(length)+'\n'+'\n'.join(events))
    subprocess.run([runner,lib,d/'example-clean.txt',d/'example-clean.f32'],check=True)
    return np.fromfile(d/'example-clean.f32','<f4').reshape(-1,2).astype(float)
def normalize(x):
    y=x*10**((-18.-lufs(x))/20)
    assert abs(y).max()<.995
    print(f'{len(y)/samplerate:.3f}s: {lufs(y):.1f} LUFS, peak {abs(y).max():.4f}',flush=True)
    return y
def write(name,y,source):
    command=['ffmpeg','-n','-loglevel','error','-f','f32le','-ac','2','-ar','48000','-i','-',
      '-c:a','pcm_s24le','-metadata','title='+name,
      '-metadata','artist=Vesper Veil / Ayaori',
      '-metadata','comment='+source,
      '-metadata','copyright=Vowel source: tweedledee3, Soprano Riff series (Freesound 216500, 216501, 216502), CC BY 3.0 https://creativecommons.org/licenses/by/3.0/. P and T sources: Peter Isotalo (Wikimedia Commons), Voiceless bilabial plosive.ogg and Voiceless alveolar plosive.ogg, CC BY-SA 3.0, adapted. Demo CC BY-SA 4.0 https://creativecommons.org/licenses/by-sa/4.0/.',
      str(out/(name+'.wav'))]
    subprocess.run(command,input=y.astype('<f4').tobytes(),check=True)
def host(name):
    rate,a=read(proof/(name+'.wav'))
    assert rate==48000
    return a.astype(float)/2147483648
chords=[(.1,0,1.20,[60,64,69,76]),(1.70,4,1.40,[57,64,69,72]),(3.50,6,.35,[60,64,67,72]),(4.05,6,.57,[60,64,67,72])]
pair=[normalize(render(lib,chords,0)) for lib in (archive,current)]
cue=len(pair[0])/samplerate+.38
write('Vesper-Veil-Cleanup-Before-After',np.concatenate((pair[0],np.zeros((round(.38*samplerate),2)),pair[1])),
      f'Identical MIDI / effects. Previous build first; new build starts at {cue:.2f} s. Each half -18 LUFS.')
write('Vesper-Veil-Pa-Pa-Pa',normalize(host('studio-pa-pa-pa')),
      'Actual Ayaori Studio export, three accented chords using Pa (F#0) and the Fortis Pa factory preset.')
write('Vesper-Veil-Long-Ah-Oh',normalize(host('studio-ah-oh-plain')),
      'Actual Ayaori Studio export: plain Ah first (C0), then plain Oh (E0). No accented vowels.')

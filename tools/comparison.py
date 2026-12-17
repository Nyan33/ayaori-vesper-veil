"""Generate same-MIDI Pa with and without accent, plus a no-consonant sustain."""
import sys,subprocess,re
from pathlib import Path
import numpy as np
from scipy.io.wavfile import write
d=Path(sys.argv[1]).resolve(); samplerate=48000
def lufs(signal):
    cmd=['ffmpeg','-hide_banner','-f','f32le','-ar','48000','-ac','2','-i','-','-filter:a','ebur128=peak=true','-f','null','-']
    p=subprocess.run(cmd,input=signal.astype('<f4').tobytes(),stderr=subprocess.PIPE,check=True)
    return float(re.findall(rb'I:\s+(-?[\d.]+) LUFS',p.stderr)[-1])
def render(chords,accent):
    events=[]
    for i,x in enumerate((.45,.22,.46,.39,.45,.32,.76,.76,0,accent)):
        events.append(f'p 0 {6501+i} {x} 0')
    j=1
    for t,w,len_,keys in chords:
        for key in [12+w]+keys:
            b=round(t*48000); e=b+(4200 if key<48 else round(len_*48000))
            events += [f'n {b} {j} {key} .96',f'r {e} {j} 0 0']
            j+=1
    length=round((t+len_+2.3)*48000)
    (d/'example.txt').write_text(str(length)+'\n'+'\n'.join(events))
    subprocess.run([d/'out/tests/vesper_audio',d/'out/VesperVeil.ayplug/VesperVeil.so',d/'example.txt',d/'example.f32'],check=True)
    s=np.fromfile(d/'example.f32','<f4').reshape(-1,2)
    return s
chords=[(0,6,.42,[57,64,69,72]),(.71,6,.41,[60,67,72,76]),(1.43,6,.65,[55,62,67,71]),(2.35,6,1.30,[57,64,69,72])]
pair=[]
for accent in (0,1):
    y=render(chords,accent)
    y*=10**((-16.-lufs(y))/20.)
    print('Accent',accent,'LUFS',lufs(y),'peak',abs(y).max(),'10-35ms RMS',y[480:1680].std())
    assert np.abs(y).max()<.99
    pair.append(y)
write(d/'Pa-Accent-AB.wav',samplerate,np.rint(32767*np.concatenate(pair)).astype('<i2'))
plain=render([(0,0,3.8,[57,64,69,72]),(5.5,4,3.8,[57,64,69,72])],0)
write(d/'Plain-Ah-Oh-current.wav',samplerate,np.rint(32767*plain).astype('<i2'))

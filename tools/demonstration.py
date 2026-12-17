"""Write a short original performance and keyswitch drill into the compiled module."""
from pathlib import Path
import numpy as np
from scipy.io.wavfile import write
import subprocess as sp,sys,struct
root=Path(sys.argv[1]).resolve(); bpm=96; beat=48000*60//bpm
def vlq(n):
    x=[n&127]
    while n>=128: n>>=7; x.insert(0,(n&127)|128)
    return bytes(x)
def render(label,items):
    events=[];midi=[]
    def note(at,key,length,velocity):
        j=1+len(events)//2
        s=round(at*beat);t=round((at+length)*beat)
        events.extend([f'n {s} {j} {key} {velocity/127}',f'r {t} {j} 0 0'])
        midi.extend([(round(at*480),bytes([144,key,velocity])),(round((at+length)*480),bytes([128,key,0]))])
    for at,word,keys,len_,velocity in items:
        if word!=None: note(at,12+word,.13,92)
        for k,key in enumerate(keys):note(at,key,len_,velocity-5*(len(keys)-1-k))
    seq=b'\x00\xff\x51\x03'+int(60e6/bpm).to_bytes(3,'big'); tick=0
    for at,e in sorted(midi,key=lambda item:item[0]):seq+=vlq(at-tick)+e;tick=at
    seq+=b'\x00\xff\x2f\x00'
    (root/(label+'.mid')).write_bytes(b'MThd'+struct.pack('>IHHH',6,0,1,480)+b'MTrk'+struct.pack('>I',len(seq))+seq)
    f=root/(label+'.txt');out=root/(label+'.f32')
    f.write_text(str(round((tick/480+4.4)*beat))+'\n'+'\n'.join(events))
    sp.run([root/'out/tests/vesper_audio',root/'out/VesperVeil.ayplug/VesperVeil.so',f,out],check=True)
    s=np.fromfile(out,dtype='<f4').reshape(-1,2)
    print(label,'peak RMS dBFS',20*np.log10(abs(s).max()),20*np.log10(s.std()),'tail peak',abs(s[-960:]).max())
    write(root/(label+'.wav'),48000,np.round(32767*s).astype('<i2'))
render('Vesper-Veil-Words',[(j*1.12,j,[69],.93,102)for j in range(12)]+[(13.44,None,[69],.94,102)])
render('Vesper-Veil-Procession',[
 (0,11,[57,64,69],.63,98),(.75,None,[60,67,72],.68,105),(1.5,None,[62,69,74],.37,108),(2,None,[60,67,72],.93,108),
 (3,1,[60,64,69],.81,91),(4,5,[53,60,65],1.77,83),(6,3,[55,62,67],1.78,95),
 (8,6,[57,64,69],.42,108),(8.5,7,[60,67,72],.40,110),(9,9,[64,69,76],.86,110),(10,1,[62,67,74],.42,99),
 (10.5,10,[60,67,72],.42,92),(11,6,[59,64,71],.42,91),(11.5,7,[57,64,69],.42,86),
 (12,8,[53,60,65,69],1.76,92),(14,4,[55,59,64,67],1.8,94),
 (16,11,[57,64,69],.7,99),(16.75,None,[59,64,71],.65,98),(17.5,None,[60,67,72],.41,104),(18,None,[62,69,74],.90,107),
 (19,10,[64,71,76],.42,108),(19.5,1,[66,73,78],.44,109),(20,0,[55,62,71,79],1.89,101),
 (22,2,[57,64,69,76],1.95,96),(24,9,[53,60,67,72],1.91,94),(26,4,[52,59,68,71],1.86,92),
 (28,0,[57,64,69,72],2.42,86),(30.75,5,[57,64,69],2.38,74)])

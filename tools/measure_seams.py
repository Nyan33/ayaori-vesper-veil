#!/usr/bin/env python3
"""Compare circular seam metrics of the old fixed-length and new VSU2 banks."""
import json,struct,sys,subprocess
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.fft import rfft,rfftfreq
p=Path(sys.argv[1])
new=p.read_bytes()
old=(Path(sys.argv[2]).read_bytes() if len(sys.argv)>2 else
     subprocess.check_output(['git','show','17a0c03:assets/voices.pcm'],cwd=p.parent.parent))
freq=rfftfreq(960,1/24000);win=np.hanning(960)
edges=(80,330,750,1400,2400,3700,5700,7900,10400)
rms=lambda a:np.sqrt(np.mean(a*a))
def spec(y):
    f=np.abs(rfft(y*win))**2
    return np.array([f[(freq>=a)&(freq<b)].sum() for a,b in zip(edges,edges[1:])])
def metrics(x,lo):
    i=len(x)
    jump=abs(x[lo]-x[-1])
    dx=np.diff(x[max(lo,i-2400):i])
    median=np.median(abs(dx));disp=np.quantile(abs(dx),.95)
    dyd=np.abs((x[lo+1]-x[lo])-(x[-1]-x[-2]))
    local=rms(dx)
    a=x[-960:];b=x[lo:lo+960]
    ra=rms(a);rb=rms(b)
    pa=spec(a);pb=spec(b)
    s=np.maximum(pa,pb)
    weights=np.sqrt(np.maximum(s,1e-22));weights/=np.sum(weights)
    specChange=np.dot(weights,abs(10*np.log10(np.maximum(pb,1e-15)/np.maximum(pa,1e-15))))
    return jump/max(disp,1e-12),dyd/max(local,1e-12),abs(20*np.log10(rb/ra)),specChange
data0=np.frombuffer(old,dtype='<i2').reshape((312,19200)).astype(float)/32768.
a=np.array([metrics(x,3600) for x in data0])
assert struct.unpack_from('<4sIII',new)==(b'VSU2',7,4,5)
b=[]
for k in range(140):
    off,n,lo,hz=struct.unpack_from('<IIII',new,16+k*16)
    body=np.frombuffer(new[off:off+n*2],'<i2').astype(float)/32768
    b.append(metrics(body,lo))
b=np.asarray(b)
print('Metrics: wrap derivative/p95 local derivative | derivative slope-change/local RMS | abs RMS change dB | weighted spectral change dB')
for label,z in [('Old',a),('New',b)]:
    print(label,'n',len(z),'med/p90/p99/max\n',np.percentile(z,[50,90,99,100],axis=0).round(3))

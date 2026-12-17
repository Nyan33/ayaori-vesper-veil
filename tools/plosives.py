#!/usr/bin/env python3
"""Regenerate p/t releases. See CREDITS.md for source and CC BY-SA."""
from pathlib import Path
import hashlib, subprocess, sys
from scipy import signal
import numpy as np

source = Path(sys.argv[1])
outside = Path(__file__).resolve().parents[1]
specs = {
    # Only the unvoiced release, not the vowel or the spoken voice's pitch.
    'paRelease': ('p-release.ogg', '576ae283995962f746a390fbc4461c01f6ce1e296c831d7beb9e1907acffa936', .591, .621, (170, 3900)),
    'taRelease': ('t-release.ogg', 'b67b7ae2c801ce37bc399c68473341ba6eba1e92e9a828a40583c46594f3d0c6', .898, .923, (360, 6300)),
}
preamble = """// SPDX-License-Identifier: CC-BY-SA-4.0
// Adapted pronunciation transients by Peter Isotalo (CC BY-SA 3.0).
// See CREDITS.md; regenerate with tools/plosives.py.
#pragma once
#include <cstdint>
namespace vesper {
"""
out = [preamble]
for symbol, (name, sha, start, end, band) in specs.items():
    path = source/name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
    b = subprocess.check_output(['ffmpeg','-loglevel','error','-i',path,'-ac','1','-ar','24000','-f','f32le','-'])
    y = np.frombuffer(b,dtype='<f4').astype(float)[round(start*24000):round(end*24000)]
    # Retain lip/tongue texture. Suppress subsonics/mic spikes with a gentle bandpass;
    # taper cut boundaries, then place the transient independent of the pitched body.
    y = signal.sosfiltfilt(signal.butter(2,band,fs=24000,btype='bandpass',output='sos'), y)
    y[:48] *= np.sin(np.linspace(0,np.pi/2,48))**2
    y[-120:] *= np.cos(np.linspace(0,np.pi/2,120))**2
    y -= y.mean()*np.hanning(len(y))*2
    y[[0,-1]]=0
    q = np.rint(30000*y/abs(y).max()).astype(int)
    out.append('inline constexpr int16_t '+symbol+'[] = {')
    for i in range(0,len(q),16):out.append('    '+', '.join(map(str,q[i:i+16]))+',')
    out.append('};')
out.append('} // namespace vesper')
(outside/'assets/releases.h').write_text('\n'.join(out)+'\n')

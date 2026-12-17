#!/usr/bin/env python3
"""Regenerate VesperVeil AYP3 presets and verify bit-identical recall with SDK 2.2.
Only use local binaries built from the reviewed checkout. Not a package scanner.
"""
from pathlib import Path
import argparse, shutil, tempfile, subprocess, hashlib, json
root = Path(__file__).resolve().parents[1]
# Attack, breath, diction, vibrato, release, chapel, width, level, syllable, accent.
voices={
    'Cathedral Ah': (.45,.34,.45,.58,.52,.71,.86,.69,0),
    'Canticle La': (.15,.45,.50,.40,.30,.40,.66,.72,1),
    'Veiled Eh': (.57,.36,.33,.41,.38,.55,.72,.74,2),
    'Halo Ee': (.60,.28,.34,.34,.74,.72,.81,.65,3),
    'Vigil Oh': (.37,.37,.45,.40,.44,.53,.78,.74,4),
    'Nocturne Oo': (.49,.32,.38,.53,.67,.67,.82,.72,5),
    'Marcato Pa': (.19,.25,.54,.27,.25,.45,.72,.78,6),
    'Falling Wa': (.23,.34,.67,.46,.34,.47,.71,.76,7),
    'Prayer Ma': (.31,.27,.45,.32,.49,.59,.79,.78,8),
    'Whisper Sa': (.27,.57,.45,.28,.34,.57,.76,.79,9),
    'Toccata Ta': (.09,.28,.32,.33,.19,.38,.78,.72,10),
    'Procession Pa Wa': (.22,.32,.52,.47,.40,.55,.82,.73,11),
}
voices={k:(*v,0) for k,v in voices.items()}
voices.update({
    'Plain Ah': (.45,.22,.46,.39,.45,.32,.76,.76,0,0),
    'Plain Oh': (.45,.22,.46,.39,.45,.32,.76,.76,4,0),
    'Fortis Pa': (.20,.15,.46,.39,.37,.32,.76,.76,6,1),
    'Fortis Ta': (.20,.15,.46,.39,.37,.32,.76,.76,10,1),
})
def main():
    if not __debug__: raise RuntimeError("Run with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sdk_cli',type=Path)
    parser.add_argument('local_bundle',type=Path)
    parser.add_argument('trim_bundle',type=Path)
    parser.add_argument('--write',action='store_true',help='write our repository fixtures')
    args=parser.parse_args()
    def pin(bundle):
        return Path(str(bundle)+'.sha256').read_text().strip()
    cli=args.sdk_cli.resolve()
    factory=root/'Presets'
    if args.write: factory.mkdir(exist_ok=True)
    # Use the already-authorized build volume. Windows runner TEMP can use
    # an 8.3 alias (RUNNER~1), which the SDK correctly refuses as noncanonical.
    # Keep path-validation intact and never stage files in that profile.
    work_root=args.local_bundle.resolve().parent
    with tempfile.TemporaryDirectory(prefix='vesper-presets-',dir=work_root) as work:
        w=Path(work)
        pkg=w/'VesperVeil.ayplug'
        shutil.copytree(args.local_bundle,pkg)
        assert json.loads((pkg/'manifest.json').read_text())['id']=='org.ayaori.vesperveil'
        cmd=[cli,'render',pkg,pin(args.local_bundle),args.trim_bundle.resolve(),pin(args.trim_bundle)]
        generated=w/'VesperVeil.ayplug.data/org.ayaori.vesperveil/Presets'
        hashes=set()
        for name,values in voices.items():
            name+='.aypreset'
            a=w/(name+'.wav'); b=w/(name+'.recall.wav')
            controls=[v for i,n in enumerate(values) for v in ['--set','source',str(6501+i),str(n)]]
            subprocess.run([*cmd,a,*controls,'--save-preset','source',name],check=True,stdout=subprocess.DEVNULL)
            data=(generated/name).read_bytes()
            if args.write: (factory/name).write_bytes(data)
            assert (factory/name).read_bytes()==data
            dest=pkg/'Presets'/name
            dest.parent.mkdir(exist_ok=True);shutil.copyfile(factory/name,dest)
            subprocess.run([*cmd,b,'--load-factory','source',name],check=True,stdout=subprocess.DEVNULL)
            assert a.read_bytes()==b.read_bytes()
            digest=hashlib.sha256(a.read_bytes()).hexdigest()
            hashes.add(digest)
            print(name,digest,flush=True)
        assert len(hashes)==len(voices)
if __name__=='__main__':main()

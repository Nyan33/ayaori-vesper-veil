# Vesper Veil

A compact soprano instrument for Ayaori Studio. Four independent lines of
openly licensed sustained recordings sing per note, by six VocalSet
vocalists across the range (sopranos and two mezzo-sopranos). The captured
takes were individual performances, not a simultaneous quartet session.
Send silent syllable changes from the piano roll. No external sample player,
online connection or live 3D renderer is needed.
![G0 selects Wa in the actual Ayaori Studio native editor while C4 plays](docs/Vesper-Veil.png)

[Download the latest verified ZIP](https://github.com/Nyan33/ayaori-vesper-veil/releases/latest)

[Installation](INSTALL.txt) · [Recording credits](CREDITS.md) ·
[Demo MIDI](docs/Vesper-Veil-Procession.mid) · [Keyswitch drill](docs/Vesper-Veil-Words.mid)

## Play

Select **Vesper Veil** in Ayaori, then use MIDI 48–84 (C3 to C6). The editor
buttons change the saved default; silent MIDI 12–23 keyswitches temporarily
override it. The selected syllable is fixed when the note starts, so held
notes keep singing even after you move to the next syllable. No custom
piano-roll panel is required.

| Key | MIDI | Sound | Key | MIDI | Sound |
|---|---:|---|---|---:|---|
| C0 | 12 | Ah | F#0 | 18 | Pa |
| C#0 | 13 | La | G0 | 19 | Wa |
| D0 | 14 | Eh | G#0 | 20 | Ma |
| D#0 | 15 | Ee | A0 | 21 | Sa |
| E0 | 16 | Oh | A#0 | 22 | Ta |
| F0 | 17 | Oo | B0 | 23 | Pa / Wa |

Put a short switch note at or just before the chord. A simultaneous switch
is applied first, regardless of same-frame note order. B0 advances once
per onset group (22 ms window). Switches apply across lanes, do not produce
pitches and are cleared on reset. Include a switch at the start of each phrase,
especially after a seek or loop restart. The latch does not replace the saved
preset. Syllable (6509, integer 0–11) and Accent (6510) can be automated.

**Plain Ah** and **Plain Oh** are long vowels with no consonant or forced
accent. **Fortis Pa** and **Fortis Ta** release their consonants more firmly
and together at higher velocities. **P/T Accent** is sampled per note,
defaults to zero, does not alter gentle playing, and has no effect on pure
vowels, La, Wa, Ma or Sa. In Pa/Wa mode it only affects Pa. The brief
consonant is from an adapted recording of [p] or [t]; voiced sustains remain
the choir bank. Breath adds optional short entrance air, not steady hiss.
The other controls set attack, diction, vibrato, release, chapel diffusion
mix, stereo width and output level.

## What's inside

- 32 active MIDI notes, 4 parts each, per-note glide, velocity, pitch scoop,
  vibrato, staggered entries and a stereo eight-line feedback room.
- Five separately recorded vowels in seven overlapping pitch zones.
  Each section member has its own resonant sample and phase-aligned loop.
  Loops are staggered in time and pitch zones change between voices on
  different notes. Pa and Ta use separately recorded consonant releases.
  La, Wa, Ma and Sa use modeled articulation before the recorded vowel.
  This is a fixed articulation set, not a lyrics engine or recorded legato library.
- 16 portable AYP3 factory presets. All data is in the processor and editor
  modules; no sample path or credentials are stored in the preset.
- An original offline Blender Cycles chapel still with gilt butterfly motifs.
  No game assets, commercial library audio or copyrighted reference songs.
- Listen for some synthetic coloration in exposed high notes. The intended
  use is chord writing. The voice bank uses CC BY 4.0; see
  [credits and attribution](CREDITS.md).

## Build locally

Requires C++20, CMake 3.20+, a Qt 6 Widgets toolchain compatible with Studio,
and [Ayaori SDK 2.2](https://github.com/Nyan33/ayaori-plugin-sdk) at
12a94ca7a45fdad83fcd5638ef783a53709d3899. From this checkout with that SDK
source at sdk/:

```sh
cmake -S sdk -B sdk-build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/sdk-install" -DBUILD_TESTING=OFF
cmake --build sdk-build --config Release --target install --parallel 2
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$PWD/sdk-install;$QT_ROOT"
cmake --build build --config Release --parallel 2
ctest --test-dir build -C Release --output-on-failure
python tools/pack.py build/VesperVeil.ayplug dist
```

With a multi-config generator the package is in build/Release instead.
For Windows use Visual Studio 2022 and the same MSVC Qt build as the target
host. Use the same architecture and runtime for both binaries. The local
workflow tests both native packages. On main it publishes a new version
only after the Windows editor and WAV smoke test passes against the pinned
public Ayaori Studio release. It creates the tag and release automatically;
to publish a new version, bump the CMake project version. Existing tags and
assets are never overwritten.

## Reproduce the assets and tests

The PCM bank and PNG ship in the source; ordinary builds do not need the
offline tools. The voice processor reads signed 16-bit mono 24 kHz samples,
from 140 distinct zones of variable lengths. Each record specifies its own
measured tuning and loop offsets. To regenerate, save the VocalSet originals
(unshortened WAVs, see CREDITS.md) to WORK. With Python 3.12, scipy, numpy,
praat-parselmouth 0.4.6 and ffmpeg with librubberband, run
python tools/vocalset.py WORK assets/voices.pcm. Input SHA-256 digests and
voiced note intervals are pinned. The script cuts, gently filters, pitch
transposes while preserving formants, and uses phase and spectral similarity
to select a correlation-aware 40 ms overlap in each take. Inspect the
generated seam report and update the CMake digest if rebuilding with
different tool versions. To regenerate assets/releases.h, save the two
pronunciation files linked in CREDITS.md as p-release.ogg and t-release.ogg
and run python tools/plosives.py WORK. Those short clips do not supply pitch.
Set WK to a writable offline work folder; run Blender 4.3.2 in background
with -P tools/chapel.py -- full to create the .blend and hall-final.png.
The latter is embedded in the Qt editor as assets/hall.png.

On Linux tools/demonstration.py WORK and tools/comparison.py WORK render
the installed DSP directly through the test executable with the build
directory at WORK/out. The Pa Accent comparison matches integrated loudness using ffmpeg ebur128,
not peak normalization. tools/cleanup_demo.py also makes a same-MIDI
before/after from the two processor binaries, plus demos from the Studio
exports produced by tests/studio_qa.cpp. tools/long_bank_demo.py renders a 19.6 s dry sustained
A/B against an archived processor and a separate musical demonstration.
tools/presets.py verifies factory
state and byte-identical renders through the Ayaori SDK CLI. Tests include
both the native module and editor. tests/studio_qa.cpp is a separate
developer harness linked with the Studio source tree, not included in the
plugin. See INSTALL.txt for platform limitations.

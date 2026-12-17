# Vocal sources and rights

The sustained PCM bank uses **VocalSet: A Singing Voice Dataset**, Julia
Wilkins, Prem Seetharaman, Alison Wahl and Bryan Pardo, ISMIR 2018,
[original data v1.2](https://doi.org/10.5281/zenodo.1442513), under
[Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/).
The selected anonymous singers are f3, f4, f5, f6, f8 and f9. f5 and f8 are
mezzo-sopranos. The current bank blends distinct recorded notes for an
instrument. No 8Dio / Kontakt material, AZALI music or game assets are used.

Inputs are the complete, unchanged f*_long_straight_*.wav takes in
[this pinned mirror](https://github.com/mblackman/vocalset-vowel-voicebanks/tree/c48ab544e94e9788fec11be52b365026bb4a017c/source/vocalset),
not that project's 80 ms game clips. The source subset was verified against
that commit's Git blob SHA-1 and our SHA-256 manifest. The adaptation
extracts voiced portions, transposes near each zone, fits phase-aware
loop points, and trims, resamples, gently filters and gain-matches the
samples; this changes the recordings. The recorded vowels are from
individual sessions, not a choir singing together. The vowel-bank adaptation
is distributed under CC BY 4.0, whose text is in LICENSES/CC-BY-4.0.txt.

If distributing the supplied **before/after** listening test, the previous
version also uses the CC0 A-major scale by mooncubedesign and
Female-vibrato-1.wav by Beetricks, and **Soprano Riff**, **Soprano Riff Two**
and **Soprano Riff Three** by [tweedledee3](https://freesound.org/people/tweedledee3/),
[Freesound 216500](https://freesound.org/people/tweedledee3/sounds/216500/),
[216501](https://freesound.org/people/tweedledee3/sounds/216501/) and
[216502](https://freesound.org/people/tweedledee3/sounds/216502/),
adapted from [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
None of those old recordings is in the new playable bank.

Original plugin code and the host adapter derived from Ayaori Adagio: AGPL-3.0-only
(LICENSE). Ayaori SDK: GPL-3.0-only. Original artwork: CC BY-SA 4.0.

## Spoken stop releases

The p/t transients in assets/releases.h are derived from **Voiceless bilabial
plosive.ogg** and **Voiceless alveolar plosive.ogg**, respectively, both by
**Peter Isotalo**, under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
Sources: [bilabial p](https://commons.wikimedia.org/wiki/File:Voiceless_bilabial_plosive.ogg)
([original Ogg](https://upload.wikimedia.org/wikipedia/commons/5/51/Voiceless_bilabial_plosive.ogg));
[alveolar t](https://commons.wikimedia.org/wiki/File:Voiceless_alveolar_plosive.ogg)
([original Ogg](https://upload.wikimedia.org/wikipedia/commons/0/02/Voiceless_alveolar_plosive.ogg)).
The unvoiced releases were isolated, tapered, filtered, normalized and
resampled; the vowel of the spoken source is not retained. The adaptation
including those releases, and the accompanying demos that use them, is
distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
This does not change the separate license for the original vowel bank or code,
and does not imply endorsement. See LICENSES/CC-BY-SA-4.0.txt.

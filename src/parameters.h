// SPDX-License-Identifier: AGPL-3.0-only
#pragma once
#include "ayplug.h"
namespace vesper {
enum Control : uint32_t { Attack, Breath, Shape, Motion, Release, Space, Width, Level, Word, Accent, Count };
inline constexpr const char* names[]={"Ah","La","Eh","Ee","Oh","Oo","Pa","Wa","Ma","Sa","Ta","Pa / Wa"};
inline constexpr const char* switches[]={"C0","C#0","D0","D#0","E0","F0","F#0","G0","G#0","A0","A#0","B0"};
inline constexpr AyParam knobs[Count]={
 {6501,0,AY_AUTOMATE,0,1,.29f,"Attack","Voice",nullptr},
 {6502,0,AY_AUTOMATE,0,1,.39f,"Breath","Voice",nullptr},
 {6503,0,AY_AUTOMATE,0,1,.46f,"Diction","Voice",nullptr},
 {6504,0,AY_AUTOMATE,0,1,.55f,"Vibrato","Voice",nullptr},
 {6505,0,AY_AUTOMATE,0,1,.40f,"Release","Envelope",nullptr},
 {6506,0,AY_AUTOMATE,0,1,.55f,"Chapel","Room",nullptr},
 {6507,0,AY_AUTOMATE,0,1,.78f,"Width","Room",nullptr},
 {6508,0,AY_AUTOMATE,0,1,.73f,"Level","Output",nullptr},
 {6509,0,AY_DISCRETE|AY_AUTOMATE,0,11,0,"Syllable","Voice","Ah|La|Eh|Ee|Oh|Oo|Pa|Wa|Ma|Sa|Ta|Pa / Wa"},
 {6510,0,AY_AUTOMATE,0,1,0.f,"P/T Accent","Voice",nullptr}
};
}

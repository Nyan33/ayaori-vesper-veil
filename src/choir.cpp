// SPDX-License-Identifier: AGPL-3.0-only
// Vesper Veil • per-voice vowel morphs and sampled soprano sections.
// The Ayaori host adapter and room topology derive from Ayaori Adagio.
#include "parameters.h"
#include "../assets/releases.h"
#include "ayeditor.h"
#include "aystate_v2.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>
#include <span>
#include <cstring>
#include <stdexcept>
#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
extern "C" IMAGE_DOS_HEADER __ImageBase;
#else
extern "C" const unsigned char vesper_bank_data[], vesper_bank_limit[];
#endif

namespace vesper {
using Bytes = std::span<const uint8_t>;
namespace {
Bytes embedded() {
#ifdef _WIN32
    HMODULE self=reinterpret_cast<HMODULE>(&__ImageBase);
    HRSRC res=FindResourceW(self,MAKEINTRESOURCEW(101),MAKEINTRESOURCEW(10));
    if(!res) return {};
    HGLOBAL data=LoadResource(self,res);
    if(!data) return {};
    auto bytes=static_cast<const uint8_t*>(LockResource(data));
    if(!bytes) return {};
    return {bytes,SizeofResource(self,res)};
#else
    return {vesper_bank_data,reinterpret_cast<uintptr_t>(vesper_bank_limit)
                             -reinterpret_cast<uintptr_t>(vesper_bank_data)};
#endif
}
struct LR {
    float l{},r{};
    LR operator*(float v) const {return {l*v,r*v};}
    LR& operator+=(LR v){l+=v.l;r+=v.r;return *this;}
};
struct Hall {
    // Orthogonal feedback network. Only delay indices and damping memories
    // are touched on reset: valid lengths prevent stale data after a panic.
    struct Line {
        std::vector<float> z; size_t p{},valid{}; float damping{},gain{};
        float pop(float pole){
            float wet=valid==z.size()?z[p]:0.f;
            damping+=pole*(wet-damping);
            if(std::abs(damping)<1.e-19f)damping=0;
            return damping;
        }
        void push(float x){
            z[p]=x;
            if(++p==z.size())p=0;
            if(valid<z.size())++valid;
        }
    };
    Line lines[8];
    // Allpass cascades turn isolated early reflections into diffuse arrivals.
    struct Diffuse{
        Line pass[4];
        void init(unsigned rate,const float* times){
            for(int i=0;i<4;i++)pass[i].z.resize(unsigned(rate*times[i])|1);
        }
        float run(float x){
            for(auto& d:pass){
                float old=d.valid==d.z.size()?d.z[d.p]:0.f;
                const float y=old-.65f*x;
                d.push(x+.65f*y);x=y;
            }
            return x;
        }
        void reset(){for(auto& t:pass)t.valid=t.p=0;}
    };
    Diffuse left,right;
    float pole;
    explicit Hall(unsigned rate) {
        constexpr float l[]={.00931f,.00692f,.00502f,.00303f};
        constexpr float r[]={.01019f,.00754f,.00561f,.00393f};
        left.init(rate,l);right.init(rate,r);
        constexpr float times[]={.0173f,.0231f,.0289f,.0347f,.0427f,.0503f,.0577f,.0691f};
        for(size_t i=0;i<8;i++){
            auto& d=lines[i];d.z.resize(unsigned(times[i]*rate)|1);
            d.gain=std::pow(.001f,times[i]/3.15f);
        }
        pole=1.f-std::exp(-18300.f/rate);
    }
    void reset(){left.reset();right.reset();for(auto& d:lines){d.p=d.valid=0;d.damping=0;}}
    LR run(LR in){
        in={left.run(in.l),right.run(in.r)};
        float w[8]={},mean=0;
        for(int i=0;i<8;++i){w[i]=lines[i].pop(pole);mean+=w[i];}
        mean*=.25f;
        for(int i=0;i<8;++i){
            auto& d=lines[i];
            // Exchange a little stereo energy into the opposite side.
            const float exciteL=.82f*in.l+.18f*in.r,exciteR=.82f*in.r+.18f*in.l;
            float excitation=(i&1?exciteL:exciteR)*(i&2?.38f:-.38f);
            d.push(excitation+(w[(i+3)%8]-mean)*d.gain);
        }
        return {(w[1]-w[2]+w[4]-w[6])*.52f,(w[0]-w[3]+w[5]-w[7])*.52f};
    }
};
constexpr uint32_t Tag=0x50534556;
constexpr unsigned sourceRate=24000;
constexpr float tau=6.28318530718f;
constexpr std::array<int,7> roots{51,57,63,69,75,81,84};
constexpr unsigned vowels=5,members=4,entries=roots.size()*members*vowels;
struct Take {
    const uint8_t* data{};
    unsigned size{},loop{};
    float hz{};
};
uint32_t small(const uint8_t* p) {
    return p[0]|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);
}
std::array<Take,entries> indexBank(){
    Bytes bank=embedded();
    constexpr unsigned headerSize=16+entries*16;
    if(bank.size()<headerSize || std::memcmp(bank.data(),"VSU2",4)!=0
        || small(bank.data()+4)!=roots.size() || small(bank.data()+8)!=members
        || small(bank.data()+12)!=vowels)throw std::runtime_error("Vocal bank header");
    std::array<Take,entries> groups{};
    size_t cursor=headerSize;
    for(unsigned i=0;i<groups.size();++i){
        auto row=bank.data()+16+i*16;
        const auto start=small(row),len=small(row+4),loop=small(row+8),hz=small(row+12);
        if(start!=cursor || len<16000 || len>120000 || loop>=len-9000 || loop<900
            || hz<105000 || hz>1450000 || 2u*len>bank.size()-cursor)
            throw std::runtime_error("Vocal bank loop");
        groups[i]={bank.data()+start,len,loop,float(hz)*.001f};
        cursor+=2u*len;
    }
    if(cursor!=bank.size())throw std::runtime_error("Vocal bank trailing bytes");
    return groups;
}
struct Member{
    const Take* body{};
    double position{},step{};
    float drift{},target{},x{},y{},sn{},cs{},pan{},gain{},delay{},low{},mouth{},breathy{},hi{},wander{};
    float stopDelay{},stopSpeed{},stopWeight{};
    uint32_t seed{};
    bool looped{};
    float noise(){
        seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;
        return float(seed)*(2.f/4294967296.f)-1.f;
    }
    float read() const {
        auto* data=body->data;
        const unsigned N=body->size,Loop=body->loop;
        const double pos=position;
        unsigned index=unsigned(pos),next=index+1==N?Loop:index+1;
        auto get=[&](unsigned i){const auto* p=data+i*2;return float(int((p[0]+256u*p[1]+32768u) & 65535u)-32768)*(1.f/32768.f);};
        // Cubic interpolation cuts the high-frequency images from linear
        // bank conversion without a post-EQ over the whole instrument.
        const float u=float(pos-index);
        const float a=get((looped&&index==Loop)?N-1:index>0?index-1:0);
        const float b=get(index),c=get(next),d=get(next+1==N?Loop:next+1);
        return b+.5f*u*(c-a+u*(2*a-5*b+4*c-d+u*(3*(b-c)+d-a)));
    }
};
struct Note{
    std::array<Member,4> section{};
    uint32_t lane{},id{},key{},word{},frames{},glide{};
    float accent{},amplitude{},velocity{},base{},attackInv{},drop{},duration{},gate{1.f};
    double pitch{1},goal{1},mul{1};
    bool held{};
    LR output{};
};
struct Choir{
    std::array<Note,32> notes{};
    float values[Count]{},smooth[Count]{},slew{},dt{},hiPole{},hissPole{},lipPole{},oralPole{},carryDrop{};
    const std::array<Take,entries> bank;
    Hall hall;
    uint32_t rate{},word{},serial{};
    uint64_t now{},last{};
    bool changed{},phase{},nextWa{};
    LR carry{};
    explicit Choir(uint32_t hz):bank(indexBank()),hall(hz),rate(hz){
        dt=1.f/rate;
        auto pole=[&](float f){return 1.f-std::exp(-tau*f*dt);};
        slew=pole(21);hiPole=pole(5100);hissPole=pole(1400);lipPole=pole(560);oralPole=pole(1750);carryDrop=1-pole(145);
        for(unsigned i=0;i<Count;++i)values[i]=knobs[i].initial;
        reset();
    }
    void select(unsigned n,bool latch){
        word=n;changed=latch;nextWa=phase=false;last=UINT64_MAX;
    }
    void reset(){
        notes={};carry={};now=serial=0;hall.reset();
        std::copy_n(values,Count,smooth);
        select(unsigned(values[Word]),false);
    }
    void parameter(unsigned i,float val){values[i]=val;if(i==Word)select(unsigned(val),false);}
    static bool isSwitch(const AyEvent& e){return e.kind==AY_ON && e.value>=11.5f && e.value<23.5f;}
    void start(const AyEvent& e){
        if(e.value<48 || e.value>84)return;
        unsigned n=unsigned(e.value+.5f);
        unsigned w=word;
        if(w==11){
            // Treat a rolled chord within 22 ms as one syllable; don't drift
            // when a host re-slices a block in the middle of the chord.
            if(last==UINT64_MAX || now-last>rate*22/1000){
                phase=nextWa;nextWa=!nextWa;last=now;
            }
            w=phase?7:6;
        }
        auto* v=&notes[0];
        for(auto& q:notes){
            if(!q.id){v=&q;break;}
            if((!q.held&&v->held)||(q.held==v->held&&q.frames>v->frames))v=&q;
        }
        carry+=v->output;*v={};
        v->held=true;v->lane=e.lane;v->id=e.id;v->velocity=e.velocity;v->key=n;v->word=w;v->base=e.value;
        v->amplitude=.55f*(.36f*e.velocity+.64f*std::sqrt(e.velocity));
        v->duration=(.045f+.089f*values[Shape])*(w==9?1.26f:(w==10||w==6)?.61f:1.f);
        v->attackInv=1.f/(.014f+values[Attack]*values[Attack]*(w>=6?.128f:.41f));
        // A stronger consonant, not accented vowels. Pa/Wa resolves above,
        // so only its Pa branch can use the accented plosive.
        v->accent=(w==6 || w==10)?values[Accent]*ramp((e.velocity-.53f)/.40f):0.f;
        const double freq=440.*std::exp2((e.value-69.)/12.);
        const unsigned vowel=w>=2&&w<=5?w-1:0;
        ++serial;
        for(unsigned j=0;j<4;++j){
            Member& m=v->section[j];m.seed=0x2d0b4a1u*(serial+77)+0x110c2cb9u*(j+1)+n*97;
            static constexpr float pan[]={-.73f,.64f,.21f,-.27f};
            static constexpr float cents[]={-7.9f,5.1f,9.3f,-3.3f};
            static constexpr float gains[]={.96f,.89f,.74f,.85f};
            m.pan=pan[j];m.gain=gains[j];m.delay=j==0?0.f:.002f+j*.0068f+.0035f*m.noise();
            // Stagger the register splits. Adjacent MIDI notes never
            // replace all four singers' material at the same threshold.
            const float split[]={-1.11f,-.37f,.37f,1.11f};
            unsigned root=0;
            while(root+1<roots.size() && e.value>=(roots[root]+roots[root+1])*.5f+split[j])++root;
            m.body=&bank[(root*members+j)*vowels+vowel];
            m.step=sourceRate*freq/m.body->hz/rate*std::exp2((cents[j]+m.noise()*3.05)/1200.);
            float a=tau*m.noise(),da=tau*(5.34f+.52f*m.noise())*dt;
            m.x=std::cos(a);m.y=std::sin(a);m.cs=std::cos(da);m.sn=std::sin(da);
            m.position=(w==1?47:164)*(1+m.noise());m.wander=.00135f*m.noise();
            if(w==6 || w==10){
                const float human=(.0014f+.0012f*m.noise())*j;
                m.stopDelay=.0027f+human+m.delay*(.57f-.40f*v->accent);
                m.stopSpeed=(1.03f-.23f*values[Shape])*(1.f+.096f*m.noise());
                m.stopWeight=(.31f+.46f*v->accent)*(.88f+.12f*m.noise());
            }
        }
    }
    void event(const AyEvent& e){
        if(e.kind==AY_PARAMETER){parameter(ay_index_v2(knobs,Count,e.id),e.value);return;}
        if(e.kind==AY_PANIC){reset();return;}
        if(e.kind==AY_ON){if(isSwitch(e))select(unsigned(e.value+.5f)-12,true);else start(e);return;}
        for(auto& v:notes)if(v.held && v.lane==e.lane && v.id==e.id){
            if(e.kind==AY_GLIDE){
                v.goal=std::exp2((std::clamp(e.value,48.f,84.f)-v.base)/12.);
                v.glide=e.duration;v.mul=std::pow(v.goal/v.pitch,1./v.glide);
            }else if(e.kind==AY_OFF){
                v.held=false;
                v.drop=std::exp(-6.91f*dt/(.058f+.92f*values[Release]));
            }
        }
    }
    static float ramp(float x){x=std::clamp(x,0.f,1.f);return x*x*(3-2*x);}
    LR tick(){
        for(unsigned i=0;i<Word;++i)smooth[i]+=(values[i]-smooth[i])*slew;
        LR mix=carry;carry=carry*carryDrop;
        if(std::abs(carry.l)+std::abs(carry.r)<1.e-16f)carry={};
        for(auto& v:notes)if(v.id){
            LR y{};unsigned w=v.word;
            float age=v.frames*dt;
            for(auto& m:v.section){
                float t=age-m.delay;
                if(w==6 || w==10){
                    // The voiced sample remains unchanged. The brief actual
                    // p/t release is independent of pitch; singers' releases
                    // converge with accent but do not become identical.
                    const float p=(age-m.stopDelay)*24000.f*m.stopSpeed;
                    const auto* release=w==6?paRelease:taRelease;
                    const unsigned length=w==6?std::size(paRelease):std::size(taRelease);
                    if(p>=0.f && p<float(length-1)){
                        unsigned i=unsigned(p);
                        const float stop=(release[i]+(p-i)*(release[i+1]-release[i]))/32768.f;
                        const float amp=m.stopWeight*stop*m.gain*v.amplitude*v.gate;
                        y.l+=amp*(.76f-.48f*m.pan);y.r+=amp*(.76f+.48f*m.pan);
                    }
                }
                if(t<0)continue;
                float interp=t/v.duration;
                float onset=1,burst=0,air=0;
                float s=m.read();
                float white=m.noise();m.hi+=hiPole*(white-m.hi);m.breathy+=hissPole*(m.hi-m.breathy);
                float hiss=m.hi-m.breathy;

                if(w==1 || w==7 || w==8){
                    // Shape the same voiced wave before opening the vowel,
                    // not two phase-incompatible takes crossfading at once.
                    m.low+=lipPole*(s-m.low);
                    m.mouth+=oralPole*(s-m.mouth);
                    const float closed=w==1?.86f*m.mouth+.24f*m.low:
                                       w==7?.77f*m.low+.18f*m.mouth:m.low*.72f;
                    const float open=w==1?ramp((t-.012f)/.077f):
                          ramp((interp-(w==8?.61f:.12f))*(w==8?1.9f:.96f));
                    s=closed+open*(s-closed);
                }
                if(w==6 || w==10){
                    // Close the tract briefly before the vowel, then open
                    // continuously. No synthetic white noise in p or t.
                    const float closure=(w==6?.012f:.016f)+.030f*(v.duration/.61f-.045f)/.089f;
                    onset=ramp((t-closure)*(w==6?48.f:41.f));
                }else if(w==9){
                    burst=.044f*hiss*ramp(interp*7)*(1-ramp((interp-.41f)*1.56f));
                    onset=ramp((interp-.63f)*2.12f);
                }
                // Optional, band-limited breath only near an entrance.
                // No injected noise after the brief first 95 ms.
                air=(hiss*.010f+.009f*m.breathy)*(1-ramp(t/.095f))*smooth[Breath];
                s=(s+air)*onset*ramp(t*v.attackInv*(w==1?2.45f:1.f))+burst;
                float amp=m.gain*(.97f+.034f*m.x)*v.amplitude*v.gate;
                y.l+=s*amp*(.76f-.48f*m.pan);y.r+=s*amp*(.76f+.48f*m.pan);
                if(!(v.frames%1024u))m.target=.006f*m.noise();
                m.drift+=.12f*slew*(m.target-m.drift);
                float vibrato=(.19f+.81f*ramp((t-.02f)*3.1f))*smooth[Motion]*(.0105f*m.y+.0014f*m.x)+m.drift;
                float scoop=(w==7?.047f:w==8?.035f:.024f)*(1-ramp(t*10));
                m.position+=m.step*v.pitch*(1+vibrato+m.wander*m.x-scoop);
                if(m.position>=m.body->size){m.position-=(m.body->size-m.body->loop);m.looped=true;}
                float next=m.x*m.cs-m.y*m.sn;
                m.y=m.x*m.sn+m.y*m.cs;m.x=next;
                if(!(v.frames&2047u)){float scale=1/std::sqrt(m.x*m.x+m.y*m.y);m.x*=scale;m.y*=scale;}
            }
            v.output=y;mix+=y;++v.frames;
            if(v.glide)v.pitch=--v.glide?v.pitch*v.mul:v.goal;
            if(!v.held && (v.gate*=v.drop)<.00001f)v={};
        }
        LR wet=hall.run(mix);
        float room=smooth[Space];mix=mix*(1-.18f*room);mix+=wet*(room*1.33f);
        float mid=(mix.l+mix.r)*.5f,side=(mix.l-mix.r)*smooth[Width]*.76f;
        auto out=[&](float u){float a=u*smooth[Level]*1.64f;return a/std::sqrt(1.f+a*a);};
        ++now;return {out(mid+side),out(mid-side)};
    }
};
void* create(uint32_t rate) try {
    if(rate<8000 || rate>192000)return nullptr;
    return new Choir(rate);
}catch(...){return nullptr;}
void destroy(void* raw){delete static_cast<Choir*>(raw);}
void reset(void* raw){if(raw)static_cast<Choir*>(raw)->reset();}
int32_t get(const void* raw,uint32_t id,float* dst){
    unsigned i=ay_index_v2(knobs,Count,id);
    if(!raw || !dst || i==Count)return AY_INVALID;
    *dst=static_cast<const Choir*>(raw)->values[i];return AY_OK;
}
int32_t set(void* raw,uint32_t id,float val) {
    unsigned i=ay_index_v2(knobs,Count,id);
    if(!raw || i==Count || !ay_value_v2(knobs+i,val))return AY_INVALID;
    auto& p=*static_cast<Choir*>(raw);
    p.parameter(i,val);if(!p.now)p.smooth[i]=val;
    return AY_OK;
}
uint32_t save(const void* raw,uint8_t* out,uint32_t cap){
    return raw?ay_save_params_v2(Tag,knobs,Count,static_cast<const Choir*>(raw)->values,out,cap):0;
}
int32_t load(void* raw,const uint8_t* bytes,uint32_t n){
    if(!raw || ay_load_params_v2(Tag,knobs,Count,static_cast<Choir*>(raw)->values,bytes,n)!=AY_OK)return AY_INVALID;
    reset(raw);return AY_OK;
}
int32_t process(void* raw,const AyBlockV2* b) {
    if(!raw || !ay_validate_block_v2(ayaori_plugin_v2(AY_ABI_V2),b))return ay_silence_v2(b,AY_INVALID);
    auto& p=*static_cast<Choir*>(raw);unsigned at=0;
    for(uint32_t i=0;i<b->frames;++i){
        const unsigned begin=at;
        while(at<b->count && b->events[at].frame==i)++at;
        // Pre-latch all switches before sounding notes in the same frame.
        // A panic delimits a group; subsequent notes belong to the reset.
        for(unsigned k=begin;k<at;){
            unsigned end=k;while(end<at && b->events[end].kind!=AY_PANIC)++end;
            for(unsigned j=k;j<end;++j)if(Choir::isSwitch(b->events[j]) || b->events[j].kind==AY_PARAMETER)p.event(b->events[j]);
            for(unsigned j=k;j<end;++j)if(!Choir::isSwitch(b->events[j]) && b->events[j].kind!=AY_PARAMETER)p.event(b->events[j]);
            if(end<at)p.event(b->events[end]);k=end+1;
        }
        auto s=p.tick();b->output[2*i]=s.l;b->output[2*i+1]=s.r;
    }
    return AY_OK;
}
}
}
extern "C" AY_V2_EXPORT const AyPluginV2* ayaori_plugin_v2(uint32_t abi) {
    using namespace vesper;
    static const AyPluginV2 choir={AY_ABI_V2,sizeof(AyPluginV2),AY_INSTRUMENT_V2,AY_MIDI_V2|AY_GLIDE_V2,
        0,2,Count,0,"org.ayaori.vesperveil","Vesper Veil","Ayaori",VESPER_VERSION,knobs,
        create,destroy,reset,process,get,set,save,load,nullptr};
    return abi==AY_ABI_V2?&choir:nullptr;
}
extern "C" AY_V2_EXPORT const AyTelemetryV1* ayaori_telemetry_v1(uint32_t abi) {
    using namespace vesper;
    static const AyTelemetryV1 meter{AY_EDITOR_ABI_V1,sizeof(AyTelemetryV1),39,0,"org.ayaori.vesperveil",
        [](const void* ctx,uint8_t* output,uint32_t capacity)->uint32_t{
            if(!ctx||!output||capacity<39)return 0;
            const auto& c=*static_cast<const Choir*>(ctx);std::fill_n(output,39,0);
            for(const auto& v:c.notes)if(v.held){
                int n=std::clamp(int(v.base+12*std::log2(v.pitch)+.5),48,84)-48;
                output[n]=std::max(output[n],uint8_t(1+126*v.velocity));
            }
            output[37]=c.changed?uint8_t(c.word+1):0;
            output[38]=c.word==11?uint8_t(c.phase?8:7):uint8_t(c.word+1);return 39;
        }};
    return abi==AY_EDITOR_ABI_V1?&meter:nullptr;
}

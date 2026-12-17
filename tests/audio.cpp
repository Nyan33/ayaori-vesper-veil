// SPDX-License-Identifier: AGPL-3.0-only
#include "ayplug_v2.h"
#include <vector>
#include <algorithm>
#include <cmath>
#include <functional>
#include <iostream>
#include <fstream>
#include <filesystem>
#include <stdexcept>
#include <sstream>
#include <iomanip>
#include <array>
#include <chrono>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <dlfcn.h>
#endif
#define CHECK(expr) do{if(!(expr)) throw std::runtime_error(#expr);}while(false)

using Sound=std::vector<float>;
using Score=std::vector<AyEvent>;
AyEvent on(unsigned t,float pitch,float v=.72f,unsigned id=1) {return {t,AY_ON,0,id,0,pitch,v,0};}
AyEvent off(unsigned t,unsigned id=1) {return {t,AY_OFF,0,id,0,0,0,0};}
AyEvent set(unsigned t,unsigned id,float value){return {t,AY_PARAMETER,AY_GLOBAL,id,0,value,0,0};}
AyEvent panic(unsigned t){return {t,AY_PANIC,AY_GLOBAL,0,0,0,0,0};}
const AyPluginV2* api;
struct Choir {
    void* p;
    explicit Choir(unsigned rate=48000):p(api->create(rate)){CHECK(p);}
    ~Choir(){api->destroy(p);}
    void change(unsigned id,float val){CHECK(api->set(p,id,val)==AY_OK);}
    float read(unsigned id){float x=-1;CHECK(api->get(p,id,&x)==AY_OK);return x;}
    Sound play(Score events,unsigned length,unsigned block=256) {
        api->reset(p);
        Sound out(length*2,-10.f);
        std::stable_sort(events.begin(),events.end(),[](auto a,auto b){return a.frame<b.frame;});
        unsigned next=0;
        for(unsigned pos=0;pos<length;pos+=block){
            auto n=std::min(block,length-pos);
            std::array<AyEvent,AY_MAX_EVENTS> slice;
            unsigned used=0;
            while(next<events.size() && events[next].frame<pos+n){
                CHECK(used<AY_MAX_EVENTS);
                auto e=events[next++]; e.frame-=pos;slice[used++]=e;
            }
            AyBlockV2 b{sizeof(b),n,pos,nullptr,out.data()+pos*2,slice.data(),used,0};
            CHECK(api->process(p,&b)==AY_OK);
        }
        CHECK(next==events.size());
        for(float x:out)CHECK(std::isfinite(x) && std::abs(x)<1.001f);
        return out;
    }
};
double energy(const Sound& x,unsigned start=0,unsigned end=0){
    if(end==0)end=unsigned(x.size()/2); CHECK(end>start && end*2<=x.size());
    double sum=0;
    for(unsigned i=2*start;i<2*end;i++)sum+=x[i]*x[i];
    return std::sqrt(sum/(2*(end-start)));
}
double estimateA4(const Sound& x) {
    double best=0,tone=0;
    for(int freq=4300;freq<=4500;++freq){
        double re=0,im=0;
        for(int i=1200;i<24800;i+=4){
            double angle=6.28318530718*(freq*.1)*i/48000;
            re+=x[2*i]*std::cos(angle);im+=x[2*i]*std::sin(angle);
        }
        double power=re*re+im*im;
        if(power>best){best=power;tone=.1*freq;}
    }
    return tone;
}
void tests(){
    Choir x;
    CHECK(api->parameter_count==10);
    CHECK(api->set(x.p,6509,3.8f)==AY_INVALID&&api->set(x.p,6509,12)==AY_INVALID);
    std::array<Sound,11> versions;
    for(unsigned w=0;w<12;++w){
        CHECK(energy(x.play({on(0,12+w),off(3000)},7712))==0);
        auto one=x.play({on(0,69),on(0,12+w,.57f,2),off(1,2),off(16731)},25000);
        CHECK(energy(one)>.002);
        CHECK(one==x.play({on(0,12+w,.57f,2),on(0,69),off(1,2),off(16731)},25000,97));
        CHECK(one==x.play({set(0,6509,float(w)),on(0,69),off(16731)},25000));
        x.change(6509,0);
        if(w<11){for(unsigned n=0;n<w;++n) CHECK(one!=versions[n]);versions[w]=one;}
        else CHECK(one==versions[6]);
    }
    std::cout<<"12 silent switches, same-frame order, automation and slice recall OK\n";
    auto two=x.play({on(0,23,.5f,5),on(0,61),on(0,65,.7f,2),on(4800,60,.75f,3)},21000);
    CHECK(two==x.play({on(0,18,.5f,5),on(0,61),on(0,65,.7f,2),on(4800,19,.5f,6),on(4800,60,.75f,3)},21000));
    CHECK(x.play({on(0,62)},22000)==x.play({on(0,62),on(2900,19,.7f,2),off(3500,2)},22000));
    CHECK(x.read(6509)==0);
    CHECK(energy(x.play({on(0,47),on(0,85,.5f,2)},10000))==0);
    for(unsigned n=48;n<=84;++n)CHECK(energy(x.play({on(0,n)},16000),4100)>.004);
    auto longNote=x.play({on(0,69),panic(115000)},119000);
    CHECK(energy(longNote,105000,114000)>.003&&energy(longNote,115000)==0);
    double f=estimateA4(longNote);std::cout<<"A4 estimate "<<f<<" Hz\n";CHECK(f>434&&f<446);
    auto note=x.play({on(0,64),off(4800)},70000);
    auto slide=x.play({on(0,64),{500,AY_GLIDE,0,1,3890,71,0,0},off(4800)},70000);
    CHECK(slide!=note && energy(note,20000,32000)>.0001);
    x.change(6509,7);auto wav=x.play({on(0,65)},24000);
    std::vector<uint8_t> data(api->save(x.p,nullptr,0));CHECK(data.size()==92);
    CHECK(api->save(x.p,data.data(),data.size())==92);
    Choir q;CHECK(api->load(q.p,data.data(),data.size())==AY_OK);
    CHECK(q.read(6509)==7&&wav==q.play({on(0,65)},24000,173));
    data[2]^=127;CHECK(api->load(q.p,data.data(),data.size())==AY_INVALID&&q.read(6509)==7);
    for(unsigned rate:{8000,44100,48000,88200,96000,192000}){
        Choir engine(rate);Score many;
        for(unsigned i=0;i<120;++i)many.push_back(on(i*29,48+i%37,.89f,i+1));
        many.push_back(panic(rate-4));CHECK(energy(engine.play(many,rate))>.001);
    }
    const Score chord={on(0,60,.99f),on(0,64,.99f,2),on(0,67,.99f,3),
        off(71502),off(71502,2),off(71502,3)};
    for(int w:{0,1,2,3,4,5,7,8,9}){
        Choir plain,forte;
        plain.change(6509,float(w));forte.change(6509,float(w));forte.change(6510,1);
        CHECK(plain.play(chord,90000)==forte.play(chord,90000,83));
    }
    for(int w:{6,10}){
        Choir plain,forte;
        for(auto* c:{&plain,&forte}){
            c->change(6509,float(w));
            c->change(6506,0);
        }
        forte.change(6510,1);
        CHECK(plain.play({on(0,69,.49f)},30000)==forte.play({on(0,69,.49f)},30000));
        auto a=plain.play(chord,90000),b=forte.play(chord,90000);
        const double early=energy(a,160,770),strong=energy(b,160,770);
        CHECK(strong>1.3*early && strong>.0005);
        // Same voiced sound, not simply pushing the whole chord in gain.
        CHECK(std::equal(a.begin()+6400,a.end(),b.begin()+6400));
        CHECK(energy(b,60000,71000)>.001);
        auto automation=chord;automation.push_back(set(0,6510,1));
        CHECK(b==plain.play(automation,90000,83));
        std::cout<<"Transient onset boost ("<<w<<"): "<<20*std::log10(strong/early)
                 <<" dB; sustain/release bit identical after 67 ms\n";
    }
    // A held note never gets new synthetic breath, even with Breath on max
    // and after crossing the loop boundary. The dry release is clean too.
    for(int w:{0,4,6,10}){
        Choir zero,full;
        for(auto* c:{&zero,&full}){c->change(6506,0);c->change(6509,float(w));}
        zero.change(6502,0);full.change(6502,1);
        auto a=zero.play(chord,90000),b=full.play(chord,90000);
        CHECK(!std::equal(a.begin(),a.begin()+6000,b.begin()));
        CHECK(std::equal(a.begin()+11800,a.end(),b.begin()+11800));
    }
    for(unsigned w:{0,4})for(int key:{54,69,81}){
        Choir dry,room;
        for(auto* c:{&dry,&room})c->change(6509,float(w));
        dry.change(6506,0);room.change(6506,.55f);
        const Score held={on(0,key,.88f),off(330000)};
        auto a=dry.play(held,415000), b=room.play(held,415000);
        // Includes several passes around each part's independent loop.
        for(unsigned t=12000;t<324000;t+=4800)
            CHECK(energy(a,t,t+4800)>.004);
        CHECK(energy(a,395000,410000)<1.e-7 && energy(b,395000,410000)>.00001);
        const Score slide={on(0,key,.88f),{164000,AY_GLIDE,0,1,8800,float(key+3),0,0},off(310000)};
        const auto continuous=dry.play(slide,324000);
        for(unsigned t=162400;t<175200;t+=1600)
            CHECK(energy(continuous,t,t+1600)>.003);
        CHECK(continuous==dry.play(slide,324000,233));
    }
    Choir motif,voice;
    for(auto* c:{&motif,&voice}){c->change(6506,0);c->change(6509,11);}
    voice.change(6510,1);
    // B0 mode: Pa gets the control; a Wa-only trigger after group advance
    // is identical once the first dry chord has ended.
    const Score alternating={on(0,60,.99f),off(1500),on(48000,64,.98f,2),off(80000,2)};
    auto ab0=motif.play(alternating,110000),ab1=voice.play(alternating,110000);
    CHECK(!std::equal(ab0.begin(),ab0.begin()+1800,ab1.begin()));
    CHECK(std::equal(ab0.begin()+96000,ab0.end(),ab1.begin()+96000));
    std::cout<<"Plain and soft syllables bypass accent; Pa/Wa only accents Pa; no noise is injected into sustain or release\n";
    std::cout<<"Range, A/B grouped chord, latch, state, pitch glide, panic, six rates OK\n";
}
void score(const char* midi,const char* path) {
    std::ifstream in(midi);
    CHECK(in);
    Score events;
    unsigned t,id,length;float key,vel;char cmd;
    CHECK(in>>length);
    while(in>>cmd>>t>>id>>key>>vel){
        switch(cmd){
            case 'n':events.push_back(on(t,key,vel,id));break;
            case 'r':events.push_back(off(t,id));break;
            case 'p':events.push_back(set(t,id,key));break;
            default: CHECK(false);
        }
    }
    CHECK(in.eof() && events.size()>=2);
    Choir x;
    auto result=x.play(events,length);
    std::ofstream out(path,std::ios::binary);
    out.write(reinterpret_cast<const char*>(result.data()),std::streamsize(result.size()*sizeof(float)));
    CHECK(out);
    std::cout<<events.size()<<" events; "<<length<<" stereo frames; RMS "<<energy(result)<<'\n';
}
int main(int argc,char** argv) try {
    CHECK(argc==2 || argc==4);
#ifdef _WIN32
    auto handle=LoadLibraryW(std::filesystem::path(argv[1]).wstring().c_str()); CHECK(handle);
    auto entry=reinterpret_cast<AyEntryV2>(GetProcAddress(handle,"ayaori_plugin_v2"));
#else
    auto handle=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
    if(!handle)throw std::runtime_error(dlerror());
    auto entry=reinterpret_cast<AyEntryV2>(dlsym(handle,"ayaori_plugin_v2"));
#endif
    CHECK(entry && !entry(0) && !entry(1) && !entry(3));
    api=entry(2);
    CHECK(api && std::string(api->id)=="org.ayaori.vesperveil");
    if(argc==4)score(argv[2],argv[3]);else tests();
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}

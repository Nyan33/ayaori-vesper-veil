// SPDX-License-Identifier: GPL-3.0-only
// Test only the local CMake-built bundle. Verify both native binaries against
// the independent outputs of this build before calling the extension.
#include "ayeditor.h"
#include "../src/parameters.h"
#include <QApplication>
#include <QCryptographicHash>
#include <QDir>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QKeyEvent>
#include <QLibrary>
#include <QWidget>
#include <cstdio>
#include <stdexcept>
using namespace vesper;
#define require(cond) do{if(!(cond))throw std::runtime_error("line " + std::to_string(__LINE__) + ": " #cond);}while(false)

QByteArray data(const QString& path,qint64 maximum) {
    QFile f(path);
    require(!QFileInfo(path).isSymLink() && f.open(QIODevice::ReadOnly));
    require(f.size()>0 && f.size()<=maximum);
    auto bytes=f.readAll(); require(bytes.size()==f.size()); return bytes;
}
QByteArray digest(const QString& path){
    return QCryptographicHash::hash(data(path,33554432),QCryptographicHash::Sha256).toHex();
}
struct Session {
    bool reject=false;
    int editing=-1, commits=0, cancels=0;
    uint32_t previous=0;
    float value[Count]{};
    int note=-1,on=0,off=0;float velocity=0;
    Session(){for(int i=0;i<Count;++i)value[i]=knobs[i].initial;}
};
int32_t get(void* context,uint32_t id,float* v) {
    auto& s=*static_cast<Session*>(context);auto i=id-knobs[0].id;
    if(i>=Count || !v)return 0;*v=s.value[i];return 1;
}
int32_t edit(void* context,uint32_t action,uint32_t id,float v) {
    Session& s=*static_cast<Session*>(context);int i=int(id-knobs[0].id);
    if(i<0||i>=Count||!(v>=0&&v<=knobs[i].maximum))return 0;
    if(action==AY_EDIT_BEGIN){if(s.editing>=0||v!=s.value[i])return 0;s.editing=i;return 1;}
    if(i!=s.editing)return 0;
    if(action==AY_EDIT_SET)return !s.reject;
    if(action==AY_EDIT_END){s.commits++;s.value[i]=v;}
    else if(action==AY_EDIT_CANCEL)s.cancels++;
    else return 0;
    s.editing=-1;return 1;
}
int32_t preview(void* context,uint32_t id,uint32_t midi,float velocity) {
    Session& s=*static_cast<Session*>(context);
    if(!id||midi<48||midi>84)return 0;
    if(!velocity) {
        if(id!=s.previous || int(midi)!=s.note)return 0;
        s.off++;s.note=-1;
    } else {
        if(s.note>=0||id==s.previous||velocity>1||velocity<0)return 0;
        s.note=int(midi);s.on++;s.previous=id;s.velocity=velocity;
    }
    return 1;
}
int main(int argc,char** argv)try {
    QApplication app(argc,argv);app.setQuitOnLastWindowClosed(false);
    const auto paths=app.arguments();require(argc==4||argc==5);
    QDir package(paths[1]);
    auto editor=QJsonDocument::fromJson(data(package.filePath("editor.json"),4096)).object();
    auto manifest=QJsonDocument::fromJson(data(package.filePath("manifest.json"),4096)).object();
    require(editor["format"]=="ayeditor" && editor["abi"].toInt()==1 && editor["backend"]=="qt6-widgets");
    require(editor["id"]=="org.ayaori.vesperveil"&&manifest["id"]==editor["id"]);
    auto path=[&](int arg,QJsonObject meta){
        auto name=QFileInfo(paths[arg]).fileName();auto target=package.filePath(name);auto expected=digest(paths[arg]);
        require(name==meta["module"].toString() && expected==meta["sha256"].toString().toLatin1() && expected==digest(target));
        return target;
    };
    (void)path(3,manifest);require(manifest["sha256"]==editor["processorSha256"]);
    QLibrary lib(path(2,editor));lib.setLoadHints(QLibrary::ResolveAllSymbolsHint);
    const auto entry=reinterpret_cast<AyEditorEntryV1>(lib.resolve("ayaori_editor_v1"));
    if(!entry)std::fprintf(stderr,"%s\n",qPrintable(lib.errorString()));
    require(entry&&!entry(0)&&!entry(2));auto ui=entry(1);
    require(ui&&QString::fromUtf8(ui->id)=="org.ayaori.vesperveil" && ui->meterBytes==39);
    Session s;
    AyEditorHostV1 host{1,sizeof(AyEditorHostV1),&s,get,edit,preview,
        [](void*,uint8_t*,uint32_t)->uint32_t{return 0;},nullptr,0,0};
    auto invalid=host;invalid.edit=nullptr;
    require(!ui->create(nullptr)&&!ui->create(&invalid));
    auto handle=ui->create(&host);require(handle&&!ui->visible(handle)&&ui->show(handle)&&ui->show(handle));
    app.processEvents();
    QWidget* panel=nullptr;
    for(auto window:QApplication::topLevelWidgets())if(window->windowTitle()=="Vesper Veil")panel=window;
    require(panel);
    panel->resize(1040,646);app.processEvents();
    if(argc==5)require(panel->grab().save(paths[4]));
    auto mouse=[&](QEvent::Type type,QPointF p) {
        QMouseEvent e(type,p,panel->mapToGlobal(p),type==QEvent::MouseMove?Qt::NoButton:Qt::LeftButton,
                     type==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
        QApplication::sendEvent(panel,&e);
    };
    auto drag=[&](int i) {
        double x=65.+113.75*(i==Accent?1:i==0?0:i+1);
        mouse(QEvent::MouseButtonPress,{x,476});mouse(QEvent::MouseMove,{x,462});mouse(QEvent::MouseButtonRelease,{x,462});
    };
    for(int i=0;i<Word;++i){drag(i);require(s.value[i]>knobs[i].initial && s.editing==-1);}
    drag(Accent);require(s.value[Accent]>0);require(s.commits==9);
    s.reject=true;auto old=s.value[0];drag(0);require(s.cancels==1 && s.value[0]==old);s.reject=false;
    mouse(QEvent::MouseButtonDblClick,{79,476});require(s.value[0]==knobs[0].initial);
    for(int i=1;i<=12;++i){
       QPointF key{57.+84.*(i%12),370};
       mouse(QEvent::MouseButtonPress,key);mouse(QEvent::MouseButtonRelease,key);require(s.value[Word]==i%12);
    }
    mouse(QEvent::MouseButtonPress,{79,476});mouse(QEvent::MouseMove,{79,431});
    QKeyEvent cancel(QEvent::KeyPress,Qt::Key_Escape,Qt::NoModifier);QApplication::sendEvent(panel,&cancel);
    require(s.cancels==2&&s.value[0]==knobs[0].initial);
    double x=13;
    for(int n=48;n<=84;++n) {
        const bool black=(0x54a>>(n%12))&1;
        QPointF p(x+(black?0:23.04),black?585:625);
        mouse(QEvent::MouseButtonPress,p);require(s.note==n);mouse(QEvent::MouseButtonRelease,p);require(s.note==-1);
        if(!black)x+=46.09;
    }
    require(s.on==37&&s.off==37);
    mouse(QEvent::MouseButtonPress,{20,561});require(s.note==48&&s.velocity<.3f);
    mouse(QEvent::MouseMove,{1019,632});require(s.note==84&&s.velocity>.9f);
    panel->close();require(!ui->visible(handle)&&s.off==39&&s.note==-1);
    require(ui->show(handle));panel->resize(520,323);app.processEvents();
    mouse(QEvent::MouseButtonPress,{10,311});require(s.note==48);
    ui->close(handle);ui->close(handle);require(s.on==s.off);
    require(ui->show(handle));mouse(QEvent::MouseButtonPress,{39,238});require(s.editing==0);
    ui->destroy(handle);require(s.editing==-1&&s.cancels==3);
    std::puts("Vesper Veil Qt 6: independent pins, ABI, nine gestures, rejection, reset, 12 syllables, 37 preview notes, velocity, glissando, half scale, close/reopen and cleanup passed.");
    return 0;
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 1;}

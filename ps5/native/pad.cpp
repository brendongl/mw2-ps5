// Four stable DualSense slots through SDL virtual gamepads. GPL-3.0-only.
// ScePad public prefix / button map adapted from SpeedBreaker PS5 (GPL-3.0-or-later).
#include <SDL3/SDL.h>
#include <array>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <climits>
#include <mutex>

extern "C" {
struct Users { int ids[4]; };
int sceUserServiceInitialize(const void*);
int sceUserServiceGetInitialUser(int*);
int sceUserServiceGetLoginUserIdList(Users*);
int scePadInit(void);
int scePadOpen(int,int,int,const void*);
int scePadGetHandle(int,int,int);
int scePadClose(int);
int scePadReadState(int,void*);
int scePadSetVibration(int,const void*);
int scePadSetVibrationMode(int,int);
}
namespace {
struct Data { uint32_t buttons; uint8_t lx,ly,rx,ry,l2,r2; uint8_t reserved[66]; uint8_t connected; uint8_t tail[179]; };
static_assert(sizeof(Data)==256 && offsetof(Data,connected)==76);
struct Slot { int user=-1,handle=-1; bool owned=false,connected=false; SDL_JoystickID id=0; int last_open=INT_MIN,last_read=INT_MIN; uint32_t last_buttons=0; };
std::array<Slot,4> slots;
std::mutex mutex;
bool initialized=false;
uint64_t next_scan=0;
void close(Slot& s) {
    if(s.handle>=0 && s.owned) scePadClose(s.handle);
    s.handle=-1; s.owned=false; s.connected=false;
}
void open(Slot& s) {
    if(s.user<0 || s.handle>=0) return;
    s.handle=scePadOpen(s.user,0,0,nullptr); s.owned=s.handle>=0;
    if(s.handle<0) s.handle=scePadGetHandle(s.user,0,0);
    if(s.handle!=s.last_open) {
        fprintf(stderr,"[ps5 pad] user=%d open=%d owned=%d\n",s.user,s.handle,s.owned);
        s.last_open=s.handle;
    }
    if(s.handle>=0) scePadSetVibrationMode(s.handle,2);
}
bool read(Slot& s,Data& d) {
    std::memset(&d,0,sizeof(d)); d.lx=d.ly=d.rx=d.ry=128;
    if(s.handle<0) return s.connected=false;
    const int rc=scePadReadState(s.handle,&d);
    const bool ok=rc>=0 && d.connected;
    if(rc!=s.last_read || ok!=s.connected) {
        fprintf(stderr,"[ps5 pad] user=%d read=%d connected=%u buttons=%08x\n",s.user,rc,d.connected,d.buttons);
        s.last_read=rc;
    }
    static const bool trace=std::getenv("MW2_TRACE_PAD")!=nullptr;
    if(trace && d.buttons!=s.last_buttons) {
        fprintf(stderr,"[ps5 pad] user=%d buttons=%08x connected=%u\n",s.user,d.buttons,d.connected);
        s.last_buttons=d.buttons;
    }
    // System overlays own these samples. Keep the connection/slot, but do not
    // leak stale sticks, triggers or buttons into gameplay beneath the shell.
    if(ok && (d.buttons&0x80000000u)) {
        d.buttons=0; d.lx=d.ly=d.rx=d.ry=128; d.l2=d.r2=0;
    }
    s.connected=ok;
    if(!ok) {close(s); std::memset(&d,0,sizeof(d)); d.lx=d.ly=d.rx=d.ry=128;}
    return ok;
}
bool contains(const Users& u,int id) { for(int v:u.ids) if(v==id) return true;return false; }
void scan(uint64_t now) {
    if(now<next_scan) return;
    next_scan=now+1000;
    Users users{{-1,-1,-1,-1}};
    const bool listed=sceUserServiceGetLoginUserIdList(&users)>=0;
    int initial=-1; sceUserServiceGetInitialUser(&initial);
    if(listed) for(auto& s:slots) if(s.user>=0 && !contains(users,s.user)) {close(s);s.user=-1;}
    // Reserve initial user's primary slot. Never move an existing owner on a reconnect.
    if(slots[0].user<0 && initial>=0 && (!listed || contains(users,initial))) {
        bool assigned=false; for(const auto& s:slots) assigned|=s.user==initial;
        if(!assigned) {slots[0].user=initial;fprintf(stderr,"[ps5 pad] primary user=%d\n",initial);}
    }
    if(listed) for(int user:users.ids) {
        if(user<0) continue;
        bool assigned=false; for(const auto& s:slots) assigned|=s.user==user;
        if(assigned) continue;
        for(auto& s:slots) if(s.user<0) {s.user=user;fprintf(stderr,"[ps5 pad] extra user=%d\n",user);break;}
    }
    // A failed user enumeration does not sign anyone out or erase their identity.
    for(auto& s:slots) {open(s);Data data;read(s,data);}
}
Sint16 stick(uint8_t v) { return v>=128 ? Sint16((int(v)-128)*32767/127) : Sint16((int(v)-128)*256); }
Sint16 trigger(uint8_t v) {return Sint16(int(v)*257-32768);}
void SDLCALL update(void* user) {
    const auto index=reinterpret_cast<uintptr_t>(user);
    SDL_Joystick* joy=SDL_GetJoystickFromID(slots[index].id);
    if(!joy) return;
    Data d; {std::lock_guard guard(mutex);read(slots[index],d);}
    const struct {uint32_t bit;SDL_GamepadButton button;} buttons[]={
        {0x4000,SDL_GAMEPAD_BUTTON_SOUTH},{0x2000,SDL_GAMEPAD_BUTTON_EAST},
        {0x8000,SDL_GAMEPAD_BUTTON_WEST},{0x1000,SDL_GAMEPAD_BUTTON_NORTH},
        {0x100000,SDL_GAMEPAD_BUTTON_BACK},{0x8,SDL_GAMEPAD_BUTTON_START},
        {0x2,SDL_GAMEPAD_BUTTON_LEFT_STICK},{0x4,SDL_GAMEPAD_BUTTON_RIGHT_STICK},
        {0x400,SDL_GAMEPAD_BUTTON_LEFT_SHOULDER},{0x800,SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER},
        {0x10,SDL_GAMEPAD_BUTTON_DPAD_UP},{0x40,SDL_GAMEPAD_BUTTON_DPAD_DOWN},
        {0x80,SDL_GAMEPAD_BUTTON_DPAD_LEFT},{0x20,SDL_GAMEPAD_BUTTON_DPAD_RIGHT}
    };
    for(auto b:buttons) SDL_SetJoystickVirtualButton(joy,b.button,(d.buttons&b.bit)!=0);
    const Sint16 axes[]={stick(d.lx),stick(d.ly),stick(d.rx),stick(d.ry),trigger(d.l2),trigger(d.r2)};
    for(unsigned i=0;i<6;++i) SDL_SetJoystickVirtualAxis(joy,i,axes[i]);
}
bool SDLCALL rumble(void* user,Uint16 low,Uint16 high) {
    std::lock_guard guard(mutex); const auto& s=slots[reinterpret_cast<uintptr_t>(user)];
    const uint8_t motors[]={uint8_t(low>>8),uint8_t(high>>8)};
    return s.connected && s.handle>=0 && scePadSetVibration(s.handle,motors)>=0;
}
}
extern "C" int mw2_ps5_pads_init(void) {
    if(initialized) return 0;
    // SDL's offscreen window never gets desktop keyboard focus. ScePad owns
    // console focus; allow its state through SDL's otherwise silent focus filter.
    if(!SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS,"1")) return -1;
    sceUserServiceInitialize(nullptr); scePadInit();
    // Fixed virtual IDs prevent SDL's enumeration order from shifting P3 into P2
    // when P2 disconnects. Rust tests physical connectivity before opening a pad.
    for(unsigned i=0;i<4;++i) {
        SDL_VirtualJoystickDesc d;SDL_INIT_INTERFACE(&d);
        d.type=SDL_JOYSTICK_TYPE_GAMEPAD;d.vendor_id=0x054c;d.product_id=0x0ce6;
        d.naxes=SDL_GAMEPAD_AXIS_COUNT;d.nbuttons=SDL_GAMEPAD_BUTTON_COUNT;
        static const char* names[]={"MW2 DualSense 1","MW2 DualSense 2","MW2 DualSense 3","MW2 DualSense 4"};
        d.name=names[i];d.userdata=reinterpret_cast<void*>(uintptr_t(i));d.Update=update;d.Rumble=rumble;
        slots[i].id=SDL_AttachVirtualJoystick(&d);
        if(!slots[i].id) {
            while(i) SDL_DetachVirtualJoystick(slots[--i].id);
            for(auto& s:slots) s.id=0;
            return -1;
        }
    }
    initialized=true;
    {std::lock_guard guard(mutex);scan(0);}
    return 0;
}
extern "C" void mw2_ps5_pads_poll_at(uint64_t now) {if(initialized) {std::lock_guard guard(mutex);scan(now);} }
extern "C" void mw2_ps5_pads_poll(void) {mw2_ps5_pads_poll_at(SDL_GetTicks());}
extern "C" uint32_t mw2_ps5_pad_id(unsigned i) {
    std::lock_guard guard(mutex);return i<4 && slots[i].connected ? slots[i].id:0;
}
extern "C" int mw2_ps5_pad_connected_id(uint32_t id) {
    std::lock_guard guard(mutex); for(const auto& s:slots) if(id && s.id==id) return s.connected;return 0;
}
extern "C" int mw2_ps5_pad_user(unsigned i) {std::lock_guard guard(mutex);return i<4?slots[i].user:-1;}
extern "C" void mw2_ps5_pads_shutdown(void) {
    // Called after input threads stop; never hold our mutex while entering SDL.
    for(auto& s:slots) {if(s.id) SDL_DetachVirtualJoystick(s.id);s.id=0;}
    {std::lock_guard guard(mutex);for(auto& s:slots) {close(s);s=Slot{};} }
    initialized=false;next_scan=0;
}

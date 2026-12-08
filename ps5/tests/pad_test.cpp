// LibScePad/UserService mock adapted from SpeedBreaker ps5_pad_test.cpp, GPL-3.0-or-later.
// Tests our actual four-slot bridge with real SDL3 (no console required).
#include <SDL3/SDL.h>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
extern "C" {
int mw2_ps5_pads_init(void); void mw2_ps5_pads_poll_at(uint64_t);
uint32_t mw2_ps5_pad_id(unsigned);int mw2_ps5_pad_connected_id(uint32_t);
int mw2_ps5_pad_user(unsigned);void mw2_ps5_pads_shutdown(void);
}
static int g_failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { g_failures++; printf("  FAIL %s:%d: %s: ", __FILE__, __LINE__, #cond); printf(__VA_ARGS__); printf("\n"); } } while (0)

// The stand-in console.
static int g_users[4] = { 10, 20, -1, -1 }, g_initial = 10;
static bool g_listFails = false;
static bool g_live[4], g_borrowed[4], g_open[4], g_readFails[4];
static int g_closes[4];
static uint32_t g_buttons[4];
static bool g_deflected[4];
static uint8_t g_motors[4][2];

static int IndexOf(int user)
{
    assert(user >= 10 && user <= 40 && user % 10 == 0);
    return user / 10 - 1;
}
static int IndexOfHandle(int handle)
{
    assert(handle >= 100 && handle < 104);
    return handle - 100;
}

extern "C"
{
    struct Users
    {
        int userId[4];
    };
    int sceUserServiceInitialize(const void*) { return 0; }
    int sceUserServiceGetInitialUser(int* user)
    {
        *user = g_initial;
        return g_initial < 0 ? -1 : 0;
    }
    int sceUserServiceGetLoginUserIdList(Users* list)
    {
        if (g_listFails)
            return -1;
        memcpy(list->userId, g_users, sizeof(g_users));
        return 0;
    }
    int scePadInit(void) { return 0; }
    int scePadOpen(int user, int type, int index, const void* param)
    {
        assert(!type && !index && !param);
        const int i = IndexOf(user);
        if (g_borrowed[i])
            return -1;  // the system has it open: scePadGetHandle
        assert(!g_open[i]);
        g_open[i] = true;
        return 100 + i;
    }
    int scePadGetHandle(int user, int, int)
    {
        const int i = IndexOf(user);
        return g_borrowed[i] ? 100 + i : -1;
    }
    int scePadClose(int handle)
    {
        const int i = IndexOfHandle(handle);
        assert(!g_borrowed[i] && g_open[i]);
        g_open[i] = false;
        g_closes[i]++;
        return 0;
    }
    int scePadReadState(int handle, void* data)
    {
        const int i = IndexOfHandle(handle);
        assert(g_open[i] || g_borrowed[i]);
        if (g_readFails[i])
            return -1;
        uint8_t* d = static_cast<uint8_t*>(data);
        memset(d, 0, 256);
        memcpy(d, &g_buttons[i], 4);
        memset(d + 4, 128, 4);  // sticks at rest
        if(g_deflected[i]) memset(d + 4,255,6);
        d[76] = g_live[i];
        return 0;
    }
    int scePadSetVibration(int handle, const void* param)
    {
        memcpy(g_motors[IndexOfHandle(handle)], param, 2);
        return 0;
    }
    int scePadSetVibrationMode(int handle, int mode)
    {
        IndexOfHandle(handle);
        assert(mode == 2);
        return 0;
    }
}


static uint64_t now=0;
static void tick() {now+=1001;mw2_ps5_pads_poll_at(now);SDL_UpdateGamepads();SDL_PumpEvents();}
int main() {
    SDL_SetHint(SDL_HINT_JOYSTICK_HIDAPI,"0");
    // Native rendering owns VideoOut, while SDL has an unfocused offscreen window.
    SDL_SetHint(SDL_HINT_VIDEO_DRIVER,"offscreen");
    assert(SDL_Init(SDL_INIT_GAMEPAD | SDL_INIT_VIDEO));
    SDL_Window* window=SDL_CreateWindow("native pad regression",640,480,SDL_WINDOW_HIDDEN);
    assert(window && SDL_GetKeyboardFocus()==nullptr);
    for(int i=0;i<4;++i) {g_users[i]=(i+1)*10;g_live[i]=true;g_buttons[i]=0x1000u<<i;}
    g_borrowed[3]=true;
    assert(mw2_ps5_pads_init()==0);
    SDL_Gamepad* pads[4];uint32_t ids[4];
    for(int i=0;i<4;++i) {ids[i]=mw2_ps5_pad_id(i);assert(ids[i]);pads[i]=SDL_OpenGamepad(ids[i]);assert(pads[i]);}
    tick();
    const SDL_GamepadButton expected[]={SDL_GAMEPAD_BUTTON_NORTH,SDL_GAMEPAD_BUTTON_EAST,SDL_GAMEPAD_BUTTON_SOUTH,SDL_GAMEPAD_BUTTON_WEST};
    for(int i=0;i<4;++i) {
        CHECK(mw2_ps5_pad_user(i)==(i+1)*10,"identity %d",i);
        for(int j=0;j<4;++j) CHECK(SDL_GetGamepadButton(pads[i],expected[j])==(i==j),"independent buttons %d/%d",i,j);
        CHECK(SDL_GetGamepadAxis(pads[i],SDL_GAMEPAD_AXIS_LEFTX)==0,"centered stick");
        CHECK(SDL_GetGamepadAxis(pads[i],SDL_GAMEPAD_AXIS_LEFT_TRIGGER)==0,"released trigger");
        CHECK(SDL_RumbleGamepad(pads[i],(i+1)*0x1100,(i+1)*0x2200,1000),"rumble accepted");
        CHECK(g_motors[i][0]==(i+1)*0x11 && g_motors[i][1]==(i+1)*0x22,"rumble isolation %d",i);
    }
    // The system menu owns intercepted input, even if stale buttons/axes accompany it.
    for(int i=0;i<4;++i) {g_buttons[i]|=0x80000000u;g_deflected[i]=true;}
    tick();
    for(int i=0;i<4;++i) {
        CHECK(mw2_ps5_pad_id(i)==ids[i],"interception retains connection/identity");
        CHECK(!SDL_GetGamepadButton(pads[i],expected[i]),"intercepted button is neutral");
        CHECK(SDL_GetGamepadAxis(pads[i],SDL_GAMEPAD_AXIS_LEFTX)==0,"intercepted stick is neutral");
        CHECK(SDL_GetGamepadAxis(pads[i],SDL_GAMEPAD_AXIS_LEFT_TRIGGER)==0,"intercepted trigger is neutral");
        g_buttons[i]&=~0x80000000u;g_deflected[i]=false;
    }
    tick();
    for(int i=0;i<4;++i) CHECK(SDL_GetGamepadButton(pads[i],expected[i]),"input resumes after interception");
    // Each physical pad can disappear without shifting any other SDL ID or owner.
    for(int missing=0;missing<4;++missing) {
        g_live[missing]=false;tick();
        CHECK(mw2_ps5_pad_id(missing)==0,"disconnected absent %d",missing);
        CHECK(!mw2_ps5_pad_connected_id(ids[missing]),"connection state");
        for(int i=0;i<4;++i) if(i!=missing) CHECK(mw2_ps5_pad_id(i)==ids[i],"stable neighbor slot %d",i);
        CHECK(!SDL_GetGamepadButton(pads[missing],expected[missing]),"no stuck button after disconnect");
        g_live[missing]=true;tick();
        CHECK(mw2_ps5_pad_id(missing)==ids[missing],"reconnect retains SDL ID");
        CHECK(SDL_GetGamepadButton(pads[missing],expected[missing]),"input resumes");
    }
    g_readFails[1]=true;tick();CHECK(!mw2_ps5_pad_id(1),"read failure disconnects");
    g_readFails[1]=false;tick();CHECK(mw2_ps5_pad_id(1)==ids[1],"read recovery");
    g_listFails=true;g_users[1]=-1;tick();CHECK(mw2_ps5_pad_user(1)==20,"failed enumeration retains owner");
    g_listFails=false;tick();CHECK(mw2_ps5_pad_user(1)==-1,"real signout releases slot");
    CHECK(mw2_ps5_pad_id(2)==ids[2] && mw2_ps5_pad_id(3)==ids[3],"signout no shift");
    g_users[1]=20;tick();CHECK(mw2_ps5_pad_id(1)==ids[1],"sign in recovers free slot");
    CHECK(g_closes[3]==0,"never close borrowed handle");
    for(auto p:pads) SDL_CloseGamepad(p);
    mw2_ps5_pads_shutdown();
    SDL_DestroyWindow(window);
    for(int i=0;i<3;++i) CHECK(!g_open[i],"owned handle released");
    CHECK(g_closes[3]==0,"borrowed handle preserved on shutdown");
    // No controller at boot must still recover when a player connects later.
    for(int i=0;i<4;++i) g_live[i]=false;
    assert(mw2_ps5_pads_init()==0);tick();
    for(int i=0;i<4;++i) CHECK(!mw2_ps5_pad_id(i),"absent at boot");
    g_live[2]=true;tick();CHECK(mw2_ps5_pad_id(2)!=0,"late connection after empty boot");
    CHECK(!mw2_ps5_pad_id(0) && !mw2_ps5_pad_id(1),"no phantom pads");
    mw2_ps5_pads_shutdown();
    SDL_Quit();
    printf("four-pad bridge: %d failures (real SDL, mocked PS5 APIs)\n",g_failures);
    return g_failures?1:0;
}

/* Native title entry: immutable content in /app0, durable state in /data. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>
#include <pthread.h>
#include <stdint.h>
#include <SDL3/SDL.h>
extern int mw2_game_main(int,char**);
static int directory(const char *path) {
    int rc=mkdir(path,0777), error=errno;
    fprintf(stderr,"startup mkdir %s: rc=%d errno=%d\n",path,rc,error);
    fflush(stderr);
    return rc==0 || error==EEXIST;
}
static void *game_thread(void *unused) {
    (void)unused;
    fprintf(stderr,"startup: entering Rust game thread\n"); fflush(stderr);
    char *args[]={"mw2-ps5","/app0/default_mp.xex","/app0/game",NULL};
    return (void*)(intptr_t)mw2_game_main(3,args);
}
int main(int argc,char **argv) {
    (void)argc;(void)argv;
    int rc_dir=mkdir("/data/mw2-ps5",0777), error_dir=errno;
    /* Keep startup failures that happen before Rust installs its game log. */
    freopen("/data/mw2-ps5/startup.log","w",stderr);
    setvbuf(stderr,NULL,_IONBF,0);
    fprintf(stderr,"MW2 PS5 startup build=%s mkdir=%d errno=%d\n",MW2_PS5_BUILD_ID,rc_dir,error_dir);
    if(rc_dir && error_dir!=EEXIST) return 1;
    /* Native title chdir returns EPERM on FW12.20. Every persistent path
       must be absolute, independent of the loader's working directory. */
    if(!directory("/data/mw2-ps5/saves") || !directory("/data/mw2-ps5/cache")) return 1;
    setenv("SDL_VIDEO_DRIVER","offscreen",1);
    setenv("SDL_AUDIO_DRIVER","ps5",1);
    /* SDL3 snapshots environ separately from libc getenv on this runtime.
       Select the compiled native backends through SDL's own hint interface. */
    if(!SDL_SetHint(SDL_HINT_VIDEO_DRIVER,"offscreen") ||
       !SDL_SetHint(SDL_HINT_AUDIO_DRIVER,"ps5")) {
        fprintf(stderr,"startup SDL driver hints: %s\n",SDL_GetError());return 1;
    }
    setenv("MW2_NETWORK","none",1);
    setenv("MESA_SHADER_CACHE_DIR","/data/mw2-ps5/cache",1);
    /* Recompiled guest frames nest deeply. Do not depend on the loader
       main-thread stack size. SDL identifies this game thread at first init. */
    pthread_attr_t attr; pthread_t thread; void *result=0;
    int rc=pthread_attr_init(&attr);
    if(rc) {fprintf(stderr,"main thread attributes: %d\n",rc);return 1;}
    rc=pthread_attr_setstacksize(&attr,16u<<20);
    fprintf(stderr,"startup stack attributes: rc=%d\n",rc);
    if(!rc) rc=pthread_create(&thread,&attr,game_thread,0);
    fprintf(stderr,"startup thread create: rc=%d\n",rc);
    pthread_attr_destroy(&attr);
    if(!rc) rc=pthread_join(thread,&result);
    if(rc) {fprintf(stderr,"main thread startup/join: %d\n",rc);return 1;}
    return (int)(intptr_t)result;
}

/* Called by Rust after .env is read, before a worker thread or renderer starts.
   The Display screen's choices (src/runtime/display.rs: 4K drawn at 4K by default) are
   set before these, so these are only what neither it nor .env decided. */
void mw2_ps5_defaults(void) {
    setenv("MW2_RENDER","960x540",0);
    setenv("MW2_SCALE","2",0);
    /* Every player at rank 70 with everything unlocked (src/runtime/unlocks.rs). */
    setenv("MW2_UNLOCK_ALL","1",0);
    setenv("MW2_FPS_LIMIT","60",0);
    /* Four views on larger maps exceed the desktop 512MiB frame arena. */
    setenv("MW2_ARENA_MB","1536",0);
    /* The PS5 mod (prompts, menus) and the bot players, when the build staged them. */
    setenv("MW2_MODS","ps5-prompts,bot_warfare:mp",0);
    setenv("MW2_REPORT","1",0);
    setenv("MW2_FULLSCREEN","1",0);
    setenv("MW2_LOG_FILE","/data/mw2-ps5/latest.log",0);
    setenv("MW2_PIPELINE_CACHE","/data/mw2-ps5/cache/pipelines.bin",0);
}

/* Native title entry: immutable content in /app0, durable state in /data. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>
#include <pthread.h>
#include <stdint.h>
extern int mw2_game_main(int,char**);
static int directory(const char *path) {return mkdir(path,0777)==0 || errno==EEXIST;}
static void *game_thread(void *unused) {
    (void)unused;
    char *args[]={"mw2-ps5","/app0/default_mp.xex","/app0/game",NULL};
    return (void*)(intptr_t)mw2_game_main(3,args);
}
int main(int argc,char **argv) {
    (void)argc;(void)argv;
    if(!directory("/data/mw2-ps5") || chdir("/data/mw2-ps5")) {
        fprintf(stderr,"cannot create/open /data/mw2-ps5: %d\n",errno);return 1;
    }
    if(!directory("saves") || !directory("cache")) return 1;
    setenv("SDL_VIDEO_DRIVER","offscreen",1);
    setenv("SDL_AUDIO_DRIVER","ps5",1);
    setenv("MW2_NETWORK","none",1);
    setenv("MESA_SHADER_CACHE_DIR","/data/mw2-ps5/cache",1);
    /* Recompiled guest frames nest deeply. Do not depend on the loader
       main-thread stack size. SDL identifies this game thread at first init. */
    pthread_attr_t attr; pthread_t thread; void *result=0;
    int rc=pthread_attr_init(&attr);
    if(rc) {fprintf(stderr,"main thread attributes: %d\n",rc);return 1;}
    rc=pthread_attr_setstacksize(&attr,16u<<20);
    if(!rc) rc=pthread_create(&thread,&attr,game_thread,0);
    pthread_attr_destroy(&attr);
    if(!rc) rc=pthread_join(thread,&result);
    if(rc) {fprintf(stderr,"main thread startup/join: %d\n",rc);return 1;}
    return (int)(intptr_t)result;
}

/* Called by Rust after .env is read, before a worker thread or renderer starts. */
void mw2_ps5_defaults(void) {
    setenv("MW2_RENDER","960x540",0);
    setenv("MW2_SCALE","2",0);
    setenv("MW2_FPS_LIMIT","60",0);
    setenv("MW2_REPORT","1",0);
    setenv("MW2_FULLSCREEN","1",0);
    setenv("MW2_LOG_FILE","/data/mw2-ps5/latest.log",0);
}

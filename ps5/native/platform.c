/* Native PS5 boundary, GPL-3.0-only. SDK owns all operating-system layouts. */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <pthread.h>
#include <pthread_np.h>
#include <signal.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <ps5platform/kernel.h>
#include <ps5platform/context.h>

void *mw2_ps5_stderr(void) { return stderr; }
uint32_t mw2_ps5_thread_id(void) { return (uint32_t)pthread_getthreadid_np(); }
extern int scePthreadRename(pthread_t,const char *);
int pthread_setname_np(pthread_t thread,const char *name) { return scePthreadRename(thread,name); }
/* Symbolization cannot enumerate native title DSOs. Panic still aborts. */
int dl_iterate_phdr(void *callback,void *data) { (void)callback; (void)data; return 0; }
void mw2_ps5_memory(uint64_t *usable,uint64_t *free_bytes) {
    int64_t size=sceKernelGetDirectMemorySize(), start=0; size_t available=0;
    *usable=size>0?(uint64_t)size:0;
    *free_bytes=0;
    if(size>0 && !sceKernelAvailableDirectMemorySize(0,size,0x10000,&start,&available)) *free_bytes=available;
}
extern int mw2_game_main(int,char**);
#ifndef MW2_PS5_BUILD_ID
#error Native fault logs require the build input identity
#endif
static int (*recover_fault)(const void*);
static int fault_fd=-1;
static char *hex(char *at,uint64_t value) {
    static const char digits[]="0123456789abcdef";
    *at++='0'; *at++='x';
    for(int shift=60;shift>=0;shift-=4) *at++=digits[(value>>shift)&15];
    return at;
}
static char *label(char *at,const char *text) {
    while(*text) *at++=*text++;
    return at;
}
static void fault_handler(int sig,siginfo_t *info,void *ctx) {
    if(sig==SIGSEGV && info && info->si_code==SEGV_ACCERR && recover_fault && recover_fault(info->si_addr)) return;
    /* Bounded output, no allocation or stdio locks in the fault handler. */
    char msg[384], *at=msg;
    at=hex(label(at,"MW2 PS5 fatal signal="),(unsigned)sig);
    at=hex(label(at," code="),info?(uint64_t)info->si_code:0);
    at=hex(label(at," address="),info?(uintptr_t)info->si_addr:0);
    if(ctx) {
        const ucontext_t *context=ctx;
        at=hex(label(at," rip="),context->uc_mcontext.mc_rip);
        at=hex(label(at," rsp="),context->uc_mcontext.mc_rsp);
    }
    at=hex(label(at," anchor="),(uintptr_t)&mw2_game_main);
    at=label(label(at," build="),MW2_PS5_BUILD_ID);
    *at++='\n';
    write(2,msg,(size_t)(at-msg));
    if(fault_fd>=0) write(fault_fd,msg,(size_t)(at-msg));
    _exit(128+sig);
}
int mw2_ps5_install_faults(int (*handler)(const void*)) {
    recover_fault=handler;
    /* Open outside the signal handler. Append preserves the preceding crash. */
    if(fault_fd<0) fault_fd=open("/data/mw2-ps5/faults.log",O_WRONLY|O_CREAT|O_APPEND,0600);
    struct sigaction action; memset(&action,0,sizeof(action));
    action.sa_sigaction=fault_handler; action.sa_flags=SA_SIGINFO;
    sigemptyset(&action.sa_mask);
    const int signals[]={SIGSEGV,SIGBUS,SIGILL,SIGFPE};
    for(unsigned i=0;i<sizeof(signals)/sizeof(signals[0]);++i) if(sigaction(signals[i],&action,0)) return -1;
    return 0;
}

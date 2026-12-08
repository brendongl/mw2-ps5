#define _GNU_SOURCE
#include <sys/mman.h>
#include <unistd.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
static int (*recover)(const void*);
static void fault(int sig,siginfo_t *info,void *ctx) {
    (void)ctx;if(sig==SIGSEGV && recover(info->si_addr)) return;
    static const char message[]="unhandled host write-watch fault\n";
    write(2,message,sizeof(message)-1);_exit(128+sig);
}
void *test_arena(void) {
    const size_t size=0x100000000ULL;
    void *raw=mmap(0,size+0x4000,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_NORESERVE,-1,0);assert(raw!=MAP_FAILED);
    uintptr_t base=((uintptr_t)raw+0x3fff)&~(uintptr_t)0x3fff;
    if(base>(uintptr_t)raw) assert(!munmap(raw,base-(uintptr_t)raw));
    assert(!munmap((void*)(base+size),(uintptr_t)raw+size+0x4000-base-size));
    int fd=memfd_create("mw2-watch-test",0);assert(fd>=0);assert(!ftruncate(fd,0x20000000));
    for(unsigned i=0;i<2;++i) {
        void *p=(void*)(base+0xA0000000ULL+i*0x20000000ULL);
        assert(mmap(p,0x20000000,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_FIXED,fd,0)==p);
    }
    close(fd);return (void*)base;
}
void *test_shadow(void) {void *p=mmap(0,0x20000000,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_NORESERVE,-1,0);assert(p!=MAP_FAILED);return p;}
void test_signals(int (*callback)(const void*)) {
    recover=callback;struct sigaction action={0};action.sa_sigaction=fault;action.sa_flags=SA_SIGINFO;
    sigemptyset(&action.sa_mask);assert(!sigaction(SIGSEGV,&action,0));
}
int test_protect(void *p,size_t size,int writable) {
    assert(((uintptr_t)p&0x3fff)==0 && !(size&0x3fff));
    return mprotect(p,size,PROT_READ|(writable?PROT_WRITE:0));
}

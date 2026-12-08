/* Linux stand-in for SDK allocation calls. Actual native/memory.c chooses every
 * guest allocation. PROT_NONE holes catch accidental Linux overcommit dependence.
 * This validates the allocation plan, NOT PS5 APIs or hardware coherence. */
#define _GNU_SOURCE
#include <sys/mman.h>
#include <unistd.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <ps5platform/shm.h>
long mw2_test_sysconf(int name) {return name==_SC_PAGESIZE?0x4000:-1;}
int ps5_vrange_reserve(size_t n,void *hint,size_t alignment,void **out) {
    void *p=mmap(hint,n+alignment,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_NORESERVE,-1,0);
    if(p==MAP_FAILED) return errno;
    uintptr_t base=((uintptr_t)p+alignment-1)&~(alignment-1);
    if(base>(uintptr_t)p) munmap(p,base-(uintptr_t)p);
    if(base+n<(uintptr_t)p+n+alignment) munmap((void*)(base+n),(uintptr_t)p+alignment-base);
    *out=(void*)base;fprintf(stderr,"PS5 memory simulation: reserved 4 GiB with inaccessible holes, 16 KiB watch\n");return 0;
}
int ps5_vrange_release(void *p,size_t n) {return munmap(p,n);}
int ps5_vrange_commit(void *p,size_t n,int prot) {
    if(!n) return 0;
    uintptr_t start=(uintptr_t)p&~(uintptr_t)0x3fff;
    uintptr_t end=((uintptr_t)p+n+0x3fff)&~(uintptr_t)0x3fff;
    return mprotect((void*)start,end-start,prot)?errno:0;
}
int ps5_shm_create(size_t n,struct ps5_shm *shm) {
    int fd=memfd_create("mw2-physical",0);if(fd<0) return errno;
    if(ftruncate(fd,n)) {int error=errno;close(fd);return error;}
    shm->direct_start=fd;shm->bytes=n;return 0;
}
void ps5_shm_destroy(struct ps5_shm *shm) {close((int)shm->direct_start);}
int ps5_shm_map(const struct ps5_shm *shm,size_t offset,size_t n,void *p,int prot,unsigned flags,void **out) {
    *out=mmap(p,n,prot,MAP_SHARED|((flags&PS5_SHM_FIXED)?MAP_FIXED:0),(int)shm->direct_start,offset);
    return *out==MAP_FAILED?errno:0;
}
int ps5_shm_unmap(void *p,size_t n,unsigned flags) {
    if(flags&PS5_SHM_KEEP_RESERVED)
        return mmap(p,n,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED|MAP_NORESERVE,-1,0)==MAP_FAILED?errno:0;
    return munmap(p,n)?errno:0;
}

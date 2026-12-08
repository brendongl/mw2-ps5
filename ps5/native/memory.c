/* Direct-memory arena and physical aliases. GPL-3.0-only.
 * Uses PS5 Platform shm/vrange API; no allocation inside fault handlers. */
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <unistd.h>
#include <ps5platform/shm.h>

void *mw2_ps5_reserve(void) {
    if(sysconf(_SC_PAGESIZE)!=0x4000) { fprintf(stderr,"unsupported PS5 host page size\n"); return 0; }
    void *base=0;
    int rc=ps5_vrange_reserve(0x100000000ULL,(void*)0x1000000000ULL,0x10000,&base);
    if(rc) {fprintf(stderr,"reserve guest window: %#x\n",rc);return 0;}
    /* Upstream permits null-relative reads, unresolved data-import words
       (kernel/mod.rs accepts tags below 0x01000000) and pseudo-object handles
       starting at 0x10004. Back this low compatibility region up front. A strict
       host run caught startup reading XexExecutableModuleHandle at 0x10193;
       committing only the null 64 KiB was insufficient. */
    rc=ps5_vrange_commit(base,0x01000000,PS5_SHM_READ|PS5_SHM_WRITE);
    if(rc) {ps5_vrange_release(base,0x100000000ULL);return 0;}
    /* Xenos and XMA MMIO are plain guest RAM in this runtime. Linux's
       overcommit hides these allocations; PS5 must back them explicitly. */
    const uintptr_t mmio[]={0x7fc80000,0x7fea0000};
    for(unsigned i=0;i<2;++i) {
        rc=ps5_vrange_commit((char*)base+mmio[i],0x10000,PS5_SHM_READ|PS5_SHM_WRITE);
        if(rc) {ps5_vrange_release(base,0x100000000ULL);return 0;}
    }
    return base;
}
int mw2_ps5_map_physical(void *base) {
    struct ps5_shm physical={0};
    const size_t bytes=0x20000000;
    int rc=ps5_shm_create(bytes,&physical);
    if(rc) return rc;
    const uintptr_t windows[]={0xA0000000,0xC0000000};
    unsigned mapped=0;
    for(;mapped<2;++mapped) {
        void *view=0, *address=(char*)base+windows[mapped];
        rc=ps5_shm_map(&physical,0,bytes,address,PS5_SHM_READ|PS5_SHM_WRITE,PS5_SHM_FIXED,&view);
        if(rc || view!=address) {
            if(!rc) {
                if(view) ps5_shm_unmap(view,bytes,PS5_SHM_KEEP_RESERVED);
                rc=PS5_SHM_NO_PLACE;
            }
            break;
        }
    }
    if(mapped!=2) {
        while(mapped) ps5_shm_unmap((char*)base+windows[--mapped],bytes,PS5_SHM_KEEP_RESERVED);
        ps5_shm_destroy(&physical); return rc;
    }
    /* Lifetime is the process. Both aliases share a single 512 MiB allocation. */
    return 0;
}
int mw2_ps5_commit(void *address,size_t bytes) {
    return ps5_vrange_commit(address,bytes,PS5_SHM_READ|PS5_SHM_WRITE);
}

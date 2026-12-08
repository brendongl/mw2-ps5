/* Keep GPU permissions when write-watch changes CPU access. GPL-3.0-only. */
#include <stdint.h>
#include <stddef.h>
#include <errno.h>
#include <ps5platform/kernel.h>

int mw2_ps5_protect(void *address,size_t bytes,int writable) {
    if(!bytes) return 0;
    uintptr_t at=(uintptr_t)address, stop=at+bytes;
    if(stop<at || (at&0x3fff) || (bytes&0x3fff)) return EINVAL;
    while(at<stop) {
        void *begin=0,*end=0; uint32_t old=0;
        int rc=sceKernelQueryMemoryProtection((void*)at,&begin,&end,&old);
        if(rc) return rc;
        uintptr_t next=(uintptr_t)end;
        if((uintptr_t)begin>at || next<=at) return EINVAL;
        if(next>stop) next=stop;
        rc=sceKernelMprotect((void*)at,next-at,(writable?3:1)|(old&0x30));
        if(rc) return rc;
        at=next;
    }
    return 0;
}

/* Actual native arena/protection code with failure-injected SDK calls. */
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <unistd.h>
#include <errno.h>
#include <ps5platform/shm.h>
void *mw2_ps5_reserve(void);
int mw2_ps5_map_physical(void*);
int mw2_ps5_protect(void*,size_t,int);
static const uintptr_t arena=0x1000000000ULL;
static long pages=0x4000;
static int reserve_fail,commit_fail,map_fail,create_fail;
static int commits,releases,maps,unmaps,destroys;
static uintptr_t committed[3],unmapped[2];
static int wrong_view;
long test_sysconf(int name) {assert(name==_SC_PAGESIZE);return pages;}
int ps5_vrange_reserve(size_t n,void *hint,size_t alignment,void **out) {
    assert(n==0x100000000ULL && (uintptr_t)hint==arena && alignment==0x10000);
    *out=(void*)arena;return reserve_fail;
}
int ps5_vrange_release(void *base,size_t n) {assert((uintptr_t)base==arena && n==0x100000000ULL);++releases;return 0;}
int ps5_vrange_commit(void *p,size_t n,int prot) {
    assert(commits<3 && n==(commits?0x10000:0x01000000) && prot==3);committed[commits++]=(uintptr_t)p;
    return commit_fail==commits?-91:0;
}
int ps5_shm_create(size_t n,struct ps5_shm *shm) {assert(n==0x20000000);shm->bytes=n;return create_fail;}
void ps5_shm_destroy(struct ps5_shm *shm) {assert(shm->bytes==0x20000000);++destroys;}
int ps5_shm_map(const struct ps5_shm *shm,size_t offset,size_t n,void *p,int prot,unsigned flags,void **out) {
    assert(!offset && n==shm->bytes && n==0x20000000 && prot==3 && flags==PS5_SHM_FIXED);
    assert((uintptr_t)p==arena+0xA0000000ULL+(unsigned)maps*0x20000000ULL);
    ++maps;*out=wrong_view?(void*)0x12340000:p;return map_fail==maps?-92:0;
}
int ps5_shm_unmap(void *p,size_t n,unsigned flags) {
    assert(n==0x20000000 && flags==PS5_SHM_KEEP_RESERVED);assert(unmaps<2);unmapped[unmaps++]=(uintptr_t)p;return 0;
}
static int queries,protects,query_fail,protect_fail;
static int protections[4];static size_t lengths[4];
static uintptr_t addresses[4];
int sceKernelQueryMemoryProtection(void *p,void **begin,void **end,uint32_t *prot) {
    ++queries;if(query_fail) return -93;
    uintptr_t address=(uintptr_t)p;
    *begin=(void*)(address&~(uintptr_t)0xffff);*end=(void*)((address&~(uintptr_t)0xffff)+0x10000);
    *prot=address<0x20000?0x33:3;return 0;
}
int sceKernelMprotect(const void *p,size_t n,int prot) {
    addresses[protects]=(uintptr_t)p;lengths[protects]=n;protections[protects++]=prot;
    return protect_fail?-94:0;
}
static void reset(void) {
    reserve_fail=commit_fail=map_fail=create_fail=wrong_view=0;
    commits=releases=maps=unmaps=destroys=0;
    queries=protects=query_fail=protect_fail=0;pages=0x4000;
}
int main(void) {
    reset();assert(mw2_ps5_reserve()==(void*)arena);
    assert(commits==3 && committed[0]==arena && committed[1]==arena+0x7fc80000 && committed[2]==arena+0x7fea0000);
    assert(!releases);
    for(int fail=1;fail<=3;++fail) {reset();commit_fail=fail;assert(!mw2_ps5_reserve());assert(commits==fail && releases==1);}
    reset();pages=4096;assert(!mw2_ps5_reserve() && commits==0 && releases==0);
    reset();reserve_fail=-1;assert(!mw2_ps5_reserve() && commits==0 && releases==0);
    reset();assert(!mw2_ps5_map_physical((void*)arena));assert(maps==2 && !unmaps && !destroys);
    reset();create_fail=-90;assert(mw2_ps5_map_physical((void*)arena)==-90 && !maps && !destroys);
    for(int fail=1;fail<=2;++fail) {
        reset();map_fail=fail;assert(mw2_ps5_map_physical((void*)arena)==-92);
        assert(maps==fail && unmaps==fail-1 && destroys==1);
        if(unmaps) assert(unmapped[0]==arena+0xa0000000);
    }
    reset();wrong_view=1;assert(mw2_ps5_map_physical((void*)arena)==PS5_SHM_NO_PLACE);
    assert(unmaps==1 && unmapped[0]==0x12340000 && destroys==1);
    reset();assert(!mw2_ps5_protect((void*)0x14000,0x10000,0));
    assert(protects==2 && lengths[0]==0xc000 && lengths[1]==0x4000 && protections[0]==0x31 && protections[1]==1);
    assert(addresses[0]==0x14000 && addresses[1]==0x20000);
    reset();assert(!mw2_ps5_protect((void*)0x10000,0x4000,1) && protections[0]==0x33);
    reset();assert(!mw2_ps5_protect(0,0,0) && !queries);
    assert(mw2_ps5_protect((void*)1,0x4000,0)==EINVAL && !queries);
    assert(mw2_ps5_protect((void*)0x4000,1,0)==EINVAL && !queries);
    assert(mw2_ps5_protect((void*)(UINTPTR_MAX-0x3fff),0x4000,0)==EINVAL && !queries);
    query_fail=1;assert(mw2_ps5_protect((void*)0x4000,0x4000,0)==-93 && !protects);
    reset();protect_fail=1;assert(mw2_ps5_protect((void*)0x4000,0x8000,0)==-94 && protects==1);
    puts("native memory: PASS (reservation, MMIO, alias rollback, protection boundaries/GPU bits/errors)");
}

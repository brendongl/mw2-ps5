#include <stdio.h>
#include <sys/stat.h>
#include <dirent.h>
extern int mw2_rust_probe(void);
extern size_t mw2_stat_size(void), mw2_dirent_size(void);
void mw2_ps5_log(const char *s) { fprintf(stderr,"%s\n",s); fflush(stderr); }
int main(void) {
    mkdir("/data/mw2-ps5",0777);
    freopen("/data/mw2-ps5/probe.log","w",stderr);
    if (mw2_stat_size()!=sizeof(struct stat) || mw2_dirent_size()!=sizeof(struct dirent)) {
        mw2_ps5_log("FAIL: Rust/C ABI layout mismatch"); return 1;
    }
    return mw2_rust_probe();
}

/* Native BigApps expose no dl_iterate_phdr. Rust backtrace symbolization
 * sees no DSOs; gameplay and unwind ABI are unaffected (panic=abort). */
int dl_iterate_phdr(void *callback, void *data) { (void)callback; (void)data; return 0; }

/* Thread names are optional; libkernel's native entry point owns the ABI. */
#include <pthread.h>
extern int scePthreadRename(pthread_t, const char *);
int pthread_setname_np(pthread_t t, const char *name) { return scePthreadRename(t,name); }

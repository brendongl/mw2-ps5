/* Bounded native thread samples for opt-in diagnostic builds.
 * A sample is a PC plus stack words, NOT a fully unwound backtrace. */
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <pthread.h>
#include <pthread_np.h>
#include <signal.h>
#include <unistd.h>
#include <fcntl.h>
#include <ps5platform/context.h>
#define COUNT 128
struct sample_thread { _Atomic uintptr_t thread; uintptr_t low,high; char name[64]; _Atomic unsigned seen; };
static struct sample_thread threads[COUNT];
static _Atomic unsigned next;
static int sample_fd=-1;
extern int mw2_game_main(int,char**);
static char *put(char *p,const char *s) {while(*s)*p++=*s++;return p;}
static char *hex(char *p,uint64_t v) {static const char h[]="0123456789abcdef";p=put(p,"0x");for(int i=60;i>=0;i-=4)*p++=h[(v>>i)&15];return p;}
static void sample(int signal,siginfo_t *info,void *context) {
    (void)signal;(void)info;
    uintptr_t me=(uintptr_t)pthread_self();
    for(unsigned i=0;i<COUNT;i++) {
        struct sample_thread *t=&threads[i];
        if(atomic_load_explicit(&t->thread,memory_order_acquire)!=me)continue;
        const ucontext_t *c=context;uintptr_t sp=c->uc_mcontext.mc_rsp;
        char line[2304],*p=line;
        p=put(p,"PS5 SAMPLE ");p=put(p,t->name);
        p=hex(put(p," rip="),c->uc_mcontext.mc_rip);
        p=hex(put(p," rsp="),sp);p=hex(put(p," rbp="),c->uc_mcontext.mc_rbp);
        p=hex(put(p," anchor="),(uintptr_t)&mw2_game_main);
        p=put(put(p," build="),MW2_PS5_BUILD_ID);
        p=put(p," stack=");
        /* The interrupted thread owns this stack; never follow pointers from it. */
        if(sp>=t->low && sp<=t->high && t->high-sp>=64*sizeof(uintptr_t))
            for(unsigned word=0;word<64;word++) {p=hex(p,((const uintptr_t*)sp)[word]);*p++=' ';}
        else p=put(p,"unavailable");
        *p++='\n';if(sample_fd>=0)write(sample_fd,line,(size_t)(p-line));
        atomic_fetch_add_explicit(&t->seen,1,memory_order_release);return;
    }
}
int mw2_ps5_install_sampling(void) {
    sample_fd=open("/data/mw2-ps5/samples.log",O_WRONLY|O_CREAT|O_TRUNC,0600);
    if(sample_fd<0)return -1;
    struct sigaction action;memset(&action,0,sizeof(action));action.sa_sigaction=sample;action.sa_flags=SA_SIGINFO|SA_RESTART;
    sigemptyset(&action.sa_mask);return sigaction(SIGUSR2,&action,NULL);
}
void mw2_ps5_register_sample(const char *name) {
    unsigned slot=atomic_fetch_add(&next,1);if(slot>=COUNT)return;
    struct sample_thread *t=&threads[slot];pthread_t me=pthread_self();
    pthread_attr_t attr;void *base=NULL;size_t size=0;
    if(!pthread_attr_init(&attr)) {
        if(!pthread_attr_get_np(me,&attr) && !pthread_attr_getstack(&attr,&base,&size)) {t->low=(uintptr_t)base;t->high=t->low+size;}
        pthread_attr_destroy(&attr);
    }
    snprintf(t->name,sizeof(t->name),"%s",name);
    atomic_store_explicit(&t->thread,(uintptr_t)me,memory_order_release);
}
void mw2_ps5_unregister_sample(void) {
    uintptr_t me=(uintptr_t)pthread_self();for(unsigned i=0;i<COUNT;i++)
        if(atomic_load(&threads[i].thread)==me)atomic_store(&threads[i].thread,0);
}
void mw2_ps5_sample_threads(void) {
    uintptr_t me=(uintptr_t)pthread_self();
    for(unsigned i=0;i<COUNT;i++) {
        struct sample_thread *t=&threads[i];uintptr_t thread=atomic_load(&t->thread);
        if(!thread || thread==me)continue;
        unsigned seen=atomic_load(&t->seen);int rc=pthread_kill((pthread_t)thread,SIGUSR2);
        if(rc) {fprintf(stderr,"PS5 SAMPLE %s signal failed rc=%d\n",t->name,rc);continue;}
        for(unsigned wait=0;wait<200 && atomic_load(&t->seen)==seen;wait++)usleep(1000);
        if(atomic_load(&t->seen)==seen)fprintf(stderr,"PS5 SAMPLE %s did not respond\n",t->name);
    }
}

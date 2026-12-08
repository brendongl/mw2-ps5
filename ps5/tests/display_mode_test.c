#include <assert.h>
#include <stdio.h>
#include "../sdl/mw2_ps5_mode.h"
#define SCORE(w,h,hz) mw2_ps5_mode_score(w,h,hz,1920,1080)
int main(void) {
    assert(SCORE(1920,1080,60000)>SCORE(3840,2160,60000));
    assert(SCORE(1920,1080,60000)>SCORE(1920,1080,120000));
    assert(SCORE(3840,2160,60000)>SCORE(1920,1080,30000));
    assert(SCORE(1920,1080,59940)>SCORE(1920,1080,30000));
    assert(SCORE(1920,1080,120000)>SCORE(3840,2160,30000));
    puts("display mode: PASS (1080p60, fractional60, high-refresh and30Hz fallback ordering)");
}

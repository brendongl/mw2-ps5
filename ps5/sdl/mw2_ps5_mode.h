/* Select a useful real display rate before preferring an exact extent. */
#ifndef MW2_PS5_MODE_H
#define MW2_PS5_MODE_H
#include <stdint.h>
static inline uint64_t mw2_ps5_mode_score(uint32_t width,uint32_t height,uint32_t millihertz,
                                         uint32_t wanted_width,uint32_t wanted_height) {
    const int sixty=millihertz>=59000 && millihertz<=61000;
    const int fast_enough=millihertz>=59000;
    const int exact=width==wanted_width && height==wanted_height;
    return ((uint64_t)sixty<<60) | ((uint64_t)fast_enough<<59) | ((uint64_t)exact<<58)
        | ((uint64_t)width*height);
}
#endif

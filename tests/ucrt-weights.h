#ifndef UCRT_WEIGHTS_H
#define UCRT_WEIGHTS_H

#include <windows.h>
#include <stdio.h>
#include <stdint.h>
#include <math.h>
#include <string.h>
#include <xmmintrin.h>

typedef void (__cdecl *trig)(void);

static inline double invoke(trig fn, double x)
{
    double y;
    __asm__ volatile ("movsd %1,%%xmm0\n\tcall *%2\n\tmovsd %%xmm0,%0"
                      : "=m"(y) : "m"(x), "r"(fn)
                      : "eax","ecx","edx","xmm0","xmm1","xmm2","xmm3",
                        "xmm4","xmm5","xmm6","xmm7","memory","cc");
    return y;
}

static trig angle, sine;

static float weights(double x, float t)
{
    float a = invoke(angle, x);
    float d = invoke(sine, a);
    float q = invoke(sine, t * a) / d;
    float p = invoke(sine, (1.0 - t) * a) / d;
    return p + 0.25f * q;
}

#endif

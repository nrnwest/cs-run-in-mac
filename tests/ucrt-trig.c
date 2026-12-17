#include <windows.h>
#include <stdio.h>
#include <stdint.h>
#include <math.h>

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

int main(void)
{
    HMODULE crt = LoadLibraryA("ucrtbase.dll");
    trig s = (trig)GetProcAddress(crt, "_libm_sse2_sin_precise");
    trig c = (trig)GetProcAddress(crt, "_libm_sse2_cos_precise");
    trig root = (trig)GetProcAddress(crt, "_libm_sse2_sqrt_precise");
    LARGE_INTEGER start, end, freq;
    double sum = 0;
    double special[] = {0., -0., INFINITY, -INFINITY, NAN, 0x1p-1022, 0x1p-27, 0x1p-26,
                        0.7853981633974483, -0.7853981633974483, 1.5707963267948966,
                        3.141592653589793, 4., -12., 1e100};
    FILE *f = fopen("trig.bin", "wb");
    if (!s || !c || !root || !f || !QueryPerformanceFrequency(&freq)) return 2;
    for (int i = -65536; i <= 65536 + (int)(sizeof(special)/sizeof(*special)); ++i)
    {
        double x = i > 65536 ? special[i-65537] : i * (3.141592653589793/65536);
        double row[] = {x, invoke(s,x), invoke(c,x), invoke(root,x)};
        if (fwrite(row, sizeof(row), 1, f) != 1) return 3;
    }
    if (fclose(f)) return 4;
    for (int mode = 0; mode < 3; ++mode)
    {
        sum = 0;
        for (int j = 0; j < 11; ++j)
        {
            QueryPerformanceCounter(&start);
            for (int i = 1; i <= 32768; ++i)
            {
                double x = i * ((mode ? 3.141592653589793 : 0.7853981633974483)/32768);
                sum += mode == 2 ? invoke(root,i) : invoke(s,x) + invoke(c,x);
            }
            QueryPerformanceCounter(&end);
            printf("%.6f\n", 1000.*(end.QuadPart-start.QuadPart)/freq.QuadPart);
        }
        if (mode == 0 && !(sum > 400000 && sum < 500000)) return 5;
        if (mode == 1 && !(sum > 229000 && sum < 230000)) return 6;
        if (mode == 2 && !(sum > 43000000 && sum < 44000000)) return 7;
    }
    return 0;
}

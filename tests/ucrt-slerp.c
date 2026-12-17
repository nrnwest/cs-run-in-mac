#include "ucrt-weights.h"

static int sample(FILE *file, double x)
{
    double row[] = {x, invoke(angle, x), x > 0 && x < 1 ? weights(x, 0.375f) : 0};
    return fwrite(row, sizeof(row), 1, file) == 1;
}

static int scan(trig fn)
{
    float results[4096];
    FILE *f = fopen("angles.bin", "wb");
    if (!f) return 7;
    for (uint32_t bits = 0x32800000; bits < 0x3f800000; bits += 4096)
    {
        for (unsigned j = 0; j < 4096; ++j)
        {
            uint32_t word = bits + j;
            float x;
            memcpy(&x, &word, sizeof(x));
            results[j] = invoke(fn, x);
        }
        if (fwrite(results, sizeof(results), 1, f) != 1) return 8;
    }
    return fclose(f) ? 9 : 0;
}

static int mixed(trig cosine, LARGE_INTEGER freq)
{
    LARGE_INTEGER start, end;
    FILE *f = fopen("mixed.bin", "wb");
    if (!f || !cosine) return 10;
    double values[] = {0., -0., 0x1p-27, -0x1p-27, 0x1p-26, -0x1p-26};
    for (unsigned i = 0; i < sizeof(values)/sizeof(*values); i++)
    {
        double row[] = {invoke(sine, values[i]), invoke(cosine, values[i])};
        if (fwrite(row, sizeof(row), 1, f) != 1) return 11;
    }
    for (int mode = 0; mode < 3; mode++)
    {
        for (int j = 0; j < 11; j++)
        {
            double total = 0;
            QueryPerformanceCounter(&start);
            for (int step = 0; step < 512; step++)
            {
                for (int i = 0; i < 232; i++)
                {
                    double x = ((i * 43 + step) % 1024 + 1) / 1024.;
                    if (!mode || (mode == 2 && (i * 37 + step) % 232 < 55))
                        x = i & 1 ? -0. : 0.;
                    total += invoke(sine, x) + invoke(cosine, x);
                }
                if (mode == 2)
                    for (int i = 0; i < 19; i++)
                        total += weights(1.0 - (i+1) * 0x1p-12, (step & 255) / 256.f);
            }
            QueryPerformanceCounter(&end);
            if (!(total >= 118784 && total < 190000)) return 12;
            if (fwrite(&total, sizeof(total), 1, f) != 1) return 13;
            printf("%.6f\n", 1000.*(end.QuadPart-start.QuadPart)/freq.QuadPart);
        }
    }
    return fclose(f) ? 14 : 0;
}

int main(int argc, char **argv)
{
    LARGE_INTEGER start, end, freq;
    HMODULE crt = LoadLibraryA("ucrtbase.dll");
    if (!crt || !QueryPerformanceFrequency(&freq)) return 2;
    angle = (trig)GetProcAddress(crt, "_libm_sse2_acos_precise");
    sine = (trig)GetProcAddress(crt, "_libm_sse2_sin_precise");
    if (angle && sine && argc == 2 && !strcmp(argv[1], "--mixed"))
        return mixed((trig)GetProcAddress(crt, "_libm_sse2_cos_precise"), freq);
    if (angle && argc == 2 && !strcmp(argv[1], "--scan")) return scan(angle);
    FILE *f = fopen("sample.bin", "wb");
    if (!angle || !sine || !f) return 3;
    const double edges[] = {-INFINITY, -1.1, -1., -0., 0., 0x1p-1022, 0x1p-27, 0x1p-26,
        0x1.fffffffffffffp-2, 0.5, 0x1.0000000000001p-1, 0x1.fffffffffffffp-1,
        1., 1.01, INFINITY, NAN};
    for (int i = -65536; i <= 65536; i++)
        if (!sample(f, i / 65536.0)) return 4;
    for (int i = 1; i <= 65536; i++)
        if (!sample(f, 1.0 - i * 0x1p-24)) return 4;
    for (unsigned i = 0; i < sizeof(edges)/sizeof(*edges); i++)
        if (!sample(f, edges[i])) return 4;
    unsigned saved = _mm_getcsr();
    for (unsigned i = 1; i <= 3; i++)
    {
        _mm_setcsr((saved & ~0x6000) | (i << 13));
        if (!sample(f, 0.8125)) return 4;
    }
    _mm_setcsr(saved);
    if (fclose(f)) return 5;
    for (int mode = 0; mode < 3; mode++)
    {
        for (int j = 0; j < 11; j++)
        {
            double total = 0;
            QueryPerformanceCounter(&start);
            for (int i = 1; i <= 32768; i++)
            {
                double x = mode == 2 ? 1.0 - (i + 32) * 0x1p-24 : i / 32769.0;
                total += mode ? weights(x, (i & 255) / 256.f) : invoke(angle, x);
            }
            QueryPerformanceCounter(&end);
            if (!(total > 8000 && total < 40000)) return 6;
            printf("%.6f\n", 1000.*(end.QuadPart-start.QuadPart)/freq.QuadPart);
        }
    }
    return 0;
}

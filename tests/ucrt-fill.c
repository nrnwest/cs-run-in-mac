#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

typedef void *(__cdecl *fill_fn)(void *, int, size_t);
static volatile unsigned char data[65536];

static int check_bounds(fill_fn fill)
{
    const int edges[] = {1,31,32,63,64,65,127,128,129,255,256,257,511,512,513,
                         1023,1024,1025,4095,4096,4097,13224,16383,16384};
    unsigned char *ptr = VirtualAlloc(NULL, 32768, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    DWORD old;
    if (!ptr || !VirtualProtect(ptr, 4096, PAGE_NOACCESS, &old) ||
        !VirtualProtect(ptr+28672, 4096, PAGE_NOACCESS, &old)) return 3;
    for (unsigned i = 0; i < sizeof(edges)/sizeof(*edges); i++)
    for (int delta = -3; delta <= 3; delta++)
    for (int offset = 0; offset <= 32; offset++)
    {
        int n = edges[i] + delta;
        if (n < 0) continue;
        int value = offset % 3 == 0 ? 0 : offset % 3 == 1 ? -2 : 0x112;
        unsigned char *d = offset == 32 ? ptr+28672-n : ptr+4096+offset;
        if (d > ptr+4096) d[-1] = 0xac;
        if (d+n < ptr+28672) d[n] = 0xac;
        for (int j = 0; j < n; j++) ((volatile unsigned char *)d)[j] = 0x57;
        if (fill(d, value, n) != d) return 4;
        if ((d > ptr+4096 && d[-1] != 0xac) || (d+n < ptr+28672 && d[n] != 0xac)) return 5;
        for (int j = 0; j < n; j++) if (d[j] != (unsigned char)value) return 6;
    }
    VirtualFree(ptr, 0, MEM_RELEASE);
    return 0;
}

int main(void)
{
    static const int sizes[][8] = {
        {16,24,48,52,56,64,120,128},
        {256,264,512,520,536,676,1010,1024},
        {4096,4097,13224,8192,4096,4096,4096,4096}
    };
    HMODULE crt = LoadLibraryA("ucrtbase.dll");
    LARGE_INTEGER start, end, freq;
    fill_fn fill = (fill_fn)GetProcAddress(crt, "memset");
    if (!fill || !QueryPerformanceFrequency(&freq)) return 2;
    int result = check_bounds(fill);
    if (result) return result;
    for (int group = 0; group < 3; group++)
    for (int j = 0; j < 13; j++)
    {
        QueryPerformanceCounter(&start);
        for (unsigned i = 0; i < 131072; i++)
            fill((void *)(data+((i*73)&32767)), i, sizes[group][i%8]);
        QueryPerformanceCounter(&end);
        printf("%.6f\n", 1000.*(end.QuadPart-start.QuadPart)/freq.QuadPart);
    }
    return 0;
}

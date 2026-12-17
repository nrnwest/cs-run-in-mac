#include "ucrt-weights.h"

static LARGE_INTEGER origin, hz;
static volatile LONG done;
static HKEY machine;
static unsigned seconds;

static double elapsed(LARGE_INTEGER t)
{
    return (t.QuadPart-origin.QuadPart)/(double)hz.QuadPart;
}

static DWORD WINAPI monitor(void *arg)
{
    int kind = (int)(uintptr_t)arg;
    LARGE_INTEGER before, after;
    DWORD count = 0, values;
    while (!InterlockedCompareExchange(&done, 0, 0))
    {
        QueryPerformanceCounter(&before);
        if (kind == 1)
        {
            if (RegQueryInfoKeyA(machine, NULL, NULL, NULL, NULL, NULL, NULL,
                                 &values, NULL, NULL, NULL, NULL)) return 1;
        }
        else if (kind == 2) GetForegroundWindow();
        else QueryPerformanceCounter(&after);
        QueryPerformanceCounter(&after);
        double ms = 1000.*(after.QuadPart-before.QuadPart)/hz.QuadPart;
        if (ms > 1.) printf("slow %d %.6f %.6f\n", kind, elapsed(after), ms);
        count++;
        Sleep(2);
    }
    printf("count %d %lu\n", kind, (unsigned long)count);
    return 0;
}

int main(int argc, char **argv)
{
    HANDLE threads[3];
    HKEY user = NULL;
    LARGE_INTEGER before, after, prev;
    HMODULE crt = LoadLibraryA("ucrtbase.dll");
    char token[64];
    int read_only = argc == 4 && !strcmp(argv[3], "--no-key-changes");
    if ((!read_only && argc != 3) || !crt || !QueryPerformanceFrequency(&hz)) return 2;
    seconds = (unsigned)atoi(argv[1]);
    if (seconds < 30 || seconds > 1800) return 3;
    FILE *marker = fopen("C:\\isolated-probe.tmp", "r");
    if (!marker || !fgets(token, sizeof(token), marker) || strcmp(token, argv[2])) return 4;
    fclose(marker);
    angle = (trig)GetProcAddress(crt, "_libm_sse2_acos_precise");
    sine = (trig)GetProcAddress(crt, "_libm_sse2_sin_precise");
    trig cosine = (trig)GetProcAddress(crt, "_libm_sse2_cos_precise");
    if (!angle || !sine || !cosine) return 5;
    if (read_only)
    {
        if (RegOpenKeyExA(HKEY_LOCAL_MACHINE, "Software", 0, KEY_QUERY_VALUE, &machine)) return 6;
    }
    else if (RegCreateKeyA(HKEY_LOCAL_MACHINE, "Software\\CSBenchLocal", &machine) ||
             RegCreateKeyA(HKEY_CURRENT_USER, "Software\\CSBenchLocal", &user)) return 6;
    QueryPerformanceCounter(&origin);
    setvbuf(stdout, NULL, _IONBF, 0);
    printf("start\n");
    for (unsigned i = 0; i < 3; i++)
    {
        threads[i] = CreateThread(NULL, 0, monitor, (void *)(uintptr_t)(i+1), 0, NULL);
        if (!threads[i]) return 7;
    }
    int phase = -1;
    prev = origin;
    for (unsigned seq = 0; ; seq++)
    {
        QueryPerformanceCounter(&before);
        double t = elapsed(before);
        if (t >= seconds) break;
        int n = (int)((t+15.)/30.);
        if (n != phase)
        {
            phase = n;
            if (!read_only && n%3 && RegSetValueExA(n%3 == 1 ? user : machine, "Value", 0,
                                       REG_DWORD, (BYTE *)&n, sizeof(n))) return 8;
            printf("phase %d %.6f\n", n, t);
        }
        double total = 0;
        QueryPerformanceCounter(&before);
        for (unsigned step = 0; step < 32; step++)
        {
            for (unsigned i = 0; i < 232; i++)
            {
                double x = ((i*43 + step + seq) % 1024 + 1)/1024.;
                if ((i*37 + step) % 232 < 55) x = i & 1 ? -0. : 0.;
                total += invoke(sine, x) + invoke(cosine, x);
            }
            for (int i = 0; i < 19; i++)
                total += weights(1.0 - (i+1)*0x1p-12, ((step+seq)&255)/256.f);
        }
        QueryPerformanceCounter(&after);
        if (!(total > 7400 && total < 12000)) return 9;
        printf("math %u %.6f %.6f %.6f %.17g\n", seq, elapsed(after),
               1000.*(after.QuadPart-before.QuadPart)/hz.QuadPart,
               1000.*(after.QuadPart-prev.QuadPart)/hz.QuadPart, total);
        prev = after;
        Sleep(8);
    }
    InterlockedExchange(&done, 1);
    for (unsigned i = 0; i < 3; i++)
    {
        DWORD code;
        if (WaitForSingleObject(threads[i], 10000) != WAIT_OBJECT_0 ||
            !GetExitCodeThread(threads[i], &code) || code) return 10;
        CloseHandle(threads[i]);
    }
    if (user) RegCloseKey(user);
    RegCloseKey(machine);
    return 0;
}

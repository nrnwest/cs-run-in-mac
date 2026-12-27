/* Кожні дві мілісекунди запитує реєстр і щосекунди змінює одне значення. Друкує затримки понад 5 мс.
 * Другий аргумент задає останню секунду, коли значення змінюється. */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

static HKEY key;
static LARGE_INTEGER origin, hz;
static volatile LONG done;

static double elapsed(LARGE_INTEGER t)
{
    return (t.QuadPart-origin.QuadPart)/(double)hz.QuadPart;
}

static DWORD WINAPI monitor(void *arg)
{
    LARGE_INTEGER before, after;
    DWORD values;
    unsigned count = 0;
    double worst = 0;
    while (!InterlockedCompareExchange(&done, 0, 0))
    {
        QueryPerformanceCounter(&before);
        if (RegQueryInfoKeyA(key, NULL, NULL, NULL, NULL, NULL, NULL, &values, NULL, NULL, NULL, NULL)) return 1;
        QueryPerformanceCounter(&after);
        double ms = 1000.*(after.QuadPart-before.QuadPart)/hz.QuadPart;
        if (ms > worst) worst = ms;
        if (ms > 5.) printf("slow %.3f %.3f\n", elapsed(after), ms);
        count++;
        Sleep(2);
    }
    printf("count %u %.3f\n", count, worst);
    return 0;
}

int main(int argc, char **argv)
{
    DWORD seconds = argc >= 2 ? atoi(argv[1]) : 0, last = argc == 3 ? atoi(argv[2]) : seconds, code;
    if (seconds < 35 || seconds > 300 || !last || !QueryPerformanceFrequency(&hz)) return 2;
    if (RegCreateKeyA(HKEY_LOCAL_MACHINE, "Software\\CSRegistrySave", &key)) return 3;
    setvbuf(stdout, NULL, _IONBF, 0);
    QueryPerformanceCounter(&origin);
    puts("start");
    HANDLE thread = CreateThread(NULL, 0, monitor, NULL, 0, NULL);
    if (!thread) return 4;
    for (DWORD tick = 1; tick <= seconds; tick++)
    {
        if (tick <= last && RegSetValueExA(key, "Tick", 0, REG_DWORD, (BYTE *)&tick, sizeof(tick))) return 5;
        Sleep(1000);
    }
    InterlockedExchange(&done, 1);
    if (WaitForSingleObject(thread, 10000) != WAIT_OBJECT_0 || !GetExitCodeThread(thread, &code) || code) return 6;
    RegCloseKey(key);
    return 0;
}

#include <windows.h>
#include <stdio.h>
#include <wchar.h>

static void record(const char *event)
{
    FILE *f = fopen("C:\\handoff.txt","a");
    if (f) { fprintf(f,"%s\n",event); fclose(f); }
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show)
{
    WCHAR path[MAX_PATH];
    GetModuleFileNameW(NULL,path,MAX_PATH);
    BOOL setup = wcsstr(path,L".setup.exe") != NULL;
    if (GetFileAttributesW(L"C:\\fixture-only") == INVALID_FILE_ATTRIBUTES) return 2;
    record(setup ? "setup" : "client");
    HWND window = CreateWindowW(L"STATIC",L"CS Mac test",WS_OVERLAPPEDWINDOW,
        200,200,440,260,NULL,NULL,instance,NULL);
    ShowWindow(window,SW_SHOWNOACTIVATE);
    DWORD started = GetTickCount();
    int count = 0;
    while (GetTickCount()-started < 20000) {
        MSG msg;
        while (PeekMessageW(&msg,NULL,0,0,PM_REMOVE)) DispatchMessageW(&msg);
        if (!IsIconic(window) && GetForegroundWindow() == window) {
            record(setup ? "setup front" : "client front");
            if (setup) {
                CreateDirectoryW(L"C:\\Program Files (x86)\\Steam",NULL);
                WCHAR steam[] = L"C:\\Program Files (x86)\\Steam\\steam.exe";
                if (!CopyFileW(path,steam,TRUE)) return 3;
                if (GetFileAttributesW(L"C:\\autostart") != INVALID_FILE_ATTRIBUTES) {
                    STARTUPINFOW startup = {.cb = sizeof startup};
                    PROCESS_INFORMATION process;
                    if (!CreateProcessW(steam,NULL,NULL,NULL,FALSE,0,NULL,NULL,&startup,&process)) return 5;
                    Sleep(4000);
                }
                return 0;
            }
            if (++count == 2) return 0;
            Sleep(900);
            ShowWindow(window,SW_MINIMIZE);
        }
        Sleep(50);
    }
    return 4;
}

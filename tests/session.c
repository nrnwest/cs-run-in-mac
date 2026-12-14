#include <windows.h>
#include <stdio.h>
#include <wchar.h>

static void record(const char *event)
{
    FILE *f = fopen("C:\\session.txt","a");
    if (f) { fprintf(f,"%s\n",event); fclose(f); }
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show)
{
    if (GetFileAttributesW(L"C:\\fixture-only") == INVALID_FILE_ATTRIBUTES) return 2;
    HANDLE stop = CreateEventW(NULL,TRUE,FALSE,L"CSMacTestExit");
    if (!wcscmp(args,L"-shutdown")) {
        record("shutdown");
        SetEvent(stop);
        return 0;
    }
    WCHAR path[MAX_PATH];
    GetModuleFileNameW(NULL,path,MAX_PATH);
    BOOL game = wcsstr(path,L"hl.exe") != NULL;
    record(game ? "game" : "client");
    HWND window = CreateWindowW(L"STATIC",L"CS Mac test",WS_OVERLAPPEDWINDOW,
        200,200,440,260,NULL,NULL,instance,NULL);
    ShowWindow(window,SW_SHOWNOACTIVATE);
    DWORD started = GetTickCount();
    BOOL raised = FALSE;
    while (GetTickCount()-started < 180000) {
        MSG msg;
        while (PeekMessageW(&msg,NULL,0,0,PM_REMOVE)) DispatchMessageW(&msg);
        if (!game && !IsIconic(window) && GetForegroundWindow() == window && !raised) {
            record("front");
            raised = TRUE;
            Sleep(500);
            ShowWindow(window,SW_MINIMIZE);
        }
        if (IsIconic(window)) raised = FALSE;
        if (WaitForSingleObject(stop,50) == WAIT_OBJECT_0) {
            if (GetFileAttributesW(L"C:\\stuck") != INVALID_FILE_ATTRIBUTES) { Sleep(90000); return 1; }
            record(game ? "saved" : "closed");
            return 0;
        }
    }
    return 3;
}

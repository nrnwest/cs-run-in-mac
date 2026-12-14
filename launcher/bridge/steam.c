#define _UNICODE
#include <windows.h>
#include <tlhelp32.h>
#include <wchar.h>

static int fonts(void)
{
    const WCHAR *names[] = {L"Tahoma",L"Arial",L"Segoe UI",L"Microsoft Sans Serif",
        L"Verdana",L"Trebuchet MS",L"Times New Roman",L"Helvetica",L"Roboto"};
    const WCHAR list[] = L"Arial Unicode.ttf\0STHeiti Light.ttc\0ヒラギノ角ゴシック W3.ttc\0AppleSDGothicNeo.ttc\0";
    HKEY key;
    if (RegCreateKeyExW(HKEY_LOCAL_MACHINE,
        L"Software\\Microsoft\\Windows NT\\CurrentVersion\\FontLink\\SystemLink",
        0,NULL,0,KEY_QUERY_VALUE|KEY_SET_VALUE|KEY_WOW64_64KEY,NULL,&key,NULL)) return 10;
    for (unsigned i = 0; i < ARRAYSIZE(names); i++) {
        WCHAR value[4096] = {0};
        DWORD size = sizeof value - sizeof list, type = 0;
        LONG status = RegQueryValueExW(key,names[i],NULL,&type,(BYTE *)value,&size);
        if (status != ERROR_FILE_NOT_FOUND && (status || type != REG_MULTI_SZ)) continue;
        WCHAR *end = value;
        BOOL added = FALSE;
        while (*end) {
            if (!_wcsicmp(end,list)) added = TRUE;
            end += wcslen(end) + 1;
        }
        if (added) continue;
        memcpy(end,list,sizeof list);
        size = (DWORD)((end - value) * sizeof(WCHAR) + sizeof list);
        if (RegSetValueExW(key,names[i],0,REG_MULTI_SZ,(const BYTE *)value,size)) {
            RegCloseKey(key);
            return 10;
        }
    }
    RegCloseKey(key);
    return 0;
}

static const WCHAR directory[] = L"C:\\Program Files (x86)\\Steam";
static const WCHAR client[] = L"C:\\Program Files (x86)\\Steam\\steam.exe";

struct windows {
    DWORD setup;
    HWND visible;
    HWND hidden;
    LONG area;
};

static BOOL belongs(DWORD pid, BOOL helper)
{
    WCHAR path[1024];
    DWORD size = ARRAYSIZE(path);
    HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,pid);
    if (!process) return FALSE;
    BOOL ok = QueryFullProcessImageNameW(process,0,path,&size);
    CloseHandle(process);
    if (!ok) return FALSE;
    if (!_wcsicmp(path,client)) return TRUE;
    WCHAR *name = wcsrchr(path,L'\\');
    return helper && name && !_wcsicmp(name,L"\\steamwebhelper.exe") &&
        !_wcsnicmp(path,directory,wcslen(directory)) && path[wcslen(directory)] == L'\\';
}

static BOOL running(void)
{
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    PROCESSENTRY32W entry = {.dwSize = sizeof entry};
    if (snapshot == INVALID_HANDLE_VALUE) return TRUE;
    BOOL found = FALSE;
    for (BOOL more = Process32FirstW(snapshot,&entry); more; more = Process32NextW(snapshot,&entry)) {
        if (!_wcsicmp(entry.szExeFile,L"steam.exe") && belongs(entry.th32ProcessID,FALSE)) {
            found = TRUE;
            break;
        }
    }
    CloseHandle(snapshot);
    return found;
}

static BOOL CALLBACK collect(HWND hwnd, LPARAM data)
{
    struct windows *w = (struct windows *)data;
    DWORD pid;
    RECT rect;
    GetWindowThreadProcessId(hwnd,&pid);
    if (w->setup ? pid != w->setup : !belongs(pid,TRUE)) return TRUE;
    if (!IsWindowEnabled(hwnd) || !GetWindowRect(hwnd,&rect)) return TRUE;
    if (GetWindowLongW(hwnd,GWL_EXSTYLE) & WS_EX_NOACTIVATE) return TRUE;
    if (!IsWindowVisible(hwnd)) {
        WCHAR title[128];
        if (!w->setup && GetWindowTextW(hwnd,title,ARRAYSIZE(title)) &&
            !wcsncmp(title,L"Steam",5) && rect.right-rect.left > 200) w->hidden = hwnd;
        return TRUE;
    }
    LONG area = (rect.right-rect.left)*(rect.bottom-rect.top);
    if (IsIconic(hwnd)) area = 1;
    else if (rect.right-rect.left < 100 || rect.bottom-rect.top < 40) return TRUE;
    if (area > w->area) { w->visible = hwnd; w->area = area; }
    return TRUE;
}

static BOOL focus(DWORD setup, BOOL restore)
{
    struct windows w = {.setup = setup};
    EnumWindows(collect,(LPARAM)&w);
    HWND window = w.visible ? w.visible : (restore ? w.hidden : NULL);
    if (!window) return FALSE;
    if (IsIconic(window) || !IsWindowVisible(window)) ShowWindowAsync(window,SW_RESTORE);
    SetForegroundWindow(window);
    return TRUE;
}

static int launch(BOOL setup)
{
    WCHAR path[MAX_PATH], command[MAX_PATH + 32];
    PROCESS_INFORMATION process = {0};
    STARTUPINFOW startup = {.cb = sizeof startup, .dwFlags = STARTF_USESHOWWINDOW, .wShowWindow = SW_SHOWNORMAL};
    if (setup) {
        if (GetModuleFileNameW(NULL,path,MAX_PATH) >= MAX_PATH-12) return 11;
        WCHAR *suffix = wcsrchr(path,L'.');
        if (!suffix) return 11;
        wcscpy(suffix,L".setup.exe");
    } else {
        wcscpy(path,client);
    }
    BOOL existing = !setup && running();
    if (!existing) {
        swprintf(command,ARRAYSIZE(command),L"\"%ls\"%ls",path,setup ? L"" : L" -cef-disable-gpu");
        if (!CreateProcessW(path,command,NULL,NULL,FALSE,0,NULL,setup ? NULL : directory,&startup,&process))
            return 12;
        CloseHandle(process.hThread);
    }

    DWORD start = GetTickCount();
    BOOL raised = FALSE;
    int result = 0;
    for (;;) {
        DWORD elapsed = GetTickCount()-start;
        if (setup) {
            if (WaitForSingleObject(process.hProcess,150) == WAIT_OBJECT_0) {
                DWORD code;
                if (!GetExitCodeProcess(process.hProcess,&code) || code != 0) result = 13;
                break;
            }
            if (!raised) raised = focus(process.dwProcessId,FALSE);
            if (running() && GetFileAttributesW(client) != INVALID_FILE_ATTRIBUTES) break;
            if (!raised && elapsed > 90000) { result = 14; break; }
        } else {
            if (focus(0,existing && elapsed > 1000)) break;
            if (elapsed > 60000) { result = 15; break; }
            Sleep(200);
        }
    }
    if (process.hProcess) CloseHandle(process.hProcess);
    return result;
}

static int game_status(void)
{
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    PROCESSENTRY32W entry = {.dwSize = sizeof entry};
    if (snapshot == INVALID_HANDLE_VALUE) return 22;
    BOOL more = Process32FirstW(snapshot,&entry);
    int status = more ? 0 : 22;
    for (; more; more = Process32NextW(snapshot,&entry)) {
        if (!_wcsicmp(entry.szExeFile,L"hl.exe")) { status = 20; break; }
        HANDLE proc = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,entry.th32ProcessID);
        if (!proc) continue;
        WCHAR path[1024];
        DWORD size = ARRAYSIZE(path);
        if (QueryFullProcessImageNameW(proc,0,path,&size)) {
            CharLowerBuffW(path,size);
            if (wcsstr(path,L"\\steamapps\\common\\")) status = 20;
        }
        CloseHandle(proc);
        if (status) break;
    }
    CloseHandle(snapshot);
    return status;
}

static int stop_client(BOOL confirmed)
{
    if (!confirmed) {
        int status = game_status();
        if (status) return status;
    }
    if (!running()) return 0;
    STARTUPINFOW startup = {.cb = sizeof startup};
    PROCESS_INFORMATION process = {0};
    WCHAR command[MAX_PATH + 32];
    swprintf(command,ARRAYSIZE(command),L"\"%ls\" -shutdown",client);
    if (!CreateProcessW(client,command,NULL,NULL,FALSE,0,NULL,directory,&startup,&process))
        return 21;
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    for (unsigned i = 0; i < 80; i++) {
        Sleep(200);
        if (!running()) return 0;
    }
    return 21;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show)
{
    if (!wcscmp(args,L"shutdown")) return stop_client(FALSE);
    if (!wcscmp(args,L"shutdown-confirmed")) return stop_client(TRUE);
    if (!wcscmp(args,L"game-status")) return game_status();
    if (!wcscmp(args,L"fonts")) return fonts();
    if (!wcscmp(args,L"install")) return launch(TRUE);
    if (!wcscmp(args,L"open")) return launch(FALSE);
    return 1;
}

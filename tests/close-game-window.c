#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

static HWND target;
static unsigned count;

static BOOL CALLBACK find_window(HWND window, LPARAM expected)
{
    DWORD pid;
    RECT rect;
    GetWindowThreadProcessId(window, &pid);
    if (pid == (DWORD)expected && IsWindowVisible(window) && !IsIconic(window) &&
        !GetWindow(window, GW_OWNER) && GetClientRect(window, &rect) &&
        rect.right >= 640 && rect.bottom >= 480)
    {
        target = window;
        count++;
    }
    return TRUE;
}

int main(int argc, char **argv)
{
    char *end;
    DWORD pid, current;
    if (argc != 2) return 2;
    pid = strtoul(argv[1], &end, 10);
    if (!pid || *end) return 2;
    if (!EnumWindows(find_window, pid) || count != 1) return 3;
    if (!GetWindowThreadProcessId(target, &current) || current != pid) return 4;
    return PostMessageW(target, WM_CLOSE, 0, 0) ? 0 : 5;
}

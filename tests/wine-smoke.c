#include <windows.h>
#include <GL/gl.h>
#include <stdio.h>
#include <string.h>

static int check_file(void)
{
    char directory[MAX_PATH];
    char path[MAX_PATH];
    DWORD length = GetTempPathA(MAX_PATH, directory);
    if (!length || length >= MAX_PATH || !GetTempFileNameA(directory, "wsm", 0, path))
        return 0;

    HANDLE file = CreateFileA(path, GENERIC_READ | GENERIC_WRITE, 0, NULL,
                              OPEN_EXISTING, FILE_FLAG_DELETE_ON_CLOSE, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        DeleteFileA(path);
        return 0;
    }
    const char message[] = "wine smoke";
    char buffer[sizeof(message)];
    DWORD count;
    int ok = WriteFile(file, message, sizeof(message), &count, NULL)
        && count == sizeof(message)
        && SetFilePointer(file, 0, NULL, FILE_BEGIN) == 0
        && ReadFile(file, buffer, sizeof(buffer), &count, NULL)
        && count == sizeof(buffer)
        && memcmp(message, buffer, sizeof(message)) == 0;
    return CloseHandle(file) && ok;
}

static int draw(HDC dc, int clicked)
{
    unsigned char pixel[4];
    glClearColor(0, clicked ? 1 : 0, clicked ? 0 : 1, 1);
    glClear(GL_COLOR_BUFFER_BIT);
    glReadPixels(1, 1, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
    return glGetError() == GL_NO_ERROR && pixel[clicked ? 1 : 2] > 240
        && pixel[clicked ? 2 : 1] < 16 && SwapBuffers(dc);
}

static LRESULT CALLBACK handle_event(HWND window, UINT event, WPARAM key, LPARAM data)
{
    static int clicked;
    switch (event) {
    case WM_LBUTTONDOWN:
        clicked = 1;
        if (!draw(wglGetCurrentDC(), clicked))
            PostQuitMessage(5);
        return 0;
    case WM_KEYDOWN:
        if (clicked && key == VK_RETURN)
            PostQuitMessage(0);
        return 0;
    case WM_CLOSE:
    case WM_TIMER:
        PostQuitMessage(6);
        return 0;
    }
    return DefWindowProcA(window, event, key, data);
}

int main(void)
{
    if (!check_file())
        return 1;
    WNDCLASSA wc = {0};
    wc.style = CS_OWNDC;
    wc.lpfnWndProc = handle_event;
    wc.hInstance = GetModuleHandleA(NULL);
    wc.lpszClassName = "WineSmoke";
    wc.hCursor = LoadCursor(NULL, IDC_ARROW);
    if (!RegisterClassA(&wc))
        return 2;
    HWND window = CreateWindowA(wc.lpszClassName, "Wine OpenGL", WS_OVERLAPPEDWINDOW,
                                 CW_USEDEFAULT, CW_USEDEFAULT, 480, 320,
                                 NULL, NULL, wc.hInstance, NULL);
    if (!window)
        return 2;
    HDC dc = GetDC(window);
    PIXELFORMATDESCRIPTOR descriptor = {0};
    descriptor.nSize = sizeof(descriptor);
    descriptor.nVersion = 1;
    descriptor.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER;
    descriptor.iPixelType = PFD_TYPE_RGBA;
    descriptor.cColorBits = 24;
    int format = ChoosePixelFormat(dc, &descriptor);
    if (!format || !SetPixelFormat(dc, format, &descriptor))
        return 3;
    HGLRC context = wglCreateContext(dc);
    if (!context || !wglMakeCurrent(dc, context))
        return 4;
    ShowWindow(window, SW_SHOW);
    UpdateWindow(window);
    if (!draw(dc, 0))
        return 5;
    printf("%u-bit OpenGL: %s\n", (unsigned)(sizeof(void *) * 8), glGetString(GL_VERSION));
    fflush(stdout);
    if (!SetTimer(window, 1, 90000, NULL))
        return 6;
    MSG message;
    int result;
    while ((result = GetMessageA(&message, NULL, 0, 0)) > 0) {
        TranslateMessage(&message);
        DispatchMessageA(&message);
    }
    wglMakeCurrent(NULL, NULL);
    wglDeleteContext(context);
    ReleaseDC(window, dc);
    DestroyWindow(window);
    return result < 0 ? 7 : (int)message.wParam;
}

/* Імітує темп CS 1.6: кадр на 0,2 % рідше за оновлення екрана, нерівний час роботи. Друкує темп і перевіряє пікселі. */
#include <windows.h>
#include <GL/gl.h>
#include <stdio.h>
#include <stdlib.h>

static LARGE_INTEGER hz;

static double now(void)
{
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return 1000. * t.QuadPart / hz.QuadPart;
}

int main(int argc, char **argv)
{
    WNDCLASSA class = {.style = CS_OWNDC, .lpfnWndProc = DefWindowProcA, .hInstance = GetModuleHandleA(NULL), .lpszClassName = "even"};
    PIXELFORMATDESCRIPTOR format = {sizeof(format), 1, PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER, PFD_TYPE_RGBA, 32};
    int frames = argc == 2 ? atoi(argv[1]) : 0;
    DEVMODEA mode = {.dmSize = sizeof(mode)};
    double pace, start, first = 0;
    if (frames < 300 || !QueryPerformanceFrequency(&hz) || !RegisterClassA(&class)) return 2;
    if (!EnumDisplaySettingsA(NULL, ENUM_CURRENT_SETTINGS, &mode) || mode.dmDisplayFrequency < 30) return 3;
    pace = 1002. / mode.dmDisplayFrequency;
    HWND window = CreateWindowA("even", "even", WS_POPUP | WS_VISIBLE, 0, 0, 160, 120, NULL, NULL, class.hInstance, NULL);
    HDC dc = GetDC(window);
    if (!dc || !SetPixelFormat(dc, ChoosePixelFormat(dc, &format), &format) || !wglMakeCurrent(dc, wglCreateContext(dc))) return 4;
    timeBeginPeriod(1);
    srand(1);
    start = now();
    for (int i = 0; i < frames; i++)
    {
        double work = pace * (.55 + .15 * rand() / RAND_MAX);
        float color = (i % 5) / 4.f;
        unsigned char pixel[4];
        MSG message;
        while (PeekMessageA(&message, NULL, 0, 0, PM_REMOVE)) DispatchMessageA(&message);
        while (now() < start + pace) if (start + pace - now() > 1.5) Sleep(1);
        start = now();
        if (i == 200) first = start;
        for (int k = 0; k < 100; k++)
        {
            glBegin(GL_QUADS);
            glColor3f(color, 1 - color, 0);
            glVertex2f(-1, -1); glVertex2f(1, -1); glVertex2f(1, 1); glVertex2f(-1, 1);
            glEnd();
        }
        /* Кожен восьмий кадр читає піксель одразу після початку малювання, тобто чекає на показ попереднього. */
        if (i % 8 == 7)
        {
            glReadPixels(20, 20, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
            if (abs(pixel[0] - (int)(color * 255 + .5)) > 1 || abs(pixel[1] - (int)((1 - color) * 255 + .5)) > 1) return 5;
        }
        while (now() < start + work) ;
        if (!SwapBuffers(dc)) return 6;
    }
    if (glGetError()) return 7;
    printf("hz %lu pace %.3f fps %.3f\n", mode.dmDisplayFrequency, pace, 1000 * (frames - 201) / (start - first));
    return 0;
}

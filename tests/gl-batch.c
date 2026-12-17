#include <windows.h>
#include <GL/gl.h>
#include <stdio.h>
#if defined(TEST_HEAVY)
#include "gl-heavy.h"
#elif defined(TEST_GEOMETRY)
#include "gl-geometry.h"
#endif
int main(void)
{
    WNDCLASSA wc = {0};
    wc.style = CS_OWNDC;
    wc.lpfnWndProc = DefWindowProcA;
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
    ShowWindow(window,SW_SHOWNOACTIVATE); UpdateWindow(window); Sleep(300); SwapBuffers(dc);
    glViewport(0,0,32,32);
#if defined(TEST_HEAVY)
    return heavy_test(dc);
#elif defined(TEST_GEOMETRY)
    return geometry_test(dc);
#endif
#ifdef TEST_STREAM
    glClearColor(0,0,0,1);
    glClear(GL_COLOR_BUFFER_BIT);
    for (int i=0;i<2;++i) {
        glColor3f(i==0, i==1, 0);
        glBegin(GL_TRIANGLES);
        glVertex2f(-1,-1); glVertex2f(1,-1); glVertex2f(-1,1);
        glEnd();
    }
    unsigned char color[4];
    glReadPixels(2,2,1,1,GL_RGBA,GL_UNSIGNED_BYTE,color);
    if (color[0]>10 || color[1]<240 || glGetError()!=GL_NO_ERROR) return 9;
#endif
    printf("%u-bit %s\n",(unsigned)sizeof(void*)*8,glGetString(GL_RENDERER));
    LARGE_INTEGER start,end,freq;
    QueryPerformanceFrequency(&freq);
    GLfloat v[3] = {0,0,0};
    for (int k=0;k<4;k++) {
        glClearColor(0,0,0,1);
        glClear(GL_COLOR_BUFFER_BIT);
        glColor3f(1,0,0);
        glFinish();
        QueryPerformanceCounter(&start);
        for (int i=0;i<10000;i++) {
#ifdef TEST_STREAM
            glBindTexture(GL_TEXTURE_2D, 0);
#endif
            glBegin(GL_TRIANGLES);
            for (int j=0;j<12;j++) {
                v[0]=(j%3==1)?0.999f:-0.999f;
                v[1]=(j%3==2)?0.999f:-0.999f;
                glTexCoord2f(v[0],v[1]);
                glVertex3fv(v);
            }
            glEnd();
        }
        QueryPerformanceCounter(&end);
        glFinish();
        unsigned char p[4]={0};
        glReadPixels(10,10,1,1,GL_RGBA,GL_UNSIGNED_BYTE,p);
        printf("260k calls %.2f ms red=%d err=%x\n",1000.0*(end.QuadPart-start.QuadPart)/freq.QuadPart,p[0],glGetError());
        if (p[0]<240) return 7;
#ifdef TEST_FRAMES
        Sleep(20);
        if (!SwapBuffers(dc)) return 8;
#endif
    }
    return 0;
}

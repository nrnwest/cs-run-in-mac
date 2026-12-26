/* Scenes where a lost or repeated OpenGL order changes the picture. Writes one 32x32 picture for each scene. */
#include <windows.h>
#include <GL/gl.h>
#include <stdio.h>
#include <string.h>

#ifndef GL_ARRAY_BUFFER
#define GL_ARRAY_BUFFER 0x8892
#define GL_STATIC_DRAW 0x88E4
#endif
#define GL_CLIENT_VERTEX_ARRAY_BIT_ 0x2

static void (APIENTRY *gen_buffers)(GLsizei, GLuint *);
static void (APIENTRY *bind_buffer)(GLenum, GLuint);
static void (APIENTRY *buffer_data)(GLenum, ptrdiff_t, const void *, GLenum);
static void (APIENTRY *active_texture)(GLenum);
static FILE *out;
static int scenes;

static void quads(float z, int n)
{
    for (int i = 0; i < n; i++)
    {
        glBegin(GL_TRIANGLE_STRIP);
        glTexCoord2f(0,0); glVertex3f(-1,-1,z);
        glTexCoord2f(1,0); glVertex3f(1,-1,z);
        glTexCoord2f(0,1); glVertex3f(-1,1,z);
        glTexCoord2f(1,1); glVertex3f(1,1,z);
        glEnd();
    }
}

static void start(void)
{
    glDepthMask(GL_TRUE);
    glClearColor(0,0,.2f,1);
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
}

static int save(HDC dc)
{
    unsigned char pixels[32*32*4];
    glFinish();
    glReadPixels(0,0,32,32,GL_RGBA,GL_UNSIGNED_BYTE,pixels);
    GLenum error = glGetError();
    if (error) printf("scene %d: OpenGL error %x\n", scenes, error);
    if (error || fwrite(pixels,1,sizeof(pixels),out) != sizeof(pixels)) return 0;
    printf("%d: %d %d %d\n", scenes++, pixels[4*528], pixels[4*528+1], pixels[4*528+2]);
    return SwapBuffers(dc);
}

static GLuint texture(int r, int g, int b)
{
    unsigned char data[8*8*3];
    GLuint name;
    for (int i = 0; i < 64; i++) { data[3*i] = r; data[3*i+1] = g; data[3*i+2] = b; }
    glGenTextures(1,&name);
    glBindTexture(GL_TEXTURE_2D,name);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGB,8,8,0,GL_RGB,GL_UNSIGNED_BYTE,data);
    return name;
}

static void use(GLuint name)    /* as the GoldSrc engine does it: first the unit, then the texture */
{
    active_texture(0x84C0);
    glBindTexture(GL_TEXTURE_2D,name);
}

static void big_array(GLuint name)      /* over 512 corners: it goes to OpenGL as it is, in the same batch as the texture */
{
    static GLfloat v[600*2], t[600*2];
    static const GLfloat corner[6][2] = {{-1,-1},{1,-1},{-1,1},{-1,1},{1,-1},{1,1}};
    for (int i = 0; i < 600; i++)
        for (int k = 0; k < 2; k++) { v[2*i+k] = corner[i%6][k]; t[2*i+k] = corner[i%6][k]*.5f+.5f; }
    glEnableClientState(GL_VERTEX_ARRAY);
    glEnableClientState(GL_TEXTURE_COORD_ARRAY);
    glVertexPointer(2,GL_FLOAT,0,v);
    glTexCoordPointer(2,GL_FLOAT,0,t);
    use(name);
    glDrawArrays(GL_TRIANGLES,0,600);
    glDisableClientState(GL_TEXTURE_COORD_ARRAY);
    glDisableClientState(GL_VERTEX_ARRAY);
}

int main(int argc, char **argv)
{
    WNDCLASSA wc = {CS_OWNDC,DefWindowProcA,0,0,GetModuleHandleA(NULL),NULL,NULL,NULL,NULL,"WineState"};
    PIXELFORMATDESCRIPTOR pfd = {sizeof(pfd),1,PFD_DRAW_TO_WINDOW|PFD_SUPPORT_OPENGL|PFD_DOUBLEBUFFER,PFD_TYPE_RGBA,24};
    pfd.cDepthBits = 24;
    if (!RegisterClassA(&wc)) return 2;
    HWND window = CreateWindowA("WineState","Wine OpenGL",WS_OVERLAPPEDWINDOW,0,0,480,320,NULL,NULL,wc.hInstance,NULL);
    HDC dc = GetDC(window);
    int format = ChoosePixelFormat(dc,&pfd);
    if (!format || !SetPixelFormat(dc,format,&pfd)) return 3;
    HGLRC context = wglCreateContext(dc);
    if (!context || !wglMakeCurrent(dc,context)) return 4;
    ShowWindow(window,SW_SHOWNOACTIVATE); UpdateWindow(window); Sleep(300); SwapBuffers(dc);
    if (!(out = fopen("C:\\state.rgba","wb"))) return 5;
    gen_buffers = (void *)wglGetProcAddress("glGenBuffers");
    bind_buffer = (void *)wglGetProcAddress("glBindBuffer");
    buffer_data = (void *)wglGetProcAddress("glBufferData");
    active_texture = (void *)wglGetProcAddress("glActiveTextureARB");
    if (!gen_buffers || !bind_buffer || !buffer_data || !active_texture) return 6;
    glViewport(0,0,32,32);
    glDisable(GL_DITHER);

    /* 0: the first array of the program is in a buffer, so its pointer is an offset and not an address */
    static const GLfloat corners[] = {-1,-1, 1,-1, -1,1, 1,1}, small[] = {-1,-1, 0,-1, -1,0, 0,0};
    GLuint buffer;
    start();
    glColor3f(0,1,0);
    glBegin(GL_TRIANGLES); glVertex2f(0,0); glVertex2f(0,0); glVertex2f(0,0); glEnd();
    gen_buffers(1,&buffer);
    bind_buffer(GL_ARRAY_BUFFER,buffer);
    buffer_data(GL_ARRAY_BUFFER,sizeof(corners),corners,GL_STATIC_DRAW);
    glVertexPointer(2,GL_FLOAT,0,NULL);
    glEnableClientState(GL_VERTEX_ARRAY);
    glDrawArrays(GL_TRIANGLE_STRIP,0,4);
    if (!save(dc)) return 10;

    /* 1: glPopClientAttrib brings the buffer back */
    start();
    glColor3f(1,1,0);
    glPushClientAttrib(GL_CLIENT_VERTEX_ARRAY_BIT_);
    bind_buffer(GL_ARRAY_BUFFER,0);
    glVertexPointer(2,GL_FLOAT,0,small);
    glDrawArrays(GL_TRIANGLE_STRIP,0,4);
    glPopClientAttrib();
    glColor3f(0,1,1);
    glDrawArrays(GL_TRIANGLE_STRIP,0,4);
    bind_buffer(GL_ARRAY_BUFFER,0);
    glDisableClientState(GL_VERTEX_ARRAY);
    if (!save(dc)) return 11;

    /* 2: glDepthMask twice. The near green quads must not write their depth, so the far red ones are drawn over them. */
    start();
    glEnable(GL_DEPTH_TEST);
    glDepthMask(GL_FALSE); glDepthMask(GL_FALSE);
    glColor3f(0,1,0); quads(-.5f,3);
    glDepthMask(GL_TRUE); glDepthMask(GL_TRUE);
    glColor3f(1,0,0); quads(.5f,3);
    glColor3f(1,1,1); quads(.7f,3);
    glDisable(GL_DEPTH_TEST);
    if (!save(dc)) return 12;

    /* 3 and 4: glBlendFunc twice, next to each other and with glDepthMask in the middle */
    for (int k = 0; k < 2; k++)
    {
        start();
        glEnable(GL_BLEND);
        glBlendFunc(GL_ONE,GL_ZERO);
        glColor4f(0,0,1,1); quads(0,3);
        glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
        if (k) glDepthMask(GL_FALSE);
        glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
        glColor4f(1,0,0,.25f); quads(0,1);
        glBlendFunc(GL_ONE,GL_ZERO);
        if (k) glDepthMask(GL_TRUE);
        glBlendFunc(GL_ONE,GL_ZERO);
        glColor4f(0,1,0,.5f);
        glBegin(GL_TRIANGLES); glVertex2f(-1,-1); glVertex2f(-.5f,-1); glVertex2f(-1,-.5f); glEnd();
        glDisable(GL_BLEND);
        if (!save(dc)) return 13;
    }

    /* 5 to 8: two textures used in turns by groups, which the second thread draws, and by an array, which the game's thread draws */
    GLuint red = texture(255,0,0), green = texture(0,255,0);
    glEnable(GL_TEXTURE_2D);
    for (int k = 0; k < 4; k++)
    {
        start();
        glColor3f(1,1,1);
        for (int i = 0; i < 4; i++)
        {
            use(red);
            quads(0,150);
            active_texture(0x84C1);     /* the last unit in use is the one of the lightmaps */
            quads(0,150);               /* enough for several batches, so that the next one trusts what is known */
            big_array(green);
        }
        if (k & 1) { glColor3f(1,1,1); use(red); quads(0,4); }
        if (!save(dc)) return 14;
    }
    return fclose(out) ? 15 : 0;
}

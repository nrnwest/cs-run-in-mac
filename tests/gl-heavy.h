#include <string.h>

static int heavy_test(HDC dc)
{
    LARGE_INTEGER start, sent, end, freq;
    unsigned char pixels[32*32*4];
    FILE *out = fopen("C:\\heavy.rgba", "wb");
    if (!out || !QueryPerformanceFrequency(&freq)) return 21;
    glDisable(GL_DITHER);
    for (int scene=0; scene<6; ++scene) {
        for (int frame=0; frame<34; ++frame) {
            glClear(GL_COLOR_BUFFER_BIT);
            glFinish();
            QueryPerformanceCounter(&start);
            if (scene == 5) {
                GLfloat v[] = {-1,-1, -.9f,-1, -1,-.9f};
                glEnableClientState(GL_VERTEX_ARRAY);
                glVertexPointer(2, GL_FLOAT, 0, v);
                for (int i=0; i<468; ++i) {
                    if (i<100) {
                        for (int k=0; k<108; ++k) {
                            glBegin(k&1 ? GL_TRIANGLE_STRIP : GL_TRIANGLE_FAN);
                            for (int j=0; j<3+(k+i)%5; ++j) {
                                float x = ((i*11+j*7+k)%31)/16.f-1;
                                float y = ((k*5+j*j)%31)/16.f-1;
                                glTexCoord2f(x,y);
                                glColor3f(x*.5f+.5f,y*.5f+.5f,.25f);
                                glVertex3f(x,y,0);
                            }
                            glEnd();
                        }
                    }
                    glDrawArrays(GL_TRIANGLES, 0, 3);
                }
                glDisableClientState(GL_VERTEX_ARRAY);
            } else if (scene >= 3) {
                GLfloat v[6], snapshot[500*6];
                glColor3f(1,0,0);
                glEnableClientState(GL_VERTEX_ARRAY);
                glVertexPointer(2, GL_FLOAT, 0, scene == 3 ? v : snapshot);
                for (int i=0; i<500; ++i) {
                    float x = (i%32)/16.f-1, y = (i/32)/16.f-1;
                    v[0] = x; v[1] = y;
                    v[2] = x+.08f; v[3] = y;
                    v[4] = x; v[5] = y+.08f;
                    if (scene == 3) glDrawArrays(GL_TRIANGLES, 0, 3);
                    else memcpy(snapshot + i*6, v, sizeof(v));
                }
                if (scene == 4) glDrawArrays(GL_TRIANGLES, 0, 1500);
                glDisableClientState(GL_VERTEX_ARRAY);
            } else {
                int groups = scene == 0 ? 24000 : scene == 1 ? 32000 : 4000;
                for (int i=0; i<groups; ++i) {
                    if (scene == 2 && !(i%2)) {
                        glBlendFunc(GL_ONE, GL_ZERO);
                        glBlendFunc(GL_ONE, GL_ZERO);
                    }
                    glBegin(i&1 ? GL_TRIANGLE_STRIP : GL_TRIANGLE_FAN);
                    for (int j=0; j<5; ++j) {
                        float x = ((i*11+j*7)%31)/16.f-1;
                        float y = ((i*5+j*j)%31)/16.f-1;
                        glTexCoord2f(x,y);
                        if (j&1) glColor4f(x*.5f+.5f,y*.5f+.5f,.25f,.5f);
                        else glColor3f(x*.5f+.5f,y*.5f+.5f,.25f);
                        glVertex3f(x,y,0);
                    }
                    glEnd();
                }
            }
            QueryPerformanceCounter(&sent);
            glFinish();
            QueryPerformanceCounter(&end);
            if (glGetError()) return 22;
            if (frame>=4) printf("%d %.5f %.5f\n", scene,
                1000.*(sent.QuadPart-start.QuadPart)/freq.QuadPart,
                1000.*(end.QuadPart-start.QuadPart)/freq.QuadPart);
        }
        glReadPixels(0,0,32,32,GL_RGBA,GL_UNSIGNED_BYTE,pixels);
        if (fwrite(pixels,1,sizeof(pixels),out)!=sizeof(pixels) || !SwapBuffers(dc)) return 23;
    }
    return fclose(out) ? 24 : 0;
}

static int geometry_test(HDC dc)
{
    LARGE_INTEGER start, end, freq;
    unsigned char pixels[32 * 32 * 4];
    FILE *capture = fopen("C:\\geometry.rgba", "wb");
    if (!capture) return 14;
    QueryPerformanceFrequency(&freq);
    glDisable(GL_DITHER);
    glClearColor(0,0,0,1);
    static GLfloat normals[3 * 5000];
    for (int k=0; k<13; k++) {
        if (k == 9) {
            glNormalPointer(GL_FLOAT,0,normals);
            glEnableClientState(GL_NORMAL_ARRAY);
        }
        if (k == 10) glDisableClientState(GL_NORMAL_ARRAY);
        if (k == 8 || k == 12) glEnable(GL_CULL_FACE);
        else glDisable(GL_CULL_FACE);
        glClear(GL_COLOR_BUFFER_BIT);
        QueryPerformanceCounter(&start);
        if (k == 11) {
            GLfloat v[] = {-1,-1, 1,-1, -1,1};
            GLint depth;
            glMatrixMode(GL_MODELVIEW);
            for (int i=0; i<200; i++) {
                glPushMatrix();
                glLoadIdentity();
                glTranslatef(.5f,0,0);
                glRotatef(0,0,0,1);
                glColor4ub(255,0,0,255);
                glCullFace(GL_BACK);
                glPolygonOffset(0,0);
                glBegin(GL_TRIANGLES);
                glVertex2f(-1,-1); glVertex2f(-.5f,-1); glVertex2f(-1,-.5f);
                glEnd();
                glPopMatrix();
            }
            glGetIntegerv(GL_MODELVIEW_STACK_DEPTH,&depth);
            if (depth != 1) return 19;
            glColor4f(0,1,0,1);
            glEnableClientState(GL_VERTEX_ARRAY);
            glVertexPointer(2,GL_FLOAT,0,v);
            glDrawArrays(GL_TRIANGLES,0,3);
            for (int i=0; i<6; i++) v[i] = 0;
            glDisableClientState(GL_VERTEX_ARRAY);
            glTexCoord2f(0,0);
        } else if (k == 10) {
            GLfloat v[] = {-1,-1, 1,-1, -1,1};
            for (int i=0; i<300; ++i) {
                GLubyte c[] = {0,255,0};
                glEnable(GL_BLEND);
                glBlendFunc(GL_ONE,GL_ZERO);
                glBlendFunc(GL_ONE,GL_ZERO);
                glDepthMask(GL_FALSE);
                glDepthMask(GL_FALSE);
                glTexEnvf(GL_TEXTURE_ENV,GL_TEXTURE_ENV_MODE,GL_MODULATE);
                glShadeModel(GL_SMOOTH);
                glBegin(GL_TRIANGLES);
                glColor3ubv(c);
                c[1] = 0;
                for (int j=0; j<3; j++) glVertex2f(v[2*j],v[2*j+1]);
                glEnd();
                glDisable(GL_BLEND);
                glDepthMask(GL_TRUE);
            }
            glEnableClientState(GL_VERTEX_ARRAY);
            glEnableClientState(GL_TEXTURE_COORD_ARRAY);
            glVertexPointer(2,GL_FLOAT,0,v);
            glTexCoordPointer(2,GL_FLOAT,0,v);
            glDrawArrays(GL_TRIANGLES,0,3);
            glDisableClientState(GL_VERTEX_ARRAY);
            glDisableClientState(GL_TEXTURE_COORD_ARRAY);
            GLboolean mask = GL_FALSE;
            glGetBooleanv(GL_DEPTH_WRITEMASK,&mask);
            if (!mask || glIsEnabled(GL_BLEND)) return 18;
        } else if (!k) {
            glBegin(GL_TRIANGLES);
            for (int i=0; i<1200; i++) {
                glNormal3f(0,0,1);
                glColor4f(0,1,0,1);
                glVertex3f(i%3==1?1:-1, i%3==2?1:-1, 0);
            }
            glEnd();
        } else {
            for (int i=0; i<6000; i++) {
                glBegin(i%2 ? GL_TRIANGLE_STRIP : GL_TRIANGLE_FAN);
                for (int j=0; j<5; j++) {
                    if (k == 8 || k == 12) {
                        float x = ((i*11+j*7)%31)/16.f-1;
                        float y = ((i*5+j*j)%31)/16.f-1;
                        glTexCoord2f(x,y);
                        if (k == 8) glColor4f(x*.5f+.5f,y*.5f+.5f,.25f,1);
                        else if (j % 2) glColor4f(x*.5f+.5f,y*.5f+.5f,.25f,.5f);
                        else glColor3f(x*.5f+.5f,y*.5f+.5f,.25f);
                        glVertex3f(x,y,0);
                    } else {
                        glTexCoord2f(0,0);
                        glColor4f(0,1,0,1);
                        glVertex3f(j==1?1:-1, j==2?1:-1, 0);
                    }
                }
                glEnd();
            }
        }
        glFinish();
        QueryPerformanceCounter(&end);
        glReadPixels(0,0,32,32,GL_RGBA,GL_UNSIGNED_BYTE,pixels);
        if (fwrite(pixels,1,sizeof(pixels),capture) != sizeof(pixels)) return 15;
        if (glGetError()!=GL_NO_ERROR) return 16;
        if (k != 8 && k != 12 && (pixels[(2*32+2)*4+1]!=255 || pixels[(28*32+28)*4+1]!=0)) return 10;
        GLfloat color[4], tex[4];
        glGetFloatv(GL_CURRENT_COLOR, color);
        glGetFloatv(GL_CURRENT_TEXTURE_COORDS, tex);
        if (k == 12 && color[3] != 1) return 20;
        if (k != 8 && k != 12 && (color[1] != 1 || color[0] != 0 || color[3] != 1 || (k != 10 && tex[0] != 0))) return 12;
        if (glIsEnabled(GL_VERTEX_ARRAY) || glIsEnabled(GL_COLOR_ARRAY) ||
            glIsEnabled(GL_TEXTURE_COORD_ARRAY) || glIsEnabled(GL_NORMAL_ARRAY) != (k==9)) return 13;
        printf("%.3f\n", 1000.0*(end.QuadPart-start.QuadPart)/freq.QuadPart);
        if (!SwapBuffers(dc)) return 11;
    }
    return fclose(capture) ? 17 : 0;
}

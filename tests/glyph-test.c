#include <windows.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    const WCHAR *faces[] = {L"Tahoma", L"Arial", L"Segoe UI"};
    const WCHAR glyphs[] = L"汉语日本かな한국";
    HDC dc = CreateCompatibleDC(NULL);
    HBITMAP image = CreateBitmap(64, 64, 1, 1, NULL);
    HGDIOBJ oldImage = SelectObject(dc, image);
    int failed = 0;
    for (unsigned f = 0; f < 3; ++f) {
        HFONT font = CreateFontW(-32,0,0,0,FW_NORMAL,0,0,0,DEFAULT_CHARSET,0,0,0,0,faces[f]);
        HGDIOBJ old = SelectObject(dc, font);
        unsigned char previous[512] = {0}, current[512];
        for (unsigned i = 0; glyphs[i]; ++i) {
            PatBlt(dc,0,0,64,64,WHITENESS);
            if (!TextOutW(dc,0,0,glyphs+i,1) || GetBitmapBits(image,sizeof current,current) != sizeof current)
                return 2;
            if (i % 2 && !memcmp(previous,current,sizeof current)) {
                printf("FAIL %ls U+%04X U+%04X\n", faces[f], glyphs[i-1], glyphs[i]);
                failed = 1;
            }
            memcpy(previous,current,sizeof current);
        }
        SelectObject(dc,old);
        DeleteObject(font);
    }
    SelectObject(dc,oldImage);
    DeleteObject(image);
    DeleteDC(dc);
    if (!failed) puts("PASS CJK");
    return failed;
}

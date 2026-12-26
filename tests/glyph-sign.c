/* Малює літери так, як вебрушій CS 1.6 (Chromium 2012 року).
 * Рушій вимірює літеру перевернутою, бере з виміру її верх і малює літеру окремо.
 * Програма друкує кількість обрізаних літер. */
#include <windows.h>
#include <stdio.h>

enum { SIDE = 64 };

int main(void)
{
    static const WCHAR *faces[] = {L"Arial", L"Verdana", L"Tahoma", L"Trebuchet MS"};
    static const int heights[] = {12, 13, 16, 24};
    static const MAT2 upright = {{0, 1}, {0, 0}, {0, 0}, {0, 1}}, flipped = {{0, 1}, {0, 0}, {0, 0}, {0, -1}};
    BITMAPINFO info = {{sizeof(BITMAPINFOHEADER), SIDE, -SIDE, 1, 32, BI_RGB}};
    int cut = 0, total = 0;
    DWORD *pixels;
    HDC dc = CreateCompatibleDC(NULL);
    HBITMAP bitmap = CreateDIBSection(dc, &info, DIB_RGB_COLORS, (void **)&pixels, NULL, 0);

    SelectObject(dc, bitmap);
    SetGraphicsMode(dc, GM_ADVANCED);
    SetBkMode(dc, TRANSPARENT);
    SetTextAlign(dc, TA_LEFT | TA_BASELINE);
    SetTextColor(dc, RGB(255, 255, 255));
    for (int f = 0; f < 4; f++) for (int h = 0; h < 4; h++)
    {
        HFONT font = CreateFontW(-heights[h], 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, ANTIALIASED_QUALITY, 0, faces[f]);
        HGDIOBJ old = SelectObject(dc, font);
        for (const WCHAR *c = L"aHgjQ13b[]"; *c; c++)
        {
            GLYPHMETRICS real, seen;
            XFORM move = {1, 0, 0, 1, 0, 0}, none = move;
            int first = -1, last = -1, top;
            WORD glyph;

            GetGlyphIndicesW(dc, c, 1, &glyph, 0);
            if (GetGlyphOutlineW(dc, glyph, GGO_GRAY8_BITMAP | GGO_GLYPH_INDEX, &real, 0, NULL, &upright) == GDI_ERROR ||
                GetGlyphOutlineW(dc, glyph, GGO_GRAY8_BITMAP | GGO_GLYPH_INDEX, &seen, 0, NULL, &flipped) == GDI_ERROR) return 2;
            top = seen.gmptGlyphOrigin.y - (int)seen.gmBlackBoxY - 2;  /* рушій додає 2 пікселі з кожного боку */
            move.eDx = 2 - seen.gmptGlyphOrigin.x;
            move.eDy = -top;
            memset(pixels, 0, SIDE * SIDE * sizeof(*pixels));
            SetWorldTransform(dc, &move);
            ExtTextOutW(dc, 0, 0, ETO_GLYPH_INDEX, NULL, &glyph, 1, NULL);
            GdiFlush();
            SetWorldTransform(dc, &none);
            for (int i = 0; i < SIDE * SIDE; i++) if (pixels[i] & 0xffffff)
            {
                if (first < 0) first = i / SIDE;
                last = i / SIDE;
            }
            total++;
            if (first < 0 || last - first + 1 < (int)real.gmBlackBoxY - 1) cut++;
            if (f == 1 && h == 2 && *c == 'H')
            {
                printf("H: висота %u, перевернута %u\n", real.gmBlackBoxY, seen.gmBlackBoxY);
                for (int y = 0; y < 16; y++)
                {
                    for (int x = 0; x < 15; x++) putchar(pixels[y * SIDE + x] & 0x80 ? '#' : '.');
                    putchar('\n');
                }
            }
        }
        SelectObject(dc, old);
        DeleteObject(font);
    }
    printf("обрізано %d з %d\n", cut, total);
    return cut != 0;
}

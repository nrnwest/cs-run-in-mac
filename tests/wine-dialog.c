#include <windows.h>
#include <stdio.h>

int main(void)
{
    DWORD units = GetDialogBaseUnits();
    HDC dc = GetDC(NULL);
    if (!dc)
        return 2;

    TEXTMETRICA metrics = {0};
    BOOL measured = GetTextMetricsA(dc, &metrics);
    ReleaseDC(NULL, dc);
    printf("Dialog units: %u x %u, text metrics: %d, average width: %ld, height: %ld\n",
           (unsigned)LOWORD(units), (unsigned)HIWORD(units), measured,
           metrics.tmAveCharWidth, metrics.tmHeight);
    return LOWORD(units) && HIWORD(units) && measured &&
           metrics.tmAveCharWidth > 0 && metrics.tmHeight > 0 ? 0 : 1;
}

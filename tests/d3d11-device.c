#define COBJMACROS
#include <d3d11.h>
#include <stdio.h>

int main(void)
{
    const D3D_FEATURE_LEVEL required = D3D_FEATURE_LEVEL_11_0;
    D3D_FEATURE_LEVEL actual = 0;
    ID3D11Device *device = NULL;
    HRESULT hr = D3D11CreateDevice(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL,
        0, &required, 1, D3D11_SDK_VERSION, &device, &actual, NULL);
    printf("D3D11CreateDevice hr=0x%08lx level=0x%04x\n", (unsigned long)hr, actual);
    if (FAILED(hr) || !device) return 1;
    ID3D11Device_Release(device);
    return actual == required ? 0 : 1;
}

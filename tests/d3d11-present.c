#define COBJMACROS
#include <d3d11.h>
#include <stdio.h>

int main(void)
{
    HWND window = CreateWindowA("STATIC", "DXMT", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
        CW_USEDEFAULT, CW_USEDEFAULT, 640, 480, NULL, NULL, NULL, NULL);
    DXGI_SWAP_CHAIN_DESC desc = {0};
    D3D_FEATURE_LEVEL required = D3D_FEATURE_LEVEL_11_0;
    ID3D11Device *device = NULL;
    ID3D11DeviceContext *context = NULL;
    ID3D11Texture2D *buffer = NULL;
    ID3D11RenderTargetView *target = NULL;
    IDXGISwapChain *chain = NULL;
    HRESULT hr;
    if (!window) return 2;
    desc.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc.SampleDesc.Count = 1;
    desc.BufferCount = 2;
    desc.OutputWindow = window;
    desc.Windowed = TRUE;
    desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    hr = D3D11CreateDeviceAndSwapChain(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, 0,
        &required, 1, D3D11_SDK_VERSION, &desc, &chain, &device, NULL, &context);
    if (SUCCEEDED(hr))
        hr = IDXGISwapChain_GetBuffer(chain, 0, &IID_ID3D11Texture2D, (void **)&buffer);
    if (SUCCEEDED(hr))
        hr = ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)buffer, NULL, &target);
    int frames = 0;
    while (hr == S_OK && frames < 60)
    {
        MSG msg;
        float rgba[] = {frames / 60.f, .4f, .8f, 1.f};
        while (PeekMessageA(&msg, NULL, 0, 0, PM_REMOVE)) DispatchMessageA(&msg);
        ID3D11DeviceContext_ClearRenderTargetView(context, target, rgba);
        hr = IDXGISwapChain_Present(chain, 1, 0);
        if (hr == S_OK) frames++;
    }
    printf("Present hr=0x%08lx frames=%d\n", (unsigned long)hr, frames);
    if (target) ID3D11RenderTargetView_Release(target);
    if (buffer) ID3D11Texture2D_Release(buffer);
    if (chain) IDXGISwapChain_Release(chain);
    if (context) ID3D11DeviceContext_Release(context);
    if (device) ID3D11Device_Release(device);
    DestroyWindow(window);
    return frames == 60 ? 0 : 1;
}

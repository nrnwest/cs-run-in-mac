/* Програє звук через DirectSound, як рушій GoldSrc, і вимірює, скільки чекають його виклики.
 * Зберігає перші дві секунди того, що dsound.dll передає пристрою, і замінює ці дані тишею.
 * Кількість кадрів стала, тому записи двох збірок мають однакову довжину.
 * Аргументи: частота, кількість каналів, гучність у сотих частках децибела. */
#define COBJMACROS
#define INITGUID
#include <windows.h>
#include <dsound.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <math.h>
#include <stdio.h>

#define SECONDS 2
#define TIMEOUT 15

static HRESULT (STDMETHODCALLTYPE *get_buffer)(IAudioRenderClient *, UINT32, BYTE **);
static HRESULT (STDMETHODCALLTYPE *release_buffer)(IAudioRenderClient *, UINT32, DWORD);
static BYTE *current, *captured;
static size_t used, size;  /* після запуску звуку ними користується лише потік мікшера */
static UINT align;
static HANDLE full;

static HRESULT STDMETHODCALLTYPE hook_get(IAudioRenderClient *iface, UINT32 frames, BYTE **data)
{
    HRESULT hr = get_buffer(iface, frames, data);
    current = SUCCEEDED(hr) ? *data : NULL;
    return hr;
}

static HRESULT STDMETHODCALLTYPE hook_release(IAudioRenderClient *iface, UINT32 frames, DWORD flags)
{
    size_t bytes = (size_t)frames*align, first = 0, part;
    if (current && bytes)
    {
        /* Тишу до початку звуку не записуємо. */
        while (!used && first < bytes && !current[first]) first++;
        first -= first % align;
        part = min(bytes - first, size - used);
        if (part)
        {
            memcpy(captured + used, current + first, part);
            used += part;
            if (used == size) SetEvent(full);
        }
        memset(current, 0, bytes);
    }
    current = NULL;
    return release_buffer(iface, frames, flags);
}

/* Таблиця методів спільна для всіх потоків процесу, тому зміна діє і для dsound.dll. */
static int hook(void)
{
    IMMDeviceEnumerator *devices;
    IMMDevice *device;
    IAudioClient *client;
    IAudioRenderClient *render;
    WAVEFORMATEX *format;
    DWORD old;
    if (FAILED(CoCreateInstance(&CLSID_MMDeviceEnumerator, NULL, CLSCTX_INPROC_SERVER, &IID_IMMDeviceEnumerator,
                                (void **)&devices)) ||
        FAILED(IMMDeviceEnumerator_GetDefaultAudioEndpoint(devices, eRender, eConsole, &device)) ||
        FAILED(IMMDevice_Activate(device, &IID_IAudioClient, CLSCTX_INPROC_SERVER, NULL, (void **)&client)) ||
        FAILED(IAudioClient_GetMixFormat(client, &format)) ||
        FAILED(IAudioClient_Initialize(client, AUDCLNT_SHAREMODE_SHARED, 0, 2000000, 0, format, NULL)) ||
        FAILED(IAudioClient_GetService(client, &IID_IAudioRenderClient, (void **)&render))) return 0;
    align = format->nBlockAlign;
    size = (size_t)format->nSamplesPerSec*align*SECONDS;
    if (!(captured = malloc(size)) || !(full = CreateEventA(NULL, TRUE, FALSE, NULL)) ||
        format->wBitsPerSample != 32 || format->nChannels != 2 ||
        !VirtualProtect(render->lpVtbl, sizeof(*render->lpVtbl), PAGE_READWRITE, &old)) return 0;
    printf("format %lu %u\n", format->nSamplesPerSec, format->nChannels);
    get_buffer = render->lpVtbl->GetBuffer;
    release_buffer = render->lpVtbl->ReleaseBuffer;
    render->lpVtbl->GetBuffer = hook_get;
    render->lpVtbl->ReleaseBuffer = hook_release;
    IAudioRenderClient_Release(render);
    IAudioClient_Release(client);
    return 1;
}

static double cpu(void)
{
    FILETIME created, ended, kernel, user;
    GetProcessTimes(GetCurrentProcess(), &created, &ended, &kernel, &user);
    return (((ULONGLONG)kernel.dwHighDateTime << 32 | kernel.dwLowDateTime) +
            ((ULONGLONG)user.dwHighDateTime << 32 | user.dwLowDateTime))/1e7;
}

int main(int argc, char **argv)
{
    DWORD rate = argc == 4 ? atoi(argv[1]) : 0, channels = argc == 4 ? atoi(argv[2]) : 0;
    LONG volume = argc == 4 ? atoi(argv[3]) : 0;
    WAVEFORMATEX format = {WAVE_FORMAT_PCM, channels, rate, rate*channels*2, channels*2, 16, 0};
    DSBUFFERDESC desc = {sizeof(desc), DSBCAPS_GETCURRENTPOSITION2 | DSBCAPS_GLOBALFOCUS | DSBCAPS_CTRLVOLUME, rate*channels*2, 0, &format};
    LARGE_INTEGER hz, start, before, after;
    IDirectSound8 *sound;
    IDirectSoundBuffer *buffer;
    void *data, *rest;
    DWORD length, tail, position, play;
    unsigned frames = 0, slow = 0;
    double worst = 0, waited = 0, busy;
    if (!rate || channels < 1 || channels > 2 || volume > 0) return 1;
    if (FAILED(CoInitializeEx(NULL, COINIT_MULTITHREADED)) || !hook()) return 2;
    if (FAILED(DirectSoundCreate8(NULL, &sound, NULL)) ||
        FAILED(IDirectSound8_SetCooperativeLevel(sound, GetDesktopWindow(), DSSCL_PRIORITY)) ||
        FAILED(IDirectSound8_CreateSoundBuffer(sound, &desc, &buffer, NULL)) ||
        FAILED(IDirectSoundBuffer_Lock(buffer, 0, 0, &data, &length, &rest, &tail, DSBLOCK_ENTIREBUFFER))) return 3;
    for (DWORD i = 0; i < rate; i++)
    {
        double t = i*2*M_PI/rate;
        ((short *)data)[channels*i] = (short)(12000*cos(440*t) + 6000*cos(3000*t));
        if (channels == 2) ((short *)data)[2*i+1] = (short)(9000*cos(700*t) + 7000*cos(9000*t));
    }
    IDirectSoundBuffer_Unlock(buffer, data, length, rest, tail);
    IDirectSoundBuffer_SetVolume(buffer, volume);
    QueryPerformanceFrequency(&hz);
    QueryPerformanceCounter(&start);
    busy = cpu();
    if (FAILED(IDirectSoundBuffer_Play(buffer, 0, 0, DSBPLAY_LOOPING))) return 4;
    do
    {
        /* Дізнатися позицію, відкрити частину буфера, закрити її та встановити ту саму гучність.
         * SetVolume чекає, доки dsound.dll домішає поточну частину звуку. */
        QueryPerformanceCounter(&before);
        if (FAILED(IDirectSoundBuffer_SetVolume(buffer, volume)) ||
            FAILED(IDirectSoundBuffer_GetCurrentPosition(buffer, &play, &position)) ||
            FAILED(IDirectSoundBuffer_Lock(buffer, position, 4096, &data, &length, &rest, &tail, 0)) ||
            FAILED(IDirectSoundBuffer_Unlock(buffer, data, length, rest, tail))) return 5;
        QueryPerformanceCounter(&after);
        double ms = 1000.*(after.QuadPart-before.QuadPart)/hz.QuadPart;
        if (ms > worst) worst = ms;
        if (ms > 5.) slow++;
        waited += ms;
        frames++;
        if (after.QuadPart-start.QuadPart > hz.QuadPart*TIMEOUT) return 7;
    } while (WaitForSingleObject(full, 8) == WAIT_TIMEOUT);
    busy = cpu()-busy;
    IDirectSoundBuffer_Stop(buffer);
    IDirectSoundBuffer_Release(buffer);
    IDirectSound8_Release(sound);
    printf("frames %u slow %u worst %.3f waited %.3f cpu %.3f\n", frames, slow, worst, waited, busy);
    FILE *out = fopen("captured.f32", "wb");
    if (!out || fwrite(captured, 1, size, out) != size || fclose(out)) return 6;
    return 0;
}

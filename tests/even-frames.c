/* Перевіряє правила показу кадрів із cs_even.h без Wine та екрана. Час у наносекундах. */
#include <stdio.h>
#include <stdlib.h>
#define CS_EVEN_TEST
#include "cs_even.h"

#define SCREEN 10e6                    /* екран 100 Гц */
#define PHASE  3e6                     /* зсув оновлень екрана */
#define CHECK(x) do { if (!(x)) { printf("рядок %d: %s\n", __LINE__, #x); exit(1); } } while (0)

static double noise(double size) { return size * ((double)rand() / RAND_MAX - .5); }

/* Від'ємне значення — скільки лишилося до оновлення, додатне — скільки минуло після нього. */
static double from_refresh(double t)
{
    double x = fmod(t - PHASE, SCREEN);
    return x > SCREEN / 2 ? x - SCREEN : x;
}

/* Гра з темпом pace і нерівністю uneven. Повертає середнє очікування. */
static double play(double pace, double uneven, int step, int *danger, double *spread)
{
    struct cs_even e = { 0 };
    double base = 1e9, last = 0, wait = 0;
    int count = 0;
    srand(1);
    *danger = 0;
    *spread = 0;
    for (int i = 0; i < 20000; i++)
    {
        double ready = (base += pace) + noise(uneven), when = cs_even_next(&e, ready), shown;
        CHECK(when >= ready && when <= ready + EVEN_MOST);
        shown = step ? cs_even_step(&e, when, PHASE, SCREEN) : when;
        CHECK(shown >= when && shown <= when + EVEN_ZONE_END - EVEN_ZONE_START + 500000);
        CHECK(shown > last);           /* порядок кадрів не змінюється */
        if (i >= 1000)
        {
            double x = from_refresh(shown);
            if (x > -1e6 && x < .5e6) ++*danger;
            if (!step && fabs(shown - last - pace) > *spread) *spread = fabs(shown - last - pace);
            wait += shown - ready;
            count++;
        }
        last = shown;
    }
    return wait / count;
}

int main(void)
{
    struct cs_even e = { 0 };
    double spread, wait, t = 1e9;
    int danger;

    /* 99,8 FPS: рівні проміжки, але без перенесення небезпечний момент трапляється. */
    wait = play(10.02e6, 1.5e6, 0, &danger, &spread);
    CHECK(danger > 2000 && spread < .1e6 && wait < 2.1e6);
    /* З перенесенням не трапляється ніколи, для темпу повільнішого і швидшого за екран. */
    wait = play(10.02e6, 1.5e6, 1, &danger, &spread);
    CHECK(!danger && wait < 2.5e6);
    play(9.99e6, 1.5e6, 1, &danger, &spread);
    CHECK(!danger);

    /* Темп, далекий від частоти екрана: перенесення не діє. */
    for (int i = 0; i < 200; i++) cs_even_next(&e, t += 16e6);
    CHECK(cs_even_step(&e, PHASE + 1e9, PHASE, SCREEN) == PHASE + 1e9);
    /* Невідомий час оновлення: перенесення не діє. */
    CHECK(cs_even_step(&e, t, 0, 0) == t);

    /* Після зупинки гри кадр показано одразу, а наступні знову рівні. */
    t += 70e6;
    CHECK(cs_even_next(&e, t) == t);
    for (int i = 0; i < 5; i++)
    {
        t += 16e6;
        CHECK(cs_even_next(&e, t) > t);
    }

    /* Новий темп програма вивчає не довше ніж за 100 кадрів. */
    for (int i = 0; i < 100; i++) cs_even_next(&e, t += 7e6);
    CHECK(fabs(e.period - 7e6) < .01e6);
    puts("OK");
    return 0;
}

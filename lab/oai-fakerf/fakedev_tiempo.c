/* Radio FALSA que MIDE el tiempo real de OAI (lo usa tiempo-real.sh). Igual que fakedev.c, mas dos contadores:
 *  - TX tarde: OAI entrega una muestra despues de la hora en que la radio debia emitirla (el equivalente a las "L" de UHD).
 *  - RX atrasado: OAI pide muestras con mas de 1 ms de retraso (con un USRP real las muestras se acumulan y pueden perderse).
 * Mide solo la PC y OAI: no incluye la tarjeta de red, UHD ni el USRP. No emite nada. */
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "common_lib.h"

typedef struct { double rate; int64_t ts; struct timespec next, t0, rep; int started; uint32_t rng;
                 long tx, tx_late, rx, rx_1ms, rx_5ms; double tx_min_us, rx_max_us; } fake_t;
static double secs(struct timespec a, struct timespec b) { return (a.tv_sec - b.tv_sec) + (a.tv_nsec - b.tv_nsec) * 1e-9; }

static int fk_start(openair0_device *d) { (void)d; return 0; }
static int fk_noop(openair0_device *d) { (void)d; return 0; }
static void fk_end(openair0_device *d) { (void)d; }
static int fk_write(openair0_device *d, openair0_timestamp ts, void **buff, int n, int ant, int flags) {
  fake_t *f = (fake_t *)d->priv; (void)buff; (void)ant; (void)flags;
  if (f->started) {
    struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
    double margin = (ts / f->rate - secs(now, f->t0)) * 1e6;
    if (margin < f->tx_min_us) f->tx_min_us = margin;
    f->tx++; if (margin < 0) f->tx_late++;
  }
  return n;
}
static int fk_read(openair0_device *d, openair0_timestamp *pts, void **buff, int n, int cc) {
  fake_t *f = (fake_t *)d->priv;
  if (!f->started) { clock_gettime(CLOCK_MONOTONIC, &f->next); f->t0 = f->rep = f->next; f->tx_min_us = 1e9; f->started = 1; }
  struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
  double lag = secs(now, f->next) * 1e6;          /* retraso de OAI al pedir el siguiente bloque */
  f->rx++; if (lag > 1000) f->rx_1ms++; if (lag > 5000) f->rx_5ms++; if (lag > f->rx_max_us) f->rx_max_us = lag;
  if (secs(now, f->rep) >= 10) {
    f->rep = now;
    fprintf(stderr, "[TIEMPO] t=%.0fs tx=%ld tx_tarde=%ld tx_margen_min_us=%.0f rx=%ld rx_atraso_1ms=%ld rx_atraso_5ms=%ld rx_atraso_max_us=%.0f\n",
            secs(now, f->t0), f->tx, f->tx_late, f->tx ? f->tx_min_us : 0.0, f->rx, f->rx_1ms, f->rx_5ms, f->rx_max_us);
  }
  long ns = (long)((double)n / f->rate * 1e9);
  f->next.tv_nsec += ns;
  while (f->next.tv_nsec >= 1000000000L) { f->next.tv_nsec -= 1000000000L; f->next.tv_sec++; }
  clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &f->next, NULL);
  *pts = f->ts; f->ts += n;
  for (int a = 0; a < cc; a++) {
    int16_t *p = (int16_t *)buff[a];
    if (!p) continue;
    for (int i = 0; i < 2 * n; i++) { f->rng = f->rng * 1664525u + 1013904223u; p[i] = (int16_t)((f->rng >> 28) & 3) - 1; }
  }
  return n;
}
static int fk_freq(openair0_device *d, openair0_config_t *c, int dummy) { (void)d; (void)c; (void)dummy; return 0; }
static int fk_gains(openair0_device *d, openair0_config_t *c) { (void)d; (void)c; return 0; }

int device_init(openair0_device *device, openair0_config_t *cfg) {
  fake_t *f = calloc(1, sizeof *f);
  f->rate = cfg[0].sample_rate; f->rng = 12345;
  fprintf(stderr, "[RADIO FALSA] sin hardware: %.2f Msps, %d canales RX, %d TX. No emite ni recibe señal real.\n",
          f->rate / 1e6, cfg[0].rx_num_channels, cfg[0].tx_num_channels);
  device->priv = f;
  device->type = USRP_B200_DEV;
  device->openair0_cfg = cfg;
  cfg[0].tx_sample_advance = 50;          /* lo mismo que usrp_lib.cpp para un X300 a 7,68 Msps */
  device->trx_start_func = fk_start; device->trx_stop_func = fk_noop; device->trx_end_func = fk_end;
  device->trx_write_func = fk_write; device->trx_read_func = fk_read;
  device->trx_get_stats_func = fk_noop; device->trx_reset_stats_func = fk_noop;
  device->trx_set_freq_func = fk_freq; device->trx_set_gains_func = fk_gains;
  return 0;
}

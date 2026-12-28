// Volumetric clouds for render_ship.py. Writes the upper half of an equirectangular
// sky as raw float RGB, horizon row first.
//   gcc -O3 -march=native -ffast-math -fopenmp sky.c -o sky -lm && ./sky out.raw 3072 768 sx sy sz
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#define N 128
static float base[N][N][N], fine[N][N][N];
typedef struct { float x, y, z; } V;
static unsigned hash(int x, int y, int z, int s) {
  unsigned h = x * 374761393u + y * 668265263u + z * 2147483647u + s * 1274126177u;
  h = (h ^ (h >> 13)) * 1274126177u; return h ^ (h >> 16);
}
static float rnd(int x, int y, int z, int s) { return (hash(x, y, z, s) & 0xffffff) / 16777215.f; }
static int wrap(int a, int p) { a %= p; return a < 0 ? a + p : a; }
static float grad(int x, int y, int z, int p, int s, float dx, float dy, float dz) {
  x = wrap(x, p); y = wrap(y, p); z = wrap(z, p);
  float a = rnd(x, y, z, s) * 6.2831853f, c = rnd(x, y, z, s + 9) * 2 - 1, r = sqrtf(1 - c * c);
  return r * cosf(a) * dx + r * sinf(a) * dy + c * dz;
}
static float mixf(float a, float b, float t) { return a + (b - a) * t; }
static float clampf(float a, float lo, float hi) { return a < lo ? lo : a > hi ? hi : a; }
static float step2(float a, float b, float x) { x = clampf((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
static float perlin(float x, float y, float z, int p, int s) {
  int i = floorf(x), j = floorf(y), k = floorf(z); x -= i; y -= j; z -= k;
  float u = x * x * x * (x * (x * 6 - 15) + 10), v = y * y * y * (y * (y * 6 - 15) + 10), w = z * z * z * (z * (z * 6 - 15) + 10), c[2][2];
  for (int a = 0; a < 2; a++) for (int b = 0; b < 2; b++)
    c[a][b] = mixf(grad(i, j + a, k + b, p, s, x, y - a, z - b), grad(i + 1, j + a, k + b, p, s, x - 1, y - a, z - b), u);
  return mixf(mixf(c[0][0], c[1][0], v), mixf(c[0][1], c[1][1], v), w);
}
static float worley(float x, float y, float z, int p, int s) {
  int i = floorf(x), j = floorf(y), k = floorf(z); float best = 9;
  for (int a = -1; a < 2; a++) for (int b = -1; b < 2; b++) for (int c = -1; c < 2; c++) {
    int X = wrap(i + a, p), Y = wrap(j + b, p), Z = wrap(k + c, p);
    float dx = i + a + rnd(X, Y, Z, s) - x, dy = j + b + rnd(X, Y, Z, s + 1) - y, dz = k + c + rnd(X, Y, Z, s + 2) - z;
    best = fminf(best, dx * dx + dy * dy + dz * dz);
  }
  return 1 - fminf(sqrtf(best), 1);
}
static float look(float t[N][N][N], float x, float y, float z) {
  x = (x - floorf(x)) * N; y = (y - floorf(y)) * N; z = (z - floorf(z)) * N;
  int i = x, j = y, k = z; x -= i; y -= j; z -= k; i &= N - 1; j &= N - 1; k &= N - 1;
  int I = (i + 1) & (N - 1), J = (j + 1) & (N - 1), K = (k + 1) & (N - 1);
  return mixf(mixf(mixf(t[i][j][k], t[I][j][k], x), mixf(t[i][J][k], t[I][J][k], x), y),
              mixf(mixf(t[i][j][K], t[I][j][K], x), mixf(t[i][J][K], t[I][J][K], x), y), z);
}
#define LOW 1100.f
#define TOP 3000.f
static float density(V p, int cheap) {
  float h = (p.z - LOW) / (TOP - LOW);
  if (h < 0 || h > 1) return 0;
  float cover = look(base, p.x / 26000 + .13f, p.y / 26000 + .57f, .31f);
  float b = look(base, p.x / 7300, p.y / 7300, p.z / 7300);
  float shape = step2(0, .10f, h) * (1 - step2(.35f, 1, h));
  float d = b * .72f + cover * .5f - (1 - shape) * .42f - .50f;
  if (d <= 0) return 0;
  if (!cheap) d -= (1 - look(fine, p.x / 1500, p.y / 1500, p.z / 1500)) * .17f * (1 - clampf(d * 2.2f, 0, 1));
  return clampf(d * 3.4f, 0, 1);
}
static float hg(float c, float g) { return (1 - g * g) / powf(1 + g * g - 2 * g * c, 1.5f) * .0795775f; }
int main(int n, char **a) {
  int W = atoi(a[2]), H = atoi(a[3]);
  V sun = { atof(a[4]), atof(a[5]), atof(a[6]) };
#pragma omp parallel for
  for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) for (int k = 0; k < N; k++) {
    float x = i / (float)N, y = j / (float)N, z = k / (float)N, p = 0, w = 0, f = 0, amp = .5f;
    for (int o = 0, q = 4; o < 5; o++, q *= 2, amp *= .5f) p += amp * perlin(x * q, y * q, z * q, q, o * 20);
    for (int o = 0, q = 5; o < 3; o++, q *= 2) w += worley(x * q, y * q, z * q, q, 200 + o * 20) * (o ? .25f : .5f);
    for (int o = 0, q = 6; o < 3; o++, q *= 2) f += worley(x * q, y * q, z * q, q, 400 + o * 20) * (o ? .25f : .5f);
    base[i][j][k] = clampf(.5f + p * .95f + (w - .5f) * .55f, 0, 1); fine[i][j][k] = f;
  }
  float *out = malloc(sizeof(float) * 3 * W * H);
#pragma omp parallel for schedule(dynamic, 4)
  for (int r = 0; r < H; r++) for (int c = 0; c < W; c++) {
    float el = (r + .5f) / H * 1.5707963f, az = -((c + .5f) / W - .5f) * 6.2831853f;
    V d = { cosf(el) * cosf(az), cosf(el) * sinf(az), sinf(el) };
    float cs = d.x * sun.x + d.y * sun.y + d.z * sun.z, up = expf(-d.z * 5);
    float glow = powf(clampf(cs, 0, 1), 7) * .55f + powf(clampf(cs, 0, 1), 60) * 1.3f;
    float air[3] = { mixf(.10f, .50f, up) + glow * .95f, mixf(.21f, .56f, up) + glow * .66f, mixf(.42f, .64f, up) + glow * .38f };
    float t0 = LOW / fmaxf(d.z, .012f), t1 = TOP / fmaxf(d.z, .012f), end = 75000;
    float tr = 1, col[3] = { 0, 0, 0 }, depth = 0, wsum = 1e-6f;
    if (t0 < end) {
      t1 = fminf(t1, fminf(end, t0 + 26000));
      int steps = 88; float dt = (t1 - t0) / steps, t = t0 + dt * rnd(c, r, 5, 77);
      float phase = hg(cs, .72f) * .55f + hg(cs, -.12f) * .55f;
      for (int s = 0; s < steps && tr > .01f; s++, t += dt) {
        V p = { d.x * t, d.y * t, d.z * t };
        float q = density(p, 0);
        if (q < .004f) continue;
        float shade = 0, ls = 70;
        for (int l = 0; l < 6; l++, ls *= 1.75f) { p.x += sun.x * ls; p.y += sun.y * ls; p.z += sun.z * ls; shade += density(p, l > 2) * ls; }
        float lit = (expf(-shade * .011f) + .32f * expf(-shade * .0024f)) * phase * 16;
        float h = clampf((d.z * t - LOW) / (TOP - LOW), 0, 1), amb = .20f + .55f * h;
        float gone = 1 - expf(-q * dt * .0105f);
        col[0] += tr * gone * (lit * 1.0f + amb * .50f); col[1] += tr * gone * (lit * .80f + amb * .60f); col[2] += tr * gone * (lit * .60f + amb * .74f);
        depth += tr * gone * t; wsum += tr * gone; tr *= 1 - gone;
      }
    }
    float haze = 1 - expf(-(depth / wsum) / 26000);
    for (int k = 0; k < 3; k++) out[3 * (r * W + c) + k] = air[k] * tr + (1 - tr) * mixf(col[k] / (1 - tr + 1e-6f), air[k], haze);
  }
  FILE *f = fopen(a[1], "wb"); fwrite(out, 4, 3 * W * H, f); fclose(f);
  return 0;
}

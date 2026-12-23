// Battle de Barrio - rutinas rápidas del horno del uniforme (las compila y llama tex_uniforme.py).
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <omp.h>

// ---- rasterizado de triángulos en UV (px): índice de triángulo y dos baricéntricas por téxel (centro del téxel)
void raster(int nt, const double *t, int W, int H, int32_t *tri, float *b0, float *b1) {
  for (int i = 0; i < W * H; i++) tri[i] = -1;
  for (int k = 0; k < nt; k++) {
    const double *p = t + 6 * k; double ax = p[0], ay = p[1], bx = p[2], by = p[3], cx = p[4], cy = p[5];
    double d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy); if (fabs(d) < 1e-12) continue;
    int x0 = (int)floor(fmin(ax, fmin(bx, cx)) - .5), x1 = (int)ceil(fmax(ax, fmax(bx, cx)) - .5), y0 = (int)floor(fmin(ay, fmin(by, cy)) - .5), y1 = (int)ceil(fmax(ay, fmax(by, cy)) - .5);
    if (x0 < 0) x0 = 0; if (y0 < 0) y0 = 0; if (x1 >= W) x1 = W - 1; if (y1 >= H) y1 = H - 1;
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
      double X = x + .5, Y = y + .5, u = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d, v = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d;
      if (u < -1e-7 || v < -1e-7 || u + v > 1 + 1e-7) continue;
      int i = y * W + x; tri[i] = k; b0[i] = (float)u; b1[i] = (float)v;
    }
  }
}

// ---- distancia euclídea (px) al téxel más cercano con sem = 1, y su índice (Felzenszwalb, filas y columnas en paralelo)
static void edt1(int n, const float *f, float *d, int *a, int *v, float *z) {
  int k = 0; v[0] = 0; z[0] = -1e20f; z[1] = 1e20f;
  for (int q = 1; q < n; q++) {
    float s = ((f[q] + (float)q * q) - (f[v[k]] + (float)v[k] * v[k])) / (2 * q - 2 * v[k]);
    while (s <= z[k]) { k--; s = ((f[q] + (float)q * q) - (f[v[k]] + (float)v[k] * v[k])) / (2 * q - 2 * v[k]); }
    k++; v[k] = q; z[k] = s; z[k + 1] = 1e20f;
  }
  k = 0;
  for (int q = 0; q < n; q++) { while (z[k + 1] < q) k++; d[q] = (float)(q - v[k]) * (q - v[k]) + f[v[k]]; a[q] = v[k]; }
}
void edt(int W, int H, const uint8_t *sem, float *dist, int32_t *idx) {
  float *g = malloc((size_t)W * H * 4); int32_t *iy = malloc((size_t)W * H * 4); int M = W > H ? W : H;
#pragma omp parallel
  {
    float *f = malloc(M * 4), *d = malloc(M * 4), *z = malloc((M + 1) * 4); int *a = malloc(M * 4), *v = malloc(M * 4);
#pragma omp for schedule(static)
    for (int x = 0; x < W; x++) { for (int y = 0; y < H; y++) f[y] = sem[(size_t)y * W + x] ? 0 : 1e10f; edt1(H, f, d, a, v, z); for (int y = 0; y < H; y++) { g[(size_t)y * W + x] = d[y]; iy[(size_t)y * W + x] = a[y]; } }
#pragma omp for schedule(static)
    for (int y = 0; y < H; y++) { edt1(W, g + (size_t)y * W, d, a, v, z); for (int x = 0; x < W; x++) { dist[(size_t)y * W + x] = sqrtf(d[x]); idx[(size_t)y * W + x] = iy[(size_t)y * W + a[x]] * W + a[x]; } }
    free(f); free(d); free(z); free(a); free(v);
  }
  free(g); free(iy);
}

// ---- ruido de valor 3D con interpolación quíntica, fbm en [-1, 1]
static inline float hs(int x, int y, int z, int s) { uint32_t h = (uint32_t)x * 73856093u ^ (uint32_t)y * 19349663u ^ (uint32_t)z * 83492791u ^ (uint32_t)s * 2654435761u; h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16; return (h & 0xFFFFFF) * (2.0f / 16777215.0f) - 1.0f; }
static float vn(float x, float y, float z, int s) {
  int i = (int)floorf(x), j = (int)floorf(y), k = (int)floorf(z); float u = x - i, v = y - j, w = z - k;
  u = u * u * u * (u * (u * 6 - 15) + 10); v = v * v * v * (v * (v * 6 - 15) + 10); w = w * w * w * (w * (w * 6 - 15) + 10);
  float a = 0; for (int e = 0; e < 8; e++) a += (e & 1 ? u : 1 - u) * (e & 2 ? v : 1 - v) * (e & 4 ? w : 1 - w) * hs(i + (e & 1), j + ((e >> 1) & 1), k + ((e >> 2) & 1), s); return a;
}
void ruido(int n, const float *P, float fx, float fy, float fz, int oct, int sem, float gan, float *out) {
#pragma omp parallel for schedule(static)
  for (int i = 0; i < n; i++) {
    float a = 1, t = 0, m = 0, f = 1, x = P[3 * i] * fx, y = P[3 * i + 1] * fy, z = P[3 * i + 2] * fz;
    for (int o = 0; o < oct; o++) { t += a * vn(x * f, y * f, z * f, sem + 101 * o); m += a; a *= gan; f *= 2.03f; }
    out[i] = t / m;
  }
}

// ---- oclusión: rayos cortos contra una malla de triángulos con rejilla uniforme
typedef struct { float x, y, z; } V;
static inline V sub(V a, V b) { V r = {a.x - b.x, a.y - b.y, a.z - b.z}; return r; }
static inline V cru(V a, V b) { V r = {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; return r; }
static inline float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
void oclusion(int nv, const float *P, const float *N, int nt, const int32_t *T, int nr, float largo, float h, float *ao) {
  const V *p = (const V *)P, *no = (const V *)N; V lo = {1e9f, 1e9f, 1e9f}, hi = {-1e9f, -1e9f, -1e9f};
  for (int i = 0; i < nt * 3; i++) { V a = p[T[i]]; lo.x = fminf(lo.x, a.x); lo.y = fminf(lo.y, a.y); lo.z = fminf(lo.z, a.z); hi.x = fmaxf(hi.x, a.x); hi.y = fmaxf(hi.y, a.y); hi.z = fmaxf(hi.z, a.z); }
  int nx = (int)((hi.x - lo.x) / h) + 1, ny = (int)((hi.y - lo.y) / h) + 1, nz = (int)((hi.z - lo.z) / h) + 1; size_t nc = (size_t)nx * ny * nz;
  int *s = calloc(nc + 1, 4), *it = 0, *pos = malloc((nc + 1) * 4);
  for (int pas = 0; pas < 2; pas++) {
    if (pas) { for (size_t i = 0; i < nc; i++) s[i + 1] += s[i]; it = malloc((size_t)s[nc] * 4 + 4); memcpy(pos, s, (nc + 1) * 4); }
    for (int t = 0; t < nt; t++) {
      V a = p[T[3 * t]], b = p[T[3 * t + 1]], c = p[T[3 * t + 2]];
      int x0 = (fminf(a.x, fminf(b.x, c.x)) - lo.x) / h, x1 = (fmaxf(a.x, fmaxf(b.x, c.x)) - lo.x) / h, y0 = (fminf(a.y, fminf(b.y, c.y)) - lo.y) / h, y1 = (fmaxf(a.y, fmaxf(b.y, c.y)) - lo.y) / h, z0 = (fminf(a.z, fminf(b.z, c.z)) - lo.z) / h, z1 = (fmaxf(a.z, fmaxf(b.z, c.z)) - lo.z) / h;
      for (int x = x0; x <= x1; x++) for (int y = y0; y <= y1; y++) for (int z = z0; z <= z1; z++) { size_t id = ((size_t)x * ny + y) * nz + z; if (!pas) s[id + 1]++; else it[pos[id]++] = t; }
    }
  }
#pragma omp parallel for schedule(dynamic, 256)
  for (int i = 0; i < nv; i++) {
    V n = no[i]; V e = fabsf(n.x) < .8f ? (V){1, 0, 0} : (V){0, 1, 0}; V t = cru(e, n); float l = sqrtf(dot(t, t)); t.x /= l; t.y /= l; t.z /= l; V b = cru(n, t);
    V o = {p[i].x + n.x * 8e-4f, p[i].y + n.y * 8e-4f, p[i].z + n.z * 8e-4f}; float sum = 0; float gi = hs(i, 7, 3, 1) * 3.14159f;
    for (int r = 0; r < nr; r++) {
      float u = (r + .5f) / nr, ph = gi + 2.399963f * r, ra = sqrtf(u), dz = sqrtf(1 - u), dx = ra * cosf(ph), dy = ra * sinf(ph);
      V d = {t.x * dx + b.x * dy + n.x * dz, t.y * dx + b.y * dy + n.y * dz, t.z * dx + b.z * dy + n.z * dz};
      float best = largo; int ux = -1, uy = 0, uz = 0;
      for (float q = 0; q < best + h; q += h * .5f) {
        int X = (int)floorf((o.x + d.x * q - lo.x) / h), Y = (int)floorf((o.y + d.y * q - lo.y) / h), Z = (int)floorf((o.z + d.z * q - lo.z) / h);
        if (X == ux && Y == uy && Z == uz) continue; ux = X; uy = Y; uz = Z; if (X < 0 || Y < 0 || Z < 0 || X >= nx || Y >= ny || Z >= nz) continue;
        size_t id = ((size_t)X * ny + Y) * nz + Z;
        for (int k = s[id]; k < s[id + 1]; k++) {
          const int32_t *m = T + 3 * it[k]; if (m[0] == i || m[1] == i || m[2] == i) continue; V a = p[m[0]], e1 = sub(p[m[1]], a), e2 = sub(p[m[2]], a), pv = cru(d, e2); float det = dot(e1, pv); if (fabsf(det) < 1e-14f) continue;
          V tv = sub(o, a); float inv = 1 / det, uu = dot(tv, pv) * inv; if (uu < 0 || uu > 1) continue; V qv = cru(tv, e1); float vv = dot(d, qv) * inv; if (vv < 0 || uu + vv > 1) continue; float tt = dot(e2, qv) * inv; if (tt > 1e-5f && tt < best) best = tt;
        }
      }
      if (best < largo) { float x = 1 - best / largo; sum += x; }
    }
    ao[i] = 1 - sum / nr;
  }
  free(s); free(it); free(pos);
}

// ---- distancia de cada punto a una polilínea (m) y recorrido a lo largo de ella; lado con signo
void polilinea(int n, const float *Q, int m, const double *L, float *dist, float *rec, float *lado) {
#pragma omp parallel for schedule(static)
  for (int i = 0; i < n; i++) {
    double bx = 1e18, s = 0, br = 0, bl = 0, x = Q[2 * i], y = Q[2 * i + 1];
    for (int k = 0; k + 1 < m; k++) {
      double ax = L[2 * k], ay = L[2 * k + 1], dx = L[2 * k + 2] - ax, dy = L[2 * k + 3] - ay, l2 = dx * dx + dy * dy, l = sqrt(l2), t = l2 > 0 ? ((x - ax) * dx + (y - ay) * dy) / l2 : 0; if (t < 0) t = 0; if (t > 1) t = 1;
      double ex = x - ax - t * dx, ey = y - ay - t * dy, d = ex * ex + ey * ey; if (d < bx) { bx = d; br = s + t * l; bl = dx * (y - ay) - dy * (x - ax); } s += l;
    }
    dist[i] = (float)sqrt(bx); rec[i] = (float)br; lado[i] = bl >= 0 ? 1.f : -1.f;
  }
}

// Battle de Barrio - simulador de tela propio (XPBD en subpasos pequeños, unidades físicas).
// gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC hs_tela_sim.c -o tela.so -lm   (lo compila hs_tela_sim.py)
//
// - estirado: aristas de trama y urdimbre + diagonales (cizalla), con rigidez en N/m
// - flexión: curvatura discreta en cada fila y columna, con momento máximo (la tela se quiebra en arista, no es goma)
// - cuerpo: malla de triángulos que se mueve; punto más cercano + normal interpolada, rozamiento de Coulomb
// - tela contra tela: repulsión entre vértices con tabla de celdas
// - sujeciones blandas (pretina, puños, gomas)
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <omp.h>

typedef struct { double x, y, z; } V;
static inline V vsub(V a, V b) { V r = {a.x - b.x, a.y - b.y, a.z - b.z}; return r; }
static inline V vadd(V a, V b) { V r = {a.x + b.x, a.y + b.y, a.z + b.z}; return r; }
static inline V vmul(V a, double s) { V r = {a.x * s, a.y * s, a.z * s}; return r; }
static inline V vmad(V a, V b, double s) { V r = {a.x + b.x * s, a.y + b.y * s, a.z + b.z * s}; return r; }
static inline double vdot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline double vlen(V a) { return sqrt(vdot(a, a)); }
static inline V vcross(V a, V b) { V r = {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; return r; }

typedef struct { int a, b; double L, k; } Muelle;
typedef struct { int a, b, c; double wa, wc, k, tope, k0; int id; } Flex;   // k0: curvatura de reposo (la arruga que la tela recuerda)

typedef struct {
  int n;
  V *x, *p, *v, *r;           // posición, anterior, velocidad, reposo
  double *w;                  // masa inversa
  V *nm; int nq; int *Q;      // normales y cuadros de la tela
  int ne, nf;
  Muelle *e; Flex *f;
  int nce, ncf; int *cse, *csf;   // comienzo de cada color
  int nb, nt; int *T;         // cuerpo
  V *b, *bn, *bp;             // cuerpo: posición, normal, posición del subpaso anterior
  int *vt_ini, *vt;           // triángulos por vértice del cuerpo
  int *cerca;                 // triángulo más cercano de cada vértice de tela (-1)
  double radio;               // radio de búsqueda
  int nl, ncl; Muelle *l; int *csl;   // ligas: largo máximo entre puntos lejanos de una misma fila o columna
  uint8_t *salta;             // subpasos que este vértice puede saltarse el choque con el cuerpo
  int np, cappares; int *pares; double *lim;   // pares cercanos tela-tela
} Ctx;

static int colorea_e(int n, int m, Muelle *q, int **cs) {
  uint64_t *u = calloc(n, 8); int *c = malloc(m * sizeof(int)); int nc = 0;
  for (int i = 0; i < m; i++) { uint64_t o = u[q[i].a] | u[q[i].b]; int k = 0; while (k < 63 && (o >> k) & 1) k++; c[i] = k; u[q[i].a] |= 1ull << k; u[q[i].b] |= 1ull << k; if (k + 1 > nc) nc = k + 1; }
  int *s = calloc(nc + 1, sizeof(int)); for (int i = 0; i < m; i++) s[c[i] + 1]++; for (int k = 0; k < nc; k++) s[k + 1] += s[k];
  int *pos = malloc(nc * sizeof(int)); memcpy(pos, s, nc * sizeof(int)); Muelle *o = malloc(m * sizeof(Muelle)); for (int i = 0; i < m; i++) o[pos[c[i]]++] = q[i];
  memcpy(q, o, m * sizeof(Muelle)); free(o); free(pos); free(c); free(u); *cs = s; return nc;
}
static int colorea_f(int n, int m, Flex *q, int **cs) {
  uint64_t *u = calloc(n, 8); int *c = malloc(m * sizeof(int)); int nc = 0;
  for (int i = 0; i < m; i++) { uint64_t o = u[q[i].a] | u[q[i].b] | u[q[i].c]; int k = 0; while (k < 63 && (o >> k) & 1) k++; c[i] = k; u[q[i].a] |= 1ull << k; u[q[i].b] |= 1ull << k; u[q[i].c] |= 1ull << k; if (k + 1 > nc) nc = k + 1; }
  int *s = calloc(nc + 1, sizeof(int)); for (int i = 0; i < m; i++) s[c[i] + 1]++; for (int k = 0; k < nc; k++) s[k + 1] += s[k];
  int *pos = malloc(nc * sizeof(int)); memcpy(pos, s, nc * sizeof(int)); Flex *o = malloc(m * sizeof(Flex)); for (int i = 0; i < m; i++) o[pos[c[i]]++] = q[i];
  memcpy(q, o, m * sizeof(Flex)); free(o); free(pos); free(c); free(u); *cs = s; return nc;
}

void *tela_crea(int n, const double *x, const double *rep, const double *masa,
                int ne, const int *ei, const double *eL, const double *ek,
                int nf, const int *fi, const double *fw, const double *fk, const double *ftope,
                int nl, const int *li, const double *lL,
                int nb, int nt, const int *T) {
  Ctx *c = calloc(1, sizeof(Ctx));
  c->n = n;
  c->x = malloc(n * sizeof(V)); c->p = malloc(n * sizeof(V)); c->v = calloc(n, sizeof(V)); c->r = malloc(n * sizeof(V)); c->w = malloc(n * 8);
  memcpy(c->x, x, n * sizeof(V)); memcpy(c->p, x, n * sizeof(V)); memcpy(c->r, rep, n * sizeof(V));
  for (int i = 0; i < n; i++) c->w[i] = masa[i] > 0 ? 1.0 / masa[i] : 0;
  c->ne = ne; c->e = malloc(ne * sizeof(Muelle));
  for (int i = 0; i < ne; i++) { Muelle m = {ei[2 * i], ei[2 * i + 1], eL[i], ek[i]}; c->e[i] = m; }
  c->nf = nf; c->f = malloc(nf * sizeof(Flex));
  for (int i = 0; i < nf; i++) { Flex m = {fi[3 * i], fi[3 * i + 1], fi[3 * i + 2], fw[2 * i], fw[2 * i + 1], fk[i], ftope[i], 0, i}; c->f[i] = m; }
  c->nce = colorea_e(n, ne, c->e, &c->cse); c->ncf = colorea_f(n, nf, c->f, &c->csf);
  c->nl = nl; c->l = malloc((nl + 1) * sizeof(Muelle));
  for (int i = 0; i < nl; i++) { Muelle m = {li[2 * i], li[2 * i + 1], lL[i], 1e9}; c->l[i] = m; }
  c->ncl = colorea_e(n, nl, c->l, &c->csl);
  c->salta = calloc(n, 1); c->cappares = 0; c->pares = 0; c->lim = 0; c->np = 0;
  c->nb = nb; c->nt = nt; c->T = malloc(nt * 3 * sizeof(int)); memcpy(c->T, T, nt * 3 * sizeof(int));
  c->b = malloc(nb * sizeof(V)); c->bn = malloc(nb * sizeof(V)); c->bp = malloc(nb * sizeof(V));
  c->vt_ini = calloc(nb + 1, sizeof(int)); c->vt = malloc(nt * 3 * sizeof(int));
  for (int i = 0; i < nt * 3; i++) c->vt_ini[T[i] + 1]++;
  for (int i = 0; i < nb; i++) c->vt_ini[i + 1] += c->vt_ini[i];
  int *pos = malloc(nb * sizeof(int)); memcpy(pos, c->vt_ini, nb * sizeof(int));
  for (int t = 0; t < nt; t++) for (int k = 0; k < 3; k++) c->vt[pos[T[3 * t + k]]++] = t;
  free(pos);
  c->cerca = malloc(n * sizeof(int)); for (int i = 0; i < n; i++) c->cerca[i] = -1;
  c->radio = 0.045; c->nm = calloc(n, sizeof(V)); c->nq = 0; c->Q = 0;
  return c;
}
// memoria de arrugas: cuadros de la tela (para orientar la curvatura) y curvatura de reposo de cada terna
void tela_memoria(void *q, int nq, const int *Q, const double *k0) {
  Ctx *c = q; free(c->Q); c->nq = nq; c->Q = malloc(nq * 4 * sizeof(int)); memcpy(c->Q, Q, nq * 4 * sizeof(int));
  for (int i = 0; i < c->nf; i++) c->f[i].k0 = k0[c->f[i].id];
}
static void normales_tela(Ctx *c) {
  memset(c->nm, 0, c->n * sizeof(V));
  for (int i = 0; i < c->nq; i++) { int *k = c->Q + 4 * i; V m = vcross(vsub(c->x[k[2]], c->x[k[0]]), vsub(c->x[k[3]], c->x[k[1]])); for (int j = 0; j < 4; j++) c->nm[k[j]] = vadd(c->nm[k[j]], m); }
  for (int i = 0; i < c->n; i++) { double l = vlen(c->nm[i]); c->nm[i] = vmul(c->nm[i], 1.0 / (l > 1e-14 ? l : 1)); }
}
// plasticidad: lo que se dobla más de `fluencia` (1/m) deja marca; `ritmo` por llamada
void tela_plastico(void *q, double fluencia, double ritmo, double tope) {
  Ctx *c = q; normales_tela(c);
  for (int i = 0; i < c->nf; i++) {
    Flex *f = c->f + i; V d = vsub(vadd(vmul(c->x[f->a], f->wa), vmul(c->x[f->c], f->wc)), vmul(c->x[f->b], f->wa + f->wc));
    double k = vdot(d, c->nm[f->b]), e = k - f->k0; if (fabs(e) > fluencia) f->k0 += ritmo * (e - (e > 0 ? fluencia : -fluencia));
    if (f->k0 > tope) f->k0 = tope; if (f->k0 < -tope) f->k0 = -tope;
  }
}
void tela_curvatura(void *q, double *k) {              // curvatura actual de cada terna, en el orden de entrada
  Ctx *c = q; normales_tela(c);
  for (int i = 0; i < c->nf; i++) { Flex *f = c->f + i; V d = vsub(vadd(vmul(c->x[f->a], f->wa), vmul(c->x[f->c], f->wc)), vmul(c->x[f->b], f->wa + f->wc)); k[f->id] = vdot(d, c->nm[f->b]); }
}
void tela_libera(void *q) { Ctx *c = q; free(c->x); free(c->p); free(c->v); free(c->r); free(c->w); free(c->e); free(c->f); free(c->cse); free(c->csf); free(c->T); free(c->b); free(c->bn); free(c->bp); free(c->vt_ini); free(c->vt); free(c->cerca); free(c->l); free(c->csl); free(c->nm); free(c->Q); free(c->salta); free(c->pares); free(c->lim); free(c); }
void tela_lee(void *q, double *x) { Ctx *c = q; memcpy(x, c->x, c->n * sizeof(V)); }

// punto más cercano de un triángulo (Ericson); baricéntricas en u
static double cercano(V p, V a, V b, V c, double *u) {
  V ab = vsub(b, a), ac = vsub(c, a), ap = vsub(p, a);
  double d1 = vdot(ab, ap), d2 = vdot(ac, ap);
  if (d1 <= 0 && d2 <= 0) { u[0] = 1; u[1] = u[2] = 0; goto fin; }
  V bp = vsub(p, b); double d3 = vdot(ab, bp), d4 = vdot(ac, bp);
  if (d3 >= 0 && d4 <= d3) { u[1] = 1; u[0] = u[2] = 0; goto fin; }
  double vc = d1 * d4 - d3 * d2;
  if (vc <= 0 && d1 >= 0 && d3 <= 0) { double v = d1 / (d1 - d3); u[0] = 1 - v; u[1] = v; u[2] = 0; goto fin; }
  V cp = vsub(p, c); double d5 = vdot(ab, cp), d6 = vdot(ac, cp);
  if (d6 >= 0 && d5 <= d6) { u[2] = 1; u[0] = u[1] = 0; goto fin; }
  double vb = d5 * d2 - d1 * d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) { double w = d2 / (d2 - d6); u[0] = 1 - w; u[1] = 0; u[2] = w; goto fin; }
  double va = d3 * d6 - d5 * d4;
  if (va <= 0 && (d4 - d3) >= 0 && (d5 - d6) >= 0) { double w = (d4 - d3) / ((d4 - d3) + (d5 - d6)); u[0] = 0; u[1] = 1 - w; u[2] = w; goto fin; }
  { double den = 1.0 / (va + vb + vc); u[1] = vb * den; u[2] = vc * den; u[0] = 1 - u[1] - u[2]; }
fin:;
  V q = {a.x * u[0] + b.x * u[1] + c.x * u[2], a.y * u[0] + b.y * u[1] + c.y * u[2], a.z * u[0] + b.z * u[1] + c.z * u[2]};
  V d = vsub(p, q); return vdot(d, d);
}

static void normales(Ctx *c) {
  memset(c->bn, 0, c->nb * sizeof(V));
  for (int t = 0; t < c->nt; t++) { int *k = c->T + 3 * t; V n = vcross(vsub(c->b[k[1]], c->b[k[0]]), vsub(c->b[k[2]], c->b[k[0]])); for (int j = 0; j < 3; j++) c->bn[k[j]] = vadd(c->bn[k[j]], n); }
  for (int i = 0; i < c->nb; i++) { double l = vlen(c->bn[i]); c->bn[i] = vmul(c->bn[i], 1.0 / (l > 1e-12 ? l : 1)); }
}

// búsqueda completa: tabla de celdas de triángulos (una vez por fotograma)
static void busca(Ctx *c) {
  double h = c->radio; V lo = {1e9, 1e9, 1e9}, hi = {-1e9, -1e9, -1e9};
  for (int i = 0; i < c->nb; i++) { V p = c->b[i]; if (p.x < lo.x) lo.x = p.x; if (p.y < lo.y) lo.y = p.y; if (p.z < lo.z) lo.z = p.z; if (p.x > hi.x) hi.x = p.x; if (p.y > hi.y) hi.y = p.y; if (p.z > hi.z) hi.z = p.z; }
  int nx = (int)((hi.x - lo.x) / h) + 1, ny = (int)((hi.y - lo.y) / h) + 1, nz = (int)((hi.z - lo.z) / h) + 1; int nc = nx * ny * nz;
  int *s = calloc(nc + 1, sizeof(int)), *pos = malloc((nc + 1) * sizeof(int)), *it = 0;
  for (int pas = 0; pas < 2; pas++) {
    if (pas) { for (int i = 0; i < nc; i++) s[i + 1] += s[i]; it = malloc((s[nc] + 1) * sizeof(int)); memcpy(pos, s, (nc + 1) * sizeof(int)); }
    for (int t = 0; t < c->nt; t++) {
      int *k = c->T + 3 * t; V a = c->b[k[0]], b = c->b[k[1]], d = c->b[k[2]];
      int x0 = (int)((fmin(a.x, fmin(b.x, d.x)) - lo.x) / h), x1 = (int)((fmax(a.x, fmax(b.x, d.x)) - lo.x) / h);
      int y0 = (int)((fmin(a.y, fmin(b.y, d.y)) - lo.y) / h), y1 = (int)((fmax(a.y, fmax(b.y, d.y)) - lo.y) / h);
      int z0 = (int)((fmin(a.z, fmin(b.z, d.z)) - lo.z) / h), z1 = (int)((fmax(a.z, fmax(b.z, d.z)) - lo.z) / h);
      for (int x = x0; x <= x1; x++) for (int y = y0; y <= y1; y++) for (int z = z0; z <= z1; z++) { int id = (x * ny + y) * nz + z; if (!pas) s[id + 1]++; else it[pos[id]++] = t; }
    }
  }
#pragma omp parallel for schedule(dynamic, 512)
  for (int i = 0; i < c->n; i++) {
    V p = c->x[i]; double best = h * h; int bt = -1; double u[3];
    int X = (int)floor((p.x - lo.x) / h), Y = (int)floor((p.y - lo.y) / h), Z = (int)floor((p.z - lo.z) / h);
    for (int x = X - 1; x <= X + 1; x++) { if (x < 0 || x >= nx) continue;
      for (int y = Y - 1; y <= Y + 1; y++) { if (y < 0 || y >= ny) continue;
        for (int z = Z - 1; z <= Z + 1; z++) { if (z < 0 || z >= nz) continue;
          int id = (x * ny + y) * nz + z;
          for (int q = s[id]; q < s[id + 1]; q++) { int *k = c->T + 3 * it[q]; double d = cercano(p, c->b[k[0]], c->b[k[1]], c->b[k[2]], u); if (d < best) { best = d; bt = it[q]; } }
        } } }
    c->cerca[i] = bt;
  }
  free(s); free(it); free(pos);
}

static void choque_cuerpo(Ctx *c, double grosor, double roz, double dmax) {
#pragma omp parallel for schedule(static)
  for (int i = 0; i < c->n; i++) {
    int t = c->cerca[i]; if (t < 0 || c->w[i] == 0) continue;
    if (c->salta[i]) { c->salta[i]--; continue; }
    V p = c->x[i]; double u[3], ub[3]; int *k = c->T + 3 * t; double best = cercano(p, c->b[k[0]], c->b[k[1]], c->b[k[2]], ub); int bt = t;
    if (ub[0] < 1e-6 || ub[1] < 1e-6 || ub[2] < 1e-6)       // en un borde del triángulo: mirar los vecinos
      for (int j = 0; j < 3; j++) for (int q = c->vt_ini[k[j]]; q < c->vt_ini[k[j] + 1]; q++) { int s = c->vt[q]; if (s == t) continue; int *m = c->T + 3 * s; double d = cercano(p, c->b[m[0]], c->b[m[1]], c->b[m[2]], u); if (d < best) { best = d; bt = s; ub[0] = u[0]; ub[1] = u[1]; ub[2] = u[2]; } }
    c->cerca[i] = bt; k = c->T + 3 * bt;
    double lej = sqrt(best);
    if (lej > grosor + 2 * dmax) { double m = (lej - grosor) / dmax - 1; V d = vsub(p, c->b[k[0]]); if (vdot(d, c->bn[k[0]]) > 0) { c->salta[i] = m > 12 ? 12 : (uint8_t)m; continue; } }
    V q = {0, 0, 0}, n = q, qp = q;
    for (int j = 0; j < 3; j++) { q = vmad(q, c->b[k[j]], ub[j]); n = vmad(n, c->bn[k[j]], ub[j]); qp = vmad(qp, c->bp[k[j]], ub[j]); }
    double l = vlen(n); n = vmul(n, 1.0 / (l > 1e-9 ? l : 1));
    V d = vsub(p, q); double s = vdot(d, n);
    if (s < grosor && best < 0.0016) {
      double em = grosor - s; p = vmad(p, n, em);
      V mv = vsub(vsub(p, c->p[i]), vsub(q, qp)); V mt = vmad(mv, n, -vdot(mv, n)); double lt = vlen(mt);
      if (lt > 1e-12) { double f = roz * em / lt; if (f > 1) f = 1; p = vmad(p, mt, -f); }
      c->x[i] = p;
    }
  }
}

static inline uint32_t hsh(int x, int y, int z) { return ((uint32_t)x * 73856093u) ^ ((uint32_t)y * 19349663u) ^ ((uint32_t)z * 83492791u); }
// pares de vértices que pueden tocarse en los próximos subpasos (distancia < d + margen y lejos en el patrón)
static void busca_pares(Ctx *c, double d, double margen) {
  double h = d + margen; int n = c->n; uint32_t H = 1; while (H < (uint32_t)n * 2) H <<= 1; uint32_t M = H - 1;
  int *cab = calloc(H + 1, sizeof(int)), *lis = malloc(n * sizeof(int)); uint32_t *cl = malloc(n * 4);
  for (int i = 0; i < n; i++) { cl[i] = hsh((int)floor(c->x[i].x / h), (int)floor(c->x[i].y / h), (int)floor(c->x[i].z / h)) & M; cab[cl[i]]++; }
  for (uint32_t k = 0, s = 0; k < H; k++) { s += cab[k]; cab[k] = s; }
  cab[H] = n;
  for (int i = n - 1; i >= 0; i--) lis[--cab[cl[i]]] = i;
  c->np = 0;
  for (int i = 0; i < n; i++) {
    V p = c->x[i]; int X = (int)floor(p.x / h), Y = (int)floor(p.y / h), Z = (int)floor(p.z / h); uint32_t vis[27]; int nv = 0;
    for (int a = X - 1; a <= X + 1; a++) for (int b = Y - 1; b <= Y + 1; b++) for (int e = Z - 1; e <= Z + 1; e++) {
      uint32_t k = hsh(a, b, e) & M; int rep = 0; for (int q = 0; q < nv; q++) rep |= vis[q] == k; if (rep) continue; vis[nv++] = k;
      for (int q = cab[k]; q < cab[k + 1]; q++) {
        int j = lis[q]; if (j <= i) continue; V dd = vsub(p, c->x[j]); if (vdot(dd, dd) >= h * h) continue;
        double lr = vlen(vsub(c->r[i], c->r[j])) * 0.8; double lim = lr < d ? lr : d; if (lr < d * 1.6) continue;
        if (c->np >= c->cappares) { c->cappares = c->cappares ? c->cappares * 2 : 65536; c->pares = realloc(c->pares, c->cappares * 2 * sizeof(int)); c->lim = realloc(c->lim, c->cappares * 8); }
        c->pares[2 * c->np] = i; c->pares[2 * c->np + 1] = j; c->lim[c->np++] = lim;
      }
    }
  }
  free(cab); free(lis); free(cl);
}
static void choque_tela(Ctx *c, double roz) {
  for (int k = 0; k < c->np; k++) {
    int i = c->pares[2 * k], j = c->pares[2 * k + 1]; double W = c->w[i] + c->w[j]; if (W == 0) continue;
    V dd = vsub(c->x[i], c->x[j]); double l2 = vdot(dd, dd), lim = c->lim[k]; if (l2 >= lim * lim || l2 < 1e-16) continue;
    double l = sqrt(l2), em = (lim - l) * 0.9; V n = vmul(dd, 1 / l); c->x[i] = vmad(c->x[i], n, em * c->w[i] / W); c->x[j] = vmad(c->x[j], n, -em * c->w[j] / W);
    V mv = vsub(vsub(c->x[i], c->p[i]), vsub(c->x[j], c->p[j])); V mt = vmad(mv, n, -vdot(mv, n)); double lt = vlen(mt);
    if (lt > 1e-12) { double f = roz * em / lt; if (f > 0.5) f = 0.5; c->x[i] = vmad(c->x[i], mt, -f * c->w[i] / W); c->x[j] = vmad(c->x[j], mt, f * c->w[j] / W); }
  }
}

// un fotograma: el cuerpo va de B0 a B1 y las sujeciones de S0 a S1 en `sub` subpasos
void tela_paso(void *q, const double *B0, const double *B1, const double *S0, const double *S1, const double *sw,
               double dt, int sub, int iter, double grosor, double roz, double amort, double dself, double grav, int hilos) {
  Ctx *c = q; omp_set_num_threads(hilos); double h = dt / sub, ih2 = 1.0 / (h * h);
  const V *b0 = (const V *)B0, *b1 = (const V *)B1, *s0 = (const V *)S0, *s1 = (const V *)S1; int n = c->n;
  for (int s = 0; s < sub; s++) {
    double t0 = (double)s / sub, t1 = (double)(s + 1) / sub;
    for (int i = 0; i < c->nb; i++) { c->bp[i] = vadd(vmul(b0[i], 1 - t0), vmul(b1[i], t0)); c->b[i] = vadd(vmul(b0[i], 1 - t1), vmul(b1[i], t1)); }
    normales(c);
    if (s == 0 || s == sub / 2) { busca(c); memset(c->salta, 0, n); }
    if (c->nq && s % 4 == 0) normales_tela(c);
    double am = exp(-amort * h), vmax = 3.0;
#pragma omp parallel for schedule(static)
    for (int i = 0; i < n; i++) {
      c->p[i] = c->x[i]; if (c->w[i] == 0) continue;
      c->v[i] = vmul(c->v[i], am); c->v[i].z -= grav * h; c->x[i] = vmad(c->x[i], c->v[i], h);
    }
    for (int it = 0; it < iter; it++) {
      for (int k = 0; k < c->ncf; k++) {
#pragma omp parallel for schedule(static)
        for (int i = c->csf[k]; i < c->csf[k + 1]; i++) {
          Flex *f = c->f + i; double wb = f->wa + f->wc; V d = vsub(vadd(vmul(c->x[f->a], f->wa), vmul(c->x[f->c], f->wc)), vmul(c->x[f->b], wb)); if (f->k0 != 0) d = vmad(d, c->nm[f->b], -f->k0);
          double C = vlen(d); if (C < 1e-10) continue;
          double W = c->w[f->a] * f->wa * f->wa + c->w[f->c] * f->wc * f->wc + c->w[f->b] * wb * wb; if (W == 0) continue;
          double al = ih2 / f->k; double la = -C / (W + al); double lm = f->k * f->tope / ih2; if (la < -lm) la = -lm;
          double g = la / C; c->x[f->a] = vmad(c->x[f->a], d, g * c->w[f->a] * f->wa); c->x[f->c] = vmad(c->x[f->c], d, g * c->w[f->c] * f->wc); c->x[f->b] = vmad(c->x[f->b], d, -g * c->w[f->b] * wb);
        }
      }
      for (int k = 0; k < c->nce; k++) {
#pragma omp parallel for schedule(static)
        for (int i = c->cse[k]; i < c->cse[k + 1]; i++) {
          Muelle *e = c->e + i; double W = c->w[e->a] + c->w[e->b]; if (W == 0) continue; V d = vsub(c->x[e->a], c->x[e->b]); double l = vlen(d); if (l < 1e-12) continue;
          double la = -(l - e->L) / (W + ih2 / e->k); double g = la / l; c->x[e->a] = vmad(c->x[e->a], d, g * c->w[e->a]); c->x[e->b] = vmad(c->x[e->b], d, -g * c->w[e->b]);
        }
      }
    }
    for (int k = 0; k < c->ncl; k++) {
#pragma omp parallel for schedule(static)
      for (int i = c->csl[k]; i < c->csl[k + 1]; i++) {
        Muelle *e = c->l + i; double W = c->w[e->a] + c->w[e->b]; if (W == 0) continue; V d = vsub(c->x[e->a], c->x[e->b]); double l2 = vdot(d, d); if (l2 <= e->L * e->L) continue;
        double l = sqrt(l2), g = -(l - e->L) / (W * l); c->x[e->a] = vmad(c->x[e->a], d, g * c->w[e->a]); c->x[e->b] = vmad(c->x[e->b], d, -g * c->w[e->b]);
      }
    }
#pragma omp parallel for schedule(static)
    for (int i = 0; i < n; i++) if (sw[i] > 0) { V g = vadd(vmul(s0[i], 1 - t1), vmul(s1[i], t1)); if (sw[i] >= 1) c->x[i] = g; else c->x[i] = vmad(c->x[i], vsub(g, c->x[i]), sw[i]); }
    if (dself > 0) { if (s % 8 == 0) busca_pares(c, dself, 0.003); choque_tela(c, 0.2); }
    choque_cuerpo(c, grosor, roz, vmax * h);
#pragma omp parallel for schedule(static)
    for (int i = 0; i < n; i++) { V v = vmul(vsub(c->x[i], c->p[i]), 1.0 / h); double l = vlen(v); if (l > vmax) v = vmul(v, vmax / l); c->v[i] = v; }
  }
}

"""Los tres coches: forma y dibujo (juntas, lunas, faros...). Diseños inventados: no siguen a ningún modelo real."""
import numpy as np

from .forma import Curva, Turismo, aleron, estampado, estampado_cola, nervios_techo, paragolpes_d, paragolpes_t, paso, smax
from .plano import Alto, Aro, Lado, Plancha, redondea, suave, une


def espejo(P):
    """Refleja en x una curva dibujada en una vista con x (o u) en la primera coordenada, con el sentido invertido."""
    P = np.asarray(P, float)[::-1].copy()
    P[:, 0] *= -1
    return P


def simetrico(media):
    """Polígono simétrico a partir de su mitad derecha (x ≥ 0), que empieza y acaba en el eje."""
    return une(media, espejo(media))


def arco(c, r, a0, a1, n=24):
    t = np.radians(np.linspace(a0, a1, n))
    return np.stack([c[0] + r * np.cos(t), c[1] + r * np.sin(t)], 1)


def oblicua(c, y0, y1):
    """Trozo de una curva y → z entre y0 e y1."""
    ys = np.concatenate([[y0], c[(c[:, 0] > y0 + 1e-4) & (c[:, 0] < y1 - 1e-4), 0], [y1]])
    return np.stack([ys, np.interp(ys, c[:, 0], c[:, 1])], 1)


class Dibujo:
    """Regiones de la carrocería, de más a menos prioridad: cada una un contorno cerrado de la mitad izquierda en su vista. Se
    pueden solapar: manda la primera."""

    def __init__(self, s):
        self.s, self.r = s, []

    def __call__(self, n, vista, poli, color="pintura"):
        self.r.append(dict(n=n, v=vista, p=np.asarray(poli, float), c=color))

    def curva(self, vista, pts, destino, paso=0.012):
        """Curva dibujada en una vista, vista desde otra."""
        P = np.asarray(pts, float)
        t = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        q = np.linspace(0, t[-1], max(2, int(t[-1] / paso) + 1))
        q = np.unique(np.concatenate([q, t]))
        P = np.stack([np.interp(q, t, P[:, 0]), np.interp(q, t, P[:, 1])], 1)
        return self.s.vistas[destino].uv(self.s.vistas[vista].a3d(self.s, P))

    def corte(self, n, vista, pts, hacia, color="pintura", antes=0.0, despues=0.0):
        """Región que empieza en una curva y sigue sin fin hacia un lado ('arriba', 'abajo', 'atras'). antes y despues alargan la
        curva en recto por cada punta, para que pise a su vecina."""
        P = np.asarray(pts, float)
        eje = 1 if hacia == "atras" else 0
        if antes:
            q = P[0].copy(); q[eje] -= antes
            P = np.vstack([q, P])
        if despues:
            q = P[-1].copy(); q[eje] += despues
            P = np.vstack([P, q])
        a, b = P[0], P[-1]
        if hacia == "atras":
            cola = [(b[0], 4.0), (4.0, 4.0), (4.0, a[1])]
        else:
            v = 4.0 if hacia == "arriba" else -2.0
            cola = [(b[0], v), (a[0], v)]
        self(n, vista, une(P, cola), color)

    def punto(self, vista, uv, destino):
        P = self.s.vistas[vista].a3d(self.s, np.array([uv], float))
        return self.s.vistas[destino].uv(P)[0]


def dibuja(s, c):
    """Reparte la carrocería en paneles. c: curvas del coche, cada una en la vista donde se dibuja (metros)."""
    s.vistas = dict(lado=Lado(), sesgo=Lado(22), planta=Alto(), frente=Aro(s.aro_d[0], s.aro_d[1], s.aro_d[1], -1), cola=Aro(s.aro_t[0], s.aro_t[1], s.aro_t[1], 1),
                    luna=Plancha(*s.v_luna), luneta=Plancha(*s.v_luneta))
    ed, et, rr, ra = s.eje_d, s.eje_t, s.rueda_r, s.paso_rueda
    d = Dibujo(s)
    ciego, reviste = c.get("ciego", False), c.get("reviste", 0.0)
    # ---- borde de abajo de la chapa y pasos de rueda
    yy = np.linspace(ed - 0.68, et + 0.70, 60)
    d.corte("paso_bajo", "sesgo", d.curva("lado", np.stack([yy, s.bajo(yy) + 0.020], 1), "sesgo"), "abajo", "hueco")
    uu = np.linspace(0, 1.75, 40)
    for v, q in (("frente", c["bajo_d"]), ("cola", c["bajo_t"])):
        d.corte("paso_bajo", v, np.stack([uu, np.interp(uu, [0, 0.7, 1.1, 1.75], q)], 1), "abajo", "hueco")
    d("paso_d", "lado", arco((ed, rr), ra, -22, 202, 44), "hueco")
    d("paso_t", "lado", arco((et, rr), ra, -22, 202, 44), "hueco")
    if reviste:                                               # aletines de plástico
        d("reviste", "lado", arco((ed, rr), ra + reviste, -30, 210, 44), "negro")
        d("reviste", "lado", arco((et, rr), ra + reviste, -30, 210, 44), "negro")
    # ---- lunas laterales, con su cerco de goma
    techo_v, bajo_v = suave(c["ven_techo"], 40), suave(c["ven_bajo"], 12)
    (a0, a1), (b0, b1) = c["ven_d"]
    d("luna_dd", "lado", redondea(une(oblicua(bajo_v, a0, a1), oblicua(techo_v, b0, b1)[::-1]), 0.022), "vidrio")
    if not ciego:
        (a0, a1), (b0, b1) = c["ven_t"]
        d("luna_dt", "lado", redondea(une(oblicua(bajo_v, a0, a1), oblicua(techo_v, b0, b1)[::-1]), 0.022), "vidrio")
    (a0, a1), (b0, b1) = c["cerco"]
    d("cerco", "lado", redondea(une(oblicua(bajo_v, a0, a1) - [0, 0.015], oblicua(techo_v, b0, b1)[::-1] + [0, 0.015]), 0.02), "negro")
    # ---- puertas
    zp, mont = c["puerta_z"], suave(c["montante_b"], 10)
    d("puerta_d", "lado", redondea(une([(c["puerta_d"][0][0] + 0.005, zp)], suave(c["puerta_d"], 14), suave(c["puerta_d_alto"], 18), mont), 0.03))
    if "arco_t" in c and c["arco_t"]:
        fin = une(arco((et, rr), ra + c["arco_t"][0], c["arco_t"][1], c["arco_t"][2], 12), [(c["arco_t"][3], zp)])
    else:
        fin = np.array([(c["puerta_t"][-1][0], zp)])
    d("puerta_t", "lado", redondea(une(mont[::-1], suave(c["puerta_t_alto"], 40), suave(c["puerta_t"], 8), fin), 0.03))
    for n, q in c.get("mas_lado", {}).items():
        d(n, "lado", np.array(q), "negro")
    # ---- capó, faros, parabrisas y techo: vistos en su sitio y desde el costado
    lcapo = suave(c["capo"], 90)
    ym = c["capo_morro"]
    d("capo", "planta", redondea(une([(0, ym)], lcapo, suave(c["capo_tras"], 10)), {90: 0.03, 91: 0.03}))
    esq = (lcapo[-1, 0] - 0.008, c["capo_tras"][0][1] - 0.015)
    d.corte("capo", "sesgo", d.curva("planta", une(lcapo[lcapo[:, 1] > ym + 0.185], [esq]), "sesgo"), "arriba")
    d.corte("capo", "frente", d.curva("planta", une([(0, ym)], lcapo[lcapo[:, 1] < ym + 0.85]), "frente"), "arriba", despues=0.4)
    faro = une(suave(c["faro_abajo"], 16), suave(c["faro_arriba"], 8), [(c["faro_abajo"][0][0], c["faro_arriba"][-1][1])])
    d("faro", "frente", redondea(faro, {0: 0.02, 15: 0.02, 16: 0.02}), "optica")
    lluna = suave(c["luna_lado"], 16)
    d("parabrisas", "luna", redondea(une(suave(c["luna_abajo"], 9), lluna, suave(c["luna_arriba"], 7)), {8: 0.03, 23: 0.012, 24: 0.012}), "vidrio")
    d.corte("parabrisas", "sesgo", d.curva("luna", une(lluna, [c["luna_arriba"][0]]), "sesgo"), "arriba", "vidrio", despues=0.02)
    q = d.punto("luna", lluna[0], "planta")
    lbase = suave([esq, ((esq[0] * 0.75 + q[0] * 0.25), esq[1] + 0.020 if q[1] > esq[1] + 0.03 else (esq[1] + q[1]) / 2), q], 6)
    yv = c["capo_tras"][-1][1] - 0.05
    d("vierteaguas", "planta", une([(0, yv), (0.62, esq[1] - 0.115)], lbase, [(0.55, q[1] + 0.03), (0, yv + 0.38)]), "negro")
    d.corte("vierteaguas", "sesgo", d.curva("planta", lbase, "sesgo"), "arriba", "negro", antes=0.03, despues=0.03)
    q = d.punto("luna", lluna[-1] * [0.98, 1] + [0, 0.012], "planta")
    ltecho, laleron = suave([q, *c["techo"]], 24), suave([c["techo"][-1], *c["aleron"]], 6)
    ya = c["techo"][-1][1]
    d("techo", "planta", une([(0, q[1] - 0.17), (q[0] + 0.01, q[1] - 0.17)], ltecho, suave([(0.25, ya + 0.022), (0, ya + 0.030)], 6)))
    d.corte("techo", "sesgo", d.curva("planta", une(ltecho, laleron), "sesgo"), "arriba", antes=0.10, despues=0.2)
    xx = laleron[-1, 0] * np.sin(np.linspace(np.pi / 2, 0, 14)) if ciego else np.linspace(laleron[-1, 0], 0, 14)      # en la caja, más puntos en la esquina
    lborde = np.stack([xx, c["borde"](xx)], 1)
    lborde[0] = laleron[-1]
    d("aleron", "planta", une([(0, ya - 0.05), (0.4, ya - 0.05)], laleron, lborde))
    d.corte("aleron", "cola", d.curva("planta", lborde[::-1], "cola"), "arriba", despues=0.2)
    # ---- cola
    zb = c["porton_z"]
    lporton = suave([*c["porton"], tuple(d.punto("planta", laleron[-1], "cola"))], 20)
    if ciego:
        d("paso_c", "cola", [(0, zb - 0.02), (0.0030, zb - 0.02), (0.0030, 3), (0, 3)], "hueco")
    else:
        d("luneta", "luneta", redondea(une(*[suave(t, 7) for t in c["luneta"]]), {6: 0.04, 7: 0.02, 13: 0.03, 14: 0.03}), "vidrio")
    d("porton", "cola", redondea(une([(0, zb), (lporton[0, 0] - 0.017, zb + 0.004)], lporton, [(0.46, 2.6), (0, 2.6)]), {1: 0.03}))
    d.corte("porton", "sesgo", d.curva("cola", une([(lporton[0, 0], zb - 0.10)], lporton), "sesgo"), "atras", despues=0.2)
    d("piloto", "cola", redondea(une(*[suave(t, 11) for t in c["piloto"]]), {10: 0.02, 11: 0.02}), "rojo")
    d("reflectante", "cola", redondea(c["reflectante"], 0.008), "rojo")
    if "difusor" in c:
        d("difusor", "cola", redondea(c["difusor"], {2: 0.03}), "negro")
    # ---- paragolpes, aletas y lo demás del costado
    for n in ("rejilla", "toma", "antiniebla"):
        if n in c:
            d(n, "frente", redondea(c[n][0], c[n][1]), "negro")
    laleta = suave(c["aleta"], 20)
    lf = d.curva("lado", laleta, "frente")                    # antes que el labio: si no, el plástico del paragolpes seguiría por debajo de la aleta
    d("aleta", "frente", une([(lf[0, 0], -2)], lf, [(lf[-1, 0], 4), (4, 4), (4, -2)]))
    if "labio_d" in c:                                        # bajos de los paragolpes, de plástico
        d.corte("labio_d", "frente", np.array(c["labio_d"]), "abajo", "negro")
        d.corte("labio_t", "cola", np.array(c["labio_t"]), "abajo", "negro")
    la = d.curva("lado", laleta, "sesgo")
    ypu = c["puerta_d"][0][0] + 0.025
    if "faldon" in c:
        d.corte("faldon", "sesgo", d.curva("lado", [(la[0, 0] - 0.2, c["faldon"]), (et + 0.1, c["faldon"])], "sesgo"), "abajo", "negro")
    d("aleta", "sesgo", une([(la[0, 0], -2)], la, [(la[-1, 0], 4), (ypu, 4), (ypu, -2)]))
    lp = c["junta_t"]
    lc = d.curva("lado", lp, "cola")
    fin = (lporton[0, 0] - 0.02, zb + 0.022)                   # el mismo final en las dos vistas: si no, asoma una astilla
    d("paragolpes_t", "cola", une([(0, -2), (lc[0, 0], -2)], lc, [fin, (0, fin[1])]))
    ls_ = d.curva("cola", une(lc, [fin]), "sesgo")
    d("paragolpes_t", "sesgo", une([(ls_[0, 0], -2)], ls_, [(4, ls_[-1, 1]), (4, -2)]))
    d("lateral", "sesgo", [(ypu - 0.175, -2), (4, -2), (4, 4), (ypu - 0.175, 4)])
    d("paragolpes_d", "frente", [(0, -2), (4, -2), (4, 4), (0, 4)])
    s.regiones = d.r
    s.guias = canto_repisa(s, *c["repisa"]) + ([] if ciego else canto_labio(s)) + (canto_repisa(s, *c["repisa_d"], "frente", 0.03) if "repisa_d" in c else [])
    lun = ["luna_dd"] + ([] if ciego else ["luna_dt"])
    pr = lambda *q: [("reviste", a) for a in q]
    s.particiones = dict(
        costado=dict(vista="sesgo", propias=["puerta_d", "puerta_t", *lun, "aleta", "lateral", *(["faldon"] if "faldon" in c else []), *c.get("mas_lado", {})],
                     ajenas=["reviste", "paso_bajo", "paso_d", "paso_t", "cerco", "faro", "capo", "parabrisas", "vierteaguas", "techo", "porton", "piloto", "paragolpes_t"],
                     parte={("cerco", "puerta_d"): "cerco_d", ("cerco", "puerta_t"): "cerco_t", **({("cerco", "lateral"): "cerco_l"} if c.get("custodia") else {}),
                            **({("reviste", "paragolpes_t"): "nada", ("reviste", "aleta"): "rev_ald", ("reviste", "lateral"): "rev_lat"} if reviste else {})}),
        frente=dict(vista="frente", propias=[n for n in ("paragolpes_d", "faro", "rejilla", "toma", "antiniebla", "labio_d") if n in c or n in ("paragolpes_d",) or n == "faro"],
                    ajenas=["reviste", "paso_bajo", "paso_d", "capo", "aleta"], parte={("reviste", "aleta"): "nada", ("reviste", "paragolpes_d"): "rev_pd"} if reviste else {}),
        cola=dict(vista="cola", propias=["porton", *([] if ciego else ["luneta"]), "piloto", "paragolpes_t", "reflectante", *[n for n in ("difusor", "labio_t") if n in c]],
                  ajenas=["reviste", "paso_bajo", "paso_t", "aleron", "paso_c"], parte={("reviste", "paragolpes_t"): "rev_pt"} if reviste else {}),
        capo=dict(vista="planta", propias=["capo", "vierteaguas", "techo", "aleron"], ajenas=["parabrisas"]),
        luna=dict(vista="luna", propias=["parabrisas"], ajenas=[]),
    )
    s.plastico = {"rev_ald", "rev_lat", "rev_pd", "rev_pt", "faldon", "labio_d", "labio_t", *c.get("mas_lado", {})} | set(c.get("plastico", ()))
    return s


def canto_repisa(s, z0, z1, vista="cola", sube=0.0085):
    """Líneas para la malla en el canto de arriba de un paragolpes, una cada pocos grados de curva: es una repisa casi de perfil en la
    vista de cola (o de frente) y si no se quedaría sin puntos. Cada una: (partición, vista, puntos, último nivel que la usa)."""
    z = np.linspace(z0, z1, 160)
    P = s.vistas[vista].a3d(s, np.stack([np.full(160, 0.02), z], 1))
    N = s.normal(P)
    a = np.degrees(np.arctan2(N[:, 2], np.abs(N[:, 1])))
    giro = np.concatenate([[0], np.cumsum(np.abs(np.diff(a)))])
    largo = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P[:, 1:], axis=0).T))])
    m = giro / 13 + largo / 0.05
    n = max(3, int(m[-1]))
    out = []
    for i, q in enumerate(np.linspace(0, m[-1], n + 1)):
        zz = np.interp(q, m, z)
        u = np.linspace(0.0, 1.03, 15)                             # desde el eje: ahí también hace falta un vértice por línea
        out.append((vista, vista, np.stack([u, zz + sube * np.minimum(u, 0.8) ** 2], 1), 2 if i in (n // 3, 2 * n // 3) else 0))
    return out


def canto_labio(s):
    """Lo mismo en el canto del alerón: la cara de atrás y la de abajo en la vista de cola, y el borde de arriba en la planta."""
    y0, grueso, planta, hunde = s.labio
    out = []
    x = np.linspace(0.02, 0.36, 14)
    fin = y0 - planta * x ** 2
    alto = np.array([s.techo(np.array([f]))[0] for f in fin]) - s.techo_corona * x ** 2 - hunde * paso(0.20, 0.50, x)
    for i, dz in enumerate((-0.004, -0.010, -0.6 * grueso, -grueso + 0.003, -grueso - 0.004, -grueso - 0.014, -grueso - 0.030)):
        out.append(("cola", "cola", np.stack([x, alto + dz], 1), 1 if i in (1, 4) else 0))
    for dy in (-0.006, -0.014, -0.045):
        out.append(("capo", "planta", np.stack([x, fin + dy], 1), 0))
    return out


# =========================================================================== mp_coche_01
def utilitario():
    """mp_coche_01: utilitario de cinco puertas de 2015. 4,00 × 1,74 × 1,47 m, batalla 2,52."""
    s = Turismo(
        id="mp_coche_01", eje_d=-1.265, eje_t=1.255, rueda_r=0.308, rueda_w=0.195, via=0.735, paso_rueda=0.348, y_cintura=(-0.60, 1.62),
        # costado
        planta=Curva((-2.05, 0.70), (-1.75, 0.795), (-1.265, 0.846), (-0.5, 0.862), (0.4, 0.866), (1.2, 0.862), (1.7, 0.825), (2.05, 0.755)),
        z_panza=0.60, r_panza=2.0,
        nervio=Curva((-1.7, 0.755), (-1.0, 0.775), (0.0, 0.805), (1.0, 0.845), (1.9, 0.880)),
        hombro=Curva((-2.0, 0.000), (-1.0, 0.002), (0.3, 0.003), (1.25, 0.009), (1.9, 0.005)), caida=0.30,
        k_nervio=Curva((-1.6, 0.07), (-1.1, 0.03), (-0.5, 0.012), (1.5, 0.012), (1.9, 0.03)),
        linea_baja=Curva((-1.0, 0.365), (0.0, 0.395), (0.9, 0.445), (1.4, 0.49)), rebaje_cae=0.55,
        z_estribo=0.24, estribo_entra=0.022, estribo_cae=0.12, k_linea=0.022,
        aleta_d=0.014, aleta_t=0.015, aleta_ancho=0.12,
        # morro y cola
        morro=Curva((0.16, -1.900), (0.26, -1.955), (0.40, -1.985), (0.55, -1.988), (0.68, -1.968), (0.79, -1.918), (0.95, -1.80)),
        morro_planta=lambda ax: 0.30 * ax ** 2.6, k_morro_n=0.97, k_esquina_d=0.40,
        cola=Curva((0.2, 1.865), (0.45, 1.900), (0.70, 1.900), (0.85, 1.888), (1.00, 1.850), (1.2, 1.77)),
        cola_planta=lambda ax: 0.17 * ax ** 2.4, k_cola_n=0.97, k_esquina_t=0.40,
        # capó y cintura
        w_hombro=0.82,
        hombro_z=Curva((-2.0, 0.715), (-1.7, 0.820), (-1.3, 0.890), (-0.9, 0.930), (-0.5, 0.950), (0.3, 0.972), (1.0, 1.000), (1.9, 1.040)),
        capo_alto=Curva((-2.0, 0.072), (-1.6, 0.086), (-1.2, 0.088), (-0.9, 0.080), (0.0, 0.03), (1.9, 0.0)),
        capo_nervio=lambda ax, y: -0.007 * paso(0.40, 0.47, ax - 0.10 * (y + 1.3)) * paso(-0.75, -1.0, y) * paso(-2.0, -1.75, y),
        k_hombro=Curva((-2.0, 0.19), (-1.5, 0.16), (-1.0, 0.11), (-0.6, 0.075), (1.2, 0.075), (1.9, 0.10)),
        bajo=Curva((-2.0, 0.215), (-1.5, 0.185), (0.0, 0.175), (1.4, 0.195), (2.0, 0.27)), k_bajo=0.06,
        # cabina
        z_cintura=0.95, cab_planta=Curva((-1.0, 0.775), (-0.5, 0.800), (0.2, 0.806), (0.9, 0.786), (1.5, 0.735), (1.9, 0.67)),
        cab_cae=0.33, cab_r=1.35, cab_n=0.94,
        luna_d=Curva((0.90, -1.105), (1.0, -0.930), (1.2, -0.565), (1.42, -0.115)), luna_planta=0.30, luna_n=0.48,
        techo=Curva((-0.5, 1.385), (-0.1, 1.450), (0.4, 1.473), (0.9, 1.462), (1.4, 1.425), (1.9, 1.372)), techo_corona=0.10,
        luna_t=Curva((0.95, 1.850), (1.05, 1.815), (1.25, 1.715), (1.42, 1.610)), luna_t_planta=0.20, luna_t_n=0.88,
        k_montante_a=0.24, k_montante_c=0.24, k_techo=Curva((-0.4, 0.26), (0.2, 0.20), (1.6, 0.18)),
        k_cintura=0.035,
        extras=[paragolpes_t(Curva((0.2, 1.90), (0.40, 1.972), (0.55, 1.985), (0.66, 1.968)), lambda ax: 0.660 + 0.01 * ax ** 2, k=0.022, k_canto=0.045, planta=0.19),
                aleron(1.735, 0.030, planta=0.80)],
        labio=(1.735, 0.030, 0.80, 0.17), aro_d=(-1.45, 0.45), aro_t=(1.35, 0.45), v_luna=(-0.53, 1.2, 119), v_luneta=(1.72, 1.24, 29),
    )
    dibuja(s, dict(
        bajo_d=[0.238, 0.230, 0.212, 0.204], bajo_t=[0.285, 0.270, 0.235, 0.215],
        ven_techo=[(-0.70, 0.970), (-0.37, 1.185), (-0.09, 1.322), (0.25, 1.368), (0.62, 1.364), (0.98, 1.324), (1.17, 1.250)],
        ven_bajo=[(-0.70, 0.976), (0.3, 1.000), (1.0, 1.030), (1.25, 1.046)],
        ven_d=((-0.53, 0.225), (-0.53, 0.205)), ven_t=((0.335, 1.005), (0.315, 0.975)), cerco=((-0.61, 1.205), (-0.61, 1.17)),
        puerta_z=0.275, puerta_d=[(-0.80, 0.30), (-0.845, 0.55), (-0.84, 0.78), (-0.79, 0.935)], puerta_d_alto=[(-0.72, 0.98), (-0.40, 1.212), (-0.12, 1.358), (0.10, 1.399), (0.265, 1.405)],
        montante_b=[(0.285, 1.0), (0.275, 0.7), (0.24, 0.275)], puerta_t_alto=[(0.265, 1.405), (0.6, 1.401), (0.98, 1.364), (1.20, 1.290)],
        puerta_t=[(1.235, 1.18), (1.21, 1.0), (1.14, 0.80)], arco_t=(0.05, 110, 170, 0.80),
        capo_morro=-1.935, capo=[(0.25, -1.920), (0.50, -1.850), (0.65, -1.700), (0.712, -1.45), (0.733, -1.10), (0.730, -0.80)], capo_tras=[(0.71, -0.740), (0.40, -0.905), (0, -0.950)],
        faro_abajo=[(0.470, 0.690), (0.72, 0.682), (0.95, 0.722), (1.12, 0.790)], faro_arriba=[(1.135, 0.845), (0.95, 0.90), (0.80, 0.93)],
        luna_lado=[(0.655, -0.225), (0.645, -0.16), (0.575, 0.10), (0.500, 0.36)], luna_abajo=[(0, -0.42), (0.35, -0.375), (0.655, -0.225)], luna_arriba=[(0.475, 0.40), (0.26, 0.438), (0, 0.448)],
        techo=[(0.505, 0.1), (0.510, 0.6), (0.498, 1.1), (0.480, 1.50)], aleron=[(0.475, 1.55), (0.468, 1.600)],
        borde=lambda x: smax(1.705 - 0.80 * x ** 2, np.full(len(x), 1.598), 0.02),
        porton_z=0.698, porton=[(0.612, 0.72), (0.602, 0.80), (0.587, 0.99), (0.592, 1.06), (0.540, 1.20), (0.502, 1.275)],
        luneta=([(0, -0.215), (0.3, -0.210), (0.535, -0.185)], [(0.525, -0.12), (0.460, 0.015), (0.410, 0.058)], [(0.388, 0.068), (0.2, 0.079), (0, 0.082)]),
        piloto=([(0.50, 0.775), (0.85, 0.755), (1.12, 0.795)], [(1.17, 0.90), (1.00, 0.965), (0.78, 0.985), (0.50, 0.975)]),
        reflectante=[(0.60, 0.47), (0.86, 0.485), (0.86, 0.515), (0.60, 0.50)], difusor=[(0, 0.10), (0.63, 0.10), (0.56, 0.36), (0, 0.375)],
        rejilla=([(0, 0.665), (0.435, 0.678), (0.440, 0.80), (0, 0.80)], {1: 0.015}), toma=([(0, 0.285), (0.47, 0.295), (0.545, 0.455), (0, 0.470)], {1: 0.03, 2: 0.03}),
        antiniebla=([(0.66, 0.31), (0.84, 0.33), (0.88, 0.46), (0.64, 0.44)], 0.03),
        aleta=[(-1.53, 0.40), (-1.53, 0.533), (-1.515, 0.62), (-1.495, 0.74), (-1.475, 0.86)], junta_t=[(1.523, 0.530), (1.565, 0.60), (1.590, 0.70)],
        repisa=(0.560, 0.686),
    ))
    # ---- hojas: suciedad, tintes (parabrisas, delanteras, traseras) y roces (vista, u, v, ángulo, largo, ancho, color, fuerza)
    s.z_col = (-0.30, 1.30, -0.35, 1.55)                       # cabina para la colisión: techo desde, alto, costado desde, hasta
    s.sucio, s.tintes, s.corte_tinte, s.y_morro = 1.0, (0.30, 0.42, 0.60), 0.28, -1.92
    s.roces = [("frente", 0.98, 0.42, 0.10, 0.10, 0.018, (0.03, 0.03, 0.03), 0.9), ("cola", 0.95, 0.50, -0.05, 0.13, 0.012, (0.45, 0.45, 0.43), 0.8),
               ("sesgo", 0.62, 0.32, 0.02, 0.16, 0.005, (0.40, 0.40, 0.39), 0.7)]
    # ---- piezas
    s.giro, s.ciego, s.extra_lado = 0.0, False, None
    s.via, s.llanta_r = 0.853, 0.196
    s.llanta = dict(cara2="llanta_a", tipo="radios", n=5, doble=0.022, a0=0.030, a1=0.026, color="aluminio", filo="aluminio", buje=0.034, cara=0.014)
    s.guias += guias_capo(0.10, 1.3, (0.40, 0.435, 0.47), -1.90, -0.85)
    s.opticas = [(0.22, 0.50, 0.050, 0.050, "proyector"), (0.51, 0.50, 0.060, 0.052, "reflector"), (0.77, 0.56, 0.034, 0.040, "ambar")]
    s.marcos = dict(rejilla=(0.010, 0.004, "cromo"))
    s.rejas = dict(rejilla=(0.05, [0.700, 0.722], 0.007, 0.012, 0.012), toma=(0.09, [0.320, 0.355, 0.390, 0.425], 0.010, 0.016, 0.016), difusor=(0.05, [], 0.01, 0.01, 0.01))
    s.reja_color = "gris_met"
    s.placa_d, s.placa_t = ((-1.999, 0.545), (-1, 0.02)), ((1.905, 0.810), (1, 0.05))
    s.espejo_yz, s.espejo_dim, s.espejo_pintado = (-0.60, 1.00), (0.20, 0.125, 0.135), True
    s.tiradores, s.tirador_pintado, s.moldura = [(0.13, 0.868, 0.17), (1.02, 0.893, 0.17)], True, "negro_brillo"
    s.limpias = [((0.40, -0.445), ((0.60, -0.265), (-0.06, -0.355))), ((-0.16, -0.455), ((0.05, -0.385), (-0.52, -0.285)))]
    s.antena, s.limpia_t, s.freno_alto = 1.36, ((0.02, -0.225), (-0.34, -0.165)), (1.727, 1.374, 0.26)
    s.bajo_z, s.largo_bajo, s.escape = 0.200, (-1.88, 1.84), (-0.52, 1.86, 0.235)
    s.hab = dict(y=-0.70, z=0.50, x=0.70, suelo=0.27, tablero=0.93, fondo=1.10, vol_x=0.365, vol_dy=0.36, asiento_y=0.14, tras_y=0.86,
                 bandeja=(1.24, 1.72, 0.965, 0.60), retro=(-0.13, 1.28), puertas=[(-0.18, 0.60), (0.68, 0.50)], pies=-0.62)
    return s


# =========================================================================== mp_coche_02
def todocamino():
    """mp_coche_02: todocamino compacto de 2019. 4,28 × 1,82 × 1,62 m, batalla 2,62. Aletines y bajos de plástico, faros finos."""
    s = Turismo(
        id="mp_coche_02", eje_d=-1.330, eje_t=1.290, rueda_r=0.342, rueda_w=0.215, via=0.77, paso_rueda=0.388, y_cintura=(-0.62, 1.72),
        planta=Curva((-2.18, 0.76), (-1.85, 0.845), (-1.33, 0.882), (-0.5, 0.890), (0.4, 0.892), (1.3, 0.888), (1.8, 0.858), (2.15, 0.79)),
        z_panza=0.68, r_panza=2.3,
        nervio=Curva((-1.8, 0.900), (-1.0, 0.905), (0.0, 0.915), (1.0, 0.945), (2.0, 0.985)),
        hombro=Curva((-2.1, 0.000), (-1.0, 0.004), (0.3, 0.004), (1.3, 0.012), (2.0, 0.008)), caida=0.42,
        k_nervio=Curva((-1.7, 0.07), (-1.1, 0.025), (-0.5, 0.012), (1.6, 0.012), (2.0, 0.03)),
        linea_baja=Curva((-1.0, 0.560), (0.0, 0.530), (0.9, 0.560), (1.4, 0.62)), rebaje_cae=0.50,
        z_estribo=0.33, estribo_entra=0.016, estribo_cae=0.10, k_linea=0.025,
        aleta_d=0.020, aleta_t=0.022, aleta_ancho=0.10,
        morro=Curva((0.20, -2.020), (0.32, -2.085), (0.48, -2.115), (0.65, -2.120), (0.80, -2.105), (0.92, -2.060), (1.08, -1.92)),
        morro_planta=lambda ax: 0.27 * ax ** 2.8, k_morro_n=0.97, k_esquina_d=0.34,
        cola=Curva((0.25, 1.985), (0.50, 2.030), (0.80, 2.035), (0.95, 2.020), (1.10, 1.975), (1.3, 1.90)),
        cola_planta=lambda ax: 0.16 * ax ** 2.6, k_cola_n=0.97, k_esquina_t=0.36,
        w_hombro=0.86,
        hombro_z=Curva((-2.12, 0.865), (-1.8, 0.955), (-1.4, 1.005), (-1.0, 1.030), (-0.5, 1.045), (0.3, 1.060), (1.0, 1.085), (2.0, 1.130)),
        capo_alto=Curva((-2.1, 0.050), (-1.7, 0.066), (-1.2, 0.072), (-0.9, 0.066), (0.0, 0.03), (2.0, 0.0)),
        capo_nervio=lambda ax, y: -0.010 * paso(0.34, 0.40, ax - 0.06 * (y + 1.4)) * paso(-0.80, -1.05, y) * paso(-2.02, -1.80, y) + 0.004 * paso(0.10, 0.0, ax) * paso(-0.8, -1.1, y),
        k_hombro=Curva((-2.1, 0.15), (-1.6, 0.13), (-1.0, 0.09), (-0.6, 0.065), (1.3, 0.065), (2.0, 0.09)),
        bajo=Curva((-2.1, 0.275), (-1.6, 0.240), (0.0, 0.225), (1.4, 0.245), (2.1, 0.335)), k_bajo=0.06,
        z_cintura=1.05, cab_planta=Curva((-1.0, 0.800), (-0.5, 0.824), (0.2, 0.830), (0.9, 0.815), (1.5, 0.775), (2.0, 0.70)),
        cab_cae=0.30, cab_r=1.55, cab_n=0.95,
        luna_d=Curva((1.00, -1.110), (1.10, -0.940), (1.3, -0.590), (1.55, -0.120)), luna_planta=0.28, luna_n=0.49,
        techo=Curva((-0.5, 1.520), (-0.1, 1.585), (0.4, 1.612), (0.9, 1.606), (1.4, 1.575), (2.0, 1.515)), techo_corona=0.085,
        luna_t=Curva((1.05, 1.960), (1.15, 1.915), (1.35, 1.800), (1.56, 1.665)), luna_t_planta=0.17, luna_t_n=0.87,
        k_montante_a=0.22, k_montante_c=0.20, k_techo=Curva((-0.4, 0.24), (0.2, 0.17), (1.7, 0.15)),
        k_cintura=0.030,
        extras=[paragolpes_t(Curva((0.25, 2.03), (0.45, 2.105), (0.62, 2.125), (0.74, 2.110)), lambda ax: 0.735 + 0.01 * ax ** 2, k=0.022, k_canto=0.045, planta=0.17),
                aleron(1.835, 0.034, planta=0.68)],
        labio=(1.835, 0.034, 0.68, 0.17), aro_d=(-1.58, 0.45), aro_t=(1.48, 0.45), v_luna=(-0.55, 1.31, 118), v_luneta=(1.80, 1.36, 32),
    )
    dibuja(s, dict(
        bajo_d=[0.300, 0.290, 0.268, 0.255], bajo_t=[0.350, 0.335, 0.300, 0.270], reviste=0.052, custodia=True,
        ven_techo=[(-0.72, 1.075), (-0.40, 1.295), (-0.11, 1.440), (0.25, 1.495), (0.65, 1.490), (1.05, 1.440), (1.42, 1.330), (1.52, 1.285)],
        ven_bajo=[(-0.72, 1.082), (0.3, 1.098), (1.0, 1.130), (1.52, 1.190)],
        ven_d=((-0.54, 0.235), (-0.54, 0.215)), ven_t=((0.345, 1.075), (0.325, 1.040)), cerco=((-0.62, 1.475), (-0.62, 1.44)),
        puerta_z=0.420, puerta_d=[(-0.82, 0.44), (-0.865, 0.65), (-0.86, 0.87), (-0.80, 1.035)], puerta_d_alto=[(-0.73, 1.085), (-0.42, 1.325), (-0.13, 1.478), (0.10, 1.525), (0.275, 1.532)],
        montante_b=[(0.295, 1.1), (0.285, 0.8), (0.25, 0.42)], puerta_t_alto=[(0.275, 1.532), (0.6, 1.528), (0.98, 1.490), (1.17, 1.44)],
        puerta_t=[(1.225, 1.30), (1.215, 1.10), (1.165, 0.90)], arco_t=(0.085, 108, 160, 0.80),
        capo_morro=-2.055, capo=[(0.25, -2.042), (0.55, -1.985), (0.72, -1.850), (0.765, -1.58), (0.772, -1.20), (0.768, -0.83)], capo_tras=[(0.745, -0.770), (0.40, -0.925), (0, -0.965)],
        faro_abajo=[(0.440, 0.815), (0.70, 0.805), (0.95, 0.822), (1.14, 0.872)], faro_arriba=[(1.165, 0.945), (1.09, 1.005), (0.80, 1.05)],
        luna_lado=[(0.690, -0.225), (0.678, -0.16), (0.605, 0.14), (0.525, 0.43)], luna_abajo=[(0, -0.425), (0.35, -0.380), (0.690, -0.225)], luna_arriba=[(0.500, 0.47), (0.26, 0.508), (0, 0.517)],
        techo=[(0.545, 0.1), (0.555, 0.6), (0.548, 1.1), (0.533, 1.56)], aleron=[(0.527, 1.615), (0.519, 1.660)],
        borde=lambda x: smax(1.805 - 0.68 * x ** 2, np.full(len(x), 1.658), 0.02),
        porton_z=0.770, porton=[(0.640, 0.79), (0.632, 0.88), (0.622, 1.07), (0.632, 1.15), (0.618, 1.29), (0.612, 1.40)],
        luneta=([(0, -0.235), (0.3, -0.230), (0.570, -0.205)], [(0.560, -0.14), (0.500, 0.000), (0.440, 0.048)], [(0.415, 0.058), (0.2, 0.069), (0, 0.072)]),
        piloto=([(0.42, 0.945), (0.85, 0.920), (1.16, 0.935)], [(1.215, 1.00), (1.02, 1.055), (0.78, 1.075), (0.42, 1.070)]),
        reflectante=[(0.66, 0.555), (0.92, 0.565), (0.92, 0.595), (0.66, 0.588)],
        rejilla=([(0, 0.690), (0.375, 0.700), (0.425, 0.800), (0.425, 1.0), (0, 1.0)], {1: 0.03, 2: 0.02}), toma=([(0, 0.415), (0.50, 0.425), (0.560, 0.545), (0, 0.560)], {1: 0.03, 2: 0.03}),
        antiniebla=([(0.70, 0.52), (0.92, 0.535), (0.955, 0.70), (0.73, 0.685)], 0.035),
        labio_d=[(0, 0.395), (0.60, 0.400), (0.80, 0.440), (1.7, 0.470)], labio_t=[(0, 0.520), (0.60, 0.515), (0.85, 0.480), (1.7, 0.470)], faldon=0.400,
        aleta=[(-1.63, 0.40), (-1.63, 0.600), (-1.615, 0.70), (-1.595, 0.83), (-1.575, 0.95)], junta_t=[(1.590, 0.610), (1.640, 0.68), (1.665, 0.772)],
        repisa=(0.630, 0.758),
    ))
    s.z_col = (-0.30, 1.43, -0.35, 1.62)
    s.sucio, s.tintes, s.corte_tinte, s.y_morro = 0.9, (0.32, 0.45, 0.80), 0.29, -2.04
    s.roces = [("cola", 1.00, 0.62, 0.04, 0.11, 0.012, (0.45, 0.45, 0.43), 0.8), ("sesgo", -0.35, 0.36, -0.01, 0.20, 0.004, (0.42, 0.42, 0.41), 0.7)]
    s.giro, s.ciego, s.extra_lado = 0.0, False, barras_techo
    s.via, s.llanta_r = 0.888, 0.224
    s.llanta = dict(cara2="llanta_b", tipo="radios", n=10, a0=0.030, a1=0.034, color="gris_met", filo="aluminio", labio="aluminio", buje=0.040, cara=0.010)
    s.guias += guias_capo(0.06, 1.4, (0.34, 0.37, 0.40), -1.96, -0.90)
    s.opticas = [(0.17, 0.50, 0.050, 0.050, "proyector"), (0.43, 0.50, 0.062, 0.050, "reflector"), (0.70, 0.54, 0.040, 0.040, "ambar")]
    s.marcos = dict(rejilla=(0.011, 0.005, "cromo"))
    s.rejas = dict(rejilla=(0.07, [0.735, 0.775, 0.815, 0.855], 0.012, 0.014, 0.014), toma=(0.09, [0.455, 0.490, 0.525], 0.012, 0.016, 0.016))
    s.reja_color = "cromo"
    s.placa_d, s.placa_t = ((-2.134, 0.620), (-1, 0.0)), ((2.043, 0.865), (1, 0.05))
    s.espejo_yz, s.espejo_dim, s.espejo_pintado = (-0.62, 1.10), (0.215, 0.135, 0.150), True
    s.tiradores, s.tirador_pintado, s.moldura = [(0.13, 0.985, 0.18), (1.02, 1.010, 0.18)], True, "cromo"
    s.limpias = [((0.42, -0.455), ((0.63, -0.270), (-0.06, -0.360))), ((-0.17, -0.465), ((0.05, -0.392), (-0.55, -0.290)))]
    s.antena, s.limpia_t, s.freno_alto = 1.45, ((0.02, -0.248), (-0.35, -0.185)), (1.825, 1.519, 0.28)
    s.bajo_z, s.largo_bajo, s.escape = 0.250, (-2.0, 1.96), (-0.55, 1.98, 0.300)
    s.hab = dict(y=-0.72, z=0.62, x=0.735, suelo=0.36, tablero=1.03, fondo=1.16, vol_x=0.375, vol_dy=0.36, asiento_y=0.14, tras_y=0.90,
                 bandeja=(1.30, 1.84, 1.085, 0.62), retro=(-0.14, 1.41), puertas=[(-0.18, 0.62), (0.70, 0.52)], pies=-0.64)
    return s


def barras_techo(s, nivel, bordes, R):
    """Barras portaequipajes, a los lados del techo."""
    from . import solidos as S
    q = np.sin(np.linspace(-1, 1, (12, 6, 4)[nivel]) * np.pi / 2)
    y = 0.75 + 0.77 * q
    x = np.interp(y, [0, 0.6, 1.1, 1.58], [0.555, 0.565, 0.558, 0.540]) + 0.028
    P = s.vistas["planta"].a3d(s, np.stack([x, y], 1))
    P[:, 2] += 0.044 * (1 - np.abs(q) ** 9) - 0.014
    return S.tubo(P, 1.0, 4, "plast_osc", et="barra", perfil=[(-0.013, -0.009), (0.013, -0.009), (0.011, 0.008), (-0.011, 0.008)], arriba=(0, 0, 1), tapa=True)


# =========================================================================== mp_coche_03 y mp_furgon_01
def furgoneta(cid="mp_coche_03", mas=0.0, alto=0.0):
    """mp_coche_03: furgoneta de reparto pequeña de 2016. 4,32 × 1,80 × 1,83 m, batalla 2,72. Caja ciega, puerta corredera y dos hojas atrás.
    Con mas (metros de caja) y alto (altura del techo) sale el furgón de techo alto: mismo morro y misma cabina, otra caja."""
    f = alto > 0
    R = lambda *q: [(y + mas, z) for y, z in q]                # puntos del alzado que se van con la cola
    estampa = [(0.255, 1.215, 1.075, 1.90), (1.275, 1.215, 2.235, 1.90)] if f else [(0.900, 1.205, 1.900, 1.560)]
    estampa_t = [(0.080, 1.190, 0.560, 1.95)] if f else [(0.080, 1.190, 0.570, 1.560)]
    cola = [(0.2, 2.130), (0.50, 2.150), (0.90, 2.152), (1.30, 2.140), (1.60, 2.115), (1.9, 2.07)]
    if f:
        cola = [(0.2, 2.130), (0.50, 2.150), (0.90, 2.152), (1.30, 2.146), (1.80, 2.128), (2.3, 2.092)]
    s = Turismo(
        id=cid, eje_d=-1.420, eje_t=1.300 + mas, rueda_r=0.316, rueda_w=0.195, via=0.76, paso_rueda=0.360, y_cintura=(-0.75, 1.95 + mas),
        planta=Curva((-2.15, 0.76), (-1.90, 0.838), (-1.42, 0.872), (-0.7, 0.884), (0.4, 0.888), (1.4 + mas, 0.886), (1.9 + mas, 0.872), (2.2 + mas, 0.835)),
        z_panza=0.70, r_panza=3.2,
        nervio=Curva((-1.8, 0.860), (-1.0, 0.880), (0.0, 0.885), (1.0, 0.887), (2.1 + mas, 0.890)),
        hombro=Curva((-2.1, 0.000), (-1.0, 0.006), (0.3, 0.008), (1.3, 0.008), (2.1 + mas, 0.006)), caida=0.16,
        k_nervio=Curva((-1.7, 0.05), (-1.1, 0.022), (-0.5, 0.014), (1.8 + mas, 0.014), (2.1 + mas, 0.03)),
        linea_baja=Curva((-1.0, 0.420), (0.0, 0.420), (0.9, 0.430), (1.4 + mas, 0.45)), rebaje_cae=0.35,
        z_estribo=0.27, estribo_entra=0.014, estribo_cae=0.10, k_linea=0.025,
        aleta_d=0.020, aleta_t=0.018, aleta_ancho=0.075,
        morro=Curva((0.18, -2.030), (0.30, -2.070), (0.45, -2.088), (0.60, -2.084), (0.75, -2.066), (0.88, -2.022), (1.05, -1.90)),
        morro_planta=lambda ax: 0.27 * ax ** 2.8, k_morro_n=0.97, k_esquina_d=0.30,
        cola=Curva(*[(z, y + mas) for z, y in cola]),
        cola_planta=lambda ax: 0.055 * ax ** 2.6, k_cola_n=0.99, k_esquina_t=0.16,
        w_hombro=0.86,
        hombro_z=Curva((-2.12, 0.835), (-1.85, 0.920), (-1.5, 0.992), (-1.1, 1.047), (-0.7, 1.085), (0.0, 1.10), (1.0, 1.10), (2.1 + mas, 1.10)),
        capo_alto=Curva((-2.1, 0.056), (-1.7, 0.074), (-1.3, 0.080), (-1.0, 0.072), (0.0, 0.03), (2.1 + mas, 0.0)),
        capo_nervio=lambda ax, y: -0.011 * paso(0.445, 0.485, ax - 0.08 * (y + 1.5)) * paso(-0.95, -1.15, y) * paso(-2.02, -1.80, y),
        k_hombro=Curva((-2.1, 0.11), (-1.6, 0.10), (-1.1, 0.08), (-0.7, 0.065), (2.1 + mas, 0.065)),
        bajo=Curva((-2.1, 0.240), (-1.6, 0.205), (0.0, 0.195), (1.4 + mas, 0.215), (2.1 + mas, 0.285)), k_bajo=0.06,
        z_cintura=1.08, cab_planta=Curva((-1.2, 0.800), (-0.7, 0.834), (0.0, 0.852), (0.9 + mas, 0.857), (1.7 + mas, 0.851), (2.2 + mas, 0.827)),
        cab_cae=0.075, cab_r=3.0, cab_n=0.99, cab_recto=0.58 if f else 0.0,
        luna_d=Curva((1.02, -1.370), (1.15, -1.190), (1.35, -0.905), (1.60, -0.525), (1.75, -0.28)), luna_planta=0.26, luna_n=0.56,
        techo=Curva((-0.7, 1.700), (-0.3, 1.775), (0.2, 1.812), (0.9, 1.822), (1.6, 1.812), (2.2, 1.785)), techo_corona=0.055,
        luna_t=Curva((1.0, 2.152), (1.3, 2.140), (1.6, 2.112), (1.85, 2.07)), luna_t_planta=0.035, luna_t_n=0.99,
        k_montante_a=0.17, k_montante_c=0.12, k_techo=Curva((-0.6, 0.20), (0.0, 0.14), (2.0, 0.12)),
        k_cintura=0.030,
        extras=[paragolpes_t(Curva((0.2, 2.14 + mas), (0.38, 2.195 + mas), (0.50, 2.205 + mas), (0.60, 2.195 + mas)), lambda ax: 0.555 + 0.0 * ax, k=0.018, k_canto=0.035, planta=0.075),
                paragolpes_d(Curva((0.20, -2.050), (0.30, -2.098), (0.42, -2.112), (0.55, -2.114), (0.66, -2.105)), lambda ax: 0.612 + 0.03 * ax ** 2),
                estampado(estampa), estampado_cola(estampa_t, 1.98 + mas)],
        aro_d=(-1.58, 0.45), aro_t=(1.72 + mas, 0.33), v_luna=(-0.80, 1.40, 124), v_luneta=(2.14 + mas, 1.4, 5),
    )
    if f:                                                      # la luna sigue en una visera más de pie que remata el techo
        s.luna_d = Curva((1.02, -1.370), (1.15, -1.190), (1.35, -0.905), (1.60, -0.525), (1.72, -0.345), (1.82, -0.222), (1.95, -0.122), (2.10, -0.040), (2.30, 0.055))
        s.techo = Curva((-0.3, alto - 0.034), (0.2, alto - 0.010), (1.0, alto), (2.0, alto - 0.003), (2.6, alto - 0.018))
        s.techo_corona = 0.045
        s.luna_t = Curva((1.0, 2.152 + mas), (1.3, 2.146 + mas), (1.8, 2.128 + mas), (2.3, 2.092 + mas))
        s.k_techo = Curva((-0.3, 0.17), (0.3, 0.13), (2.4, 0.11))
        s.forro_techo = 0.085                                  # la visera es cóncava: el forro, más adentro
        s.extras.append(nervios_techo((0.0, 0.26, 0.52), 0.35, 1.98 + mas, alto - 0.10))
    else:
        s.extras.append(nervios_techo((0.20, 0.44), 0.10, 1.86, alto + 1.70))
    zt = alto or 1.822
    zr = zt - 0.068                                            # junta del techo del furgón: la curva de nivel donde el hombro ya mira hacia arriba

    def tras(x):
        x = np.atleast_1d(np.asarray(x, float))
        return s.rayo(np.stack([x, np.full(len(x), 3.2), np.full(len(x), zr)], 1), np.tile([0, -1.0, 0], (len(x), 1)), pasos=160)[0][:, 1]
    dibuja(s, dict(
        ciego=True, plastico=("paragolpes_t",),
        bajo_d=[0.262, 0.252, 0.235, 0.225], bajo_t=[0.300, 0.290, 0.265, 0.240],
        ven_techo=[(-1.02, 1.060), (-0.72, 1.330), (-0.45, 1.520), (-0.15, 1.610), (0.12, 1.625), (0.25, 1.625)],
        ven_bajo=[(-1.02, 1.120), (-0.4, 1.128), (0.25, 1.135)],
        ven_d=((-0.80, 0.055), (-0.80, 0.050)), cerco=((-0.90, 0.105), (-0.90, 0.10)),
        puerta_z=0.300, puerta_d=[(-0.945, 0.32), (-0.985, 0.60), (-0.980, 0.85), (-0.935, 1.040)], puerta_d_alto=[(-0.90, 1.100), (-0.66, 1.385), (-0.42, 1.565), (-0.12, 1.662), (0.145, 1.672)],
        montante_b=[(0.150, 1.1), (0.150, 0.8), (0.145, 0.300)],
        puerta_t_alto=[(0.145, 1.672), (0.145, 1.80), (0.146, 1.95), (0.158, 2.000), (0.195, 2.028), (0.25, 2.036), (0.33, 2.036), (0.6, 2.036), (0.9, 2.036), (1.03, 2.036), (1.095, 2.030), (1.142, 2.002)] if f else [(0.145, 1.672), (0.5, 1.674), (0.80, 1.674)],
        puerta_t=[(1.165, 1.96), (1.170, 1.0), (1.165, 0.36)] if f else [(0.845, 1.62), (0.848, 1.0), (0.845, 0.36)],
        mas_lado=dict(guia=[(1.185 if f else 0.86, 1.100), (1.70 + mas, 1.100), (1.70 + mas, 1.122), (1.185 if f else 0.86, 1.122)]),
        capo_morro=-2.012, capo=[(0.25, -1.998), (0.52, -1.940), (0.69, -1.815), (0.752, -1.56), (0.772, -1.25), (0.772, -1.06)], capo_tras=[(0.750, -1.000), (0.40, -1.155), (0, -1.200)],
        faro_abajo=[(0.495, 0.742), (0.74, 0.728), (0.98, 0.752), (1.13, 0.806)], faro_arriba=[(1.17, 0.900), (1.09, 0.972), (0.85, 1.07)],
        luna_lado=[(0.710, -0.260), (0.702, -0.19), (0.660, 0.12), (0.612, 0.38)], luna_abajo=[(0, -0.445), (0.35, -0.400), (0.710, -0.260)], luna_arriba=[(0.588, 0.412), (0.28, 0.448), (0, 0.456)],
        techo=[(s.costado_x(y, z), y) for y, z in ((0.02, 2.03), (0.10, 2.115), (0.20, 2.175), (0.34, 2.215), (0.50, zr), (0.8, zr), (1.5, zr), (1.92 + mas, zr))] if f else [(0.645, -0.2), (0.668, 0.5), (0.670, 1.3), (0.655, 1.95)],
        aleron=[(s.costado_x(y + mas, zr), y + mas) for y in (1.945, 1.970)] if f else [(0.652, 2.00), (0.645, 2.045)],
        borde=tras if f else (lambda x: 2.062 - 0.045 * x ** 2.0),
        porton_z=0.590, porton=[(0.665, 0.62), (0.670, 0.90), (0.668, 1.25), (0.664, 1.60), (0.657, 1.95), (0.652, 2.12)] if f else [(0.665, 0.62), (0.668, 0.90), (0.663, 1.25), (0.648, 1.52), (0.620, 1.68)],
        piloto=([(0.60, 0.800), (0.74, 0.797), (0.865, 0.812)], [(0.885, 0.90), (0.880, 1.05), (0.860, 1.26), (0.60, 1.275)]),
        reflectante=[(0.60, 0.40), (0.80, 0.40), (0.80, 0.43), (0.60, 0.43)],
        rejilla=([(0, 0.664), (0.455, 0.676), (0.462, 0.800), (0, 0.806)], {1: 0.022, 2: 0.022}), toma=([(0, 0.325), (0.47, 0.333), (0.515, 0.438), (0, 0.448)], {1: 0.03, 2: 0.03}),
        antiniebla=([(0.68, 0.345), (0.90, 0.360), (0.925, 0.470), (0.66, 0.455)], 0.030),
        labio_d=[(0, 0.632), (0.60, 0.642), (1.0, 0.662), (1.7, 0.672)], labio_t=[(0, 0.285), (0.6, 0.275), (1.7, 0.25)],
        aleta=[(-1.70, 0.40), (-1.70, 0.540), (-1.685, 0.64), (-1.670, 0.76), (-1.655, 0.88)], junta_t=R((1.600, 0.520), (1.625, 0.575), (1.640, 0.594)),
        repisa=(0.480, 0.578), repisa_d=(0.560, 0.628),
    ))
    s.guias += guias_capo(0.08, 1.5, (0.445, 0.465, 0.485), -1.96, -1.02) + [q for c in estampa for q in guias_estampa(c)] + [q for c in estampa_t for q in guias_estampa(c, "cola")]
    s.guias += guias_aleta(s, s.eje_d) + guias_aleta(s, s.eje_t)
    s.guias += [("costado", "lado", np.stack([np.linspace(0.05, 2.02 + mas, 14), np.full(14, z)], 1), 0) for z in ((2.10, 2.17) if f else (1.630, 1.700))]      # hombro del techo
    if f:
        s.guias += [("capo", "planta", np.stack([np.linspace(0, 0.60, 9), y + 0.10 * np.linspace(0, 0.60, 9) ** 2], 1), 1) for y in (-0.300, -0.225, -0.10, 0.02)]
    s.z_col = (-0.45, 1.68, -0.60, 2.05)
    s.sucio, s.tintes, s.corte_tinte, s.y_morro = 1.0, (0.28, 0.36, 0.4), 9.0, -2.02
    s.roces = [("sesgo", 0.50, 0.42, 0.01, 0.18, 0.006, (0.35, 0.35, 0.34), 0.5), ("sesgo", 1.75 + mas, 0.34, -0.03, 0.12, 0.006, (0.05, 0.05, 0.05), 0.6), ("cola", 0.40, 0.95, 0.02, 0.07, 0.005, (0.4, 0.4, 0.4), 0.5)]
    s.giro, s.ciego, s.extra_lado, s.basto = 0.0, True, herrajes, 1.3 if f else 1.0
    s.via, s.llanta_r = 0.872, 0.196
    s.llanta = dict(cara2="llanta_c", tipo="chapa", color="plast_osc", n=5)
    s.opticas = [(0.27, 0.50, 0.062, 0.050, "reflector"), (0.55, 0.52, 0.062, 0.056, "proyector"), (0.815, 0.56, 0.036, 0.046, "ambar")]
    s.rejas = dict(rejilla=(0.06, [0.694, 0.722, 0.750, 0.778], 0.011, 0.020, 0.014), toma=(0.08, [0.362, 0.387, 0.412], 0.009, 0.016, 0.014))
    s.reja_color = "plast_osc"
    s.marcos = dict(rejilla=(0.014, 0.005, "negro_brillo"))
    s.placa_d, s.placa_t = ((-2.128, 0.525), (-1, 0.0)), ((2.160 + mas, 0.985), (1, 0.0))
    s.espejo_yz, s.espejo_dim, s.espejo_pintado = (-0.82, 1.17), (0.205, 0.130, 0.215), False
    s.tiradores, s.tirador_pintado, s.moldura = [(0.045, 0.975, 0.17), (0.26, 0.975, 0.17)], False, "goma_n"
    s.limpias = [((0.42, -0.480), ((0.60, -0.312), (-0.06, -0.392))), ((-0.17, -0.490), ((0.05, -0.420), (-0.56, -0.318)))]
    s.antena, s.limpia_t, s.freno_alto = -0.10, None, ((2.102 + mas, 2.185, 0.30) if f else (2.075, 1.770, 0.24))
    if f:
        s.antena = None
    s.bandas = [(-0.925, 0.120), (0.175, 1.135 if f else 0.815)]                       # molduras de goma de las puertas
    s.bisagras, s.alto_cola = ((0.78, 1.42, 1.98) if f else (0.78, 1.50)), zt
    s.bajo_z, s.largo_bajo, s.escape = 0.220, (-2.0, 2.10 + mas), (-0.55, 2.10 + mas, 0.265)
    s.hab = dict(y=-0.93, z=0.66, x=0.745, suelo=0.36, tablero=1.05, fondo=0.72, vol_x=0.385, vol_dy=0.37, asiento_y=-0.04, tras_y=None,
                 mampara=(0.62, zt - 0.10), retro=(-0.42, 1.60), puertas=[(-0.38, 0.70)], pies=-0.78)
    return s


def furgon_alto():
    """La forma de mp_furgon_01, en medidas de la furgoneta: furgones.py la agranda un 12 % (5,20 × 2,02 × 2,58 m)."""
    return furgoneta("mp_furgon_01", 0.318, 2.296)


def guias_aleta(s, y, hasta=0):
    """Dos arcos sobre cada paso de rueda: el vuelo de la aleta lleva así vértices a la misma distancia de la rueda y el brillo no sale a dientes."""
    return [("costado", "lado", arco((y, s.rueda_r), s.paso_rueda + r, 12, 168, 13), hasta) for r in (0.030, 0.068)]


def guias_capo(pend, y0, xs, a, b, hasta=1):
    """Líneas de malla en los nervios del capó: con ellas el quiebro del reflejo sale recto y no a dientes."""
    y = np.linspace(a, b, 12)
    return [("capo", "planta", np.stack([x + pend * (y + y0), y], 1), hasta if i != 1 else 0) for i, x in enumerate(xs)]


def guias_estampa(c, parte="costado", r=0.05, an=0.022):
    """Líneas de malla en el borde de un paño hundido: el canto de arriba y el de abajo de la rampa."""
    out = []
    for m, hasta in ((0.001, 1), (an * 0.5, 0), (an - 0.001, 1)):
        q = np.array([(c[0] + m, c[1] + m), (c[2] - m, c[1] + m), (c[2] - m, c[3] - m), (c[0] + m, c[3] - m)])
        P = redondea(q, r - m, 4)
        out.append((parte, "lado" if parte == "costado" else "cola", np.vstack([P, P[:1]]), hasta))
    return out


def herrajes(s, nivel, bordes, R):
    """Bisagras y tirador de las hojas de atrás, el fondo negro de la junta del centro y las molduras de goma de las puertas."""
    from . import solidos as S
    from .malla import Malla, mt
    M = Malla()
    v = s.vistas["cola"]
    z = np.linspace(0.60, s.alto_cola - 0.045, 6)
    P = v.a3d(s, np.stack([np.full(6, 0.02), z], 1)); P[:, 0] = 0
    M.suma(S.cinta(P + [0, -0.006, 0], P + [0.02, -0.006, 0], "negro", normal=(0, 1, 0), et="junta"))
    for y0, y1 in s.bandas if nivel < 2 else ():
        y = np.linspace(y0, y1, 5 if nivel == 0 else 2)
        P = s.vistas["lado"].a3d(s, np.stack([y, np.full(len(y), 0.60)], 1))
        M.suma(S.tubo(P + s.normal(P) * 0.003, 1.0, 4, "plast_osc", et="banda", perfil=[(-0.008, -0.040), (0.006, -0.032), (0.009, 0.0), (0.006, 0.032), (-0.008, 0.040)], arriba=(0, 0, 1), tapa=True))
    if nivel == 2:
        return M
    for zz in s.bisagras:
        p = v.a3d(s, np.array([[0.655, zz]]))[0]
        M.suma(S.caja((0.066, 0.020, 0.046), 0.005, "plast_osc", et="bisagra").mueve(mt(p[0] - 0.006, p[1] - 0.001, p[2])))
    if nivel == 0:
        p = v.a3d(s, np.array([[0.10, 0.905]]))[0]
        M.suma(S.caja((0.16, 0.030, 0.045), 0.010, "plast_osc", et="tirador").mueve(mt(p[0] + 0.02, p[1] + 0.008, p[2] - 0.05)))
    return M


COCHES = {"mp_coche_01": utilitario, "mp_coche_02": todocamino, "mp_coche_03": furgoneta, "mp_furgon_01": furgon_alto}

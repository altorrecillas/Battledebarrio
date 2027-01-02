#!/usr/bin/env python3
"""Tarima de pino tratado del paseo de las calas (`mp_tarima`): textura propia, ficha y empaquetado.

    OMP_NUM_THREADS=3 python3 -P tarima.py [--rapido] [--salida carpeta] [--ficha]

2,4 × 2,4 m: dieciséis tablas de 14,4 cm con 6 mm de junta. La tabla corre por U; los rastreles van cada 60 cm, con dos tornillos por tabla y
rastrel, y cada hilada tiene un solo empalme (tablas de 2,40). El motor baraja las hiladas (`celdas` [1, 16]): dos tablas vecinas nunca son la
misma que al lado de la anterior, así que no se ve la tesela. Por eso NINGUNA mancha puede pasar de una hilada a otra.
Relieve: once estrías por tabla, cantos redondeados, tabla algo combada, fendas, nudos en relieve y cabezas de tornillo hundidas.
"""
import io
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.abspath(os.path.join(AQUI, '..', '..'))]
from lienzo import F, FUENTE, TAU, TONOS, Lienzo, guarda, lin, mezcla, paso  # noqa: E402
from matlib_mp_tarima import MATERIALS  # noqa: E402

LADO, TABLAS, RASTREL = 2.4, 16, 0.6
ANCHO, JUNTA = LADO / TABLAS, 0.006
TONOS['mp_tarima'] = (0.262, 1.0, (0.975, 1.0, 1.09))
C = lambda *v: np.array(v, F)  # noqa: E731


def tarima(k):
    L = Lienzo(LADO, 1536 * k, 7411)
    az, n = L.az, L.n
    X = np.broadcast_to(L.x, (n, n)).astype(F)
    fila = np.floor(L.y / ANCHO).astype(np.int32)                            # [n, 1]
    V = (L.y - (fila + 0.5) * ANCHO).astype(F)                              # a través de la tabla, desde su eje
    filas = np.broadcast_to(fila, (n, n))
    junta = az.permutation(np.tile(np.arange(4), TABLAS // 4))               # en qué rastrel empalma cada hilada
    for i in range(1, TABLAS):                                               # nunca dos empalmes seguidos en el mismo rastrel
        if junta[i] == junta[i - 1]:
            j = next(j for j in range(TABLAS) if junta[j] != junta[i] and (j == 0 or junta[j - 1] != junta[i]) and (j == TABLAS - 1 or junta[j + 1] != junta[i]))
            junta[i], junta[j] = junta[j], junta[i]
    xj = junta * RASTREL + RASTREL / 2 + az.normal(0, 0.003, TABLAS)
    dj = (X - xj[filas].astype(F) + LADO / 2) % LADO - LADO / 2              # distancia al empalme, con signo
    canto = np.minimum(ANCHO / 2 - JUNTA / 2 - np.abs(V), np.abs(dj) - 0.0022)   # metros hasta el borde de la tabla

    # ---- la veta. Cada hilada es una tabla distinta: el ruido se lee corrido por filas
    def propio(campo):
        ox = az.integers(0, n, TABLAS)
        i = (np.arange(n)[None, :] + ox[filas]) % n
        return campo[np.broadcast_to(np.arange(n)[:, None], (n, n)), i]
    vag = propio(L.ruido(0.06, 0.9, 2.1, 0.0, 9.0))
    fib = propio(L.ruido(0.0032, 0.008, 0.4, 0.0, 42.0))
    agua = propio(L.ruido(0.006, 0.06, 1.1, 0.0, 30.0))
    nudo, halo, curva, corro = L.cero(), L.cero(), L.cero(), L.cero()
    for f in range(TABLAS):
        libres = []
        for _ in range(az.integers(4, 9)):
            x, r = az.uniform(0, LADO), az.uniform(0.005, 0.0125) * az.choice([1, 1, 0.6])
            if any(abs((x - q + LADO / 2) % LADO - LADO / 2) < 0.16 for q in libres):
                continue
            libres.append(x)
            y = (f + 0.5) * ANCHO + az.uniform(-0.050, 0.050)
            ix, u, v = L.ventana(x, y, 0.16, 0.055)
            dentro = np.abs(ix[0].astype(F) * L.px + L.px / 2 - (f + 0.5) * ANCHO) < ANCHO / 2
            q = np.sqrt((u / (r * 1.45)) ** 2 + (v / r) ** 2) + 0.10 * np.sin(3 * np.arctan2(v, u) + x * 9)
            nudo[ix] = np.maximum(nudo[ix], paso(1.15, 0.85, q) * dentro)
            halo[ix] = np.maximum(halo[ix], np.exp(-np.square(q / 2.0)) * dentro)
            corro[ix] = np.where(q < 1.15, 0.5 + 0.5 * np.sin(q * r * TAU / 0.0026 + 2 * np.sin(x * 31)) * paso(0.1, 0.5, q), corro[ix])
            # la veta rodea el nudo
            curva[ix] += np.sign(v) * r * 0.95 * np.exp(-np.square(u / (r * 5.5)) - np.abs(v) / (r * 2.6)) * dentro
    # aguas de corte tangencial: óvalos largos por el centro de unas tablas, rayas rectas en otras
    abre = az.uniform(0.0, 1.0, TABLAS).astype(F)[filas]
    fase = az.uniform(0, 30, TABLAS).astype(F)[filas]
    u_ = V - curva + 0.0052 * vag
    flama = np.sqrt(np.square(u_ * 1.0) + np.square(0.012 + 0.010 * abre * (1 + np.sin(X * TAU / LADO + fase))))
    anillo = np.sin(flama * TAU / (0.0088 + 0.0035 * (1 - abre)) + 1.6 * agua + fase)
    tarde = paso(0.05, 0.95, anillo * 0.72 + 0.34 * agua)                    # madera de otoño: oscura y dura, queda en relieve
    fenda = paso(2.15, 3.1, propio(L.ruido(0.0030, 0.016, 0.8, 0.0, 70.0))) * (1 - nudo)
    # fendas de testa: nacen en el empalme y se cierran a los 6-20 cm
    largo = az.uniform(0.05, 0.20, TABLAS).astype(F)[filas]
    testa = paso(1.2, 2.3, propio(L.ruido(0.0036, 0.016, 0.8, 0.0, 36.0))) * paso(1.0, 0.25, np.abs(dj) / largo)
    fenda = np.maximum(fenda, testa)

    # ---- estrías: once por tabla, con los dos cantos lisos
    s = V / 0.0118
    dentro = paso(0.0655, 0.0625, np.abs(V))
    ola = np.cos(s * TAU)
    estria = paso(0.20, 0.78, ola) * dentro                                  # 1 en el valle
    gastado = L.rango(propio(L.ruido(0.08, 1.2, 1.9, 0.0, 3.0)))             # por donde se pisa, la estría se come
    hondo = 0.0017 * (1 - 0.45 * paso(0.55, 1.0, gastado))

    # ---- tornillos: dos por rastrel, de 9 mm, algo torcidos de sitio; a los lados de un empalme hay pareja
    torn, hoyo, ox = L.cero(), L.cero(), L.cero()
    for f in range(TABLAS):
        for j in range(4):
            xs = [xj[f] - 0.016, xj[f] + 0.016] if j == junta[f] else [(j + 0.5) * RASTREL]
            for x0 in xs:
                for lado in (-1, 1):
                    x, y = x0 + az.normal(0, 0.0022), (f + 0.5) * ANCHO + lado * (0.0472 + az.normal(0, 0.0015))
                    giro, hundido = az.uniform(0, np.pi), az.uniform(0.0006, 0.0022)
                    ix, u, v = L.ventana(x, y, 0.030, 0.014)
                    q = np.hypot(u, v)
                    c, d = np.cos(giro), np.sin(giro)
                    cruz = np.minimum(np.abs(u * c + v * d), np.abs(-u * d + v * c))
                    cab = paso(0.0049, 0.0042, q)
                    torn[ix] = np.maximum(torn[ix], cab * (1 - 0.75 * paso(0.0011, 0.0006, cruz) * paso(0.0034, 0.0026, q)))
                    hoyo[ix] = np.maximum(hoyo[ix], paso(0.0066, 0.0048, q) * (hundido / 0.0022))
                    if az.random() < 0.6:                                    # lágrima de óxido y tanino, a lo largo de la veta
                        ox[ix] = np.maximum(ox[ix], az.uniform(0.3, 1.0) * np.exp(-np.square(u / 0.011) - np.square(v / 0.0042)) * (1 - cab))

    # ---- alturas
    vivo = paso(0.0, 0.0038, canto)
    combada = az.uniform(-0.0009, 0.0012, TABLAS).astype(F)[filas] * (1 - np.square(V / (ANCHO / 2)))
    nivel = az.normal(0, 0.0005, TABLAS).astype(F)[filas]
    h = nivel + combada - hondo * estria + 0.00022 * tarde * (1 - 0.4 * estria) + 0.00008 * fib + 0.0005 * nudo - 0.0017 * fenda
    h = h - 0.0022 * hoyo * (1 - 0.35 * torn) - 0.0022 * (1 - vivo) ** 1.5
    fuera = paso(0.0002, -0.0006, canto)
    h = h * (1 - fuera) - 0.0115 * fuera

    # ---- color: pino curado en autoclave (miel verdosa) que el sol vuelve gris plata; el nudo y la testa, oscuros
    edad = az.beta(1.6, 1.5, TABLAS).astype(F)[filas]                        # unas tablas son más nuevas que otras
    miel = mezcla(lin('#c9a273'), lin('#b48d60'), L.rango(vag))
    miel = mezcla(miel, lin('#8a6340'), tarde * 0.60)
    plata = mezcla(lin('#b3a791'), lin('#8b8071'), tarde * 0.75)
    sol = np.clip(0.30 + 0.60 * edad + 0.20 * (gastado - 0.5) + 0.10 * (tarde - 0.5), 0, 1)
    col = mezcla(miel, plata, paso(0.1, 0.95, sol))
    col = mezcla(col, lin('#8d8a55'), 0.10 * (1 - edad))                    # verdín del tratamiento en las nuevas
    col = col * (1 + 0.085 * fib + az.normal(0, 0.055, TABLAS).astype(F)[filas])[..., None]
    col = mezcla(col, lin('#7d4f2a'), 0.50 * halo * (1 - 0.5 * edad))
    col = mezcla(col, mezcla(mezcla(lin('#6b452a'), lin('#8a6a4a'), corro), mezcla(lin('#665341'), lin('#8b7a66'), corro), edad), nudo * 0.90)
    col = mezcla(col, lin('#3c281a'), np.maximum(nudo - nudo * nudo, 0) * 2.0)      # el cerco negro del nudo suelto
    mugre = estria * (0.34 + 0.30 * L.rango(propio(L.ruido(0.03, 0.5, 1.6, 0.0, 4.0))))   # en la estría se queda el polvo y el agua
    col = mezcla(col, lin('#5d4a33'), mugre)
    col = mezcla(col, lin('#45341f'), fenda * 0.72)
    col = mezcla(col, lin('#6a5238'), 0.42 * paso(0.045, 0.0, np.abs(dj)) * (0.5 + 0.5 * edad))       # la testa bebe
    col = mezcla(col, lin('#8a6d4a'), 0.35 * paso(0.008, 0.0, canto))
    col = mezcla(col, lin('#5a3520'), ox * 0.55)
    col = mezcla(col, lin('#3a2a1b'), hoyo * 0.55 * (1 - torn))
    col = mezcla(col, lin('#a3a19b'), torn * 0.9)
    arena = estria * paso(0.62, 0.86, L.rango(propio(L.ruido(0.02, 0.35, 1.5, 0.0, 5.0)))) * 0.55    # arena clara atrapada
    col = mezcla(col, lin('#d8c6a4'), arena)
    col = mezcla(col, lin('#17110c'), fuera * 0.93)
    rug = 0.70 + 0.10 * sol + 0.05 * estria - 0.05 * tarde + 0.08 * fenda + 0.04 * fib - 0.34 * torn + 0.1 * arena
    rug = np.clip(rug * (1 - fuera) + 0.95 * fuera, 0, 1)
    guarda('mp_tarima', L, 1536, h.astype(F), col, rug, suave=0.35, liso=0.0006, cielo=0.03)


def empaqueta(salida, solo_ficha=False):
    from PIL import Image
    import procesa as P
    ruta = lambda q: os.path.join(FUENTE, f'mp_tarima_{q}')  # noqa: E731
    with open(ruta('info.json')) as f:
        info = json.load(f)
    diff, nor, orm = (Image.open(ruta(f'{q}.png')) for q in ('diff', 'nor', 'orm'))
    m = MATERIALS['mp_tarima']
    fi = P.ficha('mp_tarima', m, info, diff, orm)
    if not solo_ficha:
        a = np.asarray(nor.convert('RGB')).copy()
        a[..., 2] = 255
        o2 = orm.resize((m['res'] // 2,) * 2, Image.BOX)
        for qa, qn, qo in P.ESCALA:
            d = dict(albedo=P.codifica(diff, 'WEBP', quality=qa, method=6, exact=True), normal=P.codifica(Image.fromarray(a), 'JPEG', quality=qn, **P.RGB), orm=P.codifica(o2, 'JPEG', quality=qo, **P.RGB))
            if sum(map(len, d.values())) <= P.TOPE[m['res']]:
                break
        os.makedirs(os.path.join(salida, 'mp_tarima'), exist_ok=True)
        for q, v in d.items():
            P.escribe(os.path.join(salida, 'mp_tarima', fi['files'][q]), v)
        print(f'mp_tarima: {sum(map(len, d.values())) / 1e6:.2f} MB, calidad {qa}/{qn}/{qo}')
    P.escribe(os.path.join(salida, 'materials.mas.P.json'), json.dumps(dict(mp_tarima=fi), indent=1, ensure_ascii=False).encode())
    print('ficha:', {q: fi[q] for q in ('avg', 'avgRough', 'tile', 'pom')})


if __name__ == '__main__':
    a = sys.argv[1:]
    destino = a[a.index('--salida') + 1] if '--salida' in a else os.path.join(os.environ.get('BDB_BORRADOR', ''), 'assets', 'env', 'textures')
    if '--ficha' not in a:
        tarima(1 if '--rapido' in a else 2)
    empaqueta(destino, '--ficha' in a)

# Battle de Barrio · motor de movimiento: matemática vectorizada (numpy). Cuaterniones en orden x,y,z,w (como three.js).
import numpy as np


def qmul(a, b):
    ax, ay, az, aw = np.moveaxis(np.asarray(a), -1, 0)
    bx, by, bz, bw = np.moveaxis(np.asarray(b), -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz], -1)


def qinv(q):
    return np.asarray(q) * np.array([-1.0, -1.0, -1.0, 1.0])


def qnorm(q):
    return q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)


def qrot(q, v):
    """Gira el vector v con el cuaternión q (se difunden las dimensiones)."""
    q = np.asarray(q); v = np.asarray(v)
    u = q[..., :3]; w = q[..., 3:4]
    t = 2.0 * np.cross(np.broadcast_to(u, np.broadcast_shapes(u.shape, v.shape)), v)
    return v + w * t + np.cross(np.broadcast_to(u, t.shape), t)


def qeje(eje, ang):
    eje = np.asarray(eje, float); ang = np.asarray(ang, float)
    s = np.sin(ang * 0.5)[..., None]
    return np.concatenate([np.broadcast_to(eje, ang.shape + (3,)) * s, np.cos(ang * 0.5)[..., None]], -1)


def qentre(a, b):
    """Arco mínimo que lleva la dirección a a la dirección b."""
    a = a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
    b = b / np.maximum(np.linalg.norm(b, axis=-1, keepdims=True), 1e-12)
    a, b = np.broadcast_arrays(a, b)
    d = np.sum(a * b, -1, keepdims=True)
    q = np.concatenate([np.cross(a, b), 1.0 + d], -1)
    mal = d[..., 0] < -0.999999
    if np.any(mal):
        p = np.cross(a, np.array([1.0, 0, 0]))
        p2 = np.cross(a, np.array([0, 1.0, 0]))
        p = np.where(np.linalg.norm(p, axis=-1, keepdims=True) < 1e-3, p2, p)
        q = np.where(mal[..., None], np.concatenate([p, np.zeros_like(d)], -1), q)
    return qnorm(q)


def qslerp(a, b, t):
    t = np.asarray(t, float)
    d = np.sum(a * b, -1, keepdims=True)
    b = np.where(d < 0, -b, b)
    d = np.clip(np.abs(d), 0, 1)
    if t.ndim and t.ndim < a.ndim:
        t = t[..., None]
    th = np.arccos(d)
    s = np.sin(th)
    f = s < 1e-5
    s1 = np.where(f, 1, s)
    wa = np.where(f, 1 - t, np.sin((1 - t) * th) / s1)
    wb = np.where(f, t, np.sin(t * th) / s1)
    return qnorm(wa * a + wb * b)


def qlog(q):
    """Vector de rotación (eje · ángulo) del giro corto."""
    q = np.where(q[..., 3:4] < 0, -q, q)
    n = np.linalg.norm(q[..., :3], axis=-1, keepdims=True)
    a = 2 * np.arctan2(n, q[..., 3:4])
    return q[..., :3] * np.where(n < 1e-8, 2.0, a / np.maximum(n, 1e-12))


def qexp(v):
    a = np.linalg.norm(v, axis=-1, keepdims=True)
    k = np.where(a < 1e-8, 0.5, np.sin(a * 0.5) / np.maximum(a, 1e-12))
    return np.concatenate([v * k, np.cos(a * 0.5)], -1)


def qmat(m):
    """Matriz(ces) 3×3 → cuaternión."""
    m = np.asarray(m, float)
    t = m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2]
    c = np.stack([
        np.stack([1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2], m[..., 0, 1] + m[..., 1, 0], m[..., 0, 2] + m[..., 2, 0], m[..., 2, 1] - m[..., 1, 2]], -1),
        np.stack([m[..., 0, 1] + m[..., 1, 0], 1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2], m[..., 1, 2] + m[..., 2, 1], m[..., 0, 2] - m[..., 2, 0]], -1),
        np.stack([m[..., 0, 2] + m[..., 2, 0], m[..., 1, 2] + m[..., 2, 1], 1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2], m[..., 1, 0] - m[..., 0, 1]], -1),
        np.stack([m[..., 2, 1] - m[..., 1, 2], m[..., 0, 2] - m[..., 2, 0], m[..., 1, 0] - m[..., 0, 1], 1 + t], -1)], -2)
    k = np.argmax(np.stack([c[..., i, i] for i in range(4)], -1), -1)
    return qnorm(np.take_along_axis(c, k[..., None, None], -2)[..., 0, :])


def base_q(x, y, z):
    """Cuaternión de la base ortonormal con columnas x, y, z."""
    return qmat(np.stack([x, y, z], -1))


def continuo(q):
    """Quita los saltos de signo a lo largo del eje 0 (tiempo)."""
    d = np.sum(q[1:] * q[:-1], -1)
    s = np.cumprod(np.where(d < 0, -1.0, 1.0), 0)
    q = q.copy()
    q[1:] *= s[..., None]
    return q


def giro_eje(q, eje):
    """Componente de giro (twist) de q alrededor de un eje unitario."""
    p = np.sum(q[..., :3] * eje, -1, keepdims=True) * eje
    return qnorm(np.concatenate([p, q[..., 3:4]], -1) + np.array([0, 0, 0, 1e-12]))


def gauss(x, sigma, bucle=False):
    """Suavizado gaussiano en el eje 0 (sigma en fotogramas); los extremos se prolongan en línea recta."""
    if sigma <= 0 or len(x) < 3:
        return x.copy()
    r = max(1, int(np.ceil(sigma * 3)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    y = x.reshape(len(x), -1).astype(float)
    if bucle:
        idx = np.arange(-r, len(y) + r) % len(y)
        p = y[idx]
    else:
        i = np.minimum(np.arange(1, r + 1), len(y) - 1)
        ini = 2 * y[0] - y[i][::-1]
        fin = 2 * y[-1] - y[len(y) - 1 - i]
        p = np.concatenate([ini, y, fin])
    out = np.stack([np.convolve(p[:, c], k, 'valid') for c in range(p.shape[1])], -1)
    return out.reshape(x.shape)


def envuelve(a):
    return (np.asarray(a) + np.pi) % (2 * np.pi) - np.pi

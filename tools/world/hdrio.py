"""Minimal Radiance .hdr (RGBE) reader/writer with numpy (no external deps).
Used to analyse / edit HDRIs (sun removal, exposure) for Battle de Barrio."""
import numpy as np


def read_hdr(path):
    with open(path, 'rb') as f:
        data = f.read()
    # header
    pos = 0
    width = height = None
    flip_y = False
    while True:
        end = data.index(b'\n', pos)
        line = data[pos:end].decode('latin-1').strip()
        pos = end + 1
        if line.startswith('-Y') or line.startswith('+Y'):
            parts = line.split()
            height = int(parts[1]); width = int(parts[3])
            flip_y = parts[0] == '+Y'
            break
    buf = np.frombuffer(data, dtype=np.uint8, offset=pos)
    img = np.zeros((height, width, 4), dtype=np.uint8)
    p = 0
    for y in range(height):
        if width >= 8 and width < 32768 and buf[p] == 2 and buf[p + 1] == 2 and (buf[p + 2] & 0x80) == 0:
            sw = (int(buf[p + 2]) << 8) | int(buf[p + 3])
            assert sw == width, 'scanline width mismatch'
            p += 4
            for c in range(4):
                x = 0
                row = img[y, :, c]
                while x < width:
                    n = int(buf[p]); p += 1
                    if n > 128:
                        n -= 128
                        row[x:x + n] = buf[p]; p += 1
                    else:
                        row[x:x + n] = buf[p:p + n]; p += n
                    x += n
        else:
            img[y] = buf[p:p + width * 4].reshape(width, 4)
            p += width * 4
    e = img[..., 3].astype(np.int32)
    scale = np.where(e > 0, np.ldexp(1.0, e - 136), 0.0).astype(np.float32)
    rgb = img[..., :3].astype(np.float32) * scale[..., None]
    if flip_y:
        rgb = rgb[::-1]
    return rgb


def write_hdr(path, rgb):
    rgb = np.asarray(rgb, dtype=np.float32)
    h, w, _ = rgb.shape
    m = rgb.max(axis=2)
    mant, ex = np.frexp(m)
    valid = m > 1e-32
    scale = np.where(valid, mant * 256.0 / np.where(valid, m, 1.0), 0.0)
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(rgb * scale[..., None], 0, 255).astype(np.uint8)
    out[..., 3] = np.where(valid, ex + 128, 0).astype(np.uint8)
    with open(path, 'wb') as f:
        f.write(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n')
        f.write(f'-Y {h} +X {w}\n'.encode())
        if w < 8 or w >= 32768:
            f.write(out.tobytes())
            return
        buf = bytearray()
        for y in range(h):
            buf += bytes([2, 2, (w >> 8) & 0xFF, w & 0xFF])
            for c in range(4):
                buf += _rle(out[y, :, c])
        f.write(bytes(buf))


def _rle(row):
    """Radiance adaptive RLE of one channel of one scanline."""
    out = bytearray()
    n = len(row)
    i = 0
    row = row.tolist()
    while i < n:
        # find a run
        j = i
        while j < n and j - i < 127 and row[j] == row[i]:
            j += 1
        run = j - i
        if run >= 4:
            out += bytes([128 + run, row[i]])
            i = j
            continue
        # literal block until next run of >= 4
        k = i
        while k < n and k - i < 128:
            if k + 3 < n and row[k] == row[k + 1] == row[k + 2] == row[k + 3]:
                break
            k += 1
        out += bytes([k - i]) + bytes(row[i:k])
        i = k
    return out


def sun_info(rgb):
    """Return (u, v, elevation_deg, azimuth_deg_equirect, peak) of the brightest region."""
    h, w, _ = rgb.shape
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    idx = np.argmax(lum)
    y, x = divmod(idx, w)
    elev = 90.0 - (y + 0.5) / h * 180.0
    az = (x + 0.5) / w * 360.0
    return x, y, elev, az, float(lum[y, x])

"""Sprites: carga de imágenes del usuario y arte procedural de respaldo."""
import os

import cv2
import numpy as np

_CACHE = {}
_AA = cv2.LINE_AA


# ---------------------------------------------------------------- carga de imágenes
def leer_imagen(ruta):
    """Lee una imagen (incluye rutas con tildes en Windows). Devuelve BGR o None."""
    try:
        datos = np.fromfile(ruta, dtype=np.uint8)
        img = cv2.imdecode(datos, cv2.IMREAD_UNCHANGED)
    except Exception:
        return None
    if img is None:
        return None
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif img.shape[2] == 4:
        alfa = img[:, :, 3:4].astype(np.float32) / 255.0
        fondo = np.full(img[:, :, :3].shape, 30, np.float32)
        img = (img[:, :, :3] * alfa + fondo * (1 - alfa)).astype(np.uint8)
    return img


def _cuadrado(img):
    h, w = img.shape[:2]
    lado = min(h, w)
    y0, x0 = (h - lado) // 2, (w - lado) // 2
    return img[y0:y0 + lado, x0:x0 + lado]


def sprite_circular(img_bgr, d, color_aro=None):
    """Recorta en círculo y devuelve (imagen d×d, máscara float d×d×1)."""
    img = cv2.resize(_cuadrado(img_bgr), (d, d), interpolation=cv2.INTER_AREA)
    mascara = np.zeros((d, d), np.uint8)
    cv2.circle(mascara, (d // 2, d // 2), d // 2 - 1, 255, -1, _AA)
    if color_aro is not None:
        cv2.circle(img, (d // 2, d // 2), d // 2 - 2, color_aro, max(2, d // 12), _AA)
    return img, (mascara.astype(np.float32) / 255.0)[..., None]


def sprite_heroe(heroe, imagen_ruta, d):
    """Sprite circular del héroe: usa su imagen si existe, si no, arte procedural."""
    clave = ("heroe", heroe.clave, imagen_ruta, d)
    if clave not in _CACHE:
        img = leer_imagen(imagen_ruta) if imagen_ruta and os.path.exists(imagen_ruta) else None
        if img is None:
            img = dibujar_heroe(heroe.clave, 256)
        _CACHE[clave] = sprite_circular(img, d, heroe.color)
    return _CACHE[clave]


def imagen_doncella(dir_static, ancho, alto):
    """Busca doncella.* en static/ (o en static/predeterminados/) y la ajusta a ancho×alto."""
    clave = ("doncella", dir_static, ancho, alto)
    if clave in _CACHE:
        return _CACHE[clave]
    img = None
    if dir_static:
        for carpeta in (dir_static, os.path.join(dir_static, "predeterminados")):
            if not os.path.isdir(carpeta):
                continue
            for nombre in sorted(os.listdir(carpeta)):
                if "doncella" in nombre.lower():
                    img = leer_imagen(os.path.join(carpeta, nombre))
                    if img is not None:
                        break
            if img is not None:
                break
    if img is None:
        img = dibujar_heroe("doncella", 256)
    h, w = img.shape[:2]
    escala = max(ancho / w, alto / h)
    img = cv2.resize(img, (int(w * escala) + 1, int(h * escala) + 1), interpolation=cv2.INTER_AREA)
    y0, x0 = (img.shape[0] - alto) // 2, (img.shape[1] - ancho) // 2
    res = np.ascontiguousarray(img[y0:y0 + alto, x0:x0 + ancho])
    _CACHE[clave] = res
    return res


# ------------------------------------------------------------------- arte procedural
def _degradado(S, arriba, abajo):
    t = np.linspace(0, 1, S, dtype=np.float32)[:, None, None]
    a = np.array(arriba, np.float32)[None, None, :]
    b = np.array(abajo, np.float32)[None, None, :]
    return np.repeat(a * (1 - t) + b * t, S, axis=1).astype(np.uint8)


def _cara(img, c, y, r, piel=(150, 185, 228)):
    cv2.circle(img, (c, y), r, piel, -1, _AA)
    for dx in (-1, 1):
        cv2.circle(img, (c + dx * int(r * 0.42), y - int(r * 0.05)), max(2, r // 9), (40, 30, 30), -1, _AA)
    cv2.ellipse(img, (c, y + int(r * 0.35)), (int(r * 0.28), int(r * 0.12)), 0, 0, 180, (60, 50, 90), 3, _AA)


def dibujar_heroe(clave, S=256):
    """Retrato sencillo dibujado con OpenCV (se usa si no hay imagen del héroe)."""
    c = S // 2
    if clave == "barbaro":
        img = _degradado(S, (50, 40, 110), (20, 20, 60))
        cv2.ellipse(img, (c, S + 10), (int(S * .44), int(S * .30)), 0, 0, 360, (50, 80, 130), -1, _AA)
        _cara(img, c, int(S * .55), int(S * .20))
        cv2.ellipse(img, (c, int(S * .66)), (int(S * .19), int(S * .14)), 0, 0, 180, (40, 100, 190), -1, _AA)
        cv2.ellipse(img, (c, int(S * .46)), (int(S * .24), int(S * .19)), 0, 180, 360, (150, 150, 158), -1, _AA)
        cv2.rectangle(img, (c - int(S * .24), int(S * .44)), (c + int(S * .24), int(S * .48)), (110, 110, 118), -1)
        for s in (-1, 1):
            cuerno = np.array([(c + s * int(S * .22), int(S * .46)), (c + s * int(S * .40), int(S * .22)),
                               (c + s * int(S * .34), int(S * .12)), (c + s * int(S * .30), int(S * .30))], np.int32)
            cv2.fillConvexPoly(img, cuerno, (225, 230, 235), _AA)
    elif clave == "mago":
        img = _degradado(S, (130, 40, 90), (50, 15, 40))
        cv2.ellipse(img, (c, S + 10), (int(S * .44), int(S * .30)), 0, 0, 360, (160, 70, 100), -1, _AA)
        _cara(img, c, int(S * .56), int(S * .19))
        cv2.ellipse(img, (c, int(S * .70)), (int(S * .17), int(S * .17)), 0, 0, 180, (235, 235, 240), -1, _AA)
        sombrero = np.array([(c - int(S * .30), int(S * .44)), (c + int(S * .30), int(S * .44)),
                             (c + int(S * .06), int(S * .08))], np.int32)
        cv2.fillConvexPoly(img, sombrero, (170, 60, 90), _AA)
        cv2.ellipse(img, (c, int(S * .45)), (int(S * .34), int(S * .05)), 0, 0, 360, (130, 40, 70), -1, _AA)
        cv2.circle(img, (c + int(S * .02), int(S * .28)), int(S * .035), (80, 220, 255), -1, _AA)
    elif clave == "cronomante":
        img = _degradado(S, (110, 90, 20), (40, 30, 10))
        cv2.circle(img, (c, int(S * .46)), int(S * .36), (235, 230, 215), -1, _AA)
        cv2.circle(img, (c, int(S * .46)), int(S * .36), (60, 190, 235), 5, _AA)
        for k in range(12):
            a = k * np.pi / 6
            p1 = (c + int(np.cos(a) * S * .30), int(S * .46) + int(np.sin(a) * S * .30))
            p2 = (c + int(np.cos(a) * S * .34), int(S * .46) + int(np.sin(a) * S * .34))
            cv2.line(img, p1, p2, (60, 50, 40), 3, _AA)
        cv2.line(img, (c, int(S * .46)), (c, int(S * .26)), (50, 40, 30), 6, _AA)
        cv2.line(img, (c, int(S * .46)), (c + int(S * .17), int(S * .54)), (50, 40, 30), 5, _AA)
        cv2.ellipse(img, (c, S + 5), (int(S * .40), int(S * .26)), 0, 0, 360, (150, 120, 40), -1, _AA)
        cv2.circle(img, (c, int(S * .46)), 8, (60, 190, 235), -1, _AA)
    elif clave == "doncella":
        img = _degradado(S, (190, 150, 230), (110, 70, 160))
        cv2.ellipse(img, (c, int(S * .55)), (int(S * .27), int(S * .38)), 0, 0, 360, (60, 170, 230), -1, _AA)
        cv2.ellipse(img, (c, S + 10), (int(S * .40), int(S * .28)), 0, 0, 360, (210, 140, 90), -1, _AA)
        _cara(img, c, int(S * .50), int(S * .17))
        corona = np.array([(c - int(S * .15), int(S * .36)), (c - int(S * .15), int(S * .24)),
                           (c - int(S * .07), int(S * .31)), (c, int(S * .20)), (c + int(S * .07), int(S * .31)),
                           (c + int(S * .15), int(S * .24)), (c + int(S * .15), int(S * .36))], np.int32)
        cv2.fillConvexPoly(img, corona, (50, 200, 245), _AA)
    else:                                   # aventurero genérico
        img = _degradado(S, (110, 110, 110), (50, 50, 50))
        cv2.ellipse(img, (c, S + 10), (int(S * .42), int(S * .30)), 0, 0, 360, (90, 130, 90), -1, _AA)
        _cara(img, c, int(S * .55), int(S * .22))
        cv2.ellipse(img, (c, int(S * .45)), (int(S * .25), int(S * .16)), 0, 180, 360, (70, 100, 70), -1, _AA)
    return img

"""Texto con tildes y ñ sobre imágenes de OpenCV (cv2.putText no soporta Unicode).

Usa Pillow para rasterizar y guarda el resultado en caché, así cada frase
solo se dibuja una vez.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Fuente incluida en el proyecto (DejaVu Sans Bold, licencia libre) para que las
# tildes y la ñ se vean igual en cualquier computador, con o sin Docker.
RUTA_FUENTE = os.path.join(os.path.dirname(__file__), "fonts", "DejaVuSans-Bold.ttf")


class Textos:
    def __init__(self):
        self._fuentes = {}
        self._cache = {}

    def _fuente(self, tam):
        if tam not in self._fuentes:
            try:
                self._fuentes[tam] = ImageFont.truetype(RUTA_FUENTE, tam)
            except OSError:                                              # sin la fuente incluida
                try:
                    self._fuentes[tam] = ImageFont.load_default(size=tam)
                except TypeError:
                    self._fuentes[tam] = ImageFont.load_default()
        return self._fuentes[tam]

    def _render(self, texto, tam, color, borde):
        clave = (texto, tam, color, borde)
        hit = self._cache.get(clave)
        if hit is not None:
            return hit
        if len(self._cache) > 500:
            self._cache.clear()
        fuente = self._fuente(tam)
        grosor = max(1, tam // 12) if borde else 0
        pad = grosor + 2
        izq, arr, der, aba = fuente.getbbox(texto, stroke_width=grosor)
        w, h = der - izq + pad * 2, aba - arr + pad * 2
        origen = (pad - izq, pad - arr)

        relleno = Image.new("L", (w, h), 0)
        ImageDraw.Draw(relleno).text(origen, texto, font=fuente, fill=255)
        m_rel = np.asarray(relleno, dtype=np.float32) / 255.0
        if borde:
            contorno = Image.new("L", (w, h), 0)
            ImageDraw.Draw(contorno).text(origen, texto, font=fuente, fill=255,
                                          stroke_width=grosor, stroke_fill=255)
            m_con = np.asarray(contorno, dtype=np.float32) / 255.0
        else:
            m_con = m_rel
        alfa = np.maximum(m_rel, m_con)[..., None]
        color_arr = np.array(color, dtype=np.float32)[None, None, :]
        premult = color_arr * m_rel[..., None]        # el borde queda negro
        res = (premult, alfa, w, h)
        self._cache[clave] = res
        return res

    def medir(self, texto, tam=20, borde=False):
        _, _, w, h = self._render(texto, tam, (255, 255, 255), borde)
        return w, h

    def dibujar(self, img, texto, x, y, tam=20, color=(255, 255, 255),
                ancla="izq", alfa=1.0, borde=True):
        """Dibuja `texto` con su esquina superior-izquierda en (x, y).

        ancla: "izq" | "centro" | "der" decide a qué lado de x se alinea.
        """
        if not texto or alfa <= 0:
            return
        premult, a, w, h = self._render(texto, tam, tuple(color), borde)
        if ancla == "centro":
            x -= w // 2
        elif ancla == "der":
            x -= w
        x, y = int(x), int(y)
        H, W = img.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        sub = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
        roi = img[y0:y1, x0:x1].astype(np.float32)
        k = float(min(1.0, alfa))
        roi = roi * (1.0 - a[sub] * k) + premult[sub] * k
        img[y0:y1, x0:x1] = np.clip(roi, 0, 255).astype(np.uint8)


TEXTOS = Textos()

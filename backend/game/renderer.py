"""Dibujo de cada frame con OpenCV.

Técnica principal: el laberinto (muros, suelo) se dibuja UNA vez y se guarda en
caché; en cada frame solo se copia esa imagen y se dibujan los elementos que se
mueven. La niebla de guerra se calcula con rayos (campo de visión real, la luz
no atraviesa muros), se suaviza con un desenfoque y se mezcla solo sobre la zona
cercana al jugador, de modo que cuesta muy poco por frame.
"""
import math

import cv2
import numpy as np

from . import config as C
from . import sprites
from .engine import DERROTA, JUGANDO, VICTORIA
from .maze import MURO
from .textos import TEXTOS as T

AA = cv2.LINE_AA
N_RAYOS = 96
_COS = [math.cos(2 * math.pi * i / N_RAYOS) for i in range(N_RAYOS)]
_SIN = [math.sin(2 * math.pi * i / N_RAYOS) for i in range(N_RAYOS)]


def codificar_jpeg(frame):
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, C.CALIDAD_JPEG])
    if not ok:
        raise RuntimeError("No se pudo codificar el frame")
    return buf.tobytes()


def _pegar(dst, src, x, y):
    H, W = dst.shape[:2]
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 > x0 and y1 > y0:
        dst[y0:y1, x0:x1] = src[y0 - y:y1 - y, x0 - x:x1 - x]


def _pegar_sprite(dst, sprite, mascara, x, y):
    H, W = dst.shape[:2]
    h, w = sprite.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    s = sprite[y0 - y:y1 - y, x0 - x:x1 - x]
    m = mascara[y0 - y:y1 - y, x0 - x:x1 - x]
    roi = dst[y0:y1, x0:x1]
    roi[:] = (roi * (1.0 - m) + s * m).astype(np.uint8)


def _degradado_vertical(alto, ancho, arriba, abajo):
    t = np.linspace(0, 1, alto, dtype=np.float32)[:, None, None]
    a = np.array(arriba, np.float32)[None, None, :]
    b = np.array(abajo, np.float32)[None, None, :]
    return np.repeat(a * (1 - t) + b * t, ancho, axis=1).astype(np.uint8)


class Renderizador:
    MEMORIA = 0.42   # brillo con que se recuerdan las zonas ya exploradas

    def __init__(self, partida, dir_static=None):
        self.p = partida
        self.dir_static = dir_static
        self._gen = None
        self.cell = 0
        self.estatico = None
        self.memoria = None
        self.sprite = None
        self._grid_np = None
        self._fondo_derrota = _degradado_vertical(C.ALTO, C.ANCHO, (20, 10, 30), (10, 5, 12))
        self._fondo_victoria = _degradado_vertical(C.ALTO, C.ANCHO, (60, 40, 20), (20, 12, 8))

    # ------------------------------------------------------------------ público
    def dibujar(self):
        p = self.p
        with p.lock:
            ahora = p.reloj()
            if p.estado == VICTORIA:
                return self._pantalla_victoria(ahora)
            if p.estado == DERROTA:
                return self._pantalla_derrota(ahora)
            return self._escena(ahora)

    # ---------------------------------------------------------------- preparación
    def _preparar(self):
        p = self.p
        if self._gen == p.generacion:
            return
        self.cell = max(8, min(C.ANCHO // p.cols, C.TABLERO_ALTO // p.filas))
        self.bw, self.bh = p.cols * self.cell, p.filas * self.cell
        self.ox = (C.ANCHO - self.bw) // 2
        self.oy = C.HUD_ALTO + (C.TABLERO_ALTO - self.bh) // 2
        self.tema = C.TEMAS[p.cfg["tema"]]
        self.estatico = self._construir_estatico()
        m = np.kron(p.explorado.astype(np.uint8), np.ones((self.cell, self.cell), np.uint8))
        dim = (self.estatico * self.MEMORIA).astype(np.uint8)
        dim[m == 0] = 0
        self.memoria = dim
        self.d_jugador = max(10, int(self.cell * 0.84))
        self.sprite = sprites.sprite_heroe(p.heroe, p.imagen_ruta, self.d_jugador)
        self._grid_np = np.array(p.grid, dtype=np.uint8)
        self._gen = p.generacion

    def _construir_estatico(self):
        p, cell, t = self.p, self.cell, self.tema
        img = np.empty((self.bh, self.bw, 3), np.uint8)
        img[:] = t["suelo"]
        rng = np.random.default_rng(p.generacion * 7919 + p.nivel)
        ruido = rng.integers(-9, 10, size=(p.filas, p.cols))
        for y in range(p.filas):
            for x in range(p.cols):
                x1, y1 = x * cell, y * cell
                x2, y2 = x1 + cell - 1, y1 + cell - 1
                v = int(ruido[y, x])
                if p.grid[y][x] == MURO:
                    col = tuple(int(min(255, max(0, c + v))) for c in t["muro"])
                    cv2.rectangle(img, (x1, y1), (x2, y2), col, -1)
                    cv2.rectangle(img, (x1, y1), (x2, y2), t["muro_borde"], 1)
                    cv2.line(img, (x1 + 1, y1 + 1), (x2 - 1, y1 + 1), t["muro_luz"], 1)
                    cv2.line(img, (x1 + 1, y1 + cell // 2), (x2 - 1, y1 + cell // 2), t["muro_borde"], 1)
                else:
                    col = tuple(int(min(255, max(0, c + v // 2))) for c in t["suelo"])
                    cv2.rectangle(img, (x1, y1), (x2, y2), col, -1)
                    if y > 0 and p.grid[y - 1][x] == MURO:      # sombra bajo los muros
                        banda = img[y1:y1 + max(2, cell // 4), x1:x2 + 1]
                        banda[:] = (banda * 0.68).astype(np.uint8)
        mx, my = p.meta
        centro = (int((mx + 0.5) * cell), int((my + 0.5) * cell))
        cv2.circle(img, centro, int(cell * 0.42), (30, 60, 110), -1, AA)
        cv2.circle(img, centro, int(cell * 0.42), (60, 140, 220), 2, AA)
        return img

    def _memorizar(self, cx, cy):
        cell = self.cell
        y, x = cy * cell, cx * cell
        self.memoria[y:y + cell, x:x + cell] = (self.estatico[y:y + cell, x:x + cell] * self.MEMORIA).astype(np.uint8)

    # --------------------------------------------------------------------- escena
    def _escena(self, ahora):
        p = self.p
        self._preparar()
        cell = self.cell
        vx, vy = p.pos_visual(ahora)
        revelado = ahora < p.revelado_hasta

        lit = self.estatico.copy()
        self._dibujar_meta(lit, ahora)
        self._dibujar_orbes(lit, ahora)
        self._dibujar_marca(lit, ahora)
        for g in p.guardianes:
            gx, gy = g.pos_visual(ahora)
            self._dibujar_guardian(lit, g, gx, gy, ahora)
        self._dibujar_jugador(lit, vx, vy, ahora)
        self._dibujar_particulas(lit)

        if revelado:
            tablero = lit
            radio = 0
        else:
            tablero, radio = self._niebla(lit, vx, vy, ahora)
            self._dibujar_ojos(tablero, vx, vy, radio, ahora)

        # Fundido de entrada de nivel y destello de daño
        if ahora < p.banner_hasta:
            f = 0.40 + 0.60 * min(1.0, max(0.0, (ahora - (p.banner_hasta - 0.5)) / 0.5))
            tablero = cv2.convertScaleAbs(tablero, alpha=f)
        if ahora < p.dano_hasta:
            a = 0.40 * (p.dano_hasta - ahora) / 0.4
            rojo = np.full_like(tablero, (40, 40, 225))
            tablero = cv2.addWeighted(tablero, 1 - a, rojo, a, 0)

        canvas = np.empty((C.ALTO, C.ANCHO, 3), np.uint8)
        canvas[:] = self.tema["fondo"]
        sx = sy = 0
        if ahora < p.temblor_hasta:
            amp = min(5.0, (p.temblor_hasta - ahora) * 22)
            sx, sy = int(amp * math.sin(ahora * 70)), int(amp * math.cos(ahora * 83))
        _pegar(canvas, tablero, self.ox + sx, self.oy + sy)
        self._hud(canvas, ahora)
        self._textos_flotantes(canvas, sx, sy)
        self._mensajes(canvas, ahora)
        return canvas

    # ------------------------------------------------------------ elementos del mapa
    def _centro(self, x, y):
        return int((x + 0.5) * self.cell), int((y + 0.5) * self.cell)

    def _dibujar_meta(self, lit, ahora):
        cx, cy = self._centro(*self.p.meta)
        r = self.cell * 0.42
        pulso = 0.5 + 0.5 * math.sin(ahora * 3.2)
        cv2.circle(lit, (cx, cy), int(r * (0.95 + 0.18 * pulso)), (0, 120, 240), -1, AA)
        cv2.circle(lit, (cx, cy), int(r * 0.65), (0, 190, 255), -1, AA)
        cv2.circle(lit, (cx, cy), max(2, int(r * 0.28)), (255, 255, 255), -1, AA)
        ang = (ahora * 140) % 360
        cv2.ellipse(lit, (cx, cy), (int(r * 1.15),) * 2, 0, ang, ang + 110, (255, 230, 120), 2, AA)
        cv2.ellipse(lit, (cx, cy), (int(r * 1.15),) * 2, 0, ang + 180, ang + 290, (255, 230, 120), 2, AA)

    def _dibujar_orbes(self, lit, ahora):
        cell = self.cell
        r = int(cell * 0.30)
        for x, y in self.p.orbes:
            cx = int((x + 0.5) * cell)
            cy = int((y + 0.5) * cell + math.sin(ahora * 3 + x) * cell * 0.06)
            pts = np.array([(cx, cy - r), (cx + int(r * 0.7), cy), (cx, cy + r), (cx - int(r * 0.7), cy)], np.int32)
            cv2.circle(lit, (cx, cy), int(r * (1.45 + 0.12 * math.sin(ahora * 4 + y))), (60, 150, 190), 1, AA)
            cv2.fillConvexPoly(lit, pts, (70, 210, 255), AA)
            cv2.polylines(lit, [pts], True, (255, 255, 255), 1, AA)
            cv2.circle(lit, (cx, cy), max(1, r // 5), (255, 255, 255), -1, AA)

    def _dibujar_marca(self, lit, ahora):
        if self.p.marca is None:
            return
        cx, cy = self._centro(*self.p.marca)
        r = int(self.cell * (0.36 + 0.05 * math.sin(ahora * 5)))
        cv2.circle(lit, (cx, cy), r, (255, 60, 220), 2, AA)
        cv2.line(lit, (cx, cy), (cx, cy - int(r * 0.7)), (255, 60, 220), 2, AA)
        cv2.line(lit, (cx, cy), (cx + int(r * 0.5), cy), (255, 60, 220), 2, AA)

    def _dibujar_guardian(self, lit, g, gx, gy, ahora):
        cell = self.cell
        cx = int((gx + 0.5) * cell)
        cy = int((gy + 0.5) * cell + math.sin(ahora * 4 + g.x) * cell * 0.04)
        r = int(cell * 0.40)
        aturdido = ahora < g.aturdido_hasta
        cv2.ellipse(lit, (cx, cy + int(r * 0.95)), (int(r * 0.8), max(2, int(r * 0.22))), 0, 0, 360, (10, 8, 8), -1, AA)
        cv2.circle(lit, (cx, cy), r, (60, 60, 60) if aturdido else (48, 14, 56), -1, AA)
        cv2.circle(lit, (cx, cy), r, (110, 110, 110) if aturdido else (120, 50, 160), 2, AA)
        if g.modo == "caza" and not aturdido:
            cv2.circle(lit, (cx, cy), int(r * 1.25 + 2 * math.sin(ahora * 10)), (40, 40, 230), 2, AA)
        ojo = (150, 150, 150) if aturdido else (70, 70, 255)
        for s in (-1, 1):
            cv2.circle(lit, (cx + s * int(r * 0.38), cy - int(r * 0.1)), max(2, r // 5), ojo, -1, AA)

    def _dibujar_jugador(self, lit, vx, vy, ahora):
        p = self.p
        cx, cy = self._centro(vx, vy)
        d = self.d_jugador
        if ahora < p.invulnerable_hasta and int(ahora * 14) % 2 == 0:
            return
        cv2.ellipse(lit, (cx, cy + int(d * 0.45)), (int(d * 0.38), max(2, int(d * 0.12))), 0, 0, 360, (8, 8, 8), -1, AA)
        sprite, mascara = self.sprite
        _pegar_sprite(lit, sprite, mascara, cx - d // 2, cy - d // 2)
        if ahora < p.impulso_hasta:
            cv2.circle(lit, (cx, cy), int(d * 0.62), (255, 220, 120), 2, AA)
        dx, dy = p.dir_mirada
        cv2.circle(lit, (cx + dx * int(d * 0.68), cy + dy * int(d * 0.68)), max(2, self.cell // 10),
                   p.heroe.color, -1, AA)

    def _dibujar_particulas(self, lit):
        cell = self.cell
        for x, y, _vx, _vy, vida, vmax, color in self.p.particulas:
            f = vida / vmax
            col = tuple(int(c * (0.35 + 0.65 * f)) for c in color)
            cv2.circle(lit, (int(x * cell), int(y * cell)), max(1, int(cell * 0.09 * (0.5 + f))), col, -1, AA)

    # ----------------------------------------------------------------------- niebla
    def _poligono_vision(self, pcx, pcy, radio):
        """Campo de visión: lanza rayos desde el jugador hasta que chocan con un muro."""
        cell, grid = self.cell, self.p.grid
        filas, cols = self.p.filas, self.p.cols
        cx, cy, rc = pcx / cell, pcy / cell, radio / cell
        puntos = []
        for i in range(N_RAYOS):
            dx, dy = _COS[i], _SIN[i]
            d = 0.0
            while d < rc:
                d += 0.15
                ix, iy = int(cx + dx * d), int(cy + dy * d)
                if not (0 <= ix < cols and 0 <= iy < filas) or grid[iy][ix] == MURO:
                    d += 0.55           # ilumina también la cara del muro
                    break
            puntos.append((int((cx + dx * d) * cell), int((cy + dy * d) * cell)))
        return np.array(puntos, np.int32)

    def _niebla(self, lit, vx, vy, ahora):
        p, cell = self.p, self.cell
        pcx, pcy = (vx + 0.5) * cell, (vy + 0.5) * cell
        radio = p.heroe.radio_vision * cell * (1 + 0.02 * math.sin(ahora * 9) + 0.012 * math.sin(ahora * 23.7))
        R = int(radio + cell * 1.2)
        x0, x1 = max(0, int(pcx) - R), min(self.bw, int(pcx) + R + 1)
        y0, y1 = max(0, int(pcy) - R), min(self.bh, int(pcy) + R + 1)

        mascara = np.zeros((y1 - y0, x1 - x0), np.uint8)
        pts = self._poligono_vision(pcx, pcy, radio)
        pts[:, 0] -= x0
        pts[:, 1] -= y0
        cv2.fillPoly(mascara, [pts], 255)
        self._marcar_explorado(mascara, x0, y0, pcx, pcy, radio)

        k = max(3, int(cell * 0.7)) | 1
        mascara = cv2.GaussianBlur(mascara, (k, k), 0)
        yy, xx = np.ogrid[y0:y1, x0:x1]
        dist = np.sqrt((xx - pcx) ** 2 + (yy - pcy) ** 2) / radio
        g = np.clip(1.0 - dist, 0.0, 1.0) ** 0.42
        alfa = (mascara.astype(np.float32) / 255.0) * g

        luz = lit[y0:y1, x0:x1].astype(np.float32)
        luz *= (1.0 + (np.array([0.88, 1.0, 1.18], np.float32) - 1.0) * g[..., None]) * 1.45   # antorcha: cálida y brillante
        mem = self.memoria[y0:y1, x0:x1].astype(np.float32)
        salida = mem + (luz - mem) * alfa[..., None]

        tablero = self.memoria.copy()
        tablero[y0:y1, x0:x1] = np.clip(salida, 0, 255).astype(np.uint8)
        return tablero, radio

    def _marcar_explorado(self, mascara, x0, y0, pcx, pcy, radio):
        p, cell = self.p, self.cell
        ex = p.explorado
        h, w = mascara.shape
        lim = (radio * 0.92) ** 2
        nuevos = []
        for cy in range(max(0, y0 // cell), min(p.filas - 1, (y0 + h) // cell) + 1):
            py = cy * cell + cell // 2 - y0
            if not 0 <= py < h:
                continue
            for cx in range(max(0, x0 // cell), min(p.cols - 1, (x0 + w) // cell) + 1):
                if ex[cy, cx]:
                    continue
                px = cx * cell + cell // 2 - x0
                if 0 <= px < w and mascara[py, px] and \
                        (cx * cell + cell / 2 - pcx) ** 2 + (cy * cell + cell / 2 - pcy) ** 2 <= lim:
                    nuevos.append((cx, cy))
        for cx, cy in nuevos:
            ex[cy, cx] = True
            self._memorizar(cx, cy)

    def _dibujar_ojos(self, tablero, vx, vy, radio, ahora):
        """Los guardianes cercanos pero fuera de la luz se delatan con los ojos."""
        cell = self.cell
        for g in self.p.guardianes:
            if ahora < g.aturdido_hasta:
                continue
            gx, gy = g.pos_visual(ahora)
            d = math.hypot(gx - vx, gy - vy) * cell
            if radio < d < radio * 1.9:
                k = 1.0 - (d - radio) / (radio * 0.9)
                cx, cy = self._centro(gx, gy)
                col = (int(70 * k), int(70 * k), int(255 * k))
                for s in (-1, 1):
                    cv2.circle(tablero, (cx + s * int(cell * 0.15), cy - 2), max(2, cell // 11), col, -1, AA)

    # -------------------------------------------------------------------- HUD / texto
    def _minimapa(self):
        p = self.p
        mm = np.zeros((p.filas, p.cols, 3), np.uint8)
        ex = p.explorado
        mm[(self._grid_np == 0) & ex] = (170, 150, 120)
        mm[(self._grid_np == 1) & ex] = (80, 64, 52)
        if ex[p.meta[1], p.meta[0]]:
            mm[p.meta[1], p.meta[0]] = (0, 150, 255)
        mm[p.gy, p.gx] = (255, 255, 255)
        esc = max(1, min(3, 48 // p.filas))
        mm = cv2.resize(mm, (p.cols * esc, p.filas * esc), interpolation=cv2.INTER_NEAREST)
        mm = cv2.copyMakeBorder(mm, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=(120, 150, 190))
        return mm

    def _hud(self, canvas, ahora):
        p = self.p
        canvas[:C.HUD_ALTO] = (26, 20, 16)
        cv2.line(canvas, (0, C.HUD_ALTO - 1), (C.ANCHO, C.HUD_ALTO - 1), (80, 120, 170), 2)

        T.dibujar(canvas, f"Nivel {p.nivel}/{C.MAX_NIVELES}", 16, 5, 20, (90, 200, 245))
        T.dibujar(canvas, p.cfg["nombre"], 16, 32, 14, (190, 180, 160), borde=False)

        T.dibujar(canvas, p.nombre_heroe, 232, 5, 16, (235, 230, 220), borde=False)
        for i in range(C.USOS_PODER):
            centro = (240 + i * 22, 43)
            if i < p.usos:
                cv2.circle(canvas, centro, 7, p.heroe.color, -1, AA)
            cv2.circle(canvas, centro, 7, (220, 220, 220), 1, AA)
        extra = "Marca fijada" if p.marca is not None else "Espacio: poder"
        T.dibujar(canvas, extra, 290, 34, 13, (255, 120, 235) if p.marca is not None else (170, 165, 150), borde=False)

        restante = max(0.0, p.tiempo_restante(ahora))
        frac = min(1.0, restante / C.TIEMPO_NIVEL)
        if restante > 20:
            color = (110, 200, 90)
        elif restante > 10:
            color = (40, 200, 235)
        else:
            color = (60, 60, 235) if int(ahora * 4) % 2 == 0 else (110, 110, 255)
        T.dibujar(canvas, "Tiempo", 420, 5, 13, (170, 165, 150), borde=False)
        cv2.rectangle(canvas, (420, 25), (660, 45), (60, 50, 44), -1)
        cv2.rectangle(canvas, (420, 25), (420 + int(240 * frac), 45), color, -1)
        cv2.rectangle(canvas, (420, 25), (660, 45), (150, 140, 125), 1)
        T.dibujar(canvas, f"{int(math.ceil(restante))}s", 672, 22, 22, (255, 255, 255))

        T.dibujar(canvas, "Puntos", 770, 5, 13, (170, 165, 150), borde=False)
        T.dibujar(canvas, str(p.puntos), 770, 22, 22, (90, 200, 245))

        mm = self._minimapa()
        _pegar(canvas, mm, C.ANCHO - 14 - mm.shape[1], (C.HUD_ALTO - mm.shape[0]) // 2)

    def _textos_flotantes(self, canvas, sx, sy):
        for x, y, texto, vida, color in self.p.flotantes:
            T.dibujar(canvas, texto, self.ox + sx + x * self.cell, self.oy + sy + y * self.cell,
                      max(14, int(self.cell * 0.7)), color, ancla="centro", alfa=min(1.0, vida * 2))

    def _mensajes(self, canvas, ahora):
        p = self.p
        if ahora < p.banner_hasta:
            cy = C.HUD_ALTO + C.TABLERO_ALTO // 2
            T.dibujar(canvas, f"Nivel {p.nivel}", C.ANCHO // 2, cy - 70, 58, (90, 200, 245), ancla="centro")
            T.dibujar(canvas, p.cfg["nombre"], C.ANCHO // 2, cy + 5, 26, (235, 230, 220), ancla="centro")
            T.dibujar(canvas, "¡Prepárate!" if ahora < p.t_inicio else "¡Adelante!", C.ANCHO // 2, cy + 50, 20,
                      (170, 165, 150), ancla="centro", borde=False)
        if p.mensaje and ahora < p.mensaje[1]:
            alfa = min(1.0, (p.mensaje[1] - ahora) / 0.4)
            T.dibujar(canvas, p.mensaje[0], C.ANCHO // 2, C.HUD_ALTO + 14, 32, (80, 230, 255),
                      ancla="centro", alfa=alfa)

    # --------------------------------------------------------------- pantallas finales
    def _pantalla_derrota(self, ahora):
        p = self.p
        img = self._fondo_derrota.copy()
        for i in range(46):                              # brasas que suben
            x = (i * 97 + int(ahora * 12 * (1 + i % 3))) % C.ANCHO
            y = C.ALTO - int((ahora * 35 * (1 + i % 4) + i * 53) % C.ALTO)
            cv2.circle(img, (x, y), 1 + i % 3, (30, 50 + i % 5 * 20, 200), -1, AA)
        cx = C.ANCHO // 2
        pulso = 0.65 + 0.35 * math.sin(ahora * 2.2)
        T.dibujar(img, "¡EL HECHIZO TE HA ATRAPADO!", cx, 150, 46, (70, 70, 240), ancla="centro")
        T.dibujar(img, f"El tiempo se agotó en el nivel {p.nivel_final} en la oscuridad.", cx, 232, 22,
                  (235, 235, 235), ancla="centro", borde=False)
        T.dibujar(img, f"Puntaje: {p.puntos} pts   ·   Cristales: {p.orbes_total}   ·   Golpes: {p.golpes}",
                  cx, 285, 22, (90, 200, 245), ancla="centro", borde=False)
        T.dibujar(img, "Pulsa R o «Jugar de nuevo» para reintentar.", cx, 360, 19, (210, 205, 195),
                  ancla="centro", alfa=pulso, borde=False)
        return img

    def _pantalla_victoria(self, ahora):
        p = self.p
        img = self._fondo_victoria.copy()
        colores = [(80, 220, 255), (90, 200, 90), (240, 150, 70), (200, 100, 240), (80, 120, 250)]
        for i in range(80):                              # confeti
            x = (i * 131 + int(18 * math.sin(ahora * 2 + i))) % C.ANCHO
            y = int(ahora * (60 + (i % 7) * 18) + i * 37) % C.ALTO
            cv2.rectangle(img, (x, y), (x + 4 + i % 3, y + 6), colores[i % len(colores)], -1)
        dama = sprites.imagen_doncella(self.dir_static, 240, 300)
        marco = (70, 200, 250)
        _pegar(img, dama, 90, 140)
        cv2.rectangle(img, (88, 138), (332, 442), marco, 3)
        x = 400
        T.dibujar(img, "¡VICTORIA ÉPICA!", x, 90, 52, (80, 220, 255))
        T.dibujar(img, f"Superaste los {C.MAX_NIVELES} niveles y rescataste", x, 175, 22, (255, 255, 255), borde=False)
        T.dibujar(img, "a La Dama del Tiempo.", x, 208, 22, (255, 255, 255), borde=False)
        T.dibujar(img, "¡El tiempo ha sido restaurado!", x, 262, 24, (120, 230, 120), borde=False)
        T.dibujar(img, f"{p.puntos} pts", x, 320, 54, (70, 170, 255))
        T.dibujar(img, f"Cristales: {p.orbes_total}   ·   Golpes de guardián: {p.golpes}", x, 398, 18,
                  (210, 205, 195), borde=False)
        T.dibujar(img, "Pulsa R o «Jugar de nuevo» para otra aventura.", x, 440, 17, (210, 205, 195),
                  alfa=0.6 + 0.4 * math.sin(ahora * 2.2), borde=False)
        return img

"""Lógica de la partida: estado, reglas, guardianes, orbes, puntaje.

No sabe nada de Django ni de OpenCV: se puede probar con un reloj falso.
"""
import math
import random
import threading
import time

import numpy as np

from . import config as C
from .maze import (MURO, SUELO, callejones, camino, celda_mas_lejana, distancias,
                   generar_laberinto)

JUGANDO, VICTORIA, DERROTA = "jugando", "victoria", "derrota"
VECTORES = {"w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0)}


def _interpolar(desde, hasta, t_ini, dur, ahora):
    if dur <= 0:
        return float(hasta[0]), float(hasta[1])
    t = min(1.0, max(0.0, (ahora - t_ini) / dur))
    return desde[0] + (hasta[0] - desde[0]) * t, desde[1] + (hasta[1] - desde[1]) * t


class Guardian:
    def __init__(self, x, y, ahora):
        self.x, self.y = x, y
        self.desde = (float(x), float(y))
        self.t_mov = ahora
        self.dur = 0.3
        self.proximo = ahora + 1.0
        self.modo = "patrulla"
        self.ruta = []
        self.aturdido_hasta = 0.0

    def pos_visual(self, ahora):
        return _interpolar(self.desde, (self.x, self.y), self.t_mov, self.dur, ahora)

    def mover(self, celda, ahora, intervalo):
        self.desde = self.pos_visual(ahora)
        self.x, self.y = celda
        self.t_mov = ahora
        self.dur = intervalo
        self.proximo = ahora + intervalo


class Partida:
    def __init__(self, heroe, nombre_heroe="", imagen_ruta=None, rng=None, reloj=time.monotonic):
        self.heroe = heroe
        self.nombre_heroe = nombre_heroe or heroe.titulo
        self.imagen_ruta = imagen_ruta
        self.rng = rng or random.Random()
        self.reloj = reloj
        self.lock = threading.RLock()
        self.renderizador = None            # lo asigna el registro
        self.ultimo_uso = reloj()

        self.estado = JUGANDO
        self.nivel = 0
        self.puntos = 0
        self.orbes_total = 0
        self.golpes = 0
        self.guardado = False
        self.t_fin = None
        self.nivel_final = 1

        self.mensaje = None                 # (texto, hasta)
        self.particulas = []                # [x, y, vx, vy, vida, vida_max, color]
        self.flotantes = []                 # [x, y, texto, vida, color]
        self.temblor_hasta = 0.0
        self.dano_hasta = 0.0
        self._ult_tick = reloj()
        self._cargar_nivel(1)

    # ------------------------------------------------------------------ niveles
    def _cargar_nivel(self, n):
        ahora = self.reloj()
        cfg = C.NIVELES[n]
        self.nivel, self.cfg = n, cfg
        self.nivel_final = max(self.nivel_final, n)
        self.grid = generar_laberinto(cfg["cols"], cfg["filas"], self.rng)
        self.filas, self.cols = len(self.grid), len(self.grid[0])
        self.generacion = getattr(self, "generacion", 0) + 1
        self.explorado = np.zeros((self.filas, self.cols), dtype=bool)

        self.gx = self.gy = 1
        self.desde = (1.0, 1.0)
        self.t_mov = ahora
        self.dur_mov = 0.0
        self.dir_mirada = (1, 0)
        self.buffer, self.buffer_t = None, 0.0
        self.mantenido, self.mantenido_hasta = None, 0.0
        self.proximo_paso = 0.0

        dist = distancias(self.grid, (1, 1))
        self.meta = celda_mas_lejana(dist)
        self.usos = C.USOS_PODER
        self.marca = None
        self.revelado_hasta = 0.0
        self.impulso_hasta = 0.0
        self.invulnerable_hasta = 0.0
        self.t_inicio = ahora + C.PAUSA_INTRO
        self.bonus_tiempo = 0.0
        self.orbes_nivel = 0
        self.banner_hasta = ahora + C.PAUSA_INTRO + 0.5
        self.particulas.clear()
        self.flotantes.clear()

        self.orbes = self._colocar_orbes(dist, cfg["orbes"])
        self.guardianes = self._colocar_guardianes(dist, cfg["guardianes"], ahora)
        self.libres = [(x, y) for y in range(self.filas) for x in range(self.cols)
                       if self.grid[y][x] == SUELO]

    def _colocar_orbes(self, dist, cantidad):
        prohibidas = {(1, 1), self.meta}
        cand = [c for c in callejones(self.grid) if c not in prohibidas and dist[c[1]][c[0]] >= 6]
        self.rng.shuffle(cand)
        orbes = cand[:cantidad]
        if len(orbes) < cantidad:
            resto = [(x, y) for y in range(self.filas) for x in range(self.cols)
                     if self.grid[y][x] == SUELO and (x, y) not in prohibidas
                     and (x, y) not in orbes and dist[y][x] >= 4]
            self.rng.shuffle(resto)
            orbes += resto[: cantidad - len(orbes)]
        return orbes

    def _colocar_guardianes(self, dist, cantidad, ahora):
        minimo = max(10, int(dist[self.meta[1]][self.meta[0]] * 0.4))
        cand = [(x, y) for y in range(self.filas) for x in range(self.cols)
                if self.grid[y][x] == SUELO and dist[y][x] >= minimo and (x, y) != self.meta]
        self.rng.shuffle(cand)
        elegidos = []
        for c in cand:
            if all(abs(c[0] - e[0]) + abs(c[1] - e[1]) >= 8 for e in elegidos):
                elegidos.append(c)
            if len(elegidos) == cantidad:
                break
        return [Guardian(x, y, ahora) for x, y in elegidos]

    # ------------------------------------------------------------- utilidades API
    def es_interior(self, x, y):
        return 1 <= x <= self.cols - 2 and 1 <= y <= self.filas - 2

    def invalidar_laberinto(self):
        self.generacion += 1

    def pos_visual(self, ahora):
        return _interpolar(self.desde, (self.gx, self.gy), self.t_mov, self.dur_mov, ahora)

    def mover_a(self, x, y, ahora, dur=0.12):
        self.desde = self.pos_visual(ahora)
        self.gx, self.gy = x, y
        self.t_mov, self.dur_mov = ahora, dur
        self.proximo_paso = ahora + max(dur, 0.05)

    def avisar(self, texto, ahora=None, dur=1.6):
        ahora = self.reloj() if ahora is None else ahora
        self.mensaje = (texto, ahora + dur)

    def sacudir(self, ahora, dur=0.25):
        self.temblor_hasta = ahora + dur

    def chispas(self, x, y, color, n=12, vel=3.0):
        for _ in range(n):
            ang = self.rng.uniform(0, 2 * math.pi)
            v = vel * self.rng.uniform(0.3, 1.0)
            vida = self.rng.uniform(0.35, 0.8)
            self.particulas.append([x, y, math.cos(ang) * v, math.sin(ang) * v, vida, vida, color])
        if len(self.particulas) > 220:
            del self.particulas[: len(self.particulas) - 220]

    def texto_flotante(self, x, y, texto, color):
        self.flotantes.append([x, y, texto, 1.1, color])

    def tiempo_restante(self, ahora=None):
        ahora = self.reloj() if ahora is None else ahora
        if self.t_fin is not None:
            ahora = self.t_fin
        transcurrido = max(0.0, ahora - self.t_inicio)
        return C.TIEMPO_NIVEL + self.bonus_tiempo - transcurrido

    @property
    def en_intro(self):
        return self.reloj() < self.t_inicio

    # -------------------------------------------------------------------- entrada
    def _activa(self, ahora):
        self.ultimo_uso = ahora
        return self.estado == JUGANDO and ahora >= self.t_inicio

    def pulsar(self, d):
        """Una pulsación de tecla: un paso (con pequeño buffer si aún no toca)."""
        with self.lock:
            ahora = self.reloj()
            if d not in VECTORES or not self._activa(ahora):
                return
            self.dir_mirada = VECTORES[d]
            self.buffer, self.buffer_t = VECTORES[d], ahora
            self._procesar_movimiento(ahora)

    def mantener(self, d):
        """Tecla mantenida: se refresca cada ~70 ms desde el navegador."""
        with self.lock:
            ahora = self.reloj()
            if d not in VECTORES or not self._activa(ahora):
                return
            self.dir_mirada = VECTORES[d]
            self.mantenido, self.mantenido_hasta = VECTORES[d], ahora + 0.25
            self._procesar_movimiento(ahora)

    def soltar(self):
        with self.lock:
            self.mantenido = None

    def accion(self, tecla):
        with self.lock:
            ahora = self.reloj()
            if not self._activa(ahora):
                return
            if tecla == " ":
                self._usar_poder(ahora)
            elif tecla == "c":
                self.heroe.tecla_c(self, ahora)

    def _usar_poder(self, ahora):
        if self.usos <= 0:
            self.avisar("¡SIN USOS DE PODER!", ahora)
            return
        if self.heroe.usar_poder(self, ahora):
            self.usos -= 1

    # --------------------------------------------------------------------- avance
    def actualizar(self):
        with self.lock:
            ahora = self.reloj()
            dt = min(0.1, max(0.0, ahora - self._ult_tick))
            self._ult_tick = ahora
            self._avanzar_efectos(dt)
            if self.estado != JUGANDO or ahora < self.t_inicio:
                return
            if self.tiempo_restante(ahora) <= 0:
                self._terminar(DERROTA, ahora)
                return
            self._procesar_movimiento(ahora)
            self._actualizar_guardianes(ahora)
            self._comprobar_contacto(ahora)
            self._recoger_orbes(ahora)
            self._comprobar_meta(ahora)

    def _avanzar_efectos(self, dt):
        vivas = []
        for p in self.particulas:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= 0.94
            p[3] *= 0.94
            p[4] -= dt
            if p[4] > 0:
                vivas.append(p)
        self.particulas = vivas
        for f in self.flotantes:
            f[1] -= 0.9 * dt
            f[3] -= dt
        self.flotantes = [f for f in self.flotantes if f[3] > 0]

    def _paso_jugador(self, ahora):
        return C.PASO_IMPULSO if ahora < self.impulso_hasta else C.PASO_JUGADOR

    def _procesar_movimiento(self, ahora):
        if ahora < self.proximo_paso:
            return
        vec = None
        if self.buffer is not None and ahora - self.buffer_t <= 0.35:
            vec = self.buffer
        self.buffer = None
        if vec is None and self.mantenido is not None and ahora <= self.mantenido_hasta:
            vec = self.mantenido
        if vec is None:
            return
        nx, ny = self.gx + vec[0], self.gy + vec[1]
        if 0 <= ny < self.filas and 0 <= nx < self.cols and self.grid[ny][nx] == SUELO:
            paso = self._paso_jugador(ahora)
            self.desde = self.pos_visual(ahora)
            self.gx, self.gy = nx, ny
            self.t_mov, self.dur_mov = ahora, paso * 0.95
            self.proximo_paso = ahora + paso

    # ------------------------------------------------------------------ guardianes
    def _actualizar_guardianes(self, ahora):
        px, py = self.gx, self.gy
        for g in self.guardianes:
            if ahora < g.aturdido_hasta or ahora < g.proximo:
                continue
            manhattan = abs(g.x - px) + abs(g.y - py)
            siguiente, intervalo = None, C.PASO_GUARDIAN_PATRULLA
            if g.modo == "patrulla" and manhattan <= C.AGGRO_PASOS + 2:
                ruta = camino(self.grid, (g.x, g.y), (px, py))
                if ruta and len(ruta) <= C.AGGRO_PASOS:
                    g.modo, g.ruta = "caza", []
            if g.modo == "caza":
                ruta = camino(self.grid, (g.x, g.y), (px, py)) if manhattan <= C.AGGRO_SALIDA + 2 else []
                if ruta and len(ruta) <= C.AGGRO_SALIDA:
                    siguiente, intervalo = ruta[0], C.PASO_GUARDIAN_CAZA
                else:
                    g.modo, g.ruta = "patrulla", []
            if g.modo == "patrulla":
                if not g.ruta:
                    destino = self.rng.choice(self.libres)
                    g.ruta = camino(self.grid, (g.x, g.y), destino)
                if g.ruta:
                    siguiente = g.ruta.pop(0)
            if siguiente:
                g.mover(siguiente, ahora, intervalo)
            else:
                g.proximo = ahora + 0.5

    def _comprobar_contacto(self, ahora):
        if ahora < self.invulnerable_hasta:
            return
        jx, jy = self.pos_visual(ahora)
        for g in self.guardianes:
            if ahora < g.aturdido_hasta:
                continue
            gx, gy = g.pos_visual(ahora)
            if math.hypot(gx - jx, gy - jy) < 0.65:
                pen = self.heroe.penalizacion
                self.bonus_tiempo -= pen
                self.invulnerable_hasta = ahora + C.INVULNERABLE
                g.aturdido_hasta = ahora + C.ATURDIDO
                g.modo, g.ruta = "patrulla", []
                self.golpes += 1
                self.dano_hasta = ahora + 0.4
                self.sacudir(ahora, 0.3)
                self.avisar(f"¡GUARDIÁN! -{pen}s", ahora)
                self.chispas(jx + 0.5, jy + 0.5, (60, 60, 230), 18, vel=4.0)
                return

    # ---------------------------------------------------------------------- orbes
    def _recoger_orbes(self, ahora):
        pos = (self.gx, self.gy)
        if pos in self.orbes:
            self.orbes.remove(pos)
            self.bonus_tiempo += C.BONUS_ORBE
            self.orbes_nivel += 1
            self.orbes_total += 1
            self.texto_flotante(pos[0] + 0.5, pos[1] + 0.2, f"+{C.BONUS_ORBE}s", (80, 220, 255))
            self.chispas(pos[0] + 0.5, pos[1] + 0.5, (80, 220, 255), 14)

    # ----------------------------------------------------------------------- meta
    def _comprobar_meta(self, ahora):
        if (self.gx, self.gy) != self.meta:
            return
        restante = int(max(0, self.tiempo_restante(ahora)))
        self.puntos += restante * 10 + self.usos * 100 + self.orbes_nivel * 50 + self.nivel * 200
        if self.nivel >= C.MAX_NIVELES:
            self._terminar(VICTORIA, ahora)
        else:
            self._cargar_nivel(self.nivel + 1)

    def _terminar(self, estado, ahora):
        self.estado = estado
        self.t_fin = ahora
        self.chispas(self.gx + 0.5, self.gy + 0.5,
                     (80, 220, 255) if estado == VICTORIA else (60, 60, 230), 24)

    # ----------------------------------------------------------------------- datos
    def snapshot(self):
        with self.lock:
            return {
                "estado": self.estado,
                "nivel": self.nivel,
                "max_niveles": C.MAX_NIVELES,
                "puntos": self.puntos,
                "tiempo": max(0, math.ceil(self.tiempo_restante())),
                "usos": self.usos,
                "orbes": self.orbes_total,
                "heroe": self.nombre_heroe,
                "guardado": self.guardado,
            }

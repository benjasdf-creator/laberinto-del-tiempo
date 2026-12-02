"""Héroes y poderes. Agregar un héroe = crear una clase y sumarla a HEROES."""
import unicodedata

from . import config as C
from .maze import MURO, SUELO


def normalizar(texto):
    """Minúsculas y sin tildes: 'Bárbaro' -> 'barbaro'."""
    t = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


class Heroe:
    clave = "aventurero"
    palabras = ()
    titulo = "Aventurero"
    poder = "Impulso: te mueves el doble de rápido durante 3 segundos (2 usos)."
    pasiva = "Sin pasiva: pura determinación."
    color = (200, 200, 200)        # BGR, color del aro del sprite
    radio_vision = 3.3             # en celdas
    penalizacion = C.PENALIZACION_GUARDIAN

    @classmethod
    def coincide(cls, nombre_normalizado):
        return any(p in nombre_normalizado for p in cls.palabras)

    def usar_poder(self, p, ahora):
        """Devuelve True si el poder consumió un uso."""
        p.impulso_hasta = ahora + C.DURACION_IMPULSO
        p.avisar("¡IMPULSO!", ahora)
        p.chispas(p.gx + 0.5, p.gy + 0.5, (255, 220, 120), 16)
        return True

    def tecla_c(self, p, ahora):
        pass


class Barbaro(Heroe):
    clave = "barbaro"
    palabras = ("barbaro",)
    titulo = "Bárbaro"
    poder = "Carga Berserker: arrasa hasta 3 paredes en la dirección en que miras y avanza (2 usos)."
    pasiva = "Piel de hierro: los guardianes solo te quitan 5 segundos."
    color = (50, 60, 225)
    penalizacion = 5

    def usar_poder(self, p, ahora):
        dx, dy = p.dir_mirada
        x, y = p.gx, p.gy
        avance = rotos = 0
        for _ in range(C.CARGA_CELDAS):
            nx, ny = x + dx, y + dy
            # Límites del tablero: nunca se rompe ni se pisa el muro exterior
            if not p.es_interior(nx, ny):
                break
            if p.grid[ny][nx] == MURO:
                p.grid[ny][nx] = SUELO
                rotos += 1
                p.chispas(nx + 0.5, ny + 0.5, (150, 170, 190), 10, vel=4.0)
            x, y = nx, ny
            avance += 1
        if avance == 0:
            p.avisar("¡MURO INDESTRUCTIBLE!", ahora)
            return False
        if rotos:
            p.invalidar_laberinto()
        p.mover_a(x, y, ahora, dur=0.14)
        p.sacudir(ahora, 0.25)
        p.avisar("¡CARGA BERSERKER!", ahora)
        return True


class Mago(Heroe):
    clave = "mago"
    palabras = ("mago",)
    titulo = "Mago"
    poder = "Visión Arcana: revela todo el laberinto durante 3 segundos (2 usos)."
    pasiva = "Ojos arcanos: tiene un radio de visión mucho mayor."
    color = (230, 90, 170)
    radio_vision = 4.8

    def usar_poder(self, p, ahora):
        p.revelado_hasta = ahora + C.DURACION_REVELAR
        p.avisar("¡VISIÓN ARCANA!", ahora)
        return True


class Cronomante(Heroe):
    clave = "cronomante"
    palabras = ("cronomante", "ekko", "tiempo")
    titulo = "Cronomante"
    poder = ("Marca temporal: Espacio fija una marca; Espacio otra vez rebobina hasta ella "
             "(2 rebobinados). C borra la marca.")
    pasiva = "El tiempo vuelve contigo: cada rebobinado te devuelve 3 segundos."
    color = (210, 200, 60)

    def usar_poder(self, p, ahora):
        if p.marca is None:
            p.marca = (p.gx, p.gy)
            p.avisar("¡MARCA TEMPORAL FIJADA!", ahora)
            return False                       # fijar la marca no gasta usos
        x, y = p.marca
        p.marca = None
        p.chispas(p.gx + 0.5, p.gy + 0.5, (255, 200, 80), 14)
        p.mover_a(x, y, ahora, dur=0.0)
        p.chispas(x + 0.5, y + 0.5, (255, 255, 160), 14)
        p.bonus_tiempo += 3
        p.avisar("¡REBOBINADO! +3s", ahora)
        return True

    def tecla_c(self, p, ahora):
        if p.marca is not None:
            p.marca = None
            p.avisar("¡MARCA BORRADA!", ahora)


HEROES = (Barbaro, Mago, Cronomante)


def heroe_para(nombre):
    """Elige la clase de héroe según el nombre del personaje (con o sin tildes)."""
    n = normalizar(nombre)
    for cls in HEROES:
        if cls.coincide(n):
            return cls()
    return Heroe()

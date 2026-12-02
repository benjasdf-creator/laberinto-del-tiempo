"""Registro en memoria de las partidas activas (una por sesión de navegador).

Guardar el estado en memoria evita escribir en la base de datos 20 veces por
segundo. La base de datos (PostgreSQL) se usa para lo que sí debe persistir:
héroes, sesiones, ranking y usuarios.
"""
import threading
import time

from django.conf import settings

from backend.game.engine import Partida
from backend.game.heroes import heroe_para
from backend.game.renderer import Renderizador


class Registro:
    def __init__(self, maximo=300, ttl=1800):
        self._partidas = {}
        self._streams = {}
        self._lock = threading.Lock()
        self.maximo = maximo
        self.ttl = ttl

    @staticmethod
    def _dir_static():
        return str(settings.BASE_DIR / "static")

    def nueva(self, clave, personaje):
        heroe = heroe_para(personaje.nombre)
        ruta = str(settings.BASE_DIR / "static" / personaje.imagen)
        partida = Partida(heroe, nombre_heroe=personaje.nombre, imagen_ruta=ruta)
        partida.renderizador = Renderizador(partida, self._dir_static())
        with self._lock:
            self._partidas[clave] = partida
            self._limpiar()
        return partida

    def obtener(self, clave):
        return self._partidas.get(clave)

    def nuevo_stream(self, clave):
        """Cada vez que se abre el video se invalida el anterior (evita streams zombi)."""
        with self._lock:
            token = self._streams.get(clave, 0) + 1
            self._streams[clave] = token
            return token

    def stream_vigente(self, clave, token):
        return self._streams.get(clave) == token

    def _limpiar(self):
        ahora = time.monotonic()
        for clave, partida in list(self._partidas.items()):
            if ahora - partida.ultimo_uso > self.ttl:
                del self._partidas[clave]
                self._streams.pop(clave, None)
        while len(self._partidas) > self.maximo:
            viejo = min(self._partidas, key=lambda k: self._partidas[k].ultimo_uso)
            del self._partidas[viejo]
            self._streams.pop(viejo, None)


REGISTRO = Registro()

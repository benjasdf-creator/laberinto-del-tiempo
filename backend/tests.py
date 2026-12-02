import json
import random
import tempfile
from pathlib import Path

from django.test import SimpleTestCase, TestCase

from backend.game import config as C
from backend.game.engine import DERROTA, JUGANDO, VICTORIA, Partida
from backend.game.heroes import Barbaro, Cronomante, Mago, heroe_para
from backend.game.maze import MURO, SUELO, camino, distancias, generar_laberinto
from backend.game.renderer import Renderizador, codificar_jpeg
from backend.management.commands.poblar_personajes import listar_personajes
from backend.models import Personaje, Puntaje


class RelojFalso:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def avanzar(self, dt):
        self.t += dt


def nueva_partida(heroe, semilla=7):
    reloj = RelojFalso()
    p = Partida(heroe, rng=random.Random(semilla), reloj=reloj)
    reloj.avanzar(C.PAUSA_INTRO + 0.1)     # saltar la intro del nivel
    return p, reloj


class LaberintoTests(SimpleTestCase):
    def test_todas_las_celdas_son_alcanzables_y_el_borde_es_muro(self):
        for semilla in range(10):
            g = generar_laberinto(39, 21, random.Random(semilla))
            self.assertTrue(all(g[0][x] == MURO and g[-1][x] == MURO for x in range(len(g[0]))))
            self.assertTrue(all(f[0] == MURO and f[-1] == MURO for f in g))
            dist = distancias(g, (1, 1))
            for y, fila in enumerate(g):
                for x, v in enumerate(fila):
                    if v == SUELO:
                        self.assertGreaterEqual(dist[y][x], 0)

    def test_dimensiones_pares_se_vuelven_impares(self):
        g = generar_laberinto(20, 10, random.Random(1))
        self.assertEqual((len(g[0]), len(g)), (21, 11))

    def test_camino_une_inicio_y_meta(self):
        g = generar_laberinto(27, 15, random.Random(2))
        self.assertTrue(camino(g, (1, 1), (25, 13)))


class HeroesTests(SimpleTestCase):
    def test_reconoce_nombres_con_tildes(self):
        self.assertIsInstance(heroe_para("Bárbaro"), Barbaro)
        self.assertIsInstance(heroe_para("Ekko"), Cronomante)
        self.assertIsInstance(heroe_para("MAGO oscuro"), Mago)
        self.assertEqual(heroe_para("Zed").clave, "aventurero")

    def test_carga_del_barbaro_no_sale_del_tablero(self):
        p, _ = nueva_partida(Barbaro())
        p.gx, p.gy = 1, 1
        p.dir_mirada = (-1, 0)                  # mirando al muro exterior
        borde_antes = [fila[0] for fila in p.grid]
        p.accion(" ")
        self.assertEqual((p.gx, p.gy), (1, 1))
        self.assertEqual(p.usos, C.USOS_PODER)  # no gastó el uso
        self.assertEqual([fila[0] for fila in p.grid], borde_antes)

    def test_carga_del_barbaro_rompe_hasta_3_celdas_sin_pisar_el_borde(self):
        p, _ = nueva_partida(Barbaro())
        for y in range(p.filas):
            for x in range(p.cols):
                p.grid[y][x] = MURO if (x, y) != (1, 1) else SUELO
        p.gx, p.gy, p.dir_mirada = 1, 1, (1, 0)
        p.accion(" ")
        self.assertEqual((p.gx, p.gy), (4, 1))
        self.assertTrue(all(p.grid[1][x] == SUELO for x in range(1, 5)))
        self.assertEqual(p.usos, C.USOS_PODER - 1)
        # cerca del borde derecho: se detiene en la última celda interior
        p.gx, p.gy, p.dir_mirada = p.cols - 3, 1, (1, 0)
        p.accion(" ")
        self.assertEqual(p.gx, p.cols - 2)
        self.assertEqual(p.grid[1][p.cols - 1], MURO)

    def test_cronomante_marca_no_gasta_y_rebobinar_si(self):
        p, _ = nueva_partida(Cronomante())
        p.accion(" ")
        self.assertEqual(p.marca, (1, 1))
        self.assertEqual(p.usos, C.USOS_PODER)
        p.gx, p.gy = 3, 1
        p.accion(" ")
        self.assertEqual((p.gx, p.gy), (1, 1))
        self.assertEqual(p.usos, C.USOS_PODER - 1)
        self.assertIsNone(p.marca)

    def test_tecla_c_borra_la_marca(self):
        p, _ = nueva_partida(Cronomante())
        p.accion(" ")
        p.accion("c")
        self.assertIsNone(p.marca)

    def test_mago_revela_y_los_usos_nunca_son_negativos(self):
        p, reloj = nueva_partida(Mago())
        for _ in range(5):
            p.accion(" ")
        self.assertEqual(p.usos, 0)
        self.assertGreater(p.revelado_hasta, reloj())


class PartidaTests(SimpleTestCase):
    def test_se_acaba_el_tiempo(self):
        p, reloj = nueva_partida(Mago())
        reloj.avanzar(C.TIEMPO_NIVEL + 1)
        p.actualizar()
        self.assertEqual(p.estado, DERROTA)

    def test_cristal_suma_tiempo(self):
        p, reloj = nueva_partida(Mago())
        antes = p.tiempo_restante()
        p.orbes = [(p.gx, p.gy)]
        p.actualizar()
        self.assertAlmostEqual(p.tiempo_restante() - antes, C.BONUS_ORBE, delta=0.2)
        self.assertEqual(p.orbes, [])

    def test_guardian_penaliza_y_luego_hay_invulnerabilidad(self):
        p, reloj = nueva_partida(Mago())
        g = p.guardianes[0]
        g.x, g.y, g.desde = p.gx, p.gy, (float(p.gx), float(p.gy))
        g.proximo = reloj() + 100
        antes = p.tiempo_restante()
        p.actualizar()
        self.assertAlmostEqual(antes - p.tiempo_restante(), p.heroe.penalizacion, delta=0.2)
        p.actualizar()
        self.assertAlmostEqual(antes - p.tiempo_restante(), p.heroe.penalizacion, delta=0.2)

    def test_barbaro_sufre_menos_con_los_guardianes(self):
        self.assertLess(Barbaro().penalizacion, Mago().penalizacion)

    def test_llegar_a_la_meta_pasa_de_nivel_y_gana_al_final(self):
        p, reloj = nueva_partida(Mago())
        for nivel in range(1, C.MAX_NIVELES + 1):
            self.assertEqual(p.nivel, nivel)
            p.gx, p.gy = p.meta
            p.actualizar()
            reloj.avanzar(C.PAUSA_INTRO + 0.1)
        self.assertEqual(p.estado, VICTORIA)
        self.assertGreater(p.puntos, 0)

    def test_tap_da_un_solo_paso_y_mantener_repite(self):
        p, reloj = nueva_partida(Mago())
        for y in range(p.filas):
            for x in range(p.cols):
                p.grid[y][x] = SUELO if 1 <= y <= p.filas - 2 and 1 <= x <= p.cols - 2 else MURO
        p.pulsar("d")
        reloj.avanzar(0.15)
        p.actualizar()
        self.assertEqual(p.gx, 2)
        for _ in range(10):
            reloj.avanzar(0.08)
            p.mantener("d")
            p.actualizar()
        self.assertGreater(p.gx, 5)

    def test_nunca_se_camina_a_traves_de_muros(self):
        p, reloj = nueva_partida(Mago())
        rng = random.Random(3)
        for _ in range(400):
            reloj.avanzar(0.05)
            p.pulsar(rng.choice("wasd"))
            p.actualizar()
            self.assertEqual(p.grid[p.gy][p.gx], SUELO)


class RenderTests(SimpleTestCase):
    def test_todos_los_estados_generan_frames_validos(self):
        p, reloj = nueva_partida(Cronomante())
        p.renderizador = Renderizador(p, None)
        for estado in (JUGANDO, VICTORIA, DERROTA):
            p.estado = estado
            frame = p.renderizador.dibujar()
            self.assertEqual(frame.shape, (C.ALTO, C.ANCHO, 3))
            self.assertGreater(len(codificar_jpeg(frame)), 1000)

    def test_los_tres_niveles_caben_en_el_lienzo(self):
        p, reloj = nueva_partida(Mago())
        p.renderizador = Renderizador(p, None)
        for nivel in (1, 2, 3):
            p._cargar_nivel(nivel)
            self.assertEqual(p.renderizador.dibujar().shape, (C.ALTO, C.ANCHO, 3))
            self.assertLessEqual(p.renderizador.bw, C.ANCHO)
            self.assertLessEqual(p.renderizador.bh, C.TABLERO_ALTO)

    def test_romper_muros_reconstruye_el_mapa_en_cache(self):
        p, reloj = nueva_partida(Barbaro())
        p.renderizador = Renderizador(p, None)
        p.renderizador.dibujar()
        gen = p.generacion
        p.invalidar_laberinto()
        p.renderizador.dibujar()
        self.assertNotEqual(gen, p.generacion)


class PoblarTests(SimpleTestCase):
    def test_excluye_a_la_doncella_y_agrega_respaldos(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "predeterminados").mkdir()
            for nombre in ("doncella.jpg", "Mago_AbCdEfG.png", "tesoro.jpg", "notas.txt"):
                (raiz / nombre).write_bytes(b"x")
            for clave in ("barbaro", "mago", "cronomante"):
                (raiz / "predeterminados" / f"{clave}.png").write_bytes(b"x")
            res = dict(listar_personajes(raiz))
        self.assertEqual(res["Mago"], "Mago_AbCdEfG.png")        # la imagen del usuario gana
        self.assertEqual(res["Bárbaro"], "predeterminados/barbaro.png")
        self.assertEqual(res["Cronomante"], "predeterminados/cronomante.png")
        self.assertFalse(any("oncella" in n for n in res))
        self.assertEqual(len(res), 3)


class VistasTests(TestCase):
    def setUp(self):
        self.heroe = Personaje.objects.create(nombre="Mago", imagen="predeterminados/mago.png")
        Personaje.objects.create(nombre="Bárbaro", imagen="predeterminados/barbaro.png")

    def _entrar(self):
        self.client.post(f"/api/seleccionar-personaje/{self.heroe.id}")
        return self.client.get("/tablero")

    def test_paginas_principales(self):
        for url in ("/", "/ranking"):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get("/"), "Bárbaro")

    def test_seleccionar_guarda_en_la_sesion(self):
        r = self.client.post(f"/api/seleccionar-personaje/{self.heroe.id}")
        self.assertEqual(r.json()["nombre"], "Mago")
        self.assertEqual(self.client.session["personaje_id"], self.heroe.id)

    def test_tablero_sin_heroes_redirige(self):
        Personaje.objects.all().delete()
        self.assertEqual(self.client.get("/tablero").status_code, 302)

    def test_video_en_vivo_entrega_frames_jpeg(self):
        self.assertEqual(self._entrar().status_code, 200)
        r = self.client.get("/api/stream")
        self.assertIn("multipart/x-mixed-replace", r["Content-Type"])
        it = iter(r.streaming_content)
        trozo = next(it)
        self.assertTrue(trozo.startswith(b"--frame"))
        self.assertIn(b"\xff\xd8", trozo)                     # inicio de JPEG
        r.close()

    def test_entrada_estado_y_nuevo_juego(self):
        self._entrar()
        for cuerpo in ({"tipo": "pulsar", "dir": "d"}, {"tipo": "mantener", "dir": "s"},
                       {"tipo": "soltar"}, {"tipo": "accion", "tecla": " "}):
            r = self.client.post("/api/entrada", json.dumps(cuerpo), content_type="application/json")
            self.assertEqual(r.status_code, 204)
        self.assertEqual(self.client.get("/api/estado").json()["estado"], "jugando")
        self.assertEqual(self.client.post("/api/nuevo").status_code, 204)
        self.assertEqual(self.client.get("/api/generar-imagen")["Content-Type"], "image/jpeg")

    def test_ranking_solo_guarda_una_vez_y_solo_si_termino(self):
        from backend.registro import REGISTRO
        self._entrar()
        clave = self.client.session.session_key
        r = self.client.post("/api/puntaje", json.dumps({"nombre": "Benja"}), content_type="application/json")
        self.assertEqual(r.status_code, 400)                  # aún está jugando
        partida = REGISTRO.obtener(clave)
        partida.estado, partida.puntos = VICTORIA, 1234
        r = self.client.post("/api/puntaje", json.dumps({"nombre": "  Benja  "}), content_type="application/json")
        self.assertTrue(r.json()["ok"])
        self.assertEqual(r.json()["posicion"], 1)
        r = self.client.post("/api/puntaje", json.dumps({"nombre": "Otra vez"}), content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Puntaje.objects.count(), 1)
        self.assertEqual(Puntaje.objects.get().nombre, "Benja")
        self.assertContains(self.client.get("/ranking"), "Benja")

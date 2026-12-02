import json
import time

from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from backend.game import config as C
from backend.game.engine import JUGANDO
from backend.game.heroes import heroe_para
from backend.game.renderer import codificar_jpeg
from backend.models import Personaje, Puntaje
from backend.registro import REGISTRO


# ------------------------------------------------------------------ utilidades
def _clave(request):
    """Identificador de la partida = clave de sesión (se crea si no existe)."""
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def _personaje_de_sesion(request):
    pid = request.session.get("personaje_id")
    personaje = Personaje.objects.filter(id=pid).first() if pid else None
    if personaje is None:
        personaje = Personaje.objects.first()
        if personaje:
            request.session["personaje_id"] = personaje.id
    return personaje


# ------------------------------------------------------------ selección de héroe
def seleccion_personaje(request):
    seleccionado = _personaje_de_sesion(request)
    personajes = []
    for p in Personaje.objects.all():
        h = heroe_para(p.nombre)
        personajes.append({
            "id": p.id, "nombre": p.nombre, "imagen": p.imagen,
            "clase": h.titulo, "poder": h.poder, "pasiva": h.pasiva,
            "activo": bool(seleccionado and seleccionado.id == p.id),
        })
    return render(request, "seleccion_personaje.html", {
        "personajes": personajes,
        "personaje_seleccionado": seleccionado,
    })


@require_POST
def seleccionar_personaje(request, id):
    personaje = get_object_or_404(Personaje, id=id)
    request.session["personaje_id"] = personaje.id
    return JsonResponse({"id": personaje.id, "nombre": personaje.nombre})


# ------------------------------------------------------------------- el tablero
def tablero(request):
    personaje = _personaje_de_sesion(request)
    if personaje is None:
        return redirect("seleccion_personaje")
    REGISTRO.nueva(_clave(request), personaje)       # cada visita empieza una partida nueva
    h = heroe_para(personaje.nombre)
    return render(request, "tablero.html", {
        "personaje": personaje, "heroe": h,
        "max_niveles": C.MAX_NIVELES, "tiempo_nivel": C.TIEMPO_NIVEL,
    })


def _generador_video(clave, personaje):
    """Genera el video (MJPEG): cada iteración actualiza la partida y dibuja un frame."""
    token = REGISTRO.nuevo_stream(clave)
    periodo = 1.0 / C.FPS
    periodo_pausa = 1.0 / C.FPS_PAUSA
    while REGISTRO.stream_vigente(clave, token):
        t0 = time.monotonic()
        partida = REGISTRO.obtener(clave) or REGISTRO.nueva(clave, personaje)
        partida.actualizar()
        datos = codificar_jpeg(partida.renderizador.dibujar())
        yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
               + str(len(datos)).encode() + b"\r\n\r\n" + datos + b"\r\n")
        objetivo = periodo if partida.estado == JUGANDO else periodo_pausa
        espera = objetivo - (time.monotonic() - t0)
        if espera > 0:
            time.sleep(espera)


@require_GET
def stream(request):
    clave = request.session.session_key
    personaje = _personaje_de_sesion(request)
    if not clave or personaje is None:
        return HttpResponse("Primero elige un héroe.", status=403)
    respuesta = StreamingHttpResponse(_generador_video(clave, personaje),
                                      content_type="multipart/x-mixed-replace; boundary=frame")
    respuesta["Cache-Control"] = "no-cache, no-store"
    respuesta["X-Accel-Buffering"] = "no"
    return respuesta


@require_GET
def generar_imagen(request):
    """Un solo frame JPEG del estado actual (útil para depurar o como respaldo)."""
    partida = REGISTRO.obtener(request.session.session_key or "")
    if partida is None:
        return HttpResponse("No hay partida activa", status=404)
    partida.actualizar()
    return HttpResponse(codificar_jpeg(partida.renderizador.dibujar()), content_type="image/jpeg")


@require_POST
def entrada(request):
    partida = REGISTRO.obtener(request.session.session_key or "")
    if partida is None:
        return HttpResponse(status=204)
    try:
        datos = json.loads(request.body or b"{}")
    except ValueError:
        return HttpResponse("JSON inválido", status=400)
    tipo = datos.get("tipo")
    if tipo == "pulsar":
        partida.pulsar(datos.get("dir"))
    elif tipo == "mantener":
        partida.mantener(datos.get("dir"))
    elif tipo == "soltar":
        partida.soltar()
    elif tipo == "accion":
        partida.accion(datos.get("tecla"))
    return HttpResponse(status=204)


@require_POST
def nuevo_juego(request):
    personaje = _personaje_de_sesion(request)
    if personaje is None:
        return HttpResponse("Primero elige un héroe.", status=403)
    REGISTRO.nueva(_clave(request), personaje)
    return HttpResponse(status=204)


@require_GET
def estado(request):
    partida = REGISTRO.obtener(request.session.session_key or "")
    if partida is None:
        return JsonResponse({"estado": "sin_partida"})
    return JsonResponse(partida.snapshot())


# ---------------------------------------------------------------------- ranking
@require_POST
def guardar_puntaje(request):
    partida = REGISTRO.obtener(request.session.session_key or "")
    if partida is None or partida.estado == JUGANDO:
        return JsonResponse({"ok": False, "error": "La partida aún no termina."}, status=400)
    if partida.guardado:
        return JsonResponse({"ok": False, "error": "Este puntaje ya fue guardado."}, status=400)
    try:
        nombre = str(json.loads(request.body or b"{}").get("nombre", ""))
    except ValueError:
        nombre = ""
    nombre = " ".join(nombre.split())[:24] or "Anónimo"
    with partida.lock:
        if partida.guardado:
            return JsonResponse({"ok": False, "error": "Este puntaje ya fue guardado."}, status=400)
        partida.guardado = True
        puntos, nivel = partida.puntos, partida.nivel_final
        victoria = partida.estado == "victoria"
        heroe = partida.nombre_heroe
    Puntaje.objects.create(nombre=nombre, heroe=heroe, puntos=puntos, nivel=nivel, victoria=victoria)
    posicion = Puntaje.objects.filter(puntos__gt=puntos).count() + 1
    return JsonResponse({"ok": True, "posicion": posicion})


def ranking(request):
    return render(request, "ranking.html", {"puntajes": Puntaje.objects.all()[:15]})

from django.contrib import admin
from django.urls import path

from backend import views

urlpatterns = [
    path("", views.seleccion_personaje, name="seleccion_personaje"),
    path("tablero", views.tablero, name="tablero"),
    path("ranking", views.ranking, name="ranking"),
    path("admin/", admin.site.urls),
    path("api/seleccion-personaje", views.seleccion_personaje, name="seleccion_personaje_api"),
    path("api/seleccionar-personaje/<int:id>", views.seleccionar_personaje, name="seleccionar_personaje"),
    path("api/stream", views.stream, name="stream"),
    path("api/generar-imagen", views.generar_imagen, name="generar_imagen"),
    path("api/entrada", views.entrada, name="entrada"),
    path("api/nuevo", views.nuevo_juego, name="nuevo_juego"),
    path("api/estado", views.estado, name="estado"),
    path("api/puntaje", views.guardar_puntaje, name="guardar_puntaje"),
]

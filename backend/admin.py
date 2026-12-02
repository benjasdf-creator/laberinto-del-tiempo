from django.contrib import admin

from backend.models import Personaje, Puntaje


@admin.register(Personaje)
class PersonajeAdmin(admin.ModelAdmin):
    list_display = ("nombre", "imagen")


@admin.register(Puntaje)
class PuntajeAdmin(admin.ModelAdmin):
    list_display = ("nombre", "heroe", "puntos", "nivel", "victoria", "creado")
    list_filter = ("victoria", "heroe")

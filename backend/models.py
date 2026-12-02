from django.db import models

from backend.game.heroes import heroe_para


class Personaje(models.Model):
    """Héroe seleccionable. `imagen` es el nombre del archivo dentro de static/."""

    nombre = models.CharField(max_length=50, unique=True)
    imagen = models.CharField(max_length=200, help_text="Ruta del archivo dentro de la carpeta static/")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.nombre

    @property
    def heroe(self):
        return heroe_para(self.nombre)


class Puntaje(models.Model):
    """Ranking de partidas terminadas (victorias y derrotas)."""

    nombre = models.CharField(max_length=24)
    heroe = models.CharField(max_length=50)
    puntos = models.IntegerField()
    nivel = models.PositiveSmallIntegerField(default=1)
    victoria = models.BooleanField(default=False)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-puntos", "creado"]

    def __str__(self):
        return f"{self.nombre} - {self.puntos} pts"

"""Crea un héroe por cada imagen de static/ (excepto las que no son personajes).

Uso:  python manage.py poblar_personajes
"""
import os
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from backend.game.heroes import HEROES, normalizar
from backend.models import Personaje

EXTENSIONES_VALIDAS = {".png", ".jpg", ".jpeg", ".webp"}
# Imágenes que viven en static/ pero NO son personajes seleccionables
# (la doncella solo aparece en la pantalla de victoria).
NO_SELECCIONABLES = ("doncella", "tesoro", "fondo", "background", "logo")


def es_no_seleccionable(ruta: Path) -> bool:
    n = normalizar(ruta.stem)
    return any(x in n for x in NO_SELECCIONABLES)


def formatear_nombre(nombre_archivo: str) -> str:
    # Quita sufijos aleatorios típicos de Django como "_iJwCybN" si existen
    tallo = Path(nombre_archivo).stem
    partes = tallo.split("_")
    if len(partes) > 1 and len(partes[-1]) >= 6 and not partes[-1].isdigit():
        tallo = "_".join(partes[:-1])
    return tallo.replace("-", " ").replace("_", " ").strip().title() or "Personaje"


def listar_personajes(static_dir: Path):
    """Devuelve [(nombre, ruta_relativa_en_static)] de los héroes disponibles."""
    if not static_dir.exists():
        raise FileNotFoundError(f"No existe la carpeta {static_dir}")
    res = {}
    for ruta in sorted(static_dir.iterdir()):
        if ruta.is_file() and ruta.suffix.lower() in EXTENSIONES_VALIDAS and not es_no_seleccionable(ruta):
            res[formatear_nombre(ruta.name)] = ruta.name
    # Héroes de respaldo (dibujados con OpenCV) solo para las clases que el usuario no aportó
    for cls in HEROES:
        ya_esta = any(cls.coincide(normalizar(nombre)) for nombre in res)
        respaldo = static_dir / "predeterminados" / f"{cls.clave}.png"
        if not ya_esta and respaldo.exists():
            res[cls.titulo] = f"predeterminados/{cls.clave}.png"
    if not res:
        raise FileNotFoundError(f"No se encontraron imágenes de héroes en {static_dir}")
    return list(res.items())


class Command(BaseCommand):
    help = "Crea/actualiza los héroes a partir de las imágenes de static/ y el usuario admin."

    def add_arguments(self, parser):
        parser.add_argument("--static-dir", default=None, help="Carpeta con las imágenes (por defecto: static/)")

    def handle(self, *args, **opts):
        static_dir = Path(opts["static_dir"] or settings.BASE_DIR / "static")
        heroes = listar_personajes(static_dir)
        for nombre, imagen in heroes:
            Personaje.objects.update_or_create(nombre=nombre, defaults={"imagen": imagen})
        Personaje.objects.exclude(nombre__in=[n for n, _ in heroes]).delete()
        self.stdout.write(self.style.SUCCESS(
            "Héroes disponibles: " + ", ".join(n for n, _ in heroes)))

        usuario_admin = os.environ.get("ADMIN_USER", "alumno")
        clave_admin = os.environ.get("ADMIN_PASSWORD", "usm1234")
        User = get_user_model()
        usuario, _ = User.objects.get_or_create(username=usuario_admin)
        usuario.is_staff = usuario.is_superuser = True
        usuario.set_password(clave_admin)
        usuario.save()
        self.stdout.write(f"Usuario admin listo: {usuario_admin}")

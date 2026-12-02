"""Compatibilidad con la versión anterior: `python poblar_personajes.py`.
Equivale a `python manage.py poblar_personajes`."""
import os

import django
from django.core.management import call_command

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "juego.settings")
django.setup()
call_command("poblar_personajes")

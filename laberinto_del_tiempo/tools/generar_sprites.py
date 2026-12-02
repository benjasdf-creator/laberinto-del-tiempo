"""Regenera las imágenes de respaldo de static/predeterminados/ con OpenCV.

Uso:  python tools/generar_sprites.py
"""
import os
import sys

import cv2

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from backend.game.sprites import dibujar_heroe  # noqa: E402

destino = os.path.join(RAIZ, "static", "predeterminados")
os.makedirs(destino, exist_ok=True)
for clave in ("barbaro", "mago", "cronomante", "doncella"):
    ruta = os.path.join(destino, f"{clave}.png")
    cv2.imwrite(ruta, dibujar_heroe(clave, 256))
    print("Generado", ruta)

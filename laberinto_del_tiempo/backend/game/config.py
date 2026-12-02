"""Constantes de balance y de render. Todo lo ajustable vive aquí."""

# ---------- Render ----------
ANCHO = 1000
ALTO = 580
HUD_ALTO = 56
TABLERO_ALTO = ALTO - HUD_ALTO
FPS = 24
FPS_PAUSA = 8            # fps cuando la partida ya terminó
CALIDAD_JPEG = 82

# ---------- Reglas ----------
MAX_NIVELES = 3
TIEMPO_NIVEL = 50        # segundos por nivel
USOS_PODER = 2
PAUSA_INTRO = 1.3        # segundos de "prepárate" al empezar cada nivel
BONUS_ORBE = 5           # segundos que da cada cristal de tiempo
PENALIZACION_GUARDIAN = 8

# ---------- Movimiento (segundos por celda) ----------
PASO_JUGADOR = 0.10
PASO_IMPULSO = 0.055
PASO_GUARDIAN_PATRULLA = 0.42
PASO_GUARDIAN_CAZA = 0.20
AGGRO_PASOS = 9          # a cuántos pasos de camino te detecta
AGGRO_SALIDA = 15        # a cuántos pasos te pierde
INVULNERABLE = 2.0
ATURDIDO = 2.5

# ---------- Habilidades ----------
DURACION_REVELAR = 3.0
DURACION_IMPULSO = 3.0
CARGA_CELDAS = 3

# ---------- Niveles ----------
NIVELES = {
    1: {"cols": 27, "filas": 15, "guardianes": 1, "orbes": 4,
        "nombre": "El Calabozo Olvidado", "tema": "piedra"},
    2: {"cols": 33, "filas": 19, "guardianes": 2, "orbes": 5,
        "nombre": "Las Ruinas del Reloj", "tema": "bosque"},
    3: {"cols": 39, "filas": 21, "guardianes": 3, "orbes": 6,
        "nombre": "La Grieta Temporal", "tema": "grieta"},
}

# Colores en BGR (formato de OpenCV)
TEMAS = {
    "piedra": dict(suelo=(68, 59, 52), muro=(112, 95, 80), muro_borde=(38, 30, 26),
                   muro_luz=(136, 118, 102), fondo=(26, 20, 16)),
    "bosque": dict(suelo=(44, 62, 42), muro=(68, 122, 80), muro_borde=(24, 40, 24),
                   muro_luz=(92, 146, 102), fondo=(18, 24, 16)),
    "grieta": dict(suelo=(66, 40, 54), muro=(150, 80, 126), muro_borde=(48, 20, 38),
                   muro_luz=(176, 108, 150), fondo=(24, 12, 20)),
}

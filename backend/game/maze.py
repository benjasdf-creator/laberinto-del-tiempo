"""Generación y análisis de laberintos (sin dependencias de Django ni OpenCV)."""
import random
from collections import deque

MURO = 1
SUELO = 0
_DIRS = ((0, -1), (0, 1), (-1, 0), (1, 0))


def _impar(n):
    return n if n % 2 else n + 1


def generar_laberinto(cols, filas, rng=None, bucles=0.08):
    """Laberinto perfecto (DFS iterativo) + algunos bucles para tener rutas alternativas.

    Devuelve una lista de listas: grid[y][x] con MURO (1) o SUELO (0).
    El borde exterior siempre es muro; la celda (1, 1) siempre es suelo.
    """
    rng = rng or random.Random()
    w, h = _impar(cols), _impar(filas)
    grid = [[MURO] * w for _ in range(h)]
    grid[1][1] = SUELO
    pila = [(1, 1)]
    while pila:
        x, y = pila[-1]
        vecinos = []
        for dx, dy in _DIRS:
            nx, ny = x + dx * 2, y + dy * 2
            if 0 < nx < w - 1 and 0 < ny < h - 1 and grid[ny][nx] == MURO:
                vecinos.append((nx, ny, dx, dy))
        if vecinos:
            nx, ny, dx, dy = rng.choice(vecinos)
            grid[y + dy][x + dx] = SUELO
            grid[ny][nx] = SUELO
            pila.append((nx, ny))
        else:
            pila.pop()
    if bucles > 0:
        _abrir_bucles(grid, w, h, bucles, rng)
    return grid


def _abrir_bucles(grid, w, h, proporcion, rng):
    candidatos = []
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if grid[y][x] != MURO:
                continue
            if x % 2 == 0 and y % 2 == 1 and grid[y][x - 1] == SUELO and grid[y][x + 1] == SUELO:
                candidatos.append((x, y))
            elif x % 2 == 1 and y % 2 == 0 and grid[y - 1][x] == SUELO and grid[y + 1][x] == SUELO:
                candidatos.append((x, y))
    rng.shuffle(candidatos)
    for x, y in candidatos[: int(len(candidatos) * proporcion)]:
        grid[y][x] = SUELO


def vecinos_libres(grid, x, y):
    for dx, dy in _DIRS:
        nx, ny = x + dx, y + dy
        if 0 <= ny < len(grid) and 0 <= nx < len(grid[0]) and grid[ny][nx] == SUELO:
            yield nx, ny


def distancias(grid, origen):
    """BFS: matriz de distancias (en celdas) desde `origen`; -1 si es inalcanzable."""
    filas, cols = len(grid), len(grid[0])
    dist = [[-1] * cols for _ in range(filas)]
    ox, oy = origen
    dist[oy][ox] = 0
    cola = deque([origen])
    while cola:
        x, y = cola.popleft()
        for nx, ny in vecinos_libres(grid, x, y):
            if dist[ny][nx] < 0:
                dist[ny][nx] = dist[y][x] + 1
                cola.append((nx, ny))
    return dist


def celda_mas_lejana(dist):
    mejor, pos = -1, (1, 1)
    for y, fila in enumerate(dist):
        for x, d in enumerate(fila):
            if d > mejor:
                mejor, pos = d, (x, y)
    return pos


def camino(grid, a, b):
    """Camino más corto de `a` a `b` (sin incluir `a`). Lista vacía si no hay o a == b."""
    if a == b:
        return []
    padres = {a: None}
    cola = deque([a])
    while cola:
        actual = cola.popleft()
        if actual == b:
            break
        for vecino in vecinos_libres(grid, *actual):
            if vecino not in padres:
                padres[vecino] = actual
                cola.append(vecino)
    if b not in padres:
        return []
    ruta = []
    nodo = b
    while nodo != a:
        ruta.append(nodo)
        nodo = padres[nodo]
    ruta.reverse()
    return ruta


def callejones(grid):
    """Celdas libres con una sola salida (buenos lugares para esconder tesoros)."""
    res = []
    for y in range(1, len(grid) - 1):
        for x in range(1, len(grid[0]) - 1):
            if grid[y][x] == SUELO and sum(1 for _ in vecinos_libres(grid, x, y)) == 1:
                res.append((x, y))
    return res

# El Laberinto del Tiempo

Juego de laberintos en el que debes superar tres niveles, evitar a los guardianes y rescatar a la Dama del Tiempo antes de que se acabe el tiempo.

## Cómo ejecutar el juego

**Requisito:** tener [Docker Desktop](https://www.docker.com/products/docker-desktop/) instalado y abierto.

1. Descomprime el archivo del proyecto.
2. Abre la carpeta `laberinto_del_tiempo`.
3. Abre una terminal dentro de esa carpeta.
4. Ejecuta el siguiente comando:

   ```bash
   docker compose up --build
   ```

5. Cuando termine de iniciar, abre en tu navegador: **http://localhost:8000**
6. Elige tu personaje y selecciona **Entrar al calabozo**.

> La primera ejecución puede tardar unos minutos mientras Docker descarga e instala los componentes necesarios. Necesitas conexión a internet.

## Cómo jugar

- Llega al portal naranja para avanzar al siguiente nivel.
- Completa los tres niveles para rescatar a la Dama del Tiempo.
- Evita a los guardianes y recoge cristales para obtener tiempo adicional.
- Cada nivel tiene un límite de tiempo.

### Controles

| Tecla | Acción |
|---|---|
| `W`, `A`, `S`, `D` o flechas | Moverse |
| `Espacio` | Usar el poder del personaje |
| `C` | Borrar la marca del Cronomante |
| `R` | Reiniciar la partida |

## Para cerrar el juego

Vuelve a la terminal donde está ejecutándose y presiona `Ctrl + C`. Luego ejecuta:

```bash
docker compose down
```

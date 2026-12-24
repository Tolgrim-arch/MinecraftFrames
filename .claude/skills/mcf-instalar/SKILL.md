---
name: mcf-instalar
description: Úsala cuando MinecraftFrames no arranca o es la primera vez en esta máquina. Síntomas - "is not installed", "No module named numpy", "assets are not on this machine", "ffmpeg not found", falla la descarga, no hay red o permiso de escritura en un sandbox, o un contenedor nuevo de Claude Code, Codex o Antigravity.
---

# Instalar MinecraftFrames

Desde la raíz del repositorio, con cualquier Python 3.10 o superior:

```bash
python3 -m minecraftframes setup      # en Windows: python -m minecraftframes setup
python3 -m minecraftframes doctor     # todo en "ok" = listo
```

`setup` crea `.venv`, instala las dependencias y baja los assets oficiales (~270 MB, una sola vez). Se puede repetir sin riesgo. No hace falta activar `.venv`: cada comando `python3 -m minecraftframes ...` continúa ahí solo. Para las pruebas sí se nombra: `.venv/bin/python -m pytest` (Windows: `.venv\Scripts\python -m pytest`).

## Si algo falla

| Síntoma | Qué hacer |
| --- | --- |
| Sin red, o el sandbox la bloquea | Pide permiso de red para `setup`. Necesita `pypi.org`, `files.pythonhosted.org` y `github.com`. Después, todo funciona sin internet, menos `voice --test` |
| No se puede escribir en `~/.cache` | `MCF_CACHE=<carpeta con permiso>` delante de **todos** los comandos, no solo de `setup`. Que esté fuera del repositorio, o en `build/`, que git ignora |
| Ya hay una copia de los assets | `MCF_ASSETS=<carpeta que contiene resource_pack>` |
| `No module named minecraftframes` | No estás en la raíz del repositorio |
| No se pudo crear el entorno en Debian o Ubuntu | `apt install python3-venv` |
| `.venv` dañado | Bórralo y repite `setup` |

Los assets son de Mojang: nunca entran en un commit.

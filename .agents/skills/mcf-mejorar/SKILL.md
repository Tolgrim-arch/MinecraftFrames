---
name: mcf-mejorar
description: Úsala cuando la propia herramienta MinecraftFrames falle, estorbe o le falte algo - un traceback de minecraftframes/, un dibujo mal hecho, un mensaje poco claro, un escenario, criatura, bloque o comando nuevo - o al cambiar sus pruebas, su documentación o estas skills.
---

# Mejorar la herramienta

Una fricción encontrada haciendo un video se arregla aquí, para que no le pase al siguiente agente.

1. **Reprodúcela en pequeño**: un `video.py` de una escena, o una prueba en `tests/test_tool.py`. `MCF_DEBUG=1` enseña el traceback.
2. **Busca dónde**: la tabla al final de `AGENTS.md` dice qué hace cada archivo.
3. **Escribe la prueba y mírala fallar.** Después, arregla.
4. **Un error dice cómo corregirse**: qué está mal y qué nombres valen. `assets.suggest` y `reference.explain` ya lo hacen.
5. **Comprueba**:
   ```bash
   .venv/bin/python -m ruff check .
   .venv/bin/python -m pytest -q          # cerca de un minuto
   ```
   Si cambiaste cómo se dibuja, compara `sheet` antes y después.
6. **Documenta** en `AGENTS.md` lo que un agente tiene que saber, y en la skill que corresponda.
7. **Sube a `main`**, sin videos, audios ni assets de Mojang.

No quites funciones, escenarios ni el estilo visual sin que lo pidan.

La zona segura es obligatoria: nada nuevo que se dibuje encima del video puede salirse de ella ni traer una opción para hacerlo. Usa `keep` y `slide` de `overlay.py` y añade el caso a `FORCED` en `tests/test_tool.py`.

## Añadir

| Qué | Dónde |
| --- | --- |
| Escenario | Una función con `@stage("nombre", "alias")` en `stages/`. Las pruebas recorren sus sitios y tomas solas |
| Comando | `cmd(...)` en `_parser` y su función en `cli.py` |
| Estilo de música | Una entrada en `STYLES` de `music/song.py`, con su `bpm` y `root`, y su fila en `mcf-musical`. Las pruebas revisan sus patrones y su tempo solas |
| Aviso de `check` | `check` en `render.py`. Los tres proyectos del repositorio no deben ganar avisos falsos |

## Cambiar las skills

Se editan en `.agents/skills/`, que leen Codex y Antigravity. Después, `python3 -m minecraftframes skills` las copia a `.claude/skills/`, que lee Claude Code. No edites las copias. Las pruebas comprueban que sean iguales, que cada ejemplo con `Video(` pase `check` sin avisos y que los comandos citados existan.

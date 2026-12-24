---
name: mcf-escenas
description: Úsala al escribir o corregir escenas de un video.py de MinecraftFrames - mundos, escenarios, criaturas, jugadores, bloques, cámara, textos, luz, efectos - o cuando check o un error digan que un nombre no existe, la cámara está dentro de un bloque, alguien está enterrado o algo no se ve.
---

# Escribir escenas

`AGENTS.md` explica el lenguaje. Lo que no recuerdes, pregúntalo a la herramienta en vez de leer su código o adivinar:

```bash
python3 -m minecraftframes api                    # todo lo que se puede escribir
python3 -m minecraftframes api walk text camera.shot    # las opciones exactas de cada uno
python3 -m minecraftframes stages village         # sitios, bloques, tomas y habitantes de un escenario, y su foto
python3 -m minecraftframes assets blocks copper   # nombres que existen
python3 -m minecraftframes look lumo:default lantern    # fotos, para elegir con los ojos
```

## Orden que evita errores

1. **Lugar**: `s.stage(...)` si hay uno que sirva; si no, `World.terrain(...)` o `World.flat(...)`. Va primero: los actores se apoyan en él.
2. **Actores**, con `(x, z)` cerca de (0, 0), y sus acciones **en orden de tiempo**.
3. **Bloques y efectos** que cambian con `at`.
4. **Cámara**: `shot` sobre un actor y un `push`. `go(eye=, look=)` solo si `shot` no basta.
5. **Texto**, al final, cuando ya se sabe qué se ve.

## Ejemplo completo

```python
"""El puente: Lumo lo construye y cruza."""

from minecraftframes import Video, World

v = Video("ejemplo-puente", music="curious")

# 1. un escenario listo, con sus sitios y sus tomas
s = v.scene(4)
p = s.stage("cove")
lumo = s.mob("lumo", p["pier"]).look_at("camera", at=0.4).wave(0.8)
s.camera.shot(lumo, "full", angle=20).push(0.15, seconds=4)
s.text("¿Cómo cruzar\n§bsin mojarse?", y=0.2)

# 2. un lugar propio: el puente aparece bloque a bloque, y después lo cruza
s = v.scene(5, transition="blocks")
s.own_art = True
s.world = World.flat(40, "clover_turf", under="loam")
s.world.fill((-2, -1, -20), (2, -1, 19), "tide")
s.build((-2, 0, 0), ["#####"], {"#": "driftwood[cut=low]"}, at=0.3, every=0.25)
lumo = s.mob("lumo", (-3, 0.5), face="east")
lumo.walk((3.2, 0.5), at=1.8, seconds=2.4, then="camera").cheer(4.4, 0.6)
s.camera.go((0.2, 3.4, 17), (0.3, 1.2, 0.5), fov=50).push(0.06, seconds=5)
s.text("¡Con un puente!", at=1.8, y=0.2, enter="slam")
```

## Problemas frecuentes

| Se ve o se lee | Causa y arreglo |
| --- | --- |
| `the camera is inside a block` | Cambia `angle` o acerca el plano; en un interior propio, `w.room(a, b)` |
| `X is between the camera and...` | Otro `angle`, o `w.mow((x, z), radio)` si es pasto |
| `... is inside stone` | Da `(x, z)` en vez de `(x, y, z)`: se para sobre el suelo |
| `... is never inside the picture` | Sobra, o la cámara no lo encuadra |
| `its walk begins at ...` | La acción cae después del final: baja su `at` o alarga la escena |
| Camina de espaldas o vuelve atrás | Las acciones no están en orden de tiempo |
| El actor sale de cuadro al caminar | `shot(..., follow=True)` |
| La criatura se ve de espaldas | Miran al sur: `face="south"`, o `look_at("camera")` |
| Texto sobre la cara | Títulos en y = 0.16 a 0.25; frases en y = 0.72 a 0.76 |
| Muy oscuro | `s.light(actor, "#FFC890", power=2)` o más antorchas |

`MCF_DEBUG=1` delante de un comando enseña el error entero de Python.

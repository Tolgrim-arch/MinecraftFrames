---
name: mcf-musical
description: Úsala cuando el video vaya sincronizado con música - cortes al compás, golpes al ritmo, baile, un tema propio o un archivo mp3 o wav - o cuando los cortes no caigan en el pulso, "beats needs music with a tempo" o "no music".
---

# Videos sincronizados con música

La duración se mide en pulsos, no en segundos: `v.scene(beats=8)` y `at=s.beat(n)`. Un compás son 4 pulsos, y `s.beat(0)` es el primer pulso de la escena.

## Elegir la música

- **Compuesta por la herramienta**: `music="engine"` (112 bpm), `"arcade"` (129), `"curious"` (100) o `"tension"` (90). Dura lo que el video. `assets music` dice para qué sirve cada una.
- **Un archivo de la persona**: se deja en `projects/<nombre>/audio/` y se escribe `Video(..., music="audio/tema.mp3", bpm=124)`. git ya lo ignora: no se sube.
  - El tempo **no se detecta solo**. Pídeselo a la persona, o búscalo si es un tema publicado; no lo inventes.
  - El pulso 0 es el inicio del archivo. Si hay silencio o una introducción antes del primer golpe, recórtala con ffmpeg y usa la copia.
  - Si el archivo es más corto que el video, se repite.
- Si el tema es de otra persona, recuérdale que TikTok, Reels y Shorts pueden silenciarlo si no tiene la licencia.

## Montaje

- Escenas de 4 u 8 pulsos, y cambios de lugar al empezar un compás.
- El golpe visual cae **en** el pulso: su `at` es `s.beat(n)`. Lo que tarda en llegar (un salto, una caída) empieza antes.
- No golpees en cada pulso: marca el 0 y el 2, y guarda lo más grande para el cambio de la canción.
- Baja los efectos que compiten con la música: `sound=False` en la acción, o `music_level=0.8` en `Video`.

```python
"""Ritmo de bloques: una pista que se enciende al compás."""

from minecraftframes import Video, World

v = Video("ejemplo-ritmo", music="arcade", music_level=0.8, captions=False)

# 1. un bloque por pulso
s = v.scene(beats=8)
s.world = World.flat(48, "black_concrete")
s.place_time("night")
for i, colour in enumerate(("red", "orange", "yellow", "lime", "cyan", "blue", "purple", "pink")):
    s.place((i - 4, 0, 0), f"{colour}_wool", at=s.beat(i), sound=False)
s.light((0, 4, 5), "#FFFFFF", power=3, radius=14)
s.camera.go((0, 5, 21), (0, 1.2, 0), fov=48).push(0.1, seconds=s.beat(8))
s.text("Siente el ritmo", y=0.2, enter="slam")

# 2. el baile, con una sacudida al empezar cada compás
s = v.scene(beats=8, transition="flash")
s.own_art = True
s.world = World.flat(32, "clover_turf", under="loam")
lumo = s.mob("lumo", (-0.8, 0)).dance(0, s.beat(8))
nerea = s.mob("nerea", (0.8, 0)).dance(0, s.beat(8))
s.camera.go((0, 1.7, 6.4), (0, 1.1, 0), fov=46).orbit((0, 1.1, 0), at=0, seconds=s.beat(8), degrees=40)
for n in (0, 4):
    s.camera.shake(s.beat(n), 0.3, 0.8)
    s.burst("note", (0, 2.4, 0), s.beat(n), count=12, spread=1.0)
```

## Comprobar el ritmo

`times <nombre>` dice en qué segundo cae `beat(0)` de cada escena y los bpm. `render <nombre> --span 0-6` deja un trozo con sonido para que la persona lo oiga: dile que tú no puedes escucharlo.

---
name: mcf-musical
description: Úsala cuando el video vaya sincronizado con música - cortes al compás, golpes al ritmo, baile, un tema propio o un archivo mp3 o wav - o cuando los cortes no caigan en el pulso, "beats needs music with a tempo" o "no music".
---

# Videos sincronizados con música

La duración se mide en pulsos, no en segundos: `v.scene(beats=8)` y `at=s.beat(n)`. Un compás son 4 pulsos, y `s.beat(0)` es el primer pulso de la escena.

## Elegir la música

- **Compuesta por la herramienta**: `music="nombre"`. Dura lo que el video.

  | Estilo | bpm | Para |
  | --- | --- | --- |
  | `engine` | 112 | máquinas, cómo funciona por dentro |
  | `arcade` | 129 | videojuegos, listas de logros |
  | `curious` | 100 | cuerpo, naturaleza, un pequeño misterio |
  | `tension` | 90 | una disputa, un riesgo, una cuenta atrás |
  | `news` | 120 | noticias y tendencias |
  | `chill` | 80 | explicaciones largas con voz encima |
  | `dance` | 124 | videos musicales y bailes |
  | `funk` | 106 | rankings, humor, polémicas ligeras |
  | `epic` | 86 | historia, récords, grandes revelaciones |
  | `sunny` | 96 | curiosidades alegres, mascotas, mar |
  | `mystery` | 75 | cuevas, leyendas, lo que nadie sabe |

  Para que la persona elija de oído: `python3 -m minecraftframes music news funk` deja un mp3 de cada uno en `build/music/` (`--seconds` cambia su duración, `--out` la carpeta).
- **Un archivo de la persona**: se deja en `projects/<nombre>/audio/` y se escribe `Video(..., music="audio/tema.mp3")`. git ya lo ignora: no se sube.
  - El tempo y el primer pulso se detectan solos, y el video empieza en ese pulso. Míralos antes de escribir: `python3 -m minecraftframes tempo projects/<nombre>/audio/tema.mp3`.
  - Si dice `NOT CLEAR` (o `check` avisa), pregunta el tempo a la persona y escríbelo: `bpm=124`. Con `bpm` propio el video empieza en el segundo 0 del archivo.
  - El doble y la mitad son discutibles: si los cortes van demasiado rápidos o lentos, usa el otro tempo que da `tempo`.
  - Para empezar en el estribillo, `music_from=` segundo del archivo. Que sea el primer pulso más pulsos enteros (60 / bpm).
  - No sabe cuál de los cuatro pulsos abre el compás: si la persona oye el acento corrido, suma a `music_from` uno, dos o tres pulsos.
  - Supone un tempo constante. Si la canción lo cambia, el final se desajusta: dilo.
  - Si el archivo es más corto que el video, se repite.
- Si el tema es de otra persona, recuérdale que TikTok, Reels y Shorts pueden silenciarlo si no tiene la licencia.

## Montaje

Punto de partida ya montado al pulso: `python3 -m minecraftframes new <nombre> --type musical`.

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

# 2. saltos, con una sacudida al empezar cada compás
s = v.scene(beats=8, transition="flash")
s.world = World.flat(32, "black_concrete")
s.light((0, 4, 5), "#FFFFFF", power=3, radius=14)
left, right = s.block("yellow_concrete", (-1.2, 0, 0)), s.block("cyan_concrete", (1.2, 0, 0))
for n in range(0, 8, 2):
    left.jump(at=s.beat(n))
    right.jump(at=s.beat(n + 1))
s.camera.go((0, 2.2, 8), (0, 1.1, 0), fov=46).orbit((0, 1.1, 0), at=0, seconds=s.beat(8), degrees=40)
for n in (0, 4):
    s.camera.shake(s.beat(n), 0.3, 0.8)
    s.burst("note", (0, 2.4, 0), s.beat(n), count=12, spread=1.0)
```

## Comprobar el ritmo

`times <nombre>` dice en qué segundo cae `beat(0)` de cada escena y los bpm. `render <nombre> --span 0-6` deja un trozo con sonido para que la persona lo oiga: dile que tú no puedes escucharlo.

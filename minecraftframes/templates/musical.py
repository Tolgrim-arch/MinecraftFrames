"""Musical: todo cae en el pulso.

Golpe en el primer pulso -> un bloque por pulso -> saltos -> el cambio grande -> final que vuelve a la primera imagen.
Todo se mide en pulsos, así que sirve con cualquier tempo. Con una canción tuya: MUSICA = "audio/tema.mp3".
"""

from minecraftframes import Video, World

EJEMPLO = True                       # los textos son de muestra: cámbialos y borra esta línea
MUSICA = "arcade"
TITULO = "§eSube§r el volumen"
SUBIDA = "Ahí viene..."
GOLPE = "¡§dYA§r!"
FINAL = "Otra vez"

v = Video("plantilla-musical", music=MUSICA, music_level=0.85, captions=False)
BLOQUES = ("red_concrete", "orange_concrete", "yellow_concrete", "lime_concrete", "cyan_concrete", "light_blue_concrete", "purple_concrete", "magenta_concrete")


# ---- montaje
def lugar(s, hora="night", bloques=False):
    s.world = World.flat(40, "gray_concrete")
    s.place_time(hora)
    s.light((0, 4, 5), "#FFFFFF", power=3, radius=14)
    if bloques:
        for i, bloque in enumerate(BLOQUES):
            s.world.set((i - 4, 0, -3), bloque)


def pareja(s):
    return s.block("yellow_concrete", (-1.1, 0, 0)), s.block("cyan_concrete", (1.1, 0, 0))


def portada(s):
    lugar(s, bloques=True)
    pareja(s)
    s.camera.go((0, 2.4, 8.4), (0, 1.0, 0), fov=46).push(0.12, seconds=s.seconds)


# 1. golpe: se ve y se oye desde el pulso 0
s = v.scene(beats=4)
portada(s)
s.text(TITULO, y=0.2, enter="slam")
s.camera.shake(s.beat(0), 0.3, 1.0)
s.camera.shake(s.beat(2), 0.3, 0.6)

# 2. un bloque por pulso
s = v.scene(beats=8, transition="flash")
lugar(s)
for i, bloque in enumerate(BLOQUES):
    s.place((i - 4, 0, 0), bloque, at=s.beat(i), sound=False)
s.camera.go((0, 4.5, 16), (0, 1.2, 0), fov=54).push(0.06, seconds=s.seconds)
s.text(SUBIDA, s.beat(4), y=0.22, enter="pop")

# 3. baile
s = v.scene(beats=8, transition="blocks")
lugar(s, bloques=True)
a, b = pareja(s)
for n in range(0, 8, 2):
    a.jump(at=s.beat(n))
    b.jump(at=s.beat(n + 1))
s.camera.go((0, 2.2, 8.0), (0, 1.1, 0), fov=46).orbit((0, 1.1, 0), at=0, seconds=s.seconds, degrees=40)
for n in (0, 4):
    s.camera.shake(s.beat(n), 0.25, 0.6)

# 4. el cambio grande: de noche a mediodía
s = v.scene(beats=8, transition="zoom")
lugar(s, "noon", bloques=True)
a, b = pareja(s)
a.spin(at=s.beat(0), seconds=s.beat(4))
b.jump(at=s.beat(2))
b.jump(at=s.beat(6))
s.camera.go((-2.6, 1.4, 5.4), (0, 1.2, 0), fov=50).go((2.6, 2.6, 6.6), (0, 1.1, 0), at=0, seconds=s.seconds)
s.text(GOLPE, y=0.2, enter="slam")
s.flash(s.beat(0), 0.25, "#FFFFFF", 0.8)
for n in (0, 2, 4, 6):
    s.burst("note", (0, 2.4, 0), s.beat(n), count=12, spread=1.0)

# 5. final: la primera imagen, para que se repita
s = v.scene(beats=4, transition="flash")
portada(s)
s.text(FINAL, y=0.2, enter="pop")

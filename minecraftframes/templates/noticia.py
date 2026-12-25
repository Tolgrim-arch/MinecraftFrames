"""Noticia: qué pasó, en orden de importancia.

Titular -> qué pasó y cuándo -> antes y ahora, a la misma escala -> qué cambia para quien mira -> la fuente en pantalla y una pregunta.
El titular ya es la noticia: quien se va a los 3 segundos también se entera. ANTES y AHORA son alturas en cajas (1 a 6), a escala de la cifra.

Fuentes (dos por dato, una de ellas la original, con la fecha en que las miraste):
- ...
"""

from minecraftframes import Video, World

v = Video("plantilla-noticia", music="news", music_level=0.4)

EJEMPLO = True                       # el estudio y las cifras son inventados: cámbialos y borra esta línea
ETIQUETA = "NOTICIA"
TITULAR = "El estudio Ejemplo duplica su mapa"
QUE_PASO = "El estudio Ejemplo anunció hoy un mapa nuevo."
CIFRAS = "El mapa pasa de dos zonas a cuatro."
QUE_CAMBIA = "Si ya juegas, no tendrás que empezar de cero."
QUE_SE_MIDE = "Zonas del mapa"
CIERRE = "Falta la fecha. ¿Vas a volver a jugar?"
FUENTE = "comunicado del estudio Ejemplo"
ANTES = 2
AHORA = 4


# ---- montaje
def lugar(s, hora="morning"):
    s.world = World.flat(40, "light_gray_concrete")
    s.place_time(hora)


# 1. titular: la noticia entera en el primer fotograma
s = v.scene(3)
lugar(s, "sunset")
s.world.fill((-4, 0, -4), (-3, 3, -4), "red_concrete").fill((3, 0, -4), (4, 3, -4), "cyan_concrete")
s.camera.go((0, 3.0, 11), (0, 3.0, 0), fov=48).push(0.2, seconds=s.seconds)
s.headline(TITULAR, kicker=ETIQUETA, y=0.3)
s.sound("synth:boom", 0, 0.7)

# 2. qué pasó: algo nuevo se arma
s = v.scene(say=QUE_PASO, transition="blocks")
lugar(s)
for i in range(5):
    s.place((i - 2, 0, 0), "lime_concrete", at=0.2 + 0.3 * i)
s.camera.go((4.0, 4.5, 11.0), (0.5, 0.8, 0.5), fov=46).push(0.2, seconds=s.seconds)

# 3. antes y ahora: la tarjeta y las dos torres a la misma escala
s = v.scene(say=CIFRAS, transition="flash", after=0.8)
lugar(s)
for x, alto, color in ((-2.5, ANTES, "orange_concrete"), (0.5, AHORA, "cyan_concrete")):
    s.build((x, 0, 0), ["##"] * max(1, min(6, alto)), {"#": color}, at=0.3 if x < 0 else s.seconds * 0.45, every=0.06)
s.camera.go((0, 3.6, 16.5), (0, 4.1, 0), fov=48).push(0.06, seconds=s.seconds)
s.bars([("Antes", ANTES), ("Ahora", AHORA)], title=QUE_SE_MIDE, highlight="Ahora", y=0.19, times=[0.3, s.seconds * 0.45])

# 4. qué cambia para ti
s = v.scene(say=QUE_CAMBIA, transition="zoom")
lugar(s)
s.block("yellow_concrete", (-3, 0, 0)).move((3, 0, 0), at=0, seconds=s.seconds)
s.camera.go((0, 3.0, 10.0), (0, 0.8, 0), fov=46).push(0.15, seconds=s.seconds)

# 5. cierre: la fuente a la vista y una pregunta
s = v.scene(say=CIERRE, transition="blocks", after=1.2)
lugar(s, "sunset")
s.world.fill((-2, 0, -3), (-1, 1, -3), "red_concrete").fill((1, 0, -3), (2, 1, -3), "cyan_concrete")
s.camera.go((0, 3.0, 10.0), (0, 1.3, 0), fov=46).push(0.1, seconds=s.seconds)
s.source(FUENTE)

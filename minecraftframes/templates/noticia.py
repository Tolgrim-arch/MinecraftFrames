"""Noticia: qué pasó, en orden de importancia.

Titular -> qué pasó y cuándo -> antes y ahora, a la misma escala -> qué cambia para quien mira -> la fuente en pantalla y una pregunta.
El titular ya es la noticia: quien se va a los 3 segundos también se entera. ANTES y AHORA son alturas en cajas (1 a 6), a escala de la cifra.

Fuentes (dos por dato, una de ellas la original, con la fecha en que las miraste):
- ...
"""

from minecraftframes import Video, World

v = Video("plantilla-noticia", music="engine", music_level=0.4)

EJEMPLO = True                       # el estudio y las cifras son inventados: cámbialos y borra esta línea
ETIQUETA = "§cNOTICIA"
TITULAR = "El estudio Ejemplo duplica su mapa"
QUE_PASO = "El estudio Ejemplo anunció hoy un mapa nuevo."
CIFRAS = "El mapa pasa de dos zonas a cuatro."
QUE_CAMBIA = "Si ya juegas, no tendrás que empezar de cero."
CIERRE = "Falta la fecha. ¿Vas a volver a jugar?"
FUENTE = "Fuente: comunicado del estudio Ejemplo"
ANTES = 2
AHORA = 4


# ---- montaje
def lugar(s, hora="morning"):
    s.own_art = True
    s.world = World.flat(40, "trail", under="loam")
    s.place_time(hora)


# 1. titular: la noticia entera en el primer fotograma
s = v.scene(3)
lugar(s, "sunset")
s.world.fill((-4, 0, -4), (-3, 3, -4), "awning_coral").fill((3, 0, -4), (4, 3, -4), "awning_teal")
lumo = s.mob("lumo", (0, 0))
lumo.look_at("camera")
s.camera.shot(lumo, "full", angle=15).push(0.2, seconds=s.seconds)
s.text(ETIQUETA, y=0.14, size=7, enter="slam", back=0.7)
s.text(TITULAR, y=0.31, size=8, lines=5, width=0.82, enter="pop")
s.sound("synth:boom", 0, 0.7)

# 2. qué pasó
s = v.scene(say=QUE_PASO, transition="blocks")
p = s.stage("cove")
p.view("stall").push(0.2, seconds=s.seconds)

# 3. antes y ahora
s = v.scene(say=CIFRAS, transition="flash", after=0.8)
lugar(s)
for x, alto, caja in ((-2.5, ANTES, "crate"), (0.5, AHORA, "awning_teal")):
    s.build((x, 0, 0), ["##"] * max(1, min(6, alto)), {"#": caja}, at=0.3 if x < 0 else s.seconds * 0.45, every=0.06)
s.camera.go((0, 3.6, 16.5), (0, 2.8, 0), fov=48).push(0.06, seconds=s.seconds)
s.text("Antes", y=0.21, x=0.29, size=8, width=0.35)
s.text("§eAhora", s.seconds * 0.45, y=0.21, x=0.69, size=8, width=0.35)

# 4. qué cambia para ti
s = v.scene(say=QUE_CAMBIA, transition="zoom")
lugar(s)
nerea = s.mob("nerea", (0, 0))
pig = s.mob("woolly_pig", (-2.5, -1.5), face="east")
pig.walk((2.5, -1.5), at=0, seconds=s.seconds)
nerea.look_at("camera").nod(at=0.6)
s.camera.shot(nerea, "full", angle=-20).push(0.15, seconds=s.seconds)

# 5. cierre: la fuente a la vista y una pregunta
s = v.scene(say=CIERRE, transition="blocks", after=1.2)
lugar(s, "sunset")
lumo = s.mob("lumo", (-0.8, 0))
nerea = s.mob("nerea", (0.8, 0))
lumo.look_at("camera").wave(0.5, 1.8)
nerea.look_at("camera")
s.camera.go((0, 2.0, 8.4), (0, 1.3, 0), fov=46).push(0.1, seconds=s.seconds)
s.text(FUENTE, y=0.18, size=5, back=0.7, enter="fade")

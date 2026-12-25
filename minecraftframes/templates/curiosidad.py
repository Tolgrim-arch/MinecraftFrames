"""Curiosidad: un dato que sorprende.

Gancho (2,5 s, sin voz) -> contexto -> el dato, a la vista -> por qué pasa -> cierre que vuelve al primer plano para que se repita.
Cambia solo los textos de arriba: cada escena dura lo que su frase. Frases de menos de 14 palabras.

Fuentes (dos por dato, con la fecha en que las miraste):
- ...
"""

from minecraftframes import Video, World

v = Video("plantilla-curiosidad", music="curious")

EJEMPLO = True                       # los textos son de muestra: cámbialos y borra esta línea
GANCHO = "Esta perla §eno§r es lo que parece"
CONTEXTO = "Todos creen que sirve solo para comerciar."
DATO = "Pero además brilla sola, hasta de noche."
POR_QUE = "La razón está en el fondo del mar."
CIERRE = "Ahora mira la primera imagen otra vez."
PREGUNTA = "¿Lo sabías?"


# ---- montaje
def lugar(s, hora="morning"):
    s.own_art = True
    s.world = World.flat(32, "clover_turf", under="loam")
    s.place_time(hora)
    for x, z in ((-4, -3), (4, -4), (-5, 2), (5, 1)):
        s.world.set((x, 0, z), "meadow_bloom")


def portada(s):
    lugar(s)
    lumo = s.mob("lumo", (0, 0))
    lumo.look_at("camera")
    s.item("glow_pearl", (0.9, 0.9, 0.6), scale=1.1)
    s.camera.go((2.0, 1.8, 7.0), (0, 1.75, 0), fov=46).push(0.18, seconds=s.seconds)
    return lumo


# 1. gancho: lo más raro, ya en el primer fotograma
s = v.scene(2.5)
portada(s)
s.text(GANCHO, y=0.19, enter="slam")
s.sound("synth:boom", 0, 0.6)

# 2. contexto
s = v.scene(say=CONTEXTO, transition="blocks")
lugar(s)
nerea = s.mob("nerea", (-1, 0))
otter = s.mob("otter", (1.2, 0), face="west")
nerea.trade(otter, give="shell_coin", get="glow_pearl", at=0.1)
s.camera.go((0.4, 2.4, 8.6), (0.1, 1.2, 0), fov=46).push(0.12, seconds=s.seconds)

# 3. el dato, a la vista: de noche y de cerca
s = v.scene(say=DATO, transition="flash")
lugar(s, "night")
s.world.set((0, 0, 0), "pearl_crate")
perla = s.item("glow_pearl", (0.5, 1.25, 0.5), scale=1.1)
s.light((0.5, 2.0, 1.3), "#FFD0E8", power=3)
s.burst("spark", (0.5, 1.5, 0.5), at=0.3, count=30, spread=0.6)
s.camera.go((2.2, 2.6, 6.0), (0.5, 1.2, 0.5), fov=44).push(0.25, seconds=s.seconds)
s.sound("synth:whoosh", 0, 0.7)

# 4. por qué: bajo el agua
s = v.scene(say=POR_QUE, transition="zoom")
p = s.stage("sea_fortress")
p.view("gate").push(0.2, seconds=s.seconds)

# 5. cierre: vuelve a la portada y pregunta
s = v.scene(say=CIERRE, transition="blocks", after=1.2)
lumo = portada(s)
lumo.wave(0.6, 1.6)
s.text(PREGUNTA, y=0.19, enter="pop")

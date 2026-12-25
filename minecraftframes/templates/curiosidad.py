"""Curiosidad: un dato que sorprende.

Gancho (2,5 s, sin voz) -> contexto -> el dato, a la vista -> por qué pasa -> cierre que vuelve al primer plano para que se repita.
Cambia solo los textos de arriba: cada escena dura lo que su frase. Frases de menos de 14 palabras.

Fuentes (dos por dato, con la fecha en que las miraste):
- ...
"""

from minecraftframes import Video, World

v = Video("plantilla-curiosidad", music="curious")

EJEMPLO = True                       # los textos son de muestra: cámbialos y borra esta línea
GANCHO = "Este cubo §eno§r es lo que parece"
CONTEXTO = "Todos creen que sirve solo para decorar."
DATO = "Pero además brilla sola, hasta de noche."
POR_QUE = "La razón está en cómo se construye."
CIERRE = "Ahora mira la primera imagen otra vez."
PREGUNTA = "¿Lo sabías?"


# ---- montaje
def lugar(s, hora="morning"):
    s.world = World.flat(32, "light_gray_concrete")
    s.place_time(hora)


def portada(s):
    lugar(s)
    s.world.fill((-1, 0, -1), (1, 0, 1), "black_concrete")
    s.block("yellow_concrete", (0.5, 1.2, 0.5)).spin(at=0, seconds=s.seconds)
    s.camera.go((3.4, 3.2, 8.4), (0.5, 1.8, 0.5), fov=46).push(0.18, seconds=s.seconds)


# 1. gancho: lo más raro, ya en el primer fotograma
s = v.scene(2.5)
portada(s)
s.text(GANCHO, y=0.19, enter="slam")
s.sound("synth:boom", 0, 0.6)

# 2. contexto: una fila que se arma
s = v.scene(say=CONTEXTO, transition="blocks")
lugar(s)
for i in range(5):
    s.place((i - 2, 0, 0), "cyan_concrete", at=0.2 + 0.3 * i)
s.camera.go((3.0, 4.0, 10.0), (0.5, 1.0, 0.5), fov=46).push(0.12, seconds=s.seconds)

# 3. el dato, a la vista: de noche y de cerca
s = v.scene(say=DATO, transition="flash")
lugar(s, "night")
s.world.set((0, 0, 0), "sea_lantern")
s.light((0.5, 2.0, 1.8), "#FFD0E8", power=3)
s.burst("spark", (0.5, 1.5, 0.5), at=0.3, count=30, spread=0.6)
s.camera.go((2.4, 2.6, 5.6), (0.5, 0.8, 0.5), fov=44).push(0.25, seconds=s.seconds)
s.sound("synth:whoosh", 0, 0.7)

# 4. por qué: una torre que crece
s = v.scene(say=POR_QUE, transition="zoom")
lugar(s, "noon")
s.build((0, 0, 0), ["#"] * 5, {"#": "blue_concrete"}, at=0.3, every=0.2)
s.camera.go((4.0, 3.0, 12.0), (0.5, 2.6, 0.5), fov=46).push(0.2, seconds=s.seconds)

# 5. cierre: vuelve a la portada y pregunta
s = v.scene(say=CIERRE, transition="blocks", after=1.2)
portada(s)
s.text(PREGUNTA, y=0.19, enter="pop")

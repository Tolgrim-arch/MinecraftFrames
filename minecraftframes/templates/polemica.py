"""Polémica: dos posturas, con el mismo trato.

El choque -> qué pasó -> un lado y el otro, con el mismo encuadre y el mismo tiempo -> lo que está comprobado -> pregunta.
Cada afirmación lleva quién la dice ("según..."). No atribuyas intenciones ni delitos sin una fuente firme. Que LADO_A y LADO_B midan parecido.

Fuentes (dos por dato, incluida la respuesta de cada parte, con la fecha en que las miraste):
- ...
"""

from minecraftframes import Video, World

v = Video("plantilla-polemica", music="tension", music_level=0.45)

EJEMPLO = True                       # el estudio y el juego son inventados: cámbialos y borra esta línea
CHOQUE = "¿Cobrar §cdos veces§r por un juego?"
QUE_PASO = "El estudio Ejemplo anunció un pase de pago."
NOMBRE_A = "Jugadores"
LADO_A = "Según los jugadores, eso ya venía incluido."
NOMBRE_B = "Estudio"
LADO_B = "Según el estudio, es contenido completamente nuevo."
COMPROBADO = "Lo comprobado: el juego base no cambia de precio."
PREGUNTA = "¿Y tú de qué lado estás?"


# ---- montaje
def lugar(s, hora="sunset"):
    s.world = World.flat(32, "gray_concrete")
    s.place_time(hora)
    s.world.fill((-6, 0, -5), (-1, 3, -5), "red_concrete").fill((1, 0, -5), (6, 3, -5), "cyan_concrete")


def frente_a_frente(s):
    s.block("red_concrete", (-1.3, 0, 0)).jump(at=0.6)
    s.block("cyan_concrete", (1.3, 0, 0)).jump(at=1.1)
    s.camera.go((0, 2.4, 9.6), (0, 1.5, 0), fov=46).push(0.12, seconds=s.seconds)


def postura(s, x, color_bloque, nombre, color):
    lugar(s)
    s.block(color_bloque, (x, 0, 0)).jump(at=0.5)
    s.camera.go((x, 2.4, 7.0), (x, 1.2, 0), fov=46).push(0.15, seconds=s.seconds)
    s.text(f"{color}{nombre}", y=0.18, enter="left" if x < 0 else "right", back=0.6)


# 1. el choque, en el primer fotograma
s = v.scene(3)
lugar(s)
frente_a_frente(s)
s.text(CHOQUE, y=0.2, enter="slam")
s.camera.shake(0, 0.4, 0.8)
s.sound("synth:boom", 0, 0.7)

# 2. qué pasó
s = v.scene(say=QUE_PASO, transition="blocks")
lugar(s, "noon")
s.build((-1, 0, 0), ["###", "###"], {"#": "yellow_concrete"}, at=0.3, every=0.15)
s.camera.go((3.0, 3.4, 9.0), (0.5, 1.2, 0.5), fov=46).push(0.2, seconds=s.seconds)

# 3 y 4. cada lado, igual de encuadrado
s = v.scene(say=LADO_A, transition="flash")
postura(s, -2.5, "red_concrete", NOMBRE_A, "§c")
s = v.scene(say=LADO_B, transition="flash")
postura(s, 2.5, "cyan_concrete", NOMBRE_B, "§b")

# 5. lo comprobado, con luz neutra
s = v.scene(say=COMPROBADO, transition="fade", after=0.6)
lugar(s, "noon")
frente_a_frente(s)
s.text("§aComprobado", y=0.18, back=0.6)

# 6. cierre: la pregunta para los comentarios
s = v.scene(say=PREGUNTA, transition="blocks", after=1.4)
lugar(s)
frente_a_frente(s)
s.text(f"§c{NOMBRE_A}§r o §b{NOMBRE_B}§r", y=0.18, enter="pop")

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
    s.own_art = True
    s.world = World.flat(32, "dusk_brick")
    s.place_time(hora)
    s.world.fill((-6, 0, -5), (-1, 3, -5), "awning_coral").fill((1, 0, -5), (6, 3, -5), "awning_teal")


def frente_a_frente(s):
    a = s.mob("lumo", (-0.9, 0), face="east")
    b = s.mob("nerea", (0.9, 0), face="west")
    s.camera.go((0, 2.0, 8.6), (0, 1.7, 0), fov=46).push(0.12, seconds=s.seconds)
    return a, b


def postura(s, quien, x, nombre, color):
    lugar(s)
    who = s.mob(quien, (x, 0))
    who.look_at("camera").point(at=0.5, seconds=1.2)
    s.camera.shot(who, "full", angle=0).push(0.15, seconds=s.seconds)
    s.text(f"{color}{nombre}", y=0.18, enter="left" if x < 0 else "right", back=0.6)


# 1. el choque, en el primer fotograma
s = v.scene(3)
lugar(s)
a, b = frente_a_frente(s)
a.shake(at=0.6)
b.shake(at=1.1)
s.text(CHOQUE, y=0.2, enter="slam")
s.camera.shake(0, 0.4, 0.8)
s.sound("synth:boom", 0, 0.7)

# 2. qué pasó
s = v.scene(say=QUE_PASO, transition="blocks")
lugar(s, "noon")
otter = s.mob("otter", (0, 0))
otter.look_at("camera")
s.block("crate", (1.3, 0, 0.4))
s.item("shell_coin", (0.7, 1.7, 0.8), scale=1.6)
s.camera.shot(otter, "full", angle=20).push(0.2, seconds=s.seconds)

# 3 y 4. cada lado, igual de encuadrado
s = v.scene(say=LADO_A, transition="flash")
postura(s, "lumo", -2.5, NOMBRE_A, "§c")
s = v.scene(say=LADO_B, transition="flash")
postura(s, "nerea", 2.5, NOMBRE_B, "§b")

# 5. lo comprobado, con luz neutra
s = v.scene(say=COMPROBADO, transition="fade", after=0.6)
lugar(s, "noon")
a, b = frente_a_frente(s)
a.look_at("camera")
b.look_at("camera")
s.text("§aComprobado", y=0.18, back=0.6)

# 6. cierre: la pregunta para los comentarios
s = v.scene(say=PREGUNTA, transition="blocks", after=1.4)
lugar(s)
a, b = frente_a_frente(s)
a.look_at("camera").wave(0.4, 1.6)
b.look_at("camera").wave(0.6, 1.6)
s.text(f"§c{NOMBRE_A}§r o §b{NOMBRE_B}§r", y=0.18, enter="pop")

"""Explicación: cómo funciona algo, en tres pasos.

Gancho con la pregunta -> paso 1, 2 y 3, cada uno con una fila más de cajas -> resumen con las tres palabras.
La cámara es la misma en los tres pasos: lo único que cambia es lo que se suma.

Fuentes (dos por dato, con la fecha en que las miraste):
- ...
"""

from minecraftframes import Video, World

v = Video("plantilla-explicacion", music="engine")

EJEMPLO = True                       # los textos son de muestra: cámbialos y borra esta línea
PREGUNTA = "¿Cómo se consigue una §ecaña§r?"
PASO_1 = "Primero, juntas madera de la orilla."
PASO_2 = "Después, la llevas al puesto del mercader."
PASO_3 = "Y al final, pagas con una moneda de concha."
CLAVE_1 = "Juntar"
CLAVE_2 = "Llevar"
CLAVE_3 = "Pagar"
CIERRE = "Juntar, llevar y pagar. Eso es todo."


# ---- montaje
CAJAS = ("crate", "awning_teal", "amber_lamp")


def lugar(s, filas):
    """El mismo encuadre siempre; `filas` cajas apiladas ya estaban."""
    s.own_art = True
    s.world = World.flat(32, "clover_turf", under="loam")
    for i in range(filas):
        s.world.fill((0, i, -1), (2, i, -1), CAJAS[i])
    nerea = s.mob("nerea", (-1.3, 0.5))
    s.camera.go((0.6, 2.7, 11.8), (0.6, 2.2, 0), fov=46).push(0.06, seconds=s.seconds)
    return nerea


# 1. gancho: la pregunta, con la respuesta a medio ver
s = v.scene(2.5)
nerea = lugar(s, 3)
nerea.look_at("camera")
s.item("reed_rod", (0.2, 1.8, 0.8), scale=1.6)
s.text(PREGUNTA, y=0.19, enter="slam")

# 2-4. un paso por escena: cae su fila de cajas
for n, (frase, clave) in enumerate(((PASO_1, CLAVE_1), (PASO_2, CLAVE_2), (PASO_3, CLAVE_3))):
    s = v.scene(say=frase, transition="cut" if n else "blocks", after=0.5)
    nerea = lugar(s, n)
    s.build((0, n, -1), ["###"], {"#": CAJAS[n]}, at=0.3, every=0.15)
    nerea.look_at((1.5, n + 0.5, -0.5), at=0.3).point(at=0.8, seconds=1.2)
    s.text(f"§e{n + 1}§r. {clave}", y=0.19, enter="drop")

# 5. resumen: las tres a la vez
s = v.scene(say=CIERRE, transition="flash", after=1.2)
nerea = lugar(s, 3)
nerea.cheer(at=0.2, seconds=1.4)
s.text(f"§e1§r {CLAVE_1}\n§e2§r {CLAVE_2}\n§e3§r {CLAVE_3}", y=0.21, enter="pop", size=None, lines=6)

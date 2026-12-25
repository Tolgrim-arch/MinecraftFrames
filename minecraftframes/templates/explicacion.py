"""Explicación: cómo funciona algo, en tres pasos.

Gancho con la pregunta -> paso 1, 2 y 3, cada uno con una fila más de cajas -> resumen con las tres palabras.
La cámara es la misma en los tres pasos: lo único que cambia es lo que se suma.

Fuentes (dos por dato, con la fecha en que las miraste):
- ...
"""

from minecraftframes import Video, World

v = Video("plantilla-explicacion", music="engine")

EJEMPLO = True                       # los textos son de muestra: cámbialos y borra esta línea
PREGUNTA = "¿Cómo se levanta una §etorre§r?"
PASO_1 = "Primero, pones una base bien ancha."
PASO_2 = "Después, subes el segundo piso encima."
PASO_3 = "Y al final, colocas el piso de arriba."
CLAVE_1 = "Base"
CLAVE_2 = "Subir"
CLAVE_3 = "Cerrar"
CIERRE = "Base, subir y cerrar. Eso es todo."


# ---- montaje
PISOS = ("red_concrete", "cyan_concrete", "yellow_concrete")


def lugar(s, filas):
    """El mismo encuadre siempre; `filas` pisos ya estaban."""
    s.world = World.flat(32, "light_gray_concrete")
    for i in range(filas):
        s.world.fill((0, i, -1), (2, i, -1), PISOS[i])
    s.camera.go((3.0, 3.4, 11.8), (1.5, 2.2, 0), fov=46).push(0.06, seconds=s.seconds)


# 1. gancho: la pregunta, con la respuesta a la vista
s = v.scene(2.5)
lugar(s, 3)
s.text(PREGUNTA, y=0.19, enter="slam")

# 2-4. un paso por escena: cae su piso
for n, (frase, clave) in enumerate(((PASO_1, CLAVE_1), (PASO_2, CLAVE_2), (PASO_3, CLAVE_3))):
    s = v.scene(say=frase, transition="cut" if n else "blocks", after=0.5)
    lugar(s, n)
    s.build((0, n, -1), ["###"], {"#": PISOS[n]}, at=0.3, every=0.15)
    s.text(f"§e{n + 1}§r. {clave}", y=0.19, enter="drop")

# 5. resumen: las tres a la vez
s = v.scene(say=CIERRE, transition="flash", after=1.2)
lugar(s, 3)
s.text(f"§e1§r {CLAVE_1}\n§e2§r {CLAVE_2}\n§e3§r {CLAVE_3}", y=0.21, enter="pop", size=None, lines=6)

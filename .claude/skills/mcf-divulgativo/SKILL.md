---
name: mcf-divulgativo
description: Úsala cuando el video explique, informe u opine - curiosidades y explicaciones de Minecraft, divulgación tecnológica, noticias y tendencias de videojuegos, polémicas de empresas o cultura general - y haya que investigar, comprobar datos o escribir el guion de un short.
---

# Shorts divulgativos

Una sola idea, comprobada, que se entiende **sin sonido** y se recuerda en una frase.

## 1. Comprobar

- Busca en internet: noticias, versiones, cifras y fechas cambian. No escribas un dato de memoria.
- Cada dato necesita dos fuentes independientes, y una debe ser la original (comunicado, notas de versión, declaración, estudio). Dos webs que copian la misma nota son una.
- Pon en el docstring de `video.py` cada dato con su enlace y la fecha en que lo miraste.
- Si las fuentes no coinciden, dilo en el video o quita el dato.
- En Minecraft, di si vale para Java, para Bedrock o para las dos.
- **Polémicas**: separa lo que pasó de lo que alguien afirma ("según...", "la empresa respondió..."). Incluye la respuesta de la otra parte si existe. No atribuyas intenciones ni delitos sin una fuente firme.

## 2. Guion

Empieza por la plantilla de su tipo: `python3 -m minecraftframes new <nombre> --type curiosidad` (o `explicacion`, `noticia`, `polemica`). Esta es la forma general:

| Parte | Segundos | Qué hace |
| --- | --- | --- |
| Gancho | 0 a 2 | Lo más raro, dicho y mostrado a la vez. Sin saludo |
| Contexto | 2 a 7 | Lo mínimo para entenderlo |
| Desarrollo | 7 a 25 | Un paso por escena, cada uno con algo que cambia |
| Remate | últimos 3 a 5 | La consecuencia o la respuesta al gancho |

- Frases de menos de 14 palabras, como se habla. Unas 75 palabras narradas son 30 s.
- El gancho promete solo lo que el video cumple.

## Gráficos para noticias y tecnología

Tarjetas listas, con diseño propio. Van sobre el mundo, que sigue vivo detrás.

| Método | Para | Cabe |
| --- | --- | --- |
| `s.headline(titular, kicker="NOTICIA", source=...)` | el gancho de una noticia | unas 12 palabras |
| `s.versus(a, b, [(qué, va, vb, "left")])` | comparar dos cosas; el cuarto dato marca quién gana | 4 filas de valores cortos |
| `s.timeline([(fecha, qué)])` | cómo se llegó hasta aquí | 4 o 5 hitos |
| `s.stat(cifra, frase, suffix="+")` | una sola cifra que sube; `group=False` si es un año | |
| `s.bars([(nombre, valor)], unit=" M", highlight=nombre)` | varias cantidades | 6 barras |
| `s.source("Medio, fecha")` | de dónde sale el dato, abajo | una línea o dos |

- `times=[...]` hace que cada fila salga con una palabra de la narración: `times=["java", "bedrock"]`. Sin él, sale una cada `every` segundos.
- Una tarjeta por escena y poco texto: la letra se encoge sola hasta el mínimo legible, y después da error diciendo qué acortar.
- `check` avisa si una tarjeta tapa otro texto o si su última fila sale cuando ya no da tiempo a leerla.
- El ganador lo decides tú con el dato comprobado; no se deduce del número. Las barras empiezan siempre en cero.
- Opinión o rumor: cámbialo en la etiqueta (`kicker="RUMOR"`, `"OPINIÓN"`). No imites el diseño ni el logotipo de un medio real.

```python
"""Ejemplo de tarjetas con datos de aritmética, que no necesitan fuente."""

from minecraftframes import Video, World

v = Video("ejemplo-tarjetas", music="curious")
s = v.scene(4)
s.stage("village")
s.headline("Duplicar tres veces multiplica por ocho", kicker="CURIOSIDAD")

s = v.scene(4)
s.stage("village")
s.bars([("Al empezar", 1), ("Una vez", 2), ("Dos veces", 4), ("Tres veces", 8)], highlight="Tres veces", title="Bloques")
s.source("Aritmética")
```

## 3. Convertir la idea en imagen

Que se vea la acción, no un cartel con el dato:

- **Cantidad**: bloques que se apilan, uno por unidad, con un contador.
- **Comparación**: dos torres a la misma escala.
- **Causa y efecto**: la acción, una pausa corta y el resultado.
- **Antes y después**: el mismo encuadre en dos escenas con `transition="flash"`.
- **Un aparato o una empresa**: una construcción de bloques original que lo represente, sin copiar logotipos.

```python
"""Cuánto es el doble: 1, 2, 4, 8 bloques.

Dato: duplicar tres veces multiplica por ocho (aritmética, no necesita fuente).
"""

from minecraftframes import Video, World

v = Video("ejemplo-doble", music="curious")

# 1. gancho: una torre que crece de golpe
s = v.scene(3)
s.world = World.flat(48, "white_concrete")
s.build((0, 0, 0), ["#"] * 8, {"#": "gold_block"}, at=0.2, every=0.12)
s.camera.go((3.5, 5, 20), (0.5, 5.4, 0.5), fov=46).push(0.1, seconds=3)
s.text("Duplicar engaña", y=0.18, enter="slam")

# 2. la comparación: cada torre es el doble de la anterior
s = v.scene(say="Uno, dos, cuatro, ocho. Solo tres pasos, y ya es ocho veces más.", transition="blocks")
s.world = World.flat(48, "white_concrete")
for x, n, word in ((-4, 1, "uno"), (-2, 2, "dos"), (0, 4, "cuatro"), (2, 8, "ocho")):
    s.build((x, 0, 0), ["#"] * n, {"#": "copper_block" if n < 8 else "gold_block"}, at=word, every=0.04)
s.camera.go((-0.5, 5, 22), (-0.5, 2.4, 0.5), fov=46).push(0.08, seconds=5)
```

Si el video lleva narración, sigue con `mcf-voz`. Después, el ciclo de `mcf-crear-video`.

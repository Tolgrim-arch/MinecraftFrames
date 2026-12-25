---
name: mcf-crear-video
description: Úsala cuando pidan crear, animar o cambiar un short, reel, TikTok o video vertical con MinecraftFrames, o editar un projects/<nombre>/video.py. Es el punto de partida para cualquier video del repositorio.
---

# Crear un video con MinecraftFrames

El resultado es `projects/<nombre>/video.py`, sin errores de `check` y **mirado** en una hoja de fotogramas antes de renderizar.

## Pasos

1. **Lee el pedido.** Haz el tema, la duración y el formato que pidieron. Si no dijeron la duración, 20 a 35 s. Elige la skill que lo acompaña:
   - explica algo, da datos o noticias: `mcf-divulgativo`
   - va al ritmo de una canción: `mcf-musical`
   - lleva narración: `mcf-voz`
2. **Escribe el plan en el docstring** de `video.py`: una línea por escena con su idea, su lugar y su duración, y las fuentes si hay datos.
3. `python3 -m minecraftframes new <nombre> --type <tipo>` si es `curiosidad`, `explicacion`, `noticia`, `polemica` o `musical`: trae gancho, ritmo y cierre; cambias sus textos y borras `EJEMPLO = True`. Sin `--type`, un proyecto mínimo cuyas escenas reemplazas.
4. **Escribe las escenas** con `mcf-escenas`. Escribe dos, revisa, y sigue: un error de enfoque se corrige una vez y no ocho.
5. `python3 -m minecraftframes check <nombre>` hasta 0 errores. Lee también los avisos: cada uno se corrige o se explica.
6. `python3 -m minecraftframes sheet <nombre> --zones` y **abre la imagen**. La zona segura es obligatoria: lo que haya que leer queda fuera de lo sombreado. `check` no sabe si algo se entiende o se ve bien.
7. Renderiza y entrega con `mcf-entregar`.

## Qué mirar en la hoja

- En el primer fotograma ya se ve lo más fuerte, y el texto se lee.
- Se reconoce al protagonista y no lo tapa nada: ni un árbol, ni el texto.
- Cada texto coincide con lo que se ve en ese instante.
- Dos escenas seguidas no tienen el mismo lugar y encuadre.
- Nadie flota, se hunde o mira hacia donde no corresponde.

Mira de cerca lo dudoso con `sheet <nombre> --scene 2` o `frame <nombre> 4.2 --final`.

## Gastar poco

| Para | Usa | Cuesta |
| --- | --- | --- |
| Saber si el código está bien | `check` | segundos |
| Ver si se entiende | `sheet` | segundos |
| Ver un detalle | `frame` | segundos |
| Ver el movimiento y oír | `render --span 3-7.5` | unos 2 s por segundo |
| Entregar | `render --final` | unos 13 s por segundo |

El `--final` se hace una vez, al terminar. Los `render` y `gif` de prueba no se entregan ni se suben.

## Si la herramienta estorba

Si algo falla o falta en MinecraftFrames, arregla la herramienta antes que esquivarlo en el video: `mcf-mejorar`.

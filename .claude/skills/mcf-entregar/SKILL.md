---
name: mcf-entregar
description: Úsala al renderizar, exportar, entregar o subir un video de MinecraftFrames, hacer una copia liviana o un GIF, guardarlo en Google Drive, o cuando un render tarda, se corta por el límite de tiempo del agente o pesa demasiado.
---

# Renderizar y entregar

1. `check <nombre>`: 0 errores. Nada bajo las barras ni los botones de las apps: es obligatorio y `render --final` se niega, también con `--force`.
2. `sheet <nombre>`: mirada después del último cambio.
3. `python3 -m minecraftframes render <nombre> --final`
4. Mira un fotograma: `frame <nombre> 1 --final`.
5. Entrega `projects/<nombre>/build/<nombre>.mp4` (1080x1920) y di su duración, y si la voz es sintética o falta.

## El render tarda más que el límite del agente

Un video de 30 s tarda unos 10 minutos con 4 núcleos, y si se corta a la mitad se pierde. Ejecútalo **en segundo plano** con lo que ofrezca tu agente. Si no ofrece nada:

```bash
nohup python3 -m minecraftframes render <nombre> --final > render.log 2>&1 &
tail -n 3 render.log      # avanza cada 15 s; al terminar, la última línea es la ruta del mp4
```

Deja `render.log` fuera del commit. No lances dos renders a la vez: usan todos los núcleos.

## Google Drive

El conector de Drive no acepta archivos de más de unos 7 MB ni de fuera de la carpeta de trabajo.

1. `light <nombre>` hace `<nombre>-light.mp4` a partir del final.
2. Súbelo con `disableConversionToGoogleType: true`. Sin eso, un GIF se vuelve un documento vacío.
3. Entrega el original aparte y di cuál es cuál.

Sin conector de Drive, da la ruta del archivo.

## GIF

Solo si lo piden: `gif <nombre> --scene 3`, o `--span 3-7.5`. Para que pese poco, `--width 200 --fps 10`.

## Qué va a git

`projects/<nombre>/video.py` sí. Videos, audios, `build/` y assets de Mojang, nunca. Míralo con `git status` antes del commit.

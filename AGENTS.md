# MinecraftFrames: guía para agentes

Crea shorts verticales (1080x1920) animados en 3D con los bloques, criaturas, objetos y sonidos oficiales de Minecraft. Un video es un archivo `projects/<nombre>/video.py`. No hace falta tarjeta gráfica, navegador ni el juego: todo se dibuja por CPU y siempre sale igual.

## Empezar

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m minecraftframes setup                   # baja los assets oficiales (~270 MB, una vez)
python -m minecraftframes new mi-video            # crea projects/mi-video/video.py, que ya funciona
```

## El ciclo de trabajo

1. Escribe o cambia `video.py`.
2. `python -m minecraftframes check mi-video`: errores que el código no deja ver (cámara dentro de un bloque, texto cortado, criatura enterrada, algo que empieza cuando la escena ya acabó). Rápido, sin dibujar.
3. `python -m minecraftframes sheet mi-video`: muchos instantes en una imagen. **Ábrela y mírala.** Con `--scene 2` o `--span 3-7.5` se ve una parte de cerca.
4. `python -m minecraftframes frame mi-video 4.2 --final`: un instante a tamaño real.
5. `python -m minecraftframes render mi-video`: borrador (unos 2 s de espera por segundo de video). Con `--final`, 1080x1920 (unos 20 s por segundo con 4 núcleos). Queda en `projects/mi-video/build/`.
6. `python -m minecraftframes light mi-video`: copia de menos de 7 MB del video final. El conector de Google Drive no acepta archivos más grandes, y solo toma archivos de la carpeta de trabajo (no de `/tmp`). El original pesado se entrega aparte.

No busques nombres en internet: `assets` los tiene todos. Si un nombre no existe, el error dice los parecidos.

```bash
python -m minecraftframes assets mobs zombie      # también blocks, items, sounds, particles, worlds, music, synths
python -m minecraftframes look creeper wolf tnt   # fotos, para elegir con los ojos
python -m minecraftframes bones pig               # huesos para actor.pose()
python -m minecraftframes times mi-video          # segundos de cada escena y de cada palabra
```

## Escribir un video

```python
from minecraftframes import Video, World

v = Video("mi-video", music="curious")            # engine, arcade, curious, tension, un archivo o None

s = v.scene(4)                                    # dura 4 s; o beats=8 (de la música); o say="..." (lo que dure la voz)
s.world = World.terrain("plains", seed=3)
pig = s.mob("pig", (0, 0))                        # (x, z) sobre el suelo, o (x, y, z)
s.camera.shot(pig, "full", angle=25)
s.text("§eUn cerdo", y=0.2)
```

### Reglas que valen en todas partes

- **Ejes de Minecraft**: x = este, y = arriba, z = sur. El suelo plano de los mundos está en y = 0 alrededor de (0, 0); actúa ahí. Las criaturas miran al sur (`face="south"`) y el sol ilumina ese lado: la cámara va al sur.
- **`at`** es un segundo de la escena, o una palabra de su narración: `at="cerdo"`, `at="cerdo+0.3"`, `at="cerdo#2"` (la segunda vez), `at="end-1"`.
- **En un mismo actor, escribe las acciones en orden de tiempo.** Un `walk` o `turn` parte de donde lo dejó el anterior y borra los que ya estuvieran escritos para después.
- Los métodos devuelven el objeto: `pig.walk((3, 0), at=1).look_at("camera")`.
- Los colores son `"#RRGGBB"`; dentro de un texto, los códigos del juego: `§c` rojo, `§a` verde, `§e` amarillo, `§b` celeste, `§6` oro, `§d` rosa, `§l` negrita, `§r` normal.

### Mundo

`World.terrain(tipo, seed=, clear=7)` con tipo plains, forest, birch, taiga, snowy, desert, savanna, cherry, badlands, beach, mushroom, nether, end, superflat. `World.flat(size, "stone")` para fondos limpios.

Antes de que empiece: `w.set((x,y,z), "oak_stairs[facing=east]")`, `w.fill(a, b, bloque, hollow=True)`, `w.tree((x,y,z), "oak")`, `w.mow((x,z), radio)` quita pasto, `w.top(x, z)` da la altura.

Mientras pasa: `s.place(pos, bloque, at)`, `s.break_block(pos, at, seconds=1)` con grietas, `s.explode(pos_o_actor, at, power=3)` y `s.build(pos, capas, letras, at=1, every=0.05)`:

```python
s.build((-2, 0, -2), ["###\n#.#\n###", "###\n#.#\n###", "###\n###\n###"], {"#": "oak_planks", ".": "air"}, at=0.5)
```

`s.place_time("sunset")` (o una hora; con `at` y `seconds` el sol se mueve), `s.dimension = "nether" | "end" | "cave" | "void"`, `s.weather("rain")`, `s.light(pos, "#FF8040", power=3)`, `s.sky_colour = "#101020"`.

### Actores

`s.mob(tipo, pos, variant=, baby=, scale=...)`, `s.player(pos, skin="skin.png")`, `s.item("diamond", pos)`, `s.block("tnt", pos)`, `s.picture("foto.png", pos, height=3)`.

- Todos: `move`, `turn`, `jump`, `grow`, `spin`, `appear`, `vanish`, `flash`, `sit_on`.
- Criaturas y jugadores: `walk(punto, punto..., at=, seconds= o speed=)`, `run`, `look_at("camera" | actor | punto)`, `attack(target=)`, `hurt`, `die`, `say("ambient")`, `wave`, `point`, `nod`, `shake`, `dance`, `cheer`, `sit`, `sneak`, `tremble`, `mine`, `hold("diamond_sword")`, `swell` (creeper a punto de explotar), `state(is_angry=1)`, `pose({"head": (0, 30, 0)})`.
- **Aspecto**: `assets mobs horse` dice todo lo que acepta esa criatura (variantes, manchas, armaduras, oficios), y `look horse:white,markings=whitedots,armor=gold` lo dibuja.
  - Aldeano: `biome="desert"` (si no se dice, el del mundo de la escena), `profession="librarian"` (o `"none"`), `level=5`. También el aldeano zombi.
  - Caballo: `variant="black", markings="whitedots", armor="diamond", saddle=True`. Llama: `armor="red"` es su alfombra. Nautilo: `armor=` y `saddle=`.
  - Oveja: `dye="pink"`. Pez tropical: `variant="typeB", dye=("blue", "yellow"), markings=2`. Creeper cargado: `variant="charged"`. Barca: `boat` o `chest_boat` con `variant="cherry"` (`bamboo` es la balsa).
- **Montar**: `steve.sit_on(caballo, at=1)` lo sienta a su altura y gira con él. Vale para barcas, carros y cualquier criatura.
- Bloques: `fall(at, height=8)`, `light_fuse`. Objetos: `collect(by=steve, at=)`.
- El dragón (`ender_dragon`) y las demás criaturas que vuelan se ponen con altura: `(0, 6, 0)`, y se llevan con `move`.

### Cámara

- `s.camera.shot(actor, "close" | "medium" | "full" | "wide" | "far" | número, angle=25, height=0.25)` encuadra solo. `angle`: 0 de frente, 90 su izquierda, 180 detrás. `follow=True` lo sigue. Deja al actor un poco arriba del centro: los subtítulos van debajo.
- `.push(0.2, seconds=3)` acerca despacio, `.orbit(actor, seconds=4, degrees=90)`, `.zoom(fov)`, `.shake(at, power=)`, `.go(eye=, look=, at=, seconds=)` para lo demás. `seconds=0` es un corte.

### Texto e interfaz

`s.text(texto, at, until, x=, y=, size=, enter="pop|fade|drop|slam|left|right|type")`. Sin `size`, sale lo más grande que cabe. Un contador: `s.text(lambda t: f"{int(t * 100)}")`. Además: `hearts`, `hotbar`, `toast` (logro), `tooltip`, `bossbar`, `chat`, `image` (una foto real encima) y `crosshair`.

Los títulos van en y = 0.16 a 0.25 y las frases en y = 0.72 a 0.76: lo demás lo tapan los botones de TikTok, Reels y Shorts. `check` avisa.

### Sonido y voz

Pasos, golpes, bloques, explosiones y voces de las criaturas suenan solos. Para añadir: `s.sound("random.levelup", at)` o `s.sound("synth:whoosh", at)`. La mezcla baja la música bajo la voz y sale a -14 LUFS.

Con `v.scene(say="...")` cada escena dura lo que su frase y salen subtítulos palabra por palabra. Sin grabación los tiempos se estiman, así que se puede animar antes de grabar:

- La voz de la persona: `script` imprime el texto a leer; se guarda en `projects/<nombre>/audio/voice.mp3` (o wav, m4a, ogg) y `voice <nombre>` la corta por escenas y ajusta cada palabra. También vale un archivo por escena: `audio/scene-01.wav`.
- Una voz de prueba: `voice <nombre> --test` (edge-tts, necesita internet).

### Al ritmo de la música

`v.scene(beats=8)` corta en el compás y `at=s.beat(4)` cae en el cuarto pulso. Un compás son 4 pulsos.

## Lo que hace bueno un short

- El primer segundo ya muestra lo más raro o lo más fuerte, con un texto grande. Nada de presentaciones.
- Un cambio visible cada 1,5 a 3 segundos: corte, acción, texto o cámara. Una toma quieta lleva al menos un `push`.
- Una idea por escena, y que se vea: si el texto dice "cambió el alto", el cerdo se estira.
- Los datos se comprueban en dos fuentes antes de escribirlos, y las fuentes van en el docstring de `video.py`.
- Varía lugar, hora y encuadre entre escenas.

## Reglas del repositorio

- **Nunca subas los assets de Mojang, ni videos, ni audios.** El `.gitignore` ya los deja fuera. Los assets viven en `~/.cache/minecraftframes` (se cambia con `MCF_CACHE`, o `MCF_ASSETS` para usar una copia propia).
- Si algo de la herramienta estorba mientras haces un video, arregla la herramienta antes que esquivarlo en el video.
- Cada mejora termina en `main`, con `ruff check .` y `pytest` en verde.
- `projects/origen-creeper/video.py` es el ejemplo a imitar.

## Dónde está cada cosa

| Archivo | Qué hace |
| --- | --- |
| `scene.py` | `Video`, `Scene`, `Camera`, transiciones |
| `actors.py` | criaturas, jugadores, objetos, bloques sueltos |
| `world.py`, `blocks.py` | mundos y modelos de los bloques |
| `mobs.py`, `molang.py`, `dragon.py`, `boats.py` | modelos y animaciones oficiales de las criaturas |
| `raster.py`, `light.py`, `particles.py` | motor 3D, luz y color, partículas |
| `overlay.py`, `font.py` | textos e interfaz |
| `sound.py`, `fsb.py`, `voice.py`, `align.py`, `music/` | mezcla, sonidos del juego, voz y música |
| `render.py`, `cli.py`, `assets.py` | mp4, comandos, descarga de assets |

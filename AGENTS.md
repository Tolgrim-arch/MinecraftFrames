# MinecraftFrames: guía para agentes

Crea shorts verticales (1080x1920) animados en 3D con los bloques, criaturas, objetos y sonidos oficiales de Minecraft. Un video es un archivo `projects/<nombre>/video.py`. No hace falta tarjeta gráfica, navegador ni el juego: todo se dibuja por CPU y siempre sale igual.

## Empezar

```bash
python3 -m minecraftframes setup                  # crea .venv, instala todo y baja los assets oficiales (~270 MB, una vez)
python3 -m minecraftframes new mi-video           # crea projects/mi-video/video.py, que ya funciona
python3 -m minecraftframes new mi-noticia --type noticia   # o empieza por la plantilla de su tipo
```

No hace falta activar `.venv`: cualquier Python 3.10 o superior sirve, porque el comando continúa en `.venv` solo. En Windows, y donde no exista `python3`, es `python`.

## Skills

Cada una es una guía corta para una tarea. Tu agente las carga solo; si no, ábrelas en `.agents/skills/<nombre>/SKILL.md`. Para pedir una: `/mcf-crear-video` en Claude Code y Antigravity, `$mcf-crear-video` en Codex.

| Skill | Para |
| --- | --- |
| `mcf-crear-video` | cualquier video, de principio a fin: **empieza aquí** |
| `mcf-escenas` | mundos, actores, cámara y texto, y sus errores frecuentes |
| `mcf-divulgativo` | curiosidades, noticias, tecnología y polémicas: datos y guion |
| `mcf-musical` | sincronizar con música |
| `mcf-voz` | narración, grabación y subtítulos |
| `mcf-entregar` | render final, Google Drive y GIF |
| `mcf-instalar` | cuando no arranca, o hay un sandbox sin red |
| `mcf-mejorar` | arreglar o ampliar la herramienta y estas skills |

## El ciclo de trabajo

1. Escribe o cambia `video.py`.
2. `python3 -m minecraftframes check mi-video`: errores que el código no deja ver (cámara dentro de un bloque, texto cortado, criatura enterrada, algo que empieza cuando la escena ya acabó, música que no existe). Rápido, sin dibujar.
3. `python3 -m minecraftframes sheet mi-video`: muchos instantes en una imagen. **Ábrela y mírala.** Con `--scene 2` o `--span 3-7.5` se ve una parte de cerca.
4. `python3 -m minecraftframes frame mi-video 4.2 --final`: un instante a tamaño real.
5. `python3 -m minecraftframes render mi-video`: borrador (unos 2 s de espera por segundo de video). Con `--final`, 1080x1920 (unos 13 s por segundo con 4 núcleos). Queda en `projects/mi-video/build/`.
6. `python3 -m minecraftframes light mi-video`: copia de menos de 7 MB del video final. El conector de Google Drive no acepta archivos más grandes, y solo toma archivos de la carpeta de trabajo (no de `/tmp`). El original pesado se entrega aparte. Al subir, pon `disableConversionToGoogleType` en `true`: si no, un GIF se vuelve un documento vacío.
7. `python3 -m minecraftframes gif mi-video`: un GIF por escena, para un chat, una demostración o un README. `--scene 3`, `--span 3-7.5`, `--width 200 --fps 10` para que pesen poco.

No busques nombres en internet: `assets` los tiene todos. Si un nombre no existe, el error dice los parecidos.

```bash
python3 -m minecraftframes api                    # todo lo que se escribe en video.py; `api walk text camera.shot` da sus opciones exactas
python3 -m minecraftframes assets mobs zombie     # también blocks, items, sounds, particles, worlds, music, synths
python3 -m minecraftframes stages                 # escenarios listos; `stages village` dice y dibuja lo que tiene uno
python3 -m minecraftframes look creeper wolf tnt  # fotos, para elegir con los ojos
python3 -m minecraftframes bones pig              # huesos para actor.pose()
python3 -m minecraftframes times mi-video         # segundos de cada escena y de cada palabra
python3 -m minecraftframes music funk epic        # un mp3 de cada estilo de música, para oírlo antes de elegir (sin nombres, todos)
```

## Escribir un video

```python
from minecraftframes import Video, World

v = Video("mi-video", music="curious")            # un estilo (`assets music`), un archivo o None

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

### Escenarios listos

**Antes de construir un lugar, mira si ya existe.** Una línea trae el mundo, su luz, sus sonidos, sus habitantes y tomas ya encuadradas:

```python
s = v.scene(4)
p = s.stage("house_inside")                       # también en español: "interior de la casa"
steve = s.player(p["center"]).walk(p["chest"], at=0.5, seconds=1)    # p["sitio"]: dónde pararse, y hacia dónde se mira
s.open(p.block("chest"), at=1.8)                  # p.block("nombre"): un bloque con nombre
p.cast["cat"].look_at(steve)                      # p.cast["nombre"]: sus habitantes
p.view("wide").push(0.2, seconds=4)               # p.view("toma"): devuelve la cámara
```

| Escenario | Qué es | Lo propio |
| --- | --- | --- |
| `village` | aldea con plaza, pozo, campanario, herrería y mercado | `biome="plains"`, `taiga`, `savanna`, `desert` o `snowy` |
| `mine` | la entrada de la mina, con rieles y grúa | |
| `tunnel` | dentro de la mina, donde se pica | `p.block("diamond")`, `gold`, `iron`, `redstone`... |
| `portal` | portal del Nether en ruinas | `lit=False` y luego `p.light_up(at=1)` |
| `nether` | lago de lava, fortaleza y ghast | |
| `house` | la casa por fuera, con jardín | `s.open(p.block("door"), at=1)` |
| `house_inside` | dormitorio, horno, mesa de crafteo y cofres | |
| `lab` | laboratorio con criaturas en tubos y pociones | |
| `enchanting` | mesa de encantamientos rodeada de bibliotecas | |
| `farm` | granja: vacas, ovejas, cerdos, gallinas y granero | `p.block("pig_gate")` se abre |
| `ancient_city` | calabozo del Warden | `p.shriek(at=1)`: el chillón suena |
| `end` | isla del End con torres, cristales y el dragón | `won=True`: sin dragón, con portal y huevo |
| `river` | río con puente, muelle, barca y peces | la toma `under` es bajo el agua |
| `desert` | desierto con templo, oasis y esqueleto gigante | |
| `quarry` | mina a cielo abierto en terrazas, con lava, hierro y carbón | `p.block("chest")`, `furnace`, `lava` |
| `news_studio` | noticiero con mesa, pantalla de gráfico y focos | `p.block("screen")`; sin habitantes |
| `classroom` | aula con pizarrón, pupitres y ventanas | `p.block("board")`; sin habitantes |
| `museum` | museo con una pieza en cada pedestal | `p.block("diamond")`, `gold`, `emerald`, `centre`...; sin habitantes |
| `server_room` | sala de servidores con consola y pantallas | `p.block("console")`; sin habitantes |
| `concert` | escenario de concierto al aire libre, de noche | notas en el aire y pista de colores; sin habitantes |
| `rooftop` | azotea de noche entre edificios iluminados | sin habitantes |

- `python3 -m minecraftframes stages lab` da los nombres de sitios, bloques, tomas y habitantes, y una foto de cada toma con los sitios marcados. Úsalo antes de escribir la escena.
- Todos aceptan `life=False` (sin habitantes), `seed=` y, los de afuera, `time="sunset"`. Lo que se cambie después (`s.weather("rain")`, `s.world.set(...)`) funciona igual que en cualquier mundo.
- `projects/escenarios/video.py` usa los 14 del juego, con una acción en cada uno: copia de ahí.
- Para añadir uno: una función con `@stage("nombre", "alias")` en `stages/`. Su docstring es lo que dice el comando.

### Mundo

`World.terrain(tipo, seed=, clear=7)` con tipo plains, forest, birch, taiga, snowy, desert, savanna, cherry, badlands, beach, mushroom, nether, end, superflat. `World.flat(size, "stone")` para fondos limpios.

Antes de que empiece: `w.set((x,y,z), "oak_stairs[facing=east]")`, `w.fill(a, b, bloque, hollow=True)`, `w.tree((x,y,z), "oak")`, `w.mow((x,z), radio)` quita pasto, `w.top(x, z)` da la altura.

Para un interior propio, `w.room(a, b)` con las esquinas del aire de adentro: se camina sobre su piso y no sobre su techo, y la cámara puede quedar afuera porque las paredes que estorban no se dibujan. `w.ground(a, b, y)` dice a qué altura se camina donde hay algo encima (un puente, un alero).

Bloques con estado: `chest[facing=south]`, `lectern[facing=south,book=true]`, `cauldron[level=3,liquid=lime]` (o `water`, `lava`), `candle[candles=3,lit=true]`, `lantern[hanging=true]`, `potted_cactus`, `sculk_sensor[active=true]`, `chain[axis=x]`, `painting[art=kebab]`, `red_bed`. Si un nombre no existe, el error dice los que hay.

Mientras pasa: `s.open(pos, at)` abre cofres, puertas, portones y trampillas con su sonido (`shut=True` los cierra), `s.place(pos, bloque, at)`, `s.break_block(pos, at, seconds=1)` con grietas, `s.explode(pos_o_actor, at, power=3)` y `s.build(pos, capas, letras, at=1, every=0.05)`:

```python
s.build((-2, 0, -2), ["###\n#.#\n###", "###\n#.#\n###", "###\n###\n###"], {"#": "oak_planks", ".": "air"}, at=0.5)
```

`s.place_time("sunset")` (o una hora; con `at` y `seconds` el sol se mueve), `s.dimension = "nether" | "end" | "cave" | "void"`, `s.weather("rain")`, `s.light(pos, "#FF8040", power=3)`, `s.sky_colour = "#101020"`, `s.lamps = "#58C8D8"` (el color de la luz de antorchas y faroles).

### Actores

`s.mob(tipo, pos, variant=, baby=, scale=...)`, `s.player(pos, skin="skin.png")`, `s.item("diamond", pos)`, `s.block("tnt", pos)`, `s.picture("foto.png", pos, height=3)`.

- Todos: `move`, `turn`, `jump`, `grow`, `spin`, `appear`, `vanish`, `flash`, `sit_on`.
- Criaturas y jugadores: `walk(punto, punto..., at=, seconds= o speed=)`, `run`, `look_at("camera" | actor | punto)`, `attack(target=)`, `hurt`, `die`, `say("ambient")`, `wave`, `point`, `nod`, `shake`, `dance`, `cheer`, `sit`, `sneak`, `tremble`, `mine`, `hold("diamond_sword")` (con `hand="left"` va en la mano izquierda; `"shield"` es el escudo), `aim(at, seconds, target=)` (tensa y suelta un `bow` o `crossbow`, o lanza un `trident`: la flecha vuela, se clava y hiere), `block(at, seconds)` (levanta el escudo), `swell` (creeper a punto de explotar), `state(is_angry=1)`, `pose({"head": (0, 30, 0)})`.
- **Aspecto**: `assets mobs horse` dice todo lo que acepta esa criatura (variantes, manchas, armaduras, oficios), y `look horse:white,markings=whitedots,armor=gold` lo dibuja.
  - Aldeano: `biome="desert"` (si no se dice, el del mundo de la escena), `profession="librarian"` (o `"none"`), `level=5`. También el aldeano zombi.
  - Caballo: `variant="black", markings="whitedots", armor="diamond", saddle=True`. Llama: `armor="red"` es su alfombra. Nautilo: `armor=` y `saddle=`.
  - Oveja: `dye="pink"`. Pez tropical: `variant="typeB", dye=("blue", "yellow"), markings=2`. Creeper cargado: `variant="charged"`. Barca: `boat` o `chest_boat` con `variant="cherry"` (`bamboo` es la balsa).
- **Montar**: `steve.sit_on(caballo, at=1)` lo sienta a su altura y gira con él. Vale para barcas, carros y cualquier criatura.
- **Objetos en la mano: como en Minecraft, siempre.** El agarre del juego (`grip.py`) es el predeterminado y no se gira ni se ajusta a ojo para que algo se luzca: de frente una espada se ve de canto, y para lucirla se mueve la cámara (`angle=45` o más). Las pruebas fijan las posiciones; solo se cambian si el juego lo hace distinto.
- **Disparar**: `a.hold("bow").aim(at=0.5, seconds=1.2, target=b)` gira, apunta, suelta a los 1,7 s y la flecha se clava en `b` (una criatura, `(x, y, z)` o `(x, z)`; sin `target`, a donde mira). `speed=25` la hace lenta para que se vea volar; `a.shots[-1].lands` es el segundo en que llega.
- **Armadura** (jugadores, zombis, esqueletos y soporte de armaduras): `s.player(pos, armor="diamond")` pone las cuatro piezas; `helmet=`, `chestplate=`, `leggings=` y `boots=` cambian una. Materiales: leather (con `dye="red"`), chainmail, iron, golden, diamond, netherite, copper y, solo casco, `helmet="turtle"`. Durante la escena: `a.wear("iron", at=2)`, `a.wear("none", at=4)`; suena sola.
- **Élitros**: `chestplate="elytra"` (van en lugar del peto). `a.glide((0, 8, 4), (0, 0, 16), at=1, seconds=3)` vuela acostado con las alas abiertas; para aterrizar, el último punto va en el suelo. Solo jugadores.
- **Nadar**: `a.swim((4, -0.1, 15), at=0, seconds=5)` va por la superficie si no hay agua encima, y bucea si la hay (`under=True` o `False` lo fija). Su posición es el centro del cuerpo. También mueve a los peces.
- **Pescar**: `line = a.fish((5, -0.1, 14), at=0.2, bite=3.4)` lanza, espera y saca un pez, que queda en `line.fish`. `catch=None`: no pica nada. Entre `at` y `bite`, al menos 1,4 s.
- **Comerciar**: `a.trade(otro, give="emerald", get="bread", at=0.5)` dura 3 s. Nadar, pescar y comerciar valen para cualquiera con brazos.
- Bloques: `fall(at, height=8)`, `light_fuse`. Objetos: `collect(by=steve, at=)`.
- El dragón (`ender_dragon`) y las demás criaturas que vuelan se ponen con altura: `(0, 6, 0)`, y se llevan con `move`.

### Cámara

- `s.camera.shot(actor, "close" | "medium" | "full" | "wide" | "far" | número, angle=25, height=0.25)` encuadra solo. `angle`: 0 de frente, 90 su izquierda, 180 detrás. `follow=True` lo sigue. Con una lista (`shot([a, b], "full")`) encuadra a todos juntos. Deja al actor un poco arriba del centro: los subtítulos van debajo.
- `.push(0.2, seconds=3)` acerca despacio, `.orbit(actor, seconds=4, degrees=90)`, `.zoom(fov)`, `.shake(at, power=)`, `.go(eye=, look=, at=, seconds=)` para lo demás. `seconds=0` es un corte.

### Texto e interfaz

`s.text(texto, at, until, x=, y=, size=, enter="pop|fade|drop|slam|left|right|type")`. Sin `size`, sale lo más grande que cabe. Un contador: `s.text(lambda t: f"{int(t * 100)}")`. Además: `hearts`, `hotbar`, `toast` (logro), `tooltip`, `bossbar`, `chat`, `image` (una foto real encima) y `crosshair`.

**Obligatorio en todo video: nada que haya que leer queda fuera de la zona segura.** Las apps dibujan encima del video. La zona libre, en 1080x1920, va de x = 120 a 960 y de y = 288 a 1440; de y = 840 hacia abajo termina en x = 888, por la columna de me gusta y comentarios (`SAFE` y `BUTTONS` en `overlay.py`).
Los textos, subtítulos, tarjetas e interfaz se acomodan solos, se escriba la posición o el tamaño que se escriba: se corren o se achican. Si aun así algo queda tapado, `check` da un error y `render --final` no lo genera, tampoco con `--force`. `frame` o `sheet` con `--zones` lo enseñan.
Los títulos van en y = 0.17 a 0.25 y las frases en y = 0.68 a 0.72. Los subtítulos van en y = 0.64.
La zona es para publicaciones normales; un anuncio de Reels o Shorts pide además no bajar de y = 1248 (la línea blanca de `--zones`).

### Noticias y tecnología

`s.headline(titular, source=)`, `s.versus(a, b, filas)`, `s.timeline(hitos)`, `s.stat(cifra, frase)`, `s.bars(datos)` y `s.source(texto)` dibujan tarjetas que eligen solas su tamaño. `times=[...]` saca cada fila con una palabra de la narración. La skill `mcf-divulgativo` dice cuánto cabe en cada una.

### Sonido y voz

Pasos, golpes, bloques, explosiones y voces de las criaturas suenan solos. Para añadir: `s.sound("random.levelup", at)` o `s.sound("synth:whoosh", at)`. La mezcla baja la música bajo la voz y sale a -14 LUFS.

Con `v.scene(say="...")` cada escena dura lo que su frase y salen subtítulos palabra por palabra. Sin grabación los tiempos se estiman, así que se puede animar antes de grabar:

- La voz de la persona: `script` imprime el texto a leer; se guarda en `projects/<nombre>/audio/voice.mp3` (o wav, m4a, ogg) y `voice <nombre>` la corta por escenas y ajusta cada palabra. También vale un archivo por escena: `audio/scene-01.wav`.
- Una voz de prueba: `voice <nombre> --test` (edge-tts, necesita internet).

### Al ritmo de la música

Hay once estilos compuestos por la herramienta: `engine`, `arcade`, `curious`, `tension`, `news`, `chill`, `dance`, `funk`, `epic`, `sunny` y `mystery`. La skill `mcf-musical` dice cuál va con cada video.

`v.scene(beats=8)` corta en el compás y `at=s.beat(4)` cae en el cuarto pulso. Un compás son 4 pulsos.

Con una canción propia basta `Video("x", music="audio/tema.mp3")`: el tempo y el primer pulso se detectan y el video empieza ahí. `python3 -m minecraftframes tempo archivo.mp3` los dice; si no están claros, se escribe `bpm=`. `music_from=` elige desde qué segundo del archivo suena.

## Plantillas por tipo de video

**Si el video es de uno de estos tipos, empieza por su plantilla**: trae el gancho, el ritmo y el cierre ya montados con bloques, tarjetas, textos y cámara, sin personajes.

| `--type` | Para | Estructura |
| --- | --- | --- |
| `curiosidad` | un dato que sorprende | gancho, contexto, el dato a la vista, por qué, cierre que se repite |
| `explicacion` | cómo funciona algo | pregunta, tres pasos que se apilan, resumen |
| `noticia` | noticias y tendencias | titular, qué pasó, antes y ahora, qué cambia, fuente y pregunta |
| `polemica` | un conflicto con dos partes | choque, hecho, cada lado con el mismo trato, lo comprobado, pregunta |
| `musical` | sincronizado con música | golpe en el pulso 0, un bloque por pulso, saltos, cambio grande, vuelta al inicio |

- Cambia los textos de arriba (frases cortas; las etiquetas, de una o dos palabras) y, si el tema lo pide, añade lugares y actores en el montaje.
- Las escenas habladas duran lo que su frase; la musical se mide en pulsos.
- Los textos son de muestra (estudio y cifras inventados). Al poner los tuyos borra la línea `EJEMPLO = True`: mientras esté, `check` avisa.
- Para añadir un tipo: un archivo en `templates/` y una línea en `TEMPLATES`. Las pruebas lo recorren.

## Lo que hace bueno un short

- El primer segundo ya muestra lo más raro o lo más fuerte, con un texto grande. Nada de presentaciones.
- Un cambio visible cada 1,5 a 3 segundos: corte, acción, texto o cámara. Una toma quieta lleva al menos un `push`.
- Una idea por escena, y que se vea: si el texto dice "cambió el alto", el cerdo se estira.
- Los datos se comprueban en dos fuentes antes de escribirlos, y las fuentes van en el docstring de `video.py`.
- Varía lugar, hora y encuadre entre escenas.

## Reglas del repositorio

- **Zona segura, siempre.** No cambies `SAFE` ni `BUTTONS`, no añadas opciones para saltarlas y no escribas texto real dentro de imágenes o carteles del mundo para esquivarlas: va con `s.text` o una tarjeta. Lo nuevo que se dibuje encima del video usa `keep` y `slide` de `overlay.py`.
- **Solo Minecraft original.** No inventes ni añadas personajes, criaturas, bloques ni mundos propios.

- **Nunca subas los assets de Mojang, ni videos, ni audios.** Las únicas imágenes en movimiento son los GIF livianos de `docs/`, que muestra el README. El `.gitignore` ya los deja fuera. Los assets viven en `~/.cache/minecraftframes` (se cambia con `MCF_CACHE`, o `MCF_ASSETS` para usar una copia propia).
- Si algo de la herramienta estorba mientras haces un video, arregla la herramienta antes que esquivarlo en el video.
- Cada mejora termina en `main`, con `.venv/bin/python -m ruff check .` y `.venv/bin/python -m pytest` en verde.
- Las skills se editan en `.agents/skills/`, y `python3 -m minecraftframes skills` las copia a `.claude/skills/`.
- `projects/origen-creeper/video.py` es el ejemplo a imitar.

## Dónde está cada cosa

| Archivo | Qué hace |
| --- | --- |
| `scene.py` | `Video`, `Scene`, `Camera`, transiciones |
| `actors.py` | criaturas, jugadores, objetos, bloques sueltos |
| `templates/` | las plantillas de `new --type`, una por tipo de video |
| `stages/` | los escenarios listos: `outdoors.py`, `indoors.py`, `depths.py`, `studios.py` (para explicar, noticias y música) |
| `world.py`, `blocks.py`, `furniture.py` | mundos y modelos de los bloques; muebles y otros de forma propia |
| `mobs.py`, `molang.py`, `dragon.py`, `boats.py` | modelos y animaciones oficiales de las criaturas |
| `raster.py`, `light.py`, `particles.py` | motor 3D, luz y color, partículas |
| `overlay.py`, `font.py` | textos e interfaz |
| `news.py` | tarjetas de noticias y tecnología |
| `shapes.py` | cajas e hilos de un color (la caña de pescar) |
| `sound.py`, `fsb.py`, `voice.py`, `align.py`, `music/` | mezcla, sonidos del juego, voz y música |
| `tempo.py` | el tempo y el primer pulso de una canción |
| `render.py`, `cli.py`, `assets.py` | mp4, comandos, descarga de assets |
| `bootstrap.py`, `reference.py` | instalación en un paso; `api` y las pistas de los errores |
| `.agents/skills/` | las skills, para Codex y Antigravity; su copia para Claude Code está en `.claude/skills/` |

# MinecraftFrames

Shorts verticales animados con los bloques, criaturas, objetos y sonidos oficiales de Minecraft, escritos en Python por personas o por agentes de IA.

![Fotogramas de "El origen del creeper"](docs/muestra.jpg)

- **Motor 3D propio**: sombras, agua, luz de antorchas, atardeceres, Nether y End. Corre en cualquier computador, sin tarjeta gráfica ni el juego instalado.
- **Los modelos y animaciones del juego**: más de cien criaturas que caminan, atacan, bailan y explotan.
- **Pensado para vertical**: encuadres automáticos, subtítulos palabra por palabra y aviso cuando un texto queda bajo los botones de TikTok, Reels o Shorts.
- **Sonido completo**: pasos, bloques y voces suenan solos, con música original compuesta a la medida del video.
- **Pensado para agentes**: un comando revisa el video sin dibujarlo, otro lo muestra entero en una sola imagen, y los errores dicen cómo arreglarlos.

## Escenarios listos para usar

Catorce lugares ya construidos, con su luz, sus sonidos, sus habitantes y sus tomas de cámara. Se piden en una línea:

```python
s = v.scene(4)
p = s.stage("village")                            # o "aldea"
s.player(p["street"]).walk((1.2, 1.8), at=0, seconds=2, then="camera").wave(2.4)
p.view("wide").push(0.3, seconds=4)
```

<table>
<tr>
<td align="center"><img src="docs/escenarios/village.gif" width="200" alt="Aldea"><br><code>village</code></td>
<td align="center"><img src="docs/escenarios/mine.gif" width="200" alt="Mina"><br><code>mine</code></td>
<td align="center"><img src="docs/escenarios/tunnel.gif" width="200" alt="Dentro de la mina"><br><code>tunnel</code></td>
<td align="center"><img src="docs/escenarios/portal.gif" width="200" alt="Portal del Nether"><br><code>portal</code></td>
</tr>
<tr>
<td align="center"><img src="docs/escenarios/nether.gif" width="200" alt="Nether"><br><code>nether</code></td>
<td align="center"><img src="docs/escenarios/house.gif" width="200" alt="Casa"><br><code>house</code></td>
<td align="center"><img src="docs/escenarios/house_inside.gif" width="200" alt="Interior de la casa"><br><code>house_inside</code></td>
<td align="center"><img src="docs/escenarios/lab.gif" width="200" alt="Laboratorio"><br><code>lab</code></td>
</tr>
<tr>
<td align="center"><img src="docs/escenarios/enchanting.gif" width="200" alt="Encantamientos"><br><code>enchanting</code></td>
<td align="center"><img src="docs/escenarios/farm.gif" width="200" alt="Granja"><br><code>farm</code></td>
<td align="center"><img src="docs/escenarios/ancient_city.gif" width="200" alt="Calabozo del Warden"><br><code>ancient_city</code></td>
<td align="center"><img src="docs/escenarios/end.gif" width="200" alt="End del dragón"><br><code>end</code></td>
</tr>
<tr>
<td align="center"><img src="docs/escenarios/river.gif" width="200" alt="Río"><br><code>river</code></td>
<td align="center"><img src="docs/escenarios/desert.gif" width="200" alt="Desierto"><br><code>desert</code></td>
</tr>
</table>

`python3 -m minecraftframes stages village` dice qué sitios, bloques, tomas y habitantes tiene cada uno, y los dibuja. Estos GIF salen de [projects/escenarios/video.py](projects/escenarios/video.py).

## Marea, un mundo propio

Dos protagonistas, una fortaleza submarina con su guardiana, mercaderes y monturas de diseño original, sin modelos ni texturas del juego. Salen de [projects/marea/video.py](projects/marea/video.py).

<table>
<tr>
<td align="center"><img src="docs/marea/fortaleza.gif" width="200" alt="Fortaleza submarina"><br>Fortaleza submarina</td>
<td align="center"><img src="docs/marea/nadar.gif" width="200" alt="Nadar"><br>Nadar</td>
<td align="center"><img src="docs/marea/bucear.gif" width="200" alt="Bucear"><br>Bucear</td>
<td align="center"><img src="docs/marea/pescar.gif" width="200" alt="Pescar"><br>Pescar</td>
</tr>
<tr>
<td align="center"><img src="docs/marea/cerdo.gif" width="200" alt="Montar el cerdo lanudo"><br>Montar el cerdo lanudo</td>
<td align="center"><img src="docs/marea/caballo.gif" width="200" alt="Montar el caballo de niebla"><br>Montar el caballo de niebla</td>
<td align="center"><img src="docs/marea/comerciar.gif" width="200" alt="Comerciar"><br>Comerciar</td>
</tr>
</table>

## Uso

Necesita Python 3.10 o superior y git.

```bash
git clone https://github.com/Tolgrim-arch/minecraftframes && cd minecraftframes
python3 -m minecraftframes setup                  # instala todo en .venv y baja los assets oficiales, una sola vez
python3 -m minecraftframes render origen-creeper  # el ejemplo; con --final sale en 1080x1920
```

```python
from minecraftframes import Video, World

v = Video("explosion", music="tension")
s = v.scene(4)
s.world = World.terrain("plains", seed=3)
steve = s.player((0, 0))
creeper = s.mob("creeper", (5, -1))
creeper.walk((1.5, 0), at=0, seconds=2).swell(at=2, seconds=1)
steve.turn(creeper, at=2)
s.explode(creeper, at=3)
s.camera.shot(steve, "full", angle=20)
s.text("§cNo mires atrás", y=0.2)
```

La guía completa está en [AGENTS.md](AGENTS.md). Claude Code, Antigravity y Codex la leen solos: basta con pedirles el video. Además traen ocho skills en [.agents/skills](.agents/skills) para crear, sincronizar con música, narrar, entregar y mejorar la herramienta. Para empezar por una, escribe `/mcf-crear-video` (en Codex, `$mcf-crear-video`).

Para no partir de cero, hay una plantilla por tipo de video (curiosidad, explicación, noticia, polémica y musical), con su gancho, ritmo y cierre: `python3 -m minecraftframes new mi-noticia --type noticia`.

En Windows, usa `python` en lugar de `python3`.

## Límites

- Usa los modelos de Bedrock Edition. Algunas criaturas se ven distintas en Java.
- Los líquidos no fluyen y la redstone no funciona sola: lo que pasa se escribe.
- La voz se graba aparte, o se prueba con una sintética.

## Derechos

NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.

Este repositorio no contiene los archivos del juego: se descargan de [Mojang/bedrock-samples](https://github.com/Mojang/bedrock-samples) en tu computador, y su uso, también en los videos que publiques, sigue el [EULA](https://www.minecraft.net/eula) y las [normas de uso](https://www.minecraft.net/usage-guidelines) de Minecraft.

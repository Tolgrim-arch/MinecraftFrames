# MinecraftFrames

Shorts verticales animados con los bloques, criaturas, objetos y sonidos oficiales de Minecraft, escritos en Python por personas o por agentes de IA.

![Fotogramas de "El origen del creeper"](docs/muestra.jpg)

- **Motor 3D propio**: sombras, agua, luz de antorchas, atardeceres, Nether y End. Corre en cualquier computador, sin tarjeta gráfica ni el juego instalado.
- **Los modelos y animaciones del juego**: más de cien criaturas que caminan, atacan, bailan y explotan.
- **Pensado para vertical**: encuadres automáticos, subtítulos palabra por palabra y aviso cuando un texto queda bajo los botones de TikTok, Reels o Shorts.
- **Sonido completo**: pasos, bloques y voces suenan solos, con música original compuesta a la medida del video.
- **Pensado para agentes**: un comando revisa el video sin dibujarlo, otro lo muestra entero en una sola imagen, y los errores dicen cómo arreglarlos.

## Uso

Necesita Python 3.10 o superior y git.

```bash
git clone https://github.com/Tolgrim-arch/minecraftframes && cd minecraftframes
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
python -m minecraftframes setup                   # baja los assets oficiales, una sola vez
python -m minecraftframes render origen-creeper   # el ejemplo; con --final sale en 1080x1920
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

La guía completa está en [AGENTS.md](AGENTS.md). Claude Code, Antigravity y Codex la leen solos: basta con pedirles el video.

## Límites

- Usa los modelos de Bedrock Edition. Algunas criaturas se ven distintas en Java.
- Los líquidos no fluyen y la redstone no funciona sola: lo que pasa se escribe.
- La voz se graba aparte, o se prueba con una sintética.

## Derechos

NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.

Este repositorio no contiene los archivos del juego: se descargan de [Mojang/bedrock-samples](https://github.com/Mojang/bedrock-samples) en tu computador, y su uso, también en los videos que publiques, sigue el [EULA](https://www.minecraft.net/eula) y las [normas de uso](https://www.minecraft.net/usage-guidelines) de Minecraft.

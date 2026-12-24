"""El creeper nació de un error: Notch confundió las medidas del cerdo.

Hechos: minecraft.net ("Meet the Creeper", Jens Bergensten) y Wikipedia, "Creeper (Minecraft)". 20 de agosto de 2009, el modelo; 1 de septiembre de 2009, Survival Test 0.24.
Sin voz: lo cuentan los textos, y cada corte cae en el compás de la música (100 bpm: un compás son 2,4 s).
"""

from minecraftframes import Video, World

v = Video("origen-creeper", music="curious", music_level=0.6)


def line(s, text, at=0.0, until=None, **style):
    return s.text(text, at, until, **{"y": 0.75, "size": 8, "width": 0.9, "lines": 4, **style})


# 1. gancho: un creeper que se acerca y mira
s = v.scene(beats=8)
s.world = World.terrain("plains", seed=3)
c = s.mob("creeper", (0, -5))
c.walk((0, 0), at=0, seconds=2.4)
c.look_at("camera", at=2.0)
s.camera.go((0.5, 1.5, 4.6), (0, 1.1, 0), fov=46).go((0.35, 1.45, 3.3), (0, 1.25, 0), at=0, seconds=4.8, how="out")
s.text("Este monstruo", 0, 2.4, y=0.2, enter="drop")
s.text("fue un §cERROR", 2.4, y=0.2, enter="slam")
s.camera.shake(2.4, 0.35, 0.8)
s.sound("synth:boom", 2.4, 0.9)
c.swell(3.6, 1.6, sound=False)
s.sound("mob.creeper.fuse", 3.6, 0.5)

# 2. la idea: un cerdo
s = v.scene(beats=8, transition="blocks")
s.world = World.terrain("plains", seed=8)
s.world.fill((-3, 0, -3), (3, 0, 3), "oak_fence", hollow=True)
for x, z in ((-1.5, -1.5), (1.4, -1.8)):
    s.mob("pig", (x, z), face="southeast", baby=True)
pig = s.mob("pig", (0, 0), face=25)
pig.appear(at=0.6)
pig.look_at("camera", at=1.2).say(at=1.2)
s.camera.shot(pig, "full", angle=-15, height=0.4).push(0.2, seconds=4.8)
s.text("§eAgosto de 2009", y=0.16, size=9)
line(s, "Notch quería hacer\nun simple §dcerdo", 0.6)

# 3. el error: se cambian el largo y el alto
s = v.scene(beats=12, transition="zoom")
s.world = World.flat(40, "white_concrete")
pig = s.mob("pig", (0, 0), face="west")
s.camera.go((0.9, 1.6, 7.2), (0, 0.9, 0), fov=42)
s.tooltip("Cerdo", ["Largo: 16", "Alto: 8"], 0.3, 2.4, y=0.2, colour="#FF55FF", size=8)
s.tooltip("Cerdo", ["Largo: §c8", "Alto: §c16"], 2.4, 4.8, y=0.2, colour="#FF55FF", size=8)
line(s, "Pero cambió por error\nel §blargo§r y el §balto", 0.3, 4.8)
s.sound("synth:tick", 2.4, 0.8)
pig.pose({"body": {"rotation": (-90, 0, 0), "position": (0, 13.5, -10)}, "head": {"position": (0, 15, 11)}}, at=2.4, seconds=0.5)
pig.tremble(2.4, 2.2).say("ambient", 2.5, pitch=0.7)
s.flash(4.8, 0.35, "#FFFFFF", 0.9)
pig.vanish(4.8, sound=None)
c = s.mob("creeper", (0, 0), face="south")
c.appear(4.8, sound=None)
c.look_at("camera", at=5.0)
s.sound("synth:boom", 4.8, 1.0)
s.camera.shake(4.8, 0.4, 1.0)
line(s, "y salió esto...", 4.95, enter="slam")

# 4. la piel: textura de hojas
s = v.scene(beats=8, transition="blocks")
s.world = World.terrain("forest", seed=5)
for x, y, z in ((-2, 0, -2), (-2, 1, -2), (-1, 0, -3), (2, 0, -2), (2, 1, -2), (1, 0, -3), (0, 0, -4), (0, 1, -4)):
    s.world.set((x, y, z), "oak_leaves")
c = s.mob("creeper", (0, 0), face=20)
s.camera.shot(c, 2.8, angle=-35).orbit(c, seconds=4.8, degrees=60)
line(s, "Su verde sale de\nlas §ahojas§r del juego")
s.text("¡Camuflaje!", 2.4, y=0.18, colour="#55FF55", enter="pop")
s.sound("random.pop", 2.4, 0.7)

# 5. por qué da miedo: silencio, siseo, explosión
s = v.scene(beats=12, transition="fade")
s.world = World.terrain("plains", seed=11)
s.place_time("sunset")
steve = s.player((0, 0), face="south")
s.world.set((-2, 0, 0), "torch")
steve.hold("iron_pickaxe")
c = s.mob("creeper", (4.5, -7), face="south")
c.walk((1.7, -1.4), at=0, seconds=4.6, steps=False, then=steve)
s.camera.shot(steve, "full", angle=22, height=0.12).push(0.12, seconds=4.6)
line(s, "Casi no hace ruido\nhasta que está cerca...", 0, 4.6)
steve.turn(c, at=5.0, seconds=0.2)
c.swell(4.8, 1.2)
steve.jump(5.0, 0.5, 0.3)
s.explode(c, at=6.0, power=3.2)
steve.die(6.05)

# 6. remate: hoy es un icono
s = v.scene(beats=8, transition="flash")
s.world = World.terrain("cherry", seed=4)
c = s.mob("creeper", (0, 0))
c.dance(0, 4.8).look_at("camera")
for x, z, k in ((-1.15, -1.6, "pig"), (1.15, -1.6, "pig")):
    s.mob(k, (x, z), face="south").dance(0, 4.8)
s.camera.shot(c, "full", angle=0, height=0.12).push(0.12, seconds=4.8)
s.toast("De error a leyenda", "gunpowder", at=0.3, seconds=4.2)
line(s, "Hoy es la cara\nde §aMinecraft", 0.6)
s.burst("happy", c, 0.3, count=40, seconds=4, spread=1.2)

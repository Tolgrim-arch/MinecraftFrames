"""Muestra del estilo Témpera: Nilo corre por la pradera, salta al lomo de un brisal y se van volando."""

from minecraftframes import Video, World

v = Video("muestra-tempera", style="tempera", captions=False)

s = v.scene(6)
s.world = World.terrain("plains", size=128, seed=4, clear=15, hills=4).plant(0.42, seed=2)
for x, z, h in ((-6, -11, 5), (2, -14, 6), (10, -10, 5), (17, -14, 6), (24, -8, 6)):
    s.world.tree((x, int(s.floor(x, z)), z), "oak", h, seed=x)
s.place_time(16.4)

nilo = s.player((-10, 0), face="east").run((5, 0), at=0, seconds=3)
brisal = s.mob("brisal", (-20, 7, -3), face="east")
brisal.fly((-12, 4, -3), (-3, 1.0, -0.4), (2.4, 0.9, 0), (8, 2.0, 0.5), (14, 5, 1.5), (18, 8.5, 6), (18, 12, 13), at=0, seconds=6)
nilo.leap(brisal, at=2.05, seconds=0.62)
nilo.wave(at=4.6, seconds=1.4)

s.camera.shot(nilo, 2.9, angle=48, height=0.14, follow=True)
s.camera.shot(nilo, 4.1, angle=48, height=0.2, at=2.2, seconds=1.6, follow=True, side="east")

"""Marea: aventuras de Lumo y Nerea en el mundo propio del canal. Una escena, y un GIF, por cada acción.

Todo es diseño original de `minecraftframes/originals/`: personajes, criaturas, bloques, cielo y partículas. No usa modelos ni texturas del juego.
`python -m minecraftframes gif marea` los dibuja.
"""

from minecraftframes import Video

v = Video("marea", captions=False)

# 1. la fortaleza submarina: Lumo y Nerea bajan hacia ella, y la guardiana les sale al paso
s = v.scene(6)
p = s.stage("sea_fortress")
s.mob("lumo", (2.4, 8.0, 23)).swim((-0.8, 7.0, 11), at=0, seconds=6, under=True)
s.mob("nerea", (5.2, 6.6, 22.5)).swim((3.0, 5.6, 10.5), at=0, seconds=6, under=True)
g = p.cast["guardian"]
g.path.start = (-19, 17, 6)
g.path.keys.clear()
g.yaw.keys.clear()
g.swim((-9, 14.5, 7.5), (2, 12.5, 6), (13, 14, 1), (22, 18, -8), at=0, seconds=6.4)
s.camera.go((4.5, 7.6, 33), (0.5, 10.5, -10), fov=62).go((1.6, 7.6, 25), (0.5, 11.0, -10), at=0, seconds=6)

# 2. nadar por encima del mar
s = v.scene(5)
p = s.stage("cove")
a = s.mob("lumo", (-6.0, -0.08, 15.4)).swim((4.0, -0.08, 15.4), at=0, seconds=5, under=False)
b = s.mob("nerea", (-7.4, -0.08, 17.6)).swim((2.6, -0.08, 17.6), at=0, seconds=5, under=False)
for who in (a, b):
    s.burst("splash", who, 0, count=110, seconds=5, spread=(0.7, 0.05, 0.4), size=0.7, speed=0.55)
s.camera.go((-3.4, 2.4, 23.4), (-6.9, 0.3, 16.4), fov=48).go((5.8, 2.0, 23.4), (3.0, 0.3, 16.4), at=0, seconds=5, how="linear")

# 3. nadar por debajo del mar, entre peces
s = v.scene(5)
p = s.stage("cove")
a = s.mob("lumo", (-6.4, -2.4, 16)).swim((-1.4, -3.2, 16), (4.6, -2.5, 16), at=0, seconds=5, under=True)
b = s.mob("nerea", (-7.8, -4.3, 17)).swim((-2.6, -5.1, 17), (3.2, -4.6, 17), at=0, seconds=5, under=True)
for who in (a, b):
    s.burst("bubble", who, 0, count=46, seconds=5, spread=0.25)
s.camera.go((-3.4, -3.4, 23.4), (-6.8, -3.6, 16.5), fov=52).go((6.8, -3.2, 23.4), (3.8, -3.8, 16.5), at=0, seconds=5, how="linear")

# 4. pescar desde el muelle
s = v.scene(6)
p = s.stage("cove")
a = s.mob("nerea", (6.0, 9.6))
line = a.fish((5.0, -0.1, 14.2), at=0.2, bite=3.4, scale=1.5)
s.mob("lumo", (7.6, 9.3), face=20).look_at(line, at=0.5).cheer(at=4.0, seconds=1.6)
s.camera.go((12.2, 3.0, 19.5), (4.7, 0.5, 10.2), fov=55).push(0.08, seconds=6)

# 5. montar un cerdo lanudo
s = v.scene(5)
p = s.stage("cove")
pig = s.mob("woolly_pig", (-6.5, -16.6)).walk((5.5, -16.6), at=0, seconds=5)
s.mob("lumo", (0, -14)).sit_on(pig).wave(1.4, 1.8)
s.camera.go((-1.2, 1.9, -9.6), (-5.9, 1.15, -16.6), fov=46).go((9.8, 1.8, -9.9), (5.9, 1.15, -16.6), at=0, seconds=5, how="linear")

# 6. montar un caballo de niebla, al galope
s = v.scene(5)
p = s.stage("cove")
horse = s.mob("mist_horse", (-17, -16.6)).walk((15, -16.6), at=0, seconds=5)
s.mob("nerea", (0, -14)).sit_on(horse)
s.camera.go((-11.6, 2.2, -11.6), (-16.4, 1.75, -16.6), fov=56).go((20.4, 2.0, -11.8), (15.2, 1.75, -16.6), at=0, seconds=5, how="linear")

# 7. comerciar con las nutrias
s = v.scene(5)
p = s.stage("cove")
a = s.mob("lumo", (-6.5, -4.7), face="north")
a.trade(p.cast["trader"], give="shell_coin", get="glow_pearl", at=0.5)
a.look_at("camera", at=3.6).cheer(at=3.8, seconds=1.0)
s.mob("nerea", (-8.0, -4.6), face="north").look_at(a, at=0.3).nod(at=3.0)
s.camera.go((-2.6, 2.8, 0.2), (-7.4, 1.35, -6.0), fov=57).push(0.08, seconds=5)

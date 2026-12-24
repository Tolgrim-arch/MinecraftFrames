"""Los escenarios listos para usar, uno por escena y con algo que pasa en cada uno: es la demostración del README, y de aquí se copia cómo se usa cada uno."""

from minecraftframes import Video

v = Video("escenarios", music="curious", captions=False)


def scene(name, title, **options):
    s = v.scene(4)
    p = s.stage(name, **options)
    s.text(title, 0.0, y=0.17, enter="none", size=10)
    return s, p


# 1. aldea: Steve llega a la plaza y saluda
s, p = scene("village", "Aldea")
steve = s.player(p["street"]).walk((1.2, 1.8), at=0, seconds=2.2, then="camera").wave(2.4)
p.view("wide").push(0.3, seconds=4)

# 2. mina: camina hacia la entrada mientras sale el carro
s, p = scene("mine", "Mina")
s.player((2.4, 5.5), face="north").hold("iron_pickaxe").walk(p["mouth"], at=0, seconds=4)
p.view("wide").push(0.35, seconds=4)

# 3. dentro de la mina: pica un diamante y lo recoge
s, p = scene("tunnel", "Picando en la mina")
steve = s.player((1.8, -0.8), face="east").hold("diamond_pickaxe").mine(0.2, 1.8).look_at(p.block("diamond"))
s.break_block(p.block("diamond"), at=0.2, seconds=1.8)
s.item("diamond", (3.4, 0.9, 0.5), scale=0.7).appear(2.0, poof=False).collect(steve, at=2.7)
steve.turn("camera", at=3.0).cheer(3.0, 0.8)
s.camera.go((-0.6, 2.0, 4.6), (2.4, 1.35, -0.2), fov=54).push(0.12, seconds=4)
s.light((0.8, 2.6, 2.6), "#FFC890", power=1.6, radius=8)

# 4. portal: se enciende y Steve lo cruza
s, p = scene("portal", "Portal del Nether", lit=False)
steve = s.player((0.5, 1.6), face="north").hold("flint_and_steel").attack(0.6)
p.light_up(at=0.9)
steve.walk(p["portal"], (0.5, -4.6), at=1.7, seconds=1.7).vanish(3.4, poof=False, sound="portal.travel")
s.burst("portal", (0.5, 3, -4.4), 3.4, count=60, spread=0.6)
p.view("wide").push(0.25, seconds=4)

# 5. Nether: al borde del lago de lava, con un ghast
s, p = scene("nether", "El Nether")
s.player(p["center"]).hold("golden_sword").walk(p["edge"], at=0, seconds=2.6).look_at(p.cast["ghast"], at=1.0)
p.cast["ghast"].say("scream", 1.6)
p.view("wide").push(0.3, seconds=4)

# 6. casa: abre la puerta y entra
s, p = scene("house", "Casa")
s.player(p["garden"], face="north").walk((0.5, -4.8), at=0, seconds=1.8).walk((0.5, -9), at=2.3, seconds=1.7)
s.open(p.block("door"), at=2.0)
p.view("wide").push(0.35, seconds=4)

# 7. interior: abre el cofre y mira el horno
s, p = scene("house_inside", "Dentro de la casa")
steve = s.player(p["center"]).walk(p["chest"], at=0, seconds=1.0, then="east")
s.open(p.block("chest"), at=1.2)
s.open(p.block("chest"), at=2.3, shut=True)
steve.walk(p["crafting_table"], at=2.6, seconds=1.1, then="north")
s.camera.go((-1.6, 2.5, 7.4), (1.6, 1.35, -1.6), fov=54).push(0.12, seconds=4)

# 8. laboratorio: el creeper del tubo se enfada
s, p = scene("lab", "Laboratorio")
steve = s.player((1.9, -2.6), face="north").look_at(p.cast["creeper"])
p.cast["creeper"].swell(1.0, 1.4).calm(2.5)
steve.walk((1.7, -0.2), at=1.6, speed=2.0, then="north").tremble(2.8, 1.1)
p.view("wide").push(0.22, seconds=4)

# 9. encantamientos: la espada sale encantada
s, p = scene("enchanting", "Encantamientos")
steve = s.player(p["table"]).hold("diamond_sword").attack(1.2)
s.sound("block.enchanting_table.use", 1.4).burst("magic", steve, 1.4, count=50, spread=0.8).light(steve, "#B060FF", power=4, radius=5, at=1.4, until=2.2)
steve.flash("#C080FF", 1.4, 0.8).turn("camera", at=2.2).cheer(2.5, 1.2)
s.camera.go((2.3, 2.9, 4.4), (0.4, 1.3, -2.2), fov=54).push(0.15, seconds=4)

# 10. granja: da de comer a los cerdos
s, p = scene("farm", "Granja")
s.player(p["pigs"]).hold("carrot").point(0.4, 2.8)
for name in ("pig", "pig2", "piglet"):
    p.cast[name].walk((-5.0 - 0.9 * (name == "pig2"), {"pig": 2.4, "pig2": 3.9, "piglet": 1.2}[name]), at=0.2, seconds=1.4, then="east").say(at=1.8)
    s.burst("heart", p.cast[name], 1.8, count=6, seconds=1.6, spread=0.5)
s.camera.go((0.6, 3.1, 8.8), (-4.4, 1.1, 0.6), fov=58).push(0.2, seconds=4)

# 11. calabozo del Warden: el chillón lo despierta
s, p = scene("ancient_city", "Calabozo del Warden")
steve = s.player((1.9, 2.0), face="north").sneak(0, 1.4)
p.shriek(at=0.9)
p.cast["warden"].walk((0.8, -4.0), at=1.5, seconds=2.4).say("roar", 1.5)
steve.walk((2.2, 3.0), at=1.9, speed=1.6)
p.view("wide").push(0.12, seconds=4)

# 12. End: vuela el dragón y revienta un cristal
s, p = scene("end", "El End del dragón")
s.player(p["center"]).hold("bow").turn("north").look_at(p.cast["dragon"])
c = p.cast["crystal1"]
s.explode(c, at=2.2, power=3.4, blocks=False)
p.view("wide").push(0.12, seconds=4)

# 13. río: sale en barca
s, p = scene("river", "Río")
boat = p.cast["boat"].walk((5.6, -1.3, -11), at=0.4, seconds=4.2)
s.player((6, 2)).sit_on(boat)
s.camera.go((7.6, 2.4, 9.5), (4.6, 0.6, -6), fov=60).push(0.15, seconds=4)

# 14. desierto: a camello
s, p = scene("desert", "Desierto")
camel = p.cast["camel"].walk((1.2, 1.2), at=0, seconds=4)
s.player((3, -4)).sit_on(camel).wave(1.6)
p.view("wide").push(0.25, seconds=4)

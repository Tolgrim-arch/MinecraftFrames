"""What has to keep working: the language of video.py, the exactness of the timing, and that the picture and the sound come out."""

import math
import re

import numpy as np
import pytest

from minecraftframes import Video, World, assets, cli, font, molang, overlay, render, sound, stages, tempo
from minecraftframes.music.song import LAYERS, MODES, STYLES
from minecraftframes.raster import Engine, Textures
from minecraftframes.tools import ROOT

pytestmark = pytest.mark.skipif(not assets.installed(), reason="run `python -m minecraftframes setup`")


@pytest.fixture(scope="module")
def engine():
    return Engine(180, 320, samples=1, shadow_size=512)


def scene(seconds=4.0, **k):
    v = Video("t", **k)
    s = v.scene(seconds)
    s.world = World.flat(24)
    return v, s


def test_words_are_times():
    v = Video("t")
    s = v.scene(say="El cerdo vio otro cerdo, y explotó.")
    first, second = s.time("cerdo"), s.time("cerdo#2")
    assert 0 < first < second < s.time("explotó") < s.seconds
    assert s.time("EXPLOTO+0.5") == pytest.approx(s.time("explotó") + 0.5)
    assert s.time("otro cerdo") == s.time("otro")
    assert s.time("end-1") == pytest.approx(s.seconds - 1)
    with pytest.raises(ValueError, match="It says"):
        s.time("vaca")


@pytest.mark.parametrize("style", sorted(STYLES))
def test_bars_are_whole_frames(style):
    v = Video("t", music=style)
    for _ in range(3):
        v.scene(beats=4)
    assert v.frames == pytest.approx(v.duration * v.fps, abs=1e-6)
    assert v.scenes[2].beat(0) == pytest.approx(0, abs=1e-6)
    assert len(render.song(v)) >= v.duration * sound.SR - 1


def test_walk_arrives_and_looks_ahead():
    _, s = scene()
    a = s.mob("zombie", (0, 0)).walk((3, 0), (3, 2), at=1, seconds=2)
    assert a.pos(1) == pytest.approx([0, 0, 0])
    assert a.pos(3) == pytest.approx([3, 0, 2])
    assert a.yaw(1.8) % 360 == pytest.approx(270)                              # east
    assert a.yaw(3) % 360 == pytest.approx(0)                                  # south
    assert s.steps


def test_world_changes_only_from_its_second():
    _, s = scene()
    s.place((1, 0, 0), "stone", at=1)
    s.break_block((1, 0, 0), at=2, seconds=1)
    assert [s.world.get((1, 0, 0), t) for t in (0.5, 1.5, 2.9, 3.0)] == ["air", "stone", "stone", "air"]
    s.explode((5, 0, 5), at=1, power=2)
    assert s.world.get((5, -1, 5), 0) != "air" == s.world.get((5, -1, 5), 1)


def test_feet_are_on_the_highest_block():
    _, s = scene()
    s.world.fill((2, 0, -1), (4, 0, 1), "stone")
    a = s.mob("zombie", (0, 0)).walk((3, 0), at=0, seconds=3)
    assert a.pos(1)[1] == pytest.approx(0)
    assert a.pos(1.9)[1] == pytest.approx(1)
    b = s.player((1.75, 0.5))                                                  # over the edge: it does not sink
    assert b.pos(2)[1] == pytest.approx(1)


def test_hollow_is_only_walls():
    w = World.flat(16).fill((-2, 0, -2), (2, 0, 2), "oak_fence", hollow=True)
    assert w.get((0, 0, 0)) == "air"
    assert w.get((2, 0, 0)).startswith("oak_fence")


def test_frames_do_not_depend_on_the_order(engine):
    v, s = scene()
    c = s.mob("creeper", (0, 0)).walk((2, 0), at=0)
    s.explode(c, at=2)
    s.camera.shot(c, "full")
    a = v.frame(2.3, engine)
    v.frame(0.0, engine)
    assert np.array_equal(a, v.frame(2.3, engine))
    assert a.std() > 10


def test_shot_keeps_the_actor_in_the_picture():
    for kind in ("creeper", "pig", "ender_dragon", "chicken", "ghast"):
        _, s = scene()
        a = s.mob(kind, (0, 4, 0))
        s.camera.shot(a, "full", angle=40)
        x, y, d = s.on_screen(a.centre(0), 0)
        assert d > 0
        assert 0.4 < x < 0.6
        assert 0.3 < y < 0.6


@pytest.mark.parametrize("make", [
    lambda s: s.player((0, 0), variant="alex").hold("apple", hand="left").hold("diamond_sword").wave(0).point(0).nod(0).shake(0).cheer(0).sit(0).sneak(0).dance(0),
    lambda s: s.mob("villager", (0, 0), profession="librarian").say(at=0).hurt(0),
    lambda s: s.mob("sheep", (0, 0), dye="red", baby=True).tremble(0).pose({"head": (0, 30, 0)}, at=0),
    lambda s: s.item("diamond", (0, 0)).collect(s.player((1, 1)), at=1),
    lambda s: s.block("tnt", (0, 0)).fall(0, height=5).light_fuse(0),
    lambda s: s.mob("ender_dragon", (0, 5, 0)).look_at("camera"),
    lambda s: s.mob("villager", (0, 0), biome="desert", profession="cleric", level=3),
    lambda s: s.mob("horse", (0, 0), variant="black", markings="whitedots", armor="gold", saddle=True),
    lambda s: s.player((2, 2)).sit_on(s.mob("boat", (0, 0), variant="cherry").walk((3, 0), at=0, seconds=2)),
    lambda s: s.mob("tropicalfish", (0, 1, 0), dye=("blue", "yellow"), markings=2),
    lambda s: s.mob("wolf", (0, 0)).state(is_angry=1).sit(0).spin(0).grow(2, at=0),
])
def test_everything_the_guide_names_is_drawn(engine, make):
    v, s = scene()
    make(s)
    s.weather("rain")
    s.build((-2, 0, -5), ["###\n#.#", "###\n#.#"], {"#": "oak_planks", ".": "air"}, at=0.1)
    s.light((0, 2, 2), "#FF8040", power=3)
    s.place_time("night").place_time("dawn", at=1, seconds=2)
    s.hearts([(0, 20), (1, 3)], food=12)
    s.hotbar(["diamond_sword", ("tnt", 12)], selected=1)
    s.toast("Hola", "diamond")
    s.tooltip("Espada", ["Daño"], y=0.4)
    s.bossbar("Dragón", [(0, 1), (3, 0)])
    s.chat([(0, "<Steve> hola")])
    s.crosshair()
    s.text(lambda t: f"{t:.1f}", enter="type")
    s.camera.shake(0, power=2).orbit((0, 1, 0), at=1, seconds=2).zoom(30, at=2)
    assert v.frame(0.5, engine).shape == (320, 180, 3)
    assert s.all_cues()


@pytest.mark.parametrize("kind", ["cut", "fade", "flash", "blocks", "pixels", "portal", "zoom"])
def test_transitions(engine, kind):
    v, s = scene(1)
    n = v.scene(1, transition=kind)
    n.world = s.world
    for t in (0.95, 1.0, 1.05):
        assert v.frame(t, engine).shape == (320, 180, 3)


def test_every_mob_is_drawn_and_none_is_under_the_ground():
    from minecraftframes.mobs import FLOATING, catalogue, variants

    _, s = scene()
    for name in catalogue():
        for look in [{}, *({"variant": x} for x in variants(name)[:20]), *([{"baby": True}] if "baby" in catalogue()[name]["geometry"] else [])]:
            a = s.mob(name, (0, 0), **look)
            q = a.quads(0.3, s.textures)
            assert len(q), (name, look)
            if name not in FLOATING | {"ender_dragon"}:
                assert q.p[..., 1].min() > -0.2, (name, look)
    assert 2.5 < s.mob("enderman", (0, 0)).height < 3 and 4 < s.mob("ghast", (0, 0)).height < 9


def test_villagers_wear_what_their_world_does():
    v = Video("t")
    s = v.scene(1)
    s.world = World.terrain("snowy", seed=1)
    snow, desert = s.mob("villager", (0, 0)), s.mob("villager", (0, 0), biome="desert")
    assert snow.look["biome"] == "snowy"
    assert snow.model.quads.tex[0] != desert.model.quads.tex[0]


def test_a_rider_goes_and_turns_with_its_mount():
    _, s = scene()
    horse = s.mob("horse", (0, 0)).walk((4, 0), at=0, seconds=2)
    steve = s.player((3, 3)).sit_on(horse)
    for t in (0.5, 1.5):
        assert np.allclose(steve.pos(t)[[0, 2]], horse.pos(t)[[0, 2]])
        assert steve._turned(t) == horse._turned(t)


def test_check_finds_what_is_wrong():
    v, s = scene(2)
    s.world.fill((-1, 0, -1), (1, 3, 1), "stone")
    s.mob("pig", (0, 0, 0))
    s.camera.go((0.5, 1.5, 0.5), (5, 1, 5))
    s.overlays.append(overlay.Overlay(0, 2, lambda c, t, left: None, "mine", lambda t: (-50, 500, 500, 600)))  # drawn by hand: the tool cannot move it
    s.text("tarde", at=9)
    found = " ".join(str(p) for p in render.check(v))
    for text in ("camera is inside", "pig is inside", "cut by the edge", "begins at 9.00"):
        assert text in found


@pytest.mark.parametrize(("call", "hint"), [
    (lambda s: s.mob("creper", (0, 0)), "creeper"), (lambda s: s.mob("horse", (0, 0), markings="dots"), "whitedots"),
    (lambda s: s.mob("villager", (0, 0), profession="baker"), "butcher"), (lambda s: s.mob("villager", (0, 0), biome="mars"), "desert"), (lambda s: s.mob("cow", (0, 0), variant="blue"), "warm"),
    (lambda s: s.mob("pig", (0, 0), armor="gold"), "no armor"), (lambda s: s.item("diamnd", (0, 0)), "diamond"), (lambda s: s.world.set((0, 0, 0), "ston"), "stone"),
    (lambda s: s.sound("random.explod", 0), "random.explode"), (lambda s: s.burst("hart", (0, 0, 0)), "heart"),
])
def test_errors_carry_the_answer(call, hint):
    with pytest.raises(ValueError, match=hint):
        call(scene()[1])


def test_letters_of_spanish():
    assert font.known("¿Qué pasó, ñandú? ¡ÁÉÍÓÚÜÑ 100% ºC — «x»") in ("", "«»", "—", "—«»", "«»—")
    lines, size = overlay.fit("Una frase bastante larga para la pantalla", None, 900)
    assert len(lines) <= 3
    assert max(font.width(x) for x in lines) * size <= 900


def test_molang():
    env = molang.Env(life_time=2.0)
    assert molang.value("math.cos(query.life_time * 90) * 2 + 1", env) == pytest.approx(-1)
    assert molang.value("query.life_time > 1 ? 5 : 6", env) == 5


def test_sound_is_loud_and_placed(tmp_path):
    v, s = scene(3)
    s.sound("random.explode", 1.0)
    f = tmp_path / "a.wav"
    info = render.audio(v, f)
    x = np.abs(sound.read_audio(f)).max(1)
    assert np.argmax(x > 0.05) / sound.SR == pytest.approx(1.0, abs=0.03)
    assert info["peak"] < 0
    assert -18 < info["lufs"] < -12


def test_voice_is_cut_by_scenes(tmp_path):
    from minecraftframes import voice

    (tmp_path / "audio").mkdir()
    t = np.arange(int(sound.SR * 1.2)) / sound.SR
    talk = np.sin(2 * math.pi * 180 * t) * (0.5 + 0.5 * np.sin(2 * math.pi * 4 * t)) * 0.5
    x = np.concatenate([talk, np.zeros(sound.SR), talk])
    sound._write(tmp_path / "audio" / "voice.wav", np.stack([x, x], 1))
    files = voice.split_recording(tmp_path, ["Hola a todos.", "Chao a todos."])
    lengths = [len(sound.read_audio(f)) / sound.SR for f in files]
    assert lengths == pytest.approx([1.4, 1.4], abs=0.35)
    words, _, f = voice.Narration(tmp_path).scene(1, "Hola a todos.")
    assert len(words) == 3
    assert f == files[0]


def test_new_project_works(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["new", "mi-video"]) == 0
    assert cli.main(["check", "mi-video"]) == 0
    assert cli.main(["render", "mi-video", "--span", "0-0.2", "--workers", "1"]) == 0
    assert (tmp_path / "projects/mi-video/build/mi-video-part.mp4").stat().st_size > 1000
    b = tmp_path / "projects/mi-video/build"
    assert cli.main(["light", "mi-video"]) == 1                                # there is no final one yet
    assert render.light(b / "mi-video-part.mp4").stat().st_size < 7e6
    assert cli.main(["render", "otro"]) == 1
    assert "mi-video" in capsys.readouterr().err


# ---------------------------------------------------------------------- stages
@pytest.mark.parametrize("name", stages.STAGES)
def test_stages_are_ready_to_film(engine, name):
    v = Video("t", captions=False)
    s = v.scene(2)
    p = s.stage(name)
    for k, spot in p.spots.items():                                            # one stands on each place, and not inside of something
        a = s.player(spot)
        at = a.pos(0)
        assert s.world._free(at + (0, 0.9, 0), 0), k
        assert not s.world._free(at - (0, 0.3, 0), 0), k
        a.vanish(0, poof=False)
    for k, c in p.blocks.items():
        assert s.world.get(c) != "air" or name in ("portal", "end"), k         # the portal unlit and the egg that is not there yet
    assert len(p.views) >= 3
    for k in p.views:
        x = Video("t", captions=False).scene(2)
        x.stage(name).view(k)
        im = x.render(1.0, engine)
        assert im.std() > 6, k
        assert not (im == im[0, 0]).all(), k
    assert name in stages.tell(name)


def test_stages_answer_to_their_names_in_spanish():
    for said, name in (("aldea", "village"), ("Interior de la casa", "house_inside"), ("calabozo-del-warden", "ancient_city"), ("río", "river"), ("end", "end")):
        assert stages.find(said) == name
    with pytest.raises(ValueError, match="village"):
        stages.find("vilage")
    s = Video("t").scene(2)
    p = s.stage("aldea", biome="desert", life=False)
    assert not p.cast
    with pytest.raises(ValueError, match="it has"):
        p["moon"]
    with pytest.raises(ValueError, match="no option"):
        s.stage("aldea", colour="red")


def test_a_room_is_walked_and_filmed_from_outside():
    _, s = scene()
    s.world.fill((-4, 0, -4), (4, 4, 4), "stone", hollow=True).fill((-4, 4, -4), (4, 4, 4), "stone").room((-3, 0, -3), (3, 3, 3))
    assert s.player((0, 0)).pos(0)[1] == 0                                     # on its floor, not on its roof
    assert not s.world.hides(np.array([0.5, 2.0, 4.5]))                        # the wall towards the camera
    q = s.world.mesh(0, s.video.textures)[0]
    on = s.world.seen_from((0, 2, 12), q)
    assert on is not None and 0 < on.sum() < len(q)


def test_a_chest_opens():
    _, s = scene(2)
    s.world.set((0, 0, 0), "chest[facing=south]")
    before = len(s.cues)
    s.open((0, 0, 0), at=1)
    assert len(s.cues) > before
    e = Engine(120, 200, samples=1, shadow_size=256)
    s.camera.go((1.5, 2, 4), (0.5, 0.5, 0.5))
    assert np.abs(s.render(0.5, e).astype(int) - s.render(1.9, e).astype(int)).max() > 30


def test_check_leaves_the_inhabitants_alone(tmp_path):
    (tmp_path / "video.py").write_text('from minecraftframes import Video\nv = Video("t")\ns = v.scene(1)\np = s.stage("farm")\ns.player(p["pigs"])\np.view("pens")\n')
    assert not render.check(render.load(tmp_path))


def test_gif(tmp_path):
    from PIL import Image

    (tmp_path / "video.py").write_text('from minecraftframes import Video, World\nv = Video("t")\nfor k in ("stone", "dirt"):\n    s = v.scene(0.5)\n    s.world = World.flat(16, k)\n    s.mob("pig", (0, 0)).walk((1, 0), at=0, seconds=0.5)\n')
    files = render.gifs(tmp_path, width=120, fps=10, tell=lambda *a: None)
    assert len(files) == 2
    with Image.open(files[1]) as im:
        assert im.size[0] == 120 and im.n_frames == 5 and im.info["loop"] == 0
    with pytest.raises(RuntimeError, match="no scene 9"):
        render.gifs(tmp_path, scenes=[9])


# ---------------------------------------------------------------------- swim, fish, trade
def test_a_swimmer_lies_in_the_water_and_a_diver_too():
    _, s = scene(3)
    s.world.fill((-5, -5, 3), (5, -1, 7), "water")
    for y, under in ((-0.1, False), (-3.0, True)):
        a = s.player((-3, y, 5)).swim((3, y, 5), at=0, seconds=3)
        assert a.swims[0][2] is under
        q = a.quads(1.5, s.textures).p
        assert np.ptp(q[..., 0]) > 1.4 > np.ptp(q[..., 2])
        assert np.allclose(a.centre(1.5), (0, y, 5))


def test_what_bites_hangs_from_the_line():
    _, s = scene(5)
    a = s.player((0, 0))
    line = a.fish((0, -0.1, 6), at=0, bite=2)
    assert np.allclose(line.end(1.5), (0, -0.1, 6), atol=0.3)
    assert not line.fish.visible(1.5) and line.fish.visible(2.5)
    assert np.linalg.norm(line.end(4) - line.tip(4)) < 1.5
    assert 0.5 < np.linalg.norm(line.tip(1.5) - a.hand(1.5)) < 1.5              # the line leaves from the end of the rod
    with pytest.raises(ValueError, match="later bite"):
        a.fish((0, -0.1, 6), at=0, bite=1)


def test_a_trade_changes_what_each_one_holds():
    _, s = scene()
    a, b = s.player((0, 0)), s.player((0, 2))
    a.trade(b, at=0)
    assert a._holding(0.2).name == "emerald" == b._holding(1.0).name
    assert a._holding(3).name == "bread" and b._holding(3) is None


# ---------------------------------------------------------------------- what an agent finds
SKILLS = sorted((ROOT / ".agents" / "skills").glob("*/SKILL.md"))
EXAMPLES = [(f.parent.name, x) for f in SKILLS for x in re.findall(r"```python\n(.*?)```", f.read_text(encoding="utf-8"), re.DOTALL) if "Video(" in x]


def test_skills_are_the_same_for_every_agent(capsys):
    assert len(SKILLS) >= 8
    assert cli.main(["skills", "--check"]) == 0, capsys.readouterr().out
    for f in SKILLS:
        head = f.read_text(encoding="utf-8").split("---\n")[1]
        name, about = re.fullmatch(r"name: ([a-z0-9-]{1,64})\ndescription: (.+)\n", head).groups()
        assert name == f.parent.name
        assert len(about) <= 1024 and ": " not in about                        # a colon would break its YAML


def test_the_documents_name_only_commands_and_skills_that_exist():
    known = set(cli._parser()._subparsers._group_actions[0].choices)
    for f in (*SKILLS, ROOT / "AGENTS.md", ROOT / "README.md"):
        text = f.read_text(encoding="utf-8")
        assert set(re.findall(r"python3? -m minecraftframes ([a-z]+)", text)) <= known, f
        assert set(re.findall(r"`(mcf-[a-z-]+)`", text)) <= {x.parent.name for x in SKILLS}, f


@pytest.mark.parametrize(("name", "code"), EXAMPLES, ids=[n for n, _ in EXAMPLES])
def test_examples_of_the_skills_work(engine, tmp_path, name, code):
    (tmp_path / "video.py").write_text(code, encoding="utf-8")
    v = render.load(tmp_path)
    assert not [str(p) for p in render.check(v) if "no recording" not in p.text]
    for s in v.scenes:
        assert v.frame(s.start + s.seconds / 2, engine).std() > 6


@pytest.mark.parametrize(("line", "hint"), [
    ("p.wlk((1, 0))", "did you mean walk"), ("s.walk((1, 0))", "belongs to Actor"), ("s.camera.pan(1)", "it has go shot"), ("p.walk(3, 0)", "Actor.walk(*to"),
    ("s.text('a', color='red')", "colour="), ("print(x", "never closed"), ("q.walk((1, 0))", "'q' is not defined"), ("import nothing_like_this", "uses only"),
])
def test_a_mistake_is_told_with_its_line(tmp_path, capsys, line, hint):
    (tmp_path / "video.py").write_text(f"from minecraftframes import Video, World\nv = Video('t')\ns = v.scene(1)\ns.world = World.flat(16)\np = s.mob('pig', (0, 0))\n{line}\n")
    assert cli.main(["check", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "video.py:6: " in err and hint in err and "Traceback" not in err


def test_check_finds_what_is_never_seen():
    v, s = scene(2)
    v.music = "polka"
    s.text("nunca", at=1, until=0.5)
    s.camera.shot(s.mob("pig", (0, 0)).attack(at=5), "full")
    found = " ".join(str(p) for p in render.check(v))
    for text in ("no music 'polka'", "never seen", "attack begins at 5.00"):
        assert text in found


def test_times_that_do_not_exist_are_refused(tmp_path, capsys):
    (tmp_path / "video.py").write_text("from minecraftframes import Video, World\nv = Video('t')\ns = v.scene(1)\ns.world = World.flat(16)\n")
    assert cli.main(["frame", str(tmp_path), "9"]) == 1
    assert cli.main(["sheet", str(tmp_path), "--span", "5-6"]) == 1
    assert capsys.readouterr().err.count("lasts 1.00 s") == 2
    for bad in (["sheet", str(tmp_path), "--span", "8-2"], ["chek", "t"]):
        with pytest.raises(SystemExit):
            cli.main(bad)
    assert "did you mean check" in capsys.readouterr().err


def test_projects_are_found_from_any_folder(monkeypatch):
    for where in (ROOT / "docs", ROOT.parent):
        monkeypatch.chdir(where)
        assert cli._project("escenarios") == ROOT / "projects" / "escenarios"


def test_api_tells_everything(capsys):
    from minecraftframes import reference

    for c in reference.classes():
        assert reference.usage(c, "scene" if c == "Video" else reference.methods(c)[0]) if reference.methods(c) else True
        assert cli.main(["api", c]) == 0
    assert cli.main(["api", "walk", "s.text", "camera.shot", "mob"]) == 0
    out = capsys.readouterr().out
    assert "Actor.walk(*to, at=0.0" in out and "enter='pop'" in out and "profession=None" in out
    assert cli.main(["api", "wlk"]) == 1
    assert "walk" in capsys.readouterr().err


def test_a_python_without_the_dependencies_is_told_what_to_do(monkeypatch, tmp_path):
    from minecraftframes import bootstrap

    monkeypatch.setattr(bootstrap, "NEEDS", ("nothing_like_this",))
    monkeypatch.setattr(bootstrap, "ROOT", tmp_path)
    assert bootstrap.ready(["help"]) is None
    with pytest.raises(SystemExit, match="minecraftframes setup"):
        bootstrap.ready(["check", "x"])
    python = bootstrap.venv_python(tmp_path / ".venv")                          # and if there is a .venv, it goes on there
    python.parent.mkdir(parents=True)
    python.touch()
    ran = []
    monkeypatch.setattr(bootstrap.subprocess, "run", lambda cmd, **k: ran.append(cmd) or type("R", (), {"returncode": 3}))
    with pytest.raises(SystemExit) as e:
        bootstrap.ready(["check", "x"])
    assert e.value.code == 3 and ran == [[str(python), "-m", "minecraftframes", "check", "x"]]


# ---------------------------------------------------------------------- tempo
@pytest.mark.parametrize("style", sorted(STYLES))
def test_the_composed_music_beats_where_the_video_does(style):
    v = Video("t", music=style)
    v.scene(beats=32)
    x = render.song(v)
    assert len(x) == pytest.approx(v.duration * sound.SR, abs=2)
    heard = tempo.measure(x, sound.SR)
    assert heard.bpm == pytest.approx(v.bpm, rel=0.003) or heard.other == pytest.approx(v.bpm, rel=0.003)


def _clicks(bpm, lead=0.0, seconds=30.0):
    """A kick on every beat and a soft hat between them, after `lead` seconds of silence."""
    x, t = np.zeros((int((lead + seconds) * sound.SR), 2)), np.arange(int(0.12 * sound.SR)) / sound.SR
    kick = np.sin(2 * math.pi * 60 * t) * np.exp(-t * 30)
    hat = np.random.default_rng(1).normal(0, 0.12, len(t)) * np.exp(-t * 80)
    for n in range(int(seconds * bpm / 60) - 1):
        for at, hit in ((n, kick), (n + 0.5, hat)):
            i = int((lead + at * 60 / bpm) * sound.SR)
            x[i : i + len(t)] += hit[: len(x) - i, None]
    return x


@pytest.mark.parametrize(("bpm", "lead"), [(92, 0.0), (100, 1.3), (124.5, 0.4), (128, 0.0), (160, 0.7)])
def test_the_tempo_of_a_song_is_heard(bpm, lead):
    t = tempo.measure(_clicks(bpm, lead), sound.SR)
    assert t.bpm == pytest.approx(bpm, abs=0.1)
    assert t.first == pytest.approx(lead, abs=0.025)
    assert t.sure
    assert tempo.measure(_clicks(bpm, lead), sound.SR, bpm=bpm).first == pytest.approx(t.first, abs=0.01)


def test_noise_and_silence_have_no_clear_tempo():
    rng = np.random.default_rng(3)
    assert not tempo.measure(rng.normal(0, 0.1, sound.SR * 20), sound.SR).sure
    hits = np.zeros(sound.SR * 30)
    for k in rng.uniform(0, 29, 60):
        hits[int(k * sound.SR) :][:4000] += np.exp(-np.arange(4000) / 600) * rng.normal(0, 1, 4000)
    assert not tempo.measure(hits, sound.SR).sure
    with pytest.raises(RuntimeError, match="no tempo"):
        tempo.measure(np.zeros(sound.SR * 10), sound.SR)


def test_a_song_of_your_own_needs_nothing_else(tmp_path, capsys):
    (tmp_path / "audio").mkdir()
    sound._write(tmp_path / "audio" / "tema.wav", _clicks(128, lead=1.5) * 0.5)
    (tmp_path / "video.py").write_text("from minecraftframes import Video, World\nv = Video('t', music='audio/tema.wav')\n"
                                       "for _ in range(12):\n    s = v.scene(beats=4)\n    s.world = World.flat(40)\n")
    v = render.load(tmp_path)
    assert v.bpm == pytest.approx(128, abs=0.05)                                # as it is: not moved to whole frames
    assert v.music_from == pytest.approx(1.5, abs=0.025)
    assert not render.check(v)
    for i, s in enumerate(v.scenes):                                           # twelve cuts later, still on the beat
        assert s.start == pytest.approx(i * 4 * 60 / v.bpm, abs=0.5 / v.fps + 1e-6)
        assert s.start + s.beat(0) == pytest.approx(i * 4 * 60 / v.bpm, abs=1e-3)
    x = np.abs(render.song(v)).max(1)
    assert np.argmax(x > 0.05) / sound.SR < 0.03                                # the silence before the first beat is gone
    assert (tmp_path / "build" / "tempo.json").is_file()
    assert cli.main(["tempo", str(tmp_path / "audio" / "tema.wav")]) == 0
    assert "128.00 bpm" in capsys.readouterr().out
    assert cli.main(["tempo", "nada.mp3"]) == 1


def test_a_song_that_is_not_there_is_told(tmp_path, capsys):
    (tmp_path / "video.py").write_text("from minecraftframes import Video\nv = Video('t', music='audio/nada.mp3')\nv.scene(beats=4)\n")
    assert cli.main(["check", str(tmp_path)]) == 1
    assert "no music 'audio/nada.mp3'" in capsys.readouterr().err


def test_picture_is_the_same_with_any_number_of_threads(engine):
    """Rows are dealt out among the threads: none may be drawn twice or left out."""
    import numba

    v, s = scene()
    s.world.set((0, 0, -2), "glass")
    s.mob("pig", (0, 0))
    s.camera.go((2, 2.5, 5), (0, 0.8, -1))
    many = v.frame(1.0, engine)
    n = numba.get_num_threads()
    numba.set_num_threads(1)
    try:
        one = v.frame(1.0, engine)
    finally:
        numba.set_num_threads(n)
    assert np.array_equal(one, many)


# ---------------------------------------------------------------------- news and technology
NEWS = {
    "headline": lambda s: s.headline("La consola nueva llega sin lector de discos", source="Ejemplo, 24 dic 2026"),
    "versus": lambda s: s.versus("Java", "Bedrock", [("Mods", "Miles", "Complementos", "left"), ("Año", 2009, 2011)], title="¿Cuál?"),
    "timeline": lambda s: s.timeline([("2009", "Primera prueba"), ("2011", "Sale completo")], title="Historia"),
    "stat": lambda s: s.stat(3500000, "jugadores a la vez", suffix="+"),
    "bars": lambda s: s.bars([("A", 92.5), ("B", 61), ("Nada", 0)], unit=" M", highlight="A"),
    "source": lambda s: s.source("Ejemplo, 24 dic 2026"),
}


@pytest.mark.parametrize("kind", NEWS)
def test_news_graphics_stay_where_they_are_seen(kind):
    _, s = scene()
    o = NEWS[kind](s)
    for t in (0.0, 0.2, 1.0, 3.9):
        picture = np.zeros((1920, 1080, 3), np.uint8)
        o.draw(overlay.Canvas(picture), t, 4 - t)
    rows, cols = np.nonzero(picture.any(axis=2))
    left, top, right, low = overlay.SAFE
    assert left <= cols.min() and cols.max() < right + 5 and top <= rows.min() and rows.max() < low + 5
    a, b, c, d = o.box(1)
    assert a - 2 <= cols.min() and cols.max() <= c + 2 and b - 2 <= rows.min() and rows.max() <= d + 2
    small = np.zeros((640, 360, 3), np.uint8)                                  # a draft has the same card, smaller
    o.draw(overlay.Canvas(small), 3.9, 0.1 + 1)
    assert small.any()


def test_numbers_are_written_in_spanish():
    from minecraftframes.news import number

    assert [number(2009), number(12500), number(3500000.5, 1), number(92.5, 1), number(2500000, group=False)] == ["2009", "12.500", "3.500.000,5", "92,5", "2500000"]


@pytest.mark.parametrize(("call", "hint"), [
    (lambda s: s.headline("palabra " * 90), "shorten the title"), (lambda s: s.versus("a", "b", [("x", "Supercalifragilisticoespialidoso", "1")]), "Supercali"),
    (lambda s: s.versus("a", "b", [("x", 1)]), "what, left, right"), (lambda s: s.timeline([("2009", "algo " * 40)] * 3), "keep 4 or 5"),
    (lambda s: s.bars([("a", 1)], highlight="b"), "none of the bars"), (lambda s: s.bars([("a", -1)]), "zero or more"),
    (lambda s: s.timeline([("1", "a"), ("2", "b")], times=[1]), "one for each"),
])
def test_news_graphics_say_what_to_change(call, hint):
    with pytest.raises(ValueError, match=hint):
        call(scene()[1])


def test_check_sees_late_rows_and_covered_text():
    v, s = scene(2)
    s.timeline([("1", "a"), ("2", "b"), ("3", "c")], every=1.0)
    s.text("encima", y=0.4)
    found = " ".join(str(p) for p in render.check(v))
    assert "last row appears" in found and "one over the other" in found


def test_the_rows_of_a_card_follow_the_narration():
    v = Video("t")
    s = v.scene(say="Primero salió la prueba y después el juego completo.")
    o = s.timeline([("2009", "Prueba"), ("2011", "Juego")], at="salió", times=["prueba", "juego"])
    assert o.rows == pytest.approx([s.time("prueba"), s.time("juego")])


@pytest.mark.parametrize("name", sorted(STYLES))
def test_a_style_of_music_is_well_written(name):
    st = STYLES[name]
    for pattern in (st.kick, st.snare, st.hat, st.bass):
        assert len(pattern) == 16
    assert not st.stab or len(st.stab) == 16
    assert len(st.arp) == 16
    assert st.mode in MODES and st.bpm and st.use
    for tune in (st.lead, st.answer):
        assert all(0 <= b < st.phrase * 4 for b, _, _ in tune)


def test_there_is_music_for_every_kind_of_video():
    assert set(STYLES) >= {"engine", "arcade", "curious", "tension", "news", "chill", "dance", "funk", "epic", "sunny", "mystery"}
    assert set(LAYERS) >= {"stab", "answer"}
    used = {name for _, row in render._parts(16) for name in row.split()}
    assert {"stab", "answer"} <= used                      # a style that has them must be heard


def test_music_can_be_heard_without_a_video(tmp_path, capsys):
    assert cli.main(["music", "news", "funk", "--seconds", "6", "--out", str(tmp_path)]) == 0
    for name in ("news", "funk"):
        x = sound.read_audio(tmp_path / f"{name}.mp3")
        assert 5 < len(x) / sound.SR < 9 and np.abs(x).max() > 0.2
    assert cli.main(["music", "epik", "--out", str(tmp_path)]) == 1
    assert "epic" in capsys.readouterr().err


def test_a_scene_with_only_the_sky_and_a_text_can_be_drawn(engine):
    v = Video("t")
    s = v.scene(1)
    s.dimension = "void"
    s.text("hola")
    assert v.frame(0.5, engine).any()


def _drawn(o, at=2.0):
    picture = np.zeros((1920, 1080, 3), np.uint8)
    o.draw(overlay.Canvas(picture), at, 4 - at)
    return np.nonzero(picture.any(axis=2))


AT_THE_EDGES = {
    "title": lambda s: s.text("Este título es bastante largo y no cabe en una línea", y=0.14),
    "low text": lambda s: s.text("Y esta frase de abajo, escrita muy baja, explica el dato", y=0.8),
    "side text": lambda s: s.text("a un lado", x=0.95, y=0.6),
    "hearts": lambda s: s.hearts(14, food=18),
    "hotbar": lambda s: s.hotbar(["bread"]),
    "toast": lambda s: s.toast("Un título de logro", "bread", sound=False),
    "high tooltip": lambda s: s.tooltip("Cerdo", ["Largo: 16", "Alto: 8"], y=0.15, size=8),
    "tooltip": lambda s: s.tooltip("Un objeto con nombre largo", ["y una línea"], x=0.9, y=0.6),
    "bossbar": lambda s: s.bossbar("Jefe", 0.5),
    "chat": lambda s: s.chat([(0, "<Ana> un mensaje bastante largo que ocupa todo el ancho")]),
    "image": lambda s: s.image(np.full((8, 8, 4), 255, np.uint8), x=0.9, y=0.6, width=0.4),
    "source": lambda s: s.source("Ejemplo inventado para la prueba, 25 dic 2026"),
    "tall card": lambda s: s.headline("Una noticia larga que llena la tarjeta " * 2, y=0.7, source="Ejemplo"),
}


@pytest.mark.parametrize("name", sorted(AT_THE_EDGES))
def test_nothing_is_drawn_under_the_apps(name):
    v, s = scene()
    if name == "image":
        v.load_image = lambda file: file
    o = AT_THE_EDGES[name](s)
    rows, cols = _drawn(o)
    left, top, right, low = overlay.SAFE
    assert rows.min() >= top - 8 and rows.max() < low + 8 and cols.min() >= left - 8 and cols.max() < right + 8
    under = rows > overlay.BUTTONS[1] + 8
    assert not under.any() or cols[under].max() < overlay.BUTTONS[0] + 8
    assert not [p for p in render.check(v) if "apps draw" in p.what]


def test_the_subtitles_leave_the_buttons_free():
    v = Video("t")
    s = v.scene(say="Los subtítulos extraordinariamente largos también quedan libres.")
    for o in s.subtitles():
        _, top, right, low = o.box(0)
        assert right <= overlay.BUTTONS[0] and low <= overlay.SAFE[3] and top >= overlay.BUTTONS[1]


def test_frame_with_zones_shades_what_the_apps_cover():
    picture = np.zeros((1920, 1080, 3), np.uint8)
    overlay.draw_zones(overlay.Canvas(picture))
    assert picture[10, 10].any() and picture[1900, 540].any() and picture[1200, 930].any() and not picture[700, 540].any()


FORCED = {                                                                    # what a video.py could write to leave the free part
    "text at the very bottom": lambda s: s.text("abajo del todo", y=0.99),
    "text over the top": lambda s: s.text("arriba del todo", y=0.0),
    "huge size": lambda s: s.text("Extraordinariamente", size=30),
    "many lines": lambda s: s.text("uno\n" * 14, size=12, lines=20),
    "low captions": lambda s: None,
    "hearts": lambda s: s.hearts(10, y=0.97, size=30),
    "hotbar": lambda s: s.hotbar(["bread"], y=0.0, size=20),
    "toast": lambda s: s.toast("Logro", "bread", y=0.95, sound=False),
    "tooltip": lambda s: s.tooltip("Objeto", ["línea"] * 20, y=0.99, size=20),
    "bossbar": lambda s: s.bossbar("Un jefe con un nombre larguísimo de verdad", 0.5, y=0.0, size=12),
    "chat": lambda s: s.chat([(0, "<Ana> hola")] * 5, y=0.99, size=40, width=1.0),
    "image": lambda s: s.image(np.full((64, 8, 4), 255, np.uint8), y=0.9, width=0.9),
    "wide card": lambda s: s.headline("Noticia", width=0.9, y=0.99),
    "low source": lambda s: s.source("Ejemplo", y=0.99),
}


@pytest.mark.parametrize("name", sorted(FORCED))
def test_the_free_part_cannot_be_left(name):
    v, s = scene()
    if name == "low captions":
        v.captions = {"y": 0.97, "size": 30}
        s = v.scene(say="Los subtítulos extraordinariamente largos.")
    if name == "image":
        v.load_image = lambda file: file
    FORCED[name](s)
    left, top, right, low = overlay.SAFE
    for o in [*s.overlays, *s.subtitles()]:
        rows, cols = _drawn(o, 1.0)
        assert rows.min() >= top - 8 and rows.max() < low + 8 and cols.min() >= left - 8 and cols.max() < right + 8, (rows.min(), rows.max(), cols.min(), cols.max())
        under = rows > overlay.BUTTONS[1] + 8
        assert not under.any() or cols[under].max() < overlay.BUTTONS[0] + 8
    assert not [str(p) for p in render.check(v) if "apps draw" in p.text]


def test_the_final_video_is_not_made_with_something_under_the_apps(tmp_path):
    (tmp_path / "video.py").write_text(
        "from minecraftframes import Video\nfrom minecraftframes.overlay import Overlay\nv = Video('x', music=None)\ns = v.scene(1)\ns.sky_colour = '#000000'\n"
        "s.overlays.append(Overlay(0, 1, lambda c, t, left: None, 'mine', lambda t: (0, 1700, 1080, 1800)))\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="apps draw"):
        render.render(tmp_path, quality="final")
    assert cli.main(["render", str(tmp_path), "--final", "--force"]) == 1


def test_each_hand_holds_its_own_thing(engine):
    def seen(**left):
        _, s = scene()
        a = s.player((0, 0)).hold("diamond_sword")
        if left:
            a.hold(left["item"], hand="left")
        s.camera.shot(a, "full")
        return a, len(a.quads(0.1, s.textures).p)

    _, alone = seen()
    two, both = seen(item="torch")
    assert both > alone
    assert two._holding(0.1).name == "diamond_sword"                       # the left one does not take the right one's place
    assert two._holding(0.1, "left").name == "torch"
    two.hold(None, at=0.5, hand="left")
    assert two._holding(1.0, "left") is None
    assert two._holding(1.0) is not None
    with pytest.raises(ValueError, match="right"):
        two.hold("apple", hand="up")


def test_a_shield_is_held_with_its_model_in_either_hand(engine):
    _, s = scene()
    a = s.player((0, 0))
    s.camera.shot(a, "full")
    bare = len(a.quads(0.1, s.textures).p)
    a.hold("shield").hold("shield", hand="left")
    assert len(a.quads(0.1, s.textures).p) == bare + 2 * 12                # two cubes each


def test_shot_of_several_frames_them_all():
    _, s = scene()
    a, b = s.player((-2.5, 0)), s.mob("pig", (2.5, 0))
    s.camera.shot([a, b], "full", angle=0)
    for who in (a, b):
        x, y, d = s.on_screen(who.centre(0), 0)
        assert d > 0
        assert 0.1 < x < 0.9
        assert 0.2 < y < 0.8
    with pytest.raises(ValueError, match="only actors"):
        s.camera.shot([a, (0, 0, 0)])


def test_armor_covers_the_body_and_follows_it():
    _, s = scene()
    bare, dressed = s.player((0, 0)), s.player((3, 0), armor="diamond")
    plain, full = bare.quads(0.3, s.textures), dressed.quads(0.3, s.textures)
    assert len(full) > len(plain)
    assert np.ptp(full.p[..., 0]) > np.ptp(plain.p[..., 0])                  # it goes outside the skin
    skin = len(plain)
    dressed.wave(at=1, seconds=1.5)
    moved = np.abs(dressed.quads(1.7, s.textures).p[skin:] - full.p[skin:]).max(axis=(1, 2))
    assert moved.max() > 0.3                                                 # the sleeve goes with the arm


def test_armor_is_put_on_and_taken_off():
    _, s = scene()
    a = s.player((0, 0))
    a.wear(helmet="iron_helmet", at=1).wear(chestplate="elytra", at=2).wear("none", at=3)
    n = [len(a.quads(t, s.textures)) for t in (0.5, 1.5, 2.5, 3.5)]
    assert n[0] == n[3] < n[1] < n[2]
    assert [a.wearing("helmet", t) for t in (0.5, 1.5, 3.5)] == [None, "iron", None]
    assert [c[1] for c in s.cues] == ["armor.equip_iron", "armor.equip_elytra"]
    for name in ("leather", "chainmail", "gold", "netherite", "copper"):
        assert len(s.player((0, 0), armor=name).quads(0.3, s.textures)) > n[0]
    assert len(s.player((0, 0), helmet="turtle").quads(0.3, s.textures)) > n[0]
    assert len(s.mob("zombie", (0, 0), armor="iron").quads(0.3, s.textures)) > len(s.mob("zombie", (0, 0)).quads(0.3, s.textures))


def test_the_elytra_is_behind_and_opens_to_glide():
    _, s = scene(6)
    a = s.player((0, 3, 0), chestplate="elytra")                              # it looks south: its back is north, -z
    bare = s.player((0, 3, 0))
    wings = a.quads(0.3, s.textures).p[len(bare.quads(0.3, s.textures)) :]
    assert wings[..., 2].mean() < -0.1
    folded = np.ptp(wings[..., 0])
    a.glide((0, 3, 12), at=1, seconds=3)
    q = a.quads(2.5, s.textures).p
    assert np.ptp(q[-len(wings) :][..., 0]) > folded * 1.6
    assert np.ptp(q[..., 1]) < 1.0 < np.ptp(q[..., 2])                        # it lies along the way it flies
    assert abs(a.centre(2.5)[1] - 3) < 1e-6


def test_open_wings_meet_over_the_back():
    from minecraftframes import armor

    seen = armor.assets.image("textures/models/armor/elytra")[..., 3] > 0
    for k in (0.5, 1.0):
        q = armor.elytra(Textures(), np.eye(4), np.eye(4), *armor.wings(k))
        u = (np.arange(20) + 0.5) / 20
        w = np.array([[(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b] for a in u for b in u])
        xy, at = np.einsum("sk,qkc->qsc", w, q.uv).astype(int), np.einsum("sk,qkc->qsc", w, q.p) * 16
        x = at[seen[xy[..., 1], xy[..., 0]]][:, 0]
        assert -x[x < 0].max() + x[x > 0].min() < 1.5                        # no body shows between the two


@pytest.mark.parametrize(("call", "hint"), [
    (lambda s: s.player((0, 0), armor="diamnd"), "diamond"), (lambda s: s.player((0, 0), armor="elytra"), "chestplate"),
    (lambda s: s.player((0, 0), boots="iron_helmet"), "boots='iron'"), (lambda s: s.player((0, 0), leggings="turtle"), "helmet"),
    (lambda s: s.mob("pig", (0, 0), helmet="iron"), "wears no helmet"), (lambda s: s.player((0, 0)).glide((0, 5, 5)), "elytra"),
    (lambda s: s.player((0, 0)).wear(), "what to put on"),
])
def test_armor_errors_carry_the_answer(call, hint):
    with pytest.raises(ValueError, match=hint):
        call(scene()[1])


def test_things_are_held_with_the_transforms_of_the_game():
    from minecraftframes import grip

    _, s = scene()
    a = s.player((0, 0))
    centre = {kind: (grip.held(a.model, "rightitem", kind)[:3, 3] * 16).round(2).tolist() for kind in grip.DISPLAY}
    assert centre["handheld"] == [6.0, 12.5, -6.0]                         # sixteenths: ahead of the fist
    assert centre["generated"] == [6.0, 13.0, -5.0]
    assert centre["bow"] == [5.0, 14.5, 0.0]
    assert centre["rod"] == [6.0, 14.5, -6.0]
    left = grip.held(a.model, "leftitem", "handheld")
    assert (left[:3, 3] * 16).round(2).tolist() == [-6.0, 12.5, -6.0]
    slim = s.player((0, 0), variant="alex")
    assert (grip.held(slim.model, "rightitem", "handheld")[:3, 3] * 16).round(2).tolist() == [5.5, 12.0, -6.0]
    assert grip.kind_of("diamond_axe") == "handheld"
    assert grip.kind_of("apple") == "generated"


def test_aiming_and_blocking_need_the_thing_in_the_hand(engine):
    _, s = scene()
    a = s.player((0, 0)).hold("bow").hold("shield", hand="left")
    a.aim(at=0.5, seconds=1.5)
    assert a._item_state(0.6, "right", a._holding(0.6)) == "bow_pulling_0"
    assert a._item_state(1.6, "right", a._holding(1.6)) == "bow_pulling_2"
    assert a._item_state(2.1, "right", a._holding(2.1)) is None            # let go
    arm = a._extra(1.0)["rightarm"]["rotation"][0]
    assert arm < -80                                                       # raised ahead
    a.block(at=2.5)
    assert a._item_state(2.6, "left", a._holding(2.6, "left")) == "shield_blocking"
    for act in (s.player((2, 0)).aim, s.player((3, 0)).block):
        with pytest.raises(ValueError, match="hold"):
            act()
    b = s.player((4, 0)).hold("crossbow").aim(0)
    assert b._item_state(1.3, "right", b._holding(1.3)) == "crossbow_arrow"
    c = s.player((5, 0)).hold("trident").aim(0)
    assert len(c.quads(0.5, s.textures).p) > 0


def test_an_arrow_flies_to_its_target_sticks_and_hurts(engine):
    _, s = scene()
    a, b = s.player((-4, 0)).hold("bow"), s.mob("zombie", (4, 0))
    a.aim(at=0.2, seconds=1.0, target=b, speed=25)
    arrow = a.shots[-1]
    assert arrow.hit is b
    assert 1.2 < arrow.lands < 2.0
    assert not arrow.visible(1.1)
    assert arrow.visible(1.3)
    assert b.hops                                                          # it was hurt
    end, later = arrow.pos(arrow.lands), arrow.pos(arrow.lands + 0.5)
    assert abs(end[0] - 4) < 1.0
    assert np.linalg.norm(later - end) < 1.0                               # it goes with who it hit
    b.vanish(2.5)
    assert not arrow.visible(2.6)


def test_a_shot_stops_at_a_wall_and_an_arc_reaches_a_point():
    from minecraftframes import projectile

    start, goal = np.array([0.0, 1.5, 0.0]), np.array([20.0, 3.0, 0.0])
    v = projectile.towards(start, goal, 3.0)
    n = min(np.arange(0.01, 40, 0.01), key=lambda n: np.linalg.norm(projectile.flight(start, v, n) - goal))
    assert np.linalg.norm(projectile.flight(start, v, n) - goal) < 0.05
    with pytest.raises(ValueError, match="too far"):
        projectile.towards(start, np.array([500.0, 0, 0]), 1.0)
    _, s = scene()
    s.world.fill((-2, 0, 5), (2, 4, 5), "stone")
    a = s.player((0, 0)).hold("crossbow")
    a.aim(at=0, seconds=1.5)
    assert a.shots[0].hit == "block"
    assert 4.5 < a.shots[0].pos(3.0)[2] < 5.5
    with pytest.raises(ValueError, match="1.25"):
        s.player((3, 0)).hold("crossbow").aim(0, seconds=1.0)


def test_a_thrown_trident_leaves_the_hand(engine):
    _, s = scene()
    a = s.player((0, 0)).hold("trident")
    a.aim(at=0, seconds=1.0, target=(0, 6))
    assert a._holding(0.5) is not None
    assert a._holding(1.1) is None
    assert a.shots[0].name == "thrown_trident"
    assert len(a.shots[0].quads(2.0, s.textures).p) > 0


# The grips that the person approved, as the game has them. If one of these fails, the grip moved: only the game can justify a new number.
_GRIPS = {
    "generated": ([0.485, 0.8675, -0.4775], [-0.265, 0.8675, -0.4775]),
    "handheld": ([0.29, 0.6699, -0.6605], [-0.46, 0.6699, -0.6605]),
    "rod": ([0.46, 1.0176, -0.6605], [-0.29, 1.0176, -0.6605]),
    "bow": ([0.1698, 0.867, -0.3025], [-0.3471, 0.8725, -0.3333]),
    "crossbow": ([0.8238, 0.5834, -0.2212], [-0.2091, 0.4187, -0.2212]),
    "block": ([0.4545, 0.8518, -0.336], [-0.3485, 0.8793, -0.2335]),
    "shield": ([1.1, 0.3, -0.8], [-1.1, 1.7, -0.8]),
    "shield_blocking": ([0.0179, 0.7133, -1.1485], [-1.3179, 1.1141, -0.779]),
    "trident": ([1.2491, 0.5018, -1.4875], [-0.5491, 1.7232, -1.4875]),
    "trident_throwing": ([0.975, 1.5125, 1.2375], [-0.975, 0.1125, 1.2375]),
}


def test_every_grip_of_each_hand_stays_as_approved():
    from minecraftframes import grip

    _, s = scene()
    a = s.player((0, 0))
    assert set(_GRIPS) == set(grip.DISPLAY)
    for kind, both in _GRIPS.items():
        for bone, want in zip(("rightitem", "leftitem"), both, strict=True):
            got = grip.held(a.model, bone, kind)[:3] @ [0.2, 0.3, 0.1, 1]      # a point off the centre: it sees turns and sizes too
            np.testing.assert_allclose(got, want, atol=1e-3, err_msg=f"{kind} {bone}")


@pytest.mark.parametrize(("item", "act", "t", "want"), [
    ("diamond_sword", None, 0.8, [-0.374, 0.849, 0.46]),
    ("diamond_sword", "attack", 0.1, [-0.448, 1.836, 0.323]),
    ("iron_pickaxe", "mine", 0.4, [-0.235, 1.489, 0.675]),
    ("bow", "aim", 1.2, [-0.252, 1.289, 0.397]),
    ("crossbow", "aim", 1.4, [-0.234, 1.337, 0.776]),
    ("trident", "aim", 0.8, [-0.352, 1.847, 0.182]),
    ("shield", "block", 0.8, [-0.104, 0.996, 0.476]),
])
def test_what_the_hand_holds_moves_as_approved(item, act, t, want):
    _, s = scene()
    a = s.player((0, 0)).hold(item)
    if act == "attack":
        a.attack(0)
    elif act == "mine":
        a.mine(0.2)
    elif act == "aim":
        a.aim(0, seconds=1.5)
    elif act == "block":
        a.block(0)
    m, by, _, _ = a._stand(t)
    bone = a._hand_bone(by, "right")
    h = by[bone].copy()
    h[:3, 3] /= 16
    thing = a._holding(t)
    q = thing.held_quads(m @ h, s.textures, a.model, bone, a._item_state(t, "right", thing))
    np.testing.assert_allclose(q.p.reshape(-1, 3).mean(0), want, atol=2e-3)

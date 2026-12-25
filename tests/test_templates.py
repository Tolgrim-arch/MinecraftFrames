"""`new --type`: each template works as it comes, and still works with other texts."""

import re

import numpy as np
import pytest

from minecraftframes import Video, assets, cli, overlay, render, templates
from minecraftframes.raster import Engine

pytestmark = pytest.mark.skipif(not assets.installed(), reason="run `python -m minecraftframes setup`")

EXPECTED = ("curiosidad", "explicacion", "noticia", "polemica", "musical")


def serious(found):
    return [str(p) for p in found if p.where != "voice" and "example texts" not in p.text]


def make(tmp_path, monkeypatch, kind, name="mi-video"):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["new", name, "--type", kind]) == 0
    return tmp_path / "projects" / name


def test_there_are_five():
    assert tuple(templates.TEMPLATES) == EXPECTED


@pytest.mark.parametrize("kind", EXPECTED)
def test_a_template_works_as_it_comes(tmp_path, monkeypatch, kind):
    folder = make(tmp_path, monkeypatch, kind)
    v = render.load(folder)
    assert v.name == "mi-video"
    found = render.check(v)
    assert not serious(found)
    assert any("example texts" in p.text for p in found)
    assert 10 <= v.duration <= 40
    assert v.scenes[0].overlays                                                 # the hook is on screen from the first frame
    assert min(o.start for o in v.scenes[0].overlays) == 0
    assert max(s.seconds for s in v.scenes) <= 8
    e = Engine(180, 320, samples=1, shadow_size=512)
    for s in v.scenes:
        assert v.frame(s.start + s.seconds / 2, e).std() > 6


@pytest.mark.parametrize("kind", EXPECTED)
def test_a_template_survives_longer_texts(tmp_path, monkeypatch, kind):
    folder = make(tmp_path, monkeypatch, kind)
    f = folder / "video.py"
    head, mark, body = f.read_text(encoding="utf-8").partition("# ---- montaje")
    assert mark
    longer = " y una explicación bastante más larga de lo normal"

    def lengthen(m: re.Match) -> str:                                          # the sentences grow; the labels of a word or two stay
        return m[0] if m[1].startswith("MUSICA") or len(m[2].split()) < 3 else f'{m[1]} = "{m[2]}{longer}"'

    head, n = re.subn(r'(?m)^([A-Z_0-9]+) = "([^"\n]+)"', lengthen, head.replace("EJEMPLO = True", "EJEMPLO = False"))
    assert n >= 3
    f.write_text(head + mark + body, encoding="utf-8")
    found = render.check(render.load(folder))
    assert not [str(p) for p in found if p.where != "voice"]


@pytest.mark.parametrize(("said", "kind"), [("Explicación", "explicacion"), ("polémica", "polemica"), ("news", "noticia"), ("curiosity", "curiosidad"), ("music", "musical")])
def test_a_type_answers_to_other_names(said, kind):
    assert templates.find(said) == kind


def test_an_unknown_type_says_which_there_are(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["new", "mi-video", "--type", "noticas"]) == 1
    assert "noticia" in capsys.readouterr().err
    assert not (tmp_path / "projects").exists()


def test_the_types_are_listed(capsys):
    assert cli.main(["assets", "templates"]) == 0
    out = capsys.readouterr().out
    assert all(k in out for k in EXPECTED)


def test_a_long_word_of_the_subtitles_stays_in_the_safe_part():
    v = Video("t")
    s = v.scene(say="Es contenido completamente nuevo, extraordinariamente desproporcionadísimo.")
    for o in s.subtitles():
        left, _, right, _ = o.box(0)
        assert left >= overlay.SAFE[0] - 20 and right <= overlay.SAFE[2] + 60, (left, right)


def test_the_inhabitants_of_the_stages_do_not_swim_through_walls():
    s = Video("t", captions=False).scene(16)
    s.stage("sea_fortress")
    manta = next(x for x in s.things if getattr(x, "kind", None) == "lantern_manta")
    for t in np.arange(0, 15, 0.1):
        p = manta.pos(t) + (0, min(0.6, manta.height * 0.5), 0)
        assert s.world._free(p, t) or not s.world.hides(p, t), t

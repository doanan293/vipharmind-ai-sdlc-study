import json
import re
from pathlib import Path

import pytest

from report_data import b3, build, cli, sources

FIXTURE = Path(__file__).parent / "fixtures" / "root"
B3FIX = Path(__file__).parent / "fixtures" / "b3"
TASKS = B3FIX / "tasks"


def read_numbers_tex(path: Path) -> dict[str, str]:
    pairs = re.findall(r"\\newcommand\{\\Num([A-Za-z]+)\}\{(.*)\}$", path.read_text(), re.M)
    return dict(pairs)


def test_cli_build_b3(tmp_path):
    cli.main(
        ["build", "--root", str(FIXTURE), "--b3", str(B3FIX), "--tasks", str(TASKS)]
        + ["--out", str(tmp_path)]
    )
    text = (tmp_path / "numbers.tex").read_text()
    assert r"\newcommand{\NumMainSonnetComp}" in text
    assert r"\NumCommits" not in text
    assert (tmp_path / "tables" / "literature.tex").exists()
    assert (tmp_path / "figures").is_dir()


def test_missing_source_gives_pending(tmp_path):
    data = sources.load(tmp_path, tmp_path / "none")
    assert all(v is None for v in data.values())
    build.write(data, tmp_path / "gen")
    tex = read_numbers_tex(tmp_path / "gen" / "numbers.tex")
    assert tex["MainSonnetComp"] == r"\pending{MainSonnetComp}"
    assert tex["LitTotal"] == r"\pending{LitTotal}"


def test_numbers_tex_and_json_have_same_keys(tmp_path):
    build.write(sources.load(FIXTURE, B3FIX, TASKS), tmp_path)
    tex = read_numbers_tex(tmp_path / "numbers.tex")
    js = json.loads((tmp_path / "numbers.json").read_text())
    assert set(tex) == set(js)
    for key in js:
        assert re.fullmatch(r"[A-Za-z]+", key), key
        if js[key] is not None:
            assert tex[key] == js[key]


def test_same_keys_with_and_without_sources(tmp_path):
    full = build.numbers(sources.load(FIXTURE, B3FIX, TASKS))
    empty = build.numbers(sources.load(tmp_path, tmp_path / "none"))
    assert set(full) == set(empty)


def test_literature_values():
    n = build.numbers(sources.load(FIXTURE, B3FIX, TASKS))
    assert n["LitPengFasterPct"] == "55,8"


def test_no_duplicate_keys_between_groups():
    assert set(b3.KEYS).isdisjoint(build.LIT_KEYS)
    assert len(build.LIT_KEYS) == len(set(build.LIT_KEYS))


def test_duplicate_key_raises(monkeypatch):
    monkeypatch.setattr(build, "LIT_KEYS", build.LIT_KEYS + [b3.KEYS[0]])
    monkeypatch.setattr(build, "_literature", lambda lit: dict.fromkeys(build.LIT_KEYS, "1"))
    with pytest.raises(ValueError, match="trùng"):
        build.numbers({"literature": {}})


def test_literature_table_written(tmp_path):
    build.write(sources.load(FIXTURE, B3FIX, TASKS), tmp_path)
    text = (tmp_path / "tables" / "literature.tex").read_text()
    assert r"\toprule" in text and r"\bottomrule" in text

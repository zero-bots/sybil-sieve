import json

import pytest

from sim import practice, red_team
from sybil_sieve import after, scan, uptime, watch

HEAD = "from,to,timestamp,value,method\n"


def export(rows):
    return HEAD + "\n".join(",".join(map(str, r)) for r in rows)


def test_after_finds_shared_receivers_but_not_exchanges():
    day = 86400
    rows = [(f"0xa{i}", "0xowner", day + i, 1, "") for i in range(4)] + [(f"0xb{i}", "0xexchange", day + i, 1, "") for i in range(60)] + [("0xc", "0xfriend", day, 1, ""), ("0xd", "0xowner", 40 * day, 1, "")]
    txs, _ = scan.read(export(rows))
    res = after.outcome(txs, [r[0] for r in rows], day, 30)
    assert all(res[f"0xa{i}"]["gathered"] and res[f"0xa{i}"]["with_others"] == 3 for i in range(4))
    assert res["0xb1"]["moved"] and not res["0xb1"]["gathered"] and not res["0xc"]["gathered"]
    assert not res["0xd"]["moved"]                     # after the window
    table = after.compare({"0xa0": "suspect", "0xb1": "fine", "0xc": "fine"}, res)
    assert table[0]["gathered"] == 1 and table[2]["gathered"] == 0


def test_after_command(tmp_path, capsys):
    (tmp_path / "t.csv").write_text(export([(f"0xa{i}", "0xowner", 86400 + i, 1, "") for i in range(3)]))
    (tmp_path / "s.csv").write_text("wallet,score,verdict,main_clue\n0xa0,0.9,suspect,X\n0xa1,0.9,suspect,X\n0xa2,0.1,fine,X\n")
    args = [str(tmp_path / "t.csv"), "--scores", str(tmp_path / "s.csv"), "--out", str(tmp_path / "o.csv")]
    assert after.main([*args, "--start", "1970-01-02"]) == 0 and "100.0%" in capsys.readouterr().out
    assert len((tmp_path / "o.csv").read_text().splitlines()) == 4
    assert after.main([*args, "--start", "soon"]) == 2


def test_watch_reports_a_wave_once(tmp_path, capsys):
    calm = [("0xp1", "0xw1", 10, 1, ""), ("0xw1", "0xapp", 90, 0, "swap"), ("0xp2", "0xw2", 5000, 2, ""), ("0xw2", "0xother", 9000, 0, "mint")]
    wave = [r for i in range(25) for r in (("0xfarm", f"0xn{i}", 20000 + i, 0.1, ""), (f"0xn{i}", "0xapp", 20100 + i, 0, "swap"))]
    f, state = tmp_path / "x.csv", tmp_path / "s.json"
    f.write_text(export(calm))
    assert watch.main([str(state), str(f)]) == 0 and "First run" in capsys.readouterr().out
    f.write_text(export(calm + wave))
    assert watch.main([str(state), str(f)]) == 1
    assert "25 new wallets were first paid by 0xfarm" in capsys.readouterr().out
    assert watch.main([str(state), str(f)]) == 0       # nothing new the next day
    log = json.loads(state.read_text())["log"]
    assert len(log) == 3 and log[1]["waves"] == 1 and "0xfarm" not in json.dumps(log)
    f.write_text(export(calm + wave))
    _, d = watch.step(dict(wallets={"0xw1": "fine"}), [f.read_text()], exchanges=["0xFARM"])
    assert d["waves"] == []


def test_uptime_tells_once_and_again_when_back():
    answers, told = iter([True, False, True, False, False, False, True]), []
    w = uptime.Watch(dict(miner="x"), told.append, lambda _: next(answers))
    for _ in range(7):
        w.check()
    assert told == ["miner stopped answering.", "miner is answering again."]
    assert not uptime.up("nonsense") and not uptime.up("127.0.0.1:1", 1)


def test_red_recipes_have_limits():
    lazy = json.loads((red_team.ROOT / "examples/red/lazy.json").read_text())
    red_team.check(lazy)
    for bad in (lazy | dict(payers=99), lazy | dict(size=True), lazy | dict(extra=1), lazy | dict(sweep="1"), []):
        with pytest.raises(ValueError):
            red_team.check(bad)
    assert red_team.play(lazy, 3)["score"] < 0.05
    assert red_team.play(json.loads((red_team.ROOT / "examples/red/shuffled.json").read_text()), 3)["score"] > 0.5


def test_practice_sets_grade_like_a_round(tmp_path):
    practice.make(tmp_path, 1, 0.4, "t")
    ans = json.loads((tmp_path / "answers_0.json").read_text())
    ws = json.loads((tmp_path / "set_0.json").read_text())["addresses"]
    assert set(ws) == set(ans)
    assert practice.grade({w: float(a["farm"]) for w, a in ans.items()}, ans)["skill"] > 0.98
    assert practice.grade({w: 0.5 for w in ans}, ans)["skill"] == 0
    with pytest.raises(ValueError):
        practice.grade({w: 0.5 for w in ws[1:]}, ans)

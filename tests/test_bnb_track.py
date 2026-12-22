import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("bnb_track", Path(__file__).resolve().parents[1] / "scripts" / "bnb_track.py")
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)


def log(block, src, dst, amount):
    pad = lambda a: "0x" + "0" * 24 + a[2:]  # noqa: E731
    return {"blockNumber": hex(block), "topics": [bt.TRANSFER, pad(src), pad(dst)], "data": hex(int(amount * 1e18))}


def test_tx_decodes_transfer_log():
    t = bt.tx(log(100, "0x" + "a" * 40, "0x" + "b" * 40, 2.5))
    assert t == dict(slot=100, src="0x" + "a" * 40, dst="0x" + "b" * 40, amount=2.5, program="usdt", action="transfer")


def test_label_rule_marks_only_sweeps_to_shared_collector(monkeypatch):
    W = ["0x%040x" % i for i in range(1, 9)]          # cohort
    hub, other = "0x" + "c" * 40, "0x" + "d" * 40
    funder = "0x" + "f" * 40
    window = [log(10, funder, w, 1.0) for w in W]       # one fan-out to 8 wallets
    later = [log(20, w, hub, 1.0) for w in W[:5]] + [log(21, W[5], other, 1.0)]

    def fake_logs(frm, to, topics):
        if topics == [bt.TRANSFER]:
            return window
        return later if frm > 10 else []
    monkeypatch.setattr(bt, "logs", fake_logs)
    monkeypatch.setattr(bt, "eoas", lambda xs: list(xs))
    d = bt.build(10 + bt.WINDOW // 2)
    assert sorted(d["cohort"]) == sorted(W)
    assert [d["labels"][w] for w in W] == [1, 1, 1, 1, 1, 0, 0, 0]  # 5 senders to one hub = collector; 1 to `other` is not

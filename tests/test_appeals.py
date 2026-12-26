"""Signatures in ethsig_vectors.json were made with ethers 6 and throwaway keys."""
import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from sybil_sieve import appeals
from sybil_sieve.ethsig import G, N, _mul, keccak256, signer

V = json.loads((Path(__file__).parent / "ethsig_vectors.json").read_text())


def sign(message: str, key: int) -> str:
    text = message.encode()
    z = int.from_bytes(keccak256(b"\x19Ethereum Signed Message:\n%d" % len(text) + text), "big")
    r, y = _mul(G, 12345)
    s, v = pow(12345, -1, N) * (z + r * key) % N, y % 2
    if s > N // 2:
        s, v = N - s, 1 - v
    return "0x" + r.to_bytes(32, "big").hex() + s.to_bytes(32, "big").hex() + f"{27 + v:02x}"


def address(key: int) -> str:
    x, y = _mul(G, key)
    return "0x" + keccak256(x.to_bytes(32, "big") + y.to_bytes(32, "big"))[-20:].hex()


def test_matches_ethers():
    assert all("0x" + keccak256(t.encode()).hex() == h for t, h in V["hashes"])
    for who, msg, sig in V["sigs"]:
        assert signer(msg, sig) == who
        assert signer(msg + " ", sig) != who
        raw = bytes.fromhex(sig[2:])
        high = raw[:32] + (N - int.from_bytes(raw[32:64], "big")).to_bytes(32, "big") + bytes([55 - raw[64]])
        assert signer(msg, high.hex()) is None
    assert [signer("x", s) for s in ("", "0xzz", "0x" + "00" * 65, "0x" + "ff" * 65)] == [None] * 4


@pytest.fixture
def desk(tmp_path):
    return appeals.Desk({address(1): ("suspect", "SAME_SCRIPT"), address(2): ("fine", "HUMAN_DIVERSE")}, "Test drop", tmp_path / "a.jsonl")


def test_only_the_owner_sees_a_verdict(desk):
    m = desk.message(address(1).upper().replace("X", "x"))
    assert desk.owner(m, sign(m, 1)) == address(1)
    for msg, sig, now in ((m, sign(m, 2), None), (m + " ", sign(m + " ", 1), None), (m, sign(m, 1), 4e9), (m.replace(address(1), address(2)), sign(m.replace(address(1), address(2)), 2), None), (None, None, None), (m, 5, None)):
        with pytest.raises(ValueError):
            desk.owner(msg, sig, now)
    with pytest.raises(ValueError):
        desk.message("0x12\nWallet: x")


def test_one_appeal_per_wallet_and_other_wallets_need_a_signature(desk):
    m, other = desk.message(address(1)), desk.message(address(2))
    body = dict(message=m, signature=sign(m, 1), text=" We are a family. ", also=[dict(message=other, signature=sign(other, 2))])
    with pytest.raises(ValueError):
        desk.appeal(body | dict(also=[dict(message=other, signature=sign(other, 3))]))
    assert desk.appeal(body)["appealed"]
    with pytest.raises(ValueError):
        desk.appeal(body)
    row = json.loads(desk.out.read_text())
    assert row["also_owns"] == [address(2)] and row["text"] == "We are a family."
    assert appeals.Desk(desk.scores, "x", desk.out).asked == {address(1)}    # survives a restart
    m3 = desk.message(address(3))
    with pytest.raises(ValueError):
        desk.appeal(dict(message=m3, signature=sign(m3, 3), text="hi"))


def test_over_http(desk):
    srv = appeals.server(0, desk, "https://claim.example", "k")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    def call(path, body=None, **head):
        req = urllib.request.Request(base + path, None if body is None else json.dumps(body).encode(), {k.replace("_", "-"): v for k, v in head.items()})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read()), r.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read()), e.headers

    m = call(f"/v1/message?wallet={address(1)}")[1]["message"]
    code, body, head = call("/v1/mine", dict(message=m, signature=sign(m, 1)), Origin="https://claim.example")
    assert code == 200 and body["verdict"] == "suspect" and head["Access-Control-Allow-Origin"] == "https://claim.example"
    assert "Access-Control-Allow-Origin" not in call("/v1/mine", dict(message=m, signature=sign(m, 1)), Origin="https://evil.example")[2]
    assert call("/v1/mine", dict(message=m, signature=sign(m, 2)))[0] == 400 and call("/v1/mine", [1])[0] == 400
    assert call("/v1/gate", dict(wallet=address(2)))[0] == 401
    assert call("/v1/gate", dict(wallet=address(2)), Authorization="Bearer k")[1]["verdict"] == "fine"
    assert not call("/v1/gate", dict(wallet=address(9)), Authorization="Bearer k")[1]["listed"]
    srv.shutdown()

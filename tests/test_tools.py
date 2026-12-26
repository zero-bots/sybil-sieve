import json
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from sybil_sieve import api, mcp, scan

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "site" / "data" / "sample.csv"


@pytest.fixture
def serve():
    up = []

    def start(s):
        threading.Thread(target=s.serve_forever, daemon=True).start()
        up.append(s)
        return f"http://127.0.0.1:{s.server_address[1]}"
    yield start
    for s in up:
        s.shutdown()
        s.server_close()


def post(url, body, key="k1"):
    req = urllib.request.Request(url + "/v1/scan", body if isinstance(body, bytes) else json.dumps(body).encode(), {"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r), r.headers
    except urllib.error.HTTPError as e:
        return e.code, json.load(e), e.headers


def test_api_scores_counts_quota_and_sends_totals_only(serve):
    got, done = [], threading.Event()

    class Hook(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(204)
            self.end_headers()
            done.set()

        def log_message(self, *_):
            pass
    hook = serve(HTTPServer(("127.0.0.1", 0), Hook))
    url = serve(api.server(0, api.Quota("a:k1:100"), hook))
    csv = SAMPLE.read_text()
    code, rep, head = post(url, dict(csv=csv))
    assert code == 200 and rep["counts"] == dict(suspect=29, review=5, fine=43) and head["X-Wallets-Left"] == "23"
    assert post(url, dict(csv=csv))[0] == 429
    assert post(url, dict(csv=csv), "wrong")[0] == 401
    assert done.wait(5) and got[0]["wallets"] == 77 and "results" not in got[0]


@pytest.mark.parametrize("body", [b"{", [], {}, dict(csv="a,b\n1,2"), dict(csv="x", threshold=2), dict(csv="x", wallets="0x1"), dict(csv=[1])])
def test_api_explains_a_bad_request(serve, body):
    code, rep, _ = post(serve(api.server(0, api.Quota("a:k1:100"))), body)
    assert code == 400 and rep["error"]


def test_quota_starts_again_the_next_day():
    q = api.Quota("a:k:10")
    assert (q.take("a", 8, 1), q.take("a", 8, 1), q.take("a", 2, 1), q.take("a", 8, 86401)) == (2, -1, 0, 2)


def test_mcp_over_stdio():
    ask = [dict(id=1, method="initialize", params=dict(protocolVersion="2025-06-18")), dict(method="notifications/initialized"), dict(id=2, method="tools/list"),
           dict(id=3, method="tools/call", params=dict(name="scan_wallets", arguments=dict(files=[str(SAMPLE)], top=1))),
           dict(id=4, method="tools/call", params=dict(name="scan_wallets", arguments=dict(files=["/nope"]))), dict(id=5, method="other")]
    out = subprocess.run([sys.executable, "-m", "sybil_sieve.mcp"], input="\n".join(json.dumps(x) for x in ask) + "\n", capture_output=True, text=True, cwd=ROOT, timeout=30)
    r = {x["id"]: x for x in map(json.loads, out.stdout.splitlines())}
    assert set(r) == {1, 2, 3, 4, 5} and len(r[2]["result"]["tools"]) == 2
    top = r[3]["result"]["structuredContent"]
    assert top["counts"]["suspect"] == 29 and len(top["results"]) == 1
    assert r[4]["result"]["isError"] and r[5]["error"]["code"] == -32601
    assert "SAME_SCRIPT" == mcp.call("explain_wallet", dict(files=[SAMPLE], wallet=top["results"][0]["wallet"]))["clue"]


def test_scan_can_fail_a_pipeline(tmp_path):
    args = [str(SAMPLE), "--out", str(tmp_path / "o.csv"), "--fail-over"]
    assert scan.main([*args, "0.3"]) == 1 and scan.main([*args, "0.4"]) == 0

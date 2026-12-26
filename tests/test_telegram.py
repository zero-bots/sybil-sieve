import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations"))
from telegram_bot import Bot  # noqa: E402

SAMPLE = (ROOT / "site" / "data" / "sample.csv").read_bytes()


@pytest.fixture
def telegram():
    """A stand-in for Telegram that records what the bot sends."""
    sent = []

    class Fake(BaseHTTPRequestHandler):
        def out(self, body):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.out(SAMPLE if "good" in self.path else b"\xff\xfe\x00")

        def do_POST(self):
            method, raw = self.path.rsplit("/", 1)[1], self.rfile.read(int(self.headers["Content-Length"]))
            sent.append((method, raw.decode()))
            self.out(json.dumps(dict(ok=True, result=dict(file_path=json.loads(raw)["file_id"]) if method == "getFile" else {})).encode())

        def log_message(self, *_):
            pass
    s = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield Bot("T", {7}, f"http://127.0.0.1:{s.server_address[1]}"), sent
    s.shutdown()
    s.server_close()


def msg(who=7, kind="private", **more):
    return {"chat": {"id": 1, "type": kind}, "from": {"id": who}, **more}


def test_an_admin_gets_totals_and_scores(telegram):
    bot, sent = telegram
    bot.handle(msg(document=dict(file_id="good", file_size=10)))
    method, body = sent[-1]
    assert method == "sendDocument" and "77 wallets: 29 suspect, 5 to review, 43 fine" in body and body.count("0x") == 77


def test_strangers_and_groups_get_nothing(telegram):
    bot, sent = telegram
    bot.handle(msg(who=8, text="hi"))
    bot.handle(msg(kind="group", document=dict(file_id="good")))
    assert not sent


@pytest.mark.parametrize("m, says", [(dict(text="hi"), "Send me a CSV"), (dict(document=dict(file_id="bad")), "not a text CSV"),
                                     (dict(document=dict(file_id="good"), caption="abc"), "whole number"), (dict(document=dict(file_id="good", file_size=10**9)), "20 MB")])
def test_problems_are_explained(telegram, m, says):
    bot, sent = telegram
    bot.handle(msg(**m))
    assert sent[-1][0] == "sendMessage" and says in sent[-1][1]


def test_the_token_never_shows_in_an_error():
    with pytest.raises(ConnectionError) as e:
        Bot("SECRET", {7}, "http://127.0.0.1:1").call("getMe")
    assert "SECRET" not in str(e.value)

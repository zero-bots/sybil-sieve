"""A Telegram bot for team admins: send it a transaction export, get the totals and a CSV with every score.

    BOT_TOKEN=... BOT_ADMINS=12345,67890 python integrations/telegram_bot.py

Only the listed Telegram user ids get an answer, and only in a private chat, so a wallet list never lands in a group by accident.
Files are read in memory and not kept. Telegram itself does see them: for a list that must not leave your computer, use the website.
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sybil_sieve import scan  # noqa: E402

MAX_BYTES = 20_000_000   # the limit Telegram sets for bots
HELP = "Send me a CSV with from, to and timestamp columns. Write a number such as 70 in the caption to call wallets suspect from 70%."


class Bot:
    def __init__(self, token: str, admins: set[int], base: str = "https://api.telegram.org"):
        self.token, self.admins, self.base = token, admins, base

    def open(self, req, timeout=60) -> bytes:
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.URLError as e:   # its text can hold the address, and the address holds the token
            raise ConnectionError(f"Telegram did not answer ({getattr(e, 'code', 'network')})") from None

    def call(self, method: str, **args):
        req = urllib.request.Request(f"{self.base}/bot{self.token}/{method}", json.dumps(args).encode(), {"Content-Type": "application/json"})
        return json.loads(self.open(req))["result"]

    def send_file(self, chat: int, name: str, text: str, caption: str):
        b = uuid.uuid4().hex
        part = lambda head, body: f"--{b}\r\nContent-Disposition: form-data; {head}\r\n\r\n{body}\r\n"
        body = part('name="chat_id"', chat) + part('name="caption"', caption) + part(f'name="document"; filename="{name}"', text) + f"--{b}--\r\n"
        self.open(urllib.request.Request(f"{self.base}/bot{self.token}/sendDocument", body.encode(), {"Content-Type": f"multipart/form-data; boundary={b}"}))

    def handle(self, m: dict) -> None:
        chat = m["chat"]["id"]
        if m["chat"].get("type") != "private" or m.get("from", {}).get("id") not in self.admins:
            return
        say, doc = lambda t: self.call("sendMessage", chat_id=chat, text=t), m.get("document")
        if not doc:
            say(HELP)
            return
        if doc.get("file_size", 0) > MAX_BYTES:
            say("This file is over 20 MB, which is the most a bot can read. Send a shorter period.")
            return
        cap = (m.get("caption") or "50").strip().rstrip("%")
        if not cap.isdigit() or not 1 <= int(cap) <= 99:
            say("The caption has to be a whole number from 1 to 99.")
            return
        try:
            raw = self.open(f"{self.base}/file/bot{self.token}/{self.call('getFile', file_id=doc['file_id'])['file_path']}")
            rep = scan.report([raw.decode("utf-8-sig")], threshold=int(cap) / 100)
        except ValueError as e:   # also a file that is not text
            say("This file is not a text CSV." if isinstance(e, UnicodeDecodeError) else str(e))
            return
        n, out = rep["counts"], io.StringIO()
        w = csv.writer(out)
        w.writerow(["wallet", "score", "verdict", "main_clue"])
        w.writerows([r["wallet"], r["score"], r["verdict"], r["clue"]] for r in rep["results"])
        self.send_file(chat, "scores.csv", out.getvalue(), f"{rep['wallets']} wallets: {n['suspect']} suspect, {n['review']} to review, {n['fine']} fine. "
                       "The score makes mistakes. Look at a wallet before you exclude it.")

    def run(self) -> None:
        at = 0
        while True:
            try:
                for u in self.call("getUpdates", offset=at, timeout=50, allowed_updates=["message"]):
                    at = u["update_id"] + 1
                    if "message" in u:
                        try:
                            self.handle(u["message"])
                        except ConnectionError as e:
                            print(e, flush=True)
            except ConnectionError as e:
                print(e, flush=True)
                time.sleep(5)


if __name__ == "__main__":
    if not os.environ.get("BOT_TOKEN") or not os.environ.get("BOT_ADMINS"):
        sys.exit("Set BOT_TOKEN and BOT_ADMINS first.")
    Bot(os.environ["BOT_TOKEN"], {int(x) for x in os.environ["BOT_ADMINS"].split(",")}).run()

// The browser code has to give the same answers as the Python code. Run: node --test tests/js/parity.test.mjsparity.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { open } from "../../site/lib/puzzle.js";
import { Replay, checkChain } from "../../site/lib/score.js";
import { parse, scan } from "../../site/lib/scan-core.js";

const data = (f) => JSON.parse(readFileSync(new URL(`../../site/data/${f}`, import.meta.url)));

test("graph miner: same probability for every wallet as Python", () => {
  for (const p of [...data("game.json"), data("field.json")])
    open(p).forEach((w, i) => assert.ok(Math.abs(w.p - p.graph[i]) < 1.01e-4, `${w.name} ${w.p} ${p.graph[i]}`));
});

test("replaying the published run gives the published weights", () => {
  const book = data("book.json"), run = data("rounds.json"), core = new Replay(book.miners);
  book.rounds.forEach((rd, r) => {
    const out = core.step(r, rd);
    out.weights.forEach((w, i) => assert.ok(Math.abs(w - run.rounds[r].weights[i]) < 2e-5, `round ${r} ${book.miners[i]}: ${w} vs ${run.rounds[r].weights[i]}`));
    out.skill.forEach((s, i) => assert.ok(Math.abs(s - run.rounds[r].skill[i]) < 1e-4));
  });
});

test("seed chain: the real one passes, a changed one fails", async () => {
  const { anchor, rounds } = data("book.json"), links = rounds.map((r) => r.link);
  assert.equal(await checkChain(anchor, links), true);
  assert.equal(await checkChain(anchor, links.with(7, links[8])), false);
});

test("scanner reads an explorer export with quoted fields and odd headers", () => {
  const csv = 'Transaction Hash,DateTime (UTC),From,To,"Value_IN(ETH)",Value_OUT(ETH),Method\r\n' +
    '"0x1","2024-01-01 10:00:00","0xF","0xA","1,000.5",0,Transfer\r\n0x2,2024-01-01 10:01:00,0xa,0xDEX,0,0.2,"Swap, exact"\n';
  const { txs, problems } = parse(csv);
  assert.equal(problems.length, 0);
  assert.deepEqual(txs[0], { time: Date.UTC(2024, 0, 1, 10) / 1000, src: "0xf", dst: "0xa", amount: 1000.5, method: "transfer" });
  assert.equal(txs[1].method, "swap, exact");
  assert.ok(parse("a,b\n1,2").problems.length);
});

test("scanner finds the planted farm in the sample file", () => {
  const { txs } = parse(readFileSync(new URL("../../site/data/sample.csv", import.meta.url), "utf8"));
  const res = scan(txs);
  const farm = res.filter((r) => r.wallet.startsWith("0xfa")), people = res.filter((r) => r.wallet.startsWith("0x9e"));
  assert.ok(farm.length >= 20 && people.length >= 40);
  assert.ok(farm.filter((r) => r.p >= 0.5).length / farm.length > 0.9);
  assert.ok(people.filter((r) => r.p >= 0.5).length / people.length < 0.1);
});

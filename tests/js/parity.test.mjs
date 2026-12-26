// The browser code has to give the same answers as the Python code. Run: node --test tests/js/parity.test.mjsparity.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { predict } from "../../site/lib/model.js";
import { open } from "../../site/lib/puzzle.js";
import { Replay, checkChain } from "../../site/lib/score.js";
import { join, parse, scan } from "../../site/lib/scan-core.js";
import * as U from "../../site/lib/uses.js";
import { profit, why } from "../../site/lib/arena-core.js";
import { dust, links } from "../../site/lib/mine-core.js";
import { amounts, busyPayers, chain, hex, keccak, merkle, readList, split } from "../../site/lib/airdrop.js";

const data = (f) => JSON.parse(readFileSync(new URL(`../../site/data/${f}`, import.meta.url)));

test("graph miner: same probability for every wallet as Python", () => {
  for (const p of [...data("game.json"), data("field.json")])
    open(p).forEach((w, i) => assert.ok(Math.abs(w.p - p.graph[i]) < 1.01e-4, `${w.name} ${w.p} ${p.graph[i]}`));
});

test("scanner's crowd correction: same probability for every wallet as Python", () => {
  const f = JSON.parse(readFileSync(new URL("../crowd.json", import.meta.url)));
  const got = predict(f.wallets, f.txs, { crowd: true });
  f.p.forEach((p, i) => assert.ok(Math.abs(got.get(f.wallets[i]).p - p) < 1.01e-4, f.wallets[i]));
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
  assert.deepEqual(txs[0], { time: Date.UTC(2024, 0, 1, 10) / 1000, src: "0xf", dst: "0xa", amount: 1000.5, method: "transfer", plain: true });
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

const bytes = (s) => new TextEncoder().encode(s);
test("keccak-256 matches known values, also across a block boundary", () => {
  assert.equal(hex(keccak(bytes(""))), "0xc5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470");
  assert.equal(hex(keccak(bytes("transfer(address,uint256)"))).slice(0, 10), "0xa9059cbb");
  assert.equal(hex(keccak(bytes("a".repeat(136)))), "0xa6c4d403279fe3e0af03729caada8374b5ca54d8065329a3ebcaeb4b60aa386e");
});

test("merkle tree is the one OpenZeppelin's library builds", () => {
  const list = Array.from({ length: 7 }, (_, i) => [`0x${String(i + 1).repeat(40)}`, BigInt(i + 1) * 10n ** 18n]);
  const t = merkle(list);
  assert.equal(t.tree[0], "0x523b47f85a2dc1f47afe58047e3c7faeb2564a957b34eed9c543ce8209696973");
  assert.equal(merkle(list.slice(0, 1)).tree.length, 1);
});

test("lists: finds the wallet column, keeps Solana case, names the chain", () => {
  const sol = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU", evm = `0x${"Ab".repeat(20)}`;
  assert.deepEqual(readList(`name,Wallet Address\nx,${evm}\ny,oops\n`), [evm.toLowerCase()]);
  assert.deepEqual(readList(`${sol}\n${sol}`), [sol, sol]);
  assert.equal(chain([sol]).name, "Solana");
  assert.deepEqual(chain([evm, evm, sol]), { name: "EVM", others: 1 });
  const { txs } = parse(`from,to,timestamp\n${sol},abc,1700000000`);
  assert.equal(txs[0].src, sol);
});

test("an exchange that paid many people stops counting as a shared payer", () => {
  const rows = ["from,to,timestamp,value,method"];
  for (let i = 0; i < 8; i++) rows.push(`0xcex,0xw${i},${1700000000 + i * 9000},1,Transfer`, `0xw${i},0xapp${i},${1700003000 + i * 9000},0,do${i}`);
  const { txs } = parse(rows.join("\n"));
  assert.equal(scan(txs)[0].siblings, 7);
  assert.equal(scan(txs, null, new Set(["0xcex"]))[0].siblings, 0);
  assert.deepEqual(busyPayers(txs, scan(txs).map((r) => r.wallet)), [{ payer: "0xcex", wallets: 8, amounts: 1 }]);
  assert.equal(join([txs, txs]).length, txs.length);
});

test("token split: the pool is never exceeded and excluded wallets get nothing", () => {
  const part = { keep: 1, review: 0.5, suspect: 0 }, s = split(1000, { keep: 2, review: 2, suspect: 4 }, part);
  assert.deepEqual([s.farmBefore, s.farmAfter, Math.round(s.keep), Math.round(s.review)], [500, 0, 333, 167]);
  const got = amounts("1000.5", 6, [{ wallet: "a", verdict: "keep" }, { wallet: "b", verdict: "review" }, { wallet: "c", verdict: "suspect" }], part);
  assert.deepEqual(got, [["a", 667000000n], ["b", 333500000n]]);
});

test("uses: one owner's wallets are found in referrals, votes, seasons, funding and holdings", () => {
  const W = (n) => `0x${String(n).padStart(40, "0")}`, tx = (time, src, dst, amount, method, plain) => ({ time, src, dst, amount, method, plain }), txs = [];
  for (let i = 1; i <= 12; i++) {
    const farm = i <= 8;
    txs.push(tx(i * 5000, farm ? W(99) : W(100 + i), W(i), farm ? 1 : i, "transfer", true), tx(i * 5000 + 900 * i, W(i), farm ? W(50) : W(200 + i), 0, farm ? "claim" : `go${i}`, false));
  }
  const res = scan(txs), o = U.owners(res), bad = new Set(res.filter((r) => r.p >= 0.5).map((r) => r.wallet));
  assert.equal(bad.size, 8); assert.equal(new Set(o.values()).size, 5);
  assert.deepEqual(U.referrals([2, 3, 9].map((n) => ({ wallet: W(n), by: W(1) })), o, bad), [{ referrer: W(1), invited: 3, suspect: 2, self: 2 }]);
  const all = [...Array(12)].map((_, i) => ({ wallet: W(i + 1), choice: i < 8 ? "A" : "B", amount: 1 }));
  assert.deepEqual(U.votes(all, bad), [{ choice: "A", before: 8, after: 0 }, { choice: "B", before: 4, after: 4 }]);
  const f = U.funding(all, o);
  assert.ok(Math.abs(f[0].before - 56 / 68) < 1e-9 && f[0].after < 1e-9 && Math.abs(f[1].after - 1) < 1e-9);
  assert.equal(U.season(all, bad).filter((r) => r.after).length, 4);
  assert.equal(U.holders(all, o).list[0].wallets, 8);
  const r = U.rules(txs, res);
  assert.ok(Math.abs(r[0].farm - 8 / 12) < 1e-9 && Math.abs(r[3].farm - 1 / 5) < 1e-9);
});

test("uses: reads the table, names a missing column, finds money that goes in circles", () => {
  const a = `0x${"1".repeat(40)}`, b = `0x${"2".repeat(40)}`;
  assert.deepEqual(U.readUse(`Voter,Choice,Votes\n${a},yes,"1,000"\nnobody,no,5\n`, ["choice", "amount"]).rows, [{ wallet: a, choice: "yes", amount: 1000 }]);
  assert.match(U.readUse(`wallet\n${a}\n`, ["by"]).problem, /referrer/);
  const l = U.loops([{ src: a, dst: b, amount: 10 }, { src: b, dst: a, amount: 9 }, { src: a, dst: "x", amount: 1 }]);
  assert.equal(l.share, 0.9); assert.equal(l.pairs.length, 1);
});

test("arena: every published round gives every miner a reason, and the sums add up", () => {
  const d = JSON.parse(readFileSync(new URL("../../site/data/rounds.json", import.meta.url)));
  d.rounds.forEach((_, r) => d.miners.forEach((_, i) => assert.ok(why(d, r, i).length > 10)));
  assert.match(why(d, 39, d.miners.indexOf("copy_1")), /same as/); assert.match(why(d, 39, d.miners.indexOf("slowpoke")), /in time/);
  assert.deepEqual(profit(100, 5, 1, 30, 60), { income: 150, month: 120, days: 15, breakEven: 1 });
  assert.equal(profit(100, 0, 1, 30, 60).days, null);
});

test("own wallets: names what links them, and tiny payments from strangers", () => {
  const t = (time, src, dst, amount, method) => ({ time, src, dst, amount, method, plain: method === "transfer" });
  const txs = [t(1, "x", "a", 1, "transfer"), t(2, "x", "b", 1, "transfer"), t(3, "x", "c", 9, "transfer"), t(10, "a", "p", 0, "s"), t(20, "a", "q", 0, "s"), t(12, "b", "p", 0, "s"), t(500, "b", "q", 0, "s"), t(900, "a", "c", 1, "transfer"), t(901, "z", "c", 0.001, "transfer"), t(902, "y", "c", 8, "transfer")];
  assert.deepEqual(links(txs, ["a", "b", "c"]).map((p) => [p.a + p.b, ...p.why]), [["ab", "payer", "steps", "moment"], ["ac", "direct", "payer-only"], ["bc", "payer-only"]]);
  assert.deepEqual(dust(txs, ["c"]), [{ wallet: "c", from: "z", amount: 0.001 }]);
});

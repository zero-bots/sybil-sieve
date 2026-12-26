// Compiles the claim contract and runs it in a local EVM, with a tree made by the website's own code.
// npm i solc@0.8.28 @ethereumjs/vm@8 @ethereumjs/util@9 @ethereumjs/common@4 @ethereumjs/block@5 ethers@6 @openzeppelin/merkle-tree
// node --test tests/contract/claim.test.cjs
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), test = require("node:test"), { createRequire } = require("node:module");
const need = createRequire(path.join(process.env.CONTRACT_MODULES ?? process.cwd(), "x.js"));
const solc = need("solc"), { VM } = need("@ethereumjs/vm"), { Address, Account } = need("@ethereumjs/util"), { Block } = need("@ethereumjs/block"), { Common } = need("@ethereumjs/common"), { AbiCoder, Interface } = need("ethers"), { StandardMerkleTree } = need("@openzeppelin/merkle-tree");
const root = path.join(__dirname, "../.."), TOKEN = `contract Token { mapping(address => uint256) public balanceOf; function give(address a, uint256 n) external { balanceOf[a] += n; } function transfer(address to, uint256 n) external returns (bool) { require(balanceOf[msg.sender] >= n); balanceOf[msg.sender] -= n; balanceOf[to] += n; return true; } }`;

test("pays the right wallets once, only while claiming is open", async () => {
  const out = JSON.parse(solc.compile(JSON.stringify({ language: "Solidity", sources: { "C.sol": { content: fs.readFileSync(path.join(root, "contracts/ReviewedClaim.sol"), "utf8") }, "T.sol": { content: `pragma solidity ^0.8.24; ${TOKEN}` } }, settings: { evmVersion: "paris", optimizer: { enabled: true }, outputSelection: { "*": { "*": ["abi", "evm.bytecode.object"] } } } })));
  assert.deepEqual((out.errors ?? []).filter((e) => e.severity === "error").map((e) => e.formattedMessage), []);
  const { merkle } = await import(path.join(root, "site/lib/airdrop.js"));
  const vm = await VM.create({ common: new Common({ chain: 1, hardfork: "paris" }) }), addr = (n) => `0x${String(n).repeat(40)}`, owner = addr(1), A = addr(2), B = addr(3);
  let now = 1000n;
  await vm.stateManager.putAccount(Address.fromString(owner), new Account(0n, 10n ** 20n));
  const run = async (to, data, from = owner) => {
    const r = await vm.evm.runCall({ caller: Address.fromString(from), origin: Address.fromString(from), to: to && Address.fromString(to), data: Buffer.from(data.replace(/^0x/, ""), "hex"), gasLimit: 9_000_000n, block: Block.fromBlockData({ header: { timestamp: now } }, { common: vm.common }) });
    return { bad: r.execResult.exceptionError, hex: `0x${Buffer.from(r.execResult.returnValue).toString("hex")}`, at: r.createdAddress?.toString() };
  };
  const C = out.contracts["C.sol"].ReviewedClaim, T = out.contracts["T.sol"].Token, ci = new Interface(C.abi), ti = new Interface(T.abi), code = new AbiCoder();
  const token = (await run(null, T.evm.bytecode.object)).at, claim = (await run(null, C.evm.bytecode.object + code.encode(["address", "uint256", "uint256"], [token, 100, 1000]).slice(2))).at;
  const says = async (name, args, from) => { const r = await run(claim, ci.encodeFunctionData(name, args), from); return r.bad ? ci.parseError(r.hex)?.name ?? "revert" : "ok"; };
  const has = async (a) => BigInt((await run(token, ti.encodeFunctionData("balanceOf", [a]))).hex);
  await run(token, ti.encodeFunctionData("give", [claim, 1000]));
  const file = JSON.parse(JSON.stringify(merkle([[A, 600n], [B, 300n]]))), tree = StandardMerkleTree.load(file), proof = Object.fromEntries([...tree.entries()].map(([i, [w]]) => [w, tree.getProof(i)]));
  assert.equal(await says("claim", [A, 600, proof[A]]), "NotOpen");
  assert.equal(await says("setRoot", [tree.root], A), "NotOwner");
  assert.equal(await says("setRoot", [`0x${"00".repeat(32)}`]), "ok"); assert.equal(await says("setRoot", [tree.root]), "ok");   // replaced during the appeal time
  assert.equal(await says("claim", [A, 600, proof[A]]), "NotOpen");
  now += 100n;
  assert.equal(await says("setRoot", [tree.root]), "AlreadyOpen");
  assert.equal(await says("claim", [A, 601, proof[A]]), "BadProof"); assert.equal(await says("claim", [B, 600, proof[A]]), "BadProof");
  assert.equal(await says("claim", [A, 600, proof[A]], B), "ok"); assert.equal(await has(A), 600n); assert.equal(await has(B), 0n);
  assert.equal(await says("claim", [A, 600, proof[A]]), "AlreadyClaimed"); assert.equal(await says("sweep", [400]), "StillOpen");
  now += 1000n;
  assert.equal(await says("claim", [B, 300, proof[B]]), "NotOpen"); assert.equal(await says("sweep", [400], A), "NotOwner");
  assert.equal(await says("sweep", [401]), "TransferFailed"); assert.equal(await says("sweep", [400]), "ok"); assert.equal(await has(owner), 400n);
});

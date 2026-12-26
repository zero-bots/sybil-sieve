// Why a miner was or wasn't paid, and what mining would bring in. No page, no network.
const FIRST = 6;   // labelled batches a miner needs before it can be admitted

/** One sentence about miner i in round r. It reads only what was published. */
export function why({ miners, rounds }, r, i, name = (m) => m) {
  const q = rounds[r], m = miners[i], group = q.copy_groups.find((g) => g.includes(m)), best = q.skill.indexOf(Math.max(...q.skill));
  const paid = q.weights[i] > 0.005;
  if (!q.valid[i]) return "It didn’t answer in time.";
  if (q.weights.every((w) => w === 0)) return `Nobody is paid yet. A miner has to prove itself on about ${FIRST} graded batches first.`;
  if (q.skill[i] < 0.1) return "Its answers are no better than a guess.";
  if (q.reward[i] > 0) return i === best ? "It gave the best answer, and it added something the others didn’t know." : "It isn’t the best, but it knows something the others don’t.";
  if (group) return `Its answers are the same as ${group.filter((x) => x !== m).map(name).join(" and ")}, so it adds nothing.`;
  if (paid) return "It added nothing this round. It is still paid for earlier rounds, a little less each time.";
  return "It is right often, but the paid miners already knew all of it.";
}

/** Income and costs per month. `days` is how long until the registration is paid back, or null for never. */
export function profit(pool, share, price, server, fee) {
  const income = pool * (share / 100) * price * 30, month = income - server;
  return { income, month, days: fee === 0 ? 0 : month > 0 ? fee / (month / 30) : null, breakEven: pool * price > 0 ? (server / (pool * price * 30)) * 100 : null };
}

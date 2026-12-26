# Known limits
What Sybil Sieve can’t do today, and how each gap could hurt.

## The model

- **It wrongly flags real people.** On Hop’s data it flagged about one in five wallets that kept their airdrop. Never exclude a wallet on this score alone.
- **Quiet wallets are hit harder.** At the 50% line it flagged {hop_small} of the kept wallets that had made only one or two transactions.
- **Planted farms are easier than real ones.** The graph miner reaches {planted} skill on our farms and 0.47 on Hop’s wallets. A miner could learn our generator’s habits and not real farms.
- **Long lists mislead it.** When a few exchanges paid most of the people, a longer list links strangers who withdrew a similar amount. Naming the exchanges fixes most of that. See [the test](results.html#are-honest-groups-mistaken-for-farms).
- **Companies and clubs look like farms.** It flags most invented companies that pay equal wages, and most clubs whose members follow one guide.
- **It needs company.** A wallet is judged by what it shares with others in the batch.

## The pay

- **One strong model can take everything.** That is the price of not paying copies. Miners with different clues do share.
- **A close relative can take a big share.** Once a second model adds a little and is admitted, the Shapley split treats heavily overlapping models almost equally. In one test, the open baseline took 48% beside a better model of the same family.
- **A brand-new leader can be robbed.** If an established miner obtains a new leader’s answers from its first round, the copier takes {d_exact} of the pay with exact copies, or {d_noisy} with noise. Private names make pasting fail, but they don’t stop a leaked model.
- **One operator with several really different models is paid for each.** That is intended.

## The validator

- **It knows its own next question.** The seed chain stops it from choosing questions. It can still leak them to a friend.
- **Renaming isn’t encryption.** Amounts and times stay the same, so two miners who work together could match wallets by behaviour.
- **Weight copying** is left to Bittensor’s commit-reveal.

## The project

- There is no testnet NetUID yet, so nothing here has met miners we don’t control.
- The seed anchor has been tested in code and not on a live chain.
- There are no customers. The [API](api.html) runs on your own machine, and we don’t host one.

Found another gap? [Open an issue](https://github.com/zero-bots/sybil-sieve/issues) or write to [contact@zerobots.network](mailto:contact@zerobots.network).

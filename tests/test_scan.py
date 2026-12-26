from pathlib import Path

from sybil_sieve import scan

SAMPLE = Path(__file__).resolve().parents[1] / "site" / "data" / "sample.csv"
SOL = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"


def test_sample_gives_the_same_counts_as_the_website(capsys, tmp_path):
    out = tmp_path / "s.csv"
    assert scan.main([str(SAMPLE), str(SAMPLE), "--out", str(out)]) == 0   # the same file twice counts once
    assert capsys.readouterr().out.strip() == "530 transactions, 77 wallets: 29 suspect, 5 to review, 43 fine"
    assert len(out.read_text().splitlines()) == 78


def test_reader_handles_explorer_headers_and_keeps_solana_case():
    txs, skipped = scan.read(f'From;To;DateTime (UTC);"Value_IN(ETH)";Method\n0xAB;{SOL};2024-01-01 10:00:00;"1,000.5";Transfer\n;x;1;1;\n')
    assert skipped == 1 and txs == [dict(time=1704103200.0, src="0xab", dst=SOL, amount=1000.5, method="transfer")]


def test_missing_column_is_a_clear_error(tmp_path, capsys):
    f = tmp_path / "x.csv"
    f.write_text("a,b\n1,2\n")
    assert scan.main([str(f)]) == 2 and "Column not found: from, to, timestamp" in capsys.readouterr().err


def test_exchange_payments_do_not_link_wallets():
    txs = [t for i in range(8) for t in (dict(time=i * 9000, src="0xcex", dst=f"0x{i}", amount=1.0, method="transfer"),
                                         dict(time=i * 9000 + 3000, src=f"0x{i}", dst=f"0xapp{i}", amount=0.0, method=f"do{i}"))]
    assert scan.scan(txs)[0]["score"] > 0.5 > scan.scan(txs, exchanges={"0xcex"})[0]["score"]

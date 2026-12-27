"""Build the website: web/ (page bodies and documentation in markdown) -> site/. Numbers in the text come from results/.

    pip install markdown
    python scripts/site_data.py && python scripts/build_site.py
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
WEB, SITE, RES = ROOT / "web", ROOT / "site", ROOT / "results"
LAYOUT = (WEB / "layout.html").read_text()
NAV = [("Start", ["index", "glossary"]), ("Take part", ["mining", "validating", "protocol"]), ("Understand", ["mechanism", "results", "limits"]),
       ("Use", ["scan", "campaign", "api", "market"]), ("Project", ["code", "changes"])]
ORDER = ["index", "mechanism", "mining", "protocol", "validating", "scan", "campaign", "api", "results", "limits", "market", "glossary", "code", "changes"]


GROUPS = {"sybil": "Farms", "human": "Single people", "human_group": "Families, one payer and different amounts", "company": "Companies, one payer and equal amounts", "club": "Clubs, strangers following one guide"}


def values() -> dict[str, str]:
    con, agree = json.loads((RES / "contribution.json").read_text()), json.loads((RES / "agreement.json").read_text())
    run, hop = json.loads((RES / "local_run.json").read_text()), json.loads((RES / "hop" / "summary.json").read_text())
    mean, runs = con["mean"], con["runs"]
    farms = [k.split("|")[1] for k in mean if k.startswith("contribution|") and "clones" in k]
    gain = lambda r, n: r[f"contribution|{n}"][1] - r[f"contribution|{n}"][0]
    pct = lambda x: f"{x:.1%}"
    out = lambda *a: subprocess.run([sys.executable, *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    skill = [sum(r["skill"][i] for r in run["log"]) / run["rounds"] for i in range(len(run["miners"]))]
    names = {"graph": "Graph", "baseline": "Baseline", "fund": "Funding only", "script": "Script only", "slot": "Same moment only", "few_txs": "Counting transactions"}
    curve = agree["curve"]
    split = json.loads((RES / "hop" / "curve.json").read_text())
    more, fair = json.loads((RES / "hop" / "more.json").read_text()), json.loads((RES / "fairness.json").read_text())
    row = lambda *c: "| " + " | ".join(str(x) for x in c) + " |"
    tests = re.search(r"(\d+) tests? collected", subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True).stdout)
    pops = {"mixed": "Graph, baseline, same moment", "specialists": "Three specialists"}
    show = lambda x: f"{x:.2f}"
    after = json.loads((RES / "hop" / "after.json").read_text())
    main_rule = after["rules"]["3 to 50"]
    l0 = json.loads((RES / "l0" / "summary.json").read_text())
    crowd = json.loads((RES / "crowd.json").read_text())
    live = json.loads((ROOT / "site" / "data" / "live.json").read_text())
    kinds = live["flagged"]
    return dict(
        tn_rounds=str(live["total_rounds"]), tn_sets={3: "three"}.get(len(live["weights"]), str(len(live["weights"]))), tn_caught=pct(kinds["sybil"][0] / kinds["sybil"][1]),
        tn_wrong=pct(sum(v[0] for k, v in kinds.items() if k != "sybil") / sum(v[1] for k, v in kinds.items() if k != "sybil")), **{f"tn_{k}": pct(kinds[k][0] / kinds[k][1]) for k in ("company", "club", "human")},
        crowd_rows="\n".join(row(who, label, f"{v['auc']:.3f}", pct(v["listed"]), pct(v["others"])) for key, who in (("hop", "Hop"), ("l0", "LayerZero")) for k, label in (("before", "Graph"), ("after", "Graph with the correction")) for v in [crowd[key]["held_out"][k]]),
        crowd_before=pct(crowd["l0"]["held_out"]["before"]["others"]), crowd_wrong=pct(crowd["l0"]["held_out"]["after"]["others"]),
        after_wallets=f"{after['kept_wallets_that_got_hop']:,}", after_auc=f"{main_rule['auc']:.3f}", after_low=f"{main_rule['auc_interval'][0]:.3f}", after_high=f"{main_rule['auc_interval'][1]:.3f}", after_count=f"{main_rule['count_only']:.3f}",
        after_rows="\n".join(row(b["score"].capitalize(), f"{b['wallets']:,}", pct(b["gathered"])) for b in main_rule["bands"]),
        l0_wallets=f"{l0['wallets']:,}", l0_auc=f"{l0['auc']['graph']['mean']:.3f}", l0_low="{0:.3f}".format(l0["auc"]["graph"]["interval"][0]), l0_high="{1:.3f}".format(*l0["auc"]["graph"]["interval"]),
        l0_wrong=pct(l0["auc"]["graph"]["flagged_claimed"]), l0_script_wrong=pct(l0["auc"]["script"]["flagged_claimed"]), l0_script_caught=pct(l0["auc"]["script"]["flagged_listed"]),
        l0_rows="\n".join(row(names[k], f"{v['mean']:.3f}", "{0:.3f} to {1:.3f}".format(*v["interval"]), *((pct(v["flagged_listed"]), pct(v["flagged_claimed"])) if k != "few_txs" else ("", ""))) for k, v in l0["auc"].items()),
        hand=out("-c", re.search(r"## Run one round by hand\n\n```python\n(.*?)```", (WEB / "docs" / "code.md").read_text(), re.S).group(1)),
        hop_wrong=pct(hop["auc"]["graph"]["flagged_kept"]),
        red_rows="\n".join(row(*m) for m in re.findall(r"^(\w+) .*missed by graph (\d+%), by baseline (\d+%)", out("sim/red_team.py", *(f"examples/red/{n}.json" for n in ("lazy", "quiet", "shuffled"))), re.M)),
        gain_mean=f"{max(*(gain(mean, n) for n in farms), *(max(v[1:]) - v[0] for k, v in curve.items() if k.endswith('contribution'))) * 100:.1f} percentage points",
        gain_worst=f"{max(agree['worst'], *(gain(r, n) for r in runs for n in farms)) * 100:.1f}", planted=f"{skill[0]:.2f}",
        fair_rows="\n".join(row(k, f"{n:,}", pct(f / n)) for k, (f, n) in ((lab, fair["flagged"][key]) for key, lab in GROUPS.items())),
        size_rows="\n".join(row(f"{n:,}", pct(a), pct(b)) for n, a, b in fair["size"]),
        clue_rows="\n".join(row(k[0].upper() + k[1:], f"{v['auc']:.3f}", "" if not v["gain"] or not any(v["gain"]) else f"{v['gain'][0]:+.3f} ({v['gain'][1]:+.3f} to {v['gain'][2]:+.3f})") for k, v in more["fitted"].items()),
        early_rows="\n".join(row(d, f"{v['auc']:.3f}", pct(v["caught"]), pct(v["wrong"])) for d, v in more["early"].items()),
        sure_auc="{0:.3f} to {1:.3f}".format(*more["sure"]["auc"][1:]), sure_wrong="{0:.1%} to {1:.1%}".format(*more["sure"]["wrong"][1:]),
        clone_rows="\n".join(row(f"{n} clones" if n else "No clones", pct(curve["specialist|record"][i]), pct(curve["specialist|contribution"][i]))
                             for i, n in enumerate(agree["clones"]) if n in (0, 1, 3, 8, 19)),
        farm_rows="\n".join(row(n.replace("noise sd 0.0", "exact").replace("noise sd", "noise")[0].upper() + n.replace("noise sd 0.0", "exact").replace("noise sd", "noise")[1:],
                                *(pct(x) for x in (*mean[f"record|{n}"][:2], *mean[f"contribution|{n}"][:2])), f"+{max(0, max(gain(r, n) for r in runs)) * 100:.1f} pts") for n in farms),
        hop_rows="\n".join(row(names[k], f"{v['mean']:.3f}", f"{v['low']:.3f}", *((pct(v["flagged_sybil"]), pct(v["flagged_kept"])) if k != "few_txs" else ("", ""))) for k, v in hop["auc"].items()),
        run_rows="\n".join(row(m.replace("_", " ").capitalize(), f"{s:.3f}", pct(run["log"][-1]["weights"][i])) for i, (m, s) in enumerate(zip(run["miners"], skill))),
        agreement_rows="\n".join(row(pops[p], *(show(agree["agreement"][p][r]["mean"]) for r in (9, 19, 29, 39)), show(agree["agreement"][p][39]["low"])) for p in pops),
       
        agree_low=show(min(v[39]["low"] for v in agree["agreement"].values())),
        d_exact=f"{mean['contribution|copied D 0.0'][1]:.0%}", d_noisy=f"{mean['contribution|copied D 0.1'][1]:.0%}",
        hop_wallets=f"{split['wallets']:,}", hop_small=f"{split['groups']['1 to 2 transactions']['wrong']:.0%}",
        curve_rows="\n".join(row(f"{r['at']}%", pct(r["caught"]), pct(r["wrong"])) for r in split["curve"] if r["at"] % 10 == 0),
        group_rows="\n".join(row(g, f"{r['kept']:,}", pct(r["wrong"]), pct(r["caught"])) for g, r in split["groups"].items()),
        month_rows="\n".join(row(m, f"{r['wallets']:,}", f"{r['auc']:.3f}", pct(r["caught"]), pct(r["wrong"])) for m, r in split["months"].items()),
        txs=f"{sum(r['txs'] for r in run['log']):,}", tests=tests.group(1),
        try_model=out("sim/try_model.py", "examples/my_model.py", "--difficulty", "0.9"),
        verify=out("scripts/verify_rounds.py", "--rounds", "results/localnet/rounds", "--log", "results/localnet/rounds.jsonl"),
        example=(ROOT / "examples" / "my_model.py").read_text().strip(),
    )


T = 'font-family="Space Grotesk, sans-serif" font-weight="500" text-anchor="middle"'


def figures() -> dict[str, str]:
    """Moving diagrams. Coral is a farm wallet, white a person, lime means paid or verified."""
    text = lambda x, y, s, c="#F2F4F7", size=17: f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" {T}>{s}</text>'
    move = lambda path, color, begin, dur=4, r=7: f'<circle r="{r}" fill="{color}" opacity="0"><animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite" path="{path}"/><animate attributeName="opacity" dur="{dur}s" begin="{begin}s" repeatCount="indefinite" values="0;1;1;0" keyTimes="0;.1;.9;1"/></circle>'
    wrap = lambda w, h, label, body, cap: f'<figure><svg viewBox="0 0 {w} {h}" role="img" aria-label="{label}">{body}</svg><figcaption>{cap}</figcaption></figure>'
    ring = lambda x, y, r, c="#F2F4F7", w=4: f'<circle cx="{x}" cy="{y}" r="{r}" fill="#0B0D10" stroke="{c}" stroke-width="{w}"/>'
    ys, flow = [70, 170, 270], ""
    for i, y in enumerate(ys):
        a, b = f"M130 170 C220 170 220 {y} 300 {y}", f"M300 {y} C400 {y} 400 170 480 170"
        flow += f'<path d="{a} M300 {y} C400 {y} 400 170 480 170" fill="none" stroke="#252B36" stroke-width="3"/>'
        flow += "".join(move(a, "#FF6B6B" if k == 1 else "#F2F4F7", k * 1.3 + i * .3) for k in range(3)) + move(b, "#C6FF3D" if i < 2 else "#98A2B3", .8 + i * .3) + move(b, "#C6FF3D" if i < 2 else "#98A2B3", 2.8 + i * .3)
    flow += '<path d="M480 170 H640" stroke="#252B36" stroke-width="3"/>' + move("M480 170 H640", "#C6FF3D", 1.5, 3) + move("M480 170 H640", "#C6FF3D", 3, 3)
    flow += ring(110, 170, 44) + "".join(ring(300, y, 28) for y in ys) + ring(490, 170, 44, "#C6FF3D") + ring(650, 170, 34)
    flow += text(110, 176, "Batch") + text(300, 76, "A") + text(300, 176, "B") + text(300, 276, "Clone", size=14) + text(490, 176, "Combine") + text(650, 176, "Pay") + text(300, 326, "Miners", "#98A2B3") + text(490, 246, "What did each add?", "#98A2B3")
    clones = ""
    for x, lab, vals in ((190, "Source only", (150,)), (530, "Source and 3 clones", (150, 0, 0, 0))):
        for i, v in enumerate(vals):
            px = x - (len(vals) - 1) * 32 + i * 64
            clones += f'<rect x="{px - 22}" y="60" width="44" height="160" rx="10" fill="#14181F"/>' + (f'<rect x="{px - 22}" y="{220 - v}" width="44" height="{v}" rx="10" fill="#C6FF3D"><animate attributeName="height" values="0;{v};{v}" keyTimes="0;.25;1" dur="6s" repeatCount="indefinite"/><animate attributeName="y" values="220;{220 - v};{220 - v}" keyTimes="0;.25;1" dur="6s" repeatCount="indefinite"/></rect>' if v else f'<circle cx="{px}" cy="210" r="6" fill="#FF6B6B"/>')
        clones += text(x, 262, lab)
    chain = ""
    for i in range(6):
        x = 70 + i * 116
        chain += (f'<path d="M{x + 34} 80 H{x + 82}" stroke="#98A2B3" stroke-width="3"/>' + move(f"M{x + 82} 80 H{x + 34}", "#C6FF3D", i * .4, 2.6, 6) if i < 5 else "") + ring(x, 80, 32, "#C6FF3D" if i == 0 else "#F2F4F7") + text(x, 86, "Anchor" if i == 0 else f"{i}", size=14 if i == 0 else 19)
    chain += text(70, 146, "Public first", "#C6FF3D", 15) + text(360, 146, "Each round reveals the next link", "#98A2B3", 15) + text(650, 146, "Last", "#98A2B3", 15)
    wire = '<path d="M170 90 H550 M550 190 H170" stroke="#252B36" stroke-width="3"/>' + "".join(move("M170 90 H550", "#FF6B6B" if k == 1 else "#F2F4F7", k * .5, 3.4) + move("M550 190 H170", "#FF6B6B" if k == 1 else "#C6FF3D", 1.7 + k * .5, 3.4) for k in range(4))
    wire += ring(110, 140, 62) + ring(610, 140, 62) + text(110, 146, "Validator") + text(610, 146, "Miner") + text(360, 68, "Signed: renamed wallets and transactions", "#98A2B3", 16) + text(360, 226, "One probability for every wallet", "#98A2B3", 16)
    film = lambda name, cap: f'<figure><video src="../assets/{name}.mp4" poster="../assets/{name}.jpg" width="1280" height="800" muted loop playsinline controls preload="none"></video><figcaption>{cap}</figcaption></figure>'
    return dict(film_scan=film("film-scan", "The scanner with our invented sample list. No sound."), film_play=film("film-play", "One round of the farm game. No sound."), flow=wrap(720, 350, "A batch goes to three miners, answers are combined, and only miners that add something are paid", flow, "Every miner sees the batch. Only the ones that improve the combined answer are paid."),
                clones=wrap(720, 290, "A source alone and the same source with three clones earn the same in total", clones, "One operator’s pay, before and after adding clones."),
                chain=wrap(720, 170, "A chain of hashes where every link points back to the public anchor", chain, "Every link hashes to the one before it, so the first public hash fixes them all."),
                wire=wrap(720, 260, "The validator sends a signed request and the miner returns probabilities", wire, "One round between the validator and one miner."))


SHELL = {"bash": "Terminal", "python": "Python", "json": "JSON", "html": "HTML", "yaml": "YAML"}
KEYWORDS = {"python": r"\b(def|return|from|import|for|in|if|else|or|and|not|assert|lambda|set|dict|as)\b", "bash": r"^(git|cd|python3?|pip|node)\b|(?<=&& )(cd|\.)|(?<=\s)--[\w.-]+", "json": r"\b(true|false|null)\b"}


def colour(code: str, lang: str) -> str:
    """Tiny highlighter: strings, comments, keywords and numbers."""
    if lang not in KEYWORDS:
        return html.escape(code)
    pat = re.compile(rf'(?P<s>"""[\s\S]*?"""|"(?:[^"\\\n]|\\.)*"(?!:))|(?P<c>#[^\n]*)|(?P<k>{KEYWORDS[lang]})|(?P<m>\b\d[\d_.]*\b)', re.M)
    res, at = [], 0
    for m in pat.finditer(code):
        res += [html.escape(code[at:m.start()]), f'<span class="{m.lastgroup if m.lastgroup in "scm" else "k"}">{html.escape(m.group(0))}</span>']
        at = m.end()
    return "".join(res) + html.escape(code[at:])


def fill(text: str, vals: dict[str, str]) -> str:
    return re.sub(r"\{([a-z0-9_]+)\}", lambda m: vals[m.group(1)] if m.group(1) in vals else m.group(0), text)


WORDS = {"Hotkey": r"hotkeys?", "Weight": r"weights", "Subnet, NetUID": r"NetUID", "Emission": r"emission", "Yuma consensus": r"Yuma consensus", "AUC": r"AUC", "Log loss": r"log loss",
         "Shapley value": r"Shapley(?: value| split)?", "Planted wallet": r"planted (?:wallets?|farms?)", "Seed chain": r"seed chain", "Clone": r"clones?"}


def explain(body: str, meaning: dict[str, str]) -> str:
    """Marks the first use of each glossary word in running text, so its meaning shows on hover, focus or tap."""
    left = dict(WORDS)

    def mark(text: str) -> str:
        for term, pat in list(left.items()):
            m = re.search(rf"(?<![\w-]){pat}(?![\w-])", text, re.I)
            if m and "\0" not in text[m.start():m.end()]:
                del left[term]
                text = f"{text[:m.start()]}\0{len(found)}\0{text[m.end():]}"
                found.append(f'<span class="term" tabindex="0">{m.group(0)}<span role="tooltip">{meaning[term]}</span></span>')
        return text

    def block(m: re.Match) -> str:
        parts, depth = re.split(r"(<[^>]+>)", m.group(0)), 0
        for i, p in enumerate(parts):
            if p.startswith("<"):
                depth += 1 if re.match(r"<(a|code|b|strong)\b", p) else -1 if re.match(r"</(a|code|b|strong)>", p) else 0
            elif not depth:
                parts[i] = mark(p)
        return "".join(parts)

    found: list[str] = []
    body = re.sub(r"<(p|li|td)>.*?</\1>", block, body, flags=re.S)
    return re.sub(r"\0(\d+)\0", lambda m: found[int(m.group(1))], body)


def page(path: str, meta: dict[str, str], content: str, depth: int = 0):
    root = "../" * depth
    scripts = f'<script type="module" src="{root}{meta["script"]}"></script>'
    doc = fill(LAYOUT, dict(lang=meta.get("lang", "en"), title=html.escape(meta["title"]), description=html.escape(meta["description"]), path="" if path == "index.html" else path.replace("index.html", ""),
                            theme=meta["theme"], body=meta["body"], root=root if path != "404.html" else "/", head="", scripts=scripts if path != "404.html" else '<script type="module" src="/base.js"></script>'))
    out = SITE / path
    out.parent.mkdir(exist_ok=True)
    out.write_text(doc.replace("{content}", content.strip()))


def main():
    vals, figs, titles, search = values(), figures(), {}, []
    for f in sorted((WEB / "pages").glob("*.html")):
        head, body = f.read_text().split("---\n", 2)[1:]
        page(f.name, dict(line.split(": ", 1) for line in head.strip().splitlines()), fill(body, vals))
    for f in sorted((WEB / "lang").glob("*.md")):   # one page per language, enough to start
        head, body = f.read_text().split("\n", 1)
        _, title, about = head.split("|")
        page(f.name.replace(".md", ".html"), dict(title=title, description=about, theme="#F5F8EC", body="paper", script="base.js", lang=f.stem), '<div class="wrap page"><article class="md intro">' + markdown.markdown(fill(body, vals)) + "</article></div>")
    source = {n: (WEB / "docs" / f"{n}.md").read_text() for n in ORDER}
    meaning = {k: html.escape(v) for k, v in re.findall(r"^\*\*(.+?)\.\*\* (.+)$", source["glossary"], re.M)}
    titles = {n: s.split("\n", 1)[0][2:] for n, s in source.items()}
    for i, n in enumerate(ORDER):
        text = fill(re.sub(r"\{figure:(\w+)\}", lambda m: figs[m.group(1)], source[n]), vals)
        md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "md_in_html"])
        body = md.convert(text)
        body = re.sub(r'<pre><code(?: class="language-(\w+)")?>(.*?)</code></pre>', lambda m: f'<pre tabindex="0" data-name="{SHELL.get(m.group(1), "Output")}"><code>{colour(html.unescape(m.group(2)).rstrip(), m.group(1) or "text")}</code></pre>', body, flags=re.S)
        body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
        warn = ("wrongly", "All or nothing", "no NetUID", "no public NetUID", "failed", "plan.", "hasn’t run")
        body = re.sub(r"<blockquote>(.*?)</blockquote>", lambda m: f'<blockquote class="warn">{m.group(1)}</blockquote>' if any(w in m.group(1) for w in warn) else m.group(0), body, flags=re.S)
        plain = body
        if n != "glossary":
            body = explain(body, meaning)
        heads = [t for t in md.toc_tokens[0]["children"]]
        links = "".join(f"<h2>{g}</h2>" + "".join(f'<a href="{p if p != "index" else "./"}{".html" if p != "index" else ""}"{" aria-current=page" if p == n else ""}>{titles[p]}</a>' for p in ps) for g, ps in NAV)
        nxt = ORDER[i + 1] if i + 1 < len(ORDER) else None
        foot = f'<div class="next"><a href="https://github.com/zero-bots/sybil-sieve/blob/main/web/docs/{n}.md">Improve this page</a>' + (f'<a href="{nxt}.html">Next: {titles[nxt]}</a>' if nxt else "") + "</div>"
        intro_end = body.index("</p>") + 4 if re.match(r"<h1[^>]*>.*?</h1>\s*<p>", body, re.S) else body.index("</h1>") + 5
        opening, body = body[:intro_end], body[intro_end:]
        content = (f'<header class="scene lime" data-scene="{n}"><canvas aria-hidden="true"></canvas><div class="wrap">{opening}</div><button class="pause" type="button" aria-pressed="false">Pause</button></header>'
                   f'<div class="wrap docs"><aside class="side-links"><input class="find" type="search" placeholder="Search the docs" aria-label="Search the docs"><div class="hits" aria-live="polite"></div>'
                   f'<button class="btn line docs-menu" aria-expanded="false">All pages</button>{links}</aside><article class="md">{body}{foot}</article>'
                   f'<aside class="toc" aria-label="On this page"><canvas aria-hidden="true"></canvas>{"".join(f"""<a href="#{h["id"]}">{h["name"]}</a>""" for h in heads)}</aside></div>')
        intro = re.sub(r"[`*\[\]]|\([^)]*\)", "", text.split("\n", 2)[1])
        page(f"docs/{n}.html", dict(title=f"{titles[n]}, Thresh docs", description=intro, theme="#F5F8EC", body="paper", script="docs.js"), content, 1)
        strip = lambda s: html.unescape(re.sub(r"<svg.*?</svg>|<[^>]+>", " ", s, flags=re.S))
        for part in re.split(r"(?=<h2 )", plain):
            m = re.match(r'<h2 id="([^"]+)">(.*?)</h2>', part)
            search.append(dict(page=titles[n], title=strip(m.group(2)) if m else titles[n], url=f"{n}.html" + (f"#{m.group(1)}" if m else ""), text=" ".join(strip(part).split())[:700]))
    (SITE / "docs" / "search.json").write_text(json.dumps(search, ensure_ascii=False, separators=(",", ":")))

    files = sorted(p for p in SITE.rglob("*") if p.is_file() and p.name not in ("sw.js", "CNAME", ".nojekyll") and "charts" not in p.parts and "share" not in p.name)
    version = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()[:10]
    core = ["./", *(str(p.relative_to(SITE)) for p in files if p.suffix in (".html", ".js", ".css", ".woff2", ".svg", ".webmanifest"))]
    (SITE / "sw.js").write_text((WEB / "sw.js").read_text().replace("__VERSION__", version).replace("__FILES__", json.dumps(core)))
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(
        f"<url><loc>https://sieve.zerobots.network/{str(p.relative_to(SITE)).replace('index.html', '')}</loc></url>" for p in files if p.suffix == ".html" and p.name != "404.html") + "</urlset>\n")
    print(f"{sum(p.suffix == '.html' for p in files)} pages, {len(search)} searchable sections, version {version}")


if __name__ == "__main__":
    main()

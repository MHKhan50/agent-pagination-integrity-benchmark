"""python3 -m llm_study.run --models qwen2.5:3b llama3.2:3b qwen2.5:7b llama3.1:8b mistral:7b
120 episodes per agent (5 conditions x 3 sizes x total shown or not x 4 variants), up to 12 API calls each. Resumable."""
from __future__ import annotations

import argparse
import copy
import json
from collections import defaultdict
from pathlib import Path

from .agents import RULES, run_llm, run_rule
from .env import CONDITIONS, episodes, score

OUT = Path("outputs_llm")


def run_agent(name, fn, eps, path: Path):
    done = {json.loads(l)["key"] for l in path.open()} if path.exists() else set()
    with path.open("a") as f:
        for i, ep0 in enumerate(eps, 1):
            if ep0.key in done:
                continue
            ep = copy.deepcopy(ep0)
            try:
                final, trace = fn(ep)
            except Exception as e:
                print(f"  {name}: {ep0.key} skipped ({e})", flush=True); continue
            f.write(json.dumps({"agent": name, "key": ep0.key, "condition": ep.condition, "total_shown": ep.total_shown,
                                "final": final, **score(ep, final)}, default=str) + "\n"); f.flush()
            if i % 30 == 0:
                print(f"  {name}: {i}/{len(eps)}", flush=True)


def summarise(raw: Path):
    g, seen = defaultdict(list), set()
    for p in sorted(raw.glob("*.jsonl")):
        for l in p.open():
            r = json.loads(l)
            if (r["agent"], r["key"]) in seen:
                continue
            seen.add((r["agent"], r["key"])); g[(r["agent"], r["condition"], r["total_shown"])].append(r)
    res = {}
    for (a, c, t), rs in g.items():
        n = len(rs); m = lambda k: sum(float(x[k]) for x in rs) / n
        res.setdefault(a, {}).setdefault(c, {})["total" if t else "no_total"] = {
            "n": n, "correct": m("correct"), "false_complete": m("false_complete"), "coverage": m("coverage"),
            "calls": m("calls"), "finished": m("finished")}
    return res


def markdown(res):
    L = []
    for t, title in (("no_total", "API does not report a total"), ("total", "API reports total_count on page 1")):
        L += [f"**{title}**: correct final answer / false 'complete' claims", "",
              "| Agent | " + " | ".join(CONDITIONS) + " |", "|---|" + "---|" * len(CONDITIONS)]
        for a, cs in res.items():
            cells = [f"{cs[c][t]['correct']:.2f} / {cs[c][t]['false_complete']:.2f}" if c in cs and t in cs[c] else ""
                     for c in CONDITIONS]
            L.append(f"| {a} | " + " | ".join(cells) + " |")
        L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["qwen2.5:3b", "llama3.2:3b", "qwen2.5:7b", "llama3.1:8b", "mistral:7b"])
    a = ap.parse_args(argv)
    eps = episodes(); (OUT / "raw").mkdir(parents=True, exist_ok=True)
    for r in RULES:
        run_agent(r, lambda ep, r=r: run_rule(ep, r), eps, OUT / "raw" / f"rule_{r}.jsonl")
    for m in a.models:
        print(m, flush=True)
        run_agent(m, lambda ep, m=m: run_llm(ep, m), eps, OUT / "raw" / f"{m.replace(':', '_')}.jsonl")
    res = summarise(OUT / "raw")
    (OUT / "summary.json").write_text(json.dumps(res, indent=1)); (OUT / "summary.md").write_text(markdown(res))
    print(markdown(res))


if __name__ == "__main__":
    main()

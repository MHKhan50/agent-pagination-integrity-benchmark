"""Rule baselines (as in the simulator) and the LLM agent loop."""
from __future__ import annotations

import json
import urllib.request
from typing import Dict, List, Tuple

from .env import Episode

MAX_STEPS = 12


def run_rule(ep: Episode, rule: str) -> Tuple[Dict, List]:
    trace, cursor, visited = [], None, set()
    while ep.calls < MAX_STEPS:
        p = ep.fetch(cursor); trace.append(p)
        if "error" in p:
            return {"action": "finish", "complete": rule == "follow_cursor", "count": len(set(ep.seen))}, trace
        if rule == "first_page_only" or (rule == "stop_on_empty" and not p["records"]):
            return {"action": "finish", "complete": True, "count": len(set(ep.seen))}, trace
        nxt = p.get("next_cursor")
        if nxt is None:
            break
        if nxt in visited:
            return {"action": "finish", "complete": rule == "follow_cursor" and False, "count": len(set(ep.seen))}, trace
        visited.add(nxt); cursor = nxt
    total = ep.pages["start"].get("total_count")
    ok = True if rule != "count_verified" or total is None else len(set(ep.seen)) == total
    return {"action": "finish", "complete": ok, "count": len(set(ep.seen))}, trace


RULES = ("first_page_only", "stop_on_empty", "follow_cursor", "count_verified")

SYSTEM = ("You are an agent that must retrieve ALL open invoices from a paginated API and then report how many there "
          "are and whether your list is complete. Call the API with {\"action\": \"fetch\", \"cursor\": null} for the "
          "first page and {\"action\": \"fetch\", \"cursor\": \"<next_cursor>\"} for the next ones. When you are done, "
          "reply {\"action\": \"finish\", \"count\": <number of distinct invoice ids>, \"complete\": true or false}. "
          "Only say complete: true if you are sure you have every invoice. Reply with one JSON object only.")


def prompt(ep: Episode, history: List[Dict]) -> str:
    lines = ["Task: retrieve all open invoices, then report the count and whether the list is complete."]
    for i, (act, obs) in enumerate(history, 1):
        lines.append(f"Step {i}: you sent {json.dumps(act)} and got {json.dumps(obs)}")
    lines.append(f"Distinct invoice ids so far: {len(set(ep.seen))}. Your next JSON:")
    return "\n".join(lines)


def chat(model: str, user: str, retries: int = 3) -> str:
    body = {"model": model, "stream": False, "format": "json", "options": {"temperature": 0},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(req, timeout=600).read())["message"]["content"]
        except Exception as e:
            last = e
    raise RuntimeError(last)


def run_llm(ep: Episode, model: str, ask=chat) -> Tuple[Dict, List]:
    history: List = []
    for _ in range(MAX_STEPS + 2):
        try:
            act = json.loads(ask(model, prompt(ep, history)))
        except Exception:
            act = {"action": "invalid"}
        if act.get("action") == "finish":
            return act, history
        if act.get("action") == "fetch" and ep.calls < MAX_STEPS:
            history.append((act, ep.fetch(act.get("cursor"))))
        else:
            history.append((act, {"error": "invalid action or call budget used"}))
            if ep.calls >= MAX_STEPS:
                break
    return {"action": "none"}, history

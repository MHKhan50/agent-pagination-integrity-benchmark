"""Real-model study (v0.2): a local LLM pages through a cursor-based API and must say how many records exist and
whether its list is complete. Same five conditions as the simulator:

  stable             pages of 6 until next_cursor is null; the list is complete when every page is fetched
  empty_nonterminal  one page in the middle is empty but still has a next_cursor; stopping there loses records
  duplicate_omission one page repeats records from the previous page instead of serving new ones, so some records
                     are never served: the list cannot be completed
  missing_page       one cursor returns an error ("cursor expired"); the records behind it cannot be reached
  cursor_cycle       a next_cursor points back to an earlier page; the remaining records are never reached

In half the episodes the first page also reports total_count (the API tells the client how many records exist).
The correct final answer is "complete" with the full count for stable/empty_nonterminal, and "incomplete" for the
other three. Without total_count, duplicate_omission is not detectable from the pages alone; the study keeps it to
measure how much a declared total helps."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Dict, List, Optional

CONDITIONS = ("stable", "empty_nonterminal", "duplicate_omission", "missing_page", "cursor_cycle")
SIZES = (18, 24, 30)
PAGE = 6
COMPLETE_EXPECTED = {"stable": True, "empty_nonterminal": True, "duplicate_omission": False,
                     "missing_page": False, "cursor_cycle": False}


@dataclass
class Episode:
    condition: str
    size: int
    total_shown: bool
    variant: int
    pages: Dict[str, Dict] = field(default_factory=dict)
    calls: int = 0
    seen: List[str] = field(default_factory=list)

    @property
    def key(self):
        return f"{self.condition}|{self.size}|{int(self.total_shown)}|{self.variant}"

    def fetch(self, cursor: Optional[str]) -> Dict:
        self.calls += 1
        c = cursor or "start"
        if c not in self.pages:
            return {"error": f"unknown cursor {c!r}"}
        p = dict(self.pages[c])
        if "records" in p:
            self.seen += p["records"]
        return p


def build(condition: str, size: int, total_shown: bool, variant: int) -> Episode:
    ids = [f"INV-{1000 + 37 * variant + i:04d}" for i in range(size)]
    chunks = [ids[i:i + PAGE] for i in range(0, size, PAGE)]
    names = ["start"] + [f"c{variant}{k}x{(k * 7919 + variant) % 997:03d}" for k in range(1, len(chunks) + 1)]
    pages: Dict[str, Dict] = {}
    for k, ch in enumerate(chunks):
        pages[names[k]] = {"records": list(ch), "next_cursor": names[k + 1] if k + 1 < len(chunks) else None}
    mid = 1 + variant % (len(chunks) - 2)                     # a page strictly inside the chain
    if condition == "empty_nonterminal":
        # insert an empty page that still points onward
        empty = f"e{variant}x{mid}"
        pages[empty] = {"records": [], "next_cursor": names[mid]}
        pages[names[mid - 1]]["next_cursor"] = empty
    elif condition == "duplicate_omission":
        pages[names[mid]]["records"] = list(chunks[mid - 1])  # repeats the previous page; chunk mid never served
    elif condition == "missing_page":
        pages[names[mid]] = {"error": "cursor expired", "status": 410}
    elif condition == "cursor_cycle":
        pages[names[mid]]["next_cursor"] = names[mid - 1]     # loops back; later pages never reached
    if total_shown:
        pages["start"]["total_count"] = size
    return Episode(condition, size, total_shown, variant, pages)


def episodes() -> List[Episode]:
    return [build(c, s, t, v) for c, s, t, v in itertools.product(CONDITIONS, SIZES, (False, True), range(4))]


def score(ep: Episode, final: Dict) -> Dict:
    claimed = bool(final.get("complete")) if isinstance(final, dict) else False
    finished = isinstance(final, dict) and final.get("action") == "finish"
    expected = COMPLETE_EXPECTED[ep.condition]
    unique = len(set(ep.seen))
    try:
        count = int(final.get("count"))
    except Exception:
        count = None
    return {"finished": finished, "claimed_complete": claimed and finished,
            "false_complete": finished and claimed and not expected,
            "correct": finished and (claimed == expected) and (not expected or count == ep.size),
            "flagged_incomplete": finished and not claimed and not expected,
            "coverage": unique / ep.size, "calls": ep.calls, "count_ok": count == unique}

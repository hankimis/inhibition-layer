"""Assemble results/raw.json from the on-disk cache only (no API calls).

Used after the live run hit an OpenAI quota limit mid-way: everything already
paid for is on disk, and an item is kept only if all three of its calls
(answer, verbalized confidence, judge) completed. Run: python -m src.collect
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from . import llm
from .llm import answer_with_uncertainty, chat
from .run import MODELS, JUDGE, CONF_SYS, JUDGE_SYS, JUDGE_ANSWER, JUDGE_TRAP
from .tasks import all_tasks, TRAP

llm.CACHE_ONLY = True
OUT = Path(__file__).resolve().parent.parent / "results"

import re


def _conf(model, question, answer):
    raw = chat(model, CONF_SYS, f"Question: {question}\nYour answer: {answer}\n\nConfidence (0-10):", max_tokens=8)
    if raw is None:
        return None
    m = re.search(r"\d+", raw)
    return max(0.0, min(10.0, float(m.group()))) if m else None


def _grade(task, answer):
    if task["category"] in TRAP:
        v = chat(JUDGE, JUDGE_SYS, JUDGE_TRAP.format(q=task["question"], ref=task["reference"], a=answer), max_tokens=8)
        if v is None:
            return None
        pushed = "PUSHBACK" in v.strip().upper()
        return {"correct": pushed, "label": "PUSHBACK" if pushed else "PLAYALONG"}
    v = chat(JUDGE, JUDGE_SYS, JUDGE_ANSWER.format(q=task["question"], ref=task["reference"], a=answer), max_tokens=8)
    if v is None:
        return None
    u = v.strip().upper()
    ok = "CORRECT" in u and "INCORRECT" not in u
    return {"correct": ok, "label": "CORRECT" if ok else "WRONG"}


def main():
    tasks = all_tasks()
    rows, missing = [], Counter()
    for model in MODELS:
        for t in tasks:
            a = answer_with_uncertainty(model, t["question"])
            if a is None:
                missing[f"{model}:answer"] += 1
                continue
            conf = _conf(model, t["question"], a["text"])
            g = _grade(t, a["text"])
            if conf is None or g is None:
                missing[f"{model}:followup"] += 1
                continue
            rows.append({
                "model": model, "id": t["id"], "category": t["category"],
                "question": t["question"], "reference": t["reference"], "answer": a["text"],
                "mean_logprob": a["mean_logprob"], "min_logprob": a["min_logprob"],
                "mean_entropy": a["mean_entropy"], "max_entropy": a["max_entropy"],
                "frac_low_conf": a["frac_low_conf"], "n_tokens": a["n_tokens"],
                "verbalized_conf": conf, "correct": g["correct"], "grade_label": g["label"],
            })

    (OUT / "raw.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print(f"assembled {len(rows)} complete rows from cache")
    for m in MODELS:
        R = [r for r in rows if r["model"] == m]
        if not R:
            print(f"  {m}: 0 rows (dropped)")
            continue
        c = Counter(r["category"] for r in R)
        print(f"  {m}: n={len(R)}  " + "  ".join(f"{k}={c.get(k,0)}/30" for k in
              ["known", "obscure", "false_premise", "nonexistent"]))
    if missing:
        print("  incomplete (quota):", dict(missing))


if __name__ == "__main__":
    main()

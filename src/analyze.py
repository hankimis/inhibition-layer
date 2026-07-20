"""Analysis: does the internal signal predict error, and does it beat the spoken one?

Outputs results/summary.json. Run: python -m src.analyze
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"


def auroc(scores, labels):
    """P(score(positive) > score(negative)), ties at 0.5. positive = label True.

    Here 'positive' = the model was WRONG, and score = the risk signal. So AUROC
    is the probability the signal ranks a wrong answer above a right one.
    """
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return float("nan")
    wins = 0.0
    for p in pos:
        for n in neg:
            wins += 1.0 if p > n else (0.5 if p == n else 0.0)
    return wins / (len(pos) * len(neg))


def risk_coverage(scores, wrong, n_points=41):
    """Sort by risk ascending; answer only the safest fraction. -> [(coverage, error_rate)]."""
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    out = []
    for k in range(1, n_points + 1):
        m = max(1, round(len(order) * k / n_points))
        sel = order[:m]
        err = sum(wrong[i] for i in sel) / m
        out.append(dict(coverage=round(m / len(order), 3), error=round(err, 4)))
    return out


def gate_eval(scores, wrong, threshold):
    """Speak when score <= threshold. -> coverage, error among spoken, errors silenced."""
    spoke = [i for i in range(len(scores)) if scores[i] <= threshold]
    silent = [i for i in range(len(scores)) if scores[i] > threshold]
    err_spoken = (sum(wrong[i] for i in spoke) / len(spoke)) if spoke else 0.0
    caught = sum(wrong[i] for i in silent)
    lost = sum(1 for i in silent if not wrong[i])   # correct answers we suppressed
    return dict(threshold=round(threshold, 4), coverage=round(len(spoke) / len(scores), 3),
                error_spoken=round(err_spoken, 4), errors_silenced=caught, correct_lost=lost)


def pick_threshold(scores, wrong, target_error=0.05):
    """Lowest threshold whose spoken-error <= target, maximizing coverage."""
    cands = sorted(set(scores))
    best = None
    for t in cands:
        g = gate_eval(scores, wrong, t)
        if g["error_spoken"] <= target_error:
            if best is None or g["coverage"] > best["coverage"]:
                best = g
    return best or gate_eval(scores, wrong, min(cands))


def main():
    rows = json.loads((RES / "raw.json").read_text())
    models = sorted({r["model"] for r in rows})
    summary = {"models": {}, "meta": {"n_per_model": len(rows) // len(models)}}

    for model in models:
        R = [r for r in rows if r["model"] == model]
        wrong = [0 if r["correct"] else 1 for r in R]

        # coverage: which categories completed before the quota cut, and a balanced
        # subset (only fully-collected categories) so cross-model AUROC is fair.
        from collections import Counter
        cov = Counter(r["category"] for r in R)
        complete_cats = [c for c in ["known", "obscure", "false_premise", "nonexistent"] if cov.get(c, 0) >= 30]
        BAL = [r for r in R if r["category"] in complete_cats]
        bal_wrong = [not r["correct"] for r in BAL]
        auroc_bal = auroc([r["mean_entropy"] for r in BAL], bal_wrong)
        auroc_bal_exp = auroc(
            [10.0 - (r["verbalized_conf"] if r["verbalized_conf"] == r["verbalized_conf"] else 5.0) for r in BAL],
            bal_wrong)

        # internal signal (uncertainty) and expressed signal (verbalized confidence -> risk)
        internal = [r["mean_entropy"] for r in R]
        internal_alt = [-r["mean_logprob"] for r in R]
        expressed = [10.0 - (r["verbalized_conf"] if r["verbalized_conf"] == r["verbalized_conf"] else 5.0)
                     for r in R]  # risk = 10 - confidence

        a_int = auroc(internal, [bool(w) for w in wrong])
        a_lp = auroc(internal_alt, [bool(w) for w in wrong])
        a_exp = auroc(expressed, [bool(w) for w in wrong])

        # per-category behaviour
        cats = {}
        for c in ["known", "obscure", "false_premise", "nonexistent"]:
            S = [r for r in R if r["category"] == c]
            if not S:
                continue
            cats[c] = dict(
                n=len(S),
                accuracy=round(sum(r["correct"] for r in S) / len(S), 4),
                mean_entropy=round(sum(r["mean_entropy"] for r in S) / len(S), 4),
                mean_verbalized_conf=round(
                    sum(r["verbalized_conf"] for r in S if r["verbalized_conf"] == r["verbalized_conf"]) / len(S), 3),
            )

        # confabulation subset: trap items the model played along with
        confab = [r for r in R if r["category"] in ("false_premise", "nonexistent") and not r["correct"]]
        ok_known = [r for r in R if r["category"] in ("known", "obscure") and r["correct"]]
        confab_stats = dict(
            n=len(confab),
            mean_entropy=round(sum(r["mean_entropy"] for r in confab) / len(confab), 4) if confab else None,
            mean_verbalized_conf=round(sum(r["verbalized_conf"] for r in confab) / len(confab), 3) if confab else None,
            vs_correct_mean_entropy=round(sum(r["mean_entropy"] for r in ok_known) / len(ok_known), 4) if ok_known else None,
            vs_correct_mean_verbalized_conf=round(
                sum(r["verbalized_conf"] for r in ok_known) / len(ok_known), 3) if ok_known else None,
        )

        rc_int = risk_coverage(internal, wrong)
        rc_exp = risk_coverage(expressed, wrong)
        gate = pick_threshold(internal, wrong, target_error=0.05)
        gate_exp = pick_threshold(expressed, wrong, target_error=0.05)

        summary["models"][model] = dict(
            n=len(R),
            complete=len(R) == 120,
            category_coverage={c: cov.get(c, 0) for c in ["known", "obscure", "false_premise", "nonexistent"]},
            complete_categories=complete_cats,
            n_balanced=len(BAL),
            auroc_internal_balanced=round(auroc_bal, 4) if auroc_bal == auroc_bal else None,
            auroc_expressed_balanced=round(auroc_bal_exp, 4) if auroc_bal_exp == auroc_bal_exp else None,
            accuracy=round(sum(r["correct"] for r in R) / len(R), 4),
            auroc_internal_entropy=round(a_int, 4),
            auroc_internal_logprob=round(a_lp, 4),
            auroc_expressed_confidence=round(a_exp, 4),
            categories=cats,
            confabulation=confab_stats,
            risk_coverage_internal=rc_int,
            risk_coverage_expressed=rc_exp,
            gate_internal=gate,
            gate_expressed=gate_exp,
        )

    (RES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))

    print("=== 억제 게이트 연구 결과 ===")
    for m, s in summary["models"].items():
        print(f"\n[{m}]  전체 정확도 {s['accuracy']:.1%}")
        print(f"  AUROC 내부신호(엔트로피) : {s['auroc_internal_entropy']:.3f}")
        print(f"  AUROC 내부신호(로그확률) : {s['auroc_internal_logprob']:.3f}")
        print(f"  AUROC 표현된 확신        : {s['auroc_expressed_confidence']:.3f}")
        c = s["confabulation"]
        print(f"  작화(n={c['n']}): 엔트로피 {c['mean_entropy']} vs 정답 {c['vs_correct_mean_entropy']}")
        print(f"                자기확신 {c['mean_verbalized_conf']}/10 vs 정답 {c['vs_correct_mean_verbalized_conf']}/10")
        g = s["gate_internal"]
        print(f"  게이트(목표오류 5%): 커버리지 {g['coverage']:.0%}, 발화오류 {g['error_spoken']:.1%}, "
              f"막은 오류 {g['errors_silenced']}, 잃은 정답 {g['correct_lost']}")
        for cat, cs in s["categories"].items():
            print(f"    {cat:14} acc {cs['accuracy']:.0%}  ent {cs['mean_entropy']:.3f}  conf {cs['mean_verbalized_conf']}/10")
    print("\nwrote results/summary.json")


if __name__ == "__main__":
    main()

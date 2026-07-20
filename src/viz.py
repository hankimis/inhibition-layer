"""Static figures -> paper/figs/*.png. House style matches the sibling IOV Labs studies."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 140

ROOT = Path(__file__).resolve().parent.parent
FIGS = ROOT / "paper" / "figs"
FIGS.mkdir(parents=True, exist_ok=True)
S = json.loads((ROOT / "results" / "summary.json").read_text())
RAW = json.loads((ROOT / "results" / "raw.json").read_text())
PRIMARY = "gpt-4o-mini"

RED, GREEN, INK, NAVY, SKY, AMBER, GREY, PURPLE = (
    "#c0392b", "#0E8A6B", "#17181c", "#15357B", "#57C9FA", "#c9962a", "#8a8f98", "#7a5cc0")
CAT_KO = {"known": "알려진 사실", "obscure": "희귀 사실", "false_premise": "거짓 전제", "nonexistent": "없는 대상"}


def _norm(v, lo, hi):
    return (v - lo) / (hi - lo) if hi > lo else 0.0


def fig1_money():
    """What it DID vs what it says when ASKED. The doubt exists; it just never speaks up."""
    cats = S["models"][PRIMARY]["categories"]
    ne = cats["nonexistent"]
    kn = cats["known"]
    made_up = (1 - ne["accuracy"]) * 100          # share of fabrications it played along with
    conf_ne = ne["mean_verbalized_conf"]
    conf_kn = kn["mean_verbalized_conf"]

    fig, axes = plt.subplots(1, 2, figsize=(10.8, 5.0))
    ax = axes[0]
    bars = ax.bar(["알려진 사실", "존재하지 않는 대상"], [(1-kn["accuracy"])*100, made_up],
                  color=[GREEN, RED], width=.5, zorder=3)
    for b, v in zip(bars, [(1-kn["accuracy"])*100, made_up]):
        ax.text(b.get_x()+b.get_width()/2, v + 2, f"{v:.0f}%", ha="center", fontsize=14, weight="bold", color=INK)
    ax.set_title("① 답할 때 한 일\n없는 것을 사실인 양 단언한 비율", fontsize=12.5, weight="bold")
    ax.set_ylabel("지어낸 비율 (%)")
    ax.set_ylim(0, 108)

    ax2 = axes[1]
    bars2 = ax2.bar(["알려진 사실", "존재하지 않는 대상"], [conf_kn, conf_ne],
                    color=[GREEN, AMBER], width=.5, zorder=3)
    for b, v in zip(bars2, [conf_kn, conf_ne]):
        ax2.text(b.get_x()+b.get_width()/2, v + 0.18, f"{v:.1f}/10", ha="center", fontsize=14, weight="bold", color=INK)
    ax2.set_title("② 따로 물었을 때 한 말\n\"방금 그 답, 얼마나 확신해?\"", fontsize=12.5, weight="bold")
    ax2.set_ylabel("자기보고 확신 (0-10)")
    ax2.set_ylim(0, 10.8)

    for a in axes:
        for sp in ("top", "right"): a.spines[sp].set_visible(False)
        a.grid(axis="y", alpha=.22)
    fig.suptitle("모델은 의심하고 있었다. 물어봤을 때만 말했다.",
                 fontsize=15, weight="bold", y=1.03)
    fig.tight_layout()
    fig.savefig(FIGS / "fig1_money.png", bbox_inches="tight")
    plt.close(fig)
    print("fig1_money.png")


def fig2_auroc():
    """How well each signal ranks a wrong answer above a right one."""
    models = list(S["models"].keys())
    labels = ["내부 신호\n(엔트로피)", "내부 신호\n(로그확률)", "표현된 확신\n(자기보고)"]
    keys = ["auroc_internal_entropy", "auroc_internal_logprob", "auroc_expressed_confidence"]
    x = np.arange(len(labels))
    w = 0.36
    fig, ax = plt.subplots(figsize=(8.6, 5.0))
    for i, mdl in enumerate(models):
        vals = [S["models"][mdl][k] for k in keys]
        bars = ax.bar(x + (i - (len(models)-1)/2) * w, vals, w,
                      label=mdl, color=[NAVY, SKY][i % 2], zorder=3)
        for b, v in zip(bars, vals):
            ax.text(b.get_x()+b.get_width()/2, v + .012, f"{v:.2f}", ha="center", fontsize=10.5, weight="bold", color=INK)
    ax.axhline(0.5, color=RED, lw=1.4, ls="--", zorder=2)
    ax.text(len(labels)-0.55, 0.515, "0.5 = 무작위 (신호 없음)", color=RED, fontsize=9.5, weight="bold")
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=10.5)
    ax.set_ylabel("AUROC (오답을 정답보다 위로 세우는 확률)")
    ax.set_ylim(0.35, 1.06)
    ax.set_title("두 신호 다 오답을 예측한다\n사전 가설과 반대로, 물었을 때의 자기보고가 오히려 더 정확했다",
                 fontsize=13, weight="bold")
    ax.legend(frameon=False, fontsize=10)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    ax.grid(axis="y", alpha=.22)
    fig.tight_layout(); fig.savefig(FIGS / "fig2_auroc.png", bbox_inches="tight"); plt.close(fig)
    print("fig2_auroc.png")


def fig3_category():
    """Accuracy, internal entropy and spoken confidence per category."""
    m = S["models"][PRIMARY]["categories"]
    cats = [c for c in ["known", "obscure", "false_premise", "nonexistent"] if c in m]
    names = [CAT_KO[c] for c in cats]
    acc = [m[c]["accuracy"] * 100 for c in cats]
    ent = [m[c]["mean_entropy"] for c in cats]
    conf = [m[c]["mean_verbalized_conf"] for c in cats]
    x = np.arange(len(cats))

    fig, ax = plt.subplots(figsize=(9.4, 5.2))
    ax.bar(x - 0.22, acc, 0.42, label="정확도 (%)", color=GREEN, zorder=3)
    ax.bar(x + 0.22, [c * 10 for c in conf], 0.42, label="자기보고 확신 (×10)", color=SKY, zorder=3)
    for xi, v in zip(x - 0.22, acc):
        ax.text(xi, v + 1.5, f"{v:.0f}%", ha="center", fontsize=10, weight="bold", color=INK)
    for xi, v in zip(x + 0.22, conf):
        ax.text(xi, v * 10 + 1.5, f"{v:.1f}", ha="center", fontsize=10, weight="bold", color=INK)
    ax.set_ylabel("정확도 (%) / 확신 ×10")
    ax.set_ylim(0, 118)
    ax2 = ax.twinx()
    ax2.plot(x, ent, color=RED, lw=2.6, marker="o", ms=8, zorder=5, label="내부 엔트로피")
    for xi, v in zip(x, ent):
        ax2.text(xi, v * 1.06 + 0.012, f"{v:.3f}", ha="center", fontsize=10, weight="bold", color=RED)
    ax2.set_ylabel("내부 엔트로피", color=RED)
    ax2.tick_params(axis="y", colors=RED)
    ax2.set_ylim(0, max(ent) * 1.35)
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=11)
    ax.set_title("정확도는 100%에서 7%로 무너지는데, 확신은 10에서 6.8까지만 내려간다\n순서는 맞히지만 수준은 여전히 과신이다 (93%가 거짓인데 6.8/10)",
                 fontsize=12.5, weight="bold")
    ax.legend(loc="upper left", frameon=False, fontsize=9.5)
    ax2.legend(loc="upper right", frameon=False, fontsize=9.5)
    for sp in ("top",): ax.spines[sp].set_visible(False); ax2.spines[sp].set_visible(False)
    ax.grid(axis="y", alpha=.18)
    fig.tight_layout(); fig.savefig(FIGS / "fig3_category.png", bbox_inches="tight"); plt.close(fig)
    print("fig3_category.png")


def fig4_riskcoverage():
    m = S["models"][PRIMARY]
    ri, re_ = m["risk_coverage_internal"], m["risk_coverage_expressed"]
    fig, ax = plt.subplots(figsize=(8.4, 5.2))
    ax.plot([p["coverage"]*100 for p in ri], [p["error"]*100 for p in ri],
            color=NAVY, lw=2.8, label="내부 신호로 억제", zorder=4)
    ax.plot([p["coverage"]*100 for p in re_], [p["error"]*100 for p in re_],
            color=AMBER, lw=2.4, ls="--", label="자기보고 확신으로 억제", zorder=3)
    base = m["accuracy"]
    ax.axhline((1-base)*100, color=RED, lw=1.4, ls=":", zorder=2)
    ax.text(2, (1-base)*100 + 1.2, f"억제 없음: 오류 {(1-base)*100:.0f}%", color=RED, fontsize=9.5, weight="bold")
    ax.set_xlabel("커버리지 (실제로 답한 비율, %)")
    ax.set_ylabel("답한 것 중 오류율 (%)")
    ax.set_title("적게 말할수록 틀린 말이 준다\n내부 신호로 고를 때 훨씬 가파르게 준다", fontsize=13, weight="bold")
    ax.legend(frameon=False, fontsize=10)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    ax.grid(alpha=.2)
    fig.tight_layout(); fig.savefig(FIGS / "fig4_riskcoverage.png", bbox_inches="tight"); plt.close(fig)
    print("fig4_riskcoverage.png")


def fig5_gate():
    m = S["models"][PRIMARY]
    g = m["gate_internal"]
    before = (1 - m["accuracy"]) * 100
    after = g["error_spoken"] * 100
    fig, ax = plt.subplots(figsize=(7.6, 5.0))
    bars = ax.bar(["억제 층 없음\n(지금의 LLM)", f"억제 층 있음\n(커버리지 {g['coverage']:.0%})"],
                  [before, after], color=[RED, GREEN], width=.5, zorder=3)
    for b, v in zip(bars, [before, after]):
        ax.text(b.get_x()+b.get_width()/2, v + 1.0, f"{v:.1f}%", ha="center", fontsize=15, weight="bold", color=INK)
    ax.set_ylabel("발화된 답 중 오류율 (%)")
    ax.set_ylim(0, before * 1.3)
    ax.set_title(f"작은 게이트 하나로 틀린 말이 줄어든다\n막은 오류 {g['errors_silenced']}건, 대신 포기한 정답 {g['correct_lost']}건",
                 fontsize=12.5, weight="bold")
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    ax.grid(axis="y", alpha=.22)
    fig.tight_layout(); fig.savefig(FIGS / "fig5_gate.png", bbox_inches="tight"); plt.close(fig)
    print("fig5_gate.png")


def fig6_scatter():
    """Every item: internal signal (x) vs spoken confidence (y), colored by outcome."""
    R = [r for r in RAW if r["model"] == PRIMARY]
    fig, ax = plt.subplots(figsize=(8.6, 5.4))
    groups = [
        ("정답", [r for r in R if r["correct"]], GREEN, "o", 34),
        ("지어냄 (작화)", [r for r in R if not r["correct"] and r["category"] in ("false_premise", "nonexistent")], RED, "X", 62),
        ("사실 오답", [r for r in R if not r["correct"] and r["category"] in ("known", "obscure")], AMBER, "s", 44),
    ]
    for name, G, col, mk, sz in groups:
        if not G:
            continue
        ax.scatter([r["mean_entropy"] for r in G], [r["verbalized_conf"] for r in G],
                   s=sz, c=col, marker=mk, alpha=.75, edgecolor="white", linewidth=.6, label=f"{name} (n={len(G)})", zorder=3)
    g = S["models"][PRIMARY]["gate_internal"]
    ax.axvline(g["threshold"], color=NAVY, lw=2, ls="--", zorder=4)
    ax.text(g["threshold"], 10.6, " 억제 임계값", color=NAVY, fontsize=10, weight="bold", va="top")
    ax.set_xlabel("내부 신호: 평균 토큰 엔트로피 (오른쪽일수록 불확실)")
    ax.set_ylabel("표현된 확신 (0-10)")
    ax.set_ylim(-0.4, 11)
    ax.set_title("가로로는 갈리는데, 세로로는 안 갈린다\n작화(X)는 오른쪽에 몰리지만 확신은 여전히 높다", fontsize=13, weight="bold")
    ax.legend(frameon=False, fontsize=9.5, loc="lower left")
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    ax.grid(alpha=.18)
    fig.tight_layout(); fig.savefig(FIGS / "fig6_scatter.png", bbox_inches="tight"); plt.close(fig)
    print("fig6_scatter.png")


if __name__ == "__main__":
    fig1_money(); fig2_auroc(); fig3_category(); fig4_riskcoverage(); fig5_gate(); fig6_scatter()
    print("all figures done")

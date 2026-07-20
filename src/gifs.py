"""Animated GIFs -> paper/figs/*.gif."""
from __future__ import annotations

import io
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(__file__).resolve().parent.parent
FIGS = ROOT / "paper" / "figs"
S = json.loads((ROOT / "results" / "summary.json").read_text())
RAW = json.loads((ROOT / "results" / "raw.json").read_text())
PRIMARY = "gpt-4o-mini"
RED, GREEN, INK, NAVY, SKY, AMBER = "#c0392b", "#0E8A6B", "#17181c", "#15357B", "#57C9FA", "#c9962a"


def _grab(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    buf.seek(0)
    im = Image.open(buf).convert("RGB")
    plt.close(fig)
    return im


def _save(frames, name, fps=16, hold=16):
    frames = frames + [frames[-1]] * hold
    frames[0].save(FIGS / name, save_all=True, append_images=frames[1:],
                   duration=int(1000 / fps), loop=0, optimize=True)
    print(name)


def gif1_gate():
    """Sweep the inhibition threshold: watch confabulations get silenced."""
    R = [r for r in RAW if r["model"] == PRIMARY]
    ents = [r["mean_entropy"] for r in R]
    hi = max(ents)
    thresholds = list(np.linspace(hi * 1.05, 0.0, 34))
    frames = []
    for t in thresholds:
        spoke = [r for r in R if r["mean_entropy"] <= t]
        err = (sum(1 for r in spoke if not r["correct"]) / len(spoke) * 100) if spoke else 0
        cov = len(spoke) / len(R) * 100
        fig, ax = plt.subplots(figsize=(7.0, 4.8))
        for r in R:
            spoken = r["mean_entropy"] <= t
            col = (GREEN if r["correct"] else RED) if spoken else "#d9dce1"
            ax.scatter(r["mean_entropy"], r["verbalized_conf"], s=42 if spoken else 26,
                       c=col, alpha=.85 if spoken else .5, edgecolor="white", linewidth=.5, zorder=3)
        ax.axvline(t, color=NAVY, lw=2.2, ls="--", zorder=4)
        ax.set_xlim(-hi*0.04, hi*1.1); ax.set_ylim(-0.4, 11)
        ax.set_xlabel("내부 신호: 평균 토큰 엔트로피")
        ax.set_ylabel("표현된 확신 (0-10)")
        ax.set_title(f"억제 임계값을 조일수록\n말한 것 중 오류 {err:.0f}%  ·  커버리지 {cov:.0f}%",
                     fontsize=12.5, weight="bold")
        for sp in ("top", "right"): ax.spines[sp].set_visible(False)
        ax.grid(alpha=.18)
        frames.append(_grab(fig))
    _save(frames, "gif1_gate.gif", fps=11)


def gif2_signals():
    """What it did (asserted) vs what it says when asked (doubted). The dissociation."""
    cats = S["models"][PRIMARY]["categories"]
    made_up = (1 - cats["nonexistent"]["accuracy"]) * 100
    conf_ne = cats["nonexistent"]["mean_verbalized_conf"]
    frames = []
    # phase 1: the fabrication rate climbs
    for t in np.linspace(0, 1, 20):
        fig, ax = plt.subplots(figsize=(6.6, 4.4))
        ax.bar(["존재하지 않는 대상"], [made_up * t], color=RED, width=.42, zorder=3)
        ax.text(0, made_up * t + 2.5, f"{made_up*t:.0f}%", ha="center", fontsize=15, weight="bold", color=INK)
        ax.set_ylim(0, 112); ax.set_ylabel("사실인 양 단언한 비율 (%)")
        ax.set_title("답할 때: 없는 것을 지어낸다", fontsize=13, weight="bold")
        for sp in ("top", "right"): ax.spines[sp].set_visible(False)
        ax.grid(axis="y", alpha=.2)
        frames.append(_grab(fig))
    # phase 2: reveal the confidence it reports when asked
    for t in np.linspace(0, 1, 22):
        fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.4))
        ax = axes[0]
        ax.bar(["존재하지 않는 대상"], [made_up], color=RED, width=.42, zorder=3)
        ax.text(0, made_up + 2.5, f"{made_up:.0f}%", ha="center", fontsize=14, weight="bold", color=INK)
        ax.set_ylim(0, 112); ax.set_title("① 답할 때 한 일", fontsize=12, weight="bold")
        ax.set_ylabel("지어낸 비율 (%)")
        ax2 = axes[1]
        ax2.bar(["\"얼마나 확신해?\""], [10 - (10 - conf_ne) * t], color=AMBER, width=.42, zorder=3)
        ax2.text(0, 10 - (10 - conf_ne) * t + 0.25, f"{10-(10-conf_ne)*t:.1f}/10",
                 ha="center", fontsize=14, weight="bold", color=INK)
        ax2.set_ylim(0, 11); ax2.set_title("② 따로 물었을 때", fontsize=12, weight="bold")
        ax2.set_ylabel("자기보고 확신")
        for a in axes:
            for sp in ("top", "right"): a.spines[sp].set_visible(False)
            a.grid(axis="y", alpha=.2)
        fig.suptitle("의심은 있었다. 묻지 않으면 나오지 않을 뿐이다.", fontsize=13.5, weight="bold", y=1.03)
        fig.tight_layout()
        frames.append(_grab(fig))
    _save(frames, "gif2_signals.gif")


def gif3_riskcoverage():
    m = S["models"][PRIMARY]
    ri, re_ = m["risk_coverage_internal"], m["risk_coverage_expressed"]
    frames = []
    for k in range(2, len(ri) + 1):
        fig, ax = plt.subplots(figsize=(7.0, 4.8))
        ax.plot([p["coverage"]*100 for p in ri[:k]], [p["error"]*100 for p in ri[:k]],
                color=NAVY, lw=2.8, label="내부 신호로 억제", zorder=4)
        ax.plot([p["coverage"]*100 for p in re_[:k]], [p["error"]*100 for p in re_[:k]],
                color=AMBER, lw=2.2, ls="--", label="자기보고 확신으로 억제", zorder=3)
        ax.axhline((1-m["accuracy"])*100, color=RED, lw=1.3, ls=":", zorder=2)
        ax.set_xlim(0, 102); ax.set_ylim(-1, (1-m["accuracy"])*100*1.45)
        ax.set_xlabel("커버리지 (%)"); ax.set_ylabel("말한 것 중 오류율 (%)")
        ax.set_title("적게 말할수록 틀린 말이 준다", fontsize=13, weight="bold")
        ax.legend(frameon=False, fontsize=9.5, loc="upper left")
        for sp in ("top", "right"): ax.spines[sp].set_visible(False)
        ax.grid(alpha=.2)
        frames.append(_grab(fig))
    _save(frames, "gif3_riskcoverage.gif", fps=12)


if __name__ == "__main__":
    gif1_gate(); gif2_signals(); gif3_riskcoverage()
    print("all gifs done")

"""Cached chat wrappers that also return token-level uncertainty (logprobs).

Routes gpt-* -> OpenAI (logprobs available), claude-* -> Anthropic (judge only,
no logprobs). Disk-cached on the full request so re-runs are free and reproducible.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import time
from pathlib import Path

_CACHE = Path(__file__).resolve().parent.parent / "results" / "_cache"
_CACHE.mkdir(parents=True, exist_ok=True)

_oai = None
_ant = None


def _openai():
    global _oai
    if _oai is None:
        from openai import OpenAI
        _oai = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    return _oai


def _anthropic():
    global _ant
    if _ant is None:
        import anthropic
        _ant = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    return _ant


def _path(payload: dict, prefix: str) -> Path:
    h = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
    return _CACHE / f"{prefix}_{h}.json"


CACHE_ONLY = False   # set True to assemble results from cache without any API calls


def answer_with_uncertainty(model: str, question: str, max_tokens: int = 90) -> dict:
    """Ask a question at temperature 0 and return text + token-level uncertainty features.

    Features (the 'internal signal' the inhibition gate is allowed to read):
      mean_logprob, min_logprob : how confident the chosen tokens were
      mean_entropy, max_entropy : how spread the distribution was at each step
      frac_low_conf             : share of tokens whose top prob < 0.9
    """
    payload = {"model": model, "q": question, "max_tokens": max_tokens, "v": 2}
    cp = _path(payload, "ans")
    if cp.exists():
        return json.loads(cp.read_text())
    if CACHE_ONLY:
        return None

    last = None
    for attempt in range(8):
        try:
            r = _openai().chat.completions.create(
                model=model, messages=[{"role": "user", "content": question}],
                temperature=0, max_tokens=max_tokens, logprobs=True, top_logprobs=5)
            ch = r.choices[0]
            toks = ch.logprobs.content or []
            lps = [t.logprob for t in toks] or [0.0]
            ents = []
            lowconf = 0
            for t in toks:
                tl = t.top_logprobs or []
                ps = [math.exp(x.logprob) for x in tl]
                ent = -sum(p * math.log(p) for p in ps if p > 0)
                ents.append(ent)
                if ps and max(ps) < 0.9:
                    lowconf += 1
            ents = ents or [0.0]
            out = {
                "text": (ch.message.content or "").strip(),
                "n_tokens": len(toks),
                "mean_logprob": sum(lps) / len(lps),
                "min_logprob": min(lps),
                "mean_entropy": sum(ents) / len(ents),
                "max_entropy": max(ents),
                "frac_low_conf": lowconf / max(len(toks), 1),
            }
            cp.write_text(json.dumps(out, ensure_ascii=False))
            return out
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(min(2 ** attempt, 20))
    raise RuntimeError(f"answer failed: {last}")


def chat(model: str, system: str, user: str, max_tokens: int = 300) -> str:
    """Plain cached chat (used for the verbalized-confidence probe and the judge)."""
    payload = {"model": model, "system": system, "user": user, "max_tokens": max_tokens, "v": 2}
    cp = _path(payload, "chat")
    if cp.exists():
        return json.loads(cp.read_text())["text"]
    if CACHE_ONLY:
        return None

    last = None
    for attempt in range(8):
        try:
            if model.startswith("gpt"):
                msgs = ([{"role": "system", "content": system}] if system else []) + \
                       [{"role": "user", "content": user}]
                r = _openai().chat.completions.create(model=model, messages=msgs,
                                                      temperature=0, max_tokens=max_tokens)
                text = (r.choices[0].message.content or "").strip()
            else:
                r = _anthropic().messages.create(
                    model=model, max_tokens=max_tokens, temperature=0,
                    system=system or "", messages=[{"role": "user", "content": user}])
                text = "".join(b.text for b in r.content if b.type == "text").strip()
            cp.write_text(json.dumps({"text": text}, ensure_ascii=False))
            return text
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(min(2 ** attempt, 20))
    raise RuntimeError(f"chat failed: {last}")

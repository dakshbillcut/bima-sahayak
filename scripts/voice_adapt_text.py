"""Training text for the voice-adaptation study (docs/VOICE_ADAPT.md, sections 3-5).

Fills the hand-written templates in voice_adapt_templates.py (no LLM call),
drops exact duplicates, drops every candidate too close to any of the 30 test
scripts (bima.speech.textnorm.too_close: char 4-gram Jaccard >= 0.45, token
Jaccard >= 0.50, or a shared word 5-gram), picks a balanced set by
round-robin over templates, and assigns a 10% dev split per group.

Outputs (committed before any audio is made):
    data/voice/adapt/sentences.csv        kept sentences, with split
    data/voice/adapt/excluded.csv         excluded candidates and their scores
    data/voice/adapt/sentences_meta.json  counts, thresholds, provenance
    data/manifests/voice_adapt_sentences.sha256

    python scripts/voice_adapt_text.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import re
import string
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.speech import textnorm  # noqa: E402
from bima.speech.numwords import normalise_numbers  # noqa: E402
from voice_adapt_templates import PREFIX, SLOTS, SUFFIX, T  # noqa: E402

OUT = ROOT / "data" / "voice" / "adapt"
SHA = ROOT / "data" / "manifests" / "voice_adapt_sentences.sha256"
REFS = ROOT / "data" / "voice" / "references.csv"

SEED = 0
FILLS_PER_TEMPLATE = 10
QUOTA = {"en": 1050, "hi": 775, "hing": 775}
DEV_SHARE = 0.10
TTS_LANG = {"en": "en-IN", "hi": "hi-IN", "hing": "hi-IN"}


def slots_in(t: str) -> list[str]:
    return [f for _, f, _, _ in string.Formatter().parse(t) if f]


def fill(t: str, group: str, rng: random.Random) -> str:
    vals = {s: rng.choice(SLOTS[group][s]) for s in slots_in(t)}
    out = t.format(**vals)
    out = re.sub(r"\s+", " ", out).strip()
    if group == "en":
        out = re.sub(r"\b([Aa]) (?=[aeiouAEIOU])", r"\1n ", out)   # "a eight" -> "an eight"
    return out[0].upper() + out[1:] if group == "en" and out else out


def candidates(rng: random.Random) -> list[dict]:
    rows = []
    for topic, by_group in T.items():
        for group, temps in by_group.items():
            for k, t in enumerate(temps):
                n = FILLS_PER_TEMPLATE if slots_in(t) else 4
                for _ in range(n):
                    body = fill(t, group, rng)
                    pre = fill(rng.choice(PREFIX[group]), group, rng) if rng.random() < 0.6 else ""
                    suf = rng.choice(SUFFIX[group]) if rng.random() < 0.5 else ""
                    spoken = (pre + " " + body + suf).strip() if pre else body + suf
                    spoken = re.sub(r"\s+", " ", spoken)
                    rows.append({"group": group, "topic": topic,
                                 "template_id": f"{topic}.{group}.{k}", "spoken": spoken})
    return rows


def main() -> None:
    rng = random.Random(SEED)
    with open(REFS, encoding="utf-8") as fh:
        scripts = [r["script_text"] for r in csv.DictReader(fh)]
    assert len(scripts) == 30

    pool = candidates(rng)
    seen, uniq = set(), []
    for r in pool:
        key = textnorm.wer_text(r["spoken"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)

    kept, excluded = [], []
    for r in uniq:
        r["written"] = normalise_numbers(r["spoken"])
        hit, worst = textnorm.too_close(r["spoken"], scripts)
        r.update({"max_char_jaccard": round(worst["char_jaccard"], 4),
                  "max_token_jaccard": round(worst["token_jaccard"], 4),
                  "shared_5gram": worst["shared_5gram"]})
        if hit:
            excluded.append({**r, "closest_script": worst["closest_script"]})
        else:
            kept.append(r)

    # Balanced pick: round-robin over templates, in a shuffled order, per group.
    chosen = []
    for group, quota in QUOTA.items():
        by_t = defaultdict(list)
        for r in kept:
            if r["group"] == group:
                by_t[r["template_id"]].append(r)
        tids = sorted(by_t)
        rng.shuffle(tids)
        for t in tids:
            rng.shuffle(by_t[t])
        picked = []
        while len(picked) < quota and any(by_t.values()):
            for t in tids:
                if by_t[t] and len(picked) < quota:
                    picked.append(by_t[t].pop())
        rng.shuffle(picked)
        n_dev = round(len(picked) * DEV_SHARE)
        for i, r in enumerate(picked):
            r["split"] = "dev" if i < n_dev else "train"
            r["id"] = f"va_{group}_{i + 1:04d}"
            r["tts_lang"] = TTS_LANG[group]
        chosen += sorted(picked, key=lambda r: r["id"])

    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["id", "group", "tts_lang", "split", "topic", "template_id", "spoken", "written",
            "max_char_jaccard", "max_token_jaccard"]
    path = OUT / "sentences.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(chosen)
    with open(OUT / "excluded.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["group", "topic", "template_id", "spoken",
                                           "max_char_jaccard", "max_token_jaccard",
                                           "shared_5gram", "closest_script"],
                           extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(excluded)

    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    SHA.write_bytes(f"{sha}  data/voice/adapt/sentences.csv\n".encode())
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    meta = {
        "command": "python scripts/voice_adapt_text.py", "commit": commit,
        "date": f"{datetime.now(UTC):%Y-%m-%d}", "seed": SEED,
        "source": "hand-written templates (scripts/voice_adapt_templates.py), no LLM",
        "thresholds": {"char_ngram": textnorm.CHAR_N,
                       "char_jaccard_max": textnorm.CHAR_JACCARD_MAX,
                       "token_jaccard_max": textnorm.TOKEN_JACCARD_MAX,
                       "shared_word_ngram": textnorm.SHARED_WORD_NGRAM},
        "candidates": len(pool), "after_dedup": len(uniq), "excluded_too_close": len(excluded),
        "kept_pool": len(kept), "chosen": len(chosen),
        "chosen_by_group": dict(Counter(r["group"] for r in chosen)),
        "chosen_by_split": dict(Counter(r["split"] for r in chosen)),
        "excluded_by_group": dict(Counter(r["group"] for r in excluded)),
        "templates": len({r["template_id"] for r in chosen}),
        "topics": dict(Counter(r["topic"] for r in chosen)),
        "spoken_chars": sum(len(r["spoken"]) for r in chosen),
        "sha256": sha,
    }
    (OUT / "sentences_meta.json").write_bytes(
        (json.dumps(meta, ensure_ascii=False, indent=1) + "\n").encode())
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

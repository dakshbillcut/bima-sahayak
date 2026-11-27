"""Quiet or noisy: an SNR estimate per real test clip, from the audio alone.

Pre-registered in docs/VOICE_ADAPT.md (section 6). No clip was labelled for
background noise when it was recorded, so "quiet" and "noisy" are defined by
a fixed rule on the waveform, computed before any model is scored:

  * decode to 16 kHz mono; frames of 25 ms, hop 10 ms; frame power = mean square;
  * noise power  = 10th percentile of frame powers (the pauses);
  * speech power = 95th percentile of frame powers;
  * SNR estimate = 10 log10((speech - noise) / noise) dB;
  * noisy = SNR estimate below the median of the 30 clips; quiet otherwise.

This reads only audio, never a transcript or a model output.

    python scripts/voice_clip_noise.py   -> data/voice/clip_noise.csv
"""
from __future__ import annotations

import csv
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from voice_audio import load_audio  # noqa: E402

CLIPS = ROOT / "data" / "voice" / "daksh"
OUT = ROOT / "data" / "voice" / "clip_noise.csv"
SR = 16_000


def snr_db(x: np.ndarray) -> float:
    frame, hop = int(0.025 * SR), int(0.010 * SR)
    n = 1 + max(0, (len(x) - frame) // hop)
    power = np.array([np.mean(x[i * hop:i * hop + frame] ** 2) for i in range(n)])
    noise = max(float(np.percentile(power, 10)), 1e-12)
    speech = float(np.percentile(power, 95))
    return 10 * np.log10(max(speech - noise, 1e-12) / noise)


def main() -> None:
    rows = []
    for p in sorted(CLIPS.glob("*.m4a")):
        rows.append({"clip": p.stem, "language": p.stem.split("_")[1],
                     "snr_est_db": round(snr_db(load_audio(p)), 2)})
    med = float(np.median([r["snr_est_db"] for r in rows]))
    for r in rows:
        r["condition"] = "noisy" if r["snr_est_db"] < med else "quiet"
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    with open(OUT, "w", newline="\n", encoding="utf-8") as fh:
        fh.write(f"# median {med:.2f} dB; python scripts/voice_clip_noise.py; "
                 f"commit {commit}; {datetime.now(UTC):%Y-%m-%d}\n")
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    print(f"median {med:.2f} dB; noisy {sum(r['condition'] == 'noisy' for r in rows)}")


if __name__ == "__main__":
    main()

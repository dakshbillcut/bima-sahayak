"""Fill the paper template's figure placeholders with SVG drawn to scale.

    python docs/paper/build_paper.py   ->  docs/paper/track_b_paper.html

The output keeps its old file name (other documents link to it); since 28 Nov 2026 it is the
whole project's working paper, product and research, not Track B's only.

Values are copied from the result files named beside each list; the template
is docs/paper/paper_template.html.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent

# results/b3_analysis.json via reports/B3_results.md (test, 300 claims, run 0, default effort)
B3 = [
    ("Fable 5.2", "pal", .990, .971, .997), ("Fable 5.2", "direct", .987, .966, .995),
    ("Opus 5.5", "pal", .983, .962, .993), ("Opus 5.5", "cot", .970, .944, .984),
    ("Opus 5.5", "structured", .963, .935, .979), ("Opus 5.5", "direct", .953, .923, .972),
    ("Sonnet 5.5", "structured", .980, .957, .991), ("Sonnet 5.5", "direct", .973, .948, .986),
    ("Sonnet 5.5", "cot", .967, .940, .982), ("Sonnet 5.5", "pal", .923, .888, .948),
    ("Sonnet 4.6", "structured", .847, .801, .883), ("Sonnet 4.6", "direct", .787, .737, .829),
    ("Sonnet 4.6", "cot", .763, .712, .808), ("Sonnet 4.6", "pal", .730, .677, .777),
    ("Haiku 5.5", "structured", .767, .716, .811), ("Haiku 5.5", "direct", .653, .598, .705),
    ("Haiku 5.5", "pal", .613, .557, .667), ("Haiku 5.5", "cot", .577, .520, .631),
    ("Haiku 4.5", "pal", .717, .663, .765), ("Haiku 4.5", "cot", .700, .646, .749),
    ("Haiku 4.5", "structured", .170, .132, .217), ("Haiku 4.5", "direct", .080, .054, .116),
]
METHODS = ["direct", "cot", "structured", "pal"]
LABEL = {"direct": "Direct answer", "cot": "Chain of thought", "structured": "Structured JSON", "pal": "Program-aided (PAL)"}


def fig_b3() -> str:
    models = ["Fable 5.2", "Opus 5.5", "Sonnet 5.5", "Sonnet 4.6", "Haiku 5.5", "Haiku 4.5"]
    left, right, top, row, gap = 104, 24, 34, 16, 14
    width = 640
    plot_w = width - left - right
    x = lambda v: left + v * plot_w  # noqa: E731
    y = top
    parts, ys = [], {}
    for m in models:
        ys[m] = y
        y += row * 4 + gap
    height = y + 24
    # grid and axis labels
    for t in (0, .2, .4, .6, .8, 1.0):
        parts.append(f'<line x1="{x(t):.1f}" y1="{top - 8}" x2="{x(t):.1f}" y2="{height - 26}" class="grid"/>')
        parts.append(f'<text x="{x(t):.1f}" y="{height - 10}" class="tick" text-anchor="middle">{int(t * 100)}%</text>')
    parts.append(f'<text x="{left}" y="16" class="axis">Exact rupee match, 300 test claims (95% Wilson interval)</text>')
    for m in models:
        y0 = ys[m]
        parts.append(f'<text x="{left - 10}" y="{y0 + row * 2 + 3}" class="lab" text-anchor="end">{m}</text>')
        for i, meth in enumerate(METHODS):
            cell = next((c for c in B3 if c[0] == m and c[1] == meth), None)
            cy = y0 + i * row + row / 2
            if not cell:
                parts.append(f'<text x="{x(0) + 4:.1f}" y="{cy + 3:.1f}" class="na">not run</text>')
                continue
            _, _, v, lo, hi = cell
            parts.append(f'<line x1="{x(lo):.1f}" y1="{cy:.1f}" x2="{x(hi):.1f}" y2="{cy:.1f}" class="ci m-{meth}"/>')
            parts.append(f'<circle cx="{x(v):.1f}" cy="{cy:.1f}" r="4.2" class="dot m-{meth}"><title>{m}, {LABEL[meth]}: {v:.3f} [{lo:.3f}, {hi:.3f}]</title></circle>')
    return (f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="B3 exact-match by model and method" '
            f'class="chart">{"".join(parts)}</svg>')


# A3 health: best fine-tuned encoder v. best prompted arm on each test set
# Phase 2 full and clean-141: results/a3_leakage_audit.json, results/phase2_tables.json
# v2: results/a3_v2.json, results/a3_v2_claude_models.json; v3: results/a3_v3.json
A3 = [
    ("Phase 2\n(leaky, 353)", .839, .683),
    ("Phase 2 clean\nsubset (141)", .755, .705),
    ("v2 by book\n(351, 2 books)", .837, .828),
    ("v3 by book\n(794, 5 books)", .727, .793),  # best prompted: 3-shot Opus 5.5 (N-A3-8)
]


def fig_a3() -> str:
    width, height, left, right, top, bottom = 640, 300, 52, 24, 36, 64
    lo_v, hi_v = .60, .90
    pw, ph = width - left - right, height - top - bottom
    step = pw / len(A3)
    yv = lambda v: top + (hi_v - v) / (hi_v - lo_v) * ph  # noqa: E731
    parts = []
    for t in (.60, .65, .70, .75, .80, .85, .90):
        parts.append(f'<line x1="{left}" y1="{yv(t):.1f}" x2="{width - right}" y2="{yv(t):.1f}" class="grid"/>')
        parts.append(f'<text x="{left - 8}" y="{yv(t) + 4:.1f}" class="tick" text-anchor="end">{t:.2f}</text>')
    parts.append(f'<text x="{left}" y="16" class="axis">Macro-F1, clause–denial entailment (health)</text>')
    enc_pts, pr_pts = [], []
    for i, (lab, enc, pr) in enumerate(A3):
        cx = left + step * (i + .5)
        enc_pts.append((cx, yv(enc)))
        pr_pts.append((cx, yv(pr)))
        for j, line in enumerate(lab.split("\n")):
            parts.append(f'<text x="{cx:.1f}" y="{height - bottom + 20 + j * 14}" class="tick" text-anchor="middle">{line}</text>')
        dy_e, dy_p = (-10, 18) if enc >= pr else (18, -10)
        parts.append(f'<text x="{cx + 8:.1f}" y="{yv(enc) + dy_e:.1f}" class="val s-enc">{enc:.3f}</text>')
        parts.append(f'<text x="{cx + 8:.1f}" y="{yv(pr) + dy_p:.1f}" class="val s-pr">{pr:.3f}</text>')
    pl = lambda pts: " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)  # noqa: E731
    parts.append(f'<polyline points="{pl(enc_pts)}" class="line s-enc"/>')
    parts.append(f'<polyline points="{pl(pr_pts)}" class="line s-pr"/>')
    for a, b in enc_pts:
        parts.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="5" class="dot s-enc"/>')
    for a, b in pr_pts:
        parts.append(f'<rect x="{a - 4.5:.1f}" y="{b - 4.5:.1f}" width="9" height="9" class="dot s-pr"/>')
    return (f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="A3 best encoder versus best prompted model across test sets" '
            f'class="chart">{"".join(parts)}</svg>')


# From results/exchangeability__HuggingFaceTB-SmolLM3-3B-Base.json and
# results/b8_replication_secondary.json (HEADLINE N-B8-5); GPU hours from N-GPU and N-B6-14.
REPLICATION = ("<b>Replication on a second family (pre-registered 13 November)</b>: on SmolLM3-3B-Base the "
               "canonical-order excess is +0.303, t = +1.66, <b>p = 0.102</b> (n = 56; the pre-registered secondary "
               "without duplicated awards p = 0.103, n = 51). The replication is null, so the Qwen2.5-3B result is "
               "reported as one family's (N-B8-5).")
GPU_HOURS = "≈ 19.1 h + 151 min (B6 retrain) + about 63 min (voice LoRA)"


def main() -> None:
    html = (HERE / "paper_template.html").read_text("utf-8")
    html = html.replace("{{FIG_B3}}", fig_b3()).replace("{{FIG_A3}}", fig_a3())
    html = html.replace("{{REPLICATION}}", REPLICATION).replace("{{GPU_HOURS}}", GPU_HOURS)
    assert "{{" not in html, "unfilled placeholder"
    (HERE / "track_b_paper.html").write_bytes(html.encode("utf-8"))  # LF, as the repository stores it
    print("wrote", HERE / "track_b_paper.html", len(html), "bytes")


if __name__ == "__main__":
    main()

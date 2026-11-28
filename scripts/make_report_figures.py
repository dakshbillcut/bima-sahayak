"""Draw every figure of the end-semester report (pages 7 to 23) from committed files.

Owner, 28 Nov 2026 (``OWNER_ANSWERS_28NOV.md`` section 4): one script draws every
figure the report needs from the result files, saves PNG and PDF to
``docs/paper/end_sem/figures/`` and records the source of each in a README. The
label changes are the paper edits P03 to P74 of ``reports/REPORT_REVIEW_RESPONSE.md``.

Rules this script keeps:

* No number that a result file holds is typed in here. Every plotted value and
  every printed value is read from a committed JSON file at run time; the
  README this script writes names the file and the key path for each figure.
  The only data file that is not a result file is
  ``docs/paper/end_sem/figures/sources/fig_1_1_cio_2024_25.json`` (Figure 1.1:
  figures transcribed from a scanned report, with page and SHA-256).
* One number format: Indian digit grouping (2,61,000) and "Rs" (owner, s. 4).
* Plain academic style, readable in greyscale: the figures use black, white and
  greys, with hatching where two series sit side by side.
* Key sets, split by section (owner, 28 Nov 2026, answering the lead). Section
  7.2's model accuracy leads with ``v2_wait``, the reference answers under the
  rules the models were given (the stored B3 prompts state the sum-insured cap
  first), with ``v3`` (wording order) beside it. The engine, the gate and the
  product use ``v3``. So by default Figure 7.4 draws ``--keys v2_wait`` as bars
  with ``--beside v3`` as a marker on each bar, and Figure 5.2 draws the stage
  order of ``--stage-keys v3`` (the engine's order). ``--beside none`` drops the
  markers. If ``--keys v3`` is asked for and the v3 result files do not exist,
  the script says so and falls back to ``v2_wait`` for every keyed figure, so
  one figure set never mixes key sets; a missing ``--beside`` set is skipped
  with a note.
* Figure 7.6 (Section 7.5, the gate on LLM drafts) is on the gate side of the
  split: by default it reads ``results/b4_rescore_v3.json`` (reference answers
  re-keyed by the wording order); ``--b4-keys v1`` draws the September summaries.
* Figure 7.5 stays on the gate source the review settled
  (``gate_interval_position_v1icu.json``); when a v3 gate study exists, the
  script compares the two and records in the README whether the counts differ.

Offline, no API calls. Run:

    python scripts/make_report_figures.py                   # v2_wait bars, v3 beside
    python scripts/make_report_figures.py --keys v3 --beside v2_wait
    python scripts/make_report_figures.py --keys v1 --beside none --out <dir>
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Polygon  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import stamp  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "paper" / "end_sem" / "figures"
DEFAULT_RESULTS = ROOT / "results"
FIG_1_1_SOURCE = DEFAULT_OUT / "sources" / "fig_1_1_cio_2024_25.json"
SCENARIOS = ROOT / "prototype" / "scenarios.json"

KEYSETS = ("v1", "v2_wait", "v3")
# Names a result file may give each key set. v3 is being produced by another
# agent (AV3); the reading name it uses is not known yet, so the usual spellings
# are accepted. The first one found is used.
READING_NAMES = {
    "v1": ("v1",),
    "v2_wait": ("v2_wait",),
    "v3": ("v3", "keys_v3", "v3_wording", "v3_wait", "wording"),
}
KEYSET_TEXT = {
    "v1": "v1: frozen keys, specified-disease list matched as a literal word (keyword match)",
    "v2_wait": "v2_wait: waiting-period disease list matched by cited ICD-10 disease group "
               "(medical match), sub-limits literal; engine stage order cap first",
    "v3": "v3: wording order (deductible and co-payment on the admissible amount, then the "
          "sum-insured cap) with the medical match",
}
FALLBACK = "v2_wait"
DEFAULT_KEYS = "v2_wait"   # Figure 7.4 bars (owner's split, 28 Nov)
DEFAULT_BESIDE = "v3"      # Figure 7.4 markers
DEFAULT_STAGE_KEYS = "v3"  # Figure 5.2: the engine's stage order since 28 Nov
KEYSET_SHORT = {"v1": "keyword match, cap first", "v2_wait": "medical match, cap first",
                "v3": "medical match, wording order"}

# The two models behind the September 2026 OpenRouter runs (A1 scaled, B4 scaled).
# The result files name only the provider; the model of each provider is recorded in
# docs/PAPER_FACTS.md section 7 and reports/review/model_ids_table.md
# ("anthropic/claude-haiku-4.5", "google/gemini-2.5-flash-lite").
PROVIDER_MODEL = {"anthropic": "Haiku 4.5", "google": "Gemini 2.5 Flash-Lite"}
PROVIDER_MODEL_SOURCE = ("docs/PAPER_FACTS.md section 7; reports/review/model_ids_table.md "
                         "(rows Fig 7.3 and Table 7.2 / Fig 7.6)")

METHOD_LABEL = {
    "deterministic": "Deterministic engine (defines the reference)",
    "llm_direct": "Direct answer",
    "llm_cot": "Chain-of-thought",
    "llm_structured": "Structured JSON",
    "pal": "PAL",
}
METHOD_ORDER = ("llm_direct", "llm_cot", "llm_structured", "pal")
FAMILY_ORDER = ("fable", "opus", "sonnet", "haiku")
EFFORT_ORDER = ("default", "low", "medium", "high")

STEP_LABEL = {
    "non_payable_items": "Non-payable\nitems",
    "room_rent_cap": "Room-rent\nexcess",
    "room_rent_proportionate": "Proportionate\ndeduction",
    "co_pay": "Co-payment",
    "deductible": "Deductible",
    "sub_limit": "Sub-limit",
    "sum_insured_cap": "Sum-insured\ncap",
}

# Greyscale palette.
INK = "#000000"
DARK = "#2b2b2b"
MID = "#8c8c8c"
LIGHT = "#d0d0d0"
PALE = "#ececec"
WHITE = "#ffffff"

FONT = 8.5


class MissingKeySet(LookupError):
    """The result files hold no scores for the requested key set."""


# ---------------------------------------------------------------- formatting


def inr(value, decimals: int | None = None) -> str:
    """Indian digit grouping: 261000 -> '2,61,000'; negative numbers get a true minus sign.

    ``decimals=None`` prints whole rupees when the value is whole and paise otherwise.
    """
    d = Decimal(str(value))
    neg = d < 0
    d = abs(d)
    if decimals is None:
        decimals = 0 if d == d.to_integral_value() else 2
    q = Decimal(1).scaleb(-decimals)
    d = d.quantize(q, rounding=ROUND_HALF_UP)
    whole, _, frac = f"{d:f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    out = whole + (f".{frac}" if frac else "")
    return ("−" if neg else "") + out


def pct(rate: float, decimals: int = 1) -> str:
    return f"{100 * rate:.{decimals}f}%"


def model_name(model_id: str) -> str:
    """'claude-fable-5-2' -> 'Fable 5.2' (the house names, as the result files give them)."""
    parts = model_id.removeprefix("claude-").split("-")
    family, version = parts[0], ".".join(parts[1:])
    return f"{family.capitalize()} {version}"


def model_sort_key(model_id: str):
    parts = model_id.removeprefix("claude-").split("-")
    family = parts[0]
    version = tuple(-int(p) for p in parts[1:] if p.isdigit())
    rank = FAMILY_ORDER.index(family) if family in FAMILY_ORDER else len(FAMILY_ORDER)
    return (rank, version)


def style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["DejaVu Serif"],
        "mathtext.fontset": "dejavuserif",
        "font.size": FONT,
        "axes.titlesize": FONT,
        "axes.labelsize": FONT,
        "xtick.labelsize": FONT - 0.5,
        "ytick.labelsize": FONT - 0.5,
        "legend.fontsize": FONT - 0.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "hatch.linewidth": 0.6,
        "pdf.fonttype": 42,
        "savefig.dpi": 300,
        "axes.unicode_minus": True,
    })


def rupee_axis(axis) -> None:
    axis.set_major_formatter(FuncFormatter(lambda v, _: inr(int(round(v)))))


# ---------------------------------------------------------------- sources


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def reading_in(container: dict, keyset: str) -> str | None:
    for name in READING_NAMES[keyset]:
        if name in container:
            return name
    return None


def candidates(results: Path, default: str, override: Path | None, keyset: str,
               pattern: str) -> list[Path]:
    if override is not None:
        return [override]
    found: list[Path] = []
    if keyset == "v3":
        found += sorted(p for p in results.glob(pattern) if p.is_file())
    found.append(results / default)
    return [p for i, p in enumerate(found) if p not in found[:i]]


@dataclass
class B3Source:
    keyset: str
    grid_file: Path
    grid_reading: str
    grid: dict
    effort_file: Path
    effort_reading: str
    effort: dict
    all_cells: list[str]


def load_b3(keyset: str, results: Path, grid_file: Path | None = None,
            effort_file: Path | None = None) -> B3Source:
    """B3 test-set scores for one key set: the model x method grid and the effort runs."""
    grid = None
    for p in candidates(results, "b3_review_grid.json", grid_file, keyset, "b3*v3*.json"):
        if not p.exists():
            continue
        d = load(p)
        if isinstance(d.get("grid"), dict) and (r := reading_in(d["grid"], keyset)):
            grid = (p, r, d["grid"][r])
            break
    effort = None
    for p in candidates(results, "b3_rescore_medical.json", effort_file, keyset, "b3*v3*.json"):
        if not p.exists():
            continue
        d = load(p)
        h = d.get("headline")
        if isinstance(h, dict) and (r := reading_in(h, keyset)) and "m3" in h[r]:
            effort = (p, r, h[r]["m3"])
            break
    if grid is None or effort is None:
        missing = [n for n, v in (("model x method grid", grid), ("effort runs", effort)) if v is None]
        raise MissingKeySet(f"no {keyset} scores found for: {', '.join(missing)}")
    # The full list of configurations that were run: the frozen v1 grid.
    v1 = load(results / "b3_review_grid.json")["grid"]["v1"]
    return B3Source(keyset, grid[0], grid[1], grid[2], effort[0], effort[1], effort[2], sorted(v1))


def resolve_keyset(requested: str, results: Path, grid_file: Path | None,
                   effort_file: Path | None, notes: list[str]) -> B3Source:
    try:
        return load_b3(requested, results, grid_file, effort_file)
    except MissingKeySet as exc:
        if requested != "v3":
            raise
        note = (f"NOTE: key set v3 requested, but {exc} (looked in {rel(results)}/b3*v3*.json, "
                f"b3_review_grid.json and b3_rescore_medical.json). Every keyed figure is drawn "
                f"with {FALLBACK} instead. Re-run this script once the v3 result files are merged.")
        print(note)
        notes.append(note)
        return load_b3(FALLBACK, results)


def resolve_beside(beside: str, main: B3Source, results: Path, notes: list[str]) -> B3Source | None:
    """The key set drawn as markers in Figure 7.4, or None ('none', same as the bars, or absent)."""
    if beside == "none" or beside == main.keyset:
        return None
    try:
        return load_b3(beside, results)
    except MissingKeySet as exc:
        note = f"NOTE: key set {beside} requested beside the bars, but {exc}; markers left out."
        print(note)
        notes.append(note)
        return None


@dataclass
class Figure:
    number: str
    stem: str
    title: str
    sources: list[str]
    keyset: str
    edits: str
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- drawing helpers


def save(fig, out: Path, rec: Figure) -> None:
    out.mkdir(parents=True, exist_ok=True)
    subject = "; ".join(rec.sources)
    fig.savefig(out / f"{rec.stem}.png", dpi=300, bbox_inches="tight",
                metadata={"Title": f"Figure {rec.number}: {rec.title}", "Source": subject,
                          "Description": f"key set: {rec.keyset}"})
    fig.savefig(out / f"{rec.stem}.pdf", bbox_inches="tight",
                metadata={"Title": f"Figure {rec.number}: {rec.title}", "Subject": subject,
                          "Keywords": f"key set: {rec.keyset}", "CreationDate": None})
    plt.close(fig)


BOX_STYLES = {
    # fill, edge, text colour, line width, line style
    "data": (WHITE, INK, INK, 0.8, "-"),
    "det": (DARK, DARK, WHITE, 0.8, "-"),
    "llm": (WHITE, INK, INK, 1.0, (0, (4, 2))),
    "ver": (LIGHT, INK, INK, 1.4, "-"),
    "flag": (WHITE, INK, INK, 1.4, "-"),
}


def box(ax, cx, cy, w, h, text, kind="data", size=FONT - 0.5):
    fill, edge, colour, lw, ls = BOX_STYLES[kind]
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                boxstyle="round,pad=0,rounding_size=0.08",
                                facecolor=fill, edgecolor=edge, linewidth=lw, linestyle=ls))
    ax.text(cx, cy, text, ha="center", va="center", color=colour, fontsize=size,
            linespacing=1.25)
    return (cx, cy, w, h)


def arrow(ax, points, dashed=False, label=None, label_at=None, label_ha="left"):
    """A straight or elbow arrow through ``points``; the head is on the last segment."""
    ls = (0, (4, 2)) if dashed else "-"
    for a, b in zip(points[:-2], points[1:-1], strict=False):
        ax.plot([a[0], b[0]], [a[1], b[1]], color=INK, lw=0.8, linestyle=ls,
                solid_capstyle="butt")
    ax.add_patch(FancyArrowPatch(points[-2], points[-1], arrowstyle="-|>", mutation_scale=8,
                                 color=INK, lw=0.8, linestyle=ls, shrinkA=0, shrinkB=0))
    if label:
        x, y = label_at
        ax.text(x, y, label, ha=label_ha, va="center", fontsize=FONT - 1, style="italic")


def canvas(w_in, h_in, w_units, h_units, y0=0.0):
    fig = plt.figure(figsize=(w_in, h_in))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, w_units)
    ax.set_ylim(y0, y0 + h_units)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def top(b):
    return (b[0], b[1] + b[3] / 2)


def bottom(b):
    return (b[0], b[1] - b[3] / 2)


def left(b):
    return (b[0] - b[2] / 2, b[1])


def right(b):
    return (b[0] + b[2] / 2, b[1])


# ---------------------------------------------------------------- figures


def fig_1_1(out: Path, ctx) -> Figure:
    src = load(FIG_1_1_SOURCE)
    rec = Figure("1.1", "fig_1_1_health_complaints",
                 "Health insurance complaints to the Insurance Ombudsman in India, 2024-25",
                 [f"{rel(FIG_1_1_SOURCE)} -> boxes[].value (transcribed from "
                  f"{src['document']['path']}, sha256 {src['document']['sha256'][:16]})"],
                 "not applicable", "P03 (superseded by owner s. 4: 3.26 crore dropped); owner s. 4 "
                 "(53,184 replaced by the CIO health figure; 8% dropped; 71% not found)")
    boxes = src["boxes"]
    fig, ax = canvas(2.5 * len(boxes), 1.35, 2.5 * len(boxes), 1.35)
    for i, b in enumerate(boxes):
        cx = 1.25 + 2.5 * i
        ax.add_patch(FancyBboxPatch((cx - 1.15, 0.08), 2.3, 1.2,
                                    boxstyle="round,pad=0,rounding_size=0.06",
                                    facecolor=PALE, edgecolor=INK, linewidth=0.8))
        ax.text(cx, 1.0, inr(b["value"]), ha="center", va="center", fontsize=FONT + 4,
                fontweight="bold")
        ax.text(cx, 0.47, b["label"], ha="center", va="center", fontsize=FONT - 0.5,
                linespacing=1.3)
    rec.notes.append("Values with their page: " + "; ".join(
        f"{inr(b['value'])} = {b['source_text']}, {b['page']}" for b in boxes))
    save(fig, out, rec)
    return rec


def fig_4_1(out: Path, ctx) -> Figure:
    path = ctx.results / "review_award_lines.json"
    d = load(path)
    tot = d["total"]
    rows = [("Health", tot["health"]), ("Life", tot["life"]), ("Other lines", d["other_total"])]
    assert sum(v for _, v in rows) == d["distinct_awards"], "award lines do not add up"
    rec = Figure("4.1", "fig_4_1_award_corpus", "Composition of the de-duplicated Ombudsman award corpus",
                 [f"{rel(path)} -> total.health, total.life, other_total, distinct_awards"],
                 "not applicable", "P22 (Other lines bar; grouped axis numbers)")
    fig, ax = plt.subplots(figsize=(5.0, 1.9))
    fills = [DARK, MID, LIGHT]
    ys = list(range(len(rows)))[::-1]
    ax.barh(ys, [v for _, v in rows], color=fills, edgecolor=INK, linewidth=0.6, height=0.6)
    for y, (_, v) in zip(ys, rows, strict=True):
        ax.text(v + max(r[1] for r in rows) * 0.01, y, inr(v), va="center", fontsize=FONT - 1)
    ax.set_yticks(ys, [n for n, _ in rows])
    rupee_axis(ax.xaxis)
    ax.set_xlabel(f"Distinct Ombudsman awards ({inr(d['distinct_awards'])} in total)")
    ax.set_xlim(0, max(v for _, v in rows) * 1.12)
    rec.notes.append(f"Other lines = {', '.join(f'{k} {inr(v)}' for k, v in d['other_split'].items())}.")
    save(fig, out, rec)
    return rec


def fig_5_1(out: Path, ctx) -> Figure:
    rec = Figure("5.1", "fig_5_1_architecture", "Architecture of Bima Sahayak",
                 ["diagram; no data"], "not applicable",
                 "terminology row 22 ('policy-bound gate' -> 'consistency gate'); greyscale "
                 "encoding (caption change proposed in reports/review/OWNER_AFIG.md)")
    fig, ax = canvas(5.2, 4.9, 10.4, 9.8, y0=-0.6)
    W, H = 2.7, 0.75
    pw = box(ax, 2.3, 8.4, W, H, "Policy wording\nand schedule")
    hb = box(ax, 8.1, 8.4, W, H, "Hospital bill\n(PDF / image)")
    pr = box(ax, 2.3, 7.1, W, H, "Typed policy record\n+ provenance")
    bl = box(ax, 8.1, 7.1, W, H, "Itemised bill lines\n(user-confirmed)")
    en = box(ax, 5.4, 5.8, 2.4, H, "Settlement engine\n(deterministic)", "det")
    er = box(ax, 2.3, 4.5, W, H, "Engine result\n+ deduction trace")
    pp = box(ax, 8.1, 4.5, W, H, "Proposed payout\n(LLM or external)", "llm")
    lx = box(ax, 2.3, 3.2, W, H, "LLM explanation\nand drafting", "llm")
    gt = box(ax, 8.1, 3.2, W, H, "Consistency gate\n(interval check)", "ver")
    fl = box(ax, 2.3, 1.9, W, H, "Fact lock\n(number check)", "ver")
    ph = box(ax, 5.2, 0.6, 4.4, 0.6, "Policyholder and human reviewer")
    arrow(ax, [bottom(pw), top(pr)])
    arrow(ax, [bottom(hb), top(bl)])
    arrow(ax, [bottom(pr), (en[0] - 0.6, top(en)[1])])
    arrow(ax, [bottom(bl), (en[0] + 0.6, top(en)[1])])
    arrow(ax, [(en[0] - 0.6, bottom(en)[1]), top(er)])
    arrow(ax, [bottom(er), top(lx)])
    arrow(ax, [bottom(lx), top(fl)])
    arrow(ax, [bottom(fl), (ph[0] - 1.2, top(ph)[1])])
    arrow(ax, [bottom(pp), top(gt)])
    arrow(ax, [bottom(gt), (ph[0] + 1.2, top(ph)[1])])
    x_bus = 3.95
    arrow(ax, [right(pr), (x_bus, pr[1]), (x_bus, gt[1]), left(gt)], dashed=True,
          label="bounds", label_at=(x_bus + 0.12, 4.0))
    # Legend for the greyscale encoding.
    for lx0, (kind, text) in zip((0.9, 3.9, 7.3), (("det", "deterministic code"),
                                                    ("llm", "language-model step"),
                                                    ("ver", "verification")), strict=True):
        y = -0.3
        fill, edge, _, lw, ls = BOX_STYLES[kind]
        ax.add_patch(FancyBboxPatch((lx0, y - 0.13), 0.5, 0.26, boxstyle="round,pad=0,rounding_size=0.04",
                                    facecolor=fill, edgecolor=edge, linewidth=lw, linestyle=ls))
        ax.text(lx0 + 0.65, y, text, va="center", fontsize=FONT - 1)
    save(fig, out, rec)
    return rec


def stage_rows(keyset: str) -> list[list[str]]:
    """The eight engine stages, in the order the key set's engine applies them.

    v1 and v2_wait keys were made with the engine's original order (sum-insured cap,
    then deductible, then co-payment). v3 is the wording order (owner, 28 Nov 2026,
    s. 5 item 1; ``src/bima/engine/claims.py`` docstring after the AV3 change):
    deductible and co-payment on the admissible amount, then the sum-insured cap.
    """
    first = [r"$\mathbf{1}$ Admissibility" + "\nwaiting, exclusions",
             r"$\mathbf{2}$ Non-payable" + "\nitems (Annexure I)",
             r"$\mathbf{3}$ Room-rent" + "\nexcess",
             r"$\mathbf{4}$ Proportionate" + "\ndeduction"]
    cap = "Sum-insured\ncap (+ bonus)"
    if keyset == "v3":
        second = [r"$\mathbf{5}$ Sub-limits", r"$\mathbf{6}$ Deductible",
                  r"$\mathbf{7}$ Co-payment", r"$\mathbf{8}$ " + cap]
    else:
        second = [r"$\mathbf{5}$ Sub-limits", r"$\mathbf{6}$ " + cap,
                  r"$\mathbf{7}$ Deductible", r"$\mathbf{8}$ Co-payment"]
    return [first, second]


def fig_5_2(out: Path, ctx) -> Figure:
    keyset = ctx.stage_keys
    order = ("wording order: deductible, co-payment, then sum-insured cap" if keyset == "v3"
             else "cap-first order: sum-insured cap, deductible, co-payment")
    rec = Figure("5.2", "fig_5_2_engine_stages", "The eight engine stages in fixed order",
                 [f"diagram; stage order follows the key set ({order})"], keyset,
                 "P31 ('(145)' -> '(Annexure I)'; caption sentence cut)")
    fig, ax = canvas(6.0, 2.3, 12.0, 4.6)
    W, H, xs = 2.3, 0.9, (1.4, 4.4, 7.4, 10.4)
    rows = stage_rows(keyset)
    b1 = [box(ax, x, 3.9, W, H, t) for x, t in zip(xs, rows[0], strict=True)]
    b2 = [box(ax, x, 2.2, W, H, t) for x, t in zip(xs, rows[1], strict=True)]
    for row in (b1, b2):
        for a, b in zip(row[:-1], row[1:], strict=True):
            arrow(ax, [right(a), left(b)])
    y_mid = (bottom(b1[3])[1] + top(b2[0])[1]) / 2
    arrow(ax, [bottom(b1[3]), (b1[3][0], y_mid), (b2[0][0], y_mid), top(b2[0])])
    pay = box(ax, 10.4, 0.55, W, 0.6, "Payable amount", "det")
    arrow(ax, [bottom(b2[3]), top(pay)])
    save(fig, out, rec)
    return rec


def fig_5_3(out: Path, ctx) -> Figure:
    rec = Figure("5.3", "fig_5_3_consistency_gate", "Operation of the two-sided consistency gate",
                 ["diagram; no data"], "not applicable",
                 "P36 ('PolicySpec + bill' -> 'Policy specification + bill'; caption "
                 "'verification gate' -> 'consistency gate')")
    fig, ax = canvas(6.0, 2.4, 12.0, 4.8)
    ps = box(ax, 1.6, 4.1, 2.8, 0.7, "Policy specification\n+ bill")
    cd = box(ax, 5.0, 4.1, 2.6, 0.7, r"Compute $D_{lo}$ and $D_{hi}$", "det")
    iv = box(ax, 8.4, 4.1, 2.8, 0.7, "Interval\n" + r"$[B - D_{hi},\ B - D_{lo}]$")
    arrow(ax, [right(ps), left(cd)])
    arrow(ax, [right(cd), left(iv)])
    dx, dy, dw, dh = 5.0, 2.45, 2.2, 1.0
    ax.add_patch(Polygon([(dx - dw / 2, dy), (dx, dy + dh / 2), (dx + dw / 2, dy),
                          (dx, dy - dh / 2)], closed=True, facecolor=WHITE, edgecolor=INK,
                         linewidth=0.8))
    ax.text(dx, dy, r"$P$ within" + "\ninterval?", ha="center", va="center", fontsize=FONT - 0.5)
    arrow(ax, [bottom(iv), (iv[0], 3.3), (dx + 0.25, 3.3), (dx + 0.25, dy + dh / 2 - 0.12)])
    pp = box(ax, 9.4, 2.45, 2.9, 0.7, r"Proposed payout $P$" + "\n(LLM or engine)", "llm")
    arrow(ax, [left(pp), (dx + dw / 2, dy)])
    ac = box(ax, 1.6, 0.55, 2.2, 0.6, "Accept", "ver")
    arrow(ax, [(dx - dw / 2, dy), (ac[0], dy), top(ac)], label="yes",
          label_at=(2.6, dy + 0.18))
    fr = box(ax, 5.0, 0.55, 3.1, 0.6, "Flag for human review", "flag")
    arrow(ax, [(dx, dy - dh / 2), top(fr)], label="no", label_at=(dx + 0.12, 1.4))
    save(fig, out, rec)
    return rec


def fig_6_1(out: Path, ctx) -> Figure:
    rec = Figure("6.1", "fig_6_1_workflow", "Experimental workflow used for every reported result",
                 ["diagram; no data"], "not applicable",
                 "P44 (five label changes: analysis plan, API calls, run metadata, kept and "
                 "marked withdrawn, confirmed / error found)")
    fig, ax = canvas(6.0, 1.9, 12.0, 3.8)
    W, H, y = 2.5, 0.85, 3.0
    labels = ["Analysis plan\ncommitted", "API calls or\ntraining run",
              "Result file\n+ run metadata", "Recompute from\nstored predictions"]
    xs = (1.4, 4.4, 7.4, 10.4)
    bs = [box(ax, x, y, W, H, t) for x, t in zip(xs, labels, strict=True)]
    for a, b in zip(bs[:-1], bs[1:], strict=True):
        arrow(ax, [right(a), left(b)])
    rp = box(ax, 10.4, 0.7, W, 0.65, "Reported", "ver")
    wd = box(ax, 7.4, 0.7, W, 0.65, "Kept, marked\nwithdrawn", "flag")
    arrow(ax, [bottom(bs[3]), top(rp)], label="confirmed", label_at=(10.52, 1.75))
    x0 = bs[3][0] - 0.8
    arrow(ax, [(x0, bottom(bs[3])[1]), (x0, 1.75), (wd[0], 1.75), top(wd)])
    ax.text((x0 + wd[0]) / 2, 1.9, "error found", ha="center", va="bottom", fontsize=FONT - 1,
            style="italic")
    save(fig, out, rec)
    return rec


def fig_7_1(out: Path, ctx) -> Figure:
    path = ctx.results / "review_rd.json"
    demo = load(path)["d2_d3_d4_demo_claim"]
    case = demo["differential_billing"]["unknown"]
    billed = demo["fig_7_2"]["variants"]["above_cap_as_billed"]["billed"]
    payable = case["payable"]
    steps = case["steps"]
    assert Decimal(str(billed)) - sum(Decimal(str(a)) for _, a in steps) == Decimal(str(payable))
    rec = Figure("7.1", "fig_7_1_worked_example_deductions",
                 "Deductions applied by the engine on the worked example claim",
                 [f"{rel(path)} -> d2_d3_d4_demo_claim.differential_billing.unknown.steps and "
                  f".payable; d2_d3_d4_demo_claim.fig_7_2.variants.above_cap_as_billed.billed"],
                 "not applicable", "P50 (axis 'Amount (Rs)'; caption 'worked example claim')")
    rec.notes.append("The sum-insured cap does not bind on this claim, so the cap-first and the "
                     "wording order give the same deductions; differential billing 'unknown' "
                     "(ClaimInput.hospital_differential_billing = None, the default) gives the "
                     "same steps as 'yes'.")
    labels = ["Billed"] + [STEP_LABEL.get(r, r) for r, _ in steps] + ["Payable"]
    fig, ax = plt.subplots(figsize=(6.2, 2.9))
    running = billed
    ax.bar(0, billed, color=DARK, edgecolor=INK, linewidth=0.6, width=0.62)
    ax.text(0, billed, inr(billed), ha="center", va="bottom", fontsize=FONT - 1)
    for i, (_, amount) in enumerate(steps, start=1):
        ax.bar(i, amount, bottom=running - amount, color=WHITE, edgecolor=INK, hatch="////",
               linewidth=0.6, width=0.62)
        ax.text(i, running, inr(-amount), ha="center", va="bottom", fontsize=FONT - 1)
        running -= amount
    n = len(steps) + 1
    ax.bar(n, payable, color=LIGHT, edgecolor=INK, linewidth=0.6, width=0.62)
    ax.text(n, payable, inr(payable), ha="center", va="bottom", fontsize=FONT - 1)
    ax.set_xticks(range(n + 1), labels, fontsize=FONT - 1)
    rupee_axis(ax.yaxis)
    ax.set_ylabel("Amount (Rs)")
    ax.set_ylim(0, billed * 1.12)
    save(fig, out, rec)
    return rec


def fig_7_2(out: Path, ctx) -> Figure:
    path = ctx.results / "review_rd.json"
    v = load(path)["d2_d3_d4_demo_claim"]["fig_7_2"]["variants"]
    scen = {s["id"]: s for s in load(SCENARIOS)}
    up = scen["room_upgrade"]
    entitled = Decimal(str(up["policy"]["sum_insured"])) * Decimal(str(up["policy"]["room_cap_pct"])) / 100
    above = Decimal(str(up["claim"]["room_charged_per_day"])) - entitled
    assert sum(Decimal(str(line["amount"])) for line in up["claim"]["lines"]) == \
        Decimal(str(v["above_cap_as_billed"]["billed"]))
    rec = Figure("7.2", "fig_7_2_room_choice",
                 "Who pays for the same treatment in an eligible room and in a more expensive room",
                 [f"{rel(path)} -> d2_d3_d4_demo_claim.fig_7_2.variants."
                  f"{{eligible_room_same_associated_charges, above_cap_as_billed}}."
                  f"{{insurer_pays, policyholder_pays}}",
                  f"{rel(SCENARIOS)} -> room_upgrade.policy (sum_insured x room_cap_pct) and "
                  f".claim.room_charged_per_day (room rates in the labels)"],
                 "not applicable", "P51 ('Rs.' -> 'Rs' in the axis and both labels)")
    bars = [(f"Room at entitlement\n(Rs {inr(entitled)}/day)", v["eligible_room_same_associated_charges"]),
            (f"Room Rs {inr(above)}/day\nabove cap", v["above_cap_as_billed"])]
    fig, ax = plt.subplots(figsize=(4.4, 2.9))
    for i, (_, b) in enumerate(bars):
        ins, own = b["insurer_pays"], b["policyholder_pays"]
        ax.bar(i, ins, color=DARK, edgecolor=INK, linewidth=0.6, width=0.55,
               label="Paid by insurer" if i == 0 else None)
        ax.bar(i, own, bottom=ins, color=WHITE, edgecolor=INK, hatch="////", linewidth=0.6,
               width=0.55, label="Paid by policyholder" if i == 0 else None)
        ax.text(i, ins / 2, inr(ins), ha="center", va="center", color=WHITE, fontsize=FONT - 1)
        ax.text(i, ins + own / 2, inr(own), ha="center", va="center", fontsize=FONT - 1,
                bbox={"facecolor": WHITE, "edgecolor": "none", "pad": 1.0})
    ax.set_xticks(range(len(bars)), [b[0] for b in bars])
    rupee_axis(ax.yaxis)
    ax.set_ylabel("Amount (Rs)")
    ax.set_ylim(0, max(b["billed"] for _, b in bars) * 1.3)
    ax.set_xlim(-0.6, len(bars) - 0.4)
    ax.legend(loc="upper left", frameon=False)
    save(fig, out, rec)
    return rec


def hbar_axis_to_100(ax, label: str) -> None:
    ax.set_xlim(0, 113)
    ax.spines["bottom"].set_bounds(0, 100)
    ax.xaxis.set_major_locator(FixedLocator([0, 20, 40, 60, 80, 100]))
    ax.set_xlabel(label)


def fig_7_3(out: Path, ctx) -> Figure:
    path = ctx.results / "paper_tables.json"
    a1 = load(path)["A1_scaled"]
    rows = []
    for arm, v in a1["arms"].items():
        method, _, provider = arm.partition("@")
        label = METHOD_LABEL[method] + (f", {PROVIDER_MODEL[provider]}" if provider else "")
        rows.append((label, v["exact"], method))
    rows.sort(key=lambda r: -r[1])
    rec = Figure("7.3", "fig_7_3_prompting_methods_150",
                 "Agreement within Rs 1 with the reference answers, by prompting method, on 150 "
                 "synthetic claims",
                 [f"{rel(path)} -> A1_scaled.arms.<method@provider>.exact "
                  f"(n_claims = {a1['n_claims']})",
                  f"provider -> model: {PROVIDER_MODEL_SOURCE}"],
                 "not applicable (September 2026 run; per-claim rows lost, bug 15, so it cannot be "
                 "re-scored on another key set)",
                 "P55 (eight bar labels name Haiku 4.5 and Gemini 2.5 Flash-Lite; engine label; "
                 "axis 'Agreement within Rs 1'); H8")
    fig, ax = plt.subplots(figsize=(5.6, 2.9))
    ys = list(range(len(rows)))[::-1]
    for y, (_label, rate, method) in zip(ys, rows, strict=True):
        if method == "deterministic":
            kw = {"color": WHITE, "edgecolor": INK, "hatch": "xxx"}
        elif method == "pal":
            kw = {"color": DARK, "edgecolor": INK}
        else:
            kw = {"color": LIGHT, "edgecolor": INK}
        ax.barh(y, 100 * rate, height=0.65, linewidth=0.6, **kw)
        ax.text(100 * rate + 1.2, y, pct(rate), va="center", fontsize=FONT - 1)
    ax.set_yticks(ys, [r[0] for r in rows])
    hbar_axis_to_100(ax, f"Agreement within Rs 1 on {a1['n_claims']} synthetic claims (%)")
    save(fig, out, rec)
    return rec


def fig_7_4(out: Path, ctx) -> Figure:
    b3 = ctx.b3
    grid, effort = b3.grid, b3.effort
    models = sorted({c.split("|")[0] for c in b3.all_cells}, key=model_sort_key)
    for cell, v in grid.items():
        assert v["n"] == 300, f"{cell}: n = {v['n']}"
    missing_scored = [c for c in b3.all_cells if c not in grid]
    if missing_scored:
        raise MissingKeySet(f"{b3.keyset} grid lacks {missing_scored}")
    rec = Figure("7.4", "fig_7_4_test_set_grid",
                 "Agreement within Rs 1 with the reference answers on the 300-claim test set, by "
                 "model and prompting method, with Wilson 95% intervals",
                 [f"{rel(b3.grid_file)} -> grid.{b3.grid_reading}.<model|method>.{{rate, ci, n}}",
                  f"{rel(b3.effort_file)} -> headline.{b3.effort_reading}.m3.<model>.<effort>."
                  f"{{rate, ci, n}} (direct answers)",
                  f"{rel(ctx.results / 'b3_review_grid.json')} -> grid.v1 (list of configurations "
                  f"run; a cell absent there is 'not run')"]
                 + ([f"beside ({ctx.beside.keyset}, markers): {rel(ctx.beside.grid_file)} -> grid."
                     f"{ctx.beside.grid_reading}; {rel(ctx.beside.effort_file)} -> headline."
                     f"{ctx.beside.effort_reading}.m3"] if ctx.beside else []),
                 b3.keyset + (f" (bars); {ctx.beside.keyset} beside (markers)" if ctx.beside
                              else ""),
                 "P60 (axis 'Agreement within Rs 1 on 300 stratified claims (%)'; Wilson intervals; "
                 "the post hoc 11-key bar and the pass^3 bar dropped); owner s. 4 (full grid and "
                 "model names; Sonnet 5.5 effort bars kept in panel b)")
    method_style = {
        "llm_direct": {"color": WHITE, "edgecolor": INK},
        "llm_cot": {"color": LIGHT, "edgecolor": INK},
        "llm_structured": {"color": MID, "edgecolor": INK, "hatch": "...."},
        "pal": {"color": DARK, "edgecolor": INK},
    }
    beside = ctx.beside
    marker = {"marker": "D", "markersize": 3.2, "markerfacecolor": WHITE,
              "markeredgecolor": INK, "markeredgewidth": 0.7, "linestyle": "none", "zorder": 5}
    effort_rows = []
    for m in sorted(effort, key=model_sort_key):
        efforts = effort[m]
        if len(efforts) < 2:
            continue
        for e in sorted(efforts, key=lambda x: EFFORT_ORDER.index(x) if x in EFFORT_ORDER else 9):
            assert efforts[e]["n"] == 300
            other = beside.effort.get(m, {}).get(e) if beside else None
            effort_rows.append((f"{model_name(m)}, {e} effort", efforts[e], other))
    bh = 0.19
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(5.8, 7.6),
                                 gridspec_kw={"height_ratios": [len(models) * 4 * bh + 0.6,
                                                                len(effort_rows) * 0.3 + 0.3]})
    ypos = {}
    for gi, m in enumerate(models):
        centre = (len(models) - 1 - gi)
        ypos[m] = centre
        for mi, method in enumerate(METHOD_ORDER):
            y = centre + (1.5 - mi) * bh
            cell = grid.get(f"{m}|{method}")
            if cell is None:
                ax.text(1.0, y, "not run", va="center", fontsize=FONT - 1.5, style="italic")
                continue
            r, (lo, hi) = cell["rate"], cell["ci"]
            ax.barh(y, 100 * r, height=bh * 0.92, linewidth=0.5, **method_style[method])
            ax.errorbar(100 * r, y, xerr=[[100 * (r - lo)], [100 * (hi - r)]], fmt="none",
                        ecolor=INK, elinewidth=0.6, capsize=1.6, capthick=0.6)
            label = f"{100 * r:.1f}"
            if beside:
                other = beside.grid[f"{m}|{method}"]
                assert other["n"] == 300
                ax.plot([100 * other["rate"]], [y], **marker)
                label += f" ({100 * other['rate']:.1f})"
            ax.text(100 * hi + 1.0, y, label, va="center", fontsize=FONT - 2)
    ax.set_yticks([ypos[m] for m in models], [model_name(m) for m in models])
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.6, len(models) - 0.4)
    hbar_axis_to_100(ax, "Agreement within Rs 1 on 300 stratified claims (%)")
    handles = [Patch(linewidth=0.5, label=METHOD_LABEL[k], facecolor=method_style[k]["color"],
                     edgecolor=INK, hatch=method_style[k].get("hatch")) for k in METHOD_ORDER]
    leg = ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=4,
                    frameon=False, handlelength=1.6, columnspacing=1.2, borderaxespad=0.2)
    title_pad = 20
    if beside:
        ax.add_artist(leg)
        key = plt.Line2D([], [], label=f"Bars: {KEYSET_SHORT[b3.keyset]}. Marker and value in "
                                       f"brackets: {KEYSET_SHORT[beside.keyset]}", **marker)
        ax.legend(handles=[key], loc="lower left", bbox_to_anchor=(0.0, 1.075), frameon=False,
                  handlelength=1.0, borderaxespad=0.2)
        title_pad = 34
    ax.set_title("(a) Default effort, by model and method", loc="left", pad=title_pad)
    ys = list(range(len(effort_rows)))[::-1]
    for y, (_label, v, other) in zip(ys, effort_rows, strict=True):
        r, (lo, hi) = v["rate"], v["ci"]
        bx.barh(y, 100 * r, height=0.6, linewidth=0.5, **method_style["llm_direct"])
        bx.errorbar(100 * r, y, xerr=[[100 * (r - lo)], [100 * (hi - r)]], fmt="none",
                    ecolor=INK, elinewidth=0.6, capsize=1.6, capthick=0.6)
        label = f"{100 * r:.1f}"
        if other is not None:
            assert other["n"] == 300
            bx.plot([100 * other["rate"]], [y], **marker)
            label += f" ({100 * other['rate']:.1f})"
        bx.text(100 * hi + 1.0, y, label, va="center", fontsize=FONT - 2)
    bx.set_yticks(ys, [r[0] for r in effort_rows])
    hbar_axis_to_100(bx, "Agreement within Rs 1 on 300 stratified claims (%)")
    bx.set_title("(b) Direct answers, by reasoning effort", loc="left")
    fig.tight_layout(h_pad=1.2)
    not_run = [f"{model_name(c.split('|')[0])} {METHOD_LABEL[c.split('|')[1]]}"
               for c in (f"{m}|{k}" for m in models for k in METHOD_ORDER) if c not in b3.all_cells]
    if not_run:
        rec.notes.append("Not run (marked in the figure): " + ", ".join(not_run) + ".")
    save(fig, out, rec)
    return rec


def gate_file(ctx) -> tuple[Path, str]:
    if ctx.gate_file is not None:
        return ctx.gate_file, "given with --gate-file"
    default = ctx.results / "gate_interval_position_v1icu.json"
    if ctx.b3.keyset == "v3":
        found = sorted(p for p in ctx.results.glob("gate_interval_position*v3*.json"))
        if found:
            return found[0], "v3 gate study"
        note = ("NOTE: no gate_interval_position*v3*.json; Figure 7.5 uses the fixed v1 gate on the "
                "October generator (gate_interval_position_v1icu.json), the numbers the review "
                "settled on.")
        print(note)
        ctx.notes.append(note)
    v3_files = sorted(p for p in ctx.results.glob("gate_interval_position*v3*.json"))
    if v3_files and default.exists():
        same = gate_counts(default) == gate_counts(v3_files[0])
        ctx.notes.append(
            f"Figure 7.5 check: {rel(v3_files[0])} (wording order) gives "
            + ("the same counts as" if same else "DIFFERENT counts from")
            + f" {rel(default)} (summary.caught.<pct>.all and summary.payable_gt_0); the figure "
              f"uses {default.name}, the source the review settled.")
    return default, "fixed v1 gate (P2 and P2b fixes)"


def gate_counts(path: Path) -> tuple:
    d = load(path)["summary"]
    return (d["payable_gt_0"],
            tuple(sorted((p, v["all"]["caught"], v["all"]["n"]) for p, v in d["caught"].items())))


def fig_7_5(out: Path, ctx) -> Figure:
    path, why = ctx.gate_choice
    d = load(path)["summary"]
    caught = d["caught"]
    pcts = sorted(caught, key=float)
    n = d["payable_gt_0"]
    rec = Figure("7.5", "fig_7_5_gate_perturbations",
                 f"Share of perturbed payouts flagged by the two-sided gate ({n} payable claims, "
                 f"one policy template)",
                 [f"{rel(path)} -> summary.caught.<pct>.all.{{caught, n}}; summary.payable_gt_0 "
                  f"({why})"],
                 "not applicable (gate study, October generator, seed 11)",
                 "P68 (eight bars, +50% and +100% separate, y-axis capped at 100%); X1")
    fig, ax = plt.subplots(figsize=(6.0, 2.8))
    for i, p in enumerate(pcts):
        c = caught[p]["all"]
        assert c["n"] == n
        under = float(p) < 0
        share = 100 * c["caught"] / c["n"]
        ax.bar(i, share, width=0.74, color=DARK if under else LIGHT, edgecolor=INK, linewidth=0.6)
        txt = f"{c['caught']}/{c['n']}\n{share:.1f}%"
        if share > 18:
            ax.text(i, share - 2.5, txt, ha="center", va="top", fontsize=FONT - 2.2,
                    color=WHITE if under else INK, linespacing=1.2)
        else:
            ax.text(i, share + 1.5, txt, ha="center", va="bottom", fontsize=FONT - 2.2)
    split = sum(1 for p in pcts if float(p) < 0) - 0.5
    ax.axvline(split, color=INK, lw=0.6, linestyle=(0, (1, 2)))
    ax.text((split - 0.5) / 2, 1.04, "underpayments", transform=ax.get_xaxis_transform(),
            ha="center", va="bottom", fontsize=FONT - 1)
    ax.text((split + len(pcts) - 0.5) / 2, 1.04, "overpayments",
            transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=FONT - 1)
    ax.set_xticks(range(len(pcts)),
                  [("−" if float(p) < 0 else "+") + f"{abs(int(float(p)))}%" for p in pcts])
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_locator(FixedLocator([0, 20, 40, 60, 80, 100]))
    ax.set_ylabel("Perturbations flagged (%)")
    ax.set_xlabel("Perturbation applied to a correct payout")
    save(fig, out, rec)
    return rec


B4_ROWS = (
    # (arm in B4_scaled.summaries, label template); {D} is the draft model, {J} the judge model.
    ("google/deterministic_gate", "Gate ({D} drafts)"),
    ("anthropic/deterministic_gate", "Gate ({D} drafts)"),
    ("google/self_consistency", "Self-consistency ({D} drafts)"),
    ("anthropic/chain_of_verification", "Chain-of-verification ({D} drafts)"),
    ("anthropic/llm_judge@anthropic", "Judge: {J} ({D} drafts)"),
    ("anthropic/llm_judge@google", "Judge: {J} ({D} drafts)"),
    ("google/llm_judge@google", "Judge: {J} ({D} drafts)"),
)


def b4_source(ctx) -> tuple[Path, dict, str, str]:
    """Figure 7.6's values: Section 7.5 is on the gate side of the owner's split, so its reference
    answers follow the engine's order (v3, ``results/b4_rescore_v3.json``); ``--b4-keys v1`` draws
    the September summaries (``paper_tables.json``)."""
    rescore = ctx.results / "b4_rescore_v3.json"
    if ctx.b4_keys == "v3" and rescore.exists():
        arms = load(rescore)["arms"]
        summ = {arm: arms[arm]["v3"] for arm, _ in B4_ROWS}
        return (rescore, summ, "arms.<arm>.v3", "v3 (reference re-keyed by the engine's wording order; "
                "2 of 100 claims move)")
    if ctx.b4_keys == "v3":
        note = "NOTE: results/b4_rescore_v3.json not found; Figure 7.6 drawn on the September summaries."
        print(note)
        ctx.notes.append(note)
    path = ctx.results / "paper_tables.json"
    summ = {s["arm"]: s for s in load(path)["B4_scaled"]["summaries"]}
    return (path, summ, "B4_scaled.summaries[arm]",
            "v1 (September 2026 B4 run, its own reference answers)")


def fig_7_6(out: Path, ctx) -> Figure:
    path, summ, keypath, keyset = b4_source(ctx)
    rows = []
    for arm, tmpl in B4_ROWS:
        drafts, _, rest = arm.partition("/")
        judge = rest.partition("@")[2]
        label = tmpl.format(D=PROVIDER_MODEL[drafts], J=PROVIDER_MODEL.get(judge, ""))
        rows.append((label, summ[arm]))
    rec = Figure("7.6", "fig_7_6_checkers", "Effect and error rates of the verification methods",
                 [f"{rel(path)} -> {keypath}.{{exact_before, exact_after, "
                  f"miss_rate, false_alarm_rate}} for arms {', '.join(a for a, _ in B4_ROWS)} "
                  f"(drafts from runs/b4_scaled/results.json, which is gitignored)",
                  f"provider -> model: {PROVIDER_MODEL_SOURCE}"],
                 keyset,
                 "P74 (labels name the models; new bar for the Gemini 2.5 Flash-Lite judge on its "
                 "own drafts; panel b axis 'Share of drafts (%)'; both axes capped at 100%); P73 row")
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.6, 3.5), sharey=True,
                                 gridspec_kw={"width_ratios": [1, 1], "wspace": 0.16})
    ys = list(range(len(rows)))[::-1]
    h = 0.36
    for y, (_, s) in zip(ys, rows, strict=True):
        ax.barh(y + h / 2, 100 * s["exact_before"], height=h, color=LIGHT, edgecolor=INK, lw=0.5,
                label="Before" if y == ys[0] else None)
        ax.barh(y - h / 2, 100 * s["exact_after"], height=h, color=DARK, edgecolor=INK, lw=0.5,
                label="After" if y == ys[0] else None)
        bx.barh(y + h / 2, 100 * s["miss_rate"], height=h, color=WHITE, edgecolor=INK, lw=0.5,
                hatch="////", label="Missed" if y == ys[0] else None)
        bx.barh(y - h / 2, 100 * s["false_alarm_rate"], height=h, color=DARK, edgecolor=INK,
                lw=0.5, label="False alarm" if y == ys[0] else None)
    ax.set_yticks(ys, [r[0] for r in rows])
    for a, xl, title in ((ax, "Correct drafts (%)", "(a) accuracy before / after"),
                         (bx, "Share of drafts (%)", "(b) checker errors")):
        a.set_xlim(0, 100)
        a.xaxis.set_major_locator(FixedLocator([0, 25, 50, 75, 100]))
        a.set_xlabel(xl)
        a.set_title(title)
        a.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, frameon=False)
    bx.tick_params(axis="y", length=0)
    save(fig, out, rec)
    return rec


FIGURES: tuple[Callable, ...] = (fig_1_1, fig_4_1, fig_5_1, fig_5_2, fig_5_3, fig_6_1, fig_7_1,
                                 fig_7_2, fig_7_3, fig_7_4, fig_7_5, fig_7_6)
STEMS = ("fig_1_1_health_complaints", "fig_4_1_award_corpus", "fig_5_1_architecture",
         "fig_5_2_engine_stages", "fig_5_3_consistency_gate", "fig_6_1_workflow",
         "fig_7_1_worked_example_deductions", "fig_7_2_room_choice",
         "fig_7_3_prompting_methods_150", "fig_7_4_test_set_grid", "fig_7_5_gate_perturbations",
         "fig_7_6_checkers")


def expected_files() -> list[str]:
    return sorted([f"{s}.{ext}" for s in STEMS for ext in ("png", "pdf")] + ["README.md"])


# ---------------------------------------------------------------- README


def write_readme(out: Path, recs: list[Figure], ctx, requested: str, argv: list[str]) -> Path:
    inputs = {ctx.results / "review_award_lines.json", ctx.results / "review_rd.json",
              ctx.results / "paper_tables.json", ctx.results / "b3_review_grid.json",
              ctx.b3.grid_file, ctx.b3.effort_file, ctx.used_gate_file, FIG_1_1_SOURCE,
              SCENARIOS}
    if ctx.beside:
        inputs |= {ctx.beside.grid_file, ctx.beside.effort_file}
    inputs = sorted(inputs)
    prov = stamp(script=__file__, inputs=[p for p in inputs if p.exists()])
    git = prov["git"]
    lines = [
        "# Report figures (end-semester report, pages 7 to 23)",
        "",
        "Generated by `scripts/make_report_figures.py`; do not edit by hand. Every plotted value is",
        "read from the file and key named below at run time. PNG at 300 dpi and PDF, greyscale,",
        "Indian digit grouping and \"Rs\" throughout (owner, `OWNER_ANSWERS_28NOV.md` s. 4).",
        "",
        "- Command: `" + " ".join(["python scripts/make_report_figures.py", *argv]) + "`",
        f"- Key set requested: `{requested}`; key set used for keyed figures: `{ctx.b3.keyset}` "
        f"({KEYSET_TEXT[ctx.b3.keyset]})",
        "- Key set beside (markers in Figure 7.4): "
        + (f"`{ctx.beside.keyset}` ({KEYSET_TEXT[ctx.beside.keyset]})" if ctx.beside else "none"),
        f"- Stage order in Figure 5.2: key set `{ctx.stage_keys}` "
        + ("(wording order: deductible, co-payment, then the sum-insured cap; the engine's order)"
           if ctx.stage_keys == "v3" else "(cap first: sum-insured cap, deductible, co-payment)"),
        "- Split by section (owner, 28 Nov 2026): Section 7.2's model accuracy leads with v2_wait "
        "(the rules the models were given) with v3 beside it; the engine, the gate and the product "
        "use v3.",
        f"- Code: commit `{git.get('commit')}` (dirty: {git.get('dirty')}), branch `{git.get('branch')}`; "
        f"generated {prov['utc']}",
        "- Paper edits: `reports/REPORT_REVIEW_RESPONSE.md` section 2 (P03 to P74).",
        "",
    ]
    if ctx.notes:
        lines += ["## Notes from this run", ""] + [f"- {n}" for n in ctx.notes] + [""]
    lines += ["## Figures", "",
              "| Figure | Files | Title | Source file(s) and keys | Key set | Paper edits |",
              "|---|---|---|---|---|---|"]
    for r in recs:
        src = "<br>".join(f"`{s}`" if not s.startswith(("diagram", "provider")) else s
                          for s in r.sources)
        lines.append(f"| {r.number} | `{r.stem}.png`, `{r.stem}.pdf` | {r.title} | {src} | "
                     f"{r.keyset} | {r.edits} |")
    notes = [(r.number, n) for r in recs for n in r.notes]
    if notes:
        lines += ["", "## Figure notes", ""] + [f"- Figure {num}: {n}" for num, n in notes]
    lines += ["", "## Input files (SHA-256, first 16 hex digits)", ""]
    for p, meta in prov["inputs"].items():
        lines.append(f"- `{Path(p).as_posix()}`: {meta.get('sha256')} ({inr(meta.get('bytes', 0))} bytes)")
    path = out / "README.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


# ---------------------------------------------------------------- main


@dataclass
class Context:
    results: Path
    b3: B3Source
    gate_file: Path | None
    notes: list[str]
    gate_choice: tuple[Path, str] | None = None
    beside: B3Source | None = None
    stage_keys: str = DEFAULT_STAGE_KEYS
    b4_keys: str = "v3"

    @property
    def used_gate_file(self) -> Path:
        return self.gate_choice[0]


def main(argv: list[str] | None = None) -> list[Path]:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--keys", choices=KEYSETS, default=DEFAULT_KEYS,
                    help="B3 key set for the Figure 7.4 bars (default v2_wait, the owner's split; "
                         "v3 falls back to v2_wait with a note while the v3 files do not exist)")
    ap.add_argument("--beside", choices=(*KEYSETS, "none"), default=DEFAULT_BESIDE,
                    help="B3 key set drawn as a marker beside each Figure 7.4 bar (default v3; "
                         "'none' for no markers; skipped with a note if not found)")
    ap.add_argument("--b4-keys", choices=("v1", "v3"), default="v3",
                    help="reference answers for Figure 7.6 (default v3: Section 7.5 is on the gate "
                         "side of the owner's split; v1 draws the September summaries)")
    ap.add_argument("--stage-keys", choices=KEYSETS, default=DEFAULT_STAGE_KEYS,
                    help="key set whose stage order Figure 5.2 draws (default v3, the engine's "
                         "order since 28 Nov)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS)
    ap.add_argument("--grid-file", type=Path, default=None,
                    help="B3 grid file to use for the key set (schema of results/b3_review_grid.json)")
    ap.add_argument("--effort-file", type=Path, default=None,
                    help="B3 effort file (schema of results/b3_rescore_medical.json -> headline)")
    ap.add_argument("--gate-file", type=Path, default=None,
                    help="gate study file (schema of results/gate_interval_position_v1icu.json)")
    ap.add_argument("--only", default=None,
                    help="comma-separated figure numbers to draw (e.g. 7.4,7.5); the README is "
                         "written only when every figure is drawn")
    args = ap.parse_args(argv)
    argv = list(sys.argv[1:] if argv is None else argv)
    style()
    notes: list[str] = []
    b3 = resolve_keyset(args.keys, args.results_dir, args.grid_file, args.effort_file, notes)
    ctx = Context(args.results_dir, b3, args.gate_file, notes, stage_keys=args.stage_keys,
                  b4_keys=args.b4_keys)
    ctx.beside = resolve_beside(args.beside, b3, args.results_dir, notes)
    ctx.gate_choice = gate_file(ctx)
    only = set(args.only.split(",")) if args.only else None
    recs = []
    for fn in FIGURES:
        if only and fn.__name__.removeprefix("fig_").replace("_", ".") not in only:
            continue
        rec = fn(args.out, ctx)
        recs.append(rec)
        print(f"Figure {rec.number}: {rec.stem}.png / .pdf  [key set: {rec.keyset}]")
    if only:
        print(f"wrote {len(recs) * 2} files (README not rewritten: --only)")
        return [args.out / f"{r.stem}.{ext}" for r in recs for ext in ("png", "pdf")]
    readme = write_readme(args.out, recs, ctx, args.keys, argv)
    print(f"wrote {len(recs) * 2} files and {rel(readme)}")
    return [args.out / f for f in expected_files()]


if __name__ == "__main__":
    main()

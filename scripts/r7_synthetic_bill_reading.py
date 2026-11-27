"""R7: reading hospital bills — on SYNTHETIC bills only (decision D8).

No real hospital bill was obtained, and the owner decided B3 runs on
synthetic bills, clearly labelled. Every number this produces describes
synthetic images from ``bima.synth.bills``; none says anything about real
bills, which have hospital-specific layouts, handwriting, stamps and
abbreviations this generator does not produce.

Design, fixed before running:

* **Bills:** ``generate_corpus(60, seed=2026)`` — a seed no other experiment
  uses.
* **Rendering** (PIL, 1240 px wide, seeded per bill): one of three layouts —
  ``table`` (Sr / Description / Amount columns), ``grouped`` (sections by
  charge head with subtotals), ``leaders`` (description …… amount) — one of
  four Windows fonts (Arial, Times New Roman, Courier New, Calibri), Indian
  digit grouping (1,23,456.00). No "head" column: real bills do not print one.
* **Quality levels**, every bill at each: ``clean``; ``scan`` (rotation up to
  1.5°, Gaussian noise σ 8, blur 0.6, JPEG quality 40); ``poor`` (rotation up
  to 3°, σ 18, blur 1.2, JPEG 25, contrast 0.75).
* **Reader:** RapidOCR 1.4.4 (ONNX, CPU, installed under ``vendor/r7``); text
  boxes grouped into rows by vertical centre; a row's amount is its last
  ``d,ddd.dd`` token, its description the text before it.
* **Metrics per quality level** (Wilson 95% intervals, unit = bill or line):
  line-item recall (true line found with the exact amount and description
  similarity ≥ 0.8); amount precision (parsed item rows that match a true
  line); printed total read exactly; **reconciliation** (parsed item amounts
  sum to the parsed total within ₹0.50); **fully read** (every line recalled
  and reconciled).

**Post-hoc addition** (after the first bill, before any summary): the scan
level read 6 of 29 lines on bill 1, while the same image without rotation read
29 of 29, so the row grouping, not the OCR, was failing. A second reader that
undoes the tilt (median text-line slope from the OCR boxes) is reported
alongside, labelled post-hoc; the pre-registered reader stays the primary
result. OCR runs once per image; both readers group the same boxes.

    python scripts/r7_synthetic_bill_reading.py   -> results/r7_synthetic_bills.json
"""
from __future__ import annotations

import io
import json
import math
import random
import re
import sys
import time
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "vendor" / "r7"))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont  # noqa: E402

from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

N_BILLS, SEED = 60, 2026
FONTS = {"arial": "arial.ttf", "times": "times.ttf", "courier": "cour.ttf",
         "calibri": "calibri.ttf"}
LAYOUTS = ("table", "grouped", "leaders")
LEVELS = {"clean": dict(rot=0.0, sigma=0, blur=0, jpeg=None, contrast=1.0),
          "scan": dict(rot=1.5, sigma=8, blur=0.6, jpeg=40, contrast=1.0),
          "poor": dict(rot=3.0, sigma=18, blur=1.2, jpeg=25, contrast=0.75)}
AMOUNT = re.compile(r"(\d{1,3}(?:,\d{2,3})*\.\d{2})\s*\*?\s*$")
OUT_IMAGES = ROOT / "runs" / "r7"


def inr(x: Decimal) -> str:
    """Indian digit grouping: 1,23,456.00."""
    s = f"{x:.2f}"
    whole, frac = s.split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join(re.findall(r"\d{1,2}", head[::-1]))[::-1]
        whole = f"{head},{tail}"
    return f"{whole}.{frac}"


def render(bill, layout: str, font_name: str) -> Image.Image:
    font = ImageFont.truetype(str(Path("C:/Windows/Fonts") / FONTS[font_name]), 26)
    bold = ImageFont.truetype(str(Path("C:/Windows/Fonts") / FONTS[font_name]), 30)
    rows: list[tuple[str, str | None, ImageFont.FreeTypeFont]] = [
        (bill.hospital.upper(), None, bold),
        ("FINAL BILL  (synthetic)", None, font),
        (f"IPD No: {bill.claim.claim_id}   Patient: <redacted>", None, font),
        (f"Admission: {bill.claim.admission_date}   Discharge: {bill.claim.discharge_date}", None, font),
        ("", None, font)]
    lines = list(bill.claim.lines)
    if layout == "table":
        rows.append(("Sr  Description", "Amount (Rs)", font))
        for i, ln in enumerate(lines, 1):
            rows.append((f"{i:>2}  {ln.description[:44]}", inr(ln.amount), font))
    elif layout == "grouped":
        heads: dict[str, list] = {}
        for ln in lines:
            heads.setdefault(ln.head.value, []).append(ln)
        for head, members in heads.items():
            rows.append((f"{head.upper()} CHARGES", None, bold))
            for ln in members:
                rows.append((f"   {ln.description[:46]}", inr(ln.amount), font))
            rows.append(("   Subtotal", inr(sum((m.amount for m in members), Decimal(0))), font))
    else:
        for ln in lines:
            rows.append((f"{ln.description[:40]} " + "." * 12, inr(ln.amount), font))
    rows += [("", None, font), ("GROSS TOTAL", inr(bill.gross), bold)]

    height = 80 + 44 * len(rows)
    img = Image.new("L", (1240, height), 255)
    draw = ImageDraw.Draw(img)
    y = 40
    for text, amount, f in rows:
        draw.text((60, y), text, fill=0, font=f)
        if amount:
            w = draw.textlength(amount, font=f)
            draw.text((1180 - w, y), amount, fill=0, font=f)
        y += 44
    return img


def degrade(img: Image.Image, level: dict, rng: random.Random) -> Image.Image:
    if level["rot"]:
        img = img.rotate(rng.uniform(-level["rot"], level["rot"]), expand=True, fillcolor=255)
    if level["contrast"] != 1.0:
        img = ImageEnhance.Contrast(img).enhance(level["contrast"])
    if level["sigma"]:
        arr = np.asarray(img, dtype=np.float32)
        arr += np.random.default_rng(rng.randrange(2**32)).normal(0, level["sigma"], arr.shape)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if level["blur"]:
        img = img.filter(ImageFilter.GaussianBlur(level["blur"]))
    if level["jpeg"]:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=level["jpeg"])
        img = Image.open(io.BytesIO(buf.getvalue()))
    return img


def ocr_boxes(engine, img: Image.Image) -> list:
    result, _ = engine(np.asarray(img.convert("RGB")))
    return list(result or [])


def skew_angle(raw: list) -> float:
    """Median slope of the top edges of wide text boxes, in radians."""
    slopes = [math.atan2(b[1][1] - b[0][1], b[1][0] - b[0][0])
              for b, _t, _s in raw if b[1][0] - b[0][0] > 100]
    return float(np.median(slopes)) if slopes else 0.0


def ocr_rows(raw: list, deskew: bool = False) -> list[str]:
    """Group OCR boxes into rows by vertical centre.

    ``deskew=False`` is the pre-registered reader. ``deskew=True`` is the
    post-hoc reader: box centres are first rotated by minus the median
    text-line slope, so a tilted line stays one row across the page.
    """
    a = skew_angle(raw) if deskew else 0.0
    boxes = []
    for box, text, _score in raw:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        y = -cx * math.sin(a) + cy * math.cos(a)
        x = min(xs) * math.cos(a) + cy * math.sin(a)
        h = (max(ys) - min(ys)) - abs(math.sin(a)) * (max(xs) - min(xs))
        boxes.append((y, x, max(h, 10.0), text))
    boxes.sort()
    rows, current, centre = [], [], None
    for cy, x, h, text in boxes:
        if centre is None or abs(cy - centre) <= max(h * 0.6, 8):
            current.append((x, text))
            centre = cy if centre is None else (centre + cy) / 2
        else:
            rows.append(" ".join(t for _, t in sorted(current)))
            current, centre = [(x, text)], cy
    if current:
        rows.append(" ".join(t for _, t in sorted(current)))
    return rows


def _amount(text: str) -> Decimal | None:
    m = AMOUNT.search(text.replace(" ", "") if text.count(" ") < 1 else text)
    if not m:
        return None
    try:
        return Decimal(m.group(1).replace(",", ""))
    except InvalidOperation:
        return None


def score(bill, rows: list[str]) -> dict:
    parsed, total = [], None
    for row in rows:
        amt = _amount(row)
        if amt is None:
            continue
        desc = AMOUNT.sub("", row).strip(" .*")
        if re.search(r"(?i)gross\s*total", row):
            total = amt
        elif not re.search(r"(?i)subtotal", row):
            parsed.append((desc, amt))
    truth = [(ln.description, ln.amount) for ln in bill.claim.lines]
    used, recalled = set(), 0
    for desc, amt in truth:
        for j, (pd, pa) in enumerate(parsed):
            if j in used or pa != amt:
                continue
            if SequenceMatcher(None, desc.lower()[:44], re.sub(r"^\d+\s+", "", pd).lower()).ratio() >= 0.8:
                used.add(j)
                recalled += 1
                break
    reconciled = total is not None and abs(sum((a for _, a in parsed), Decimal(0)) - total) <= Decimal("0.50")
    return {"lines": len(truth), "recalled": recalled, "parsed_rows": len(parsed),
            "matched_rows": len(used), "total_exact": total == bill.gross,
            "reconciled": reconciled, "fully_read": reconciled and recalled == len(truth)}


def wilson(k: int, n: int, z: float = 1.959963984540054) -> list[float]:
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def main() -> None:
    from rapidocr_onnxruntime import RapidOCR

    engine = RapidOCR()
    bills = generate_corpus(N_BILLS, seed=SEED, version=1)
    rng = random.Random(SEED)
    OUT_IMAGES.mkdir(parents=True, exist_ok=True)
    readers = ("preregistered", "deskew_posthoc")
    per: dict[str, dict[str, list[dict]]] = {rd: {lv: [] for lv in LEVELS} for rd in readers}
    started = time.perf_counter()
    for i, bill in enumerate(bills):
        layout, font = rng.choice(LAYOUTS), rng.choice(list(FONTS))
        base = render(bill, layout, font)
        for name, level in LEVELS.items():
            img = degrade(base, level, random.Random(f"{SEED}-{i}-{name}"))
            if i < 3:
                img.save(OUT_IMAGES / f"bill{i}_{layout}_{font}_{name}.png")
            raw = ocr_boxes(engine, img)
            for rd in readers:
                s = score(bill, ocr_rows(raw, deskew=rd == "deskew_posthoc"))
                s.update(layout=layout, font=font, claim_id=bill.claim.claim_id,
                         skew_deg=round(math.degrees(skew_angle(raw)), 2))
                per[rd][name].append(s)
        print(f"  bill {i + 1}/{N_BILLS} ({layout}, {font})  "
              + "  ".join(f"{lv}: {per['preregistered'][lv][-1]['recalled']}"
                          f"|{per['deskew_posthoc'][lv][-1]['recalled']}"
                          f"/{per['preregistered'][lv][-1]['lines']}" for lv in LEVELS),
              flush=True)

    summary = {rd: summarise(per[rd]) for rd in readers}
    by_layout = {rd: {lv: {lay: {"bills": len(rs := [r for r in per[rd][lv] if r["layout"] == lay]),
                                 "fully_read": sum(r["fully_read"] for r in rs)}
                           for lay in LAYOUTS} for lv in LEVELS} for rd in readers}
    out = {"synthetic_only": True,
           "note": "Every figure is on synthetic bills (bima.synth.bills, seed 2026); "
                   "none describes real hospital bills.",
           "reader": "RapidOCR 1.4.4 (rapidocr-onnxruntime, onnxruntime 1.20.1, CPU)",
           "design": {"bills": N_BILLS, "seed": SEED, "layouts": LAYOUTS,
                      "fonts": list(FONTS), "levels": LEVELS},
           "readers": {"preregistered": "rows grouped on raw box centres (design fixed before running)",
                       "deskew_posthoc": "added after the first bill showed rotation splitting rows; "
                                         "box centres rotated by minus the median text-line slope "
                                         "before grouping. Post-hoc: report as such."},
           "summary": summary, "fully_read_by_layout": by_layout, "per_bill": per,
           "seconds": round(time.perf_counter() - started, 1)}
    write_json(ROOT / "results" / "r7_synthetic_bills.json", out, script=__file__, seed=SEED)
    print(json.dumps(summary, indent=1))


def summarise(per_level: dict[str, list[dict]]) -> dict:
    summary = {}
    for name, rows in per_level.items():
        lines = sum(r["lines"] for r in rows)
        rec = sum(r["recalled"] for r in rows)
        prow = sum(r["parsed_rows"] for r in rows)
        mrow = sum(r["matched_rows"] for r in rows)
        bills_n = len(rows)
        summary[name] = {
            "bills": bills_n,
            "line_recall": round(rec / lines, 4), "line_recall_ci": wilson(rec, lines),
            "lines": lines,
            "amount_precision": round(mrow / prow, 4) if prow else None,
            "amount_precision_ci": wilson(mrow, prow) if prow else None,
            "total_exact": sum(r["total_exact"] for r in rows),
            "total_exact_ci": wilson(sum(r["total_exact"] for r in rows), bills_n),
            "reconciled": sum(r["reconciled"] for r in rows),
            "reconciled_ci": wilson(sum(r["reconciled"] for r in rows), bills_n),
            "fully_read": sum(r["fully_read"] for r in rows),
            "fully_read_ci": wilson(sum(r["fully_read"] for r in rows), bills_n),
        }
    return summary


if __name__ == "__main__":
    main()

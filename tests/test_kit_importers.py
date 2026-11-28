"""Every human-check importer, run end to end on fake exports (never real results).

Each test writes two people's exports, marked FAKE TEST EXPORT, runs the
importer with BIMA_KIT_RESULTS pointing at a temporary folder, and checks the
numbers it writes. The exports are designed so the right answer is known.
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bima.eval.kits import FAKE_MARK

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))


def _write(path: Path, header: list[str], rows: list[list]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return path


def _run(script: str, *args, out: Path | None) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    env.pop("BIMA_KIT_RESULTS", None)
    if out is not None:
        env["BIMA_KIT_RESULTS"] = str(out)
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                          capture_output=True, text=True, env=env, cwd=ROOT)


def _kit(folder: str) -> dict:
    return json.loads((ROOT / "tools" / folder / "kit.json").read_text(encoding="utf-8"))


def test_detectors_precision_and_kappa(tmp_path):
    items = _kit("b8_detectors")["items"]
    # Person 1 says "yes" to everything; person 2 agrees except on every 5th item.
    a = _write(tmp_path / "a.csv", ["item_id", "answer", "note"],
               [[x["id"], "yes", FAKE_MARK] for x in items])
    b = _write(tmp_path / "b.csv", ["item_id", "answer", "note"],
               [[x["id"], "no" if i % 5 == 0 else "yes", FAKE_MARK] for i, x in enumerate(items)])
    r = _run("import_b8_kits.py", "detectors", a, b, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b8_detectors.json").read_text(encoding="utf-8"))
    assert res["fake_input"] is True and "D3/D4" in res["replaces"]
    for d, v in res.items():
        if d.startswith("D"):
            assert v["precision"] == 1.0          # every agreed answer is "yes"
            assert v["agreed"] == v["n"] - sum(1 for i, x in enumerate(items)
                                               if x["detector"] == d and i % 5 == 0)


@pytest.mark.parametrize("kit,folder", [("relevance", "b8_relevance"),
                                        ("relevance_short", "b8_relevance_short")])
def test_relevance_ndcg_is_one_when_every_pooled_award_is_relevant(tmp_path, kit, folder):
    queries = _kit(folder)["queries"]
    ids = [f"{q['qid']}|{a}" for q in queries for a in q["pool"]]
    a = _write(tmp_path / "a.csv", ["item_id", "answer", "note"], [[i, "2", FAKE_MARK] for i in ids])
    b = _write(tmp_path / "b.csv", ["item_id", "answer", "note"], [[i, "2", FAKE_MARK] for i in ids])
    r = _run("import_b8_kits.py", kit, a, b, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / f"b8_{kit}.json").read_text(encoding="utf-8"))
    assert res["n"] == len(ids)
    for v in res["retrievers"].values():
        assert v["ndcg@10"] == 1.0


def test_a_fake_export_never_lands_in_results(tmp_path):
    items = _kit("b8_detectors")["items"]
    a = _write(tmp_path / "a.csv", ["item_id", "answer", "note"],
               [[x["id"], "yes", FAKE_MARK] for x in items])
    before = (ROOT / "results" / "b8_detectors.json").exists()
    r = _run("import_b8_kits.py", "detectors", a, a, out=None)
    assert r.returncode != 0 and "fake" in (r.stderr + r.stdout).lower()
    assert (ROOT / "results" / "b8_detectors.json").exists() == before


@pytest.mark.skipif(not (DATA / "data" / "processed" / "a3_entailment_v3" / "test.jsonl").exists(),
                    reason="A3 v3 data not in this checkout (set BIMA_DATA_ROOT)")
def test_a3_label_error_rate(tmp_path):
    gold = {r["example_id"]: r["label"] for r in map(
        json.loads, (DATA / "data" / "processed" / "a3_entailment_v3" / "test.jsonl").open(encoding="utf-8"))}
    items = _kit("b8_a3_labels")["items"]
    # Both people agree with the dataset except on the first 10 items, where both say otherwise.
    other = {"ENTAILED": "CONTRADICTED", "CONTRADICTED": "NOT_MENTIONED", "NOT_MENTIONED": "ENTAILED"}
    rows = [[x["id"], other[gold[x["id"]]] if i < 10 else gold[x["id"]], FAKE_MARK]
            for i, x in enumerate(items)]
    a = _write(tmp_path / "a.csv", ["item_id", "answer", "note"], rows)
    b = _write(tmp_path / "b.csv", ["item_id", "answer", "note"], rows)
    r = _run("import_b8_kits.py", "a3", a, b, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b8_a3.json").read_text(encoding="utf-8"))
    assert res["kappa"] == 1.0 and res["dataset_label_errors"] == 10
    assert res["label_error_rate"] == round(10 / len(items), 4)


def test_handcalc_agreement_with_the_engine(tmp_path):
    kit = _kit("handcalc")
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    ids = kit["claim_ids"]
    good = [[i, test[i]["payable"], "10", FAKE_MARK] for i in ids]
    off = [[i, str(float(test[i]["payable"]) + (500 if k < 4 else 0)), "12", FAKE_MARK]
           for k, i in enumerate(ids)]
    header = ["claim_id", "final_payable_rupees", "minutes", "notes"]
    a = _write(tmp_path / "alice.csv", header, good)
    b = _write(tmp_path / "bob.csv", header, off)
    r = _run("import_handcalc.py", a, b, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b3_handcalc.json").read_text(encoding="utf-8"))
    assert res["checkers"]["alice"]["agree_with_engine"] == len(ids)
    assert res["checkers"]["bob"]["agree_with_engine"] == len(ids) - 4
    assert len(res["disagreements"]) == 4 and res["fake_input"] is True
    assert (tmp_path / "out" / "B3_handcalc.md").exists()


def test_handcalc_two_readers_list_person_v_person_and_minutes_not_recorded(tmp_path):
    """C3 with two people (lead prompt L2): each v. the engine, the two v. each
    other, every disagreement listed, and blank minutes reported as not
    recorded, never filled in from the kit's printed estimates."""
    kit = _kit("handcalc")
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    ids = kit["claim_ids"]
    header = ["claim_id", "final_payable_rupees", "minutes", "repudiated", "notes"]
    a = _write(tmp_path / "results_alice.csv", header,
               [[i, test[i]["payable"], "", "no", FAKE_MARK] for i in ids])
    # Bob is off by Rs 300 on the first two claims and by 40 paise on the third.
    bump = {0: 300, 1: 300, 2: 0.40}
    b = _write(tmp_path / "results_bob.csv", header,
               [[i, f"{float(test[i]['payable']) + bump.get(k, 0):.2f}", "", "no", FAKE_MARK]
                for k, i in enumerate(ids)])
    r = _run("import_handcalc.py", a, b, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b3_handcalc.json").read_text(encoding="utf-8"))
    assert set(res["checkers"]) == {"alice", "bob"}       # "results_" prefix dropped
    assert res["checkers"]["alice"]["agree_with_engine"] == len(ids)
    assert res["checkers"]["bob"]["agree_with_engine"] == len(ids) - 2
    assert res["checkers"]["bob"]["ci"] is not None
    assert res["checker_agreement"]["n"] == len(ids)
    assert res["checker_agreement"]["agree"] == len(ids) - 2
    assert res["checker_agreement"]["ci"] is not None
    pvp = res["person_v_person"]
    assert [d["claim_id"] for d in pvp] == ids[:2]
    assert {"alice", "bob", "engine", "stages"} <= set(pvp[0])
    assert [d["claim_id"] for d in res["disagreements"]] == ids[:2]
    for c in res["checkers"].values():
        assert c["minutes"] == "not recorded" and c["median_minutes"] is None
    raw = (tmp_path / "out" / "B3_handcalc.md").read_bytes().decode("utf-8")
    assert "not recorded" in raw and "alice" in raw.lower() and "bob" in raw.lower()
    assert "\r\n" not in raw


@pytest.mark.skipif(not (ROOT / "runs" / "b6" / "full" / "claude.jsonl").exists(),
                    reason="B6 pre-labels (runs/, gitignored) not in this checkout")
def test_term_review_kappa_and_open_disagreements(tmp_path):
    sys.path.insert(0, str(ROOT / "src"))
    from bima.models.term_prelabel import FLAGS
    flags = FLAGS + ["not_a_clause"]
    items = json.loads((ROOT / "tools" / "term_review" / "gold_sample.json").read_text("utf-8"))["items"]
    header = ["text_id", *flags, "note"]
    rows_a = [[x["text_id"], *[1 if f == flags[0] and k % 2 else 0 for f in flags], FAKE_MARK]
              for k, x in enumerate(items)]
    rows_b = [list(r) for r in rows_a]
    rows_b[0][1] = 1 - rows_b[0][1]                       # one disagreement on the first flag
    a = _write(tmp_path / "owner.csv", header, rows_a)
    b = _write(tmp_path / "second.csv", header, rows_b)
    r = _run("import_term_review.py", a, b, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b6_gold.json").read_text(encoding="utf-8"))
    assert res["labelled_by_both"] == len(items) and len(res["disagreements"]) == 1
    assert res["fake_input"] is True
    assert (tmp_path / "out" / "gold.json").exists()
    assert not (ROOT / "data" / "benchmarks" / "b6" / "gold.json").exists() or \
        FAKE_MARK not in (ROOT / "data" / "benchmarks" / "b6" / "gold.json").read_text("utf-8")


def test_r6_review_audit_rate_and_owner_answers_override(tmp_path):
    comp = json.loads((ROOT / "results" / "r6_compare.json").read_text(encoding="utf-8"))
    items = [c for c in comp["cells"] if c.get("review")]
    audit = [c for c in items if c["review"] == "audit"]
    rows = []
    for c in items:
        if c["review"] == "audit":
            wrong = c["id"] in {audit[0]["id"], audit[1]["id"]}
            rows.append([c["id"], c["policy"], c["field"], "not_stated" if wrong else "both",
                         "" if wrong else c["a"]["raw"], FAKE_MARK])
        else:
            rows.append([c["id"], c["policy"], c["field"], "not_stated", "", FAKE_MARK])
    f = _write(tmp_path / "r6_review_fake.csv", ["item_id", "policy", "field", "answer", "value", "note"], rows)
    assert _run("import_r6_review.py", f, out=None).returncode != 0      # fakes never reach results/
    r = _run("import_r6_review.py", f, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "r6_review.json").read_text(encoding="utf-8"))
    assert res["fake_input"] is True and "R6" in res["replaces"]
    assert res["audit"]["judged"] == len(audit) and res["audit"]["not_confirmed"] == 2
    assert res["coverage"]["answered"] == len(items)
    # every reviewed disagreement is now "not stated"; nothing is left undecided
    assert res["silver_after_review"].get("undecided", 0) == 0


def test_r6_review_writes_per_field_silver_and_report(tmp_path):
    """C1: the reviewed silver value of every cell, a per-field summary and a
    report next to the JSON (fakes go to the scratch folder, never reports/)."""
    comp = json.loads((ROOT / "results" / "r6_compare.json").read_text(encoding="utf-8"))
    items = [c for c in comp["cells"] if c.get("review")]
    rows = [[c["id"], c["policy"], c["field"], "both" if c["review"] == "audit" else "not_stated",
             c["a"]["raw"] if c["review"] == "audit" else "", FAKE_MARK] for c in items]
    f = _write(tmp_path / "r6_review_fake.csv", ["item_id", "policy", "field", "answer", "value", "note"], rows)
    r = _run("import_r6_review.py", f, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "r6_review.json").read_text(encoding="utf-8"))
    pf = res["per_field_silver"]
    assert sum(sum(v.values()) for v in pf["all25"].values()) == len(comp["cells"])
    with (tmp_path / "out" / "r6_silver_reviewed.csv").open(encoding="utf-8", newline="") as fh:
        silver = list(csv.DictReader(fh))
    assert len(silver) == len(comp["cells"])
    assert {"policy", "field", "silver", "value", "source"} <= set(silver[0])
    assert (tmp_path / "out" / "R6_review.md").exists()


def test_handcalc_flags_the_four_ambulance_rule_claims(tmp_path):
    """Owner, 27 Nov: four claims would get a different engine payable under the
    ambulance rule (L8b); they are flagged, not re-keyed. Agreement is reported
    on all 40 against the frozen key and on the 36 without them."""
    kit = _kit("handcalc")
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    ids = kit["claim_ids"]
    header = ["claim_id", "final_payable_rupees", "minutes", "repudiated", "notes"]
    a = _write(tmp_path / "results_alice.csv", header,
               [[i, test[i]["payable"], "", "no", FAKE_MARK] for i in ids])
    r = _run("import_handcalc.py", a, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b3_handcalc.json").read_text(encoding="utf-8"))
    flagged = {d["claim_id"] for d in res["ambulance_rule_ambiguity"]}
    assert flagged == {"B3-20261111-00093", "B3-20261111-00199",
                       "B3-20261111-00214", "B3-20261111-00626"}
    assert all(d["label"] == "ambulance-rule ambiguity" for d in res["ambulance_rule_ambiguity"])
    assert all("ambulance_line" in d and "alice" in d["treatment"] for d in res["ambulance_rule_ambiguity"])
    c = res["checkers"]["alice"]
    assert c["agree_with_engine"] == 40 and c["without_flagged"]["n"] == 36
    assert c["without_flagged"]["agree"] == 36
    assert "ambulance-rule ambiguity" in (tmp_path / "out" / "B3_handcalc.md").read_text(encoding="utf-8")


def test_handcalc_adjudication_confirm_and_differ(tmp_path):
    """C3 adjudication (28 Nov 2026): 'confirm' keeps the engine's figure, 'differ'
    takes the payable both notes state; the engine is then scored against the
    adjudicated answer, beside each person's submitted figure."""
    kit = _kit("handcalc")
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    ids = kit["claim_ids"]
    header = ["claim_id", "final_payable_rupees", "minutes", "repudiated", "notes"]
    rows = [[i, test[i]["payable"], "", "no", FAKE_MARK] for i in ids]
    a = _write(tmp_path / "results_alice.csv", header, rows)
    b = _write(tmp_path / "results_bob.csv", header, rows)
    keep, change = ids[0], ids[1]
    adj = tmp_path / "adj.json"
    adj.write_text(json.dumps({"source": FAKE_MARK, "c3": {
        keep: {"verdict": "confirm", "note": "Alice: The sheet says so. More. Bob: Agreed here. More."},
        change: {"verdict": "differ",
                 "note": "Alice: Read it as listed. So payable 0.00, not the key. "
                         "Bob: Same reading. Then the payable is 0.00."}}}), encoding="utf-8")
    r = _run("import_handcalc.py", a, b, "--adjudication", adj, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b3_handcalc.json").read_text(encoding="utf-8"))
    assert res["checkers"]["alice"]["agree_with_engine"] == len(ids)    # submitted figures unchanged
    ad = res["adjudication"]
    assert ad["counts"] == {"confirm": 1, "differ": 1}
    assert ad["verdicts"][change]["adjudicated"] == "0.00"
    assert ad["verdicts"][keep]["quote"] == {"alice": "The sheet says so.", "bob": "Agreed here."}
    e = ad["engine_v_adjudicated"]
    assert (e["n"], e["agree"], e["differ"]) == (len(ids), len(ids) - 1, [change])
    md = (tmp_path / "out" / "B3_handcalc.md").read_text(encoding="utf-8")
    assert "## Adjudication" in md and f"engine agrees with the adjudicated answer on {len(ids) - 1}" in md
    # the two notes must state the same payable for a 'differ'
    bad = json.loads(adj.read_text(encoding="utf-8"))
    bad["c3"][change]["note"] = "Alice: So payable 0.00. Bob: So payable 10.00."
    adj.write_text(json.dumps(bad), encoding="utf-8")
    assert _run("import_handcalc.py", a, b, "--adjudication", adj, out=tmp_path / "out").returncode != 0


def test_handcalc_scores_the_engine_on_the_v2_keys_too(tmp_path):
    """Owner decision 28 Nov 2026: the frozen key (v1) stays as superseded, and the
    engine is also scored on the medical keys (data/benchmarks/b3/keys_v2.json),
    waiting period only and both. A person who wrote the frozen key on a claim
    that moves disagrees with the v2 key; a note that states the v2 figure says so."""
    kit = _kit("handcalc")
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    keys = json.loads((ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json")
                      .read_text(encoding="utf-8"))["keys"]["test"]
    ids = kit["claim_ids"]
    wait_moved = [i for i in ids if keys[i]["v2_wait"] != keys[i]["v1"]]
    both_moved = [i for i in ids if keys[i]["v2_both"] != keys[i]["v1"]]
    assert wait_moved and set(wait_moved) < set(both_moved)
    header = ["claim_id", "final_payable_rupees", "minutes", "repudiated", "notes"]
    rows = [[i, test[i]["payable"], "", "no", FAKE_MARK] for i in ids]
    a = _write(tmp_path / "results_alice.csv", header, rows)
    sub = next(i for i in both_moved if i not in wait_moved)
    figure = f"{float(keys[sub]['v2_both']):,.2f}"
    adj = tmp_path / "adj.json"
    adj.write_text(json.dumps({"source": FAKE_MARK, "c3": {
        sub: {"verdict": "confirm", "note": f"Alice: Keyword, as the sheet says. Medically {figure}."},
        **{w: {"verdict": "differ", "note": "Alice: Listed as a disease. So payable 0.00."}
           for w in wait_moved}}}), encoding="utf-8")
    r = _run("import_handcalc.py", a, "--adjudication", adj, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b3_handcalc.json").read_text(encoding="utf-8"))
    v2 = res["v2"]
    assert v2["keys"]["file"] == "data/benchmarks/b3/keys_v2.json"
    assert v2["v2_wait"]["checkers"]["alice"]["agree"] == len(ids) - len(wait_moved)
    assert v2["v2_wait"]["engine_v_adjudicated"]["agree"] == len(ids)
    e = v2["v2_both"]["engine_v_adjudicated"]
    assert e["agree"] == len(ids) - 1 and [d["claim_id"] for d in e["differ"]] == [sub]
    assert e["differ"][0]["notes_state_v2_figure"] == {"alice": True}
    md = (tmp_path / "out" / "B3_handcalc.md").read_text(encoding="utf-8")
    assert "## Medical match (owner decision, 28 Nov 2026)" in md and "superseded" in md


def test_handcalc_owner_confirms_the_medical_figure_for_one_reading(tmp_path):
    """RUN_NEXT_28NOV item 1: a claim the two people confirmed under the keyword
    sub-limit is confirmed at the medical figure for the v2_both reading only,
    when both notes already give that figure. The page verdict stays for v1."""
    kit = _kit("handcalc")
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    keys = json.loads((ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json")
                      .read_text(encoding="utf-8"))["keys"]["test"]
    ids = kit["claim_ids"]
    wait_moved = [i for i in ids if keys[i]["v2_wait"] != keys[i]["v1"]]
    sub = next(i for i in ids if keys[i]["v2_both"] != keys[i]["v1"] and i not in wait_moved)
    figure = f"{float(keys[sub]['v2_both']):,.2f}"
    header = ["claim_id", "final_payable_rupees", "minutes", "repudiated", "notes"]
    rows = [[i, test[i]["payable"], "", "no", FAKE_MARK] for i in ids]
    a = _write(tmp_path / "results_alice.csv", header, rows)
    b = _write(tmp_path / "results_bob.csv", header, rows)
    rule = "Settled: the sheet's disease keywords mean the disease."

    def write_adj(payable: str, bob_note: str) -> Path:
        adj = tmp_path / "adj.json"
        adj.write_text(json.dumps({"source": FAKE_MARK, "c3": {
            sub: {"verdict": "confirm",
                  "note": f"Alice: Keyword, as the sheet says. Medically {figure}. Bob: {bob_note}"},
            **{w: {"verdict": "differ", "note": "Alice: Listed. So payable 0.00. "
                                                "Bob: Listed. So payable 0.00."}
               for w in wait_moved}},
            "c3_medical": {"source": FAKE_MARK, sub: {
                "reading": "v2_both", "payable": payable, "basis": "both notes give it",
                "rule": rule}}}), encoding="utf-8")
        return adj

    adj = write_adj(keys[sub]["v2_both"], f"Word test. If it applied, {figure}.")
    r = _run("import_handcalc.py", a, b, "--adjudication", adj, out=tmp_path / "out")
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "out" / "b3_handcalc.json").read_text(encoding="utf-8"))
    ad = res["adjudication"]
    assert ad["answers"][sub] == f"{float(test[sub]['payable']):.2f}"     # v1: the page verdict
    assert ad["medical_confirmations"][sub]["payable"] == keys[sub]["v2_both"]
    e = res["v2"]["v2_both"]["engine_v_adjudicated"]
    assert (e["agree"], e["n"], e["differ"]) == (len(ids), len(ids), [])
    assert [c["claim_id"] for c in e["confirmed"]] == [sub]
    assert res["v2"]["v2_wait"]["engine_v_adjudicated"]["agree"] == len(ids)
    md = (tmp_path / "out" / "B3_handcalc.md").read_text(encoding="utf-8")
    assert "confirmed at" in md and rule in md and "Listed for the two authors" not in md
    # the confirmed figure must be the v2 key, and both notes must state it
    adj = write_adj("1.00", f"Word test. If it applied, {figure}.")
    assert _run("import_handcalc.py", a, b, "--adjudication", adj,
                out=tmp_path / "out").returncode != 0
    adj = write_adj(keys[sub]["v2_both"], "Word test, nothing more.")
    assert _run("import_handcalc.py", a, b, "--adjudication", adj,
                out=tmp_path / "out").returncode != 0

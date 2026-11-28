"""Revert-verify every silent bug: put it back, confirm the suite catches it.

A regression test that has only ever been seen passing proves nothing. Every
bug this project has hit was silent — it raised nothing and returned a
plausible number — so the suite was green while each one was live, and a test
written afterwards is an assertion about the past until something demonstrates
it would have failed.

For each bug, this reintroduces the original defect in the production
source, runs the tests that are supposed to notice, and restores the file. A
bug is VERIFIED only when its tests fail with it reintroduced.

    python scripts/verify_silent_bugs.py

Exits non-zero if any bug is not caught, or if the suite is not green before
and after. Source files are restored in a ``finally`` block, so an interrupted
run leaves the tree as it found it.

Adding a bug to the table is the price of claiming it is fixed.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: (label, file, the current correct text, the original bug, tests that must fail)
REVERTS = [
    (
        "1. B2 accuracy 0.917 — a single held-out split of four documents",
        "src/bima/models/outcome_prediction.py",
        "    return list(GroupKFold(n_splits=max(min(n_splits, n_docs), 2))\n"
        "                .split(np.zeros(len(y)), y, groups))",
        "    docs = sorted(set(groups.tolist()))\n"
        "    test_docs = set(docs[: max(len(docs) // 5, 1)])\n"
        "    mask = np.array([g in test_docs for g in groups])\n"
        "    return [(np.where(~mask)[0], np.where(mask)[0])]",
        "tests/test_experiment_protocol.py -k fold",
    ),
    (
        "2. B2 calibration ECE 0.0000 — isotonic fitted on its own eval set",
        "src/bima/models/outcome_prediction.py",
        "    tr_groups = groups[tr_idx]\n"
        "    docs = sorted(set(tr_groups.tolist()))",
        "    return tr_idx, tr_idx  # the bug: calibrate on the scored rows\n"
        "    tr_groups = groups[tr_idx]\n"
        "    docs = sorted(set(tr_groups.tolist()))",
        "tests/test_experiment_protocol.py -k calibrat",
    ),
    (
        "3. B2 majority baseline 0.812 — inverted, predicting the minority",
        "src/bima/models/outcome_prediction.py",
        "    return float(y_train.mean() >= 0.5)",
        "    p = float(y_train.mean())\n"
        "    return float(max(p, 1 - p) >= 0.5)",
        "tests/test_experiment_protocol.py -k baseline",
    ),
    (
        "4. B1 nDCG 0.72 — a proxy marking 52.7% of the corpus relevant",
        "src/bima/models/retrieval.py",
        "    if query.grounds == doc.grounds:\n"
        "        return 2\n"
        "    overlap = len(query.grounds & doc.grounds) / len(query.grounds | doc.grounds)\n"
        "    return 1 if overlap >= JACCARD_THRESHOLD else 0",
        "    return 1 if query.grounds & doc.grounds else 0",
        "tests/test_experiment_protocol.py -k ground",
    ),
    (
        "5. A3 ladder ordering — reported from inside its own seed variance",
        "src/bima/eval/metrics.py",
        "    repeated = {k: list(v) for k, v in scores_by_model.items() if len(v) > 1}",
        "    repeated = {k: list(v) for k, v in scores_by_model.items()}",
        "tests/test_experiment_protocol.py -k separat",
    ),
    (
        "6. UIN empty across 3,499 documents — \\b defeated by %20",
        "src/bima/acquisition/insurer_crawler.py",
        "    decoded = unquote(full)\n    uin = UIN_PAT.search(decoded.upper())",
        "    decoded = unquote(full)\n    uin = UIN_PAT.search(full.upper())",
        "tests/test_acquisition_naming.py -k uin",
    ),
    (
        "7. CIS haul 97 instead of 269 — \\b defeated by an underscore",
        "src/bima/acquisition/insurer_crawler.py",
        r'r"(?<![A-Za-z])cis(?![A-Za-z])|customer[\s_%-]*information[\s_%-]*sheet", re.I',
        r'r"\bcis\b|customer[\s_%-]*information[\s_%-]*sheet", re.I',
        "tests/test_acquisition_naming.py -k classification",
    ),
    (
        "8. A 190-char filename aborting a 2,528-file download at file 2,387",
        "src/bima/acquisition/download.py",
        "    if len(name) <= MAX_NAME_CHARS:",
        "    if True:",
        "tests/test_download_naming.py",
    ),
    (
        "9. Scanner-probe URLs corrupting 44,162 manifest rows to 28,308",
        "scripts/harvest_insurer_docs_wayback.py",
        "    if len(url) > 500:\n        return False\n    return not JUNK_URL.search(url)",
        "    return True",
        "tests/test_harvest_merge.py -k scanner",
    ),
    (
        "10. Zero-for-unknown sum insured — over-deducting on 87% of real specs",
        "src/bima/schemas/policy_spec.py",
        "            if sum_insured is None:\n                return None",
        "            if sum_insured is None:\n                sum_insured = Decimal(0)",
        "tests/test_claims_engine.py -k sum_insured",
    ),
    (
        "20. DEFINED_TERM could not read multi-level numbering, so 17 of "
        "93 wordings extracted 0 definitions and counted every term undefined",
        "src/bima/parsing/dispute_signals.py",
        '    (?:\\d+(?:\\.\\d+)*[.)]?\\s*|\\([a-z0-9]+\\)\\s*|[-•]\\s*)?',
        '    (?:\\d+[.)]\\s*|\\([a-z0-9]+\\)\\s*|[-•]\\s*)?',
        "tests/test_dispute_signals.py -k multi_level",
    ),
    (
        "18. build() made one example set per award ROW, and 2,622 of the "
        "5,930 life rows are exact duplicates: a 738-row test set held 294",
        "src/bima/eval/entailment.py",
        "        if award_id in seen:",
        "        if False:  # the bug: one example set per row, not per award",
        "tests/test_entailment_dedup.py -k duplicated_award_row",
    ),
    (
        "19. The negative sampler stepped by 7 modulo the unpleaded count, "
        "so with exactly 7 left both negatives were the same ground",
        "src/bima/eval/entailment.py",
        '        for j in order[:negatives_per_award]:\n            out.append(make(unpleaded[j], Label.NOT_MENTIONED.value))',
        '        for i in range(min(negatives_per_award, len(unpleaded))):\n            out.append(make(unpleaded[(seed + i * 7) % len(unpleaded)],\n                            Label.NOT_MENTIONED.value))',
        "tests/test_entailment_dedup.py -k negatives_are_distinct",
    ),
    (
        "17. The guided probe kept calling for half an hour after the account "
        "ran out of credit, silently reporting n=82 of 120 with no reason",
        "scripts/run_contamination.py",
        "                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:",
        "                if False:  # the bug: nothing stops a dead leg",
        "tests/test_run_paths.py -k abandons_a_leg",
    ),
    (
        "16. run_contamination.py --recency rewrote the whole results file "
        "and deleted the guided-completion probe it did not run",
        "scripts/run_contamination.py",
        "    merge_json(OUT, out, script=__file__, seed=SEED,",
        "    write_json(OUT, out, script=__file__, seed=SEED,",
        "tests/test_run_paths.py -k contamination_runner_merges",
    ),
    (
        "15. Two differently-configured A1 runs wrote to one results.json; "
        "the second destroyed the first with no error",
        "scripts/run_a1_scaled.py",
        '''    stem = (f"n{args.claims}_r{args.repeats}_v{variants}_"
            + "-".join(sorted(targets)))''',
        '''    stem = "results"  # the bug: every run shares one path''',
        "tests/test_run_paths.py -k naming_rule_in_the_runner",
    ),
    (
        "14. 238 month-wise award PDFs (5 GB, 2018-2023) parsed to one award "
        "— the splitter only knew the bound-book layout",
        "src/bima/parsing/award_parser.py",
        """    for match in PROCEEDINGS_HEADER.finditer(text):""",
        """    for match in []:  # the bug: the 2017-Rules layout is invisible""",
        "tests/test_award_parser.py -k rules_2017_award_is_recognised",
    ),
    (
        "13. The verification gate was blind to under-payment at every "
        "magnitude — upper bounds only, 0 of 704 perturbed claims caught",
        "src/bima/eval/gate.py",
        """        if candidate < p_lo - _tol(p_lo):
            res.violations.append(
                f"payable {candidate:,.2f} is below {p_lo:,.2f}, the least the "
                f"policy can pay even with every deduction at its maximum")""",
        """        if False:  # the bug: no lower bound, so under-payment is invisible
            res.violations.append("unreachable")""",
        "tests/test_gate.py -k under_payment",
    ),
    (
        "12. A1 reported 144 calls and $0.06 for a run of 432 costing $0.70 "
        "— the last provider's usage kept instead of the sum",
        "src/bima/models/llm.py",
        """        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.calls += other.calls
        self.failures += other.failures
        self.cost_usd += other.cost_usd""",
        """        self.prompt_tokens = other.prompt_tokens
        self.completion_tokens = other.completion_tokens
        self.calls = other.calls
        self.failures = other.failures
        self.cost_usd = other.cost_usd""",
        "tests/test_llm_extraction.py -k usage",
    ),
    (
        "11. 76 specs written into 71 files — truncated stems colliding",
        "scripts/bind_policy_schedules.py",
        '    digest = hashlib.sha256(stem.encode()).hexdigest()[:8]\n'
        '    return f"{stem[:60]}__{digest}{suffix}.json"',
        '    return f"{stem[:60]}{suffix}.json"',
        "tests/test_acquisition_naming.py -k sixty",
    ),
    (
        "21. merge_paper_tables.py read Phase 2 from its own output, so a "
        "second run wrote the B2/A3/B1 tables as {}",
        "scripts/merge_paper_tables.py",
        "    tables = load(results / PHASE2) or {}",
        '    tables = load(results / "paper_tables.json") or {}',
        "tests/test_paper_tables.py",
    ),
    (
        "28. The engine never read PolicySpec.exclusions (A0, Nov): a policy that "
        "excludes maternity paid a maternity claim in full",
        "src/bima/engine/claims.py",
        "    hits, _ = find_exclusions(spec, claim)\n"
        "    grounds.extend(hit.ground for hit in hits)\n"
        "    return grounds",
        "    return grounds",
        "tests/test_engine_exclusions.py -k repudiates",
    ),
    (
        "30. The scorecard counted the characters of JSON-encoded denial grounds "
        "(awards_recent.jsonl): cards showed '[' and ']' as most-cited grounds",
        "src/bima/scorecard/awards.py",
        "        grounds = Counter(g for r in rows for g in grounds_of(r))",
        '        grounds = Counter(g for r in rows for g in (r.get("denial_grounds") or []))',
        "tests/test_scorecard_awards.py -k json_string",
    ),
    (
        "22. Runners wrote results only at the end; A1 never wrote per-claim rows, "
        "so an interruption lost every finished cell",
        "scripts/run_a1_scaled.py",
        '    with path.open("a", encoding="utf-8") as fh:\n'
        "        for r in rows:\n"
        '            fh.write(json.dumps({"arm": label, **r.__dict__}, default=str) + "\\n")',
        "    return None  # the bug: rows held in memory and written only at the end",
        "tests/test_a1_runner_rows.py",
    ),
    (
        "23. Calls stopped by a run's --budget were scored as unparsed "
        "(R5 PAL v4: 39% exact, 54% unparsed)",
        "scripts/run_a1_scaled.py",
        '    unsent = sum(1 for r in rows if (r.error or "").startswith("stopped: budget"))',
        "    unsent = 0  # the bug: budget-stopped calls pass as unparsed",
        "tests/test_a1_runner_unsent.py",
    ),
    (
        "24. Two disclosure blocks on one page shared a period label, so year-to-date "
        "and quarter figures could not be told apart",
        "src/bima/scorecard/disclosures.py",
        '            if v["form"] == form and v["line"] == "Health" and v.get("unit") == "count"\n'
        '            and v.get("period_basis") != "ambiguous"}',
        '            if v["form"] == form and v["line"] == "Health" and v.get("unit") == "count"}',
        "tests/test_scorecard_disclosures.py -k ambiguous",
    ),
    (
        "25. The scorecard said cashless approval time is 'not published by IRDAI or "
        "insurers'; no source says so",
        "scripts/build_scorecard.py",
        '            "status": "not found in the NL forms or other disclosures read; no official "\n'
        '                      "statement found that it is unpublished",',
        '            "status": "not published by IRDAI or insurers",',
        "tests/test_scorecard_gaps.py -k cashless",
    ),
    (
        "26. dedupe_awards.py read a missing stamp as a fresh parse and moved its own "
        "output over the kept original awards (14 Oct)",
        "scripts/dedupe_awards.py",
        '        sys.exit(f"{kept.name} exists but {STAMP.name} does not: cannot tell whether "\n'
        "                 f\"{name} is a fresh parse or this script's output. "
        'Refusing to move anything.")',
        "        current.replace(kept)  # the bug: no stamp read as a fresh parse\n"
        "        return kept",
        "tests/test_dedupe_awards.py -k missing_stamp",
    ),
    (
        "27. An A3 prompted arm cut short by its budget share was scored on the examples "
        "it reached (165 of 351: 0.704, full arm 0.828)",
        "scripts/analyse_a3_v2.py",
        '            if r["n"] == n_test:\n'
        '                prompted[r["arm"]] = r',
        "            if True:  # the bug: an arm cut short by its budget counts\n"
        '                prompted[r["arm"]] = r',
        "tests/test_a3_v2_complete_arms.py",
    ),
    (
        "29. Backspace bytes in TRAVEL_TERMS: 'travel' and 'trip' never matched, so "
        "3 travel documents parsed as health specs",
        "src/bima/parsing/wording_spec.py",
        'TRAVEL_TERMS = re.compile(r"(?i)\\btravel|\\btrip\\b|overseas|passport|baggage")',
        'TRAVEL_TERMS = re.compile(r"(?i)\x08travel|\x08trip\x08|overseas|passport|baggage")',
        "tests/test_no_control_bytes.py -k wording_spec",
    ),
    (
        "31. The gate gave an ICU stay billed on the room head no room excess, so "
        "it flagged the engine's own payout on the demo claim icu_high_value once "
        "the wording order removed the sum-insured cap that hid it (AV3, 28 Nov)",
        "src/bima/eval/gate.py",
        "                        and ln.head in (ChargeHead.ROOM, ChargeHead.ICU)),",
        "                        and ln.head is (ChargeHead.ICU if claim.icu_days > 0 "
        "else ChargeHead.ROOM)),",
        "tests/test_gate_icu_on_room_head.py",
    ),
]


def run_tests(selector: str) -> tuple[bool, str]:
    cmd = [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"]
    cmd += selector.split()
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    tail = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
    return proc.returncode == 0, (tail[-1] if tail else "no output")


def main() -> None:
    print(f"root: {ROOT}\n")
    print("Baseline — every test must pass before any bug is put back.")
    ok, line = run_tests("tests/")
    print(f"  {'PASS' if ok else 'FAIL'}  {line}\n")
    if not ok:
        sys.exit("baseline is not green; fix that before verifying reverts")

    print("=" * 78)
    print("Reintroducing each bug. A bug is VERIFIED when its tests fail.")
    print("=" * 78)

    verified, unverified = [], []
    for label, rel, good, bug, selector in REVERTS:
        path = ROOT / rel
        # Restore the exact bytes, not re-encoded text. On Windows,
        # write_text turns every LF into CRLF, and with .gitattributes
        # requiring LF each run left ~15 files showing as modified.
        original_bytes = path.read_bytes()
        newline = "\r\n" if b"\r\n" in original_bytes else "\n"
        original = original_bytes.decode("utf-8").replace("\r\n", "\n")
        if original.count(good) != 1:
            print(f"\n  SKIP  {label}\n        anchor not found in {rel} "
                  f"(count={original.count(good)})")
            unverified.append((label, "anchor not found"))
            continue
        try:
            mutated = original.replace(good, bug).replace("\n", newline)
            path.write_bytes(mutated.encode("utf-8"))
            passed, line = run_tests(selector)
        finally:
            path.write_bytes(original_bytes)

        if passed:
            print(f"\n  NOT CAUGHT  {label}")
            print(f"              tests still pass with the bug back: {line}")
            unverified.append((label, line))
        else:
            print(f"\n  VERIFIED    {label}")
            print(f"              {line}")
            verified.append(label)

    print("\n" + "=" * 78)
    print(f"  {len(verified)} verified, {len(unverified)} not")
    for label, why in unverified:
        print(f"  NOT VERIFIED: {label} -- {why}")

    print("\nRestoring and re-running the whole suite.")
    ok, line = run_tests("tests/")
    print(f"  {'PASS' if ok else 'FAIL'}  {line}")
    sys.exit(0 if ok and not unverified else 1)


if __name__ == "__main__":
    main()

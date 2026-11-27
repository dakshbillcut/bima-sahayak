"""B6 item 5: hand the per-flag thresholds from the human labels to ``configs/term_flags.json``.

    python scripts/b6_thresholds_to_config.py     # after scripts/score_b6_on_gold.py

Takes item 2 of ``results/b6_gold_scores.json`` for the model the product uses
(``results/a3_clause_probs.json``: the retrained model of item 3 once it exists) and writes, per
shown flag, the threshold chosen on all labelled clauses, whether it is supported (reports/
B6_dicey_terms.md §2.2) and the out-of-fold precision with both intervals. Sets
``threshold_set`` to ``human_cv``. Other keys are kept. ``scripts/build_term_flags.py`` reads it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs" / "term_flags.json"
SCORES = ROOT / "results" / "b6_gold_scores.json"
KEEP = ("labelled", "positives", "oof_predicted", "oof_precision", "oof_precision_ci",
        "oof_precision_weighted", "oof_precision_weighted_ci", "oof_recall", "supported")


def main() -> None:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    sc = json.loads(SCORES.read_text(encoding="utf-8"))
    key = "classifier" if "classifier" in sc["item2"] else "classifier_v1"
    th = sc["item2"][key]
    flags = {f: {"threshold": v["threshold_all_300"] if v["supported"] else None,
                 "threshold_all_labelled_rule": v["threshold_all_300"],
                 **{k: v[k] for k in KEEP}} for f, v in th.items()}
    supported = [f for f, v in flags.items() if v["supported"]]
    cfg.update({
        "threshold_set": "human_cv",
        "threshold_status": (
            "human labels (Daksh and Amey, interim gold until adjudication), thresholds by 5-fold "
            "cross-validation grouped by document; a flag is shown as a flag only where the 95% "
            "bootstrap interval of out-of-fold precision (unweighted and stratum-weighted) is above "
            f"{cfg['precision_target']}. Supported: {', '.join(supported) if supported else 'none'}; "
            "every other flag is shown only as 'possible' and stays provisional "
            "(reports/B6_dicey_terms.md §2.2)"),
        "threshold_model": sc["models"][key]["model"],
        "threshold_source": f"results/b6_gold_scores.json -> item2.{key}",
        "flags": flags,
    })
    with CONFIG.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh, indent=2)
        fh.write("\n")
    print(json.dumps({f: (v["threshold"], v["supported"]) for f, v in flags.items()}))


if __name__ == "__main__":
    sys.exit(main())

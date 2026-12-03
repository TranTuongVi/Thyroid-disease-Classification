# C5.0 Rule-Based Algorithm and Inference Semantics in Thyroid-CDSS

## Definition

The C5.0 ruleset in Thyroid-CDSS is a 9-rule, unordered production-rule classifier extracted verbatim from J. Ross Quinlan's *See5 / C5.0: An Informal Tutorial* (`c5.0 -f hypothyroid -r`) for classifying thyroid function into three in-scope classes: `primary`, `compensated`, and `negative` (`default_class = "negative"`), while isolating `secondary hypothyroid` as `out_of_scope` (Quinlan, See5/C5.0 Tutorial; Quinlan, 1993, *C4.5: Programs for Machine Learning*, ISBN: `978-1-55860-238-0`; `rule_based/c5_original_rules.json`; `rule_based/feature_mapping.json`).

## Mechanism / Algorithm

### Decision Tree Induction and Rule Extraction

C5.0 (successor to C4.5) recursively partitions training data using **information gain ratio** on both categorical (`on thyroxine`, `thyroid surgery`) and continuous (`TSH`, `TT4`, `T3`, `FTI`) attributes, converts each root-to-leaf path into an IF-THEN production rule, and simplifies rules by dropping conditions via pessimistic error-based pruning to form a compact unordered ruleset (Quinlan, 1987, *International Journal of Man-Machine Studies*, pp. 221–234, DOI: `10.1016/S0020-7373(87)80053-6`; Quinlan, 1993, ISBN: `978-1-55860-238-0`; Quinlan, See5/C5.0 Tutorial).

### Laplace Confidence Scoring

Each extracted rule carries a Laplace-corrected confidence value computed from training `support` ($n$) and `errors` ($m$) as $\text{Confidence} = \frac{n - m + 1}{n + 2}$ (Quinlan, See5/C5.0 Tutorial; verified across all 9 rules in `decision_brief.md`, criterion V-08). For example, Rule 1 ($n=31, m=0$) yields $(31 - 0 + 1)/(31 + 2) = 0.970$, and Rule 2 ($n=63, m=6$) yields $(63 - 6 + 1)/(63 + 2) = 0.892$.

### Unordered Evaluation, Weighted Voting, and 3-Tier Tie-Breaking

In `rule_based/rule_engine.py` (`RuleEngine.predict`), inference proceeds deterministically:
1. **Condition evaluation:** Every rule's conjunctive conditions are evaluated independently (`unordered_ruleset`). If any attribute referenced by a rule is missing (`?`, `NaN`, `None`), that condition evaluates to `False` without imputation, so the rule does not fire (`RuleEngine.evaluate_condition`).
2. **Confidence-weighted voting:** For all triggered rules, `class_scores[c]` sums the `confidence` of every triggered rule targeting class `c` (`weighted_by_confidence`).
3. **3-tier deterministic tie-breaking:** Classes are ranked by `(round(class_scores[c], 12), round(max_rule_confidence[c], 12), CLASS_PRIORITY[c])`, where `CLASS_PRIORITY` prioritizes `negative` (3) > `compensated` (2) > `primary` (1) (`rule_engine.py`; `decision_brief.md`, Section 3).
4. **Default fallback:** When 0 rules trigger, `RuleEngine` outputs `default_class = "negative"` with `is_default = True` and `evidence_status = "DEFAULT_FALLBACK"`.
5. **Auxiliary clinical alert (`DEC-004` Decision 4):** Independently of class prediction, `evaluate_clinical_alert` raises `clinical_alert = "SUSPECT_SECONDARY_HYPOTHYROID"` when `TSH <= 6.0` and (`TT4 <= 61.0` or `FTI <= 65.0`).

## Interpretation

### Benchmark Performance and Scientific Caveats

Reproducible evaluation via `python -m rule_based.evaluate_rules` (`DEC-004`, `decision_brief.md` Section 2) reports:
- **Full `allhypo.test` (N=972, `calculated` FTI with fallback):** Accuracy = 99.69%, Balanced Accuracy = 99.09%, Macro F1 = 98.71%, Rule Coverage = 92.08%, Secondary Alerts = 28 (vs. `recorded` FTI: Accuracy = 99.49%, Balanced Accuracy = 97.43%, Macro F1 = 96.79%).
- **Strict clean holdout (N=864, excluding 108 train/historical overlap candidates):** Accuracy = 99.77%, Balanced Accuracy = 98.81%, Macro F1 = 98.81%, Rule Coverage = 93.87%, Secondary Alerts = 26 (identical in both FTI modes).
- **Dataset lineage caveat:** The tutorial training set (2,772 cases) differs slightly in record count from `data/allhypo.data` (2,800 records: 2,580 `negative`, 154 `compensated`, 64 `primary`, 2 `secondary`), and binary See5 executable parity remains `INCONCLUSIVE` because no local proprietary See5 binary is installed (`decision_brief.md`, V-10).

## Reference Ranges

Complete specification of the 9 C5.0 rules and thresholds from `rule_based/c5_original_rules.json` (Quinlan, See5/C5.0 Tutorial):

| Rule ID | Target Class | Conjunctive Conditions (Allhypo Thresholds) | Confidence | Support ($n$) | Errors ($m$) | Lift |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: |
| **Rule 1** | `primary` | `thyroid surgery == "f"` AND `TSH > 6.0` AND `TT4 <= 37.0` | 0.970 | 31 | 0 | 42.7 |
| **Rule 2** | `primary` | `TSH > 6.0` AND `FTI <= 65.0` | 0.892 | 63 | 6 | 39.3 |
| **Rule 3** | `compensated` | `on thyroxine == "f"` AND `thyroid surgery == "f"` AND `TSH > 6.0` AND `TT4 <= 153.0` AND `FTI > 65.0` | 0.986 | 141 | 1 | 17.7 |
| **Rule 4** | `compensated` | `thyroid surgery == "f"` AND `6.0 < TSH <= 22.0` AND `T3 <= 2.3` AND `TT4 > 61.0` | 0.784 | 114 | 24 | 14.1 |
| **Rule 5** | `negative` | `TSH <= 6.0` | 0.999 | 2,225 | 2 | 1.1 |
| **Rule 6** | `negative` | `on thyroxine == "t"` AND `FTI > 65.0` | 0.997 | 296 | 0 | 1.1 |
| **Rule 7** | `negative` | `TT4 > 153.0` | 0.996 | 240 | 0 | 1.1 |
| **Rule 8** | `negative` | `TSH <= 22.0` AND `T3 > 2.3` AND `TT4 > 61.0` | 0.968 | 531 | 16 | 1.1 |
| **Rule 9** | `negative` | `thyroid surgery == "t"` | 0.925 | 38 | 2 | 1.0 |

## Relationship to C5.0 Rules

This fact sheet documents the complete 9-rule architecture (`Rule 1`–`Rule 9`) and highlights three operational edge cases for clinical explanation:
1. **Default fallback risk with missing labs:** If `TSH > 22.0` while both `TT4` and `FTI` are missing, Rules 1–4 and 7–8 cannot fire; `RuleEngine` defaults to `negative` (`is_default=True`), which is a **lack of rule coverage rather than clinical confirmation of euthyroidism** (`rule_based/README.md`; `data_audit_verification.md`, Section 4.3).
2. **Conflict voting:** When multiple classes fire (e.g., Rule 3 `compensated` [0.986] vs. Rule 9 `negative` [0.925] or Rule 6 `negative` [0.997]), `has_conflict=True` records the competing clinical signals for transparent LLM explanation (`rule_engine.py`).
3. **Omitted clinical attributes:** Only 6 of the 29 Allhypo attributes (`thyroid surgery`, `on thyroxine`, `TSH`, `TT4`, `T3`, `FTI`, plus `T4U` to derive `FTI`) enter the 9 rules; clinical modifiers such as `sick`, `pregnant`, `lithium`, `I131_treatment`, and `hypopituitary` must be contextualized externally by RAG and LLM modules (`data/allhypo.names`; `rule_based/feature_mapping.json`).

## References

1. Quinlan, J. R. (RuleQuest Research). *See5 / C5.0: An Informal Tutorial*. URL: `https://www2.cs.uh.edu/~ceick/ai/C5-Tutorial.html#RULESETS` and `https://www.rulequest.com/see5-win.html`
2. Quinlan, J. R. (1987). Simplifying decision trees. *International Journal of Man-Machine Studies*, 27(3), 221–234. DOI: `10.1016/S0020-7373(87)80053-6`
3. Quinlan, J. R. (1993). *C4.5: Programs for Machine Learning*. Morgan Kaufmann Publishers. ISBN: `978-1-55860-238-0`
4. Quinlan, J. R. (1987). Thyroid Disease Dataset (Garvan Institute of Medical Research & New South Wales Institute). UCI Machine Learning Repository. DOI: `10.24432/C5D010` | URL: `https://archive.ics.uci.edu/dataset/102/thyroid+disease`
5. Garber, J. R., Cobin, R. H., Gharib, H., Hennessey, J. V., Klein, I., Mechanick, J. I., et al. (2012). Clinical Practice Guidelines for Hypothyroidism in Adults: Cosponsored by AACE and ATA. *Endocrine Practice*, 18(6), 988–1028. DOI: `10.4158/EP12280.GL`
6. Baloch, Z., Carayon, P., Conte-Devolx, B., Demers, L. M., Feldt-Rasmussen, U., Henry, J.-F., et al. (2003). Laboratory Medicine Practice Guidelines: Laboratory Support for the Diagnosis and Monitoring of Thyroid Disease. *Thyroid*, 13(1), 3–126. DOI: `10.1089/105072503321086962`

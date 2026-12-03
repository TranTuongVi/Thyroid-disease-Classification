# Secondary Hypothyroidism (Central Hypothyroidism — Out-of-Scope Safety Warning)

## Definition

**Secondary hypothyroidism**—classified together with tertiary (hypothalamic) disease under **central hypothyroidism (CeH)**—is thyroid hormone deficiency caused by inadequate stimulation of a structurally intact thyroid gland due to deficient or bio-inactive pituitary TSH secretion (Persani et al., 2018, *European Thyroid Journal*, p. 226, DOI: `10.1159/000491388`; Chaker et al., 2017, *The Lancet*, p. 1551, DOI: `10.1016/S0140-6736(17)30703-1`).

**System Scope Statement:** In the Thyroid-CDSS project, `secondary hypothyroid` is explicitly defined as **out of scope** for the 3-class classifier (`primary`, `compensated`, `negative`) per `AGENTS.md` Section 1 and `rule_based/feature_mapping.json` (`"secondary hypothyroid": "out_of_scope"`). However, because central hypothyroidism can closely mimic normal TSH screening results, it is retained in the knowledge base strictly as a **clinical safety warning** (`SUSPECT_SECONDARY_HYPOTHYROID`, `DEC-004` Decision 4).

## Pathophysiology

### Hypothalamic–Pituitary Impairment and Bio-inactive TSH

Central hypothyroidism arises from lesions or functional disorders of the anterior pituitary (secondary) or hypothalamus (tertiary), most commonly pituitary macroadenomas, craniopharyngiomas, pituitary surgery or cranial irradiation, traumatic brain injury, Sheehan syndrome, lymphocytic hypophysitis, infiltrative disorders, or congenital defects in TRH/TSH pathways (Persani et al., 2018, *European Thyroid Journal*, Table 1 & pp. 226–228, DOI: `10.1159/000491388`; Chaker et al., 2022, *Nature Reviews Disease Primers*, DOI: `10.1038/s41572-022-00357-7`).

Loss of functional pituitary thyrotroph mass or hypothalamic TRH drive impairs both the quantity and post-translational glycosylation of secreted TSH (Persani et al., 2018, *European Thyroid Journal*, p. 228, DOI: `10.1159/000491388`). Consequently, immunoreactive TSH may measure low, normal, or occasionally mildly elevated (< 10 mIU/L) despite reduced biological activity and low circulating FT4/TT4 (Persani et al., 2018, *European Thyroid Journal*, Recommendations 1–3, DOI: `10.1159/000491388`).

## Diagnostic Criteria

### Biochemical Constellation and Reflex-TSH Pitfall

- **Core diagnostic criteria (ETA 2018):** A circulating serum **FT4 concentration below the assay-specific lower reference limit** (or a low FTI if FT4 is unavailable) paired with an **inappropriately low, normal, or only mildly increased (< 10 mIU/L) serum TSH** (Persani et al., 2018, *European Thyroid Journal*, Recommendations 1–3, DOI: `10.1159/000491388`).
- **Confirmation requirement:** Because non-thyroidal illness syndrome (NTIS), glucocorticoid or dopamine administration, and assay interference can produce a similar pattern, the low-FT4 / non-elevated-TSH constellation should be **confirmed on at least two separate occasions** alongside evaluation of hypothalamic–pituitary history (Persani et al., 2018, *European Thyroid Journal*, Recommendation 11, DOI: `10.1159/000491388`; Fliers et al., 2015, *Lancet Diabetes & Endocrinology*, p. 819, DOI: `10.1016/S2213-8587(15)00225-9`).
- **Failure of TSH-only screening:** A "reflex TSH" strategy—which measures FT4 only when TSH is abnormal—fails to detect central hypothyroidism because serum TSH is normal or near-normal in many affected patients (Garber et al., 2012, *Endocrine Practice*, Recommendation R14.2, DOI: `10.4158/EP12280.GL`; Persani et al., 2018, *European Thyroid Journal*, Recommendation 1, DOI: `10.1159/000491388`; Sheehan, 2016, *Clinical Medicine & Research*, p. 88, DOI: `10.3121/cmr.2016.1309`).

### Critical Clinical Safety Precautions

Before initiating levothyroxine replacement in suspected central hypothyroidism, clinicians must **assess the hypothalamic–pituitary–adrenal (HPA) axis** (e.g., morning serum cortisol) because starting thyroid hormone replacement in untreated concomitant adrenal insufficiency can accelerate cortisol clearance and precipitate life-threatening **acute adrenal crisis** (Persani et al., 2018, *European Thyroid Journal*, Recommendation 16, DOI: `10.1159/000491388`; Garber et al., 2012, *Endocrine Practice*, Recommendation R22, DOI: `10.4158/EP12280.GL`). Furthermore, unlike primary hypothyroidism, treatment monitoring relies on serum **FT4** rather than TSH (Persani et al., 2018, *European Thyroid Journal*, Recommendation 18, DOI: `10.1159/000491388`; Jonklaas et al., 2014, *Thyroid*, Recommendation 11, DOI: `10.1089/thy.2014.0028`).

## Reference Ranges

| Parameter | Primary Hypothyroidism | Central / Secondary Hypothyroidism | Thyroid-CDSS Safety Alert Trigger (`DEC-004`) | Source |
| :--- | :--- | :--- | :--- | :--- |
| **Serum TSH** | Elevated (typically > 4.0–4.5 mIU/L; often > 10 mIU/L) | **Low, normal, or mildly elevated (< 10 mIU/L)** — inappropriately low for FT4 | `TSH <= 6.0` (Allhypo rule scale) | Persani et al., 2018 (`10.1159/000491388`); Garber et al., 2012 (`10.4158/EP12280.GL`) |
| **Serum FT4** | Below lower reference limit (< ~9–12 pmol/L) | **Below lower reference limit** | Not directly in Allhypo (inferred via TT4/FTI) | Persani et al., 2018 (`10.1159/000491388`) |
| **Serum TT4** | Low (< ~58 nmol/L or < 4.5 µg/dL) | **Low** (unless elevated TBG masks total hormone) | `TT4 <= 61.0` (inferred nmol/L)* | Klee & Hay, 1997 (`10.1016/s0889-8529(05)70281-4`); `rule_engine.py` |
| **FTI** | Low | **Low** | `FTI <= 65.0` (calculated `TT4 / T4U` or recorded) | Persani et al., 2018 (`10.1159/000491388`); `rule_engine.py` |

*\*Note on Allhypo units:* Physical units are not stated in `allhypo.names`; `TT4 <= 61.0` aligns quantitatively with SI `nmol/L` (~4.74 µg/dL), documented as an observed/inferred scale (`data_audit_verification.md`, Section 2.3).

## Relationship to C5.0 Rules

### The Rule 5 Blind Spot

In `rule_based/c5_original_rules.json`, **Rule 5** (`TSH <= 6.0 -> negative`, confidence = 0.999, support = 2,225, errors = 2) classifies any patient with non-elevated TSH (`<= 6.0`) as `negative` without evaluating TT4 or FTI (Quinlan, See5/C5.0 Tutorial). Because secondary hypothyroidism typically presents with normal or low TSH (`<= 6.0`) alongside low TT4 and low FTI, Rule 5 systematically misclassifies `secondary hypothyroid` cases as `negative` (`decision_brief.md`, Section 4; `data_audit_verification.md`, Section 5.1). In the `allhypo.data` dataset (2,800 records, which differs slightly from the 2,772-record tutorial subset), both recorded `secondary hypothyroid` cases exhibit `TSH <= 6.0` and low `TT4` and therefore trigger Rule 5 (`negative`); this empirical behavior is consistent with—and illustrates how—the 2 errors documented on Rule 5 (`2,225 / 2`) in Quinlan's original 2,772-record tutorial ruleset can arise if central hypothyroidism cases are included (`data_audit_verification.md`, Section 5.1; `decision_brief.md`, Criterion V-10).

### CDSS Clinical Alert Mechanism (`SUSPECT_SECONDARY_HYPOTHYROID`)

To preserve the original 9 C5.0 rules unchanged while mitigating this safety hazard (`DEC-004` Decision 4), `RuleEngine.evaluate_clinical_alert` in `rule_based/rule_engine.py` evaluates an auxiliary safety rule independently of class prediction:
- **Trigger condition:** `TSH <= 6.0` **AND** (`TT4 <= 61.0` **OR** `FTI <= 65.0`)
- **Output:** Sets `clinical_alert = "SUSPECT_SECONDARY_HYPOTHYROID"` without altering `predicted_class`.
- **Actionable guidance for downstream LLM explanation:** Whenever this flag is raised (28 cases on `allhypo.test` N=972; 26 cases on clean holdout N=864), the system must explicitly warn that a `negative` C5.0 prediction does **not** exclude central/secondary hypothyroidism, and recommend direct FT4 verification, clinical review of pituitary history (`hypopituitary`), and exclusion of non-thyroidal illness syndrome (`sick`) or TBG deficiency (`rule_based/README.md`; Persani et al., 2018, DOI: `10.1159/000491388`).

## References

1. Persani, L., Brabant, G., Dattani, M., Bonomi, M., Feldt-Rasmussen, U., Fliers, E., Gruters, A., Maiter, D., Schoenmakers, N., & Van Trotsenburg, A. S. P. (2018). 2018 European Thyroid Association (ETA) Guidelines on the Diagnosis and Management of Central Hypothyroidism. *European Thyroid Journal*, 7(5), 225–237. DOI: `10.1159/000491388`
2. Garber, J. R., Cobin, R. H., Gharib, H., Hennessey, J. V., Klein, I., Mechanick, J. I., et al. (2012). Clinical Practice Guidelines for Hypothyroidism in Adults: Cosponsored by the American Association of Clinical Endocrinologists and the American Thyroid Association. *Endocrine Practice*, 18(6), 988–1028. DOI: `10.4158/EP12280.GL`
3. Chaker, L., Bianco, A. C., Jonklaas, J., & Peeters, R. P. (2017). Hypothyroidism. *The Lancet*, 390(10101), 1550–1562. DOI: `10.1016/S0140-6736(17)30703-1`
4. Chaker, L., Razvi, S., Bensenor, I. M., Azizi, F., Pearce, E. N., & Peeters, R. P. (2022). Hypothyroidism. *Nature Reviews Disease Primers*, 8(1), Article 30. DOI: `10.1038/s41572-022-00357-7`
5. Jonklaas, J., Bianco, A. C., Bauer, A. J., Burman, K. D., Cappola, A. R., Celi, F. S., et al. (2014). Guidelines for the Treatment of Hypothyroidism: Prepared by the American Thyroid Association Task Force on Thyroid Hormone Replacement. *Thyroid*, 24(12), 1670–1751. DOI: `10.1089/thy.2014.0028`
6. Fliers, E., Bianco, A. C., Langouche, L., & Boelen, A. (2015). Thyroid function in critically ill patients. *The Lancet Diabetes & Endocrinology*, 3(10), 816–825. DOI: `10.1016/S2213-8587(15)00225-9`
7. Sheehan, M. T. (2016). Biochemical Testing of the Thyroid: TSH is the Best and, Oftentimes, Only Test Needed – A Review for Primary Care. *Clinical Medicine & Research*, 14(2), 83–92. DOI: `10.3121/cmr.2016.1309`
8. Klee, G. G., & Hay, I. D. (1997). Biochemical Testing of Thyroid Function. *Endocrinology and Metabolism Clinics of North America*, 26(4), 763–775. DOI: `10.1016/s0889-8529(05)70281-4`
9. Quinlan, J. R. (RuleQuest Research). *See5 / C5.0: An Informal Tutorial*. URL: `https://www2.cs.uh.edu/~ceick/ai/C5-Tutorial.html#RULESETS`

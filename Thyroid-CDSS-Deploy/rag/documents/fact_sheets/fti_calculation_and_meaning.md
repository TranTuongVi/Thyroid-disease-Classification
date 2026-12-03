# Free Thyroxine Index (FTI): Calculation, Clinical Meaning, and Allhypo Implementation

## Definition

The **Free Thyroxine Index (FTI)**—historically known as $T_7$—is a calculated indirect estimate of biologically active, unbound serum thyroxine derived by adjusting Total Thyroxine (TT4) for variations in serum thyroid hormone-binding protein capacity (principally thyroxine-binding globulin, TBG) (Clark & Horn, 1965, *JCEM*, p. 39, DOI: `10.1210/jcem-25-1-39`; Klee & Hay, 1997, *Endocrinology and Metabolism Clinics of North America*, pp. 766–768, DOI: `10.1016/s0889-8529(05)70281-4`; Baloch et al., 2003, *Thyroid*, Section 3C, DOI: `10.1089/105072503321086962`).

## Mechanism / Algorithm

### Physiological Rationale for Binding-Protein Correction

Because more than 99.95% of circulating T4 is protein-bound, changes in TBG concentration alter TT4 proportionally without changing the physiologically active free T4 fraction (Klee & Hay, 1997, *Endocrinology and Metabolism Clinics of North America*, p. 765, DOI: `10.1016/s0889-8529(05)70281-4`). Elevated TBG (e.g., pregnancy, oral estrogen therapy, acute hepatitis, familial TBG excess) raises TT4 and can mask low T4 availability, whereas reduced TBG (e.g., androgen therapy, nephrotic syndrome, severe illness, familial TBG deficiency) lowers TT4 and mimics hypothyroidism unless binding capacity is accounted for (Baloch et al., 2003, *Thyroid*, Section 3C, DOI: `10.1089/105072503321086962`; Alexander et al., 2017, *Thyroid*, Section "Thyroid Function Testing in Pregnancy", DOI: `10.1089/thy.2016.0457`).

### Two Mathematical Formulations

1. **Classical Resin-Uptake Product (`FTI = TT4 × T3RU` or `TT4 × THBR`):** In the classic Clark & Horn (1965) assay, radiolabeled T3 partitions between unoccupied serum TBG sites and an exogenous resin; when TBG is high, more tracer binds to TBG and *less* binds to the resin (lower T3RU), so multiplying `TT4 × T3RU` (or the normalized Thyroid Hormone Binding Ratio, THBR) cancels TBG-driven shifts (Clark & Horn, 1965, *JCEM*, pp. 40–42, DOI: `10.1210/jcem-25-1-39`; Klee & Hay, 1997, *Endocrinology and Metabolism Clinics of North America*, p. 767, DOI: `10.1016/s0889-8529(05)70281-4`).
2. **Garvan / Allhypo Ratio (`FTI = TT4 / T4U`):** In the Garvan Institute / Quinlan See5/C5.0 Allhypo formulation, `T4U` is scaled proportionally to binding capacity (rising in high-TBG states such as pregnancy, with an empirically observed normalized range `[0.25, 2.32]` centered near `1.0` across Allhypo N=3,772), so FTI is computed by **division**: $\text{FTI} = \frac{\text{TT4}}{\text{T4U}}$ (Quinlan, See5/C5.0 Tutorial; `data_audit_verification.md`, Section 2.3; `rule_based/data_adapter.py`).

### Empirical Reconciliation and Fallback in Thyroid-CDSS (`DEC-004` Decision 1)

Independent auditing across 3,383 Allhypo records containing complete `TT4`, `T4U (> 0)`, and recorded `FTI` confirmed that `FTI_calc = TT4 / T4U` matches recorded `FTI` with a mean absolute error of `0.4375` and 93.20% of records within `<= 1.0` (`data_audit_verification.md`, Section 3.1). Small rounding discrepancies cause 3 `compensated` records in Allhypo to sit at recorded `FTI = 65.0` while `FTI_calc > 65.0` (`data_audit_verification.md`, Section 3.2). Per `DEC-004` Decision 1, `DataAdapter` defaults to `fti_mode="calculated"` (`TT4 / T4U` when `TT4` is present and `T4U > 0`) with `fallback_to_recorded_fti=True` for records missing `TT4` or `T4U` (`rule_based/README.md`).

## Interpretation

- **Low FTI + Elevated TSH:** Confirms **overt primary hypothyroidism** (`primary`) (Garber et al., 2012, *Endocrine Practice*, R14.1–R15, DOI: `10.4158/EP12280.GL`).
- **Normal FTI + Elevated TSH:** Indicates **compensated (subclinical) hypothyroidism** (`compensated`) (Surks et al., 2004, *JAMA*, p. 229, DOI: `10.1001/jama.291.2.228`; Pearce et al., 2013, *European Thyroid Journal*, p. 216, DOI: `10.1159/000356507`).
- **Low FTI + Low/Normal TSH:** Raises suspicion for **central (secondary) hypothyroidism** or severe **non-thyroidal illness syndrome (NTIS)** (Persani et al., 2018, *European Thyroid Journal*, Recommendation 1, DOI: `10.1159/000491388`; Fliers et al., 2015, *Lancet Diabetes & Endocrinology*, p. 817, DOI: `10.1016/S2213-8587(15)00225-9`).
- **Modern Clinical Status:** Direct automated Free T4 (FT4) immunoassays have largely superseded FTI in routine clinical laboratories, though NACB guidelines recognize FTI as a robust alternative when binding-protein abnormalities or critical illness cause artifacts in analog FT4 assays (Baloch et al., 2003, *Thyroid*, Section 3C, DOI: `10.1089/105072503321086962`; Sheehan, 2016, *Clinical Medicine & Research*, pp. 85–86, DOI: `10.3121/cmr.2016.1309`).

## Reference Ranges

| Index / Assay | Formula / Method | Typical Clinical Reference Range | Allhypo Observed Scale & Range (N=3,772) | Allhypo Medians (`neg` / `comp` / `prim`) | C5.0 Cutoff | Source |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **FTI (US Conventional)** | `TT4 (µg/dL) × T3RU ratio` or Lab-normalized `T7` | ~1.2–4.9 or ~4.5–12.5 µg/dL (method-specific) | Not directly comparable without scale conversion | N/A | N/A | Klee & Hay, 1997 (`10.1016/s0889-8529(05)70281-4`); Baloch et al., 2003 (`10.1089/105072503321086962`) |
| **FTI (Allhypo / SI-scaled)** | `TT4 / T4U` (where TT4 is inferred nmol/L) | ~60–160 (SI-scaled index; lab-specific) | `[2.0, 395.0]` (recorded & calculated)* | 108.0 / 93.0 / 36.5 | `65.0` | Quinlan See5 Tutorial; `data_audit_verification.md` |
| **T4U (Allhypo Uptake Ratio)** | Normalized binding-capacity ratio | ~0.75–1.25 (normalized around 1.0) | `[0.25, 2.32]` (0 values <= 0) | ~1.0 | Denominator in `FTI` | `data_audit_verification.md`; `rule_based/data_adapter.py` |
| **Direct FT4 (Modern)** | Direct immunoassay / equilibrium dialysis | ~9–23 pmol/L (0.7–1.8 ng/dL) | Not measured in Allhypo | N/A | Estimated via FTI | Baloch et al., 2003 (`10.1089/105072503321086962`); Sheehan, 2016 (`10.3121/cmr.2016.1309`) |

*\*Note on Allhypo units:* `allhypo.names` does not specify physical units; Allhypo FTI reflects the SI-scaled quotient `TT4 / T4U` (`data_audit_verification.md`, Sections 2.3 and 3.1).

## Relationship to C5.0 Rules

The threshold **`FTI = 65.0`** is one of the most consequential boundaries in `rule_based/c5_original_rules.json`:
- **Rule 2 (`primary`, confidence = 0.892):** `TSH > 6.0 AND FTI <= 65.0`
- **Rule 3 (`compensated`, confidence = 0.986):** `on thyroxine == "f" AND thyroid surgery == "f" AND TSH > 6.0 AND TT4 <= 153.0 AND FTI > 65.0`
- **Rule 6 (`negative`, confidence = 0.997):** `on thyroxine == "t" AND FTI > 65.0`
- **Secondary Hypothyroidism Safety Alert (`SUSPECT_SECONDARY_HYPOTHYROID`):** Fires when `TSH <= 6.0` AND (`TT4 <= 61.0` OR `FTI <= 65.0`) (`rule_engine.py`, `DEC-004` Decision 4).

Using `calculated` FTI (`TT4 / T4U`) with fallback in `DataAdapter` resolves rounding artifacts at `FTI = 65.0`, eliminating 2 false-positive `primary` classifications on `allhypo.test` (972 records) and raising `primary` precision from 93.94% to 100.00% and `compensated` recall from 92.50% to 97.50% (`data_audit_verification.md`, Section 3.2; `decision_brief.md`, Section 2).

## References

1. Clark, F., & Horn, D. B. (1965). Assessment of Thyroid Function by the Combined Use of the Serum Protein-Bound Iodine and Resin Uptake of 131I-Triiodothyronine. *The Journal of Clinical Endocrinology & Metabolism*, 25(1), 39–45. DOI: `10.1210/jcem-25-1-39`
2. Klee, G. G., & Hay, I. D. (1997). Biochemical Testing of Thyroid Function. *Endocrinology and Metabolism Clinics of North America*, 26(4), 763–775. DOI: `10.1016/s0889-8529(05)70281-4`
3. Baloch, Z., Carayon, P., Conte-Devolx, B., Demers, L. M., Feldt-Rasmussen, U., Henry, J.-F., et al. (2003). Laboratory Medicine Practice Guidelines: Laboratory Support for the Diagnosis and Monitoring of Thyroid Disease. *Thyroid*, 13(1), 3–126. DOI: `10.1089/105072503321086962`
4. Garber, J. R., Cobin, R. H., Gharib, H., Hennessey, J. V., Klein, I., Mechanick, J. I., et al. (2012). Clinical Practice Guidelines for Hypothyroidism in Adults: Cosponsored by AACE and ATA. *Endocrine Practice*, 18(6), 988–1028. DOI: `10.4158/EP12280.GL`
5. Surks, M. I., Ortiz, E., Daniels, G. H., Sawin, C. T., Col, N. F., Cobin, R. H., et al. (2004). Subclinical Thyroid Disease: Scientific Review and Guidelines for Diagnosis and Management. *JAMA*, 291(2), 228–238. DOI: `10.1001/jama.291.2.228`
6. Pearce, S. H. S., Brabant, G., Duntas, L. H., Monzani, F., Peeters, R. P., Razvi, S., & Wemeau, J.-L. (2013). 2013 ETA Guideline: Management of Subclinical Hypothyroidism. *European Thyroid Journal*, 2(4), 215–228. DOI: `10.1159/000356507`
7. Persani, L., Brabant, G., Dattani, M., Bonomi, M., Feldt-Rasmussen, U., Fliers, E., et al. (2018). 2018 ETA Guidelines on the Diagnosis and Management of Central Hypothyroidism. *European Thyroid Journal*, 7(5), 225–237. DOI: `10.1159/000491388`
8. Fliers, E., Bianco, A. C., Langouche, L., & Boelen, A. (2015). Thyroid function in critically ill patients. *The Lancet Diabetes & Endocrinology*, 3(10), 816–825. DOI: `10.1016/S2213-8587(15)00225-9`
9. Alexander, E. K., Pearce, E. N., Brent, G. A., Brown, R. S., Chen, H., Dosiou, C., et al. (2017). 2017 Guidelines of the ATA for Thyroid Disease During Pregnancy and the Postpartum. *Thyroid*, 27(3), 315–389. DOI: `10.1089/thy.2016.0457`
10. Sheehan, M. T. (2016). Biochemical Testing of the Thyroid: TSH is the Best and, Oftentimes, Only Test Needed – A Review for Primary Care. *Clinical Medicine & Research*, 14(2), 83–92. DOI: `10.3121/cmr.2016.1309`
11. Quinlan, J. R. (RuleQuest Research). *See5 / C5.0: An Informal Tutorial*. URL: `https://www2.cs.uh.edu/~ceick/ai/C5-Tutorial.html#RULESETS`

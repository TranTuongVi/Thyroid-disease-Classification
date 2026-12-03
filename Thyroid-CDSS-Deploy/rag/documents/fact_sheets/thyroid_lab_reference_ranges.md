# Thyroid Laboratory Reference Ranges and Unit Standardization

## Definition

Thyroid laboratory reference ranges define the expected biochemical intervals in rigorously screened, disease-free euthyroid populations for serum thyrotropin (TSH), free thyroxine (FT4), total thyroxine (TT4), total triiodothyronine (Total T3), thyroxine-binding uptake ratios (T3RU / T4U), and the Free Thyroxine Index (FTI) (Baloch et al., 2003, *Thyroid*, Section 3, DOI: `10.1089/105072503321086962`; Hollowell et al., 2002, *JCEM*, pp. 489–491, DOI: `10.1210/jcem.87.2.8182`). In Thyroid-CDSS, interpreting patient laboratory values requires explicit reconciliation between modern international units (SI and US conventional units) and the numerical thresholds embedded in the 1987 Garvan Institute / UCI Allhypo dataset and C5.0 ruleset (Quinlan, 1987, UCI `10.24432/C5D010`; `data_audit_verification.md`, Section 2.3).

## Pathophysiology

### Hormone Binding and Free vs. Total Measurements

More than 99.95% of circulating T4 and approximately 99.5% of circulating T3 are reversibly bound to serum carrier proteins—principally thyroxine-binding globulin (TBG, ~75%), transthyretin (~15–20%), and serum albumin (~5–10%)—leaving only a tiny unbound (free) fraction available to enter target cells and regulate pituitary TSH secretion (Klee & Hay, 1997, *Endocrinology and Metabolism Clinics of North America*, pp. 764–766, DOI: `10.1016/s0889-8529(05)70281-4`; Baloch et al., 2003, *Thyroid*, Section 3C, DOI: `10.1089/105072503321086962`). Consequently, physiological or pathological shifts in TBG concentration (such as estrogen-induced TBG elevation in pregnancy) alter TT4 and Total T3 concentrations without changing true free hormone status (Alexander et al., 2017, *Thyroid*, Section "Thyroid Function Testing in Pregnancy", DOI: `10.1089/thy.2016.0457`).

### Population Skew, Autoimmunity, and Age Effects

Serum TSH exhibits a right-skewed distribution in general populations, in part due to occult autoimmune thyroiditis (positive anti-TPO or anti-Tg antibodies) among apparently healthy individuals (Hollowell et al., 2002, *JCEM*, pp. 492–495, DOI: `10.1210/jcem.87.2.8182`). Furthermore, TSH concentrations demonstrate diurnal variation and increase physiologically with advancing age, whereas severe non-thyroidal illness suppresses peripheral T4-to-T3 conversion and alters binding-protein affinities (Wartofsky & Dickey, 2005, *JCEM*, pp. 5484–5486, DOI: `10.1210/jc.2005-0455`; Fliers et al., 2015, *Lancet Diabetes & Endocrinology*, pp. 816–819, DOI: `10.1016/S2213-8587(15)00225-9`).

## Interpretation

### Guideline Controversies and Assay Dependency

- **TSH upper reference limit:** The National Academy of Clinical Biochemistry (NACB) noted that >95% of rigorously screened, antibody-negative euthyroid adults have TSH between **0.4 and 2.5 mIU/L**, prompting debate over lowering the upper limit from ~4.0–4.5 mIU/L to 2.5 mIU/L (Baloch et al., 2003, *Thyroid*, Section 3B, DOI: `10.1089/105072503321086962`; Wartofsky & Dickey, 2005, *JCEM*, pp. 5483–5486, DOI: `10.1210/jc.2005-0455`). However, the 2012 AACE/ATA guidelines recommend using local third-generation assay intervals, or **4.12 mIU/L** (derived from the NHANES III disease-free reference population) when local age-specific limits are unavailable (Garber et al., 2012, *Endocrine Practice*, Recommendation R14.1, DOI: `10.4158/EP12280.GL`; Hollowell et al., 2002, *JCEM*, p. 492, DOI: `10.1210/jcem.87.2.8182`), while European and US consensus panels commonly treat **4.0–4.5 mIU/L** as the diagnostic threshold for subclinical hypothyroidism (Surks et al., 2004, *JAMA*, p. 229, DOI: `10.1001/jama.291.2.228`; Pearce et al., 2013, *European Thyroid Journal*, p. 216, DOI: `10.1159/000356507`).
- **Assay dependency of FT4, TT4, and T3:** Direct FT4 and TT4 reference limits vary across immunoassay manufacturers; therefore, NACB recommends laboratory-specific reference verification rather than universal cutoffs (Baloch et al., 2003, *Thyroid*, Section 3C, DOI: `10.1089/105072503321086962`).

### Unit Conversion Factors

- **TT4:** Molecular weight ~776.87 g/mol: $\text{TT4 (nmol/L)} = \text{TT4 (µg/dL)} \times 12.87$; conversely, $\text{µg/dL} = \text{nmol/L} / 12.87$ (Klee & Hay, 1997, *Endocrinology and Metabolism Clinics of North America*, pp. 764–766, DOI: `10.1016/s0889-8529(05)70281-4`; Baloch et al., 2003, *Thyroid*, Section 3C, DOI: `10.1089/105072503321086962`).
- **FT4:** Molecular weight ~776.87 g/mol: $\text{FT4 (pmol/L)} = \text{FT4 (ng/dL)} \times 12.87$; conversely, $\text{ng/dL} = \text{pmol/L} / 12.87$ (Klee & Hay, 1997, *Endocrinology and Metabolism Clinics of North America*, pp. 764–766, DOI: `10.1016/s0889-8529(05)70281-4`; Baloch et al., 2003, *Thyroid*, Section 3C, DOI: `10.1089/105072503321086962`).
- **Total T3:** Molecular weight ~651.0 g/mol: $\text{T3 (nmol/L)} = \text{T3 (ng/dL)} \times 0.01536$ (or $\text{ng/mL} \times 1.536$) (Baloch et al., 2003, *Thyroid*, Section 3D, DOI: `10.1089/105072503321086962`; Klee & Hay, 1997, *Endocrinology and Metabolism Clinics of North America*, DOI: `10.1016/s0889-8529(05)70281-4`).
- **TSH:** $1\text{ mIU/L} = 1\text{ µIU/mL} = 1\text{ mU/L}$ (numerically identical; calibrated against WHO International Reference Preparation standards) (Baloch et al., 2003, *Thyroid*, Section 3B, DOI: `10.1089/105072503321086962`).

### Reconciliation with 1987 Garvan Institute (Allhypo) Raw Scales

The UCI `allhypo.names` metadata does not explicitly declare physical units for continuous variables (`data/allhypo.names`). Independent statistical verification across N=3,772 Allhypo records (`data_audit_verification.md`, Section 2.3) demonstrates that the raw numeric distributions (`negative` medians: TSH = 1.20, TT4 = 105.0, T3 = 2.00, FTI = 108.0; T4U normalized around ~1.0) align quantitatively with **SI units** (`mIU/L` for TSH; `nmol/L` for TT4 and T3) and an SI-scaled `FTI = TT4 / T4U`. Notably, the C5.0 cutoff `TSH > 6.0` is higher than modern 4.0–4.5 mIU/L limits, reflecting older 1980s Garvan Institute assay calibration. Because the original 1987 laboratory assay sheet is unavailable, SI units for Allhypo are explicitly recorded as *observed/inferred* rather than manufacturer-confirmed.

## Reference Ranges

| Analyte | US Conventional Units | International SI Units | Conversion Formula | Allhypo Observed Scale & Range (N=3,772) | Allhypo Medians (`neg` / `comp` / `prim`) | C5.0 Rule Thresholds | Source |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TSH** | 0.4–4.5 µIU/mL (4.12 NHANES III) | 0.4–4.5 mIU/L (NACB: 0.4–4.0) | 1 µIU/mL = 1 mIU/L | `[0.005, 530.0]` mIU/L (inferred) | 1.20 / 9.75 / 47.00 | `6.0`, `22.0` | Baloch et al., 2003 (`10.1089/105072503321086962`); Garber et al., 2012 (`10.4158/EP12280.GL`) |
| **FT4** | ~0.7–1.8 ng/dL (lab-specific) | ~9–23 pmol/L (lab-specific) | `ng/dL × 12.87 = pmol/L` | Not measured in Allhypo | N/A | N/A (estimated via FTI) | Baloch et al., 2003 (`10.1089/105072503321086962`); Sheehan, 2016 (`10.3121/cmr.2016.1309`) |
| **TT4** | ~4.5–12.5 µg/dL | ~58–161 nmol/L | `µg/dL × 12.87 = nmol/L` | `[2.0, 430.0]` nmol/L (inferred)* | 105.0 / 88.0 / 33.0 | `37.0`, `61.0`, `153.0` | Klee & Hay, 1997 (`10.1016/s0889-8529(05)70281-4`); `data_audit_verification.md` |
| **Total T3** | ~80–200 ng/dL | ~1.23–3.07 nmol/L | `ng/dL × 0.01536 = nmol/L` | `[0.05, 10.6]` nmol/L (inferred)* | 2.00 / 1.70 / 0.80 | `2.3` | Baloch et al., 2003 (`10.1089/105072503321086962`); `data_audit_verification.md` |
| **T4U / T3RU** | T3RU: 24–39% (0.24–0.39) | Normalized ratio ~0.75–1.25 | Assay-specific normalization | `[0.25, 2.32]` (normalized binding ratio) | ~1.0 (auxiliary feature) | Used in `FTI = TT4 / T4U` | Clark & Horn, 1965 (`10.1210/jcem-25-1-39`); `data_audit_verification.md` |
| **FTI** | ~1.2–4.9 or 4.5–12.5 µg/dL (method-dependent) | ~60–160 (SI-scaled index) | Allhypo: `TT4 / T4U` | `[2.0, 395.0]` SI-scaled index* | 108.0 / 93.0 / 36.5 | `65.0` | Clark & Horn, 1965 (`10.1210/jcem-25-1-39`); `c5_original_rules.json` |

*\*Note:* Direct assay documentation for 1987 Garvan Institute TT4, T3, and FTI units is absent in `data/allhypo.names`; SI units are inferred from observed ranges and medians (`data_audit_verification.md`, Section 2.3).

## Relationship to C5.0 Rules

Every quantitative threshold in `rule_based/c5_original_rules.json` maps onto these observed SI-scaled intervals:
- **`TSH` (`6.0`, `22.0`):** `TSH <= 6.0` triggers Rule 5 (`negative`); `TSH > 6.0` gates Rules 1–4 (`primary` / `compensated`); `TSH <= 22.0` bounds Rule 4 (`compensated`) and Rule 8 (`negative`).
- **`TT4` (`37.0`, `61.0`, `153.0`):** On an SI `nmol/L` scale, `37.0` (~2.87 µg/dL) defines severe hypothyroxinemia in Rule 1 (`primary`); `61.0` (~4.74 µg/dL) approximates the lower euthyroid limit used in Rule 4 (`compensated`), Rule 8 (`negative`), and the `SUSPECT_SECONDARY_HYPOTHYROID` safety alert; `153.0` (~11.89 µg/dL) approximates the upper normal limit separating Rule 3 (`compensated`, `<= 153.0`) from Rule 7 (`negative`, `> 153.0`).
- **`T3` (`2.3`):** On an SI `nmol/L` scale (~150 ng/dL), `T3 <= 2.3` vs `T3 > 2.3` distinguishes Rule 4 (`compensated`) from Rule 8 (`negative`).
- **`FTI` (`65.0`):** Separates Rule 2 (`primary`, `<= 65.0`) from Rule 3 (`compensated`, `> 65.0`) and Rule 6 (`negative`, `> 65.0` on thyroxine), and participates in `SUSPECT_SECONDARY_HYPOTHYROID`.

Warning for downstream clinical interpretation: modern laboratories using conventional US units (e.g., TT4 in µg/dL of 4.5–12.5) **cannot** be fed directly into the C5.0 thresholds without unit conversion to the Allhypo SI-aligned scale (`µg/dL × 12.87 = nmol/L`), or the rules will misclassify euthyroid patients (`data_audit_verification.md`, Section 2.3).

## References

1. Baloch, Z., Carayon, P., Conte-Devolx, B., Demers, L. M., Feldt-Rasmussen, U., Henry, J.-F., LiVolsi, V. A., Niccoli-Sire, P., John, R., Ruf, J., Smyth, P. P. A., Spencer, C. A., & Stockigt, J. R. (2003). Laboratory Medicine Practice Guidelines: Laboratory Support for the Diagnosis and Monitoring of Thyroid Disease. *Thyroid*, 13(1), 3–126. DOI: `10.1089/105072503321086962`
2. Hollowell, J. G., Staehling, N. W., Flanders, W. D., Hannon, W. H., Gunter, E. W., Spencer, C. A., & Braverman, L. E. (2002). Serum TSH, T4, and Thyroid Antibodies in the United States Population (1988 to 1994): National Health and Nutrition Examination Survey (NHANES III). *JCEM*, 87(2), 489–499. DOI: `10.1210/jcem.87.2.8182`
3. Wartofsky, L., & Dickey, R. A. (2005). The Evidence for a Narrower Thyrotropin Reference Range Is Compelling. *JCEM*, 90(9), 5483–5488. DOI: `10.1210/jc.2005-0455`
4. Garber, J. R., Cobin, R. H., Gharib, H., Hennessey, J. V., Klein, I., Mechanick, J. I., et al. (2012). Clinical Practice Guidelines for Hypothyroidism in Adults: Cosponsored by AACE and ATA. *Endocrine Practice*, 18(6), 988–1028. DOI: `10.4158/EP12280.GL`
5. Surks, M. I., Ortiz, E., Daniels, G. H., Sawin, C. T., Col, N. F., Cobin, R. H., et al. (2004). Subclinical Thyroid Disease: Scientific Review and Guidelines for Diagnosis and Management. *JAMA*, 291(2), 228–238. DOI: `10.1001/jama.291.2.228`
6. Pearce, S. H. S., Brabant, G., Duntas, L. H., Monzani, F., Peeters, R. P., Razvi, S., & Wemeau, J.-L. (2013). 2013 ETA Guideline: Management of Subclinical Hypothyroidism. *European Thyroid Journal*, 2(4), 215–228. DOI: `10.1159/000356507`
7. Alexander, E. K., Pearce, E. N., Brent, G. A., Brown, R. S., Chen, H., Dosiou, C., et al. (2017). 2017 Guidelines of the American Thyroid Association for the Diagnosis and Management of Thyroid Disease During Pregnancy and the Postpartum. *Thyroid*, 27(3), 315–389. DOI: `10.1089/thy.2016.0457`
8. Klee, G. G., & Hay, I. D. (1997). Biochemical Testing of Thyroid Function. *Endocrinology and Metabolism Clinics of North America*, 26(4), 763–775. DOI: `10.1016/s0889-8529(05)70281-4`
9. Clark, F., & Horn, D. B. (1965). Assessment of Thyroid Function by the Combined Use of the Serum Protein-Bound Iodine and Resin Uptake of 131I-Triiodothyronine. *JCEM*, 25(1), 39–45. DOI: `10.1210/jcem-25-1-39`
10. Sheehan, M. T. (2016). Biochemical Testing of the Thyroid: TSH is the Best and, Oftentimes, Only Test Needed – A Review for Primary Care. *Clinical Medicine & Research*, 14(2), 83–92. DOI: `10.3121/cmr.2016.1309`
11. Fliers, E., Bianco, A. C., Langouche, L., & Boelen, A. (2015). Thyroid function in critically ill patients. *The Lancet Diabetes & Endocrinology*, 3(10), 816–825. DOI: `10.1016/S2213-8587(15)00225-9`
12. Quinlan, J. R. (1987). Thyroid Disease Dataset. UCI Machine Learning Repository. DOI: `10.24432/C5D010` | URL: `https://archive.ics.uci.edu/dataset/102/thyroid+disease`

# Population, fields and measures — extract v1

The population is the verified selected DEVELOPMENT subset of resolved Individual 36-month historical loans: 18,406 originated in 2013 and 29,796 in 2014. This is neither the full eligible cohort nor all loan applicants. 2014 is already observed development evidence. No 2015 or final-evaluation records enter the extract.

| Field | Analytical meaning and handling |
|---|---|
| loan_amnt | Stored historical loan amount, displayed in fixed bands. Historical requested/final amount timing remains qualified; currency is provisional historical USD. |
| annual_inc | Self-reported annual income, displayed in fixed bands, provisional historical USD. |
| dti | Historical percentage points, not a fraction. Existing debt-payment/self-reported-income convention, excluding mortgage and the requested loan, remains subject to source/capture verification. Zero is an observed value. |
| home_ownership | Historical MORTGAGE, OWN or RENT category, labelled Mortgage, Own or Rent. |
| purpose | Thirteen historical purpose codes with human-readable labels. Small groups are unstable and not causal evidence. |
| issue_d | Origination month/year metadata only, never a predictor. Calendar has 24 months, 2013-01 through 2014-12. |
| loan_status | Recorded Fully Paid or Charged Off outcome used for descriptive counts, never a predictor. |

The approved five financial/borrower fields are sufficient for these displays; employment length is not needed. Preparation projected only these five plus the two metadata/outcome columns. Internal membership fields established source alignment and DEVELOPMENT status; they were not exported to Power BI. No individual identifiers, ordinals, row hashes, exact financial values or individual outcomes are report assets.

Four facts share single-direction calendar, purpose and ownership dimensions. FactPortfolio has 786 aggregate rows; FactAmount 2,930; FactIncome 3,014; FactDTI 3,133. Each independently totals 48,202. They overlap intentionally and must never be added together. Financial bands are display groups, not lending eligibility, model preprocessing or policy thresholds. No imputation, capping or deletion of high historical values was introduced.

| Distribution | Fixed nonmissing band boundaries |
|---|---|
| Amount | <5,000; 5,000–<10,000; 10,000–<15,000; 15,000–<20,000; 20,000–<25,000; ≥25,000 |
| Income | <25,000; 25,000–<50,000; 50,000–<75,000; 75,000–<100,000; 100,000–<150,000; ≥150,000 |
| DTI | 0–<10; 10–<15; 15–<20; 20–<25; 25–<30; ≥30 percentage points |

Each dimension also has a Missing band. Observed missingness is zero for all three numeric fields; 25 records have zero DTI. Missing bands remain visible with count zero. High DTI values in 2014 are retained even where they exceed the manual application's narrower training support; analytics and inference have different roles.

`Total historical loans`, `Fully Paid loans` and `Charged Off loans` are sums of their aggregate count columns, coalesced to zero. `Historical charge-off rate` is Charged Off / Total in the same filter context, with BLANK for a zero denominator. Each financial fact has its own distribution-loans, Charged-Off-loans and rate measures: 13 measures in total. Never average subgroup percentages to obtain the portfolio rate. No outcome slicer can silently restrict the denominator to Charged Off alone.

| Origination | Total | Fully Paid | Charged Off | Historical charge-off rate |
|---|---:|---:|---:|---:|
| 2013 | 18,406 | 16,137 | 2,269 | 12.327501901553842% |
| 2014 | 29,796 | 25,706 | 4,090 | 13.72667472143912% |
| Combined | 48,202 | 41,843 | 6,359 | 13.192398655657442% |

Rates display to two percentage decimals; auto-scaled K count labels are rounded. Exact mathematical values and independent references remain in `reference/expected.json`, `definitions/measures.dax` and the CSV assets.

This four-fact design extends Chapter 5's proposed count fact to add the expressly authorised financial distributions while avoiding joint financial-band combinations. It does not edit or retrospectively rewrite Chapter 5. Small aggregates are minimised, not guaranteed anonymous; external sharing remains outside this milestone.

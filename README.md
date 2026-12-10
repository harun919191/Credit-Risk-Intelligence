# Credit Risk Intelligence

An explainable credit-risk decision-support prototype that pairs a historical charge-off estimate with a complete feature-level explanation. The project follows the work from data eligibility and model comparison through a tested localhost application and a reserved-cohort retrospective evaluation.

**Muhammad Harun Bin Majeed** · University of Portsmouth, through Kaplan Singapore  
BSc (Hons) Data Science and Analytics · M31882 Individual Project (Engineering)

*Design and Development of an Explainable AI-Based Credit Risk Assessment Platform for Banking Decision Support*

![Technology stack: Python and scikit-learn, React and TypeScript, FastAPI, PostgreSQL and Power BI](screenshots/technology-stack.svg)

**[Academic release v1.0.1-fyp-submission](https://github.com/harun919191/Credit-Risk-Intelligence/releases/tag/v1.0.1-fyp-submission)** · **[Quick Start and verified tests](#quick-start)**

[Quick Start](#quick-start) · [Application showcase](#application-showcase) · [Model development](#model-development) · [Architecture](#architecture) · [Evaluation results](#evaluation-results) · [Academic release](#academic-release)

![Credit Risk Intelligence executive overview with headline counts for 48,202 historical development loans](screenshots/executive-overview.png)

The research question was whether a practical historical feature set could support a transparent review workflow. The engineering objective was to keep input validation, scoring, explanation and policy versioning consistent from the API to the interface. F6 achieved **0.6088 ROC-AUC** on the common 2015 evaluation population and flagged **17.43%** of all adverse outcomes in the selected 2015 cohort. That amounts to modest discrimination and weak detection at the frozen experimental threshold. The application supports human review only.

## Quick Start

**Explore in the browser.** View the fictional assessment and its explanation, then follow the links to the inference pathway, database schema, modelling source and reported evaluation. This source snapshot includes genuine implementation and selected evidence. Full localhost operation requires the original authorised runtime assets.

**Run the verified frontend checks.** In an isolated Windows copy of the screened snapshot, **36 tests passed and zero failed** in two files. Vitest 5.0.5 reported 14.42 seconds on the correction-release run using Node.js 24.22.1 and pnpm 11.25.0. From the repository root, run:

```powershell
Set-Location .\credit_risk_intelligence\frontend
pnpm install --frozen-lockfile --ignore-scripts
pnpm exec vitest run src/contract.test.ts src/api.test.ts
pnpm exec tsc --noEmit --pretty false
```

TypeScript 7.0.2 completed the no-emit check. The install uses the checked-in lockfile and a package registry with lifecycle scripts disabled. The tests use fictional manual input, saved fictional responses and a mock API transport. They verify input rejection, request shape, response identity, threshold and Shapley consistency, and transport failure without starting a backend or accessing project data or services. This isolated run is separate from the original M6 verification below.

**Full application and launchers.** On the controlled workstation, `Start-FYP.cmd` starts React at `127.0.0.1:5173` and FastAPI at `127.0.0.1:8000/api/v1`. `Stop-FYP.cmd` stops the owned processes. Saving is off by default and requires per-assessment opt-in. The original launcher relies on the pinned runtimes, verified fitted models, sealed assets and the configured local PostgreSQL infrastructure. Full application execution, integration tests, Power BI refresh and research reruns require omitted assets and are unsupported from this snapshot. [Launcher and dependency notes](credit_risk_intelligence/README.md)

## Application showcase

The original application supports six-input manual assessment, shared inference for approved historical demonstrations, local and global explanations, historical portfolio analytics and opt-in saved assessments.

[![Fictional manual F6 assessment showing an 18.83% estimate, a human-review flag and six signed Shapley contributions](screenshots/fictional-result.png)](screenshots/fictional-result.png)

In this retained fictional-input replay, the baseline is **12.3286%** and the six contributions sum to **+6.5023 percentage points**, giving an **18.8309%** estimate after display rounding. The estimate exceeds the illustrated F6 experimental threshold of **17.78%**. The flag sends the case for human review and carries no lending decision.

| View | What the retained image shows |
| --- | --- |
| [Manual assessment](screenshots/manual-assessment.png) | The blank F6 form with exact categories, units and training-support guidance |
| [Global explanations](screenshots/global-explanations.png) | Mean absolute contribution in percentage points from a fixed, in-sample 2013 set of 512 records |
| [React Portfolio Analytics](screenshots/react-portfolio.png) | Observed development outcomes and loan volumes by year and month |
| [Native Power BI](screenshots/native-power-bi.png) | Original M4 report after save and reopen, showing broad historical totals and distributions |

The original portfolio analytics use 48,202 selected 2013–2014 development loans, of which 41,843 were Fully Paid and 6,359 Charged Off. The observed charge-off rate is 13.19%. The React page and native Power BI report implement separate views of the historical aggregates. Each fact table has its own denominator. [Field and measure definitions](power_bi/FIELD_MEASURE_DEFINITIONS.md)

## Architecture

![Realised platform architecture showing the React interface, FastAPI and the frozen inference and Shapley engine, with separate analytics and optional PostgreSQL](screenshots/realised-architecture.png)

| Layer | Implementation |
| --- | --- |
| Interface | React, TypeScript and Vite with strict forms, request correlation and stale-response checks |
| Assessment | FastAPI contracts, version checks and a shared, bounded inference worker using frozen scikit-learn preprocessing and Logistic Regression |
| Explanation | Custom exact finite-background Shapley on the model's positive-class probability, with completeness and reconstruction checks |
| Persistence | Optional local PostgreSQL with per-assessment opt-in, output-only storage, retry protection and 24-hour logical expiry |
| Historical analytics | React aggregate views and a separate Power BI report with Power Query and DAX |

[Assessment API](credit_risk_intelligence/backend/app.py) · [F6 explanation code](credit_risk_intelligence/backend/f6_shap.py) · [PostgreSQL schema](credit_risk_intelligence/database/001_initial.sql) · [Power BI measures](power_bi/definitions/measures.dax)

## Model development

### Cohort and leakage controls

The project constructed a verified 100,000-record sample from 545,607 eligible resolved individual 36-month loans. The temporal split was **18,406** in 2013 for training, **29,796** in 2014 for development validation and **51,798** in 2015 reserved for the final evaluation. A frozen 145-field review determined field roles before model development. `loan_status` supplies the binary historical outcome (Fully Paid = 0, Charged Off = 1). `issue_d` controls cohort assignment. Both stay out of the predictor matrix. Preprocessing was fitted on training data. Model and policy selections preceded access for the final evaluation. [Construction and membership verification source](model_development/data_preparation/)

### Experiments and selection

Unweighted 2014 baseline results are shown as **ROC-AUC / average precision**. These compare modelling configurations on development data.

| Classifier | F4 | F6 | F14 |
| --- | ---: | ---: | ---: |
| Logistic Regression | .5992 / .1838 | .6139 / .1928 | .6357 / .2077 |
| Random Forest | .5674 / .1659 | .5957 / .1821 | .6296 / .2019 |
| XGBoost | .5912 / .1793 | .6033 / .1878 | .6315 / .2011 |

Weighting worsened Brier score across the nine configurations. Three sigmoid calibration variants improved on their weighted originals, and the final runtime retained unweighted, uncalibrated Logistic Regression. The conventional 0.5 threshold detected few or no adverse outcomes for most configurations. The retained experimental thresholds were set from 2013 out-of-fold development evidence at a nominal 10% review policy. Realised workload can vary. F14 remained research-only despite stronger development discrimination because the runtime information set was deliberately bounded. [Baseline source](model_development/baselines/) · [Weighting, calibration and threshold experiments](model_development/experiments/) · [Recorded development comparison](model_development/retrospective_evaluation/table_existing_development_models.csv)

| Runtime option | Ordered inputs | Frozen threshold |
| --- | --- | ---: |
| F6 primary | `annual_inc`, `emp_length`, `home_ownership`, `purpose`, `loan_amnt`, `dti` | `0.17784334219737416` |
| F4 explicit manual fallback | `annual_inc`, `emp_length`, `home_ownership`, `purpose` | `0.1689259366005255` |

A probability at or above the threshold triggers the experimental review flag. F6 models a proposed final pre-funding information set. Its loan-amount field means the final accepted amount before funding. DTI is entered in percentage points. Historical capture timing, currency and the equivalence of source DTI components remain qualified.

### Exact probability-scale Shapley

The explainer scores the same fitted positive-class probability function used by the API. For each coalition of source features, it keeps those fields from the request and averages predictions over the other fields in a fixed 128-record 2013 background. It enumerates all 64 F6 coalitions or 16 F4 coalitions. The empty coalition gives the baseline. The service verifies that the baseline plus contributions reconstructs the returned probability to an absolute tolerance of `1e-10`. The resulting attributions depend on the chosen background and marginal masking. Recombined inputs can break historical feature dependencies. [Explanation research and analysis source](model_development/explainability/)

## Evaluation results

The frozen retrospective evaluation completed on **26 November 2026**. The selected 2015 cohort contained **51,798** loans. The F6/F4 head-to-head comparison uses the **50,064** records assessable by both contracts.

| Metric on the common population | F6 | F4 |
| --- | ---: | ---: |
| ROC-AUC | 0.6088 | 0.5912 |
| Average precision | 0.2027 | 0.1898 |
| Recall | 18.38% | 14.97% |
| Precision | 23.20% | 21.74% |
| Review workload | 11.56% | 10.04% |

F6 flagged 249 more adverse outcomes and 509 more non-adverse outcomes than F4 on the common population. The paired ROC-AUC difference was 0.0176 (95% percentile interval 0.0140–0.0211 from 2,000 outcome-stratified bootstrap resamples). This is conditional on the selected cohort and frozen configurations. F6 scored 96.65% of the full cohort and F4 scored 99.998%. For F6, 1,342 of 7,699 full-cohort adverse outcomes were flagged. A further 5,958 were assessable but missed and 399 were outside contract support. [Cohort-level result tables and evaluation source](model_development/retrospective_evaluation/)

This retrospective result is limited to the sampled, resolved historical cohort. It provides no prospective or contemporary banking validation, calibrated risk guarantee or evidence of fairness or causal effects.

## Technical verification and requirements

The original M6 verification recorded 52 backend tests, 115 frontend tests, 17 browser tests and 16 Windows launcher checks passing in the controlled environment. It covered exact probability and explanation parity for all 13 historical demonstrations, validation and failure paths, opt-in database save/retry/restart, and React portfolio reconciliation. The React check replayed 9,863 aggregate cells and 1,586 measure values across 122 declared filter contexts against the retained independent reference. Native Power BI refresh, DAX checks, slicers and reopen were verified on the original M4 report. Equivalent native Desktop verification of the relocated successor remains open.

The recorded M6 dispositions are **27 PASS** (including four scope exclusions), **5 PARTIAL**, **1 FAIL** and **3 NOT TESTED**. **FR-004 remains an unsatisfied Must Have.** Formal system acceptance remains open. The SRS and RTM derivatives retain their 19 October historical status entries. [Supporting documents and version notes](supporting_documents/README.md)

## Repository guide

| Location | Contents |
| --- | --- |
| [Model development](model_development/README.md) | Construction controls, baseline and rejected experiments, explanation research, and frozen evaluation methodology and aggregate results |
| [Application](credit_risk_intelligence/README.md) | React, FastAPI, PostgreSQL, contracts, selected tests and Windows launchers |
| [Power BI](power_bi/README.md) | Aggregate preparation and report source, Power Query, DAX and definitions |
| [Supporting documents](supporting_documents/README.md) | Screened SRS, RTM and literature evidence and search records |
| [Screenshots](screenshots/README.md) | Genuine retained interface captures and the realised architecture diagram |

## Dataset attribution and distribution

LendingClub is the original data provider. Retained acquisition evidence identifies *Lending Club Loan Data*, Kaggle Version 1, published on 17 June 2021 by KA-KA-shi (`adarshsng`), as the source. The project recorded acquisition on 9 July 2026. Historical metadata declared ODbL/DbCL terms. Uploader authority, exact acquisition terms and unconditional redistribution permission remain unverified. [Kaggle source listing](https://www.kaggle.com/datasets/adarshsng/lending-club-loan-data-csv)

The snapshot shares selected methods, genuine software source, documentation and cohort-level results. Dataset files, borrower records, fitted bundles, explanation backgrounds, case assets, granular analytics exports, native report files, database state and private academic records are excluded. Third-party packages are referenced by their dependencies and retain their own terms. No repository-wide licence is granted here.

## Academic release

Use the version-specific release to cite or download the academic snapshot. The release notes link to its exact commit so the academic reference can remain fixed as later portfolio work evolves. [Corrected academic release](https://github.com/harun919191/Credit-Risk-Intelligence/releases/tag/v1.0.1-fyp-submission) · [Original academic release](https://github.com/harun919191/Credit-Risk-Intelligence/releases/tag/v1.0-fyp-submission)

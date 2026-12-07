# Software requirements specification

Public text derivative of the 19 October 2026 controlled SRS, Current V3. The historical requirements and dispositions are retained. Workstation locators, personal identifiers and Office package metadata are omitted.

M31882 Credit Risk Platform Software Requirements Specification

Version 3 current requirements record \| 19 October 2026 \| [student ID omitted]

The approved 14 October 36-item normative baseline and acceptance conditions are retained unchanged. This successor adds current implementation, recorded tests, user/prototype review, formal-acceptance status and outstanding limitations after M1–M5B. Prototype approval does not establish that every requirement has passed. Section 6 is the current evidence overlay; historical pending-dependency wording within the preserved requirement register is not an assertion that no later work exists.

## 1 Sources and interpretation

P: [private academic document], Sections 1, 3–8, 11–13 and 16. O1–O12 are its numbered objectives, also reproduced in report Section 1.3. WB: [private academic document], MoSCoW Scope sheet; row locators in each requirement identify the exact priority and fallback.

E: STAGE_4C_FINAL_CHECKPOINT.md, STAGE_4C_FINAL_DECISION_REGISTER.csv and STAGE_4C_OPEN_GATES_REGISTER.csv. L: locked report Chapter 2 and its literature evidence. U: user Chapter 4 request confirming both assessment modes and their inference, evaluation-isolation and data-minimisation conditions.

Official requirements/handbook/live rules govern academic obligations; the Engineering rubric maps assessment. The 19 October State Master/index control current performed-work chronology. V2 remains immutable historical baseline. No participant elicitation, new literature search or technical execution is claimed by this reconciliation.

There are 36 items: 3 user, 16 functional, 10 non-functional, 3 optional and 4 scope exclusions. The approved working priority baseline contains 24 Must, 5 Should, 3 Could and 4 Won’t Have items. Inherited parent priorities retain their workbook provenance. User-approved detailed priority denotes one of the 15 item-level classifications approved on 14 October 2026: 14 Must and one Should (NFR-008). This approval does not approve unresolved technical acceptance parameters or establish completed work.

## 2 Scope and operating constraints

The bounded historical decision-support scope and exact Fully Paid/Charged Off target remain. F6 LR is the qualified final pre-funding primary; F4 is an explicit fallback and F14 remains research-only. Strict versioned contracts bind the runtime transforms/policy/explanation. Source/snapshot/amount/DTI and independence limitations remain despite prototype approval. Frozen exclusions and target never enter inference.

Approved historical and equivalent manual F6 inputs share one pipeline. M1 selected 13 fixed label-blind 2013 development cases; this is not final evaluation or case representativeness. Current M1–M5B software and recorded tests are identified in Section 6. Observed portfolio outcomes remain separate from prediction inputs; no 2015 data was accessed during reconciliation.

## 3 Requirement register

### User requirements

UR-001  Must Have  Inherited parent priority

Credit analysts shall be able to obtain an applicant assessment with a risk probability, classification and applicant-level explanation. Source: P Sections 1, 3, 4, 13; WB MoSCoW Scope!A9:D9. Objectives: O7, O8.

Acceptance: A valid assessment journey displays all three outputs for the same assessed case; human decision-support notice is visible. Planned verification: V-UR-001: Inspection and test/demonstration.

Pending dependency: Final schema, model, threshold and SHAP configuration.

UR-002  Must Have  User-approved detailed priority

Risk professionals shall be able to inspect applicant and global explanations with their interpretation limits. Source: P Objectives 7 and 10; Sections 13, 16. Objectives: O7, O10.

Acceptance: Review shows both explanation levels, identifies the model and states that attribution is not causal or a fairness guarantee. Planned verification: V-UR-002: Inspection and analysis.

Pending dependency: Explainer/background selection; no participant study.

UR-003  Should Have  Inherited parent priority

Portfolio decision-makers shall be able to inspect aggregate historical risk patterns. Source: P Sections 1 and 13; WB MoSCoW Scope!A12:D12. Objectives: O9, O10.

Acceptance: Dashboard measures and filters answer documented portfolio questions and reconcile with the approved analytic population. Planned verification: V-UR-003: Inspection and test/demonstration.

Pending dependency: Dashboard measures and analytic population; standalone fallback.

### Functional requirements

FR-001  Must Have  Inherited parent priority

The system shall construct the modelling frame using only the exact resolved outcomes and eligible application-time predictors. Source: P Objectives 2 and 5; E frozen field decisions; WB MoSCoW Scope!A4:D4. Objectives: O2, O5.

Acceptance: Frame inspection finds only exact Fully Paid/Charged Off labels, approved eligible predictors and no excluded or target-only predictors; remaining gates are recorded. Planned verification: V-FR-001: Inspection and analysis.

Pending dependency: Data Readiness, final frame and conditional timing/schema gates.

FR-002  Must Have  Inherited parent priority

The inference pipeline shall return a Charged Off probability and binary classification under the approved model and threshold. Source: P Sections 7 and 13; WB MoSCoW Scope!A5:D5. Objectives: O5, O8.

Acceptance: Valid inputs produce a finite probability in [0,1] and a class consistent with the documented threshold; positive label is Charged Off=1. Planned verification: V-FR-002: Inspection and test/demonstration.

Pending dependency: Final model and threshold; no numerical accuracy target selected.

FR-003  Must Have  Inherited parent priority

The project shall compare Logistic Regression, Random Forest and XGBoost on a common valid evaluation basis. Source: P Objective 5; Section 13; WB MoSCoW Scope!A6:D6. Objectives: O5, O10.

Acceptance: Comparison records all three algorithms, consistent evaluation records/labels, configurations, ROC-AUC, precision, recall, F1 and confusion matrices with limitations. Planned verification: V-FR-003: Inspection and analysis.

Pending dependency: Split/CV and preprocessing decisions; untuned-baseline fallback.

FR-004  Must Have  User-approved detailed priority

The project shall assess reliance on permitted lender-informed variables through controlled variants or ablation. Source: P Objective 6; E lender-informed gates. Objectives: O6, O10.

Acceptance: Comparison states the information sets and uses the same eligible records/protocol; grade, sub_grade and int_rate are examined only if eligible; installment follows its conditional register role. Planned verification: V-FR-004: Inspection and analysis.

Pending dependency: Availability gates; no variants or final inputs chosen.

FR-005  Must Have  Inherited parent priority

The React interface shall accept manual applicant inputs conforming to the final approved input contract. Source: P Section 3; WB MoSCoW Scope!A9:D9; U Mode A. Objectives: O8.

Acceptance: A valid manual submission reaches the common pipeline; invalid/missing/extra fields are identified without a successful assessment response. Planned verification: V-FR-005: Inspection and test/demonstration.

Pending dependency: Final field list, units, categories and missing-value policy.

FR-006  Must Have  User-approved detailed priority

The React interface shall allow selection of an approved preloaded historical demonstration case for assessment. Source: U Mode B; P enter-or-retrieve workflow. Objectives: O8, O12.

Acceptance: An approved case can be selected and assessed without retyping every predictor; its identifier is non-identifying and displayed outputs refer to that selected case. Planned verification: V-FR-006: Inspection and test/demonstration.

Pending dependency: Demonstration selection policy and final schema; no cases selected now.

FR-007  Must Have  User-approved detailed priority

Both assessment modes shall use the same versioned input validation, transformation, prediction and explanation pipeline. Source: U shared inference condition; P Sections 12 and 13. Objectives: O7, O8, O10.

Acceptance: Equivalent predictor payloads produce matching predictions and explanations within a documented numerical tolerance under identical pipeline versions/configuration. Planned verification: V-FR-007: Inspection and test/demonstration.

Pending dependency: Determinism/tolerance protocol; no duplicate mode-specific model paths.

FR-008  Must Have  Inherited parent priority

The system shall display an applicant-level SHAP explanation for the assessed case. Source: P Objective 7; WB MoSCoW Scope!A7:D7. Objectives: O7, O8.

Acceptance: The explanation corresponds to the same input/model/output, records its output scale and baseline, and shows correctly labelled feature contributions. Planned verification: V-FR-008: Inspection and analysis.

Pending dependency: Explainer, background and output scale; bounded explanation workload.

FR-009  Must Have  User-approved detailed priority

The project shall provide global SHAP analysis for the selected model on a documented analysis population. Source: P Objective 7 and Section 13. Objectives: O7, O10.

Acceptance: A reproducible global summary states its population, model and aggregation method; its results are not described as causal effects. Planned verification: V-FR-009: Inspection and analysis.

Pending dependency: Analysis population and resource limits; not selected now.

FR-010  Must Have  Inherited parent priority

A FastAPI service shall expose the validated assessment capability to the interface. Source: P Sections 6 and 13; WB MoSCoW Scope!A8:D8. Objectives: O8.

Acceptance: A valid request returns the documented probability, class, explanation and version identifiers; invalid/service-error cases follow the specified contract. Planned verification: V-FR-010: Inspection and test/demonstration.

Pending dependency: API contract and deployment boundary; local-only fallback.

FR-011  Must Have  Inherited parent priority

The React interface shall display assessment results and distinguish the selected input mode. Source: P Section 13; WB MoSCoW Scope!A9:D9; U both modes. Objectives: O8.

Acceptance: Manual and preloaded journeys clearly identify their source and display results for the correct submission; a failed request cannot leave an old result labelled as new. Planned verification: V-FR-011: Inspection and test/demonstration.

Pending dependency: Interaction design and asynchronous-state handling.

FR-012  Should Have  Inherited parent priority

Where feasible, PostgreSQL shall retain minimal assessment history for retrieval. Source: P Sections 6 and 11; WB MoSCoW Scope!A11:D11. Objectives: O8.

Acceptance: Stored/retrieved records preserve permitted inputs or justified references, assessment outputs and pipeline version linkage; failures are reported without claiming successful storage. Planned verification: V-FR-012: Inspection and test/demonstration.

Pending dependency: Feasibility, minimal schema, retention policy; file-storage fallback.

FR-013  Should Have  Inherited parent priority

A Power BI dashboard shall present defined portfolio-level historical risk analytics. Source: P Objective 9; WB MoSCoW Scope!A12:D12. Objectives: O9, O10.

Acceptance: Selected aggregates/filters reconcile to documented source calculations; observed outcomes and model predictions, where present, are separately labelled. Planned verification: V-FR-013: Inspection and test/demonstration.

Pending dependency: Population and measure definitions; standalone dashboard fallback.

FR-014  Should Have  Inherited parent priority

The project should analyse calibration and classification-threshold trade-offs where feasible. Source: P Section 13; WB MoSCoW Scope!A13:D13. Objectives: O5, O10.

Acceptance: Analysis records calibration/probability-quality evidence and threshold consequences using development evidence, with no final-test-driven selection; omissions are justified. Planned verification: V-FR-014: Inspection and analysis.

Pending dependency: Development protocol; standard-metrics-only fallback.

FR-015  Must Have  User-approved detailed priority

The interface and service shall present controlled validation or processing errors instead of misleading assessment results. Source: P Section 16.6; L Chapter 2 decision-support implications. Objectives: O8, O10.

Acceptance: Malformed inputs, unavailable cases and inference/explanation failures return a clear unsuccessful state without fabricated output, stack traces or leaked secrets. Planned verification: V-FR-015: Inspection and test/demonstration.

Pending dependency: Error contract; explanation-failure behaviour to be designed.

FR-016  Must Have  Inherited parent priority

The project shall record verification and requirement-based evaluation evidence for each in-scope requirement. Source: P Objectives 10 and 11; WB MoSCoW Scope!A10:D10. Objectives: O3, O10, O11.

Acceptance: RTM links each assessed requirement to executed checks and evidence; failures, unmet Should/Could items and limitations are retained; no pending test is marked passed. Planned verification: V-FR-016: Inspection and analysis.

Pending dependency: Design/implementation and test execution remain future work.

### Non-functional requirements

NFR-001  Must Have  User-approved detailed priority

Inputs shall be validated against one versioned contract before inference. Source: P Section 16.6; U permitted fields. Objectives: O2, O8, O10.

Acceptance: Contract checks cover required fields, types, ranges/categories and extra fields; loan_status and excluded/post-origination inputs cannot reach the model. Planned verification: V-NFR-001: Inspection and test/demonstration.

Pending dependency: Final schema and allowable transformations.

NFR-002  Must Have  User-approved detailed priority

Prediction and explanation outputs shall remain internally consistent and linked to the same assessment. Source: P Section 13 functional evaluation. Objectives: O7, O8, O10.

Acceptance: Integration checks reconcile selected case, payload, probability, class and explanation; repeated/concurrent requests do not cross-associate results. Planned verification: V-NFR-002: Inspection and test/demonstration.

Pending dependency: Model artifact, concurrency and correlation design.

NFR-003  Must Have  User-approved detailed priority

Data, models and analysis outputs shall be reproducible from recorded versions and configurations. Source: P Sections 12 and 16; E traceability controls. Objectives: O2, O5, O11.

Acceptance: An unchanged rerun records hashes, environment, seeds and configurations and reproduces expected outputs under a stated tolerance. Planned verification: V-NFR-003: Inspection and analysis.

Pending dependency: Future environment pinning and reproducibility protocol.

NFR-004  Must Have  User-approved detailed priority

Demonstration selection and development decisions shall not contaminate the held-out evaluation set. Source: U demonstration safeguard; P risk R05. Objectives: O5, O10.

Acceptance: Partition policy, case-selection record and access controls establish evaluation isolation; evaluation labels never enter inference payloads. Planned verification: V-NFR-004: Inspection and analysis.

Pending dependency: Split design, demonstration pool and label-separation policy.

NFR-005  Must Have  User-approved detailed priority

The prototype shall minimise exposed data and protect credentials and stored records. Source: P Sections 16.2 and 16.6; U data minimisation. Objectives: O8, O10.

Acceptance: Screens, logs and repository checks reveal no unnecessary borrower identifiers or secrets; persistence permissions and retention are documented and tested. Planned verification: V-NFR-005: Inspection and test/demonstration.

Pending dependency: Deployment, data policy and secure configuration; not production assurance.

NFR-006  Must Have  User-approved detailed priority

The implementation shall separate responsibilities and document the interfaces needed for maintenance. Source: P Sections 2 and 12; L Chapter 2 engineering implications. Objectives: O4, O8, O11.

Acceptance: Design/code inspection identifies data, inference, explanation, service, UI and analytics responsibilities and documented dependencies. Planned verification: V-NFR-006: Inspection and test/demonstration.

Pending dependency: Chapter 5 architecture and later original source code.

NFR-007  Must Have  User-approved detailed priority

The assessment interface shall support clear, keyboard-operable interactions and readable results. Source: P intended users and functional evaluation; engineering elaboration. Objectives: O8, O10.

Acceptance: Developer inspection demonstrates labelled inputs, keyboard navigation, visible focus, readable errors and explanations not relying on colour alone. Planned verification: V-NFR-007: Inspection and test/demonstration.

Pending dependency: Wireframes and inspection checklist; no participant or accessibility certification claim.

NFR-008  Should Have  User-approved detailed priority

The prototype should provide a measured and justified response-time budget for its assessment workflow. Source: P resource constraints and risks R02/R07. Objectives: O8, O10.

Acceptance: Benchmark records prediction/explanation/end-to-end times, hardware, workload and variability; a justified target is agreed before acceptance, then checked. Planned verification: V-NFR-008: Inspection and test/demonstration.

Pending dependency: Numerical target and workload pending feasibility evidence.

NFR-009  Must Have  User-approved detailed priority

The interface shall identify the historical demonstration scope and preserve human decision authority. Source: P Sections 1, 6 and 16; WB MoSCoW Scope!A18:D18. Objectives: O7, O8, O10.

Acceptance: Results show prediction versus observed outcome distinctly, state model/context limitations and do not issue binding approval/rejection or causal/fairness assurances. Planned verification: V-NFR-009: Inspection and test/demonstration.

Pending dependency: Approved result wording; retrospective outcome display optional.

NFR-010  Must Have  Inherited parent priority

Requirements and material changes shall retain source, decision and evidence traceability. Source: P Objectives 3 and 11; WB MoSCoW Scope!A10:D10. Objectives: O3, O10, O11.

Acceptance: Each stable ID links to its source, priority basis, objective, acceptance condition and future evidence; changed requirements retain a reasoned version record. Planned verification: V-NFR-010: Inspection and analysis.

Pending dependency: Manual baseline approval and continued RTM maintenance.

### Optional requirements

OPT-001  Could Have  Inherited parent priority

The interface may embed a Power BI page if feasible. Source: WB MoSCoW Scope!A14:D14; P dashboard scope. Objectives: O8, O9.

Acceptance: Embedded page renders the validated dashboard consistently; otherwise a separately accessible standalone dashboard is documented. Planned verification: V-OPT-001: Inspection and test/demonstration.

Pending dependency: Tooling/licensing and integration feasibility.

OPT-002  Could Have  Inherited parent priority

The interface may provide a downloadable assessment report. Source: WB MoSCoW Scope!A15:D15. Objectives: O8.

Acceptance: Download agrees with the on-screen assessment and its version/context; otherwise screen display satisfies the parent workflow. Planned verification: V-OPT-002: Inspection and test/demonstration.

Pending dependency: Output format and data minimisation.

OPT-003  Could Have  Inherited parent priority

The prototype may provide authentication and role separation. Source: WB MoSCoW Scope!A16:D16. Objectives: O8.

Acceptance: If included, intended roles are enforced in tests; otherwise document the single-user local boundary and do not claim multi-user security. Planned verification: V-OPT-003: Inspection and test/demonstration.

Pending dependency: Authentication design and deployment boundary.

### Scope exclusion requirements

EX-001  Won't Have  Inherited parent priority

The prototype shall not provide live bank integration or production/customer deployment. Source: WB MoSCoW Scope!A17:D17; P Section 6. Objectives: O8, O10.

Acceptance: Scope/interface review identifies no live bank connectors, real customer processing, production or regulatory-certification claim. Planned verification: V-EX-001: Scope inspection.

Pending dependency: Academic historical-data demonstration only.

EX-002  Won't Have  Inherited parent priority

The prototype shall not make final automated lending approval decisions. Source: WB MoSCoW Scope!A18:D18. Objectives: O8, O10.

Acceptance: Interface and service inspection show no binding loan approval/rejection action; a binary risk class is clearly not a lending decision. Planned verification: V-EX-002: Scope inspection.

Pending dependency: Human review remains essential.

EX-003  Won't Have  Inherited parent priority

The solution shall not add fraud, churn, stock or wealth modules. Source: WB MoSCoW Scope!A19:D19. Objectives: O3, O8.

Acceptance: Requirements/design review shows no unrelated module or prediction objective. Planned verification: V-EX-003: Scope inspection.

Pending dependency: Scope control.

EX-004  Won't Have  Inherited parent priority

The solution shall not add a mobile application or deep-learning models. Source: WB MoSCoW Scope!A20:D20. Objectives: O3, O5, O8.

Acceptance: Scope/model inventory contains no native mobile deliverable or deep-learning algorithm. Planned verification: V-EX-004: Scope inspection.

Pending dependency: Approved web prototype and three-model comparison.

## 4 Open decisions and acceptance control

D1 Source/version/licence and historical capture eligibility remain open. Actual F6/F4 contracts are bounded prototype choices, not documentary proof of universal decision-time availability. Accepted loan amount and DTI semantics remain qualified; F14/bureau and lender-assigned fields require their own gates.

D2 The approved fixed 2013 catalogue and development-only global/portfolio sources provide actual isolation evidence. Do not select more cases, reopen 2015 or treat observed 2014 development validation as untouched final evaluation.

D3 Calibration/threshold experiments exist [E02]; current runtime uses uncalibrated unweighted LR experimental approximately 10% review thresholds. NFR-008 workload/conditions/target, final utility and independent evaluation remain open. Existing timings do not establish a service guarantee.

D4 PostgreSQL output-only explicit opt-in24-hour logical retention and standalone native Power BI are implemented. React Portfolio Analytics is an additional integrated capability, not Power BI embedding. No silent file history fallback is selected. Optional download/authentication/embedding are not implemented; priorities remain unchanged.

V- identifiers retain planned verification groups; current Section 6 and RTM V3 link actual recorded evidence separately from design intentions and formal acceptance. FR-004 remains OPEN/unsatisfied. Preserve failed/unmet conditions, original acceptance criteria and frozen field roles. No application tests, experiments or final evaluation were executed during this documentation update.

## 5 Revision history

V1 14 October 2026: initial Chapter 4 requirements review. V2 14 October 2026: all 15 detailed priorities newly user-approved; historical workbook classifications, requirement wording and acceptance conditions unchanged. Chapter 4 and this revised specification remain for manual review.

V3 19 October 2026: current evidence overlay after accepted M1–M5B. All 36 normative IDs/definitions/acceptance criteria and approved priorities preserved. No formal all-pass acceptance or FR004 amendment.

## 6 Current evidence and outstanding acceptance

Each entry distinguishes six evidence/acceptance dimensions. E-codes resolve in the location key below; source paths begin relative to the authoritative FYP root. After a semicolon, shortened paths inherit the preceding milestone/evidence folder and sibling milestone names inherit its parent. Tests are retained executed receipts, not new executions. U19 denotes the user’s 19 October academic-prototype approval, not final requirement acceptance.

### UR-001 Must Have

Design: Locked design 5.1–5.3, 5.10–5.11 [E13]; current Chapter 5 review explains implemented differences. Implementation: Assessment UI/FastAPI F6 primary + F4 explicit fallback; applicant probability/class/explanation

Test evidence: Recorded evidence [E03, E04, E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Contract restrictions, qualification and final user acceptance matrix

### UR-002 Must Have

Design: Locked design 5.1–5.3, 5.10–5.11 [E13]; current Chapter 5 review explains implemented differences. Implementation: M1 applicant and M2 F6 global explanation modules

Test evidence: Recorded evidence [E04, E05, E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Interpretation effectiveness and global in-sample limitations

### UR-003 Should Have

Design: Locked design 5.1–5.3, 5.10–5.11 [E13]; current Chapter 5 review explains implemented differences. Implementation: M4 native Power BI + M5B aggregate React portfolio

Test evidence: Recorded evidence [E07, E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Native small-count formatting and final objective evaluation

### FR-001 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Construction and baseline; F4/F6/F14 qualified information-set comparisons

Test evidence: Recorded evidence [E01, E02, E10]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Historical timing/licence/snapshot/linkage restrictions not universally resolved

### FR-002 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Versioned probability/threshold F6 and F4 runtime

Test evidence: Recorded evidence [E03, E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Final evaluation/release choice is not settled by prototype approval

### FR-003 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Baseline nine model/feature configurations; weighting/calibration follow-up

Test evidence: Recorded evidence [E02]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Common 2014 development evidence only; final evaluation unperformed

### FR-004 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: User-approved Approach A evidence-first review completed; exact SRS p40–43 / RTM row 12 and Stage 4C F03 checked. No lender-assigned pricing variant/ablation; F4/F6 is not a substitute

Test evidence: No comparison result exists [E02/E10]; Approach A documentary review only. Prototype acceptance: No approval of missing comparison/delivery inferred.

Formal acceptance: OPEN / unsatisfied — no lender-assigned controlled comparison. Outstanding: Stored-snapshot pre-funding eligibility not established; separately approve documentary eligibility resolution, then controlled comparison if defensible, or justified requirement deviation. Requirement not satisfied or amended by this audit

### FR-005 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Strict versioned manual F6/F4 forms and rejection paths

Test evidence: Recorded evidence [E03, E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Document historical USD, final amount, DTI and support restrictions

### FR-006 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: M1 fixed 13 label-blind selected 2013 cases

Test evidence: Recorded evidence [E04, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Not representative or independent test cases; preserve catalogue identity

### FR-007 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: M1 manual/historical equivalence on F6 shared EnginePool pipeline

Test evidence: Recorded evidence [E04, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: F4 does not automatically provide historical/global F6 features; scope map explicitly

### FR-008 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Probability-scale exact finite-background Shapley in current assessment

Test evidence: Recorded evidence [E03, E04, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Custom computation, not claim of SHAP-library invocation; no causality/fairness guarantee

### FR-009 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: M2 precomputed F6 global summary, 512 train-2013 cases/128 background

Test evidence: Recorded evidence [E05, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: In-sample descriptive evidence, no final-population/generalisation claim

### FR-010 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Versioned FastAPI handlers and schema/trust checks

Test evidence: Recorded evidence [E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Formal acceptance mapping; no production-security or external API claim

### FR-011 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: M5A/M5B React navigation and stale-response protections

Test evidence: Recorded evidence [E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: No independent participant usability study/certification

### FR-012 Should Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: M3 opt-in PostgreSQL output-only 24h history

Test evidence: Recorded evidence [E06, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Retention offline-cleanup limits, unconfirmed storage, no stored manual inputs

### FR-013 Should Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: M4 standalone native PBIX with native DAX receipts

Test evidence: Recorded evidence [E07, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: M5B is additional React analytics, not Power BI embedding

### FR-014 Should Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Development weighting/threshold/calibration experiments recorded

Test evidence: Recorded evidence [E02]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: No operational-cost approval, final model/evaluation or bank-calibration claim

### FR-015 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Validation/worker/explanation failures controlled; optional storage status separate

Test evidence: Recorded evidence [E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Final regression matrix and concurrency/resource boundary review

### FR-016 Must Have

Design: Locked design 5.2–5.9, 5.11–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Component tests, manifests, screenshots and accepted milestone reports

Test evidence: Recorded evidence [E01, E02, E04, E05, E06, E07, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: V3 RTM, independent cross-requirement acceptance and final evaluation not complete

### NFR-001 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Versioned F6/F4 contracts, duplicate/extra/nonfinite/coercion rejection

Test evidence: Recorded evidence [E03, E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Only bounded historical prototype contract; not universal real-applicant validity

### NFR-002 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Matched model/policy/background; reconstruction/version gates

Test evidence: Recorded evidence [E03, E04, E05, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Preserve probability/class/explanation identity in successor documentation

### NFR-003 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Unchanged research replay and sealed runtime evidence

Test evidence: Recorded evidence [E02, E03, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: No fresh reproduction in this audit; retain paths/runtime/dependency locks

### NFR-004 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Development-only workflow, fixed 2013 cases/global sources

Test evidence: Recorded evidence [E01, E02, E04, E05, E07, E10]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: No current holdout reads; explicit final-evaluation plan and release freeze before any later access

### NFR-005 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Localhost, opt-in output-only history, private credentials

Test evidence: Recorded evidence [E06, E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: No authentication/production claim; secrets/pgdata never Project Sources

### NFR-006 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Modular frontend/backend, immutable assets and launchers

Test evidence: Recorded evidence [E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Transitive sibling dependencies; no wholesale folder archive

### NFR-007 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Recorded keyboard/mobile/browser/axe checks

Test evidence: Recorded evidence [E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Incomplete colour rules and no screen-reader session; not WCAG certification

### NFR-008 Should Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Recorded timings; worker/client deadlines and resource receipts

Test evidence: Recorded evidence [E04, E05, E06, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: OPEN — conditions/target not agreed. Outstanding: Approve justified target, workload, hardware, percentile and memory/concurrency acceptance; observations are not SLA

### NFR-009 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Human control and historical/proxy limitations in accepted UI

Test evidence: Recorded evidence [E08, E09]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Final clarity/effectiveness evaluation without unauthorised human study

### NFR-010 Must Have

Design: Locked design 5.3–5.5, 5.7, 5.10, 5.12–5.13 [E13]; current Chapter 5 review explains implemented differences. Implementation: Existing stable IDs and milestone provenance

Test evidence: Recorded evidence [E10, E12, E13]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Pending formal requirement-level acceptance. Outstanding: Current Master/SRS/RTM/instructions/source successors needed

### OPT-001 Could Have

Design: Locked design 5.6, 5.10–5.11 [E13]; current Chapter 5 review explains implemented differences. Implementation: Standalone PBIX and independent React dashboard delivered

Test evidence: No implementation/test receipt establishes delivery. Prototype acceptance: No approval of missing comparison/delivery inferred.

Formal acceptance: Not delivered — optional scope decision. Outstanding: Embedding not delivered; decide defer/omit explicitly without claiming equivalence

### OPT-002 Could Have

Design: Locked design 5.6, 5.10–5.11 [E13]; current Chapter 5 review explains implemented differences. Implementation: On-screen assessment available

Test evidence: No implementation/test receipt establishes delivery. Prototype acceptance: No approval of missing comparison/delivery inferred.

Formal acceptance: Not delivered — optional scope decision. Outstanding: Downloadable assessment report not evidenced; optional decision

### OPT-003 Could Have

Design: Locked design 5.6, 5.10–5.11 [E13]; current Chapter 5 review explains implemented differences. Implementation: Trusted local single-user prototype boundary

Test evidence: No implementation/test receipt establishes delivery. Prototype acceptance: No approval of missing comparison/delivery inferred.

Formal acceptance: Not delivered — optional scope decision. Outstanding: Authentication/role separation not evidenced; optional decision

### EX-001 Won't Have

Design: Locked design 5.1, 5.6, 5.12 [E13]; current Chapter 5 review explains implemented differences. Implementation: No production/live bank delivery claimed

Test evidence: Recorded evidence [E08, E12]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Exclusion retained; final scope inspection pending. Outstanding: Retain exclusion and inspect final package boundaries

### EX-002 Won't Have

Design: Locked design 5.1, 5.6, 5.12 [E13]; current Chapter 5 review explains implemented differences. Implementation: Review flags not final lending approvals

Test evidence: Recorded evidence [E08, E12]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Exclusion retained; final scope inspection pending. Outstanding: Retain human authority

### EX-003 Won't Have

Design: Locked design 5.1, 5.6, 5.12 [E13]; current Chapter 5 review explains implemented differences. Implementation: Credit-risk platform only

Test evidence: Recorded evidence [E08, E12]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Exclusion retained; final scope inspection pending. Outstanding: Retain unrelated-module exclusion

### EX-004 Won't Have

Design: Locked design 5.1, 5.6, 5.12 [E13]; current Chapter 5 review explains implemented differences. Implementation: React responsive UI, no native mobile or deep learning

Test evidence: Recorded evidence [E08, E12]; no new test executed during reconciliation. Prototype acceptance: M1–M5B accepted at academic-prototype level [U19]; not discrete final requirement acceptance.

Formal acceptance: Exclusion retained; final scope inspection pending. Outstanding: Do not confuse mobile browser layout with native app delivery

## Current evidence location key

E01 Construction and Milestone A: [internal evidence locator omitted]; 04_MILESTONE_A_2026-10-15/MILESTONE_A_CHECKPOINT_2026-10-15.md

E02 Baseline and improvement: [internal evidence locator omitted]; outputs/reproducibility.json; improvement_2026-10-15/TECHNICAL_REPORT.md; outputs/verification.json

E03 F4/F6 bundles and integration: [internal evidence locator omitted]; lr_f6_bundle_shap_2026-10-18; f6_integration_2026-10-18 — retained reports, contracts, registries and verification

E04 M1 historical cases: [internal evidence locator omitted]

E05 M2 global explanation: [internal evidence locator omitted]

E06 M3 PostgreSQL: [internal evidence locator omitted]; database/SCHEMA.md; database/001_initial.sql

E07 M4 native Power BI: [internal evidence locator omitted]; evidence/native_desktop_verification.json; HistoricalPortfolio_M4_v1.pbix

E08 Accepted active application: [internal evidence locator omitted]; MILESTONE_REPORT.md; SHA256SUMS.json; Start-FYP.cmd; Stop-FYP.cmd

E09 Current M5B recorded verification: [internal evidence locator omitted]; m5b-react-reconciliation.json; m5b-preservation.json; m5b-launcher-verification.json

E10 Frozen field decisions: [internal evidence locator omitted]; STAGE_4C_OPEN_GATES_REGISTER.csv; STAGE_4C_FINAL_CHECKPOINT.md

E11 Academic requirements: [internal evidence locator omitted]; UOP M31882 IPE Module Handbook_Term 202604.docx; Engineering marking scheme.pdf

E12 Approved scope: [internal evidence locator omitted]; [private academic document]

E13 Approved design/report baseline: [internal evidence locator omitted]; [internal evidence locator omitted]

U19 User approval 19 October: Current user Stage 2 authorisation and explicit M1–M5B academic-prototype acceptance; not requirement-by-requirement final acceptance

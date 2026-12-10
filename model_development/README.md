# Model development and evaluation

These folders contain public copies of the project's research source. The F4 and F6 candidates and improvement experiments resolve shared baseline source in the published tree. F4 includes its original control inspector with private path details removed. F6 includes its original exact six-feature probability-scale Shapley helper. The F4 and F6 explainers are separate modules in their candidate folders and use the matching local inference adapter.

| Location | Original work |
| --- | --- |
| [Data preparation](data_preparation/) | Deterministic construction, source guards, cohort splits and independent development membership verification |
| [Baselines](baselines/baseline_2026-10-15/) | F4/F6/F14 baseline runs, fitted preprocessing, Logistic Regression, Random Forest and XGBoost |
| [Experiments](experiments/improvement_2026-10-15/) | Weighting, calibration, experimental threshold policies and verification |
| [Explainability](explainability/) | F4 and F6 reproducibility and in-sample global analysis. The current six-source implementation is in the application backend |
| [Retrospective evaluation](retrospective_evaluation/) | Frozen eligibility and scoring methodology, metrics and cohort-level result tables |

The retained evaluation scripts reference the already completed 2015 retrospective protocol. The published tables contain cohort-level summaries only. [Evaluation results](../README.md#evaluation-results)

## Research replay prerequisites

The public checks in the [Quick Start](../README.md#quick-start) cover isolated frontend fixtures. Research replay requires separate authorisation and the frozen local inputs and runtimes below. This snapshot preserves inspectable implementation and selected results.

| Area | Included source | External prerequisites |
| --- | --- | --- |
| Baseline and improvement experiments | Baseline estimator construction and preprocessing, test utilities, seven-control inspector, experiment configuration and weighting/calibration source | Milestone A receipts, control documents and development extracts. Improvement checks also use the original baseline directory, its unmodified source and reports, source-inspection receipt, both historical runs where requested, and their environment records. |
| F4 and F6 candidate replay | Candidate protocols, predictor adapters, exact probability Shapley enumeration and source tests | Candidate control receipts, original baseline and improvement evidence, development membership and predictors, and pinned dependencies. F4's inspector uses a generic basename for the separately controlled Chapter 5 copy. The genuine document and its recorded digest are required. |
| Global Shapley analysis | Sampling, analysis, verification and plotting source, plus the matching backend imports | Original analysis protocol, evidence and historical stage assets, including the fitted F6 candidate, background, case API schema and approved summary. The retained plotter reads that stage's summary. |
| Power BI | Aggregate tooling, definitions and independent verification source | Named verified development extracts, aggregates, reference contexts and native report tooling. The source import definitions use a placeholder root. |
| Retrospective evaluation | Evaluation guards, frozen scoring and comparison source, aggregate result tables | The original authorised protocol and synthetic-check receipts, trusted runtime assets and released evaluation inputs. Access guards and identity checks remain in place. |

The placeholder root C:/FYP_LOCAL_ONLY stands for the controlled historical project layout. The F4, F6 and improvement scripts use its 07_CODE_AND_NOTEBOOKS milestone directories for original reference files and their hashes. Those records are separate from the reorganised public Python modules. Separate runtime folders and pinned dependencies are also required. A new checkout supplies neither the controlled root nor permission to use it. Reorganised source paths were checked statically and full research replay was outside the publication checks.

## Historical dependency pins

The locks record the original verification environment. The checked frontend fixtures do not start the Python service or plotting environment. The public review assessed advisory matches against the exposed application and plotting paths and exercised no vulnerable path.

- **certifi 2026.7.22.** HTTPS clients trusting this bundled CA store can be exposed to certificate impersonation. The included Python test clients use local HTTP and the reviewed application has no outbound HTTPS integration. Any network-enabled reuse should use an updated trust store, with certifi at least 2026.10.19 according to the advisory, and repeat the relevant network verification. [GitHub advisory](https://github.com/advisories/GHSA-6q48-6c7w-9gw2)
- **OpenTelemetry API 1.45.1.** The reported denial-of-service condition requires extraction of attacker-controlled W3C trace context. No trace-context extraction or telemetry middleware was found in the reviewed source. If such instrumentation is enabled, use a supported version with the upstream fix introduced in 1.45.2 and verify the affected request path. [GitHub advisory](https://github.com/advisories/GHSA-mf5v-w3w3-f6cg)
- **Pillow 12.0.0.** The global-Shapley plotting lock contains the matched version. Matplotlib generates PNGs from controlled numerical summaries. The source provides no image upload or arbitrary image, font or document decoding path. The upstream reports include serious defects when affected codecs or image operations receive crafted input. Keep untrusted image, document and font processing out of the historical environment. For a maintained deployment, evaluate a supported upstream version covering the applicable fixes and repeat the plotting and output checks. [Pillow security advisories](https://github.com/python-pillow/Pillow/security/advisories)

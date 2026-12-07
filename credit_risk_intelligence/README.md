# Application source

Start with the [assessment API](backend/app.py), [shared engines](backend/engines.py), [React assessment workspace](frontend/src/AssessmentWorkspace.tsx) and [assessment schema](database/001_initial.sql). Both F6 assessment modes use the same validated inference and explanation path. The F4 fallback is selected explicitly in the manual workflow.

The [isolated frontend checks](../README.md#quick-start) use included fictional fixtures and a mock transport. The original backend integration tests are retained for review and require the omitted local assets and, for persistence scenarios, a configured test database. The checked-in result fixtures and the featured individual result screenshot come from documented fictional manual replay.

The original Windows workflow uses [Start-FYP.cmd](Start-FYP.cmd) and [Stop-FYP.cmd](Stop-FYP.cmd). Its launchers depend on pinned Python and Node binaries under a workstation runtime cache, application-local dependencies, integrity-checked model and reference assets, and a sibling PostgreSQL 18.6 cluster when saving is enabled. The public copy excludes the cluster, credentials, fitted models, backgrounds, cases, global summary assets and portfolio CSVs. The original launchers and full integration suites are reference source in this snapshot. Running either launcher from the snapshot is outside the isolated test path.

Optional persistence is off by default. On the original workstation, a user can opt in for each authorised assessment. Storage retains outputs, contribution values and version or case references for 24 hours of logical availability. Manual predictor values are omitted and physical cleanup runs while the service is online.

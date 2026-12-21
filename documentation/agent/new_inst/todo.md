# New Instrument Onboarding: Todo

Keep this checklist and [progress.md](progress.md) current as work proceeds.
The original scope and step descriptions are in [first_prompt.md](first_prompt.md).

## Phase 1: Progress And Plot Streaming

- [x] Add an opt-in recipe-body event recorder with disabled-mode and failure
  tests; preserve an existing progress writer.
- [x] Add a SPIROU localization pilot with translated progress marks.
- [x] Add opt-in queue attempt event files and a bounded progress API and
  task-panel step view for local, batch and chain launch paths.
- [x] Add opt-in plot streaming without renumbering existing plot modes;
  cover headless operation and multi-figure plots in focused tests.
- [x] Define per-task, per-attempt progress and figure storage, including
  claim identity, queue-log correlation and shared paths for workers.
- [x] Bind progress publication to the actual queue claim and invalidate old
  pointers on retry; reject delayed publication from an earlier claim.
- [x] Reuse `aperocore.progress` and record recipe-body outcomes only when
  explicitly enabled; preserve behavior when recording is disabled.
- [x] Add translated progress marks to all v0.8 instrument recipe entry
  points: SPIROU, NIRPS HA and NIRPS HE.
- [x] Add opt-in plot streaming without changing legacy numeric plot modes.
- [x] Propagate queue attempt identity through local, batch and chain runs.
- [x] Extend the task viewer with logs, progress, source, documentation and
  step-associated plots.
- [x] Keep the report on the main queue Status page; open logs only from a Log
  action and show bounded source excerpts and function docs in place.
- [x] Drill down into nested steps in the Status table area, restore the task
  list with Back, and test asynchronous progress responses and failed requests.
- [x] Register preprocessing debug and summary diagnostics across SPIROU and
  NIRPS HA/HE with standard plot controls and enabled debug defaults.
- [x] Provide a live current-attempt plots gallery and read-only, root-bound
  profile data browser, with administrator-only ARI file access.
- [x] Share the POGOS step-tree model, FITS plotter and interactive figure
  viewer through `aperocore`; show queue plots by group and task.
- [x] Add plot descriptions grounded in renderer inputs and axes for all plot
  definitions, including debug and summary variants.
- [x] Declare queued and fiber-specific localisation function plans for
  SPIROU and NIRPS HA/HE, with source authorization and progress tests.
- [x] Declare function-backed progress for all implemented SPIROU, NIRPS HA
  and NIRPS HE recipes, including optional LBL recipe entry points. Build
  pending plans from the declared recipe steps and validate recorded links.
- [ ] Review plot captions on real reductions. NIRPS HE sky correction is an
  unfinished recipe scaffold and cannot yet expose its future work functions.
- [x] Define conservative APERO profile, workspace and permission
  boundaries before implementing project editing, deletion or reset.
- [x] Allocate plot streams per attempt; expose bounded metadata and PNG APIs.
- [x] Keep queue task state distinct from recipe-body completion status.
- [x] Add per-action progress and plot controls to Run, Batch and Chain, with
  environment defaults, CLI equivalents and worker-level overrides.
- [x] Restrict progress/plot/source reads to validated queue attempts and APERO
  source roots; proxy reads through ARI's authorized queue/profile access.
- [x] Bound queue plot storage and use reference-aware cleanup for orphaned
  progress/plot artifacts when queue removal confirms no references remain.
- [x] Test disabled-mode behavior, claim races, local execution, generated
  batch/chain scripts, source/plot endpoints and viewer rendering.
- [ ] Smoke-test with a real queue profile and data, including a real Slurm
  job and browser/accessibility verification.

## Inventory And Metadata

- [x] Inventory ordered reference/night sequence occurrences, explicit
  constant and keyword declarations, file selectors and fiber declarations
  without importing instrument profiles.
- [x] Classify current reference/night occurrences by pre/post-wave phase
  and optionality, retaining repeated thermal occurrences.
- [x] Add optional, independently copied onboarding metadata to constants,
  keywords, plots and sequence occurrences; absent metadata is unclassified.
- [ ] Complete the parameter, raw-keyword, fiber and calibration-input
  comparison for SPIROU, NIRPS HA/HE, SPIP and iLocater; verify requirements
  and resolve the iLocater fiber declaration inconsistency.
- [ ] Define optional metadata for tunable parameters, keyword origins and
  conditional requirements, sequence occurrences and plot checkpoints.
- [ ] Preserve metadata through definition registration, copying and loading;
  retain existing descriptions, validation and nominal behavior.
- [ ] Verify and declare sequence prerequisites and legacy occurrence
  classifications; do not silently skip unclassified entries.
- [ ] Identify actual inspection points, parameters and supported retry
  boundaries, starting with localization.

## Onboarding Foundation

- [x] Add a local, profile-free GUI/CLI foundation for workspace creation,
  source inventory and bounded, read-only raw-header inspection.
- [x] Add a versioned, locked and atomically updated workspace manifest and
  a controller for explicit decisions, navigation and stale-state tracking.
- [x] Bind raw classification to reviewed observations and provide explicit
  snapshot revalidation before later stages; unstable observation sets remain
  visible rather than silently classified.
- [x] Add a shared GUI/CLI controller, with prerequisite gates, explicit skips,
  locked revisions and headless CLI/HTTP decision handling.
- [x] Add the versioned workspace manifest for inputs and stage decisions;
  richer outcome and parameter provenance records remain below.
- [x] Support stopping and resuming individual steps and downstream stale-state
  invalidation. Recipe-level reruns and finer execution checkpoints remain open.
- [x] Detector Static runs as named progress steps (plan + marks) with
  `aperocore.checkpoint`: stop after a step, change settings, resume from any
  saved step of any attempt, and go back. Stale checkpoints (changed inputs
  of completed steps) are refused. Still open: run on real data, checkpoint
  clean-up (delete attempts / unreferenced arrays) and the same step/checkpoint
  structure for the other execution stages.
- [x] Provide isolated source discovery plus workspace-owned profile, data,
  database, queue-progress and plot paths. Worker discovery and reset-target
  separation remain open.
- [x] Add an allowlisted local runner for detector, preprocessing, pre/post-wave
  reference/night and lamp stages, using reset templates and no shell commands.
- [x] Scaffold copied instrument files incrementally into an isolated workspace;
  editable recipe overrides and source checkout/worker discovery remain open.

## Guided Workflow

- [ ] Steps 0-3: the workspace, raw approval, base scaffold and isolated
  constant/keyword/sequence/file discovery exist. Required-input derivation,
  editable recipe overrides and final instrument configuration review remain.
- [ ] Step 4: detector static runs in the workspace-owned profile from a
  generated static YAML and reviewed dark/flat files. Run and approve it on
  real detector data; publication remains separate.
- [ ] Step 5: preprocessing runs through APERO processing with progress and
  plot streaming enabled. Run and approve the diagnostics on real data.
- [x] Steps 6-7: pre-wave reference/night runfiles are generated from
  classified occurrences for SPIROU, NIRPS HA and NIRPS HE. Optional
  thermal/leak entries are explicit and attempt history is retained for reruns.
- [ ] Run steps 6-7 on real reference/night data and approve QC/products.
- [ ] Step 8: HC and FP extraction commands are generated from the static run
  template with progress/plot streaming. Run and inspect products on real data.
- [x] Step 9: the coarse-wavelength solver is part of `apero_static`
  (`static_coarse_features`, `static_coarse_solver`, `static_wavelength`):
  eight checkpointed steps, APERO plots `STATIC_WAVE`/`SUM_STATIC_WAVE`,
  STATIC_WAVE_REF per fiber and the cavity file. The onboarding
  `static_wave` stage runs `apero_static.py --mode wavelength` on the lamps
  extracted by step 8, with solver settings and per-fiber fixes (excluded
  orders, forced integers, cavity length) as stage settings. The coarse-wave
  adapter was removed.
- [ ] Run step 9 on real extracted lamps; compare with the previous static
  wavelength files and the nominal `apero_wave_ref` starting point.
- [ ] Optional: add ORDERS/FP_LINES/HC_LINES tables to STATIC_WAVE_REF.
- [ ] Steps 10-11: run and review the remaining reference and nightly sequence
  occurrences, including wavelength-dependent steps.
- [ ] Step 12: review decisions, parameter changes, outputs and provenance;
  provide a shareable report, considering PDF output.
- [ ] Step 13: explicitly publish staged instrument code and assets, then test
  installation and reduction against supplied raw data.

## Documentation And Verification

- [x] Update `AGENTS.md` with onboarding registration, checkpoint, testing and
  nominal-pipeline reuse rules.
- [ ] Add deterministic, profile-free tests for metadata, normal processing,
  isolated discovery, checkpoints, restart and downstream invalidation.
- [ ] Test static wavelength per-fiber write/read round trips, including units,
  headers, cavity conventions, dimensions and reference-fiber behavior.
- [ ] Run focused GUI, CLI and queue integration tests, including no-network,
  no-publication and no-unintended-reset scenarios.
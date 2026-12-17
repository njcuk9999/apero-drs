# APERO New Instrument Onboarding TODO

Current implementation notes are in [new_inst/progress.md](new_inst/progress.md).
The detailed onboarding checklist is in [new_inst/todo.md](new_inst/todo.md),
and the original requirements are in [new_inst/first_prompt.md](new_inst/first_prompt.md).

## Phase 1: Queue Progress And Plot Streaming

- [x] Add passive recipe-body progress recording behind
  `APERO_PROGRESS_FILE`.
- [x] Allocate claim-bound attempts for local, batch and chain queue runs when
  `APERO_QUEUE_PROGRESS=1`; isolate inherited paths and ignore delayed claims.
- [x] Add translated progress marks to all 72 v0.8 SPIROU, NIRPS HA and
  NIRPS HE recipe entry points.
- [x] Stream APERO plots to queue-attempt PNG directories when
  `APERO_QUEUE_PLOTS=1`, without changing existing numeric plot modes.
- [x] Bound each queue attempt's plot stream to 200 PNGs or 250 MB and use
  reference-aware cleanup for orphaned progress/plot artifacts.
- [x] Add bounded queue APIs for progress, indexed plots, PNGs, and source
  context/docstrings; validate the queue claim and recorded source locations.
- [x] Display the live log, nested progress steps, source context,
  documentation and step-associated plots in the queue task viewer.
- [x] Route viewer requests through ARI's authorized queue/profile proxy and
  cover the endpoints with security and browser-script tests.
- [x] Keep shared language entries instrument-agnostic, use instrument-level
  NIRPS overrides where needed, and define viewer entries one at a time.
- [x] Align setup's plot-mode choices and descriptions with the existing
  legacy modes 0-4; streaming remains a separate opt-in setting.
- [x] Add per-action progress and plot toggles for Run, Batch and Chain, with
  environment-derived defaults, CLI equivalents and worker-level overrides.
- [x] Run focused integration tests for local queue children, generated batch
  and chain scripts, progress/plot endpoints, ARI proxying and UI rendering.
- [x] Run complete APERO core tests (557 passed) and focused Phase 1 tests
  (326 Python, 25 JavaScript and 26 ARI queue tests passed).
- [ ] Resolve the 3 of 723 full-DRS asset-reset failures and 9 of 495 full-ARI
  failures reported during package verification.
- [ ] Smoke-test a real APERO queue with representative data and inspect the
  browser layout/accessibility in the target desktop environment.
- [ ] Verify shared filesystem visibility and execution under a real Slurm
  batch and chain job.

## Phase 2: Instrument Onboarding

- [ ] Complete and review the cross-version parameter, keyword, fiber and
  calibration-input inventory.
- [ ] Define and test tunable-parameter, keyword-origin, sequence-occurrence
  and plot-checkpoint metadata.
- [ ] Build the resumable GUI/CLI onboarding controller and isolated instrument
  workspace/registration mechanism.
- [ ] Implement the guided raw-data, scaffold, static calibration,
  preprocessing, reference/night calibration, extraction and wavelength steps.
- [ ] Add review/reporting, explicit publication and installation tests.
- [ ] Update `AGENTS.md` as onboarding metadata and workflow contracts become
  concrete, and test that ordinary APERO processing remains unchanged.
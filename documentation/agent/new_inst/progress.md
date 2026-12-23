# New Instrument Onboarding: Progress

## Current Status

- The initial architecture and phased plan have been reviewed and accepted.
- Source inspection and an initial instrument comparison are complete. The
  detailed, exhaustive inventory of instrument-specific parameters and raw
  requirements remains to be done.
- Phase 1 implementation is complete for the v0.8 SPIROU, NIRPS HA and NIRPS
  HE recipe trees. Real-profile, browser and Slurm acceptance checks remain.
- The original requirements are in [first_prompt.md](first_prompt.md); the
  implementation checklist is in [todo.md](todo.md).

## Agreed Direction

- Use a GUI-independent, resumable onboarding controller with CLI and
  `aperocore` GUI adapters. Put the recipe in
  `apero-drs/apero/tools/recipes/dev` and onboarding functionality in
  `apero-drs/apero/tools/module/new_install`.
- Reuse nominal APERO recipes, algorithms, plots and sequence definitions.
  Onboarding-specific changes outside the new module should be optional and
  must not change normal processing. Progress and streaming are shared,
  passive infrastructure when disabled.
- Keep progress events and plot streaming separate from interactive checkpoint
  decisions. Explicit restart boundaries are required for partial retries;
  otherwise rerun the recipe.
- Stage code, configuration, databases and assets in an isolated workspace;
  persist changes as they happen, including input and output provenance.
  Publishing, network access and resets require explicit action.
- Metadata should identify tunable constants, raw or derived keywords,
  sequence occurrences and interactive plot checkpoints. Unclassified metadata
  must not silently mean irrelevant. Reuse existing long descriptions.
- Preserve existing numeric plot-mode behavior initially and add streaming as
  an independent sink. The requested 0/1/2/3 mapping needs an explicit,
  versioned migration because existing mode 2 already means deferred debug
  plots and mode 4 selects plots.

## Findings To Carry Forward

- `aperocore.progress` and the shared Matplotlib stream provide useful building
  blocks; POGOS adds event recording and step-aware views. The APERO queue has
  its own HTTP handler and needs explicit progress, source and figure routes.
- APERO explicitly registers instruments. A directory outside the repository
  is not enough on its own: setup, recipe dispatch and worker processes need a
  supported workspace registry or an isolated installation.
- SPIROU includes pre- and post-wavelength thermal occurrences, while NIRPS
  HA/HE do not. SPIP and iLocater in v0.7 use separate localization calls.
  Sequence metadata must classify occurrences, not only recipe names.
- Raw selectors and fiber layouts differ between instruments. `KW_DPRTYPE`
  may be derived, so neither its presence nor the keyword group alone defines
  raw requirements. Mixed HC/FP inputs have not been verified as substitutes
  for same-source inputs required by current sequences.
- Static wavelength (`apero_static --mode wavelength`) now uses the
  coarse-wavelength solver ported into APERO; the external package is frozen
  and no longer used. The products keep the STATIC_WAVE_REF contract read by
  `wave.get_static_wavesol` (per-fiber WAVE image, MID_OBS_TIME, wave keys)
  and the cavity file convention of `CAL.WAVE.GEN.CAVITY_LL_FILE`
  (polynomial of D/2 in nm). `wave.py` is only read (`get_echelle_orders`,
  `add_wave_keys`); `apero_static_spirou.py` is untouched.
- The static proxy can delete `PATH.RAW/STATIC`; use an isolated commissioning
  profile and raw staging area. Figure pickles must only be loaded from
  trusted, protected locations.
- The draft `AGENTS.md` guidance has not been applied; it must reflect the
  implemented metadata and workflow once those exist.

## Onboarding Foundation

- The profile-free inventory reads the ordered reference and nightly
  calibration occurrences for the three current instruments and the SPIP and
  iLocater legacy sources without executing their definitions. It preserves
  source expressions, duplicate occurrences and unclassified cases. The three
  active instruments now explicitly classify pre- and post-wave occurrences;
  optional leakage and SPIROU thermal occurrences remain optional.
- Source-only constant, keyword, file-selector and fiber inventories preserve
  expressions and unresolved operations. The current-registry comparison
  reports textual differences rather than claiming runtime values differ.
  The iLocater `cal_fiber='B'` versus `cal_fibers=['C']` conflict is flagged,
  not resolved. Three shared constant declarations shadow earlier declarations
  in the same group; the inventory records both.
- Optional onboarding metadata is preserved independently by constant,
  keyword, plot and sequence-occurrence registration and copy operations.
  `None` means unclassified, not irrelevant. Prerequisites and raw-keyword
  origins still require review; metadata does not alter nominal processing.
- The isolated workspace has a versioned JSON manifest, protected-root
  overlap checks, revision-checked atomic updates and a separate lock. The
  guided controller persists explicit decisions and invalidates downstream
  results when an earlier decision changes. These are local POSIX safeguards,
  not a boundary against a hostile process with the same filesystem access.
  Structurally valid version 1 and version 2 manifests remain supported;
  unsupported versions are rejected without resetting the workspace.
- `apero_new_inst.py` provides a profile-free CLI and a loopback-only GUI for
  workspace creation/opening, source inventory, bounded raw-header review,
  isolated instrument scaffolding and staged reduction commands. The GUI
  reveals reachable steps and persists reviewed decisions. Publishing remains
  a separate explicit action.
  Raw scanning is read-only and records uncertainty, but concurrent renames,
  modifications and hard links mean it is not a stable filesystem snapshot.
  Classification and subsequent processing must not treat it as one.

## Configuration And Detector Review

- Configuration has separate Constants, Keywords, File definitions, Recipes
  and Sequences views. Lists/dictionaries have item add/remove controls;
  booleans and option sets use selects. Reviewed and removed rows are hidden
  by default, with independent visibility toggles.
- CDict/KDict `onboarding=True` includes a definition; `False` excludes it;
  dictionaries carry metadata; `None` remains unclassified. Instrument
  overrides take precedence. Required general/science keywords are explicitly
  marked in the default registry, and every instrument raw-group keyword is
  included unless opted out. Loading review rescans changed copied/default
  sources rather than trusting a legacy cache.
- Documentation uses the shared Markdown renderer, with 420-character hover
  previews and full Docs views. Recipes show source-derived raw/preprocessed
  DPRTYPE inputs and missing definitions; sequences show recipe shortnames
  and exclude recipes removed in the current review.
- Every item has independent keep/remove and review states. Removed items
  need not be confirmed. The manifest retains all decisions, and completion
  writes `reports/configuration.json` for reporting to APERO developers.
  Drafts preserve review edits without copying source documentation and take
  precedence over an older completed review when Configuration is reopened.
- Existing definitions open in the same editor as new definitions; their
  names and groups remain fixed. Edits are staged in the workspace and applied
  to the isolated scaffold on approval. Sequence selection preserves named
  occurrences and shared recipes. Raw file rules can select generated as well
  as raw APERO keyword identifiers.
- Add-definition forms write only into the isolated scaffold. New constants,
  keywords and raw rules have validated constructor fields. New recipes have
  typed Python skeletons under `recipes/<instrument>/`; new sequences select
  registered recipes. Recipes/sequences start `disabled=True` and are excluded
  from recipe lookup and sequence execution until enabled.
- Reviewed existing constant/keyword values reach the isolated profile YAML.
  New unpublished definitions remain staged: they do not extend the installed
  base-instrument registry automatically. Enabling a blank recipe does not
  implement its algorithm. Stage plans reject excluded recipe/sequence
  prerequisites and directly required detector time keywords.
- Detector setup starts automatically and selects approved raw darks and
  `LED_LED` inputs. It requires dark exposures plus at least three LED inputs
  or an engineering flat, whose path can be entered or selected in a FITS file
  browser. Missing raw inputs require adding files to the raw directory and
  repeating Raw review. Detector thresholds use CDict descriptions/bounds and
  are validated before execution.
- `apero_static.py` is the general entrypoint, adapting the existing static
  recipe definition to the selected instrument and calling the same detector
  science. Both NIRPS modes use the NIRPS detector template. TODO: retire
  instrument-specific entrypoints only after all instrument workflows are
  certified. No instrument static script is removed by this change.
- Onboarding runs use headless plot streaming and do not publish static assets
  or prompt for repository/remote updates. Reopening the isolated profile does
  not overwrite generated assets with packaged defaults.
- Stage polling tracks manifest revisions, renders ANSI logs on a dark console
  and refreshes streamed PNGs. Indexed serialized figures use the shared
  Matplotlib zoom/pan viewer; PNG fallback remains available. Command
  provenance is collapsed by default. Successful runs expose a reviewed
  completion action rather than requiring manual evidence JSON.

## Phase 1 Pilot

- `APERO_PROGRESS_FILE` enables JSONL events around the recipe body. Events
  include progress marks and the body outcome; finalization and the queue's
  overall task outcome are separate. Existing writers are not replaced.
- `APERO_QUEUE_PROGRESS=1` allocates claim-bound per-attempt progress paths for
  local, batch and chain execution. The queue task viewer shows the log,
  translated progress steps, source context and enclosing function docs.
- Run, Batch and Chain panels expose per-action progress and plot toggles.
  Their initial states follow the queue GUI environment defaults; the selected
  values override those defaults for local workers and generated Slurm scripts.
  Plot streaming automatically enables progress capture for attempt identity.
  The CLI equivalents expose `--stream_progress` and `--stream_plots`.
- `APERO_QUEUE_PLOTS=1` adds per-attempt PNGs and, when serializable, private
  Matplotlib snapshots for interactive viewing. The limits are 200 PNGs,
  250 MB total and 20 MB per snapshot. Static PNGs remain available when a
  snapshot fails. Attempt, ownership, permissions and file type are checked
  before unpickling; processes under the same Unix user remain trusted.
  Progress/plot/source APIs reject stale claims and unsafe paths.
- Selecting a task replaces the Status task table with a POGOS-style nested
  report; Back to tasks restores the list and its page. The report shows
  start time, duration, status, progress and per-step
  Log/Code/Doc/Plots actions. Only Log opens the log viewer; its search is
  positioned at the step's progress marker. Code shows the marked line and
  ten following lines with Python token colors; Doc shows the function
  docstring.
- `APEROCORE_PLOT_STREAM_DIR` remains an independent opt-in for other runs.
  Legacy numeric plot modes 0-4 are preserved; setup labels now include mode
  4. Headless streaming avoids interactive prompts.
- All 72 top-level v0.8 instrument recipe files have guarded progress marks
  (407 marks: 138 SPIROU, 137 NIRPS HA and 132 NIRPS HE). Shared text entries
  are generic; instrument-specific NIRPS labels use table overrides.
- Queue progress and plot artifacts use the queue's reference-aware cleanup
  path, so active or linked task history is retained.
- Preprocessing declares its step tree before execution. Task-report roots
  expand by default, Code/Doc/Plots use opaque overlays, and parent steps show
  descendant plot counts. Queue plot streaming promotes plot mode 0 to summary
  mode for that worker; disabled streaming preserves mode 0.
- APERO and POGOS use the shared `aperocore` step-tree model, FITS viewer,
  interactive Matplotlib viewer, lightbox and navigation helpers. SPIROU
  preprocessing declares individual reference-correction functions.
- Localisation declares its fixed phases while queued and publishes an updated
  plan after input classification identifies the fiber groups. SPIROU and both
  NIRPS variants expose function source and documentation for applicable
  steps; the queue reconstructs the plan from validated fiber names rather
  than trusting recorded function paths.
- All 72 instrument recipes now expose pending progress plans. Implemented
  recipes declare principal work functions where a step has one; dynamic
  file/fiber labels appear when known, and broad orchestration steps remain
  unlinked rather than pointing to a misleading function. LBL links are
  restricted to explicitly declared installed LBL recipe entry points. The
  NIRPS HE sky-correction recipe is still a TODO scaffold.
- The Streamed plots tab browses current attempts by group and task. Project
  Manage provides read-only root cards, text and bounded raster previews, and
  the shared FITS viewer with image, table, header and plot views. ARI
  restricts profile and FITS access to queue administrators. Editing,
  deletion and reset are not provided.

## Project Boundaries

- The queue browser's project is the selected APERO profile, not a guarantee
  that any of its configured paths is exclusively owned by that profile.
  Several profile roots may overlap or be shared with another profile.
- Browsing stays read-only. Standalone access runs with the queue process's OS
  permissions; through ARI, profile and FITS access require the queue setup
  administrator permission and the queue's pinned profile identity.
- The onboarding workspace must be an explicitly selected, isolated directory
  with its own manifest. Reject a workspace that is a configured profile root,
  contains one, lies inside one, or overlaps another protected location.
  Do not treat the profile's `RAW`, `ASSETS`, calibration or LBL paths as
  disposable workspace data.
- When Create targets a nonempty directory, the GUI offers a continuation
  choice only if that directory is a validated onboarding workspace. Open
  restores its persisted settings; Reset requires the manifest identity plus
  typed `RESET` confirmation. The reset remains anchored below the selected
  workspace and never follows a symlink outside it. Arbitrary nonempty
  directories cannot be reset.
- Selecting or committing an existing workspace directory inspects its
  manifest before the instrument and raw fields are required. A validated
  workspace offers Open or guarded Reset and restores its saved instrument,
  base instrument, raw directory and protected roots. Other nonempty
  directories are rejected; inspection does not create or reset files.
- Raw review distinguishes identity headers from view-only headers. Every
  nonignored identity group receives one unique APERO DPRTYPE; groups may be
  ignored, or a new DPRTYPE may be generated from registered identity headers
  into the isolated scaffold. Configuration is a guided source review of
  constants, keywords, file definitions, sequences and recipes; no APERO
  source is imported or executed. GUI draft state is stored in the workspace
  manifest after creation: selected stage, identity/view header roles and raw
  classifications are restored on Open. Draft writes are revision-bound and
  serialized before stage transitions. Scaffold preparation is idempotent
  for an exact prior workspace-owned copy, and reports stale, nonempty and
  missing-source failures separately.
- Existing APERO reset actions retain their own confirmation and scope;
  onboarding must not invoke them implicitly. Publishing and network access
  remain separate explicit actions.

## Open Phase 1 Risks

- Synthetic local, generated batch and chain tests pass, but generated scripts
  and snapshot ownership checks have not been exercised on an actual Slurm
  cluster or shared filesystem.
- All plot definitions have descriptions grounded in their renderer inputs
  and axes; scientific review against real outputs remains. Dynamic steps are
  only known when the recipe reaches them; shared progress labels can recur
  across file loops and are not yet grouped into separate file subtrees.
- The task drill-down has Node tests and a synthetic browser check covering
  nested rows, asynchronous progress, Back navigation and narrow-screen
  horizontal scrolling. Real-profile and full accessibility review remain.
- Recipe-body completion is intentionally separate from queue completion and
  final database/finalization results; the queue status remains authoritative.
- Plots that bypass the standard APERO plot lifecycle may not be streamed.
  Plot mode and switches still control whether the nominal code creates them.

## Preprocessing Diagnostics

- Registered standard `PP_*` debug plots and `SUM_PP_*` summary counterparts
  using `set_debug_plots` and `set_summary_plots` for SPIROU and NIRPS HA/HE.
  Debug switches default to True in every instrument; preprocessing exposes
  the standard `--plot` option. Mode 0 suppresses capture when queue plot
  streaming is disabled; enabling that stream generates summary plots.
- All instruments get ramp slope/intercept/uncertainty/integration-time maps,
  detector before/after/difference maps with common limits and amplifier
  boundaries, sampled row-median profiles, and corruption/shift QC plots.
  QC displays the four normalized dark-ribbon RMS diagnostics, hot-pixel SNR,
  exposure check, failure conditions and actual pass/fail results.
- SPIROU additionally gets reference/dark-amplifier/1/f and cosmic masking
  comparisons. NIRPS gets LED-flat before/after maps plus a binned invalid-flat
  coverage map that preserves defects between image samples. Its cosmic
  correction remains disabled and is not represented as an active plot.
- Science image snapshots are bounded to 512 pixels per axis and labeled as
  samples. Invalid counts use every image pixel. Correction comparisons stay
  in detector coordinates before rotation, preserving physical alignment.
  Dedicated reference-pixel profiles and saturation overlays remain possible
  extensions, not implemented diagnostics.
- Synthetic preparation, default-registration and Matplotlib PNG tests pass
  for both debug and summary variants (26 tests), including mode 0, all-NaN
  images and failed QC. Real detector data acceptance remains outstanding.

## Validation Status

- Full APERO core tests: 557 passed, 53 warnings.
- Full APERO DRS tests: 720 passed, 3 failed in the existing
  `test_assets_version.py` reset-marker cases. The failures are outside the
  Phase 1 files changed here; they remain unresolved.
- Full APERO RI tests: 486 passed, 9 failed in unrelated GeoIP, file-browser,
  static-version, optional `reportlab`, and directory-badge tests.
- Focused queue integration tests after per-action controls: 185 passed;
  queue viewer JavaScript tests: 34 passed. Full ARI queue proxy tests: 26
  passed with one existing worker-thread warning. The local queue stream test
  was rerun after final type cleanup (4 passed).
- Local synthetic queue runs and generated batch/chain scripts were tested.
  They have not been exercised on an actual Slurm cluster or shared
  filesystem. Synthetic browser checks cover the Status report; real-profile
  and full accessibility acceptance remain outstanding.
- Existing plot lifecycle and queue dashboard/source tests: 80 passed, with
  one existing Matplotlib backend deprecation warning.
- Latest streaming/plot/dashboard Python slice: 185 passed, including two
  concurrent preprocessing tasks in each local parallel mode. Queue UI tests:
  41 passed. ARI queue tests: 26 passed, with unrelated Gaia thread warnings.
  Synthetic browser checks cover both tabs, streamed plots, and light/dark
  overlays; a real Slurm/shared-filesystem run remains unverified.
- Localisation plans and recipe/queue progress regression: 165 passed;
  shared GUI/progress tests: 29 passed. No `DRS_UCONFIG` was active and the
  example plot directories contain no reductions, so real-output caption
  review remains open.
- Full recipe-plan, queue and progress checks: 170 passed. Shared GUI and
  language-catalog tests: 39 passed; queue JavaScript tests: 46 passed.
- The onboarding foundation and guided-stage slice: 273 onboarding tests passed,
  with the optional Chrome lifecycle test skipped unless browser assets are
  requested. The live browser created a workspace, snapshotted raw headers,
  copied the SPIROU scaffold and revealed configuration as the next stage.
  The browser shell uses the shared APERO navbar, base theme variables and
  stage sidebar; dark/light switching and mobile 390 px layout were verified.
  A coarse-wave package adapter was verified importable and profile-free.
- Top tabs are disabled unless a matching controller-visible left-side stage is
  available. Raw preparation now persists a snapshot without completing the
  stage; completion requires revalidation and explicit classifications covering
  dark, flat and paired lamp inputs. Configuration preparation inventories the
  isolated scaffold, base recipes, sequences, files, constants and keywords
  without importing instrument code, and requires explicit review approval.
  The targeted GUI/CLI slice passed 63 tests with 2 optional skips; the broad
  onboarding run reached 267 passes and 7 failures caused by absent v0.7
  iLocater source files in the adjacent checkout.
- Detector, preprocessing, pre/post-wave reference/night and lamp extraction
  stages now create workspace-owned profiles, static/run YAML and allowlisted
  APERO commands. Background GUI jobs stream logs, progress and plots; the CLI
  has a matching synchronous `run-stage` command. Plans retain optional
  occurrences and require run-file plus product evidence for completion. A
  verified isolated profile and real data are still required for acceptance.
  Focused runner/workflow/GUI/CLI validation passed 79 tests, with 3 optional
  skips. Pre-wave reference/night stages now generate exact run keys for
  SPIROU, NIRPS HA and NIRPS HE. Optional thermal/leak occurrences remain
  explicit, and each rerun retains a workspace attempt history with process
  start/end and return code before user QC approval.
- The default Python environment lacks pytest; the focused tests used
  `/home/cook/miniconda3/envs/apero-env-08/bin/python` with
  `PYTHONPATH="apero-core:apero-drs"`.
- A repository-wide `git diff --check` reports trailing whitespace in the
  pre-existing user-authored `first_prompt.md`; scoped implementation and
  documentation changes pass the whitespace check.
- Detector Static now runs as seven named steps (median dark, median LED,
  high-pass flat, amplifier dark current, hot pixels, plots, update repo)
  declared once in `static_detector.detector_step_info()`; the plan and the
  progress marks use the same language entries. The onboarding page shows
  the shared step tree (`GUI.renderStepTree`, also used by the queue report).
- Checkpoints (`aperocore.checkpoint`): only the state passed between steps
  is saved (arrays as content-addressed `.npy` with `allow_pickle=False`,
  other values as JSON); parameters, recipes, loggers and databases are
  rebuilt by a normal start. Each checkpoint records the explicit settings,
  the science parameters each step read (`params.used`, filtered to science
  sections) and a code hash. Resuming refuses changed inputs of completed
  steps and warns about changed code. Onboarding stores checkpoints under
  `checkpoints/detector_static/<attempt>/` with a shared `objects/` store,
  validates resume/stop choices, and refuses approval of a stopped run.
- The NIRPS HA/HE `test_reference_and_night_runfiles_follow_sequences` tests
  fail before any of the above: Configuration discovery stores the tuple
  constant `OBJ.TELL.GEN.BAD_WAVE_REGIONS` in the manifest, which accepts
  plain JSON only.
- Static wavelength: eight steps (`static_steps.wavelength_step_info()`:
  HC catalogue, extracted lamps, reference cavity search, reference solve,
  other fibers, plots, products, update repo). The cavity search is the slow
  step; resuming after it may change the fixes and fit settings, while
  search settings mark it stale. The onboarding `static_wave` stage writes
  `runs/static_wave.yaml` from the extract_lamps night (no Vizier download,
  no reduction, nothing removed), copies the packaged UNe catalogue into the
  profile when missing (NIRPS ships none), lists the fibers whose HC and FP
  extractions exist, and validates settings/fixes before running. Step
  tables moved to the profile-free `static_steps` module so the onboarding
  server lists steps without `DRS_UCONFIG`.
- Not yet run on real data. Synthetic tests: solver equivalence with the
  frozen package (identical integers, statuses and wavelengths), split
  search/solve equivalence, checkpoint resume with new fixes.
- Detector static plots are drawn inside their steps: median dark, median
  LED, high-pass flat (`SUM_STATIC_DARK/LED/FLAT`, image binned to 1024 px
  plus histogram), dark current (`STATIC_DET`/`SUM_STATIC_DET`) and hot
  pixels (`SUM_STATIC_HOTPIX`); the separate plots step is gone (six steps).
  Binning keeps the pickled figure ~6 MB (the full frame was 144 MB, over
  the stream limit, so only a PNG was kept). Onboarding step plots open in
  the shared core lightbox (live matplotlib figure, previous/next, caption
  panel); `_stage_plot_entries` passes `description` and `interactive`.
- Plot definitions used by summary plots (and debug plots sharing their
  functions) have figure-caption descriptions written from the plotting
  code: panels, axes, line/colour keys and what to look for.
- Interactive figures in onboarding had never worked in a browser: the HTTP
  boundary rejected every query string (so `GET /api/figure/poll?id=&wait=`
  returned 400 and mpl.js never got a frame), the CSP blocked mpl.js style
  attributes (now `style-src-attr 'unsafe-inline'`; scripts stay
  `'self'` only) and the shared lightbox's inline onclick handlers (bound
  from onboarding.js instead; the download link gets a file name). Checked
  in headless Chrome: frames arrive, the canvas is painted, close and
  previous/next work.
- Run-step race: the job manager reports a process ended before
  `on_done` records the attempt (~1.4 s for an 8.6 MB workspace.json), so
  the page could stop polling with an old revision. `stage-log` now reports
  running until the attempt is recorded (bounded 30 s), run-stage answers a
  stale revision with 409 (40-530-00355) and the page retries once.
- Processing stages (preprocess, reference/night calibrations, extraction):
  - runfiles set `INCLUDE_OBS_DIRS` to the selected night: the profile
    mirrors the parent directory, and a sibling `engineering/` directory
    (engineering flat, no MJDEND) crashed the header fix;
  - apero_processing marks its setup sections as progress steps
    (40-000-00933..938; no-ops without a progress file), so a failure
    before any recipe shows where it happened;
  - apero_processing exits 0 when it fails: the attempt is recorded failed
    when the last `run_end` of the progress file since launch failed, and
    the page shows 40-530-00356 instead of offering approval;
  - stages without checkpoints list only the plots of the latest attempt,
    shown inside the step tree (not the old PNG grid).
- aperocore mpl_stream: a figure pickle over the limit is retried with
  large images binned to <= 1024 px (extent kept; masks keep max), line
  drawing caches dropped, then line points beyond one view span removed;
  the live figure is restored. Fixes PNG-only SUM_BADPIX_MAP,
  SUM_LOC_IM_FIT and SUM_LOC_IM_CORNER (144-375 MB before).
- Processing stages (preprocess, reference/night pre- and post-wave) have
  a Parameters panel and a Steps panel:
  - `stage_parameters.RECIPE_GROUPS` maps each recipe to the constants.py
    groups it reads (static scans of imports were too noisy); rows come
    from `discovery.group_constant_review` (same rows as the
    configuration review, selected by group) with the base / reviewed
    value as default; group titles are the constants.py section headers;
  - edited values go with the run (`options.parameters`), are validated
    (type, bounds, options; a default is always accepted) and saved once
    in `outputs.stage_parameters` (one set for all stages);
    `ensure_profile` writes them into the profile user_config.yaml and
    records what they replaced (`stage_parameters.json`) so a reset
    restores it; `scaffold.apply_registry_values` keeps them for the new
    instrument;
  - steps are the run keys of the stage (`runner.processing_steps`); a run
    sends `options.run_keys` (one step, from a step on, or all; optional
    steps only when ticked); each attempt records its run keys and the
    parameters used, so a step is complete, failed, pending or stale
    (its groups changed after it ran);
  - unsaved edits and optional-step choices are in the UI draft.
  - Found: CAL.SHAPE.OFF_FPINDEX_MAX is declared with maximum=25000 but
    SPIROU and NIRPS set 30000.

### Rerunning completed execution stages (2026-12-20)
- Completed execution stages used to hide every run control. The only way back was "Edit or rerun this step", inside the collapsed activity box.
- Run controls now stay visible on completed stages: the step list, "Run all", the detector/wave walkthrough and the plain Run button. On a completed static stage the settings form also loads again.
- `runStage` checks `stageComplete()`. If the stage is complete, `reopenStage()` asks for confirmation using the existing 40-530-00234 text, then:
  1. saves the draft;
  2. transitions the stage to pending (later completed stages become stale, as in `controller.transition`);
  3. refreshes the revision and the rail;
  4. starts the run.
- Checked with /tmp/coarse_equiv/paramtest/run_rerun.py and driver_rerun.js, using test1's preprocess (read only).

### Run-list progress, per-file preprocessing, stop, stable layout (2026-12-20)
- **Run-list progress rows:**
  - `drs_processing._linear_process` records each run as one progress step, named `progress_label(run)` (`ID00001 SHORTNAME file.fits …`).
  - `process_run_list` lists them all first with `progress.items`.
  - `drs_startup.PROGRESS_RUN_ITEM` stops `run()` from adding the extra recipe-module step.
  - Before this, every run reused one path (`…/apero.recipes.spirou.apero_preprocess_spirou`), so each run replaced the last.
  - This only applies when a progress writer is active, so nominal runs are unchanged.
- **Per-file preprocessing:**
  - The prepare option `files` takes the raw files to run (`runner.preprocess_files`):
    - one file → `--filename=<stem>`;
    - several (not all) → `SKIP_RECIPES[PP_EVERY]=True`, which skips files already in the log database;
    - all → a normal run.
  - The prepared attempt records `files`.
  - `runner.preprocess_file_states` reports pending, queued, complete or stale per file, using the `_pp` output mtime against the attempt start.
  - `gui._file_step_states` marks the running and failed files from the run-item steps of the tree.
  - The page shows a scrollable file list with "Run this file", "Run step: <next file>", "Run remaining files" (pending and failed files) and "Run all files".
- **Stop:**
  - Route `/api/stop-stage` calls `JobManager.stop`, which kills the process group.
  - A "Stop run" bar sits at the top of the stage while its job runs.
  - It can't stop a job started by an earlier server process (message 381).
- **Layout:**
  - The step tree is in a 60vh scroll box with a sticky header.
  - The log has a fixed 240px height and stays at its end unless scrolled up.
  - The file list is 360px.
  - The running row is followed inside its box (`followRow`), with a 5 s pause after the user scrolls.
- **Language:** 40-530-00373 to 381 added; the render range is now 44–381.
- **Tests:**
  - test_processing_progress_items.py;
  - runner test_preprocess_runs_chosen_files;
  - gui test_file_steps_follow_run_list_progress and test_stop_stage_route.

### Advanced JSON box removed (2026-12-20)
- Removed `#advanced-stage`: the evidence textarea and its Revalidate, Complete and Skip buttons. Also removed the `#stage-plan` JSON dump.
- Approval already builds its decision from the stage log. Processing runs take optional recipes from the step checkboxes. Prepare sends `{}`, or the saved static settings for static stages.
- The page can no longer skip a stage or complete the review or publish stages by hand. Those stages have no dedicated page yet.
- Texts 103, 105, 106, 165 and 166 are no longer used by the page; they are still in the language table.

### Step tree unreadable on the light theme (2026-12-20)
- On the light theme the step table had a white background but inherited the dark console's light text (#d7e2ea). Complete and running rows almost vanished; pending rows (themed `--muted` grey) stayed readable.
- Fix: `#stage-steps-panel` uses the theme's text and panel colours. The table sits in `#stage-steps-scroll`, so the "Steps" heading stays visible. The sticky header uses `--panel3`. `followRow` and the scroll listener now use the new box.

### Preprocessing: per-file plots and log (2026-12-20)

- Each raw-file row has "Plots (N)" (the newest streamed figures of that
  file's latest run, in the shared plot viewer) and "Log" (the newest
  recipe log naming the file, in a dialog opened at its end) next to
  "Run this file".
- New POST /api/file-run (preprocess only; the file must be one of the
  night's preprocessing files): plots from the stage plot index filtered by
  the run-list node ('ID… SHORTNAME file') in the step path; log from
  runner.preprocess_file_log (newest of profile_data/log/{processing,recipe}
  /**/*.log whose argument listing has '--FILES[n]: [KIND] file').
- The plot index is now read as its newest 8 MiB of complete lines
  (webapp.read_log) instead of being refused above 1 MiB. The preprocess
  index on test1 had reached 1.08 MB, which silently emptied the stage plot
  list. Plot copies are kept per run-list file, so the same plot of two
  files is not merged.
- Texts 40-530-00382..384 (Log, no log yet, "Log of {0}").

### Stage parameters: long descriptions (2026-12-21)

- Every constant in the stage-parameter groups (PP, CAL.DARK, CAL.BPIX,
  CAL.BCORR, CAL.LOC, CAL.SHAPE, CAL.FLAT, CAL.EXT, CAL.THERM, CAL.LEAK,
  CAL.WAVE.GEN/HC/FP/LL/CCF/RESMAP/LIT/NIGHT; 441 constants) now has a
  `long_description` in default/constants.py, written from how the code
  reads it. They appear in the hover tooltip on the constant name.
- Constants that no code reads are described as such ("Currently not read
  by the code"); the old HC/Littrow/night-solution groups are mostly in
  this state. Header-only constants say so.
- Short descriptions corrected where wrong or empty: CAL.SHAPE.FIT_SLOPE_DEG,
  CAL.SHAPE.NSECTIONS, CAL.WAVE.FP.FIBER_TYPES, CAL.WAVE.GEN.LINELIST_AMPCOL,
  CAL.WAVE.HC.FITBOX_RMS_DEVMIN/DEVMAX, FITBOX_EWMIN/EWMAX, TFIT_DVCUT_ALL.
- Not changed (noted only): wave.py generate_resolution_map reads
  CAL.WAVE.RESMAP.ORDER_BINS for the spatial bins too, so SPATIAL_BINS has
  no effect; shape.py and gen_ext.py use the keys 'CAl.SHAPE.FIT_SLOPE_DEG'
  and 'CAl.EXT.EXTRACTION_OVERSAMPLING' (lowercase l).
- Follow-up (same day): the not-read constants were then removed, and the
  RESMAP spatial bins and the 'CAl.' typos were fixed (next section).

### Constants and header keywords cleanup (2026-12-21)

- Key typos fixed: 'CAl.SHAPE.FIT_SLOPE_DEG' (shape.py),
  'CAl.EXT.EXTRACTION_OVERSAMPLING' (gen_ext.py), the
  CAL.FIBER.SET_NUM_FIBERS lookup (localisation.py), and a gen_calib docstring.
- wave.py generate_resolution_map now reads CAL.WAVE.RESMAP.SPATIAL_BINS for
  the spatial bins. The value equals ORDER_BINS for every instrument, so the
  results are unchanged.
- gen_vel.ccf_calculation_per_order takes `ccfnmax`. The FP CCF of the
  wavelength recipes (compute_ccf_fp) passes CAL.WAVE.CCF.NORD_MAX, so orders
  >= NORD_MAX are left NaN. This changes SPIROU (48 < 49 orders). The science
  CCF does not pass it (OBJ.CCF.N_ORD_MAX is still only written to the
  header).
- CAL.WAVE.FP.BLAZE_THRES moved to OBJ.CCF.BLAZE_THRES in all four
  constants.py files. It applies to every CCF; KW_WFP_BLZ_THRES was removed.
- 149 constants that no code in apero-core, apero-drs or apero-ri reads were
  removed from default/spirou/nirps_ha/nirps_he constants.py. The
  CAL.WAVE.NIGHT group is gone (stage_parameters updated).
- 76 keywords were removed: those whose only parent was a removed constant,
  the header-only cosmic, blaze and localisation-QC cards, and keywords that
  were never written. The matching add_hkey/add_stat/eprops writes were
  removed from flat_blaze.py, gen_ext.py, model_background.py and
  localisation.py, and the glossary entries were deleted.
- Kept because dead code still reads them: CAL.WAVE.HC.RESMAP_DVSPAN/XLIM
  (plot_wave_hc_resmap_old), CAL.FLAT.BLAZE_SINC_MED_SIZE (uncalled sinc
  fit).
- Existing workspaces: a scaffold copied before this change still `set`s
  removed names. CDict/KDict.set raises for undeclared names, so the scaffold
  must have those lines removed (test1 not yet updated).

### Preprocess: approve after a GUI restart (2026-12-21)

- A finished stage's return code was only in the JobManager memory. After
  a GUI restart, /api/stage-log had no returncode and "Review results and
  continue" never appeared (06 Preprocessing could not move to 07).
- gui._recorded_job fills returncode and the log tail from the
  manifest's latest attempt and its onboarding-<stage>-*.log. Test:
  test_recorded_job_after_restart.

### Hover help and documentation (2026-12-21)

- Hover help: constant names in the stage parameters, configuration and
  detector settings show the long description, type and limits. Text over
  420 characters is cut, with "Click the name for the full description".
  Clicking the name opens the constant in the Docs tab.
- The TOOLS.STATIC detector settings got long descriptions (written from
  static_detector.py). runner passes long_description and the full name.
- Documentation is one Markdown source: new_install/docs/overview.md and
  docs/steps/<stage>.md for all 14 stages. new_install/docs.py generates the
  constants section from default/constants.py, using the
  stage_parameters.RECIPE_GROUPS groups and docs.TOOL_GROUPS
  (TOOLS.STATIC).
- Directives: `<!-- onboarding-constants: recipe ... -->` and
  `<!-- onboarding-docs -->`. Anchors: overview, step-<stage>, constants,
  const-group-<G>, const-<G.NAME>.
- GUI: POST /api/docs returns the rendered sections. The Docs tab shows a
  contents list, the sections and an "Open this step" button per step. The
  stage panel has "Docs for this step". The four old doc-* articles were
  replaced by links into the generated docs. Lang texts 40-530-00385..388;
  00117 was retitled "Onboarding documentation".
- aperocore webapp.render_markdown (additive):
  - `## Title {#id}` anchors;
  - `[text](#anchor)` links;
  - single-line html comments skipped;
  - code blocks without leading/trailing blank lines.
- ARI: ari_docs.expand_includes also expands the onboarding directives.
  build_unregistered_tool_pages appends a description fragment when one
  exists. documentation/descriptions/default/dev_tools/apero_new_inst.md
  holds `<!-- onboarding-docs -->`. apero_queue already followed this
  pattern (queue_info.md).
- Agent rule: documentation/agent/rules/apero.gui.instructions.md (indexed,
  in AGENTS.md, linked from the onboarding rules).
- Tests: test_new_install_docs.py (6) and
  test_gui.py::test_markdown_render_anchors.

### CCF order limits, wave-step constants, test1 refresh (2026-12-21)

- The science CCF (gen_vel.compute_ccf) now passes OBJ.CCF.N_ORD_MAX to
  ccf_calculation_per_order. Orders >= N_ORD_MAX are NaN and are left out of
  the stack (nansum). This changes SPIRou (48 of 49 orders) and NIRPS (71).
- stage_parameters.RECIPE_CONSTANTS lists single constants a recipe reads
  outside its own groups:
  - FP_CHECK_CONSTANTS: apero_shape and wave;
  - WAVE_CONSTANTS: the 7 FP-CCF OBJ.CCF constants, the CAL.EXT.S1D_*
    constants, OBJ.TELL.GEN.CUT_BLAZE_NORM and the FP check.
  These come from a call graph rooted at apero_wave_{ref,night}, checked by
  hand. stage_parameters.selection() and reads() are shared by the review,
  the runner staleness checks and docs.py. General calibration-database and
  file-combining constants (CAL.GEN.DTIME_CHECK, ...) are left out.
- Long descriptions were written for 10 constants: CAL.GEN.CHECK_FP_*,
  OBJ.CCF.BLAZE_NORM_PTILE, MASK_NORM, MASK_PATH, MASK_FMT, BIS_CUT_*, and
  OBJ.TELL.GEN.CUT_BLAZE_NORM.
- Noticed only: the FP mask is loaded from OBJ.CCF.MASK_PATH
  (drs_data.load_ccf_mask, no override), not CAL.WAVE.CCF.MASK_PATH. The
  SPIRou values are the same.
- test1:
  - the scaffold constants.py and keywords.py had the removed names removed;
  - BLAZE_THRES now sits in OBJ.CCF;
  - outputs.discovery was refreshed with discovery.discover and
    update_manifest (revision 455 -> 456, no step status change).
  Backups are in /tmp/coarse_equiv/test1_backup.
- Streamed figures (shared lightbox and FITS viewer, gui_base.css):
  - the mpl.js toolbar is a single flex row, and .mpl-message no longer
    floats or wraps;
  - the viewers reserve a scrollbar gutter.
  The cursor read-out used to wrap, grow the box past its maximum height and
  toggle a scrollbar. mpl.js's ResizeObserver then resized the canvas, so
  the plot jumped on every mouse move.
- Tests: test_new_install_stage_parameters.py.

## 2026-12-21: dark/bad-pixel summary plots, per-step Plots/Log, per-fiber plots

- New summary plots (streamed and added to the recipe summary documents):
  - apero_dark_ref: SUM_DARK_REF_FILES (exposure time against time, per
    group) and SUM_DARK_REF_IMAGE (reference dark and its histogram);
  - apero_badpix: SUM_BADPIX_STATS (bad pixel counts per criterion and the
    flat-ratio histogram with the cuts), plus SUM_BADPIX_MAP;
  - plot_badpix_map: now a 0/1 map titled with the bad fraction (the old
    title "Dark image with red and blue regions" was wrong).
- Processing steps (ref_pre_wave onwards) show Plots (N) and Log buttons,
  like the preprocessing files:
  - /api/step-run (gui.step_run);
  - runner.step_logs matches logs by recipe name and the step's latest
    started/finished window;
  - plots are matched to a step by run-item key or recipe module, inside
    the same window.
  Steps run before this change show 0 plots until they are re-run.
- Per-fiber plots: _stage_plot_entries de-duplicated on (func, title, name,
  run files). The SUM_LOC_IM_CORNER plots had empty titles, so the fiber C
  copy replaced fiber AB.
  - The step inside the run (gui._plot_step_context) is now part of the key,
    e.g. "Check quality for fiber group AB". The step path leaves out the
    Recipe, run list, run item and top module parts.
  - plot_loc_im_corner has a suptitle with the fiber (kind=fibername from
    the three apero_loc recipes).
- Tests: test_recipe_step_plots_and_logs, test_stage_plot_entries_keep_each_step.

## 2026-12-21: optional steps (THERM_REFI) and approving processing stages

- Bug: running a chosen set of steps (Run this step, Run from here, Run all
  with an optional step ticked) checked the keys against a list built from
  recipe names. THERM_REFI/THERM_REFT are named occurrences of apero_thermal,
  so they were never in the list ("Selected run key is unavailable"). Now
  runner._selected_run_keys(every=True) lists every step; the page sends run
  keys (not recipe names) as include_optional. LEAKREF was not affected.
- A run that does not start is also reported next to the step buttons
  (#processing-steps-message); #stage-message is below the activity log.
- Optional label: "Optional step: click to add" / "Optional step added:
  click to remove", with a tooltip (texts 40-530-00372, 389, 390).
- Processing stages (not preprocess) can be approved once every required
  step is complete (gui._required_steps_done, stage_log 'steps_done'),
  whatever the latest run was. Optional steps, pending or failed, never block
  (text 391).
- Tests: runner (single THERM_REFI run), gui (_required_steps_done).

## 2026-12-21: step tree of one recipe step

- Clicking a processing step name (ref_pre_wave onwards) shows that step's
  recipe steps in the step tree, taken from the latest run that ran it.
  Clicking it again shows the latest run of the stage. Before, the tree
  only showed the latest run (e.g. a single THERM_REFI run hid BADREF).
  - stage_log takes an optional 'step' and returns 'tree_step';
  - gui._progress_runs splits the progress file into runs (shared with
    _latest_run_events);
  - gui._step_run_events keeps only the 'ID… <KEY> …' run-list item and its
    parents, without the run list's item list;
  - the page polls with the chosen step, so a running chosen step updates
    live (selectedStepKey is reset when the stage changes);
  - texts 40-530-00392..395.
- Only queue-mode runs (apero_processing run lists) are found. The old
  direct recipe runs in test1 (path Recipe / apero.recipes.…) are not.
- Test: test_step_run_events_show_one_recipe_step. Headless probe:
  /tmp/coarse_equiv/shot/steps_probe.py.

## 2026-12-21: extract_lamps combines all HC and all FP exposures

- Stage 09 is now a step stage like 06-08 (parameterStages):
  - steps HC_COMBINED and FP_COMBINED (runner.lamp_steps, from the reviewed
    HCONE_HCONE/HC_HC and FP_FP raw files with a _pp file);
  - parameters CAL.EXT (RECIPE_GROUPS apero_extract);
  - Plots/Log, step tree, required-steps approval.
- apero_processing cannot combine extractions (apero_extract files arg has
  limit=1 and groups files individually), and EXTQUICK_HC/FP do not exist
  for NIRPS. new_install/lamp_extract.py runs apero_extract in-process for
  each step:
  - arguments: combine=True, quicklook=True, fiber=ref_fiber (the old
    EXTQUICK arguments);
  - progress is recorded as apero_processing does (Recipe / Process run
    list / IDnnnnn KEY files, with drs_startup.PROGRESS_RUN_ITEM);
  - writes runs/extract_lamps_outputs.json; exits 1 on a failed step.
  Command: python -P -m apero.tools.module.new_install.lamp_extract
  runs/extract_lamps.json (the user's PYTHONPATH has '.', so cwd is still
  on the path, as for apero_processing).
- static_wave: the combined extractions (<checksum>_pp_q2dsff_<fiber>) are
  given as "<checksum>.fits", because drs_static.get_q2ds_files replaces
  .fits by _pp_q2dsff_<fiber>.fits. They come first among the candidates
  (the default pair) and the page labels them by exposure count
  (candidates.combined, text 396). Text 397 is the step-label exposure
  count.
- Removed: the static_run.yaml branch of _write_runfile and extract_lamps
  from PROCESSING_TEMPLATE.
- Not run on real data yet. test1 had a per-file EXTQUICK run in progress
  in the user's GUI (pid 1998254) at the time.
- Tests: test_new_install_lamp_extract.py (fake recipe),
  test_prepare_lamp_stage_combines_each_lamp, and the combined pair in
  test_prepare_static_wave_uses_extracted_lamps.
- Fixes after the first real runs on test1 (HC 4 and FP 10 exposures,
  both completed in about 45-50 s):
  - no plots: quicklook apero_extract skips every summary plot. The driver
    now streams its own figure per fiber (lamp_extract.plot_outputs, step
    'Plot combined spectra' inside the run item). The figure shows the
    extracted orders image and three orders as spectra;
  - empty outputs: end_main returns a DrsRecipe.copy, which does not copy
    output_files. The driver now diffs the *_pp_q2dsff_* files of
    red/<night> (spec 'red') before and after each step;
  - running one step dropped the other step from
    extract_lamps_outputs.json; _record now merges by key.
  - test1's two runs recorded no outputs/plots: re-run both steps (combined
    files 69EA86B99Ec = HC, 3444961B5Da = FP).
- Quick-look kept for stage 09 (the user chose it): no wavelength solution
  exists before static_wave. Quick-look skips only BERV, wave, thermal,
  leak, S1D, FP lines and the plots; the extraction is otherwise the same.
  The reason is in the stage description (workflow.py) and in
  docs/steps/extract_lamps.md.
- Extraction plots in quick-look: Plotter.streaming (APERO_QUEUE_PLOTS=1 and
  a stream folder, also used for the mode 0 -> 1 switch). When streaming,
  apero_extract (spirou, nirps_ha, nirps_he) draws SUM_FLAT_ORDER_FIT_EDGES
  and SUM_EXTRACT_SP_ORDER in quick-look too; plot_extract_spectral_order
  plots against pixels when wave is None. gen_ext now also draws
  SUM_EXTRACT_MODEL_BACKGROUND: it was listed in set_summary_plots but never
  called, so nominal summary documents now include it. Non-streamed
  quick-look runs are unchanged. The driver's own stand-in figure
  (plot_outputs) was removed.

### Stage 10 (static_wave): find_recipe fix, test1 run, settings as parameter rows

- Fix: `drs_static.get_q2ds_files` called `find_recipe` with the core tools
  module (`recipe.recipemod`), so `apero_extract_<instrument>.py` was not
  found; it now asks for the recipe of `params['OBS.INSTRUMENT']`.
- Ran stage 10 on test1 with the combined pair (HC 69EA86B99Ec, 4 exposures;
  FP 3444961B5Da, 10 exposures): AB 49/49 orders, 2360 HC lines, rms 81 m/s,
  D = 24.499951 mm; C from the AB cavity, 49/49 orders, rms 92 m/s; wrote
  `static_spirou_wave_ref_{AB,A,B,C}.fits` and `cavity_length_ll_fit.dat`.
- New CDict group `TOOLS.STATIC.WAVE` (default constants, value None,
  onboarding False): 21 constants with description/long_description; they
  document the static yaml wavelength settings (the yaml stays the source of
  the values).
- `runner._static_wave_groups` builds the page rows (fibers, range, solver;
  `WAVE_GROUPS`): value from the run yaml, default from the static template,
  WAVE_FIBER options = extracted fibers. `static_config.groups` replaces
  `parameter_info` (`_yaml_comments` removed). `wave_domain` and
  `wave_approx` can now be set (validated in `_write_static_wave_yaml`).
- Page: `renderWaveSettings` draws the rows with `parameterRow` (hover help,
  docs link, default, Reset, changed count) in `#wave-parameter-groups`;
  fixes per fiber are a collapsible group; `waveOptions` reads the rows;
  `waveRowValid` mirrors the runner checks. Texts 40-530-00398..400.

### Stage 10 (static_wave): guided parts, per-fiber plots and confirmations

- Only one plot was shown: the run uses plot mode 1, so the per-fiber debug
  plot STATIC_WAVE was skipped and SUM_STATIC_WAVE was drawn for the
  reference fiber only (in the `plots` step). Now `ref_solve` draws
  SUM_STATIC_WAVE for the reference fiber and `other_fibers` one per other
  fiber (`_summary_plot` in static_wavelength.wavelength_steps); `plots`
  keeps the debug STATIC_WAVE. Nominal apero_static summary documents now
  hold one figure per solved fiber. definitions.yaml description updated;
  test_static_wavelength_checkpoint expects SUM:AB, SUM:C, STATIC_WAVE.
- The page runs static_wave in four guided parts (`waveParts` in
  onboarding.js; no run-all / Run stage / Start-from controls for this
  stage): 1 load (stop night_reduction), 2 reference fiber (resume the
  night_reduction checkpoint, so the cavity search always reruns; stop
  ref_solve), 3 other fibers (resume ref_solve, stop other_fibers), 4 write
  (resume other_fibers, to the end). The current checkpoints are the
  latest chain (`waveCurrentCheckpoints`: a step's newest checkpoint counts
  only if not older than the step before). A part runs once the part
  before has run and every fiber so far is confirmed.
- Each fiber has a card: its SUM_STATIC_WAVE plot (newest with title
  "fiber X:" made before the solving step's checkpoint), a confirm check
  box (`wave_state.confirmed[fiber] = checkpoint id`, in the draft, so a new
  run needs a new confirmation) and its fixes (moved from the settings).
  Fixes changed since the fiber was solved (`wave_state.runFixes`) block the
  confirmation until the part runs again. Texts 40-530-00401..420.
- Ran test1 stage 10 to `other_fibers` (attempt 6, 31 s): plots for AB
  (rms 81 m/s) and C (rms 92 m/s) in their steps; confirmation and part 4
  left to the user.
- Follow-up: the guided parts are inner tabs (`#wave-tabs`; one part on
  show: the user's choice, else the part to act on; confirming the last
  fiber of a part moves on; texts 40-530-00421..424). Fix: a draft saved
  before the walkthrough had `wave_state: {}`, so `confirmed[fiber]` threw
  "Cannot read properties of undefined (reading 'AB')" when redrawing the
  parts after a run; `loadWaveState` now always gives both maps.

### Docs: constants linked from the steps

- `TOOLS.STATIC.WAVE` is now documented in the constants section
  (`docs.TOOL_GROUPS['apero_static']`; section header "STATIC WAVELENGTH
  SETTINGS" in default constants.py gives the title). Before this, clicking
  a stage 10 setting name opened a missing anchor.
- `docs.link_constants` (applied to overview and step files in
  `docs.sections`) turns inline-code constant/group names into links to
  `const-<GROUP.NAME>` / `const-group-<GROUP>` (full names, unique short
  names, groups; not headings, fenced code or existing links). The
  `onboarding-constants` directive accepts a group name (lists every
  constant); detector_static uses `TOOLS.STATIC`, static_wave
  `TOOLS.STATIC.WAVE`. 118 constant links, none broken.
- Docs-panel links jump without smooth scrolling (the long jump to the
  constants section did not move in headless Chrome with smooth scroll).

## Debug Plots, Looped-Plot Orders and Counters (2026-12-22)

- Audit: onboarding ran recipes in plot mode 1 (summary plots only). WAVEREF
  and WAVE have 12 debug-only plots (cavity, HC difference histogram, FP
  count correction, resolution map, slinky fits, expected lines, fiber
  comparison, bad orders, S1D and weights, CCF loop); LOC, SHAPE, FLAT,
  EXTRACT and CCF have further debug-only plots. THERMAL and LEAK_REF declare
  none (their extraction sub-runs draw extraction plots). LOC_IM_CORNER,
  EXTRACT_MODEL_BACKGROUND and FLAT_RESPONSE_ORDER1/2 have no DEBUG.PLOT
  switch, so nominal mode 2 never draws them; FLAT_ORDER_FIT_EDGES1,
  FLAT_BLAZE_ORDER1 and CCF_SWAVE_REF default to False. Not changed.
- `APERO_PLOT_STREAM_DEBUG=1` (set by the runner for every stage except
  preprocess and the checkpointed static stages): a streamed run uses plot
  mode 2, ignores the DEBUG.PLOT switches, draws undeclared plots of shared
  functions instead of raising, skips (warning 10-100-01005) a failing debug
  plot, never prompts, and `plotloop` draws one element (the middle one).
  The first loop of a plot call saves its inputs
  (`apero/plotting/loop_replay.py`, `<stream>/loops/<pid>-<n>.pkl`,
  ParamDict via its own reducer, float64 images >= 1e6 pixels as float32,
  limit `APERO_PLOT_LOOP_MAX_MB`, default 160); the streamed index entry has
  `loop = dict(loops=[dict(labels, index)], replay | reason)` (mpl_stream
  copies `gui_info['loop']`). Nominal runs and apero_queue are unchanged.
- `/api/stage-plot-loop` redraws other elements in a subprocess
  (`python -P -m apero.plotting.loop_replay <pkl> <indices> <outdir>`,
  profile DRS_UCONFIG, cached in `<stream>/loops/out/<stem>-<indices>`);
  `/api/stage-figure` accepts `loop_file` for the interactive figure. The
  viewer head shows "Plot N of M" (40-530-00431) and, for looped plots, an
  Order chooser with Previous / Next (40-530-00425..430). A debug plot and
  its identical SUM_ twin are listed once (the copy with loops stays).
- The stage rail shows "01/14". Stages 07/08/11/12 are named "... before /
  after static wavelength".

## Review Stage and Report (2026-12-22)

- `review.py` builds the review (`/api/review`) of the eight calibration
  stages (detector_static … night_post_wave): status, attempts, flags
  (error: not completed, QC failed, step failed; warning: step stale or not
  run, static wavelength orders missing or a fiber copied; info: optional
  step not run, no review plot), the quality control of each step's latest
  run (log database `QC_*` columns inside the step's run window; product
  `QCC*` cards when a stage has no steps), key values (badpixel fractions,
  LONBO, SHAPE_DX/DY) and the parameters changed from the base instrument
  (stage constants, configuration decisions, static settings and fixes).
  No absolute paths. The static wavelength products now carry informational
  QC cards (`static_wavelength.solution_qc`).
- The review plots are chosen in `apero/plotting/definitions.yaml`:
  `onboarding: review: [{stage, rank, most, check}]` (22 plots; the latest
  `most` copies are shown with their `check` text).
- The page needs a mark (Looks right / Needs attention, with a note) on
  every stage; marks are saved in the draft (`review_state`). Incomplete
  stages block the approval; QC or step failures block it unless the
  override is ticked with a note (warned: may break APERO).
  `review.validate` checks this again server side; the approved decision
  stores marks, notes, override and the stages overridden.
- `review_report.py` writes `<workspace>/review/<instrument>_onboarding_review.pdf`
  (matplotlib Figure + PdfPages, no pyplot; summary, parameters, one text
  page per stage, plots two per page at 120 dpi; about 10 MB / 6 s for test1)
  and `review.json`. `/api/review-report` writes it with the approved
  decision or the page's draft marks (`review.draft`) and returns the PDF;
  Publish writes the approved one before recording the publication. Texts:
  40-530-00432..00489.
- `loop_replay` and `review` no longer import profile-dependent modules at
  import time (the CLI starts without DRS_UCONFIG).
- test1's manifest still has the old empty review completion; it has not
  been re-reviewed with the new page.

## Publish and the paper-style review report (2026-12-22)

- `review_report.py` now uses reportlab (pinned 4.5.1 in apero-drs, as in
  apero-ri): title page with abstract, contents (also the PDF outline),
  numbered sections (summary, changed parameters, one per stage with a
  description, assessment, QC table, key values, parameters used grouped by
  shaded sub-headings, numbered figures with description + "Check:"
  captions). Plots as JPEG (quality 90, <= 1400 px): test1 57 pages,
  5.8 MB, 7 s. Texts 40-530-00498..00527.
- `publish.py`: `dry_run` stages every text file in
  `<workspace>/publish/staging/` (user edits in `publish/edits/` win),
  writes `plan.json`; `apply` copies into the running checkout (refused on
  conflicts, stale plan or changed registration files; edited files backed
  up in `publish/backup/`), `undo` restores (refused once committed).
  New files: instrument (scaffold renamed, config gets
  `OBS.INSTRUMENT_BASE`), `recipes/<new>/`, `tools/recipes/<new>/`,
  `runfiles_<new>.py`, `<new>_static.yaml` (detector + wave run yamls).
  Edits: apero info.yaml, select.py, drs_run_ini.py, aperocore info.yaml.
  Assets: base asset folders from the workspace assets (`_pp_`, `.tmp`,
  tarballs and dot files excluded; reset/runs renamed).
- `publish_verify.py` (subprocess, PYTHONPATH = checkout): registration,
  modules, recipes, language tables, run files, static yaml, assets, and
  constants/keywords equal to base + onboarding profile values (profile
  groups and DEBUG excluded). On a /tmp copy of the checkout with test1:
  all 11 checks pass, 1100 values equal.
- Git steps (branch onboarding_<new>, commit with `git commit -- <paths>`,
  push, gh pr create or compare URL) and the asset upload
  (`apero_assets.py update-remote`, background, `publish/assets.log`);
  each can be skipped or marked done; `publish.completion` gates the stage.
- `OBS.INSTRUMENT_BASE` (default None) added to default config;
  `gen_pp.preprocessing_plan` uses it (drs_startup, drs_queue_gui).
- GUI: `/api/publish*`, scoped `/api/fits/info|image|table` (GET with a
  query, only plan files, 404 before the publish page) and `/api/fits/plot`.
  Texts 40-530-00528..00583. Tests: `test_new_install_publish.py`.
- Not run on the real checkout or test1 (scratch bed:
  /tmp/coarse_equiv/publish/make_bed.sh).

## CLI review and publish; apero_add_instrument retired (2026-12-22)

- `apero_add_instrument.py` removed (it edited the old instrument list in
  base.py and was referenced nowhere); `apero_new_inst.py publish` replaces it.
- New CLI commands: `review [--report]` and `publish
  state|dry-run|apply|undo|verify|git|step|assets`. `transition` now checks
  review marks (review.complete), publish completion and partial runs like
  the GUI. The GUI publish state/apply sequences moved to
  `gui.publish_summary` / `gui.publish_apply` (shared with the CLI).
- Fixed the GUI publish `KeyError: 'can_complete'`: the page progress has no
  `can_complete`; the gate is now `publish.check_available` (controller).
- Full CLI flow checked on a scratch copy of test1 (/tmp): dry run 155 files,
  apply, verify 11/11, branch + commit (45 files), skips, undo refused after
  the commit, publish completed.

## mini_run2.ini on spirou_xxs_08 (2026-12-23)

- `.ini` run files processed nothing but the ARI task: `drs_processing` reads
  `params['RUN_RECIPES']` / `['SKIP_RECIPES']` (the yaml format) and the ini
  reader never built them. `drs_startup.read_runfile_ini` now collects the
  `RUN_{short}` / `SKIP_{short}` lines into those dicts (general keys excluded
  with `run_params.EXCLUDE_RUN_KEYS`).
- The asset `.ini` run files predate the LOC de-duplication
  (LOCREFCAL/LOCREFSCI, LOCCAL/LOCSCI): `run_params.LEGACY_RECIPE_NAMES` maps
  them to LOCREF / LOC (run if any, skip only if all). Other asset `.ini` files
  also lack newer recipes (PP_FPHC1..., LBL, EXT_FPHC1...) that the `.yaml`
  files have; the `.yaml` files are the maintained format.
- Tests: tests/test_drs_startup_runfile.py.
- Also fixed two invalid escape sequences (ari_core.py, visu_info_plots.py).

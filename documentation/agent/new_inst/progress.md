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
- Coarse wavelength already contributed methodology to
  `apero_static_spirou.py`. The current package may use changed algorithms,
  but onboarding must still convert its result into the APERO static files
  and update mechanism expected by that recipe. Preserve per-fiber solutions
  and test the exact units, headers, shapes, cavity conventions and
  static-asset round trip; standalone coarse-wave output is not the final
  APERO product.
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
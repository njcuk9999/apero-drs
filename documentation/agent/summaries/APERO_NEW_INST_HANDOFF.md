# APERO New Instrument Onboarding Handoff

## Task

Build `apero_new_inst.py` as a resumable, profile-free instrument onboarding
walkthrough. It should guide users from a new workspace and raw-data review
through isolated scaffold creation, configuration, static calibration,
preprocessing, reference/night calibrations, extraction, wavelength setup,
review and explicit publishing.

The original objective is documented in
`documentation/agent/new_inst/first_prompt.md`. The continuing checklist is in
`documentation/agent/new_inst/todo.md`, and the detailed status is in
`documentation/agent/new_inst/progress.md`.

Keep nominal APERO behavior unchanged. Onboarding belongs in
`apero-drs/apero/tools/module/new_install`; the command entry point remains in
`apero-drs/apero/tools/recipes/dev/apero_new_inst.py`. Staging, resets,
publishing and network access require explicit actions.

## Current Implementation

### Foundation

- A loopback-only GUI and profile-free CLI open/create isolated workspaces.
- The workspace manifest is versioned, locked and revision-checked.
- Manifests can use supported versions 1 and 2. Unsupported future or malformed
  versions are rejected without resetting the workspace.
- Protected roots prevent workspace overlap with raw, profile, source and
  other selected areas.
- Raw scanning is bounded and read-only. Observations retain uncertainty and
  revalidation metadata instead of guessing DPRTYPE classifications.
- Scaffold copies base-instrument source into the workspace before Configuration.
  Reopening preserves files added under the scaffold.

### Guided UI

- Raw, Scaffold, Configuration and execution stages use dedicated panels.
- Raw and completed stages expose reopening/edit actions without duplicate
  generic panels.
- Configuration has separate Constants, Keywords, Files, Recipes and Sequences
  views.
- Configuration rows expose visible APERO name, value, Keep/Remove and a
  Completed button.
- Existing and new constants, keywords, files, recipes and sequences use the
  shared Add/Edit dialog.
- Edit operations change the staged draft/isolated source; they must not add a
  duplicate definition.
- Sequence recipe selection is in the Edit dialog rather than in the table.
- File hkey editing includes generated APERO identifiers such as `KW_DPRTYPE`.
- Configuration and execution stages show an indeterminate loading bar and
  aria-busy state while preparing settings.

### Draft And Error Handling

- UI draft saving includes current stage, selected headers, classifications,
  cards and configuration review items.
- Configuration drafts preserve editable fields rather than rediscovered source
  documentation. A saved draft takes precedence over an older completed
  Configuration decision when reopening the review.
- HTTP request size is bounded at 1 MiB. Draft size is bounded at 512 KiB.
- Oversized requests return a localized size-limit response instead of generic
  request unavailable text.
- HTTP 409 conflicts preserve the server's actual reason instead of replacing
  every conflict with stale-workspace text.
- Transport failures distinguish server-unavailable recovery from stale drafts.

### Detector Static

- Detector Static setup starts automatically when its stage is reached.
- Its parameter surface is one-column and accepts typed engineering-flat paths.
- Engineering-flat browsing lists real directories and selectable FITS files.
- Manual FITS paths remain supported.
- Setup loading state is reset on success, failure and workspace changes.

### Source Persistence

- Configuration approval validates and applies staged constant, keyword, file,
  recipe and sequence decisions.
- Existing names and groups remain immutable in the Edit dialog.
- Sequence occurrence membership and shared recipe entries are preserved.
- Recipe descriptions prefer a readable short description and keep full long
  documentation in the Docs view.

## Main Changed Files

- `apero-drs/apero/tools/module/new_install/workspace.py`
- `apero-drs/apero/tools/module/new_install/gui.py`
- `apero-drs/apero/tools/module/new_install/discovery.py`
- `apero-drs/apero/tools/module/new_install/scaffold.py`
- `apero-drs/apero/tools/module/new_install/static/index.html`
- `apero-drs/apero/tools/module/new_install/static/onboarding.js`
- `apero-drs/apero/tools/module/new_install/static/onboarding.css`
- `apero-core/aperocore/drs_lang/tables/default_text.py`
- `apero-drs/tests/test_new_install_gui.py`
- `apero-drs/tests/test_new_install_workspace.py`
- `documentation/agent/new_inst/progress.md`

## Verified Workspaces

The real workspace
`/scratch2/spirou/misc/test_apero_new_inst/test1` was inspected read-only.
It is a valid version-1 workspace at revision 334, and Configuration is
completed. It must be opened with the updated server rather than reset or
recreated.

No calibration, profile reset, source publication or existing-workspace file
mutation should be performed unless the user explicitly requests it.

## Validation Results

Latest focused browser and workspace suites:

```text
82 passed, 1 skipped
```

The browser lifecycle covers opening workspaces, Raw, Scaffold, Configuration,
shared Edit/Add dialogs, Detector Static, engineering-flat selection and
sequence preservation.

Useful focused commands:

```bash
PYTHONPATH="apero-core:apero-drs" /home/cook/miniconda3/envs/apero-env-08/bin/python -m pytest apero-drs/tests/test_new_install_gui.py apero-drs/tests/test_new_install_workspace.py -q --tb=short
node --check apero-drs/apero/tools/module/new_install/static/onboarding.js
/home/cook/miniconda3/envs/apero-env-08/bin/python -m py_compile apero-drs/apero/tools/module/new_install/gui.py apero-drs/apero/tools/module/new_install/workspace.py apero-drs/apero/tools/module/new_install/discovery.py apero-drs/apero/tools/module/new_install/scaffold.py
git diff --check
```

## Remaining Work

The largest remaining tasks are in `documentation/agent/new_inst/todo.md`:

- Run Detector Static, preprocessing and each calibration stage on real data.
- Add real QC and approval evidence for detector, reference and nightly stages.
- Run and verify reference/night runfile generation and real execution.
- Complete static wavelength integration with the existing coarse-wavelength
  tooling and APERO static file contract.
- Complete real extraction, wavelength and remaining reference/night runs.
- Add PDF/shareable review and explicit publish/install workflows.
- Complete per-fiber static wavelength, units, header, cavity and dimensions
  round-trip tests.
- Exercise real queue, Slurm, accessibility and browser flows.
- Complete tunable-parameter metadata and interactive plot/checkpoint
  registration across nominal recipes.
- Update the repository agent instructions so new nominal recipe features
  automatically participate in onboarding without breaking normal processing.
- Review real plot captions and finish or retire the NIRPS HE sky-correction
  TODO scaffold.

## Continuation Guidance

1. Start from the latest browser and workspace tests before changing UI behavior.
2. Preserve isolated-workspace and protected-root boundaries.
3. Do not assume 409 means stale revision; preserve the server's actual error.
4. Keep Configuration drafts compact: only editable state belongs in the draft.
5. Preserve version-1 compatibility unless the schema truly changes.
6. Re-run a narrow test immediately after the first edit, then expand validation.
7. Do not run or approve real calibration stages on the user's existing
   commissioning workspace without explicit request.

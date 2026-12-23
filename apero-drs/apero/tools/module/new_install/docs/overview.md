## Onboarding a new instrument {#overview}

`apero_new_inst.py` walks you through adding a new instrument to APERO. You
start from an existing APERO instrument (the **base instrument**, for example
SPIRou or NIRPS), copy its definitions into an isolated **workspace**, teach
APERO what your raw files are, and then run the calibration chain one step at
a time. Each step is reviewed (plots, logs, products) before the next one can
start, so problems are found where they appear rather than at the end.

Nothing outside the workspace is changed. The APERO source tree, your normal
APERO profiles and the raw data are read but never edited. Recipes run in an
isolated onboarding profile inside the workspace. Only the final
[Publish](#step-publish) step, and only on an explicit request, copies the
result out of the workspace.

### Starting the GUI

```bash
apero_new_inst.py gui --port 8765
```

Open the printed address (`http://127.0.0.1:8765/...`) in a browser on the
same machine; the server only listens on the local loopback interface. Use an
SSH tunnel to reach it from another computer. `--headless` starts the server
without opening a browser, and `--kill` stops a server still holding the
port. The same stages can be scripted with the `init`, `scan-raw`,
`prepare`, `run-stage`, `transition`, `review` and `publish` sub-commands
(see `apero_new_inst.py --help`); the GUI calls the same code.

### The steps

The onboarding is a fixed sequence of steps. A step only becomes available
when the steps it depends on are complete.

- [Workspace](#step-workspace): create or open the isolated workspace.
- [Raw data](#step-raw): identify every kind of raw file from its headers.
- [Instrument scaffold](#step-scaffold): copy the base instrument
  definitions into the workspace.
- [Configuration](#step-configuration): review the copied constants,
  keywords, file definitions, recipes and sequences.
- [Detector static calibration](#step-detector_static): build the detector
  products (median dark, flat response, dark current model, hot pixels).
- [Preprocessing](#step-preprocess): preprocess every raw file.
- [Reference calibrations before static wavelength](#step-ref_pre_wave):
  reference dark, bad pixels, localisation, shape, flat (and optional thermal/leak).
- [Night calibrations before static wavelength](#step-night_pre_wave): the
  same calibrations for the night.
- [Extract lamps](#step-extract_lamps): extract all the HC exposures
  combined, and all the FP exposures combined.
- [Static wavelength calibration](#step-static_wave): a first wavelength
  solution per fiber from the extracted lamps, in guided parts (reference
  fiber, then the other fibers, each plot confirmed, then the files).
- [Reference calibrations after static wavelength](#step-ref_post_wave):
  the reference wavelength solution (and optional telescope thermal).
- [Night calibrations after static wavelength](#step-night_post_wave):
  the nightly wavelength solution (and optional telescope thermal).
- [Review](#step-review): check each calibration stage (quality control,
  key values, chosen plots, parameters changed from the base instrument),
  mark every stage and approve; **Download report** writes a PDF for the
  APERO developers.
- [Publish](#step-publish): a dry run of the new instrument (file tree,
  text editor, FITS viewer), then copy it into the APERO checkout, check it,
  commit, push, open a pull request and upload the assets.

The full list of tunable constants is in [Constants](#constants).

### The page layout

- **Top bar**: the tabs jump to a part of the onboarding (Workspace, Raw
  data, Scaffold, Configuration, Calibration, Wavelength, Review, Publish).
  **Info** returns to the start page and **Docs** shows this documentation
  (this overview, each step and every constant). The buttons on the right
  toggle the theme, refresh the page, list the logs of the session, show
  the open workspace and its revision (**Info**), and shut the GUI down.
- **Stage list** (left): every step with its state. A step is *pending*
  until it is completed, *running* while its command runs, *completed* once
  you approved it, and *stale* when an earlier step was edited after it was
  completed (it must be reviewed or run again).
- **Stage panel** (centre): what the step does, its settings, its run
  controls and its results. **Docs for this step** opens the documentation
  of the step you are on.
- **Step activity** (bottom): the console of the running command, the step
  tree with per-step status and duration, and the plots streamed by the run.

### Running a processing step

Processing steps (from [Detector static calibration](#step-detector_static)
on) share the same controls:

- **Parameters**: the constants read by the recipes of the step, grouped as
  in `constants.py`. Hover a name for its full description, type and limits;
  click it to open the constant in the Docs tab. A changed value is saved
  in the workspace, used from the next run, and written into the new
  instrument's constants. **Reset** returns a value to the base-instrument
  default. All steps share one set of values (APERO has one value per
  constant), so a change made here also applies to later steps that read
  the same constant. Steps that read a changed constant are marked
  *Parameters changed since this step ran*.
- **Steps**: the recipes (or internal steps) of the stage in run order.
  Run one step, run from a step to the end, or run all steps. Optional steps
  (for example thermal or leak correction) are only run once added (click
  *Optional step: click to add*). They never block the next stage: once
  every required step is complete, **Review results and continue** shows,
  even if an optional step was not run or failed. Click a step name to
  show its recipe steps (from its latest run) in the step tree below; click
  it again to go back to the latest run of the stage. Next to each step,
  **Plots (N)** opens the figures of its latest run and **Log** its recipe
  log (a step that ran a recipe several times, for example once per fiber,
  has a list to pick the log).
- **Plots**: the calibration stages draw the debug plots of each recipe as
  well as its summary plots. The viewer shows *Plot N of M* (previous /
  next cycle round). A plot that loops over orders shows one order (the
  middle one); pick another with **Order** (or Previous / Next) and it is
  drawn from the inputs the run saved. Very large inputs (over
  `APERO_PLOT_LOOP_MAX_MB`, 160 MB by default) are not saved, so those plots
  show only the drawn order.
- **Start from / Stop after** (detector static): each
  internal step saves a checkpoint, so you can stop after a step, inspect
  its plots, change a setting and resume from a saved checkpoint instead of
  starting again. A setting used by an earlier step needs an earlier start
  point. Static wavelength uses the same checkpoints but runs in guided
  parts instead (each fiber plot confirmed before the next part; see
  [Static wavelength calibration](#step-static_wave)).
- **Stop run**: stops the running command (and the recipes it started). You
  can then change parameters or files and run again.
- **Plots**: the summary figures of the recipes (those also kept for the
  recipe summary documents) are streamed into the page while the run goes
  on. Click a figure to open the plot viewer (zoom, step through the
  figures of the run, and read the figure description).
- **Logs**: the console shows the run as it happens; the **Logs** button in
  the top bar lists the logs of every run of the session.

When a run has finished without errors, **Review results and continue**
appears. Look at the plots and the log first: approving records the
products and the run file as the evidence of the step, marks the step
completed and opens the next one. If you are not happy, change parameters
and run again; nothing is recorded until you approve.

**Edit or rerun this step** reopens a completed step. The later completed
steps are then marked stale, because they used the products of the step you
are changing.

### What is in the workspace

- `workspace.json`: the versioned, locked manifest with every decision,
  attempt and approval (the GUI and the command line both use it; each
  change bumps its revision, so two pages cannot overwrite each other).
- `instruments/<name>/`: the isolated copy of the instrument definitions
  (constants, keywords, file definitions, recipe definitions).
- `profile/` and `profile_data/`: the isolated APERO profile the recipes run
  in (its raw, tmp, reduced, calibration and asset directories and its
  logs).
- `runs/`: the run files (`.yaml`) each step was started with.
- `jobs/`: the console log of every run started from the GUI.
- `plots/<step>/`: the streamed figures and their index.
- `progress/<step>.jsonl`: the step tree of each run.
- `checkpoints/`: the saved checkpoints of the detector static and static
  wavelength steps.

### Safety {#safety}

- The workspace must not overlap the raw directory, the APERO checkout or
  any **excluded location** you add when creating it.
- Recipes are not confined by a file-system sandbox; onboarding keeps their
  outputs in the workspace by giving them an isolated profile.
- Resetting a workspace, rerunning an approved step and publishing all need
  an explicit action (and a typed confirmation for a reset).

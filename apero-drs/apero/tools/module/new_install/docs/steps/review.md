## Review {#step-review}

Look back over every calibration stage before anything leaves the
workspace. Mark each stage as *Looks right* or *Needs attention*, then
approve the review.

### What the page shows

- **The run**: the onboarded and base instruments, the APERO version and
  the raw files by DPRTYPE.
- **Parameters changed from the base instrument**:
  - the stage constants changed in a **Parameters** panel (base value, new
    value and the stages whose recipes read them);
  - the configuration decisions that differ from the base instrument
    (added, changed and removed definitions);
  - the static settings changed in the
    [Detector static](#step-detector_static) and
    [Static wavelength](#step-static_wave) stages, and the order fixes of
    the static wavelength solution.
- **Parameters used**: every constant and setting each stage runs with,
  one table per stage (changed values highlighted; **Show only changed
  values** hides the rest).
- **One card per calibration stage**, from
  [Detector static](#step-detector_static) to
  [Night calibrations after static wavelength](#step-night_post_wave):
  - the stage status and its number of runs (attempts);
  - the flags (see below);
  - the quality control of the latest run of each step (failed checks
    first);
  - key values read from the products, for example the bad-pixel
    fractions, the number of orders localised and the shape transform;
  - the plots to check, each with what to look for. Click a plot to open
    it in the plot viewer.

The plots shown for each stage are chosen in the plot definitions
(`onboarding: review:` in `apero/plotting/definitions.yaml`). Only the
latest run of each step counts (plots of earlier runs are left out), and
for the wavelength solution only the last iteration of each fiber is shown.
A chosen plot that was not drawn is listed under the plots.

### Flags

- **Errors**: the stage is not completed; a quality control check failed;
  a step of the stage failed.
- **Warnings**: a step is stale (its inputs changed since it ran); a
  required step was not run; the static wavelength solution misses orders,
  or one fiber copies another.
- **Information**: an optional step was not run, or no review plot was
  drawn.

### Marks, notes and approval

- One stage is open at a time. *Looks right* closes it and opens the next
  stage still to mark; **Next review stage** does the same after a note.
- Every stage needs a mark. A stage marked *Needs attention* needs a note
  saying what is wrong; the note goes in the report.
- The marks and notes are saved with the workspace draft, so the review can
  be finished later.
- Every stage must be completed before the review can be approved.
- A failed quality control check or a failed step blocks the approval. To
  approve anyway, tick the override and explain it in a note. **An
  override may break APERO**: the later recipes trust these calibrations.

### Report

**Download report** writes a PDF report of the review, laid out like a
paper:

- a title page with an abstract (the instrument, the base instrument, the
  number of stages marked as looking right, the errors and warnings, the
  changed parameters) and a table of contents;
- **Review summary**: the run and a table of every stage with its status,
  mark and flags, then the notes and any override;
- **Parameters changed from the base instrument**;
- one section per calibration stage: what the stage does, the reviewer's
  assessment and flags, the quality control table, the key values, every
  parameter used (changed values shaded, grouped as on the page), and the
  review plots as numbered figures. Each caption describes the plot and
  says what to check.

A `review.json` copy holds the same data. Neither has a file path of this
computer. Send the report to the APERO developers with the published
instrument. [Publish](#step-publish) keeps a copy.

### Confirm and continue

Approve the review, then continue with [Publish](#step-publish).

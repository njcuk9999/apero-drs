## Preprocessing {#step-preprocess}

Run `apero_preprocess` on every raw file of the night. Preprocessing turns a
raw detector read-out into a clean image that the calibration recipes can
use:

- it checks the file (exposure-time and dark quality control, and a
  corruption check that looks for the known hot pixels in place and for
  excess row/column noise in the unilluminated amplifiers);
- it removes the per-amplifier offsets with the reference pixels, the
  correlated (1/f) read-out noise, the common amplifier pattern measured on
  the dark amplifiers and the amplifier bias model from
  [Detector static calibration](#step-detector_static);
- it corrects the capacitive coupling between neighbouring pixels and masks
  cosmic rays from the slope variance and intercept of the up-the-ramp fit;
- it resolves the target of science observations (name, Gaia ID and
  astrometry) and writes a preprocessed (`_pp`) file into the onboarding
  profile.

### What runs

<!-- onboarding-constants: apero_preprocess -->

### In the GUI

- **Raw files**: one row per raw file with its state (*N of M files
  preprocessed*). **Run this file** preprocesses one file, **Run remaining
  files** the files not yet done, and **Run all files** every file again.
- Next to each file, **Plots (N)** opens the figures of the latest run of
  that file and **Log** opens its recipe log (at its end).
- **Parameters** lists the preprocessing constants (`PP`). After a change,
  run a few representative files (a dark, a flat, a lamp, a science file)
  before running all files again.
- **Stop run** stops the run; the files already done keep their products.

### What to check

- Every file passes quality control (failed files are named in the log; a
  corrupt or aborted exposure is expected to fail).
- The preprocessing quality-control plots: the hot pixel signal-to-noise
  and the normalised RMS of each file against their thresholds.
- Darks are dark (no light leak) and lamp files are not saturated.

### Confirm and continue

When all files have run, **Review results and continue** records the
preprocessed files. Continue with
[Reference calibrations before static wavelength](#step-ref_pre_wave).

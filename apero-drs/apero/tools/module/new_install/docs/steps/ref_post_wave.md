## Reference calibrations after static wavelength {#step-ref_post_wave}

Run the reference calibrations that need a wavelength solution. Starting
from the static solution of
[Static wavelength calibration](#step-static_wave), `apero_wave_ref` makes
the reference wavelength solution of the instrument.

### What runs

- `apero_wave_ref`: from the reference HC and FP exposures, it measures the
  HC and FP line positions, fits the FP cavity length against wavelength and
  the per-order wavelength solution of the reference fiber, then solves the
  other fibers and measures the FP CCF drift between fibers. It also builds
  the resolution map and, if enabled, a new FP CCF mask.
- `apero_thermal` (THERM_REFT, optional): the telescope thermal background
  (it needs a wavelength solution).

The constants these recipes read:

<!-- onboarding-constants: apero_wave_ref apero_thermal -->

### What to check

- The number of HC and FP lines used in each order, and the per-order
  residuals.
- The cavity fit: smooth, with small residuals.
- The difference between fibers (FP CCF drift) is within the quality-control
  limit (`CAL.WAVE.CCF.RV_THRES_QC`).
- The resolution map: a smooth resolution across the detector.

### Confirm and continue

Approve with **Review results and continue**. Continue with
[Night calibrations after static wavelength](#step-night_post_wave).

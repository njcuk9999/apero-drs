## Static wavelength calibration {#step-static_wave}

Find a first wavelength solution for every fiber from the HC and FP spectra
extracted in [Extract lamps](#step-extract_lamps), without any prior
solution. The result is the *static* wavelength reference that the nominal
wavelength recipes start from in
[Reference calibrations after wavelength](#step-ref_post_wave).

The FP peaks are evenly spaced in frequency: peak number `M` of an order
sits at wavelength `cavity / M`, where the cavity length is (almost)
constant. The solver uses the HC lines (absolute wavelengths from a line
catalogue) to fix the integer `M` of the FP peaks in each order and the
cavity length, and then uses every FP peak to solve each order precisely.

### The internal steps

- **Build HC line catalogue**: the HC line list (by default Redman et al.
  2011, read from disk or downloaded from VizieR once).
- **Get extracted HC and FP**: load the spectra of the reference fiber and
  the other fibers.
- **Search FP cavity (reference fiber)**: find the cavity length and the
  peak numbering of the reference fiber from scratch.
- **Solve reference fiber**: fit the wavelength solution of every order of
  the reference fiber.
- **Solve other fibers**: solve the other fibers, starting from the cavity
  of the reference fiber (or each one on its own when **Solve every fiber on
  its own** is ticked).
- **Plot wavelength solutions**: the residual and summary plots.
- **Write static wavelength files**: the `static_*wave_ref_*` files written
  into the calibration assets of the onboarding profile, one per fiber.

Each internal step saves a checkpoint (see **Start from / Stop after** in
the [overview](#overview)).

### Solver settings and fixes

- **Reference fiber**: the fiber solved blind (usually the combined science
  fiber, e.g. `AB`); **Fibers to solve**: the fibers to solve (empty: every
  science fiber and the reference fiber).
- **Fixes per fiber**, used after a first run when the plots show a wrong
  solution:
  - **Orders left out**: orders the solver must skip (no lines, saturated,
    contaminated);
  - **Integer M of an order**: force the peak number of one order (as shown
    by the plots of a run, with the **Offset of that run**);
  - **Cavity length**: force the cavity length (nm) instead of searching it.

### What to check

- The cavity search finds one clear solution for the reference fiber.
- The residuals of every order are small and flat across the order; an
  order with a jump of one FP peak has a wrong `M` (fix it and rerun from
  the solve step).
- The solutions of the fibers agree with each other.

### Confirm and continue

When the static files are written, approve with **Review results and
continue**. Continue with
[Reference calibrations after wavelength](#step-ref_post_wave).

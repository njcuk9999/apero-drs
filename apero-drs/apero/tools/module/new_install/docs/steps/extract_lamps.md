## Extract lamps {#step-extract_lamps}

Extract the hollow-cathode (HC) and the Fabry-Perot (FP) exposures of the
night with the calibrations made so far. All the HC exposures are combined
into one image before the extraction, and so are all the FP exposures. The
[Static wavelength calibration](#step-static_wave) solves the first
wavelength solution from these two combined spectra.

### What runs

Two steps, each a quick-look `apero_extract` (reference fiber) of the
preprocessed files of the night, with `--combine`:

- `HC_COMBINED`: every HC exposure (`HCONE_HCONE`, `HC_HC`) combined;
- `FP_COMBINED`: every FP exposure (`FP_FP`) combined.

#### Why quick-look

This stage runs before any wavelength solution of the instrument exists (the
[Static wavelength calibration](#step-static_wave) makes the first one from
these spectra). Quick-look skips only what needs a wavelength solution:
- the barycentric correction;
- the thermal and leak corrections;
- the S1D spectra and the FP reference lines;
- the summary plots, unless they are streamed to a GUI.

The extraction itself is the same as a nominal one: background model,
straightening, optimal extraction, flat and blaze. A nominal extraction
would have to use the base instrument's static wavelength solution, which
fails for an instrument with a different order layout. It would also need
the optional THERM_REFI. The nominal HC and FP extractions are made by
`apero_wave_ref` in
[Reference calibrations after static wavelength](#step-ref_post_wave), with the
static solution.

`apero_processing` runs one extraction per file, so the onboarding tool runs
these two itself (`lamp_extract.py`). The steps, plots and logs show as for
the other stages. A combined extraction is named after a checksum of its
files (`<checksum>_pp_q2dsff_<fiber>.fits`). The static wavelength stage
picks the combined pair by default and names it by its number of exposures.

The constants of the extraction (`CAL.EXT`) are this stage's parameters. They
are also read by `apero_flat` in
[Reference calibrations before static wavelength](#step-ref_pre_wave):
changing one here marks that step as run with older parameters.

### In the GUI

- **Steps** lists `HC_COMBINED` and `FP_COMBINED` with the number of
  exposures each one combines. Run one, or run both; **Plots (N)** and
  **Log** show the latest run of a step, and clicking a step name shows its
  recipe steps in the step tree.

A quick-look extraction normally makes no plots. When its figures are
streamed to the page (as here), `apero_extract` draws its summary plots
anyway:
- the model of the image and the background (`SUM_EXTRACT_MODEL_BACKGROUND`);
- for each fiber, one order before and after straightening
  (`SUM_FLAT_ORDER_FIT_EDGES`);
- for each fiber, one extracted order (`SUM_EXTRACT_SP_ORDER`, against
  pixels because no wavelength solution exists yet).

### What to check

- Both spectra have the expected number of orders for every fiber.
- The HC shows sharp, unsaturated lines and the FP a regular comb of peaks
  in every order; orders with no light are expected at the band edges.
- The log lists any exposure rejected from a combination (an exposure much
  fainter or brighter than the others).

### Confirm and continue

Once both steps are complete, approve with **Review results and continue**.
Continue with [Static wavelength calibration](#step-static_wave).

## Extract lamps {#step-extract_lamps}

Extract one hollow-cathode (HC) and one Fabry-Perot (FP) exposure of the
night with the calibrations made so far. The
[Static wavelength calibration](#step-static_wave) solves the first
wavelength solution from these two spectra.

### What runs

- `apero_preprocess` on the HC (`HCONE_HCONE`) and FP (`FP_FP`) files of
  the night (if they are not already preprocessed);
- a quick extraction (`EXTQUICK_HC` and `EXTQUICK_FP`) of the HC and the FP
  with the localisation, shape and flat of the night.

The constants of the extraction (`CAL.EXT`) are listed with
[Reference calibrations before wavelength](#step-ref_pre_wave) (they are
read by `apero_flat` and by every extraction).

### What to check

- Both spectra have the expected number of orders for every fiber.
- The HC shows sharp, unsaturated lines and the FP a regular comb of peaks
  in every order; orders with no light are expected at the band edges.

### Confirm and continue

Approve with **Review results and continue**. Continue with
[Static wavelength calibration](#step-static_wave).

## Night calibrations before static wavelength {#step-night_pre_wave}

Run the night calibrations that do not need a wavelength solution (APERO's
`calib_seq`). Night calibrations describe the instrument on the night of the
observations; they are compared with the reference calibrations made in
[Reference calibrations before static wavelength](#step-ref_pre_wave).

### What runs

- `apero_badpix`: the bad pixel and background maps of the night.
- `apero_loc`: the order localisation of the night.
- `apero_shape`: the local shape transform of the night (relative to the
  reference FP).
- `apero_flat`: the flat and blaze of the night.
- `apero_thermal` (THERM_I, optional): the internal thermal background.

The constants these recipes read:

<!-- onboarding-constants: apero_badpix apero_loc apero_shape apero_flat apero_thermal -->

### What to check

The same products as the reference step, now for the night: compare them
with the reference ones. Large differences (a shifted localisation, a very
different blaze) point to a change of the instrument or to wrong input
files.

### Confirm and continue

Approve with **Review results and continue**, then continue with
[Extract lamps](#step-extract_lamps).

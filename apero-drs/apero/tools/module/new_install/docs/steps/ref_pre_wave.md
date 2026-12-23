## Reference calibrations before static wavelength {#step-ref_pre_wave}

Run the reference calibrations of the night that do not need a wavelength
solution. Reference calibrations are the ones every other night is compared
to (APERO's `ref_seq`), so they are made with care from the best files.

### What runs

The recipes of the reference sequence marked *before static wavelength*, in
order:

- `apero_dark_ref` (DARKREF): the reference dark (median of the dark
  files, with the large-scale structure removed). Its plots show the dark
  files used (grouped in time) and the reference dark with its pixel
  distribution.
- `apero_badpix` (BADREF): the bad pixel map and the background map from a
  flat and a dark.
- `apero_loc` (LOCREF): the order localisation (order centres and widths)
  for each fiber from the dark/flat and flat/dark files.
- `apero_shape_ref` and `apero_shape` (SHAPELREF): the reference FP image,
  the shape (dx, dy) maps that straighten the orders and the local shape
  transform of this night.
- `apero_flat` (FLATREF): the flat and blaze of each order and fiber.
- `apero_thermal` (THERM_REFI, optional): the internal thermal background
  from dark exposures with the internal source.
- `apero_leak_ref` (optional): the reference for the correction of the FP
  light leaking into the science fibers.

The constants these recipes read (the **Parameters** panel):

<!-- onboarding-constants: apero_dark_ref apero_badpix apero_loc apero_shape_ref apero_shape apero_flat apero_thermal apero_leak_ref -->

### In the GUI

- **Steps** lists the recipes. Run one, run from one to the end, or run all;
  click *Optional step: click to add* to run an optional recipe (THERM_REFI,
  LEAKREF). A recipe whose parameters changed since it ran is marked.
- Once every required recipe is complete, **Review results and continue**
  moves on to the next stage; the optional recipes are not needed for it.
- Run the steps in order and look at the plots of each before the next one
  (**Plots (N)** and **Log** next to the step): every recipe uses the
  products of the recipes before it.

### What to check

- `apero_badpix`: the bad pixel fraction is small (the per-criterion plot
  shows which criterion flags most pixels, and where the flat deviation cut
  sits) and the background map is smooth.
- `apero_loc`: every order of every fiber is found, with no missed or
  doubled orders; the centre and width fits follow the orders over the
  whole detector.
- `apero_shape_ref`/`apero_shape`: the straightened FP lines are vertical
  and the shape maps are smooth.
- `apero_flat`: the blaze is smooth in every order and the flat is close to
  1; the RMS per order is below the quality-control limit.

### Confirm and continue

When every selected recipe has run without errors, approve with **Review
results and continue**. Continue with
[Night calibrations before static wavelength](#step-night_pre_wave).

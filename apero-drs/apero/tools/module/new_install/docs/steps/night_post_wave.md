## Night calibrations after static wavelength {#step-night_post_wave}

Run the night calibrations that need a wavelength solution: the wavelength
solution of the night, measured relative to the reference solution made in
[Reference calibrations after static wavelength](#step-ref_post_wave).

### What runs

- `apero_wave_night`: the nightly wavelength solution from the HC and FP of
  the night (the same fit as the reference solution, starting from it).
- `apero_thermal` (THERM_T, optional): the telescope thermal background of
  the night.

The constants these recipes read:

<!-- onboarding-constants: apero_wave_night apero_thermal -->

### What to check

- The change from the reference solution is small and smooth (a large
  offset means a wrong input or an instrument change).
- The quality control of the wavelength solution passes for every fiber.

### Confirm and continue

Approve with **Review results and continue**. Continue with
[Review](#step-review).

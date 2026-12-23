## Detector static calibration {#step-detector_static}

Build the detector products every later recipe relies on: a median dark, the
pixel-to-pixel flat response, the dark current model, the hot pixel map and
the amplifier bias model. They are made once per detector (not per night)
and stored in the engineering assets of the onboarding profile.

### Inputs

- **Dark exposures**: the raw files classified as `DARK_DARK`,
  `DARK_DARK_INT` or `DARK_DARK_TEL` in [Raw data](#step-raw). The longest
  darks must be at least the *shortest long dark* exposure time.
- **A flat source**: at least three `LED_LED` exposures, or an
  **engineering flat** (a FITS file you browse to, for instruments with no
  LED). Files must be reviewed in [Raw data](#step-raw) before they can be
  used; **Browse raw directory for eligible files** lists them.
- **Detector settings** (from the base instrument): the flat bin size, the
  shortest long-dark exposure time, the flat bad-pixel fraction, the dark
  current threshold for hot pixels and the LED threshold (the fraction of the
  median flux below which LED pixels are treated as not illuminated; 0 for a
  detector with no focal-plane mask). Each setting is documented with its
  constant:

<!-- onboarding-constants: TOOLS.STATIC -->

### The internal steps

- **Create median dark**: median of the darks (the detector signal with no
  light).
- **Create median LED**: median of the LED exposures (or the engineering
  flat).
- **Create high-pass flat**: the LED image divided by its large-scale shape
  (bins of the flat bin size), leaving the pixel-to-pixel response; pixels
  that deviate by more than the bad-pixel fraction are flagged.
- **Create amplifier dark current model**: the dark current per amplifier
  and the amplifier bias pattern.
- **Create hot pixel map**: pixels whose dark current is above the
  threshold (in e-/s).
- **Update static repository**: write the products into the engineering
  assets of the onboarding profile (`profile_data/assets/engineering`).

Each step saves a checkpoint. Use **Start from** and **Stop after** to run
part of the chain: for example stop after the hot pixel map, look at its
plot, change the dark current threshold and resume from the saved dark
current model instead of starting again.

### What to check

- The median dark shows the detector signature only (no light leak).
- The flat response is close to 1 with no large-scale shape left; masked
  regions (focal-plane mask, unilluminated corners) are excluded.
- The hot pixel map is sparse; a large fraction of hot pixels means the
  threshold is too low or the darks are not dark.

### Confirm and continue

When every internal step has run, approve with **Review results and
continue**. Continue with [Preprocessing](#step-preprocess).

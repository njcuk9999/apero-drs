## Configuration {#step-configuration}

Review the copied definitions and decide what the new instrument keeps,
changes or removes. The definitions are read from the source files (they
are not imported or run), and grouped as in APERO.

### The views

- **Constants**: instrument constants (detector size, fibers, orders,
  calibration settings...). The value shown is the base-instrument value.
- **Keywords**: the FITS header keywords APERO reads and writes, with their
  header card names and comments.
- **File definitions**: the raw file rules (header rules) that give a file
  its DPRTYPE; the rules made in [Raw data](#step-raw) are included.
- **Recipes**: the recipes of the instrument, their short names and
  descriptions; a recipe can be disabled.
- **Sequences**: the run order of recipes (reference and night sequences).

### What you do

For every row:

- hover the name for its description, type and limits; click it for the
  full documentation;
- edit the value (or the definition with **Edit definition**);
- choose **Keep** or **Remove** for definitions the new instrument does not
  need;
- press **Mark complete** once the row is reviewed.

**Add definition** adds a new constant, keyword, file rule, recipe or
sequence. Existing names and groups cannot be renamed. Your progress is
saved as a draft while you work (*Saved* in the top bar), so you can close
the page and come back.

### Checks

- Every row must be marked complete before the step can be approved.
- A later stage that needs a removed or disabled definition is refused
  with the list of the definitions it needs.

### Confirm and continue

Approving validates the decisions and applies them to the copied
definitions in the workspace (never to the APERO source tree). Continue with
[Detector static calibration](#step-detector_static).

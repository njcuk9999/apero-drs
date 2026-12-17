# APERO architecture and APIs

## Package layout
- `apero-core/aperocore` contains reusable, DRS-independent functionality.
  Do not add imports from `apero` or APERO recipe/configuration code here.
- `apero-drs/apero` is the data-reduction pipeline. Keep dependencies layered:
  `apero.base` has no APERO imports; `apero.lang` may depend only on `base`;
  core modules must depend only on lower-level core, language, and base modules.
  Higher-level `io`, `plotting`, `recipes`, `science`, and `tools` modules may
  depend on the layers below them.
- `apero-ri/apero_ri` is the Flask reduction interface. It may use `aperocore`
  and `apero`, but interface-specific code belongs in the RI package.

## Changing a function's inputs or outputs
- When you change a function's parameters (added/removed/reordered/retyped)
  or its return type/shape (e.g. a tuple becomes a `ParamDict`, or the keys
  of a returned dict change), grep the whole monorepo (`apero-core`,
  `apero-drs`, `apero-ri`, and `tools/`) for every call site and update each
  one in the same change. Do not update only the call sites you happen to be
  working on. A `bout['KEY']` style access on what used to be a tuple return
  will not raise at import time - it silently reassigns whatever the caller
  unpacks it into, so an unrefactored caller is a correctness bug, not a
  crash you can catch with a quick smoke test.
- After changing a signature, search for the old call pattern (not just the
  function name) to catch callers that unpack a return value positionally,
  since those are the ones most likely to break silently.

## `aperocore.science` functions
- Functions in `apero-core/aperocore/science/*_core.py` (e.g. `wave_core.py`,
  `background_core.py`, `localisation_core.py`, `shape_core.py`) must not import or receive
  an APERO `ParamDict`, `DrsRecipe`, `DrsFitsFile`, or any other apero-drs
  object. They must only take plain, well-documented arguments (numpy
  arrays, floats, ints, strings, tuples/lists of those). This keeps them
  usable by external packages that depend on `apero-core` without an APERO
  profile/`apero-drs` installed.
- Put the thin apero wrapper that reads params/config, unpacks a
  `ParamDict`/`DrsFitsFile`/calibration file, and calls the corresponding
  `aperocore.science` function next to the higher-level apero function it
  supports (e.g. `apero-drs/apero/science/calib/localisation.py` wraps
  `aperocore.science.calib.localisation_core`).

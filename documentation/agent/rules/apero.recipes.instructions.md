# APERO recipes and plots

## Recipe and tool startup
- Normal APERO recipes and tools should run with an activated profile
  (`DRS_UCONFIG`) and use `drs_startup.setup`, `drs_startup.run`, and
  `drs_startup.end_main` for startup, execution, and completion. Register
  their recipe definitions in the appropriate instrument registry. Use
  `drs_startup.end_all` for tools that do not use `end_main` where applicable.
- Tools that must run before installation or without an APERO profile must
  remain profile-free and use the shared `aperocore` startup and completion
  display helpers, as `apero_new_inst.py` does. Do not import profile-bound
  startup modules just to show a banner, or duplicate the banner formatting.
- Temporary profile-bound recipes or tools need not be added to the instrument
  recipe definitions. Follow `apero_expmeter_spirou.py`: create a
  `drs_dev.RecipeDefinition` and `drs_dev.TmpRecipe`, register the temporary
  recipe with `RMOD.add`, and pass `rmod=RMOD` to `drs_startup.setup`. Use
  `drs_dev.FileDefinition` and `drs_dev.TmpFitsFile` if temporary file
  definitions are needed, then use the normal `run` and `end_main` lifecycle.

## APERO recipe structure: top-level principles
- APERO recipe `__main__` functions should be top-level, easy to follow, and
  minimal in code — the less code in the recipe the better.
- Structure each recipe with clear `# ----` section headers that name each
  phase (e.g. ``# Main extraction``, ``# Flat response``, ``# Fiber loop``).
  Each section should contain a brief description of what is happening and
  ideally a single call to a science function.  Occasional ``if`` statements
  are fine to show that a section is skipped in a particular case.
- Avoid multi-line argument lists directly in the recipe body; collect
  arguments into named lists/dicts using the ``xargs`` / ``xkwargs`` pattern
  (where ``x`` is a short context prefix, e.g. ``lkargs`` for leak) and call
  with splat expansion:
  ```python
  lkargs = [params, recipe, spectrum, ref_e2ds, infile, fiber]
  lkkwargs = dict(database=calibdbm)
  lkout = leak.correct_spectra_leak(*lkargs, **lkkwargs)
  corrected_spectrum, leakcorr, leak_props = lkout
  ```
- All instruments that process the same data type must use an identical recipe
  structure — if the steps are the same, the code should be the same.
  Instrument-specific differences belong in constants or science modules,
  not in duplicated recipe blocks.
- The main per-file setup (shape calibration, image calibration, order
  profiles, shape transform, geometry, and model extraction) should be
  delegated to a single ``extract.main_extract()`` call that returns all
  products needed by the fiber loop.

## APERO recipe structure: code guidelines
- TODO: review all extraction migration code added during this work,
  especially the `apero-core` extraction/math modules, APERO extraction
  wrappers, fiber descriptors, and recipe hooks. Add concise comments to
  nearly every line where that improves understanding, but leave genuinely
  self-explanatory lines uncommented.
- Main APERO recipe scripts should generally define only `main` and
  `__main__`. Put reusable helpers in an appropriate module under
  `apero.tools.module`, `apero.core`, `apero.io`, or another shared package
  location.
- APERO plots should go through the standard `recipe.plot(...)` system, not
  ad hoc matplotlib/PDF output in recipes. Register the plot name in
  `apero-drs/apero/plotting/definitions.yaml`, implement the plotting function
  in `apero-drs/apero/plotting/plot_functions.py`, enable it on the owning
  recipe with `set_debug_plots(...)` or `set_summary_plots(...)` in the
  relevant instrument `recipe_definitions.py`, and call it from recipe/science
  code as `recipe.plot('PLOT_NAME', ...)` with arrays/properties passed as
  keyword arguments.
- A plot worth checking when onboarding a new instrument gets an
  `onboarding: review:` entry in `definitions.yaml` (a list of
  `{stage, rank, most, check}`: the onboarding stage, its order on the
  review page, how many of the latest copies to show, and what the user
  should look for). The review page and its PDF report show only these.
- Do not write fallback/dual-path code to support an old file, database, or
  calibration layout alongside the new one (e.g. `if is_combined: ... else:
  <old behaviour>`). APERO profiles are reset/rebuilt from a clean state
  between versions, so the pipeline never needs to read data produced by a
  previous code version. Change the code and its callers to the new
  behaviour outright; do not keep the old path "just in case".

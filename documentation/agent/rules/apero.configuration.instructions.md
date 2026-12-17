# APERO constants and keywords

## APERO constants
- Every constant is declared once, in a `CDict.add(...)` call in
  `apero-drs/apero/instruments/default/constants.py`, inside the `cgroup`
  section it belongs to (e.g. `cgroup = 'CAL.BCORR'`). Give it `value=None`
  there (no instrument default belongs in this file), the correct `dtype`
  (`int`, `float`, `bool`, `str`, `list` with `dtypei=...` for a list of a
  simple type, or `'path'`), `source=__NAME__`, `group=cgroup`, and a clear
  `description` explaining what the constant controls and, if relevant,
  which function/recipe reads it.
- Each instrument then overrides the value in its own
  `apero-drs/apero/instruments/<instrument>/constants.py` (currently
  `spirou`, `nirps_ha`, `nirps_he`) using `CDict.set('NAME', value=...,
  source=__NAME__, group=cgroup)` under the matching `cgroup` section. Do
  not repeat `dtype`/`description` here - `set` reuses the definition from
  `default/constants.py`. Add the override to all instruments, even if the
  value is identical across them, so the constant is never left undefined
  for one instrument.
- Keep the explanatory comment from the corresponding `CDict.add(...)`
  definition immediately above every instrument-level `CDict.set(...)`
  override. The instrument files should explain what each overridden value
  controls even though the type and description are defined centrally.
- Access a constant in code as `params['GROUP.NAME']` or, in functions that
  accept overrides, via `param_functions.PCheck` (aliased `pcheck` in most
  modules): `pcheck(params, 'GROUP.NAME', 'localvar', func=func_name,
  override=override_kwarg)`. Follow the pattern used by `no_sub` in
  `apero/science/calib/background.py::correction` for how to expose a
  constant as an optional keyword argument that defaults to the params
  value.
- For a constant that is a tuple/list of numbers (e.g. polynomial orders,
  bin counts), use `dtype=list, dtypei=float` (or `dtypei=int`) in
  `default/constants.py` and a plain Python list (e.g. `value=[16, 16]`) in
  each instrument override; `CDict` does not support raw tuples.

## APERO keywords
- Every new header keyword is declared once in
  `apero-drs/apero/instruments/default/keywords.py` with `KDict.add(...)`.
  Give it `key='NULL'`, the correct `dtype`, `source=__NAME__`, and a clear
  `description` explaining what the keyword records.
- Each instrument then overrides the FITS card name in its own
  `apero-drs/apero/instruments/<instrument>/keywords.py` using
  `KDict.set('KW_NAME', key='CARDNAME', comment='...')`. Add the override to
  all instruments (`spirou`, `nirps_ha`, `nirps_he`) so the keyword is never
  left undefined for one instrument.
- Keep the explanatory comment from the corresponding `KDict.add(...)`
  definition immediately above every instrument-level `KDict.set(...)`
  override, matching the constants convention.

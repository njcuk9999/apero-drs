# NumPy and math wrappers

- Prefer `np.array(x)` over `np.asarray(x)`. `np.asarray` avoids a copy when
  `x` is already an array, which can cause hard-to-trace mutations of the
  caller's data. Use `np.array(x)` (which always copies) unless you have
  explicitly profiled the allocation and determined that a view is safe.
- Import `aperocore.math` as `from aperocore import math as mp` and use its
  wrapped functions instead of the numpy equivalent whenever one exists,
  e.g. `mp.nanmedian`, `mp.nanpercentile`, `mp.nanmean`, `mp.nanstd`,
  `mp.nansum`, `mp.nanmax`, `mp.nanmin`, `mp.nanargmax`, `mp.nanargmin`,
  `mp.median` in place of `np.nanmedian`, `np.nanpercentile`, `np.nanmean`,
  `np.nanstd`, `np.nansum`, `np.nanmax`, `np.nanmin`, `np.nanargmax`,
  `np.nanargmin`, `np.median`. These route through `bottleneck` when
  available for speed, with numpy as the fallback. Exception: if the call
  needs a tuple `axis` (e.g. `axis=(1, 3)`), keep the raw `np.*` call —
  `bottleneck`'s implementations only accept an int or `None` axis, so
  `mp.*` would break at runtime with `bottleneck` installed. This rule does
  not apply inside `apero-core/aperocore/math/*` itself, where the raw
  `np.*` calls are the actual implementation/fallback.

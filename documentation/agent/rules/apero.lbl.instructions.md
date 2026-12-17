# LBL (line-by-line)

LBL lives in its own repository, not inside `apero-core`/`apero-drs`/`apero-ri`. 
It is still part of the same project family: its commits use the same
`[PACKAGE.PROJECT]` convention as the rest of the monorepo (see
[Git commits](apero.git.instructions.md); `PACKAGE` is `APERO`, `PROJECT`
is `LBL`), and its own `CLAUDE.md` and `lbl/doc/*.md` carry equivalent
weight to this rules directory for that repository - read them first when
working there. This file covers what is specific to LBL; everything else
(Python style, line length, variable naming, NumPy/math wrapper
conventions, commit tagging) follows the same rules as the rest of the
project: [Python](apero.python.instructions.md),
[Python grammar](apero.python-grammar.instructions.md),
[NumPy and math](apero.numpy.instructions.md),
[Git commits](apero.git.instructions.md). Do not restate those rules here;
this file only adds what does not already have a home in them.

## What LBL is, and is not

- LBL is the radial-velocity arithmetic: the measurement, the PCA2D
  precleaning, and the reports, run by wraps (`lbl.recipes.lbl_wrap`) and
  by `lbl_pca2d`/`lbl_setup`/`lbl_reset`. It holds no window, no search or
  fetch of public archives, and no dispatch of downloaded files - that is
  a separate package that imports LBL, never the reverse. Do not add that
  kind of code, option, or test to LBL.
- LBL's documentation (`lbl/doc/*.md`, the README) must be updated in the
  same change as any behaviour it describes: a new or renamed option,
  file, folder, step, or recipe; a changed default; a changed behaviour
  (what a run writes, what a reset deletes); a new instrument or data
  source. A change is not done while the docs still describe the old
  behaviour. Pages are terse English, every fact and number kept, no
  filler, no em dashes.
- Tests: `python -m pytest maintenance/tests` from the LBL repo root.
  There is also a full end-to-end integration script,
  `lbl/doc/full_tests/test_wrap.py --instruments <name>`, that actually
  runs the pipeline (telluric cleaning, template, mask, compute, compile,
  PCA2D, report) on real per-instrument test data under
  `/scratch3/lbl/data/test/`; the unit suite alone does not catch
  cross-stage or real-data issues that this script does. Clear that
  instrument's output directories (`lblrv`, `velocities`, `pca2d`,
  `lblrdb`, `reports`, and any `*_pca2d`/`*_tc` science subfolder it
  wrote) before re-running it, or it silently reuses stale output.

## Naming an instrument's data sources

`lbl/instruments/select.py`'s `InstDict[INSTRUMENT][DATA_SOURCE]` registers
every instrument/pipeline combination LBL reads. Once an instrument has
more than one data source (more than one pipeline/reduction that produces
its files), every one of them must have an explicit name (e.g. `'ORIG'`,
`'ESO'`, `'DACE'`, `'APERO'`, `'CADC'`, `'ESSP'`) - never leave one of
several sources as the unnamed `'None'` sentinel just because it happens
to be the first/default one. `'None'` is reserved for an instrument that
genuinely has exactly one source (CARMENES, SOPHIE, the generic class):
there, naming it would add nothing since there is nothing to disambiguate
from. The moment a second source is added, rename the first from `'None'`
to a real name in the same change - grep the whole repo
(`lbl/instruments/select.py`'s `InstDict`, every `test_wrap*.py`/
`blaze_wrap.py` in `lbl/doc/full_tests/`, `maintenance/tests/`, any
`lbl/doc/tests/*` config or `lbl/doc/old_examples/*` demo script) for the
old `(INSTRUMENT, 'None')` pairing, since none of those call sites raise
an import-time error when left stale - they silently resolve to the wrong
class or, for a test relying on a default `source='None'` parameter,
simply stop finding that key in `InstDict` at runtest-time.
The common pattern for two data sources sharing almost everything but a
file-naming convention: a shared, unregistered base class holding every
`param_override` both need, with two thin named subclasses underneath
differing only in what the file naming forces (`INPUT_FILE`,
`PCA2D_INPUT_PATTERN`) - see `HARPS`/`Harps_ORIG`/`Harps_ESO`/
`Harps_ESSP` in `lbl/instruments/harps.py`, or
`Espresso`/`Espresso_ESO`/`Espresso_DACE` in
`lbl/instruments/espresso.py`.

## Architecture: instrument-specific logic belongs on the instrument class only

This is the LBL-specific form of the general APERO principle that
instrument differences belong in constants or dedicated modules, never
duplicated or branched inline in shared code (see
[Recipes and plots](apero.recipes.instructions.md)). In LBL this means:

- `lbl/instruments/default.py`'s `Instrument` base class is the *only*
  place generic code (`lbl/pca2d/*`, `lbl/report/*`, `lbl/recipes/*`) may
  reach for instrument-specific behaviour - by calling a method on an
  `Instrument` instance (`load_science_file`, `get_wave_solution`,
  `load_blaze_from_science`, `load_header`/`load_header_keys`,
  `write_pca2d_corrected`, `write_tellu_cleaned`, `science_flux_column`,
  `pca2d_header_keys`, and so on). Every instrument
  (`lbl/instruments/<name>.py`) subclasses `Instrument` and overrides only
  what differs; the default implementation (usually FITS, since most
  instruments are FITS) lives on the base class.
- `lbl/pca2d` (PCA2D precleaning) and `lbl/report` must have **zero**
  instrument-specific logic or format assumption of their own: no raw
  `fits.open`/hardcoded FITS extension name on a *science* file, no
  instrument-name string comparison that branches behaviour, no
  hardcoded glob pattern that assumes one file extension (`'*.fits'`
  breaks instantly for MaroonX, which is `.hd5`). If a generic module
  needs instrument-specific information, add or extend a method on
  `Instrument` and call it - never branch on `instrument == 'X'` or
  reimplement the read/write logic in the generic module itself.
  - One narrow, explicit exception: an opt-in "native" reader
    (`lbl/pca2d/tfits.py`, a real APERO `t.fits`'s own extensions) exists
    for when a user explicitly asks for it (`input.reader: native`/
    `'tfits'`) to recover provenance (sky, telluric transmission) the
    instrument class does not return. It must never be the *default*
    just because a file's `PCA2D_INPUT_FORMAT` happens to be the string
    `'tfits'` - that string is a **shape** label (one row per order, same
    bucket as `'s2d'`/`'e2ds'`), not a promise that the file has those
    specific named extensions. Conflating "this instrument's PCA2D rows
    are order-shaped" with "this file is literally an APERO t.fits" is
    exactly the bug class to watch for here.
  - A second, narrower exception: pca2d's own *output* artifacts that are
    not meant to round-trip as a science file in the instrument's native
    format (`reconstruct.residual_file`'s `save_residuals` output, the
    `twoframe_components.fits` model/basis file) may stay FITS-only, the
    same way an `.rdb` file is FITS/CSV regardless of the instrument.
- When PCA2D corrects a spectrum, it must write the result back in the
  **same native format as the input**, with only the flux changed and a
  few new header/metadata keys added - never converted to one common
  format "for convenience". This is what lets `lbl_compute`/`lbl_compile`
  and everything after PCA2D stay agnostic too: they call
  `load_science_file` on the corrected file exactly as they would on the
  original, with no notion anywhere that a correction happened. The
  mechanism is `Instrument.write_pca2d_corrected(science_file, outpath,
  factor, header_updates, history)`: FITS by default
  (`lbl/instruments/default.py`), overridden for a non-FITS instrument
  (`lbl/instruments/maroonx.py`, HDF5 via `io.save_data_to_hdfstore`,
  mirroring the pre-existing `write_tellu_cleaned` pattern for the same
  problem one pipeline stage earlier). `factor` - a multiplier, not the
  final flux value - is deliberate: what a file holds on disk is not
  always the flux the instrument's class *returns* (EXPRES multiplies a
  table column by the blaze on read), but it is always proportional to
  it, so multiplying the stored value by the same factor the returned
  flux was multiplied by is format-and-instrument-agnostic by
  construction.
- Prefer a method that already exists over adding a new one: before
  adding an `Instrument` method, grep for a nearby existing one solving
  the same shape of problem (`write_tellu_cleaned` for "write a modified
  copy in native format", `load_header_keys` for "read specific header
  keys without assuming which extension they are on", `science_flux_column`
  for "where does this instrument keep its flux when it is not a plain
  image"). Generalise/extend one of those before inventing a parallel
  mechanism.
- Provenance: a value PCA2D or any generic stage wants to record about
  what it did (component counts, whether a basis was frozen, the source
  filename, a commit stamp) should be written as a header/metadata key
  with an explanatory comment, through whatever mechanism the instrument
  class exposes for that (FITS header card, HDF5 attribute via
  `io.LBLHeader`) - not assumed to be a FITS `fits.Header` object
  directly in generic code. See `PCA2*`/`PCASTR*`/`PCAOBS*` keys in
  `lbl/pca2d/reconstruct.py::correct_file` and the table in
  `lbl/doc/PCA2D.md` for the existing convention and naming (`PCA2xxx`
  for the run as a whole, `PCASTR`/`PCAOBS` + index for one component).

## Known gotchas (found the hard way during the post-merge cleanup)

- **A custom exception's `__init__` that logs unconditionally still logs
  even when the caller catches it.** `LblException.__init__` calls
  `exception_log().error(self.message)` whenever `verbose=True` (the
  default) - a `try: ... except LblException: pass` around a call that
  raises one does **not** suppress the red log line, only the traceback.
  If you want a genuinely silent fallback, raise/catch a plain
  `ValueError` (or similar) instead of an `LblException` subclass for
  that one expected-and-handled case, and keep `LblException` for cases
  that should be visible even when caught.
- **A guard added in only one of several near-duplicate code paths is not
  a fix.** `lbl/core/math.py::iuv_spline` had three branches (fast path,
  no-NaN-y, final NaN-filled return); a sort-before-building-the-spline
  fix applied to only one of them left the other two silently accepting
  unsorted `x` and crashing scipy's `InterpolatedUnivariateSpline` with
  "x must be increasing" on real data. When fixing an invariant inside a
  function with multiple return paths, grep every `return` in that
  function (and its numba-accelerated mirror, if it has one -
  `lbl/core/fastmath.py` duplicates some of `lbl/core/math.py`'s
  algorithms for speed) before considering the fix complete.
- **Integer-division-derived step sizes need a floor of 1.**
  `width // 4` used as a loop/range step is 0 for `width < 4`, raising
  `ZeroDivisionError` on a narrow echelle order or a small test array.
  Guard with `max(width // 4, 1)` (or equivalent) wherever a configured
  or data-derived size feeds a step, in every place the same arithmetic
  is duplicated.
- **Run the full, unfiltered test suite after a `%`-formatting or
  sort-order conversion, not a `-k`-filtered subset.** A dropped
  `f`-string prefix, a dropped `%r`/`repr()`, or an unsorted array fed to
  a spline does not raise - it produces a subtly wrong value or string
  that only a test asserting the exact output catches, and a narrow
  `-k` filter can miss the one test that would have caught it.
- **A hardcoded `'*.fits'` glob is an instrument assumption, not a
  neutral default.** Every place a generic module globbed a directory for
  "the files" with `'*.fits'` as the fallback when no explicit pattern
  was given, it silently found nothing for MaroonX (`.hd5`) while working
  by accident for every FITS instrument. The neutral default is `'*'`
  (match everything, then let something like `files_pattern` derive the
  real shared ending from whatever is actually on disk).
- **Never trust a delegated sub-agent's self-report alone.** Independently
  re-verify with `ast.parse`, an independent re-run of the full test
  suite, and a read of the actual diff - not just the summary the
  delegate returns. A regression it introduced (or one pre-existing that
  it dismissed as unrelated) will not show up any other way.

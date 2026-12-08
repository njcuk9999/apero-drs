# iLocater `ilocater_v7297` to `ilocater_v7xxx`

## Migration 2026-12-08

Merged `v0.7.298-live` (head `f8082da85`) into `ilocater_v7xxx`, retaining the iLocater-specific instrument implementation from `ilocater_v7297`. The merge completed without content conflicts. Shared framework changes from the release are included; SPIRou- and NIRPS-specific instrument settings were not copied over iLocater settings.

### Shared v0.7.298 changes

- Updated APERO-RI, including the renamed `apero_ari` command and related tools, documentation, and tests.
- Improved Gaia/SIMBAD astrometric lookups with release metadata, cross-match fallbacks, better failure reporting, and progress logging.
- Added reference-file date filtering and multi-DPRTYPE/date-based calibration checks.
- Improved file-index/database maintenance and header-fix processing, including batched database updates and multiprocessing handling.
- Added release-date and DRS-QC metadata support, plus related recipe, run-file, dependency, installation, and documentation updates.

### iLocater-specific adaptations

- Configured reference-file filtering to use `KW_MID_OBS_TIME`. `REF_FIND_START_DATE` and `REF_FIND_END_DATE` are both `None`, so neither boundary restricts files; `drs_utils.find_files` explicitly supports this.
- Wired the date parameters into the dark-reference, leak-reference, PP-reference, and shape-reference recipes, including LED-flat creation in PP-reference.
- Added iLocater release-date handling using `MJDSTART` as the raw-date baseline. As requested, the temporary fallback offsets are 0 years for raw files, 0 years for APERO files, and 1 year for LBL files.
- No iLocater release-date Google Sheet is configured. The shared lookup now skips the sheet when its URL or sheet ID is unset and uses the configured fallback instead.
- Added `KW_IRELDATE`, `KW_ARELDATE`, and `KW_DRS_QC` to iLocater header/index handling. DRS-QC defaults to passed, matching the existing convention in other instruments.
- Enabled background, E2DSLL, shape, and uncorrected-extraction debug outputs in the iLocater mini run.

### Preserved instrument differences

iLocater's detector, fiber, header, recipe, calibration, and wavelength-solution settings remain iLocater-specific. In particular, reference dates were left unbounded rather than adopting SPIRou or NIRPS observing-start dates, and no instrument-specific release-date sheet was assumed.

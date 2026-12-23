#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build compact APERO raw-data sets from indexed observations.

The selection workflow keeps all work on one core, extracts the metadata needed
for BERV coverage, applies the standard APERO prechecks, and copies only the
calibrations and requested astronomical targets from selected nights.
"""
import itertools
import math
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np
from astropy import time as astro_time
from astropy.table import Table

from apero.base import base as apero_base
from apero.constants import run_params
from apero.core import drs_astrometrics
from apero.core import drs_database
from apero.core import drs_file
from apero.instruments import select
from apero.science import extract
from apero.science import preprocessing as prep
from apero.science import telluric
from apero.tools.module.database import manage_databases
from apero.tools.module.processing import drs_precheck
from apero.tools.module.processing import drs_processing
from aperocore import drs_lang
from aperocore.base import base
from aperocore.constants import load_functions
from aperocore.constants import param_functions
from aperocore.core import drs_log
from aperocore.core import drs_text

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.processing.drs_data_set.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# Get the standard logger and text database.
WLOG = drs_log.wlog
textentry = drs_lang.textentry
ParamDict = param_functions.ParamDict
FileIndexDatabase = drs_database.FileIndexDatabase
ObjectDatabase = drs_astrometrics.AstrometricDatabase
# Limit exact exhaustive enumeration while retaining deterministic selection.
EXACT_COMBINATION_LIMIT = 250000
BEAM_WIDTH = 2000
TABLE_COLUMNS = ['FILENAME', 'OBSDIR', 'MJD', 'DPRTYPE', 'BERV',
                 'TYPE', 'OBJNAME']


# =============================================================================
# Define functions
# =============================================================================
def run_dataset(params: ParamDict, recipe: Any) -> Dict[str, Any]:
    """Select and optionally copy a compact set of raw observations.

    :param params: APERO parameters populated by recipe setup.
    :param recipe: The active dataset recipe definition.
    :return: Summary containing the metadata table and selected directories.
    """
    # Keep the complete workflow on one core, including file-index updates.
    _force_single_core(params)
    # Read and validate all selection constraints before touching files.
    criteria = get_selection_criteria(params)
    report_selection_criteria(params, criteria)
    # Mirror external raw data and update the raw portion of findex.
    drs_processing.sync_external_raw(params)
    findexdbm = update_raw_findex(params, recipe)
    # Read the indexed raw rows once and apply cheap night-level filters.
    raw_rows = get_raw_rows(findexdbm)
    rejected = get_rejected_identifiers(params, recipe)
    filtered, removed = filter_rows(params, raw_rows, rejected, criteria)
    WLOG(params, 'info', textentry('40-503-00064', args=removed))
    # Resolve raw-file metadata and BERV serially without retaining FITS data.
    table, tstars = build_metadata_table(params, recipe, filtered)
    # Apply the same calibration and science checks used by apero_precheck.
    precheck, bad_calib, no_science = check_observation_directories(
        params, recipe, table, findexdbm, tstars
    )
    pkwargs = dict(bad_calib=len(bad_calib), no_science=len(no_science))
    WLOG(params, 'info', textentry('40-503-00065', kwargs=pkwargs))
    # Remove failed nights from both the metadata and selection candidates.
    failed = set(bad_calib) | set(no_science)
    table = table[~np.isin(table['OBSDIR'], list(failed))]
    selection = select_observation_directories(table, criteria, tstars)
    selected = selection['obsdirs']
    hot_stars = selection['hot_stars']
    # A valid tool run with no matching combination is an expected outcome.
    if len(selected) == 0:
        WLOG(params, 'warning', textentry('40-503-00066'))
        return dict(table=table, selected_obsdirs=[], selection=selection,
                    copied_files=[])
    # Print counts and the complete selected file list before any copy.
    report_selection(params, table, selected, hot_stars, criteria)
    copied = maybe_copy_dataset(params, table, selected, hot_stars, criteria)
    return dict(table=table, selected_obsdirs=selected,
                selection=selection, copied_files=copied,
                precheck=precheck)


def get_selection_criteria(params: ParamDict) -> Dict[str, Any]:
    """Read and validate dataset selection criteria from recipe inputs.

    :param params: APERO parameters populated by recipe setup.
    :return: Normalized selection criteria.
    """
    inputs = params['INPUTS']
    objnames = normalise_objnames(inputs.get('OBJNAMES'))
    if len(objnames) == 0:
        eargs = ['--objnames']
        raise drs_log.AperoCodedException(
            params, '40-503-00067', targs=eargs
        )
    start = normalise_date(inputs.get('START'))
    end = normalise_date(inputs.get('END'))
    if start is not None and end is not None and start > end:
        raise drs_log.AperoCodedException(params, '40-503-00068')
    criteria = dict()
    criteria['ndir'] = int(inputs.get('NDIR', 10))
    criteria['objnames'] = objnames
    criteria['bervcov'] = float(inputs.get('BERVCOV', 10.0))
    criteria['minsci'] = int(inputs.get('MINSCI', 10))
    criteria['minhot'] = int(inputs.get('MINHOT', 10))
    criteria['uniquehot'] = int(inputs.get('UNIQUEHOT', 3))
    criteria['start'] = start
    criteria['end'] = end
    criteria['copy'] = normalise_copy_choice(inputs.get('COPY'))
    criteria['copymode'] = normalise_copy_mode(inputs.get('COPYMODE'))
    criteria['outdir'] = normalise_optional_path(inputs.get('OUTDIR'))
    return criteria


def normalise_objnames(value: Any) -> List[str]:
    """Normalize APERO object names supplied as a list or comma string.

    :param value: Recipe argument value.
    :return: Ordered, duplicate-free object-name list.
    """
    if drs_text.null_text(value, ['None', '', None]):
        return []
    if isinstance(value, str):
        values = value.split(',')
    else:
        values = list(value)
    output = []
    for item in values:
        clean = str(item).strip()
        if clean != '' and clean not in output:
            output.append(clean)
    return output


def normalise_date(value: Any) -> Optional[float]:
    """Convert a YYYY-MM-DD input to MJD or preserve ``None``.

    :param value: Date-like recipe value.
    :return: MJD at the start of the supplied day.
    """
    if drs_text.null_text(value, ['None', '', None]):
        return None
    text = str(value).strip()
    return float(astro_time.Time(text, format='iso', scale='utc').mjd)


def normalise_copy_choice(value: Any) -> Optional[bool]:
    """Normalize the tri-state copy command-line option.

    :param value: Boolean or string option value.
    :return: True, False, or None for interactive choice.
    """
    if drs_text.null_text(value, ['None', '', None]):
        return None
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ['1', 'true', 'yes', 'y']


def normalise_copy_mode(value: Any) -> Optional[str]:
    """Normalize a requested file-transfer mode.

    :param value: Copy-mode recipe value.
    :return: ``copy``, ``symlink``, or None.
    """
    if drs_text.null_text(value, ['None', '', None]):
        return None
    return str(value).strip().lower()


def normalise_optional_path(value: Any) -> Optional[str]:
    """Return an absolute output path or ``None`` for an absent path.

    :param value: Recipe path value.
    :return: Absolute path or None.
    """
    if drs_text.null_text(value, ['None', '', None]):
        return None
    return os.path.abspath(os.path.expanduser(str(value)))


def report_selection_criteria(params: ParamDict,
                              criteria: Dict[str, Any]) -> None:
    """Report all active dataset-selection criteria.

    :param params: APERO parameter dictionary used by the logger.
    :param criteria: Normalized selection criteria.
    :return: None; writes one information-level summary.
    """
    start = format_mjd(criteria['start'])
    end = format_mjd(criteria['end'])
    values = [criteria['ndir'], ','.join(criteria['objnames']),
              criteria['bervcov'], criteria['minsci'], criteria['minhot'],
              criteria['uniquehot'], start, end, str(criteria['copy']),
              str(criteria['copymode']), str(criteria['outdir'])]
    WLOG(params, 'info', textentry('40-503-00063', args=values))


def format_mjd(value: Optional[float]) -> str:
    """Format an MJD date bound for logging.

    :param value: MJD or None.
    :return: YYYY-MM-DD text or ``None``.
    """
    if value is None:
        return 'None'
    return astro_time.Time(value, format='mjd').iso[:10]


def _force_single_core(params: ParamDict) -> None:
    """Force database indexing and header handling to one worker.

    :param params: APERO parameters to update in place.
    :return: None.
    """
    params['INPUTS']['CORES'] = 'SINGLE'
    params['INPUTS']['PARALLEL'] = False
    params.set('CORES', 1, source=__NAME__)
    for key, run_param in run_params.RUN_KEYS.items():
        if (key in params or run_param.value is None
                or run_param.disabled):
            continue
        params.set(key, run_param.value, source=__NAME__)


def update_raw_findex(params: ParamDict, recipe: Any
                       ) -> FileIndexDatabase:
    """Refresh the raw file index and return a reloaded manager.

    :param params: APERO parameter dictionary.
    :param recipe: Active dataset recipe.
    :return: Reloaded raw-capable file-index manager.
    """
    old_names = params.get('UPDATE_IDATABASE_NAMES')
    params.set('UPDATE_IDATABASE_NAMES', ['raw'], source=__NAME__)
    try:
        drs_processing.update_index_db(params, recipe.shortname)
    finally:
        if old_names is None:
            params.set('UPDATE_IDATABASE_NAMES', ['raw'], source=__NAME__)
        else:
            params.set('UPDATE_IDATABASE_NAMES', old_names, source=__NAME__)
    findexdbm = FileIndexDatabase(params, recipe.shortname)
    findexdbm.load_db()
    return findexdbm


def get_raw_rows(findexdbm: FileIndexDatabase) -> List[Dict[str, Any]]:
    """Read the minimum indexed columns needed for raw-file processing.

    :param findexdbm: Loaded file-index manager.
    :return: Raw file rows as dictionaries.
    """
    columns = ('OBS_DIR,FILENAME,KW_OBJNAME,KW_DPRTYPE,'
               'KW_MID_OBS_TIME')
    table = findexdbm.get_entries(columns, block_kind='raw')
    if table is None or len(table) == 0:
        return []
    return list(table.to_dict(orient='records'))


def get_rejected_identifiers(params: ParamDict, recipe: Any) -> Set[str]:
    """Load the standard preprocessing rejection identifiers.

    :param params: APERO parameter dictionary.
    :param recipe: Active dataset recipe.
    :return: Set of rejected filename identifiers.
    """
    use_rejectlist = params['USE_REJECTLIST']
    if drs_text.null_text(use_rejectlist, ['None', '', None]):
        return set()
    if not drs_text.true_text(use_rejectlist):
        return set()
    has_entries = manage_databases.reject_db_populated(params, recipe)
    if params['UPDATE_REJECT_DATABASE'] or not has_entries:
        manage_databases.update_reject_database(params, log=False)
    values = prep.get_file_reject_list(params, recipe)
    return set(np.array(values, dtype=str))


def filter_rows(params: ParamDict, rows: Sequence[Dict[str, Any]],
                rejected: Set[str], criteria: Dict[str, Any]
                ) -> Tuple[List[Dict[str, Any]], List[int]]:
    """Apply date and rejection filters before opening FITS files.

    :param params: APERO parameter dictionary.
    :param rows: Indexed raw-file rows.
    :param rejected: Rejected filename identifiers.
    :param criteria: Active selection criteria.
    :return: Kept rows and counts removed by date and rejection.
    """
    date_bad = set()
    rejection_bad = set()
    all_obsdirs = set()
    kept = []
    for row in rows:
        obsdir = str(row['OBS_DIR'])
        all_obsdirs.add(obsdir)
        try:
            mjd = float(row['KW_MID_OBS_TIME'])
        except (TypeError, ValueError):
            date_bad.add(obsdir)
            continue
        start_bad = False
        if criteria['start'] is not None:
            start_bad = mjd < criteria['start']
        # The end date is inclusive through the complete UTC day.
        end_bad = False
        if criteria['end'] is not None:
            end_bad = mjd >= criteria['end'] + 1.0
        if start_bad or end_bad:
            date_bad.add(obsdir)
            continue
        kept.append(row)
    # Rejections remove the whole night, including any non-rejected files.
    for obsdir in set(str(row['OBS_DIR']) for row in kept):
        identifiers = [Path(str(row['FILENAME'])).stem for row in kept
                       if str(row['OBS_DIR']) == obsdir]
        if len(rejected.intersection(identifiers)) > 0:
            rejection_bad.add(obsdir)
    rejected_rows = [row for row in kept
                     if str(row['OBS_DIR']) not in rejection_bad]
    return rejected_rows, [len(date_bad), len(rejection_bad)]


def build_metadata_table(params: ParamDict, recipe: Any,
                         rows: Sequence[Dict[str, Any]]
                         ) -> Tuple[Table, List[str]]:
    """Build a header, type, target, and BERV table from indexed raw files.

    :param params: APERO parameter dictionary.
    :param recipe: Active dataset recipe carrying the instrument file module.
    :param rows: Raw rows retained by cheap night-level filters.
    :return: Metadata table and the active telluric-star names.
    """
    if len(rows) == 0:
        return empty_metadata_table(), []
    generic = recipe.filemod.raw_file
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    objdbm = ObjectDatabase(params, recipe.shortname)
    objdbm.load_db()
    all_objects = list({str(row['KW_OBJNAME']) for row in rows})
    tstars = list(telluric.get_tellu_include_list(params, recipe,
                                                  all_objects=all_objects))
    progress = base.tqdm_module()(rows, desc='Raw files', unit='file')
    records = []
    for row in progress:
        objname = str(row.get('KW_OBJNAME', 'None'))
        progress.set_postfix_str(objname)
        # Construct and discard one header-bearing file at a time.
        source = drs_file.DrsPath.get_abs_paths(
            params, 'raw', str(row['OBS_DIR']), str(row['FILENAME'])
        )
        raw_file = generic.completecopy(
            generic, params=params, filename=str(source),
            obs_dir=str(row['OBS_DIR'])
        )
        try:
            raw_file = drs_file.fix_header(params, raw_file,
                                           check_aliases=False,
                                           objdbm=objdbm)
            found, infile = prep.drs_infile_id(params, raw_file)
            if not found:
                wargs = [str(row['FILENAME'])]
                WLOG(params, 'warning',
                     textentry('40-503-00069', args=wargs))
                continue
            dprtype = str(infile.get_hkey('KW_DPRTYPE'))
            objname = str(infile.get_hkey('KW_OBJNAME'))
            if dprtype in params['PP.OBJ_DPRTYPES']:
                target_args = [params, pconst, recipe.shortname]
                target_kwargs = dict(header=infile.header,
                                     database=objdbm)
                infile.header = prep.resolve_target(*target_args,
                                                    **target_kwargs)
                objname = str(infile.get_hkey('KW_OBJNAME'))
            berv = np.nan
            bprops = extract.get_berv(params, infile, infile.header,
                                      log=False, warn=False)
            try:
                berv = float(bprops['USE_BERV'])
            except (TypeError, ValueError, KeyError):
                berv = np.nan
            try:
                mjd = float(bprops['MJDMID'])
            except (TypeError, ValueError, KeyError):
                mjd = float(row['KW_MID_OBS_TIME'])
            records.append(dict(FILENAME=str(row['FILENAME']),
                                OBSDIR=str(row['OBS_DIR']),
                                MJD=mjd,
                                DPRTYPE=dprtype,
                                BERV=berv,
                                TYPE=str(infile.name),
                                OBJNAME=objname))
        except Exception as exc:
            wargs = [str(row['FILENAME']), str(exc)]
            WLOG(params, 'warning',
                 textentry('40-503-00070', args=wargs))
    return make_metadata_table(records), tstars


def empty_metadata_table() -> Table:
    """Return an empty metadata table with stable typed columns.

    :return: Empty APERO dataset metadata table.
    """
    table = Table(names=TABLE_COLUMNS, dtype=['U256', 'U128', 'f8',
                                               'U64', 'f8', 'U64',
                                               'U128'])
    return table


def make_metadata_table(rows: Sequence[Dict[str, Any]]) -> Table:
    """Convert metadata records to an Astropy table.

    :param rows: Per-file metadata dictionaries.
    :return: Typed Astropy table, or an empty table.
    """
    if len(rows) == 0:
        return empty_metadata_table()
    return Table(rows=rows, names=TABLE_COLUMNS)


def check_observation_directories(params: ParamDict, recipe: Any,
                                  table: Table,
                                  findexdbm: FileIndexDatabase,
                                  tstars: Sequence[str]) -> Tuple[dict,
                                                                 List[str],
                                                                 List[str]]:
    """Run calibration and science checks matching ``apero_precheck``.

    :param params: APERO parameter dictionary.
    :param recipe: Active dataset recipe.
    :param table: Processed raw-file metadata.
    :param findexdbm: Loaded file-index database manager.
    :param tstars: Telluric hot-star names.
    :return: Detailed precheck data, bad calibration nights, and no-science
             nights.
    """
    obsdirs = np.array(sorted(set(table['OBSDIR'])), dtype=str)
    if len(obsdirs) == 0:
        return dict(), [], []
    all_objects = list(set(table['OBJNAME']))
    ostars = drs_processing.get_non_telluric_stars(
        params, all_objects, list(tstars)
    )
    # The standard precheck helpers use the active instrument sequences.
    sci_out = drs_precheck.sci_tellu_check(
        params, recipe, list(tstars), ostars, obsdirs, findexdbm, log=False
    )
    science_count, tellu_count, sci_times, _ = sci_out
    calib_out = drs_precheck.calib_check(
        params, recipe, list(tstars), ostars, obsdirs,
        'BLOCK_KIND="raw"', findexdbm, log=False
    )
    calib_count, calib_times, raw_bad_calib = calib_out
    bad_calib = resolve_bad_calibration_nights(
        calib_times, sci_times, raw_bad_calib,
        float(params['CAL.GEN.MAX_DTIME'])
    )
    no_science = []
    for obsdir in obsdirs:
        counts = science_count.get(str(obsdir), dict())
        if sum(int(value) for value in counts.values()) == 0:
            no_science.append(str(obsdir))
    summary = dict(calib_count=calib_count, calib_times=calib_times,
                   science_count=science_count, tellu_count=tellu_count,
                   science_times=sci_times)
    return summary, bad_calib, no_science


def resolve_bad_calibration_nights(calib_times: Dict[str, list],
                                   sci_times: Dict[str, Sequence[float]],
                                   missing: Sequence[str], max_days: float
                                   ) -> List[str]:
    """Flag missing-calibration nights without a nearby usable calibration.

    :param calib_times: Calibration times indexed by observation directory.
    :param sci_times: Science times used when a night has no calibration.
    :param missing: Nights missing one or more required calibration types.
    :param max_days: Maximum permitted separation from a usable calibration.
    :return: Observation directories that fail the standard precheck.
    """
    all_dirs = list(calib_times)
    mean_times = dict()
    for obsdir in all_dirs:
        values = list(calib_times.get(obsdir, []))
        if len(values) == 0:
            values = list(sci_times.get(obsdir, []))
        mean_times[obsdir] = float(np.nanmean(values)) if values else np.nan
    good_dirs = [obsdir for obsdir in all_dirs if obsdir not in missing]
    good_times = np.array([mean_times[obsdir] for obsdir in good_dirs],
                          dtype=float)
    bad = []
    for obsdir in missing:
        mean_time = mean_times.get(obsdir, np.nan)
        finite = np.isfinite(good_times)
        nearby = np.isfinite(mean_time)
        nearby &= np.any(abs(good_times[finite] - mean_time)
                         <= max_days + 0.5)
        if not nearby:
            bad.append(str(obsdir))
    return sorted(bad)


def select_observation_directories(table: Table,
                                   criteria: Dict[str, Any],
                                   tstars: Sequence[str]) -> Dict[str, Any]:
    """Select the highest-ranked feasible set of observation directories.

    Exact combinations are evaluated below a bounded complexity threshold;
    larger inputs use a deterministic beam search with the same scoring.

    :param table: Metadata table after all night filters.
    :param criteria: Normalized selection criteria.
    :param tstars: Telluric hot-star names.
    :return: Selection summary including directories and qualifying hot stars.
    """
    obsdirs = sorted(set(np.array(table['OBSDIR'], dtype=str)))
    ndir = int(criteria['ndir'])
    if len(obsdirs) < ndir:
        return empty_selection()
    combinations = math.comb(len(obsdirs), ndir)
    if combinations <= EXACT_COMBINATION_LIMIT:
        best = evaluate_combinations(table, criteria, tstars,
                                     itertools.combinations(obsdirs, ndir))
    else:
        best = beam_select(table, criteria, tstars, obsdirs, ndir)
    if best is None:
        return empty_selection()
    return best


def empty_selection() -> Dict[str, Any]:
    """Return the stable empty selection structure.

    :return: Empty selection summary.
    """
    return dict(obsdirs=[], hot_stars=[], score=(0, 0, 0, 0.0))


def evaluate_combinations(table: Table, criteria: Dict[str, Any],
                          tstars: Sequence[str],
                          combinations: Iterable[Tuple[str, ...]]
                          ) -> Optional[Dict[str, Any]]:
    """Evaluate candidate night combinations and retain the best feasible one.

    :param table: Metadata table.
    :param criteria: Selection criteria.
    :param tstars: Telluric hot-star names.
    :param combinations: Candidate observation-directory tuples.
    :return: Best selection or None.
    """
    best = None
    for combination in combinations:
        candidate = evaluate_selection(table, criteria, tstars, combination)
        if candidate is None:
            continue
        if best is None or candidate['score'] > best['score']:
            best = candidate
    return best


def beam_select(table: Table, criteria: Dict[str, Any],
                tstars: Sequence[str], obsdirs: Sequence[str], ndir: int
                ) -> Optional[Dict[str, Any]]:
    """Run deterministic bounded-width selection for large night pools.

    :param table: Metadata table.
    :param criteria: Selection criteria.
    :param tstars: Telluric hot-star names.
    :param obsdirs: Candidate night names.
    :param ndir: Number of nights to select.
    :return: Best feasible selection or None.
    """
    beam = [tuple()]
    for position in range(ndir):
        expanded = []
        for partial in beam:
            last = partial[-1] if partial else None
            start = 0 if last is None else obsdirs.index(last) + 1
            remaining = ndir - len(partial)
            stop = len(obsdirs) - remaining + 1
            for obsdir in obsdirs[start:stop]:
                expanded.append(partial + (obsdir,))
        expanded = list({item for item in expanded})
        expanded.sort(key=lambda item: (-partial_rank(table, tstars, item),
                                       item))
        beam = expanded[:BEAM_WIDTH]
    return evaluate_combinations(table, criteria, tstars, beam)


def partial_rank(table: Table, tstars: Sequence[str],
                 obsdirs: Tuple[str, ...]) -> float:
    """Rank partial beams by unique hot stars and represented observations.

    :param table: Metadata table.
    :param tstars: Telluric hot-star names.
    :param obsdirs: Partial selected observation directories.
    :return: Scalar rank used only to retain beam candidates.
    """
    if len(obsdirs) == 0:
        return 0.0
    mask = np.isin(table['OBSDIR'], obsdirs)
    selected = table[mask]
    hot = np.isin(selected['OBJNAME'], tstars)
    unique_hot = len(set(selected['OBJNAME'][hot]))
    hot_count = int(np.sum(hot))
    return float(unique_hot * 1000000 + hot_count * 1000 + len(selected))


def evaluate_selection(table: Table, criteria: Dict[str, Any],
                       tstars: Sequence[str],
                       obsdirs: Tuple[str, ...]
                       ) -> Optional[Dict[str, Any]]:
    """Check one night set against all required science and BERV constraints.

    :param table: Metadata table.
    :param criteria: Selection criteria.
    :param tstars: Telluric hot-star names.
    :param obsdirs: Candidate observation directories.
    :return: Feasible selection summary or None.
    """
    mask = np.isin(table['OBSDIR'], obsdirs)
    selected = table[mask]
    science_counts = dict()
    coverage_total = 0.0
    for objname in criteria['objnames']:
        objmask = selected['OBJNAME'] == objname
        count = int(np.sum(objmask))
        if count < criteria['minsci']:
            return None
        berv = np.array(selected['BERV'][objmask], dtype=float)
        finite = berv[np.isfinite(berv)]
        if len(finite) == 0:
            return None
        coverage = float(np.ptp(finite))
        if coverage < criteria['bervcov']:
            return None
        science_counts[objname] = count
        coverage_total += coverage
    hot_counts = dict()
    for hot_star in set(np.array(selected['OBJNAME'], dtype=str)):
        if hot_star not in tstars:
            continue
        count = int(np.sum(selected['OBJNAME'] == hot_star))
        if count >= criteria['minhot']:
            hot_counts[hot_star] = count
    if len(hot_counts) < criteria['uniquehot']:
        return None
    hot_total = int(sum(hot_counts.values()))
    science_total = int(sum(science_counts.values()))
    score = (len(hot_counts), hot_total, science_total, coverage_total)
    names = [str(obsdir) for obsdir in obsdirs]
    return dict(obsdirs=names, hot_stars=sorted(hot_counts),
                score=score, hot_counts=hot_counts,
                science_counts=science_counts)


def report_selection(params: ParamDict, table: Table,
                     obsdirs: Sequence[str], hot_stars: Sequence[str],
                     criteria: Dict[str, Any]) -> None:
    """Report target counts and selected raw files.

    :param params: APERO parameter dictionary.
    :param table: Metadata table.
    :param obsdirs: Selected observation directories.
    :param hot_stars: Qualifying telluric hot stars.
    :param criteria: Selection criteria.
    :return: None; writes a readable report.
    """
    mask = np.isin(table['OBSDIR'], obsdirs)
    selected = table[mask]
    WLOG(params, 'info', params['LOG.HEADER'])
    WLOG(params, 'info', textentry('40-503-00071'))
    for objname in hot_stars:
        count = int(np.sum(selected['OBJNAME'] == objname))
        margs = ['hot', objname, count]
        WLOG(params, 'info', textentry('40-503-00072', args=margs),
             wrap=False)
    for objname in criteria['objnames']:
        count = int(np.sum(selected['OBJNAME'] == objname))
        margs = ['science', objname, count]
        WLOG(params, 'info', textentry('40-503-00072', args=margs),
             wrap=False)
    WLOG(params, 'info', textentry('40-503-00073'), wrap=False)
    order = np.lexsort((selected['MJD'], selected['OBSDIR']))
    row_format = ('  {0:16s} {1:28s} {2:12.5f} {3:16s} {4:10.4f} '
                  '{5:20s} {6}')
    for row in selected[order]:
        values = [str(row['OBSDIR']), str(row['FILENAME']),
                  float(row['MJD']), str(row['DPRTYPE']),
                  float(row['BERV']), str(row['TYPE']),
                  str(row['OBJNAME'])]
        WLOG(params, '', row_format.format(*values), wrap=False)


def maybe_copy_dataset(params: ParamDict, table: Table,
                       obsdirs: Sequence[str], hot_stars: Sequence[str],
                       criteria: Dict[str, Any]) -> List[str]:
    """Prompt for or perform selective copying of the chosen raw data.

    :param params: APERO parameter dictionary.
    :param table: Metadata table.
    :param obsdirs: Selected observation directories.
    :param hot_stars: Qualifying hot stars retained by the selection.
    :param criteria: Selection criteria including copy controls.
    :return: Copied absolute destination paths.
    """
    choice = criteria['copy']
    copy_mode = criteria['copymode']
    if choice is False:
        return []
    if choice is None and copy_mode is not None:
        choice = True
    if choice is None:
        if not sys.stdin.isatty():
            return []
        question = textentry('40-503-00074')
        choice = bool(drs_text.user_input(question, dtype='YN'))
    if not choice:
        return []
    if copy_mode is None:
        if sys.stdin.isatty():
            mode_question = textentry('40-503-00079')
            copy_mode = drs_text.user_input(
                mode_question, dtype='str', options=['copy', 'symlink'],
                default='copy'
            )
        else:
            copy_mode = 'copy'
    outdir = criteria['outdir']
    if outdir is None:
        if not sys.stdin.isatty():
            raise drs_log.AperoCodedException(params,
                                              '40-503-00075')
        outdir = input(textentry('40-503-00076')).strip()
        outdir = os.path.abspath(os.path.expanduser(outdir))
    copy_args = [params, table, obsdirs, hot_stars, outdir,
                 criteria['objnames'], str(copy_mode)]
    return copy_selected_files(*copy_args)


def copy_selected_files(params: ParamDict, table: Table,
                        obsdirs: Sequence[str], hot_stars: Sequence[str],
                        outdir: str, objnames: Sequence[str],
                        copy_mode: str = 'copy') -> List[str]:
    """Copy calibrations and selected object files to an observation tree.

    :param params: APERO parameter dictionary.
    :param table: Selected metadata table.
    :param obsdirs: Observation directories to copy from.
    :param hot_stars: Qualifying hot-star names.
    :param outdir: Destination root.
    :param objnames: Requested science object names.
    :param copy_mode: ``copy`` for physical copies or ``symlink`` for links.
    :return: Absolute output paths created in source order.
    """
    os.makedirs(outdir, exist_ok=True)
    object_types = set(params['PP.OBJ_DPRTYPES'])
    allowed_objects = set(hot_stars) | set(objnames)
    selected = table[np.isin(table['OBSDIR'], obsdirs)]
    copied = []
    for row in selected:
        is_calibration = str(row['DPRTYPE']) not in object_types
        is_target = str(row['OBJNAME']) in allowed_objects
        if not is_calibration and not is_target:
            continue
        source_args = [params, 'raw', str(row['OBSDIR']),
                       str(row['FILENAME'])]
        source = drs_file.DrsPath.get_abs_paths(*source_args)
        destination_dir = os.path.join(outdir, str(row['OBSDIR']))
        destination = os.path.join(destination_dir, str(row['FILENAME']))
        os.makedirs(destination_dir, exist_ok=True)
        if os.path.lexists(destination):
            os.remove(destination)
        if copy_mode == 'symlink':
            os.symlink(str(source), destination)
        else:
            shutil.copy2(str(source), destination)
        copied.append(destination)
        margs = [destination, copy_mode]
        WLOG(params, '', textentry('40-503-00077', args=margs),
             wrap=False)
    margs = [len(copied), outdir, copy_mode]
    WLOG(params, 'info', textentry('40-503-00078', args=margs))
    return copied


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================

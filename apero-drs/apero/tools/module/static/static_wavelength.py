#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Static wavelength calibration: a first wavelength solution of every fiber
from one extracted HC and one extracted FP exposure, with no prior wavelength
solution and no prior cavity length.

===============================================================================
Code Steps (checkpointable, see static_steps.wavelength_step_info):
===============================================================================
    1. hc_catalogue: build (or load) the HC line catalogue (STATIC_HC_CAT).
    2. night_reduction: get the extracted HC and FP of every fiber (running
       the static night through apero_processing when asked).
    3. ref_cavity: on the reference fiber, find the FP comb and HC lines of
       every order and search the cavity length (static_coarse_solver).
    4. ref_solve: on the reference fiber, the integers of every order and
       the cavity D(lambda), hence the wavelengths (with the user's fixes:
       excluded orders, forced integers, cavity override).
    5. other_fibers: the other fibers, from the reference fiber's cavity
       (or blind when wavelength.independent is set).
    6. plots: cavity search, cavity residuals, HC residuals, rms per order.
    7. products: STATIC_WAVE_REF per fiber and the cavity file
       (CAL.WAVE.GEN.CAVITY_LL_FILE).
    8. update_repo: copy the files into the APERO assets.

The solver is static_coarse_solver (ported from coarsewave). The nominal
wavelength recipes (apero_wave_ref, apero_wave_night) are not used here.

Created on 2025-06-02 at 08:50

@author: artigau, cook
"""
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from astropy import units as uu
from astropy.table import Table
from astroquery.vizier import Vizier

from aperocore import checkpoint
from aperocore import drs_lang
from aperocore import math as mp
from aperocore.base import physics
from aperocore.constants import load_functions
from aperocore.constants import param_functions
from aperocore.core import drs_log
from aperocore.io import drs_io

from apero.base import base as apero_base
from apero.instruments import select
from apero.io import drs_fits
from apero.science.calib import wave as wave_mod
from apero.tools.module.static import drs_static
from apero.tools.module.static import static_steps
from apero.tools.module.static import static_coarse_features
from apero.tools.module.static import static_coarse_solver as coarse

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.static.static_wavelength.py'
__INSTRUMENT__ = 'None'
# Get version and author
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# get param dict
ParamDict = param_functions.ParamDict
# Get Logging function
WLOG = drs_log.wlog
# Get the text types
textentry = drs_lang.textentry
# speed of light
speed_of_light_kms = physics.speed_of_light_kms
# get exceptions
AperoCodedException = drs_log.AperoCodedException
# extension of the extracted HC and FP files
EXTRACTED_EXT = 'QL_E2DS_FF'
# solver settings (wavelength.coarse) used by the cavity search: changing
#    one means searching again
SEARCH_KEYS = ('wave_first', 'wave_last', 'wave_tol', 'resolution',
               'cavity_mm', 'n_hc_search', 'n_hc_fit', 'n_probes', 'sign',
               'oversamp', 'tol_scale')
# solver settings used once the cavity is known
SOLVE_KEYS = ('cavity_deg', 'wave_deg', 'min_z', 'narrow_window',
              'narrow_window2', 'fill', 'ref_deg')
# the user's fixes of one fiber (wavelength.fixes.<fiber>)
FIX_KEYS = ('excluded', 'forced_m', 'forced_offset', 'cavity_override')
# prefix of the cavity search values in the checkpoint state
SEARCH_PREFIX = 'search'


# =============================================================================
# Define step functions
# =============================================================================
def static_wavelength_plan(parent_path: Optional[List[str]] = None
                           ) -> List[dict]:
    """Declare the static wavelength steps for progress views.

    :param parent_path: Names of the enclosing progress steps (e.g. the
                        Recipe step opened by drs_startup), or None.
    :return: JSON-friendly plan matching the progress step paths.
    """
    return drs_static.step_plan(static_steps.wavelength_step_info(),
                                parent_path)


def wavelength_fibers(sparams: Dict[str, Any]) -> Tuple[str, List[str]]:
    """The reference fiber and every fiber to solve (reference first).

    :param sparams: Static setup parameters.
    :return: (reference fiber, fibers to solve).
    """
    wparams = sparams['wavelength']
    ref_fiber = wparams['wave_fiber']
    fibers = wparams.get('fibers')
    if fibers is None:
        science_fibers, reference_fiber = all_fibers()
        fibers = list(science_fibers) + [reference_fiber]
    fibers = [str(fiber) for fiber in fibers]
    ordered = [ref_fiber] + [fiber for fiber in fibers if fiber != ref_fiber]
    return ref_fiber, ordered


def all_fibers() -> Tuple[List[str], str]:
    """Science fibers and reference fiber of the instrument.

    :return: (science fibers, reference fiber).
    """
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    science_fibers, ref_fiber = pconst.FIBER_KINDS()
    return list(science_fibers), ref_fiber


def fiber_fixes(params: ParamDict, sparams: Dict[str, Any],
                fiber: str) -> Dict[str, Any]:
    """The user's fixes for one fiber (wavelength.fixes.<fiber>).

    forced_m gives integers in the numbering of a previous result, whose
    global integer offset was forced_offset (the solver's offset_applied):
    the solver gets M - forced_offset.

    :param params: APERO parameter dictionary.
    :param sparams: Static setup parameters.
    :param fiber: Fiber name.
    :return: dict(excluded, forced_m, forced_offset, cavity_override).
    """
    fixes = (sparams['wavelength'].get('fixes') or dict()).get(fiber)
    fixes = dict() if fixes is None else fixes
    reason = None
    if not isinstance(fixes, dict):
        reason = 'not a mapping'
    elif any(key not in FIX_KEYS for key in fixes):
        reason = 'unknown key'
    if reason is None:
        excluded = fixes.get('excluded') or []
        forced = fixes.get('forced_m') or dict()
        offset = fixes.get('forced_offset') or 0
        override = fixes.get('cavity_override')
        try:
            excluded = sorted(int(order) for order in excluded)
            forced = {int(order): int(mval) for order, mval in forced.items()}
            offset = int(offset)
            if override is not None:
                override = float(override)
                if not np.isfinite(override) or override <= 0:
                    raise ValueError('cavity_override')
        except (TypeError, ValueError, AttributeError) as error:
            reason = str(error)
    if reason is not None:
        # error: Invalid static wavelength fixes for fiber {0}: {1}
        raise AperoCodedException(params, '09-518-00104',
                                  targs=[fiber, reason])
    return dict(excluded=excluded, forced_m=forced, forced_offset=offset,
                cavity_override=override)


def solver_settings(sparams: Dict[str, Any],
                    fixes: Optional[Dict[str, Any]] = None,
                    search: bool = False) -> coarse.Settings:
    """Solver settings from the static yaml.

    :param sparams: Static setup parameters.
    :param fixes: Output of fiber_fixes (none when None).
    :param search: True: settings of the cavity search (no fixes).
    :return: Solver settings.
    """
    wparams = sparams['wavelength']
    cparams = dict(wparams['coarse'])
    ions = tuple(str(ion) for ion in wparams['input_hc_cat']['species_keep'])
    cavity_mm = cparams.get('cavity_mm')
    resolution = cparams.get('resolution')
    settings = coarse.Settings(
        wave_first=float(cparams['wave_first']),
        wave_last=float(cparams['wave_last']), ions=ions,
        resolution=None if not resolution else float(resolution),
        cavity_mm=None if not cavity_mm else tuple(float(value)
                                                   for value in cavity_mm))
    for key in SEARCH_KEYS + SOLVE_KEYS + ('workers',):
        if key in ('wave_first', 'wave_last', 'resolution', 'cavity_mm'):
            continue
        if cparams.get(key) is not None:
            default = getattr(settings, key)
            setattr(settings, key, type(default)(cparams[key]))
    if fixes is not None and not search:
        settings.excluded = tuple(fixes['excluded'])
        settings.forced_m = {order: mval - fixes['forced_offset']
                             for order, mval in fixes['forced_m'].items()}
        settings.cavity_override = fixes['cavity_override']
    return settings


def wavelength_steps(params: ParamDict, recipe: Any, sparams: Dict[str, Any],
                     cal_path: str) -> List[checkpoint.Step]:
    """Build the checkpointable static wavelength steps.

    Each step reads the values of the earlier steps from the state and
    returns the values it creates (paths, arrays and JSON values). The
    explicit yaml inputs of each step are declared as its settings, so a
    checkpoint made before a setting changed is detected on resume. The
    cavity search (the slow step) only depends on the search settings: a
    resume after it may change the user's fixes and the fit settings.

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing output files and plotting hooks.
    :param sparams: Static setup parameters.
    :param cal_path: Directory the static files are written to.
    :return: Ordered steps (see static_steps.wavelength_step_info).
    """
    wparams = sparams['wavelength']
    files = sparams.get('files') or dict()
    ref_fiber, fibers = wavelength_fibers(sparams)
    if ref_fiber not in fibers:
        # error: Reference fiber {0} is not in the fibers to solve: {1}
        raise AperoCodedException(params, '09-518-00105',
                                  targs=[ref_fiber, ', '.join(fibers)])
    fixes = {fiber: fiber_fixes(params, sparams, fiber) for fiber in fibers}
    cparams = dict(wparams['coarse'])
    search_settings = {key: cparams.get(key) for key in SEARCH_KEYS}
    search_settings.update(wave_fiber=ref_fiber,
                           ions=list(wparams['input_hc_cat']['species_keep']))
    solve_settings = {key: cparams.get(key) for key in SOLVE_KEYS}
    info = {key: (label, work) for key, label, work in
            static_steps.wavelength_step_info()}

    def _log(level: str, code: str, args: List[Any]) -> None:
        """Solver messages to the APERO log."""
        WLOG(params, level, textentry(code, args=args))

    def _hc_catalogue(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 1: build or load the HC catalogue."""
        ofiles = dict()
        if wparams['run_generate_hc_catalogue']:
            ofiles = generate_hc_catalogue(params, recipe, sparams, cal_path,
                                           ofiles)
        else:
            ofiles = drs_static.get_hc_cat_file(params, recipe, sparams,
                                                cal_path, ofiles)
        return dict(hc_cat_file=ofiles['STATIC_HC_CAT'].filename)

    def _night_reduction(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 2: the extracted HC and FP of every fiber."""
        ofiles = dict()
        if wparams['run_generate_night']:
            ofiles = drs_static.proxy_processing(params, recipe, sparams,
                                                 cal_path, ofiles,
                                                 fibers=fibers)
        else:
            ofiles = drs_static.get_q2ds_files(params, recipe, sparams,
                                               cal_path, ofiles, fibers=fibers)
        q2ds = ofiles['STATIC_Q2DS']
        hc_ref, fp_ref = q2ds[ref_fiber]
        # the time of the solution: the mean of the HC and FP exposures
        hc_ref.hdulist_load(params, EXTRACTED_EXT)
        fp_ref.hdulist_load(params, EXTRACTED_EXT)
        hc_time = hc_ref.get_hkey('KW_MID_OBS_TIME', dtype=float)
        fp_time = fp_ref.get_hkey('KW_MID_OBS_TIME', dtype=float)
        return dict(fibers=list(fibers),
                    hc_files=[q2ds[fiber][0].filename for fiber in fibers],
                    fp_files=[q2ds[fiber][1].filename for fiber in fibers],
                    wave_time=float((hc_time + fp_time) / 2))

    def _ref_cavity(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 3: features and cavity search of the reference fiber."""
        settings = solver_settings(sparams, search=True)
        sol = make_solver(params, recipe, cal_path, state, 0, settings, _log)
        sol.prepare()
        try:
            sol.search_cavity()
        except coarse.CoarseSolverError as error:
            raise AperoCodedException(params, error.code, targs=error.targs)
        return coarse.add_prefix(coarse.search_values(sol), SEARCH_PREFIX)

    def _ref_solve(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 4: integers, cavity and wavelengths of the reference."""
        settings = solver_settings(sparams, fixes[ref_fiber])
        sol = make_solver(params, recipe, cal_path, state, 0, settings, _log)
        search = coarse.take_prefix(state, SEARCH_PREFIX)
        sol.prepare()
        sol.restore_search(coarse.search_from_values(search))
        try:
            sol.solve()
        except coarse.CoarseSolverError as error:
            raise AperoCodedException(params, error.code, targs=error.targs)
        values = coarse.add_prefix(coarse.solution_values(sol), 'fib0')
        # the summary plot of the reference fiber (checked before the
        #    other fibers are solved from its cavity)
        _summary_plot(dict(state, **values), [ref_fiber])
        return values

    def _summary_plot(state: Dict[str, Any], plot_fibers: List[str]) -> None:
        """The summary plot of each of these solved fibers."""
        solutions = fiber_solutions(state)
        for fiber in plot_fibers:
            if fiber in solutions:
                recipe.plot('SUM_STATIC_WAVE', solutions=solutions,
                            fiber=fiber)

    def _other_fibers(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 5: the other fibers (with the reference cavity)."""
        ref_values = coarse.take_prefix(state, 'fib0')
        reference = coarse.reference_from_values(ref_values)
        out = dict()
        solutions = {ref_fiber: ref_values}
        for it, fiber in enumerate(fibers[1:], start=1):
            settings = solver_settings(sparams, fixes[fiber])
            sol = make_solver(params, recipe, cal_path, state, it, settings,
                              _log)
            try:
                if wparams.get('independent'):
                    # log: Solving fiber {0} (cavity unknown)
                    WLOG(params, 'info', textentry('40-518-00919',
                                                   args=[fiber]))
                    sol.run()
                else:
                    # log: Solving fiber {0} with the cavity of fiber {1}
                    WLOG(params, 'info', textentry('40-518-00918',
                                                   args=[fiber, ref_fiber]))
                    sol.run_with_reference(reference)
            except coarse.CoarseSolverError as error:
                raise AperoCodedException(params, error.code,
                                          targs=error.targs)
            values = coarse.solution_values(sol)
            solutions[fiber] = values
            out.update(coarse.add_prefix(values, 'fib{0}'.format(it)))
        coarse.compare_fibers(solutions, ref_fiber, log=_log)
        # the summary plot of every other fiber
        _summary_plot(dict(state, **out), fibers[1:])
        return out

    def _plots(state: Dict[str, Any]) -> None:
        """Step 6: plot the solutions (debug plots; the summary plot of
        each fiber is drawn by the step that solved it)."""
        solutions = fiber_solutions(state)
        recipe.plot('STATIC_WAVE', solutions=solutions)

    def _products(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 7: write the static wavelength files."""
        written = package_wavesol(params, recipe, cal_path, state, ref_fiber)
        return dict(products=written)

    def _update_repo(state: Dict[str, Any]) -> None:
        """Step 8: copy the static files into the APERO assets."""
        if not drs_static.has_custom_output_path(sparams):
            extra = [path for path in state.get('products', [])
                     if not path.endswith('.fits')]
            drs_static.update_repo(params, recipe, save_path=cal_path,
                                   outdir='calib', extra_files=extra)

    # the step functions, their code and their explicit yaml inputs
    night_settings = dict(run_generate_night=wparams['run_generate_night'],
                          night_dir=wparams.get('night_dir'), fibers=fibers,
                          raw_hc_file=files.get('raw_hc_file'),
                          raw_fp_file=files.get('raw_fp_file'))
    if wparams['run_generate_night']:
        for key in ('raw_dark_files', 'raw_dark_flat_files',
                    'raw_flat_dark_files', 'raw_flat_files'):
            night_settings[key] = files.get(key)
    definitions = [
        ('hc_catalogue', _hc_catalogue,
         [generate_hc_catalogue, get_hc_model, get_hc_lines],
         dict(run_generate_hc_catalogue=wparams['run_generate_hc_catalogue'],
              input_hc_cat=wparams['input_hc_cat'],
              wave_domain=wparams.get('wave_domain'),
              wave_approx=wparams.get('wave_approx'))),
        ('night_reduction', _night_reduction,
         [drs_static.get_q2ds_files, drs_static.proxy_processing],
         night_settings),
        ('ref_cavity', _ref_cavity,
         [coarse.Solver.prepare, coarse.Solver.search_cavity,
          coarse.Solver.find_cavity, coarse.vote,
          static_coarse_features.find_fp_peaks,
          static_coarse_features.find_hc_lines],
         search_settings),
        ('ref_solve', _ref_solve, [coarse.Solver.solve, coarse.Solver.fit,
                                   coarse.Solver.assign,
                                   coarse.Solver.continuity],
         dict(fixes=fixes[ref_fiber], **solve_settings)),
        ('other_fibers', _other_fibers,
         [coarse.Solver.run_with_reference, coarse.Solver.assign_from_cavity],
         dict(fixes={fiber: fixes[fiber] for fiber in fibers[1:]},
              independent=bool(wparams.get('independent')))),
        ('plots', _plots, [_plots], dict()),
        ('products', _products, [package_wavesol, fill_missing_orders],
         dict()),
        ('update_repo', _update_repo, [drs_static.update_repo],
         dict(custom_output=drs_static.has_custom_output_path(sparams)))]
    steps = []
    for key, func, code, settings in definitions:
        label, work = info[key]
        steps.append(checkpoint.Step(key, label, func, work=work,
                                     settings=settings, code=code))
    return steps


def main(params: ParamDict, recipe: Any,
         sparams: Dict[str, Any]) -> None:
    """Generate and package the static wavelength products.

    The steps can be checkpointed (see drs_static.run_static_steps): stop
    after the cavity search, look at the plots, change the fixes
    (wavelength.fixes) and resume from the cavity search checkpoint.

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing output files and plotting hooks.
    :param sparams: Static wavelength setup parameters.
    :return: None. Creates the static wavelength files.
    """
    # -------------------------------------------------------------------------
    # sort out calibration path (this is where we are saving things to)
    cal_path = drs_static.get_output_path(params, sparams, 'CAL_PATH')
    os.makedirs(cal_path, exist_ok=True)
    # -------------------------------------------------------------------------
    # build the steps
    steps = wavelength_steps(params, recipe, sparams, cal_path)
    # provenance stored with (and compared against) every checkpoint
    context = dict(instrument=params['OBS.INSTRUMENT'], version=__version__,
                   cal_path=cal_path)
    # -------------------------------------------------------------------------
    # run the steps
    drs_static.run_static_steps(params, steps, static_wavelength_plan,
                                context)


# =============================================================================
# Define solver functions
# =============================================================================
def load_lines(params: ParamDict, recipe: Any,
               cal_path: str) -> coarse.LineList:
    """The HC catalogue (STATIC_HC_CAT) as the solver's line list.

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing the static catalogue definition.
    :param cal_path: Directory holding the catalogue.
    :return: Line list.
    """
    hc_cat_file = recipe.outputs['STATIC_HC_CAT'].newcopy(params=params)
    hc_cat_file.construct_filename(path=cal_path)
    table = hc_cat_file.hdulist_load(params, 'HC_CAT')
    return coarse.LineList.from_arrays(np.array(table['wavelength']),
                                       np.array(table['flux'], dtype=float),
                                       np.array(table['species']))


def load_extracted(params: ParamDict, filename: str) -> np.ndarray:
    """Extracted spectrum (orders x pixels) of an HC or FP file.

    :param params: APERO parameter dictionary.
    :param filename: Extracted file (see drs_static.get_q2ds_files).
    :return: Image.
    """
    return np.array(drs_fits.readfits(params, filename, getdata=True,
                                      extname=EXTRACTED_EXT), dtype=float)


def make_solver(params: ParamDict, recipe: Any, cal_path: str,
                state: Dict[str, Any], index: int,
                settings: coarse.Settings, log: coarse.LogFunc
                ) -> coarse.Solver:
    """A solver for one fiber of the night_reduction step.

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing the static catalogue definition.
    :param cal_path: Directory holding the catalogue.
    :param state: Checkpoint state (after night_reduction).
    :param index: Index of the fiber in state['fibers'].
    :param settings: Solver settings.
    :param log: Log function.
    :return: Solver.
    """
    fiber = state['fibers'][index]
    fp_image = load_extracted(params, state['fp_files'][index])
    hc_image = load_extracted(params, state['hc_files'][index])
    lines = load_lines(params, recipe, cal_path)
    return coarse.Solver(fp_image, hc_image, settings, lines, label=fiber,
                         log=log)


def fiber_solutions(state: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """The solution values of every solved fiber.

    :param state: Checkpoint state (after other_fibers).
    :return: fiber -> solution values (reference first).
    """
    out = dict()
    for it, fiber in enumerate(state['fibers']):
        values = coarse.take_prefix(state, 'fib{0}'.format(it))
        if values:
            out[fiber] = values
    search = coarse.take_prefix(state, SEARCH_PREFIX)
    if search and state['fibers'][0] in out:
        out[state['fibers'][0]]['search'] = search
    return out


def fill_missing_orders(params: ParamDict, fiber: str,
                        values: Dict[str, Any]) -> Tuple[np.ndarray,
                                                         np.ndarray]:
    """Wavelengths of the orders without a solution, from the others.

    The static solution is the first guess of every later wavelength
    calibration, which needs every order: each Chebyshev coefficient is
    fitted across the solved orders (robust polynomial in order number).

    :param params: APERO parameter dictionary.
    :param fiber: Fiber name (for the log).
    :param values: Solution values (see static_coarse_solver).
    :return: (wave map, Chebyshev coefficients), every order filled when
             at least 3 orders are solved.
    """
    wave = np.array(values['wave'], float)
    cheb = np.array(values['cheb'], float)
    norders, npix = wave.shape
    solved = np.all(np.isfinite(cheb), axis=1)
    missing = np.where(~solved)[0]
    if len(missing) == 0:
        return wave, cheb
    orders = np.arange(norders)
    if solved.sum() < 3:
        # warning: Fiber {0}: too few solved orders to fill orders {1}
        WLOG(params, 'warning', textentry('10-518-00016',
                                          args=[fiber, list(missing)]))
        return wave, cheb
    deg = int(min(5, max(1, solved.sum() // 4)))
    for icoeff in range(cheb.shape[1]):
        fit, _ = static_coarse_features.robust_polyfit(
            orders[solved], cheb[solved, icoeff], deg, nsig=4)
        cheb[missing, icoeff] = np.polyval(fit, missing)
    xnorm = 2 * np.arange(npix) / (npix - 1) - 1
    for order_num in missing:
        wave[order_num] = np.polynomial.chebyshev.chebval(xnorm,
                                                          cheb[order_num])
    # warning: Fiber {0}: orders {1} have no solution; filled from the
    #          coefficients of the other orders
    WLOG(params, 'warning', textentry('10-518-00014',
                                      args=[fiber, list(missing)]))
    return wave, cheb


def solution_qc(values: Dict[str, Any], source: str) -> list:
    """The fit statistics of a fiber's solution as quality control lists.

    They are informational (logic 'None', always passed): the static
    solution has no thresholds, the onboarding review shows the values.

    :param values: Solution values of the fiber (coarse.solution_values).
    :param source: Fiber whose solution was used.
    :return: [names, values, logic, pass] (see DrsFitsFile.add_qckeys).
    """
    summary = values.get('summary', dict())
    norders = int(values.get('norders', 0))
    rows = [('ORDERS SOLVED', int(summary.get('n_orders', 0))),
            ('ORDERS TOTAL', norders),
            ('HC LINES', int(summary.get('n_lines', 0))),
            ('HC RMS M/S', float(summary.get('rms', np.nan))),
            ('HC MEDIAN M/S', float(summary.get('median', np.nan))),
            ('SOLUTION FIBER', str(source))]
    names = [row[0] for row in rows]
    qc_values = [row[1] for row in rows]
    return [names, qc_values, ['None'] * len(rows), [1] * len(rows)]


def package_wavesol(params: ParamDict, recipe: Any, cal_path: str,
                    state: Dict[str, Any], ref_fiber: str) -> List[str]:
    """Write STATIC_WAVE_REF for every fiber and the cavity file.

    Fibers that were not solved get the reference fiber's solution. The
    cavity file (CAL.WAVE.GEN.CAVITY_LL_FILE) holds the polynomial of the
    cavity length d = D / 2 (nm) against wavelength (nm), highest power
    first, from the reference fiber.

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing the static file definitions.
    :param cal_path: Directory the files are written to.
    :param state: Checkpoint state (after other_fibers).
    :param ref_fiber: Reference fiber.
    :return: Paths written.
    """
    # set function name
    func_name = __NAME__ + '.package_wavesol()'
    solutions = fiber_solutions(state)
    written = []
    hc_files = dict(zip(state['fibers'], state['hc_files']))
    fp_files = dict(zip(state['fibers'], state['fp_files']))
    science_fibers, reference_fiber = all_fibers()
    for fiber in science_fibers + [reference_fiber]:
        source = fiber if fiber in solutions else ref_fiber
        if source != fiber:
            # warning: Fiber {0} was not solved: using the solution of
            #          fiber {1}
            WLOG(params, 'warning', textentry('10-518-00013',
                                              args=[fiber, ref_fiber]))
        values = solutions[source]
        wave, cheb = fill_missing_orders(params, source, values)
        # set up the header kwargs
        hdr_kwargs = dict()
        hdr_kwargs['KW_INFILE1'] = dict(
            DIM=1, VALUES=[os.path.basename(hc_files[source])], DIM1='file')
        hdr_kwargs['KW_INFILE2'] = dict(
            DIM=1, VALUES=[os.path.basename(fp_files[source])], DIM1='file')
        hdr_kwargs['KW_MID_OBS_TIME'] = state['wave_time']
        hdr_kwargs['KW_FIBER'] = fiber
        if np.all(np.isfinite(cheb)):
            hdr_kwargs['KW_WAVECOEFFS'] = dict(DIM=2, VALUES=cheb,
                                               DIM1='order', DIM2='coeff')
        # set up the wave properties
        cavity = coarse.cavity_poly_lambda(values)
        wprops = ParamDict()
        wprops['WAVEFILE'] = 'Unknown'
        wprops['WAVEMAP'] = wave
        wprops['WAVETIME'] = state['wave_time']
        wprops['WAVEPATH'] = cal_path
        wprops['WAVESOURCE'] = 'Static'
        wprops['NBO'] = wave.shape[0]
        wprops['DEG'] = cheb.shape[1] - 1
        wprops['COEFFS'] = cheb
        wprops['EORDERS'] = None
        for key in ('WFP_FILE', 'WFP_DRIFT', 'WFP_FWHM', 'WFP_CONTRAST',
                    'WFP_MASK', 'WFP_TARG_RV', 'WFP_WIDTH', 'WFP_STEP'):
            wprops[key] = 'None'
        wprops['WFP_LINES'] = None
        wprops['CAVITY'] = cavity
        wprops['CAVITY_DEG'] = len(cavity) - 1
        wprops['CAVITY_PEDESTAL'] = 0.0
        wprops['SLOPE_HC_VEL'] = np.zeros(2)
        wprops['ERR_HC_VEL'] = np.zeros(2)
        wprops['WAVE_POLY_TYPE'] = 'Chebyshev'
        wprops.set_sources(list(wprops.keys()), func_name)
        # get echelle orders
        wprops = wave_mod.get_echelle_orders(params, wprops)
        # ---------------------------------------------------------------------
        # get static file
        static_file = recipe.outputs['STATIC_WAVE_REF'].newcopy(params=params)
        # construct the filename from file instance
        static_file.construct_filename(path=cal_path, fiber=fiber)
        # set the wave file
        wprops['WAVEFILE'] = static_file.basename
        # add the standard wave keys to the static file
        static_file = wave_mod.add_wave_keys(static_file, wprops)
        # the fit statistics of the solution (informational quality
        #    control keys: they never fail, a review reads them)
        static_file.add_qckeys(solution_qc(values, source))
        drs_static.save_static_file(params, recipe, static_file,
                                    desc='wave solution', data_list=[wave],
                                    hdr_kwargs=hdr_kwargs)
        written.append(static_file.filename)
    # -------------------------------------------------------------------------
    # the cavity file (from the reference fiber)
    cavity_name = params['CAL.WAVE.GEN.CAVITY_LL_FILE']
    if cavity_name in (None, '', 'None'):
        # warning: Cavity file not written: CAL.WAVE.GEN.CAVITY_LL_FILE is
        #          not set
        WLOG(params, 'warning', textentry('10-518-00015'))
        return written
    cavity_file = os.path.join(cal_path, cavity_name)
    # log: Writing cavity file: {0}
    WLOG(params, '', textentry('40-518-00920', args=[cavity_file]))
    coeffs = coarse.cavity_poly_lambda(solutions[ref_fiber]) / 2
    with open(cavity_file, 'w') as handle:
        for coeff in coeffs:
            handle.write('{0!r}\n'.format(float(coeff)))
    written.append(cavity_file)
    return written


# =============================================================================
# Define HC catalogue functions
# =============================================================================
def generate_hc_catalogue(params: ParamDict, recipe: Any,
                          sparams: Dict[str, Any], cal_path: str,
                          ofiles: Dict[str, Any]) -> Dict[str, Any]:
    """Generate the filtered hollow-cathode line catalogue.

    With wavelength.input_hc_cat.window_size set (km/s), only the brightest
    line within that window is kept; null keeps every line (what the
    static solver expects).

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing the static catalogue output definition.
    :param sparams: Static wavelength setup parameters.
    :param cal_path: Directory where the catalogue is written.
    :param ofiles: Existing static output files, updated with the catalogue.
    :return: Output-file mapping including ``STATIC_HC_CAT``.
    """
    # print progress
    # log: Generating HC catalogue
    WLOG(params, 'info', textentry('40-518-00004'))
    # get the wavelength sparams for input hc cat
    wparams = sparams['wavelength']
    # download the hc model
    hc_model = get_hc_model(params, sparams)
    # only keep lines
    hc_table = get_hc_lines(params, recipe, sparams, hc_model)
    # -------------------------------------------------------------------------
    # remove duplicated lines (keep brightest within certain velocity range)
    # -------------------------------------------------------------------------
    # get the hc window
    hc_window = wparams['input_hc_cat'].get('window_size')
    if hc_window:
        # get the vectors for convience
        wavemap = np.array(hc_table['wavelength'])
        flux = np.array(hc_table['flux'])
        # lines to keep
        keep = np.zeros_like(wavemap, dtype=bool)
        # loop around table
        for it in range(len(hc_table)):
            # work out the velocity of every line compared to this iteration
            dv = (1 - wavemap[it] / wavemap) * speed_of_light_kms
            # find all lines within our velocity window
            good = np.abs(dv) < hc_window
            # if the flux of this peak is the max in itself velocity window
            #    keep it
            if flux[it] == mp.nanmax(flux[good]):
                keep[it] = True
        # cut down out hc_table
        hc_table = hc_table[keep]
    # -------------------------------------------------------------------------
    # get static file
    static_file = recipe.outputs['STATIC_HC_CAT'].newcopy(params=params)
    # construct the filename from file instance
    static_file.construct_filename(path=cal_path)
    # save static file
    drs_static.save_static_file(params, recipe, static_file,
                                desc='HC catalogue', data_list=[hc_table])
    # return the output files
    ofiles['STATIC_HC_CAT'] = static_file
    return ofiles


def get_hc_model(params: ParamDict, sparams: Dict[str, Any]) -> Table:
    """
    Get the HC mode using the wavelength.input_hc_cat.vizier-ref keyword
    from Vizier and save to input + wavelength.input_hc_cat.filename

    :param params: ParamDict, parameter dictionary of constants
    :param sparams: dict, parameters from yaml file

    :return: Table, the HC model
    """
    # get the wavelength sparams for input hc cat
    wparams = sparams['wavelength']['input_hc_cat']
    # get the vizier reference
    vizier_ref = wparams['vizier-ref']
    # construct the name for the downloaded hc model
    hc_model_file = os.path.join(sparams['inpath'], wparams['filename'])
    # -------------------------------------------------------------------------
    # if we already have the file don't download again
    if os.path.exists(hc_model_file):
        hc_table = drs_io.no_mask_table(Table.read(hc_model_file))
        return hc_table
    # -------------------------------------------------------------------------
    # deal with vizier-ref being a file on disk
    if os.path.exists(vizier_ref):
        table = drs_io.no_mask_table(Table.read(vizier_ref))
    else:
        # No row limit: get all rows
        Vizier.ROW_LIMIT = -1
        # Query the entire table
        try:
            tables = Vizier.get_catalogs(vizier_ref)  # type: ignore
            # get the first table
            table = tables[0]
        except Exception as e:
            eargs = [vizier_ref, type(e), str(e)]
            # raise an APERO exception
            # error: Failed to load model: {0} from Vizier \n {1}: {2}
            raise AperoCodedException(params, '09-518-00015', targs=eargs)
    # -------------------------------------------------------------------------
    # try to save the HC model to file
    try:
        # print that we are writing hc model file
        margs = [hc_model_file]
        # log: Saving HC model file to: {0}
        WLOG(params, '', textentry('40-518-00013', args=margs))
        # write to file
        table.write(hc_model_file, overwrite=True)
        # return tables[0]
        return table
    except Exception as e:
        eargs = [vizier_ref, hc_model_file, (e), str(e)]
        # raise an APERO exception
        # error: Failed to save model: {0} to: {1} \n {2}: {3}
        raise AperoCodedException(params, '09-518-00012', targs=eargs)


def get_hc_lines(params: ParamDict, recipe: Any,
                 sparams: Dict[str, Any],
                 table: Table) -> Table:
    """
    Cut down the HC model to only keep species and wavelength we are
    interested in.

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: Recipe providing the static catalogue definition.
    :param sparams: dict, parameters from yaml file
    :param table: Table, table containing HC model

    :return: Table, table containing the cut down HC model for lines we
             are interested in
    """
    # get the wavelength sparams for input hc cat
    wparams = sparams['wavelength']
    # get the required wavelength domain
    wavemin, wavemax = wparams['wave_domain']
    # get the wave approximation
    wave_approx = wparams['wave_approx']
    # get the species we want
    species_keep = wparams['input_hc_cat']['species_keep']
    # get the species column
    hc_species_col = wparams['input_hc_cat']['species_col']
    # get the flux column
    hc_flux_col = wparams['input_hc_cat']['flux_col']
    # get the wavelength column
    hc_wave_col = wparams['input_hc_cat']['wave_col']
    # get wavelength units and convert to astropy unit
    hc_wave_unit = wparams['input_hc_cat']['wave_units']
    # get the vizier reference
    vizier_ref = wparams['input_hc_cat']['vizier-ref']
    # -------------------------------------------------------------------------
    try:
        wave_unit = uu.Unit(hc_wave_unit)
    except Exception as e:
        eargs = [hc_wave_unit, type(e), str(e)]
        # error: wavelength.input_hc_Cat.wave_units={0} invalid. \n {1}: {2}
        raise AperoCodedException(params, '09-518-00013', targs=eargs)
    # make sure wavelength is in nm
    try:
        if table[hc_wave_col].unit is None:
            wavemap = (table[hc_wave_col] * wave_unit).to(uu.nm).value
        else:
            wavemap = (table[hc_wave_col].to(uu.nm)).value  # type: ignore
    except Exception as e:
        eargs = [hc_wave_unit, str(wave_unit), type(e), str(e)]
        # error: wavelength.input_hc_Cat.wave_units={0} [astropy={1}] invalid.
        #     \n {2}: {3}
        raise AperoCodedException(params, '09-518-00014', targs=eargs)
    # -------------------------------------------------------------------------
    # assume we don't want any lines at first
    smask = np.zeros(len(table), dtype=bool)
    # loop around species to keep from hc model
    for species in species_keep:
        # get the species as a character array
        species_arr = np.char.array(table[hc_species_col], unicode=True)
        # strip white space around species arr
        species_arr = np.char.strip(species_arr)
        # get a mask just for this species
        sp_mask = species_arr == species
        # get wavelength constraints
        sp_mask &= wavemap > wavemin * (1 - wave_approx)
        sp_mask &= wavemap < wavemax * (1 + wave_approx)
        # combine to full mask
        smask |= sp_mask
    # deal with no lines
    if np.sum(smask) == 0:
        eargs = [','.join(species_keep), wavemin, wavemax]
        # error: No lines left in HC model after cut \n Species: {0} \n
        #     Wavemin: {1} nm \n Wavemax: {2} nm
        raise AperoCodedException(params, '09-518-00010', targs=eargs)
    # get static file
    hccat = recipe.outputs['STATIC_HC_CAT'].newcopy(params=params)
    stbl = hccat.hdulist['HC_CAT']
    # lets make a new table, cut down to smask, and cleaned ready for use
    outtable = stbl.create_table(wavelength=wavemap[smask],
                                 flux=table[hc_flux_col][smask],
                                 species=table[hc_species_col][smask],
                                 source=[vizier_ref] * np.sum(smask))
    # lets sort the table by wavelength column
    outtable.sort('wavelength')
    # return the new, cleaned, cut down table
    return outtable


# =============================================================================
# Start of code
# =============================================================================
# Main code here
if __name__ == "__main__":
    # ----------------------------------------------------------------------
    # print 'Hello World!'
    print("Hello World!")

# =============================================================================
# End of code
# =============================================================================

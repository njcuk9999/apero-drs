#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Load, fit, validate, and write wavelength calibration solutions.

Created on 

@author: 
"""
import os
import warnings
from copy import deepcopy
from typing import Any, Dict, List, Tuple, Union

import numpy as np
from astropy import constants as cc
from astropy import units as uu
from astropy.table import Table
from scipy.ndimage import zoom
from scipy.optimize import curve_fit

from aperocore.base import base
from apero.base import base as apero_base
from aperocore.constants import param_functions
from aperocore.constants import load_functions
from aperocore import drs_lang
from aperocore import math as mp
from aperocore.core import drs_misc
from apero.core import drs_database
from apero.core import drs_file
from aperocore.core import drs_log
from aperocore.core import drs_text
from apero.utils import drs_data
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.utils import drs_utils
from apero.io import drs_fits
from apero.io import drs_image
from apero.io import drs_table
from apero.science import extract
from apero.science import velocity
from apero.science.calib import flat_blaze
from apero.science.calib import gen_calib
from apero.instruments import select
from aperocore.science.calib import wave_core


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'science.calib.wave.py'
__INSTRUMENT__ = 'None'
# Get version and author
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# get param dict
ParamDict = param_functions.ParamDict
DrsFitsFile = drs_file.DrsFitsFile
DrsRecipe = drs_recipe.DrsRecipe
RecipeLog = drs_utils.RecipeLog
# get calibration database
CalibDB = drs_database.CalibrationDatabase
# Get Logging function
WLOG = drs_log.wlog
# get exceptions
AperoCodedException = drs_log.AperoCodedException
# alias pcheck
pcheck = param_functions.PCheck(wlog=WLOG)
# Get the text types
textentry = drs_lang.textentry
# get Time
Time = base.Time
# Speed of light
# noinspection PyUnresolvedReferences
speed_of_light_ms = cc.c.to(uu.m / uu.s).value
# noinspection PyUnresolvedReferences
speed_of_light = cc.c.to(uu.km / uu.s).value
# Get function string
display_func = drs_misc.display_func
# define the header types
HeaderType = Union[drs_fits.Header, drs_fits.fits.Header, None]


# =============================================================================
# Define getting file functions
# =============================================================================

def select_hc_files(params: ParamDict, recipe: DrsRecipe,
                    hcfiles: List[DrsFitsFile]) -> List[DrsFitsFile]:
    """Select HC inputs by configured lamp dates and input quality.

    :param params: APERO parameters containing FILES.DATES.HCFILES.
    :param recipe: Wave recipe defining the minimum number of HC files.
    :param hcfiles: Input files with loaded headers.
    :return: Valid HC files in their original order.
    :raises AperoCodedException: If too few valid HC files remain.
    """
    selected = []
    if hcfiles:
        map_key, date_map = hcfiles[0]._date_filelogic_setup(params, 'HCFILES')
        for infile in hcfiles:
            keep_args = [params, infile, map_key, date_map]
            if hcfiles[0]._date_filelogic_keep(*keep_args):
                selected.append(infile)
    if selected:
        selected = drs_file.check_input_qc(params, selected, 'hc files',
                                            required=False)
    minimum = recipe.minimum_files.get('hcfiles', 1)
    if len(selected) < minimum:
        eargs = [len(selected), minimum]
        raise AperoCodedException(params, '09-017-00011', targs=eargs)
    return selected


def check_wavemap_e2ds_shape(params: ParamDict,
                             wavemap: np.ndarray,
                             e2ds_file: DrsFitsFile) -> None:
    """
    Check that initial wavemap shape matches extracted E2DS shape.

    Compares both dimensions of the wavemap against the E2DS file.
    Logs warnings if there are mismatches, which can cause line
    fitting to fail, especially at order edges.

    :param params: ParamDict, parameter dictionary
    :param wavemap: np.ndarray, the wavemap array
    :param e2ds_file: DrsFitsFile, the extracted E2DS file
    :return: None
    """
    # Get dimensions
    wavemap_shape = wavemap.shape
    e2ds_shape = e2ds_file.shape
    # Check shape[0] (number of orders)
    if wavemap_shape[0] != e2ds_shape[0]:
        eargs = [wavemap_shape[0], e2ds_shape[0]]
        # warning: Initial wave solution order count ({0}) does not match
        #     extracted E2DS order count ({1}). This mismatch can cause line
        #     fitting to fail. Check that the reference wave file matches the
        #     current instrument configuration.
        WLOG(params, 'warning', textentry('10-017-00015', args=eargs))
    # Check shape[1] (pixels per order)
    if wavemap_shape[1] != e2ds_shape[1]:
        eargs = [wavemap_shape[1], e2ds_shape[1]]
        # warning: Initial wave solution pixel count ({0}) does not match
        #     extracted E2DS pixel count ({1}). This mismatch can cause line
        #     fitting to fail, especially at order edges. Check that the
        #     reference wave file matches the extraction oversampling setting.
        WLOG(params, 'warning', textentry('10-017-00016', args=eargs))


def get_waveref_filename(params: ParamDict, recipe: DrsRecipe, fiber: str,
                         database: Union[CalibDB, None] = None
                         ) -> Tuple[str, Union[DrsFitsFile, None]]:
    """
    Load the reference wave solution

    Order of preference: WAVESOL_REF >> WAVESOL_DEFAULT

    :param params:
    :param fiber:
    :param database:
    :return:
    """
    # set function name
    func_name = display_func('get_waveref_filename', __NAME__)
    # get pseudo constants
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # deal with fibers that we don't have
    usefiber = pconst.FIBER_WAVE_TYPES(fiber)
    # get whether the user wants to bin the calibration times to a specific
    #   day fraction (i.e. midnight, midday) using CALIB_DB_DAYFRAC
    bintimes = params['CAL.GEN.BIN_IN_TIME']
    # ------------------------------------------------------------------------
    # load database
    if database is None:
        calibdbm = CalibDB(params, recipe.shortname)
        calibdbm.load_db()
    else:
        calibdbm = database
    # ------------------------------------------------------------------------
    # get file definition (order of preference)
    keys = ['WAVESOL_REF', 'WAVESOL_DEFAULT']
    filename, out_wave = None, None
    # loop around possible wave reference keys
    for k_it in range(len(keys)):
        # first check for wave reference generated by the drs
        gkwargs = dict(block_kind='red', required=False)
        out_wave = drs_file.get_file_definition(params, keys[k_it], **gkwargs)
        # if out_wave is None we need to check other keys
        if out_wave is None:
            continue
        # get calibration key
        key = out_wave.get_dbkey()
        # ---------------------------------------------------------------------
        # load reference key
        fout = calibdbm.get_calib_file(key, no_times=True, nentries=1,
                                       required=False, fiber=usefiber,
                                       bintimes=bintimes)
        filename, _, _ = fout
        # stop loop if we have found our reference file
        if filename is not None:
            break
    # ------------------------------------------------------------------------
    # if we still have no filename we have to use the static file
    if filename is None:
        filename = get_static_wavesol(params, fiber)
    # ------------------------------------------------------------------------
    # if we still have None we have a problem
    if filename is None:
        eargs = [', '.join(keys), func_name]
        # error: No reference wave solutions found in calibration database. \n
        #     Keys checked: {0} \n Function = {1}
        raise AperoCodedException(params, '09-017-00007', targs=eargs)
    else:
        # return the last valid wave entry
        return str(filename), out_wave


def get_static_wavesol(params: ParamDict, fiber: str) -> str:
    """Build the path to the configured static wave reference for a fiber."""
    # first check for wave reference generated by the drs
    gkwargs = dict(block_kind='asset', required=False)
    out_wave_file = drs_file.get_file_definition(params, 'STATIC_WAVE_REF',
                                                 **gkwargs)
    out_wave = out_wave_file.newcopy(params=params, fiber=fiber)
    # sort out detector path (this is where we are saving things to)
    cal_path = str(os.path.join(params['PATH.ASSETS'],
                                params['TOOLS.STATIC.CAL_PATH']))
    # construct the filename from file instance
    out_wave.construct_filename(path=cal_path, fiber=fiber)
    # push filename to variable
    filename = out_wave.filename
    # return filename
    return filename


WaveReturn = Tuple[DrsFitsFile, Union[np.ndarray, None], str, str, float]


def get_wave_solution_from_wavefile(params: ParamDict, recipe: DrsRecipe,
                                    usefiber: str,
                                    inwavefile: str, header: HeaderType,
                                    database: Union[CalibDB, None] = None,
                                    ref: bool = False) -> WaveReturn:
    """
    Get wave solution from a given wave filename

    :param params: ParamDict, parameter dictionary of constants
    :param usefiber: str, the fiber for this wave file
    :param inwavefile: str, the wave filename
    :param header: fits.Header, the header for this wave file
    :param database: calibration database instance or None - just so we don't
                     have to load it if already loaded
    :param ref: bool, if True we require the reference file (overrides the
                   wave filename

    :return: wave file instance, wave map, wave file name and mid exp time
    """
    # ------------------------------------------------------------------------
    # get file definitions (wave solution FP and wave solution HC)
    out_wave = drs_file.get_file_definition(params, 'WAVE_NIGHT',
                                            block_kind='red')
    # ------------------------------------------------------------------------
    # deal with reference = True
    if ref is True:
        # get reference path
        inwavefile, out_wave = get_waveref_filename(params, recipe,
                                                    fiber=usefiber,
                                                    database=database)
        # deal with out_wave from reference
        out_wave = out_wave
        source = 'reference'
    else:
        # ---------------------------------------------------------------------
        # setup calib db keys
        # ---------------------------------------------------------------------
        # get calibration key
        key = out_wave.get_dbkey()
        # ---------------------------------------------------------------------
        if database is None:
            # load the calibration database
            calibdbm = CalibDB(params, recipe.shortname)
            calibdbm.load_db()
        else:
            calibdbm = database
        # ---------------------------------------------------------------------
        # load filename from inputs/calibDB
        # ---------------------------------------------------------------------
        lkwargs = dict(userinputkey='WAVEFILE', database=calibdbm, key=key,
                       inheader=header, filename=inwavefile, fiber=usefiber,
                       return_filename=True, required=False)
        # load wave fp file
        cfile = gen_calib.CalibFile()
        cfile.load_calib_file(params, recipe.shortname, **lkwargs)
        # get filename and source from outputs
        inwavefile = cfile.filename
        source = cfile.source
        if not drs_text.null_text(source, ['None']):
            source += '[night]'
        # ---------------------------------------------------------------------
        # if inwavefile is still None
        if not cfile.found:
            # get reference path
            inwavefile, out_wave = get_waveref_filename(params, recipe,
                                                        fiber=usefiber,
                                                        database=database)
            # deal with out_wave from reference
            source = 'reference'
        # ---------------------------------------------------------------------
        # if we don't have a reference file wave solution, it should be within
        #   limits (if limits were checked)
        if not cfile.reference and not cfile.dtime_pass:
            # get error arguments
            eargs = cfile.dtime_eargs
            # log error
            # error: Calibration file ({0}) was selected as the calibration file
            #     but is not within desired limits ({2}>{3} days) \n ObsTime:
            #     {4} \n CalibTime:{5} \n File: {1} \n Function: {6}
            raise AperoCodedException(params, '09-002-00004', targs=eargs)
    # -------------------------------------------------------------------------
    # construct new infile instance (first fp solution then hc solutions)
    wavefile = out_wave.newcopy(filename=inwavefile, params=params,
                                fiber=usefiber)
    # read data/header
    wavefile.read_file()
    # get wave map
    wavemap = wavefile.get_data(copy=True)
    # get wave time
    wavetime = wavefile.get_hkey('KW_MID_OBS_TIME', dtype=float,
                                 has_default=True, default=0.0)
    # get wave path
    if wavefile.dbkey is not None:
        wavetimedir = drs_database.calib_dir_time(Time(wavetime, format='mjd'))
        wavepath = str(os.path.join(wavefile.dbkey, wavetimedir))
    else:
        wavepath = str(os.path.basename(wavefile.filename))
    # set wave source of wave file
    wavesource = source
    # return to main get_wave function
    return wavefile, wavemap, wavepath, wavesource, wavetime


def get_wavesolution(params: ParamDict, recipe: DrsRecipe,
                     header: HeaderType = None,
                     infile: Union[DrsFitsFile, None] = None,
                     fiber: Union[str, None] = None,
                     ref: bool = False,
                     database: Union[CalibDB, None] = None,
                     rlog: Union[RecipeLog, None] = None,
                     **kwargs: Any) -> ParamDict:
    """
    Get the wavelength solution

    1. From file (if "filename" set in call)
    2. From file (if --wavefile set in sys.argv from params['INPUTS'])
    3. From calibDB if force=True or reference=True or keys missing from
       infile/header
    4. From header if not None and keys present
    5. From infile if not None and keys present

    :param params: parameter dictionary, ParamDict containing constants
    :param recipe: DrsRecipe instance, the recipe instance used
    :param header: FitsHeader or None, the header to use
    :param infile: DrsFitsFile or None, the infile associated with the header
                   can be used instead of header - this MUST be of E2DS
                   file format to get the proper wave solution
    :param fiber: str, the fiber to get the wave solution for
    :param ref: bool, if True forces use of the reference wavelength solution
    :param database: calib database or None, if set avoids reloading the
                     calibration database
    :param kwargs: keyword arguments passed to function
    :param rlog: Recipe log or None, if defined recipe must have
                 FORCE_REFWAVE as one if its FLAGS

    :keyword force: bool, if True forces wave solution to come from calibDB
    :keyword filename: str or None, the filename to get wave solution from
                       this will overwrite all other options
    :return:
    """
    # set function name
    func_name = display_func('get_wavesolution', __NAME__)
    # ------------------------------------------------------------------------
    # deal with logging that a reference wave sol was forced
    if rlog is not None:
        rlog.update_flags(FORCE_REFWAVE=ref)
    # get parameters from params/kwargs
    inwavefile = kwargs.get('filename', None)
    # get inputs from params
    inputs = params.get('INPUTS', dict())
    # deal with wave file in the inputs
    if inwavefile is None and 'WAVEFILE' in inputs:
        inwavefile = inputs['WAVEFILE']
    # ------------------------------------------------------------------------
    # get pseudo constants
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # deal with which fiber to use
    if kwargs.get('forcefiber', False):
        usefiber = str(fiber)
    elif ref:
        usefiber = pconst.FIBER_WAVE_TYPES(fiber)
    else:
        usefiber = str(fiber)
    # ------------------------------------------------------------------------
    # deal with infile vs header (need one for either forced or unforced)
    #    exception is when we are getting a reference
    # ------------------------------------------------------------------------
    # check infile is instance of DrsFitsFile
    if infile is not None:
        if not isinstance(infile, drs_file.DrsFitsFile):
            eargs = [type(infile), func_name]
            # error: If “infile” is provided must be a DrsFitsFile Instance.
            #     Infile={0} \n Function = {1}
            raise AperoCodedException(params, '00-017-00001', targs=eargs)
    # ------------------------------------------------------------------------
    # deal with no header but an infile
    if header is None and infile is not None:
        header = infile.get_header()
    # we need a header unless reference is True
    if not ref and header is None:
        # error: No header defined. Cannot continue. \n Function = {0}
        raise AperoCodedException(params, '00-017-00009', targs=[func_name])
    # ------------------------------------------------------------------------
    # Get in wave file
    # ------------------------------------------------------------------------
    # get wave solution from input filename or calibDB i.e. from a wave file
    wargs = [usefiber, inwavefile, header, database, ref]
    wout = get_wave_solution_from_wavefile(params, recipe, *wargs)
    wavefile, wavemap, wavepath, wavesource, wavetime = wout

    # ------------------------------------------------------------------------
    # Log progress
    # -------------------------------------------------------------------------
    wargs = [wavesource, wavefile.filename]
    # log: Wavelength solution read from {0}. \n Wave file = {1}
    WLOG(params, '', textentry('40-017-00036', args=wargs))
    # ------------------------------------------------------------------------
    # Now deal with using wavefile
    # -------------------------------------------------------------------------
    # wavefile must have params set
    wavefile.params = params
    # extract keys from header
    nbo = wavefile.get_hkey('KW_WAVE_NBO', dtype=int)
    deg = wavefile.get_hkey('KW_WAVE_DEG', dtype=int)
    # get the wfp keys
    wfp_file = wavefile.get_hkey('KW_WFP_FILE', dtype=str,
                                 required=False)
    wfp_drift = wavefile.get_hkey('KW_WFP_DRIFT', dtype=float,
                                  required=False)
    wfp_fwhm = wavefile.get_hkey('KW_WFP_FWHM', dtype=float,
                                 required=False)
    wfp_contrast = wavefile.get_hkey('KW_WFP_CONTRAST', dtype=float,
                                     required=False)
    wfp_mask = wavefile.get_hkey('KW_WFP_MASK', dtype=str,
                                 required=False)
    wfp_lines = wavefile.get_hkey('KW_WFP_LINES', dtype=float,
                                  required=False)
    wfp_target_rv = wavefile.get_hkey('KW_TARG_RV', dtype=float,
                                      required=False)
    wfp_width = wavefile.get_hkey('KW_WFP_WIDTH', dtype=float,
                                  required=False)
    wfp_step = wavefile.get_hkey('KW_WFP_STEP', dtype=float,
                                 required=False)
    slinky_ew = wavefile.get_hkey('KW_SLINKY_EW', dtype=float,
                                  has_default=True, default=np.nan)
    # -------------------------------------------------------------------------
    # deal with no target rv
    if wfp_target_rv is None:
        wfp_target_rv = 0.0
    # -------------------------------------------------------------------------
    # store wave properties in parameter dictionary
    wprops = ParamDict()
    wprops['WAVEPATH'] = wavefile.path
    wprops['WAVEFILE'] = wavefile.filename
    wprops['WAVEINIT'] = wavefile.filename
    wprops['WAVEPATH'] =  wavepath
    wprops['WAVESOURCE'] = wavesource
    wprops['NBO'] = nbo
    wprops['WAVE_POLY_TYPE'] = 'Chebyshev'
    if wavemap is not None:
        wprops['NBPIX'] = wavemap.shape[1]
    else:
        wprops['NBPIX'] = None
    wprops['DEG'] = deg
    wprops['WAVEMAP'] = wavemap
    wprops['WAVEINST'] = wavefile.completecopy(wavefile)
    wprops['WAVETIME'] = wavetime
    # add the cavity polynomial degree (if present)
    cavdeg = wavefile.get_hkey('KW_CAVITY_DEG', required=False)
    cav_pedestal = wavefile.get_hkey('KW_CAV_PEDESTAL', required=False)
    # deal with no cavity key (i.e. the default reference file)
    if cavdeg is None or cav_pedestal is None:
        cavdeg = params['CAL.WAVE.GEN.CAVITY_FIT_DEG']
        cav_coeffs = np.full(cavdeg + 1, np.nan)
        cav_pedestal = params['CAL.WAVE.FP.DOPD0']
    else:
        cavdeg = int(cavdeg)
        cav_coeffs = wavefile.get_hkey_1d('KW_CAVITY_WIDTH', cavdeg + 1)
    # add cavity keys to wprops
    wprops['CAVITY'] = cav_coeffs
    wprops['CAVITY_DEG'] = cavdeg
    wprops['CAVITY_PEDESTAL'] = cav_pedestal
    wprops['SLOPE_HC_VEL'] = wavefile.get_hkey_1d('KW_WAVE_MEANHC', dim1=2,
                                                  required=False)
    wprops['ERR_HC_VEL'] = wavefile.get_hkey_1d('KW_WAVE_EMEANHC', dim1=2,
                                                required=False)
    # add slinky e-width
    wprops['SLINKY_EW'] = slinky_ew
    # -------------------------------------------------------------------------
    # add the wfp keys
    wfp_keys = ['WFP_FILE', 'WFP_DRIFT', 'WFP_FWHM', 'WFP_CONTRAST', 'WFP_MASK',
                'WFP_LINES', 'WFP_TARG_RV', 'WFP_WIDTH', 'WFP_STEP',
                'SLINKY_EW']
    wfp_values = [wfp_file, wfp_drift, wfp_fwhm, wfp_contrast, wfp_mask,
                  wfp_lines, wfp_target_rv, wfp_width, wfp_step, slinky_ew]
    # add keys accounting for 'None' and blanks
    for wfpi in range(len(wfp_keys)):
        if wfp_values[wfpi] == '' or wfp_values[wfpi] == 'None':
            wprops[wfp_keys[wfpi]] = None
        else:
            wprops[wfp_keys[wfpi]] = wfp_values[wfpi]
    # set the source
    keys = ['WAVEMAP', 'WAVEFILE', 'WAVEINIT', 'WAVESOURCE', 'WAVEPATH',
            'NBO', 'DEG', 'WAVE_POLY_TYPE',
            'WAVETIME', 'WAVEINST', 'NBPIX',
            'CAVITY', 'CAVITY_DEG', 'CAVITY_PEDESTAL', 'SLOPE_HC_VEL',
            'ERR_HC_VEL'] + wfp_keys
    wprops.set_sources(keys, func_name)
    # -------------------------------------------------------------------------
    # get the echelle order numbers
    wprops = get_echelle_orders(params, wprops)
    # -------------------------------------------------------------------------
    # return the map and properties
    return wprops


def get_waveheader(params: ParamDict, wprops: ParamDict
                   ) -> Union[drs_fits.Header, None]:
    """
    Given a wave parameter dictionary try to get the wave header for a give
    WAVEFILE (required as solution could have come from header)

    :param params: ParamDict, parameter dictionary of constants
    :param wprops: ParamDict, parameter dictionary of wave data

    :return:
    """
    # construct the absolute path (assuming file is in calibration database)
    wavefile = str(os.path.join(params['PATH.CALIB'], wprops['WAVEFILE']))
    # if we have this file in the calibration database get the header
    if os.path.exists(wavefile):
        # get the wave header
        return drs_fits.read_header(params, wavefile)
    # no wave solution matching this name in the calibration database
    #    --> return None
    else:
        return None


def shift_wavesolution(wprops: ParamDict, dvshift: float) -> ParamDict:
    """
    Apply a wavelength offset (dvshift) to a wave parameter dictionary

    :param wprops: ParamDict, the wave parameter dictionary
    :param dvshift: float, the wave offset to apply

    :return: ParamDict, the updates wave parameters
    """
    # -------------------------------------------------------------------------
    # apply shift to the wave map
    wavemap1 = np.array(wprops['WAVEMAP']) * dvshift
    # -------------------------------------------------------------------------
    # new storage for wprops
    wprops1 = ParamDict()
    # -------------------------------------------------------------------------
    # update wave props we have to change
    wprops1['WAVEFILE'] = str(wprops['WAVEFILE'])
    wprops1['WAVEINIT'] = str(wprops['WAVEINIT']) + '[SHIFTED]'
    wprops1['WAVESOURCE'] = 'SHIFT={0} km/s'.format(dvshift)
    wprops1['WAVEMAP'] = wavemap1
    # cannot copy this with deep copy
    wprops1['WAVEINST'] = wprops['WAVEINST']
    # -------------------------------------------------------------------------
    # all other keys stay the same (but are copied)
    for key in wprops.keys():
        if key not in wprops1:
            wprops1[key] = deepcopy(wprops[key])
    # -------------------------------------------------------------------------
    # return wprops1 - the updated wprops
    return wprops1


def get_cavity_file(params: ParamDict, recipe: DrsRecipe,
                    header: HeaderType = None,
                    infile: Union[DrsFitsFile, None] = None,
                    database: Union[CalibDB, None] = None
                    ) -> Tuple[ParamDict, Union[np.array, None]]:
    """
    Get the cavity file

    :param params: ParamDict, parameter dictionary of constants
    :param header: the header from an input file (required because we may have
                   multiple cavity files in the calibration database)
    :param infile: DrsFitsFile, instead of header + filename you can give a
                   DrsFitsFile instance (which has header and filename
                   internally)
    :param database: calibration database instance or None, stops us reloading
                     the calibration database when already loaded

    :return: tuple, 1. the update parameter dictionary, 2. the cavity
                    polynomial coefficients (as a numpy array)
    """
    # set function name
    func_name = display_func('get_cavity_file', __NAME__)
    # get cavity file
    cavity_file = drs_file.get_file_definition(params, 'WAVEREF_CAV',
                                               block_kind='red')
    # deal with infile (instead of header/filename)
    if infile is not None:
        header = infile.header
        # filename = infile.filename
    # ---------------------------------------------------------------------
    # setup calib db keys
    # ---------------------------------------------------------------------
    # get calibration key
    cavity_key = cavity_file.get_dbkey()
    # ---------------------------------------------------------------------
    if database is None:
        # load the calibration database
        calibdbm = CalibDB(params, recipe.shortname)
        calibdbm.load_db()
    else:
        calibdbm = database
    # ---------------------------------------------------------------------
    # load filename from inputs/calibDB
    # ---------------------------------------------------------------------
    lkwargs = dict(userinputkey='CAVITYFILE', database=calibdbm, key=cavity_key,
                   get_header=True, inheader=header, required=True)
    # load wave fp file
    cfile = gen_calib.CalibFile()
    cfile.load_calib_file(params, recipe.shortname, **lkwargs)
    # deal with no cavity file
    if not cfile.found:
        return params, None
    else:
        cimage = cfile.data
        chdr = cfile.header
    # get the cavity pedestal from the header
    cavity_pedestal = chdr[params['KW_CAV_PEDESTAL'][0]]
    # ---------------------------------------------------------------------
    # update cavity pedestal in params
    params.set('CAL.WAVE.FP.DOPD0', value=cavity_pedestal, source=func_name)
    # ---------------------------------------------------------------------
    # return cavity image
    return params, np.array(cimage)


def get_wavelines(params: ParamDict, recipe: DrsRecipe, fiber: str,
                  header: HeaderType = None,
                  infile: Union[DrsFitsFile, None] = None,
                  database: Union[CalibDB, None] = None,
                  hclinefile: Union[str, None] = None,
                  fplinefile: Union[str, None] = None,
                  ) -> Tuple[Table, str, Table, str]:
    """
    Get the HC and FP line tables from the calibration database

    :param params: ParamDict, the parameter dictionary of constants
    :param fiber: str, the fiber we need the lines for
    :param header: Header, the fits header (for matching calibDB to date)
                   can be None if infile is defined
    :param infile: DrsFitsFile, the drs fits file instance containing a header,
                   can be None if header is defined
    :param database: CalibDB, the calibration database instance, can be None
                     and is loaded during running (slower)
    :param hclinefile: str or None, if sets overrides the HC line table from
                       the calibration database
    :param fplinefile: str or None, if set overrides the FP line table from
                       the calibration database

    :return: Tuple, 1. astropy.table.Table, the HC line table,
             2. str, the source of the HC line table,
             3. astropy.table.Table, the FP line table,
             4. str, the source of the FP line table
    """
    # set up function name
    func_name = display_func('get_wavelines', __NAME__)
    # get psuedo constants
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # deal with fibers that we don't have
    usefiber = pconst.FIBER_WAVE_TYPES(fiber)
    # ------------------------------------------------------------------------
    # load database
    if database is None:
        calibdbm = CalibDB(params, recipe.shortname)
        calibdbm.load_db()
    else:
        calibdbm = database
    # ------------------------------------------------------------------------
    # log progress
    # log: Loading reference wave HC/FP line files
    WLOG(params, '', textentry('40-017-00040'))
    # ------------------------------------------------------------------------
    # check infile is instance of DrsFitsFile
    if infile is not None:
        if not isinstance(infile, drs_file.DrsFitsFile):
            eargs = [type(infile), func_name]
            # error: If “infile” is provided must be a DrsFitsFile Instance.
            #     Infile={0} \n Function = {1}
            raise AperoCodedException(params, '00-017-00001', targs=eargs)
    # ------------------------------------------------------------------------
    # deal with no header but an infile
    if header is None and infile is not None:
        header = infile.get_header()
    # deal with still having no header
    if header is None:
        # log error: header not defined.
        eargs = [func_name]
        # error: No header defined. Cannot continue. \n Function = {0}
        raise AperoCodedException(params, '00-017-00009', targs=eargs)
    # ------------------------------------------------------------------------
    # get file definitions (wave solution FP and wave solution HC)
    out_wave_fp = drs_file.get_file_definition(params, 'WAVE_FPLIST_REF',
                                               block_kind='red')
    out_wave_hc = drs_file.get_file_definition(params, 'WAVE_HCLIST_REF',
                                               block_kind='red')
    # get calibration key
    key_fp = out_wave_fp.get_dbkey()
    key_hc = out_wave_hc.get_dbkey()
    # ------------------------------------------------------------------------
    # get hc lines
    # ------------------------------------------------------------------------
    lkwargs = dict(database=calibdbm, fiber=usefiber, return_filename=True,
                   inheader=header)
    # load the hc lines calib file
    cfile = gen_calib.CalibFile()
    cfile.load_calib_file(params, recipe.shortname, key_hc, filename=hclinefile,
                          userinputkey='HCLINEFILE', **lkwargs)
    # get properties from calibration file
    hclinefile = cfile.filename
    # construct new infile instance
    hclfile = out_wave_fp.newcopy(filename=hclinefile, params=params,
                                  fiber=usefiber)
    # read data/header
    hclfile.read_file()
    # get wave map
    hclines = hclfile.get_data(copy=True)
    # set wave source of wave file
    hcsource = hclfile.filename
    # ------------------------------------------------------------------------
    # get fp lines
    # ------------------------------------------------------------------------
    # load the fp lines calib file
    cfile = gen_calib.CalibFile()
    cfile.load_calib_file(params, recipe.shortname, key_fp, filename=fplinefile,
                          userinputkey='FPLINEFILE', **lkwargs)
    # get properties from calibration file
    fplinefile = cfile.filename
    # construct new infile instance
    fplfile = out_wave_fp.newcopy(filename=fplinefile, params=params,
                                  fiber=usefiber)
    # read data/header
    fplfile.read_file()
    # get wave map
    fplines = fplfile.get_data(copy=True)
    # set wave source of wave file
    fpsource = fplfile.filename
    # ------------------------------------------------------------------------
    # return the lines and sources
    return hclines, hcsource, fplines, fpsource



# =============================================================================
# Define line functions
# =============================================================================
def calc_wave_lines(params: ParamDict, recipe: DrsRecipe,
                    e2dsfile: DrsFitsFile, wavemap: np.ndarray,
                    cavity_poly: Union[np.ndarray, None] = None,
                    hclines: Union[Table, None] = None,
                    fplines: Union[Table, None] = None,
                    iteration: Union[str, int, None] = None,
                    fp_count_correction: bool = True) -> Table:
    """Fit calibration lines and assemble the measured line table.

    Parameters
    ----------
    params : ParamDict
        APERO constants controlling line selection and fitting.
    recipe : DrsRecipe
        Calling recipe used for logging and diagnostic plots.
    e2dsfile : DrsFitsFile
        Extracted calibration spectrum being measured.
    wavemap : numpy.ndarray
        Wavelength solution sampled on the extracted spectrum grid.
    cavity_poly : numpy.ndarray, optional
        Existing cavity polynomial used by the FP line calculation.
    hclines, fplines : astropy.table.Table, optional
        Reference line tables for the corresponding calibration sources.
    iteration : str or int, optional
        Iteration label recorded by the calling workflow.
    fp_count_correction : bool
        Whether to apply the configured FP line-count correction.

    Returns
    -------
    astropy.table.Table
        Measured calibration line rows assembled by this routine.
    """
    # set the function name
    func_name = display_func('calc_wave_lines', __NAME__)
    # -------------------------------------------------------------------------
    # get parameters from params and kwargs
    # -------------------------------------------------------------------------
    # # Define the initial value of FP effective cavity width 2xd in nm
    # guess_cavity_width = pcheck(params, 'CAL.WAVE.GEN.GUESS_CAVITY_WID',
    #                             func=func_name)
    # # Define the cavity fit polynomial fit degree for wave solution
    # cavity_fit_degree = pcheck(params, 'CAL.WAVE.GEN.CAVITY_FIT_DEG',
    #                            func=func_name)
    # min SNR to consider the line
    nsig_min_hc = pcheck(params, 'CAL.WAVE.LL.NSIG_MIN_HC', func=func_name)
    nsig_min_fp = pcheck(params, 'CAL.WAVE.LL.NSIG_MIN_FP', func=func_name)
    # minimum distance to the edge of the array to consider a line
    wmax = pcheck(params, 'CAL.WAVE.LL.REF_EDGE_WMAX', func=func_name)
    # value in pixel (+/-) for the box size around each HC line to perform fit
    hcboxsize = pcheck(params, 'CAL.WAVE.LL.REF_HC_BOXSIZE', func=func_name)
    # get valid hc dprtypes (string list separated by commas)
    hcfibtypes = pcheck(params, 'CAL.WAVE.LL.REF_HC_FIBTYPES', 'hcfibtypes',
                        func=func_name,)
    # get valid fp dprtypes (string list separated by commas)
    fpfibtypes = pcheck(params, 'CAL.WAVE.LL.REF_FP_FIBTYPES', 'fpfibtypes',
                        func=func_name)
    # get the degree to fix reference wavelength to in hc mode
    fitdeg = pcheck(params, 'CAL.WAVE.LL.REF_FITDEG', 'fitdeg', func=func_name)
    # cavity fit degree
    cfitdeg = pcheck(params, 'CAL.WAVE.FP.CAVFIT_DEG', func=func_name)
    # define the lowest N for fp peaks
    fp_nlow = pcheck(params, 'CAL.WAVE.LL.REF_FP_NLOW', 'fp_nlow',
                     func=func_name)
    # define the highest N for fp peaks
    fp_nhigh = pcheck(params, 'CAL.WAVE.LL.REF_FP_NHIGH', 'fp_nhigh',
                      func=func_name)
    # define the number of iterations required to do the FP polynomial inversion
    fp_inv_itr = pcheck(params, 'CAL.WAVE.LL.REF_FP_POLYINV', 'fp_inv_itr',
                        func=func_name)
    # define the guess HC exponetial width [pixels]
    guess_hc_ewid = pcheck(params, 'CAL.WAVE.LL.REF_HC_GUESS_EWID',
                           func=func_name)
    # define orders not to fit
    remove_orders = pcheck(params, 'CAL.WAVE.GEN.REMOVE_ORDERS',
                           func=func_name)
    # define the bulk offset to be added to the cavity length
    cavity_pedestal = pcheck(params, 'CAL.WAVE.FP.DOPD0', func=func_name)
    # define the wavelength bounds of the instrument
    inst_wavestart = pcheck(params, 'CAL.EXT.S1D_WAVESTART', func=func_name)
    inst_waveend = pcheck(params, 'CAL.EXT.S1D_WAVEEND', func=func_name)
    # Define the number of iterations required to converge on a cavity fit
    #  (second time this is done)
    cavity_fit_iterations2 = pcheck(params, 'CAL.WAVE.GEN.CAVITY_FIT_ITRS2',
                                    func=func_name)
    # Define the sigma cut used for FP peak-count corrections.
    fp_count_nsigcut = pcheck(params, 'CAL.WAVE.GEN.FP_COUNT_CORR_NSIGCUT',
                              func=func_name)
    # Define the polynomial degree used for FP peak-count corrections.
    fp_count_fit_deg = pcheck(params, 'CAL.WAVE.GEN.FP_COUNT_CORR_FIT_DEG',
                              func=func_name)
    # Define the maximum number of FP peak-count correction attempts.
    fp_count_max_tries = pcheck(params,
                                'CAL.WAVE.GEN.FP_COUNT_CORR_MAX_TRIES',
                                func=func_name)
    # ------------------------------------------------------------------
    # get psuedo constants
    pconst = load_functions.load_pconfig(select.INSTRUMENTS, 
                                         params['OBS.INSTRUMENT'])
    # get the shape from the wavemap
    nbo, nbpix = wavemap.shape
    # get dprtype
    dprtype = e2dsfile.get_hkey('KW_DPRTYPE', dtype=str)
    # get fiber type
    fiber = e2dsfile.get_hkey('KW_FIBER', dtype=str)
    # get fiber type
    fibtype = pconst.FIBER_DPR_POS(dprtype, fiber)
    # set up the xpixels
    xpix = np.arange(nbpix)
    # deal with no iteration number
    if iteration is None:
        str_itr = 0
    else:
        str_itr = str(iteration)
    # ----------------------------------------------------------------------
    # get the lines for HC files from hclines input
    # ----------------------------------------------------------------------
    if hclines is not None:
        # print progress Running get ref lines for HC
        # log: Getting reference lines from inputs for HC (iteration = {0})
        WLOG(params, 'info', textentry('40-017-00061', args=[str_itr]))
        # get lines
        list_waves = np.array(hclines['WAVE_REF'])
        list_orders = np.array(hclines['ORDER'])
        list_pixels = np.array(hclines['PIXEL_REF'])
        list_wfit = np.array(hclines['WFIT'])
        peak_number = np.array(hclines['PEAK_NUMBER'])
        # don't need cavity length poly for HC lines but here for consistency
        cavity_length_poly = np.array([np.nan])
    # ----------------------------------------------------------------------
    # get the lines for HC files from fplines input
    # ----------------------------------------------------------------------
    elif fplines is not None:
        # print progress Running get ref lines for HC
        # log: Getting reference lines from inputs for FP (iteration = {0})
        WLOG(params, 'info', textentry('40-017-00062', args=[str_itr]))
        # get lines
        list_waves = np.array(fplines['WAVE_REF'])
        list_orders = np.array(fplines['ORDER'])
        list_pixels = np.array(fplines['PIXEL_REF'])
        list_wfit = np.array(fplines['WFIT'])
        peak_number = np.array(fplines['PEAK_NUMBER'])
        # ------------------------------------------------------------------
        # we need to re-calculate the WAVE_REF as the cavity may have changed
        # ------------------------------------------------------------------
        # we can only do this if we have a cavity polynomial
        if cavity_poly is None:
            # error: Cannot re-calculate FP line WAVE_REF without a cavity
            #     polynomial. Please provide a cavity polynomial when supplying
            #     a previous fplines table.
            raise AperoCodedException(params, '09-017-00010')
        else:
            cavity_length_poly = np.array(cavity_poly)
        # get the proper cavity length from the cavity polynomial
        # update wave_ref now we have a good cavity length
        for _ in range(cavity_fit_iterations2):
            # update wave ref based on the fit
            # expressed in cavity length, does not have a clean 'domain'
            # leave as a polyfit
            # fpl_wave_ref = np.polyval(cavity, fpl_wave_ref) / fpl_peak_num
            vtmp = mp.val_cheby(cavity_poly, list_waves,
                                domain=[inst_wavestart, inst_waveend])
            list_waves = (vtmp + cavity_pedestal) / peak_number

    # ----------------------------------------------------------------------
    # get the lines for HC files
    # ----------------------------------------------------------------------
    elif fibtype in hcfibtypes:
        # print progress Running get ref lines for HC
        # log: Running get reference lines for HC (iteration = {0})
        WLOG(params, 'info', textentry('40-017-00049', args=[str_itr]))
        # load the line list
        wavell, ampll = drs_data.load_linelist(params)
        # storage for outputs
        list_waves, list_orders, list_pixels = [], [], []
        # loop around orders and get the lines that fall within each
        #    diffraction order
        for order_num in range(nbo):
            # do not add lines lines from remove lines
            if order_num in remove_orders:
                continue
            # we have a wavelength value, we get an approximate pixel
            # value by fitting wavelength to pixel
            owave = wavemap[order_num]
            # we find lines within the order
            good = (wavell > np.min(owave)) & (wavell < np.max(owave))
            # we check that there is at least 1 line and append our line list
            if np.sum(good) != 0:
                # fit wave --> pix
                with warnings.catch_warnings(record=True) as _:
                    # we cannot use a cheby fit as we do not know the domain
                    # precisely in wavelength yet
                    fit_reverse = np.polyfit(owave, xpix, fitdeg)
                # get the pixels positions based on out owave fit
                pixfit = np.polyval(fit_reverse, wavell[good])
                # append lists
                list_waves += list(wavell[good])
                list_orders += list(np.repeat(order_num, np.sum(good)))
                list_pixels += list(pixfit)
        # make line lists np arrays
        list_waves = np.array(list_waves)
        list_orders = np.array(list_orders)
        list_pixels = np.array(list_pixels)
        # keep lines that are  not too close to image edge
        keep = (list_pixels > wmax) & (list_pixels < (nbpix - wmax))
        # apply to list arrays
        list_waves = list_waves[keep]
        list_orders = list_orders[keep]
        list_pixels = list_pixels[keep]
        # set wfit to a constant for HC
        list_wfit = np.repeat(hcboxsize, len(list_pixels))

        # just for the sake of consistency, we need to attribute a fractional
        # FP cavity number to HC peaks. This ensures that the table saved at
        # then end of this code has the same format as for FPs.
        peak_number = np.repeat(np.nan, len(list_pixels))
        # don't need cavity length poly for HC lines but here for consistency
        cavity_length_poly = np.array([np.nan])

    # ----------------------------------------------------------------------
    # get the lines for FP files
    # ----------------------------------------------------------------------
    elif fibtype in fpfibtypes:
        # print progress Running get ref lines for FP
        # log: running get reference lines for FP (iteration = {0})
        WLOG(params, 'info', textentry('40-017-00050', args=[str_itr]))
        # ------------------------------------------------------------------
        # deal with getting cavity poly
        if cavity_poly is not None:
            cavity_length_poly = np.array(cavity_poly)
        else:
            # load the first guess cavity polynomial from file
            fit_ll = drs_data.load_cavity_files(params)
            cavity_length_poly = fit_ll * 2
            # get a temporary cavity
            tmp_x = np.arange(inst_wavestart, inst_waveend)
            tmp_cavity = np.polyval(cavity_length_poly, tmp_x) - cavity_pedestal
            # re-work out the cavity poly in chebyshev
            cavity_length_poly = mp.fit_cheby(tmp_x, tmp_cavity, cfitdeg,
                                              domain=[inst_wavestart,
                                                      inst_waveend])
        # ------------------------------------------------------------------
        # range of the N FP peaks
        nth_peak = np.arange(fp_nlow, fp_nhigh)
        # storage for the wavelength centers
        wave0 = np.ones_like(nth_peak, dtype=float)
        # start the wave inversion of the polynomial at a sensible value
        wave0 = wave0 * mp.nanmean(wavemap)
        # need to update wave0 given our cavity and new peak counts
        wave0 = wave_core.update_wave_with_npeak(wave0, nth_peak,
                                                 cavity_length_poly,
                                                 cavity_pedestal,
                                                 fp_inv_itr, inst_wavestart,
                                                 inst_waveend)
        # keep lines within the ref_wavelength domain
        keep = (wave0 > np.min(wavemap)) & (wave0 < np.max(wavemap))
        wave0 = wave0[keep]
        # nth_peak = nth_peak[keep]
        # sort by wavelength
        sortmask = np.argsort(wave0)
        wave0 = wave0[sortmask]
        # nth_peak = nth_peak[sortmask]
        # storage for outputs
        list_waves, list_orders, list_pixels, list_wfit = [], [], [], []
        # loop around orders and get the lines that fall within each
        #    diffraction order
        for order_num in range(nbo):
            # do not add lines from remove orders
            if order_num in remove_orders:
                continue
            # we have a wavelength value, we get an approximate pixel
            # value by fitting wavelength to pixel
            owave = wavemap[order_num]
            # we find lines within the order
            good = (wave0 > np.min(owave)) & (wave0 < np.max(owave))
            # we check that there is at least 1 line and append our line list
            if np.sum(good) != 0:
                # spline fit wave --> pix
                with warnings.catch_warnings(record=True) as _:
                    # fit_reverse = np.polyfit(owave, xpix, fitdeg)

                    ord_owave = np.argsort(owave)
                    spline_fit_reverse = mp.iuv_spline(owave[ord_owave],
                                                       xpix[ord_owave])
                # get the pixels positions based on out owave fit
                # pixfit = np.polyval(fit_reverse, wave0[good])
                pixfit = spline_fit_reverse(wave0[good])
                # get the dpix coeffs
                dpixc = np.polyfit(pixfit[1:], pixfit[1:] - pixfit[:-1], 2)
                # use this to get the rounded width?
                wfit = np.ceil(np.polyval(dpixc, pixfit))
                # append to the lists
                list_waves += list(wave0[good])
                list_orders += list(np.repeat(order_num, np.sum(good)))
                list_pixels += list(pixfit)
                list_wfit += list(wfit)
        # make line lists np arrays
        list_waves = np.array(list_waves)
        list_orders = np.array(list_orders)
        list_pixels = np.array(list_pixels)
        list_wfit = np.array(list_wfit, dtype=int)
        # keep lines that are  not too close to image edge
        keep = (list_pixels > wmax) & (list_pixels < (nbpix - wmax))
        # apply to list arrays
        list_waves = list_waves[keep]
        list_orders = list_orders[keep]
        list_pixels = list_pixels[keep]
        list_wfit = list_wfit[keep]

        # Once we have a cavity length, we find the integer FP peak number.
        # This will be compiled in the table later and used for nightly
        # wavelength solutions by changing the achromatic part of the cavity
        # length relative to the reference observation directory. By construction,
        # this is always an integer.
        cavfit = mp.val_cheby(cavity_length_poly, list_waves,
                              domain=[inst_wavestart, inst_waveend])
        cavfit = cavfit + cavity_pedestal

        peak_number = np.round(cavfit / list_waves, 0).astype(int)
    # ----------------------------------------------------------------------
    # else we break
    # ----------------------------------------------------------------------
    else:
        # log error and break
        eargs = [e2dsfile.name, dprtype, fiber, func_name, hcfibtypes,
                 fpfibtypes]
        # error: e2ds file = "{0}" (dprtype={1} fiber={2}) not valid for {3} \n
        #     Valid HC types: {4} \n Valid FP types = {5}
        raise AperoCodedException(params, '00-017-00012', targs=eargs)
    # ----------------------------------------------------------------------
    # Fit the peaks
    # ----------------------------------------------------------------------
    length = len(list_pixels)
    # set up storage
    pixel_m = np.full(length, np.nan)
    wave_m = np.full(length, np.nan)
    ewidth = np.full(length, np.nan)
    amp = np.full(length, np.nan)
    nsig = np.full(length, np.nan)
    period_meas = np.full(length, np.nan)
    shape_meas = np.full(length, np.nan)
    offset_meas = np.full(length, np.nan)
    # storage of the per-order guess/fit history (for WAVE_ORD_BAD plot)
    ord_fit_dict = dict()
    # ----------------------------------------------------------------------
    # TODO: this loop is super slow
    # loop around orders
    for order_num in range(nbo):
        # get the order spectrum
        sorder = e2dsfile.data[order_num]
        # find all lines in this order
        good = np.where(list_orders == order_num)[0]
        # get order lines
        order_waves = list_waves[good]
        order_pixels = list_pixels[good]
        order_wfit = list_wfit[good]
        # we have a wavelength value, we get an approximate pixel
        # value by fitting wavelength to pixel
        owave = wavemap[order_num]
        # ------------------------------------------------------------------
        # storage of every line attempt in this order (for debug plot)
        order_lines = []
        # loop around lines
        valid_lines = 0
        for it in range(len(order_waves)):
            # record of this line attempt (status updated as we go)
            line_rec = dict(xref=order_pixels[it], wref=order_waves[it],
                            wfit=order_wfit[it], index=None, ypix=None,
                            guess=None, popt=None, model=None, cond1=False,
                            cond2=False, nsig=np.nan, status='unknown')
            order_lines.append(line_rec)
            # get the x pixel position
            xpixi = int(np.round(order_pixels[it]))
            # get the width
            wfit = int(np.round(order_wfit[it]))
            # get the pixels within this peak
            index = np.arange(xpixi - wfit, xpixi + wfit + 1)
            # Need to check that index is in bounds
            if (np.min(index) < 0) or (np.max(index) >= nbpix):
                eargs = [order_num, it, index, xpixi, wfit, func_name]
                # debug: Calculated pixel index out of bound. Order = {0} Line =
                #     {1} \n pixel vals = {2} \n pixel cent = {3} width = {4} \n
                #     Function = {5}
                WLOG(params, 'debug', textentry('09-017-00005', args=eargs))
                # flag line as falling off the edge of the order
                line_rec['status'] = 'out_of_bounds'
                continue
            # get the flux value in this peak
            ypix = sorder[index]
            # keep the fitted window for the debug plot
            line_rec['index'] = np.array(index)
            line_rec['ypix'] = np.array(ypix)
            # deal with less points than fit (shouldn't happen but worth
            #    catching before an exception happens in fit_gauss_with_slope)
            if len(ypix) < 5:
                eargs = [order_num, it, index, ypix, func_name]
                # warning: Pixel fit not possible - not enough points to fit.
                #     Order = {0} Line = {1} \n pixel vals = {2} \n flux values
                #     = {3} \n Function = {4}
                WLOG(params, 'warning', textentry('09-017-00006', args=eargs),
                     sublevel=4)
                # flag line as having too few pixels to fit
                line_rec['status'] = 'too_few_points'
                continue
            # --------------------------------------------------------------
            # flag lines with NaNs in the window (these are never fit)
            if not np.all(np.isfinite(ypix)):
                line_rec['status'] = 'non_finite'
            # only continue if we have all finite values
            if np.all(np.isfinite(ypix)):
                # try fitting a gaussian with a slope
                try:
                    # get ypix max and min
                    posmax = mp.nanargmax(ypix)
                    posmin = mp.nanargmin(ypix)
                    ymax, ymin = ypix[posmax], ypix[posmin]
                    # xcen = index[posmax]
                    # xcen = order_pixels[it]

                    # if HC fit a gaussian with a slope
                    if fibtype in hcfibtypes:
                        # get up a gauss fit guess
                        #   [amplitude, mean position, FWHM, DC, slope]
                        guess = [ymax - ymin, index[posmax], guess_hc_ewid,
                                 ymin, 0]
                        # keep the guess (before the fit can fail)
                        line_rec['guess'] = list(guess)
                        out = mp.fit_gauss_with_slope(index, ypix, guess, True)
                        # get parameters from fit
                        popt, pcov, model = out
                        # get width condition
                        cond2 = (popt[2] < 2 * guess_hc_ewid)
                        cond2 &= (popt[2] > 0.5 * guess_hc_ewid)
                    # else fit ea airy function to FP
                    else:
                        out = velocity.fit_fp_peaks(index, ypix, wfit,
                                                    return_model=True)
                        # get parameters from fit
                        p0, popt, pcov, warns, model = out
                        # keep the guess used by the airy fit
                        line_rec['guess'] = list(p0)
                        # force popt[0] to positive
                        popt[0] = abs(popt[0])
                        # get width condition
                        cond2 = np.abs(popt[2] / wfit - 1) < 0.5
                    # calculate the RMS of the fit
                    rms = mp.nanstd(ypix - model)
                    # if we find 'good' values add to storage
                    cond1 = np.abs(popt[1] - xpixi) < wfit
                    # keep the fit and the conditions for the debug plot
                    line_rec['popt'] = np.array(popt)
                    line_rec['model'] = np.array(model)
                    line_rec['cond1'] = bool(cond1)
                    line_rec['cond2'] = bool(cond2)
                    # significance of the fit (recorded even if rejected)
                    with warnings.catch_warnings(record=True) as _:
                        line_rec['nsig'] = np.abs(popt[0]) / rms
                    # flag why the line was (or was not) accepted
                    if not np.all(np.isfinite(popt)):
                        line_rec['status'] = 'fit_nan'
                    elif not cond1 and not cond2:
                        line_rec['status'] = 'fail_pos_width'
                    elif not cond1:
                        line_rec['status'] = 'fail_pos'
                    elif not cond2:
                        line_rec['status'] = 'fail_width'
                    else:
                        line_rec['status'] = 'valid'
                    if cond1 and cond2:
                        amp[good[it]] = popt[0]
                        pixel_m[good[it]] = popt[1]
                        # fit to get the measured wavelength for the center
                        #   of our FP peak
                        midpoint = int(popt[1])
                        wcoeffs = np.polyfit([midpoint, midpoint + 1],
                                             owave[[midpoint, midpoint + 1]], 1)
                        wave_m[good[it]] = np.polyval(wcoeffs, popt[1])

                        nsig[good[it]] = np.abs(popt[0]) / rms
                        if fibtype not in hcfibtypes:
                            ewidth[good[it]] = velocity.fwhm_fp_airy(popt)
                            period_meas[good[it]] = popt[2]
                            shape_meas[good[it]] = popt[3]
                            offset_meas[good[it]] = popt[4]
                        else:
                            ewidth[good[it]] = popt[2]
                        # line is valid
                        valid_lines += 1
                # ignore any bad lines
                except RuntimeError:
                    # flag that the least-squares fit did not converge
                    line_rec['status'] = 'fit_error'
        # ------------------------------------------------------------------
        # store the guess/fit history of this order for the debug plot
        ord_fit_dict[order_num] = dict(flux=np.array(sorder),
                                       wave=np.array(owave),
                                       lines=order_lines,
                                       valid_lines=valid_lines,
                                       n_expected=len(order_waves))
        # log that we skippec an order
        if order_num in remove_orders:
            # log we are skipping order: Skipped Order {0}
            WLOG(params, '', textentry('40-017-00063', args=[order_num]))
        else:
            # log progress: Order {0}/{1} Fiber {2} Valid lines: {3}/{4}
            eargs = [order_num, nbo - 1, fiber, valid_lines, len(order_waves),
                     fibtype]
            # log: Order {0}/{1} Fiber {2} Valid lines: {3}/{4} (type={5})
            WLOG(params, '', textentry('40-017-00051', args=eargs))
    # get SNR minimum value depending on fiber type
    if fibtype in hcfibtypes:
        nsig_min = int(nsig_min_hc)
    else:
        nsig_min = int(nsig_min_fp)
    # lines that are not at a high enough SNR are flagged as NaN
    # we do NOT remove these lines as we want all tables to have
    # exactly the same length
    with warnings.catch_warnings(record=True) as _:
        bad = ~(nsig > nsig_min)
    # apply bad mask to arrays (set bad to NaN)
    nsig[bad] = np.nan
    ewidth[bad] = np.nan
    amp[bad] = np.nan
    pixel_m[bad] = np.nan
    wave_m[bad] = np.nan
    period_meas[bad] = np.nan
    shape_meas[bad] = np.nan
    offset_meas[bad] = np.nan
    # calculate the difference
    diffpix = pixel_m - list_pixels
    diffvelo = speed_of_light_ms * (1 - (wave_m / list_waves))

    # ----------------------------------------------------------------------
    # plot that loops through orders and plots the measured lines vs the
    # expected lines (for orders with <50% found)
    # ----------------------------------------------------------------------
    # input parameters that control the line list / fit (per fiber type)
    if fibtype in hcfibtypes:
        ob_params = {'CAL.WAVE.LL.REF_HC_BOXSIZE': hcboxsize,
                     'CAL.WAVE.LL.REF_HC_GUESS_EWID': guess_hc_ewid,
                     'CAL.WAVE.LL.NSIG_MIN_HC': nsig_min_hc,
                     'CAL.WAVE.LL.REF_FITDEG': fitdeg,
                     'CAL.WAVE.LL.REF_EDGE_WMAX': wmax,
                     'CAL.WAVE.GEN.REMOVE_ORDERS': remove_orders}
    else:
        ob_params = {'CAL.WAVE.LL.NSIG_MIN_FP': nsig_min_fp,
                     'CAL.WAVE.LL.REF_FP_NLOW': fp_nlow,
                     'CAL.WAVE.LL.REF_FP_NHIGH': fp_nhigh,
                     'CAL.WAVE.LL.REF_FP_POLYINV': fp_inv_itr,
                     'CAL.WAVE.FP.CAVFIT_DEG': cfitdeg,
                     'CAL.WAVE.FP.DOPD0': cavity_pedestal,
                     'CAL.WAVE.GEN.CAVITY_FIT_ITRS2': cavity_fit_iterations2,
                     'CAL.WAVE.LL.REF_EDGE_WMAX': wmax,
                     'CAL.WAVE.GEN.REMOVE_ORDERS': remove_orders}
    # flag whether the line list was supplied or computed here
    if hclines is not None or fplines is not None:
        ob_params['line list source'] = 'input table'
    else:
        ob_params['line list source'] = 'computed'
    obkwargs = dict(ord_fit_dict=ord_fit_dict, fiber=fiber, fibtype=fibtype,
                    is_hc=fibtype in hcfibtypes, hc_ewid=guess_hc_ewid,
                    nsig_min=nsig_min, iteration=iteration, frac_min=0.5,
                    fit_params=ob_params)
    recipe.plot('WAVE_ORD_BAD', **obkwargs)

    # ----------------------------------------------------------------------
    # Plot the expected lines vs measured line positions
    # ----------------------------------------------------------------------
    # debug plot expected lines vs measured positions
    recipe.plot('WAVEREF_EXPECTED', orders=list_orders, wavemap=list_waves,
                diff=diffvelo, fiber=fiber, nbo=nbo, fibtype=fibtype,
                iteration=iteration)

    # ----------------------------------------------------------------------
    # Create table to store them in
    # ----------------------------------------------------------------------
    columnnames = ['WAVE_REF', 'WAVE_MEAS', 'PIXEL_REF', 'PIXEL_MEAS',
                   'ORDER', 'WFIT', 'FWHM_MEAS', 'AMP_MEAS', 'NSIG',
                   'DIFF', 'PEAK_NUMBER', 'PERIOD_MEAS', 'SHAPE_MEAS',
                   'OFFSET_MEAS', 'FLAG_NSIG_BAD']
    columnvalues = [list_waves, wave_m, list_pixels, pixel_m, list_orders,
                    list_wfit, ewidth, amp, nsig, diffpix, peak_number,
                    period_meas, shape_meas, offset_meas, bad]
    # make table
    table = drs_table.make_table(columnnames, columnvalues)

    # ----------------------------------------------------------------------
    # Check the FP peak numbers from order to order and correct the orders
    # where the peaks were miscounted.
    # ----------------------------------------------------------------------
    if fibtype in fpfibtypes and fp_count_correction:
        # print progress: Running FP peak-number corrections
        margs = [fiber, str_itr]
        WLOG(params, '', textentry('40-017-00078', args=margs))
        # Collect the FP-count inputs for the aperocore helper.
        fp_count_args = [table['ORDER'], table['PIXEL_MEAS'],
                         table['PEAK_NUMBER']]
        # Collect the tunable controls for the robust order fit.
        fp_count_kwargs = dict(nsigcut=fp_count_nsigcut,
                               fit_degree=fp_count_fit_deg,
                               max_tries=fp_count_max_tries)
        # Adjust the FP peak numbers and keep the residual history.
        outs = wave_core.table_adjust_fp_peak_number(*fp_count_args,
                                                     **fp_count_kwargs)
        adjusted_peaks, res_dict = outs
        # Log any order-level FP peak-number corrections that were applied.
        order_corrections = np.array(res_dict['order_corrections'], dtype=int)
        fixed_orders = np.where(order_corrections != 0)[0]
        if len(fixed_orders) > 0:
            fix_lines = []
            for fixed_order in fixed_orders:
                msg = '\tOrder {0}: PEAK_NUMBER offset = {1}'
                margs = [fixed_order, order_corrections[fixed_order]]
                fix_lines.append(msg.format(*margs))
            margs = [fiber, str_itr, len(fixed_orders), '\n'.join(fix_lines)]
            # log: FP peak-number corrections for fiber {0} iteration {1}:
            #     number of orders fixed = {2} \n {3}
            WLOG(params, '', textentry('40-017-00079', args=margs))
        else:
            margs = [fiber, str_itr]
            # log: No FP peak-number corrections were applied for fiber {0}
            #     iteration {1}.
            WLOG(params, '', textentry('40-017-00080', args=margs))

        # Push the corrected peak numbers back into the table.
        table['PEAK_NUMBER'] = np.array(adjusted_peaks)
        # ---------------------------------------------------------------------
        # need to update WAVE_REF now we have a new PEAK_NUMBER
        wave_ref = wave_core.update_wave_with_npeak(table['WAVE_REF'],
                                                    table["PEAK_NUMBER"],
                                                    cavity_length_poly,
                                                    cavity_pedestal,
                                                    fp_inv_itr,
                                                    inst_wavestart,
                                                    inst_waveend)
        # push the updated wave_ref back into the table
        table['WAVE_REF'] = np.array(wave_ref)
        # ---------------------------------------------------------------------
        # Need to also update wave meas using a spline of pixel_ref + wave_ref
        wave_meas = np.full(len(table), np.nan)
        for order_num in range(nbo):
            ordermask = table["ORDER"] == order_num
            if np.sum(ordermask) > 0:
                ref_spline = mp.iuv_spline(table['PIXEL_REF'][ordermask],
                                           table['WAVE_REF'][ordermask])
                wave_meas[ordermask] = ref_spline(table['PIXEL_MEAS'''][ordermask])
        # push the updated wave meas back into the table
        table['WAVE_MEAS'] = np.array(wave_meas)
        # ---------------------------------------------------------------------
        # Plot the residual history of the FP peak-number corrections.
        plot_kwargs = dict(resdict=res_dict, fiber=fiber,
                           iteration=str_itr)
        recipe.plot('WAVE_FP_COUNT_CORR', **plot_kwargs)

    # return table
    return table


def hc_wave_sol_offset(params: ParamDict, inwavemap: np.ndarray,
                       hclines: Table) -> np.ndarray:
    """
    Use the HCLINES "DIFF" column to work out an offset in the input wavemap
    and shift the input wavemap to try to estimate the correction of this

    default wave map might be off by too many pixels therefore we
    calculate a global offset and re-calculate

    :param params: ParamDict, parameter dictionary of constants
    :param inwavemap: np.ndarray, the input wave map
    :param hclines: astropy.table.Table, the hclines table

    :return: np.ndarray, the updated wavemap
    """
    # We measure gradient of the wave map so we can get the scaling
    #   factor of the wave map
    fchange = np.gradient(inwavemap, axis=1) / inwavemap
    opart1 = mp.nanmedian(fchange)
    # get the bulk offset in lines (in pixel space)
    opart2 = mp.nanmedian(hclines['DIFF'])
    # fractional offset of wavelengths (re-expressed as a scaling)
    offset = opart1 * opart2
    # print offset added: Appling global fraction offset of wavemap
    margs = [1 - offset]
    # log: Applying global fractional offset of wavemap: {0}
    WLOG(params, '', textentry('40-017-00064', args=margs))
    # update the initial wave map
    wavemap = inwavemap * (1 - offset)
    # return offset wavemap
    return wavemap


def calc_wave_sol(params: ParamDict, recipe: DrsRecipe,
                  hclines: Table, fplines: Table, nbo: int,
                  nbxpix: int, fit_cavity: bool = True,
                  fit_full_cavity_pol: bool = True,
                  cavity_update: Union[np.ndarray, None] = None,
                  wavesol_fit_degree: Union[int, None] = None,
                  cavity_fit_degree: Union[int, None] = None,
                  nsig_cut: Union[float, None] = None,
                  iteration: Union[str, int, None] = None
                  ) -> ParamDict:
    """
    Calculate the wave solution using a table of hclines and fplines

    each lines table (hclines and fplines) must contain the following columns:
        - WAVE_REF - the line catalogue reference wavelength
        - WAVE_MEAS - the measured line wavelength (can be empty)
        - PIXEL_MEAS - the measured pixel position
        - ORDER - the order each line belongs to
        - NSIG - the uncertainty on the line measurement
        - PEAK_NUMBER - the peak number (blank for HC)

    Original Author: Etienne Artigau

    REF AB
        fit cavity = True
        fit achromatic = False

    REF A, B, C
        fit cavity = False
        fit achromatic = False

    Night AB
        fit cavity = True
        fit achromatic = True

    Night A, B, C
        fit cavity = False
        fit achromatic = True

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe instance, the recipe that called this function
    :param hclines: Table, HC line table (see above description)
    :param fplines: Table, FP line table (see above description)
    :param nbo: int, the number of orders (from the e2ds image)
    :param nbxpix: int, the number of pixels in the along-order direction
    :param fit_cavity: bool, if True fits cavity width
    :param fit_full_cavity_pol: bool, if True fits achromatic part of cavity
    :param cavity_update: np.array or None - if sets the cavity file
    :param wavesol_fit_degree: int, the polynomial degree fit order for the
                               wave solution fit
    :param cavity_fit_degree: int, the polynomial degree fit order for the
                              cavity fit
    :param nsig_cut: int, the number of sigmas to cut in the robust polyfits
    :param iteration: int or str, the iteration number

    :return: ParamDict, the wave properties
    """
    # set function name
    func_name = display_func('calc_wave_sol', __NAME__)
    # log progress
    margs = [iteration]
    # log: Calculating wave solution. Iteration {0}
    WLOG(params, 'info', textentry('40-017-00074', args=margs))
    # -------------------------------------------------------------------------
    # get parameters from params / inputs
    # -------------------------------------------------------------------------
    # Define the wave solution polynomial fit degree
    wavesol_fit_degree = pcheck(params, 'CAL.WAVE.GEN.WAVESOL_FIT_DEG',
                                func=func_name, override=wavesol_fit_degree)
    # Define the cavity fit polynomial fit degree for wave solution
    cavity_fit_degree = pcheck(params, 'CAL.WAVE.GEN.CAVITY_FIT_DEG',
                               func=func_name, override=cavity_fit_degree)
    # Define the number of sigmas to use in wave sol robust fits
    nsig_cut = pcheck(params, 'CAL.WAVE.GEN.NSIG_CUT', func=func_name,
                      override=nsig_cut)
    # Define the minimum number of HC lines in an order to try to find
    #   absolute numbering
    min_hc_lines = pcheck(params, 'CAL.WAVE.GEN.MIN_HC_LINES', func=func_name)
    # Define the minimum number of FP lines in an order to try to find
    #   absolute numbering
    min_fp_lines = pcheck(params, 'CAL.WAVE.GEN.MIN_FP_LINES', func=func_name)
    # Define the maximum offset in FP peaks to explore when FP peak counting
    max_fp_c_offset = pcheck(params, 'CAL.WAVE.GEN.MAX_FP_COUNT_OFFSET', func=func_name)
    # Define the number of iterations required to converge the FP peak counting
    #   offset loop
    fp_count_offset_iterations = pcheck(params, 'CAL.WAVE.GEN.FP_COUNT_OFFSET_ITRS',
                                        func=func_name)
    # Define the number of iterations required to converge on a cavity fit
    #  (first time this is done)
    cavity_fit_iterations1 = pcheck(params, 'CAL.WAVE.GEN.CAVITY_FIT_ITRS1',
                                    func=func_name)
    # Define the required precision that the cavity width change must converge
    #   to (will be a fraction of the error)
    cavity_change_err_thres = pcheck(params, 'CAL.WAVE.GEN.DCAVITY_ERR_THRES',
                                     func=func_name)
    # Define the number of iterations required to converge on a cavity fit
    #  (second time this is done)
    cavity_fit_iterations2 = pcheck(params, 'CAL.WAVE.GEN.CAVITY_FIT_ITRS2',
                                    func=func_name)
    # Define the odd ratio that is used in generating the weighted mean
    odd_ratio = pcheck(params, 'CAL.WAVE.GEN.HC_VEL_ODDRATIO', func=func_name)
    # define orders not to fit
    remove_orders = pcheck(params, 'CAL.WAVE.GEN.REMOVE_ORDERS', func=func_name)
    # define the bulk offset to be added to the cavity length
    cavity_pedestal = pcheck(params, 'CAL.WAVE.FP.DOPD0', func=func_name)
    # define the wavelength bounds of the instrument
    inst_wavestart = pcheck(params, 'CAL.EXT.S1D_WAVESTART', func=func_name)
    inst_waveend = pcheck(params, 'CAL.EXT.S1D_WAVEEND', func=func_name)
    # -------------------------------------------------------------------------
    # setup parameters
    # -------------------------------------------------------------------------
    # order list
    orders = np.arange(nbo)
    # -------------------------------------------------------------------------
    # only keep pixels that have finite positions
    # it is fine to have orders with no valid lines
    hclines = hclines[np.isfinite(hclines['PIXEL_MEAS'])]
    fplines = fplines[np.isfinite(fplines['PIXEL_MEAS'])]
    # -------------------------------------------------------------------------
    # to get started, we assume that we do not know the wavelength of FP lines
    fplines['WAVE_MEAS'] = np.repeat(np.nan, len(fplines))

    # copy out of table (for consistence) - only update the table at the end
    fpl_order = np.array(fplines['ORDER'])
    fpl_wave_meas = np.array(fplines['WAVE_MEAS'])
    fpl_pix_meas = np.array(fplines['PIXEL_MEAS'])
    fpl_peak_num = np.array(fplines['PEAK_NUMBER'])
    fpl_wave_ref = np.array(fplines['WAVE_REF'])

    hcl_order = np.array(hclines['ORDER'])
    hcl_wave_meas = np.array(hclines['WAVE_MEAS'])
    hcl_pix_meas = np.array(hclines['PIXEL_MEAS'])
    hcl_wave_ref = np.array(hclines['WAVE_REF'])
    hcl_nsig = np.array(hclines['NSIG'])

    # -------------------------------------------------------------------------
    # Part 1: We do not know the wavelength of FP lines --> measure it for
    #         all FP lines (using the HC lines if there are enough)
    # -------------------------------------------------------------------------
    # loop around orders
    for order_num in orders:
        # log that we are processing an order
        # log: Measuring the wavelength in order {0}
        WLOG(params, '', textentry('40-017-00056', args=[order_num]))
        # find the hc and fp lines for the current oder
        good_fp = fpl_order == order_num
        good_hc = hcl_order == order_num
        # skip bad orders
        if np.sum(good_fp) < min_fp_lines:
            # log that we are skipping order: Skipped Order {0}
            #     (too few {1} lines {2} < {3})'
            margs = [order_num, 'FP', np.sum(good_fp), min_fp_lines]
            # log: Skipped Order {0} (too few {1} lines: {2} < {3})
            WLOG(params, '', textentry('40-017-00065', args=margs))
            continue
        # skip orders flagged for removal
        if order_num in remove_orders:
            # log skipping order: Skipped Order {0} (in removed orders)'
            margs = [order_num]
            WLOG(params, '', textentry('40-017-00066', args=margs))
            continue
        # get the fplines for this order
        ordfp_pix_meas = fpl_pix_meas[good_fp]
        ordfp_peak_num = fpl_peak_num[good_fp]
        # mask the hclines
        ordhc_pix_meas = hcl_pix_meas[good_hc]
        ordhc_wave_ref = hcl_wave_ref[good_hc]
        # ---------------------------------------------------------------------
        # express step in pixels as a polynomial fit. This is used to count
        # fp peaks afterward
        xfit1 = ordfp_pix_meas[1:]
        yfit1 = ordfp_pix_meas[1:] - ordfp_pix_meas[:-1]

        # # get the step before and after each FP peak (except the first and last)
        step_before = np.roll(ordfp_pix_meas, -1) - ordfp_pix_meas
        step_after = ordfp_pix_meas - np.roll(ordfp_pix_meas, 1)
        # calculate the change in step for each peak
        step_change = (step_after / step_before)[1:]
        # good peaks should have a step change close to 1
        # (we allow 5% variation). This is used to mask out bad peaks
        # before fitting the step as a function of pixel position
        good_peaks = (step_change > 0.95) & (step_change < 1.05)

        # fit the step between FP lines
        fit_step, _ = mp.robust_chebyfit(xfit1[good_peaks], yfit1[good_peaks],
                                         wavesol_fit_degree,
                                         nsig_cut, domain=[0, nbxpix])
        # ---------------------------------------------------------------------
        # # counting steps backward
        # # maybe first step is wrong, we'll see later by x-matching with HC lines
        # # after this step, we know that lines within the order have
        # # *relative* numbers that are ok
        # for step_fp in range(1, len(ordfp_pix_meas)):
        #     # find expected step between previous and current FP peak
        #     # We start numbering at 1 as the 0th serves as a relative
        #     # starting point
        #     diff = ordfp_pix_meas[step_fp] - ordfp_pix_meas[step_fp - 1]
        #
        #     dfit = mp.val_cheby(fit_step, ordfp_pix_meas[step_fp - 1:step_fp + 1],
        #                         domain=[0, nbxpix])
        #
        #     dnum = diff / np.mean(dfit)
        #
        #     if np.abs(dnum - np.round(dnum)) > 0.1:
        #         wargs = [order_num]
        #         # warning: Order {0}: FP peaks inconsistent with regular spacing
        #         WLOG(params, 'warning', textentry('10-017-00014', args=wargs))
        # # dnum is always very close to an integer value, we round it
        # # we subtract the steps, FP peaks go in decreasing number
        # rdnum = np.round(dnum)
        # ordfp_peak_num[step_fp] = ordfp_peak_num[step_fp - 1] - rdnum
        # # ---------------------------------------------------------------------
        # if we don't have more than "min_hc_lines" hc lines, we store the
        #   new values and skip to next order
        # ---------------------------------------------------------------------
        if np.sum(good_hc) <= min_hc_lines:
            # put into the table
            fpl_pix_meas[good_fp] = ordfp_pix_meas
            fpl_peak_num[good_fp] = ordfp_peak_num
            # log skipping orders: Skipped Order {0} (too few {1} lines)
            margs = [order_num, 'HC', np.sum(good_hc), min_hc_lines]
            # warning: Skipped Order {0} (too few {1} lines: {2} < {3})
            WLOG(params, 'warning', textentry('40-017-00065', args=margs),
                 sublevel=2)
            # skip to next order
            continue
        # ---------------------------------------------------------------------
        # if we have more than "min_hc_lines" hc lines, we try to find
        #     the absolute numbering
        # ---------------------------------------------------------------------
        # we fit an approximate wavelength solution
        with warnings.catch_warnings(record=True) as _:
            hc_wave_fit, _ = mp.robust_chebyfit(ordhc_pix_meas, ordhc_wave_ref,
                                                wavesol_fit_degree, nsig_cut,
                                                domain=[0, nbxpix])
        # we find the steps in FP lines at the position of all HC lines
        step_hc = mp.val_cheby(fit_step, ordhc_pix_meas, domain=[0, nbxpix])
        # get the derivative of the wave fit
        # we not that the cheby deriv has to be scalted to the relevant domain
        # we go from nbpix to a domain defined between -1 and +1, hence the
        # scaling here.
        d_hc_wave_fit = np.polynomial.chebyshev.chebder(hc_wave_fit,scl=2/nbxpix)
        # get the step in waves
        step_hc_wave = mp.val_cheby(d_hc_wave_fit, ordhc_pix_meas,
                                    domain=[0, nbxpix]) * step_hc
        # -----------------------------------------------------------------
        # convert step in cavity through the order. We assume a constant
        #    cavity through the order
        cavity_per_order = mp.nanmedian(ordhc_wave_ref ** 2 / step_hc_wave)
        # copy this
        cavity_per_order0 = float(cavity_per_order)
        # -----------------------------------------------------------------
        # we explore integer offset in FP peak counting and find the
        #     offset that defines the wavelength solution leading to the
        #     smallest RMS between predicted and catalog HC peak positions
        offset = np.arange(-max_fp_c_offset, max_fp_c_offset + 1)
        offset = [0]
        # set up storage of sigmas
        osigmas = np.zeros_like(offset, dtype=float)
        # loop around offsets
        for o_it in range(len(offset)):
            # reset the cavity per order
            cavity_per_order = np.array(cavity_per_order0)
            # get the peak number offset
            peak_num_offset = ordfp_peak_num + offset[o_it]
            # get a temporary wave sol
            wave_tmp = cavity_per_order / peak_num_offset
            # fit this wave solution for FP lines
            # expressed as the Nth FP peak, does not have a clean 'domain'
            # leave as a polyfit
            ofpwave_fit = np.polyfit(ordfp_pix_meas, wave_tmp,
                                     wavesol_fit_degree)
            # -----------------------------------------------------------------
            # loop iteratively to converge cavity per order
            for _ in range(fp_count_offset_iterations):
                # get a temporary wave sol
                wave_tmp = cavity_per_order / peak_num_offset
                # fit this wave solution for FP lines
                # expressed as the Nth FP peak, does not have a clean 'domain'
                # leave as a polyfit
                ofpwave_fit = np.polyfit(ordfp_pix_meas, wave_tmp,
                                         wavesol_fit_degree)
                # fit the inverse for the hc lines
                # expressed as the Nth FP peak, does not have a clean 'domain'
                # leave as a polyfit
                ohcwave_fit = np.polyval(ofpwave_fit, ordhc_pix_meas)
                # work out the median of the residuals to the fit for the
                #   hc lines
                med_hc_res = mp.nanmedian(1 - ordhc_wave_ref / ohcwave_fit)
                # update the cavity per order by 1 - the median of the res
                cavity_per_order = cavity_per_order * (1 - med_hc_res)
            # -----------------------------------------------------------------
            # if the inverse for the hc lines once more
            # expressed as the Nth FP peak, does not have a clean 'domain'
            # leave as a polyfit
            ohcwave_fit = np.polyval(ofpwave_fit, ordhc_pix_meas)
            # calculate the hc residuals
            hc_res = 1 - ordhc_wave_ref / ohcwave_fit
            # calculate the offset sigma for this offset (and express as
            #   velocity)
            osigma = mp.estimate_sigma(hc_res * speed_of_light_ms, 1.0)
            # store in osgimas
            osigmas[o_it] = osigma
        # ---------------------------------------------------------------------
        # we apply the offset that leads to the smallest HC (o-c) RMS
        ordfp_peak_num = ordfp_peak_num + offset[np.argmin(osigmas)]
        # get a temporary wave sol
        wave_tmp = cavity_per_order / ordfp_peak_num
        # ---------------------------------------------------------------------
        # storage for sigma_hc_res_kms
        sigma_hc_res_kms = np.nan
        # we find the best cavity length estimate
        for jt in range(cavity_fit_iterations1):
            # we force the cavity length to lead to a median HC peak position
            # error of zero.
            # we could use a better sigma-clipping, but this is hard with a
            # small number of lines
            # -----------------------------------------------------------------
            # now do this for real with the best offset
            wave_tmp = cavity_per_order / ordfp_peak_num
            # fit this wave solution
            wave_fit = np.polyfit(ordfp_pix_meas, wave_tmp, wavesol_fit_degree)
            # inverse this fit using the HC lines
            ohcwave_fit = np.polyval(wave_fit, ordhc_pix_meas)
            # work out the residuals
            residual = 1 - ordhc_wave_ref / ohcwave_fit
            sigma_hc_res = mp.robust_nanstd(residual)
            err = np.ones_like(residual) * sigma_hc_res
            med_hc_res, err_med_hc_res = mp.odd_ratio_mean(residual, err)
            # -----------------------------------------------------------------
            # work out a robust sigma of the residuals
            # convert to a velocity [km/s]
            sigma_hc_res_kms = sigma_hc_res * speed_of_light
            # We only update the cavity length for a given order if the RMS
            #    of HC lines within that other is small
            #    (i.e., equivalent to <1/2 pixel)
            # if sigma_hc_res_kms < params['IMAGE.PIXEL_SIZE']/2:

            # update the cavity per order by 1 - the median of the res
            cavity_per_order = cavity_per_order * (1 - med_hc_res)

            margs = [jt + 1, med_hc_res * speed_of_light_ms,
                     sigma_hc_res * speed_of_light_ms,
                     err_med_hc_res * speed_of_light_ms]
            # log: Cavity fit {0}: med hc res = {1:.3e} m/s {2:.3e} m/s {3:.3e}
            #     m/s
            WLOG(params, '', textentry('40-017-00081', args=margs))

        # print msg: Velocity RMS of HC lines relative to catalog: {0:.3f} km/s
        WLOG(params, '', textentry('40-017-00069', args=[sigma_hc_res_kms]))
        # do not continue if RMS of HC lines is bad
        # if sigma_hc_res_kms >= params['IMAGE.PIXEL_SIZE']/2:
        #     # print msg: Skipping Order {0} velocity RMS of HC lines too high
        #     WLOG(params, '', textentry('40-017-00070', args=[order_num])
        #     continue
        # ---------------------------------------------------------------------
        # we now have a best-guess of the wavelength solution, we update
        #  the WAVE_MEAS in the FP line list. This will be used to constrain the
        # cavity length below
        wave_fit = mp.fit_cheby(ordfp_pix_meas, wave_tmp,
                                wavesol_fit_degree, domain=[0, nbxpix])
        # re-fit wave solution on all lines --> measured wave sol
        ordfp_wave_meas = mp.val_cheby(wave_fit, ordfp_pix_meas,
                                       domain=[0, nbxpix])
        # ---------------------------------------------------------------------
        # put into the table. If we had enough HC lines, the WAVE_MEAS has
        #    been updated if not, at least the FP peak counting is valid.
        fpl_pix_meas[good_fp] = ordfp_pix_meas
        fpl_peak_num[good_fp] = ordfp_peak_num
        fpl_wave_meas[good_fp] = ordfp_wave_meas
    # -------------------------------------------------------------------------
    # save some information for plotting later
    fp_peak_num_1 = np.array(fpl_peak_num)
    fp_wave_meas_1 = np.array(fpl_wave_meas)
    fp_wave_ref_1 = np.array(fpl_wave_ref)

    # -------------------------------------------------------------------------
    # Loop 2: Find offsets
    # -------------------------------------------------------------------------
    # find all non-NaN files
    good = np.where(np.isfinite(fpl_wave_meas))[0]

    # loop around each line (apart from the last)
    for line_it in range(len(good) - 1):
        # find expected next PEAK_NUM considering next WAVE_MEAS
        # if it differs from actual next value, offset all value after this
        # point to have a discontinuity
        # a[good][i] is a[good[i]], so index directly (no full gathers)
        it0, it1 = good[line_it], good[line_it + 1]
        wavepeak_it = fpl_wave_meas[it0] * fpl_peak_num[it0]
        wavepeak_it = wavepeak_it / fpl_wave_meas[it1]
        # distance to next peak
        peakdist = np.round(wavepeak_it) - fpl_peak_num[it1]
        # deal with an undefined peak distances
        if not np.isfinite(peakdist):
            continue
        # make distance an integer (nearest pixel)
        peakdist = int(peakdist)
        # if there is no change in distances continue
        if peakdist == 0:
            continue
        # else add the distance to all future peaks
        fpl_peak_num[good[line_it + 1]:] += peakdist
    # -------------------------------------------------------------------------
    # find the bulk offset that leads to a minimisation of the STDDEV of the
    #    cavity length through domain
    bulk_offset = [0]
    rms = [mp.nanstd(fpl_wave_meas * fpl_peak_num)]
    # keep track of which way we are going
    sign = 1
    # start a counter to make sure our while loop doesn't go on forever
    count = 0
    # loop around until the rms is zero
    while (np.argmin(rms) == 0) or (np.argmin(rms) == (len(rms) - 1)):
        if sign == 1:
            new_bulk = mp.nanmax(np.abs(bulk_offset)) + 1
        else:
            new_bulk = -mp.nanmax(np.abs(bulk_offset))
        bulk_offset = np.append(bulk_offset, new_bulk)
        # calculate the new rms
        new_rms = mp.nanstd(fpl_wave_meas * (new_bulk + fpl_peak_num))
        rms = np.append(rms, new_rms)
        # flip the sign
        sign *= -1
        # sort the bulk offsets in order
        offsetsort = np.argsort(bulk_offset)
        # sort the bulk offsets from smallest to largest
        bulk_offset = bulk_offset[offsetsort]
        # also sort the rms
        rms = list(np.array(rms)[offsetsort])
        # deal with too many iterations
        if count > mp.nanmin(fpl_peak_num):
            # log error: Too many iterations for bulk offset N={0}
            raise AperoCodedException(params, '09-017-00009', targs=[count])
        # add to count
        count += 1
    # update all peaks with current best offset
    fpl_peak_num += bulk_offset[np.argmin(rms)]
    # -------------------------------------------------------------------------
    # Find cavity width now peak offsets have been found
    # -------------------------------------------------------------------------
    # There are 3 scenarios:
    #  1. This is a reference night AB, we do not want an achromatic fit and all
    #      coefficients should be fitted
    #  2. This is a non-reference night AB, we must have an input (the reference
    #      night solution) cavity and only the DC component (the achromatic
    #      term) will be adjusted
    #  3. We want to fit only the achromatic but don't provide a cavity.
    #     This is bad, we cannot change the achromatic term only if we don't
    #     have the chromatic terms. This produces and error
    if fit_full_cavity_pol and fit_cavity:
        #  Scenario 1. This is a reference night AB, we do not want an achromatic
        #              fit and all  coefficients should be fitted
        # now we have valid numbering and best-guess WAVE_MEAS, we find the
        #    cavity length
        wavepeak = (fpl_wave_meas * fpl_peak_num) - cavity_pedestal
        # expressed in wavelength, does not have a clean 'domain'
        # leave as a polyfit
        cavity, _ = mp.robust_chebyfit(fpl_wave_meas, wavepeak,
                                       cavity_fit_degree, nsig_cut,
                                       domain=[inst_wavestart, inst_waveend])
        # cavity1, _ = mp.robust_polyfit(fpl_wave_meas, wavepeak,
        #                               cavity_fit_degree, nsig_cut)
        cavity = np.array(cavity)
    else:
        # if we have a cavity polynomial supplied as input use it here
        if cavity_update is not None:
            #  Scenario 2. This is a non-reference night AB, we must have an
            #              input (the reference night solution) cavity and only
            #              the DC component (the achromatic term) will be
            #              adjusted update the cavity array
            cavity = np.array(cavity_update)
        # else we cannot continue (this should not happen)
        else:
            #  Scenario 3. We want to fit only the achromatic but don't
            #              provide a cavity.  This is bad, we cannot change
            #              the achromatic term only if we don't have the
            #              chromatic terms. This produces and error
            # log error: Cannot have fit_achromatic=True without
            #            cavity_update input'
            raise AperoCodedException(params, '00-017-00014')
    # -------------------------------------------------------------------------
    # copy the cavity fit
    cavity0 = np.array(cavity)
    # store these values for use later
    slope_hc_vel, err_hc_vel = np.nan, np.nan
    # set the number of sigma away from slope+intercept to infinite
    slope_nsig = np.inf
    # set up diff_hc and hc sigma
    diff_hc = np.zeros_like(hcl_wave_meas)
    hcsigma = np.zeros_like(hcl_wave_meas)
    # get the mean wavelength of the hc reference wave solution
    hc_wave_ref_mean = mp.nanmean(hcl_wave_ref)
    # -------------------------------------------------------------------------
    # we change the achromatic cavity length term to force HC peaks to have a
    #    zero velocity error.
    count = 0
    while slope_nsig > cavity_change_err_thres and count < 20:
        # get the proper cavity length from the cavity polynomial
        for _ in range(cavity_fit_iterations2):
            # update wave ref based on the fit
            # expressed in cavity length, does not have a clean 'domain'
            # leave as a polyfit
            # fpl_wave_ref = np.polyval(cavity, fpl_wave_ref) / fpl_peak_num

            vtmp = mp.val_cheby(cavity, fpl_wave_ref,
                                domain=[inst_wavestart, inst_waveend])
            fpl_wave_ref = (vtmp + cavity_pedestal) / fpl_peak_num
        # ---------------------------------------------------------------------
        # get the wavelength solution for the order and the HC line position
        #     that it implies. The diff between the HC position found here and
        #     the catalog one is used to change the cavity length
        # ---------------------------------------------------------------------
        # loop around order
        for order_num in orders:
            # skip orders flagged for removal
            if order_num in remove_orders:
                continue
            # find the hc and fp lines for the current oder
            good_fp = fpl_order == order_num
            good_hc = hcl_order == order_num
            # get the fplines for this order
            ordfp_pix_meas = fpl_pix_meas[good_fp]
            ordfp_wave_ref = fpl_wave_ref[good_fp]
            # mask the hclines
            ordhc_pix_meas = hcl_pix_meas[good_hc]

            # skip orders with too few fp lines for a fit
            if np.sum(good_fp) <= min_fp_lines:
                # log skipping orders: Skipped Order {0} (too few {1} lines)
                margs = [order_num, 'FP', np.sum(good_fp), min_fp_lines]
                # warning: Skipped Order {0} (too few {1} lines: {2} < {3})
                WLOG(params, 'warning', textentry('40-017-00065', args=margs),
                     sublevel=2)
                continue
            # get wave fit
            wave_fit, _ = mp.robust_chebyfit(ordfp_pix_meas, ordfp_wave_ref,
                                             wavesol_fit_degree, nsig_cut,
                                             domain=[0, nbxpix])
            # update wave measure from this fit
            fpl_wave_meas[good_fp] = mp.val_cheby(wave_fit, ordfp_pix_meas,
                                                  domain=[0, nbxpix])
            # if we have some HC lines update these too
            if np.sum(good_hc) > 0:
                hcl_wave_meas[good_hc] = mp.val_cheby(wave_fit, ordhc_pix_meas,
                                                      domain=[0, nbxpix])
        # ---------------------------------------------------------------------
        # in velocity, diff between measured and catalog HC line positions
        res = hcl_wave_meas / hcl_wave_ref
        diff_hc = (1 - res) * speed_of_light_ms
        # model of the errors in the HC line positions. We assume that
        # they decrease as 1/NSIG
        hcsigma = mp.estimate_sigma(diff_hc * hcl_nsig) / hcl_nsig
        # get smart mean of the velocity error
        hcl_wave_ref0 = hcl_wave_ref - hc_wave_ref_mean
        slope_hc_vel, err_hc_vel = mp.polyfit_odd_ratio(hcl_wave_ref0, diff_hc,
                                                        hcsigma, degree=1)
        # ---------------------------------------------------------------------
        # if we are allowed to change the achromatic cavity length, then
        #    we do it, else we just keep track of how much we would have
        #    changed it.
        # ---------------------------------------------------------------------
        if not fit_cavity:
            pass
        # if we are fitting the cavity we have two mode
        else:

            # set domain
            cdomain = [inst_wavestart, inst_waveend]
            # create a temporary value of cavity length at each wave point
            # tmp_cavity = np.polyval(cavity, fpl_wave_ref)
            tmp_cavity = mp.val_cheby(cavity, fpl_wave_ref, domain=cdomain)
            tmp_cavity = tmp_cavity + cavity_pedestal

            # -----------------------------------------------------------------
            # If we are not fitting the full cavity polynomial
            # -----------------------------------------------------------------
            # we measured the residual chromatic slope of HC expected vs HC
            # measured using the current FP cavity. A residual term is derived
            # (assuming a linear dependency with lambda). We compute the offset
            # to the cavity that needs to be applied to minimize the HC
            # expected/measured difference
            if not fit_full_cavity_pol:
                # number of sigma away in both slope and intercept
                slope_nsig = np.sqrt(np.sum((slope_hc_vel / err_hc_vel) ** 2))
                # get the slope as a vector
                fit_fp_vel = np.polyval(slope_hc_vel,
                                        fpl_wave_ref - hc_wave_ref_mean)
                # calculate the fractional offset due to the hc slope
                frac_offset_cav = 1 + fit_fp_vel / speed_of_light_ms
                # update the cavity length at all points by the cavity
                # correction
                tmp_cavity = tmp_cavity * frac_offset_cav
            # -----------------------------------------------------------------
            # If we are fitting the full cavity polynomial
            # -----------------------------------------------------------------
            # we simply fit a polynomial to the residuals. This fit is done
            # with a polynomial of order cavity_fit_degree. Contrary to the
            # other case, we do not assume that higher polynomial terms
            # (past 1st order) are constant in time.
            else:
                # if we are fully fitting we don't need to iterate
                slope_nsig = 0.0
                # fit cavity length to find a correction
                dv_cav = (1 + diff_hc / speed_of_light_ms)
                cav_corr, _ = mp.robust_chebyfit(hcl_wave_meas, dv_cav,
                                                 cavity_fit_degree, nsig_cut,
                                                 domain=cdomain)
                # update the cavity length at all points by the cavity
                # correction
                tmp_cavity *= mp.val_cheby(cav_corr, fpl_wave_ref,
                                           domain=cdomain)
            # -----------------------------------------------------------------
            # remove the pedestal again
            tmp_cavity = tmp_cavity - cavity_pedestal
            # fit cavity length again with this new correction
            cavity = mp.fit_cheby(fpl_wave_ref, tmp_cavity, cavity_fit_degree,
                                  domain=cdomain)
        # ---------------------------------------------------------------------
        # log message: Iteration {0}: Mean HC position {1:6.2f}+-{2:.2f} m/s'
        margs = [count + 1, slope_hc_vel[1], err_hc_vel[1],
                 1000 * slope_hc_vel[0], 1000 * err_hc_vel[0]]
        # log: Iteration {0}: HC position, Intercept {1:.3f}+-{2:.3f} m/s, Slope
        #     {3:.3f}+-{4:.3f} m/s/um
        WLOG(params, '', textentry('40-017-00057', margs))
        # increase the count
        count += 1
    # -------------------------------------------------------------------------
    # log message: Change in cavity length {0:6.2f} nm'
    cavlen1 = mp.val_cheby(cavity, fpl_wave_ref,
                           domain=[inst_wavestart, inst_waveend])
    cavlen0 = mp.val_cheby(cavity0, fpl_wave_ref,
                           domain=[inst_wavestart, inst_waveend])
    # work out the change in slope
    cavdiff = cavlen1 - cavlen0
    cavdiff_velo = (cavdiff/cavity_pedestal)*speed_of_light_ms

    slope_change = np.polyfit(fpl_wave_ref - hc_wave_ref_mean, cavdiff_velo, 1)

    margs = [mp.nanmean(cavlen1) - mp.nanmean(cavlen0)]
    # log: Change in cavity length: {0:6.2f} nm
    WLOG(params, '', textentry('40-017-00058', args=margs))

    margs = [slope_change[1], slope_change[0] * 1000]
    # log: Change in cavity: Intercept {0:.2f} m/s, Slope {1:.2f} m/s/um
    WLOG(params, '', textentry('40-017-00075', args=margs))

    # -------------------------------------------------------------------------
    # get the proper cavity length from the cavity polynomial
    # update wave_ref now we have a good cavity length
    for _ in range(cavity_fit_iterations2):
        # update wave ref based on the fit
        # expressed in cavity length, does not have a clean 'domain'
        # leave as a polyfit
        # fpl_wave_ref = np.polyval(cavity, fpl_wave_ref) / fpl_peak_num
        vtmp = mp.val_cheby(cavity, fpl_wave_ref,
                            domain=[inst_wavestart, inst_waveend])
        fpl_wave_ref = (vtmp + cavity_pedestal) / fpl_peak_num
    # -------------------------------------------------------------------------
    # save some information for plotting later
    fp_peak_num_2 = np.array(fpl_peak_num)
    fp_wave_meas_2 = np.array(fpl_wave_meas)
    fp_wave_ref_2 = np.array(fpl_wave_ref)
    # -------------------------------------------------------------------------
    # loop around orders to update wave meas ONLY for plot based on new
    #    fpl_wave_ref
    for order_num in orders:
        # skip orders flagged for removal
        if order_num in remove_orders:
            continue
        # find the hc and fp lines for the current oder
        good_fp = fpl_order == order_num
        # get the fplines for this order
        ordfp_pix_meas2 = fp_wave_meas_2[good_fp]
        ordfp_wave_ref2 = fp_wave_ref_2[good_fp]
        # get wave fit
        wave_fit, _ = mp.robust_chebyfit(ordfp_pix_meas2, ordfp_wave_ref2,
                                         wavesol_fit_degree, nsig_cut,
                                         domain=[0, nbxpix])
        # update wave measure from this fit
        fp_wave_meas_2[good_fp] = mp.val_cheby(wave_fit, ordfp_pix_meas2,
                                               domain=[0, nbxpix])
    # -------------------------------------------------------------------------
    # plot the wavelength vs cavity width plot
    recipe.plot('WAVE_WL_CAV', params=params, cavity=cavity, orders=fpl_order,
                fp_wave_meas1=fp_wave_meas_1, fp_peak_num_1=fp_peak_num_1,
                fp_wave_meas2=fp_wave_meas_2, fp_peak_num_2=fp_peak_num_2,
                fp_wave_ref_1=fp_wave_ref_1, fp_wave_ref_2=fp_wave_ref_2,
                iteration=iteration)
    # -------------------------------------------------------------------------
    # plot the wavelength hc diff histograms
    recipe.plot('WAVE_HC_DIFF_HIST', diff_hc=diff_hc, error=hcsigma,
                iteration=iteration)
    # -------------------------------------------------------------------------
    # Construct the wavelength coefficients / wave map
    # -------------------------------------------------------------------------
    wave_coeffs = np.zeros([len(orders), wavesol_fit_degree + 1])
    # get xpix
    xpix = np.arange(nbxpix)
    # worko out the initial wave coefficients
    # loop around orders
    for order_num in orders:
        # do not add removed orders
        if order_num in remove_orders:
            wave_coeffs[order_num] = np.nan
            continue
        # get the fp lines for this order
        good_fp = fpl_order == order_num
        # get fpline vectors
        ordfp_pix_meas = fpl_pix_meas[good_fp]
        ordfp_wave_ref = fpl_wave_ref[good_fp]
        # fit the solution to this order
        with warnings.catch_warnings(record=True) as _:
            ord_wave_sol, _ = mp.robust_chebyfit(ordfp_pix_meas, ordfp_wave_ref,
                                                 wavesol_fit_degree, nsig_cut,
                                                 domain=[0, nbxpix])
        # add to wave coefficients
        wave_coeffs[order_num] = ord_wave_sol
    # -------------------------------------------------------------------------
    # deal with removed orders (insert them by using a consistency check)
    if len(remove_orders) > 0:
        # fit the wave coefficients across orders for consistency
        wave_coeffs_new = np.zeros_like(wave_coeffs)
        # loop around coefficients
        for icoeff in range(wavesol_fit_degree + 1):
            # fit along orders
            fitcoeffs, _ = mp.robust_chebyfit(orders, wave_coeffs[:, icoeff],
                                              9, 10, domain=[0, nbo])
            # update wave coeffs for all values
            wave_coeffs_new[:, icoeff] = mp.val_cheby(fitcoeffs, orders,
                                                      domain=[0, nbo])
        # insert the values for "removed orders"
        wave_coeffs = np.array(wave_coeffs)
        for order_num in remove_orders:
            wave_coeffs[order_num] = np.array(wave_coeffs_new[order_num])
    # -------------------------------------------------------------------------
    # generate the wave map from the coefficients
    wave_map = np.zeros([len(orders), int(nbxpix)])
    # loop around orders
    for order_num in orders:
        # generate wave map for order
        wave_map[order_num] = mp.val_cheby(wave_coeffs[order_num], xpix,
                                           domain=[0, nbxpix])
    # -------------------------------------------------------------------------
    # update the fplines and hclines tables
    # fplines['WAVE_MEAS'] = fpl_wave_meas
    # fplines['PIXEL_MEAS'] = fpl_pix_meas
    # fplines['PEAK_NUMBER'] = fpl_peak_num
    # fplines['WAVE_REF'] = fpl_wave_ref
    # hclines['WAVE_MEAS'] = hcl_wave_meas
    # hclines['PIXEL_MEAS'] = hcl_pix_meas
    # hclines['WAVE_REF'] = hcl_wave_ref
    # hclines['NSIG'] = hcl_nsig
    # -------------------------------------------------------------------------
    # construct wave properties
    # -------------------------------------------------------------------------
    wprops = ParamDict()
    wprops['WAVEMAP'] = wave_map
    wprops['NBO'] = len(orders)
    wprops['DEG'] = wavesol_fit_degree
    wprops['NBPIX'] = nbxpix
    wprops['CAVITY'] = cavity
    wprops['CAVITY_PEDESTAL'] = cavity_pedestal
    wprops['CAVITY_DEG'] = cavity_fit_degree
    wprops['SLOPE_HC_VEL'] = slope_hc_vel
    wprops['ERR_HC_VEL'] = err_hc_vel
    wprops['WAVE_POLY_TYPE'] = 'Chebyshev'
    # set source
    keys = ['WAVEMAP', 'NBO', 'DEG', 'NBPIX', 'CAVITY', 'CAVITY_DEG',
            'CAVITY_PEDESTAL', 'SLOPE_HC_VEL', 'ERR_HC_VEL', 'WAVE_POLY_TYPE']
    wprops.set_sources(keys, func_name)
    # return wave properties
    return wprops


def wprop_pixel_wave_shift(wprops: ParamDict, offset: float = 0.0,
                           scale: float = 1.0) -> ParamDict:
    """
    Shift a wave solution parameter dictionary by a given offset and scale
    factor. This shifts the pixel positions while keeping wavelength values.

    :param wprops: ParamDict, wave properties with WAVEMAP
    :param offset: float, pixel offset to apply
    :param scale: float, pixel scale factor to apply
    :return: ParamDict, updated wave properties with shifted wavemap
    """
    # deal with no offset or scale
    if offset == 0.0 and scale == 1.0:
        return wprops
    # extract values out that we need to use
    nbo = wprops['NBO']
    nbpix = wprops['WAVEMAP'].shape[1]
    wavemap = np.array(wprops['WAVEMAP'], dtype=float)
    # create shifted wavemap by interpolating at new pixel positions
    # old pixel positions
    xx = np.arange(nbpix, dtype=float)
    # new pixel positions (shifted and scaled)
    xx2 = (xx + offset) * scale
    # loop around each order and interpolate
    for order_num in range(nbo):
        # get wavelengths for this order
        wave_old = wavemap[order_num]
        # interpolate wavelengths at new pixel positions
        new_spline = mp.iuv_spline(xx, wave_old, k=1)
        # use linear interpolation, NaN for out-of-bounds
        wavemap[order_num] = new_spline(xx2)
    # create new wprops
    wprops1 = ParamDict()
    wprops1['WAVEMAP'] = wavemap
    # deep copy all other keys
    for key in wprops:
        if key not in wprops1:
            # deep copy this value
            wprops1[key] = deepcopy(wprops[key])
            wprops1.set_source(key, wprops.sources[key])
    # return the new wprops shifted
    return wprops1


def process_fibers(params: ParamDict, recipe: DrsRecipe,
                   refprops: ParamDict, fp_outputs: Dict[str, DrsFitsFile],
                   hc_outputs: Dict[str, DrsFitsFile], fit_cavity: bool,
                   fit_full_cavity_pol: bool) -> Dict[str, ParamDict]:
    """
    Process all fibers (skip for reference)

    other fibers are calculated similarly to reference fiber but with
        fit_cavity = False
        fit_achromatic = False

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe instance, the recipe calling this function
    :param refprops: ParamDict, the wave properties of the reference file
    :param fp_outputs: Dict of fp file inputs (e2ds files) for each fiber
    :param hc_outputs: Dict of hc file inputs (e2ds files) for each fiber
    :param fit_cavity: bool, if True fits the cavity width
    :param fit_achromatic: bool, if True fits the achromaticity

    :return: Dict of wave properties (ParamDict) for each fiber
    """
    # set function name
    func_name = display_func('process_fibers', __NAME__)
    # set up storage
    solutions = dict()
    # get wave reference file (controller fiber)
    ref_fiber = pcheck(params, 'CAL.WAVE.GEN.REF_FIBER', func=func_name)
    plot_order = pcheck(params, 'CAL.WAVE.GEN.FIBER_COMP_PLOT_ORD', func=func_name)
    # get the scale and offset modifiers
    fiber_offset = params['CAL.WAVE.LL.FIBER_OFFSET_MOD']
    fiber_scale = params['CAL.WAVE.LL.FIBER_SCALE_MOD']
    # get the cavity file
    cavity = refprops['CAVITY']
    # get the reference fiber lines
    # mhcl = refprops['HCLINES']
    # mfpl = refprops['FPLINES']
    # get the fiber types from a list parameter (or from inputs)
    fiber_types = drs_image.get_fiber_types(params)

    # loop around fibers
    for fiber in fiber_types:
        # log that we are processing fiber
        wargs = [fiber, ref_fiber]
        # log: Calculating wavelength solution for fiber '{0}' (reference={1})
        WLOG(params, 'info', textentry('40-017-00043', args=wargs))
        # get the e2ds_files for this fiber
        hc_e2ds_file = hc_outputs[fiber]
        fp_e2ds_file = fp_outputs[fiber]
        # read these files
        hc_e2ds_file.read_file()
        fp_e2ds_file.read_file()
        # ---------------------------------------------------------------------
        # skip all this if this is the reference fiber (its all been done)
        if fiber == ref_fiber:
            solutions[fiber] = refprops
            continue
        # ---------------------------------------------------------------------
        # deal with having to shift the reference wave sol (for large difference
        #    between fibers)
        offset = fiber_offset[fiber]
        scale = fiber_scale[fiber]
        refprops1 = wprop_pixel_wave_shift(refprops, offset=offset, scale=scale)
        # ---------------------------------------------------------------------
        # generate the hc reference lines
        hcargs = dict(e2dsfile=hc_e2ds_file, wavemap=refprops1['WAVEMAP'],
                      iteration='1 fiber {0}'.format(fiber))
        hclines = calc_wave_lines(params, recipe, **hcargs)
        # generate the fp reference lines
        fpargs = dict(e2dsfile=fp_e2ds_file, wavemap=refprops1['WAVEMAP'],
                      cavity_poly=cavity, iteration='1 fiber {0}'.format(fiber))
        fplines = calc_wave_lines(params, recipe, **fpargs)
        # ---------------------------------------------------------------------
        # calculate wave solution
        wprops = calc_wave_sol(params, recipe, hclines, fplines,
                               nbo=hc_e2ds_file.shape[0],
                               nbxpix=hc_e2ds_file.shape[1],
                               fit_cavity=fit_cavity,
                               fit_full_cavity_pol=fit_full_cavity_pol,
                               cavity_update=cavity,
                               iteration='1 fiber {0}'.format(fiber))
        # ---------------------------------------------------------------------
        # regenerate the hc reference lines
        hcargs = dict(e2dsfile=hc_e2ds_file, wavemap=wprops['WAVEMAP'],
                      iteration='2 fiber {0}'.format(fiber))
        hclines = calc_wave_lines(params, recipe, **hcargs)
        # re generate the fp reference lines
        fpargs = dict(e2dsfile=fp_e2ds_file, wavemap=wprops['WAVEMAP'],
                      cavity_poly=cavity, iteration='2 fiber {0}'.format(fiber))
        fplines = calc_wave_lines(params, recipe, **fpargs)
        # add lines to wave properties
        wprops['HCLINES'] = hclines
        wprops['FPLINES'] = fplines
        # add wave time and file
        wprops['WAVETIME'] = fp_e2ds_file.get_hkey('MJDMID', dtype=float)
        wprops['WAVEFILE'] = 'None'
        wprops['WAVEPATH'] = refprops['WAVEPATH']
        wprops['WAVESOURCE'] = func_name
        # set sources
        skeys = ['HCLINES', 'FPLINES', 'WAVETIME', 'WAVEFILE']
        wprops.set_sources(skeys, func_name)
        # ---------------------------------------------------------------------
        # Apply slinky correction
        # ---------------------------------------------------------------------
        # update wprops with ew slinky correction from ref fiber
        wprops['SLINKY_EW'] = float(refprops['SLINKY_EW'])
        wprops.set_source('SLINKY_EW', func_name)
        # apply slinky correction
        wprops = apply_slinky_correction(params, recipe, wprops,
                                         hc_e2ds_file, fp_e2ds_file,
                                         fiber, ref=False)
        # ---------------------------------------------------------------------
        # append wave properties to solutions storage
        solutions[fiber] = wprops
    # ----------------------------------------------------------------------
    # plot comparison between reference fiber and fibers
    # ----------------------------------------------------------------------
    recipe.plot('WAVE_FIBER_COMPARISON', solutions=solutions, ref=refprops,
                order=None, reffiber=ref_fiber)
    recipe.plot('WAVE_FIBER_COMP', solutions=solutions, ref=refprops,
                order=plot_order, reffiber=ref_fiber)
    recipe.plot('SUM_WAVE_FIBER_COMP', solutions=solutions, ref=refprops,
                order=plot_order, reffiber=ref_fiber)
    # ----------------------------------------------------------------------
    # return all the solutions for all fibers
    return solutions


def update_smart_fp_mask(params: ParamDict, cavity: np.ndarray,
                         **kwargs: Any) -> None:
    """Optionally rebuild the configured FP CCF mask from a cavity solution.

    Parameters
    ----------
    params : ParamDict
        APERO constants controlling mask path, limits, and convergence.
    cavity : numpy.ndarray
        Fitted cavity polynomial used to predict FP wavelengths.
    **kwargs : Any
        Optional overrides consumed by the parameter checks.

    Returns
    -------
    None
        The mask file is updated in place when mask updates are enabled.
    """
    # set function name
    func_name = display_func('update_smart_fp_mask', __NAME__)
    # get constants from params
    update_mask = pcheck(params, 'CAL.WAVE.CCF.UPDATE_MASK', 'update_mask', kwargs,
                         func_name)
    assetdir = pcheck(params, 'PATH.ASSETS', 'assetsdir', kwargs, func_name)
    ccfpath = pcheck(params, 'CAL.WAVE.CCF.MASK_PATH', 'ccfpath', kwargs, func_name)
    ccfmask = pcheck(params, 'CAL.WAVE.CCF.MASK', 'ccfmask', kwargs, func_name)
    dvwidth = pcheck(params, 'CAL.WAVE.CCF.SMART_MASK_WID', 'dvwidth',
                     kwargs, func_name)
    mask_units = pcheck(params, 'CAL.WAVE.CCF.MASK_UNITS', 'mask_units', kwargs,
                        func_name)
    minlambda = pcheck(params, 'CAL.WAVE.CCF.SMART_MASK_MINLAM', 'minlambda',
                       kwargs, func_name)
    maxlambda = pcheck(params, 'CAL.WAVE.CCF.SMART_MASK_MAXLAM', 'maxlambda',
                       kwargs, func_name)
    nmin = pcheck(params, 'CAL.WAVE.CCF.SMART_MASK_TRIAL_NMIN', 'nmin', kwargs,
                  func_name)
    nmax = pcheck(params, 'CAL.WAVE.CCF.SMART_MASK_TRIAL_NMAX', 'nmax', kwargs,
                  func_name)
    threshold = pcheck(params, 'CAL.WAVE.CCF.SMART_MASK_DWAVE_THRES', 'threshold',
                       kwargs, func_name)
    # define the bulk offset to be added to the cavity length
    cavity_pedestal = pcheck(params, 'CAL.WAVE.FP.DOPD0', func=func_name)
    # define the wavelength bounds of the instrument
    inst_wavestart = pcheck(params, 'CAL.EXT.S1D_WAVESTART', func=func_name)
    inst_waveend = pcheck(params, 'CAL.EXT.S1D_WAVEEND', func=func_name)
    # if we don't want to update the mask then don't
    if not update_mask:
        return
    # ----------------------------------------------------------------------
    # construct output filename
    # TODO: this is bad idea, if assets dir is reset this file is deleted
    outfile = str(os.path.join(assetdir, ccfpath, ccfmask))
    # ----------------------------------------------------------------------
    # start with a broader range of FP N values and clip later on
    n_fp_fpeak = np.arange(nmin, nmax)
    # placeholder for wavelength, needs to be iterated-on with
    #    the cavity length polynomial
    # the starting wavelength is the midpoint between the extremities of
    #    the domain
    wave_fp_peak = np.repeat(np.mean([minlambda, maxlambda]), len(n_fp_fpeak))
    # ----------------------------------------------------------------------
    # we perform the following loop
    #
    # Take the wavelength and derive a cavity length
    # Take the Nth peak and derive a line wavelength from the
    # cavity length
    # Take the new wavelength and dereive a new cavity length
    # Find an update wavelength for the Nth peak
    #  .... converge down to a 'threshold' error in wavelength
    dwave = np.inf
    while abs(dwave) > threshold:
        # keep track of the central line to check convergence
        prev = wave_fp_peak[len(wave_fp_peak) // 2]
        # derive a new wavelength for each fp peak
        tmp_cavity = mp.val_cheby(cavity, wave_fp_peak,
                                  domain=[inst_wavestart, inst_waveend])
        tmp_cavity = tmp_cavity + cavity_pedestal
        wave_fp_peak = tmp_cavity / n_fp_fpeak
        # check convergnce
        dwave = prev - wave_fp_peak[len(wave_fp_peak) // 2]
    # ----------------------------------------------------------------------
    # keep lines within the domain
    keep = (wave_fp_peak > minlambda) & (wave_fp_peak < maxlambda)
    # ----------------------------------------------------------------------
    # apply keep mask to wavelength solution and n peak
    wave_fp_peak = wave_fp_peak[keep]
    # ----------------------------------------------------------------------
    # get unit object from mask units string
    try:
        unit = getattr(uu, mask_units)
    except Exception as e:
        # log error
        eargs = [mask_units, type(e), e, func_name]
        # error: Fiber={0} is not valid for 'reference'. (Required '{1}') \n
        #     File {2}: {3} \n Function = {4}
        raise AperoCodedException(params, '09-020-00002', targs=eargs)
    # add units
    wave_fp_peak = wave_fp_peak * unit
    # convert to nanometers
    wave_fp_peak = wave_fp_peak.to(uu.nm).value
    # ----------------------------------------------------------------------
    # calculate wavelength bounds of line
    wavelower = wave_fp_peak * (1 - 0.5 * dvwidth / speed_of_light)
    waveupper = wave_fp_peak * (1 + 0.5 * dvwidth / speed_of_light)
    weights = np.repeat(1.0, len(wavelower))
    # ----------------------------------------------------------------------
    # Create table to store them in
    # ----------------------------------------------------------------------
    columnnames = ['WLOW', 'WHIGH', 'WEIGHT']
    columnvalues = [wavelower, waveupper, weights]
    # make table
    table = drs_table.make_table(columnnames, columnvalues)
    # print that we are saving smart fp header
    # log: Updating smart FP mask file: {0}
    WLOG(params, '', textentry('40-017-00053', args=outfile))
    # write smart mask table to file
    drs_table.write_table(params, table, outfile, fmt='ascii.fast_no_header')


def update_w_rv_props(wprops: ParamDict, rvprops: ParamDict,
                      source: Union[str, None] = None
                      ) -> Tuple[ParamDict, ParamDict]:
    """
    Update the wave parameter dictionary (wprops) and the rv parameter
    dictionary (rvprops) with the correct values

    wprops feeds into the output wave files
    rvprops feeds into the outpout ccf (RV) files

    :param wprops: ParamDict, the parameter dictionary of wave data
    :param rvprops: ParamDict, the parameter dictionary of CCF (RV) data
    :param source: str, the source for these constants (if None uses here)

    :return:
    """
    # set function name
    func_name = display_func('update_w_rv_props', __NAME__)
    # deal with no source
    if source is None:
        source = str(func_name)
    # set wave properties from ccf (rv) properties for wave outputs
    wprops['WFP_DRIFT'] = rvprops['RV_STACK']
    wprops['WFP_FWHM'] = rvprops['FWHM_STACK']
    wprops['WFP_CONTRAST'] = rvprops['CONTRAST_STACK']
    wprops['WFP_MASK'] = rvprops['CCF_MASK']
    wprops['WFP_LINES'] = rvprops['TOT_LINE']
    wprops['WFP_TARG_RV'] = rvprops['TARGET_RV']
    wprops['WFP_WIDTH'] = rvprops['CCF_WIDTH']
    wprops['WFP_STEP'] = rvprops['CCF_STEP']
    wprops['WFP_FILE'] = wprops['WAVEFILE']
    # add the rv stats (push from wprops to rvprops) for ccf outputs
    rvprops['RV_WAVEFILE'] = wprops['WAVEFILE']
    rvprops['RV_WAVETIME'] = wprops['WAVETIME']
    rvprops['RV_WAVESRCE'] = wprops['WAVESOURCE']
    rvprops['RV_TIMEDIFF'] = 'None'
    rvprops['RV_WAVE_FP'] = rvprops['RV_STACK']
    rvprops['RV_SIMU_FP'] = 'None'
    rvprops['RV_DRIFT'] = 'None'
    rvprops['RV_OBJ'] = 'None'
    rvprops['RV_CORR'] = 'None'
    # set sources
    rkeys = ['RV_WAVEFILE', 'RV_WAVETIME', 'RV_WAVESRCE', 'RV_TIMEDIFF',
             'RV_WAVE_FP', 'RV_SIMU_FP', 'RV_DRIFT', 'RV_OBJ',
             'RV_CORR']
    wkeys = ['WFP_DRIFT', 'WFP_FWHM', 'WFP_CONTRAST', 'WFP_MASK',
             'WFP_LINES', 'WFP_TARG_RV', 'WFP_WIDTH', 'WFP_STEP',
             'WFP_FILE']
    wprops.set_sources(wkeys, source)
    rvprops.set_sources(rkeys, source)
    # return wave props and rv props
    return wprops, rvprops


def update_extract_files(params: ParamDict, recipe: DrsRecipe,
                         extract_file: DrsFitsFile, wprops: ParamDict,
                         extname: str, fiber: str,
                         calibdbm: Any) -> DrsFitsFile:
    """Update extracted products with the newly measured wave solution.

    Parameters
    ----------
    params : ParamDict
        APERO constants and active instrument configuration.
    recipe : DrsRecipe
        Wave recipe supplying the extraction recipe module.
    extract_file : DrsFitsFile
        Extraction product whose originating input is reprocessed.
    wprops : ParamDict
        Wavelength properties copied into the extracted product headers.
    extname : str
        Extraction recipe identifier to run for the input product.
    fiber : str
        Fiber whose extracted products are rebuilt.
    calibdbm : Any
        Calibration database passed to the existing extraction workflow.

    Returns
    -------
    DrsFitsFile
        The updated blaze-corrected E2DS product instance.
    """
    # ----------------------------------------------------------------------
    # find the extraction recipe
    extrecipe, _ = drs_startup.find_recipe(extname, params['OBS.INSTRUMENT'],
                                           mod=recipe.recipemod)
    extrecipe.params = params
    # ----------------------------------------------------------------------
    # get input to extract file
    input_filename = extract_file.get_hkey('INF1000')
    input_file = extract_file.intype
    # ----------------------------------------------------------------------
    # make a new copy of infileexclude_group
    infile = input_file.newcopy(params=params)
    infile.set_filename(input_filename)
    # ----------------------------------------------------------------------
    # get extraction files
    e2ds_file = extrecipe.outputs['E2DSFF_FILE'].newcopy(params=params,
                                                       fiber=fiber)
    e2dsff_file = extrecipe.outputs['E2DSFF_FILE'].newcopy(params=params,
                                                           fiber=fiber)
    s1dw_file = extrecipe.outputs['S1D_W_FILE'].newcopy(params=params,
                                                        fiber=fiber)
    s1dv_file = extrecipe.outputs['S1D_V_FILE'].newcopy(params=params,
                                                        fiber=fiber)
    # ----------------------------------------------------------------------
    # construct filename
    e2ds_file.construct_filename(infile=infile)
    e2dsff_file.construct_filename(infile=infile)
    s1dw_file.construct_filename(infile=infile)
    s1dv_file.construct_filename(infile=infile)
    # ----------------------------------------------------------------------
    # log that we are updating the file with wave params
    wargs = [e2ds_file.name, e2ds_file.filename]
    # log: Updating {0} file with new wave solution parameters. \n Filename =
    #     {1}
    WLOG(params, '', textentry('40-017-00038', args=wargs))
    # update the e2ds file
    e2ds_file.read_file()
    e2ds_file.read_header()
    e2ds_file = add_wave_keys(e2ds_file, wprops)
    e2ds_file.infiles = [infile.basename]
    # define multi lists
    data_list, name_list = [], []
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=e2ds_file)]
        name_list += ['PARAM_TABLE']
    # write file
    e2ds_file.write_multi(data_list=data_list, name_list=name_list,
                          block_kind=recipe.out_block_str,
                          runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(e2ds_file)
    # ----------------------------------------------------------------------
    # log that we are updating the file with wave params
    wargs = [e2dsff_file.name, e2dsff_file.filename]
    # log: Updating {0} file with new wave solution parameters. \n Filename =
    #     {1}
    WLOG(params, '', textentry('40-017-00038', args=wargs))
    # update the e2ds file
    e2dsff_file.read_file()
    e2dsff_file = add_wave_keys(e2dsff_file, wprops)
    e2dsff_file.infiles = [infile.basename]
    # define multi lists
    data_list, name_list = [], []
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=e2dsff_file)]
        name_list += ['PARAM_TABLE']
    # write file
    e2dsff_file.write_multi(data_list=data_list, name_list=name_list,
                            block_kind=recipe.out_block_str,
                            runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(e2dsff_file)
    # ----------------------------------------------------------------------
    # Need to re-calculate the s1d files
    # ----------------------------------------------------------------------
    # load the blaze file for this fiber
    bout = flat_blaze.get_blaze(params, recipe, e2dsff_file.get_header(), fiber,
                                database=calibdbm)
    blaze_file, blaze_time, blaze = (bout['BLAZEFILE'], bout['BLAZETIME'],
                                     bout['BLAZE'])
    # calculate s1d file
    sargs = [wprops['WAVEMAP'], e2dsff_file.get_data(), blaze]
    swprops = extract.e2ds_to_s1d(params, recipe, *sargs, wgrid='wave',
                                  fiber=fiber, s1dkind='E2DSFF')
    svprops = extract.e2ds_to_s1d(params, recipe, *sargs,
                                  wgrid='velocity', fiber=fiber,
                                  s1dkind='E2DSFF')
    # ----------------------------------------------------------------------
    # plot the s1d plot
    recipe.plot('EXTRACT_S1D', params=params, props=svprops,
                fiber=fiber, kind='E2DSFF')
    # ----------------------------------------------------------------------
    # Store S1D_W in file
    # ----------------------------------------------------------------------
    # copy header from e2ds file
    s1dw_file.copy_header(e2ds_file)
    s1dw_file.copy_hdict(e2ds_file)
    # set output key
    s1dw_file.add_hkey('KW_OUTPUT', value=s1dw_file.name)
    # add new header keys
    s1dw_file = extract.add_s1d_keys(s1dw_file, swprops)
    s1dw_file.infiles = [infile.basename]
    # copy data
    s1dw_file.data = swprops['S1DTABLE']
    # must change the datatype to 'table'
    s1dw_file.datatype = 'table'
    # ----------------------------------------------------------------------
    # log that we are updating the file with wave params
    wargs = [s1dw_file.name, s1dw_file.filename]
    # log: Updating {0} file with new wave solution parameters. \n Filename =
    #     {1}
    WLOG(params, '', textentry('40-017-00038', args=wargs))
    # define multi lists
    data_list, name_list = [], []
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=s1dw_file)]
        name_list += ['PARAM_TABLE']
    # write image to file
    s1dw_file.write_multi(data_list=data_list, name_list=name_list,
                          block_kind=recipe.out_block_str,
                          runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(s1dw_file)
    # ----------------------------------------------------------------------
    # Store S1D_W in file
    # ----------------------------------------------------------------------
    # copy header from e2ds file
    s1dv_file.copy_header(e2ds_file)
    s1dv_file.copy_hdict(e2ds_file)
    # add new header keys
    s1dv_file = extract.add_s1d_keys(s1dv_file, svprops)
    s1dv_file.infiles = [infile.basename]
    # set output key
    s1dv_file.add_hkey('KW_OUTPUT', value=s1dv_file.name)
    # copy data
    s1dv_file.data = svprops['S1DTABLE']
    # must change the datatype to 'table'
    s1dv_file.datatype = 'table'
    # ----------------------------------------------------------------------
    # log that we are updating the file with wave params
    wargs = [s1dv_file.name, s1dv_file.filename]
    # log: Updating {0} file with new wave solution parameters. \n Filename =
    #     {1}
    WLOG(params, '', textentry('40-017-00038', args=wargs))
    # define multi lists
    data_list, name_list = [], []
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=s1dv_file)]
        name_list += ['PARAM_TABLE']
    # write image to file
    s1dv_file.write_multi(data_list=data_list, name_list=name_list,
                          block_kind=recipe.out_block_str,
                          runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(s1dv_file)
    # return e2dsff file
    return e2dsff_file


def apply_slinky_correction(params: ParamDict, recipe: DrsRecipe,
                            wprops: ParamDict, hc_e2ds_file: DrsFitsFile,
                            fp_e2ds_file: DrsFitsFile, fiber: str,
                            ref: bool = False) -> ParamDict:
    """
    Apply slinky correction to wave solution

    Steps are:
    1. Calculate slinky fit to FP lines
    2. Apply slinky correction to wavemap
    3. Update HClines and FPlines accordingly
    4. Monitor the improvement of the HC lines

    If SLINKY_EW_COV is missing or ref=True then calculate the equivalent width
    covariance matrix from the FP lines (before step 1)

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe instance, the recipe calling this function
    :param wprops: ParamDict, wave properties to be updated
    :param hc_e2ds_file: DrsFitsFile, the HC e2ds file
    :param fp_e2ds_file: DrsFitsFile, the FP e2ds file
    :param fiber: str, the fiber being processed
    :param ref: bool, if True this is the reference fiber

    :return: ParamDict, updated wave properties with slinky correction applied
    """
    # set function name
    func_name = f'{__NAME__}.apply_slinky_correction()'
    # print progress
    margs = [fiber]
    # log: Running slinky correction for fiber: {0}
    WLOG(params, 'info', textentry('40-017-00076', args=margs))
    # get out the relevant properties from wprops
    wavemap = wprops['WAVEMAP']
    hclines = wprops['HCLINES']
    fplines = wprops['FPLINES']
    ew_cov = wprops['SLINKY_EW']
    # get the fp wave_ref and wave_meas
    fp_wave_ref = np.array(fplines['WAVE_REF'])
    fp_wave_meas = np.array(fplines['WAVE_MEAS'])
    fp_order_num = np.array(fplines['ORDER'])
    fp_peak_num = np.array(fplines['PEAK_NUMBER'])
    fp_nsig = np.array(fplines['NSIG'])
    # -------------------------------------------------------------------------
    # filter peaks (use the best of each peak)
    u_fp_wave_ref = []
    u_fp_wave_meas = []
    u_fp_order_num = []
    for upeak in set(fp_peak_num):
        # get the indices of this peak
        idx = np.where(fp_peak_num == upeak)[0]
        # if we only have one then just append it to the unique lists
        if np.sum(idx) == 1:
            best_idx = idx[0]
            u_fp_wave_ref.append(fp_wave_ref[best_idx])
            u_fp_wave_meas.append(fp_wave_meas[best_idx])
            u_fp_order_num.append(fp_order_num[best_idx])
            continue
        # get the index of the best (closest to reference) line
        best_idx = fp_nsig[idx].argmax()
        # append the best line to the unique lists
        u_fp_wave_ref.append(fp_wave_ref[idx][best_idx])
        u_fp_wave_meas.append(fp_wave_meas[idx][best_idx])
        u_fp_order_num.append(fp_order_num[idx][best_idx])
    # convert to numpy arrays
    u_fp_wave_ref = np.array(u_fp_wave_ref)[::-1]
    u_fp_wave_meas = np.array(u_fp_wave_meas)[::-1]
    u_fp_order_num = np.array(u_fp_order_num)[::-1]
    # -------------------------------------------------------------------------
    # Calculate velocity shift: dv = (1 - wavelength_ref/wavelength_meas) * c
    fp_ratio = np.array(u_fp_wave_ref) / np.array(u_fp_wave_meas)
    fp_dv = (1 - fp_ratio) * speed_of_light_ms
    # set the dv uncertainties to constant for now
    fp_dv_err = np.repeat(10.0, len(fp_dv))
    # -------------------------------------------------------------------------
    # if reference we need to calculate how correlated the velocity shifts
    # -------------------------------------------------------------------------
    if ref or not np.isfinite(ew_cov):
        # calculate the equivalent width covariance
        ew_cov, popt, cov_dv = wave_core.slinky_ewidth(u_fp_wave_ref, fp_dv)
        # plot the covariance
        recipe.plot('WAVE_SLINKY_EW_COV', gridx=cov_dv[0], gridy=cov_dv[1],
                    coeffs=popt, ew_cov=ew_cov, fiber=fiber)
    # -------------------------------------------------------------------------
    # Step 1: Calculate out slinky correction
    # -------------------------------------------------------------------------
    slinky = wave_core.slinky_fit(u_fp_wave_ref, fp_dv, yerr=fp_dv_err,
                                 wslinky=ew_cov)
    # plot the slinky fit
    recipe.plot('WAVE_SLINKY_FIT', wavegrid=u_fp_wave_ref, dv=fp_dv,
                orders=u_fp_order_num, slinky=slinky, fiber=fiber)
    # -------------------------------------------------------------------------
    # Step 2: Apply slinky correction to wavemap
    # -------------------------------------------------------------------------
    # take the spline of the slinky fit
    wave_spline = mp.iuv_spline(slinky[0], slinky[1], k=2, ext=3)
    # calculate the correction factor
    wave_corr = (1 - wave_spline(wavemap) / speed_of_light_ms)
    # apply the correction factor to the wavemap
    wavemap1 = np.array(wavemap, dtype=float)
    for order_num in range(wavemap.shape[0]):
        wavemap[order_num] = wavemap[order_num] * wave_corr[order_num]

    # -------------------------------------------------------------------------
    # Step 3: Update HClines and FPlines accordingly
    # -------------------------------------------------------------------------
    # generate the hc reference lines
    hcargs = dict(e2dsfile=hc_e2ds_file, wavemap=wavemap1,
                  iteration='slinky')
    hclines1 = calc_wave_lines(params, recipe, **hcargs)
    # generate the fp reference lines
    fpargs = dict(e2dsfile=fp_e2ds_file, wavemap=wavemap1,
                  cavity_poly=wprops['CAVITY'], iteration='slinky')
    fplines1 = calc_wave_lines(params, recipe, **fpargs)

    # -------------------------------------------------------------------------
    # Step 4: Monitor the improvement of the FP lines
    # -------------------------------------------------------------------------
    fp_frac_before = (1 - fplines['WAVE_MEAS'] / fplines['WAVE_REF'])
    fp_frac_after = (1 - fplines1['WAVE_MEAS'] / fplines1['WAVE_REF'])

    fp_before = mp.robust_nanstd(fp_frac_before) * speed_of_light_ms
    fp_after = mp.robust_nanstd(fp_frac_after) * speed_of_light_ms
    # print improvement
    margs = [fp_before, fp_after]
    # log: Slinky correction applied: FP RMS before: {0:.3f} m/s, after: {1:.3f}
    #     m/s
    WLOG(params, '', textentry('40-017-00077', args=margs))
    # -------------------------------------------------------------------------
    # push back into wprops
    wprops['WAVEMAP'] = wavemap1
    wprops['HCLINES'] = hclines1
    wprops['FPLINES'] = fplines1
    wprops['SLINKY_EW'] = float(ew_cov)
    # set sources
    keys = ['WAVEMAP', 'HCLINES', 'FPLINES', 'SLINKY_EW']
    wprops.set_sources(keys, func_name)
    # -------------------------------------------------------------------------
    # return wprops
    return wprops


def generate_resolution_map(params: ParamDict, recipe: DrsRecipe,
                            wprops: ParamDict, hc_e2ds_file: DrsFitsFile,
                            blaze: np.ndarray,
                            fiber: str, nbin_order: Union[int, None] = None,
                            nbin_spatial: Union[int, None] = None,
                            filtersize: Union[int, None] = None,
                            velo_cutoff1: Union[float, None] = None,
                            velo_cutoff2: Union[float, None] = None
                            ) -> ParamDict:
    """Fit calibration-line profiles and store resolution-map properties."""
    # set the function name
    func_name = display_func('generate_resolution_map', __NAME__)
    # -------------------------------------------------------------------------
    # get parameters from parameter dictionary
    # -------------------------------------------------------------------------
    # get number of order bins
    n_order_bin = pcheck(params, 'CAL.WAVE.RESMAP.ORDER_BINS', func=func_name,
                         override=nbin_order)
    # get number of spatial bins
    n_spatial_bin = pcheck(params, 'CAL.WAVE.RESMAP.SPATIAL_BINS', func=func_name,
                           override=nbin_spatial)
    # get low pass filter for hc e2ds file
    filtersize = pcheck(params, 'CAL.WAVE.RESMAP.FILT_SIZE', func=func_name,
                        override=filtersize)
    # get the velocity cut off for keeping lines close to our reference line
    velocity_cutoff1 = pcheck(params, 'CAL.WAVE.RESMAP.VEL_CUTOFF1', func=func_name,
                              override=velo_cutoff1)
    # get the tight velocity cut off for keeping lines close to our
    #     reference line
    velocity_cutoff2 = pcheck(params, 'CAL.WAVE.RESMAP.VEL_CUTOFF2', func=func_name,
                              override=velo_cutoff2)
    # get the y limit for the res plot
    res_ylim = pcheck(params, 'CAL.WAVE.HC.RESMAP_YLIM', func=func_name)
    # define the way we fit line profiles
    fitmode = pcheck(params, 'CAL.WAVE.HC.RESMAP_FITTYPE', func=func_name)

    # -------------------------------------------------------------------------
    # get parameters from wprops
    wavemap = wprops['WAVEMAP']
    hclines = wprops['HCLINES']
    hc_pix_ref = hclines['PIXEL_REF']
    hc_order = hclines['ORDER']
    hc_wave_ref = hclines['WAVE_REF']
    hc_nsig = hclines['NSIG']
    # get the HC E2DS file
    hc_e2ds = np.array(hc_e2ds_file.data)
    # -------------------------------------------------------------------------
    # get number of orders and number of pixels from wavemap
    nbo, nbpix = wavemap.shape
    # get bin sizes
    bin_spatial = nbpix / n_spatial_bin
    bin_order = nbo / n_order_bin
    # -------------------------------------------------------------------------
    # low pass the HC E2DS files
    for order_num in range(nbo):
        # calculate the low frequency signal from the HC E2DS
        lowpass = mp.lowpassfilter(hc_e2ds[order_num], filtersize)
        # remove the low pass signal from the HC E2DS
        hc_e2ds[order_num] = hc_e2ds[order_num] - lowpass
    # -------------------------------------------------------------------------
    # storage for plotting / outputs
    map_dvs, map_fluxes, map_fits = dict(), dict(), dict()
    map_waves, map_orders, map_res_eff = dict(), dict(), dict()
    map_fwhm, map_amp, map_expo = dict(), dict(), dict()
    map_lower_ords, map_high_ords = dict(), dict()
    map_lower_pix, map_high_pix = dict(), dict()
    # get all orders and pixels
    orders = np.arange(nbo)
    xpix = np.arange(nbpix)
    # -------------------------------------------------------------------------
    # loop over number of bins in order direction
    for i_order_bin in range(n_order_bin):
        # loop over number of bins in spatial direction
        for i_spatial_bin in range(n_spatial_bin):
            # key for this iteration (order bin + spatial bin)
            mapkey = (i_order_bin, i_spatial_bin)
            # calculate which lines are valid
            valid_lines = (hc_pix_ref // bin_spatial == i_spatial_bin)
            valid_lines &= (hc_order // bin_order == i_order_bin)
            # get valid orders and pixels
            valid_orders = (orders // bin_order == i_order_bin)
            valid_pixels = (xpix // bin_spatial == i_spatial_bin)
            # only keep the best 100 lines in "nsig" (SNR) - if we have more
            #   than 100 finite values for SNR
            valid_lines &= np.isfinite(hc_nsig)
            if np.sum(valid_lines) > 100:
                sigcut = -np.sort(-hc_nsig[valid_lines])[100]
                valid_lines &= hc_nsig > sigcut
            # get the minimum and maximum value for orders
            map_lower_ords[mapkey] = np.min(orders[valid_orders])
            map_high_ords[mapkey] = np.max(orders[valid_orders])
            # get the minimum and maximum value for pixels
            map_lower_pix[mapkey] = np.min(xpix[valid_pixels])
            map_high_pix[mapkey] = np.max(xpix[valid_pixels])
            # print which bin we are processing
            # Processing order bin {0} spectral bin {1} Number lines: {2}
            # Orders {3} to {4} Pixels {5} to {6}
            margs = [i_order_bin, i_spatial_bin, np.sum(valid_lines),
                     map_lower_ords[mapkey], map_high_ords[mapkey],
                     map_lower_pix[mapkey], map_high_pix[mapkey]]
            WLOG(params, '', textentry('40-017-00059', args=margs))
            # mask order and wave ref for this bin set
            hc_order_i = hc_order[valid_lines]
            hc_wave_ref_i = hc_wave_ref[valid_lines]
            # -----------------------------------------------------------------
            # calculate the velocities for all valid lines in this bin
            # -----------------------------------------------------------------
            # loop around each line and work out the velocity of this line
            all_dv, all_flux, all_wave, all_order = [], [], [], []
            for line_it in range(len(hc_order_i)):
                # get the ratio between our wave map for this order and
                # reference wavelength for this line
                dwave = wavemap[hc_order_i[line_it]] / hc_wave_ref_i[line_it]
                # convert this to a velocity difference
                dv = (dwave - 1) * speed_of_light
                # only keep velocities close to zero
                keep = np.abs(dv) < velocity_cutoff1
                # get the flux for all valid lines in this order in the dv range
                flux = np.array(hc_e2ds[hc_order_i[line_it]][keep])
                # one keep valid line dvs
                dv = dv[keep]
                wavekeep = wavemap[hc_order_i[line_it]][keep]
                orderkeep = np.full_like(wavekeep, hc_order_i[line_it])
                # get a new dv cutoff
                dvmask = np.abs(dv) < velocity_cutoff2
                # subtract off the median flux for these lines
                #  this normalizes the flux
                with warnings.catch_warnings(record=True) as _:
                    flux = flux - mp.nanmedian(flux[~dvmask])
                    flux = flux / mp.nansum(flux[dvmask])
                # append all lines left to storage
                all_dv += list(dv)
                all_flux += list(flux)
                all_wave += list(wavekeep)
                all_order += list(orderkeep)
            # -----------------------------------------------------------------
            # Fit the line profiles for this bin
            # -----------------------------------------------------------------
            if fitmode == 'super-gaussian':
                fout = res_fit_super_gauss(params, mapkey,
                                           i_order_bin, i_spatial_bin,
                                           valid_lines, all_dv,
                                           all_flux, all_wave, all_order,
                                           map_lower_ords, map_high_ords,
                                           map_lower_pix, map_high_pix)
                # get super gauss returns
                fwhm, amp, expo, res_eff, fluxfit2 = fout[:5]
                all_dv, all_flux, all_wave, all_order = fout[5:]
            else:
                fout = res_fit_gauss(params, mapkey, i_order_bin, i_spatial_bin,
                                     valid_lines, all_dv, all_flux, all_wave,
                                     all_order, map_lower_ords, map_high_ords,
                                     map_lower_pix, map_high_pix)
                # get gauss returns
                fwhm, amp, expo, res_eff, fluxfit2 = fout[:5]
                all_dv, all_flux, all_wave, all_order = fout[5:]
            # -----------------------------------------------------------------
            # log parameters: FWHM={0:.2f} km/s, effective resolution={1:.2f},
            #     expo={2:.2f}
            margs = [fwhm, expo, res_eff]
            WLOG(params, '', textentry('40-017-00060', margs))
            # storage for plotting
            map_dvs[mapkey] = np.array(all_dv)
            map_fluxes[mapkey] = np.array(all_flux)
            map_waves[mapkey] = np.array(all_wave)
            map_orders[mapkey] = np.array(all_order)
            map_fits[mapkey] = np.array(fluxfit2)
            map_fwhm[mapkey] = float(fwhm)
            map_expo[mapkey] = float(expo)
            map_amp[mapkey] = float(amp)
            map_res_eff[mapkey] = float(res_eff)
    # -------------------------------------------------------------------------
    # produce the large plot
    # -------------------------------------------------------------------------
    # get xlim based on all fwhm values
    maxfwhm = np.max(list(map_fwhm.values()))
    xlim = [-2 * maxfwhm, 2 * maxfwhm]
    # map line profile map
    recipe.plot('WAVE_RESMAP', params=params, n_order_bin=n_order_bin,
                n_spatial_bin=n_spatial_bin, map_dvs=map_dvs,
                map_fluxes=map_fluxes, map_fits=map_fits,
                map_res_eff=map_res_eff, map_lower_ords=map_lower_ords,
                map_high_ords=map_high_ords, map_lower_pix=map_lower_pix,
                map_high_pix=map_high_pix, xlim=xlim, ylim=res_ylim)
    # -------------------------------------------------------------------------
    # produce the resolution e2ds files
    e2ds_amp = map_res_e2ds(map_amp, (n_order_bin, n_spatial_bin),
                            wavemap.shape)
    e2ds_fwhm = map_res_e2ds(map_fwhm, (n_order_bin, n_spatial_bin),
                             wavemap.shape)
    e2ds_expo = map_res_e2ds(map_expo, (n_order_bin, n_spatial_bin),
                             wavemap.shape)
    # -------------------------------------------------------------------------
    # create 1d spectra (s1d) of the res_e2ds file
    skwargs = dict(params=params, recipe=recipe, wavemap=wprops['WAVEMAP'],
                   blaze=blaze, fiber=fiber)
    # define vectors and names
    e2ds_vectors = [e2ds_amp, e2ds_fwhm, e2ds_expo]
    kinds = ['res_amp', 'res_fwhm', 'res_expo']
    s1dv_props, s1dw_props = dict(), dict()
    # loop around e2ds vectors and compute s1d files
    for it, e2ds in enumerate(e2ds_vectors):
        # input needs to not be blaze corrected
        e2ds_blaze = e2ds * blaze
        # create the velocity grid s1d
        s1dv_prop = extract.e2ds_to_s1d(e2ds=e2ds_blaze, wgrid='velocity',
                                        s1dkind=kinds[it], **skwargs)
        s1dv_props[kinds[it]] = s1dv_prop
        # create the wave grid s1d
        s1dw_prop = extract.e2ds_to_s1d(e2ds=e2ds_blaze, wgrid='wave',
                                        s1dkind=kinds[it], **skwargs)
        s1dw_props[kinds[it]] = s1dw_prop
    # -------------------------------------------------------------------------
    # push to wprops
    wprops['RES_MAP_DVS'] = map_dvs
    wprops['RES_MAP_LINES'] = map_fluxes
    wprops['RES_MAP_WAVES'] = map_waves
    wprops['RES_MAP_ORDERS'] = map_orders
    wprops['RES_MAP_FITS'] = map_fits
    wprops['RES_MAP_LOW_ORD'] = map_lower_ords
    wprops['RES_MAP_HIGH_ORD'] = map_high_ords
    wprops['RES_MAP_LOW_PIX'] = map_lower_pix
    wprops['RES_MAP_HIGH_PIX'] = map_high_pix
    wprops['RES_MAP_FWHM'] = map_fwhm
    wprops['RES_MAP_EXPO'] = map_expo
    wprops['RES_MAP_AMP'] = map_amp
    wprops['RES_MAP_EFFRES'] = map_res_eff
    wprops['RES_MAP_NBIN_ORD'] = n_order_bin
    wprops['RES_MAP_NBIN_PIX'] = n_spatial_bin
    wprops['RES_NBO'] = nbo
    wprops['RES_NBPIX'] = nbpix
    wprops['RES_E2DS_AMP'] = e2ds_amp
    wprops['RES_E2DS_FWHM'] = e2ds_fwhm
    wprops['RES_E2DS_EXPO'] = e2ds_expo
    wprops['RES_S1DV_LIST'] = s1dv_props
    wprops['RES_S1DW_LIST'] = s1dw_props
    # set source
    keys = ['RES_MAP_DVS', 'RES_MAP_LINES', 'RES_MAP_FITS', 'RES_MAP_LOW_ORD',
            'RES_MAP_HIGH_ORD', 'RES_MAP_LOW_PIX', 'RES_MAP_HIGH_PIX',
            'RES_MAP_FWHM', 'RES_MAP_EXPO', 'RES_MAP_AMP', 'RES_MAP_EFFRES',
            'RES_MAP_NBIN_ORD', 'RES_MAP_NBIN_PIX', 'RES_E2DS_AMP',
            'RES_E2DS_FWHM', 'RES_E2DS_EXPO', 'RES_S1DV_LIST', 'RES_S1DW_LIST']
    wprops.set_sources(keys, func_name)
    # -------------------------------------------------------------------------
    # return updated wprops
    return wprops


def map_res_e2ds(map_values: Dict[tuple, float], inshape: Tuple[int, int],
                 outshape: Tuple[int]) -> np.ndarray:
    """
    Take the resolution map values and expand into a image of shape outshape
    (an e2ds)

    :param map_values: dictionary, dictionary where the keys are a tuple giving
                       the position in the inshape map
    :param inshape: tuple, 1. number of in rows (y), 2. number of in cols (x)
    :param outshape: tuple, 1. number of out rows (y), 2. number of out cols (x)

    :return: numpy (2D) array: the expanded map, shape = outshape
    """
    # -------------------------------------------------------------------------
    # generate map of input parameters
    inmap = np.zeros(inshape)
    for it in range(inshape[0]):
        for jt in range(inshape[1]):
            inmap[it, jt] = map_values[(it, jt)]
    # -------------------------------------------------------------------------
    # use ndimage zoom
    outmap = zoom(inmap, np.array(outshape) / np.array(inmap.shape))
    # -------------------------------------------------------------------------
    # return the expanded map, shape = outshape
    return outmap


def res_fit_super_gauss(params: ParamDict, mapkey: Tuple[int, int],
                        i_order_bin: int, i_spatial_bin: int,
                        valid_lines: np.ndarray, all_dv: List[float],
                        all_flux: List[float], all_wave: List[float],
                        all_order: List[float],
                        map_lower_ords: dict, map_high_ords: dict,
                        map_lower_pix: dict, map_high_pix: dict
                        ) -> List[Any]:
    """Fit a super-Gaussian profile to one resolution-map spatial bin."""
    # -----------------------------------------------------------------
    # prepare all dvs and flux for fitting
    # -----------------------------------------------------------------
    # initial guess: fwhm, amp, expo
    guess = [3.5, 0.5, 2.0]
    # sort dvs and fluxes by dvs
    sort = np.argsort(all_dv)
    all_dv, all_flux = np.array(all_dv)[sort], np.array(all_flux)[sort]
    all_wave = np.array(all_wave)[sort]
    all_order = np.array(all_order)[sort]
    # mask values to only keep good values (flux is normalize)
    mask = (all_flux > -0.1) & (all_flux < 1.0)
    mask &= np.isfinite(all_flux)
    # apply mask to dv and flux
    all_dv, all_flux = all_dv[mask], all_flux[mask]
    all_wave, all_order = all_wave[mask], all_order[mask]
    # -----------------------------------------------------------------
    # fit the dvs
    # -----------------------------------------------------------------
    try:
        # attempt a first fit on the flux
        cargs = [mp.centered_super_gauss, all_dv, all_flux]
        with warnings.catch_warnings(record=True) as _:
            pcoeffs1, _ = mp.fuzzy_curve_fit(*cargs, p0=guess)
        # calculate the residuals between flux and fit
        fluxfit1 = mp.centered_super_gauss(all_dv, *pcoeffs1)
        # residuals = all_flux - fluxfit1
        # # sigma clip the residuals
        # sigclip = np.abs(residuals) < sigclipthres
        # # update the all_dv and all_flux vectors
        # all_dv, all_flux = all_dv[sigclip], all_flux[sigclip]
        # all_wave, all_order = all_wave[sigclip], all_order[sigclip]
        # # re-fit based on sigma clipped vectors
        # cargs = [mp.centered_super_gauss, all_dv, all_flux]
        # with warnings.catch_warnings(record=True) as _:
        #     pcoeffs2, _ = curve_fit(*cargs, p0=guess)
        # # calculate fit
        # fluxfit2 = mp.centered_super_gauss(all_dv, *pcoeffs2)
        # calculate resolution
        # fwhm, amp, expo = pcoeffs2
        fwhm, amp, expo = pcoeffs1
        res_eff = speed_of_light / fwhm
    except ValueError as e:
        # set values to NaN
        fwhm, amp, expo, res_eff = np.nan, np.nan, np.nan, np.nan
        # fluxfit2 = np.full_like(all_dv, np.nan)
        fluxfit1 = np.full_like(all_dv, np.nan)
        # Fit failed for order bin {0} spectral bin {1}
        wargs = [i_order_bin, i_spatial_bin, np.sum(valid_lines),
                 map_lower_ords[mapkey], map_high_ords[mapkey],
                 map_lower_pix[mapkey], map_high_pix[mapkey],
                 type(e), str(e)]
        WLOG(params, 'warning', textentry('10-017-00013', wargs),
             sublevel=4)
    except RuntimeError as e:
        # set values to NaN
        fwhm, amp, expo, res_eff = np.nan, np.nan, np.nan, np.nan
        # fluxfit2 = np.full_like(all_dv, np.nan)
        fluxfit1 = np.full_like(all_dv, np.nan)
        # Fit failed for order bin {0} spectral bin {1}
        wargs = [i_order_bin, i_spatial_bin, np.sum(valid_lines),
                 map_lower_ords[mapkey], map_high_ords[mapkey],
                 map_lower_pix[mapkey], map_high_pix[mapkey],
                 type(e), str(e)]
        WLOG(params, 'warning', textentry('10-017-00013', wargs),
             sublevel=4)
    # return outputs
    # fout = [fwhm, amp, expo, res_eff, fluxfit2, all_dv, all_flux,
    #         all_wave, all_order]
    fout = [fwhm, amp, expo, res_eff, fluxfit1, all_dv, all_flux,
            all_wave, all_order]
    return fout


def res_fit_gauss(params: ParamDict, mapkey: Tuple[int, int],
                  i_order_bin: int, i_spatial_bin: int,
                  valid_lines: np.ndarray, all_dv: List[float],
                  all_flux: List[float], all_wave: List[float],
                  all_order: List[float],
                  map_lower_ords: dict, map_high_ords: dict,
                  map_lower_pix: dict, map_high_pix: dict
                  ) -> List[Any]:
    """Fit a Gaussian profile to one resolution-map spatial bin."""
    # set function name
    # func_name = display_func('res_fit_gauss', __NAME__)
    # -----------------------------------------------------------------
    # get sigma clip
    # sigclipthres = pcheck(params, 'CAL.WAVE.HC.RESMAP_SIGCLIP', func=func_name)
    # -----------------------------------------------------------------
    # prepare all dvs and flux for fitting
    # -----------------------------------------------------------------
    # sort dvs and fluxes by dvs
    sort = np.argsort(all_dv)
    all_dv, all_flux = np.array(all_dv)[sort], np.array(all_flux)[sort]
    all_wave = np.array(all_wave)[sort]
    all_order = np.array(all_order)[sort]
    # mask values to only keep good values (flux is normalize)
    mask = (all_flux > -0.1) & (all_flux < 1.0)
    mask &= np.isfinite(all_flux)
    # apply mask to dv and flux
    all_dv, all_flux = all_dv[mask], all_flux[mask]
    all_wave, all_order = all_wave[mask], all_order[mask]
    # initial guess: amp, position, sigma, dc]
    guess = [0.5, 0.0, 3.5, 0.0]
    # -----------------------------------------------------------------
    # fit the dvs
    # -----------------------------------------------------------------
    try:
        # attempt a first fit on the flux
        cargs = [mp.gauss_function, all_dv, all_flux]
        with warnings.catch_warnings(record=True) as _:
            # noinspection PyTupleAssignmentBalance
            pcoeffs1, _ = curve_fit(*cargs, p0=guess)
        # calculate the residuals between flux and fit
        fluxfit1 = mp.gauss_function(all_dv, *pcoeffs1)
        # residuals = all_flux - fluxfit1
        # # sigma clip the residuals
        # sigclip = np.abs(residuals) < sigclipthres
        # # update the all_dv and all_flux vectors
        # all_dv, all_flux = all_dv[sigclip], all_flux[sigclip]
        # all_wave, all_order = all_wave[sigclip], all_order[sigclip]
        # # re-fit based on sigma clipped vectors
        # cargs = [mp.gauss_function, all_dv, all_flux]
        # with warnings.catch_warnings(record=True) as _:
        #     pcoeffs2, _ = curve_fit(*cargs, p0=guess)
        # # calculate fit
        # fluxfit2 = mp.gauss_function(all_dv, *pcoeffs2)
        # calculate resolution
        # amp, _, sigma, _ = pcoeffs2
        amp, _, sigma, _ = pcoeffs1
        fwhm = sigma * np.sqrt(2 * np.log(2)) * 2
        res_eff = speed_of_light / fwhm
    except ValueError as e:
        # set values to NaN
        fwhm, amp, expo, res_eff = np.nan, np.nan, np.nan, np.nan
        # fluxfit2 = np.full_like(all_dv, np.nan)
        fluxfit1 = np.full_like(all_dv, np.nan)
        # Fit failed for order bin {0} spectral bin {1}
        wargs = [i_order_bin, i_spatial_bin, np.sum(valid_lines),
                 map_lower_ords[mapkey], map_high_ords[mapkey],
                 map_lower_pix[mapkey], map_high_pix[mapkey],
                 type(e), str(e)]
        WLOG(params, 'warning', textentry('10-017-00013', wargs),
             sublevel=4)
    except RuntimeError as e:
        # set values to NaN
        fwhm, amp, expo, res_eff = np.nan, np.nan, np.nan, np.nan
        # fluxfit2 = np.full_like(all_dv, np.nan)
        fluxfit1 = np.full_like(all_dv, np.nan)
        # Fit failed for order bin {0} spectral bin {1}
        wargs = [i_order_bin, i_spatial_bin, np.sum(valid_lines),
                 map_lower_ords[mapkey], map_high_ords[mapkey],
                 map_lower_pix[mapkey], map_high_pix[mapkey],
                 type(e), str(e)]
        WLOG(params, 'warning', textentry('10-017-00013', wargs),
             sublevel=4)
    # return outputs
    # fout = [fwhm, amp, 2.0, res_eff, fluxfit2, all_dv, all_flux,
    #         all_wave, all_order]
    fout = [fwhm, amp, 2.0, res_eff, fluxfit1, all_dv, all_flux,
            all_wave, all_order]
    return fout


def get_echelle_orders(params: ParamDict, wprops: ParamDict) -> ParamDict:
    """
    Get the Echelle orders for a wave map

    :param params: ParamDict, the parameter dictionary of constants
    :param wprops: ParamDict, the wave properties parameter dictionary

    :return: ParamDict, the updated wprops
    """
    # set function name
    func_name = display_func('get_echelle_orders', __NAME__)
    # -------------------------------------------------------------------------
    # get wave map from wprops
    wavemap = wprops['WAVEMAP']
    # get the central wavelength of each order
    central_waveval = wavemap[:, wavemap.shape[1] // 2]
    # -------------------------------------------------------------------------
    # echelle orders lambda / delta lambda
    echelle_orders = (central_waveval[1:] / np.diff(central_waveval)) - 1
    # are slightly off integers due to non-perfect wave solution
    echelle_orders = np.round(echelle_orders).astype(int)
    # correction for "weird" orders
    sign = mp.median(np.sign(np.gradient(echelle_orders)))
    # get the deviation
    dev = sign * np.arange(len(echelle_orders))
    # recalculate the echelle orders using the median (assuming most orders
    #   are good)
    echelle_orders = mp.median(echelle_orders - dev) + dev
    # are slightly off integers due to non-perfect wave solution
    echelle_orders = np.round(echelle_orders).astype(int)
    # -------------------------------------------------------------------------
    # need to add the first order
    diff = np.mean(np.diff(echelle_orders))
    echelle_orders = np.append(echelle_orders[0] - diff, echelle_orders)
    # are slightly off integers due to non-perfect wave solution
    echelle_orders = np.round(echelle_orders).astype(int)
    # -------------------------------------------------------------------------
    # sanity check that we have the correct number of orders
    if len(echelle_orders) != wavemap.shape[0]:
        # log error:  Number of Echelle orders (={0}) must be the same as
        #             number of orders (={1}) \n\t Function = {2}
        eargs = [len(echelle_orders), wavemap.shape[0], func_name]
        raise AperoCodedException(params, '00-017-00013', targs=eargs)
    # -------------------------------------------------------------------------
    # add back to wprops
    wprops['EORDERS'] = echelle_orders.astype(int)
    wprops.set_source('EORDERS', func_name)
    return wprops


def wave_meas_diff(params: ParamDict, ref_fiber: str,
                   wprops_all: Dict[str, ParamDict],
                   rvs_all: Dict[str, ParamDict]) -> Dict[str, ParamDict]:
    """
    Work out the difference in wave measured as a dv (in m/s)

    :param params:
    :param ref_fiber:
    :param wprops_all:
    :param rvs_all:
    :return:
    """
    # set function name
    func_name = display_func('wave_meas_diff', __NAME__)
    # get the reference fiber wave properties
    ref_wprops = wprops_all[ref_fiber]
    # get wave meas for fplines
    ref_wmeas = np.array(ref_wprops['FPLINES']['WAVE_MEAS'])
    ref_peakn = np.array(ref_wprops['FPLINES']['PEAK_NUMBER'])
    ref_orders = np.array(ref_wprops['FPLINES']['ORDER'])
    # loop around each fiber
    for fiber in rvs_all:
        # choose which wprops to use
        wprops = wprops_all[fiber]
        # deal with reference fiber
        if fiber == ref_fiber:
            # dv of reference fiber is zero by definition
            wm_dv = 0.0
        else:
            # get wave meas for fplines
            wmeas = np.array(wprops['FPLINES']['WAVE_MEAS'])
            peakn = np.array(wprops['FPLINES']['PEAK_NUMBER'])
            orders = np.array(wprops['FPLINES']['ORDER'])
            # -----------------------------------------------------------------
            # deal with matching lines
            #    assumes 1. they are sorted by peakn 2. there are no duplicates
            mask1, mask2 = match_fplines(params, ref_orders, ref_peakn,
                                         orders, peakn)
            # -----------------------------------------------------------------
            # get dv for wave meas between reference fiber and this fiber
            wratio = mp.nanmedian(ref_wmeas[mask1] / wmeas[mask2])
            # wave meas dv in m/s
            wm_dv = (1 - wratio) * speed_of_light_ms
            # -----------------------------------------------------------------
            # print dv measurement: DV({0} - {1}): {2:.3f} m/s'
            margs = [ref_fiber, fiber, wm_dv]
            # log: DV({0} - {1}): {2:.4f} m/s
            WLOG(params, 'info', textentry('40-017-00067', args=margs))
        # ---------------------------------------------------------------------
        # add to rv props
        rvs_all[fiber].set('WM_DV', value=wm_dv, source=func_name)
    # return all rv props
    return rvs_all


def match_fplines(params: ParamDict, orders1: np.ndarray, peakn1: np.ndarray,
                  orders2: np.ndarray, peakn2: np.ndarray
                  ) -> Tuple[np.ndarray, np.ndarray]:
    """
    Match two sets of peak numbers based on the peak numbers in two fibers

    :param params: ParamDict, the parameter dictionary of constants
    :param orders1: np.ndarray - which order each fp line belongs to in fiber 1
    :param peakn1: np.ndarray - the peak number of each fp line in fiber 1
    :param orders2: np.ndarray - which order each fp line belongs to in fiber 2
    :param peakn2: np.ndarray - the peak number of each fp line in fiber 2

    :return: tuple, 1. the
    """
    mask1 = []
    mask2 = []
    # loop around all peak numbers
    for it in range(len(peakn1)):
        # get the peak number and order
        i_peak = peakn1[it]
        i_order = orders1[it]
        # find all matches
        good = np.where((peakn2 == i_peak) & (orders2 == i_order))[0]
        # if we have no matches, continue
        if len(good) == 0:
            continue
        # if we have multiple matches, raise an error
        if len(good) > 1:
            # TODO: Add to language database
            emsg = 'Multiple matches found for peak {0} in '
            emsg += 'order {1} in fiber 2'
            eargs = [i_peak, i_order]
            raise AperoCodedException(params, message=emsg.format(*eargs),
                                      targs=eargs)
        # append to masks
        mask1.append(it)
        mask2.append(good[0])
    # return masks as numpy arrays
    return np.array(mask1), np.array(mask2)


# =============================================================================
# Define writing functions
# =============================================================================
def wave_quality_control(params: ParamDict, solutions: Dict[str, ParamDict],
                         rvprops: Dict[str, ParamDict]) -> List[list]:
    """
    Quality control for the wave solutions (all fibers)

    :param params: ParamDict, parameter dictionary of constants
    :param solutions: list of ParamDicts, wave properties for each fiber
    :param rvprops: list of ParamDicts, rv properties for each fiber

    :return: list of lists - the quality control lists (qc_names,
             qc_values, qc_logic, qc_pass)
    """
    # set function name
    func_name = display_func('wave_quality_control', __NAME__)
    # get parameters from params / inputs
    ref_fiber = pcheck(params, 'CAL.WAVE.GEN.REF_FIBER', func=func_name)
    rv_thres = pcheck(params, 'CAL.WAVE.CCF.RV_THRES_QC', func=func_name)
    # get the fiber types from a list parameter (or from inputs)
    fiber_types = drs_image.get_fiber_types(params)
    # --------------------------------------------------------------
    # set passed variable and fail message list
    fail_msg = []
    qc_names, qc_values, qc_logic, qc_pass = [], [], [], []
    # --------------------------------------------------------------
    # check the difference between consecutive orders is always positive
    # get the differences
    # --------------------------------------------------------------
    # loop around fibers
    for fiber in fiber_types:
        wprops = solutions[fiber]
        # --------------------------------------------------------------------
        # y-direction (across orders)
        # --------------------------------------------------------------------
        # get wave difference
        wave_diff = wprops['WAVEMAP'][1:] - wprops['WAVEMAP'][:-1]
        if mp.nanmin(wave_diff) < 0:
            # text: Negative wavelength difference between orders
            fail_msg.append(textentry('40-017-00030'))
            qc_pass.append(0)
        else:
            qc_pass.append(1)
        # add to qc header lists
        qc_values.append(mp.nanmin(wave_diff))
        qc_names.append('MIN YWAVE DIFF {0}'.format(fiber))
        qc_logic.append('MIN YWAVE DIFF {0} < 0'.format(fiber))
        # --------------------------------------------------------------------
        # x-direction (along orders)
        # --------------------------------------------------------------------
        # get wave difference
        wave_diff = wprops['WAVEMAP'][:, 1:] - wprops['WAVEMAP'][:, :-1]
        if mp.nanmin(wave_diff) < 0:
            # text: Negative wavelength difference across orders
            fail_msg.append(textentry('40-017-00055'))
            qc_pass.append(0)
        else:
            qc_pass.append(1)
        # add to qc header lists
        qc_values.append(mp.nanmin(wave_diff))
        qc_names.append('MIN XWAVE DIFF {0}'.format(fiber))
        qc_logic.append('MIN XWAVE DIFF {0} < 0'.format(fiber))

    # --------------------------------------------------------------
    # rv quality controls between fibers from fplines file
    # --------------------------------------------------------------
    for fiber in fiber_types:
        # do not compare reference to reference
        if fiber == ref_fiber:
            continue
        # get wave measured rv difference in wave meas
        rvdiff = rvprops[fiber]['WM_DV']
        # add to qc header lists
        qc_values.append(rvdiff)
        qc_names.append('DV[{0} - {1}]'.format(ref_fiber, fiber))
        qargs = [ref_fiber, fiber, rv_thres]
        qc_logic.append('abs(DV[{0} - {1}]) > {2} m/s'.format(*qargs))
        # deal with rv threshold
        if np.abs(rvdiff) > rv_thres:
            qc_pass.append(0)
            fail_msg.append('abs(DV[{0} - {1}]) > {2} m/s'.format(*qargs))
        else:
            qc_pass.append(1)

    # --------------------------------------------------------------
    # rv quality controls between fibers (from ccf)
    # --------------------------------------------------------------
    # get reference RV [km/s] --> [m/s]
    ref_rvs = rvprops[ref_fiber]['CCF_FIT_COEFFS'][:, 1] * 1000

    # get the fiber types from a list parameter (or from inputs)
    fiber_types = drs_image.get_fiber_types(params)
    # loop around fibers
    for fiber in fiber_types:
        # do not compare reference to reference
        if fiber == ref_fiber:
            continue
        # get rv for this fiber [km/s] --> [m/s]
        fiber_rvs = rvprops[fiber]['CCF_FIT_COEFFS'][:, 1] * 1000
        # get the differences for each order
        rvdiff = ref_rvs - fiber_rvs
        # get the median difference
        meddiff = mp.nanmedian(rvdiff)
        # deal with rv threshold
        # TODO: REMOVE EA BAD BAD BAD - we don't know why the CCF limit is not
        #       working
        if np.abs(meddiff) > 10 * rv_thres:
            qc_pass.append(0)
        else:
            qc_pass.append(1)
        # add to qc header lists
        qc_values.append(meddiff)
        qc_names.append('CCFRV[{0}] - CCFRV[{1}]'.format(ref_fiber, fiber))
        qargs = [ref_fiber, fiber, rv_thres]
        qc_logic.append('abs(CCFRV[{0}] - CCFRV[{1}]) > {2} m/s'.format(*qargs))
        # print to screen
        pargs = [ref_fiber, fiber, meddiff]
        # as a warning if QC fails
        if qc_pass[-1] == 0:
            # warning: CCFRV[{0} ]- CCFRV[{1}] : {2:.4f} m/s
            WLOG(params, 'warning', textentry('40-017-00068', args=pargs),
                 sublevel=6)
        else:
            # log: CCFRV[{0} ]- CCFRV[{1}] : {2:.4f} m/s
            WLOG(params, 'info', textentry('40-017-00068', args=pargs))

    # --------------------------------------------------------------
    # finally log the failed messages and set QC = 1 if we pass the
    #     quality control QC = 0 if we fail quality control
    if np.sum(qc_pass) == len(qc_pass):
        # log: QUALITY CONTROL SUCCESSFUL - Well Done -
        WLOG(params, 'info', textentry('40-005-10001'))
    else:
        for farg in fail_msg:
            # text: QUALITY CONTROL FAILED:
            WLOG(params, 'warning', textentry('40-005-10002') + farg,
                 sublevel=6)
    # store in qc_params
    qc_params = [qc_names, qc_values, qc_logic, qc_pass]
    # return qc_params
    return qc_params


def write_wavesol(params: ParamDict, recipe: DrsRecipe, fiber: str,
                  wprops: ParamDict, hcfile: DrsFitsFile,
                  fpfile: DrsFitsFile, combine: bool,
                  rawhcfiles: List[str], rawfpfiles: List[str],
                  qc_params: List[list], ref: bool = False) -> DrsFitsFile:
    """
    Write the wave solution to file (adding headers where needed)

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe instance, the recipe calling this function
    :param fiber: str, the fiber for this wave solution
    :param wprops: ParamDict, the wave properties for this fiber
    :param hcfile: DrsFitsFile, the input e2ds HC file instance
    :param fpfile: DrsFitsFile, the input e2ds FP file instance
    :param combine: bool, if True, e2ds inputs were combined
    :param rawhcfiles: list of strings, the raw input HC pp files
    :param rawfpfiles: list of strings, the raw input FP pp files
    :param qc_params: list of lists the quality control parameters
    :param ref: bool, if True we write a reference wave solution

    :return: DrsFitsFile, the wave solution instance
    """
    # ------------------------------------------------------------------
    # get copy of instance of wave file (WAVE_HCMAP)
    if ref:
        wavefile = recipe.outputs['WAVESOL_REF'].newcopy(params=params,
                                                         fiber=fiber)
    else:
        wavefile = recipe.outputs['WAVEMAP_NIGHT'].newcopy(params=params,
                                                           fiber=fiber)
    # construct the filename from file instance
    wavefile.construct_filename(infile=fpfile)
    # set some wave keys as "SELF" (i.e. from this wave solution)
    wprops['WAVEFILE'] = wavefile.basename
    sargs = [recipe.name, params['DRS.VERSION']]
    wprops['WAVESOURCE'] = '{0} [{1}]'.format(*sargs)
    wprops['WFP_FILE'] = wavefile.basename
    # ------------------------------------------------------------------
    # Make wave table
    # ------------------------------------------------------------------
    # get number of orders
    nbo = wprops['WAVEMAP'].shape[0]
    # add order column
    wave_cols = ['ORDER', 'ECHELLE_ORDER']
    wave_vals = [np.arange(nbo), wprops['EORDERS']]

    # add wave centers
    cent_x = wprops['WAVEMAP'].shape[1] // 2
    wave_cols.append('WAVE_CENT_X')
    wave_vals.append(wprops['WAVEMAP'][:, cent_x])
    # add min wave and max wave
    wave_cols.append('WAVE_MIN')
    wave_vals.append(mp.nanmin(wprops['WAVEMAP'], axis=1))
    wave_cols.append('WAVE_MAX')
    wave_vals.append(mp.nanmax(wprops['WAVEMAP'], axis=1))

    # convert to table
    wave_table = drs_table.make_table(columns=wave_cols, values=wave_vals)
    # ------------------------------------------------------------------
    # copy original keys from fp file
    wavefile.copy_original_keys(fpfile)
    # add core values (that should be in all headers)
    wavefile.add_core_hkeys(params)
    # add fiber
    wavefile.add_hkey('KW_FIBER', value=fiber)
    # ------------------------------------------------------------------
    # set input header keys
    # ------------------------------------------------------------------
    # add input hc files (and deal with combining or not combining)
    if combine:
        hfiles1 = rawhcfiles
    else:
        hfiles1 = [hcfile.basename]
    wavefile.add_hkey_1d('KW_INFILE1', values=hfiles1, dim1name='file')
    # add input fp files (and deal with combining or not combining)
    if combine:
        hfiles2 = rawfpfiles
    else:
        hfiles2 = [fpfile.basename]
    wavefile.add_hkey_1d('KW_INFILE2', values=hfiles2, dim1name='file')
    # add infiles to outfile
    wavefile.infiles = list(hfiles1) + list(hfiles2)
    # ------------------------------------------------------------------
    # add the order num, fit degree and fit coefficients etc
    wavefile = add_wave_keys(wavefile, wprops)
    # ------------------------------------------------------------------
    # add mean status keys
    wavefile.add_hkey('KW_FP_VAC_PRESS_MEAN',
                      value=fpfile.header[params['KW_FP_VAC_PRESS'][0]])
    wavefile.add_hkey('KW_FP_HEATER_POWER_MEAN',
                      value=fpfile.header[params['KW_FP_HEATER_POWER'][0]])
    wavefile.add_hkey('KW_FP_TEMP_INT_MEAN',
                      value=fpfile.header[params['KW_FP_TEMP_INT'][0]])
    wavefile.add_hkey('KW_FP_TEMP_EXT_MEAN',
                      value=fpfile.header[params['KW_FP_TEMP_EXT'][0]])
    # ------------------------------------------------------------------
    # add qc parameters
    wavefile.add_qckeys(qc_params)
    # copy data
    wavefile.data = wprops['WAVEMAP']
    # ------------------------------------------------------------------
    # log that we are saving rotated image
    wargs = [fiber, wavefile.filename]
    # log: Saving wave solution for fiber {0} (FP) file: {1}
    WLOG(params, '', textentry('40-017-00037', args=wargs))
    # define multi lists
    data_list = [wave_table]
    datatype_list = ['table']
    name_list = ['WAVE_TABLE']
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=wavefile)]
        name_list += ['PARAM_TABLE']
        datatype_list += ['table']
    # write image to file
    wavefile.write_multi(data_list=data_list, name_list=name_list,
                         datatype_list=datatype_list,
                         block_kind=recipe.out_block_str,
                         runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(wavefile)
    # ------------------------------------------------------------------
    # return wavefile
    return wavefile


def add_wave_keys(infile: DrsFitsFile, props: ParamDict) -> DrsFitsFile:
    """
    Add wave keys to wave solution

    :param infile: DrsFitsFile, the wave file to write keys to
    :param props: ParamDict, the parameter dictionary of wave data

    :return: DrsFitsFile, the updated wave file instance
    """
    # set function name
    # _ = display_func('add_wave_keys', __NAME__)
    # add wave parameters
    infile.add_hkey('KW_WAVEFILE', value=props['WAVEFILE'])
    infile.add_hkey('KW_WAVETIME', value=props['WAVETIME'])
    infile.add_hkey('KW_WAVEPATH', value=props['WAVEPATH'])
    infile.add_hkey('KW_WAVESOURCE', value=props['WAVESOURCE'])
    infile.add_hkey('KW_WAVEPATH', value=props['WAVEPATH'])
    infile.add_hkey('KW_WAVE_NBO', value=props['NBO'])
    infile.add_hkey('KW_WAVE_DEG', value=props['DEG'])
    # add echelle order conversions
    infile.add_hkey_1d('KW_WAVE_ECHELLE', values=props['EORDERS'],
                       dim1name='order')
    # add wave fp parameters
    infile.add_hkey('KW_WFP_FILE', value=props['WFP_FILE'])
    infile.add_hkey('KW_WFP_DRIFT', value=props['WFP_DRIFT'])
    infile.add_hkey('KW_WFP_FWHM', value=props['WFP_FWHM'])
    infile.add_hkey('KW_WFP_CONTRAST', value=props['WFP_CONTRAST'])
    infile.add_hkey('KW_WFP_MASK', value=props['WFP_MASK'])
    # WFP_LINES should be a list of ints or None or 'None'
    #     (deal with it either way)
    if props['WFP_LINES'] is None:
        infile.add_hkey('KW_WFP_LINES', None)
    elif isinstance(props['WFP_LINES'], str):
        infile.add_hkey('KW_WFP_LINES', value=props['WFP_LINES'])
    else:
        infile.add_hkey('KW_WFP_LINES', value=mp.nansum(props['WFP_LINES']))
    infile.add_hkey('KW_WFP_TARG_RV', value=props['WFP_TARG_RV'])
    infile.add_hkey('KW_WFP_WIDTH', value=props['WFP_WIDTH'])
    infile.add_hkey('KW_WFP_STEP', value=props['WFP_STEP'])
    # add some other wave keys
    infile.add_hkey_1d('KW_CAVITY_WIDTH', values=props['CAVITY'],
                       dim1name='coeffs')
    infile.add_hkey('KW_CAVITY_DEG', value=props['CAVITY_DEG'])
    infile.add_hkey('KW_CAV_PEDESTAL', value=props['CAVITY_PEDESTAL'])
    infile.add_hkey_1d('KW_WAVE_MEANHC', values=props['SLOPE_HC_VEL'])
    infile.add_hkey_1d('KW_WAVE_EMEANHC', values=props['ERR_HC_VEL'])
    infile.add_hkey('KW_WAVE_POLYT', value=props['WAVE_POLY_TYPE'])
    # add the slinky key (if it exists)
    infile.add_hkey('KW_SLINKY_EW', value=props.get('SLINKY_EW', np.nan))
    # return infile
    return infile


def add_wave_keys_hdr(params: ParamDict, header: drs_fits.Header,
                      props: ParamDict) -> drs_fits.Header:
    """
    Add wave keys to header - this should only be used when add_wave_keys
    cannot be used (i.e. updating additional extensions headers

    :param params: ParamDict, the parameter dictionary of constants
    :param header: drs_fits.Header - fits header
    :param props:  ParamDict, the parameter dictionary of wave data

    :return:
    """
    # generate a fake infile
    infile = drs_file.DrsFitsFile('toto', params=params)
    # update wave keys in fake infile (using add_wave_keys)
    infile = add_wave_keys(infile, props)
    # push hdict keys into input header
    for key in infile.hdict:
        # deal with no header
        if header is None:
            continue
        # only update keys - do not add them
        if key not in header:
            continue
        # get value
        value = infile.hdict[key]
        # deaL with nans
        if value in [np.nan]:
            value = 'NAN'
        # update key
        header[key] = value
    # return updated header
    return header


def write_wave_lines(params: ParamDict, recipe: DrsRecipe,
                     hce2ds: DrsFitsFile, fpe2ds: DrsFitsFile,
                     wavefile: DrsFitsFile, hclines: Table,
                     fplines: Table, fiber: str, ref: bool = False,
                     # TODO: REMOVE LATER
                     file_kind: Union[str, None] = None
                     ) -> Tuple[DrsFitsFile, DrsFitsFile]:
    """
    Write the HC and FP lines table to file

    :param params: ParamDict, the parameter dictionary of constants
    :param recipe: DrsRecipe instance, the recipe that called this function
    :param hce2ds: DrsFitsFile, the HC input e2ds file instance
    :param fpe2ds: DrsFitsFile, the FP input e2ds file instnace
    :param wavefile: DrsFitsFile, the wave solution file instance
    :param hclines: Table
    :param fplines: Table
    :param fiber: str, the fiber that we are processing
    :param ref: bool, if this is a reference recipe
    :param file_kind: str temp file naming override (remove later)

    :return: None - writes to file
    """
    # set function name
    # _ = display_func('write_wave_lines', __NAME__)
    # ------------------------------------------------------------------
    # write hc lines
    # ------------------------------------------------------------------
    # get copy of instance of wave file (WAVE_HCMAP)
    if ref:
        hcfile = recipe.outputs['WAVEM_HCLIST'].newcopy(params=params,
                                                        fiber=fiber)
    else:
        hcfile = recipe.outputs['WAVE_HCLIST'].newcopy(params=params,
                                                       fiber=fiber)
    # construct the filename from file instance
    hcfile.construct_filename(infile=hce2ds)
    # ------------------------------------------------------------------
    # copy keys from hcwavefile
    hcfile.copy_hdict(wavefile)
    hcfile.copy_header(wavefile)
    # set infile
    hcfile.infiles = list(wavefile.infiles)
    # set output key
    hcfile.add_hkey('KW_OUTPUT', value=hcfile.name)
    # set data
    hcfile.data = hclines
    hcfile.datatype = 'table'
    # ------------------------------------------------------------------
    # TODO: remove later
    if file_kind is not None:
        path = hcfile.filename.split(hcfile.basename)[0]
        hcfile.basename = '{0}_{1}'.format(file_kind, hcfile.basename)
        hcfile.filename = os.path.join(path, hcfile.basename)
    # log that we are saving rotated image
    wargs = [fiber, hcfile.filename]
    # log: Saving {0} line file: {1}
    WLOG(params, '', textentry('40-017-00039', args=wargs))
    # define multi lists
    data_list, name_list = [], []
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=hcfile)]
        name_list += ['PARAM_TABLE']
    # write image to file
    hcfile.write_multi(data_list=data_list, name_list=name_list,
                       block_kind=recipe.out_block_str,
                       runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(hcfile)
    # ------------------------------------------------------------------
    # write fp lines
    # ------------------------------------------------------------------
    # get copy of instance of wave file (WAVE_HCMAP)
    if ref:
        fpfile = recipe.outputs['WAVEM_FPLIST'].newcopy(params=params,
                                                        fiber=fiber)
    else:
        fpfile = recipe.outputs['WAVE_FPLIST'].newcopy(params=params,
                                                       fiber=fiber)
    # construct the filename from file instance
    fpfile.construct_filename(infile=fpe2ds)
    # ------------------------------------------------------------------
    # copy keys from hcwavefile
    fpfile.copy_hdict(wavefile)
    fpfile.copy_header(wavefile)
    # set infile
    fpfile.infiles = list(wavefile.infiles)
    # set output key
    fpfile.add_hkey('KW_OUTPUT', value=fpfile.name)
    # set data
    fpfile.data = fplines
    fpfile.datatype = 'table'
    # ------------------------------------------------------------------
    # TODO: remove later
    if file_kind is not None:
        path = fpfile.filename.split(fpfile.basename)[0]
        fpfile.basename = '{0}_{1}'.format(file_kind, fpfile.basename)
        fpfile.filename = os.path.join(path, fpfile.basename)
    # log that we are saving rotated image
    wargs = [fiber, fpfile.filename]
    # log: Saving {0} line file: {1}
    WLOG(params, '', textentry('40-017-00039', args=wargs))
    # define multi lists
    data_list, name_list = [], []
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=fpfile)]
        name_list += ['PARAM_TABLE']
    # write image to file
    fpfile.write_multi(data_list=data_list, name_list=name_list,
                       block_kind=recipe.out_block_str,
                       runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(fpfile)
    # ------------------------------------------------------------------
    # return hc  and fp line files
    return hcfile, fpfile


def write_fplines(params: ParamDict, recipe: DrsRecipe, rfpl: Table,
                  infile: DrsFitsFile, hfile: DrsFitsFile,
                  fiber: str, out_kind: Union[str, None] = None) -> None:
    """
    Write the FP lines to file - this is used outside the wave code
    i.e. in the extraction process

    :param params: ParamDict, the parameter dictionary of constants
    :param recipe: DrsRecipe instance, the recipe that called this function
    :param rfpl: astropy.table.Table, the input FP lines table
    :param infile: DrsFitsFile, the drs fits file instance to base the
                   output file instance on
    :param hfile: DrsFitsFile, the drs fits file instance to copy the header
                  from
    :param fiber: str, the fiber the FP lines is associated with
    :param out_kind: str or None, if set this is the output kind (i.e. one of
                     the keys defined in recipe.outputs) which points to a
                     drs fits file for output (if None uses WAVE_FPLIST)

    :return: None, writes to file
    """
    # deal with no kind set
    if out_kind is None:
        out_kind = 'WAVE_FPLIST'
    # get copy of instance of wave file (WAVE_HCMAP)
    fplfile = recipe.outputs[out_kind].newcopy(params=params, fiber=fiber)
    # construct the filename from file instance
    fplfile.construct_filename(infile=infile)
    # ------------------------------------------------------------------
    # copy keys from hfile
    fplfile.copy_hdict(hfile)
    # set output key
    fplfile.add_hkey('KW_OUTPUT', value=fplfile.name)
    # set data
    fplfile.data = rfpl
    fplfile.datatype = 'table'
    # ------------------------------------------------------------------
    # log that we are saving rotated image
    wargs = [fiber, fplfile.filename]
    # log: Saving {0} line file: {1}
    WLOG(params, '', textentry('40-017-00039', args=wargs))
    # define multi lists
    data_list, name_list = [], []
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=fplfile)]
        name_list += ['PARAM_TABLE']
    # write image to file
    fplfile.write_multi(data_list=data_list, name_list=name_list,
                        block_kind=recipe.out_block_str,
                        runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(fplfile)


def write_cavity_file(params: ParamDict, recipe: DrsRecipe,
                      fpe2ds: DrsFitsFile, wavefile: DrsFitsFile,
                      cavity: np.ndarray, cavity_pedestal: float,
                      fiber: str) -> DrsFitsFile:
    """
    Write the cavity file to disk

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe, the recipe that called this function
    :param fpe2ds: DrsFitsFile, the FP e2ds fits file instance
    :param wavefile: DrsFitsFile, the wave solution file instance
    :param cavity: np.array, the cavity solution to save to file
    :param cavity_pedestal: float, the zero point cavity (to be added on
                            when using the cavity width)
    :param fiber: str, the fiber for which the cavity file was generated from

    :return: DrsFitsFile, the cavity file instance
    """
    # set function name
    # _ = display_func('write_cavity_file', __NAME__)
    # ------------------------------------------------------------------
    # write hc lines
    # ------------------------------------------------------------------
    # get copy of instance of wave file (WAVE_HCMAP)
    cavfile = recipe.outputs['WAVEREF_CAVITY'].newcopy(params=params)
    # construct the filename from file instance
    cavfile.construct_filename(infile=fpe2ds, fiber=fiber)
    # ------------------------------------------------------------------
    # copy keys from hcwavefile
    cavfile.copy_header(wavefile)
    cavfile.copy_hdict(wavefile)
    # set infile
    cavfile.infiles = list(wavefile.infiles)
    # set output key
    cavfile.add_hkey('KW_OUTPUT', value=cavfile.name)
    cavfile.add_hkey('KW_FIBER', value=fiber)
    cavfile.add_hkey('KW_CAV_PEDESTAL', value=cavity_pedestal)
    # set data
    cavfile.data = cavity
    cavfile.datatype = 'image'
    # ------------------------------------------------------------------
    # log that we are saving rotated image
    wargs = [cavfile.filename]
    # log: Saving wave cavity file: {0}
    WLOG(params, '', textentry('40-017-00054', args=wargs))
    # define multi lists
    data_list, name_list = [], []
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=cavfile)]
        name_list += ['PARAM_TABLE']
    # write image to file
    cavfile.write_multi(data_list=data_list, name_list=name_list,
                        block_kind=recipe.out_block_str,
                        runstring=recipe.runstring)
    # add to output files (for indexing)
    recipe.add_output_file(cavfile)
    # ------------------------------------------------------------------
    # return hc  and fp line files
    return cavfile


def write_resolution_map(params: ParamDict, recipe: DrsRecipe,
                         fpe2ds: DrsFitsFile, fiber: str,
                         wavefile: DrsFitsFile, wprops: ParamDict
                         ) -> DrsFitsFile:
    """Write and register the fitted wavelength resolution map.

    Parameters
    ----------
    params : ParamDict
        APERO constants controlling output headers and writing.
    recipe : DrsRecipe
        Calling recipe providing output definitions and registration.
    fpe2ds : DrsFitsFile
        FP extracted file used to derive output naming and headers.
    fiber : str
        Fiber associated with the resolution map.
    wavefile : DrsFitsFile
        Wavelength solution file whose metadata is copied to the output.
    wprops : ParamDict
        Resolution-map products accessed through their established keys.

    Returns
    -------
    DrsFitsFile
        The written resolution-map file instance.
    """
    # set function name
    # _ = display_func('write_cavity_file', __NAME__)

    # get maps from wprops
    map_dvs = wprops['RES_MAP_DVS']
    map_fluxes = wprops['RES_MAP_LINES']
    map_waves = wprops['RES_MAP_WAVES']
    map_orders = wprops['RES_MAP_ORDERS']
    map_fits = wprops['RES_MAP_FITS']
    map_lower_ords = wprops['RES_MAP_LOW_ORD']
    map_high_ords = wprops['RES_MAP_HIGH_ORD']
    map_lower_pix = wprops['RES_MAP_LOW_PIX']
    map_high_pix = wprops['RES_MAP_HIGH_PIX']
    map_fwhm = wprops['RES_MAP_FWHM']
    map_expo = wprops['RES_MAP_EXPO']
    map_amp = wprops['RES_MAP_AMP']
    map_res_eff = wprops['RES_MAP_EFFRES']
    n_order_bin = wprops['RES_MAP_NBIN_ORD']
    n_spatial_bin = wprops['RES_MAP_NBIN_PIX']
    nbo = wprops['RES_NBO']
    nbpix = wprops['RES_NBPIX']

    # ------------------------------------------------------------------
    # Make stats table
    # ------------------------------------------------------------------
    # set columns for stats table
    columns = ['ORDER_START', 'ORDER_END', 'PIX_START', 'PIX_END',
               'FWHM', 'AMP', 'EXPO', 'RESOLUTION']
    # push dictionaries into lists
    values = [list(map_lower_ords.values()),
              list(map_high_ords.values()),
              list(map_lower_pix.values()),
              list(map_high_pix.values()),
              list(map_fwhm.values()),
              list(map_amp.values()),
              list(map_expo.values()),
              list(map_res_eff.values())]
    stat_table = drs_table.make_table(columns, values)
    # ------------------------------------------------------------------
    # Make sector tables (DV, FLUX, FIT FLUX)
    # ------------------------------------------------------------------
    tables, table_names, table_headers = [], [], []
    # loop around keys
    for key in map_dvs:
        # set columns
        columns = ['DV', 'FLUX', 'FITFLUX', 'WAVE', 'ORDER']
        # push vectors into values
        values = [np.array(map_dvs[key]), np.array(map_fluxes[key]),
                  np.array(map_fits[key]), np.array(map_waves[key]),
                  np.array(map_orders[key])]
        # make the tables
        tables.append(drs_table.make_table(columns, values))
        # get properties for this sector
        ordlow, ordhigh = map_lower_ords[key], map_high_ords[key]
        pixlow, pixhigh = map_lower_pix[key], map_high_pix[key]
        fwhm, amp = map_fwhm[key], map_amp[key]
        expo, res_eff = map_expo[key], map_res_eff[key]
        # generate name
        name = 'Ord{0}_{1}_Pix{2}_{3}'.format(ordlow, ordhigh, pixlow, pixhigh)
        table_names.append(name)
        # header
        header = drs_fits.Header()
        # add nbo and nbpix
        header = res_map_hdr(params, header, 'KW_RESMAP_NBO', value=nbo)
        header = res_map_hdr(params, header, 'KW_RESMAP_NBPIX', value=nbpix)
        # add the bin position in order direction
        header = res_map_hdr(params, header, 'KW_RESMAP_BINORD', key[0])
        header = res_map_hdr(params, header, 'KW_RESMAP_NBINORD', n_order_bin)
        # add the bin position in spatial direction
        header = res_map_hdr(params, header, 'KW_RESMAP_BINPIX', key[1])
        header = res_map_hdr(params, header, 'KW_RESMAP_NBINPIX', n_spatial_bin)
        # add order low
        header = res_map_hdr(params, header, 'KW_RES_MAP_ORDLOW', ordlow)
        # add order high
        header = res_map_hdr(params, header, 'KW_RES_MAP_ORDHIGH', ordhigh)
        # add pix low
        header = res_map_hdr(params, header, 'KW_RES_MAP_PIXLOW', pixlow)
        # add pix high
        header = res_map_hdr(params, header, 'KW_RES_MAP_PIXHIGH', pixhigh)
        # add fwhm
        header = res_map_hdr(params, header, 'KW_RES_MAP_FWHM', fwhm)
        # add amp
        header = res_map_hdr(params, header, 'KW_RES_MAP_AMP', amp)
        # add expo
        header = res_map_hdr(params, header, 'KW_RES_MAP_EXPO', expo)
        # add effective resolution
        header = res_map_hdr(params, header, 'KW_RES_MAP_RESEFF', res_eff)
        # add the headers
        table_headers.append(header)
    # ------------------------------------------------------------------
    # write resolution map
    # ------------------------------------------------------------------
    # create s1d tables from s1d props
    s1dvtable = res_s1d_table(wprops['RES_S1DV_LIST'])
    s1dwtable = res_s1d_table(wprops['RES_S1DW_LIST'])
    # ------------------------------------------------------------------
    # get copy of instance of wave file (WAVE_HCMAP)
    resfile = recipe.outputs['WAVEM_RES'].newcopy(params=params,
                                                  fiber=fiber)
    # construct the filename from file instance
    resfile.construct_filename(infile=fpe2ds)
    # ------------------------------------------------------------------
    # copy keys from hcwavefile
    resfile.copy_header(wavefile)
    # set output key
    resfile.add_hkey('KW_OUTPUT', value=resfile.name)
    # add some basic keys to know whats in this file
    resfile.add_hkey('KW_RESMAP_NBO', value=nbo)
    resfile.add_hkey('KW_RESMAP_NBPIX', value=nbpix)
    resfile.add_hkey('KW_RESMAP_NBINORD', value=n_order_bin)
    resfile.add_hkey('KW_RESMAP_NBINPIX', value=n_spatial_bin)
    # set data
    resfile.data = stat_table
    resfile.datatype = 'table'
    # ------------------------------------------------------------------
    # log that we are saving rotated image
    wargs = [fiber, resfile.filename]
    # log: Saving resolution map for fiber {0} (HC) file: {1}
    WLOG(params, '', textentry('40-017-00020', args=wargs))
    # define multi lists
    data_list, name_list = tables, table_names
    header_list = table_headers
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=resfile)]
        name_list += ['PARAM_TABLE']
        header_list += [None]
    # write image to file
    resfile.write_multi(data_list=data_list, header_list=header_list,
                        name_list=name_list,
                        block_kind=recipe.out_block_str,
                        runstring=recipe.runstring)
    # ------------------------------------------------------------------
    # Write RES E2DS files
    # ------------------------------------------------------------------
    # get copy of instance of wave file (WAVE_HCMAP)
    rf_e2ds = recipe.outputs['WAVEM_RES_E2DS'].newcopy(params=params,
                                                       fiber=fiber)
    # construct the filename from file instance
    rf_e2ds.construct_filename(infile=fpe2ds)
    # ------------------------------------------------------------------
    # copy keys from hcwavefile
    rf_e2ds.copy_header(resfile)
    # set output key
    rf_e2ds.add_hkey('KW_OUTPUT', value=rf_e2ds.name)
    # set data
    rf_e2ds.data = wprops['RES_E2DS_AMP']
    rf_e2ds.datatype = 'image'
    # ------------------------------------------------------------------
    # log that we are saving rotated image
    wargs = [fiber, rf_e2ds.filename]
    # log: Saving resolution map for fiber {0} (HC) file: {1}
    WLOG(params, '', textentry('40-017-00020', args=wargs))
    # define multi lists
    data_list = [wprops['RES_E2DS_FWHM'], wprops['RES_E2DS_EXPO'],
                 s1dvtable, s1dwtable]
    name_list = ['E2DS_FWHM', 'E2DS_EXPO', 'S1DV', 'S1DW']
    datatype_list = ['image', 'image', 'table', 'table']
    # ------------------------------------------------------------------
    # snapshot of parameters
    if params['GLOBAL.PSNAPSHOT']:
        data_list += [params.snapshot_table(recipe, drsfitsfile=resfile)]
        name_list += ['PARAM_TABLE']
        datatype_list += ['table']
    # ------------------------------------------------------------------
    # add to output files (for indexing)
    recipe.add_output_file(rf_e2ds)
    # write image to file
    rf_e2ds.write_multi(data_list=data_list, name_list=name_list,
                        datatype_list=datatype_list,
                        block_kind=recipe.out_block_str,
                        runstring=recipe.runstring)
    # ------------------------------------------------------------------
    return rf_e2ds


def res_s1d_table(s1dproplist: Dict[str, ParamDict]) -> Table:
    """
    Construct an S1D table from a set of S1D property parameter dictionaries
    all s1ds must be on the same wave grid

    :param s1dproplist: list of s1d property parameter dictionaries

    :return: astropy.Table filled with the composite s1d properties
    """
    # construct the output table
    outtable = Table()
    # loop around keys and add columns
    for key in s1dproplist:
        # get the s1d table
        s1dtable = s1dproplist[key]['S1DTABLE']
        # deal with already having wavelength col - wavelength grid
        #  must be shared between all entries of s1dproplist
        if 'wavelength' not in outtable.colnames:
            outtable['wavelength'] = s1dtable['wavelength']
        # add the columns for the flux/error in flux and weight
        outtable[f'flux_{key}'] = s1dtable['flux']
        outtable[f'eflux_{key}'] = s1dtable['eflux']
        outtable[f'weight_{key}'] = s1dtable['weight']
    # return populated table
    return outtable


def res_map_hdr(params: ParamDict, header: drs_fits.Header,
                drs_key: str, value: Any) -> drs_fits.Header:
    """Set a FITS header card from an APERO keyword-store key.

    Parameters
    ----------
    params : ParamDict
        APERO keyword definitions.
    header : drs_fits.Header
        Header to update in place.
    drs_key : str
        APERO keyword-store identifier.
    value : Any
        Value assigned to the resolved FITS card.

    Returns
    -------
    drs_fits.Header
        The updated header object.
    """
    # get keystore information
    key, _, comment = params[drs_key]
    # load header
    header[key] = (value, comment)
    # return header
    return header


def wave_summary(recipe: DrsRecipe, params: ParamDict, props: ParamDict,
                 fiber: str, qc_params: Any) -> None:
    """Add wavelength calibration values and QC to the recipe summary.

    Parameters
    ----------
    recipe : DrsRecipe
        Calling recipe with an active summary plot.
    params : ParamDict
        APERO constants used for version/date statistics.
    props : ParamDict
        Wavelength and drift properties accessed through existing keys.
    fiber : str
        Fiber label attached to the summary values.
    qc_params : Any
        QC payload recorded in the summary.

    Returns
    -------
    None
        The active recipe summary is updated in place.
    """
    # add qc params (fiber specific)
    recipe.plot.add_qc_params(qc_params, fiber=fiber)
    # add stats
    recipe.plot.add_stat('KW_VERSION', value=params['DRS.VERSION'],
                         fiber=fiber)
    recipe.plot.add_stat('KW_DRS_DATE', value=params['DRS.DATE'],
                         fiber=fiber)
    # add constants used (for reproduction)
    recipe.plot.add_stat('KW_WAVEFILE', value=props['WAVEFILE'])
    recipe.plot.add_stat('KW_WAVETIME', value=props['WAVETIME'])
    recipe.plot.add_stat('KW_WAVEPATH', value=props['WAVEPATH'])
    recipe.plot.add_stat('KW_WAVESOURCE', value=props['WAVESOURCE'])
    recipe.plot.add_stat('KW_WAVE_NBO', value=props['NBO'])
    recipe.plot.add_stat('KW_WAVE_DEG', value=props['DEG'])
    recipe.plot.add_stat('KW_WFP_FILE', value=props['WFP_FILE'])
    recipe.plot.add_stat('KW_WFP_DRIFT', value=props['WFP_DRIFT'])
    recipe.plot.add_stat('KW_WFP_FWHM', value=props['WFP_FWHM'])
    recipe.plot.add_stat('KW_WFP_CONTRAST', value=props['WFP_CONTRAST'])
    recipe.plot.add_stat('KW_WFP_MASK', value=props['WFP_MASK'])


# =============================================================================
# Start of code
# =============================================================================
if __name__ == "__main__":
    # print hello world
    print('Hello World')

# =============================================================================
# End of code
# =============================================================================
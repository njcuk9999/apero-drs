#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
# CODE NAME HERE

# CODE DESCRIPTION HERE

Created on 2025-06-02 at 11:37

@author: cook
"""
import os
import warnings
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from astropy.table import Table
from scipy.ndimage import zoom as scizoom

from aperocore import checkpoint
from aperocore import math as mp
from aperocore.constants import param_functions
from aperocore.core import drs_log

from apero.base import base as apero_base
from apero.io import drs_fits
from apero.tools.module.static import drs_static
from apero.tools.module.static import static_steps
from aperocore import drs_lang


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.static.static_detector.py'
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
# get exceptions
AperoCodedException = drs_log.AperoCodedException
# -----------------------------------------------------------------------------

# =============================================================================
# Define functions
# =============================================================================
def get_shortest_long_dark_exptime(params: ParamDict,
                                   sparams: Dict[str, Any]) -> float:
    """Resolve the minimum accepted long-DARK exposure time.

    :param params: APERO parameter dictionary.
    :param sparams: Static setup parameters loaded from YAML.
    :return: Minimum accepted longest DARK exposure time in seconds.
    """
    detector_params = sparams.get('detector', dict())
    shortest_long = detector_params.get('shortest_long_dark_exptime')
    if shortest_long is None:
        shortest_long = params['TOOLS.STATIC.SHORTEST_LONG_DARK_EXPTIME']
    return float(shortest_long)


def static_detector_plan(parent_path: Optional[List[str]] = None
                         ) -> List[dict]:
    """Declare the detector static steps for progress views.

    :param parent_path: Names of the enclosing progress steps (e.g. the
                        Recipe step opened by drs_startup), or None.
    :return: JSON-friendly plan matching the progress step paths.
    """
    return drs_static.step_plan(static_steps.detector_step_info(),
                                parent_path)


def detector_steps(params: ParamDict, recipe: Any, sparams: Dict[str, Any],
                   in_path: str, det_path: str
                   ) -> List[checkpoint.Step]:
    """Build the checkpointable detector static steps.

    Each step reads the values of the earlier steps from the state and
    returns the values it creates. The explicit yaml inputs of each step
    are declared as its settings, so a checkpoint made before a setting
    changed is detected on resume.

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing output files and plotting hooks.
    :param sparams: Static detector setup parameters.
    :param in_path: Directory holding the raw input files.
    :param det_path: Directory the static files are written to.
    :return: Ordered steps (see static_steps.detector_step_info).
    """
    # get input file definitions
    files = sparams['files']
    detector = sparams['detector']
    shortest_long = get_shortest_long_dark_exptime(params, sparams)
    info = {key: (label, work) for key, label, work in
            static_steps.detector_step_info()}

    def _median_dark(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 1: create the median dark."""
        static_dark = create_median_dark(params, recipe, in_path, det_path,
                                         files['raw_dark_files'])
        recipe.plot('SUM_STATIC_DARK', image=static_dark,
                    title='Median dark', units='flux')
        return dict(static_dark=static_dark)

    def _median_led(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 2: create the median LED frame."""
        led_args = [params, recipe, in_path, det_path, state['static_dark'],
                    files['raw_led_files'], files['engineering_flat']]
        static_led = create_median_led(*led_args)
        recipe.plot('SUM_STATIC_LED', image=static_led,
                    title='Median LED flat', units='flux')
        return dict(static_led=static_led)

    def _high_pass_flat(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 3: create the detector high-passed flat field."""
        flat_args = [params, recipe, det_path, state['static_led'],
                     detector['flat_bin_size'], detector['led_threshold'],
                     detector['frac_flat_bad']]
        static_flat = create_high_pass_flat(*flat_args)
        recipe.plot('SUM_STATIC_FLAT', image=static_flat,
                    title='High-pass flat', units='relative flux')
        return dict(static_flat=static_flat)

    def _dark_current(state: Dict[str, Any]) -> Dict[str, Any]:
        """Step 4: create the amplifier dark current model."""
        dark_args = [params, recipe, in_path, det_path,
                     files['raw_dark_files'], shortest_long]
        recon_amp, dark0 = create_dark_curr(*dark_args)
        plot_kwargs = dict(dark0=dark0, n_amp=params['PP.TOTAL_AMP_NUM'],
                           recon_amp=recon_amp)
        recipe.plot('STATIC_DET', **plot_kwargs)
        recipe.plot('SUM_STATIC_DET', amp=0, **plot_kwargs)
        return dict(recon_amp=recon_amp, dark0=dark0)

    def _hotpix_map(state: Dict[str, Any]) -> None:
        """Step 5: create the hot pixel reference file."""
        hotpix = create_hotpix_map(params, recipe, det_path, state['dark0'],
                                   state['static_flat'],
                                   detector['dark_threshold'])
        recipe.plot('SUM_STATIC_HOTPIX', image=state['dark0'],
                    title='Hot pixels ({0})'.format(len(hotpix['xpix'])),
                    units='dark current', **hotpix)

    def _update_repo(state: Dict[str, Any]) -> None:
        """Step 6: copy the static files into the APERO assets."""
        if not drs_static.has_custom_output_path(sparams):
            drs_static.update_repo(params, recipe, save_path=det_path,
                                   outdir='engineering')

    # the step functions, their code and their explicit yaml inputs
    definitions = [
        ('median_dark', _median_dark, [create_median_dark],
         dict(inpath=in_path, raw_dark_files=files['raw_dark_files'])),
        ('median_led', _median_led, [create_median_led],
         dict(inpath=in_path, raw_led_files=files['raw_led_files'],
              engineering_flat=files['engineering_flat'])),
        ('high_pass_flat', _high_pass_flat, [create_high_pass_flat],
         dict(flat_bin_size=detector['flat_bin_size'],
              led_threshold=detector['led_threshold'],
              frac_flat_bad=detector['frac_flat_bad'])),
        ('dark_current', _dark_current, [create_dark_curr],
         dict(inpath=in_path, raw_dark_files=files['raw_dark_files'],
              shortest_long_dark_exptime=shortest_long)),
        ('hotpix_map', _hotpix_map, [create_hotpix_map],
         dict(dark_threshold=detector['dark_threshold'])),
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
    """Generate and save the static detector calibration products.

    The steps can be checkpointed: with APERO_CHECKPOINT_DIR set the state
    is saved after every step, APERO_CHECKPOINT_RESUME continues from a
    saved checkpoint (with the current parameters) and
    APERO_CHECKPOINT_STOP stops after a step (see aperocore.checkpoint).

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing output files and plotting hooks.
    :param sparams: Static detector setup parameters.
    :return: None. Creates static calibration files and updates the repo.
    """
    # get input file definitions
    in_path = sparams['inpath']
    # -------------------------------------------------------------------------
    # check that in path exists
    if not os.path.exists(in_path):
        eargs = [in_path, params['INPUTS']['yamlfile']]
        # error: Invalid in_path: {0}, please fix in yaml file: {1}
        raise AperoCodedException(params, '09-518-00005', targs=eargs)
    # -------------------------------------------------------------------------
    # sort out detector path (this is where we are saving things to)
    det_path = drs_static.get_output_path(params, sparams, 'DET_PATH')
    if not os.path.exists(det_path):
        os.makedirs(det_path)
    # -------------------------------------------------------------------------
    # build the steps
    steps = detector_steps(params, recipe, sparams, in_path, det_path)
    # provenance stored with (and compared against) every checkpoint
    context = dict(instrument=params['OBS.INSTRUMENT'], version=__version__,
                   det_path=det_path)
    # -------------------------------------------------------------------------
    # run the steps (median dark, median LED, flat, dark current,
    #    hot pixels, plots, update repo)
    drs_static.run_static_steps(params, steps, static_detector_plan, context)


# =============================================================================
# Define create functions
# =============================================================================
def get_mjd(params: ParamDict, dhdr: Dict[str, Any],
            mjdtimes: np.ndarray, it: int, dark_file: str) -> float:
    # get the mjd time
    mjdend_key = params['KW_MJDEND'][0]
    # TODO: hack to allow other instruments to work - don't keep this in
    mjdkeys = [mjdend_key, 'MJDSTART', 'MJD']
    # loop around mjdkeys
    for key in mjdkeys:
        if key in dhdr:
            return float(dhdr[key])

    emsg = 'Neither {0} found in header of {1}. Cannot determine MJD.'
    eargs = [', '.join(mjdkeys), dark_file]
    # error: Neither MJDSTART nor MJDEND found in header of {1}
    raise AperoCodedException(params, None, message=emsg, targs=eargs)


def create_median_dark(params: ParamDict, recipe: Any, in_path: str,
                       det_path: str,
                       in_dark_files: List[str]) -> np.ndarray:
    """
    Create a median dark image form the longest exposures only
    
    :param params: Parameter dictionary of constants
    :param recipe: Recipe object
    :param in_path: str, path to input file directory
    :param det_path: str, directory to save files to
    :param dark_files: List of dark image files
    
    :return np.ndarray - median dark image
    """
    # print progres
    # log: Creating median dark image
    WLOG(params, 'info', textentry('40-518-00014'))
    # -------------------------------------------------------------------------
    # add path to dark_files and check they exist
    dark_files = []
    for in_dark_file in in_dark_files:
        # get absolute path to dark file
        dark_file = str(os.path.join(in_path, in_dark_file))
        if not os.path.exists(dark_file):
            eargs = [dark_file, params['INPUTS']['yamlfile']]
            # error: Invalid input dark file: {0}, please fix in yaml file: {1}
            raise AperoCodedException(params, '09-518-00006', targs=eargs)
        # append to dark_files
        dark_files.append(dark_file)
    # -------------------------------------------------------------------------
    # convert list of dark files to a numpy array
    dark_files = np.array(dark_files).astype(str)
    # Pre-allocate array for exposure times of dark frames
    exptimes = np.zeros(len(dark_files))
    mjdtimes = np.zeros(len(dark_files))
    # Loop through all dark files to extract their exposure times from
    #    FITS headers
    for it, dark_file in enumerate(dark_files):
        # print reading of files
        margs = [dark_file]
        # log: Reading dark frame: {0}
        WLOG(params, '', textentry('40-518-00018', args=margs))
        hdr = drs_fits.read_header(params, str(dark_file))
        exptimes[it] = float(hdr[params['KW_EXPTIME'][0]])
        mjdtimes[it] = get_mjd(params, hdr, mjdtimes, it, dark_file)
    # If the median dark frame does not exist, create it from the longest
    # exposure darks
    # log: Computing median dark frame from the longest exposure times
    WLOG(params, '', textentry('40-518-00015'))
    # Select only the longest exposure darks
    long_mask = exptimes == np.max(exptimes)
    long_darks = dark_files[long_mask]
    long_exptimes = exptimes[long_mask]
    long_mjds = mjdtimes[long_mask]
    # -------------------------------------------------------------------------
    # Get image shape from first file
    dark0, hdr0 = drs_fits.readfits(params, str(long_darks[0]), getdata=True,
                                    gethdr=True)
    # -------------------------------------------------------------------------
    # get basic properties of the first file
    size = dark0.shape
    # -------------------------------------------------------------------------
    # Allocate cube for stacking
    cube_dark = np.zeros((len(long_darks), size[0], size[1]), dtype=float)
    cube_dict = dict(FILENAME=[], EXPTIME=[], MJD=[])
    # Read each dark frame into the cube
    for it, long_dark_file in enumerate(long_darks):
        # get dark file
        ldark = drs_fits.readfits(params, str(long_dark_file), getdata=True)
        # push into cube
        cube_dark[it] = ldark
        # get table entries
        cube_dict['FILENAME'].append(os.path.basename(str(long_dark_file)))
        cube_dict['EXPTIME'].append(long_exptimes[it])
        cube_dict['MJD'].append(long_mjds[it])
    # -------------------------------------------------------------------------
    # Take the median across the stack
    with warnings.catch_warnings(record=True) as _:
        dark = mp.nanmedian(cube_dark, axis=0)
    # -------------------------------------------------------------------------
    # get static file
    static_file = recipe.outputs['STATIC_DARK'].newcopy(params=params)
    stbl = static_file.hdulist['STATIC_DARK_TABLE']
    # construct the filename from file instance
    static_file.construct_filename(path=det_path)
    # convert cube_dict to astropy table
    dark_table = stbl.create_table(**cube_dict)
    # -------------------------------------------------------------------------
    drs_static.save_static_file(params, recipe, static_file,
                                desc='median dark frame',
                                data_list=[dark, dark_table])
    # -------------------------------------------------------------------------
    # return dark
    return dark


def create_median_led(params: ParamDict, recipe: Any,
                      in_path: str, det_path: str, dark: np.ndarray,
                      in_led_files: List[str], engineering_flat: str
                      ) -> np.ndarray:
    """
    Create a median led image

    :param params: Parameter dictionary of constants
    :param recipe: Recipe object
    :param in_path: str, path to input file directory
    :param det_path: str, directory to save files to
    :param dark: np.ndarray - median dark image
    :param in_led_files: List of LED files
    :param engineering_flat: str, an engineering flat file to use (if no led
                             files given or on disk)

    :return np.ndarray - median dark image
    """
    # print progres
    # log: Creating median LED image
    WLOG(params, 'info', textentry('40-518-00009'))
    # -------------------------------------------------------------------------
    # first lets decide whether we are creating leds or using an engineering
    # flat
    # -------------------------------------------------------------------------
    no_leds = False
    # storage of led file absolute paths
    led_files = []
    wmsg = ''
    # deal with no led files
    if in_led_files in [None, '', 'None', 'Null']:
        no_leds = True
        # warning: No LED files provided - Attempting to use Engineering flat
        WLOG(params, 'warning', textentry('10-518-00003'), sublevel=6)
    elif isinstance(in_led_files, list):
        if len(in_led_files) < 3:
            no_leds = True
            # warning: We require at least 3 LED files to process
            WLOG(params, 'warning', textentry('10-518-00004'), sublevel=6)
        # add path to dark_files and check they exist
        for in_led_file in in_led_files:
            # get absolute path to dark file
            led_file = str(os.path.join(in_path, in_led_file))
            if not os.path.exists(led_file):
                no_leds = True
                margs = [led_file, params['INPUTS']['yamlfile']]
                # warning: Invalid input LED file: {0}, please fix in yaml file:
                #     {1}
                WLOG(params, 'warning', textentry('10-518-00011', args=margs),
                     sublevel=6)
                break
            # append to dark_files
            led_files.append(led_file)
    # -------------------------------------------------------------------------
    # Case 1: No LEDs (error) and we have engineering flat
    # -------------------------------------------------------------------------
    if no_leds and engineering_flat not in ['None', None, '']:
        
        # make full path to engineering flat
        eng_flat_file = os.path.join(in_path, engineering_flat)
        if not os.path.exists(eng_flat_file):
            eargs = [eng_flat_file, params['INPUTS']['yamlfile'], wmsg]
            # error: LED error and engineering flat not found: {0}.Please
            #     correct LED error or provide an engineering flat in the yaml
            #     file {1}. \n LED Error: {2}
            raise AperoCodedException(params, '09-518-00007', targs=eargs)
        # read the engineering flat file
        eng_flat = drs_fits.readfits(params, eng_flat_file)
        # add a header key for satif flat mode
        hdr_kwargs = dict(KW_STATIC_FLAT_SOURCE='ENGINEERING FLAT')

        # get static file
        static_file = recipe.outputs['STATIC_LED'].newcopy(params=params)
        stbl = static_file.hdulist['STATIC_LED_TABLE']
        # construct the filename from file instance
        static_file.construct_filename(path=det_path)
        # create flat table
        flat_table = stbl.create_table(FILENAME=[engineering_flat])
        # -------------------------------------------------------------------------
        drs_static.save_static_file(params, recipe, static_file,
                                    desc='engineering flat',
                                    data_list=[dark, flat_table],
                                    hdr_kwargs=hdr_kwargs)
        # return the engineering flat
        return eng_flat
    # -------------------------------------------------------------------------
    # Case 2: No LEDs (error) and we don't have an engineering flat
    # -------------------------------------------------------------------------
    elif no_leds:
        eargs = [params['INPUTS']['yamlfile'], wmsg]
        # error: LED error and no engineering flat defined in yaml. Please
        #     correct LED error or provide an engineering flat in the yaml file
        #     {0}. \n LED Error: {1}
        raise AperoCodedException(params, '09-518-00008', targs=eargs)
    # -------------------------------------------------------------------------
    # Case 3: Use LEDS
    # -------------------------------------------------------------------------
    # Get image shape from first file
    led0, hdr0 = drs_fits.readfits(params, str(led_files[0]), getdata=True,
                                    gethdr=True)
    # -------------------------------------------------------------------------
    # get basic properties of the first file
    size = led0.shape
    # -------------------------------------------------------------------------
    # Allocate cube for stacking
    cube_led = np.zeros((len(led_files), size[0], size[1]), dtype=float)
    # save the led basenames
    led_basenames = []
    # Read each dark frame into the cube
    for it, led_file in enumerate(led_files):
        # get the led basenames
        led_basenames.append(os.path.basename(led_file))
        # get dark file
        led_data, led_hdr = drs_fits.readfits(params, str(led_file), 
                                              getdata=True,  gethdr=True)
        # Subtract dark from each LED frame
        led_corr = led_data - dark  
        # Normalize by median value and store in cube
        cube_led[it] = led_corr / mp.nanmedian(led_corr)
    # Take median across all LED frames
    led = mp.nanmedian(cube_led, axis=0)
    # add a header key for satif flat mode
    hdr_kwargs = dict(KW_STATIC_FLAT_SOURCE='LED FILES')
    # -------------------------------------------------------------------------
    # get static file
    static_file = recipe.outputs['STATIC_LED'].newcopy(params=params)
    stbl = static_file.hdulist['STATIC_LED_TABLE']
    # construct the filename from file instance
    static_file.construct_filename(path=det_path)
    # create flat table
    led_table = stbl.create_table(FILENAME=led_basenames)
    # -------------------------------------------------------------------------
    drs_static.save_static_file(params, recipe, static_file,
                                desc='led frame',
                                data_list=[dark, led_table],
                                hdr_kwargs=hdr_kwargs)
    # -------------------------------------------------------------------------
    # return the led image
    return led
    

def create_high_pass_flat(params: ParamDict, recipe: Any,
                          det_path: str, led: np.ndarray,
                          binsize: int, led_thres: float,
                          frac_flat_bad: float) -> np.ndarray:
    """
    Creates high pass of the LED frame
    
    :param params: ParamDict, parameter dictionary of constants
    :param recipe: AperoRecipe object
    :param det_path: str, directory to save files to
    :param led: np.ndarray, the LED frame created with "create_median_led"
    :param binsize: int, the number of bins to use in large scale flat fielding
    :param frac_flat_bad: float, fractional threshold for flat field bad
                          pixels (relative deviation from 1)
    
    :return np.ndarray, the high passed flat
    """
    # print progres
    # log: Creating high-passed flat field image
    WLOG(params, 'info', textentry('40-518-00016'))
    # -------------------------------------------------------------------------
    # copy led into flat
    flat = np.array(led)
    # Compute robust statistics
    p16, p84 = mp.nanpercentile(flat, [16, 84])
    # get robust standard deviation
    sig = (p84 - p16) / 2
    # Identify bad pixels in the flat field (outliers and negatives)
    bad_pix = (flat < p16 - 3*sig) | (flat > p84 + 3*sig) | (flat < led_thres)
    # set bad pixels to nan
    flat[bad_pix] = np.nan
    # normalize by the median
    flat = flat / mp.nanmedian(flat)
    # -------------------------------------------------------------------------
    # Prepare for iterative large-scale flat correction
    binned_image = np.zeros((flat.shape[0] // binsize, flat.shape[1] // binsize))
    # storage for previous iteration's binned image
    prev_image = np.zeros_like(binned_image)
    # convergence metric
    sig_step = np.inf
    # iteration counter
    iteration = 0
    # -------------------------------------------------------------------------
    # Iteratively divide by a smoothed version of the flat to remove
    # large-scale structure
    while (sig_step > 1e-4):
        # print progress
        margs = [iteration, sig_step]
        # log: Iteration {0}, previous step: {1:.4e}
        WLOG(params, '', textentry('40-518-00019', args=margs))
        # median bin the image
        binned_image = mp.medbin(flat, flat.shape[0] // binsize,
                                 flat.shape[1] // binsize)
        # Upsample binned image
        recon = scizoom(binned_image, binsize, order=1)
        # Divide by smoothed image
        flat /= recon
        # Check for convergence
        sig_step = mp.nanmedian(np.abs(binned_image - prev_image))
        # Store for next iteration
        prev_image = np.array(binned_image)
        iteration += 1
    # -------------------------------------------------------------------------
    # Pixels too far from 1 are bad
    bad_pix = np.abs(flat - 1) > frac_flat_bad
    # mask bad pixels
    flat[bad_pix] = np.nan
    # -------------------------------------------------------------------------
    # get static file
    static_file = recipe.outputs['STATIC_FLAT'].newcopy(params=params)
    # construct the filename from file instance
    static_file.construct_filename(path=det_path)
    # -------------------------------------------------------------------------
    drs_static.save_static_file(params, recipe, static_file,
                                desc='high pass flat frame',
                                data_list=[flat])
    # return the flat
    return flat



def create_dark_curr(params: ParamDict, recipe: Any, in_path: str,
                     det_path: str, in_dark_files: List[str],
                     shortest_long: Optional[float] = None
                     ) -> Tuple[np.ndarray, np.ndarray]:
    """
    Create amplifier dark current model

    :param params: Parameter dictionary of constants
    :param recipe: Recipe object
    :param in_path: str, path to input file directory
    :param det_path: str, directory to save files to
    :param in_dark_files: List of dark image files
    :param shortest_long: Minimum accepted longest DARK exposure time in s

    :return: Reconstructed amplifier image and median DARK image.
    """
    # print progres
    # log: Creating amplifier dark current image
    WLOG(params, 'info', textentry('40-518-00017'))
    # -------------------------------------------------------------------------
    # add path to dark_files and check they exist
    dark_files = []
    for in_dark_file in in_dark_files:
        # get absolute path to dark file
        dark_file = str(os.path.join(in_path, in_dark_file))
        if not os.path.exists(dark_file):
            eargs = [dark_file, params['INPUTS']['yamlfile']]
            # error: Invalid input dark file: {0}, please fix in yaml file: {1}
            raise AperoCodedException(params, '09-518-00006', targs=eargs)
        # append to dark_files
        dark_files.append(dark_file)
    # -------------------------------------------------------------------------
    # Get image shape from first file
    dark0, dhdr0 = drs_fits.readfits(params, str(dark_files[0]), getdata=True,
                                     gethdr=True)
    # -------------------------------------------------------------------------
    # get basic properties of the first file
    size = dark0.shape
    # get the number of amplifiers from parameters
    n_amp = params['PP.TOTAL_AMP_NUM']
    # set up the storage vectors
    cube_amps = np.zeros((len(dark_files), size[0], size[1] // n_amp),
                         dtype=float)
    intercept = np.zeros((size[0], size[1] // n_amp), dtype=float)
    slope = np.zeros((size[0], size[1] // n_amp), dtype=float)
    # Pre-allocate array for exposure times and dates of dark frames
    exptimes = np.zeros(len(dark_files))
    mjdtimes = np.zeros(len(dark_files))
    # ---------------------------------------------------------------------
    # loop around files
    for it, dark_file in enumerate(dark_files):
        # read the dark file
        dark, dhdr = drs_fits.readfits(params, dark_file, getdata=True,
                                       gethdr=True)
        # get the exposure time and mjd time
        exptimes[it] = float(dhdr[params['KW_EXPTIME'][0]])

        # get the mjd time
        mjdtimes[it] = get_mjd(params, dhdr, mjdtimes, it, dark_file)

        # Size of each amplifier region
        amp_size = size[0] // n_amp
        # ---------------------------------------------------------------------
        # store the amps for this dark image
        cubeamp = np.zeros((n_amp, size[0], size[1] // n_amp))
        # loop aroun amplifiers
        for i_amp in range(n_amp):
            # Extract amplifier region
            slice = dark[:, i_amp * amp_size:(i_amp + 1) * amp_size]
            # Normalize by median
            slice -= mp.nanmedian(slice)
            if i_amp % 2 == 0:
                # Even amplifiers: no flip
                slice2 = slice
            else:
                # Odd amplifiers: flip horizontally
                slice2 = slice[:, ::-1]
            # Store in cube
            cubeamp[i_amp, :, :] = slice2
        # ---------------------------------------------------------------------
        # fold into amplifier regions and store in cube
        cube_amps[it] = mp.nanmedian(cubeamp, axis=0)
    # -------------------------------------------------------------------------
    # we need to fit across exptime time so we need at least two different
    # exposure times
    uexptimes = np.unique(exptimes)
    min_exp = np.min(uexptimes)
    max_exp = np.max(uexptimes)
    if shortest_long is None:
        shortest_long = params['TOOLS.STATIC.SHORTEST_LONG_DARK_EXPTIME']
    shortest_long = float(shortest_long)
    # deal with the longest exposure being too short
    if max_exp < shortest_long:
        emsg = ('Max DARK exposure time found = {0} s. '
                'Must have EXPTIME >= {1} s')
        eargs = [max_exp, shortest_long]
        raise AperoCodedException(params, None, emsg.format(*eargs),
                                  targs=eargs)
    # deal with only one unique exposure time
    if uexptimes.size < 2:
        # print warning
        # warning: Single DARK exposure time found. Using fall back method to
        #     calculate intercept and setting slope=0
        WLOG(params, 'warning', textentry('10-518-00001'), sublevel=2)
        # intercept is the median of the cube
        intercept = mp.nanmedian(cube_amps, axis=0)
        # slope is zero
        slope = np.zeros_like(intercept)
        # set the combine mode
        combine_mode = 'INT[MED] SLOPE[0]'
    # check that there is at least a factor of 2 between min and max
    #    unique exposure times
    elif max_exp / min_exp < 2:
        emsg = ('Multiple DARK exposure times given but they do not differ '
                'by at least a factor of two:\n\tmin={0} s\n\tmax={1} s')
        eargs = [min_exp, max_exp]
        raise AperoCodedException(params, None, emsg.format(*eargs),
                                  targs=eargs)
    else:
        # For each pixel in the amplifier-folded image, fit a line
        #    (dark current vs. exposure time)
        for x_it in range(size[1] // n_amp):
            # print progress
            margs = [x_it + 1, size[1] // n_amp]
            # log: Fitting dark frames Amplifier pixel {0}/{1}
            WLOG(params, '', textentry('40-518-00020', args=margs))
            # loop around all y-pixels
            for y_it in range(size[0]):
                # linear fit exposure times vs the amplitudes
                coeffs = np.polyfit(exptimes, cube_amps[:, y_it, x_it], 1)
                # push into the offset (bias)
                intercept[y_it, x_it] = coeffs[1]
                # push into the slop (dark current rate)
                slope[y_it, x_it] = coeffs[0]
        # set the combine mode
        combine_mode = 'FIT[EXPTIME]'
    # -------------------------------------------------------------------------
    # make header dictionary
    hdr_kwargs = dict(KW_STATIC_DARKCURR_CMODE=combine_mode)
    # -------------------------------------------------------------------------
    # get static file
    static_file = recipe.outputs['STATIC_DARK_CURR'].newcopy(params=params)
    # construct the filename from file instance
    static_file.construct_filename(path=det_path)
    stbl = static_file.hdulist['STATIC_FLAT_TABLE']
    # create the static file table
    flat_table = stbl.create_table(FILENAME=dark_files,
                                   EXPTIME=exptimes,
                                   MJD=mjdtimes)
    # -------------------------------------------------------------------------
    drs_static.save_static_file(params, recipe, static_file,
                                desc='dark current slope and intercept',
                                data_list=[slope, intercept, flat_table],
                                hdr_kwargs=hdr_kwargs)
    # -------------------------------------------------------------------------
    # Reconstruct amplifier dark current map for the
    recon_amp = intercept + slope * dhdr0[params['KW_EXPTIME'][0]]
    # # Prepare full-size reconstructed dark map
    # recon_map = np.zeros_like(dark0)
    # # loop around amplifiers and fill in the recon map
    # for amp in range(n_amp):
    #     # even amplifiers: no flip
    #     if amp % 2 == 0:
    #         flip = 1
    #     else:
    #         flip = -1
    #     # fill in the amplifier region with the reconstructed amp map
    #     start = amp * size[1] // n_amp
    #     end = (amp + 1) * (size[1] // n_amp)
    #     recon_map[:, start:end] = recon_amp[:, ::flip]
    # return the recon amplifier drak current map
    return recon_amp, dark0


def create_hotpix_map(params: ParamDict, recipe: Any, det_path: str,
                      dark0: np.ndarray, flat: np.ndarray,
                      dark_threshold: float) -> Dict[str, np.ndarray]:
    """
    Create hotpix map

    :param params: Parameter dictionary of constants
    :param recipe: Recipe object
    :param det_path: str, directory to save files to
    :param dark0: np.ndarray, dark image
    :param flat: np.ndarray, flat image
    :param dark_threshold: float, threshold to consider too dark to be
                           hot pixel

    :return: dict of the hot pixel xpix, ypix and nsig (also written to the
             static hot-pixel file)
    """
    # find nearest neighbours for each pixel
    cube = []
    for ddx in [-1,0,1]:
        for ddy in [-1,0,1]:
            cube.append(np.roll(dark0, (ddx, ddy), axis=(0, 1)))
    cube = np.array(cube).astype(float)
    # get the median value of each pixel and its neighbours
    med_neighbours = mp.nanmedian(cube, axis=0)

    # Identify hot pixels: those with dark current above threshold and
    #    not NaN in the flat
    hot_mask = dark0 > dark_threshold
    hot_mask &= (np.isnan(flat) == False)
    hot_mask &= (dark0 > (3 * med_neighbours))

    # Only keep hot pixels with no neighbours
    n_bad_neighbours = np.zeros_like(dark0)
    for ddx in [-1,0,1]:
        for ddy in [-1,0,1]:
            n_bad_neighbours += np.roll(hot_mask, (ddx, ddy), axis=(0, 1))
    hot_mask &= (n_bad_neighbours == 1)

    # convert mask into x and y positions
    hot_pixels = np.where(hot_mask)

    # get the y and x pixel positions of the hot_pixels
    ypix, xpix = hot_pixels

    # compute robust standard deviation of the dark frames
    p16, p84 = mp.nanpercentile(dark0, [16, 84])
    sigma = (p84 - p16) / 2

    # Normalize hot pixel values by standard deviation
    nsig = dark0[hot_pixels] / sigma
    # -------------------------------------------------------------------------
    # get static file
    static_file = recipe.outputs['STATIC_HOTPIX'].newcopy(params=params)
    # construct the filename from file instance
    static_file.construct_filename(path=det_path)
    stbl = static_file.hdulist['hotpix']
    # Create table of hot pixel coordinates
    hotpix = stbl.create_table(nsig=nsig, xpix=xpix, ypix=ypix)
    # -------------------------------------------------------------------------
    drs_static.save_static_file(params, recipe, static_file,
                                desc='hotpix', data_list=[hotpix])
    # return the hot pixel positions and significances (for plotting)
    return dict(xpix=xpix, ypix=ypix, nsig=nsig)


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

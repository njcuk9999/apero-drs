#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apero_preprocess_nirps_he.py [obs dir] [files]

APERO pre-processing of raw images for NIRPS HE

Created on 2019-03-05 16:38

@author: ncook
"""
import os
import warnings
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
from aperocore.constants import load_functions
import apero as apero_pkg
from aperocore import drs_lang
from apero.core import drs_astrometrics
from apero.core import drs_file
from aperocore.core import drs_log
from apero.instruments.spirou import file_definitions
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.io import drs_image
from apero.science import preprocessing as prep
from apero.instruments import select

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_preprocess_nirps_he.py'
__INSTRUMENT__ = 'NIRPS_HE'
__PACKAGE__ = apero_pkg.__NAME__
__version__ = apero_pkg.__version__
__authors__ = apero_pkg.__authors__
__date__ = apero_pkg.__date__
__release__ = apero_pkg.__release__
# Get Logging function
WLOG = drs_log.wlog
# get exceptions
AperoCodedException = drs_log.AperoCodedException
# Get Recipe class
DrsRecipe = drs_recipe.DrsRecipe
# Get parameter class
ParamDict = param_functions.ParamDict
# Get the text types
textentry = drs_lang.textentry
# Raw prefix
RAW_PREFIX = file_definitions.raw_prefix
# get the object database
ObjectDatabase = drs_astrometrics.AstrometricDatabase


# =============================================================================
# Define functions
# =============================================================================
# All recipe code goes in _main
#    Only change the following from here:
#     1) function calls  (i.e. main(arg1, arg2, **kwargs)
#     2) fkwargs         (i.e. fkwargs=dict(arg1=arg1, arg2=arg2, **kwargs)
#     3) config_main  outputs value   (i.e. None, pp, reduced)
# Everything else is controlled from recipe_definition
def main(obs_dir: Optional[str] = None, files: Optional[List[str]] = None,
         **kwargs: Any) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_preprocess

    :param obs_dir: string, the night name sub-directory
    :param files: list of strings or string, the list of files to process
    :param kwargs: any additional keywords

    :keyword debug: int, debug level (0 for None)

    :returns: dictionary of the local space
    :rtype: dict
    """
    # assign function calls (must add positional)
    fkwargs = dict(obs_dir=obs_dir, files=files, **kwargs)
    # ----------------------------------------------------------------------
    # deal with command line inputs / function call inputs
    recipe, params = drs_startup.setup(__NAME__, __INSTRUMENT__, fkwargs)
    # solid debug mode option
    if kwargs.get('DEBUG0000', False):
        return recipe, params
    # ----------------------------------------------------------------------
    # run main bulk of code (catching all errors)
    llmain, success = drs_startup.run(__main__, recipe, params)
    # ----------------------------------------------------------------------
    # End Message
    # ----------------------------------------------------------------------
    return drs_startup.end_main(params, llmain, recipe, success, outputs='None')


def __main__(recipe: DrsRecipe, params: ParamDict) -> Dict[str, Any]:
    """
    Main code: should only call recipe and params (defined from main)

    :param recipe: DrsRecipe, the recipe class using this function
    :param params: ParamDict, the parameter dictionary of constants

    :return: dictionary containing the local variables
    """
    # ----------------------------------------------------------------------
    # Main Code
    # ----------------------------------------------------------------------
    # Get hot pixels for corruption check
    if progress.active():
        progress.mark(str(textentry('40-000-00901')))
    hotpixels = prep.get_hot_pixels(params)
    # get skip parmaeter
    skip = params['PP.SKIP_DONE']
    # get pseudo constants
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # ----------------------------------------------------------------------
    # Loop around input files
    # ----------------------------------------------------------------------
    # get files
    infiles = params['INPUTS']['FILES'][1]
    # Number of files
    num_files = len(params['INPUTS']['FILES'][1])
    # storage for output files
    output_names = []
    # get object database
    objdbm = ObjectDatabase(params, recipe.shortname)
    objdbm.load_db()
    # loop around number of files
    for it in range(num_files):
        if progress.active():
            progress.start(str(textentry('40-000-00902', args=[it + 1])))
        # ------------------------------------------------------------------
        # add level to recipe log
        log1 = recipe.log.add_level(params, 'num', it)
        # ------------------------------------------------------------------
        # print file iteration progress
        drs_startup.file_processing_update(params, it, num_files)
        # ge this iterations file
        file_instance = infiles[it]
        # ------------------------------------------------------------------
        # Check that file is not in bad list
        # ------------------------------------------------------------------
        # find out if file is flagged as bad
        reject_file = prep.reject_infile(params, recipe,
                                         file_instance.get_header())
        # deal with bad files
        if reject_file:
            # warning: File in reject list - skipping.
            WLOG(params, 'warning', textentry('10-503-00022'), sublevel=2)

        # ------------------------------------------------------------------
        # Fix the header
        # ------------------------------------------------------------------
        # certain keys may not be in some spirou files
        file_instance = drs_file.fix_header(params, file_instance)
        # ------------------------------------------------------------------
        # identification of file drs type
        # ------------------------------------------------------------------
        # identify this iterations file type
        cond, infile = prep.drs_infile_id(params, file_instance)

        # ------------------------------------------------------------------
        # For OBJECT files we need to resolve object and update header
        # ------------------------------------------------------------------
        obj_dprtypes = params['PP.OBJ_DPRTYPES']
        # only resolve targets that are objects
        if infile.get_hkey('KW_DPRTYPE') in obj_dprtypes:
            # get object based on object name and gaia id
            infile.header = prep.resolve_target(params, pconst,
                                                recipe.shortname,
                                                header=infile.header,
                                                database=objdbm)
            # set flag for passing qc
            log1.update_flags(OBJ=True)
        # ------------------------------------------------------------------
        # if it wasn't found skip this file, if it was print a message
        if cond:
            eargs = [infile.name]
            # log: File identified as {0}
            WLOG(params, 'info', textentry('40-010-00001', args=eargs))
        else:
            eargs = [infile.filename]
            # error: File not identified. \n Skipping file {0}
            raise AperoCodedException(params, '40-010-00002', targs=eargs)
        # ------------------------------------------------------------------
        # print progress
        # log: Loading RAMP [intercept,inttime,errslope]
        WLOG(params, '', textentry('40-010-00024'))
        # get data from file instance
        datalist = infile.get_data(copy=True, extensions=[1, 2, 3])
        # print progress
        margs = [infile.filename]
        # log: Loaded {0}
        WLOG(params, '', textentry('40-010-00025', args=margs))
        # get flux image from the data list
        image = datalist[0]
        # get intercept from the data list
        intercept = datalist[1]
        # get frame time
        frame_time = pconst.FRAME_TIME(params, None)
        # get the pixel exposure time from the data list
        inttime = datalist[2] * frame_time
        # get error on slope from the data list
        readout_noise = infile.get_hkey('KW_RDNOISE', dtype=float)
        # error on slope needs to be worked out
        #   errslope = sqrt((slope*exptime)+ron^2)/sqrt(exptime)
        #   where exptime = nread * frame_time
        with warnings.catch_warnings(record=True) as _:
            errslope = np.sqrt(np.abs(image * inttime) + readout_noise**2)
            errslope = errslope / np.sqrt(inttime)
        # ------------------------------------------------------------------
        # any pixel with less than 2 reads has no ramp fitting - set to NaN
        image[datalist[2] < 2] = np.nan
        # ------------------------------------------------------------------
        # add postmeter statistics
        postmeter_props = prep.postermeter_stats(params, infile.filename, ext=4)
        # ------------------------------------------------------------------
        # Get out file and check skip
        # ------------------------------------------------------------------
        # print progress
        # log: Loading drs output file
        WLOG(params, '', textentry('40-010-00026'))
        # get the output drs file
        oargs = [params, recipe, infile, recipe.outputs['PP_FILE'], RAW_PREFIX]
        found, outfile = prep.drs_outfile_id(*oargs)
        # construct out filename
        outfile.construct_filename(infile=infile)
        # if we didn't find the output file we should log this error
        if not found:
            eargs = [outfile.name]
            # error: Could not find pp file with name '{0}'.
            raise AperoCodedException(params, '00-010-00003', targs=eargs)
        if skip:
            if os.path.exists(outfile.filename):
                wargs = [infile.filename]
                # log: File already exists and skipping done files activated. \n
                #     Skipping file {0}
                WLOG(params, 'info', textentry('40-010-00012', args=wargs))
                if progress.active():
                    progress.end(status='skipped')
                continue

        # ----------------------------------------------------------------------
        # Ramp diagnostics
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-010-00123')))
        if recipe.plot.plotoption != 0:
            recipe.plot.set_location(it)
        ramp_args = [recipe, image, intercept, errslope, inttime,
                     infile.basename]
        prep.plot_ramp_diagnostics(*ramp_args)

        # ------------------------------------------------------------------
        # Check for pixel shift and/or corrupted files
        # ----------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-010-00115')))
        # print progress
        # log: Checking for pixel shift and/or corrupted files
        WLOG(params, '', textentry('40-010-00027'))
        # storage
        snr_hotpix, rms_list = [], []
        shiftdx, shiftdy = 0, 0
        fail, fail_qcparams = False, []
        qc_params = [[], [], [], []]
        # do this iteratively as if there is a shift need to re-workout QC
        for iteration in range(2):
            # get pass condition
            cout = prep.test_for_corrupt_files(params, image, hotpixels)
            # get values from corrupt test output
            snr_hotpix, rms_list = cout[0], cout[1]
            # -----------------------------------------------------------------
            # if full image is NaN we stop here
            if np.isnan(snr_hotpix):
                farg = 'Full image NaN'
                # text: QUALITY CONTROL FAILED:
                WLOG(params, 'warning', textentry('40-005-10002') + farg,
                     sublevel=6)
                # log complete failure
                fail = True
                qc_values, qc_names = [True], ['Full image']
                qc_logic, qc_pass = ['Full image == NaN'], [0]
                fail_qcparams = [qc_names, qc_values, qc_logic, qc_pass]
                # go to next iteration
                break
            # get remaining terms from corrupt test outputs
            shiftdx, shiftdy = int(cout[2]), int(cout[3])
            # -----------------------------------------------------------------
            # use dx/dy to shift the image back to where the engineering flat
            #    is located
            if shiftdx != 0 and shiftdy != 0:
                # log process
                # text: Image found to be offset from engineering flat. \n
                #     Shifting image by dx = {0} dy = {1}
                wmsg = textentry('40-010-00013', args=[shiftdx, shiftdy])
                WLOG(params, '', wmsg)
                # roll on the y axis
                image = np.roll(image, [shiftdy], axis=0)
                intercept = np.roll(intercept, [shiftdy], axis=0)
                errslope = np.roll(errslope, [shiftdy], axis=0)
                inttime = np.roll(inttime, [shiftdy], axis=0)
                # roll on the x axis
                image = np.roll(image, [shiftdx], axis=1)
                intercept = np.roll(intercept, [shiftdx], axis=1)
                errslope = np.roll(errslope, [shiftdx], axis=1)
                inttime = np.roll(inttime, [shiftdx], axis=1)
            elif shiftdx != 0:
                # log process
                # text: Image found to be offset from engineering flat. \n
                #     Shifting image by dx = {0} dy = {1}
                wmsg = textentry('40-010-00013', args=[shiftdx, shiftdy])
                WLOG(params, '', wmsg)
                # roll on the x axis
                image = np.roll(image, [shiftdx], axis=1)
                intercept = np.roll(intercept, [shiftdx], axis=1)
                errslope = np.roll(errslope, [shiftdx], axis=1)
                inttime = np.roll(inttime, [shiftdx], axis=1)
            elif shiftdy != 0:
                # log process
                # text: Image found to be offset from engineering flat. \n
                #     Shifting image by dx = {0} dy = {1}
                wmsg = textentry('40-010-00013', args=[shiftdx, shiftdy])
                WLOG(params, '', wmsg)
                # roll on the y axis
                image = np.roll(image, [shiftdy], axis=0)
                intercept = np.roll(intercept, [shiftdy], axis=0)
                errslope = np.roll(errslope, [shiftdy], axis=0)
                inttime = np.roll(inttime, [shiftdy], axis=0)
            # work out QC here
            qargs = [snr_hotpix, infile, rms_list]
            qc_params, passed = prep.quality_control1(params, *qargs, log=False)
            # if passed break
            if passed:
                break

        # ------------------------------------------------------------------
        # Quality control to check for corrupt files
        # ------------------------------------------------------------------
        if not fail:
            # re-calculate qc
            qargs1 = [snr_hotpix, infile, rms_list]
            qc_params, passed = prep.quality_control1(params, *qargs1, log=True)
            # update recipe log
            log1.add_qc(qc_params, passed)
        else:
            passed = False
            log1.add_qc(fail_qcparams, passed)

        # ------------------------------------------------------------------
        # correct image
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00922')))
        # print progress
        # log: Applying NIRPS detector corrections
        WLOG(params, '', textentry('40-010-00028'))
        qcplot_params = fail_qcparams if fail else qc_params
        qcplot_args = [params, recipe, rms_list, qcplot_params,
                   (shiftdx, shiftdy), infile.basename]
        prep.plot_qc_diagnostics(*qcplot_args)
        detector_before = prep.capture_diagnostics(recipe, image)
        # nirps correction for preprocessing (specific to NIRPS)
        image = prep.nirps_correction(params, recipe, image, infile.header,
                                      create_mask=False)
        # get dprtypes we don't do sci capacitive coupling for
        nosci_capc = params['PP.NOSCI_CAPC_DPRTYPES']
        sci_capc_corr = True
        for _string in nosci_capc:
            if _string in infile.header['DPRTYPE']:
                sci_capc_corr = False
        # correct between amplifier capacity coupling from science flux
        if sci_capc_corr:
            # print progress
            # log: Applying sci capactivitive coupling correction
            WLOG(params, '', textentry('40-010-00030'))
            image = prep.correct_sci_capacitive_coupling(params, image)

        # ----------------------------------------------------------------------
        # Detector correction diagnostics
        # ------------------------------------------------------------------
        detectorplot_args = [params, recipe, 'SUM_PP_DETECTOR',
                     detector_before, image, infile.basename]
        prep.plot_correction_diagnostics(*detectorplot_args)

        # ------------------------------------------------------------------
        # Correct for cosmic rays before the possible pixel shift
        # ----------------------------------------------------------------------
        # TODO: Etienne WILL fix this some time
        #    - problem with the intercept correction for NIRPS only
        #    - do we need the correction for intercept and error slope?
        # # correct the intercept
        # WLOG(params, '', textentry('40-010-00021'))
        # intercept = prep.intercept_correct(intercept)
        # # correct error slope
        # WLOG(params, '', textentry('40-010-00022'))
        # errslope1 = prep.errslope_correct(errslope)
        # correct cosmic rays
        # WLOG(params, '', textentry('40-010-00018'))
        # image, cprops = prep.correct_cosmics(params, image, intercept,
        #                                      errslope, inttime)
        cprops = dict()
        cprops['NUM_BAD_INTERCEPT'] = 'Not Implemented'
        cprops['NUM_BAD_SLOPE'] = 'Not Implemented'
        cprops['NUM_BAD_BOTH'] = 'Not Implemented'

        # ------------------------------------------------------------------
        # calculate mid observation time
        # ------------------------------------------------------------------
        mout = drs_file.get_mid_obs_time(params, infile.get_header())
        mid_obs_time, mid_obs_method = mout

        # ------------------------------------------------------------------
        # divide by LED flat
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-010-00122')))
        # log: Performing LED flat
        WLOG(params, '', textentry('40-010-00029'))
        # load the LED flat from calibration database
        led_flat, led_file = prep.load_led_flat(params, recipe)
        led_before = prep.capture_diagnostics(recipe, image)
        # divide image by LED flat
        image = image / led_flat
        ledplot_args = [recipe, led_before, led_flat, image, infile.basename]
        prep.plot_led_diagnostics(*ledplot_args)

        # ------------------------------------------------------------------
        # rotate image
        # ------------------------------------------------------------------
        # rotation to match HARPS orientation (expected by DRS)
        image = drs_image.rotate_image(image, params['IMAGE.RAW_PP_ROT'])

        # ------------------------------------------------------------------
        # Quality control
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00904')))
        # more general qc (after correction)
        qargs2 = [qc_params, image, outfile.name]
        qc_params, passed = prep.quality_control2(params, *qargs2)
        # update recipe log
        log1.add_qc(qc_params, passed)
        # ---------------------------------------------------------------------
        # For this file figure out the APERO release date
        # ---------------------------------------------------------------------
        areldate = prep.get_areldate(params, header=infile.header)
        # ------------------------------------------------------------------
        # Save rotated image
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00905')))
        # define header keys for output file
        # copy keys from input file
        outfile.copy_original_keys(infile)
        # add version
        outfile.add_hkey('KW_PPVERSION', value=params['DRS.VERSION'])
        # add core values (that should be in all headers)
        outfile.add_core_hkeys(params)
        # add input filename
        outfile.add_hkey_1d('KW_INFILE1', values=[infile.basename],
                            dim1name='infile')
        # set infiles
        outfile.infiles = [infile.basename]
        # add qc parameters
        outfile.add_qckeys(qc_params)
        # add dprtype
        outfile.add_hkey('KW_DPRTYPE', value=outfile.name)
        outfile.add_hkey('KW_OUTPUT', value=recipe.outputs['PP_FILE'].name)
        # add the shift that was used to correct the image
        outfile.add_hkey('KW_PPSHIFTX', value=shiftdx)
        outfile.add_hkey('KW_PPSHIFTY', value=shiftdy)
        # add mid observation time
        outfile.add_hkey('KW_MID_OBS_TIME', value=mid_obs_time.mjd)
        outfile.add_hkey('KW_MID_OBSTIME_METHOD', value=mid_obs_method)
        # add the cosmic correction keys
        outfile.add_hkey('KW_PPC_NBAD_INTE', value=cprops['NUM_BAD_INTERCEPT'])
        outfile.add_hkey('KW_PPC_NBAD_SLOPE', value=cprops['NUM_BAD_SLOPE'])
        outfile.add_hkey('KW_PPC_NBAD_BOTH', value=cprops['NUM_BAD_BOTH'])
        # Add the LED flat file used
        outfile.add_hkey('KW_PP_LED_FLAT_FILE',
                         value=os.path.basename(led_file))
        # Add the posemeter keys
        outfile.add_hkey('KW_PP_MJD_FLUX',
                         value=postmeter_props['PP_MJD_FLUX'])
        outfile.add_hkey('KW_PP_RMS_POSE',
                         value=postmeter_props['PP_MED_FLUX_DIFF'])
        outfile.add_hkey('KW_PP_MED_POSE',
                         value=postmeter_props['PP_RMS_FLUX_DIFF'])
        # update the areldate
        outfile.add_hkey('KW_ARELDATE', value=areldate)
        # ------------------------------------------------------------------
        # copy data
        outfile.data = image
        # ------------------------------------------------------------------
        # log that we are saving rotated image
        wargs = [outfile.filename]
        # log: Saving rotated image in {0}
        WLOG(params, '', textentry('40-010-00009', args=wargs))
        # define multi lists
        data_list, name_list = [], []
        # snapshot of parameters
        if params['GLOBAL.PSNAPSHOT']:
            data_list += [params.snapshot_table(recipe, drsfitsfile=outfile)]
            name_list += ['PARAM_TABLE']
        # ------------------------------------------------------------------
        # writefits image to file
        outfile.write_multi(data_list=data_list, name_list=name_list,
                            block_kind=recipe.out_block_str,
                            runstring=recipe.runstring)
        # add to output files (for indexing)
        recipe.add_output_file(outfile)
        # index this file
        drs_startup.end_main(params, None, recipe, success=True, outputs='pp',
                             end=False)
        # ------------------------------------------------------------------
        # append to output storage in p
        # ------------------------------------------------------------------
        output_names.append(outfile.filename)
        if progress.active():
            progress.end()
        # ------------------------------------------------------------------
        # update recipe log file
        # ------------------------------------------------------------------
        log1.end()

    # ----------------------------------------------------------------------
    # End of main code
    # ----------------------------------------------------------------------
    return locals()


# =============================================================================
# Start of code
# =============================================================================
if __name__ == "__main__":
    # run main with no arguments (get from command line - sys.argv)
    ll = main()

# =============================================================================
# End of code
# =============================================================================
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_dark_spirou.py [obs dir] [ files]

Dark calibration recipe for SPIROU (Currently not used)

Created on 2019-03-23 at 13:01

@author: cook
"""
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
import apero as apero_pkg
from aperocore import drs_lang
from apero.core import drs_database
from apero.core import drs_file
from aperocore.core import drs_log
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.io import drs_image
from apero.science.calib import dark

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_dark_spirou.py'
__INSTRUMENT__ = 'SPIROU'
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
    Main function for apero_dark

    :param obs_dir: string, the night name sub-directory
    :param files: list of strings or string, the list of files to process
    :param kwargs: any additional keywords

    :type obs_dir: str
    :type files: list[str]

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
    return drs_startup.end_main(params, llmain, recipe, success)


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
    mainname = __NAME__ + '._main()'
    if progress.active():
        progress.mark(str(textentry('40-000-00901')))
    # get files
    infiles = params['INPUTS']['FILES'][1]
    # check qc
    infiles = drs_file.check_input_qc(params, infiles, 'dark files')
    # get list of filenames (for output)
    rawfiles = []
    for infile in infiles:
        rawfiles.append(infile.basename)
    # deal with input data from function
    if 'files' in params['DATA_DICT']:
        infiles = params['DATA_DICT']['files']
        rawfiles = params['DATA_DICT']['rawfiles']
        combine = params['DATA_DICT']['combine']
    # combine input images if required
    elif params['IMAGE.COMBINE_INPUT']:
        # get combined file
        cond = drs_file.combine(params, recipe, infiles, math='median')
        infiles = [cond[0]]
        combine = True
    else:
        combine = False
    # get the number of infiles
    num_files = len(infiles)
    # load the calibration database
    calibdbm = drs_database.CalibrationDatabase(params, recipe.shortname)
    calibdbm.load_db()
    # ----------------------------------------------------------------------
    # Loop around input files
    # ----------------------------------------------------------------------
    for it in range(num_files):
        if progress.active():
            progress.mark(str(textentry('40-000-00902', args=[it + 1])))
        # ------------------------------------------------------------------
        # add level to recipe log
        log1 = recipe.log.add_level(params, 'num', it)
        # ------------------------------------------------------------------
        # set up plotting (no plotting before this)
        recipe.plot.set_location(it)
        # print file iteration progress
        drs_startup.file_processing_update(params, it, num_files)
        # ge this iterations file
        infile = infiles[it]
        # get data from file instance
        image = infile.get_data(copy=True)
        # ------------------------------------------------------------------
        # Get basic image properties
        # ------------------------------------------------------------------
        # get image readout noise
        sigdet = infile.get_hkey('KW_RDNOISE')
        # get expsoure time
        exptime = infile.get_hkey('KW_EXPTIME')
        # get gain
        gain = params['IMAGE.EFFGAIN']
        # get data type
        dprtype = infile.get_hkey('KW_DPRTYPE', dtype=str)
        # ------------------------------------------------------------------
        # Dark exposure time check
        # ------------------------------------------------------------------
        # log the Dark exposure time
        margs = [exptime]
        # log: Dark Time = {0:.3f} s
        WLOG(params, 'info', textentry('40-011-10009', args=margs))
        # Quality control: make sure the exposure time is longer than
        #                  qc_dark_time
        if exptime < params['CAL.DARK.QC_DARK_TIME']:
            eargs = [params['CAL.DARK.QC_DARK_TIME']]
            # error: Dark exposure time too short (< {0:.1f} s)
            raise AperoCodedException(params, '09-011-00006', targs=eargs)
        # ------------------------------------------------------------------
        # Resize and rotate image
        # ------------------------------------------------------------------
        # convert NaNs to zeros
        nanmask = ~np.isfinite(image)
        image0 = np.where(nanmask, np.zeros_like(image), image)
        # resize blue image
        bkwargs = dict(xlow=params['CAL.DARK.X_BLUE_LOW'],
                       xhigh=params['CAL.DARK.X_BLUE_HIGH'],
                       ylow=params['CAL.DARK.Y_BLUE_LOW'],
                       yhigh=params['CAL.DARK.Y_BLUE_HIGH'])
        imageblue = drs_image.resize(image0, **bkwargs)
        # resize red image
        rkwargs = dict(xlow=params['CAL.DARK.X_RED_LOW'],
                       xhigh=params['CAL.DARK.X_RED_HIGH'],
                       ylow=params['CAL.DARK.Y_RED_LOW'],
                       yhigh=params['CAL.DARK.Y_RED_HIGH'])
        imagered = drs_image.resize(image0, **rkwargs)
        # ------------------------------------------------------------------
        # Dark Measurement
        # ------------------------------------------------------------------
        # Track the shared measurement across the full and regional images.
        if progress.active():
            progress.mark(str(textentry('40-000-00923')),
                          func='apero.science.calib.dark.measure_dark')
        # Log that we are doing dark measurement
        WLOG(params, '', textentry('40-011-00001'))
        # measure dark for whole frame
        out1 = dark.measure_dark(params, image, '40-011-00003')
        hist_full, med_full, dadead_full = out1
        # measure dark for blue part
        out2 = dark.measure_dark(params, imageblue, '40-011-00004')
        hist_blue, med_blue, dadead_blue = out2
        # measure dark for rede part
        out3 = dark.measure_dark(params, imagered, '40-011-00005')
        hist_red, med_red, dadead_red = out3
        # ------------------------------------------------------------------
        # Identification of bad pixels
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00907')),
                          func='apero.science.calib.dark.measure_dark_badpix')
        out = dark.measure_dark_badpix(params, image, nanmask)
        baddark, dadeadall = out
        # ------------------------------------------------------------------
        # Plots
        # ------------------------------------------------------------------
        recipe.plot('DARK_IMAGE_REGIONS', params=params, image=image,
                    med=med_full)
        recipe.plot('DARK_HISTOGRAM', params=params,
                    histograms=[hist_full, hist_blue, hist_red])
        # ------------------------------------------------------------------
        # Quality control
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00904')),
                          func='apero.science.calib.dark.dark_qc')
        qc_params, passed = dark.dark_qc(params, med_full, dadeadall, baddark)
        # update recipe log
        log1.add_qc(qc_params, passed)

        # ------------------------------------------------------------------
        # Save dark to file
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00905')),
                          func='apero.science.calib.dark.dark_write_files')
        wargs = [dprtype, infile, combine, rawfiles, dadead_full, med_full,
                 dadead_blue, med_blue, dadead_red, med_red, qc_params, image0]
        outfile = dark.dark_write_files(params, recipe, *wargs)

        # ------------------------------------------------------------------
        # Move to calibDB and update calibDB
        # ------------------------------------------------------------------
        if passed and params['INPUTS']['DATABASE']:
            calibdbm.add_calib_file(outfile)
        # ---------------------------------------------------------------------
        # if recipe is a reference and QC fail we generate an error
        # ---------------------------------------------------------------------
        if not passed and params['INPUTS']['REF']:
            eargs = [recipe.name]
            # error: QC failure of reference recipe: {0}
            raise AperoCodedException(params, '09-000-00011', targs=eargs)
        # ------------------------------------------------------------------
        # Summary plots
        # ------------------------------------------------------------------
        recipe.plot('SUM_DARK_IMAGE_REGIONS', params=params, image=image,
                    med=med_full)
        recipe.plot('SUM_DARK_HISTOGRAM', params=params,
                    histograms=[hist_full, hist_blue, hist_red])
        # ------------------------------------------------------------------
        # Construct summary document
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00906')),
                          func='apero.science.calib.dark.dark_summary')
        dark.dark_summary(recipe, it, params, dadead_full, med_full,
                          dadead_blue, med_blue, dadead_red, med_red, qc_params)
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
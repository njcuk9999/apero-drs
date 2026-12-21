#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_badpix_nirps_ha.py [obs dir] [flat files] [dark files]

Bad pixel calibration recipe for NIRPS HA

Created on 2019-05-13 at 11:04

@author: cook
"""
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
import apero as apero_pkg
from aperocore import drs_lang
from aperocore import math as mp
from apero.core import drs_database
from apero.core import drs_file
from aperocore.core import drs_log
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.io import drs_image
from apero.science.calib import background
from apero.science.calib import badpix

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_badpix_nirps_ha.py'
__INSTRUMENT__ = 'NIRPS_HA'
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
def main(obs_dir: Optional[str] = None, flatfiles: Optional[List[str]] = None,
         darkfiles: Optional[List[str]] = None, **kwargs: Any
         ) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_badpix

    :param obs_dir: string, the night name sub-directory
    :param flatfiles: list of strings or string, the list of flat files
    :param darkfiles: list of strings or string, the list of dark files
    :param kwargs: any additional keywords

    :keyword debug: int, debug level (0 for None)

    :returns: dictionary of the local space
    :rtype: dict
    """
    # assign function calls (must add positional)
    fkwargs = dict(obs_dir=obs_dir, flatfiles=flatfiles, darkfiles=darkfiles,
                   **kwargs)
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
    flatfiles = params['INPUTS']['FLATFILES'][1]
    darkfiles = params['INPUTS']['DARKFILES'][1]
    # check qc
    flat_files = drs_file.check_input_qc(params, flatfiles, 'flat files')
    darkfiles = drs_file.check_input_qc(params, darkfiles, 'dark files')
    # get list of filenames (for output)
    rawflatfiles, rawdarkfiles = [], []
    for infile in flatfiles:
        rawflatfiles.append(infile.basename)
    for infile in darkfiles:
        rawdarkfiles.append(infile.basename)
    # deal with input data from function
    if 'flatfiles' in params['DATA_DICT']:
        flatfiles = params['DATA_DICT']['flatfiles']
        darkfiles = params['DATA_DICT']['darkfiles']
        rawflatfiles = params['DATA_DICT']['rawflatfiles']
        rawdarkfiles = params['DATA_DICT']['rawdarkfiles']
        combine = params['DATA_DICT']['combine']
    # combine input images if required
    elif params['IMAGE.COMBINE_INPUT']:
        # get combined FLAT_FLAT file
        cout1 = drs_file.combine(params, recipe, flatfiles, math='median')
        flatfiles = [cout1[0]]
        # get combined DARK_DARK file (can be DARK_DARK_TEL or DARK_DARK_INT)
        cout2 = drs_file.combine(params, recipe, darkfiles, math='median',
                                 same_type=False)
        darkfiles = [cout2[0]]
        combine = True
    else:
        combine = False
    # warn user if lengths differ
    if len(flatfiles) != len(darkfiles):
        wargs = [len(flatfiles), len(darkfiles)]
        # error: Inconsistent number of input flat / dark files (No. flat={0},
        #     No. dark={1}) and combine set to False.
        raise AperoCodedException(params, '10-012-00001', targs=wargs)
    else:
        # get the number of files
        num_files = len(flatfiles)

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
        # get this iterations file
        flatfile = flatfiles[it]
        darkfile = darkfiles[it]
        # get data from file instance
        flat_image = flatfile.get_data(copy=True)
        dark_image = darkfile.get_data(copy=True)
        # ------------------------------------------------------------------
        # Normalise flat and median of flat
        # ------------------------------------------------------------------
        flat_med, flat_image = badpix.normalise_median_flat(params, flat_image)
        # ------------------------------------------------------------------
        # Locate bad pixels
        # ------------------------------------------------------------------
        # Both detection methods contribute to this progress phase.
        if progress.active():
            progress.mark(str(textentry('40-000-00907')))
        # Locate bad pixels from dark and flat
        bargs = [flat_image, flat_med, dark_image]
        badpixelmap_a, bstats_a = badpix.locate_bad_pixels(params, *bargs)
        # Locate bad pixels from full detector flat
        bargs = [flat_image]
        badpixelmap_b, bstats_b = badpix.locate_bad_pixels_full(params, *bargs)

        # ------------------------------------------------------------------
        # Combine bad pixel masks
        # ------------------------------------------------------------------
        bad_pixel_map = badpixelmap_a | badpixelmap_b
        # total number of bad pixels
        btotal = (mp.nansum(bad_pixel_map) / bad_pixel_map.size) * 100
        # log result
        # log: Fraction of total bad pixels: {0:.4f} %
        WLOG(params, '', textentry('40-012-00007', args=[btotal]))

        # ------------------------------------------------------------------
        # Plots
        # ------------------------------------------------------------------
        recipe.plot('BADPIX_MAP', badmap=bad_pixel_map)
        # the fraction flagged by each criterion and the flat deviation cut
        recipe.plot('SUM_BADPIX_STATS', stats_dark_flat=bstats_a,
                    stats_full=bstats_b, total=btotal, flat_image=flat_image,
                    flat_med=flat_med,
                    cut_ratio=params['CAL.BPIX.FLAT_CUT_RATIO'],
                    illum_cut=params['CAL.BPIX.ILLUM_CUT'])

        # ------------------------------------------------------------------
        # Flip images
        # ------------------------------------------------------------------
        if params['IMAGE.FLIP_INPUT']:
            # flip flat
            flat_image1 = drs_image.flip_image(params, flat_image)
            # flip bad pixel map
            bad_pixel_map1 = drs_image.flip_image(params, bad_pixel_map)
        else:
            flat_image1, bad_pixel_map1 = flat_image, bad_pixel_map

        # ------------------------------------------------------------------
        # Resize image
        # ------------------------------------------------------------------
        if params['IMAGE.RESIZE_IMAGE']:
            # get resize size
            sargs = dict(xlow=params['IMAGE.X_LOW'],
                         xhigh=params['IMAGE.X_HIGH'],
                         ylow=params['IMAGE.Y_LOW'],
                         yhigh=params['IMAGE.Y_HIGH'])
            # resize flat
            flat_image1 = drs_image.resize(flat_image1, **sargs)
            # resize bad pixel map
            bad_pixel_map1 = drs_image.resize(bad_pixel_map1, **sargs)
        else:
            flat_image1 = np.array(flat_image)
            bad_pixel_map1 = np.array(bad_pixel_map)

        # ------------------------------------------------------------------
        # Make sure the edge of large structures are taken care of
        # ------------------------------------------------------------------
        # expand large bad pixels
        bad_pixel_map3 = drs_image.expand_badpixelmap(params, bad_pixel_map1)

        # ------------------------------------------------------------------
        # Create background map mask
        # ------------------------------------------------------------------
        bargs = [flat_image1, bad_pixel_map3]
        backmap = background.create_background_map(params, *bargs)

        # ------------------------------------------------------------------
        # Quality control
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00904')),
                          func='apero.science.calib.badpix.quality_control')
        qc_params, passed = badpix.quality_control(params)
        # update recipe log
        log1.add_qc(qc_params, passed)

        # ----------------------------------------------------------------------
        # Save bad pixel mask
        # ----------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00905')),
                          func='apero.science.calib.badpix.write_files')
        wargs = [flatfile, darkfile, backmap, combine, rawflatfiles,
                 rawdarkfiles, bstats_a, bstats_b, btotal, bad_pixel_map3,
                 qc_params]
        badpixfile, backmapfile = badpix.write_files(params, recipe, *wargs)
        # ------------------------------------------------------------------
        # Move to calibDB and update calibDB
        # ------------------------------------------------------------------
        if passed and params['INPUTS']['DATABASE']:
            # construct database instance
            calibdbm = drs_database.CalibrationDatabase(params,
                                                        recipe.shortname)
            # load database
            calibdbm.load_db()
            # add calibration files
            calibdbm.add_calib_file(badpixfile)
            calibdbm.add_calib_file(backmapfile)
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
        recipe.plot('SUM_BADPIX_MAP', badmap=bad_pixel_map3)
        # ------------------------------------------------------------------
        # Construct summary document
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00906')),
                          func='apero.science.calib.badpix.summary')
        badpix.summary(recipe, it, params, bstats_a, bstats_b, btotal)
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

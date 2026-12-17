#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_mk_tellu_nirps_he.py [obs_dir] [files]

Creates a flattened transmission spectrum from a hot star observation.
The continuum is set to 1 and regions with too many tellurics for continuum
estimates are set to NaN and should not used for RV. Overall, the domain with
a valid transmission mask corresponds to the YJHK photometric bandpasses.
The transmission maps have the same shape as e2ds files. Ultimately, we will
want to retrieve a transmission profile for the entire nIR domain for generic
science that may be done in the deep water bands. The useful domain for RV
measurements will (most likely) be limited to the domain without very strong
absorption, so the output transmission files meet our pRV requirements in
terms of wavelength coverage. Extension of the transmission maps to the
domain between photometric bandpasses is seen as a low priority item.

Created on 2019-09-03 at 14:58

@author: cook
"""
from typing import Any, Dict, Tuple, Union

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
import apero as apero_pkg
from aperocore import drs_lang
from apero.core import drs_database
from aperocore.core import drs_log
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.science.calib import wave

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_mk_tellu_nirps_he.py'
__INSTRUMENT__ = 'NIRPS_HE'
__PACKAGE__ = apero_pkg.__NAME__
__version__ = apero_pkg.__version__
__authors__ = apero_pkg.__authors__
__date__ = apero_pkg.__date__
__release__ = apero_pkg.__release__
# Get Logging function
WLOG = drs_log.wlog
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
def main(**kwargs: Any) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_mk_tellu

    :param obs_dir: string, the night name sub-directory
    :param files: list of strings or string, the list of files to process
    :param kwargs: any additional keywords

    :keyword debug: int, debug level (0 for None)

    :returns: dictionary of the local space
    """
    # assign function calls (must add positional)
    fkwargs = dict(**kwargs)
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


    # TODO: find extracted sky_sky files (science fiber)

    # TODO: find extracted sky_sky files (reference fiber)


    # get the number of infiles
    num_files = len(infiles)
    # load the calibration and telluric databases
    calibdbm = drs_database.CalibrationDatabase(params, recipe.shortname)
    calibdbm.load_db()
    telludbm = drs_database.TelluricDatabase(params, recipe.shortname)
    telludbm.load_db()

    # ------------------------------------------------------------------
    # TODO: which infile/header?
    # load reference wavelength solution
    ref_wprops_sci = wave.get_wavesolution(params, recipe, ref=True,
                                           fiber=fiber, infile=infile,
                                           database=calibdbm)
    # ------------------------------------------------------------------
    # load reference wavelength solution
    ref_wprops_calib = wave.get_wavesolution(params, recipe, ref=True,
                                             fiber=fiber, infile=infile,
                                             database=calibdbm)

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
        infile = infiles[it]
        # get header from file instance
        header = infile.get_header()
        # get image
        image = infile.get_data(copy=True)
        # ------------------------------------------------------------------
        # check that file has valid DPRTYPE
        # ------------------------------------------------------------------
        dprtype = infile.get_hkey('KW_DPRTYPE', dtype=str)
        # if dprtype is incorrect skip
        if dprtype not in params['OBJ.TELL.GEN.ALLOWED_DPRTYPES']:
            # join allowed dprtypes
            allowed_dprtypes = ', '.join(params['OBJ.TELL.GEN.ALLOWED_DPRTYPES'])
            # log that we are skipping
            wargs = [dprtype, recipe.name, allowed_dprtypes, infile.basename]
            # warning: DPRTYPE = ‘{0}’ is not valid for {1}. \n Allowed DPRTYPES
            #     are: {2} \n Skipping filename = {3}
            WLOG(params, 'warning', textentry('10-019-00001', args=wargs),
                 sublevel=4)
            # end log correctly
            log1.end()
            # continue
            continue
        # ---------------------------------------------------------------------
        # load wavelength solution for this fiber
        wprops = wave.get_wavesolution(params, recipe, fiber=fiber,
                                       infile=infile, database=calibdbm)
        # ---------------------------------------------------------------------

        # TODO: make sky cubes (with a lowpassfilter)

        # ---------------------------------------------------------------------
        # update recipe log file
        # ---------------------------------------------------------------------
        log1.end()

    # ---------------------------------------------------------------------
    # TODO: identify lines and erode/dilate

    # ---------------------------------------------------------------------
    # TODO: identify lines and erode/dilate

    # ---------------------------------------------------------------------
    # TODO: label lines

    # ---------------------------------------------------------------------
    # TODO: s1d magic grid

    # ---------------------------------------------------------------------
    # TODO: fill map with unique values and common ID for overlapping orders

    # ---------------------------------------------------------------------
    # TODO:construct the sky models in sci and ref

    # ---------------------------------------------------------------------
    # TODO: write to file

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
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_leak_ref_nirps_ha.py [obs dir]

APERO leak reference calibration recipe for NIRPS HA

Created on 2020-03-02 at 17:26

@author: cook
"""
from typing import Any, Dict, Optional, Tuple, Union

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
import apero as apero_pkg
from aperocore import drs_lang
from apero.core import drs_database
from aperocore.core import drs_log
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.science.calib import leak
from apero.science.extract import other as extother

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_leak_ref_nirps_ha.py'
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
# define extraction code to use
EXTRACT_NAME = 'apero_extract_nirps_ha.py'


# =============================================================================
# Define functions
# =============================================================================
# All recipe code goes in _main
#    Only change the following from here:
#     1) function calls  (i.e. main(arg1, arg2, **kwargs)
#     2) fkwargs         (i.e. fkwargs=dict(arg1=arg1, arg2=arg2, **kwargs)
#     3) config_main  outputs value   (i.e. None, pp, reduced)
# Everything else is controlled from recipe_definition
def main(obs_dir: Optional[str] = None, **kwargs: Any
         ) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_leak_ref_spirou.py

    :param obs_dir: str, the observation directory
    :param kwargs: any additional keywords

    :keyword debug: int, debug level (0 for None)

    :returns: dictionary of the local space
    """
    # assign function calls (must add positional)
    fkwargs = dict(obs_dir=obs_dir, **kwargs)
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
    # extract file type from inputs
    filetypes = params['INPUTS']['FILETYPE']
    # get allowed dark types
    allowedtypes = params['CAL.LEAK.ALLOWED_REF_TYPES']
    # set up plotting (no plotting before this)
    recipe.plot.set_location()
    # load the calibration database
    calibdbm = drs_database.CalibrationDatabase(params, recipe.shortname)
    calibdbm.load_db()
    # ----------------------------------------------------------------------
    # Get all dark_fp files for directory
    # ----------------------------------------------------------------------
    infiles, rawfiles = leak.get_dark_fps(params, recipe)
    # get the number of infiles
    num_files = len(infiles)
    # ----------------------------------------------------------------------
    # Deal with no files found (use reference)
    if num_files == 0:
        # log that no dark fp were found for this night
        wargs = [params['OBS_DIR']]
        # warning: No dark fp files found for night={0}. Skipping leak
        #     reference.
        WLOG(params, 'warning', textentry('10-016-00025', args=wargs),
             sublevel=4)
        # update recipe log file
        recipe.log.end()
        # End of main code
        return locals()
    # ----------------------------------------------------------------------
    # set up plotting (no plotting before this)
    recipe.plot.set_location()
    # set up storage cube
    dark_fp_storage = dict()
    # set up storage of cprops (have to assume cprops constant for loop)
    cprops = None
    # ----------------------------------------------------------------------
    # Loop around input files
    # ----------------------------------------------------------------------
    for it in range(num_files):
        if progress.active():
            progress.mark(str(textentry('40-000-00902', args=[it + 1])))
        # add level to recipe log
        log1 = recipe.log.add_level(params, 'num', it)
        # print file iteration progress
        drs_startup.file_processing_update(params, it, num_files)
        # ge this iterations file
        infile = infiles[it]
        # get header from file instance
        header = infile.get_header()
        # ------------------------------------------------------------------
        # Get the dark_fp output e2ds filename and extract/read file
        # ------------------------------------------------------------------
        force_ext = params['INPUTS'].get(
            'FORCEEXT', params['CAL.LEAK.ALWAYS_EXTRACT'])
        eargs = [params, recipe, EXTRACT_NAME, infile, log1]
        darkfp_extfiles = extother.extract_leak_files(
            *eargs, always_extract=force_ext)
        # get list of basename for dark fp extracted files
        darkfp_extnames = []
        for fiber in darkfp_extfiles:
            if progress.active():
                progress.mark(str(textentry('40-000-00903', args=[fiber])))
            darkfp_extnames.append(darkfp_extfiles[fiber].basename)
        # ------------------------------------------------------------------
        # Process the extracted dark fp files for this extract
        # ------------------------------------------------------------------
        # print progress
        wargs = [', '.join(darkfp_extnames)]
        # log: Correcting leakage in reference for files: \n {0}
        WLOG(params, '', textentry('40-016-00024', args=wargs))
        # Track the correction before collecting results by fiber.
        if progress.active():
            progress.mark(str(textentry('40-000-00930')),
                          func='apero.science.calib.leak.correct_ref_dark_fp')
        cout = leak.correct_ref_dark_fp(params, darkfp_extfiles)
        dark_fp_extcorr, cprops = cout
        # ------------------------------------------------------------------
        # add to storage
        for fiber in dark_fp_extcorr:
            if progress.active():
                progress.mark(str(textentry('40-000-00903', args=[fiber])))
            if fiber in dark_fp_storage:
                dark_fp_storage[fiber].append(dark_fp_extcorr[fiber])
            else:
                dark_fp_storage[fiber] = [dark_fp_extcorr[fiber]]
        # end this log level
        log1.end()

    # ------------------------------------------------------------------
    # Produce super dark fp from median of all extractions
    # ------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00916')),
                  func='apero.science.calib.leak.ref_dark_fp_cube')
    dout = leak.ref_dark_fp_cube(params, recipe, dark_fp_storage)
    medcubes, medtables = dout
    # ------------------------------------------------------------------
    # Quality control
    # ------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00904')),
                  func='apero.science.calib.leak.qc_leak_ref')
    qc_params, passed = leak.qc_leak_ref(params, medcubes)
    # ------------------------------------------------------------------
    # Write super dark fp to file
    # ------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00905')),
                  func='apero.science.calib.leak.write_leak_ref')
    medcubes = leak.write_leak_ref(params, recipe, rawfiles, medcubes,
                                   medtables, qc_params, cprops)
    # ------------------------------------------------------------------
    # Move to calibDB and update calibDB
    # ------------------------------------------------------------------
    if passed and params['INPUTS']['DATABASE']:
        # loop around fibers
        for fiber in medcubes:
            if progress.active():
                progress.mark(str(textentry('40-000-00903', args=[fiber])))
            # get outfile
            outfile = medcubes[fiber]
            # copy the order profile to the calibDB
            calibdbm.add_calib_file(outfile)
    # ---------------------------------------------------------------------
    # if recipe is a reference and QC fail we generate an error
    # ---------------------------------------------------------------------
    if not passed:
        eargs = [recipe.name]
        # error: QC failure of reference recipe: {0}
        raise AperoCodedException(params, '09-000-00011', targs=eargs)
    # ------------------------------------------------------------------
    # update recipe log file
    # ------------------------------------------------------------------
    recipe.log.end()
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
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_dark_ref_nirps_ha.py

Dark reference calibration recipe for NIRPS HE

Created on 2019-03-23 at 13:01

@author: cook
"""
from typing import Any, Dict, Tuple, Union

import numpy as np

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
import apero as apero_pkg
from aperocore import drs_lang
from apero.core import drs_database
from aperocore.core import drs_log
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.utils import drs_utils
from apero.science.calib import dark

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_dark_ref_nirps_he.py'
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
    Main function for apero_dark_ref_spirou.py

    :param kwargs: any additional keywords

    :keyword debug: int, debug level (0 for None)

    :returns: dictionary of the local space
    :rtype: dict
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
    # extract file type from inputs
    filetypes = params['INPUTS']['FILETYPE']
    # get allowed dark types
    allowedtypes = params['CAL.DARK.ALLOWED_TYPES']
    # set up plotting (no plotting before this)
    recipe.plot.set_location()
    # load the calibration database
    calibdbm = drs_database.CalibrationDatabase(params, recipe.shortname)
    calibdbm.load_db()

    # ----------------------------------------------------------------------
    # Get all preprocessed dark files
    # ----------------------------------------------------------------------
    filenames = []
    # get the reference start and end date
    start_date = params['REF.FIND_STARTDATE']
    end_date = params['REF.FIND_ENDDATE']
    find_time_col = params['REF.FIND_TIMECOL']
    # check file type
    for filetype in filetypes:
        if filetype not in allowedtypes:
            # text: Invalid file type = '{0}'. \n function = {1}. \n Must be one
            #     of the following:
            emsg = textentry('01-001-00020', args=[filetype, mainname])
            for allowedtype in allowedtypes:
                emsg += '\n\t - "{0}"'.format(allowedtype)
            # error: Invalid file type = '{0}'. \n function = {1}. \n Must be
            #     one of the following:
            raise AperoCodedException(params, '01-001-00020',
                                      targs=[filetype,mainname],
                                      message=emsg)
        # get all "filetype" filenames
        files = drs_utils.find_files(params, block_kind='tmp',
                                     filters=dict(KW_DPRTYPE=filetype),
                                     start_date=start_date,
                                     end_date=end_date,
                                     time_column=find_time_col)
        # append to filenames
        filenames += list(files)
    # convert to numpy array
    filenames = np.array(filenames)

    # deal with no files found
    if len(filenames) == 0:
        eargs = [params['INPATH']]
        # error: No DARK_DARK files found in {0}
        raise AperoCodedException(params, '09-011-00005', targs=eargs)

    # ----------------------------------------------------------------------
    # Get all dark file properties
    # ----------------------------------------------------------------------
    dark_table = dark.construct_dark_table(params, list(filenames))
    # plot the dark files used (streamed as soon as they are known)
    recipe.plot('SUM_DARK_REF_FILES', dark_table=dark_table)

    # ----------------------------------------------------------------------
    # match files by date and median to produce reference dark
    # ----------------------------------------------------------------------
    # Track construction of the combined reference dark.
    if progress.active():
        progress.mark(str(textentry('40-000-00916')),
                      func='apero.science.calib.dark.construct_ref_dark')
    cargs = [params, dark_table]
    ref_dark, reffile = dark.construct_ref_dark(*cargs)
    # plot the reference dark and its pixel distribution
    recipe.plot('SUM_DARK_REF_IMAGE', image=ref_dark)
    # Have to update obs_dir while locked for all param dicts (do not copy)
    #     Note: do not use 'uparamdicts' unless you know what you are doing.
    ukwargs = dict(key='OBS_DIR', value='other', source=mainname)
    param_functions.update_paramdicts(params, recipe.params, WLOG.pin,
                                      **ukwargs)
    # ------------------------------------------------------------------
    # Quality control
    # ------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00904')),
                  func='apero.science.calib.dark.reference_qc')
    qc_params, passed = dark.reference_qc(params)
    # update recipe log
    recipe.log.add_qc(qc_params, passed)

    # ----------------------------------------------------------------------
    # Save reference dark to file
    # ----------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00905')),
                  func='apero.science.calib.dark.write_reference_files')
    outfile = dark.write_reference_files(params, recipe, reffile, ref_dark,
                                         dark_table, qc_params)

    # ------------------------------------------------------------------
    # Move to calibDB and update calibDB
    # ------------------------------------------------------------------
    if passed and params['INPUTS']['DATABASE']:
        calibdbm.add_calib_file(outfile)
    # ---------------------------------------------------------------------
    # if recipe is a reference and QC fail we generate an error
    # ---------------------------------------------------------------------
    if not passed:
        eargs = [recipe.name]
        # error: QC failure of reference recipe: {0}
        raise AperoCodedException(params, '09-000-00011', targs=eargs)
    # ------------------------------------------------------------------
    # Construct summary document
    # ------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00906')),
                  func='apero.science.calib.dark.reference_summary')
    dark.reference_summary(recipe, params, qc_params, dark_table)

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
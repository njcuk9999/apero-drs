#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_shape_ref_nirps_ha.py [obs dir] [FP_FP files]

APERO shape reference calibration recipe for NIRPS HE

Created on 2019-03-23 at 13:01

@author: cook
"""
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
from aperocore.constants import load_functions
import apero as apero_pkg
from aperocore import drs_lang
from apero.core import drs_database
from apero.core import drs_file
from aperocore.core import drs_log
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.utils import drs_utils
from apero.io import drs_table
from apero.science.calib import gen_calib
from apero.science.calib import localisation
from apero.science.calib import shape
from apero.instruments import select

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_shape_ref_nirps_he.py'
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
# alias pcheck
pcheck = param_functions.PCheck(wlog=WLOG)


# =============================================================================
# Define functions
# =============================================================================
# All recipe code goes in _main
#    Only change the following from here:
#     1) function calls  (i.e. main(arg1, arg2, **kwargs)
#     2) fkwargs         (i.e. fkwargs=dict(arg1=arg1, arg2=arg2, **kwargs)
#     3) config_main  outputs value   (i.e. None, pp, reduced)
# Everything else is controlled from recipe_definition
def main(obs_dir: Optional[str] = None, fpfiles: Optional[List[str]] = None,
         **kwargs: Any) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_shape_ref

    :param obs_dir: string, the night name sub-directory
    :param fpfiles: list of strings or string, the list of fp files
    :param kwargs: any additional keywords

    :keyword debug: int, debug level (0 for None)

    :returns: dictionary of the local space
    """
    # assign function calls (must add positional)
    fkwargs = dict(obs_dir=obs_dir, fpfiles=fpfiles, **kwargs)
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
    # set up plotting (no plotting before this)
    recipe.plot.set_location()
    # get pconst
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # get files
    fpfiles = params['INPUTS']['FPFILES'][1]
    # check qc
    fpfiles = drs_file.check_input_qc(params, fpfiles, 'fp files')
    # get list of filenames (for output)
    rawfpfiles = []
    # for infile in hcfiles:
    for infile in fpfiles:
        rawfpfiles.append(infile.basename)

    # set fiber we should use
    fiber = pcheck(params, 'CAL.SHAPE.REF_FIBER', func=mainname)
    # get science and reference fiber
    sci_fibers, ref_fiber = pconst.FIBER_KINDS()

    # get combined fpfile
    cout = drs_file.combine(params, recipe, fpfiles, math='median')
    fpfile = cout[0]

    # get the headers (should be the header of the first file in each)
    fpheader = fpfile.get_header()
    # load the calibration database
    calibdbm = drs_database.CalibrationDatabase(params, recipe.shortname)
    calibdbm.load_db()

    # ----------------------------------------------------------------------
    # Get localisation coefficients for fp file
    # ----------------------------------------------------------------------
    # storage for localisation properties
    lprops_all = dict()
    # loop around fibers and get all individual fiber coefficients
    for _fiber in params['CAL.FIBER.INDIVIDUAL']:
        if progress.active():
            progress.mark(str(textentry('40-000-00903', args=[_fiber])),
                          func='apero.science.calib.localisation.'
                               'get_coefficients')
        lprops_all[_fiber] = localisation.get_coefficients(params, recipe,
                                                           fpheader, _fiber,
                                                           database=calibdbm)

    # ------------------------------------------------------------------
    # Correction of fp file
    # ------------------------------------------------------------------
    # log process
    # log: Processing FP reference file
    WLOG(params, 'info', textentry('40-014-00001'))
    # calibrate file
    fpprops, fpimage = gen_calib.calibrate_ppfile(params, recipe, fpfile,
                                                  correctback=False)

    # ----------------------------------------------------------------------
    # Get all preprocessed fp files
    # ----------------------------------------------------------------------
    # get the reference start and end date
    start_date = params['REF.FIND_STARTDATE']
    end_date = params['REF.FIND_ENDDATE']
    find_time_col = params['REF.FIND_TIMECOL']
    # check file type
    filetype = fpprops['DPRTYPE']
    if filetype not in params['CAL.SHAPE.ALLOWED_FP_TYPES']:
        # text: Invalid file type = '{0}'. \n function = {1}. \n Must be one of
        #     the following:
        emsg = textentry('01-001-00020', args=[filetype, mainname])
        for allowedtype in params['CAL.SHAPE.ALLOWED_FP_TYPES']:
            emsg += '\n\t - "{0}"'.format(allowedtype)
        # error: Invalid file type = '{0}'. \n function = {1}. \n Must be one of
        #     the following:
        raise AperoCodedException(params, '01-001-00020', 
                                  targs=[filetype, mainname], message=emsg)
    # get all "filetype" filenames
    filenames = drs_utils.find_files(params, block_kind='tmp',
                                     filters=dict(KW_DPRTYPE=filetype),
                                     start_date=start_date,
                                     end_date=end_date,
                                     time_column=find_time_col)
    # convert to numpy array
    filenames = np.array(filenames)

    # ----------------------------------------------------------------------
    # Obtain FP reference (from file or calculate)
    # ----------------------------------------------------------------------
    # deal with having a fp reference assigned by user
    cond1 = 'FPREF' in params['INPUTS']
    # if we have fpref defined in inputs load from file - DEBUG ONLY
    if cond1 and (params['INPUTS']['FPREF'] not in [None, 'None', '']):
        # can use from calibDB by setting to 1 or True
        if params['INPUTS']['FPREF'] in ['1', 'True']:
            filename = None
        else:
            filename = params['INPUTS']['FPREF'][0][0]
        # do stuff
        fpkwargs = dict(header=fpfile.get_header(), filename=filename,
                        database=calibdbm)
        # read fpref file
        reffp_file, ref_fp = shape.get_ref_fp(params, recipe, **fpkwargs)
        # read table
        fp_table = drs_table.read_table(params, reffp_file, fmt='fits')
    else:
        # ----------------------------------------------------------------------
        # Get all fp file properties
        # ----------------------------------------------------------------------
        fp_table = shape.construct_fp_table(params, list(filenames))
        # ----------------------------------------------------------------------
        # match files by date and median to produce reference fp
        # ----------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00916')),
                          func='apero.science.calib.shape.construct_ref_fp')
        cargs = [params, recipe, fpprops['DPRTYPE'], fp_table, fpimage]
        # fpcube, fp_table = shape.construct_REF_FP(*cargs)
        ref_fp, fp_table = shape.construct_ref_fp(*cargs)
        # log process (reference construction complete + number of groups added)
        # wargs = [len(fpcube)]
        # WLOG(params, 'info', textentry('40-014-00011', args=wargs))
        # sum the cube to make fp data
        # ref_fp = np.sum(fpcube, axis=0)

    # ----------------------------------------------------------------------
    # Calculate dx shape map
    # ----------------------------------------------------------------------
    # Track the displacement maps calculated for both fibers.
    if progress.active():
        progress.mark(str(textentry('40-000-00917')),
                      func='apero.science.calib.shape.calculate_dxmap')
    # calculate the dx map for fiber A
    cargs_a = [ref_fp, dict(A=lprops_all[sci_fibers[0]])]
    dout = shape.calculate_dxmap(params, recipe, *cargs_a, fiber=sci_fibers[0])
    dxmap_a, max_dxmap_std_a, max_dxmap_info_a, dxrms_a = dout
    # calculate the dx map for fiber B
    cargs_b = [ref_fp, dict(A=lprops_all[ref_fiber])]
    dout = shape.calculate_dxmap(params, recipe, *cargs_b, fiber=ref_fiber)
    dxmap_b, max_dxmap_std_b, max_dxmap_info_b, dxrms_b = dout
    # we sum dxmap_a and dxmap_b
    dxmap = dxmap_a + dxmap_b

    # ----------------------------------------------------------------------
    # Calculate dy shape map
    # ----------------------------------------------------------------------
    dymap = shape.calculate_dymap(params, recipe, ref_fp, fpheader)

    # ----------------------------------------------------------------------
    # Need to straighten the dxmap
    # ----------------------------------------------------------------------
    # copy it first
    dxmap0 = np.array(dxmap)
    # straighten dxmap
    dxmap = shape.ea_transform(params, dxmap, dymap=dymap)

    # ----------------------------------------------------------------------
    # Need to straighten the hc data and fp data for debug
    # ----------------------------------------------------------------------
    # log progress (applying transforms)
    # log: Shape map-making complete. Applying transforms.
    WLOG(params, '', textentry('40-014-00025'))
    # apply the dxmap and dymap
    fpimage2 = shape.ea_transform(params, fpimage, dxmap=dxmap, dymap=dymap)

    # ------------------------------------------------------------------
    # Quality control
    # ------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00904')),
                  func='apero.science.calib.shape.shape_ref_qc')
    qc_params, passed = shape.shape_ref_qc(params)
    # update recipe log
    recipe.log.add_qc(qc_params, passed)

    # ------------------------------------------------------------------
    # write files
    # ------------------------------------------------------------------
    fargs = [fpfile, None, rawfpfiles, None, dxmap, dymap, ref_fp,
             fp_table, fpprops, dxmap0, fpimage, fpimage2, None, None,
             qc_params]
    outfiles = shape.write_shape_ref_files(params, recipe, *fargs)
    outfile1, outfile2, outfile3 = outfiles

    # ----------------------------------------------------------------------
    # Move to calibDB and update calibDB
    # ----------------------------------------------------------------------
    if passed and params['INPUTS']['DATABASE']:
        # add dxmap
        calibdbm.add_calib_file(outfile1)
        # add dymap
        calibdbm.add_calib_file(outfile2)
        # add reference fp file
        calibdbm.add_calib_file(outfile3)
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
                  func='apero.science.calib.shape.write_shape_ref_summary')
    shape.write_shape_ref_summary(recipe, params, fp_table, qc_params)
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
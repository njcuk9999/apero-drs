#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_shape_nirps_he.py [obs dir] [files]

APERO shape calibration recipe for NIRPS HE

Created on 2019-03-23 at 13:01

@author: cook
"""
from typing import Any, Dict, List, Optional, Tuple, Union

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
from apero.science.calib import gen_calib
from apero.science.calib import shape

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_shape_nirps_he.py'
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
def main(obs_dir: Optional[str] = None, files: Optional[List[str]] = None,
         **kwargs: Any) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_shape

    :param obs_dir: string, the night name sub-directory
    :param files: list of strings or string, the list of fp files
    :param kwargs: any additional keywords

    :keyword debug: int, debug level (0 for None)

    :returns: dictionary of the local space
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
    # must check fp files pass quality control
    infiles = gen_calib.check_fp_files(params, infiles)
    # check qc
    infiles = drs_file.check_input_qc(params, infiles, 'files')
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
        # get header from file instance
        header = infile.get_header()
        # ------------------------------------------------------------------
        # Correction of file
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00908')),
                          func='apero.science.calib.gen_calib.calibrate_ppfile')
        props, image = gen_calib.calibrate_ppfile(params, recipe, infile)
        # ------------------------------------------------------------------
        # Load reference fp, shape dxmap and dymap
        # ------------------------------------------------------------------
        fkwargs = dict(database=calibdbm)
        reffp_file, reffp_image = shape.get_ref_fp(params, recipe, header,
                                                   **fkwargs)
        # get shape x and shape x mjdmid
        sout = shape.get_shapex(params, recipe, header, **fkwargs)
        dxmap_file, dxtime, dxmap = sout
        # get shape y and shape y mjdmid
        sout = shape.get_shapey(params, recipe, header, **fkwargs)
        dymap_file, dytime, dymap = sout
        # ----------------------------------------------------------------------
        # Get transform parameters (transform image onto fpref)
        # ----------------------------------------------------------------------
        # Track the fit of this image onto the reference FP.
        if progress.active():
            progress.mark(str(textentry('40-000-00917')),
                          func='apero.science.calib.shape.'
                               'get_linear_transform_params')
        # log progress
        # log: Calculating transformation of image onto reference FP
        WLOG(params, '', textentry('40-014-00033'))
        # transform
        targs = [params, recipe, reffp_image, image]
        transform, xres, yres = shape.get_linear_transform_params(*targs)
        # ----------------------------------------------------------------------
        # For debug purposes straighten the image
        # ----------------------------------------------------------------------
        image2 = shape.ea_transform(params, image, transform, dxmap=dxmap,
                                    dymap=dymap)
        # remove the shape transform from DXMAP without self-applying DXMAP
        et_args = [params, dxmap, transform]
        et_kwargs = dict(dxmap=None, dymap=dymap)
        dxmap_no_shape = shape.ea_transform_reverse(*et_args, **et_kwargs)
        # ----------------------------------------------------------------------
        # Order profiles: straighten, reverse-transform, compute inverse maps
        # All products are embedded as SHAPEL extensions so apero_extract can
        # load them directly without recomputing per science frame.
        # ----------------------------------------------------------------------
        opargs = [params, recipe, header, image.shape,
                  transform, dxmap, dymap]
        oprofile_props = shape.compute_shape_order_profiles(
            *opargs, database=calibdbm)
        # ----------------------------------------------------------------------
        # Quality control
        # ----------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00904')),
                          func='apero.science.calib.shape.shape_local_qc')
        qc_params, passed = shape.shape_local_qc(params, transform, xres, yres)
        # update recipe log
        log1.add_qc(qc_params, passed)

        # ------------------------------------------------------------------
        # Writing shape to file
        # ------------------------------------------------------------------
        # push shape properties into dictionary
        sprops = dict(SHAPEX_FILE=dxmap_file, SHAPEX_TIME=dxtime,
                      SHAPEY_FILE=dymap_file, SHAPEY_TIME=dytime,
                      TRANSFORM=transform)
        # write to file (includes order profile and geometry extensions)
        outfile = shape.write_shape_local_files(params, recipe, infile, combine,
                                                rawfiles, props, sprops,
                                                image, image2, qc_params,
                                                dxmap_no_shape,
                                                oprofile_props=oprofile_props)
        # ------------------------------------------------------------------
        # Move to calibDB and update calibDB
        # ------------------------------------------------------------------
        if passed and params['INPUTS']['DATABASE']:
            # add shapel transforms
            calibdbm.add_calib_file(outfile)
        # ---------------------------------------------------------------------
        # if recipe is a reference and QC fail we generate an error
        # ---------------------------------------------------------------------
        if not passed and params['INPUTS']['REF']:
            eargs = [recipe.name]
            # error: QC failure of reference recipe: {0}
            raise AperoCodedException(params, '09-000-00011', targs=eargs)
        # ------------------------------------------------------------------
        # plot a zoom in of non-shifted vs shifted
        # ------------------------------------------------------------------
        pkwargs = dict(params=params, image=image, simage=image2)
        # debug plot
        recipe.plot('SHAPEL_ZOOM_SHIFT', **pkwargs)
        # summary plot
        recipe.plot('SUM_SHAPEL_ZOOM_SHIFT', **pkwargs)
        # ------------------------------------------------------------------
        # Construct summary document
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00906')),
                          func='apero.science.calib.shape.'
                               'write_shape_local_summary')
        shape.write_shape_local_summary(recipe, params, qc_params, it,
                                        transform)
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

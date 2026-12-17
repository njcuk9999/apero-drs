#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_mk_tellu_nirps_ha.py [obs_dir] [files]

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
from apero.science import extract
from apero.science import telluric
from apero.science.calib import wave
from apero.instruments import select

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_mk_tellu_nirps_ha.py'
__INSTRUMENT__ = 'NIRPS_HA'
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
def main(obs_dir: Optional[str] = None, files: Optional[List[str]] = None,
         **kwargs: Any) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_mk_tellu

    :param obs_dir: string, the night name sub-directory
    :param files: list of strings or string, the list of files to process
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
    # load the calibration and telluric databases
    calibdbm = drs_database.CalibrationDatabase(params, recipe.shortname)
    calibdbm.load_db()
    telludbm = drs_database.TelluricDatabase(params, recipe.shortname)
    telludbm.load_db()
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
        # ------------------------------------------------------------------
        # check that file objname is not in blacklist / is in whitelist
        # ------------------------------------------------------------------
        objname = infile.get_hkey('KW_OBJNAME', dtype=str)
        # get black list
        tellu_exclude_list = telluric.get_tellu_exclude_list(params, recipe)
        tellu_include_list = telluric.get_tellu_include_list(params, recipe)
        # if objname in blacklist then skip
        if objname in tellu_exclude_list:
            # log that we are skipping
            wargs = [infile.basename, params['KW_OBJNAME'][0], objname]
            # warning: File {0} is blacklisted ({1} = ‘{2}’) \n Skipping file.
            WLOG(params, 'warning', textentry('10-019-00002', args=wargs),
                 sublevel=2)
            # end log correctly
            log1.end()
            # continue
            continue
        elif objname not in tellu_include_list:
            # log that we are skipping
            args = [objname]
            # warning: Object='{0}' is not a valid telluric (hot) star.
            WLOG(params, 'warning', textentry('10-019-00009', args=args),
                 sublevel=2)
            # end log correctly
            log1.end()
            # continue
            continue
        else:
            # log that file is validated
            args = [objname, dprtype]
            # log: File validated: OBJECT={0} DPRTYPE={1}
            WLOG(params, 'info', textentry('40-019-00048', args=args))
        # ------------------------------------------------------------------
        # get fiber from infile
        fiber = infile.get_fiber(header=header)
        # ------------------------------------------------------------------
        # load reference wavelength solution for this fiber
        # get pseudo constants
        pconst = load_functions.load_pconfig(select.INSTRUMENTS)
        # deal with fibers that we don't have
        usefiber = pconst.FIBER_WAVE_TYPES(fiber)
        # ------------------------------------------------------------------
        # load reference wavelength solution
        refprops = wave.get_wavesolution(params, recipe, ref=True,
                                         fiber=fiber, infile=infile,
                                         database=calibdbm, rlog=log1)
        # ------------------------------------------------------------------
        # load wavelength solution for this fiber
        wprops = wave.get_wavesolution(params, recipe, fiber=fiber,
                                       infile=infile, database=calibdbm)
        # ------------------------------------------------------------------
        # Get template file (if available)
        # ------------------------------------------------------------------
        template_props = telluric.load_templates(params, recipe,
                                                 header, objname, fiber)
        # ------------------------------------------------------------------
        # Get barycentric corrections (BERV)
        # ------------------------------------------------------------------
        bprops = extract.get_berv(params, infile)
        # ------------------------------------------------------------------
        # Shift the template from reference wave solution --> night
        #     wave solution
        template_props = telluric.shift_template(params, recipe, image,
                                                 template_props, refprops,
                                                 wprops, bprops)
        # ------------------------------------------------------------------
        # mask bad regions
        # ------------------------------------------------------------------
        # Some regions cannot be telluric corrected and the data should be
        #   just set to NaNs to avoid bad corrections
        infile.data = telluric.mask_bad_regions(params, infile.data,
                                                wprops['WAVEMAP'],
                                                pconst=pconst)

        # ------------------------------------------------------------------
        # apply sky correction
        # ------------------------------------------------------------------
        if dprtype in params['OBJ.SKY_CORR.ALLOWED_DPRTYPES']:
            # correct sky using model and B fiber
            scprops = telluric.correct_sky_with_ref(params, recipe, infile,
                                                    wprops, rawfiles, combine,
                                                    calibdbm, telludbm)
            # update infile
            infile.data = scprops[f'CORR_EXT_{fiber}']
            # turn off cleaning of OH lines in pre-cleaning
            clean_ohlines = False
        else:
            # correct sky using model and B fiber
            scprops = telluric.correct_sky_no_ref(params, recipe, infile,
                                                  wprops, rawfiles, combine,
                                                  calibdbm, telludbm)
            # update infile
            infile.data = scprops[f'CORR_EXT_{fiber}']
            # turn off cleaning of OH lines in pre-cleaning
            clean_ohlines = False

        # ------------------------------------------------------------------
        # telluric pre-cleaning
        # ------------------------------------------------------------------
        tout = telluric.tellu_preclean(params, recipe, infile, wprops,
                                            fiber, rawfiles, combine,
                                            template_props=template_props,
                                            refprops=refprops,
                                            bprops=bprops,
                                            clean_ohlines=clean_ohlines,
                                            sky_props=scprops)
        tpreprops, template_props = tout
        # get variables out of tpreprops
        image1 = tpreprops['CORRECTED_E2DS']
        # ------------------------------------------------------------------
        # Normalize image by peak blaze
        # ------------------------------------------------------------------
        nargs = [image1, header, fiber]
        image1, nprops = telluric.normalise_by_pblaze(params, recipe, *nargs)

        # ------------------------------------------------------------------
        # Calculate telluric absorption
        # ------------------------------------------------------------------
        # Link progress to the function performing this section's work.
        if progress.active():
            progress.mark(str(textentry('40-000-00926')),
                         func='apero.science.telluric.mk_tellu.'
                               'calculate_tellu_res_absorption')
        cargs = [recipe, image1, template_props, header, refprops,
                 wprops, bprops, tpreprops]
        tellu_props = telluric.calculate_tellu_res_absorption(params, *cargs)
        # ------------------------------------------------------------------
        # Quality control
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00904')),
                         func='apero.science.telluric.mk_tellu.'
                             'mk_tellu_quality_control')
        pargs = [tellu_props, infile, tpreprops]
        qc_params, passed = telluric.mk_tellu_quality_control(params, *pargs)
        # update recipe log
        log1.add_qc(qc_params, passed)

        # ------------------------------------------------------------------
        # Save transmission map to file
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00905')),
                         func='apero.science.telluric.mk_tellu.'
                             'mk_tellu_write_trans_file')
        targs = [infile, rawfiles, fiber, combine, refprops,
                 nprops, tellu_props, tpreprops, qc_params]
        transfile = telluric.mk_tellu_write_trans_file(params, recipe, *targs)
        # ------------------------------------------------------------------
        # Add transmission map to telluDB
        # ------------------------------------------------------------------
        if np.all(qc_params[3]) and params['INPUTS']['DATABASE']:
            # copy the transmission map to telluDB
            telludbm.add_tellu_file(transfile)
        # ------------------------------------------------------------------
        # Construct summary document
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00906')))
        telluric.mk_tellu_summary(recipe, it, params, qc_params, tellu_props,
                                  fiber)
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
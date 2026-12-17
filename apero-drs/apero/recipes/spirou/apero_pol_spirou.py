#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_pol_spirou.py [obs dir] [files]

APERO polarimetry recipe for SPIROU

Created on 2019-11-25 at 16:44

@author: cook
"""
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
import apero as apero_pkg
from aperocore import drs_lang
from aperocore.core import drs_log
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.science.polar import gen_pol
from apero.science.polar import lsd

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_pol_spirou.py'
__INSTRUMENT__ = 'SPIROU'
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
    Main function for apero_pol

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

    # set polar exposures
    inputs = gen_pol.set_polar_exposures(params)
    # set up plotting (no plotting before this)
    recipe.plot.set_location()
    # get constants from params
    remove_continuum = params['OBJ.POL.GEN.REMOVE_CONT']
    normalize_stokesi = params['OBJ.POL.GEN.NORM_STOKES_I']
    clean_by_sigmaclip = params['OBJ.POL.GEN.CLEAN_BY_SIGCLIP']
    clean_nsig = params['OBJ.POL.GEN.NSIGCLIP']
    do_lsd_analysis = params['INPUTS']['LSD']
    drs_header = params['LOG.HEADER']
    # -------------------------------------------------------------------------
    # part 1: deal with input files and load data
    # -------------------------------------------------------------------------
    # log message: Part 1: loading input data
    WLOG(params, 'info', drs_header)
    # log: Part 1: loading input data
    WLOG(params, 'info', textentry('40-021-00012'))
    WLOG(params, 'info', drs_header)
    # TODO: decide here (or inside) which products to load from
    # TODO:   - add e.fits + t.fits + v.fits instead of reduced products
    # Link progress to the principal function used in each analysis phase.
    if progress.active():
        progress.mark(str(textentry('40-021-00012')),
                      func='apero.science.polar.gen_pol.apero_load_data')
    pprops, passed = gen_pol.apero_load_data(params, recipe, inputs)
    # if inputs did not pass we stop here
    if not passed:
        # log we are not continuing
        # print msg: Input data did not pass QC. Skipping
        #            (Use --noqccheck to force)'
        # warning: Input data did not pass QC. Skipping (use –noqccheck to
        #     force).
        WLOG(params, 'warning', textentry('10-021-00009'), sublevel=6)
        # flag that inputs failed QC
        recipe.log.update_flags(INPUTQC=False)
        # we have no polar qc
        recipe.log.no_qc()
        # end the logging
        recipe.log.end()
        # end the recipe
        return locals()
    # otherwise make sure the inputqc flag is True
    else:
        recipe.log.update_flags(INPUTQC=True)
        # we have no polar qc
        recipe.log.no_qc()
    # -------------------------------------------------------------------------
    # calculate polar times
    pprops = gen_pol.calculate_polar_times(pprops)

    # -------------------------------------------------------------------------
    # part 2: run polarimetry analysis
    # -------------------------------------------------------------------------
    # log progress: Part 2: Run polar analysis
    WLOG(params, 'info', drs_header)
    # log: Part 2: Run polar analysis
    WLOG(params, 'info', textentry('40-021-00013'))
    WLOG(params, 'info', drs_header)
    if progress.active():
        progress.mark(str(textentry('40-021-00013')),
                      func='apero.science.polar.gen_pol.calculate_polarimetry')
    pprops = gen_pol.calculate_polarimetry(params, pprops)
    pprops = gen_pol.calculate_stokes_i(params, pprops)

    # -------------------------------------------------------------------------
    # part 3: run analysis for continuum detection and removal
    # -------------------------------------------------------------------------
    # log progress: Part 3: Run continuum analysis
    WLOG(params, 'info', drs_header)
    # log: Part 3: Run continuum analysis
    WLOG(params, 'info', textentry('40-021-00014'))
    WLOG(params, 'info', drs_header)
    # calculate the continuum
    if progress.active():
        progress.mark(str(textentry('40-021-00014')),
                      func='apero.science.polar.gen_pol.calculate_continuum')
    pprops = gen_pol.calculate_continuum(params, recipe, pprops)
    # if we are removing polar continuum
    if remove_continuum:
        pprops = gen_pol.remove_continuum_polarization(params, pprops)
    else:
        # TODO: Eder needs to verify this is okay
        pprops['ORDER_CONT_POL'] = np.full_like(pprops['POL'], np.nan)
        pprops.set_source('ORDER_CONT_POL', mainname)
    # if we are
    if normalize_stokesi:
        pprops = gen_pol.normalize_stokes_i(params, pprops)
    else:
        # TODO: Eder needs to verify this is okay
        pprops['ORDER_CONT_FLUX'] = np.full_like(pprops['POL'], np.nan)
        pprops.set_source('ORDER_CONT_FLUX', mainname)

    # ----------------------------------------------------------------------
    # Apply sigma-clipping
    # ----------------------------------------------------------------------
    if clean_by_sigmaclip:
        # run the cleaning
        pprops = gen_pol.clean_polarimetry_data(pprops, sigclip=True,
                                                nsig=clean_nsig, overwrite=True)

    # -------------------------------------------------------------------------
    # part4: run lsd analysis
    # -------------------------------------------------------------------------
    # log progress: Part 4: Run LSD Analysis
    WLOG(params, 'info', drs_header)
    # log: Part 4: Run LSD Analysis
    WLOG(params, 'info', textentry('40-021-00015'))
    WLOG(params, 'info', drs_header)
    # run analysis
    if do_lsd_analysis:
        # run LSD analysis
        if progress.active():
            progress.mark(str(textentry('40-021-00015')),
                          func='apero.science.polar.lsd.lsd_analysis_wrapper')
        pprops = lsd.lsd_analysis_wrapper(params, pprops)

    # -------------------------------------------------------------------------
    # part5: quality control
    # -------------------------------------------------------------------------
    # log progress: Part 5: Quality Control
    WLOG(params, 'info', drs_header)
    # log: Part 5: Quality Control
    WLOG(params, 'info', textentry('40-021-00016'))
    WLOG(params, 'info', drs_header)
    # add quality control (currently empty)
    if progress.active():
        progress.mark(str(textentry('40-021-00016')),
                      func='apero.science.polar.gen_pol.quality_control')
    qc_params, passed = gen_pol.quality_control(params)

    # -------------------------------------------------------------------------
    # part6: Make S1D files
    # -------------------------------------------------------------------------
    # log progress: Part 6: Making S1D tables
    WLOG(params, 'info', drs_header)
    # log: Part 6: Making S1D tables
    WLOG(params, 'info', textentry('40-021-00017'))
    WLOG(params, 'info', drs_header)
    if progress.active():
        progress.mark(str(textentry('40-021-00017')),
                      func='apero.science.polar.gen_pol.make_s1d')
    s1dprops = gen_pol.make_s1d(params, recipe, pprops)

    # -------------------------------------------------------------------------
    # part6: writing files
    # -------------------------------------------------------------------------
    # log progress: Part 7: Writing files
    WLOG(params, 'info', drs_header)
    # log: Part 7: Writing files
    WLOG(params, 'info', textentry('40-021-00018'))
    WLOG(params, 'info', drs_header)

    # write polar files
    if progress.active():
        progress.mark(str(textentry('40-021-00018')),
                      func='apero.science.polar.gen_pol.write_files')
    wout = gen_pol.write_files(params, recipe, pprops, inputs, s1dprops,
                               qc_params)
    polfile, cfile, ctable = wout

    # save LSD data to fits
    if do_lsd_analysis:
        lsd.write_files(params, recipe, pprops, polfile, cfile, ctable)

    # -------------------------------------------------------------------------
    # part7: plots
    # -------------------------------------------------------------------------
    # log progress: Part 8: plots
    WLOG(params, 'info', drs_header)
    # log: Part 8: plots
    WLOG(params, 'info', textentry('40-021-00019'))
    WLOG(params, 'info', drs_header)
    # -------------------------------------------------------------------------
    # Debug plots:
    # -------------------------------------------------------------------------
    # plot continuum plots
    recipe.plot('POLAR_CONTINUUM', props=pprops)
    # plot polarimetry results
    recipe.plot('POLAR_RESULTS', props=pprops)
    # plot total flux (Stokes I)
    recipe.plot('POLAR_STOKES_I', props=pprops)
    # plot LSD analysis plot only if we did lsd analysis
    if do_lsd_analysis:
        # plot LSD analysis
        recipe.plot('POLAR_LSD', props=pprops)
    # -------------------------------------------------------------------------
    # Summary plots
    # -------------------------------------------------------------------------
    # TODO: Question: which plots should be summary plots?

    # write summary plot to disk
    # TODO: Add summary function
    # gen_pol.summary(params, recipe, qc_params, pprops)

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
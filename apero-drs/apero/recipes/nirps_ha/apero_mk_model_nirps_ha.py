#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
apero_mk_model_nirps_ha.py [obs dir] [files]

Takes the transmissions made in apero_mk_tellu and saves them as three
arrays that have the same shape as an e2ds (zero_residual, a dc offset of
residuals, a linear dependency with water absorption and a linear dependency
with dry absorption

Created on 2019-09-03 at 14:58

@author: cook
"""
from typing import Any, Dict, Tuple, Union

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
from apero.science import telluric
from apero.instruments import select

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_mk_model_nirps_ha.py'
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
def main(**kwargs: Any) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_mk_model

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
    # get psuedo constants
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # get fiber from parameters
    if 'FIBER' in params['INPUTS']:
        fiber = params['INPUTS']['FIBER']
    else:
        fiber = params['OBJ.TELLU.TEMPLATE.FIBER_TYPE']
    # load the telluric database
    telludbm = drs_database.TelluricDatabase(params, recipe.shortname)
    telludbm.load_db()
    # set up plotting (no plotting before this) -- must be after setting
    #   night name
    recipe.plot.set_location(0)
    # set observation directory (we have no info about filename)
    obs_dir = 'other'
    params.set(key='OBS_DIR', value='other', source=mainname)
    # ------------------------------------------------------------------
    # Load transmission files and header vectors
    # ------------------------------------------------------------------
    # load trans filenames
    transfiles = telluric.get_trans_files(params, recipe, None, fiber,
                                          database=telludbm)
    # get trans file type
    infiletype = drs_file.get_file_definition(params, 'TELLU_TRANS',
                                              block_kind='red')
    # get new copy of file definition
    infile = infiletype.newcopy(params=params, fiber=fiber)
    # set reference filename
    infile.set_filename(transfiles[-1])
    # read data
    infile.read_file()
    # get cube and header vectors
    transcube, transtable = telluric.make_trans_cube(params, transfiles)
    # ------------------------------------------------------------------
    # Calculate the model
    # ------------------------------------------------------------------
    # Link this progress phase to the model calculation.
    if progress.active():
        progress.mark(str(textentry('40-000-00914')),
                      func='apero.science.telluric.mk_tellu.make_trans_model')
    # create trans model parameter dictionary (with e2ds shaped out vectors)
    tprops = telluric.make_trans_model(params, transcube, transtable)

    # ----------------------------------------------------------------------
    # print/log quality control (all assigned previously)
    # ----------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00904')),
                      func='apero.science.telluric.mk_tellu.mk_model_qc')
    qc_params, passed = telluric.mk_model_qc(params)
    # update recipe log
    recipe.log.add_qc(qc_params, passed)

    # ------------------------------------------------------------------
    # Plot and save
    # ------------------------------------------------------------------
    # plot model (debug)
    recipe.plot('MKTELLU_MODEL', tprops=tprops)
    # plot model (summary)
    recipe.plot('SUM_MKTELLU_MODEL', tprops=tprops)
    # save model
    if progress.active():
        progress.mark(str(textentry('40-000-00905')),
                      func='apero.science.telluric.mk_tellu.mk_write_model')
    model_file = telluric.mk_write_model(params, recipe, infile, tprops,
                                         transtable, fiber, qc_params)
    # add to telluric database
    if passed:
        # copy the big cube median to the calibDB
        telludbm.add_tellu_file(model_file)

    # ----------------------------------------------------------------------
    # Construct summary document
    # ----------------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00906')),
                      func='apero.science.telluric.mk_tellu.mk_model_summary')
    telluric.mk_model_summary(recipe, params, qc_params, tprops)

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
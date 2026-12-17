#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Run the LBL reference code

- symlinks files

Arguments: None

Created on 2023-08-09 at 11:14

@author: cook
"""
import sys
from typing import Any, Dict, Optional, Tuple, Union

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
import apero as apero_pkg
from aperocore import drs_lang
from aperocore.core import drs_log
from apero.instruments.spirou import file_definitions as files
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.science.velocity import gen_lbl

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_lbl_mask_nirps_ha.py'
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
def main(objname: Optional[str] = None,
         **kwargs: Any) -> Union[Dict[str, Any], Tuple[DrsRecipe, ParamDict]]:
    """
    Main function for apero_lbl_compute

    :param obs_dir: string, the night name sub-directory
    :param files: list of strings or string, the list of files to process
    :param kwargs: any additional keywords

    :keyword debug: int, debug level (0 for None)

    :returns: dictionary of the local space
    """
    # assign function calls (must add positional)
    fkwargs = dict(objname=objname, **kwargs)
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
    # get program name
    if params['INPUTS']['PROGRAM'] not in ['None', None, '']:
        program = params['INPUTS']['PROGRAM']
    else:
        program = None
    # get object name
    objname = params['INPUTS']['OBJNAME']
    # get the objects for which to calculate a template
    recal_template = params['OBJ.LBL.RECAL_TEMPLATES']
    # set up arguments for lbl
    kwargs = dict()
    kwargs['instrument'] = params['OBS.INSTRUMENT']
    kwargs['data_dir'] = params['PATH.LBL']
    kwargs['data_source'] = 'APERO'
    skip_done = gen_lbl.do_skip(params, 'LBL_MASK')
    kwargs['program'] = program
    # deal with data type
    if objname in params['OBJ.LBL.SPECIFIC_DTYPES']:
        data_type = objname
        # Just set Teff to room temperature for non-science data
        teff = 300
    else:
        data_type = 'SCIENCE'
        # get teff for this object
        teff = gen_lbl.find_teff(params, recipe.shortname, objname)
    # -------------------------------------------------------------------------
    # try to import lbl (may not exist)
    try:
        from lbl.recipes import lbl_template
        from lbl.recipes import lbl_mask
        # remove any current arguments from sys.argv
        sys.argv = [__NAME__]
    except ImportError:
        # error: Cannot run LBL (not installed) please install LBL
        raise AperoCodedException(params, '09-022-00001')
    # -------------------------------------------------------------------------
    # setup object and template names
    object_science = str(objname)
    object_comparison = str(objname)
    # Track the external LBL template entry point.
    if progress.active():
        progress.mark(str(textentry('40-000-00924')),
                      func='lbl.recipes.lbl_template.main')
    try:
        # print progress
        margs = [object_science, object_comparison]
        # log: Running LBL template for {0}_{1}
        WLOG(params, 'info', textentry('40-022-00008', args=margs))
        # run compute
        lblrtn = lbl_template.main(object_science=object_science,
                                   object_comparison=object_comparison,
                                   overwrite=False, data_type=data_type,
                                   **kwargs)
        # log messages from lbl
        gen_lbl.add_log(params, lblrtn)
        # add output file(s) to database (no tempname used as
        # template=objname)
        gen_lbl.add_output(params, recipe, header_fits_file=None,
                           drsfile=files.lbl_template_file,
                           objname=object_science, tempname='')

    except Exception as e:
        eargs = [object_science, object_comparison, type(e), str(e)]
        # error: LBL Template Exception [{0}_{1}] {2}: {3}
        raise AperoCodedException(params, '09-022-00002', targs=eargs)
    # -------------------------------------------------------------------------
    # setup object and template names
    object_science = str(objname)
    object_comparison = str(objname)
    # Track the external LBL mask entry point.
    if progress.active():
        progress.mark(str(textentry('40-000-00925')),
                      func='lbl.recipes.lbl_mask.main')
    try:
        # print progress
        margs = [object_science, object_comparison]
        # log: Running LBL mask for {0}_{1}
        WLOG(params, 'info', textentry('40-022-00009', args=margs))
        # run compute
        lblrtn = lbl_mask.main(object_science=object_science,
                               object_comparison=object_comparison,
                               object_teff=teff,
                               skip_done=skip_done, data_type=data_type,
                               **kwargs)
        # log messages from lbl
        gen_lbl.add_log(params, lblrtn)
        # get mask type
        lblparams = lblrtn['inst'].params
        # get the in suffix (mask type) based on lbl data type from lbl params
        mask_type = lblparams[f'{data_type.upper()}_MASK_TYPE']
        insuffix = f'_{mask_type}'
        # add output file(s) to database (no tempname used as
        # template=objname)
        gen_lbl.add_output(params, recipe, header_fits_file=None,
                           drsfile=files.lbl_mask_file,
                           insuffix=insuffix,
                           objname=object_science, tempname='')
    except Exception as e:
        eargs = [object_science, object_comparison, type(e), str(e)]
        # error: LBL Mask Exception [{0}_{1}] {2}: {3}
        raise AperoCodedException(params, '09-022-00003', targs=eargs)
    # --------------------------------------------------------------
    # Quality control
    # --------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00904')),
                      func='apero.science.velocity.gen_lbl.lbl_mask_qc')
    qc_params, passed = gen_lbl.lbl_mask_qc(params)
    # update recipe log
    recipe.log.add_qc(qc_params, passed)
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
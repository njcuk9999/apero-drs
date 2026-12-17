#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Run the LBL compute for:
 - science=object template=object
 - science=object template=friend

Arguments:
 - object

Created on 2023-08-09 at 11:14

@author: cook
"""
import os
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
__NAME__ = 'apero_lbl_compute_nirps_he.py'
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
    # set up arguments for lbl
    kwargs = dict()
    kwargs['instrument'] = params['OBS.INSTRUMENT']
    kwargs['data_dir'] = params['PATH.LBL']
    kwargs['data_source'] = 'APERO'
    kwargs['skip_done'] = gen_lbl.do_skip(params, 'LBL_COMPUTE')
    kwargs['program'] = program
    kwargs['RESPROJ_TABLES'] = gen_lbl.dtemp(params)
    # deal with data type
    if objname in params['OBJ.LBL.SPECIFIC_DTYPES']:
        data_type = objname
    else:
        data_type = 'SCIENCE'
    # add the iteration and total number of iterations keyword
    kwargs['iteration'] = params['INPUTS']['ITERATION']
    kwargs['total'] = params['INPUTS']['TOTAL']
    # -------------------------------------------------------------------------
    # try to import lbl (may not exist)
    try:
        from lbl.recipes import lbl_compute
        # remove any current arguments from sys.argv
        sys.argv = [__NAME__]
    except ImportError:
        # error: Cannot run LBL (not installed) please install LBL
        raise AperoCodedException(params, '09-022-00001')
    # -------------------------------------------------------------------------
    # store errors for reporting later
    errors = []
    # -------------------------------------------------------------------------
    # setup object and template names
    object_science = str(objname)
    object_comparison = str(objname)
    # Track the external LBL compute entry point.
    if progress.active():
        progress.start(str(textentry('40-000-00918')),
                       func='lbl.recipes.lbl_compute.main')
    try:
        # print progress
        margs = [object_science, object_comparison]
        # log: Running LBL compute for {0}_{1}
        WLOG(params, 'info', textentry('40-022-00007', args=margs))
        # run compute
        lblself = lbl_compute.main(object_science=object_science,
                                   object_comparison=object_comparison,
                                   data_type=data_type, **kwargs)
        # log messages from lbl
        gen_lbl.add_log(params, lblself)
        # get science files
        science_files = lblself['science_files']
        # add output file(s) to database
        for science_file in science_files:
            # get science file base name
            basename = os.path.basename(science_file)
            # remove .fits from basename
            basename = basename.replace('.fits', '')
            # add to database
            gen_lbl.add_output(params, recipe, header_fits_file=None,
                               drsfile=files.lbl_fits_file,
                               inprefix=basename,
                               objname=object_science,
                               tempname=object_comparison)
    except Exception as e:
        # TODO: Move to language database
        emsg = 'LBL Compute Exception [{0}_{1}] {2}: {3}'
        eargs = [object_science, object_comparison, type(e), str(e)]
        errors.append(emsg.format(*eargs))
        if progress.active():
            progress.end('failed', errors[-1])
    else:
        if progress.active():
            progress.end()
    # -------------------------------------------------------------------------
    # stop here if we do not have a science frame
    if data_type != 'SCIENCE':
        # Quality control
        if progress.active():
            progress.mark(str(textentry('40-000-00904')),
                          func='apero.science.velocity.gen_lbl.lbl_compile_qc')
        qc_params, passed = gen_lbl.lbl_compile_qc(params)
        # update recipe log
        recipe.log.add_qc(qc_params, passed)
        # report errors
        if len(errors) > 0:
            raise AperoCodedException(params, message='\n\n'.join(errors))
        # End of main code
        return locals()
    # -------------------------------------------------------------------------
    # get friend for this object name
    friend = gen_lbl.find_friend(params, recipe.shortname, objname)
    # setup object and template names
    object_science = str(objname)
    object_comparison = str(friend)
    # run lbl compute for friend
    if progress.active():
        progress.start(str(textentry('40-000-00919')),
                       func='lbl.recipes.lbl_compute.main')
    try:
        # print progress
        margs = [object_science, object_comparison]
        # log: Running LBL compute for {0}_{1}
        WLOG(params, 'info', textentry('40-022-00007', args=margs))
        # run compute
        lblfriend = lbl_compute.main(object_science=object_science,
                                     object_comparison=object_comparison,
                                     data_type=data_type, **kwargs)
        # log messages from lbl
        gen_lbl.add_log(params, lblfriend)
        # get science files
        science_files = lblfriend['science_files']
        # add output file(s) to database
        for science_file in science_files:
            # get science file base name
            basename = os.path.basename(science_file)
            # remove .fits from basename
            basename = basename.replace('.fits', '')
            # add to database
            gen_lbl.add_output(params, recipe, header_fits_file=None,
                               drsfile=files.lbl_fits_file,
                               inprefix=basename,
                               objname=object_science,
                               tempname=object_comparison)
    except Exception as e:
        emsg = 'LBL Compute Exception [{0}_{1}] {2}: {3}'
        eargs = [object_science, object_comparison, type(e), str(e)]
        errors.append(emsg.format(*eargs))
        if progress.active():
            progress.end('failed', errors[-1])
    else:
        if progress.active():
            progress.end()
    # --------------------------------------------------------------
    # Quality control
    # --------------------------------------------------------------
    if progress.active():
        progress.mark(str(textentry('40-000-00904')),
                      func='apero.science.velocity.gen_lbl.lbl_compile_qc')
    qc_params, passed = gen_lbl.lbl_compile_qc(params)
    # update recipe log
    recipe.log.add_qc(qc_params, passed)
    # ----------------------------------------------------------------------
    # report errors
    if len(errors) == 2:
        raise AperoCodedException(params, message='\n\n'.join(errors))
    elif len(errors) == 1:
        WLOG(params, 'warning', errors[0])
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
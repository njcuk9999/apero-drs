#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apero_pp_ref_nirps_he.py [obs dir]

APERO reference file preprocessing for NIRPS HE

Created on 2019-03-05 16:38

@author: ncook
"""
from typing import Any, Dict, Optional, Tuple, Union

import numpy as np

from aperocore.base import base
from aperocore import progress
from aperocore.constants import param_functions
import apero as apero_pkg
from aperocore import drs_lang
from apero.core import drs_database
from apero.core import drs_file
from aperocore.core import drs_log
from apero.instruments.nirps_ha import file_definitions
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.utils import drs_utils
from apero.science import preprocessing

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_pp_ref_nirps_ha.py'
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
# Raw prefix
RAW_PREFIX = file_definitions.raw_prefix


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
    Main function for apero_pp_ref

    :param obs_dir: string, the night name sub-directory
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
    return drs_startup.end_main(params, llmain, recipe, success, outputs='None')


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
    allowedtypes = params['PP.ALLOWED_PPM_TYPES']
    # set up plotting (no plotting before this)
    recipe.plot.set_location()

    # ----------------------------------------------------------------------
    # Get all raw reference files
    # ----------------------------------------------------------------------
    infiles, rawfiles = [], []
    # check file type
    for filetype in filetypes:
        # ------------------------------------------------------------------
        # check whether filetype is in allowed types
        if filetype not in allowedtypes:
            # text: Invalid file type = '{0}'. \n function = {1}. \n Must be one
            #     of the following:
            emsg = textentry('01-001-00020', args=[filetype, mainname])
            for allowedtype in allowedtypes:
                emsg += '\n\t - "{0}"'.format(allowedtype)
            # error: Invalid file type = '{0}'. \n function = {1}. \n Must be
            #     one of the following:
            raise AperoCodedException(params, '01-001-00020',
                                      targs=[filetype, mainname],
                                      message=emsg)
        # ------------------------------------------------------------------
        # check whether filetype is allowed for instrument
        rawfiletype = 'RAW_{0}'.format(filetype)
        # get definition
        fdkwargs = dict(block_kind='raw', required=False)
        rawfile = drs_file.get_file_definition(params, rawfiletype, **fdkwargs)
        # deal with defintion not found
        if rawfile is None:
            eargs = [filetype, recipe.name, mainname]
            # error: Filetype '{0}' is not valid for recipe={0} instrument={1}.
            #     \n Function = {2}
            raise AperoCodedException(params, '09-010-00001', targs=eargs)
        # ------------------------------------------------------------------
        # get the reference start and end date
        start_date = params['REF.FIND_STARTDATE']
        end_date = params['REF.FIND_ENDDATE']
        find_time_col = params['REF.FIND_TIMECOL']
        # get all "filetype" filenames
        files = drs_utils.find_files(params, block_kind='raw',
                                     filters=dict(KW_DPRTYPE=filetype,
                                                  OBS_DIR=params['OBS_DIR']),
                                     start_date=start_date,
                                     end_date=end_date,
                                     time_column=find_time_col)
        # create infiles
        for filename in files:
            infile = rawfile.newcopy(filename=filename, params=params)
            # read file
            infile.read_file()
            # fix header
            infile = drs_file.fix_header(params, infile)
            # append to storage
            infiles.append(infile)
            rawfiles.append(infile.basename)
    # get combined file
    cout = drs_file.combine(params, recipe, infiles, math='median')
    infiles = [cout[0]]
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
        # print file iteration progress
        drs_startup.file_processing_update(params, it, num_files)
        # get file for this iteration
        infile = infiles[it]
        # get image and header for this file
        image = infile.get_data()
        header = infile.get_header()
        # ------------------------------------------------------------------
        # Fix the nirps header
        # ------------------------------------------------------------------
        # certain keys may not be in some spirou files
        infile = drs_file.fix_header(params, infile)
        # ------------------------------------------------------------------
        # print progress
        # log: Constructing preprocessing reference mask (Filetype = {0})
        WLOG(params, '', textentry('40-010-00014', args=[infile.name]))
        # Track the detector function that constructs the order mask.
        if progress.active():
            progress.mark(str(textentry('40-000-00927')),
                          func=('apero.science.preprocessing.detector.'
                                'nirps_order_mask'))
        mask, props = preprocessing.nirps_order_mask(params, recipe,
                                                     image, header)
        # convert to integers
        mask = np.array(mask).astype(int)
        # ------------------------------------------------------------------
        # Save mask image
        # ------------------------------------------------------------------
        if progress.active():
            progress.mark(str(textentry('40-000-00905')))
        outfile = recipe.outputs['PP_REF'].newcopy(params=params)
        # construct out filename
        outfile.construct_filename(infile=infile)
        # copy keys from input file
        outfile.copy_original_keys(infile)
        # add version
        outfile.add_hkey('KW_PPVERSION', value=params['DRS.VERSION'])
        # add core values (that should be in all headers)
        outfile.add_core_hkeys(params)
        # add input filename
        outfile.add_hkey_1d('KW_INFILE1', values=rawfiles, dim1name='infile')
        # set used values from mask creation
        outfile.add_hkey('KW_PP_REF_NSIG', value=props['PP.PPM_MASK_NSIG'])
        # ------------------------------------------------------------------
        # copy data
        outfile.data = mask
        # ------------------------------------------------------------------
        # log that we are saving rotated image
        wargs = [outfile.filename]
        # log: Saving preprocessing reference mask: {0}
        WLOG(params, '', textentry('40-010-00015', args=wargs))
        # define multi lists
        data_list, name_list = [], []
        # snapshot of parameters
        if params['GLOBAL.PSNAPSHOT']:
            data_list += [params.snapshot_table(recipe, drsfitsfile=outfile)]
            name_list += ['PARAM_TABLE']
        # write image to file
        outfile.write_multi(data_list=data_list, name_list=name_list,
                            block_kind=recipe.out_block_str,
                            runstring=recipe.runstring)
        # add to output files (for indexing)
        recipe.add_output_file(outfile)
        # ------------------------------------------------------------------
        # add to calibration database
        # ------------------------------------------------------------------
        # copy the mask to the calibDB
        calibdbm.add_calib_file(outfile)
        # ------------------------------------------------------------------
        # update recipe log file
        # ------------------------------------------------------------------
        log1.end()

    # ----------------------------------------------------------------------
    # Create LED flat
    # ----------------------------------------------------------------------
    # add level to recipe log
    log2 = recipe.log.add_level(params, 'led', 0)
    # get raw file definitions
    raw_led_file = file_definitions.raw_led_led
    raw_dark_file = file_definitions.raw_dark_dark
    # get the reference start and end date
    start_date = params['REF.FIND_STARTDATE']
    end_date = params['REF.FIND_ENDDATE']
    find_time_col = params['REF.FIND_TIMECOL']
    # Track the detector function that creates the LED flat.
    if progress.active():
        progress.mark(str(textentry('40-000-00928')),
                      func=('apero.science.preprocessing.detector.'
                            'create_led_flat'))
    led_outfile = preprocessing.create_led_flat(params, recipe, raw_led_file,
                                                raw_dark_file, start_date,
                                                end_date, find_time_col)

    # ------------------------------------------------------------------
    # add LED flat to calibration database
    # ------------------------------------------------------------------
    # copy the mask to the calibDB
    calibdbm.add_calib_file(led_outfile)

    # end log2
    log2.end()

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
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
# CODE NAME HERE

# CODE DESCRIPTION HERE

Created on 2019-07-26 at 09:47

@author: cook
"""
from typing import Any, Dict, Union

import sys
import traceback

import apero as apero_pkg
from aperocore import drs_lang
from aperocore import progress
from apero.core import drs_database
from apero.core import drs_astrometrics
from aperocore.core import drs_log
from apero.utils import drs_startup
from apero.tools.module.database import manage_databases
from apero.tools.module.processing import drs_processing
from apero.tools.module.processing import drs_queue

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_processing.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero_pkg.__NAME__
__version__ = apero_pkg.__version__
__authors__ = apero_pkg.__authors__
__date__ = apero_pkg.__date__
__release__ = apero_pkg.__release__
# Get Logging function
WLOG = drs_log.wlog
# Get index database
FileIndexDatabase = drs_database.FileIndexDatabase
AstrometricDatabase = drs_astrometrics.AstrometricDatabase
# get text entry instance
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
def main(runfile: Union[str, None] = None,
         **kwargs: Any) -> Any:
    """
    Main function for apero_explorer.py

    :param runfile: str, the run file to run (see the /run/ folder)
    :param kwargs: additional keyword arguments

    :type runfile: str

    :keyword debug: int, debug level (0 for None)

    :returns: Startup result or recipe/parameters in debug mode.
    """
    # assign function calls (must add positional)
    fkwargs = dict(runfile=runfile, **kwargs)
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
    return drs_startup.end_main(params, llmain, recipe, success, outputs='None',
                                keys=['outlist'])


def __main__(recipe: Any, params: Any) -> Dict[str, Any]:
    """
    Main code: should only call recipe and params (defined from main)

    :param recipe: Recipe object created by startup.
    :param params: APERO parameter dictionary.
    :return: Local execution context, including the output list.
    """
    # ----------------------------------------------------------------------
    # Main Code
    # ----------------------------------------------------------------------
    mainname = __NAME__ + '._main()'
    # ----------------------------------------------------------------------
    # Mirror the external raw directory into PATH.RAW (if set)
    # ----------------------------------------------------------------------
    drs_processing.sync_external_raw(params)
    # get run file from inputs
    runfile = params['INPUTS']['RUNFILE']
    # set up drs group (for logging)
    groupname = drs_startup.group_name(params)

    # ----------------------------------------------------------------------
    # Deal with run file
    # ----------------------------------------------------------------------
    # deal with run file
    params, runtable = drs_startup.read_runfile(params, recipe, runfile,
                                                rkind='run')
    # reset sys.argv so it doesn't mess with recipes
    sys.argv = [__NAME__]
    drs_processing.log_processing_multiprocessing(params)

    # -------------------------------------------------------------------------
    # Send email about starting
    # -------------------------------------------------------------------------
    # send email if configured
    drs_processing.processing_email(params, 'start', __NAME__)
    # outlist storage
    outlist = dict()

    # -------------------------------------------------------------------------
    # everything else in a try (to log end email even with exception)
    try:
        # ----------------------------------------------------------------------
        # Update the object database (recommended only for full reprocessing)
        # ----------------------------------------------------------------------
        # progress: start a new sequential section
        if progress.active():
            progress.mark(str(textentry('40-000-00933')))
        # check that we have entries in the object database
        has_entries = manage_databases.object_db_populated(params,
                                                           recipe.shortname)
        # update the database if required
        if params['UPDATE_OBJ_DATABASE'] or not has_entries:
            manage_databases.validate_astrometric_yaml_archive(params)
        # load the object database
        objdbm = AstrometricDatabase(params, recipe.shortname)
        objdbm.load_db()
        # ----------------------------------------------------------------------
        # Update the reject database (recommended only for full reprocessing)
        # ----------------------------------------------------------------------
        # progress: start a new sequential section
        if progress.active():
            progress.mark(str(textentry('40-000-00934')))
        # check that we have entries in the object database
        has_entries = manage_databases.reject_db_populated(params, recipe)
        # update the database if required
        if params['UPDATE_REJECT_DATABASE'] or not has_entries:
            manage_databases.update_reject_database(params)
        # ---------------------------------------------------------------------
        # find all files via index database
        # ---------------------------------------------------------------------
        # progress: start a new sequential section
        if progress.active():
            progress.mark(str(textentry('40-000-00935')))
        # construct the index database instance
        findexdbm = FileIndexDatabase(params, recipe.shortname)
        findexdbm.load_db()
        # there are a few use cases where we want to skip updating the index
        #   database
        if params['UPDATE_FILEINDEX_DATABASE']:
            # force the parallel key to False here (should not be True
            #   before we run processing)
            params['INPUTS']['PARALLEL'] = False
            # update the index database (taking into account include/exclude
            #    lists) we have to loop around block kinds to prevent recipe
            #    from updating the index database every time a new recipe
            #    starts this is really important as we have disabled updating
            #    for parallel runs to make it more efficient
            drs_processing.update_index_db(params, recipe.shortname)
        # ----------------------------------------------------------------------
        # progress: start a new sequential section
        if progress.active():
            progress.mark(str(textentry('40-000-00936')))
        # fix the header data (object name, dprtype, mjdmid and trg_type etc)
        drs_processing.update_header_fix(params, recipe.shortname)
        # deal with pushing to the database
        drs_database.db_push(params)
        # ----------------------------------------------------------------------
        # progress: start a new sequential section
        if progress.active():
            progress.mark(str(textentry('40-000-00937')))
        # find all previous runs
        skiptable = drs_processing.generate_skip_table(params, recipe)

        # ----------------------------------------------------------------------
        # Generate run list
        # ----------------------------------------------------------------------
        rlist = drs_processing.generate_run_list(params, recipe, findexdbm,
                                                 runtable, skiptable)
        # deal with verification (end here)
        if params['INPUTS']['VERIFY']:
            # End of main code
            return locals()

        # ----------------------------------------------------------------------
        # Queue mode: add runs to the queue instead of processing them
        # ----------------------------------------------------------------------
        if drs_queue.queue_mode_active(params):
            # add the run list to the queue (grouped by what can be run
            #   together) - runs are written to the pending queue directory
            drs_queue.add_run_list_to_queue(params, rlist,
                                            drs_group=groupname)
            # send email if configured
            drs_processing.processing_email(params, 'end', __NAME__)
            # End of main code (do not process the run list)
            return locals()

        # ----------------------------------------------------------------------
        # Process run list
        # ----------------------------------------------------------------------
        # progress: start a new sequential section
        if progress.active():
            progress.mark(str(textentry('40-000-00938')))
        out = drs_processing.process_run_list(params, recipe.shortname,
                                              rlist, groupname)
        outlist, has_errors, ptime = out

        # ----------------------------------------------------------------------
        # Print timing
        # ----------------------------------------------------------------------
        drs_processing.display_timing(params, outlist, ptime)

        # ----------------------------------------------------------------------
        # Print out any errors
        # ----------------------------------------------------------------------
        if has_errors:
            drs_processing.display_errors(params, outlist)

        # ----------------------------------------------------------------------
        # Compile some useful information as summary
        # ----------------------------------------------------------------------
        drs_processing.save_stats(params, outlist)

        # ----------------------------------------------------------------------
        # Send email about finishing
        # ----------------------------------------------------------------------
        # send email if configured
        drs_processing.processing_email(params, 'end', __NAME__)

    except Exception as e:
        # ---------------------------------------------------------------------
        # Send email about finishing
        # ---------------------------------------------------------------------
        # get traceback
        string_trackback = traceback.format_exc()
        # send email if configured
        drs_processing.processing_email(params, 'end', __NAME__,
                                        tb=string_trackback)
        # raise exception
        raise e
    except KeyboardInterrupt as e:
        # ---------------------------------------------------------------------
        # Send email about finishing
        # ---------------------------------------------------------------------
        # get traceback
        string_trackback = traceback.format_exc()
        # send email if configured
        drs_processing.processing_email(params, 'end', __NAME__,
                                        tb=string_trackback)
        # raise exception
        raise e
    except SystemExit as e:
        # ---------------------------------------------------------------------
        # Send email about finishing
        # ---------------------------------------------------------------------
        # get traceback
        string_trackback = traceback.format_exc()
        # send email if configured
        drs_processing.processing_email(params, 'end', __NAME__,
                                        tb=string_trackback)
        # raise exception
        raise e

    # ----------------------------------------------------------------------
    # write output to file
    drs_processing.write_to_file(params, outlist)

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

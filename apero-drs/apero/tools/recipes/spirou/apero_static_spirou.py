#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
# CODE NAME HERE

# CODE DESCRIPTION HERE

Created on 2019-07-26 at 09:40

@author: cook
"""
import os
from typing import Any, Dict

import apero as apero_pkg
from aperocore import base
from aperocore import drs_lang
from aperocore.core import drs_log
from apero.utils import drs_startup
from apero.tools.module.static import static_detector
from apero.tools.module.static import static_wavelength
from apero.tools.module.static import drs_static
from apero.tools.module.setup import drs_assets
from aperocore.core import drs_text

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_static_spirou.py'
__INSTRUMENT__ = 'SPIROU'
__PACKAGE__ = apero_pkg.__NAME__
__version__ = apero_pkg.__version__
__authors__ = apero_pkg.__authors__
__date__ = apero_pkg.__date__
__release__ = apero_pkg.__release__
# Get Logging function
WLOG = drs_log.wlog
# Get the text types
textentry = drs_lang.textentry


# =============================================================================
# Define functions
# =============================================================================
def main(**kwargs: Any) -> Any:
    """
    Main function for apero_changelog.py

    :param kwargs: any additional keywords

    :returns: Startup result or recipe/parameters in debug mode.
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
    return drs_startup.end_main(params, llmain, recipe, success, outputs='None')


def __main__(recipe: Any, params: Any) -> Dict[str, Any]:
    """Run selected SPIROU static calibration checks.

    :param recipe: Recipe object created by startup.
    :param params: APERO parameter dictionary.
    :return: Local context containing the selected static mode and results.
    """
    # get static parameters from yaml file
    sparams = drs_static.load(params)
    custom_output_path = drs_static.has_custom_output_path(sparams)
    # get mode from yaml file
    mode = sparams['mode']
    # override mode with inputs (if set)
    if not drs_text.null_text(params['INPUTS']['MODE'], ['None', '', 'Null']):
        mode = params['INPUTS']['MODE']
    # force plots to be in interactive mode
    plot_mode = 1 if os.environ.get('APEROCORE_PLOT_STREAM_DIR') else 3
    params.set('GLOBAL.PLOT_MODE', value=plot_mode, source=__NAME__)
    # set up plotting (no plotting before this)
    recipe.plot.set_location()
    # -------------------------------------------------------------------------
    # first we must make sure our assets are up-to-date
    # -------------------------------------------------------------------------
    # now check whether we need to download the assets
    update_assets = False
    if not custom_output_path:
        update_assets = drs_assets.check_local_assets(params)
    # if they need updating, update them now
    if update_assets:
        # log: Updating APERO assets
        WLOG(None, 'info', textentry('40-521-00007'))
        drs_assets.update_local_assets(params,
                                       tarfile=params.get('TARFILE', None))

    # -------------------------------------------------------------------------
    # detector static files
    # -------------------------------------------------------------------------
    #    amplifier bias model
    #    detector flat full
    #    hotpix_pp
    if mode in ['detector', 'All']:
        static_detector.main(params, recipe, sparams)
    # --------------------------------------------------------------------------
    # telluric static files
    # --------------------------------------------------------------------------
    #    excess_emissivity
    #    tapas_all_sp
    if mode in ['telluric', 'All']:
        pass

    # --------------------------------------------------------------------------
    # wavelength calibrations
    # --------------------------------------------------------------------------
    #   hollow cathode catalogue
    #   cavity length ll fit
    #   initial wave ref
    if mode in ['wavelength', 'All']:
        static_wavelength.main(params, recipe, sparams)

    # --------------------------------------------------------------------------
    # Update remote files based on changes here (if user agrees)
    # --------------------------------------------------------------------------
    is_onboarding = os.environ.get('APERO_ONBOARDING') == '1'
    if not is_onboarding and not custom_output_path:
        drs_static.update_assets(params)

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

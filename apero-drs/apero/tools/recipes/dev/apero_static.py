#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Create the static calibrations of the selected instrument.

Modes (yaml "mode", overridden by --mode): detector (dark, LED, flat, dark
current and hot pixel statics), wavelength (HC catalogue, cavity file and a
first wavelength solution per fiber) or All.
"""
import os
import sys
from typing import Any, Dict

from aperocore import drs_lang
from aperocore.base import base as core_base
from aperocore.core import drs_log
from aperocore.core import drs_text

from apero.base import base
from apero.tools.module.setup import drs_assets
from apero.tools.module.static import drs_static
from apero.tools.module.static import static_detector
from apero.tools.module.static import static_wavelength
from apero.utils import drs_startup

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.recipes.dev.apero_static'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
# Get Logging function
WLOG = drs_log.wlog
# Get the text types
textentry = drs_lang.textentry


# =============================================================================
# Define functions
# =============================================================================
def main(**kwargs: Any) -> dict:
    """Run the registered static recipe for the selected profile.

    :param kwargs: Existing static recipe argument overrides.
    :return: Startup and recipe completion results.
    """
    instrument = core_base.IPARAMS['OBS.INSTRUMENT']
    definition = drs_static.recipe_definition(instrument)
    recipe, params = drs_startup.setup('apero_static.py', instrument,
                                       dict(kwargs), rmod=definition)
    result, success = drs_startup.run(__main__, recipe, params)
    return drs_startup.end_main(params, result, recipe, success,
                                outputs='None')


def __main__(recipe: Any, params: Any) -> Dict[str, Any]:
    """Run the selected static calibrations.

    :param recipe: Recipe object created by startup.
    :param params: APERO parameter dictionary.
    :return: Local context containing the selected static mode.
    """
    # get static parameters from yaml file
    sparams = drs_static.load(params)
    custom_output_path = drs_static.has_custom_output_path(sparams)
    # get mode from yaml file, overridden by the inputs (if set)
    mode = sparams['mode']
    if not drs_text.null_text(params['INPUTS']['MODE'], ['None', '', 'Null']):
        mode = params['INPUTS']['MODE']
    # plots are shown interactively, or streamed to the onboarding app
    plot_mode = 1 if os.environ.get('APEROCORE_PLOT_STREAM_DIR') else 3
    params.set('GLOBAL.PLOT_MODE', value=plot_mode, source=__NAME__)
    # set up plotting (no plotting before this)
    recipe.plot.set_location()
    # -------------------------------------------------------------------------
    # make sure the assets are up-to-date
    update_assets = False
    if not custom_output_path:
        update_assets = drs_assets.check_local_assets(params)
    if update_assets:
        # log: Updating APERO assets
        WLOG(None, 'info', textentry('40-521-00007'))
        drs_assets.update_local_assets(params,
                                       tarfile=params.get('TARFILE', None))
    # -------------------------------------------------------------------------
    # detector static files (amplifier bias model, detector flat, hot pixels)
    if mode in ['detector', 'All']:
        static_detector.main(params, recipe, sparams)
    # -------------------------------------------------------------------------
    # wavelength static files (HC catalogue, cavity file, wave solutions)
    if mode in ['wavelength', 'All']:
        static_wavelength.main(params, recipe, sparams)
    # -------------------------------------------------------------------------
    # update remote files based on changes here (if user agrees)
    is_onboarding = os.environ.get('APERO_ONBOARDING') == '1'
    if not is_onboarding and not custom_output_path:
        drs_static.update_assets(params)
    # -------------------------------------------------------------------------
    # End of main code
    # -------------------------------------------------------------------------
    return locals()


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    result = main()
    sys.exit(0 if result.get('success', True) else 1)

# =============================================================================
# End of code
# =============================================================================

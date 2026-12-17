#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run detector setup through the existing APERO static recipe.

TODO: replace instrument static entrypoints after their definitions have
been registered for every instrument. Keep their calibration implementation.
"""
import sys
from typing import Any

from apero.base import base
from aperocore.base import base as core_base
from apero.tools.recipes.spirou import apero_static_spirou
from apero.tools.module.static import drs_static
from apero.utils import drs_startup

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.recipes.dev.apero_static'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__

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
    result, success = drs_startup.run(apero_static_spirou.__main__, recipe,
                                     params)
    return drs_startup.end_main(params, result, recipe, success,
                                outputs='None')

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    result = main()
    sys.exit(0 if result.get('success', True) else 1)

# =============================================================================
# End of code
# =============================================================================
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Select and optionally copy a compact APERO raw-data set."""
from typing import Any, Dict, Union

import apero as apero_pkg
from apero.tools.module.processing import drs_data_set
from apero.utils import drs_startup

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_dataset.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero_pkg.__NAME__
__version__ = apero_pkg.__version__
__authors__ = apero_pkg.__authors__
__date__ = apero_pkg.__date__
__release__ = apero_pkg.__release__


# =============================================================================
# Define functions
# =============================================================================
def main(**kwargs: Any) -> Any:
    """Run the APERO mini-dataset recipe from the command line.

    :param kwargs: Additional recipe keyword arguments.
    :return: Startup objects in debug mode or the standard recipe result.
    """
    fkwargs = dict(**kwargs)
    recipe, params = drs_startup.setup(__NAME__, __INSTRUMENT__, fkwargs)
    if kwargs.get('DEBUG0000', False):
        return recipe, params
    llmain, success = drs_startup.run(__main__, recipe, params)
    return drs_startup.end_main(params, llmain, recipe, success,
                                outputs='None')


def __main__(recipe: Any, params: Any) -> Dict[str, Any]:
    """Delegate the dataset workflow to its processing module.

    :param recipe: Recipe object created by APERO startup.
    :param params: APERO parameter dictionary.
    :return: Local result containing the selected dataset summary.
    """
    dataset = drs_data_set.run_dataset(params, recipe)
    return locals()


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    ll = main()

# =============================================================================
# End of code
# =============================================================================

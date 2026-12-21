#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
The checkpointable steps of the static recipes (apero_static).

Only language entries are used here, so the onboarding tools can list the
steps without loading an APERO profile.

Created on 2026-12-19

@author: cook
"""
from typing import List, Tuple

from aperocore import drs_lang

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.static.static_steps.py'
# Get the text types
textentry = drs_lang.textentry
# the modules holding the work functions
STATIC_MODULE = 'apero.tools.module.static.'
PLOT_MODULE = 'apero.plotting.plot_functions.'


# =============================================================================
# Define functions
# =============================================================================
def detector_step_info() -> List[Tuple[str, str, str]]:
    """List the detector static steps in run order.

    The step labels are used both for the progress plan and for the
    progress marks, so they always match.

    :return: list of (key, step label, dotted path of the work function).
    """
    module = STATIC_MODULE + 'static_detector.'
    return [('median_dark', str(textentry('40-518-00901')),
             module + 'create_median_dark'),
            ('median_led', str(textentry('40-518-00902')),
             module + 'create_median_led'),
            ('high_pass_flat', str(textentry('40-518-00903')),
             module + 'create_high_pass_flat'),
            ('dark_current', str(textentry('40-518-00904')),
             module + 'create_dark_curr'),
            ('hotpix_map', str(textentry('40-518-00905')),
             module + 'create_hotpix_map'),
            ('update_repo', str(textentry('40-518-00907')),
             STATIC_MODULE + 'drs_static.update_repo')]


def wavelength_step_info() -> List[Tuple[str, str, str]]:
    """List the static wavelength steps in run order.

    The step labels are used both for the progress plan and for the
    progress marks, so they always match.

    :return: list of (key, step label, dotted path of the work function).
    """
    module = STATIC_MODULE + 'static_wavelength.'
    solver = STATIC_MODULE + 'static_coarse_solver.Solver.'
    return [('hc_catalogue', str(textentry('40-518-00910')),
             module + 'generate_hc_catalogue'),
            ('night_reduction', str(textentry('40-518-00911')),
             STATIC_MODULE + 'drs_static.get_q2ds_files'),
            ('ref_cavity', str(textentry('40-518-00912')),
             solver + 'search_cavity'),
            ('ref_solve', str(textentry('40-518-00913')),
             solver + 'solve'),
            ('other_fibers', str(textentry('40-518-00914')),
             solver + 'run_with_reference'),
            ('plots', str(textentry('40-518-00915')),
             PLOT_MODULE + 'plot_static_wave_plot'),
            ('products', str(textentry('40-518-00916')),
             module + 'package_wavesol'),
            ('update_repo', str(textentry('40-518-00907')),
             STATIC_MODULE + 'drs_static.update_repo')]


# =============================================================================
# Start of code
# =============================================================================
if __name__ == "__main__":
    print('Hello world')

# =============================================================================
# End of code
# =============================================================================

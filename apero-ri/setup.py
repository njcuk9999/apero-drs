#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Setup.py function - test stage - DO NOT USE

Created on 2019-01-17 at 15:24

@author: cook
"""
import sys
import os
from pathlib import Path

from setuptools import find_namespace_packages
from setuptools import setup

# =============================================================================
# Define variables
# =============================================================================
# Define script name
__NAME__ = 'setup.py'

# =============================================================================
# Define functions
# =============================================================================


# =============================================================================
# Start of code
# =============================================================================
# Main code here
if __name__ == "__main__":
    # ----------------------------------------------------------------------
    package_names = find_namespace_packages(
        include=['apero_ri', 'apero_ri.*']
    )
    setup(name='apero-drs',
          packages=package_names,
          # version=get_version(),
          # scripts=load_scripts(),
          include_package_data=True)


# =============================================================================
# End of code
# =============================================================================


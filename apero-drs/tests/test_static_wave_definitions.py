#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Validate instrument static wavelength asset registration."""

from pathlib import Path
from typing import Any, Dict

import pytest

from aperocore.base import base
from apero.base import base as apero_base
from apero.core import drs_file
from apero.dev import get_base_params
from apero.science.calib import wave
from apero.tools.module.static import drs_static
from apero.tools.module.static import static_detector

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tests.test_static_wave_definitions'
__version__ = apero_base.__version__
__date__ = apero_base.__date__
__authors__ = apero_base.__authors__

# =============================================================================
# Define functions
# =============================================================================
@pytest.mark.parametrize('instrument', ['NIRPS_HE', 'NIRPS_HA', 'SPIROU'])
@pytest.mark.parametrize('fiber', ['A', 'B'])
def test_static_wave_lookup(instrument: str, fiber: str,
                          monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolve static wavelength definitions and instrument filenames.

    :param instrument: Instrument supplying the static file definition.
    :param fiber: Fiber suffix for the static wavelength file.
    :param monkeypatch: Fixture isolating process instrument selection.
    :return: None.
    """
    params = get_base_params(instrument)
    monkeypatch.setattr(base, 'IPARAMS', params)
    lookup_kwargs = dict(block_kind='asset', required=False)
    definition = drs_file.get_file_definition(params, 'STATIC_WAVE_REF',
                                              **lookup_kwargs)
    assert definition.name == 'STATIC_WAVE_REF'
    assert definition.get_hdulist_names() == ['WAVE']
    filename = Path(wave.get_static_wavesol(params, fiber))
    expected = f'static_{instrument.lower()}_wave_ref_{fiber}.fits'
    assert filename.name == expected
    expected_dir = Path(params['PATH.ASSETS'])
    expected_dir /= params['TOOLS.STATIC.CAL_PATH']
    assert filename.parent == expected_dir


def test_static_output_path_override(tmp_path: Path) -> None:
    """Resolve default and YAML-overridden static output directories.

    :param tmp_path: Temporary base directory supplied by pytest.
    :return: None.
    """
    params = get_base_params('SPIROU')
    static_key = 'TOOLS.STATIC.DET_PATH'
    output_dir = Path(params['PATH.ASSETS']) / params[static_key]
    sparams: Dict[str, Any] = dict(outpath=None)
    resolved = drs_static.get_output_path(params, sparams, 'DET_PATH')
    assert Path(resolved) == output_dir
    assert not drs_static.has_custom_output_path(sparams)

    custom_root = tmp_path / 'static-products'
    sparams['outpath'] = str(custom_root)
    resolved = drs_static.get_output_path(params, sparams, 'DET_PATH')
    assert Path(resolved) == custom_root / params[static_key]
    assert drs_static.has_custom_output_path(sparams)


def test_shortest_long_dark_exptime_override() -> None:
    """Resolve default and YAML-overridden long-DARK exposure times.

    :return: None.
    """
    params = get_base_params('SPIROU')
    sparams: Dict[str, Any] = dict(detector=dict())
    default_value = params['TOOLS.STATIC.SHORTEST_LONG_DARK_EXPTIME']
    resolved = static_detector.get_shortest_long_dark_exptime(params, sparams)
    assert resolved == default_value

    sparams['detector']['shortest_long_dark_exptime'] = 400
    resolved = static_detector.get_shortest_long_dark_exptime(params, sparams)
    assert resolved == 400.0


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
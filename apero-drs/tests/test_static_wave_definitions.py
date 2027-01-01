#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Validate instrument static wavelength asset registration."""

import importlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict
from unittest import mock

import pytest

from aperocore.base import base
from aperocore.core import drs_log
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
def make_hc_file(basename: str, dprtype: str,
                 mjdate: float) -> drs_file.DrsFitsFile:
    """Make a header-backed HC file double for wavelength selection tests.

    :param basename: Input filename.
    :param dprtype: APERO lamp type.
    :param mjdate: Observation start time in MJD.
    :return: File double using the real date-logic methods.
    """
    infile = mock.Mock(spec=drs_file.DrsFitsFile)
    infile.basename = basename
    values = dict(KW_DPRTYPE=dprtype, KW_MJDATE=mjdate)
    infile.get_hkey.side_effect = lambda key, **kwargs: values[key]
    infile._date_filelogic_setup.side_effect = (
        lambda settings, tag: drs_file.DrsFitsFile._date_filelogic_setup(
            infile, settings, tag))
    infile._date_filelogic_keep.side_effect = (
        lambda *inputs: drs_file.DrsFitsFile._date_filelogic_keep(
            infile, *inputs))
    return infile


@pytest.mark.parametrize('date_map, expected', [
    (dict(HCONE_HCONE=[0, 99999]), ['one-before', 'one-after']),
    (dict(HCONE_HCONE=[0, 60000], HCTWO_HCTWO=[60001, 99999]),
     ['one-before', 'two-after']),
])
def test_wave_hc_selection(monkeypatch: pytest.MonkeyPatch, date_map: dict,
                           expected: list) -> None:
    """Select mixed HC files using their configured inclusive MJD ranges.

    :param monkeypatch: Fixture isolating the input QC boundary.
    :param date_map: Configured lamp names and MJD ranges.
    :param expected: Basenames of selected inputs.
    :return: None.
    """
    params = get_base_params('SPIROU')
    params['FILES.DATES.HCFILES'] = date_map
    entries = [('two-before', 'HCTWO_HCTWO', 60000),
               ('one-before', 'HCONE_HCONE', 60000),
               ('one-after', 'HCONE_HCONE', 60001),
               ('two-after', 'HCTWO_HCTWO', 60001)]
    files = [make_hc_file(*entry) for entry in entries]
    monkeypatch.setattr(drs_file, 'check_input_qc',
                        lambda settings, inputs, kind, **kwargs: inputs)
    recipe = SimpleNamespace(minimum_files=dict(hcfiles=2))
    selected = wave.select_hc_files(params, recipe, files)
    assert [infile.basename for infile in selected] == expected


@pytest.mark.parametrize('quality_count', [0, 1])
def test_wave_hc_selection_minimum(monkeypatch: pytest.MonkeyPatch,
                                   quality_count: int) -> None:
    """Reject HC inputs when too few survive date and quality selection.

    :param monkeypatch: Fixture controlling the quality check.
    :param quality_count: Number of selected files passing quality checks.
    :return: None.
    """
    params = get_base_params('SPIROU')
    files = [make_hc_file('one', 'HCONE_HCONE', 58383),
             make_hc_file('two', 'HCONE_HCONE', 58383),
             make_hc_file('other', 'HCTWO_HCTWO', 58383)]
    monkeypatch.setattr(drs_file, 'check_input_qc',
                        lambda settings, inputs, kind, **kwargs:
                        inputs[:quality_count])
    recipe = SimpleNamespace(minimum_files=dict(hcfiles=2))
    with pytest.raises(drs_log.AperoCodedException, match='Not enough HC'):
        wave.select_hc_files(params, recipe, files)


def test_wave_hc_selection_no_matching_type() -> None:
    """Reject inputs when no HC file matches the configured lamp.

    :return: None.
    """
    params = get_base_params('SPIROU')
    files = [make_hc_file('other', 'HCTWO_HCTWO', 58383)]
    recipe = SimpleNamespace(minimum_files=dict(hcfiles=2))
    with pytest.raises(drs_log.AperoCodedException, match='Not enough HC'):
        wave.select_hc_files(params, recipe, files)


@pytest.mark.parametrize('instrument', ['spirou', 'nirps_he', 'nirps_ha'])
@pytest.mark.parametrize('kind', ['ref', 'night'])
def test_wave_recipe_filters_before_combine(
        monkeypatch: pytest.MonkeyPatch, instrument: str, kind: str) -> None:
    """Check every wave recipe combines only the selected HC inputs.

    :param monkeypatch: Fixture isolating recipe boundaries.
    :param instrument: Instrument recipe to exercise.
    :param kind: Reference or nightly wavelength recipe.
    :return: None.
    """
    params = get_base_params(instrument.upper())
    params['FILES.DATES.HCFILES'] = dict(HCONE_HCONE=[0, 99999])
    files = [make_hc_file('other', 'HCTWO_HCTWO', 58383),
             make_hc_file('first', 'HCONE_HCONE', 58383),
             make_hc_file('second', 'HCONE_HCONE', 58383)]
    params['INPUTS'] = dict(HCFILES=[[], files], FPFILES=[])
    params['DATA_DICT'] = dict()
    params['IMAGE.COMBINE_INPUT'] = True
    recipe = SimpleNamespace(minimum_files=dict(hcfiles=2))
    module_name = ('apero.recipes.{0}.apero_wave_{1}_{0}'
                   .format(instrument, kind))
    module = importlib.import_module(module_name)
    monkeypatch.setattr(module.progress, 'active', lambda: False)
    monkeypatch.setattr(drs_file, 'check_input_qc',
                        lambda settings, inputs, name, **kwargs: inputs)

    class CombineReached(Exception):
        """Stop once the recipe reaches its first combine operation."""

    def check_combine(settings: Any, source: Any, inputs: list,
                      **kwargs: Any) -> None:
        """Check the HC inputs reaching combine.

        :param settings: Recipe parameters.
        :param source: Recipe instance.
        :param inputs: Selected HC input files.
        :param kwargs: Combine options.
        :return: None.
        """
        assert [infile.basename for infile in inputs] == ['first', 'second']
        raise CombineReached()

    monkeypatch.setattr(drs_file, 'combine', check_combine)
    with pytest.raises(CombineReached):
        module.__main__(recipe, params)


@pytest.mark.parametrize('instrument', ['spirou', 'nirps_he', 'nirps_ha'])
@pytest.mark.parametrize('kind', ['ref', 'night'])
def test_wave_recipe_precombined_input(
        monkeypatch: pytest.MonkeyPatch, instrument: str, kind: str) -> None:
    """Preserve the existing precombined DATA_DICT input path.

    :param monkeypatch: Fixture isolating recipe boundaries.
    :param instrument: Instrument recipe to exercise.
    :param kind: Reference or nightly wavelength recipe.
    :return: None.
    """
    params = get_base_params(instrument.upper())
    params['FILES.DATES.HCFILES'] = dict(HCONE_HCONE=[0, 99999])
    files = [make_hc_file('first', 'HCONE_HCONE', 58383),
             make_hc_file('second', 'HCONE_HCONE', 58383)]
    combined = make_hc_file('combined', 'HCONE_HCONE', 58383)
    params['INPUTS'] = dict(HCFILES=[[], files], FPFILES=[])
    params['DATA_DICT'] = dict(hcfiles=[combined], fpfiles=None,
                               rawhcfiles=['first', 'second'],
                               rawfpfiles=[], combine=True)
    recipe = mock.Mock()
    recipe.minimum_files = dict(hcfiles=2)
    recipe.shortname = 'WAVE'
    module_name = ('apero.recipes.{0}.apero_wave_{1}_{0}'
                   .format(instrument, kind))
    module = importlib.import_module(module_name)
    monkeypatch.setattr(module.progress, 'active', lambda: False)
    monkeypatch.setattr(drs_file, 'check_input_qc',
                        lambda settings, inputs, name, **kwargs: inputs)
    monkeypatch.setattr(module.drs_image, 'get_fiber_types',
                        lambda settings: ['A'])
    monkeypatch.setattr(module.drs_database, 'CalibrationDatabase',
                        mock.Mock())
    monkeypatch.setattr(module.drs_startup, 'file_processing_update',
                        mock.Mock())

    class WaveReached(Exception):
        """Stop once the recipe reaches its wavelength lookup."""

    def check_wave(settings: Any, source: Any, **kwargs: Any) -> None:
        """Check that the precombined input reaches the wavelength lookup.

        :param settings: Recipe parameters.
        :param source: Recipe instance.
        :param kwargs: Wavelength lookup options.
        :return: None.
        """
        assert kwargs['infile'] is combined
        raise WaveReached()

    monkeypatch.setattr(wave, 'get_wavesolution', check_wave)
    with pytest.raises(WaveReached):
        module.__main__(recipe, params)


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
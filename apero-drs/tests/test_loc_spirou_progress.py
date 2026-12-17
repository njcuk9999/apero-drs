#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Focused tests for SPIROU localisation progress marks."""

import py_compile
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from aperocore import drs_lang, progress
from aperocore.drs_lang.tables import default_text
from aperocore.gui import progress_tree
from apero.recipes.spirou import apero_loc_spirou as loc


@pytest.mark.parametrize('recording', [False, True])
def test_loc_progress_fiber_groups(
        spirou_params: Any, monkeypatch: pytest.MonkeyPatch,
        recording: bool) -> None:
    """Record sequential fiber phases without changing the recipe outputs.

    :param spirou_params: Profile-free parameters supplied by apero.dev.
    :param monkeypatch: Pytest monkeypatch fixture.
    :param recording: Whether a progress writer is installed.
    :return: None.
    """
    assert spirou_params is not None
    inputs = [MagicMock(basename=fiber) for fiber in ('C', 'AB')]
    for infile in inputs:
        infile.get_hkey.return_value = infile.basename
    params = dict(DATA_DICT=dict(files=inputs), INPUTS=dict(DATABASE=False,
                                                          REF=False))
    params['IMAGE.COMBINE_INPUT'] = False
    recipe = MagicMock()
    pconst = MagicMock()
    pconst.FIBER_DPRTYPE.side_effect = lambda dprtype: dprtype
    pconst.FIBER_KINDS.return_value = (['AB'], ['C'])
    pconst.FIBER_LOCALISATION.side_effect = lambda fiber: [fiber]
    monkeypatch.setattr(loc.load_functions, 'load_pconfig',
                        lambda instruments: pconst)
    monkeypatch.setattr(loc.drs_file, 'check_input_qc',
                        lambda params, infiles, name: infiles)
    monkeypatch.setattr(loc.drs_database, 'CalibrationDatabase', MagicMock())
    monkeypatch.setattr(loc.drs_startup, 'file_processing_update', MagicMock())
    image = SimpleNamespace(shape=(2, 2))
    monkeypatch.setattr(loc.gen_calib, 'calibrate_ppfile',
                        MagicMock(return_value=(dict(), image)))
    monkeypatch.setattr(loc.localisation, 'calculate_order_profile',
                        MagicMock(return_value='profile'))
    monkeypatch.setattr(loc.localisation, 'calc_localisation', MagicMock())
    monkeypatch.setattr(loc.localisation, 'merge_coeffs',
                        MagicMock(return_value=('cent', 'width', 'fiber')))
    lprops = dict(CENT_COEFFS='cent', WID_COEFFS='width')
    monkeypatch.setattr(loc.localisation, 'loc_stats',
                        MagicMock(return_value=lprops))
    monkeypatch.setattr(loc.localisation, 'loc_quality_control',
                        MagicMock(return_value=(dict(), True)))
    monkeypatch.setattr(loc.localisation, 'loc_summary', MagicMock())
    monkeypatch.setattr(loc.localisation, 'build_order_position_map',
                        MagicMock(return_value=('pos', 'nearest', 'range')))
    monkeypatch.setattr(loc.localisation, 'build_order_bounds',
                        MagicMock(return_value=('mid', 'top', 'bottom')))
    writer = MagicMock(return_value='output')
    monkeypatch.setattr(loc.localisation, 'write_localisation_files_multi',
                        writer)
    text_lookup = MagicMock(wraps=loc.textentry)
    monkeypatch.setattr(loc, 'textentry', text_lookup)
    events = []
    if recording:
        progress.set_writer(lambda event, **fields: events.append(
            (event, fields)))
    try:
        with progress.step('recipe'):
            result = loc.__main__(recipe, params)
    finally:
        progress.set_writer(None)
    assert result['locofile'] == 'output'
    assert result['passed']
    assert list(result['all_infiles']) == ['AB', 'C']
    writer.assert_called_once()
    if not recording:
        text_lookup.assert_not_called()
        assert not events
        return
    plans = [fields for event, fields in events if event == 'plan']
    assert len(plans) == 1
    assert plans[0]['fiber_groups'] == ['AB', 'C']
    assert plans[0]['plan'][0]['name'] == 'recipe'
    nodes = plans[0]['plan'][0]['children']
    order_steps = [node for node in nodes if node['func'] and
                   node['func'].endswith('.calc_localisation')]
    assert [node['name'] for node in order_steps] == [
        'Localize orders for fiber group AB',
        'Localize orders for fiber group C']
    records = [dict(event=event, **fields) for event, fields in events]
    tree = progress_tree.from_events([], records)
    assert len(tree) == 1
    assert tree[0]['name'] == 'recipe'
    assert all(node['status'] == 'complete' for node in tree[0]['children'])
    labels = [fields['path'][-1] for event, fields in events
              if event == 'step_start' and len(fields['path']) == 2]
    assert labels == [
        'Prepare localisation inputs', 'Group inputs by fiber',
        'Prepare fiber group AB', 'Calibrate fiber group AB',
        'Localize orders for fiber group AB',
        'Check quality for fiber group AB',
        'Prepare fiber group C', 'Calibrate fiber group C',
        'Localize orders for fiber group C',
        'Check quality for fiber group C', 'Build combined order maps',
        'Write combined localisation calibration',
        'Write localisation summary',
    ]


@pytest.mark.parametrize('language', ['ENG', 'FR', 'ES'])
def test_loc_progress_translations(spirou_params: Any, language: str) -> None:
    """Resolve and format each progress entry in every supported language.

    :param spirou_params: Profile-free parameters supplied by apero.dev.
    :param language: Language code to check.
    :return: None.
    """
    assert spirou_params is not None
    for number in range(901, 910):
        key = '40-013-{0:05d}'.format(number)
        message = drs_lang.textentry(key, args=['AB'], language=language)
        assert str(message) != key
        if 903 <= number <= 906:
            assert 'AB' in str(message)


def test_loc_progress_sources_compile(tmp_path: Path) -> None:
    """Compile the pilot sources without writing into the source tree.

    :param tmp_path: Temporary directory for bytecode files.
    :return: None.
    """
    sources = [loc.__file__, default_text.__file__, __file__]
    for index, source in enumerate(sources):
        output = tmp_path / '{0}.pyc'.format(index)
        py_compile.compile(source, cfile=str(output), doraise=True)
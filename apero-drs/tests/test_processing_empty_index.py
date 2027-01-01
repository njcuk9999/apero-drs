#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Regression tests for processing warnings when index filters match no rows."""

from types import SimpleNamespace
from unittest import mock

import pandas as pd
import pytest

from apero.dev import get_base_params
from apero.tools.module.processing import drs_processing


def test_find_run_files_date_logic(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check processing passes candidate lamps to the wave recipe.

    :param monkeypatch: Fixture replacing filesystem and logging boundaries.
    :return: None.
    """
    params = get_base_params('SPIROU')
    rows = [
        ('hc2-before', 'HCTWO_HCTWO', 59999),
        ('hc1-before', 'HCONE_HCONE', 59999),
        ('hc1-boundary', 'HCONE_HCONE', 60000),
        ('hc2-boundary', 'HCTWO_HCTWO', 60000),
        ('hc1-after', 'HCONE_HCONE', 60001),
        ('hc2-after', 'HCTWO_HCTWO', 60001),
    ]
    dataframe = pd.DataFrame(rows, columns=['FILENAME', 'KW_OUTPUT',
                                            'KW_MID_OBS_TIME'])
    dataframe['BLOCK_KIND'] = 'tmp'
    dataframe['OBS_DIR'] = 'night'
    files = []
    for name in ['HCONE_HCONE', 'HCTWO_HCTWO']:
        infile = mock.Mock()
        infile.check_table_keys.side_effect = (
            lambda row, rkeys=None, filetype=name:
            rkeys is not None or row['KW_OUTPUT'] == filetype)
        drsfile = mock.Mock()
        drsfile.name = name
        drsfile.get_infile_outfilename.side_effect = (
            lambda recipe, filename, fibers, instance=infile:
            (instance, True, filename))
        files.append(drsfile)
    argument = SimpleNamespace(dtype='files', files=files, required=True,
                               reprocess=False, filelogic='date',
                               filelogictag='HCFILES', name='--hcfiles')
    recipe = SimpleNamespace(name='wave', extras=dict())
    monkeypatch.setattr(drs_processing, 'WLOG', mock.Mock())
    monkeypatch.setattr(drs_processing, '_log_run_file_progress', mock.Mock())
    monkeypatch.setattr(drs_processing.drs_file.DrsPath, 'get_abs_paths',
                        lambda params, **kwargs: kwargs['basenames'])
    columns = SimpleNamespace(names=[])
    pconfig = SimpleNamespace(FILEINDEX_DB_COLUMNS=lambda: columns)
    monkeypatch.setattr(drs_processing.load_functions, 'load_pconfig',
                        lambda instruments: pconfig)
    result = drs_processing.find_run_files(params, recipe, dataframe,
                                            {'--hcfiles': argument},
                                            filters=dict())
    selected = result['--hcfiles']['all']['FILENAME']
    assert sorted(selected) == sorted(dataframe['FILENAME'])


@pytest.mark.parametrize('continue_run', [True, False])
def test_empty_index_warning(
    monkeypatch: pytest.MonkeyPatch, continue_run: bool,
) -> None:
    """Check the empty-index warning uses the current logging API.

    :param monkeypatch: Fixture replacing database and interactive boundaries.
    :param continue_run: Whether the user continues after the warning.
    :return: None.
    """
    params = get_base_params('NIRPS_HE')
    params['INPUTS'] = dict(VERIFY=False)
    params.pop('TRIGGER_RUN', None)
    indexdb = mock.Mock()
    indexdb.database.count.return_value = 0
    indexdb.get_entries.return_value = []
    definition = SimpleNamespace(process_adds=mock.Mock(), sequence=[])
    sequence = ['TEST', definition]
    condition = 'OBS_DIR="missing-night"'
    logger = mock.create_autospec(drs_processing.WLOG.__call__)
    prompt = mock.Mock(return_value=continue_run)
    monkeypatch.setattr(drs_processing, 'WLOG', logger)
    monkeypatch.setattr(drs_processing, 'prompt', prompt)
    pconfig = mock.Mock(return_value=mock.Mock())
    monkeypatch.setattr(drs_processing.load_functions, 'load_pconfig', pconfig)
    run_kwargs = dict(tstars=[], ostars=[], ref_condition=condition)
    if continue_run:
        result = drs_processing.gen_run_from_seq(
            params, sequence, indexdb, **run_kwargs)
        assert result == ([], dict(counts=dict(), used=dict()))
        indexdb.get_entries.assert_called_once_with(
            columns='*', condition=condition)
    else:
        with pytest.raises(SystemExit):
            drs_processing.gen_run_from_seq(
                params, sequence, indexdb, **run_kwargs)
        indexdb.get_entries.assert_not_called()
    indexdb.database.count.assert_called_once_with(condition=condition)
    prompt.assert_called_once_with(params)
    warning_call = logger.call_args_list[0]
    assert warning_call.args[1] == 'warning'
    message = str(warning_call.args[2])
    assert 'No rows in database' in message
    assert condition in message
    assert 'gen_run_from_seq()' in message
    assert warning_call.kwargs == dict(sublevel=8)
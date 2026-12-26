#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Each run of an apero_processing run list is one progress step."""

from types import SimpleNamespace
from typing import Any

import multiprocessing
import pytest

from aperocore import progress
from aperocore.gui import progress_tree
from apero.dev import get_base_params
from apero.tools.module.processing import drs_processing
from apero.utils import drs_startup


def test_validation_workers_start_before_join(monkeypatch: Any) -> None:
    """Process validation starts every core before waiting for workers.

    :param monkeypatch: Isolated process and logging replacements.
    :return: None.
    """
    params = get_base_params('SPIROU')
    events = []

    def make_process(target: Any, args: list) -> Any:
        """Return a process recording scheduling events.

        :param target: Worker target, unused by this scheduling check.
        :param args: Worker arguments containing its subgroup.
        :return: Mock process with start and join methods.
        """
        subgroup = args[1]
        return SimpleNamespace(
            start=lambda: events.append(('start', subgroup)),
            join=lambda: events.append(('join', subgroup)))

    monkeypatch.setattr(multiprocessing, 'Process', make_process)
    monkeypatch.setattr(drs_processing, 'WLOG', lambda *args: None)
    drs_processing._multi_process_gen_ids_process(
        params, [0, 1, 2], 'ID', [], 3, [], [], None)
    assert events == [('start', 0), ('start', 1), ('start', 2),
                      ('join', 0), ('join', 1), ('join', 2)]


@pytest.mark.parametrize('mode, cores, parallel',
                         [('None', 4, False), ('process', 4, True),
                          ('process', 1, False), ('linear', 4, False)])
def test_validation_backend_override(monkeypatch: Any, mode: str,
                                     cores: int, parallel: bool) -> None:
    """Generation overrides the linear profile only when requested.

    :param monkeypatch: Isolated validation and pickle replacements.
    :param mode: Per-generation backend selection.
    :param cores: Selected worker count.
    :param parallel: Whether process validation should run.
    :return: None.
    """
    params = get_base_params('SPIROU')
    params['PID'] = 'test-generation'
    params['INPUTS'] = dict(VALIDATION_MPMODE=mode)
    params['TOOLS.REPROCESS.MP_TYPE_VAL'] = 'linear'
    run = SimpleNamespace(name='test')
    calls = []
    monkeypatch.setattr(drs_processing, 'WLOG', lambda *args: None)
    monkeypatch.setattr(drs_processing.drs_utils, 'get_cores',
                        lambda params: cores)
    monkeypatch.setattr(drs_processing, '_group_gen_ids',
                        lambda *args: dict(test=[]))
    monkeypatch.setattr(drs_processing, '_multi_process_gen_ids_process',
                        lambda *args: calls.append(args))
    monkeypatch.setattr(drs_processing, '_linear_generate_id',
                        lambda **kwargs: run)
    monkeypatch.setattr(drs_processing.drs_pickle, 'get_pickle',
                        lambda *args, **kwargs: {0: run})
    result = drs_processing.generate_ids(params, None, {0: 'command'}, None,
                                         rlist={0: run})
    assert result == [run]
    assert bool(calls) == parallel
    if parallel:
        assert calls[0][4] == cores


def test_index_workers_defer_push(monkeypatch: Any) -> None:
    """Index workers stage entries for one parent-owned database push.

    :param monkeypatch: Isolated index database and update call.
    :return: None.
    """
    params = get_base_params('SPIROU')
    calls = []
    database = SimpleNamespace(load_db=lambda: None)
    monkeypatch.setattr(drs_processing, 'FileIndexDatabase',
                        lambda *args: database)
    monkeypatch.setattr(drs_processing, 'WLOG', lambda *args: None)
    monkeypatch.setattr(drs_processing.drs_utils, 'update_index_db',
                        lambda *args, **kwargs: calls.append(kwargs))
    drs_processing._linear_findex(params, 'raw', 'PROC', ['night'])
    assert calls[0]['push_pending'] is False
    assert calls[0]['includelist'] == ['night']


@pytest.mark.parametrize('push_pending', [True, False])
def test_index_push_can_be_deferred(monkeypatch: Any,
                                   push_pending: bool) -> None:
    """Standalone index updates still push unless explicitly deferred.

    :param monkeypatch: Isolated database push and cache replacements.
    :param push_pending: Whether the index helper should push immediately.
    :return: None.
    """
    params = get_base_params('SPIROU')
    params['INPUTS'] = dict(PARALLEL=False)
    events = []
    database = SimpleNamespace(
        load_db=lambda: None,
        update_entries=lambda **kwargs: events.append('stage'))
    monkeypatch.setattr(drs_processing.drs_database, 'db_push',
                        lambda *args: events.append('push'))
    monkeypatch.setattr(drs_processing.drs_database, 'PandasDBStorage',
                        lambda: SimpleNamespace(reset=lambda **kwargs: None))
    update_kwargs = dict(findexdbm=database)
    if not push_pending:
        update_kwargs['push_pending'] = False
    result = drs_processing.drs_utils.update_index_db(params, 'raw',
                                                     **update_kwargs)
    assert result is database
    assert events == (['stage', 'push'] if push_pending else ['stage'])


def test_run_list_items_are_progress_steps(monkeypatch: Any) -> None:
    """The run list is announced, then each run is its own step.

    A recipe that fails marks only its own run failed; the recipe's own
    steps go inside the run (no extra recipe-module step).

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    params = get_base_params('SPIROU')
    params['STOP_AT_EXCEPTION'] = False
    params['TEST_RUN'] = False
    params['CORES'] = 1
    monkeypatch.setattr(drs_processing, 'WLOG', lambda *a, **k: None)
    monkeypatch.setattr(drs_processing, 'close_all_plots', lambda: None)
    monkeypatch.setattr(drs_processing.drs_database, 'db_push',
                        lambda *a, **k: None)
    monkeypatch.setattr(drs_processing.drs_lock, 'reset_lock_dir',
                        lambda *a, **k: None)
    monkeypatch.setattr(drs_processing.drs_utils, 'get_cores',
                        lambda *a, **k: 1)

    def recipe_main(fail: bool = False, **kwargs: Any) -> dict:
        """A recipe that records one step (through drs_startup.run).

        :param fail: Fail inside the recipe.
        :param kwargs: Other recipe keyword arguments (ignored).
        :return: Recipe locals.
        """
        def body(recipe: Any, rparams: Any) -> dict:
            with progress.step('Write output products'):
                if fail:
                    raise ValueError('broken file')
            return dict(params=dict(), recipe=SimpleNamespace(
                output_files=dict()), success=True, passed=True)

        def fake_run(func: Any, recipe: Any, rparams: Any) -> tuple:
            return func(recipe, rparams), True

        monkeypatch.setattr(drs_startup, '_run_recipe', fake_run)
        result, success = drs_startup.run(body, None, None)
        return result

    def run(priority: int, name: str, fail: bool) -> Any:
        return SimpleNamespace(
            priority=priority, shortname='PP_EVERY', reference=False,
            runstring='apero_preprocess.py night {0}'.format(name),
            recipe_main=recipe_main, kwargs=dict(fail=fail),
            recipename='apero_preprocess', obs_dir='night',
            prerun_test=lambda: True)

    runlist = [run(1, 'a.fits', False), run(2, 'b.fits', True),
               run(3, 'c.fits', False)]
    events = []
    progress.set_writer(lambda event, **fields: events.append(
        dict(event=event, **fields)))
    try:
        progress.start('Recipe')
        progress.mark('Process run list')
        drs_processing.process_run_list(params, 'test', runlist)
        while progress.current_path():
            progress.end()
    finally:
        progress.set_writer(None)
    assert drs_startup.PROGRESS_RUN_ITEM is False
    tree = progress_tree.from_events([], events)
    items = tree[0]['children'][0]['children']
    assert [item['name'] for item in items] == [
        'ID00001 PP_EVERY a.fits', 'ID00002 PP_EVERY b.fits',
        'ID00003 PP_EVERY c.fits']
    assert [item['status'] for item in items] == [
        'complete', 'failed', 'complete']
    assert [child['name'] for child in items[0]['children']] == [
        'Write output products']
    assert 'broken file' in items[1]['error']

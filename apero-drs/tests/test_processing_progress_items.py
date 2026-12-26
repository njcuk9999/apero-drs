#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Each run of an apero_processing run list is one progress step."""

from types import SimpleNamespace
from typing import Any

import multiprocessing
import pytest
from astropy.table import Table

from aperocore import progress
from aperocore.gui import progress_tree
from apero.dev import get_base_params
from apero.tools.module.processing import drs_processing
from apero.utils import drs_startup


@pytest.mark.parametrize('history', [None, Table()])
@pytest.mark.parametrize('enabled', [True, False])
def test_empty_history_avoids_skip_work(monkeypatch: Any, history: Any,
                                        enabled: bool) -> None:
    """Empty history bypasses cleanup without enabling disabled recipes.

    :param monkeypatch: Replacements that reject unnecessary skip work.
    :param history: Missing or zero-row prior-run table.
    :param enabled: Explicit recipe enable flag.
    :return: None.
    """
    params = get_base_params('SPIROU')
    params['RUN_RECIPES'] = dict(TEST=enabled)
    params['SKIP_RECIPES'] = dict(TEST=True)
    recipe = SimpleNamespace(name='test.py')
    run = SimpleNamespace(recipe=recipe, shortname='TEST', runstring='test')
    storage = dict()

    def unexpected(*args: Any, **kwargs: Any) -> None:
        """Reject skip-string work when history is empty.

        :param args: Unused arguments.
        :param kwargs: Unused keyword arguments.
        :return: None. Raises if called.
        """
        raise AssertionError('empty history must not clean run strings')

    monkeypatch.setattr(drs_processing, 'skip_clean_arguments', unexpected)
    monkeypatch.setattr(drs_processing, 'skip_remove_non_required_args',
                        unexpected)
    skip, reason = drs_processing.skip_run_object(params, run, history,
                                                 storage, recipe)
    assert skip is (not enabled)
    assert storage == dict()
    if enabled:
        assert reason is None


@pytest.mark.parametrize('worker', [False, True])
def test_validation_loads_context_once(monkeypatch: Any, worker: bool) -> None:
    """Serial and worker batches share one loaded validation context.

    :param monkeypatch: Isolated database, recipe registry and run creation.
    :param worker: Whether to exercise the multiprocessing worker loop.
    :return: None.
    """
    params = get_base_params('SPIROU')
    params['INPUTS'] = dict(VALIDATION_MPMODE='linear')
    setups = []
    calls = []
    database = SimpleNamespace(load_db=lambda: setups.append('database'))
    module = object()
    registry = SimpleNamespace(RECIPEMOD=lambda: module)
    run = SimpleNamespace(name='test')

    def load_registry(*args: Any) -> Any:
        """Record instrument-registry setup.

        :param args: Unused instrument selection.
        :return: Fake registry with the worker recipe module.
        """
        setups.append('registry')
        return registry

    def validate(**kwargs: Any) -> Any:
        """Capture context passed to each run.

        :param kwargs: Validation arguments.
        :return: Fake validated run.
        """
        calls.append(kwargs)
        return run

    monkeypatch.setattr(drs_processing.load_functions, 'load_pconfig',
                        load_registry)
    monkeypatch.setattr(drs_processing.drs_database, 'FileIndexDatabase',
                        lambda *args: database)
    monkeypatch.setattr(drs_processing.drs_utils, 'get_cores', lambda params: 1)
    monkeypatch.setattr(drs_processing, '_linear_generate_id', validate)
    monkeypatch.setattr(drs_processing, 'WLOG', lambda *args: None)
    commands = ['first', 'second', 'third']
    if worker:
        drs_processing._multi_generate_id(params, [0, 1, 2], 'ID', commands,
                                          [0, 1, 2], [run] * 3, None, 4)
    else:
        runtable = dict(enumerate(commands))
        result = drs_processing.generate_ids(params, None, runtable, None,
                                             rlist={0: run, 1: run, 2: run})
        assert result == [run] * 3
    assert setups == ['registry', 'database']
    assert len(calls) == 3
    assert all(call['indexdb'] is database for call in calls)
    assert all(call['recipemod'] is module for call in calls)


@pytest.mark.parametrize('cores, count', [(1, 15), (4, 3)])
def test_validation_keeps_runs_but_bounds_logs(monkeypatch: Any,
                                             cores: int, count: int) -> None:
    """Every run remains validated without loading context or flooding logs.

    :param monkeypatch: Fake run construction and isolated logging.
    :param cores: Number of selected validation workers.
    :param count: Expected success progress messages for 1,001 runs.
    :return: None.
    """
    params = get_base_params('SPIROU')
    params['RUN_RECIPES'] = dict(TEST=True)
    params['LOG.HEADER'] = 'header'
    messages = []
    updates = []
    recipe = SimpleNamespace(name='test.py', never_skip=False, reference=False)
    database = object()
    module = object()

    def make_run(params: Any, indexdb: Any, command: str,
                 **kwargs: Any) -> Any:
        """Capture the shared context and return a minimal run.

        :param params: Processing parameters.
        :param indexdb: Shared validation database.
        :param command: Run command.
        :param kwargs: Recipe module and run metadata.
        :return: Minimal run supporting the remaining validation steps.
        """
        assert indexdb is database
        assert kwargs['mod'] is module
        return SimpleNamespace(
            recipe=recipe, shortname='TEST', runstring=command,
            update=lambda **kwargs: updates.append(command))

    def unexpected(*args: Any) -> None:
        """Reject per-run context setup.

        :param args: Unused context arguments.
        :return: None. Raises when called.
        """
        raise AssertionError('context must be reused')

    monkeypatch.setattr(drs_processing, 'Run', make_run)
    monkeypatch.setattr(drs_processing, '_load_validation_context', unexpected)
    monkeypatch.setattr(drs_processing, 'WLOG',
                        lambda *args, **kwargs: messages.append(args))
    commands = ['test command'] * 1001
    keys = list(range(1001))
    for run_it in keys:
        validation_kwargs = dict(cores=cores, return_run=True,
                                 indexdb=database, recipemod=module)
        result = drs_processing._linear_generate_id(
            params, run_it, 'ID', commands[run_it], commands, keys, recipe,
            None, dict(), **validation_kwargs)
        assert result is not None
    assert len(updates) == 1001
    assert len(messages) == count


@pytest.mark.parametrize('cores, override, validation',
                         [(4, 'None', 'linear'), (4, 'process', 'process'),
                          (1, 'process', 'linear')])
def test_processing_logs_resolved_multiprocessing(
        monkeypatch: Any, cores: int, override: str, validation: str) -> None:
    """The early info summary uses the same settings as processing.

    :param monkeypatch: Isolated CPU count and logging replacements.
    :param cores: Selected processing core count.
    :param override: Optional per-run validation backend.
    :param validation: Expected effective validation mode.
    :return: None.
    """
    params = get_base_params('SPIROU')
    params['INPUTS'] = dict(CORES=str(cores), VALIDATION_MPMODE=override)
    params['TOOLS.REPROCESS.MP_FINDEX'] = 'process'
    params['TOOLS.REPROCESS.MP_TYPE_VAL'] = 'linear'
    params['TOOLS.REPROCESS.MP_TYPE'] = 'pool'
    messages = []
    monkeypatch.setattr(drs_processing.drs_utils.os, 'cpu_count', lambda: 8)
    monkeypatch.setattr(drs_processing, 'WLOG',
                        lambda params, level, message:
                        messages.append((level, str(message))))
    drs_processing.log_processing_multiprocessing(params)
    assert len(messages) == 1
    level, message = messages[0]
    assert level == 'info'
    assert 'cores={0}'.format(cores) in message
    assert 'validation={0}'.format(validation) in message
    index_mode = 'linear' if cores == 1 else 'process'
    recipe_mode = 'linear' if cores == 1 else 'pool'
    assert 'indexing={0}'.format(index_mode) in message
    assert 'recipes={0}'.format(recipe_mode) in message


def test_processing_summary_follows_runfile_loading(monkeypatch: Any) -> None:
    """Report the loaded run-file settings before starting processing work.

    :param monkeypatch: Isolated startup, logging and email replacements.
    :return: None.
    """
    from apero.tools.recipes.bin import apero_processing

    params = get_base_params('SPIROU')
    params['INPUTS'] = dict(RUNFILE='test.yaml', CORES='1')
    loaded_params = get_base_params('SPIROU')
    loaded_params['INPUTS'] = dict(CORES='4', VALIDATION_MPMODE='process')
    messages = []
    monkeypatch.setattr(drs_processing, 'sync_external_raw',
                        lambda params: None)
    monkeypatch.setattr(drs_startup, 'group_name', lambda params: 'test')
    monkeypatch.setattr(drs_startup, 'read_runfile',
                        lambda *args, **kwargs: (loaded_params, {}))
    monkeypatch.setattr(drs_processing.drs_utils.os, 'cpu_count', lambda: 8)
    monkeypatch.setattr(drs_processing, 'WLOG',
                        lambda params, level, message:
                        messages.append((params, level, str(message))))

    def stop_after_summary(*args: Any) -> None:
        """Stop before processing can touch data or send an email.

        :param args: Unused processing email arguments.
        :return: None. Raises the test's stopping exception.
        """
        raise RuntimeError('stop after summary')

    monkeypatch.setattr(drs_processing, 'processing_email', stop_after_summary)
    monkeypatch.setattr(apero_processing.sys, 'argv', ['apero_processing.py'])
    with pytest.raises(RuntimeError, match='stop after summary'):
        apero_processing.__main__(SimpleNamespace(), params)
    assert len(messages) == 1
    logged_params, level, message = messages[0]
    assert logged_params is loaded_params
    assert level == 'info'
    assert 'cores=4' in message
    assert 'validation=process' in message


@pytest.mark.parametrize('validating', [False, True])
def test_run_file_progress_is_bounded_info(monkeypatch: Any,
                                         validating: bool) -> None:
    """Both generation loops report start, milestones and the last file.

    :param monkeypatch: Isolated info logger.
    :param validating: Whether the table-validation phase is active.
    :return: None.
    """
    params = get_base_params('SPIROU')
    messages = []
    monkeypatch.setattr(drs_processing, 'WLOG',
                        lambda params, level, message:
                        messages.append((level, str(message))))
    for current in [1, 2, 999, 1000, 1001, 2000, 2001]:
        drs_processing._log_run_file_progress(params, 'POLAR_FP', current,
                                              2001, validating=validating)
    assert len(messages) == 4
    for (level, message), current in zip(messages, [1, 1000, 2000, 2001]):
        assert level == 'info'
        assert 'POLAR_FP' in message
        assert '{0}/2001'.format(current) in message
        assert ('Checking' if validating else 'Processing') in message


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
    monkeypatch.setattr(drs_processing, '_load_validation_context',
                        lambda *args: (None, None))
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

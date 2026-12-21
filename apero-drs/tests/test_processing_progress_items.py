#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Each run of an apero_processing run list is one progress step."""

from types import SimpleNamespace
from typing import Any

from aperocore import progress
from aperocore.gui import progress_tree
from apero.dev import get_base_params
from apero.tools.module.processing import drs_processing
from apero.utils import drs_startup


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

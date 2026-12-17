#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for optional recipe progress recording."""

import json
from pathlib import Path
from typing import Any, Dict
from unittest.mock import MagicMock

import pytest

from apero.utils import drs_startup
from aperocore import progress


@pytest.fixture
def recipe() -> Any:
    """Return a recipe-shaped mock for startup execution."""
    return MagicMock(spec=drs_startup.DrsRecipe)


def test_recipe_progress_records_steps(
    recipe: Any, spirou_params: Any, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Record marked steps and the actual recipe outcome when enabled."""
    progress_path = tmp_path / 'progress.jsonl'
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(progress_path))
    params = spirou_params.copy()
    params['GLOBAL.DEBUG'] = 1

    def recipe_main(recipe: Any, params: Any) -> Dict[str, Any]:
        """Mark one representative recipe section."""
        progress.mark('Prepare inputs')
        return dict(value=42)

    result, success = drs_startup.run(recipe_main, recipe, params)

    assert success
    assert result['value'] == 42
    lines = progress_path.read_text().splitlines()
    records = [json.loads(line) for line in lines]
    assert records[0]['event'] == 'run_start'
    assert any(item['event'] == 'step_start'
               and item['path'][-1] == 'Prepare inputs' for item in records)
    assert records[-1]['event'] == 'run_end'
    assert records[-1]['status'] == 'complete'
    assert records[-1]['scope'] == 'recipe_body'
    assert not progress.active()


def test_recipe_progress_disabled(
    recipe: Any, spirou_params: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Leave ordinary recipes unchanged when no progress path is provided."""
    monkeypatch.delenv('APERO_PROGRESS_FILE', raising=False)
    params = spirou_params.copy()
    params['GLOBAL.DEBUG'] = 1

    def recipe_main(recipe: Any, params: Any) -> Dict[str, Any]:
        """Return whether a writer was installed during the recipe."""
        return dict(recording=progress.active())

    result, success = drs_startup.run(recipe_main, recipe, params)

    assert success
    assert not result['recording']


def test_recipe_progress_records_uncaught_failure(
    recipe: Any, spirou_params: Any, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Preserve debug exceptions while recording failure and clearing state."""
    progress_path = tmp_path / 'progress.jsonl'
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(progress_path))
    params = spirou_params.copy()
    params['GLOBAL.DEBUG'] = 1

    def recipe_main(recipe: Any, params: Any) -> Dict[str, Any]:
        """Raise a representative recipe error."""
        raise ValueError('example failure')

    with pytest.raises(ValueError, match='example failure'):
        drs_startup.run(recipe_main, recipe, params)

    lines = progress_path.read_text().splitlines()
    records = [json.loads(line) for line in lines]
    assert records[-1]['event'] == 'run_end'
    assert records[-1]['status'] == 'failed'
    assert not progress.active()


def test_recipe_progress_records_handled_failure(
    recipe: Any, spirou_params: Any, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use the returned success flag when APERO handles an exception."""
    progress_path = tmp_path / 'progress.jsonl'
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(progress_path))
    monkeypatch.setattr(drs_startup, '_run_recipe',
                        lambda func, recipe, params: (dict(), False))

    _, success = drs_startup.run(lambda recipe, params: dict(), recipe,
                                 spirou_params)

    assert not success
    lines = progress_path.read_text().splitlines()
    records = [json.loads(line) for line in lines]
    assert records[-1]['status'] == 'failed'
    assert not progress.active()


def test_recipe_progress_unavailable_path_is_passive(
    recipe: Any, spirou_params: Any, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A recording failure must not stop an otherwise valid recipe."""
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(tmp_path))
    params = spirou_params.copy()
    params['GLOBAL.DEBUG'] = 1

    result, success = drs_startup.run(
        lambda recipe, params: dict(value=42), recipe, params)

    assert success
    assert result['value'] == 42
    assert not progress.active()


def test_recipe_progress_respects_existing_writer(
    recipe: Any, spirou_params: Any, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Do not replace a writer installed by an enclosing application."""
    progress_path = tmp_path / 'progress.jsonl'
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(progress_path))
    params = spirou_params.copy()
    params['GLOBAL.DEBUG'] = 1
    events = []
    progress.set_writer(lambda event, **fields: events.append(event))
    try:
        def recipe_main(recipe: Any, params: Any) -> Dict[str, Any]:
            """Mark a section for the enclosing writer."""
            progress.mark('Prepare inputs')
            return dict()

        _, success = drs_startup.run(recipe_main, recipe, params)
        assert success
        assert progress.active()
        assert 'step_start' in events
        assert not progress_path.exists()
    finally:
        progress.set_writer(None)


@pytest.mark.parametrize('outcome', ['success', 'handled', 'debug'])
@pytest.mark.parametrize('file_configured', [False, True])
def test_nested_recipe_progress_preserves_parent(
    outcome: str, file_configured: bool, recipe: Any, spirou_params: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nest child marks and preserve the writer and enclosing mark."""
    progress_path = tmp_path / 'progress.jsonl'
    if file_configured:
        monkeypatch.setenv('APERO_PROGRESS_FILE', str(progress_path))
    else:
        monkeypatch.delenv('APERO_PROGRESS_FILE', raising=False)
    monkeypatch.setattr(drs_startup, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(drs_startup.drs_lock, 'reset_lock_dir',
                        lambda params: None)
    params = spirou_params.copy()
    params['GLOBAL.DEBUG'] = 0 if outcome == 'handled' else 1
    params['DRS.RECIPE_TYPE'] = 'nolog-tool'
    events = []

    def writer(event: str, **fields: Any) -> None:
        """Collect events from the original enclosing writer."""
        events.append(dict(event=event, **fields))

    def child(recipe: Any, params: Any) -> Dict[str, Any]:
        """Mark child work and optionally fail."""
        progress.mark('child work')
        if outcome != 'success':
            raise ValueError('child failure')
        return dict(value=42)

    progress.set_writer(writer)
    try:
        progress.start('parent')
        progress.mark('parent work')
        parent_path = progress.current_path()
        if outcome == 'debug':
            with pytest.raises(ValueError, match='child failure'):
                drs_startup.run(child, recipe, params)
        else:
            result, success = drs_startup.run(child, recipe, params)
            assert success == (outcome == 'success')
            if success:
                assert result['value'] == 42
            else:
                assert isinstance(result['e'], ValueError)
        assert progress.active()
        assert progress.current_path() == parent_path
        progress.mark('parent next')
        progress.end()
        assert not progress_path.exists()
    finally:
        progress.set_writer(None)

    child_starts = [event for event in events
                    if event['event'] == 'step_start'
                    and event['path'][-1] == 'child work']
    assert len(child_starts) == 1
    child_path = child_starts[0]['path']
    assert child_path[:len(parent_path)] == parent_path
    assert len(child_path) == len(parent_path) + 2
    child_ends = [event for event in events
                  if event['event'] == 'step_end'
                  and event['path'] == child_path]
    nested_ends = [event for event in events
                   if event['event'] == 'step_end'
                   and event['path'] == child_path[:-1]]
    expected_status = 'complete' if outcome == 'success' else 'failed'
    assert [event['status'] for event in child_ends] == [expected_status]
    assert [event['status'] for event in nested_ends] == [expected_status]
    parent_ends = [event for event in events
                   if event['event'] == 'step_end'
                   and event['path'] == parent_path]
    assert [event['status'] for event in parent_ends] == ['complete']
    assert events.index(parent_ends[0]) > events.index(nested_ends[0])
    assert any(event['event'] == 'step_start'
               and event['path'] == ['parent', 'parent next']
               for event in events)


@pytest.mark.parametrize('child_fails', [False, True])
def test_nested_recipe_progress_in_file(
    child_fails: bool, recipe: Any, spirou_params: Any, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Record nested outcomes under a file-backed outer recipe."""
    progress_path = tmp_path / 'progress.jsonl'
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(progress_path))
    monkeypatch.setattr(drs_startup, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(drs_startup.drs_lock, 'reset_lock_dir',
                        lambda params: None)
    params = spirou_params.copy()
    params['GLOBAL.DEBUG'] = 0
    params['DRS.RECIPE_TYPE'] = 'nolog-tool'

    def child(recipe: Any, params: Any) -> Dict[str, Any]:
        """Mark child work and optionally raise a handled error."""
        progress.mark('child work')
        if child_fails:
            raise ValueError('child failure')
        return dict(value=42)

    def outer(recipe: Any, params: Any) -> Dict[str, Any]:
        """Run the nested recipe inside a marked section."""
        progress.mark('outer work')
        result, success = drs_startup.run(child, recipe, params)
        return dict(child_result=result, child_success=success,
                    path=progress.current_path())

    result, success = drs_startup.run(outer, recipe, params)

    assert success
    assert result['child_success'] == (not child_fails)
    assert result['path'] == ['Recipe', 'outer work']
    lines = progress_path.read_text().splitlines()
    records = [json.loads(line) for line in lines]
    assert [item['event'] for item in records].count('run_start') == 1
    assert [item['event'] for item in records].count('run_end') == 1
    child_end = next(item for item in records
                     if item['event'] == 'step_end'
                     and item['path'][-1] == 'child work')
    assert child_end['path'][:2] == ['Recipe', 'outer work']
    nested_end = next(item for item in records
                      if item['event'] == 'step_end'
                      and item['path'] == child_end['path'][:-1])
    expected_status = 'failed' if child_fails else 'complete'
    assert child_end['status'] == expected_status
    assert nested_end['status'] == expected_status
    assert records[-1]['status'] == 'complete'
    assert not progress.active()
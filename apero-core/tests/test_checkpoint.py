#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for step checkpoints (save, stop, resume and staleness)."""
import json
import os
from typing import Any, Dict, List

import numpy as np
import pytest

from aperocore import checkpoint
from aperocore import progress


# =============================================================================
# Define classes
# =============================================================================
class CountingParams(dict):
    """Minimal parameter mapping with an APERO-style read counter."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Create the mapping and its read counter.

        :param args: dict positional arguments.
        :param kwargs: dict keyword arguments.
        :return: None.
        """
        super().__init__(*args, **kwargs)
        self.used: Dict[str, int] = dict()

    def __getitem__(self, key: str) -> Any:
        """Count and return a parameter.

        :param key: Parameter name.
        :return: Parameter value.
        """
        self.used[key] = self.used.get(key, -1) + 1
        return super().__getitem__(key)


# =============================================================================
# Define functions
# =============================================================================
def _steps(params: CountingParams, calls: List[str]
           ) -> List[checkpoint.Step]:
    """Build three steps: make an array, scale it, sum it.

    :param params: Parameters read by the steps.
    :param calls: Receives the keys of the steps that ran.
    :return: Ordered steps.
    """
    def make(state: Dict[str, Any]) -> Dict[str, Any]:
        """Create the base image."""
        calls.append('make')
        size = params['CAL.SIZE']
        return dict(image=np.arange(size, dtype=float), label='base')

    def scale(state: Dict[str, Any]) -> Dict[str, Any]:
        """Scale the image."""
        calls.append('scale')
        params['LOG.LEVEL']
        return dict(image=state['image'] * params['CAL.FACTOR'])

    def total(state: Dict[str, Any]) -> Dict[str, Any]:
        """Sum the image."""
        calls.append('total')
        return dict(total=float(np.sum(state['image'])))

    return [checkpoint.Step('make', 'Make', make, settings=dict(n=1)),
            checkpoint.Step('scale', 'Scale', scale),
            checkpoint.Step('total', 'Total', total)]


def _params() -> CountingParams:
    """Build the default parameters."""
    return CountingParams({'CAL.SIZE': 4, 'CAL.FACTOR': 2.0,
                           'LOG.LEVEL': 'info'})


def _science(key: str) -> bool:
    """Track only CAL parameters."""
    return key.startswith('CAL.')


# =============================================================================
# Define tests
# =============================================================================
def test_saves_a_checkpoint_after_each_step(tmp_path: Any) -> None:
    """Every step writes arrays, values and metadata."""
    params, calls = _params(), []
    result = checkpoint.run(_steps(params, calls), params=params,
                            save_dir=str(tmp_path), track=_science)
    assert calls == ['make', 'scale', 'total']
    assert result['state']['total'] == 12.0
    found = checkpoint.list_checkpoints(str(tmp_path))
    assert [item['step'] for item in found] == ['make', 'scale', 'total']
    meta = json.loads((tmp_path / 'scale' / 'meta.json').read_text())
    # only the parameters each step read are recorded (filtered by track)
    assert meta['history'][0]['params'] == {'CAL.SIZE': 4}
    assert meta['history'][1]['params'] == {'CAL.FACTOR': 2.0}
    assert meta['history'][0]['settings'] == {'n': 1}


def test_stop_then_resume_with_changed_later_parameter(tmp_path: Any
                                                       ) -> None:
    """A later parameter may change; earlier steps are not re-run."""
    params, calls = _params(), []
    first = checkpoint.run(_steps(params, calls), params=params,
                           save_dir=str(tmp_path / 'a'), stop='make',
                           track=_science)
    assert first['stopped_after'] == 'make'
    assert calls == ['make']
    # change a parameter only the later steps read and resume
    params, calls = _params(), []
    params['CAL.FACTOR'] = 3.0
    second = checkpoint.run(_steps(params, calls), params=params,
                            save_dir=str(tmp_path / 'b'),
                            resume=str(tmp_path / 'a' / 'make'),
                            track=_science)
    assert calls == ['scale', 'total']
    assert second['state']['total'] == 18.0
    assert second['state']['label'] == 'base'
    assert second['resumed_from'] == os.path.realpath(tmp_path / 'a' / 'make')


def test_go_back_to_an_earlier_checkpoint(tmp_path: Any) -> None:
    """The first checkpoint can be re-used after a later run."""
    params, calls = _params(), []
    checkpoint.run(_steps(params, calls), params=params,
                   save_dir=str(tmp_path / 'a'), track=_science)
    for factor, expected in [(5.0, 30.0), (1.0, 6.0)]:
        params, calls = _params(), []
        params['CAL.FACTOR'] = factor
        result = checkpoint.run(_steps(params, calls), params=params,
                                resume=str(tmp_path / 'a' / 'make'),
                                track=_science)
        assert result['state']['total'] == expected
        assert calls == ['scale', 'total']


def test_changed_input_of_completed_step_is_stale(tmp_path: Any) -> None:
    """Resuming after a used parameter changed is refused."""
    params, calls = _params(), []
    checkpoint.run(_steps(params, calls), params=params,
                   save_dir=str(tmp_path), stop='scale', track=_science)
    params, calls = _params(), []
    params['CAL.FACTOR'] = 3.0
    with pytest.raises(checkpoint.CheckpointError) as error:
        checkpoint.run(_steps(params, calls), params=params,
                       resume=str(tmp_path / 'scale'), track=_science)
    assert error.value.reason == 'stale'
    assert error.value.details['changes'][0]['name'] == 'CAL.FACTOR'
    assert calls == []


def test_untracked_parameter_change_is_ignored(tmp_path: Any) -> None:
    """Logging-like parameters never make a checkpoint stale."""
    params, calls = _params(), []
    checkpoint.run(_steps(params, calls), params=params,
                   save_dir=str(tmp_path), stop='scale', track=_science)
    params, calls = _params(), []
    params['LOG.LEVEL'] = 'debug'
    result = checkpoint.run(_steps(params, calls), params=params,
                            resume=str(tmp_path / 'scale'), track=_science)
    assert calls == ['total']
    assert result['warnings'] == []


def test_changed_setting_is_stale(tmp_path: Any) -> None:
    """A changed explicit step setting is detected."""
    params, calls = _params(), []
    checkpoint.run(_steps(params, calls), params=params,
                   save_dir=str(tmp_path), stop='make', track=_science)
    steps = _steps(_params(), [])
    steps[0].settings['n'] = 2
    with pytest.raises(checkpoint.CheckpointError) as error:
        checkpoint.run(steps, params=_params(),
                       resume=str(tmp_path / 'make'), track=_science)
    assert error.value.details['changes'][0]['kind'] == 'setting'


def test_invalid_controls_are_rejected(tmp_path: Any) -> None:
    """Unknown stops, stops before the resume point and plan changes."""
    params = _params()
    with pytest.raises(checkpoint.CheckpointError) as error:
        checkpoint.run(_steps(params, []), params=params, stop='nope')
    assert error.value.reason == 'unknown_stop'
    checkpoint.run(_steps(params, []), params=params,
                   save_dir=str(tmp_path), stop='scale')
    with pytest.raises(checkpoint.CheckpointError) as error:
        checkpoint.run(_steps(_params(), []), params=_params(),
                       resume=str(tmp_path / 'scale'), stop='make')
    assert error.value.reason == 'stop_before_resume'
    with pytest.raises(checkpoint.CheckpointError) as error:
        checkpoint.run(_steps(_params(), [])[:2], params=_params(),
                       resume=str(tmp_path / 'scale'))
    assert error.value.reason == 'plan_changed'
    with pytest.raises(checkpoint.CheckpointError) as error:
        checkpoint.run(_steps(_params(), []), resume=str(tmp_path / 'none'))
    assert error.value.reason == 'missing'


def test_unsupported_state_value_is_rejected(tmp_path: Any) -> None:
    """Values that would need pickle are an explicit error."""
    step = checkpoint.Step('obj', 'Object',
                           lambda state: dict(thing=object()))
    with pytest.raises(checkpoint.CheckpointError) as error:
        checkpoint.run([step], save_dir=str(tmp_path))
    assert error.value.reason == 'unsupported'
    assert checkpoint.list_checkpoints(str(tmp_path)) == []


def test_progress_records_restored_steps(tmp_path: Any) -> None:
    """Resumed runs mark the earlier steps restored in progress events."""
    params = _params()
    checkpoint.run(_steps(params, []), params=params,
                   save_dir=str(tmp_path), stop='make')
    events: List[Dict[str, Any]] = []
    progress.set_writer(lambda event, **fields: events.append(
        dict(event=event, **fields)))
    try:
        checkpoint.run(_steps(_params(), []), params=_params(),
                       resume=str(tmp_path / 'make'))
    finally:
        progress.set_writer(None)
    ends = [(item['path'], item['status']) for item in events
            if item['event'] == 'step_end']
    assert ends[0] == (['Make'], 'restored')
    assert (['Scale'], 'complete') in ends
    assert events[0]['event'] == 'checkpoint_resume'


def test_arrays_are_stored_once(tmp_path: Any) -> None:
    """Unchanged arrays are shared between steps and runs."""
    store = tmp_path / 'store'
    params = _params()
    checkpoint.run(_steps(params, []), params=params,
                   save_dir=str(tmp_path / 'a'), store_dir=str(store))
    # make -> base image, scale -> scaled image (total adds no array)
    assert len(list(store.glob('*.npy'))) == 2
    checkpoint.run(_steps(_params(), []), params=_params(),
                   save_dir=str(tmp_path / 'b'), store_dir=str(store),
                   resume=str(tmp_path / 'a' / 'make'))
    # the resumed run recomputes the same scaled image: nothing new
    assert len(list(store.glob('*.npy'))) == 2

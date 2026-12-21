#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for detector static progress steps and checkpoints."""
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pytest

from aperocore import checkpoint
from aperocore import progress
from apero.dev import get_base_params
from apero.tools.module.static import drs_static
from apero.tools.module.static import static_detector


# =============================================================================
# Define classes
# =============================================================================
class FakeRecipe:
    """Recipe stand-in recording plot calls."""

    def __init__(self) -> None:
        """Create the plot call record.

        :return: None.
        """
        self.plots: List[str] = []

    def plot(self, name: str, **kwargs: Any) -> None:
        """Record a plot request.

        :param name: Plot name.
        :param kwargs: Plot values.
        :return: None.
        """
        self.plots.append(name)


# =============================================================================
# Define functions
# =============================================================================
@pytest.fixture(name='detector')
def fixture_detector(tmp_path: Path, monkeypatch: Any) -> Dict[str, Any]:
    """Replace the heavy work functions with small deterministic ones.

    :param tmp_path: Temporary directory supplied by pytest.
    :param monkeypatch: pytest monkeypatch fixture.
    :return: dict(params, sparams, calls).
    """
    calls: List[str] = []

    def median_dark(params, recipe, in_path, det_path, files):
        calls.append('median_dark')
        return np.full((4, 4), float(len(files)))

    def median_led(params, recipe, in_path, det_path, dark, files, eng):
        calls.append('median_led')
        return dark + 10.0

    def high_pass_flat(params, recipe, det_path, led, binsize, thres, frac):
        calls.append('high_pass_flat')
        return led / float(binsize)

    def dark_curr(params, recipe, in_path, det_path, files, shortest):
        calls.append('dark_current')
        # the dark current reads an instrument constant (tracked input)
        amps = params['PP.TOTAL_AMP_NUM']
        return np.zeros((4, 4)) + amps, np.ones((4, 4))

    def hotpix(params, recipe, det_path, dark0, flat, threshold):
        calls.append('hotpix_map')
        return dict(xpix=np.array([1]), ypix=np.array([2]),
                    nsig=np.array([9.0]))

    monkeypatch.setattr(static_detector, 'create_median_dark', median_dark)
    monkeypatch.setattr(static_detector, 'create_median_led', median_led)
    monkeypatch.setattr(static_detector, 'create_high_pass_flat',
                        high_pass_flat)
    monkeypatch.setattr(static_detector, 'create_dark_curr', dark_curr)
    monkeypatch.setattr(static_detector, 'create_hotpix_map', hotpix)
    for name in (checkpoint.ENV_DIR, checkpoint.ENV_RESUME,
                 checkpoint.ENV_STOP):
        monkeypatch.delenv(name, raising=False)
    raw = tmp_path / 'raw'
    raw.mkdir()
    sparams = dict(inpath=str(raw), outpath=str(tmp_path / 'out'),
                   files=dict(raw_dark_files=['d1.fits', 'd2.fits'],
                              raw_led_files=['l1.fits'],
                              engineering_flat=None),
                   detector=dict(flat_bin_size=2, led_threshold=0.5,
                                 frac_flat_bad=0.1, dark_threshold=3.0))
    return dict(params=get_base_params('SPIROU'), sparams=sparams,
                calls=calls)


def _run(detector: Dict[str, Any], monkeypatch: Any, **env: str
         ) -> FakeRecipe:
    """Run the detector static main with checkpoint controls.

    :param detector: Fixture values.
    :param monkeypatch: pytest monkeypatch fixture.
    :param env: Checkpoint environment variables to set.
    :return: The recipe stand-in.
    """
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    recipe = FakeRecipe()
    detector['calls'].clear()
    static_detector.main(detector['params'], recipe, detector['sparams'])
    return recipe


# =============================================================================
# Define tests
# =============================================================================
def test_plan_matches_progress_marks(detector: Dict[str, Any],
                                     monkeypatch: Any) -> None:
    """The published plan and the recorded steps use the same names."""
    events: List[Dict[str, Any]] = []
    progress.set_writer(lambda event, **fields: events.append(
        dict(event=event, **fields)))
    try:
        progress.start('Recipe')
        recipe = _run(detector, monkeypatch)
        progress.end()
    finally:
        progress.set_writer(None)
    plan = [item for item in events if item['event'] == 'plan'][0]['plan']
    assert plan[0]['name'] == 'Recipe'
    planned = [node['name'] for node in plan[0]['children']]
    started = [item['path'][1] for item in events
               if item['event'] == 'step_start' and len(item['path']) == 2]
    assert started == planned
    assert len(planned) == 6
    assert all(node['func'] for node in plan[0]['children'])
    # each step draws its own summary plot as soon as its product exists
    assert recipe.plots == ['SUM_STATIC_DARK', 'SUM_STATIC_LED',
                            'SUM_STATIC_FLAT', 'STATIC_DET',
                            'SUM_STATIC_DET', 'SUM_STATIC_HOTPIX']


def test_stop_and_resume_from_checkpoint(detector: Dict[str, Any],
                                         monkeypatch: Any,
                                         tmp_path: Path) -> None:
    """Stop after the flat, change a later setting, resume twice."""
    first = tmp_path / 'ckpt' / 'a'
    recipe = _run(detector, monkeypatch, APERO_CHECKPOINT_DIR=str(first),
                  APERO_CHECKPOINT_STOP='high_pass_flat')
    assert detector['calls'] == ['median_dark', 'median_led',
                                 'high_pass_flat']
    assert recipe.plots == ['SUM_STATIC_DARK', 'SUM_STATIC_LED',
                            'SUM_STATIC_FLAT']
    saved = [item['step'] for item in checkpoint.list_checkpoints(str(first))]
    assert saved == ['median_dark', 'median_led', 'high_pass_flat']
    # a setting used only by a later step may change
    detector['sparams']['detector']['dark_threshold'] = 5.0
    monkeypatch.delenv(checkpoint.ENV_STOP)
    recipe = _run(detector, monkeypatch,
                  APERO_CHECKPOINT_DIR=str(tmp_path / 'ckpt' / 'b'),
                  APERO_CHECKPOINT_RESUME=str(first / 'high_pass_flat'))
    assert detector['calls'] == ['dark_current', 'hotpix_map']
    assert recipe.plots == ['STATIC_DET', 'SUM_STATIC_DET',
                            'SUM_STATIC_HOTPIX']
    # go back to the first checkpoint again
    recipe = _run(detector, monkeypatch,
                  APERO_CHECKPOINT_RESUME=str(first / 'median_dark'))
    assert detector['calls'] == ['median_led', 'high_pass_flat',
                                 'dark_current', 'hotpix_map']
    meta = json.loads((first / 'median_dark' / 'meta.json').read_text())
    assert meta['history'][0]['settings']['raw_dark_files'] == [
        'd1.fits', 'd2.fits']


def test_changed_earlier_setting_is_refused(detector: Dict[str, Any],
                                            monkeypatch: Any,
                                            tmp_path: Path) -> None:
    """A setting of a completed step makes its checkpoint stale."""
    first = tmp_path / 'ckpt'
    _run(detector, monkeypatch, APERO_CHECKPOINT_DIR=str(first),
         APERO_CHECKPOINT_STOP='high_pass_flat')
    monkeypatch.delenv(checkpoint.ENV_STOP)
    detector['sparams']['detector']['flat_bin_size'] = 4
    with pytest.raises(Exception) as error:
        _run(detector, monkeypatch,
             APERO_CHECKPOINT_RESUME=str(first / 'high_pass_flat'))
    assert 'flat_bin_size' in str(error.value)
    assert detector['calls'] == []


def test_tracked_parameter_is_recorded(detector: Dict[str, Any],
                                       monkeypatch: Any,
                                       tmp_path: Path) -> None:
    """Science constants a step reads are recorded; run values are not."""
    first = tmp_path / 'ckpt'
    _run(detector, monkeypatch, APERO_CHECKPOINT_DIR=str(first),
         APERO_CHECKPOINT_STOP='dark_current')
    meta = json.loads((first / 'dark_current' / 'meta.json').read_text())
    read = meta['history'][3]['params']
    assert 'PP.TOTAL_AMP_NUM' in read
    assert all(drs_static.checkpoint_tracked(key) for key in read)
    assert not drs_static.checkpoint_tracked('PID')
    assert not drs_static.checkpoint_tracked('LOG.CHAR_LEN')

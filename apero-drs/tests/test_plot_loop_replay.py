#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for streamed debug plots and the redrawing of looped plots."""
import json
import os
from pathlib import Path
from typing import Any, List

import numpy as np
import pytest

from aperocore.constants import param_functions
from apero.base import base as apero_base
from apero.plotting import loop_replay
from apero.plotting import plotter as plotter_module

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tests.test_plot_loop_replay'
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
# the environment a replay sets (restored after each test)
REPLAY_ENV = ('APEROCORE_PLOT_STREAM_DIR', 'APERO_QUEUE_PLOTS',
              loop_replay.ENV_STREAM_DEBUG, loop_replay.ENV_REPLAY,
              loop_replay.ENV_MAX_MB, 'MPLBACKEND', 'DISPLAY',
              'WAYLAND_DISPLAY')


# =============================================================================
# Define functions
# =============================================================================
def _stream(monkeypatch: pytest.MonkeyPatch, folder: Path,
            debug: bool = True) -> None:
    """Stream plots into a folder (optionally the debug plots too).

    :param monkeypatch: Environment overrides.
    :param folder: Stream folder.
    :param debug: Whether APERO_PLOT_STREAM_DEBUG is set.
    :return: None.
    """
    # (set first: each key is restored after the test, a replay sets them)
    for key in REPLAY_ENV:
        monkeypatch.setenv(key, '')
        monkeypatch.delenv(key)
    monkeypatch.setenv('APEROCORE_PLOT_STREAM_DIR', str(folder))
    monkeypatch.setenv('APERO_QUEUE_PLOTS', '1')
    monkeypatch.setenv('MPLBACKEND', 'Agg')
    monkeypatch.setenv('DISPLAY', '')
    if debug:
        monkeypatch.setenv(loop_replay.ENV_STREAM_DEBUG, '1')


def _params(spirou_params: Any) -> Any:
    """Parameters of a recipe run (with a process id).

    :param spirou_params: Default SPIROU parameters.
    :return: ParamDict copy.
    """
    params = spirou_params.copy()
    params['PID'] = 'PIDTEST'
    params['GLOBAL.PLOT_MODE'] = 0
    # the test plots have no switch (nominal debug plots need one)
    params['DEBUG.PLOT.TEST2'] = True
    params['DEBUG.PLOT.TEST3'] = True
    return params


def _index(folder: Path) -> List[dict]:
    """The streamed index entries of a folder.

    :param folder: Stream folder.
    :return: Index entries, oldest first.
    """
    path = folder / 'index.jsonl'
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def _loop_plot(plot: Any) -> int:
    """Draw the looped test plot (one figure per order).

    :param plot: Plotter.
    :return: The plotter's return value.
    """
    xvalues = np.arange(10.0)
    return plot('TEST3', ord=list(range(7)), x=np.array([xvalues] * 7),
                y=np.array([xvalues * order for order in range(7)]))


def test_stream_debug_draws_one_order_and_saves_inputs(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        spirou_params: Any) -> None:
    """A looped debug plot draws its middle order and saves its inputs."""
    _stream(monkeypatch, tmp_path)
    plot = plotter_module.Plotter(_params(spirou_params), recipe=None)
    assert plot.plotoption == 2
    assert _loop_plot(plot) == 1
    entries = _index(tmp_path)
    assert [entry['title'] for entry in entries] == ['Order 3']
    loop = entries[0]['loop']
    assert loop['loops'] == [dict(labels=[str(order) for order in range(7)],
                                  index=3)]
    assert (tmp_path / loop['replay']).is_file()


def test_replay_draws_the_requested_order(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        spirou_params: Any) -> None:
    """The saved inputs redraw any other order (nested loops: first)."""
    _stream(monkeypatch, tmp_path / 'run')
    plot = plotter_module.Plotter(_params(spirou_params), recipe=None)
    _loop_plot(plot)
    replay = tmp_path / 'run' / _index(tmp_path / 'run')[0]['loop']['replay']
    outdir = tmp_path / 'out'
    assert loop_replay.replay(str(replay), [5], str(outdir)) == 1
    entries = _index(outdir)
    assert [entry['title'] for entry in entries] == ['Order 5']
    # a replay never saves the inputs again
    assert 'replay' not in entries[0]['loop']
    assert entries[0]['loop']['loops'][0]['index'] == 5
    assert not (outdir / loop_replay.LOOP_DIR).exists()


def test_streaming_without_debug_keeps_every_order(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        spirou_params: Any) -> None:
    """Without APERO_PLOT_STREAM_DEBUG nominal streaming is unchanged."""
    _stream(monkeypatch, tmp_path, debug=False)
    params = _params(spirou_params)
    plot = plotter_module.Plotter(params, recipe=None)
    # (mode 0 streams the summary plots only)
    assert plot.plotoption == 1
    assert _loop_plot(plot) == 0
    plot = plotter_module.Plotter(params, recipe=None, mode=2)
    assert _loop_plot(plot) == 1
    entries = _index(tmp_path)
    assert len(entries) == 7
    assert all('loop' not in entry for entry in entries)
    assert not (tmp_path / loop_replay.LOOP_DIR).exists()


def test_failing_debug_plot_is_skipped_when_streamed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        spirou_params: Any) -> None:
    """A streamed debug plot that fails is skipped, not raised."""
    _stream(monkeypatch, tmp_path)
    params = _params(spirou_params)
    plot = plotter_module.Plotter(params, recipe=None)
    # the test plot needs its x and y values
    assert plot('TEST2') == 0
    _stream(monkeypatch, tmp_path, debug=False)
    plot = plotter_module.Plotter(params, recipe=None, mode=2)
    with pytest.raises(KeyError):
        plot('TEST2')


def test_saved_inputs_keep_parameter_dictionaries(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        spirou_params: Any) -> None:
    """Parameter dictionaries and arrays survive the saved inputs."""
    _stream(monkeypatch, tmp_path)
    props = param_functions.ParamDict()
    props.set('FLUX', np.arange(5.0), source='test')
    image = np.ones((1000, 1001))
    saved = loop_replay.write_replay(str(tmp_path), 'stem', 'TEST3',
                                     dict(eprops=props, image=image,
                                          fiber='AB'),
                                     _params(spirou_params))
    assert saved == dict(replay=os.path.join(loop_replay.LOOP_DIR,
                                             'stem.pkl'))
    data = loop_replay.load_replay(str(tmp_path / saved['replay']))
    assert data['name'] == 'TEST3'
    assert data['kwargs']['fiber'] == 'AB'
    assert np.all(data['kwargs']['eprops']['FLUX'] == np.arange(5.0))
    assert data['kwargs']['eprops'].sources['FLUX'] == 'test'
    # a large image is display-only: saved as float32
    assert data['kwargs']['image'].dtype == np.float32
    assert data['params']['PID'] == 'PIDTEST'
    data['kwargs']['eprops']['NEW'] = 1


def test_saved_inputs_respect_the_size_limit(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        spirou_params: Any) -> None:
    """Inputs larger than APERO_PLOT_LOOP_MAX_MB are not saved."""
    monkeypatch.setenv(loop_replay.ENV_MAX_MB, '0.001')
    saved = loop_replay.write_replay(str(tmp_path), 'stem', 'TEST3',
                                     dict(values=np.arange(10000.0)),
                                     _params(spirou_params))
    assert 'replay' not in saved
    assert 'MB' in saved['reason']
    assert not (tmp_path / loop_replay.LOOP_DIR).exists()


# =============================================================================
# End of code
# =============================================================================

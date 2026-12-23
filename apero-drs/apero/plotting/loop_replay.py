#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Redraw one element of a looped debug plot from its saved inputs.

A debug plot that loops over orders (``Plotter.plotloop``) asks, in a
terminal, which order to show next. A run that streams its plots to a GUI
cannot ask, so when ``APERO_PLOT_STREAM_DEBUG=1`` (onboarding) it draws one
representative element of each loop and saves the plot's inputs here. The
GUI then redraws any other element on request:

    python -m apero.plotting.loop_replay <replay.pkl> <indices.json> <outdir>

``indices`` holds the element shown by each loop of the plot call, in the
order the loops start (a nested loop is the second). The figure is
streamed into ``outdir`` (its ``index.jsonl`` names the png).

Created on 2026-12-22

@author: cook
"""
import copyreg
import io
import json
import os
import pickle
import sys
from typing import Any, List, Optional

import numpy as np

import apero
from aperocore.constants import param_functions

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.plotting.loop_replay.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero.__STRNAME__
__version__ = apero.__version__
__authors__ = apero.__authors__
__date__ = apero.__date__
__release__ = apero.__release__
# stream debug plots too, one element per loop (and save the inputs)
ENV_STREAM_DEBUG = 'APERO_PLOT_STREAM_DEBUG'
# the loop elements to draw (json list, set by the replay worker)
ENV_REPLAY = 'APERO_PLOT_LOOP_REPLAY'
# the largest saved inputs of one plot call (MB)
ENV_MAX_MB = 'APERO_PLOT_LOOP_MAX_MB'
DEFAULT_MAX_MB = 160.0
# the stream sub-folder of the saved inputs
LOOP_DIR = 'loops'
# the most loop elements listed (labels)
MAX_LABELS = 2000
# float64 images at least this size are saved as float32 (display only)
IMAGE_PIX = 1_000_000
# the version of the saved inputs
REPLAY_VERSION = 1


# =============================================================================
# Define functions
# =============================================================================
def stream_debug() -> bool:
    """
    Whether debug plots are streamed with one element per loop

    :return: bool, True when APERO_PLOT_STREAM_DEBUG=1
    """
    return os.environ.get(ENV_STREAM_DEBUG) == '1'


def replay_indices() -> Optional[List[int]]:
    """
    The loop elements a replay draws (APERO_PLOT_LOOP_REPLAY)

    :return: list of int, or None when this is not a replay
    """
    value = os.environ.get(ENV_REPLAY)
    if not value:
        return None
    try:
        indices = json.loads(value)
    except ValueError:
        return None
    if (type(indices) is not list
            or any(type(index) is not int for index in indices)):
        return None
    return indices


def default_index(values: list) -> int:
    """
    The element a loop shows first (the middle one)

    :param values: list, the loop elements

    :return: int, the position of the element
    """
    return len(values) // 2


def loop_labels(values: list) -> List[str]:
    """
    Readable labels of the loop elements

    :param values: list, the loop elements

    :return: list of str, one label per element (at most MAX_LABELS)
    """
    labels = []
    for value in values[:MAX_LABELS]:
        if isinstance(value, (np.integer, np.floating)):
            value = value.item()
        labels.append(str(value))
    return labels


def _rebuild_paramdict(items: dict, state: dict) -> param_functions.ParamDict:
    """
    Rebuild a parameter dictionary saved by _reduce_paramdict

    :param items: dict, the keys and values
    :param state: dict, the attributes (sources, instances, ...)

    :return: ParamDict, the parameter dictionary (unlocked)
    """
    pdict = param_functions.ParamDict()
    for key, value in items.items():
        dict.__setitem__(pdict, key, value)
    pdict.__dict__.update(state)
    pdict.locked = False
    return pdict


def _reduce_paramdict(pdict: param_functions.ParamDict) -> tuple:
    """
    Pickle a parameter dictionary (its items are restored before its
    attributes by the default pickling, which a ParamDict refuses)

    :param pdict: ParamDict, the parameter dictionary

    :return: tuple, the pickle reduction
    """
    return _rebuild_paramdict, (dict(pdict.items()), dict(pdict.__dict__))


def _reduce_array(array: np.ndarray) -> tuple:
    """
    Pickle a large float64 image as float32 (a display-only input)

    :param array: numpy array

    :return: tuple, the pickle reduction
    """
    if (array.dtype == np.float64 and array.ndim >= 2
            and array.size >= IMAGE_PIX):
        array = array.astype(np.float32)
    return array.__reduce_ex__(pickle.HIGHEST_PROTOCOL)


def max_bytes() -> int:
    """
    The largest saved inputs of one plot call (APERO_PLOT_LOOP_MAX_MB)

    :return: int, the size in bytes (0 = never save)
    """
    try:
        value = float(os.environ.get(ENV_MAX_MB, DEFAULT_MAX_MB))
    except ValueError:
        value = DEFAULT_MAX_MB
    return max(0, int(value * 1024 * 1024))


def write_replay(directory: str, stem: str, name: str, kwargs: dict,
                 params: Any) -> dict:
    """
    Save the inputs of a looped plot call

    :param directory: str, the stream folder
    :param stem: str, the file stem (unique within the stream folder)
    :param name: str, the plot name
    :param kwargs: dict, the keyword arguments of the plot call
    :param params: ParamDict, the parameters of the plotter

    :return: dict(replay=relative path) or dict(reason=why it was not saved)
    """
    limit = max_bytes()
    if limit == 0:
        return dict(reason='disabled')
    buffer = io.BytesIO()
    pickler = pickle.Pickler(buffer, protocol=pickle.HIGHEST_PROTOCOL)
    table = copyreg.dispatch_table.copy()
    table[param_functions.ParamDict] = _reduce_paramdict
    table[np.ndarray] = _reduce_array
    pickler.dispatch_table = table
    try:
        pickler.dump(dict(version=REPLAY_VERSION, name=name,
                          kwargs=dict(kwargs), params=params))
    except Exception as error:
        return dict(reason='inputs cannot be saved: {0}'.format(
            type(error).__name__))
    if buffer.tell() > limit:
        return dict(reason='inputs larger than {0:.0f} MB'.format(
            limit / 1024 / 1024))
    relative = os.path.join(LOOP_DIR, stem + '.pkl')
    path = os.path.join(directory, relative)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as rfile:
            rfile.write(buffer.getvalue())
    except OSError as error:
        return dict(reason='inputs not written: {0}'.format(error.strerror))
    return dict(replay=relative)


def load_replay(path: str) -> dict:
    """
    Load the inputs of a looped plot call (written by write_replay)

    :param path: str, the saved inputs

    :return: dict(name, kwargs, params)
    """
    with open(path, 'rb') as rfile:
        data = pickle.load(rfile)
    if type(data) is not dict or data.get('version') != REPLAY_VERSION:
        raise ValueError('Unsupported loop replay file')
    return data


def replay(path: str, indices: List[int], outdir: str) -> int:
    """
    Draw the requested loop elements of a saved plot call into outdir

    :param path: str, the saved inputs
    :param indices: list of int, the element of each loop
    :param outdir: str, the stream folder of the redrawn figure

    :return: int, 1 when the plot was drawn
    """
    os.environ['APEROCORE_PLOT_STREAM_DIR'] = outdir
    os.environ['APERO_QUEUE_PLOTS'] = '1'
    os.environ[ENV_STREAM_DEBUG] = '1'
    os.environ[ENV_REPLAY] = json.dumps(indices)
    os.environ['MPLBACKEND'] = 'Agg'
    os.environ['DISPLAY'] = ''
    os.environ['WAYLAND_DISPLAY'] = ''
    # the replay saves nothing again
    os.environ[ENV_MAX_MB] = '0'
    data = load_replay(path)
    from apero.plotting import plotter
    kwargs = dict(data['kwargs'])
    fiber = kwargs.pop('fiber', None)
    plot = plotter.Plotter(data['params'], recipe=None, mode=2)
    return plot(data['name'], fiber=fiber, **kwargs)


def main(args: List[str]) -> int:
    """
    Command line entry: loop_replay <replay.pkl> <indices.json> <outdir>

    :param args: list of str, the command line arguments

    :return: int, the exit code
    """
    if len(args) != 3:
        print('usage: loop_replay <replay.pkl> <indices.json> <outdir>')
        return 2
    indices = json.loads(args[1])
    if (type(indices) is not list
            or any(type(index) is not int for index in indices)):
        print('indices must be a json list of integers')
        return 2
    drawn = replay(args[0], indices, args[2])
    return 0 if drawn else 1


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

# =============================================================================
# End of code
# =============================================================================

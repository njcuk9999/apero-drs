#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Synthetic local queue integration tests for progress and plot streams."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import sys
from typing import Any, Dict

import pytest

from apero import dev
from apero.base import base as apero_base
from apero.tools.module.processing import drs_queue as queue
from apero.tools.module.processing import drs_queue_gui as gui
from apero.utils import drs_startup
from aperocore import progress


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tests.test_queue_stream_end_to_end'
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__


# =============================================================================
# Define classes
# =============================================================================


# =============================================================================
# Define functions
# =============================================================================
@pytest.mark.parametrize('failed', [False, True])
def test_preprocess_plan_precedes_work_and_closes_steps(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        failed: bool) -> None:
    """Publish the plan before work and close nested steps on every outcome.

    :param tmp_path: isolated progress output directory
    :param monkeypatch: environment and recipe runner isolation
    :param failed: whether the inner recipe raises
    :return: None
    """
    params = dev.get_base_params('SPIROU')
    params['INPUTS'] = dict(FILES=[[], [None]])
    path = tmp_path / 'progress.jsonl'
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(path))

    def body(recipe: Any, local_params: Any) -> Dict[str, Any]:
        """Provide recipe identity without running scientific processing.

        :param recipe: unused recipe
        :param local_params: unused parameters
        :return: empty result
        """
        return dict()

    body.__module__ = 'apero.recipes.spirou.apero_preprocess_spirou'

    def run_body(*run_args: Any) -> tuple:
        """Enter nested steps after confirming the plan already exists.

        :param run_args: unused runner arguments
        :return: empty result and success
        """
        records = [json.loads(line) for line in path.read_text().splitlines()]
        plan = next(record['plan'] for record in records
                    if record['event'] == 'plan')
        file_node = plan[0]['children'][1]
        progress.start(file_node['name'])
        progress.mark(file_node['children'][0]['name'])
        if failed:
            raise RuntimeError('planned recipe failure')
        return dict(), True

    monkeypatch.setattr(drs_startup, '_run_recipe', run_body)
    if failed:
        with pytest.raises(RuntimeError, match='planned recipe failure'):
            drs_startup.run(body, None, params)
    else:
        drs_startup.run(body, None, params)
    records = [json.loads(line) for line in path.read_text().splitlines()]
    ended = [record for record in records if record['event'] == 'step_end']
    assert len(ended) == 3
    assert ended[-1]['path'] == ['Recipe']
    assert all(record['status'] == ('failed' if failed else 'complete')
               for record in ended)
    assert not progress.active()


def _synthetic_recipe(recipe: Any, params: Any) -> Dict[str, Any]:
    """Produce a real figure within a marked recipe step.

    :param recipe: Unused synthetic recipe.
    :param params: Profile-free parameters.
    :return: Synthetic recipe result.
    """
    from matplotlib.figure import Figure
    from aperocore.gui import mpl_stream

    progress.mark('Synthetic work')
    if os.environ.get('SYNTHETIC_PREPROCESS') == '1':
        import numpy as np
        from apero.instruments.spirou.recipe_definitions import apero_preprocess
        from apero.plotting.plotter import Plotter
        from apero.science.preprocessing import gen_pp

        params['PID'] = 'stream-test'
        params['PATH.PLOT'] = os.environ['APEROCORE_PLOT_STREAM_DIR']
        recipe = apero_preprocess
        recipe.plot = Plotter(params, recipe, mode=0)
        recipe.plot.set_location()
        image = np.arange(64 * 64, dtype=float).reshape(64, 64)
        ramp_args = [recipe, image, image, image, image, 'synthetic.fits']
        gen_pp.plot_ramp_diagnostics(*ramp_args)
        return dict(value=42)
    figure = Figure()
    figure.add_subplot().plot([0, 1], [1, 2])
    figure.gui_info = dict(title='Synthetic plot', name='synthetic')
    entry = mpl_stream.stream_figure(figure)
    print('STREAM_ENTRY=' + json.dumps(entry), flush=True)
    if os.environ.get('SYNTHETIC_FAIL') == '1':
        raise RuntimeError('synthetic child failure')
    return dict(value=42)


def _child() -> None:
    """Execute the synthetic recipe through the actual startup runner.

    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['GLOBAL.DEBUG'] = 1
    paths = dict(progress=os.environ.get('APERO_PROGRESS_FILE'),
                 plots=os.environ.get('APEROCORE_PLOT_STREAM_DIR'))
    print('STREAM_PATHS=' + json.dumps(paths), flush=True)
    result, success = drs_startup.run(_synthetic_recipe, None, params)
    if not success or result['value'] != 42:
        raise RuntimeError('synthetic recipe did not complete')


@pytest.mark.parametrize('mode', [
    'success', 'failure', 'disabled', 'per-run-off', 'preprocessing'])
def test_local_queue_progress_and_plots(tmp_path: Path,
                                        monkeypatch: pytest.MonkeyPatch,
                                        mode: str) -> None:
    """Run a child and inspect its actual queue progress and figure.

    :param tmp_path: Isolated queue directory.
    :param monkeypatch: Queue and environment isolation.
    :param mode: Successful stream, failing stream, or disabled stream.
    :return: None.
    """
    monkeypatch.setenv('DRS_UCONFIG', str(tmp_path / 'unused-config'))
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(tmp_path))
    monkeypatch.setattr(queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(queue, 'fail_stale_running',
                        lambda params: dict(moved=0))
    monkeypatch.setattr(queue, '_chain_is_active', lambda params: False)
    monkeypatch.setattr(queue, '_build_task_command',
                        lambda task: task['runstring'])
    monkeypatch.setenv('APERO_QUEUE_PROGRESS',
                       '0' if mode == 'disabled' else '1')
    monkeypatch.setenv('APERO_QUEUE_PLOTS', '1')
    monkeypatch.setenv('MPLBACKEND', 'Agg')
    monkeypatch.setenv('SYNTHETIC_FAIL', '1' if mode == 'failure' else '0')
    monkeypatch.setenv('SYNTHETIC_PREPROCESS',
                       '1' if mode == 'preprocessing' else '0')

    group = 'APERO-QUEUE-GROUP-00000000001-0001-TEST'
    run = 'APERO-QUEUE-RUN-00000001.yaml'
    qid = group + '/' + run
    command = shlex.join([sys.executable, str(Path(__file__).resolve())])
    pending = tmp_path / 'pending' / group / run
    pending.parent.mkdir(parents=True)
    queue.base.write_yaml(dict(state='pending', runstring=command),
                          str(pending))

    if mode == 'per-run-off':
        summary = queue._queue_run_once(
            params, str(tmp_path), 1, 'linear', stream_progress=False,
            stream_plots=False)
    else:
        summary = queue._queue_run_once(
            params, str(tmp_path), 1, 'linear')
    log_path = Path(queue.get_task_log_path(str(tmp_path), group, run))
    log = log_path.read_text() if log_path.exists() else 'missing child log'
    expected_state = 'failed' if mode == 'failure' else 'complete'
    assert summary['n_run'] == 1, (summary, log)
    assert summary['n_' + expected_state] == 1, (summary, log)
    assert (tmp_path / expected_state / group / run).is_file(), log
    paths_line = next(line for line in log.splitlines()
                      if line.startswith('STREAM_PATHS='))
    paths = json.loads(paths_line.partition('=')[2])
    snapshot = gui.get_task_progress(params, qid)
    assert snapshot['qid'] == qid
    assert snapshot['state'] == expected_state
    assert snapshot['error'] is None

    if mode in ['disabled', 'per-run-off']:
        assert paths == dict(progress=None, plots=None)
        assert snapshot['attempt'] is None
        assert snapshot['events'] == []
        assert 'STREAM_ENTRY=null' in log
        return

    attempt = snapshot['attempt']
    assert attempt is not None, (snapshot, log)
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    directory = tmp_path / 'output' / 'progress' / task_hash
    assert Path(paths['progress']) == directory / (attempt + '.jsonl')
    assert Path(paths['plots']) == directory / attempt
    assert Path(paths['progress']).is_file()
    assert 'APERO PROGRESS | Recipe / Synthetic work' in log
    events = snapshot['events']
    assert events[0]['event'] == 'run_start', (snapshot, log)
    assert events[-1]['event'] == 'run_end', (snapshot, log)
    assert events[-1]['status'] == expected_state
    step_path = ['Recipe', 'Synthetic work']
    assert any(event['event'] == 'step_start' and
               event['path'] == step_path for event in events)
    if mode == 'failure':
        assert 'synthetic child failure' in log
        assert 'synthetic child failure' in events[-1]['error']

    plots = gui.get_task_plots(params, qid, attempt)
    assert plots['qid'] == qid and plots['attempt'] == attempt
    assert plots['error'] is None and not plots['reset'], (plots, log)
    assert len(plots['plots']) == 1, (plots, log)
    plot = plots['plots'][0]
    if mode == 'preprocessing':
        assert 'synthetic.fits' in plot['title']
        assert plot['name'] == 'SUM_PP_RAMP'
    else:
        assert plot['title'] == 'Synthetic plot'
        assert plot['name'] == 'synthetic'
    assert plot['step']['path'] == step_path
    image = gui.get_task_plots(params, qid, attempt, plot['file'])
    assert image['error'] is None, (image, log)
    assert image['image'].startswith(b'\x89PNG\r\n\x1a\n')
    assert image['image'] == (directory / attempt / plot['file']).read_bytes()
    assert len(list((directory / attempt).glob('*.mplfig'))) == 1


@pytest.mark.parametrize('mpmode', ['process', 'pool'])
def test_parallel_preprocessing_plot_isolation(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mpmode: str) -> None:
    """Keep concurrent preprocessing plots in their own claimed attempts.

    :param tmp_path: isolated queue directory
    :param monkeypatch: queue and environment isolation
    :param mpmode: local multiprocessing mode
    :return: None
    """
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(tmp_path))
    monkeypatch.setattr(queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(queue, 'fail_stale_running', lambda params: dict(moved=0))
    monkeypatch.setattr(queue, '_chain_is_active', lambda params: False)
    monkeypatch.setattr(queue, '_build_task_command',
                        lambda task: task['runstring'])
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    monkeypatch.setenv('APERO_QUEUE_PLOTS', '1')
    monkeypatch.setenv('MPLBACKEND', 'Agg')
    monkeypatch.setenv('SYNTHETIC_FAIL', '0')
    monkeypatch.setenv('SYNTHETIC_PREPROCESS', '1')
    group = 'APERO-QUEUE-GROUP-00000000001-0001-TEST'
    command = shlex.join([sys.executable, str(Path(__file__).resolve())])
    qids = []
    for index in range(2):
        run = 'APERO-QUEUE-RUN-{0:08d}.yaml'.format(index)
        pending = tmp_path / 'pending' / group / run
        pending.parent.mkdir(parents=True, exist_ok=True)
        queue.base.write_yaml(dict(state='pending', runstring=command),
                              str(pending))
        qids.append(group + '/' + run)
    summary = queue._queue_run_once(params, str(tmp_path), 2, mpmode)
    assert summary['n_complete'] == 2
    attempts = []
    for qid in qids:
        snapshot = gui.get_task_progress(params, qid)
        attempt = snapshot['attempt']
        assert attempt is not None
        attempts.append(attempt)
        plots = gui.get_task_plots(params, qid, attempt)
        assert plots['error'] is None
        assert len(plots['plots']) == 1
        image = gui.get_task_plots(params, qid, attempt,
                                   plots['plots'][0]['file'])
        assert image['image'].startswith(b'\x89PNG\r\n\x1a\n')
    assert attempts[0] != attempts[1]
    assert gui.get_task_plots(params, qids[0], attempts[1])['error']


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    _child()

# =============================================================================
# End of code
# =============================================================================
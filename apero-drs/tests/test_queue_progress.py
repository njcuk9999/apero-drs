#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for independently recorded queue task attempts."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import sys
from typing import Any

import pytest

from apero import dev
from apero.tools.module.processing import drs_queue as queue
from apero.tools.module.processing import drs_queue_gui as gui
from apero.tools.module.processing import drs_queue_stats as stats


def test_claim_token_changes_on_retry(tmp_path: Path) -> None:
    """Every pending-to-running transition gets a new claim identity.

    :param tmp_path: Temporary queue root.
    :return: None.
    """
    group = 'group'
    run = 'run.yaml'
    pending = tmp_path / 'pending' / group / run
    pending.parent.mkdir(parents=True)
    pending.write_text('runstring: true\nstate: pending\n')
    assert queue.move_run_file(str(tmp_path), group, run, 'pending', 'running')
    running = tmp_path / 'running' / group / run
    first = queue.base.load_yaml(str(running))['progress_claim']
    assert queue.move_run_file(str(tmp_path), group, run, 'running', 'pending')
    assert queue.move_run_file(str(tmp_path), group, run, 'pending', 'running')
    second = queue.base.load_yaml(str(running))['progress_claim']
    assert first != second


def test_old_local_completion_does_not_finish_retry(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """An old local result cannot complete a newer running claim.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Queue and execution overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(tmp_path))
    monkeypatch.setattr(queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(queue, 'fail_stale_running',
                        lambda params: dict(moved=0))
    monkeypatch.setattr(queue, '_chain_is_active', lambda params: False)
    group = 'APERO-QUEUE-GROUP-00000000001-0001-TEST'
    run = 'APERO-QUEUE-RUN-00000001.yaml'
    pending = tmp_path / 'pending' / group / run
    pending.parent.mkdir(parents=True)
    queue.base.write_yaml(dict(state='pending', runstring='true'), str(pending))
    new_claim = []

    def execute(params: Any, tasks: Any, *args: Any, **kwargs: Any) -> dict:
        """Replace the old claim with a retry before its result arrives."""
        old_claim = tasks[0]['progress_claim']
        assert queue.move_run_file(str(tmp_path), group, run, 'running',
                                   'pending')
        assert queue.move_run_file(str(tmp_path), group, run, 'pending',
                                   'running')
        running = tmp_path / 'running' / group / run
        new_claim.append(queue.base.load_yaml(str(running))['progress_claim'])
        assert old_claim != new_claim[0]
        return {run: True}

    monkeypatch.setattr(queue, '_execute_tasks', execute)
    summary = queue._queue_run_once(params, str(tmp_path), 1, 'linear')
    assert summary['n_stopped'] == 1
    assert (tmp_path / 'running' / group / run).is_file()
    assert not (tmp_path / 'complete' / group / run).exists()


def test_old_local_pid_does_not_replace_retry_pid(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """A delayed old launch cannot attach its PID to the retry.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Queue path override.
    :return: None.
    """
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(tmp_path))
    running = tmp_path / 'running' / 'group' / 'run.yaml'
    running.parent.mkdir(parents=True)
    queue.base.write_yaml(dict(runstring='true', state='running',
                               progress_claim='b' * 32, pid=456),
                          str(running))
    task = dict(run_path=str(running), queue_path=str(tmp_path),
                progress_claim='a' * 32)
    queue._set_task_pid(task, 123)
    assert queue.base.load_yaml(str(running))['pid'] == 456


def test_current_local_claim_records_pid(tmp_path: Path) -> None:
    """The claim guard still permits normal PID registration.

    :param tmp_path: Temporary queue root.
    :return: None.
    """
    running = tmp_path / 'running' / 'group' / 'run.yaml'
    running.parent.mkdir(parents=True)
    queue.base.write_yaml(dict(runstring='true', state='running',
                               progress_claim='a' * 32), str(running))
    task = dict(run_path=str(running), queue_path=str(tmp_path),
                progress_claim='a' * 32)
    queue._set_task_pid(task, 123)
    assert queue.base.load_yaml(str(running))['pid'] == 123


def test_delayed_local_and_monitor_launches_reject_old_claim(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """A replaced claim cannot start either kind of actual child process.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Command override.
    :return: None.
    """
    qid = 'group/run.yaml'
    running = tmp_path / 'running' / qid
    running.parent.mkdir(parents=True)
    record = dict(state='running', runstring='true',
                  progress_claim='b' * 32, progress_started=True)
    queue.base.write_yaml(record, str(running))
    marker = tmp_path / 'started'
    command = shlex.join(['touch', str(marker)])
    monkeypatch.setattr(queue, '_build_task_command',
                        lambda task: task['runstring'])
    task = dict(group='group', run_file='run.yaml', run_path=str(running),
                queue_path=str(tmp_path), progress_claim='a' * 32,
                stats_dir=queue.get_stats_dir(str(tmp_path)),
                log_path=queue.get_task_log_path(str(tmp_path), 'group',
                                                 'run.yaml'),
                runstring=command, shortname='TEST', recipe='test')
    assert not queue._run_task(task)[1]
    monitor = [sys.executable, stats.__file__, '--stats', task['stats_dir'],
               '--qid', qid, '--claim', 'a' * 32, '--', 'touch', str(marker)]
    result = subprocess.run(monitor, capture_output=True)
    assert result.returncode != 0
    assert not marker.exists()
    assert queue.base.load_yaml(str(running))['progress_claim'] == 'b' * 32


def test_local_completion_then_disabled_retry(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """A completed local attempt is not reused by an unrecorded retry.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Queue and environment overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(tmp_path))
    monkeypatch.setattr(queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(queue, 'fail_stale_running',
                        lambda params: dict(moved=0))
    monkeypatch.setattr(queue, '_chain_is_active', lambda params: False)
    monkeypatch.setattr(queue, '_build_task_command',
                        lambda task: task['runstring'])
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    group = 'APERO-QUEUE-GROUP-00000000001-0001-TEST'
    run = 'APERO-QUEUE-RUN-00000001.yaml'
    qid = group + '/' + run
    child = ('import os; from pathlib import Path; '
             'p = os.environ.get("APERO_PROGRESS_FILE"); '
             'Path(p).write_text("{\\"event\\":\\"done\\"}\\n") '
             'if p else None')
    command = shlex.join([sys.executable, '-c', child])
    pending = tmp_path / 'pending' / group / run
    pending.parent.mkdir(parents=True)
    queue.base.write_yaml(dict(state='pending', runstring=command),
                          str(pending))
    result = queue._queue_run_once(params, str(tmp_path), 1, 'linear')
    assert result['n_complete'] == 1
    previous = gui.get_task_progress(params, qid)
    assert previous['events'] == [dict(event='done')]
    assert not previous['stale']
    assert queue.move_run_file(str(tmp_path), group, run, 'complete',
                               'pending')
    monkeypatch.delenv('APERO_QUEUE_PROGRESS')
    result = queue._queue_run_once(params, str(tmp_path), 1, 'linear')
    assert result['n_complete'] == 1
    current = gui.get_task_progress(params, qid, previous['attempt'])
    assert current['attempt'] is None
    assert current['events'] == []
    assert current['reset']


@pytest.mark.parametrize(('progress', 'plots', 'expected'), [
    ('False', 'False', (False, False)),
    ('True', 'False', (True, False)),
    ('False', 'True', (True, True)),
])
def test_cli_stream_options_parse_and_enforce_plot_dependency(
        spirou_params: Any, progress: str, plots: str,
        expected: tuple) -> None:
    """Parse queue CLI switches and require progress for plot streaming."""
    params = spirou_params.copy()
    params['INPUTS'] = dict(STREAM_PROGRESS=progress, STREAM_PLOTS=plots)
    assert queue._resolve_stream_options(params, None, None) == expected


@pytest.mark.parametrize('mode', ['batch', 'chain'])
@pytest.mark.parametrize('enabled', [False, True])
def test_generated_scripts_carry_stream_choices(
        tmp_path: Path, monkeypatch: Any, mode: str,
        enabled: bool) -> None:
    """Generated Slurm workers receive the selected stream flags.

    :param tmp_path: Temporary queue profile.
    :param monkeypatch: Queue path override.
    :param mode: Batch or Chain generation mode.
    :param enabled: Whether both stream features were selected.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    root = tmp_path / 'queue'
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(root))
    queue.setup_queue_directories(params)
    queue.save_template(params, dict(queue.QUEUE_BATCH_DEFAULTS), 'stream')
    group = 'APERO-QUEUE-GROUP-00000000001-0001-TEST'
    run = queue.QUEUE_RUN_FORMAT.format(0)
    pending = root / 'pending' / group / run
    pending.parent.mkdir(parents=True)
    queue.base.write_yaml(
        dict(state='pending', runstring='true', shortname='TEST'),
        str(pending))

    if mode == 'batch':
        summary = queue.batch_queue(
            params, 1, template_name='stream',
            stream_progress=enabled, stream_plots=enabled)
        script = Path(summary['scripts'][0])
    else:
        summary = queue.chain_queue(
            params, template_name='stream',
            stream_progress=enabled, stream_plots=enabled)
        script = next(Path(summary['chain_dir']).rglob('chunk_*.sh'))

    content = script.read_text()
    expected = '1' if enabled else '0'
    assert '--stream-progress ' + expected in content
    assert '--stream-plots ' + expected in content


@pytest.mark.parametrize('mode', ['local'])
def test_attempts_are_isolated(tmp_path: Path, monkeypatch: Any,
                               mode: str) -> None:
    """Each actual launch gets its own progress path in every mode.

    :param tmp_path: Temporary parent directory.
    :param monkeypatch: Environment and launch overrides.
    :param mode: Queue execution mode.
    :return: None.
    """
    assert dev is not None
    root = tmp_path / 'queue $(touch INJECTED) "quoted"'
    root.mkdir()
    marker = tmp_path / 'capture'
    monkeypatch.setenv('CAPTURE', str(marker))
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(tmp_path / 'inherited'))
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    monkeypatch.setenv('PATH', str(tmp_path) + os.pathsep + os.environ['PATH'])
    stub = tmp_path / 'apero_queue.py'
    stub.write_text('#!/bin/sh\nexit 0\n')
    stub.chmod(0o755)
    monkeypatch.setattr(queue, '_build_task_command',
                        lambda task: task['runstring'])
    monkeypatch.setattr(queue, '_set_task_pid', lambda task, pid: None)
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(root))
    child = ('import os; from pathlib import Path; '
             'p = os.environ.get("APERO_PROGRESS_FILE", ""); '
             'Path(os.environ["CAPTURE"]).open("a").write(p + "\\n"); '
             'Path(p).touch() if p else None')
    command = shlex.join([sys.executable, '-c', child])
    group = 'APERO-QUEUE-GROUP-test'
    runs = ['APERO-QUEUE-RUN-first.yaml', 'APERO-QUEUE-RUN-second.yaml']
    tasks = []
    for run in runs:
        task = dict(group=group, run_file=run, run_path='',
                    log_path=queue.get_task_log_path(str(root), group, run),
                    stats_dir=queue.get_stats_dir(str(root)),
                    runstring=command, shortname='TEST', recipe='test')
        tasks.append(task)
    if mode == 'local':
        def launch() -> None:
            for task in tasks:
                assert queue._run_task(task)[1]
    elif mode == 'batch':
        for task in tasks:
            path = root / 'running' / group / task['run_file']
            path.parent.mkdir(parents=True, exist_ok=True)
            queue.base.write_yaml(task, str(path))
        out_dirs = dict()
        for name in ['scripts', 'logs', 'errors']:
            path = root / 'output' / name
            path.mkdir(parents=True)
            out_dirs[name] = str(path)
        template = dict(queue.QUEUE_BATCH_DEFAULTS)
        script = queue._write_batch_script(None, template, group, runs, 0,
                                           out_dirs)

        def launch() -> None:
            subprocess.run(['bash', script], check=True, cwd=tmp_path)
    else:
        chain_tasks = []
        for task in tasks:
            chain_tasks.append(dict(qpath=str(root), shortname='TEST',
                                    qid=group + '/' + task['run_file'],
                                    command=command, recipe='test'))
        script = tmp_path / 'chunk.sh'
        queue._write_chain_chunk_script(str(script), chain_tasks, False)

        def launch() -> None:
            subprocess.run(['bash', str(script)], check=True, cwd=tmp_path)
    launch()
    launch()
    paths = [Path(line) for line in marker.read_text().splitlines()]
    assert len(set(paths)) == 4
    for path in paths:
        assert path.is_file()
        assert path.is_relative_to(root / 'output' / 'progress')
    for index, run in enumerate(runs):
        pointer = paths[index + 2].parent / 'current.json'
        assert json.loads(pointer.read_text()) == dict(
            qid=group + '/' + run, file=paths[index + 2].name)
        paths[index + 2].write_text('{"event":"old"}\n')
        running = root / 'running' / group / run
        running.parent.mkdir(parents=True, exist_ok=True)
        running.touch(exist_ok=True)
    monkeypatch.delenv('APERO_QUEUE_PROGRESS')
    launch()
    assert marker.read_text().splitlines()[-2:] == ['', '']
    for index, run in enumerate(runs):
        result = gui.get_task_progress(None, group + '/' + run)
        assert result['state'] == queue.QUEUE_RUNNING_DIR
        assert result['attempt'] == paths[index + 2].stem
        assert result['events'] == [dict(event='old')]
        assert result['stale']
    assert not (tmp_path / 'inherited').exists()
    assert not (tmp_path / 'INJECTED').exists()


def test_progress_rejects_task_path_traversal(tmp_path: Path,
                                               monkeypatch: Any) -> None:
    """Task identifiers cannot choose a filesystem location.

    :param tmp_path: Temporary queue directory.
    :param monkeypatch: Environment overrides.
    :return: None.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    stats_dir = tmp_path / 'output' / 'stats'
    env = stats.progress_environment(str(stats_dir), '../../outside')
    path = Path(env['APERO_PROGRESS_FILE'])
    assert path.is_relative_to(tmp_path / 'output' / 'progress')
    assert not (tmp_path / 'outside').exists()
    with pytest.raises(ValueError):
        queue.get_task_log_path(str(tmp_path), 'group', '../../outside')


def test_local_launch_records_recipe_events(tmp_path: Path,
                                            monkeypatch: Any) -> None:
    """The actual recipe recorder receives the local attempt path.

    :param tmp_path: Temporary queue directory.
    :param monkeypatch: Environment and launch overrides.
    :return: None.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    monkeypatch.setattr(queue, '_build_task_command',
                        lambda task: task['runstring'])
    monkeypatch.setattr(queue, '_set_task_pid', lambda task, pid: None)
    child = ('from apero.utils import drs_startup; '
             'drs_startup._run_recipe = '
             'lambda f, r, p: (f(r, p), True); '
             'drs_startup.run(lambda r, p: dict(value=1), None, None)')
    command = shlex.join([sys.executable, '-c', child])
    task = dict(group='group', run_file='run.yaml', run_path='',
                log_path=queue.get_task_log_path(str(tmp_path), 'group',
                                                 'run.yaml'),
                stats_dir=queue.get_stats_dir(str(tmp_path)),
                runstring=command, shortname='TEST', recipe='test')
    assert queue._run_task(task)[1]
    pointer = next(tmp_path.rglob('current.json'))
    attempt = pointer.parent / json.loads(pointer.read_text())['file']
    events = [json.loads(line)['event']
              for line in attempt.read_text().splitlines()]
    assert events[0] == 'run_start'
    assert events[-1] == 'run_end'


def test_progress_storage_failure_is_passive(tmp_path: Path,
                                             monkeypatch: Any) -> None:
    """An unwritable progress root does not retain an inherited path.

    :param tmp_path: Temporary queue directory.
    :param monkeypatch: Environment overrides.
    :return: None.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    monkeypatch.setenv('APERO_PROGRESS_FILE', '/inherited')
    output = tmp_path / 'output'
    output.write_text('not a directory')
    env = stats.progress_environment(str(output / 'stats'), 'group/run')
    assert 'APERO_PROGRESS_FILE' not in env


def test_failed_spawn_does_not_publish(tmp_path: Path,
                                       monkeypatch: Any) -> None:
    """An attempt is not current until its child process exists.

    :param tmp_path: Temporary queue directory.
    :param monkeypatch: Environment overrides.
    :return: None.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    stats_dir = tmp_path / 'output' / 'stats'
    argv = ['--stats', str(stats_dir), '--qid', 'group/run', '--',
            str(tmp_path / 'missing-executable')]
    with pytest.raises(FileNotFoundError):
        stats.main(argv)
    assert not list(tmp_path.rglob('current.json'))


@pytest.mark.parametrize('mode', ['batch', 'chain'])
def test_generated_scripts_reject_delayed_retry_and_disabled_progress(
    tmp_path: Path, monkeypatch: Any, mode: str,
) -> None:
    """Generated scripts cannot launch a superseded or unrecorded attempt.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Queue and environment overrides.
    :param mode: Generated worker mode.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    root = tmp_path / 'queue $(touch INJECTED)'
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(root))
    monkeypatch.setattr(queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(queue, 'fail_stale_running',
                        lambda params: dict(moved=0))
    monkeypatch.setattr(queue, '_chain_is_active', lambda params: False)
    monkeypatch.setattr(queue, '_build_task_command',
                        lambda task: task['runstring'])
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    queue.setup_queue_directories(params)
    queue.save_template(params, dict(queue.QUEUE_BATCH_DEFAULTS), 'test')
    group = 'APERO-QUEUE-GROUP-00000000001-0001-TEST'
    run = queue.QUEUE_RUN_FORMAT.format(0)
    qid = group + '/' + run
    marker = tmp_path / 'launched'
    child = ('import os; from pathlib import Path; '
             'p = os.environ.get("APERO_PROGRESS_FILE", ""); '
             'Path(' + repr(str(marker)) + ').open("a").write(p + "\\n"); '
             'Path(p).write_text("{\\"event\\":\\"done\\"}\\n") '
             'if p else None')
    command = shlex.join([sys.executable, '-c', child])
    pending = root / 'pending' / qid
    pending.parent.mkdir(parents=True)
    record = dict(state='pending', runstring=command, shortname='TEST')
    queue.base.write_yaml(record, str(pending))

    def generate() -> Path:
        """Generate and return the actual worker script."""
        if mode == 'batch':
            result = queue.batch_queue(params, 1, template_name='test')
            return Path(result['scripts'][0])
        result = queue.chain_queue(params, template_name='test')
        return next(Path(result['chain_dir']).rglob('chunk_*.sh'))

    old_script = generate()
    if mode == 'batch':
        assert queue.move_run_file(str(root), group, run, 'running', 'pending')
    else:
        assert queue.move_run_file(str(root), group, run, 'pending', 'running')
        assert queue.move_run_file(str(root), group, run, 'running', 'pending')
    new_script = generate()
    assert old_script != new_script
    old = subprocess.run(['bash', str(old_script)], capture_output=True)
    assert old.returncode != 0
    assert not marker.exists()
    subprocess.run(['bash', str(new_script)], check=True, capture_output=True)
    completed = queue.base.load_yaml(str(root / 'complete' / qid))
    records = []
    for path in (root / 'output' / 'stats').glob('tasks-*.jsonl'):
        lines = path.read_text().splitlines()
        records.extend(json.loads(line) for line in lines)
    assert any(item.get('progress_claim') == completed['progress_claim']
               for item in records)
    recorded = gui.get_task_progress(params, qid)
    assert recorded['events'] == [dict(event='done')]
    assert recorded['attempt']
    assert queue.move_run_file(str(root), group, run, 'complete', 'pending')
    monkeypatch.delenv('APERO_QUEUE_PROGRESS')
    disabled_script = generate()
    subprocess.run(['bash', str(disabled_script)], check=True,
                   capture_output=True)
    previous_path = Path(marker.read_text().splitlines()[0])
    legacy = dict(qid=qid, file=previous_path.name)
    (previous_path.parent / 'current.json').write_text(json.dumps(legacy))
    disabled = gui.get_task_progress(params, qid, recorded['attempt'])
    assert disabled['attempt'] is None
    assert disabled['events'] == []
    assert disabled['reset']
    assert marker.read_text().splitlines()[-1] == ''
    assert not (tmp_path / 'INJECTED').exists()


@pytest.mark.parametrize('mode', ['batch', 'chain'])
def test_generated_old_completion_cannot_finish_cancelled_retry(
    tmp_path: Path, monkeypatch: Any, mode: str,
) -> None:
    """An old live process cannot finalize a claim created after cancellation.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Queue and process overrides.
    :param mode: Generated worker mode.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    root = tmp_path / 'queue'
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(root))
    monkeypatch.setattr(queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(queue, 'fail_stale_running',
                        lambda params: dict(moved=0))
    monkeypatch.setattr(queue, '_chain_is_active', lambda params: False)
    monkeypatch.setattr(queue, '_build_task_command',
                        lambda task: task['runstring'])
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    queue.setup_queue_directories(params)
    queue.save_template(params, dict(queue.QUEUE_BATCH_DEFAULTS), 'test')
    group = 'APERO-QUEUE-GROUP-00000000001-0001-TEST'
    run = queue.QUEUE_RUN_FORMAT.format(0)
    qid = group + '/' + run
    fifo = tmp_path / 'release'
    os.mkfifo(fifo)
    child = ('from pathlib import Path; print("READY", flush=True); '
             'Path(' + repr(str(fifo)) + ').read_text()')
    command = shlex.join([sys.executable, '-c', child])
    pending = root / 'pending' / qid
    pending.parent.mkdir(parents=True)
    record = dict(state='pending', runstring=command, shortname='TEST')
    queue.base.write_yaml(record, str(pending))

    def generate() -> Path:
        """Generate the real batch or chain worker."""
        if mode == 'batch':
            result = queue.batch_queue(params, 1, template_name='test')
            return Path(result['scripts'][0])
        result = queue.chain_queue(params, template_name='test')
        return next(Path(result['chain_dir']).rglob('chunk_*.sh'))

    script = generate()
    process = subprocess.Popen(['bash', str(script)], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
    try:
        assert process.stdout is not None
        while True:
            line = process.stdout.readline()
            assert line, 'worker exited before launching the child'
            if line.strip() == 'READY':
                break
        running = root / 'running' / qid
        old_claim = queue.base.load_yaml(str(running))['progress_claim']
        monkeypatch.setattr(queue, '_kill_pid', lambda pid: True)
        stopped = queue._stop_running_entry(params, str(root), group, run,
                                            'pending')
        assert stopped == (1, 1)
        generate()
        if mode == 'chain':
            reservation = queue.base.load_yaml(str(pending))
            new_claim = reservation['progress_reservation']
            executable = Path(queue._system_command(str(root), qid, 'running',
                                                    new_claim)[1])
            move = runpy.run_path(str(executable))['_system_move']
            assert move(str(root), qid, 'running', new_claim)
        new_record = queue.base.load_yaml(str(running))
        assert new_record['progress_claim'] != old_claim
        fifo.write_text('release')
        process.communicate(timeout=20)
        assert running.exists()
        assert not (root / 'complete' / qid).exists()
        assert queue.base.load_yaml(str(running))['progress_claim'] == (
            new_record['progress_claim'])
        current = gui.get_task_progress(params, qid)
        assert current['attempt'] is None
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
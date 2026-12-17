"""Tests for the APERO queue process registry (Processes tab)."""
import hashlib
import os
import runpy
import socket
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest

from apero.tools.module.processing import drs_queue
from aperocore.gui import procs as gui_procs
from apero.tools.module.processing import drs_queue_procs as procs
from apero.tools.module.processing import drs_queue_stats as stats
from apero.tools.module.processing import drs_queue_gui as gui
from apero.tools.module.setup import drs_reset
from apero import dev


def test_chain_submission_registers_before_scheduler_and_keeps_pending(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Show a submitting chain before sbatch and reserve pending tasks.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    monkeypatch.setattr(drs_queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(drs_queue, 'fail_stale_running',
                        lambda params: dict(moved=0, stale=[]))
    real_which = drs_queue.shutil.which
    monkeypatch.setattr(
        drs_queue.shutil, 'which',
        lambda name: '/usr/bin/sbatch' if name == 'sbatch'
        else real_which(name))
    drs_queue.setup_queue_directories(params)
    drs_queue.save_template(params, dict(drs_queue.QUEUE_BATCH_DEFAULTS),
                             'alliance')
    group_names = ['APERO-QUEUE-GROUP-00000000001-0001-EXT',
                   'APERO-QUEUE-GROUP-00000000002-0002-DBPUSH']
    qids = []
    for index, group in enumerate(group_names):
        run = drs_queue.QUEUE_RUN_FORMAT.format(index)
        qid = group + '/' + run
        qids.append(qid)
        path = queue_path / 'pending' / group / run
        path.parent.mkdir(parents=True)
        drs_queue.base.write_yaml(
            dict(state='pending', runstring='recipe.py', shortname='EXT',
                 recipe='recipe'), str(path))
    submissions = []
    write_chunk = drs_queue._write_chain_chunk_script

    def observe_chunk(*args: Any) -> None:
        """The process is visible before potentially slow script builds."""
        chain = next(record for record in procs.load_all(
            drs_queue.get_proc_dir(params)) if record['kind'] == 'chain')
        assert chain['submitting'] is True
        assert all((queue_path / 'pending' / qid).exists() for qid in qids)
        assert not drs_queue.list_queue_entries(
            params, states=['running'])
        write_chunk(*args)

    monkeypatch.setattr(drs_queue, '_write_chain_chunk_script', observe_chunk)

    class FakeSubmit:
        """Return a job id while inspecting the early registry record."""

        def __init__(self, command: list, **kwargs: Any) -> None:
            index = len(submissions)
            records = procs.load_all(drs_queue.get_proc_dir(params))
            chain = next(record for record in records
                         if record['kind'] == 'chain')
            assert chain['submitting'] is True
            assert chain['owner'] == 'gui'
            assert chain['qids'] == qids
            assert Path(chain['log_paths'][0]).read_text().startswith(
                'Preparing chain Slurm scripts')
            process_row = next(row for row in gui.get_process_data(
                params)['processes'] if row['id'] == chain['id'])
            assert process_row['status'] == 'running'
            assert process_row['logs'] == ['submission.log']
            assert not drs_queue.list_queue_entries(
                params, states=['running'])
            assert {item['group'] + '/' + item['run'] for item in
                    drs_queue.list_queue_entries(params, states=['pending'])}
            assert all((queue_path / 'pending' / qid).exists()
                       for qid in qids)
            self.pid = 7000 + index
            self.returncode = 0
            self.output = '{0}\n'.format(900 + index)
            submissions.append(command)

        def communicate(self, timeout: int) -> tuple:
            assert timeout == 120
            return self.output, None

    monkeypatch.setattr(drs_queue.subprocess, 'Popen', FakeSubmit)
    monkeypatch.setattr(procs, 'slurm_states', lambda jobs: {
        job: 'PENDING' for job in jobs})
    result = drs_queue.chain_queue(params, 'alliance', submit=True,
                                   owner='gui')
    assert result['submitted']
    assert len(submissions) == 2
    assert '--dependency=afterok:900' in submissions[1]
    assert not drs_queue.list_queue_entries(params, states=['running'])
    assert all((queue_path / 'pending' / qid).exists() for qid in qids)
    records = procs.load_all(drs_queue.get_proc_dir(params))
    chain = next(record for record in records if record['kind'] == 'chain')
    assert chain['slurm_jobs'] == ['900', '901']
    assert chain['submitting'] is False
    assert procs.proc_status(chain, dict()) == 'pending'
    chain['slurm_submitted_at'] -= procs.SLURM_START_GRACE + 1
    assert procs.proc_status(chain, dict()) == 'finished'
    blocked = drs_queue.queue_run(params, cores=1, mpmode='linear', ntasks=1)
    assert blocked['n_run'] == 0
    assert not drs_queue.list_queue_entries(params, states=['running'])


def test_fast_system_claim_moves_only_started_task(
    tmp_path: Path,
) -> None:
    """System mode transitions pending -> running -> complete per task."""
    script = (Path(drs_queue.__file__).parents[2] / 'recipes' / 'bin' /
              'apero_queue.py')
    functions = runpy.run_path(str(script))
    qpath = tmp_path / 'queue'
    group = 'APERO-QUEUE-GROUP-00000000001-0001-EXT'
    run = drs_queue.QUEUE_RUN_FORMAT.format(0)
    qid = group + '/' + run
    pending = qpath / 'pending' / group / run
    pending.parent.mkdir(parents=True)
    claim = 'a' * 32
    pending.write_text('state: pending\nrunstring: recipe\n'
                       'progress_reservation: ' + claim + '\n')
    move = functions['_system_move']
    assert move(str(qpath), qid, 'running', claim)
    assert (qpath / 'running' / group / run).exists()
    assert not (qpath / 'pending' / group / run).exists()
    assert not move(str(qpath), qid, 'running', claim)
    assert move(str(qpath), qid, 'success', claim)
    assert (qpath / 'complete' / group / run).exists()


def test_fast_system_old_claim_cannot_complete_retry(tmp_path: Path) -> None:
    """An earlier worker cannot finalize a replacement running claim.

    :param tmp_path: Temporary queue root.
    :return: None.
    """
    script = (Path(drs_queue.__file__).parents[2] / 'recipes' / 'bin' /
              'apero_queue.py')
    move = runpy.run_path(str(script))['_system_move']
    qid = 'group/run.yaml'
    running = tmp_path / 'running' / qid
    running.parent.mkdir(parents=True)
    running.write_text('state: running\nrunstring: true\n'
                       'progress_claim: ' + 'b' * 32 + '\n')
    assert not move(str(tmp_path), qid, 'success', 'a' * 32)
    assert running.exists()
    assert move(str(tmp_path), qid, 'success', 'b' * 32)


def test_fast_system_concurrent_claims_have_one_owner(tmp_path: Path) -> None:
    """Two independent workers cannot both acquire one reservation.

    :param tmp_path: Temporary queue root.
    :return: None.
    """
    qid = 'group/run.yaml'
    pending = tmp_path / 'pending' / qid
    pending.parent.mkdir(parents=True)
    claim = 'a' * 32
    pending.write_text('state: pending\nrunstring: true\n'
                       'progress_reservation: ' + claim + '\n')
    command = drs_queue._system_command(str(tmp_path), qid, 'running', claim)
    workers = [subprocess.Popen(command, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE) for _ in range(2)]
    results = [worker.communicate(timeout=20) for worker in workers]
    assert sorted(worker.returncode for worker in workers) == [0, 1]
    assert len(results) == 2
    running = tmp_path / 'running' / qid
    assert drs_queue.base.load_yaml(str(running))['progress_claim'] == claim


def test_stop_chain_during_preparation_keeps_tasks_pending(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Stop a registered chain before sbatch without moving queue tasks.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    drs_queue.setup_queue_directories(params)
    group = 'APERO-QUEUE-GROUP-00000000001-0001-EXT'
    run = drs_queue.QUEUE_RUN_FORMAT.format(0)
    pending = queue_path / 'pending' / group / run
    pending.parent.mkdir()
    pending.write_text('state: pending\nrunstring: recipe.py\n')
    proc_dir = drs_queue.get_proc_dir(params)
    proc_id = procs.register(proc_dir, 'chain', 'chain', qids=[group + '/'
                                                               + run])
    procs.update(proc_dir, proc_id, submitting=True)
    record = procs.load(proc_dir, proc_id)
    result = drs_queue.stop_process(params, record)
    assert result['success']
    assert procs.load(proc_dir, proc_id)['stopped'] is True
    assert pending.exists()
    assert not list(drs_queue.list_queue_entries(
        params, states=['running']))


def test_failed_chain_submission_leaves_tasks_pending(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """A rejected sbatch request is visible and does not strand tasks.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    monkeypatch.setattr(drs_queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(drs_queue, 'fail_stale_running',
                        lambda params: dict(moved=0, stale=[]))
    real_which = drs_queue.shutil.which
    monkeypatch.setattr(
        drs_queue.shutil, 'which',
        lambda name: '/usr/bin/sbatch' if name == 'sbatch'
        else real_which(name))
    drs_queue.setup_queue_directories(params)
    drs_queue.save_template(params, dict(drs_queue.QUEUE_BATCH_DEFAULTS),
                             'alliance')
    group = 'APERO-QUEUE-GROUP-00000000001-0001-EXT'
    run = drs_queue.QUEUE_RUN_FORMAT.format(0)
    pending = queue_path / 'pending' / group / run
    pending.parent.mkdir(parents=True)
    drs_queue.base.write_yaml(
        dict(state='pending', runstring='recipe.py', shortname='EXT'),
        str(pending))

    class RejectedSubmit:
        """Simulate a scheduler rejecting a worker script."""

        pid = 8123
        returncode = 1

        def __init__(self, command: list, **kwargs: Any) -> None:
            _ = command, kwargs

        def communicate(self, timeout: int) -> tuple:
            assert timeout == 120
            return 'Invalid account\n', None

    monkeypatch.setattr(drs_queue.subprocess, 'Popen', RejectedSubmit)
    result = drs_queue.chain_queue(params, 'alliance', submit=True,
                                   owner='gui')
    assert not result['submitted']
    assert 'Invalid account' in result['message']
    assert pending.exists()
    assert not list(drs_queue.list_queue_entries(
        params, states=['running']))
    record = procs.load_all(drs_queue.get_proc_dir(params))[0]
    assert record['finished']
    assert record['returncode'] == 1
    assert 'Invalid account' in Path(record['log_paths'][0]).read_text()


@pytest.mark.parametrize('blocked', [False, True])
@pytest.mark.parametrize('selected', [
    'later', 'earlier', 'missing', '../outside.yaml',
])
def test_selected_pending_task_runs_once(
    tmp_path: Path, monkeypatch: Any, selected: str, blocked: bool,
) -> None:
    """Run only the selected pending task through the registered runner.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :param selected: Requested pending queue ID.
    :param blocked: Whether a protected failure must prevent execution.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    monkeypatch.setattr(drs_queue, 'WLOG', lambda *args, **kwargs: None)
    drs_queue.setup_queue_directories(params)
    run = drs_queue.QUEUE_RUN_FORMAT.format(0)
    pending = ['APERO-QUEUE-GROUP-{0}/{1}'.format(group, run)
               for group in ['earlier', 'later']]
    if selected in ['earlier', 'later', 'missing']:
        selected = 'APERO-QUEUE-GROUP-{0}/{1}'.format(selected, run)
    for qid in pending:
        destination = queue_path / 'pending' / qid
        destination.parent.mkdir(parents=True, exist_ok=True)
        drs_queue.base.write_yaml(
            dict(state='pending', runstring='recipe'), str(destination))
    if blocked:
        failed = queue_path / 'failed' / 'APERO-QUEUE-GROUP-blocked'
        failed.mkdir(parents=True)
        drs_queue.base.write_yaml(
            dict(state='failed', is_reference=True, runstring='recipe'),
            str(failed / run))
    executed = []

    def execute(params: Any, tasks: list, cores: int,
                mpmode: str, **kwargs: Any) -> dict:
        """Record the claimed work without launching real recipes."""
        assert cores == 1 and mpmode == 'linear'
        executed.extend(task['group'] + '/' + task['run_file']
                        for task in tasks)
        return {task['run_file']: True for task in tasks}

    monkeypatch.setattr(drs_queue, '_execute_tasks', execute)
    result = drs_queue.queue_run(
        params, cores=1, mpmode='linear', ntasks=1, qid=selected)
    expected = [selected] if selected in pending and not blocked else []
    assert executed == expected
    assert result['n_run'] == len(executed)
    for qid in pending:
        state = 'complete' if qid in executed else 'pending'
        assert (queue_path / state / qid).exists()
    if executed:
        again = drs_queue.queue_run(
            params, cores=1, mpmode='linear', ntasks=1, qid=selected)
        assert again['n_run'] == 0
        assert executed == [selected]


def test_gui_selected_run_forces_single_process(monkeypatch: Any) -> None:
    """Selected-row requests enforce single-process settings on the server.

    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    state = gui.GuiState()
    calls = []

    def run(params: Any, **kwargs: Any) -> dict:
        """Capture the runner inputs without executing any queue tasks."""
        calls.append(kwargs)
        return dict(message='finished')

    monkeypatch.setattr(drs_queue, 'queue_run', run)
    qid = 'APERO-QUEUE-GROUP-1/APERO-QUEUE-RUN-1.yaml'
    result = gui.action_run(params, state, cores=8, ntasks='all',
                            mpmode='process', qid=qid)
    assert result['started']
    assert state.worker is not None
    state.worker.join(timeout=5)
    assert len(calls) == 1
    assert calls[0]['cores'] == 1
    assert calls[0]['ntasks'] == '1'
    assert calls[0]['mpmode'] == 'linear'
    assert calls[0]['qid'] == qid
    assert calls[0]['owner'] == 'gui'


def test_process_jobs_summarise_chain_logs(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Chain job logs pair out/err files and expose per-task results.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(tmp_path / 'queue'))
    monkeypatch.setattr(procs, 'slurm_states', lambda jobs: dict())
    logs, errors = tmp_path / 'logs', tmp_path / 'errors'
    logs.mkdir()
    errors.mkdir()
    ok_lines = ['Running: DARK', '2026-11-20 13:00:00.1|  |x| start',
                '2026-11-20 13:02:30.5|**|| done',
                'QUEUE: G1/R1.yaml --> success']
    bad_lines = ['Running: FTFIT1', '2026-11-20 14:00:00.0|  |x| start',
                 'W: Recipe x has NOT been successfully completed',
                 '2026-11-20 14:00:10.0|**|| wrapper ok',
                 'QUEUE: G2/R2.yaml --> success', 'Running: FTFIT1']
    (logs / '100_2_chain.out').write_text('\n'.join(bad_lines) + '\n')
    (logs / '100_1_chain.out').write_text('\n'.join(ok_lines) + '\n')
    (errors / '100_1_chain.err').write_text('')
    (errors / '100_2_chain.err').write_text(
        'slurmstepd: error: *** JOB 100 CANCELLED DUE TO TIME LIMIT\n')
    proc_dir = drs_queue.get_proc_dir(params)
    globs = [str(logs / '100_*.out'), str(errors / '100_*.err')]
    proc_id = procs.register(proc_dir, 'chain', 'chain', log_globs=globs,
                             slurm_jobs=['100'])
    procs.finish(proc_dir, proc_id, 0)
    data = gui.get_process_jobs(params, proc_id)
    first, second = data['jobs']
    assert (first['job'], first['array']) == ('100', '1')
    assert first['status'] == 'complete'
    assert first['duration'] == 150
    assert first['out'] is not None and first['err'] is not None
    assert second['status'] == 'failed'
    assert second['n_misreported'] == 1
    assert [task['result'] for task in second['tasks']] == [
        'failed', 'unfinished']
    assert 'TIME LIMIT' in second['err_problem']
    assert gui.get_process_jobs(params, 'missing')['error']


def test_slurm_only_settings_block_local_runs(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Slurm-only queues refuse local runs outside a Slurm job.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(tmp_path / 'queue'))
    monkeypatch.setattr(drs_queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.delenv('SLURM_JOB_ID', raising=False)
    assert drs_queue.load_queue_settings(params)['slurm_only'] is False
    state = gui.GuiState()
    saved = gui.action_settings(params, state, dict(
        slurm_only=True, slurm_template='../alliance'))
    assert saved['slurm_template'] == '___alliance'
    assert drs_queue.local_runs_blocked(params)
    assert not gui.action_run(params, state, qid='g/r.yaml')['started']
    assert drs_queue.queue_run(params)['n_run'] == 0
    assert gui.get_settings_data(params)['slurm_only'] is True
    monkeypatch.setenv('SLURM_JOB_ID', '42')
    assert not drs_queue.local_runs_blocked(params)


def test_slurm_only_job_submits_and_waits(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Generate/reset jobs go through sbatch and report the exit code.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(tmp_path / 'queue'))
    drs_queue.save_queue_settings(params, True, 'default')
    # fake sbatch: run the script now (no squeue) and print a job id
    bindir = tmp_path / 'bin'
    bindir.mkdir()
    sbatch = bindir / 'sbatch'
    sbatch.write_text('#!/bin/bash\nbash "$2" > /dev/null 2>&1\necho 777\n')
    sbatch.chmod(0o755)
    monkeypatch.setenv('PATH', str(bindir) + os.pathsep + os.environ['PATH'])
    monkeypatch.setattr(procs, 'slurm_states', lambda jobs: None)
    monkeypatch.setattr(gui, 'GUI_SLURM_POLL', 0.01)
    state = gui.GuiState()
    cmd = ['/bin/sh', '-c', 'read answer; exit 3']
    result = gui._start_job(params, state, 'Reset', cmd, stdin_text='Y\n')
    assert result['started']
    state.worker.join(timeout=10)
    assert state.jobs['actions']['returncode'] == 3
    records = procs.load_all(drs_queue.get_proc_dir(params))
    assert records[0]['slurm_jobs'] == ['777']
    assert records[0]['returncode'] == 3
    script = Path(records[0]['artifact_paths'][0]).read_text()
    assert '#SBATCH --output=' in script and 'cd "$HOME"' in script


def test_process_gui_preserves_retained_tasks(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Removing a process cleans its console, not retained queue data.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    drs_queue.setup_queue_directories(params)
    group = 'APERO-QUEUE-GROUP-test'
    run = drs_queue.QUEUE_RUN_FORMAT.format(0)
    qid = group + '/' + run
    directory = queue_path / 'complete' / group
    directory.mkdir()
    (directory / run).write_text('state: complete\n')
    task_log = Path(drs_queue.get_task_log_path(str(queue_path), group, run))
    task_log.parent.mkdir(parents=True)
    task_log.write_text('task output')
    stats_dir = drs_queue.get_stats_dir(str(queue_path))
    stats.TaskMonitor(stats_dir, qid, 'PP')._write('tasks-', dict(qid=qid))
    console = tmp_path / 'other' / gui.GUI_JOB_DIR / 'run.log'
    console.parent.mkdir(parents=True)
    console.write_text('console')
    proc_dir = drs_queue.get_proc_dir(params)
    proc_id = procs.register(proc_dir, 'run', 'run', qids=[qid],
                             log_paths=[str(console)])
    assert proc_id is not None
    procs.finish(proc_dir, proc_id, 0)
    result = gui.action_process(params, gui.GuiState(), 'remove', [proc_id])
    assert result['success']
    assert not console.exists()
    assert task_log.exists()
    reader = stats.StatsReader()
    reader.update(stats_dir)
    assert [row['qid'] for row in reader.tasks] == [qid]
    (directory / run).unlink()
    orphan = procs.register(proc_dir, 'run', 'orphan', qids=[qid])
    procs.finish(proc_dir, orphan, 0)
    result = gui.action_process(params, gui.GuiState(), 'clear_finished')
    assert result['success']
    assert not task_log.exists()
    reader.update(stats_dir)
    assert reader.tasks == []


def test_full_reset_preserves_active_queue(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Full queue reset refuses to hide live work.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(tmp_path / 'queue'))
    monkeypatch.setattr(drs_reset, 'WLOG', lambda *args, **kwargs: None)
    marker = tmp_path / 'queue' / 'output' / 'live.log'
    marker.parent.mkdir(parents=True)
    marker.write_text('live output')
    proc_dir = drs_queue.get_proc_dir(params)
    procs.register(proc_dir, 'run', 'live', pid=os.getpid())
    drs_reset.reset_queue(params, log=False)
    assert marker.read_text() == 'live output'


def test_full_idle_reset_preserves_templates(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """An idle full reset clears outputs and chains, not saved settings.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    drs_queue.setup_queue_directories(params)
    template = queue_path / drs_queue.QUEUE_BATCH_TEMPLATE_DIR / 'mine.yaml'
    template.parent.mkdir(exist_ok=True)
    template.write_text('settings')
    legacy = queue_path / drs_queue.QUEUE_BATCH_TEMPLATE
    legacy.write_text('legacy settings')
    output = queue_path / 'output' / 'stats' / 'tasks-old.jsonl'
    output.parent.mkdir(parents=True)
    output.write_text('old stats')
    chain = Path(drs_queue.get_chain_root(params)) / 'APERO-CHAIN-old'
    chain.mkdir(parents=True)
    (chain / 'submit_chain.sh').write_text('old commands')
    drs_reset.reset_queue(params, log=False)
    assert template.read_text() == 'settings'
    assert legacy.read_text() == 'legacy settings'
    assert not output.exists() and not chain.exists()
    assert (queue_path / drs_queue.QUEUE_LOCK_FILE).exists()
    assert all((queue_path / state).is_dir()
               for state in drs_queue.QUEUE_SUB_DIRS)


@pytest.mark.parametrize('operation', ['remove', 'clear_finished', 'clear_all'])
def test_gui_removal_preserves_shared_qids_and_live_records(
    tmp_path: Path, monkeypatch: Any, operation: str,
) -> None:
    """All process-list removal actions protect live work and shared tasks.

    :param tmp_path: Temporary profile.
    :param monkeypatch: Runtime overrides.
    :param operation: Process-list removal action.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    group = 'APERO-QUEUE-GROUP-test'
    run = drs_queue.QUEUE_RUN_FORMAT.format(0)
    qid = group + '/' + run
    log = Path(drs_queue.get_task_log_path(str(queue_path), group, run))
    log.parent.mkdir(parents=True)
    log.write_text('shared task log')
    proc_dir = drs_queue.get_proc_dir(params)
    removed = procs.register(proc_dir, 'run', 'finished', qids=[qid])
    active = procs.register(proc_dir, 'run', 'active', pid=os.getpid(),
                            qids=[qid])
    assert removed is not None and active is not None
    procs.finish(proc_dir, removed, 0)
    state = gui.GuiState()
    result = gui.action_process(params, state, operation, [removed, active])
    assert result['success'] == (operation == 'clear_finished')
    assert procs.load(proc_dir, removed) is None
    assert procs.load(proc_dir, active) is not None
    assert log.read_text() == 'shared task log'
    assert state.data_version == 1


def test_reset_scopes_task_artifacts(tmp_path: Path, monkeypatch: Any) -> None:
    """Reset removes only selected inaccessible tasks, never live work.

    :param tmp_path: Temporary queue profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    monkeypatch.setattr(drs_queue, 'WLOG', lambda *args, **kwargs: None)
    drs_queue.setup_queue_directories(params)
    group = 'APERO-QUEUE-GROUP-test'
    qids = []
    progress_dirs = []
    for index, state in enumerate(['complete', 'pending', 'running']):
        run = drs_queue.QUEUE_RUN_FORMAT.format(index)
        directory = queue_path / state / group
        directory.mkdir()
        (directory / run).write_text('state: ' + state + '\n')
        qid = group + '/' + run
        qids.append(qid)
        task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
        progress = queue_path / 'output' / 'progress' / task_hash
        attempt = progress / ('a' * 32)
        attempt.mkdir(parents=True)
        (progress / ('a' * 32 + '.jsonl')).write_text(state)
        (progress / 'current.json').write_text('{}')
        (attempt / 'figure.png').write_text(state)
        progress_dirs.append(progress)
        log = Path(drs_queue.get_task_log_path(str(queue_path), group, run))
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(state)
        monitor = stats.TaskMonitor(drs_queue.get_stats_dir(str(queue_path)),
                                    qid, 'PP')
        monitor._write(stats.TASK_PREFIX, dict(qid=qid))
    template = queue_path / 'batch_templates' / 'mine.yaml'
    template.parent.mkdir(exist_ok=True)
    template.write_text('settings')
    assert drs_queue.reset_queue(params, ['complete'], dry_run=True) == 1
    assert len(drs_queue.list_queue_entries(params)) == 3
    assert drs_queue.reset_queue(params, ['complete']) == 1
    assert drs_queue.reset_queue(params, ['pending', 'running']) == 1
    assert template.read_text() == 'settings'
    assert not progress_dirs[0].exists()
    assert not progress_dirs[1].exists()
    assert (progress_dirs[2] / ('a' * 32) / 'figure.png').exists()
    entries = drs_queue.list_queue_entries(params)
    assert [entry['state'] for entry in entries] == ['running']
    reader = stats.StatsReader()
    reader.update(drs_queue.get_stats_dir(str(queue_path)))
    assert [row['qid'] for row in reader.tasks] == [qids[2]]
    logs = list((queue_path / drs_queue.QUEUE_TASK_LOGS_DIR).rglob('*.log'))
    assert len(logs) == 1 and logs[0].read_text() == 'running'


def test_reset_preserves_shared_and_held_progress(
        tmp_path: Path, monkeypatch: Any) -> None:
    """Keep artifacts referenced by another state or a live process.

    :param tmp_path: Temporary queue profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    root = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path', lambda params: str(root))
    monkeypatch.setattr(drs_queue, 'WLOG', lambda *args, **kwargs: None)
    drs_queue.setup_queue_directories(params)
    group = 'APERO-QUEUE-GROUP-test'
    qids = [group + '/' + drs_queue.QUEUE_RUN_FORMAT.format(index)
            for index in range(4)]
    for index, qid in enumerate(qids):
        if index < 3:
            record = root / 'complete' / qid
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text('state: complete\n')
        if index == 0:
            record = root / 'pending' / qid
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text('state: pending\n')
        task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
        progress = root / 'output' / 'progress' / task_hash
        progress.mkdir(parents=True)
        (progress / 'current.json').write_text('{}')
    proc_dir = drs_queue.get_proc_dir(params)
    procs.register(proc_dir, 'run', 'active', pid=os.getpid(),
                   qids=[qids[1]])
    assert drs_queue.reset_queue(params, ['complete']) == 2
    for index, qid in enumerate(qids):
        task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
        progress = root / 'output' / 'progress' / task_hash
        assert progress.exists() == (index != 2)
    assert (root / 'complete' / qids[1]).exists()
    assert (root / 'pending' / qids[0]).exists()


@pytest.mark.parametrize('qids', [[], ['another/task']])
def test_reset_preserves_progress_for_unidentified_active_process(
        tmp_path: Path, monkeypatch: Any, qids: list) -> None:
    """Incomplete active QIDs prevent uncertain progress cleanup.

    :param tmp_path: Temporary queue profile.
    :param monkeypatch: Runtime overrides.
    :param qids: Empty or potentially truncated active QID list.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    root = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path', lambda params: str(root))
    drs_queue.setup_queue_directories(params)
    qid = 'APERO-QUEUE-GROUP-test/' + drs_queue.QUEUE_RUN_FORMAT.format(0)
    record = root / 'complete' / qid
    record.parent.mkdir(parents=True)
    record.write_text('state: complete\n')
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    pointer = root / 'output' / 'progress' / task_hash / 'current.json'
    pointer.parent.mkdir(parents=True)
    pointer.write_text('{}')
    proc_dir = drs_queue.get_proc_dir(params)
    procs.register(proc_dir, 'run', 'claiming', pid=os.getpid(), qids=qids)
    monkeypatch.setattr(drs_queue.drs_queue_procs, 'MAX_QIDS', 1)
    assert drs_queue.reset_queue(params, ['complete']) == 1
    assert pointer.exists()


@pytest.mark.parametrize('truncated', [False, True])
def test_reset_preserves_finished_process_reference(
        tmp_path: Path, monkeypatch: Any, truncated: bool) -> None:
    """Retained finished records can share or omit task references.

    :param tmp_path: Temporary queue profile.
    :param monkeypatch: Runtime overrides.
    :param truncated: Whether the process QID list may have been truncated.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    root = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path', lambda params: str(root))
    drs_queue.setup_queue_directories(params)
    qid = 'APERO-QUEUE-GROUP-test/' + drs_queue.QUEUE_RUN_FORMAT.format(0)
    record = root / 'complete' / qid
    record.parent.mkdir(parents=True)
    record.write_text('state: complete\n')
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    pointer = root / 'output' / 'progress' / task_hash / 'current.json'
    pointer.parent.mkdir(parents=True)
    pointer.write_text('{}')
    proc_dir = drs_queue.get_proc_dir(params)
    qids = ['another/task'] if truncated else [qid]
    proc_id = procs.register(proc_dir, 'run', 'finished', qids=qids)
    assert proc_id is not None
    procs.finish(proc_dir, proc_id, 0)
    if truncated:
        monkeypatch.setattr(drs_queue.drs_queue_procs, 'MAX_QIDS', 1)
    assert drs_queue.reset_queue(params, ['complete']) == 1
    assert pointer.exists()


def test_process_removal_does_not_remove_progress(
        tmp_path: Path, monkeypatch: Any) -> None:
    """Deleting a process record is not an explicit queue-task deletion.

    :param tmp_path: Temporary queue profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    root = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path', lambda params: str(root))
    qid = 'APERO-QUEUE-GROUP-test/' + drs_queue.QUEUE_RUN_FORMAT.format(0)
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    pointer = root / 'output' / 'progress' / task_hash / 'current.json'
    pointer.parent.mkdir(parents=True)
    pointer.write_text('{}')
    proc_dir = drs_queue.get_proc_dir(params)
    proc_id = procs.register(proc_dir, 'run', 'finished', qids=[qid])
    assert proc_id is not None
    procs.finish(proc_dir, proc_id, 0)
    result = gui.action_process(params, gui.GuiState(), 'remove', [proc_id])
    assert result['success']
    assert pointer.exists()


def test_reset_serializes_progress_cleanup_with_requeue(
        tmp_path: Path, monkeypatch: Any) -> None:
    """A new task with the same QID cannot appear during its cleanup.

    :param tmp_path: Temporary queue profile.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    root = tmp_path / 'queue'
    monkeypatch.setattr(drs_queue, 'get_queue_path', lambda params: str(root))
    drs_queue.setup_queue_directories(params)
    qid = 'APERO-QUEUE-GROUP-test/' + drs_queue.QUEUE_RUN_FORMAT.format(0)
    complete = root / 'complete' / qid
    complete.parent.mkdir(parents=True)
    complete.write_text('state: complete\n')
    entered = threading.Event()
    release = threading.Event()
    requeued = threading.Event()
    remove_progress = stats.remove_progress

    def blocked_cleanup(queue_path: str, qids: list) -> None:
        """Hold cleanup open while another thread tries to requeue.

        :param queue_path: Queue root directory.
        :param qids: Removed task identifiers.
        :return: None.
        """
        entered.set()
        assert release.wait(5)
        remove_progress(queue_path, qids)

    def requeue() -> None:
        """Recreate the QID using the normal queue lock."""
        with drs_queue.QueueLock(params):
            pending = root / 'pending' / qid
            pending.parent.mkdir(parents=True)
            pending.write_text('state: pending\n')
            requeued.set()

    monkeypatch.setattr(stats, 'remove_progress', blocked_cleanup)
    reset = threading.Thread(target=drs_queue.reset_queue,
                             args=(params, ['complete']))
    reset.start()
    assert entered.wait(5)
    worker = threading.Thread(target=requeue)
    worker.start()
    try:
        assert not requeued.wait(0.2)
    finally:
        release.set()
        reset.join(5)
        worker.join(5)
    assert not reset.is_alive() and not worker.is_alive()
    assert requeued.is_set()


@pytest.mark.parametrize('component', ['ancestor', 'root', 'output',
                                       'progress', 'task'])
def test_progress_cleanup_rejects_symlink_directories(
        tmp_path: Path, component: str) -> None:
    """Never traverse a symlink in the queue-owned artifact path.

    :param tmp_path: Temporary queue and external directories.
    :param component: Path component replaced by a symlink.
    :return: None.
    """
    root = tmp_path / 'queue'
    outside = tmp_path / 'outside'
    outside.mkdir()
    qid = 'group/run'
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    if component == 'ancestor':
        link = tmp_path / 'linked'
        root = link / 'queue'
        target = outside / 'queue' / 'output' / 'progress' / task_hash
    elif component == 'root':
        link = root
        target = outside / 'output' / 'progress' / task_hash
    elif component == 'output':
        root.mkdir()
        link = root / 'output'
        target = outside / 'progress' / task_hash
    elif component == 'progress':
        (root / 'output').mkdir(parents=True)
        link = root / 'output' / 'progress'
        target = outside / task_hash
    else:
        parent = root / 'output' / 'progress'
        parent.mkdir(parents=True)
        link = parent / task_hash
        target = outside
    target.mkdir(parents=True, exist_ok=True)
    artifact = target / 'current.json'
    artifact.write_text('external')
    link.symlink_to(outside, target_is_directory=True)
    stats.remove_progress(str(root), [qid])
    assert artifact.read_text() == 'external'
    assert link.is_symlink()


def test_progress_cleanup_keeps_unknown_and_linked_files(
    tmp_path: Path) -> None:
    """Remove known regular artifacts only, leaving links and unknown files.

    :param tmp_path: Temporary queue and external directories.
    :return: None.
    """
    root = tmp_path / 'queue'
    qid = 'group/run'
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    task_dir = root / 'output' / 'progress' / task_hash
    attempt = task_dir / ('a' * 32)
    attempt.mkdir(parents=True)
    outside = tmp_path / 'outside'
    outside.mkdir()
    external = outside / 'figure.png'
    external.write_text('external')
    (task_dir / 'current.json').write_text('{}')
    (task_dir / ('a' * 32 + '.jsonl')).write_text('events')
    (task_dir / 'claim-{}.json'.format('b' * 32)).write_text('{}')
    (task_dir / 'claim-{}.json.lock'.format('b' * 32)).write_text('')
    (task_dir / ('c' * 32)).symlink_to(outside, target_is_directory=True)
    (attempt / 'index.jsonl').write_text('index')
    (attempt / 'image.png').write_text('image')
    (attempt / 'image.mplfig').write_text('figure')
    (attempt / 'linked.png').symlink_to(external)
    (attempt / 'linked.mplfig').symlink_to(external)
    (attempt / 'notes.txt').write_text('keep')
    stats.remove_progress(str(root), [qid])
    assert sorted(path.name for path in attempt.iterdir()) == [
        'linked.mplfig', 'linked.png', 'notes.txt']
    assert (task_dir / ('c' * 32)).is_symlink()
    assert external.read_text() == 'external'


def test_progress_cleanup_rejects_parent_components(tmp_path: Path) -> None:
    """Do not normalize an ambiguous configured queue root for deletion.

    :param tmp_path: Temporary queue root.
    :return: None.
    """
    root = tmp_path / 'queue'
    qid = 'group/run'
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    pointer = root / 'output' / 'progress' / task_hash / 'current.json'
    pointer.parent.mkdir(parents=True)
    pointer.write_text('{}')
    queue_path = str(tmp_path / 'unused' / '..' / 'queue')
    stats.remove_progress(queue_path, [qid])
    assert pointer.exists()


def test_deleted_claim_does_not_create_progress(
        tmp_path: Path, monkeypatch: Any) -> None:
    """A delayed claimed worker cannot recreate deleted task artifacts.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    root = tmp_path / 'queue'
    root.mkdir()
    stats_dir = root / 'output' / 'stats'
    qid = 'group/run.yaml'
    claim = 'a' * 32
    argv = ['--stats', str(stats_dir), '--qid', qid, '--claim', claim,
            '--', '/bin/true']
    assert stats.main(argv) == 1
    task = dict(group='group', run_file='run.yaml',
                run_path=str(root / 'running' / qid), queue_path=str(root),
                log_path=str(root / 'output' / 'task_logs' / 'run.log'),
                stats_dir=str(stats_dir), progress_claim=claim,
                runstring='/bin/true')
    assert not drs_queue._run_task(task)[1]
    assert not (root / 'output' / 'progress').exists()


def test_remove_owned_unshared_logs(tmp_path: Path) -> None:
    """Remove owned logs, preserving shared files and symlink escapes.

    :param tmp_path: Temporary registry and artifacts.
    :return: None.
    """
    proc_dir = procs.get_proc_dir(str(tmp_path))
    owned = tmp_path / 'queue_gui_jobs'
    owned.mkdir()
    unique = owned / 'unique.log'
    shared = owned / 'shared.log'
    outside = tmp_path / 'outside.log'
    for path in [unique, shared, outside]:
        path.write_text('keep or remove')
    escape = owned / 'escape.log'
    escape.symlink_to(outside)
    paths = [str(path) for path in [unique, shared, outside, escape]]
    first = procs.register(proc_dir, 'generate', 'first', log_paths=paths)
    second = procs.register(proc_dir, 'generate', 'second',
                            log_paths=[str(shared)])
    assert first is not None and second is not None
    procs.finish(proc_dir, first, 0)
    procs.finish(proc_dir, second, 0)
    assert procs.remove(proc_dir, [first]) == 1
    assert not unique.exists()
    assert shared.exists() and outside.exists() and escape.is_symlink()
    assert procs.remove(proc_dir, [second]) == 1
    assert not shared.exists()


def test_remove_preserves_live_and_unknown(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Removal never hides local, remote, or unverifiable Slurm work.

    :param tmp_path: Temporary registry.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    proc_dir = procs.get_proc_dir(str(tmp_path))
    local = procs.register(proc_dir, 'run', 'local', pid=os.getpid())
    remote = procs.register(proc_dir, 'run', 'remote', pid=1)
    assert local is not None and remote is not None
    procs.update(proc_dir, remote, host='other-host')
    batch = procs.register(proc_dir, 'batch', 'batch', slurm_jobs=['123'])
    assert batch is not None
    # the shared registry (aperocore.gui.procs) checks the Slurm states
    monkeypatch.setattr(gui_procs, 'slurm_states', lambda jobs: None)
    assert procs.remove(proc_dir, [local, remote, batch]) == 0
    assert len(procs.load_all(proc_dir)) == 3


def test_remove_slurm_globs_are_bounded(tmp_path: Path) -> None:
    """Globs delete owned unshared files, not unrelated paths or trees.

    :param tmp_path: Temporary artifacts and process records.
    :return: None.
    """
    proc_dir = procs.get_proc_dir(str(tmp_path))
    root = tmp_path / 'queue' / 'output' / 'logs'
    root.mkdir(parents=True)
    owned = root / '123_job.out'
    shared = root / '123_shared.out'
    outside = tmp_path / '123_outside.out'
    for path in [owned, shared, outside]:
        path.write_text('output')
    (root / '123_directory.out').mkdir()
    escaped = root / 'escaped'
    escaped.symlink_to(tmp_path, target_is_directory=True)
    patterns = [str(root / '123_*.out'), str(tmp_path / '123_*.out'),
                str(escaped / '123_*.out')]
    first = procs.register(proc_dir, 'batch', 'first', log_globs=patterns)
    second = procs.register(proc_dir, 'batch', 'second',
                            log_globs=[str(root / '*shared.out')])
    assert first is not None and second is not None
    procs.finish(proc_dir, first, 0)
    procs.finish(proc_dir, second, 0)
    assert procs.remove(proc_dir, [first], [str(root)]) == 1
    assert not owned.exists()
    assert shared.exists() and outside.exists()
    assert (root / '123_directory.out').is_dir()
    assert procs.remove(proc_dir, [second], [str(root)]) == 1
    assert not shared.exists()


def test_generated_scripts_preserved_until_inaccessible(tmp_path: Path) -> None:
    """Generated scripts remain while queue IDs or process references exist.

    :param tmp_path: Temporary artifact and registry directories.
    :return: None.
    """
    proc_dir = procs.get_proc_dir(str(tmp_path))
    root = tmp_path / 'queue' / 'output' / 'scripts'
    root.mkdir(parents=True)
    script = root / 'owned.sbatch'
    script.write_text('commands')
    first = procs.register(proc_dir, 'batch', 'first', qids=['G/R1'],
                            artifact_paths=[str(script)])
    assert first is not None
    procs.finish(proc_dir, first, 0)
    assert procs.remove(proc_dir, [first], [str(root)], ['G/R1']) == 1
    assert script.exists()
    second = procs.register(proc_dir, 'batch', 'second', qids=['G/R1'],
                             artifact_paths=[str(script)])
    assert second is not None
    procs.finish(proc_dir, second, 0)
    assert procs.remove(proc_dir, [second], [str(root)], []) == 1
    assert not script.exists()


def test_register_update_finish_and_remove(tmp_path):
    proc_dir = procs.get_proc_dir(str(tmp_path))
    proc_id = procs.register(proc_dir, 'run', 'apero_queue.py run',
                             pid=999999999, qids=['G/R1'])
    record = procs.load(proc_dir, proc_id)
    assert record['qids'] == ['G/R1']
    assert procs.proc_status(record, None) == 'lost'
    procs.update(proc_dir, proc_id, qids=['G/R2'])
    procs.finish(proc_dir, proc_id, 0, stopped=True)
    # a later finish (e.g. the process exiting) keeps the stopped flag
    procs.finish(proc_dir, proc_id, 0)
    record = procs.load(proc_dir, proc_id)
    assert record['qids'] == ['G/R2']
    assert procs.proc_status(record, None) == 'stopped'
    assert [rec['id'] for rec in procs.load_all(proc_dir)] == [proc_id]
    assert procs.load(proc_dir, '../etc/passwd') is None
    assert procs.remove(proc_dir, [proc_id, 'bad']) == 1
    assert procs.load_all(proc_dir) == []


def test_slurm_parsing_and_status(tmp_path):
    text = ('Submitting APERO chain: APERO-CHAIN-12\n'
            'Submitted batch job 101\n'
            'Submitted APERO-QUEUE-GROUP-1-0001-PP: 102;cluster\n'
            '103\nChain submission complete\n')
    assert procs.parse_sbatch_ids(text) == ['101', '102', '103']
    record = dict(slurm_jobs=['101', '102'])
    assert procs.proc_status(record, None) == 'unknown'
    assert procs.proc_status(record, dict()) == 'finished'
    assert procs.proc_status(record, {'101': 'PENDING'}) == 'pending'
    assert procs.proc_status(record, {'102': 'RUNNING'}) == 'running'
    (tmp_path / '101_job.out').write_text('x')
    record['log_globs'] = [str(tmp_path / '101_*.out')]
    assert procs.log_files(record) == [str(tmp_path / '101_job.out')]


def test_slurm_job_details(monkeypatch: Any) -> None:
    """Live scheduler details should be parsed for the Processes view."""
    gui_procs._SLURM_DETAILS_CACHE.update(time=0.0, value=None)
    output = (
        '123_4|apero_pp|RUNNING|def|None|00:02:03|02:00:00|01:57:57|'
        '1|8|16G|2026-11-19T10:00:00|2026-11-19T10:01:00|node1|'
        'afterok:122\n'
    )

    class Result:
        """Stand-in for one successful squeue call."""

        returncode = 0
        stdout = output
        stderr = ''

    monkeypatch.setattr(gui_procs.shutil, 'which', lambda name: '/usr/bin/squeue')
    monkeypatch.setattr(gui_procs.subprocess, 'run',
                        lambda *args, **kwargs: Result())
    monkeypatch.setattr(gui_procs.getpass, 'getuser', lambda: 'apero')
    result = gui_procs.slurm_job_details()
    assert result['available']
    assert result['user'] == 'apero'
    assert result['jobs'][0]['job_id'] == '123_4'
    assert result['jobs'][0]['base_job_id'] == '123'
    assert result['jobs'][0]['state'] == 'RUNNING'
    assert result['jobs'][0]['node_list'] == 'node1'


def test_slurm_job_details_unavailable(monkeypatch: Any) -> None:
    """Non-Slurm hosts should return an explicit unavailable result."""
    gui_procs._SLURM_DETAILS_CACHE.update(time=0.0, value=None)
    monkeypatch.setattr(gui_procs.shutil, 'which', lambda name: None)
    result = gui_procs.slurm_job_details()
    assert not result['available']
    assert result['jobs'] == []
    assert 'not available' in result['error']


def test_batch_script_wraps_recipe_with_executor(
    tmp_path: Path, monkeypatch: Any,
) -> None:
    """Batch jobs should run recipe runstrings through apero_execute.py."""
    queue_path = tmp_path / 'queue'
    group = 'APERO-QUEUE-GROUP-00000000001-0000-PP'
    run_file = 'APERO-QUEUE-RUN-00000004.yaml'
    group_path = queue_path / drs_queue.QUEUE_RUNNING_DIR / group
    group_path.mkdir(parents=True)
    (group_path / run_file).write_text(
        'shortname: PP\n'
        'progress_claim: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n'
        'recipe: apero_preprocess_spirou.py\n'
        'runstring: apero_preprocess_spirou.py NIGHT\n'
    )
    scripts = tmp_path / 'scripts'
    scripts.mkdir()
    out_dirs = dict(
        scripts=str(scripts),
        logs=str(tmp_path / 'logs'),
        errors=str(tmp_path / 'errors'),
    )
    template = dict(
        time='01:00:00',
        nodes=1,
        cpus_per_task=2,
        mem='1G',
        account='',
        job_name='apero',
        mail_user='',
        mail_type='',
        activation=[],
    )
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    script_path = drs_queue._write_batch_script(
        drs_queue.ParamDict(),
        template,
        group,
        [run_file],
        1,
        out_dirs,
    )
    script = Path(script_path).read_text()
    assert 'apero_execute.py apero_preprocess_spirou.py NIGHT' in script
    unwrapped = '\napero_preprocess_spirou.py NIGHT'
    assert unwrapped not in script


def _running_entry(queue_path, run, lines, age):
    """Write one running queue yaml, aged by `age` seconds."""
    group = 'APERO-QUEUE-GROUP-00000000001-0001-PP'
    run_dir = queue_path / drs_queue.QUEUE_RUNNING_DIR / group
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / run
    path.write_text('state: running\nrunstring: x\n' + lines)
    stamp = os.path.getmtime(path) - age
    os.utime(path, (stamp, stamp))
    return '{0}/{1}'.format(group, run)


def test_fail_stale_running(tmp_path, monkeypatch):
    queue_path = tmp_path / 'queue'
    for state in drs_queue.QUEUE_SUB_DIRS:
        (queue_path / state).mkdir(parents=True)
    proc_dir = procs.get_proc_dir(str(tmp_path))
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    monkeypatch.setattr(drs_queue, 'get_proc_dir', lambda params: proc_dir)
    monkeypatch.setattr(procs, 'user_slurm_jobs', lambda: None)
    host = socket.gethostname()
    dead = _running_entry(queue_path, 'APERO-QUEUE-RUN-00000001.yaml',
                          'pid: 999999999\npid_host: {0}\n'.format(host), 0)
    alive = _running_entry(queue_path, 'APERO-QUEUE-RUN-00000002.yaml',
                           'pid: {0}\npid_host: {1}\n'.format(os.getpid(),
                                                              host), 0)
    remote = _running_entry(queue_path, 'APERO-QUEUE-RUN-00000003.yaml',
                            'pid: 1\npid_host: other-node\n', 0)
    fresh = _running_entry(queue_path, 'APERO-QUEUE-RUN-00000004.yaml',
                           '', 10)
    old = _running_entry(queue_path, 'APERO-QUEUE-RUN-00000005.yaml', '',
                         drs_queue.QUEUE_STALE_GRACE + 60)
    held = _running_entry(queue_path, 'APERO-QUEUE-RUN-00000006.yaml', '',
                          drs_queue.QUEUE_STALE_GRACE + 60)
    # a live registered process (this test) holds one old entry
    procs.register(proc_dir, 'run', 'run', pid=os.getpid(), qids=[held])
    stale = {item['qid'] for item in drs_queue.find_stale_running(None)}
    assert stale == {dead, old}
    _ = alive, remote, fresh
    result = drs_queue.fail_stale_running(None)
    assert result['moved'] == 2
    failed = queue_path / drs_queue.QUEUE_FAILED_DIR
    assert (failed / dead).exists() and (failed / old).exists()
    log = drs_queue.get_task_log_path(str(queue_path), *dead.split('/'))
    assert 'marked failed' in open(log).read()
    assert drs_queue.find_stale_running(None) == []


def test_stop_local_process(tmp_path, monkeypatch):
    proc_dir = procs.get_proc_dir(str(tmp_path))
    monkeypatch.setattr(drs_queue, 'get_proc_dir', lambda params: proc_dir)
    child = subprocess.Popen([sys.executable, '-c',
                              'import time; time.sleep(60)'],
                             start_new_session=True)
    # reap the child like the gui job thread does (a zombie looks alive)
    threading.Thread(target=child.wait, daemon=True).start()
    try:
        proc_id = procs.register(proc_dir, 'generate', 'apero_processing',
                                 pid=child.pid, owner='gui')
        record = procs.load(proc_dir, proc_id)
        assert procs.proc_status(record, None) == 'running'
        result = drs_queue.stop_process(None, record)
        assert result['success'], result['message']
        child.wait(timeout=10)
        record = procs.load(proc_dir, proc_id)
        assert procs.proc_status(record, None) == 'stopped'
        again = drs_queue.stop_process(None, record)
        assert not again['success']
    finally:
        if child.poll() is None:
            child.kill()

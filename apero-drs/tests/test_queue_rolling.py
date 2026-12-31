#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the rolling (slot refilling) queue runner in process mode."""
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from apero import dev
from apero.tools.module.processing import drs_queue


# =============================================================================
# Define variables
# =============================================================================
GROUP_A = 'APERO-QUEUE-GROUP-00000000001-0000-PP'
GROUP_B = 'APERO-QUEUE-GROUP-00000000001-0001-DBPUSH'


# =============================================================================
# Define functions
# =============================================================================
def _setup_queue(tmp_path: Path, monkeypatch: Any,
                 groups: Dict[str, List[float]]) -> Tuple[Any, Path, Path]:
    """Create a queue whose tasks sleep for given durations.

    :param tmp_path: Temporary profile directory.
    :param monkeypatch: Runtime overrides.
    :param groups: Group name to list of task durations (seconds).
    :return: Parameters, queue path and the task timing record directory.
    """
    params = dev.get_base_params('SPIROU')
    params['PATH.OTHER'] = str(tmp_path / 'other')
    queue_path = tmp_path / 'queue'
    record_dir = tmp_path / 'records'
    record_dir.mkdir()
    monkeypatch.setattr(drs_queue, 'get_queue_path',
                        lambda params: str(queue_path))
    monkeypatch.setattr(drs_queue, 'WLOG', lambda *args, **kwargs: None)
    monkeypatch.setattr(drs_queue, 'fail_stale_running',
                        lambda params: dict(moved=0, stale=[]))
    drs_queue.setup_queue_directories(params)
    # write one pending run yaml per task (the runstring holds the sleep)
    number = 0
    for group, durations in groups.items():
        for duration in durations:
            run = drs_queue.QUEUE_RUN_FORMAT.format(number)
            path = queue_path / 'pending' / group / run
            path.parent.mkdir(parents=True, exist_ok=True)
            drs_queue.base.write_yaml(
                dict(state='pending', runstring=str(duration),
                     shortname='PP', recipe='recipe'), str(path))
            number += 1

    def fake_run_task(task: Dict[str, Any]) -> Tuple[str, bool, str]:
        """Sleep for the task duration and record start/end times.

        :param task: Queue task dictionary.
        :return: Run file, success flag and output tail.
        """
        start = time.time()
        duration = float(task['runstring'])
        time.sleep(abs(duration))
        record = dict(group=task['group'], start=start, end=time.time())
        record_path = record_dir / (task['run_file'] + '.json')
        record_path.write_text(json.dumps(record))
        # negative durations stand for failing tasks
        return task['run_file'], duration >= 0, ''

    # the forked task processes inherit the patched runner
    monkeypatch.setattr(drs_queue, '_run_task', fake_run_task)
    return params, queue_path, record_dir


def _records(record_dir: Path) -> Dict[str, Dict[str, Any]]:
    """Load the recorded task timings.

    :param record_dir: Directory of per-task json timing records.
    :return: Run file to timing record.
    """
    records = dict()
    for path in sorted(record_dir.glob('*.json')):
        records[path.name[:-len('.json')]] = json.loads(path.read_text())
    return records


def test_rolling_refills_slot_before_slow_task_finishes(
        tmp_path: Path, monkeypatch: Any) -> None:
    """A free slot is reused while a slow task of the batch still runs.

    :param tmp_path: Temporary profile directory.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    durations = [2.0, 0.1, 0.1, 0.1, 0.1, 0.1]
    outs = _setup_queue(tmp_path, monkeypatch, {GROUP_A: durations})
    params, queue_path, record_dir = outs
    summary = drs_queue.queue_run(params, cores=2, mpmode='process',
                                  ntasks='all')
    assert summary['n_run'] == 6
    assert summary['n_complete'] == 6
    records = _records(record_dir)
    slow = records[drs_queue.QUEUE_RUN_FORMAT.format(0)]
    last = records[drs_queue.QUEUE_RUN_FORMAT.format(5)]
    # all five fast tasks ran through the second slot during the slow one
    assert last['end'] < slow['end']
    complete = list((queue_path / 'complete' / GROUP_A).glob('*.yaml'))
    assert len(complete) == 6


def test_rolling_keeps_group_order(tmp_path: Path, monkeypatch: Any) -> None:
    """The next group only starts once the current group has finished.

    :param tmp_path: Temporary profile directory.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    groups = {GROUP_A: [0.6, 0.1, 0.1], GROUP_B: [0.1, 0.1]}
    params, _, record_dir = _setup_queue(tmp_path, monkeypatch, groups)
    summary = drs_queue.queue_run(params, cores=3, mpmode='process',
                                  ntasks='all')
    assert summary['n_run'] == 5
    records = list(_records(record_dir).values())
    a_end = max(rec['end'] for rec in records if rec['group'] == GROUP_A)
    b_start = min(rec['start'] for rec in records if rec['group'] == GROUP_B)
    assert b_start >= a_end


@pytest.mark.parametrize('ntasks', [1, 3])
def test_rolling_respects_task_limit(tmp_path: Path, monkeypatch: Any,
                                     ntasks: int) -> None:
    """No more than ntasks tasks are started in one queue run.

    :param tmp_path: Temporary profile directory.
    :param monkeypatch: Runtime overrides.
    :param ntasks: Requested task limit.
    :return: None.
    """
    outs = _setup_queue(tmp_path, monkeypatch, {GROUP_A: [0.1] * 5})
    params, queue_path, record_dir = outs
    summary = drs_queue.queue_run(params, cores=2, mpmode='process',
                                  ntasks=ntasks)
    assert summary['n_run'] == ntasks
    assert len(_records(record_dir)) == ntasks
    pending = list((queue_path / 'pending' / GROUP_A).glob('*.yaml'))
    assert len(pending) == 5 - ntasks


def test_rolling_moves_failures_and_reports_empty_queue(
        tmp_path: Path, monkeypatch: Any) -> None:
    """Failed tasks go to failed; a second run finds nothing to do.

    :param tmp_path: Temporary profile directory.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    outs = _setup_queue(tmp_path, monkeypatch, {GROUP_A: [0.1, -0.1, 0.1]})
    params, queue_path, _ = outs
    summary = drs_queue.queue_run(params, cores=2, mpmode='process',
                                  ntasks='all')
    assert summary['n_complete'] == 2
    assert summary['n_failed'] == 1
    failed = list((queue_path / 'failed' / GROUP_A).glob('*.yaml'))
    assert [path.name for path in failed] == [
        drs_queue.QUEUE_RUN_FORMAT.format(1)]
    again = drs_queue.queue_run(params, cores=2, mpmode='process',
                                ntasks='all')
    assert again['n_run'] == 0


def test_blocking_failure_cache_tracks_changes(
        tmp_path: Path, monkeypatch: Any) -> None:
    """Cached failure policies are refreshed when a failed entry changes.

    :param tmp_path: Temporary profile directory.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    params, queue_path, _ = _setup_queue(tmp_path, monkeypatch, dict())
    run = drs_queue.QUEUE_RUN_FORMAT.format(0)
    path = queue_path / 'failed' / GROUP_A / run
    path.parent.mkdir(parents=True)
    drs_queue.base.write_yaml(dict(state='failed', runstring='x'), str(path))
    assert drs_queue._blocking_failure(params) is None
    drs_queue.base.write_yaml(dict(state='failed', runstring='x',
                                   is_reference=True, extra='changed'),
                              str(path))
    assert drs_queue._blocking_failure(params)['path'] == str(path)
    path.unlink()
    assert drs_queue._blocking_failure(params) is None
    assert str(path) not in drs_queue._FAILED_POLICY_CACHE


# =============================================================================
# End of code
# =============================================================================

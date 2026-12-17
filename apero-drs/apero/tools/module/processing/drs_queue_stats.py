#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO queue task statistics (timing + resource monitoring)

Every queue task (run, batch or chain mode) is watched by a TaskMonitor:

    - one task record when the task ends (start, end, duration, result,
      peak RAM, CPU time, disk I/O)
    - one sample every SAMPLE_INTERVAL seconds while it runs (RAM, CPU,
      number of processes, disk I/O rate, host load and free memory)

The whole process group of the task is measured (the shell, the recipe
and any multiprocessing children) from /proc, so this works on Linux
login and compute nodes without extra packages. Each writing process uses
its own json-lines files (no locking between processes), all inside
{QUEUE.PATH}/output/stats.

Batch/chain scripts run this file directly by path to wrap a task command.
Claimed launches also use PyYAML to validate the queue record:

    python drs_queue_stats.py --stats DIR --qid QID --shortname PP
        --recipe apero_preprocess.py --mode batch -- <command>

Created on 2026-10-28

@author: cook
"""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import signal
import socket
import stat
import subprocess
import sys
import threading
import tempfile
import time
import uuid
from typing import Any, Dict, Iterator, List, Optional

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.processing.drs_queue_stats.py'
# seconds between resource samples of a running task
SAMPLE_INTERVAL = 10.0
# file name prefixes inside the stats directory
TASK_PREFIX = 'tasks-'
SAMPLE_PREFIX = 'samples-'
# clock ticks per second (cpu times in /proc/<pid>/stat)
try:
    CLOCK_TICKS = os.sysconf('SC_CLK_TCK')
except (AttributeError, ValueError, OSError):
    CLOCK_TICKS = 100
# serialises writes from monitor threads of the same process
_WRITE_LOCK = threading.Lock()
_ATTEMPT_NAME = re.compile(r'^[0-9a-f]{32}$')
_PROGRESS_FILE = re.compile(
    r'^(?:[0-9a-f]{32}\.jsonl|current\.json|'
    r'claim-[0-9a-f]{32}\.json(?:\.lock)?)$')


@contextmanager
def queue_lock(queue_path: str, timeout: float = 60.0,
               wait: float = 0.1) -> Iterator[None]:
    """Lock queue state transitions across processes and hosts.

    :param queue_path: Queue root directory.
    :param timeout: Maximum wait in seconds.
    :param wait: Delay between lock attempts.
    :return: Context holding the queue lock.
    """
    lock_path = os.path.join(queue_path, 'apero_queue.lock')
    with open(lock_path, 'a') as lock_file:
        started = time.monotonic()
        while True:
            try:
                fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() - started >= timeout:
                    raise TimeoutError(lock_path)
                time.sleep(wait)
        try:
            yield
        finally:
            fcntl.flock(lock_file, fcntl.LOCK_UN)


def prepare_claim(queue_path: str, qid: str, claim: str) -> None:
    """Hide legacy pointers until this claim publishes its own attempt.

    :param queue_path: Queue root directory.
    :param qid: Queue task identifier.
    :param claim: Newly allocated claim identity.
    :return: None.
    """
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    directory = os.path.join(queue_path, 'output', 'progress', task_hash)
    try:
        os.makedirs(directory, exist_ok=True)
        pointer = os.path.join(directory, 'claim-' + claim + '.json')
        with open(pointer, 'x', encoding='utf-8') as stream:
            stream.write('{}')
    except (OSError, UnicodeError):
        pass


def progress_environment(stats_dir: Optional[str], qid: str,
                         claim: Optional[str] = None,
                         stream_progress: Optional[bool] = None,
                         stream_plots: Optional[bool] = None
                         ) -> Dict[str, str]:
    """Build an isolated child environment for one queue attempt.

    :param stats_dir: Queue-owned statistics directory, or None.
    :param qid: Queue task identifier.
    :param claim: Claim identity captured while the queue was locked.
    :param stream_progress: Explicit progress setting, or None for env default.
    :param stream_plots: Explicit plot setting, or None for env default.
    :return: Child environment with an optional progress file.
    """
    env = dict(os.environ)
    env.pop('APERO_PROGRESS_FILE', None)
    env.pop('APERO_PROGRESS_CLAIM', None)
    env.pop('APERO_PROGRESS_QUEUE', None)
    env.pop('APERO_PROGRESS_LOG_MARKERS', None)
    env.pop('APEROCORE_PLOT_STREAM_DIR', None)
    env.pop('APEROCORE_PLOT_STREAM_MAX_FILES', None)
    env.pop('APEROCORE_PLOT_STREAM_MAX_TOTAL_MB', None)
    if stream_progress is None:
        stream_progress = env.get('APERO_QUEUE_PROGRESS') == '1'
    if stream_plots is None:
        stream_plots = env.get('APERO_QUEUE_PLOTS') == '1'
    stream_plots = bool(stream_plots and stream_progress)
    env['APERO_QUEUE_PROGRESS'] = '1' if stream_progress else '0'
    env['APERO_QUEUE_PLOTS'] = '1' if stream_plots else '0'
    if not stream_progress or not stats_dir:
        return env
    env['APERO_PROGRESS_LOG_MARKERS'] = '1'
    try:
        task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
        directory = os.path.join(os.path.dirname(stats_dir), 'progress',
                                 task_hash)
        attempt = uuid.uuid4().hex + '.jsonl'
        os.makedirs(directory, exist_ok=True)
        env['APERO_PROGRESS_FILE'] = os.path.join(directory, attempt)
        if claim:
            env['APERO_PROGRESS_CLAIM'] = claim
            env['APERO_PROGRESS_QUEUE'] = os.path.dirname(
                os.path.dirname(stats_dir))
    except (OSError, ValueError, UnicodeError):
        pass
    if stream_plots and env.get('APERO_PROGRESS_FILE'):
        plot_dir = os.path.join(directory, attempt[:-6])
        try:
            os.makedirs(plot_dir, mode=0o700, exist_ok=False)
        except OSError:
            pass
        else:
            env['APEROCORE_PLOT_STREAM_DIR'] = plot_dir
            env['APEROCORE_PLOT_STREAM_MAX_MB'] = '20'
            env['APEROCORE_PLOT_STREAM_MAX_FILES'] = '200'
            env['APEROCORE_PLOT_STREAM_MAX_TOTAL_MB'] = '250'
    return env


def publish_progress(env: Dict[str, str], qid: str) -> None:
    """Atomically identify an attempt after its process has started.

    :param env: Child environment produced by progress_environment.
    :param qid: Queue task identifier.
    :return: None.
    """
    path = env.get('APERO_PROGRESS_FILE')
    if not path:
        return
    directory = os.path.dirname(path)
    claim = env.get('APERO_PROGRESS_CLAIM')
    pointer_name = 'current.json'
    if claim:
        if len(claim) != 32 or any(char not in '0123456789abcdef'
                                   for char in claim):
            return
        root = env.get('APERO_PROGRESS_QUEUE')
        parts = qid.split('/')
        if not root or len(parts) != 2:
            return
        if any(part in ('', '.', '..') for part in parts):
            return
        import yaml
        try:
            with open(os.path.join(root, 'running', *parts),
                      encoding='utf-8') as stream:
                record = yaml.safe_load(stream)
        except (OSError, UnicodeError, yaml.YAMLError):
            return
        if not isinstance(record, dict):
            return
        if record.get('progress_claim') != claim:
            return
        pointer_name = 'claim-' + claim + '.json'
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=directory,
                                         encoding='utf-8',
                                         delete=False) as pointer:
            temporary = pointer.name
            json.dump(dict(qid=qid, file=os.path.basename(path)), pointer)
        destination = os.path.join(directory, pointer_name)
        if claim:
            with open(destination + '.lock', 'a') as lock_file:
                fcntl.flock(lock_file, fcntl.LOCK_EX)
                try:
                    with open(destination, 'r', encoding='utf-8') as stream:
                        previous = stream.read()
                except FileNotFoundError:
                    previous = ''
                if previous in ('', '{}'):
                    os.replace(temporary, destination)
                fcntl.flock(lock_file, fcntl.LOCK_UN)
        else:
            os.replace(temporary, destination)
    except (OSError, ValueError, UnicodeError):
        pass
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass


@contextmanager
def _store_lock(stats_dir: str) -> Iterator[None]:
    """Serialize appends and cleanup across threads and processes.

    :param stats_dir: Directory containing the JSONL stores.
    :return: Context holding the stable store lock.
    """
    with _WRITE_LOCK:
        os.makedirs(stats_dir, exist_ok=True)
        lock_path = os.path.join(stats_dir, '.stats.lock')
        with open(lock_path, 'a') as lock_file:
            fcntl.flock(lock_file, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file, fcntl.LOCK_UN)


def remove_progress(queue_path: str, qids: List[str]) -> None:
    """Remove recognized progress and plot files for orphaned task IDs.

    The caller must hold the queue lock while checking task ownership.

    :param queue_path: Queue root directory.
    :param qids: Task IDs whose artifacts are no longer referenced.
    :return: None.
    """
    if not qids or '..' in queue_path.split(os.path.sep):
        return
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptors = []
    try:
        directory = os.open(os.path.sep, flags)
        descriptors.append(directory)
        components = os.path.abspath(queue_path).split(os.path.sep)
        for component in filter(None, components):
            directory = os.open(component, flags, dir_fd=directory)
            descriptors.append(directory)
        for component in ('output', 'progress'):
            directory = os.open(component, flags, dir_fd=directory)
            descriptors.append(directory)
        for qid in set(qids):
            task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
            try:
                task_dir = os.open(task_hash, flags, dir_fd=directory)
            except OSError:
                continue
            try:
                for name in os.listdir(task_dir):
                    if _PROGRESS_FILE.fullmatch(name):
                        _unlink_regular(task_dir, name)
                    elif _ATTEMPT_NAME.fullmatch(name):
                        _remove_plot_attempt(task_dir, name, flags)
            finally:
                os.close(task_dir)
            try:
                os.rmdir(task_hash, dir_fd=directory)
            except OSError:
                pass
    except (OSError, UnicodeError):
        pass
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def _unlink_regular(directory: int, name: str) -> None:
    """Unlink a regular file without following a symbolic link.

    :param directory: Open parent directory descriptor.
    :param name: File name relative to the parent.
    :return: None.
    """
    try:
        mode = os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode
        if stat.S_ISREG(mode):
            os.unlink(name, dir_fd=directory)
    except OSError:
        pass


def _remove_plot_attempt(directory: int, name: str, flags: int) -> None:
    """Remove recognized files from a single streamed plot attempt.

    :param directory: Open task directory descriptor.
    :param name: Attempt directory name.
    :param flags: No-follow directory open flags.
    :return: None.
    """
    try:
        attempt = os.open(name, flags, dir_fd=directory)
    except OSError:
        return
    try:
        for filename in os.listdir(attempt):
            if (filename == 'index.jsonl' or filename.endswith('.png')
                    or filename.endswith('.mplfig')):
                _unlink_regular(attempt, filename)
    finally:
        os.close(attempt)
    try:
        os.rmdir(name, dir_fd=directory)
    except OSError:
        pass


def remove_qids(stats_dir: str, qids: List[str]) -> None:
    """Remove exact task IDs without discarding other or malformed lines.

    :param stats_dir: Owned statistics directory.
    :param qids: Task IDs whose artifacts are no longer referenced.
    :return: None.
    """
    targets = set(qids)
    if not targets or not os.path.isdir(stats_dir):
        return
    with _store_lock(stats_dir):
        for name in sorted(os.listdir(stats_dir)):
            known = name.startswith((TASK_PREFIX, SAMPLE_PREFIX))
            if not known or not name.endswith('.jsonl'):
                continue
            path = os.path.join(stats_dir, name)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            temporary = None
            try:
                with open(path, 'rb') as source:
                    lines = source.readlines()
                retained = []
                for line in lines:
                    try:
                        record = json.loads(line)
                    except (ValueError, UnicodeError):
                        retained.append(line)
                        continue
                    if not isinstance(record, dict):
                        retained.append(line)
                    elif not isinstance(record.get('qid'), str):
                        retained.append(line)
                    elif record['qid'] not in targets:
                        retained.append(line)
                if retained == lines:
                    continue
                if not retained:
                    os.remove(path)
                    continue
                with tempfile.NamedTemporaryFile(dir=stats_dir,
                                                  delete=False) as output:
                    temporary = output.name
                    output.writelines(retained)
                os.replace(temporary, path)
            finally:
                if temporary is not None and os.path.exists(temporary):
                    os.remove(temporary)


# =============================================================================
# Define /proc readers
# =============================================================================
def _group_pids(pgid: int) -> List[int]:
    """
    Get every pid in a process group (the task runs in its own session)

    :param pgid: int, the process group id

    :return: list of int, the pids (empty when /proc is not available)
    """
    pids = []
    try:
        names = os.listdir('/proc')
    except OSError:
        return pids
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open('/proc/{0}/stat'.format(name), 'r') as sfile:
                stat = sfile.read()
        except OSError:
            continue
        # the command name (field 2) may contain spaces - split after it
        fields = stat[stat.rfind(')') + 2:].split()
        if len(fields) > 2 and int(fields[2]) == pgid:
            pids.append(int(name))
    return pids


def _proc_usage(pid: int) -> Optional[Dict[str, float]]:
    """
    Read the RAM, cpu time and disk I/O counters of one process

    :param pid: int, the process id

    :return: dict(rss_mb, cpu_s, read_mb, write_mb) or None if it is gone
    """
    try:
        with open('/proc/{0}/stat'.format(pid), 'r') as sfile:
            stat = sfile.read()
        fields = stat[stat.rfind(')') + 2:].split()
        cpu_s = (int(fields[11]) + int(fields[12])) / CLOCK_TICKS
        rss_mb = 0.0
        with open('/proc/{0}/status'.format(pid), 'r') as sfile:
            for line in sfile:
                if line.startswith('VmRSS:'):
                    rss_mb = int(line.split()[1]) / 1024.0
                    break
    except (OSError, ValueError, IndexError):
        return None
    read_mb, write_mb = 0.0, 0.0
    try:
        with open('/proc/{0}/io'.format(pid), 'r') as ifile:
            for line in ifile:
                key, _, value = line.partition(':')
                if key == 'read_bytes':
                    read_mb = int(value) / 1048576.0
                elif key == 'write_bytes':
                    write_mb = int(value) / 1048576.0
    except (OSError, ValueError):
        pass
    return dict(rss_mb=rss_mb, cpu_s=cpu_s, read_mb=read_mb,
                write_mb=write_mb)


def _host_usage() -> Dict[str, float]:
    """
    Read the host load average and available memory

    :return: dict(load1, mem_avail_mb)
    """
    out = dict(load1=None, mem_avail_mb=None)
    try:
        out['load1'] = round(os.getloadavg()[0], 2)
    except (AttributeError, OSError):
        pass
    try:
        with open('/proc/meminfo', 'r') as mfile:
            for line in mfile:
                if line.startswith('MemAvailable:'):
                    out['mem_avail_mb'] = round(int(line.split()[1]) / 1024)
                    break
    except (OSError, ValueError):
        pass
    return out


# =============================================================================
# Define classes
# =============================================================================
class TaskMonitor:
    """
    Measure one queue task (its whole process group) while it runs and
    write a task record when it ends. Never raises - statistics must not
    break the queue.
    """
    def __init__(self, stats_dir: Optional[str], qid: str, shortname: str,
                 recipe: str = '', mode: str = 'run',
                 interval: Optional[float] = None,
                 claim: Optional[str] = None) -> None:
        """
        :param stats_dir: str or None, the stats directory (None disables)
        :param qid: str, the queue id "{group}/{run_file}"
        :param shortname: str, the recipe short name (e.g. PP, DARK)
        :param recipe: str, the recipe name
        :param mode: str, 'run', 'batch' or 'chain'
        :param interval: float or None, seconds between samples (None uses
                         SAMPLE_INTERVAL)
        :param claim: Claim identity for this attempt, if present.
        """
        self.stats_dir = stats_dir
        self.info = dict(qid=qid, group=str(qid).split('/')[0],
                         shortname=shortname, recipe=recipe, mode=mode,
                         host=socket.gethostname())
        if claim:
            self.info['progress_claim'] = claim
        self.interval = SAMPLE_INTERVAL if interval is None else interval
        self.pid = None
        self.start = None
        self.peak_rss = 0.0
        self.cpu_s = 0.0
        self.io = dict(read_mb=0.0, write_mb=0.0)
        # cumulative counters of processes that already exited
        self._done = dict(cpu_s=0.0, read_mb=0.0, write_mb=0.0)
        self._last = dict()
        self._stop = threading.Event()
        self._thread = None
        self._nsamples = 0

    def begin(self, pid: int) -> None:
        """
        Start watching the process group led by pid

        :param pid: int, the task process id (a session/group leader)
        """
        self.pid = pid
        self.start = time.time()
        if self.stats_dir is None:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _measure(self) -> Dict[str, float]:
        """Sum the usage of every process still in the task group."""
        current = dict()
        for pid in _group_pids(self.pid):
            usage = _proc_usage(pid)
            if usage is not None:
                current[pid] = usage
        # counters of processes that exited since the last sample
        for pid, usage in self._last.items():
            if pid not in current:
                for key in self._done:
                    self._done[key] += usage[key]
        self._last = current
        total = dict(rss_mb=0.0, nproc=len(current))
        for key in self._done:
            total[key] = self._done[key] + sum(u[key]
                                               for u in current.values())
        total['rss_mb'] = sum(u['rss_mb'] for u in current.values())
        return total

    def _loop(self) -> None:
        """Sample until the task ends."""
        prev, prev_time = None, None
        while True:
            try:
                now = time.time()
                usage = self._measure()
                self.peak_rss = max(self.peak_rss, usage['rss_mb'])
                self.cpu_s = max(self.cpu_s, usage['cpu_s'])
                self.io['read_mb'] = max(self.io['read_mb'],
                                         usage['read_mb'])
                self.io['write_mb'] = max(self.io['write_mb'],
                                          usage['write_mb'])
                if prev is not None and usage['nproc'] > 0:
                    self._write(SAMPLE_PREFIX,
                                self._sample(now, usage, prev, prev_time))
                    self._nsamples += 1
                prev, prev_time = usage, now
            except Exception as _:
                pass
            if self._stop.wait(self.interval if prev_time else 1.0):
                return

    def _sample(self, now: float, usage: Dict[str, float],
                prev: Dict[str, float], prev_time: float) -> Dict[str, Any]:
        """Build one resource sample (rates since the previous sample)."""
        dtime = max(now - prev_time, 1e-3)

        def _rate(key: str) -> float:
            """Calculate a non-negative per-second counter rate."""
            return round(max(0.0, usage[key] - prev[key]) / dtime, 3)

        sample = dict(t=round(now, 1), qid=self.info['qid'],
                      shortname=self.info['shortname'],
                      host=self.info['host'],
                      rss_mb=round(usage['rss_mb'], 1), nproc=usage['nproc'],
                      # percent of one core (200 = two busy cores)
                      cpu=round(100 * _rate('cpu_s'), 1),
                      read_mb_s=_rate('read_mb'),
                      write_mb_s=_rate('write_mb'))
        if 'progress_claim' in self.info:
            sample['progress_claim'] = self.info['progress_claim']
        sample.update(_host_usage())
        return sample

    def finish(self, returncode: int,
               success: Optional[bool] = None) -> None:
        """
        Stop watching and write the task record

        :param returncode: int, the task exit code
        :param success: bool or None, the task result (None = exit code 0)
        """
        end = time.time()
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        if self.stats_dir is None or self.start is None:
            return
        if success is None:
            success = returncode == 0
        record = dict(self.info)
        record.update(start=round(self.start, 1), end=round(end, 1),
                      duration=round(end - self.start, 2),
                      returncode=returncode, success=bool(success),
                      peak_rss_mb=round(self.peak_rss, 1),
                      cpu_s=round(self.cpu_s, 1),
                      read_mb=round(self.io['read_mb'], 1),
                      write_mb=round(self.io['write_mb'], 1),
                      nsamples=self._nsamples)
        self._write(TASK_PREFIX, record)

    def _write(self, prefix: str, record: Dict[str, Any]) -> None:
        """Append one json line to this process' stats file."""
        if self.stats_dir is None:
            return
        name = '{0}{1}-{2}.jsonl'.format(prefix, self.info['host'],
                                         os.getpid())
        try:
            with _store_lock(self.stats_dir):
                with open(os.path.join(self.stats_dir, name), 'a') as sfile:
                    sfile.write(json.dumps(record) + '\n')
        except OSError:
            pass


# =============================================================================
# Define reader
# =============================================================================
class StatsReader:
    """
    Incremental reader of the stats directory (only new bytes are parsed
    on each call, so the dashboard can poll it cheaply)
    """
    def __init__(self) -> None:
        """Initialize incremental offsets and task/sample result buffers."""
        self.offsets: Dict[str, int] = dict()
        self.identities: Dict[str, tuple] = dict()
        self.revision = 0
        self.tasks: List[Dict[str, Any]] = []
        self.samples: List[Dict[str, Any]] = []
        self.lock = threading.Lock()

    def update(self, stats_dir: str) -> None:
        """
        Parse anything new in the stats directory

        :param stats_dir: str, the stats directory
        """
        with self.lock:
            files = dict()
            if os.path.isdir(stats_dir):
                for name in sorted(os.listdir(stats_dir)):
                    known = name.startswith((TASK_PREFIX, SAMPLE_PREFIX))
                    if not known or not name.endswith('.jsonl'):
                        continue
                    path = os.path.join(stats_dir, name)
                    try:
                        info = os.stat(path)
                    except OSError:
                        continue
                    files[path] = info
            changed = not set(self.offsets).issubset(files)
            for path, info in files.items():
                if path in self.identities:
                    previous = self.identities[path]
                    changed |= (info.st_dev, info.st_ino) != previous[:2]
                    changed |= info.st_size < previous[2]
                    same_size = info.st_size == previous[2]
                    changed |= same_size and info.st_mtime_ns != previous[3]
            if changed:
                self.offsets, self.tasks, self.samples = dict(), [], []
                self.identities.clear()
                self.revision += 1
            if not os.path.isdir(stats_dir):
                self.offsets, self.tasks, self.samples = dict(), [], []
                return
            for path, info in files.items():
                name = os.path.basename(path)
                if name.startswith(TASK_PREFIX):
                    target = self.tasks
                elif name.startswith(SAMPLE_PREFIX):
                    target = self.samples
                else:
                    continue
                offset = self.offsets.get(path, 0)
                self.identities[path] = (info.st_dev, info.st_ino,
                                         info.st_size, info.st_mtime_ns)
                try:
                    with open(path, 'rb') as sfile:
                        sfile.seek(offset)
                        data = sfile.read()
                except OSError:
                    continue
                # only complete lines (a writer may be mid-line)
                cut = data.rfind(b'\n')
                if cut < 0:
                    continue
                for line in data[:cut + 1].splitlines():
                    try:
                        target.append(json.loads(line))
                    except ValueError:
                        continue
                self.offsets[path] = offset + cut + 1


# =============================================================================
# Define command line wrapper (batch/chain scripts)
# =============================================================================
def main(argv: Optional[List[str]] = None) -> int:
    """
    Run a command in its own session while monitoring it

    :param argv: list of str or None, the command line arguments

    :return: int, the command exit code
    """
    parser = argparse.ArgumentParser(description='APERO queue task monitor')
    parser.add_argument('--stats', required=True)
    parser.add_argument('--qid', required=True)
    parser.add_argument('--shortname', default='')
    parser.add_argument('--recipe', default='')
    parser.add_argument('--mode', default='batch')
    parser.add_argument('--claim', default=None)
    parser.add_argument('--stream-progress', choices=['0', '1'], default=None)
    parser.add_argument('--stream-plots', choices=['0', '1'], default=None)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = list(args.command)
    if command[:1] == ['--']:
        command = command[1:]
    if len(command) == 0:
        parser.error('no command given')
    monitor = TaskMonitor(args.stats, args.qid, args.shortname,
                          recipe=args.recipe, mode=args.mode,
                          claim=args.claim)
    stream_progress = (None if args.stream_progress is None else
                       args.stream_progress == '1')
    stream_plots = (None if args.stream_plots is None else
                    args.stream_plots == '1')
    if args.claim:
        import yaml
        root = os.path.dirname(os.path.dirname(args.stats))
        parts = args.qid.split('/')
        if len(parts) != 2 or any(part in ('', '.', '..') for part in parts):
            return 1
        run_path = os.path.join(root, 'running', *parts)
        with queue_lock(root):
            try:
                with open(run_path, encoding='utf-8') as stream:
                    record = yaml.safe_load(stream)
            except (OSError, yaml.YAMLError):
                return 1
            if not isinstance(record, dict):
                return 1
            if record.get('progress_claim') != args.claim:
                return 1
            if not record.get('progress_started'):
                return 1
            env = progress_environment(
                args.stats, args.qid, args.claim,
                stream_progress=stream_progress, stream_plots=stream_plots)
            process = subprocess.Popen(command, start_new_session=True,
                                       env=env)
            try:
                record['pid'] = process.pid
                record['pid_host'] = socket.gethostname()
                temporary = run_path + '.' + uuid.uuid4().hex + '.tmp'
                with open(temporary, 'w', encoding='utf-8') as stream:
                    yaml.safe_dump(record, stream, sort_keys=False)
                os.replace(temporary, run_path)
            except Exception:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                raise
            publish_progress(env, args.qid)
    else:
        env = progress_environment(
            args.stats, args.qid, stream_progress=stream_progress,
            stream_plots=stream_plots)
        process = subprocess.Popen(command, start_new_session=True, env=env)
        publish_progress(env, args.qid)
    monitor.begin(process.pid)
    try:
        returncode = process.wait()
    except KeyboardInterrupt:
        process.terminate()
        returncode = process.wait()
    monitor.finish(returncode)
    return returncode


if __name__ == '__main__':
    sys.exit(main())

# =============================================================================
# End of code
# =============================================================================

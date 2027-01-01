#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO processing queue functionality

Provides the functionality for apero_processing to run in "queue mode",
where instead of processing a run list directly, the run list is grouped
(by what can be run together) and written to a queue directory on disk.

The queue directory contains four sub-directories:
    - pending: groups waiting to be run
    - running: groups currently being run
    - complete: groups that have finished running successfully
    - failed: groups that have finished running with errors

Each group is a sub-directory named:
    APERO-QUEUE-GROUP-{UNIXTIME}-{GROUPNAME}
and contains one yaml file per run item named:
    APERO-QUEUE-RUN-{PRIORITY}.yaml

These names are designed so that a simple alphabetical sort gives the
correct execution order (earliest group first, and within a group the
lowest priority run first). This is required by apero_queue which will
take the "next item" from the queue (and wait until a group is finished
before moving on to the next group).

Every group is followed by a group named
    APERO-QUEUE-GROUP-{UNIXTIME}-{GROUPNAME}-DBPUSH
holding a single apero_db_push.py run, which pushes the pending database
entries of that group (queued recipes run in parallel mode so they do
not push themselves) before the next group starts.

Created on 2026-08-31

@author: cook
"""
import collections
import contextlib
import hashlib
import os
import shlex
import signal
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from aperocore.base import base
from aperocore.constants import param_functions
from aperocore.core import drs_log
from aperocore.core import drs_misc
from aperocore.core import drs_text
from aperocore import drs_lang
from apero.base import base as apero_base
from apero.tools.module.processing import drs_queue_procs
from apero.tools.module.processing import drs_queue_stats
from apero.utils import drs_utils

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.processing.drs_queue.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# Get Logging function
WLOG = drs_log.wlog
# Get the text types
textentry = drs_lang.textentry
# Get function string
display_func = drs_misc.display_func
# get the parameter dictionary
ParamDict = param_functions.ParamDict
# define the queue sub-directory names (order here defines creation order)
QUEUE_PENDING_DIR = 'pending'
QUEUE_RUNNING_DIR = 'running'
QUEUE_COMPLETE_DIR = 'complete'
QUEUE_FAILED_DIR = 'failed'
QUEUE_SUB_DIRS = [QUEUE_PENDING_DIR, QUEUE_RUNNING_DIR, QUEUE_COMPLETE_DIR,
                  QUEUE_FAILED_DIR]
# define the queue output sub-directories (for batch mode)
QUEUE_OUTPUT_DIR = 'output'
QUEUE_LOGS_DIR = os.path.join(QUEUE_OUTPUT_DIR, 'logs')
QUEUE_ERRORS_DIR = os.path.join(QUEUE_OUTPUT_DIR, 'errors')
QUEUE_SCRIPTS_DIR = os.path.join(QUEUE_OUTPUT_DIR, 'scripts')
# define the per-task log directory (one log per queue run file)
QUEUE_TASK_LOGS_DIR = os.path.join(QUEUE_OUTPUT_DIR, 'task_logs')
# define the task statistics directory (timing, RAM and CPU samples)
QUEUE_STATS_DIR = os.path.join(QUEUE_OUTPUT_DIR, 'stats')
# define the group start marker directory (one file per started group)
QUEUE_GROUP_START_DIR = os.path.join(QUEUE_OUTPUT_DIR, 'group_started')
# define the chain output base directory (relative to PATH.OTHER)
QUEUE_CHAIN_BASE_DIR = os.path.join('batch', 'chain')
# define the chain name prefix
QUEUE_CHAIN_PREFIX = 'APERO-CHAIN'
# define the queue lock file name (stops multiple apero_queues clashing)
QUEUE_LOCK_FILE = 'apero_queue.lock'
# define the legacy (pre-named-templates) single batch template file name
QUEUE_BATCH_TEMPLATE = 'batch_template.yaml'
# define the directory holding named batch templates (created by init mode)
QUEUE_BATCH_TEMPLATE_DIR = 'batch_templates'
# define the template name used when none is given
QUEUE_DEFAULT_TEMPLATE = 'default'
# per-queue execution settings (kept by resets, like the batch templates)
QUEUE_SETTINGS_FILE = 'queue_settings.yaml'
QUEUE_SETTINGS_DEFAULTS = dict(slurm_only=False,
                               slurm_template=QUEUE_DEFAULT_TEMPLATE)
# define the queue group directory name format
#    {0} = unix time (zero padded so groups sort alphabetically by time)
#    {1} = group name (zero padded group number + recipe shortname)
QUEUE_GROUP_FORMAT = 'APERO-QUEUE-GROUP-{0}-{1}'
# define the unix time format (zero padded to 11 digits so alphabetical
#    sorting equals chronological sorting)
QUEUE_TIME_FORMAT = '{0:011.0f}'
# define the group name format
#    {0} = group number (zero padded so groups sort alphabetically in the
#          order they were created)
#    {1} = recipe shortname
QUEUE_GROUP_NAME_FORMAT = '{0:04d}-{1}'
# define the queue run item yaml file name format
#    {0} = run priority (zero padded so runs sort alphabetically by
#          priority within a group)
QUEUE_RUN_FORMAT = 'APERO-QUEUE-RUN-{0:08d}.yaml'
# define the recipe (and shortname / group suffix) that pushes pending
#    database entries - added as its own group after every queue group
QUEUE_DB_PUSH_RECIPE = 'apero_db_push.py'
QUEUE_DB_PUSH_SHORTNAME = 'DBPUSH'
# define the queue states
QUEUE_STATE_PENDING = 'pending'
QUEUE_STATE_RUNNING = 'running'
QUEUE_STATE_COMPLETE = 'complete'
QUEUE_STATE_FAILED = 'failed'
# define the log signature that flags a recipe as NOT successful (this is
#    printed by apero recipes at the end of a failed run)
QUEUE_FAIL_SIGNATURE = 'has NOT been successfully completed'
# define the number of status entries to show per page in status mode
QUEUE_STATUS_PAGE_SIZE = 10
# define the valid mp modes for run mode
QUEUE_MP_MODES = ['process', 'pool', 'linear']
# define valid explicit queue actions
QUEUE_ACTIONS = ['move_to_pending', 'move_all_failed_to_pending',
                 'move_all_complete_to_pending', 'stop_all_running',
                 'stop_to_pending', 'stop_to_complete',
                 'stop_to_failed', 'clear_all_pending',
                 'fail_stale_running']
# seconds a claimed (running) task may have no recorded pid before it is
#   considered stale (covers the gap between claiming and starting)
QUEUE_STALE_GRACE = 300
# seconds between stale running checks while a rolling queue run is
#   refilling slots (the check queries slurm and reads the registry)
QUEUE_STALE_CHECK_INTERVAL = 300
# seconds the rolling queue run waits between result polls (it wakes up
#   immediately when a task process exits)
QUEUE_ROLLING_POLL = 1.0
# cache of failed queue entry stop policies: path -> (mtime, size, stops)
_FAILED_POLICY_CACHE: Dict[str, Tuple[float, int, bool]] = dict()
# define default batch template values (used as defaults in init mode)
QUEUE_BATCH_DEFAULTS = dict()
QUEUE_BATCH_DEFAULTS['time'] = '48:00:00'
QUEUE_BATCH_DEFAULTS['nodes'] = 1
QUEUE_BATCH_DEFAULTS['cpus_per_task'] = 24
QUEUE_BATCH_DEFAULTS['mem'] = '0'
QUEUE_BATCH_DEFAULTS['account'] = ''
QUEUE_BATCH_DEFAULTS['job_name'] = 'apero_queue'
QUEUE_BATCH_DEFAULTS['mail_user'] = ''
QUEUE_BATCH_DEFAULTS['mail_type'] = 'BEGIN,END,FAIL'
QUEUE_BATCH_DEFAULTS['activation'] = []


# =============================================================================
# Define classes
# =============================================================================
class QueueLockError(Exception):
    """
    Exception raised when the queue lock cannot be acquired
    """
    pass


class QueueLock:
    """
    Simple file based lock for the queue directory

    Stops multiple apero_queue instances claiming the same pending tasks
    at the same time. Used as a context manager:

        with QueueLock(params):
            # claim tasks here

    The persistent lock file is protected by an advisory filesystem lock.
    """
    def __init__(self, params: ParamDict, timeout: float = 60.0,
                 wait: float = 1.0) -> None:
        """
        Construct the queue lock

        :param params: ParamDict, the parameter dictionary of constants
        :param timeout: float, the maximum time (in seconds) to wait for
                        the lock before raising QueueLockError
        :param wait: float, the time (in seconds) to wait between lock
                     acquisition attempts
        """
        self.params = params
        self.timeout = timeout
        self.wait = wait
        # construct the lock file path
        self.lockfile = os.path.join(get_queue_path(params),
                                     QUEUE_LOCK_FILE)
        # whether we currently hold the lock
        self.locked = False
        self._context = None

    def acquire(self) -> None:
        """
        Acquire the queue lock (waits up to self.timeout seconds)

        :raises QueueLockError: if the lock cannot be acquired
        """
        self._context = drs_queue_stats.queue_lock(
            os.path.dirname(self.lockfile), self.timeout, self.wait)
        try:
            self._context.__enter__()
        except TimeoutError as error:
            raise QueueLockError(str(error)) from error
        self.locked = True

    def release(self) -> None:
        """
        Release the queue lock (if we hold it)
        """
        if self.locked and self._context is not None:
            self._context.__exit__(None, None, None)
            self.locked = False

    def __enter__(self) -> 'QueueLock':
        """Acquire the lock and return this context manager."""
        # acquire the lock on entering the context
        self.acquire()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any,
                 exc_tb: Any) -> None:
        """Release the queue lock when leaving its context manager."""
        # always release the lock on exiting the context
        self.release()


# =============================================================================
# Define functions
# =============================================================================
def queue_mode_active(params: ParamDict) -> bool:
    """
    Work out whether queue mode is active

    Priority order (highest first):
        1. params['INPUTS']['QUEUE_MODE'] (from the command line, if set)
        2. params['QUEUE_MODE'] (from the run yaml file, if set)
        3. params['QUEUE.MODE'] (from config.py + instrument overrides)

    :param params: ParamDict, the parameter dictionary of constants

    :return: bool, True if queue mode is active
    """
    # start with the config value (default False, instrument overridable)
    queue_mode = drs_text.true_text(params['QUEUE.MODE'])
    # -------------------------------------------------------------------------
    # the run yaml file value (if present) overrides the config value
    if 'QUEUE_MODE' in params:
        # get the run file value
        value = params['QUEUE_MODE']
        # only use non-null values
        if not drs_text.null_text(value, ['', 'None']):
            queue_mode = drs_text.true_text(value)
    # -------------------------------------------------------------------------
    # the command line input (if set) overrides everything else
    if 'INPUTS' in params:
        if 'QUEUE_MODE' in params['INPUTS']:
            # get the command line value
            value = params['INPUTS']['QUEUE_MODE']
            # only use non-null values (default is None)
            if not drs_text.null_text(value, ['', 'None']):
                queue_mode = drs_text.true_text(value)
    # -------------------------------------------------------------------------
    # return whether queue mode is active
    return queue_mode


def get_queue_path(params: ParamDict) -> str:
    """
    Get the queue directory path

    Uses QUEUE.PATH - if a relative path is given the queue directory goes
    inside PATH.OTHER (i.e. PATH.OTHER/{QUEUE.PATH}), if an absolute path
    is given the absolute path is used directly (without the PATH.OTHER
    sub-directory)

    :param params: ParamDict, the parameter dictionary of constants

    :return: str, the absolute path to the queue directory
    """
    # get the queue path from parameters
    queue_path = str(params['QUEUE.PATH'])
    # if we have an absolute path use it directly
    if os.path.isabs(queue_path):
        return queue_path
    # otherwise the queue directory goes inside PATH.OTHER
    return str(os.path.join(params['PATH.OTHER'], queue_path))


def setup_queue_directories(params: ParamDict) -> Dict[str, str]:
    """
    Create the queue directory (and the pending/running/complete
    sub-directories) if they do not exist

    :param params: ParamDict, the parameter dictionary of constants

    :return: dictionary of strings, the absolute paths to the queue
             sub-directories (keys: 'pending', 'running', 'complete')
    """
    # get the queue path
    queue_path = get_queue_path(params)
    # make the queue directory if it doesn't exist
    if not os.path.exists(queue_path):
        os.makedirs(queue_path)
    # storage of sub-directory paths
    sub_dirs = dict()
    # loop around the queue sub-directories
    for sub_dir in QUEUE_SUB_DIRS:
        # construct the sub-directory path
        sub_path = os.path.join(queue_path, sub_dir)
        # make the sub-directory if it doesn't exist
        if not os.path.exists(sub_path):
            os.makedirs(sub_path)
        # add to storage
        sub_dirs[sub_dir] = sub_path
    # return the sub-directory paths
    return sub_dirs


def add_run_list_to_queue(params: ParamDict, runlist: List[Any],
                          drs_group: Optional[str] = None) -> None:
    """
    Add a run list to the queue

    Groups the run list by what can be run together (using
    drs_processing.group_tasks2) and creates one group sub-directory per
    group inside the "pending" queue directory. Each group sub-directory
    contains one yaml file per run item (in that group).

    :param params: ParamDict, the parameter dictionary of constants
    :param runlist: list of Run instances, the run list to add to the queue
    :param drs_group: str or None, the apero_processing group name (the
                      DRS.GROUP queued recipes run with - same as running
                      apero_processing without the queue)

    :return: None, writes the queue group directories and run yaml files
    """
    # set function name
    func_name = display_func('add_run_list_to_queue', __NAME__)
    # deferred import: avoids a module level dependency between drs_queue
    #   and drs_processing (drs_processing may need to import drs_queue)
    from apero.tools.module.processing import drs_processing
    # deal with an empty run list (nothing to queue)
    if len(runlist) == 0:
        # warning: Queue: No runs to add to queue
        WLOG(params, 'warning', textentry('10-513-00001'), sublevel=2)
        return
    # -------------------------------------------------------------------------
    # make sure queue directories exist (and get their paths)
    sub_dirs = setup_queue_directories(params)
    # get the pending directory (all new groups start as pending)
    pending_dir = sub_dirs[QUEUE_PENDING_DIR]
    # -------------------------------------------------------------------------
    # group the tasks by what can be run together
    grouplist, groupnames = drs_processing.group_tasks2(runlist)
    # get the unix time of queue creation (shared by all groups from this
    #   call so groups created together sort by group number)
    unixtime = QUEUE_TIME_FORMAT.format(time.time())
    # -------------------------------------------------------------------------
    # log progress: adding N groups to the queue
    margs = [len(runlist), len(grouplist), pending_dir]
    # log: Queue: Adding {0} runs in {1} groups to queue: {2}
    WLOG(params, 'info', textentry('40-513-00029', args=margs))
    # -------------------------------------------------------------------------
    # loop around groups (in group number order)
    for groupkey in sorted(grouplist.keys()):
        # construct the group name from group number + recipe shortname
        groupname = QUEUE_GROUP_NAME_FORMAT.format(groupkey,
                                                   groupnames[groupkey])
        # construct the group directory name
        group_dirname = QUEUE_GROUP_FORMAT.format(unixtime, groupname)
        # construct the group directory path (groups start in pending)
        group_path = os.path.join(pending_dir, group_dirname)
        # make the group directory if it doesn't exist
        if not os.path.exists(group_path):
            os.makedirs(group_path)
        # ---------------------------------------------------------------------
        # loop around run items in this group
        for run_item in grouplist[groupkey]:
            # convert the run item into a queue dictionary
            queue_dict = _run_item_to_dict(run_item, group_dirname,
                                           drs_group)
            stop_exce_text = params.get('STOP_AT_EXCEPTION', False)
            queue_dict['STOP_AT_EXCEPTION'] = drs_text.true_text(stop_exce_text)
            # construct the run yaml file name (sorts by priority)
            run_filename = QUEUE_RUN_FORMAT.format(run_item.priority)
            # construct the run yaml file path
            run_path = os.path.join(group_path, run_filename)
            # write the run yaml file
            base.write_yaml(queue_dict, run_path, width=float('inf'))
        # ---------------------------------------------------------------------
        # log progress: added group with N runs
        margs = [group_dirname, len(grouplist[groupkey])]
        # log: Queue: Added group "{0}" ({1} runs)
        WLOG(params, '', textentry('40-513-00032', args=margs))
        # ---------------------------------------------------------------------
        # queued recipes run with --parallel so their database entries stay
        #   pending until pushed - the next group needs them in the database
        priority = max(int(run.priority) for run in grouplist[groupkey])
        push_dirname = _add_db_push_group(pending_dir, group_dirname,
                                          priority)
        wargs = [push_dirname]
        # log: Queue: Added group "{0}"
        WLOG(params, '', textentry('40-513-00010', args=wargs))


def _add_db_push_group(pending_dir: str, group_dirname: str,
                       priority: int) -> str:
    """
    Add a queue group (straight after group_dirname) containing a single
    apero_db_push.py run

    The push group name is the recipe group name plus a suffix, so it
    sorts after that group and before the next one

    :param pending_dir: str, the pending queue directory
    :param group_dirname: str, the recipe group directory name
    :param priority: int, the priority used for the run file name

    :return: str, the push group directory name
    """
    # Suffix the group name so the database push sorts immediately after it.
    push_dirname = '{0}-{1}'.format(group_dirname, QUEUE_DB_PUSH_SHORTNAME)
    push_path = os.path.join(pending_dir, push_dirname)
    os.makedirs(push_path, exist_ok=True)
    # same keys as _run_item_to_dict
    queue_dict = dict()
    queue_dict['recipe'] = QUEUE_DB_PUSH_RECIPE.replace('.py', '')
    queue_dict['shortname'] = QUEUE_DB_PUSH_SHORTNAME
    queue_dict['obs_dir'] = ''
    queue_dict['args'] = dict()
    queue_dict['runstring'] = QUEUE_DB_PUSH_RECIPE
    queue_dict['is_reference'] = False
    queue_dict['group'] = push_dirname
    queue_dict['state'] = QUEUE_STATE_PENDING
    queue_dict['priority'] = int(priority)
    # Write one pending run entry for the follow-on push group.
    run_path = os.path.join(push_path, QUEUE_RUN_FORMAT.format(priority))
    base.write_yaml(queue_dict, run_path, width=float('inf'))
    return push_dirname


# =============================================================================
# Define queue management functions
# =============================================================================
def setup_output_directories(params: ParamDict) -> Dict[str, str]:
    """
    Create the queue output directories (for batch mode) if they do not
    exist ({QUEUE.PATH}/output/logs, {QUEUE.PATH}/output/errors and
    {QUEUE.PATH}/output/scripts)

    :param params: ParamDict, the parameter dictionary of constants

    :return: dictionary of strings, the absolute paths to the output
             sub-directories (keys: 'logs', 'errors', 'scripts')
    """
    # get the queue path
    queue_path = get_queue_path(params)
    # storage of output directory paths
    out_dirs = dict()
    out_dirs['logs'] = os.path.join(queue_path, QUEUE_LOGS_DIR)
    out_dirs['errors'] = os.path.join(queue_path, QUEUE_ERRORS_DIR)
    out_dirs['scripts'] = os.path.join(queue_path, QUEUE_SCRIPTS_DIR)
    # loop around output directories and create them if they don't exist
    for key in out_dirs:
        if not os.path.exists(out_dirs[key]):
            os.makedirs(out_dirs[key])
    # return the output directory paths
    return out_dirs


def get_task_log_path(queue_path: str, group: str, run_file: str) -> str:
    """
    Get the log file path that captures the output of one queue task

    The path only depends on the queue id so it is the same in every
    queue state (and for run, batch and chain modes)

    :param queue_path: str, the absolute path to the queue directory
    :param group: str, the group directory name
    :param run_file: str, the run yaml file name

    :return: str, the absolute path to the task log file
    """
    for name in (group, run_file):
        invalid = name in ('', '.', '..') or os.path.basename(name) != name
        if invalid or '\x00' in name:
            raise ValueError(name)
    log_name = os.path.splitext(run_file)[0] + '.log'
    return os.path.join(queue_path, QUEUE_TASK_LOGS_DIR, group, log_name)


def get_stats_dir(queue_path: str) -> str:
    """
    Get the task statistics directory ({QUEUE.PATH}/output/stats)

    :param queue_path: str, the absolute path to the queue directory

    :return: str, the absolute path to the stats directory
    """
    return os.path.join(queue_path, QUEUE_STATS_DIR)


def _monitored_command(command: str, queue_path: str, qid: str,
                       shortname: str, recipe: str, mode: str,
                       claim: Optional[str] = None,
                       stream_progress: Optional[bool] = None,
                       stream_plots: Optional[bool] = None) -> str:
    """
    Wrap a batch/chain task command with the task monitor (timing, RAM
    and CPU statistics - see drs_queue_stats)

    :param command: str, the shell command
    :param queue_path: str, the absolute path to the queue directory
    :param qid: str, the queue id "{group}/{run_file}"
    :param shortname: str, the recipe short name
    :param recipe: str, the recipe name
    :param mode: str, 'batch' or 'chain'
    :param claim: Claim identity captured by the worker.
    :param stream_progress: Override progress recording, or env default.
    :param stream_plots: Override plot streaming, or env default.

    :return: str, the wrapped shell command
    """
    # run by path: the monitor only needs the standard library
    margs = [sys.executable, os.path.abspath(drs_queue_stats.__file__),
             '--stats', get_stats_dir(queue_path), '--qid', qid,
             '--shortname', shortname, '--recipe', recipe, '--mode', mode]
    if claim:
        margs.extend(['--claim', claim])
    if stream_progress is not None:
        value = '1' if stream_progress else '0'
        margs.extend(['--stream-progress', value])
    if stream_plots is not None:
        value = '1' if stream_plots else '0'
        margs.extend(['--stream-plots', value])
    margs.extend(['--', 'bash', '-c', command])
    return shlex.join(margs)


def _with_drs_group(command: str, drs_group: Optional[str]) -> str:
    """
    Prefix a shell command so the recipe runs with the given processing
    group (DRS.GROUP), see apero.base.base.DRS_GROUP_ENV

    :param command: str, the shell command
    :param drs_group: str or None, the processing group

    :return: str, the (possibly prefixed) command
    """
    if drs_text.null_text(drs_group, ['', 'None']):
        return command
    return '{0}={1} {2}'.format(apero_base.DRS_GROUP_ENV,
                                shlex.quote(str(drs_group)), command)


def _shell_logged_command(command: str, log_path: str) -> List[str]:
    """
    Build bash lines that run a command, tee its output to a task log
    and store the command exit code in $task_status

    :param command: str, the shell command to run
    :param log_path: str, the task log file path

    :return: list of strings, the bash lines
    """
    log_dir = shlex.quote(os.path.dirname(log_path))
    quoted_log = shlex.quote(log_path)
    lines = ['mkdir -p {0}'.format(log_dir)]
    lines.append('{{ {0} ; }} 2>&1 | tee {1}'.format(command, quoted_log))
    # PIPESTATUS keeps the command exit code (not the tee exit code)
    lines.append('task_status=${PIPESTATUS[0]}')
    # same failure rule as local runs (see _run_task)
    fail_check = ('if [ $task_status -eq 0 ] && grep -qF {0} {1}; then '
                  'task_status=1; fi')
    lines.append(fail_check.format(shlex.quote(QUEUE_FAIL_SIGNATURE),
                                   quoted_log))
    return lines


def get_chain_root(params: ParamDict) -> str:
    """
    Get the root directory used for queue chain output

    Chain scripts are written under PATH.OTHER/batch/chain so they are
    easy to archive and submit manually from shared storage.

    :param params: ParamDict, the parameter dictionary of constants

    :return: str, absolute path to the chain output root
    """
    return os.path.join(str(params['PATH.OTHER']), QUEUE_CHAIN_BASE_DIR)


def get_proc_dir(params: ParamDict) -> str:
    """
    Get the process registry directory (PATH.OTHER/queue_processes)

    :param params: ParamDict, the parameter dictionary of constants

    :return: str, absolute path to the process registry
    """
    return drs_queue_procs.get_proc_dir(str(params['PATH.OTHER']))


def release_running(params: ParamDict, qids: List[str]) -> int:
    """
    Move queue ids that are still running back to pending without
    signalling anything (their process is already gone, e.g. scancel)

    :param params: ParamDict, the parameter dictionary of constants
    :param qids: list of str, queue ids "{group}/{run_file}"

    :return: int, the number of entries moved
    """
    queue_path = get_queue_path(params)
    moved = 0
    # Serialize state changes and ignore malformed identifiers.
    with QueueLock(params):
        for qid in qids:
            if '/' not in str(qid):
                continue
            group, run_file = str(qid).split('/', 1)
            moved += int(move_run_file(queue_path, group, run_file,
                                       QUEUE_RUNNING_DIR,
                                       QUEUE_PENDING_DIR))
    return moved


def find_stale_running(params: ParamDict) -> List[Dict[str, str]]:
    """
    Find running queue entries that nothing is running any more

    An entry is kept (not stale) when a live registered process holds it
    (queue run, Slurm batch/chain job) or its recorded pid is alive. It is
    stale when its pid (on this host) is dead, or it has no pid, is older
    than QUEUE_STALE_GRACE and no Slurm job could be running it. Entries
    that cannot be checked from here (pid on another host) are kept.

    :param params: ParamDict, the parameter dictionary of constants

    :return: list of dict(qid, reason)
    """
    queue_path = get_queue_path(params)
    entries = list_queue_entries(params, states=[QUEUE_RUNNING_DIR])
    if len(entries) == 0:
        return []
    # queue ids held by live registered processes
    records = drs_queue_procs.load_all(get_proc_dir(params))
    jobs = [job for rec in records if not rec.get('finished')
            for job in rec.get('slurm_jobs') or []]
    slurm = drs_queue_procs.slurm_states(jobs)
    covered = set()
    for record in records:
        status = drs_queue_procs.proc_status(record, slurm)
        if status in ['running', 'pending', 'unknown']:
            covered.update(record.get('qids') or [])
    # slurm jobs we did not record (e.g. scripts submitted by hand) could
    #   be running any pid-less entry
    user_jobs = drs_queue_procs.user_slurm_jobs()
    registered = set(job for rec in records
                     for job in rec.get('slurm_jobs') or [])
    unregistered = bool(user_jobs) and len(user_jobs - registered) > 0
    host = socket.gethostname()
    stale = []
    # Check remaining entries by recorded PID, then by age if PID is absent.
    for entry in entries:
        qid = '{0}/{1}'.format(entry['group'], entry['run'])
        if qid in covered:
            continue
        run_dict = _load_run_yaml(entry['path'])
        if run_dict is None:
            continue
        pid = run_dict.get('pid')
        if not drs_text.null_text(pid, ['', 'None']):
            # a pid on another machine cannot be checked from here
            if run_dict.get('pid_host') not in [None, host]:
                continue
            if drs_queue_procs.pid_alive(pid):
                continue
            reason = 'its process (pid {0}) is no longer running'
            stale.append(dict(qid=qid, reason=reason.format(pid)))
            continue
        try:
            age = time.time() - os.path.getmtime(entry['path'])
        except OSError:
            continue
        if age < QUEUE_STALE_GRACE or unregistered:
            continue
        reason = 'no process is running it (claimed {0:.0f} min ago)'
        stale.append(dict(qid=qid, reason=reason.format(age / 60)))
    return stale


def fail_stale_running(params: ParamDict,
                       dry_run: bool = False) -> Dict[str, Any]:
    """
    Move stale running entries (see find_stale_running) to failed and
    note the reason at the end of their task log

    :param params: ParamDict, the parameter dictionary of constants
    :param dry_run: bool, if True only report the stale entries

    :return: dict(success, moved, stale, message)
    """
    stale = find_stale_running(params)
    result = dict(success=True, moved=0, stale=stale, message='')
    if dry_run or len(stale) == 0:
        msg = 'Queue: {0} stale running task(s) found'
        result['message'] = msg.format(len(stale))
        return result
    # Move each confirmed stale entry and append its diagnosis to the log.
    queue_path = get_queue_path(params)
    stamp = time.strftime('%Y-%m-%d %H:%M:%S')
    with QueueLock(params):
        for item in stale:
            group, run_file = item['qid'].split('/', 1)
            moved = move_run_file(queue_path, group, run_file,
                                  QUEUE_RUNNING_DIR, QUEUE_FAILED_DIR)
            if not moved:
                continue
            result['moved'] += 1
            log_path = get_task_log_path(queue_path, group, run_file)
            try:
                os.makedirs(os.path.dirname(log_path), exist_ok=True)
                with open(log_path, 'a') as logfile:
                    logfile.write('\nQUEUE: {0} marked failed - {1}\n'
                                  ''.format(stamp, item['reason']))
            except OSError:
                pass
    msg = 'Queue: Marked {0} stale running task(s) as failed'
    result['message'] = msg.format(result['moved'])
    return result


def stop_process(params: ParamDict, record: Dict[str, Any],
                 cancel: Optional[threading.Event] = None
                 ) -> Dict[str, Any]:
    """
    Stop one registered process (TERM then KILL for local processes,
    scancel for Slurm jobs). Queue tasks it was still running go back to
    pending.

    :param params: ParamDict, the parameter dictionary of constants
    :param record: dict, the process record (drs_queue_procs)
    :param cancel: threading.Event or None, the cancel event of a queue
                   run inside this process (the gui run action)

    :return: dict(success, message)
    """
    proc_dir = get_proc_dir(params)
    jobs = record.get('slurm_jobs') or []
    slurm = drs_queue_procs.slurm_states(jobs)
    status = drs_queue_procs.proc_status(record, slurm)
    label = '{0} ({1})'.format(record.get('label', ''), record['id'])
    if status not in ['running', 'pending', 'unknown']:
        return dict(success=False,
                    message='{0} is not running ({1})'.format(label, status))
    qids = list(record.get('qids') or [])
    # ------------------------------------------------------------------
    # slurm jobs: cancel them then release the tasks they still held
    if len(jobs) > 0:
        if shutil.which('scancel') is None:
            return dict(success=False,
                        message='"scancel" not found on this machine')
        pid = record.get('pid')
        if (record.get('kind') == 'chain' and pid is not None
                and record.get('host') == socket.gethostname()):
            if not _kill_pid(int(pid)):
                return dict(success=False,
                            message='could not stop chain submission '
                                    'process {0}'.format(pid))
        output = subprocess.run(['scancel'] + jobs, capture_output=True,
                                text=True)
        if output.returncode != 0:
            msg = 'scancel failed for {0}: {1}'
            return dict(success=False,
                        message=msg.format(label, output.stderr.strip()))
        moved = release_running(params, qids)
        drs_queue_procs.finish(proc_dir, record['id'], -15, stopped=True)
        msg = 'Cancelled Slurm job(s) {0}; {1} task(s) back to pending'
        return dict(success=True, message=msg.format(', '.join(jobs),
                                                     moved))
    if record.get('kind') == 'chain' and record.get('submitting'):
        if record.get('pid') is not None:
            return dict(success=False,
                        message='chain submission is starting; retry Stop '
                                'after its sbatch job appears')
        drs_queue_procs.finish(proc_dir, record['id'], -15, stopped=True)
        return dict(success=True,
                    message='Chain submission cancelled before sbatch')
    # ------------------------------------------------------------------
    # local processes
    pid = record.get('pid')
    if pid is None or record.get('host') != socket.gethostname():
        msg = '{0} runs on {1} - it cannot be stopped from here'
        return dict(success=False,
                    message=msg.format(label, record.get('host')))
    own = int(pid) == os.getpid()
    if own and record.get('kind') != 'run':
        return dict(success=False, message='refusing to stop this GUI')
    # a queue run: stop starting new tasks, then stop its running tasks
    n_tasks = 0
    if record.get('kind') == 'run':
        if own and cancel is not None:
            cancel.set()
        # Move claimed tasks out of running before terminating the runner.
        queue_path = get_queue_path(params)
        for qid in qids:
            if '/' not in str(qid):
                continue
            group, run_file = str(qid).split('/', 1)
            run_path = os.path.join(queue_path, QUEUE_RUNNING_DIR, group,
                                    run_file)
            if os.path.exists(run_path):
                sargs = [params, queue_path, group, run_file,
                         QUEUE_PENDING_DIR]
                n_tasks += _stop_running_entry(*sargs)[1]
    killed = True if own else _kill_pid(int(pid))
    if not killed:
        return dict(success=False,
                    message='could not stop {0} (pid {1})'.format(label, pid))
    drs_queue_procs.finish(proc_dir, record['id'], -15, stopped=True)
    msg = 'Stopped {0}'.format(label)
    if record.get('kind') == 'run':
        msg += '; {0} task(s) back to pending'.format(n_tasks)
    return dict(success=True, message=msg)


def _get_input_bool(params: ParamDict, key: str,
                    default: Optional[bool] = None) -> Optional[bool]:
    """
    Parse a boolean queue input from params['INPUTS']

    :param params: ParamDict, the parameter dictionary of constants
    :param key: str, the uppercase input key (e.g. 'SUBMIT')
    :param default: bool or None, fallback value when key is unset

    :return: bool or None, parsed value
    """
    # deal with no inputs block
    if 'INPUTS' not in params:
        return default
    # deal with missing key
    if key not in params['INPUTS']:
        return default
    # get the raw value
    value = params['INPUTS'][key]
    # treat null values as unset
    if drs_text.null_text(value, ['', 'None']):
        return default
    # parse all true/false style text values
    return drs_text.true_text(value)


def _resolve_stream_options(params: ParamDict,
                            stream_progress: Optional[bool],
                            stream_plots: Optional[bool]
                            ) -> Tuple[bool, bool]:
    """Resolve explicit stream choices, recipe inputs and env defaults.

    :param params: Queue parameters containing optional STREAM_* inputs.
    :param stream_progress: Explicit progress setting, if supplied.
    :param stream_plots: Explicit plot setting, if supplied.
    :return: Progress and plot settings; plots require progress recording.
    """
    if stream_progress is None:
        stream_progress = _get_input_bool(params, 'STREAM_PROGRESS')
    if stream_plots is None:
        stream_plots = _get_input_bool(params, 'STREAM_PLOTS')
    if stream_progress is None:
        stream_progress = os.environ.get('APERO_QUEUE_PROGRESS') == '1'
    if stream_plots is None:
        stream_plots = os.environ.get('APERO_QUEUE_PLOTS') == '1'
    stream_progress = bool(stream_progress or stream_plots)
    return stream_progress, bool(stream_plots)


def sanitize_template_name(name: Optional[str]) -> str:
    """
    Normalize a batch template name for use as a file name

    Blank/None falls back to the default template name. Only
    alphanumeric characters, dashes and underscores are kept (anything
    else, e.g. path separators, is replaced with an underscore) so the
    name is always safe to use as a file name.

    :param name: str or None, the requested template name

    :return: str, the sanitized template name
    """
    # fall back to the default name for blank/None input
    if drs_text.null_text(name, ['', 'None']):
        return QUEUE_DEFAULT_TEMPLATE
    # keep only safe characters
    safe_chars = [char if (char.isalnum() or char in '-_') else '_'
                 for char in str(name).strip()]
    safe_name = ''.join(safe_chars)
    # deal with a name that sanitizes down to nothing
    if len(safe_name) == 0:
        return QUEUE_DEFAULT_TEMPLATE
    return safe_name


def get_template_dir(params: ParamDict) -> str:
    """
    Get the directory that holds the named batch templates

    :param params: ParamDict, the parameter dictionary of constants

    :return: str, the absolute path to the batch template directory
    """
    return os.path.join(get_queue_path(params), QUEUE_BATCH_TEMPLATE_DIR)


def get_template_path(params: ParamDict, name: Optional[str] = None) -> str:
    """
    Get the absolute path to a named batch template file

    :param params: ParamDict, the parameter dictionary of constants
    :param name: str or None, the template name (default template used
                if None/blank)

    :return: str, the absolute path to the template yaml file
    """
    safe_name = sanitize_template_name(name)
    return os.path.join(get_template_dir(params), safe_name + '.yaml')


def list_templates(params: ParamDict) -> List[str]:
    """
    List the names of all saved batch templates (sorted alphabetically)

    Also picks up the legacy single template file
    ({QUEUE.PATH}/batch_template.yaml) as the default template, for
    queues created before named templates were supported.

    :param params: ParamDict, the parameter dictionary of constants

    :return: list of strings, the available template names
    """
    names = set()
    # legacy single-template file counts as the default template
    legacy_path = os.path.join(get_queue_path(params), QUEUE_BATCH_TEMPLATE)
    if os.path.exists(legacy_path):
        names.add(QUEUE_DEFAULT_TEMPLATE)
    # named templates directory
    template_dir = get_template_dir(params)
    if os.path.exists(template_dir):
        for filename in os.listdir(template_dir):
            if filename.endswith('.yaml'):
                names.add(filename[:-len('.yaml')])
    return sorted(names)


def load_template(params: ParamDict,
                  name: Optional[str] = None) -> Dict[str, Any]:
    """
    Load a named batch template (falling back to the legacy single
    template file, then to the built-in defaults)

    :param params: ParamDict, the parameter dictionary of constants
    :param name: str or None, the template name (default template used
                if None/blank)

    :return: dictionary, the batch template values
    """
    safe_name = sanitize_template_name(name)
    template_path = get_template_path(params, safe_name)
    # prefer the named template file
    if os.path.exists(template_path):
        return base.load_yaml(template_path,
                              default=dict(QUEUE_BATCH_DEFAULTS))
    # fall back to the legacy single template file for the default name
    legacy_path = os.path.join(get_queue_path(params), QUEUE_BATCH_TEMPLATE)
    if safe_name == QUEUE_DEFAULT_TEMPLATE and os.path.exists(legacy_path):
        return base.load_yaml(legacy_path, default=dict(QUEUE_BATCH_DEFAULTS))
    # nothing saved yet - use the built-in defaults
    return dict(QUEUE_BATCH_DEFAULTS)


def save_template(params: ParamDict, template: Dict[str, Any],
                  name: Optional[str] = None) -> str:
    """
    Save a batch template under a given name

    :param params: ParamDict, the parameter dictionary of constants
    :param template: dictionary, the batch template values to save
    :param name: str or None, the template name (default template used
                if None/blank)

    :return: str, the absolute path the template was saved to
    """
    template_dir = get_template_dir(params)
    if not os.path.exists(template_dir):
        os.makedirs(template_dir)
    template_path = get_template_path(params, name)
    base.write_yaml(template, template_path, width=float('inf'))
    return template_path


def load_queue_settings(params: ParamDict) -> Dict[str, Any]:
    """
    Load the queue execution settings (defaults if never saved)

    :param params: ParamDict, the parameter dictionary of constants

    :return: dict(slurm_only=bool, slurm_template=str)
    """
    path = os.path.join(get_queue_path(params), QUEUE_SETTINGS_FILE)
    settings = dict(QUEUE_SETTINGS_DEFAULTS)
    if os.path.exists(path):
        stored = base.load_yaml(path, default=dict())
        if isinstance(stored, dict):
            settings.update(stored)
    settings['slurm_only'] = drs_text.true_text(settings['slurm_only'])
    settings['slurm_template'] = sanitize_template_name(
        settings['slurm_template'])
    return settings


def save_queue_settings(params: ParamDict, slurm_only: bool,
                        slurm_template: Optional[str]) -> Dict[str, Any]:
    """
    Save the queue execution settings

    :param params: ParamDict, the parameter dictionary of constants
    :param slurm_only: bool, run every APERO job through Slurm
    :param slurm_template: str or None, batch template for Slurm jobs

    :return: dict, the saved settings
    """
    settings = dict(slurm_only=bool(slurm_only),
                    slurm_template=sanitize_template_name(slurm_template))
    os.makedirs(get_queue_path(params), exist_ok=True)
    path = os.path.join(get_queue_path(params), QUEUE_SETTINGS_FILE)
    base.write_yaml(settings, path)
    return settings


def local_runs_blocked(params: ParamDict) -> bool:
    """
    Whether queue tasks may not run on this machine (slurm-only queue and
    we are not inside a Slurm job, e.g. on a login node)

    :param params: ParamDict, the parameter dictionary of constants

    :return: bool, True if local runs are refused
    """
    if 'SLURM_JOB_ID' in os.environ:
        return False
    return load_queue_settings(params)['slurm_only']


def write_single_job_script(script_path: str, template: Dict[str, Any],
                            job_name: str, command: str, log_path: str,
                            rc_path: str) -> None:
    """
    Write an sbatch script running one shell command (e.g. apero_reset or
    apero_processing for a slurm-only queue)

    :param script_path: str, the script path to write
    :param template: dict, the batch template (header + activation)
    :param job_name: str, the Slurm job name
    :param command: str, the shell command to run
    :param log_path: str, the job output file (stdout and stderr)
    :param rc_path: str, file the command exit code is written to

    :return: None
    """
    template = dict(QUEUE_BATCH_DEFAULTS, **template)
    lines = ['#!/bin/bash']
    lines.append('#SBATCH --time={0}'.format(template['time']))
    lines.append('#SBATCH --nodes={0}'.format(template['nodes']))
    lines.append('#SBATCH --cpus-per-task={0}'
                 ''.format(template['cpus_per_task']))
    lines.append('#SBATCH --mem={0}'.format(template['mem']))
    if len(str(template['account'])) > 0:
        lines.append('#SBATCH --account={0}'.format(template['account']))
    lines.append('#SBATCH --job-name={0}'.format(job_name))
    lines.append('#SBATCH --output={0}'.format(log_path))
    if len(str(template['mail_user'])) > 0:
        lines.append('#SBATCH --mail-user={0}'
                     ''.format(template['mail_user']))
        lines.append('#SBATCH --mail-type={0}'
                     ''.format(template['mail_type']))
    lines.append('')
    lines.append('echo "RUNNING: activation scripts"')
    for act_line in template['activation']:
        lines.append('echo "{0}"'.format(act_line.replace('"', '\\"')))
        lines.append(act_line)
    lines.append('')
    lines.append('export PYTHONUNBUFFERED=1')
    # apero_reset refuses to run inside a directory it would reset
    lines.append('cd "$HOME"')
    lines.append(command)
    lines.append('status=$?')
    # the job vanishes from squeue when done - this keeps its exit code
    lines.append('echo "$status" > {0}'.format(shlex.quote(rc_path)))
    lines.append('exit $status')
    with open(script_path, 'w') as sfile:
        sfile.write('\n'.join(lines) + '\n')
    os.chmod(script_path, 0o755)


def _listdir(path: str) -> List[str]:
    """
    List a directory, returning nothing if it has just been removed

    Group directories are deleted as soon as their last task is moved, so
    a running queue can remove a directory between isdir and listdir

    :param path: str, the directory to list

    :return: list of strings, the directory contents
    """
    try:
        return os.listdir(path)
    except (FileNotFoundError, NotADirectoryError):
        return []


def list_queue_entries(params: ParamDict,
                       states: Optional[List[str]] = None
                       ) -> List[Dict[str, str]]:
    """
    List all queue entries (run yaml files) across the queue state
    directories

    Note: this only lists files (it does not read the yaml contents) so
    it stays fast even for very large queues (600K+ entries)

    :param params: ParamDict, the parameter dictionary of constants
    :param states: list of strings or None, only list entries in these
                   states (None means all states)

    :return: list of dictionaries with keys 'state', 'group', 'run' and
             'path', sorted by group name then run file name
    """
    # deal with no states given (use all states)
    if states is None:
        states = list(QUEUE_SUB_DIRS)
    # get the queue path
    queue_path = get_queue_path(params)
    # storage for entries
    entries = []
    # loop around requested states
    for state in states:
        # construct the state directory path
        state_path = os.path.join(queue_path, state)
        # skip states that do not exist yet
        if not os.path.isdir(state_path):
            continue
        # loop around group directories in this state
        for group in sorted(_listdir(state_path)):
            # construct the group directory path
            group_path = os.path.join(state_path, group)
            # skip non-directories and non-queue-group directories
            if not os.path.isdir(group_path):
                continue
            if not group.startswith('APERO-QUEUE-GROUP-'):
                continue
            # loop around run yaml files in this group
            for run_file in sorted(_listdir(group_path)):
                # skip non-run files
                if not run_file.startswith('APERO-QUEUE-RUN-'):
                    continue
                if not run_file.endswith('.yaml'):
                    continue
                # add the entry to storage
                entry = dict()
                entry['state'] = state
                entry['group'] = group
                entry['run'] = run_file
                entry['path'] = os.path.join(group_path, run_file)
                entries.append(entry)
    # sort entries by group name then run file name (execution order)
    entries.sort(key=lambda ent: (ent['group'], ent['run']))
    # return the entries
    return entries


NextGroupReturn = Tuple[Optional[str], List[str], List[str]]


def _blocking_failure(params: ParamDict) -> Optional[Dict[str, str]]:
    """Find a failed task whose policy blocks further queue execution.

    :param params: Queue profile parameters.
    :return: Failed entry or None when failures allow continuation.
    """
    # Inspect failures in queue order and return the first blocking one.
    entries = list_queue_entries(params, states=[QUEUE_FAILED_DIR])
    # forget cached policies of entries that are no longer failed
    paths = set(entry['path'] for entry in entries)
    for path in list(_FAILED_POLICY_CACHE):
        if path not in paths:
            del _FAILED_POLICY_CACHE[path]
    for entry in entries:
        # only (re)read entries that are new or changed since last call
        try:
            fstat = os.stat(entry['path'])
        except OSError:
            continue
        cached = _FAILED_POLICY_CACHE.get(entry['path'])
        key = (fstat.st_mtime, fstat.st_size)
        if cached is not None and cached[:2] == key:
            stops = cached[2]
        else:
            task = _load_run_yaml(entry['path'])
            stops = task is not None and _stops_on_failure(task)
            _FAILED_POLICY_CACHE[entry['path']] = key + (stops,)
        if stops:
            return entry
    return None


def _stops_on_failure(task: Dict[str, Any]) -> bool:
    """Check the persisted processing and reference failure policy.

    :param task: Queue task metadata.
    :return: Whether a task failure must prevent further execution.
    """
    stop = drs_text.true_text(task.get('STOP_AT_EXCEPTION', False))
    reference = drs_text.true_text(task.get('is_reference', False))
    return stop or reference


def get_next_group(params: ParamDict) -> NextGroupReturn:
    """
    Get the next (i.e. earliest unfinished) group in the queue

    A group is unfinished if it has entries in the pending or running
    directories. The next group is the alphabetically first unfinished
    group (group directory names sort in chronological order).

    :param params: ParamDict, the parameter dictionary of constants

    :return: tuple, 1. the group directory name (or None if the queue is
             empty), 2. list of pending run file names in that group,
             3. list of running run file names in that group
    """
    # list the pending and running entries only
    states = [QUEUE_PENDING_DIR, QUEUE_RUNNING_DIR]
    entries = list_queue_entries(params, states=states)
    # deal with an empty queue
    if len(entries) == 0:
        return None, [], []
    # the next group is the first group in the sorted entries
    group = entries[0]['group']
    # collect the pending and running run files for this group
    pending_runs, running_runs = [], []
    for entry in entries:
        # skip entries not in this group
        if entry['group'] != group:
            continue
        # sort into pending and running
        if entry['state'] == QUEUE_PENDING_DIR:
            pending_runs.append(entry['run'])
        else:
            running_runs.append(entry['run'])
    # sort the run file names (priority order)
    pending_runs.sort()
    running_runs.sort()
    # A blocking failure pauses the queue even when later groups are pending.
    failure = _blocking_failure(params)
    if failure is not None:
        return failure['group'], [], []
    # return the group and its pending/running run files
    return group, pending_runs, running_runs


def get_group_start_path(queue_path: str, group: str) -> str:
    """
    Get the marker file whose modification time is the group start time

    :param queue_path: str, the absolute path to the queue directory
    :param group: str, the group directory name

    :return: str, the absolute path to the group start marker
    """
    return os.path.join(queue_path, QUEUE_GROUP_START_DIR, group)


def mark_group_started(queue_path: str, group: str) -> None:
    """
    Record the first claim of a group (later claims keep the first time)

    :param queue_path: str, the absolute path to the queue directory
    :param group: str, the group directory name

    :return: None
    """
    path = get_group_start_path(queue_path, group)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'x', encoding='utf-8') as stream:
            stream.write('{0:.3f}\n'.format(time.time()))
    except (OSError, UnicodeError):
        pass


def remove_group_starts(queue_path: str, groups: List[str]) -> None:
    """
    Remove the start markers of groups that no longer have queue entries

    :param queue_path: str, the absolute path to the queue directory
    :param groups: list of strings, the candidate group directory names

    :return: None
    """
    for group in set(groups):
        exists = any(os.path.isdir(os.path.join(queue_path, state, group))
                     for state in QUEUE_SUB_DIRS)
        if exists:
            continue
        try:
            os.remove(get_group_start_path(queue_path, group))
        except OSError:
            pass


def move_run_file(queue_path: str, group: str, run_file: str,
                  from_state: str, to_state: str) -> bool:
    """
    Move a run yaml file from one queue state directory to another (and
    update the "state" entry inside the yaml file)

    Callers coordinating queue state must hold the queue lock.

    :param queue_path: str, the absolute path to the queue directory
    :param group: str, the group directory name
    :param run_file: str, the run yaml file name
    :param from_state: str, the state directory to move from
    :param to_state: str, the state directory to move to

    :return: bool, True if the move was successful
    """
    # construct source and destination paths
    src_dir = os.path.join(queue_path, from_state, group)
    dst_dir = os.path.join(queue_path, to_state, group)
    src_path = os.path.join(src_dir, run_file)
    dst_path = os.path.join(dst_dir, run_file)
    # deal with the source file not existing
    if not os.path.exists(src_path):
        return False
    # make the destination group directory if it doesn't exist
    if not os.path.exists(dst_dir):
        os.makedirs(dst_dir, exist_ok=True)
    try:
        record = base.load_yaml(src_path)
    except Exception:
        record = None
    new_claim = from_state == QUEUE_PENDING_DIR
    new_claim = new_claim and to_state == QUEUE_RUNNING_DIR
    if isinstance(record, dict):
        record['state'] = to_state
        if new_claim:
            record['queue_started'] = time.time()
            record.pop('queue_finished', None)
            record['progress_claim'] = uuid.uuid4().hex
            record.pop('progress_reservation', None)
            record.pop('progress_started', None)
            qid = group + '/' + run_file
            drs_queue_stats.prepare_claim(queue_path, qid,
                                          record['progress_claim'])
        if to_state != QUEUE_RUNNING_DIR:
            if to_state in [QUEUE_COMPLETE_DIR, QUEUE_FAILED_DIR]:
                record['queue_finished'] = time.time()
            elif to_state == QUEUE_PENDING_DIR:
                record.pop('queue_started', None)
                record.pop('queue_finished', None)
            for key in ('pid', 'pid_host', 'progress_reservation',
                        'progress_started'):
                record.pop(key, None)
        temporary = os.path.join(dst_dir, '.' + uuid.uuid4().hex + '.tmp')
        base.write_yaml(record, temporary, width=float('inf'))
        os.replace(temporary, dst_path)
    else:
        with open(src_path, 'r') as rfile:
            _write_lines_atomic(dst_path, rfile.readlines())
    if new_claim:
        mark_group_started(queue_path, group)
        qid = group + '/' + run_file
        task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
        pointer = os.path.join(queue_path, 'output', 'progress', task_hash,
                               'current.json')
        try:
            os.unlink(pointer)
        except OSError:
            pass
    # remove the source file
    os.remove(src_path)
    # remove the source group directory if it is now empty
    try:
        if len(os.listdir(src_dir)) == 0:
            os.rmdir(src_dir)
    except OSError:
        pass
    # move was successful
    return True


def _write_lines_atomic(path: str, lines: List[str]) -> None:
    """
    Write a text file so readers only ever see the old or the new content

    :param path: str, the file to write
    :param lines: list of strings, the lines to write

    :return: None
    """
    # leading dot keeps the temporary file out of list_queue_entries
    tmp_name = '.{0}.tmp{1}'.format(os.path.basename(path), uuid.uuid4().hex)
    tmp_path = os.path.join(os.path.dirname(path), tmp_name)
    with open(tmp_path, 'w') as wfile:
        wfile.writelines(lines)
    os.replace(tmp_path, path)


def _load_run_yaml(run_path: str) -> Optional[Dict[str, Any]]:
    """
    Load a queue run yaml file, retrying briefly if it is empty or being
    written by another process

    :param run_path: str, the run yaml file path

    :return: dict or None, the run dictionary (None if it stays unreadable
             or has no runstring)
    """
    # Retry briefly because claims and state moves can expose a partial file.
    for _ in range(5):
        try:
            run_dict = base.load_yaml(run_path)
        except Exception:
            run_dict = None
        if isinstance(run_dict, dict) and 'runstring' in run_dict:
            return run_dict
        time.sleep(0.2)
    return None


def get_queue_cores(params: ParamDict) -> int:
    """
    Get the number of cores to use for the queue (same rules as
    drs_processing.process_run_list via drs_utils.get_cores)

    :param params: ParamDict, the parameter dictionary of constants

    :return: int, the number of cores to use
    """
    # use the same core logic as processing (note get_cores lives in
    #   drs_utils so drs_queue does not need drs_processing here)
    return drs_utils.get_cores(params)


def get_queue_mpmode(params: ParamDict) -> str:
    """
    Get the multiprocessing mode for the queue - from the --mpmode command
    line argument if set, otherwise from the TOOLS.REPROCESS.MP_TYPE
    constant (same default as drs_processing.process_run_list)

    :param params: ParamDict, the parameter dictionary of constants

    :return: str, the multiprocessing mode ('process', 'pool' or 'linear')
    """
    # default to the same constant used by process_run_list
    mpmode = str(params['TOOLS.REPROCESS.MP_TYPE']).lower()
    # command line input overrides the constant
    if 'INPUTS' in params:
        if 'MPMODE' in params['INPUTS']:
            value = params['INPUTS']['MPMODE']
            if not drs_text.null_text(value, ['', 'None']):
                mpmode = str(value).lower()
    # unknown modes fall back to linear (same as process_run_list)
    if mpmode not in QUEUE_MP_MODES:
        mpmode = 'linear'
    # return the multiprocessing mode
    return mpmode


def _parse_task_limit(value: Any, default: int) -> Optional[int]:
    """
    Parse the requested queue task limit

    The special value "all" means no limit and returns None.

    :param value: Any, user value from cli/gui
    :param default: int, default value when input is unset/invalid

    :return: int or None, the parsed task limit
    """
    # null/empty values fall back to default
    if drs_text.null_text(value, ['', 'None']):
        return default
    # normalize text value for special handling
    text_value = str(value).strip().lower()
    # all means run without an explicit limit
    if text_value == 'all':
        return None
    # parse integers and enforce minimum one
    try:
        return max(1, int(text_value))
    except (TypeError, ValueError):
        return default


def get_queue_task_limit(params: ParamDict, cores: int) -> Optional[int]:
    """
    Get the maximum number of tasks to run in one queue command

    Default behaviour is one queue cycle (up to cores tasks). The
    --ntasks value can request a larger total, or "all".

    :param params: ParamDict, the parameter dictionary of constants
    :param cores: int, number of tasks that can run at once

    :return: int or None, task limit (None means all)
    """
    # default keeps previous one-cycle behaviour
    limit = cores
    # override from command line input when present
    if 'INPUTS' in params and 'NTASKS' in params['INPUTS']:
        limit = _parse_task_limit(params['INPUTS']['NTASKS'], cores)
    # return the parsed limit
    return limit


# =============================================================================
# Define queue mode functions
# =============================================================================
ClaimReturn = Tuple[Dict[str, Any], Optional[str], List[Dict[str, Any]],
                    Dict[str, Optional[str]]]


def _claim_tasks(params: ParamDict, queue_path: str, n_claim: int,
                 progress: Optional[Callable[[str], None]] = None,
                 qid: Optional[str] = None,
                 stream_progress: Optional[bool] = None,
                 stream_plots: Optional[bool] = None,
                 check_stale: bool = True,
                 log_wait: bool = True) -> ClaimReturn:
    """
    Claim up to n_claim pending tasks of the next unfinished group

    The claimed run files are moved from pending to running inside the
    queue lock (so parallel apero_queues do not claim the same tasks) and
    converted into task dictionaries for _run_task. A group with tasks
    still running but none pending claims nothing (the next group must not
    start until the current group is finished).

    :param params: ParamDict, the parameter dictionary of constants
    :param queue_path: str, absolute path to queue directory
    :param n_claim: int, maximum number of tasks to claim
    :param progress: callable or None, receives short progress messages
    :param qid: Pending queue ID to claim instead of the next tasks.
    :param stream_progress: Override progress recording for these tasks.
    :param stream_plots: Override plot streaming for these tasks.
    :param check_stale: bool, if True fail stale running entries first
    :param log_wait: bool, if True log when the group is still running

    :return: tuple, 1. summary dictionary (group, n_failed, message),
             2. the group claimed from (or None), 3. list of task
             dictionaries to run, 4. dictionary of run file to progress
             claim token
    """
    # storage for the summary (returned - used by the gui/flask)
    summary = dict(group=None, n_run=0, n_complete=0, n_failed=0,
                   message='')
    # -------------------------------------------------------------------------
    # stale running tasks would block their group forever
    if check_stale:
        stale = fail_stale_running(params)
        if stale['moved'] > 0:
            WLOG(params, 'warning', stale['message'], sublevel=2)
            _progress(progress, stale['message'])
    # -------------------------------------------------------------------------
    # claim tasks inside the queue lock (so parallel apero_queues do not
    #   claim the same tasks)
    with QueueLock(params):
        if _chain_is_active(params):
            summary['message'] = textentry('10-513-00013')
            _progress(progress, summary['message'])
            return summary, None, [], dict()
        failure = _blocking_failure(params)
        if failure is not None:
            summary['group'] = failure['group']
            summary['message'] = textentry(
                '10-513-00007', args=[failure['run'], failure['group']])
            _progress(progress, summary['message'])
            return summary, None, [], dict()
        # get the next unfinished group
        group, pending_runs, running_runs = get_next_group(params)
        if qid is not None:
            entries = list_queue_entries(params, states=[QUEUE_PENDING_DIR])
            selected = next((entry for entry in entries if
                             entry['group'] + '/' + entry['run'] == qid), None)
            if selected is None:
                summary['message'] = textentry('40-513-00048', args=[qid])
                _progress(progress, summary['message'])
                return summary, None, [], dict()
            group = selected['group']
            pending_runs, running_runs = [selected['run']], []
        # deal with an empty queue
        if group is None:
            summary['message'] = 'Nothing to run (queue is empty)'
            wargs = [summary['message']]
            # log: Queue: {0}
            WLOG(params, '', textentry('40-513-00001', args=wargs))
            _progress(progress, summary['message'])
            return summary, None, [], dict()
        # store the group in the summary
        summary['group'] = group
        # deal with the group having no pending tasks (but still running)
        #   we must NOT start the next group until this group is finished
        if len(pending_runs) == 0:
            wmsg = ('Group "{0}" has {1} task(s) still running - '
                    'waiting for group to finish (not starting next '
                    'group)')
            summary['message'] = wmsg.format(group, len(running_runs))
            if log_wait:
                wargs = [summary['message']]
                # warning: Queue: {0}
                WLOG(params, 'warning',
                     textentry('10-513-00002', args=wargs), sublevel=2)
                _progress(progress, summary['message'])
            return summary, group, [], dict()
        # take the next N pending tasks (up to the end of the group)
        claimed_runs = pending_runs[:n_claim]
        # move the claimed tasks from pending to running
        claims = dict()
        run_records = dict()
        for run_file in claimed_runs:
            move_run_file(queue_path, group, run_file,
                          QUEUE_PENDING_DIR, QUEUE_RUNNING_DIR)
            run_path = os.path.join(queue_path, QUEUE_RUNNING_DIR, group,
                                    run_file)
            run_dict = _load_run_yaml(run_path)
            if run_dict is not None:
                claims[run_file] = run_dict.get('progress_claim')
                run_records[run_file] = run_dict
            else:
                move_run_file(queue_path, group, run_file,
                              QUEUE_RUNNING_DIR, QUEUE_FAILED_DIR)
    # build the task list (from the claimed yaml records)
    tasks = []
    for run_file in claimed_runs:
        # construct the running yaml path
        run_path = os.path.join(queue_path, QUEUE_RUNNING_DIR, group,
                                run_file)
        # get the yaml record read while claiming
        run_dict = run_records.get(run_file)
        # an unreadable entry cannot be run - fail it rather than the run
        if run_dict is None:
            wargs = [group, run_file]
            # warning: Queue: {0}/{1} has an empty or invalid yaml file - moved
            #     to failed (it must be re-queued with apero_processing)
            WLOG(params, 'warning', textentry('10-513-00009', args=wargs),
                 sublevel=2)
            _progress(progress, 'FAILED {0} (unreadable queue file)'.format(
                _task_label(run_file)))
            summary['n_failed'] += 1
            continue
        # construct the task dictionary (group, run file, runstring, ...)
        task = dict()
        task['group'] = group
        task['run_file'] = run_file
        task['run_path'] = run_path
        task['log_path'] = get_task_log_path(queue_path, group, run_file)
        task['runstring'] = str(run_dict['runstring'])
        task['drs_group'] = run_dict.get('drs_group')
        task['shortname'] = str(run_dict.get('shortname', ''))
        task['STOP_AT_EXCEPTION'] = str(_stops_on_failure(run_dict))
        task['recipe'] = str(run_dict.get('recipe', ''))
        task['stats_dir'] = get_stats_dir(queue_path)
        task['queue_path'] = queue_path
        task['progress_claim'] = claims.get(run_file)
        task['stream_progress'] = stream_progress
        task['stream_plots'] = stream_plots
        tasks.append(task)
    # return the summary, group, tasks and claim tokens
    return summary, group, tasks, claims


def _finish_task(params: ParamDict, queue_path: str, group: str,
                 run_file: str, success: bool,
                 claim: Optional[str]) -> bool:
    """
    Move a finished task from running to complete or failed

    A task whose running yaml no longer carries our claim token was moved
    by a stop action and is left as is.

    :param params: ParamDict, the parameter dictionary of constants
    :param queue_path: str, absolute path to queue directory
    :param group: str, the group directory name
    :param run_file: str, the run yaml file name
    :param success: bool, True if the task succeeded
    :param claim: str or None, the progress claim token of this runner

    :return: bool, True if the task was moved (False if it was stopped)
    """
    # work out the destination state
    if success:
        to_state = QUEUE_COMPLETE_DIR
    else:
        to_state = QUEUE_FAILED_DIR
    # a stop action already moved this task out of running
    with QueueLock(params):
        run_path = os.path.join(queue_path, QUEUE_RUNNING_DIR, group,
                                run_file)
        run_dict = _load_run_yaml(run_path)
        owned = False
        if claim is not None and run_dict is not None:
            owned = run_dict.get('progress_claim') == claim
        if owned:
            moved = move_run_file(queue_path, group, run_file,
                                  QUEUE_RUNNING_DIR, to_state)
        else:
            moved = False
    if not moved:
        wargs = [group, run_file]
        # log: Queue: {0}/{1} was stopped (left as is)
        WLOG(params, '', textentry('40-513-00036', args=wargs))
        return False
    # log the result
    wargs = [group, run_file, to_state]
    # log: Queue: {0}/{1} --> {2}
    WLOG(params, '', textentry('40-513-00039', args=wargs))
    return True


def _queue_run_once(params: ParamDict, queue_path: str, cores: int,
                    mpmode: str,
                    progress: Optional[Callable[[str], None]] = None,
                    cancel: Optional[threading.Event] = None,
                    on_claim: Optional[Callable[[List[str]], None]] = None,
                    qid: Optional[str] = None,
                    stream_progress: Optional[bool] = None,
                    stream_plots: Optional[bool] = None
                    ) -> Dict[str, Any]:
    """
    Run one queue claim/execute cycle

    :param params: ParamDict, the parameter dictionary of constants
    :param queue_path: str, absolute path to queue directory
    :param cores: int, maximum number of tasks to claim this cycle
    :param mpmode: str, multiprocessing mode
    :param progress: callable or None, receives short progress messages
                     (e.g. the gui activity log)
    :param cancel: threading.Event or None, when set no further tasks are
                   started
    :param on_claim: callable or None, receives the queue ids claimed in
                     this cycle (e.g. the process registry)
    :param qid: Pending queue ID to run instead of selecting the next task.
    :param stream_progress: Override progress recording for these tasks.
    :param stream_plots: Override plot streaming for these tasks.

    :return: dictionary, summary for this cycle
    """
    # make sure the queue directories exist
    setup_queue_directories(params)
    # get the queue path
    queue_path = get_queue_path(params)
    # get the number of cores and the multiprocessing mode (unless
    #   explicitly overridden e.g. by the gui)
    if cores is None:
        cores = get_queue_cores(params)
    if mpmode is None:
        mpmode = get_queue_mpmode(params)
    # -------------------------------------------------------------------------
    # claim up to cores tasks from the next unfinished group
    claim_kwargs = dict(progress=progress, qid=qid,
                        stream_progress=stream_progress,
                        stream_plots=stream_plots)
    outs = _claim_tasks(params, queue_path, cores, **claim_kwargs)
    summary, group, tasks, claims = outs
    # nothing claimed (empty queue, blocked or waiting for the group)
    if len(tasks) == 0 and summary['n_failed'] == 0:
        return summary
    claimed_runs = list(claims) + [None] * summary['n_failed']
    # Register claims after releasing the queue lock to avoid callback work
    # extending the critical section.
    if on_claim is not None:
        on_claim(['{0}/{1}'.format(group, task['run_file'])
                  for task in tasks])
    # -------------------------------------------------------------------------
    # log progress: running N tasks from group
    msg = 'Running {0} task(s) from group "{1}" [mpmode={2}]'
    wargs = [msg.format(len(claimed_runs), group, mpmode)]
    # log: Queue: {0}
    WLOG(params, 'info', textentry('40-513-00001', args=wargs))
    _progress(progress, msg.format(len(claimed_runs), group, mpmode))
    # -------------------------------------------------------------------------
    # execute the tasks (linear or multiprocess based on mpmode)
    results = _execute_tasks(params, tasks, cores, mpmode,
                             progress=progress, cancel=cancel)
    # -------------------------------------------------------------------------
    # move tasks from running to complete/failed based on results
    n_stopped = 0
    stopped = set()
    for run_file in results:
        moved = _finish_task(params, queue_path, group, run_file,
                             results[run_file], claims.get(run_file))
        if not moved:
            n_stopped += 1
            stopped.add(run_file)
    # -------------------------------------------------------------------------
    # summarize
    summary['n_stopped'] = n_stopped
    n_ok = sum(1 for run_file in results
               if results[run_file] and run_file not in stopped)
    n_bad = len(results) - n_ok - n_stopped + summary['n_failed']
    n_total = len(results) + summary['n_failed']
    msg = 'Finished {0} task(s): {1} complete, {2} failed'
    summary['n_run'] = n_total
    summary['n_complete'] = n_ok
    summary['n_failed'] = n_bad
    summary['message'] = msg.format(n_total, n_ok, n_bad)
    if n_stopped > 0:
        summary['message'] += ', {0} stopped'.format(n_stopped)
    wargs = [summary['message']]
    # log: Queue: {0}
    WLOG(params, 'info', textentry('40-513-00001', args=wargs))
    _progress(progress, 'Cycle done: {0}'.format(summary['message']))
    # return the summary (used by the gui/flask)
    return summary


def _queue_run_rolling(params: ParamDict, cores: int,
                       limit: Optional[int] = None,
                       progress: Optional[Callable[[str], None]] = None,
                       cancel: Optional[threading.Event] = None,
                       on_claim: Optional[Callable[[List[str]], None]] = None,
                       stream_progress: Optional[bool] = None,
                       stream_plots: Optional[bool] = None
                       ) -> Dict[str, Any]:
    """
    Run queue tasks keeping up to cores tasks running at all times

    Unlike the claim/execute cycles a free slot is refilled as soon as a
    task finishes (a cycle waits for its slowest task before claiming
    more). Group ordering is kept: tasks from the next group are only
    claimed once every task of the current group has finished. Each task
    runs in its own process (as in "process" mpmode).

    :param params: ParamDict, the parameter dictionary of constants
    :param cores: int, the maximum number of tasks running at once
    :param limit: int or None, total number of tasks to run (None = all)
    :param progress: callable or None, receives short progress messages
    :param cancel: threading.Event or None, when set no further tasks are
                   started (running tasks are allowed to finish)
    :param on_claim: callable or None, receives the queue ids currently
                     held by this runner (e.g. the process registry)
    :param stream_progress: Override progress recording for these tasks.
    :param stream_plots: Override plot streaming for these tasks.

    :return: dictionary, combined summary of the queue run
    """
    # deferred imports (only needed for parallel modes)
    from multiprocessing import Manager, Process
    from multiprocessing import connection as mp_connection
    # make sure the queue directories exist
    setup_queue_directories(params)
    # get the queue path
    queue_path = get_queue_path(params)
    # combined summary for the whole run
    summary = dict(group=None, n_run=0, n_complete=0, n_failed=0,
                   n_stopped=0, message='')
    # shared storage for the process results (one manager per run)
    manager = Manager()
    shared = manager.list()

    # small wrapper to push results into the shared list
    def _process_target(_task: Dict[str, Any], _shared: Any) -> None:
        """Run one task in a child process and store its result."""
        _shared.append(_run_task(_task))

    # running tasks: run file -> dict(proc, task, claim, start)
    in_flight = dict()
    # whether a claim attempt could start new work (first loop, or after
    #   a task finished and freed a slot)
    try_claim = True
    # whether no more tasks may be started (cancel, stop or empty queue)
    no_more = False
    # time of the last stale running check (rate limited)
    last_stale = 0.0
    try:
        while True:
            # -----------------------------------------------------------------
            # collect finished tasks: note which processes have exited
            #   first - a result is appended before its process exits so
            #   the drain below includes every exited process' result
            exited = [run_file for run_file, item in in_flight.items()
                      if not item['proc'].is_alive()]
            # drain the shared results (children only ever append)
            n_shared = len(shared)
            outputs = list(shared[:n_shared])
            del shared[:n_shared]
            reported = set(output[0] for output in outputs)
            # a process that exited without a result (e.g. killed) fails
            for run_file in exited:
                if run_file not in reported:
                    outputs.append((run_file, False, ''))
            for run_file, success, tail in outputs:
                item = in_flight.pop(run_file, None)
                if item is None:
                    continue
                item['proc'].join()
                task = item['task']
                label = _task_label(run_file, task['shortname'])
                duration = time.time() - item['start']
                moved = _finish_task(params, queue_path, task['group'],
                                     run_file, success, item['claim'])
                summary['n_run'] += 1
                if not moved:
                    status = 'STOPPED'
                    summary['n_stopped'] += 1
                    no_more = True
                elif success:
                    status = 'DONE  '
                    summary['n_complete'] += 1
                else:
                    status = 'FAILED'
                    summary['n_failed'] += 1
                    wargs = [run_file, tail]
                    # warning: Queue: Task {0} FAILED: \n {1}
                    WLOG(params, 'warning',
                         textentry('10-513-00007', args=wargs), sublevel=2)
                msg = '{0} {1} ({2:.0f} s) [{3} finished, {4} running]'
                _progress(progress, msg.format(status, label, duration,
                                               summary['n_run'],
                                               len(in_flight)))
                try_claim = True
            # -----------------------------------------------------------------
            # stop starting tasks on cancel
            if cancel is not None and cancel.is_set() and not no_more:
                _progress(progress, 'Run cancelled - no new tasks started')
                summary['n_stopped'] = max(summary['n_stopped'], 1)
                no_more = True
            # -----------------------------------------------------------------
            # refill free slots
            n_started = summary['n_run'] + len(in_flight)
            n_free = cores - len(in_flight)
            if limit is not None:
                n_free = min(n_free, limit - n_started)
            if try_claim and not no_more and n_free > 0:
                try_claim = False
                # the stale check is expensive (slurm, registry, yaml) so
                #   only run it every QUEUE_STALE_CHECK_INTERVAL seconds
                now = time.time()
                check_stale = (now - last_stale) > QUEUE_STALE_CHECK_INTERVAL
                if check_stale:
                    last_stale = now
                claim_kwargs = dict(progress=progress,
                                    stream_progress=stream_progress,
                                    stream_plots=stream_plots,
                                    check_stale=check_stale,
                                    log_wait=len(in_flight) == 0)
                try:
                    outs = _claim_tasks(params, queue_path, n_free,
                                        **claim_kwargs)
                except QueueLockError:
                    # a busy queue lock must not end the run while our
                    #   tasks are running - retry on the next poll
                    if len(in_flight) == 0:
                        raise
                    try_claim = True
                    outs = (dict(n_failed=0), None, [], dict())
                cycle, group, tasks, _ = outs
                if summary['group'] is None and group is not None:
                    summary['group'] = group
                # unreadable queue files count as failed runs
                summary['n_run'] += cycle['n_failed']
                summary['n_failed'] += cycle['n_failed']
                if cycle['n_failed'] > 0:
                    try_claim = True
                # nothing to claim and nothing running: we are done
                if len(tasks) == 0 and len(in_flight) == 0:
                    if cycle['n_failed'] == 0:
                        if summary['n_run'] == 0:
                            cycle['n_stopped'] = 0
                            return cycle
                        no_more = True
                # start a process for each claimed task
                for task in tasks:
                    proc = Process(target=_process_target,
                                   args=(task, shared))
                    proc.start()
                    in_flight[task['run_file']] = dict(
                        proc=proc, task=task, start=time.time(),
                        claim=task['progress_claim'])
                    _progress(progress, 'START {0}'.format(
                        _task_label(task['run_file'], task['shortname'])))
                # record every queue id this runner holds
                if len(tasks) > 0 and on_claim is not None:
                    on_claim(['{0}/{1}'.format(item['task']['group'], name)
                              for name, item in in_flight.items()])
            # -----------------------------------------------------------------
            # finished when nothing is running and nothing more can start
            if len(in_flight) == 0:
                at_limit = limit is not None and summary['n_run'] >= limit
                if no_more or at_limit or not try_claim:
                    break
                continue
            # wait for any task process to exit (or poll the results)
            sentinels = [item['proc'].sentinel
                         for item in in_flight.values()]
            mp_connection.wait(sentinels, timeout=QUEUE_ROLLING_POLL)
    finally:
        # make sure no child process is left behind (e.g. on Ctrl+C)
        for item in in_flight.values():
            item['proc'].join()
        manager.shutdown()
    # construct the combined summary message
    msg = 'Finished {0} task(s): {1} complete, {2} failed'
    margs = [summary['n_run'], summary['n_complete'], summary['n_failed']]
    summary['message'] = msg.format(*margs)
    if summary['n_stopped'] > 0:
        summary['message'] += ', {0} stopped (queue run halted)'.format(
            summary['n_stopped'])
    wargs = [summary['message']]
    # log: Queue: {0}
    WLOG(params, 'info', textentry('40-513-00001', args=wargs))
    # return the combined summary
    return summary


def queue_run(params: ParamDict, cores: Optional[int] = None,
              mpmode: Optional[str] = None,
              ntasks: Optional[Any] = None,
              progress: Optional[Callable[[str], None]] = None,
              cancel: Optional[threading.Event] = None,
              owner: str = 'cli',
              qid: Optional[str] = None,
              stream_progress: Optional[bool] = None,
              stream_plots: Optional[bool] = None) -> Dict[str, Any]:
    """
    Run queue task(s), optionally across multiple claim/execute cycles,
    recording the run in the process registry (see _queue_run_cycles)

    :param params: ParamDict, the parameter dictionary of constants
    :param cores: int or None, override the number of cores for this call
    :param mpmode: str or None, override multiprocessing mode for this call
    :param ntasks: int/str or None, total number of tasks to run, or
                   "all" for no limit
    :param progress: callable or None, receives short progress messages
                     (e.g. the gui activity log)
    :param cancel: threading.Event or None, when set no further tasks or
                   cycles are started (e.g. the gui "stop all running")
    :param owner: str, 'gui' when started by the dashboard, else 'cli'
    :param qid: Pending queue ID to run instead of selecting the next task.
    :param stream_progress: Override progress recording, or use env default.
    :param stream_plots: Override plot streaming, or use env default.

    :return: dictionary, combined summary of the queue run
    """
    if local_runs_blocked(params):
        # warning: Queue: this queue only runs tasks through Slurm ...
        message = textentry('10-513-00012')
        WLOG(params, 'warning', message, sublevel=2)
        _progress(progress, message)
        return dict(group=None, n_run=0, n_complete=0, n_failed=0,
                    n_stopped=0, message=message)
    if cores is None:
        cores = get_queue_cores(params)
    if mpmode is None:
        mpmode = get_queue_mpmode(params)
    stream_progress, stream_plots = _resolve_stream_options(
        params, stream_progress, stream_plots)
    label = 'apero_queue.py run --cores {0} --mpmode {1}'.format(cores,
                                                                mpmode)
    if ntasks is not None:
        label += ' --ntasks {0}'.format(ntasks)
    if qid is not None:
        label += ' [qid={0}]'.format(qid)
    proc_dir = get_proc_dir(params)
    # Register this runner before it can claim work; always close the record.
    rkwargs = dict(pid=os.getpid(), owner=owner, cmd=label)
    proc_id = drs_queue_procs.register(proc_dir, 'run', label, **rkwargs)

    def _on_claim(qids: List[str]) -> None:
        """Record queue item identifiers claimed by this process."""
        drs_queue_procs.update(proc_dir, proc_id, qids=qids)

    summary = dict(n_stopped=0)
    returncode = 1
    try:
        qargs = [params, cores, mpmode, ntasks, progress, cancel, _on_claim]
        summary = _queue_run_cycles(
            *qargs, qid=qid, stream_progress=stream_progress,
            stream_plots=stream_plots)
        returncode = 0
    finally:
        stopped = summary.get('n_stopped', 0) > 0
        drs_queue_procs.finish(proc_dir, proc_id, returncode,
                               stopped=stopped)
    return summary


def _queue_run_cycles(params: ParamDict, cores: int, mpmode: str,
                      ntasks: Optional[Any] = None,
                      progress: Optional[Callable[[str], None]] = None,
                      cancel: Optional[threading.Event] = None,
                      on_claim: Optional[Callable[[List[str]], None]] = None,
                      qid: Optional[str] = None,
                      stream_progress: Optional[bool] = None,
                      stream_plots: Optional[bool] = None
                      ) -> Dict[str, Any]:
    """
    Run queue task(s), optionally across multiple claim/execute cycles

    If ntasks is unset the command runs one cycle by default (up to the
    selected core count). If ntasks is set to a larger integer, or to
    "all", repeated cycles are run until that limit is reached or the
    queue cannot continue.

    :param params: ParamDict, the parameter dictionary of constants
    :param cores: int, the number of cores for this call
    :param mpmode: str, the multiprocessing mode for this call
    :param ntasks: int/str or None, total number of tasks to run, or
                   "all" for no limit
    :param progress: callable or None, receives short progress messages
                     (e.g. the gui activity log)
    :param cancel: threading.Event or None, when set no further tasks or
                   cycles are started (e.g. the gui "stop all running")
    :param on_claim: callable or None, receives the queue ids claimed in
                     each cycle
    :param qid: Pending queue ID to run once instead of selecting next tasks.

    :return: dictionary, combined summary of the queue run
    """
    # parse the requested total task limit
    if qid is not None:
        limit = 1
    elif ntasks is None:
        limit = get_queue_task_limit(params, cores)
    else:
        limit = _parse_task_limit(ntasks, cores)
    # process mode refills each free slot as soon as a task finishes
    if mpmode == 'process' and qid is None and int(cores) > 1:
        rolling_kwargs = dict(limit=limit, progress=progress, cancel=cancel,
                              on_claim=on_claim,
                              stream_progress=stream_progress,
                              stream_plots=stream_plots)
        return _queue_run_rolling(params, int(cores), **rolling_kwargs)
    # keep a combined summary across one or more cycles
    summary = dict(group=None, n_run=0, n_complete=0, n_failed=0,
                   n_stopped=0, message='')
    # loop until we hit the limit, the queue empties, or a group blocks
    n_cycle = 0
    while True:
        if cancel is not None and cancel.is_set():
            _progress(progress, 'Run cancelled - no new tasks started')
            summary['n_stopped'] = max(summary['n_stopped'], 1)
            break
        # respect the remaining task budget for this cycle
        cycle_cores = int(cores)
        if limit is not None:
            remaining = limit - summary['n_run']
            if remaining <= 0:
                break
            cycle_cores = min(cycle_cores, remaining)
        n_cycle += 1
        limit_str = 'all' if limit is None else str(limit)
        msg = 'Cycle {0}: claiming up to {1} task(s) ({2}/{3} run so far)'
        _progress(progress, msg.format(n_cycle, cycle_cores,
                                       summary['n_run'], limit_str))
        # run one claim/execute cycle
        cycle = _queue_run_once(
            params, get_queue_path(params), cycle_cores, mpmode,
            progress=progress, cancel=cancel, on_claim=on_claim, qid=qid,
            stream_progress=stream_progress, stream_plots=stream_plots)
        # keep the first touched group for reporting
        if summary['group'] is None and cycle['group'] is not None:
            summary['group'] = cycle['group']
        # stop immediately if nothing ran in this cycle
        if cycle['n_run'] == 0:
            if summary['n_run'] == 0:
                return cycle
            break
        # accumulate totals
        summary['n_run'] += cycle['n_run']
        summary['n_complete'] += cycle['n_complete']
        summary['n_failed'] += cycle['n_failed']
        summary['n_stopped'] += cycle.get('n_stopped', 0)
        summary['message'] = cycle['message']
        # a stop action means the user wants the queue to halt
        if cycle.get('n_stopped', 0) > 0:
            break
        # one-cycle behaviour remains the default unless user asked for more
        if limit is not None and summary['n_run'] >= limit:
            break
        # limit is None ("all") means keep going until the queue empties
        #   or a group blocks (both handled by the n_run == 0 case above)
        continue
    # construct the combined summary message
    if summary['n_run'] > 0:
        msg = 'Finished {0} task(s): {1} complete, {2} failed'
        margs = [summary['n_run'], summary['n_complete'],
                 summary['n_failed']]
        summary['message'] = msg.format(*margs)
        if summary['n_stopped'] > 0:
            summary['message'] += ', {0} stopped (queue run halted)'.format(
                summary['n_stopped'])
    # return the combined summary
    return summary


def queue_status(params: ParamDict) -> None:
    """
    Status mode: show an interactive terminal (cli) view of the queue

    Shows a summary of how many tasks are pending/running/complete/failed
    and then an interactive pager (--rows entries at a time, default 10)
    that can be scrolled through (large queues may have 600K+ entries so
    we never load everything into the terminal at once)

    Note: for a graphical view (with action buttons) use gui mode
    (apero_queue.py gui) - status mode is the fallback for terminals
    with no browser access

    :param params: ParamDict, the parameter dictionary of constants

    :return: None
    """
    # get the state filter from user inputs (default all states)
    states = _get_state_filter(params)
    # gather the queue entries (fast - only lists files)
    entries = list_queue_entries(params, states=states)
    # get the rows per page (default cli page size)
    rows = _get_status_rows(params, QUEUE_STATUS_PAGE_SIZE)
    # get the colour class
    colors = drs_misc.Colors()
    # define per-state colours
    state_colors = dict()
    state_colors[QUEUE_PENDING_DIR] = colors.warning
    state_colors[QUEUE_RUNNING_DIR] = colors.okblue
    state_colors[QUEUE_COMPLETE_DIR] = colors.okgreen
    state_colors[QUEUE_FAILED_DIR] = colors.fail
    # -------------------------------------------------------------------------
    # print the summary (counts per state)
    wargs = [colors.header, colors.endc]
    # log: {0}APERO QUEUE STATUS{1}
    print(textentry('40-513-00002', args=wargs))
    wargs = [get_queue_path(params)]
    # log: Queue path: {0}
    print(textentry('40-513-00003', args=wargs))
    for state in QUEUE_SUB_DIRS:
        # skip states filtered out
        if state not in states:
            continue
        # count entries in this state
        count = sum(1 for entry in entries if entry['state'] == state)
        # print the count (coloured by state)
        cargs = [state_colors[state], state.upper(), count, colors.endc]
        print('{0}\t{1}: {2}{3}'.format(*cargs))
    # deal with no entries at all
    if len(entries) == 0:
        # log: Queue is empty (no entries to show)
        print(textentry('40-513-00011'))
        return
    # -------------------------------------------------------------------------
    # non-interactive mode (not a tty): just print the first page
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    # start at the first entry
    position = 0
    # loop around pages (interactive pager)
    while True:
        # print the current page
        _print_status_page(entries, position, rows, state_colors, colors)
        # non-interactive: only show the first page
        if not interactive:
            break
        # ask the user what to do next
        prompt = ('[n]ext [p]rev [j]ump <N> [q]uit : ')
        try:
            user_input = input(prompt).strip().lower()
        except (EOFError, KeyboardInterrupt):
            break
        # deal with quitting
        if user_input.startswith('q'):
            break
        # deal with going backwards
        elif user_input.startswith('p'):
            position = max(0, position - rows)
        # deal with jumping to a specific entry
        elif user_input.startswith('j'):
            # get the jump target (number after 'j')
            try:
                target = int(user_input[1:].strip())
                position = max(0, min(target, len(entries) - 1))
            except ValueError:
                # log: Invalid jump target (use e.g. "j 1000")
                print(textentry('40-513-00020'))
        # default (and 'n'): go forwards
        else:
            # do not go past the end of the list
            if position + rows < len(entries):
                position = position + rows


def active_processes(params: ParamDict) -> List[Dict[str, Any]]:
    """Find live or unverifiable registered work without stopping it.

    :param params: Queue profile parameters.
    :return: Active or unknown process records.
    """
    records = drs_queue_procs.load_all(get_proc_dir(params))
    jobs = [job for record in records
            for job in record.get('slurm_jobs') or []]
    slurm = drs_queue_procs.slurm_states(jobs) if jobs else None
    return [record for record in records
            if drs_queue_procs.proc_status(record, slurm)
            in ['running', 'pending', 'unknown']]


def cleanup_task_artifacts(params: ParamDict, qids: List[str],
                           protected_qids: List[str]) -> None:
    """Delete inaccessible task logs and exact task statistics.

    The caller must hold the queue lock.

    :param params: Queue profile parameters.
    :param qids: Removed task identifiers.
    :param protected_qids: Task IDs still referenced by process records.
    :return: None.
    """
    queue_path = get_queue_path(params)
    retained = set(protected_qids)
    retained.update('{group}/{run}'.format(**entry)
                    for entry in list_queue_entries(params))
    targets = []
    root = os.path.join(queue_path, QUEUE_TASK_LOGS_DIR)
    for qid in set(qids) - retained:
        parts = str(qid).split('/')
        if len(parts) != 2 or any(part in ['', '.', '..'] for part in parts):
            continue
        group, run_file = parts
        path = get_task_log_path(queue_path, group, run_file)
        if drs_queue_procs.owned_file(path, [root]):
            try:
                os.remove(path)
                os.rmdir(os.path.dirname(path))
            except OSError:
                pass
        targets.append(qid)
    stats_dir = get_stats_dir(queue_path)
    if os.path.realpath(stats_dir) == os.path.abspath(stats_dir):
        drs_queue_stats.remove_qids(stats_dir, targets)


def process_artifact_roots(params: ParamDict) -> List[str]:
    """Get trusted Slurm log roots without trusting registry paths.

    :param params: Queue profile parameters.
    :return: Owned batch and chain artifact directories.
    """
    queue_path = get_queue_path(params)
    roots = [os.path.join(queue_path, QUEUE_LOGS_DIR),
             os.path.join(queue_path, QUEUE_ERRORS_DIR),
             os.path.join(queue_path, QUEUE_SCRIPTS_DIR)]
    chain_root = get_chain_root(params)
    if os.path.isdir(chain_root):
        for name in os.listdir(chain_root):
            if not name.startswith(QUEUE_CHAIN_PREFIX + '-'):
                continue
            roots.append(os.path.join(chain_root, name))
    return roots


def reset_queue(params: ParamDict, states: List[str],
                dry_run: bool = False) -> int:
    """
    Remove selected inactive queue entries and their orphaned artifacts.
    Running entries and tasks held by active processes are preserved.

    Note: this function does NOT ask for confirmation - it is used by
    queue_reset (cli, which asks first) and by the gui/flask (which
    confirms in the browser)

    :param params: ParamDict, the parameter dictionary of constants
    :param states: list of strings, the queue states to reset

    :param dry_run: bool, if True report how many entries would be removed

    :return: int, the number of entries removed (or that would be removed)
    """
    queue_path = get_queue_path(params)
    if not os.path.isdir(queue_path):
        return 0
    states = [state for state in states if state in QUEUE_SUB_DIRS]
    with QueueLock(params):
        active = active_processes(params)
        held = [qid for record in active for qid in record.get('qids') or []]
        entries = list_queue_entries(params, states=states)
        selected = []
        for entry in entries:
            qid = '{group}/{run}'.format(**entry)
            if entry['state'] == QUEUE_RUNNING_DIR or qid in held:
                continue
            root = os.path.join(queue_path, entry['state'])
            if drs_queue_procs.owned_file(entry['path'], [root]):
                selected.append(entry)
        skipped = len(entries) - len(selected)
        if skipped:
            WLOG(params, 'warning', textentry('40-513-00043', args=[skipped]))
        if dry_run:
            return len(selected)
        removed = []
        for entry in selected:
            try:
                os.remove(entry['path'])
            except OSError:
                continue
            removed.append('{group}/{run}'.format(**entry))
            try:
                os.rmdir(os.path.dirname(entry['path']))
            except OSError:
                pass
        cleanup_task_artifacts(params, removed, held)
        remove_group_starts(queue_path,
                            [qid.split('/')[0] for qid in removed])
        uncertain = any(not record.get('qids')
                or len(record['qids']) >= drs_queue_procs.MAX_QIDS
                for record in active)
        records = drs_queue_procs.load_all(get_proc_dir(params))
        truncated = any(len(record.get('qids') or [])
                        >= drs_queue_procs.MAX_QIDS for record in records)
        if not uncertain and not truncated:
            referenced = {qid for record in records
                          for qid in record.get('qids') or []}
            referenced.update('{group}/{run}'.format(**entry)
                              for entry in list_queue_entries(params))
            targets = list(set(removed) - referenced)
            drs_queue_stats.remove_progress(queue_path, targets)
    return len(removed)


def queue_reset(params: ParamDict) -> None:
    """
    Reset mode: remove all run yaml files (and group directories) from
    the queue state directories

    The --qstate argument can be used to only reset one state (pending,
    running, complete or failed) - the default is to reset all states.
    If there are entries in the running directory the user is warned and
    asked to confirm before anything is removed.

    :param params: ParamDict, the parameter dictionary of constants

    :return: None
    """
    # get the state filter from user inputs (default all states)
    states = _get_state_filter(params)
    # dry-run mode only reports what would be removed
    dry_run = bool(_get_input_bool(params, 'DRY_RUN', default=False))
    # -------------------------------------------------------------------------
    # warn the user if there are running entries (things may be running!)
    running_entries = list_queue_entries(params,
                                         states=[QUEUE_RUNNING_DIR])
    if len(running_entries) > 0 and QUEUE_RUNNING_DIR in states:
        wargs = [len(running_entries)]
        # warning: Queue: There are {0} entries in the running directory - tasks
        #     may currently be running!
        WLOG(params, 'warning', textentry('10-513-00004', args=wargs),
             sublevel=2)
    # -------------------------------------------------------------------------
    # count what we are about to remove
    entries = list_queue_entries(params, states=states)
    # deal with nothing to reset
    if len(entries) == 0:
        # log: Queue: Nothing to reset
        WLOG(params, '', textentry('40-513-00012'))
        return
    # ask the user to confirm the reset
    if not dry_run:
        question = ('Queue: Remove {0} entries from state(s) {1}? [y/N]: ')
        user_input = _ask(question.format(len(entries), ', '.join(states)))
        if not user_input.lower().startswith('y'):
            # log: Queue: Reset cancelled
            WLOG(params, '', textentry('40-513-00016'))
            return
    # -------------------------------------------------------------------------
    # do the reset (non-interactive core)
    n_removed = reset_queue(params, states, dry_run=dry_run)
    # log that the reset is done
    margs = [n_removed, ', '.join(states)]
    if dry_run:
        # text: Queue: Dry-run reset ({0} entries would be removed from {1})
        msg = textentry('40-513-00040', args=margs)
    else:
        # text: Queue: Reset complete ({0} entries removed from {1})
        msg = textentry('40-513-00041', args=margs)
    WLOG(params, 'info', msg)


def queue_init(params: ParamDict) -> None:
    """
    Init mode: interactively create a named batch template file

    Asks for a template name (multiple templates can be saved side by
    side, e.g. for different clusters/accounts) then for the sbatch
    settings (time, nodes, cpus, memory, account, email etc) and for any
    activation script lines needed to set up the environment inside a
    batch job (e.g. module loads, conda/venv activation, apero profile
    setup). The template is stored in
    {QUEUE.PATH}/batch_templates/{name}.yaml and used by batch mode.

    :param params: ParamDict, the parameter dictionary of constants

    :return: None
    """
    # make sure the queue (and output) directories exist
    setup_queue_directories(params)
    setup_output_directories(params)
    # -------------------------------------------------------------------------
    # get the template name (from --template if given, otherwise ask)
    name = None
    if 'INPUTS' in params and 'TEMPLATE' in params['INPUTS']:
        value = params['INPUTS']['TEMPLATE']
        if not drs_text.null_text(value, ['', 'None']):
            name = str(value)
    if name is None:
        existing = list_templates(params)
        if len(existing) > 0:
            wargs = [', '.join(existing)]
            # log: Existing templates: {0}
            print(textentry('40-513-00017', args=wargs))
        prompt = 'Template name [{0}]: '.format(QUEUE_DEFAULT_TEMPLATE)
        name = _ask(prompt)
    name = sanitize_template_name(name)
    # start from the current named template if it exists (or the
    #   defaults otherwise)
    template = load_template(params, name)
    if template != dict(QUEUE_BATCH_DEFAULTS):
        wargs = [name]
        # log: Queue: Updating existing batch template "{0}"
        WLOG(params, '', textentry('40-513-00033', args=wargs))
    # -------------------------------------------------------------------------
    # ask the user for the sbatch settings (enter keeps current value)
    wargs = [name]
    # log: APERO QUEUE BATCH TEMPLATE SETUP ("{0}")
    print(textentry('40-513-00004', args=wargs))
    # log: Press ENTER to keep the [current] value
    print(textentry('40-513-00005'))
    # define the questions to ask (key, question)
    questions = [
        ('time', 'sbatch --time (e.g. 48:00:00)'),
        ('nodes', 'sbatch --nodes'),
        ('cpus_per_task', 'sbatch --cpus-per-task'),
        ('mem', 'sbatch --mem (0 = all node memory)'),
        ('account', 'sbatch --account (e.g. rrg-xxxxxx)'),
        ('job_name', 'sbatch --job-name prefix'),
        ('mail_user', 'sbatch --mail-user (email address)'),
        ('mail_type', 'sbatch --mail-type'),
    ]
    # loop around the questions
    for key, question in questions:
        # ask the question showing the current value
        prompt = '{0} [{1}]: '.format(question, template[key])
        user_input = _ask(prompt)
        # keep the current value if the user just pressed enter
        if len(user_input.strip()) > 0:
            template[key] = user_input.strip()
    # -------------------------------------------------------------------------
    # ask the user for the activation script lines (multiple allowed)
    # log: Activation script lines (run at the start of every batch job)
    print(textentry('40-513-00006'))
    # log: e.g.: module load StdEnv/2023 python/3.12
    print(textentry('40-513-00007'))
    # log: e.g.: source /path/to/env/bin/activate
    print(textentry('40-513-00008'))
    # log: e.g.: source apero_profile.sh my_profile
    print(textentry('40-513-00009'))
    # show any current activation lines
    if len(template['activation']) > 0:
        # log: Current activation lines:
        print(textentry('40-513-00013'))
        for line in template['activation']:
            print('\t{0}'.format(line))
        # ask whether to keep or redefine them
        user_input = _ask('Keep current activation lines? [Y/n]: ')
        if user_input.lower().startswith('n'):
            template['activation'] = []
    # loop asking for activation lines until the user is done
    while True:
        prompt = 'Add activation script line (or ENTER to continue): '
        user_input = _ask(prompt)
        # blank input means the user is done
        if len(user_input.strip()) == 0:
            break
        # add the activation line to the template
        template['activation'].append(user_input.strip())
    # -------------------------------------------------------------------------
    # save the template under its name
    template_path = save_template(params, template, name)
    # log that the template has been written
    wargs = [name, template_path]
    # log: Queue: Batch template "{0}" written to {1}
    WLOG(params, 'info', textentry('40-513-00030', args=wargs))


def batch_queue(params: ParamDict, per_batch: int,
                n_batches: Optional[int] = None,
                submit: bool = False,
                template_name: Optional[str] = None,
                dry_run: bool = False,
                stream_progress: Optional[bool] = None,
                stream_plots: Optional[bool] = None) -> Dict[str, Any]:
    """
    Batch the queue (non-interactive core): create (and optionally
    submit) sbatch scripts for the next unfinished group in the queue

    Tasks are only ever taken from the earliest unfinished group (never
    two groups at once). Each runstring in a batch script is followed by
    a call to "apero_queue.py system" which moves the task from running
    to complete/failed as soon as it finishes.

    Note: this function does NOT ask questions - it is used by
    queue_batch (cli, which asks first) and by the gui/flask (which
    supplies the values from a form)

    :param params: ParamDict, the parameter dictionary of constants
    :param per_batch: int, the number of tasks per batch script
    :param n_batches: int or None, the number of batch scripts to create
                      (None means as many as needed for all pending
                      tasks in the group)
    :param submit: bool, if True submit the scripts via sbatch
    :param template_name: str or None, the named batch template to use
                          (default template used if None/blank)
    :param dry_run: bool, if True scripts only print commands and queue
                    state is not modified
    :param stream_progress: Override progress recording, or env default.
    :param stream_plots: Override plot streaming, or env default.

    :return: dictionary, summary of what was done (keys: 'group',
             'scripts', 'n_claimed', 'n_submitted', 'message')
    """
    # storage for the summary (returned - used by the gui/flask)
    summary = dict(group=None, scripts=[], n_claimed=0, n_submitted=0,
                   message='')
    # make sure the queue (and output) directories exist
    setup_queue_directories(params)
    stream_progress, stream_plots = _resolve_stream_options(
        params, stream_progress, stream_plots)
    queue_path = get_queue_path(params)
    out_dirs = setup_output_directories(params)
    # -------------------------------------------------------------------------
    # load the named batch template (created by init mode)
    safe_name = sanitize_template_name(template_name)
    if safe_name not in list_templates(params):
        summary['message'] = ('No batch template "{0}" found - please '
                              'run "apero_queue.py init" first'
                              ).format(safe_name)
        return summary
    template = load_template(params, safe_name)
    # -------------------------------------------------------------------------
    # stale running tasks would block their group forever
    fail_stale_running(params)
    # claim tasks inside the queue lock
    with QueueLock(params):
        if _chain_is_active(params):
            summary['message'] = textentry('10-513-00013')
            return summary
        failure = _blocking_failure(params)
        if failure is not None:
            summary['group'] = failure['group']
            summary['message'] = textentry(
                '10-513-00007', args=[failure['run'], failure['group']])
            return summary
        # get the next unfinished group
        group, pending_runs, running_runs = get_next_group(params)
        # deal with an empty queue
        if group is None:
            summary['message'] = 'Nothing to batch (queue is empty)'
            return summary
        # store the group in the summary
        summary['group'] = group
        # deal with the group having no pending tasks (but still running)
        if len(pending_runs) == 0:
            wmsg = ('Group "{0}" has {1} task(s) still running - '
                    'waiting for group to finish (not starting next '
                    'group)')
            summary['message'] = wmsg.format(group, len(running_runs))
            return summary
        # ---------------------------------------------------------------------
        # work out the number of batches (never more than needed)
        per_batch = max(1, int(per_batch))
        max_batches = (len(pending_runs) + per_batch - 1) // per_batch
        if n_batches is None:
            n_batches = max_batches
        n_batches = max(1, min(int(n_batches), max_batches))
        # only claim the tasks we are actually going to batch
        n_claim = min(len(pending_runs), n_batches * per_batch)
        claimed_runs = pending_runs[:n_claim]
        # move the claimed tasks from pending to running
        if not dry_run:
            for run_file in claimed_runs:
                move_run_file(queue_path, group, run_file,
                              QUEUE_PENDING_DIR, QUEUE_RUNNING_DIR)
        state = QUEUE_PENDING_DIR if dry_run else QUEUE_RUNNING_DIR
        run_records = dict()
        for run_file in claimed_runs:
            run_path = os.path.join(queue_path, state, group, run_file)
            run_records[run_file] = base.load_yaml(run_path)
    # store the number of claimed tasks
    summary['n_claimed'] = len(claimed_runs)
    # -------------------------------------------------------------------------
    # generate the batch scripts
    for b_it in range(n_batches):
        # slice the tasks for this batch
        batch_runs = claimed_runs[b_it * per_batch:(b_it + 1) * per_batch]
        # skip empty batches (shouldn't happen but be safe)
        if len(batch_runs) == 0:
            continue
        # generate the batch script for these tasks
        script_path = _write_batch_script(params, template, group,
                                          batch_runs, b_it, out_dirs,
                                          dry_run=dry_run,
                                          run_records=run_records,
                                          stream_progress=stream_progress,
                                          stream_plots=stream_plots)
        summary['scripts'].append(script_path)
        # log the script creation
        wargs = [script_path, len(batch_runs)]
        # log: Queue: Created batch script {0} ({1} tasks)
        WLOG(params, '', textentry('40-513-00034', args=wargs))
    # -------------------------------------------------------------------------
    # submit the batch scripts via sbatch (if requested)
    if submit:
        if dry_run:
            # warning: Queue: dry-run scripts can still be submitted
            WLOG(params, 'warning', textentry('10-513-00010'), sublevel=1)
        # check that sbatch is available
        if shutil.which('sbatch') is None:
            summary['message'] = ('"sbatch" not found on this machine - '
                                  'scripts written but not submitted')
            wargs = [summary['message']]
            # warning: Queue: {0}
            WLOG(params, 'warning', textentry('10-513-00002', args=wargs),
                 sublevel=2)
            return summary
        # submit each script via sbatch
        job_ids = []
        for script_path in summary['scripts']:
            # submit the script
            cmd = ['sbatch', script_path]
            output = subprocess.run(cmd, capture_output=True, text=True)
            # log the submission result
            if output.returncode == 0:
                summary['n_submitted'] += 1
                job_ids += drs_queue_procs.parse_sbatch_ids(output.stdout)
                wargs = [os.path.basename(script_path), output.stdout.strip()]
                # log: Queue: Submitted {0}: {1}
                WLOG(params, '', textentry('40-513-00038', args=wargs))
            else:
                wargs = [os.path.basename(script_path), output.stderr.strip()]
                # warning: Queue: Failed to submit {0}: {1}
                WLOG(params, 'warning', textentry('10-513-00011', args=wargs),
                     sublevel=2)
        # record the submitted jobs (so the gui can follow/cancel them)
        if len(job_ids) > 0:
            log_globs = []
            for job_id in job_ids:
                log_globs.append(os.path.join(out_dirs['logs'],
                                              job_id + '_*.out'))
                log_globs.append(os.path.join(out_dirs['errors'],
                                              job_id + '_*.err'))
            qids = ['{0}/{1}'.format(group, run_file)
                    for run_file in claimed_runs]
            label = 'batch {0} ({1} job(s))'.format(group, len(job_ids))
            rkwargs: Dict[str, Any] = dict(log_globs=log_globs,
                                           slurm_jobs=job_ids, qids=qids,
                                           artifact_paths=summary['scripts'])
            drs_queue_procs.register(get_proc_dir(params), 'batch', label,
                                     **rkwargs)
    # -------------------------------------------------------------------------
    # construct the summary message
    if dry_run:
        msg = ('Created {0} dry-run batch script(s) '
               '({1} tasks selected, {2} submitted)')
    else:
        msg = ('Created {0} batch script(s) '
               '({1} tasks claimed, {2} submitted)')
    summary['message'] = msg.format(len(summary['scripts']),
                                    summary['n_claimed'],
                                    summary['n_submitted'])
    # return the summary (used by the gui/flask)
    return summary


def queue_batch(params: ParamDict) -> None:
    """
    Batch mode: create (and optionally submit) sbatch scripts for the
    next unfinished group in the queue (cli wrapper around batch_queue)

    Asks how many tasks to put in each batch script (activation scripts
    are slow to load so we do not want one batch script per task), how
    many batch scripts to create and whether to submit them via sbatch -
    any of these can be given directly on the command line (--template,
    --per_batch, --n_batches, --submit) to skip the corresponding
    question and run fully non-interactively.

    :param params: ParamDict, the parameter dictionary of constants

    :return: None
    """
    inputs = params['INPUTS'] if 'INPUTS' in params else dict()

    def _input_text(key: str) -> Optional[str]:
        """Get a plain text --kwarg value (None if unset)"""
        if key in inputs and not drs_text.null_text(inputs[key],
                                                     ['', 'None']):
            return str(inputs[key])
        return None

    # -------------------------------------------------------------------------
    # work out the template name (from --template, or ask)
    name = _input_text('TEMPLATE')
    existing = list_templates(params)
    if len(existing) == 0:
        # error: Queue: No batch template found - please run "apero_queue.py
        #     init" first
        WLOG(params, 'error', textentry('09-513-00004'))
        return
    if name is None:
        default_name = (QUEUE_DEFAULT_TEMPLATE if
                        QUEUE_DEFAULT_TEMPLATE in existing else existing[0])
        prompt = 'Which template? {0} [{1}]: '.format(existing, default_name)
        user_input = _ask(prompt).strip()
        name = user_input if len(user_input) > 0 else default_name
    name = sanitize_template_name(name)
    if name not in existing:
        eargs = [name, ', '.join(existing)]
        # error: Queue: No batch template "{0}" found (available: {1})
        WLOG(params, 'error', textentry('09-513-00005', args=eargs))
        return
    template = load_template(params, name)
    # -------------------------------------------------------------------------
    # peek at the next unfinished group (to show the user the counts)
    group, pending_runs, running_runs = get_next_group(params)
    # deal with an empty queue
    if group is None:
        # log: Queue: Nothing to batch (queue is empty)
        WLOG(params, '', textentry('40-513-00014'))
        return
    # deal with the group having no pending tasks (but still running)
    if len(pending_runs) == 0:
        wargs = [group, len(running_runs)]
        # warning: Queue: Group "{0}" has {1} task(s) still running - waiting
        #     for group to finish (not starting next group)
        WLOG(params, 'warning', textentry('10-513-00005', args=wargs),
             sublevel=2)
        return
    # ---------------------------------------------------------------------
    # work out how to split the tasks into batches (cli args skip the
    #   corresponding question)
    n_tasks = len(pending_runs)
    wargs = [group, n_tasks]
    # log: Queue: Group "{0}" has {1} pending task(s)
    WLOG(params, 'info', textentry('40-513-00031', args=wargs))
    # tasks per batch script
    default_per_batch = int(template['cpus_per_task'])
    per_batch_input = _input_text('PER_BATCH')
    if per_batch_input is not None:
        per_batch = max(1, int(per_batch_input))
    else:
        prompt = 'How many tasks per batch script? [{0}]: '
        per_batch = _ask_int(prompt.format(default_per_batch),
                             default_per_batch, minimum=1)
    # work out the maximum number of batch scripts needed
    max_batches = (n_tasks + per_batch - 1) // per_batch
    # number of batch scripts to create (may be less than needed e.g.
    #   user only wants to submit a few batches at a time)
    n_batches_input = _input_text('N_BATCHES')
    if n_batches_input is not None:
        n_batches = max(1, int(n_batches_input))
    else:
        prompt = 'How many batch scripts to create? [{0}]: '
        n_batches = _ask_int(prompt.format(max_batches), max_batches,
                             minimum=1)
    # whether to submit the batch scripts via sbatch
    submit_input = _input_text('SUBMIT')
    if submit_input is not None:
        submit = drs_text.true_text(submit_input)
    else:
        user_input = _ask('Submit batch script(s) via sbatch? [y/N]: ')
        submit = user_input.lower().startswith('y')
    # whether to write dry-run scripts (print instead of execute)
    dry_run = bool(_get_input_bool(params, 'DRY_RUN', default=False))
    # -------------------------------------------------------------------------
    # do the batching (non-interactive core - claims tasks under lock)
    summary = batch_queue(params, per_batch, n_batches, submit, name,
                          dry_run=dry_run)
    # log the summary message
    wargs = [summary['message']]
    # log: Queue: {0}
    WLOG(params, 'info', textentry('40-513-00001', args=wargs))
    # tell the user where the scripts are (if not submitted)
    if len(summary['scripts']) > 0 and summary['n_submitted'] == 0:
        wargs = [os.path.dirname(summary['scripts'][0])]
        # log: Queue: Scripts are in {0} (submit manually with sbatch)
        WLOG(params, '', textentry('40-513-00035', args=wargs))


def _group_queue_entries(params: ParamDict) -> Dict[str, Dict[str, List[str]]]:
    """
    Group pending/running queue entries by group directory name

    :param params: ParamDict, the parameter dictionary of constants

    :return: dict, mapping group name to pending/running run file lists
    """
    states = [QUEUE_PENDING_DIR, QUEUE_RUNNING_DIR]
    entries = list_queue_entries(params, states=states)
    grouped = dict()
    for entry in entries:
        group = entry['group']
        if group not in grouped:
            grouped[group] = dict(pending=[], running=[])
        grouped[group][entry['state']].append(entry['run'])
    for group in grouped:
        grouped[group][QUEUE_PENDING_DIR].sort()
        grouped[group][QUEUE_RUNNING_DIR].sort()
    return grouped


def _chain_is_active(params: ParamDict) -> bool:
    """Whether a registered chain is submitting or has live Slurm jobs.

    :param params: Queue profile parameters.
    :return: True while a chain owns the queue's pending work.
    """
    return any(record.get('kind') == 'chain'
               for record in active_processes(params))


def _sanitize_chain_name(name: str) -> str:
    """
    Sanitize a group name for use in generated file names

    :param name: str, unsanitized name

    :return: str, sanitized file-name-safe name
    """
    safe_chars = [char if (char.isalnum() or char in '-_') else '_'
                  for char in str(name)]
    return ''.join(safe_chars)


def _template_parallel_limit(template: Dict[str, Any]) -> int:
    """
    Parse the maximum concurrent array workers from the template

    Uses cpus_per_task as the user-requested parallelism cap per queue
    group in chain mode.

    :param template: dict, loaded queue batch template

    :return: int, max concurrent array workers (>=1)
    """
    try:
        return max(1, int(template['cpus_per_task']))
    except (TypeError, ValueError, KeyError):
        return 1


def _template_mem_lines(template: Dict[str, Any]) -> List[str]:
    """
    Build memory-related sbatch header line(s) for chain workers

    Chain mode treats template.mem as memory per core/task when non-zero.

    :param template: dict, loaded queue batch template

    :return: list of strings, zero or more #SBATCH memory lines
    """
    lines = []
    mem_value = str(template.get('mem', '')).strip()
    if len(mem_value) == 0:
        return lines
    if mem_value == '0':
        lines.append('#SBATCH --mem=0')
        return lines
    lines.append('#SBATCH --mem-per-cpu={0}'.format(mem_value))
    return lines


def _chunk_list(values: List[str], size: int) -> List[List[str]]:
    """
    Split a list into fixed-size chunks

    :param values: list of strings, values to chunk
    :param size: int, max chunk size

    :return: list of chunks
    """
    size = max(1, int(size))
    chunks = []
    for start in range(0, len(values), size):
        chunks.append(values[start:start + size])
    return chunks


def _system_command(queue_path: str, qid: str, result: str,
                    claim: str) -> List[str]:
    """Build the claim-aware system command used by generated scripts.

    :param queue_path: Queue root.
    :param qid: Queue task identifier.
    :param result: Requested transition.
    :param claim: Captured worker claim.
    :return: Command arguments.
    """
    root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    script = os.path.join(root, 'recipes', 'bin', 'apero_queue.py')
    return [sys.executable, os.path.abspath(script), 'system',
            '--qpath=' + queue_path, '--qid=' + qid,
            '--qresult=' + result, '--qclaim=' + claim]


def _failure_script_lines(queue_path: str,
                          claims: Dict[str, str]) -> List[str]:
    """Stop a failed script and release its not-yet-started tasks.

    :param queue_path: Absolute queue directory.
    :param claims: Queue IDs and claims of unstarted tasks.
    :return: Bash lines implementing the failure guard.
    """
    # On a protected failure, release later tasks so they can be retried.
    lines = ['if [ $task_status -ne 0 ]; then']
    for qid, claim in claims.items():
        command = _system_command(queue_path, qid, 'pending', claim)
        lines.append('    ' + shlex.join(command))
    lines.extend(['    exit 1', 'fi'])
    return lines


def _write_chain_chunk_script(task_path: str, tasks: List[Dict[str, str]],
                              dry_run: bool) -> None:
    """
    Write one executable shell script for one queue chunk

    :param task_path: str, absolute path to write task script
    :param tasks: list of dictionaries with command/shortname/qid/qpath
    :param dry_run: bool, whether to print command instead of executing

    :return: None
    """
    lines = ['#!/bin/bash', 'set -u']
    # unbuffered python output lets the queue gui stream task logs live
    lines.append('export PYTHONUNBUFFERED=1')
    lines.append('fail_count=0')
    # Dry runs print commands only; real chunks execute and finalize each task.
    if dry_run:
        for task in tasks:
            message = 'Running: {0}'.format(task['shortname'])
            lines.append('echo ' + shlex.quote(message))
            message = 'Would have run: {0}'.format(task['command'])
            lines.append('echo ' + shlex.quote(message))
        lines.append('exit 0')
    else:
        for task in tasks:
            message = 'Running: {0}'.format(task['shortname'])
            lines.append('echo ' + shlex.quote(message))
            group, run_file = str(task['qid']).split('/', 1)
            claim = _system_command(str(task['qpath']), str(task['qid']),
                                    'running', task['progress_claim'])
            lines.append('if ! {0}; then exit 1; fi'.format(
                shlex.join(claim)))
            log_path = get_task_log_path(str(task['qpath']), group,
                                         run_file)
            command = _monitored_command(str(task['command']),
                                         str(task['qpath']), task['qid'],
                                         task['shortname'],
                                         task.get('recipe', ''), 'chain',
                                         task['progress_claim'],
                                         stream_progress=(
                                             task['stream_progress'] == '1'
                                             if 'stream_progress' in task
                                             else None),
                                         stream_plots=(
                                             task['stream_plots'] == '1'
                                             if 'stream_plots' in task
                                             else None))
            lines.extend(_shell_logged_command(command, log_path))
            lines.append('if [ $task_status -eq 0 ]; then')
            result = _system_command(str(task['qpath']), str(task['qid']),
                                     'success', task['progress_claim'])
            lines.append('    ' + shlex.join(result))
            lines.append('else')
            result = _system_command(str(task['qpath']), str(task['qid']),
                                     'failed', task['progress_claim'])
            lines.append('    ' + shlex.join(result))
            lines.append('    fail_count=$((fail_count + 1))')
            lines.append('fi')
            if _stops_on_failure(task):
                lines.extend(['if [ $task_status -ne 0 ]; then',
                              '    exit 1', 'fi'])
        lines.append('if [ $fail_count -eq 0 ]; then')
        lines.append('    exit 0')
        lines.append('fi')
        lines.append('exit 1')
    with open(task_path, 'w') as tfile:
        tfile.write('\n'.join(lines))
    os.chmod(task_path, 0o755)


def _write_chain_worker_script(worker_path: str, template: Dict[str, Any],
                               group: str, task_index_path: str,
                               n_tasks: int, parallel: int,
                               logs_dir: str, errors_dir: str) -> None:
    """
    Write one Slurm array worker script for one queue group

    :param worker_path: str, absolute path to worker script
    :param template: dict, loaded queue batch template
    :param group: str, queue group name
    :param task_index_path: str, one task-script path per line
    :param n_tasks: int, number of tasks in the group
    :param parallel: int, max concurrent array tasks
    :param logs_dir: str, chain logs directory
    :param errors_dir: str, chain errors directory

    :return: None
    """
    safe_group = _sanitize_chain_name(group)
    job_name = '{0}_{1}'.format(template['job_name'], safe_group)
    lines = ['#!/bin/bash']
    lines.append('#SBATCH --time={0}'.format(template['time']))
    lines.append('#SBATCH --nodes={0}'.format(template['nodes']))
    lines.append('#SBATCH --cpus-per-task=1')
    lines.extend(_template_mem_lines(template))
    if len(str(template['account'])) > 0:
        lines.append('#SBATCH --account={0}'.format(template['account']))
    lines.append('#SBATCH --job-name={0}'.format(job_name))
    alines = [n_tasks, parallel]
    lines.append('#SBATCH --array=1-{0}%{1}'.format(*alines))
    lines.append('#SBATCH --output={0}'.format(
        os.path.join(logs_dir, '%A_%a_%x.out')))
    lines.append('#SBATCH --error={0}'.format(
        os.path.join(errors_dir, '%A_%a_%x.err')))
    if len(str(template['mail_user'])) > 0:
        lines.append('#SBATCH --mail-user={0}'.format(template['mail_user']))
        lines.append('#SBATCH --mail-type={0}'.format(template['mail_type']))
    lines.append('')
    # Each array index selects one generated chunk after environment setup.
    lines.append('echo "RUNNING: activation scripts"')
    for act_line in template['activation']:
        lines.append('echo "{0}"'.format(act_line.replace('"', '\\"')))
        lines.append(act_line)
    lines.append('')
    lines.append('TASK_FILE=$(sed -n "${{SLURM_ARRAY_TASK_ID}}p" "{0}")'
                 ''.format(task_index_path))
    lines.append('if [ -z "$TASK_FILE" ]; then')
    lines.append('    echo "No task found for index '
                 '${SLURM_ARRAY_TASK_ID}"')
    lines.append('    exit 1')
    lines.append('fi')
    lines.append('bash "$TASK_FILE"')
    lines.append('exit $?')
    with open(worker_path, 'w') as wfile:
        wfile.write('\n'.join(lines))
    os.chmod(worker_path, 0o755)


def _write_chain_submit_script(submit_path: str,
                               worker_meta: List[Dict[str, Any]],
                               chain_name: str) -> None:
    """
    Write the top-level chain submission script

    :param submit_path: str, absolute path to submission script
    :param worker_meta: list of dicts with group/script metadata
    :param chain_name: str, chain identifier

    :return: None
    """
    lines = ['#!/bin/bash', 'set -e']
    lines.append('echo "Submitting APERO chain: {0}"'.format(chain_name))
    lines.append('PREV_JOB_ID=""')
    # Submit the first group directly; gate each later group on afterok.
    for meta in worker_meta:
        group = str(meta['group'])
        script_path = str(meta['worker'])
        lines.append('if [ -z "$PREV_JOB_ID" ]; then')
        lines.append('    JOB_ID=$(sbatch --parsable "{0}")'
                     ''.format(script_path))
        lines.append('else')
        lines.append('    JOB_ID=$(sbatch --parsable --dependency=afterok:'
                     '${{PREV_JOB_ID}} "{0}")'.format(script_path))
        lines.append('fi')
        lines.append('echo "Submitted {0}: $JOB_ID"'.format(group))
        lines.append('PREV_JOB_ID="$JOB_ID"')
        lines.append('')
    lines.append('echo "Chain submission complete"')
    with open(submit_path, 'w') as sfile:
        sfile.write('\n'.join(lines))
    os.chmod(submit_path, 0o755)


def _submit_chain_workers(
    params: ParamDict, proc_id: str,
    worker_meta: List[Dict[str, Any]], submit_log: str,
    n_tasks: int,
) -> Dict[str, Any]:
    """Submit each registered chain group with afterok dependency.

    :param params: Queue profile parameters.
    :param proc_id: Process record registered before script generation.
    :param worker_meta: Ordered group-to-worker script information.
    :param submit_log: Submission output log path.
    :param n_tasks: Number of queue task entries in the chain.
    :return: Submission result summary.
    """
    proc_dir = get_proc_dir(params)
    job_ids: List[str] = []
    previous_job_id = None
    error = ''
    try:
        with open(submit_log, 'a') as logfile:
            for meta in worker_meta:
                record = drs_queue_procs.load(proc_dir, proc_id)
                if record is not None and record.get('stopped'):
                    error = 'Chain submission stopped by user.'
                    break
                command = ['sbatch', '--parsable']
                if previous_job_id is not None:
                    command.append('--dependency=afterok:{0}'.format(
                        previous_job_id))
                command.append(str(meta['worker']))
                logfile.write('$ {0}\n'.format(shlex.join(command)))
                process = subprocess.Popen(
                    command, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True)
                drs_queue_procs.update(
                    proc_dir, proc_id, pid=process.pid,
                    host=socket.gethostname(), submitting=True)
                try:
                    output, _ = process.communicate(timeout=120)
                except subprocess.TimeoutExpired:
                    process.kill()
                    output, _ = process.communicate()
                    error = 'sbatch timed out after 120 seconds'
                output = output or ''
                logfile.write(output)
                if output and not output.endswith('\n'):
                    logfile.write('\n')
                found_ids = drs_queue_procs.parse_sbatch_ids(output)
                if process.returncode != 0 or len(found_ids) != 1:
                    if not error:
                        error = output.strip() or (
                            'sbatch did not return exactly one job ID')
                    break
                job_id = found_ids[0]
                job_ids.append(job_id)
                previous_job_id = job_id
                drs_queue_procs.update(
                    proc_dir, proc_id, pid=None, slurm_jobs=list(job_ids),
                    submitting=True)
    except OSError as submit_error:
        error = str(submit_error)

    record = drs_queue_procs.load(proc_dir, proc_id)
    if record is not None and record.get('stopped'):
        return dict(submitted=bool(job_ids), job_ids=job_ids,
                    message='Chain submission stopped by user.')
    drs_queue_procs.update(proc_dir, proc_id, pid=None,
                           slurm_jobs=list(job_ids), submitting=False)
    if error and not job_ids:
        drs_queue_procs.finish(proc_dir, proc_id, 1)
        message = 'Chain submission failed: {0}'.format(error)
    elif error:
        message = ('Chain partially submitted ({0}/{1} groups); {2}. '
                   'Unsubmitted tasks remain pending.').format(
                       len(job_ids), len(worker_meta), error)
    else:
        message = 'Chain created and submitted: {0} group(s), {1} task(s)'
        message = message.format(len(worker_meta), n_tasks)
    return dict(submitted=bool(job_ids), job_ids=job_ids, proc_id=proc_id,
                message=message)


def chain_queue(params: ParamDict, template_name: Optional[str] = None,
                submit: bool = False,
                per_batch: Optional[int] = None,
                dry_run: bool = False,
                owner: str = 'cli',
                stream_progress: Optional[bool] = None,
                stream_plots: Optional[bool] = None) -> Dict[str, Any]:
    """
    Build a Slurm chain of array jobs across queue groups

    One Slurm array worker script is written per queue group. The top-level
    submit script chains groups with --dependency=afterok so the next group
    only starts if the previous one succeeds.

    :param params: ParamDict, the parameter dictionary of constants
    :param template_name: str or None, named batch template to use
    :param submit: bool, whether to run the generated submit script
    :param per_batch: int or None, queue runs per array task
    :param dry_run: bool, whether worker tasks only print commands
    :param owner: Process owner, 'gui' for a dashboard-submitted chain.
    :param stream_progress: Override progress recording, or env default.
    :param stream_plots: Override plot streaming, or env default.

    :return: dict, summary of generated scripts and optional submission
    """
    summary = dict()
    summary['chain_dir'] = None
    summary['submit_script'] = None
    summary['workers'] = []
    summary['n_groups'] = 0
    summary['n_tasks'] = 0
    summary['submitted'] = False
    summary['message'] = ''
    summary['dry_run'] = bool(dry_run)
    stream_progress, stream_plots = _resolve_stream_options(
        params, stream_progress, stream_plots)
    # make sure queue directories exist
    setup_queue_directories(params)
    # load and validate template name
    safe_name = sanitize_template_name(template_name)
    templates = list_templates(params)
    if safe_name not in templates:
        msg = ('No batch template "{0}" found - please run '
               '"apero_queue.py init" first')
        summary['message'] = msg.format(safe_name)
        return summary
    template = load_template(params, safe_name)
    queue_path = get_queue_path(params)
    if submit and shutil.which('sbatch') is None:
        summary['message'] = ('"sbatch" not found on this machine - '
                              'scripts will be written but not submitted')
        return summary
    # stale running tasks would block the chain forever
    fail_stale_running(params)
    failure = _blocking_failure(params)
    if failure is not None:
        summary['message'] = textentry(
            '10-513-00007', args=[failure['run'], failure['group']])
        return summary
    # Snapshot all groups without changing task states.
    with QueueLock(params):
        if _chain_is_active(params):
            summary['message'] = textentry('10-513-00013')
            return summary
        grouped = _group_queue_entries(params)
        if len(grouped) == 0:
            summary['message'] = 'Nothing to chain (queue is empty)'
            return summary
        running_total = 0
        for group in grouped:
            running_total += len(grouped[group][QUEUE_RUNNING_DIR])
        if running_total > 0:
            msg = ('Cannot create chain while {0} task(s) are running - '
                   'wait for current group to finish first')
            summary['message'] = msg.format(running_total)
            return summary
        grouped_runs = dict()
        run_records = dict()
        for group in sorted(grouped):
            pending_runs = grouped[group][QUEUE_PENDING_DIR]
            if len(pending_runs) == 0:
                continue
            grouped_runs[group] = list(pending_runs)
            summary['n_tasks'] += len(pending_runs)
            for run_file in pending_runs:
                path = os.path.join(queue_path, QUEUE_PENDING_DIR, group,
                                    run_file)
                record = base.load_yaml(path)
                if not dry_run:
                    record['progress_reservation'] = uuid.uuid4().hex
                    temporary = path + '.' + uuid.uuid4().hex + '.tmp'
                    base.write_yaml(record, temporary, width=float('inf'))
                    os.replace(temporary, path)
                run_records[(group, run_file)] = record
        if len(grouped_runs) == 0:
            summary['message'] = 'Nothing to chain (no pending tasks)'
            return summary
        chain_root = get_chain_root(params)
        os.makedirs(chain_root, exist_ok=True)
        chain_name = '{0}-{1}'.format(QUEUE_CHAIN_PREFIX, os.getpid())
        chain_dir = os.path.join(chain_root, chain_name)
        if os.path.exists(chain_dir):
            chain_name = '{0}-{1}-{2:011.0f}'.format(
                QUEUE_CHAIN_PREFIX, os.getpid(), time.time())
            chain_dir = os.path.join(chain_root, chain_name)
        scripts_dir = os.path.join(chain_dir, 'scripts')
        tasks_dir = os.path.join(chain_dir, 'tasks')
        logs_dir = os.path.join(chain_dir, 'logs')
        errors_dir = os.path.join(chain_dir, 'errors')
        for path in [chain_dir, scripts_dir, tasks_dir, logs_dir,
                     errors_dir]:
            os.makedirs(path, exist_ok=True)
        summary['chain_dir'] = chain_dir
        submit_path = os.path.join(chain_dir, 'submit_chain.sh')
        submit_log = os.path.join(chain_dir, 'submission.log')
        proc_id = None
        if submit:
            qids = ['{0}/{1}'.format(group, run_file)
                    for group, run_files in grouped_runs.items()
                    for run_file in run_files]
            log_globs = [os.path.join(logs_dir, '*.out'),
                         os.path.join(errors_dir, '*.err')]
            label = '{0} ({1} group(s))'.format(chain_name,
                                                len(grouped_runs))
            rkwargs: Dict[str, Any] = dict(
                cmd='bash ' + submit_path, qids=qids,
                log_paths=[submit_log], log_globs=log_globs,
                artifact_paths=[submit_path], owner=owner)
            proc_id = drs_queue_procs.register(get_proc_dir(params),
                                               'chain', label, **rkwargs)
            if proc_id is None:
                summary['message'] = 'Could not register the chain process.'
                return summary
            drs_queue_procs.update(get_proc_dir(params), proc_id,
                                   submitting=True)
            summary['proc_id'] = proc_id
            with open(submit_log, 'w') as submit_file:
                submit_file.write('Preparing chain Slurm scripts...\n')
    # Generate ordered task chunks and one Slurm array worker per group.
    max_parallel = _template_parallel_limit(template)
    worker_meta = []
    for g_it, group in enumerate(sorted(grouped_runs)):
        group_runs = grouped_runs[group]
        safe_group = _sanitize_chain_name(group)
        group_task_dir = os.path.join(tasks_dir, safe_group)
        os.makedirs(group_task_dir, exist_ok=True)
        task_index_path = os.path.join(group_task_dir, 'task_index.txt')
        task_paths = []
        # default chunk size targets one array wave per template core cap
        if per_batch is None:
            g_per_batch = (len(group_runs) + max_parallel - 1) // max_parallel
            g_per_batch = max(1, g_per_batch)
        else:
            g_per_batch = max(1, int(per_batch))
        run_chunks = _chunk_list(group_runs, g_per_batch)
        for c_it, run_chunk in enumerate(run_chunks):
            chunk_tasks = []
            for run_file in run_chunk:
                run_dict = run_records[(group, run_file)]
                task_cmd = dict(runstring=str(run_dict['runstring']))
                command = _with_drs_group(_build_task_command(task_cmd),
                                          run_dict.get('drs_group'))
                qid = '{0}/{1}'.format(group, run_file)
                item = dict(shortname=str(run_dict['shortname']),
                            recipe=str(run_dict.get('recipe', '')),
                            command=command, qid=qid, qpath=queue_path)
                if not dry_run:
                    item['progress_claim'] = run_dict['progress_reservation']
                if stream_progress is not None:
                    item['stream_progress'] = str(int(stream_progress))
                if stream_plots is not None:
                    item['stream_plots'] = str(int(stream_plots))
                item['STOP_AT_EXCEPTION'] = str(_stops_on_failure(run_dict))
                chunk_tasks.append(item)
            task_name = 'chunk_{0:06d}.sh'.format(c_it + 1)
            task_path = os.path.join(group_task_dir, task_name)
            _write_chain_chunk_script(task_path, chunk_tasks, dry_run)
            task_paths.append(task_path)
        with open(task_index_path, 'w') as ifile:
            ifile.write('\n'.join(task_paths))
        worker_name = 'group_{0:04d}_{1}.sbatch'.format(g_it + 1,
                                                        safe_group)
        worker_path = os.path.join(scripts_dir, worker_name)
        parallel = min(max_parallel, len(task_paths))
        _write_chain_worker_script(worker_path, template, group,
                                   task_index_path, len(task_paths),
                                   parallel, logs_dir, errors_dir)
        meta = dict(group=group, worker=worker_path,
                    n_tasks=len(task_paths), parallel=parallel)
        worker_meta.append(meta)
        summary['workers'].append(worker_path)
    summary['n_groups'] = len(worker_meta)
    # Chain workers in group order so afterok preserves queue dependencies.
    _write_chain_submit_script(submit_path, worker_meta, chain_name)
    summary['submit_script'] = submit_path
    # Submit workers only after scripts are ready and the queue is rechecked.
    if submit:
        artifacts = [submit_path] + list(summary['workers'])
        for directory, _, filenames in os.walk(tasks_dir):
            artifacts.extend(os.path.join(directory, name)
                             for name in filenames)
        drs_queue_procs.update(get_proc_dir(params), proc_id,
                               artifact_paths=artifacts)
        submit_args = [params, proc_id, worker_meta, submit_log,
                       summary['n_tasks']]
        submitted = _submit_chain_workers(*submit_args)
        summary['submitted'] = submitted['submitted']
        summary['job_ids'] = submitted.get('job_ids', [])
        summary['message'] = submitted['message']
        if not summary['submitted']:
            WLOG(params, 'warning', summary['message'], sublevel=2)
    else:
        summary['message'] = ('Chain scripts written: {0} group(s), {1} '
                              'task(s)')
        summary['message'] = summary['message'].format(summary['n_groups'],
                                                       summary['n_tasks'])
    return summary


def queue_chain(params: ParamDict) -> None:
    """
    Chain mode: build a dependency-chained set of Slurm array jobs

    :param params: ParamDict, the parameter dictionary of constants

    :return: None
    """
    inputs = params['INPUTS'] if 'INPUTS' in params else dict()

    def _input_text(key: str) -> Optional[str]:
        """Get a plain text --kwarg value (None if unset)."""
        if key in inputs and not drs_text.null_text(inputs[key],
                                                     ['', 'None']):
            return str(inputs[key])
        return None

    # get template name from --template, otherwise ask user
    name = _input_text('TEMPLATE')
    existing = list_templates(params)
    if len(existing) == 0:
        # error: Queue: No batch template found - please run "apero_queue.py
        #     init" first
        WLOG(params, 'error', textentry('09-513-00004'))
        return
    if name is None:
        default_name = (QUEUE_DEFAULT_TEMPLATE if
                        QUEUE_DEFAULT_TEMPLATE in existing else existing[0])
        prompt = 'Which template? {0} [{1}]: '.format(existing, default_name)
        user_input = _ask(prompt).strip()
        name = user_input if len(user_input) > 0 else default_name
    name = sanitize_template_name(name)
    if name not in existing:
        eargs = [name, ', '.join(existing)]
        # error: Queue: No batch template "{0}" found (available: {1})
        WLOG(params, 'error', textentry('09-513-00005', args=eargs))
        return
    # dry-run can be set by --dry_run, otherwise defaults to False
    dry_run_value = _get_input_bool(params, 'DRY_RUN', default=False)
    dry_run = bool(dry_run_value)
    # per_batch controls runs per array task (None = auto chunking)
    per_batch = None
    if 'PER_BATCH' in inputs:
        value = inputs['PER_BATCH']
        if not drs_text.null_text(value, ['', 'None']):
            try:
                per_batch = max(1, int(value))
            except (TypeError, ValueError):
                per_batch = None
    # submit can be set by --submit, otherwise ask user
    submit_value = _get_input_bool(params, 'SUBMIT', default=None)
    if submit_value is None:
        user_input = _ask('Submit chain now via sbatch? [y/N]: ')
        submit = user_input.lower().startswith('y')
    else:
        submit = bool(submit_value)
    # generate chain scripts and optionally submit
    summary = chain_queue(params, name, submit=submit,
                          per_batch=per_batch,
                          dry_run=dry_run)
    wargs = [summary['message']]
    # log: Queue: {0}
    WLOG(params, 'info', textentry('40-513-00001', args=wargs))
    if summary['submit_script'] is not None:
        wargs = [summary['submit_script']]
        # log: Queue: Submit script: {0}
        WLOG(params, '', textentry('40-513-00015', args=wargs))


def queue_system(params: ParamDict) -> None:
    """
    Reject tokenless use of the legacy params-based system mode.

    :param params: ParamDict, the parameter dictionary of constants
                   (must have INPUTS.QID and INPUTS.QRESULT set)

    :return: None
    """
    # get the qid (group/run_file) from user inputs
    qid = str(params['INPUTS']['QID'])
    # deal with a null qid
    if drs_text.null_text(qid, ['', 'None']):
        # error: Queue: system mode requires --qid
        WLOG(params, 'error', textentry('09-513-00001'))
        return
    # This legacy entry point cannot carry a worker's claim identity.
    wargs = [qid]
    WLOG(params, 'warning', textentry('10-513-00006', args=wargs),
         sublevel=2)


def queue_action_core(params: ParamDict, qaction: str,
                      qid: Optional[str] = None) -> Dict[str, Any]:
    """
    Run a non-interactive queue action

    :param params: ParamDict, the parameter dictionary of constants
    :param qaction: str, the queue action to apply
    :param qid: str or None, queue id (group/run_file) for per-run actions

    :return: dictionary, action result summary
    """
    # construct default response
    result = dict(success=False, moved=0, stopped=0, failed=0, message='')
    # validate the action name
    if qaction not in QUEUE_ACTIONS:
        msg = 'Queue: Invalid --qaction "{0}"'
        result['message'] = msg.format(qaction)
        return result
    # route per-run action
    if qaction == 'move_to_pending':
        moved, message = _move_one_to_pending(params, qid)
        result['success'] = moved == 1
        result['moved'] = moved
        result['message'] = message
        return result
    # route per-run running stop actions
    if qaction in ['stop_to_pending', 'stop_to_complete',
                   'stop_to_failed']:
        stop_states = dict()
        stop_states['stop_to_pending'] = QUEUE_PENDING_DIR
        stop_states['stop_to_complete'] = QUEUE_COMPLETE_DIR
        stop_states['stop_to_failed'] = QUEUE_FAILED_DIR
        stopped, moved, message = _stop_one_running(params, qid,
                                                    stop_states[qaction])
        result['success'] = moved == 1
        result['stopped'] = stopped
        result['moved'] = moved
        result['failed'] = int(moved == 0)
        result['message'] = message
        return result
    # route bulk failed/complete actions
    if qaction == 'move_all_failed_to_pending':
        moved = _move_all_state_to_pending(params, QUEUE_FAILED_DIR)
        result['success'] = True
        result['moved'] = moved
        msg = 'Queue: Moved {0} failed task(s) to pending'
        result['message'] = msg.format(moved)
        return result
    if qaction == 'move_all_complete_to_pending':
        moved = _move_all_state_to_pending(params, QUEUE_COMPLETE_DIR)
        result['success'] = True
        result['moved'] = moved
        msg = 'Queue: Moved {0} complete task(s) to pending'
        result['message'] = msg.format(moved)
        return result
    # route stop-all-running action
    if qaction == 'stop_all_running':
        stopped, moved, failed = _stop_all_running(params)
        result['success'] = failed == 0
        result['stopped'] = stopped
        result['moved'] = moved
        result['failed'] = failed
        msg = 'Queue: Stopped {0}, moved {1}, failed {2}'
        result['message'] = msg.format(stopped, moved, failed)
        return result
    # route stale running check
    if qaction == 'fail_stale_running':
        return fail_stale_running(params)
    # remaining action: clear pending
    removed = reset_queue(params, [QUEUE_PENDING_DIR])
    result['success'] = True
    result['moved'] = removed
    result['message'] = 'Queue: Cleared {0} pending task(s)'.format(removed)
    return result


def queue_action(params: ParamDict) -> None:
    """
    Action mode: run one explicit queue action from command line inputs

    Required input is --qaction. For per-run move actions, --qid is also
    required.

    :param params: ParamDict, the parameter dictionary of constants

    :return: None
    """
    # get action input
    qaction = str(params['INPUTS'].get('QACTION', 'None')).strip().lower()
    if drs_text.null_text(qaction, ['', 'None']):
        # error: Queue: action mode requires --qaction
        WLOG(params, 'error', textentry('09-513-00002'))
        return
    # get optional queue id
    qid = str(params['INPUTS'].get('QID', 'None')).strip()
    if drs_text.null_text(qid, ['', 'None']):
        qid = None
    # run the action core
    result = queue_action_core(params, qaction, qid)
    # report result
    if result['success']:
        WLOG(params, 'info', result['message'])
    else:
        WLOG(params, 'warning', result['message'], sublevel=2)


def _move_one_to_pending(params: ParamDict,
                         qid: Optional[str]) -> Tuple[int, str]:
    """
    Move a single complete/failed queue entry back to pending

    :param params: ParamDict, the parameter dictionary of constants
    :param qid: str or None, queue id "{group}/{run_file}"

    :return: tuple, moved count and status message
    """
    # queue id is required for single-item actions
    if qid is None:
        return 0, 'Queue: move_to_pending requires --qid'
    # qid must have group/run format
    if '/' not in qid:
        return 0, 'Queue: Invalid qid "{0}"'.format(qid)
    group, run_file = qid.split('/', 1)
    queue_path = get_queue_path(params)
    # running tasks must not be moved this way
    running_path = os.path.join(queue_path, QUEUE_RUNNING_DIR,
                                group, run_file)
    if os.path.exists(running_path):
        msg = 'Queue: {0} is running - cannot move to pending'
        return 0, msg.format(qid)
    # try complete then failed
    moved = move_run_file(queue_path, group, run_file,
                          QUEUE_COMPLETE_DIR, QUEUE_PENDING_DIR)
    if not moved:
        moved = move_run_file(queue_path, group, run_file,
                              QUEUE_FAILED_DIR, QUEUE_PENDING_DIR)
    # report result
    if moved:
        return 1, 'Queue: {0} moved to pending'.format(qid)
    return 0, 'Queue: {0} not found in complete/failed'.format(qid)


def _move_all_state_to_pending(params: ParamDict, state: str) -> int:
    """
    Move all entries from one state back to pending

    :param params: ParamDict, the parameter dictionary of constants
    :param state: str, source state (complete or failed)

    :return: int, number of moved entries
    """
    queue_path = get_queue_path(params)
    entries = list_queue_entries(params, states=[state])
    moved = 0
    for entry in entries:
        ok = move_run_file(queue_path, entry['group'], entry['run'],
                           state, QUEUE_PENDING_DIR)
        moved = moved + int(ok)
    return moved


def _stop_one_running(params: ParamDict, qid: Optional[str],
                      to_state: str) -> Tuple[int, int, str]:
    """
    Stop one running task and move it to the requested destination

    :param params: ParamDict, the parameter dictionary of constants
    :param qid: str or None, queue id "{group}/{run_file}"
    :param to_state: str, destination state after stopping the task

    :return: tuple, stopped count, moved count and status message
    """
    # queue id is required for single-item running actions
    if qid is None:
        return 0, 0, 'Queue: running stop action requires --qid'
    # queue id must contain the group and run file
    if '/' not in qid:
        return 0, 0, 'Queue: Invalid qid "{0}"'.format(qid)
    # validate the destination state
    valid_states = [QUEUE_PENDING_DIR, QUEUE_COMPLETE_DIR, QUEUE_FAILED_DIR]
    if to_state not in valid_states:
        msg = 'Queue: Invalid running stop destination "{0}"'
        return 0, 0, msg.format(to_state)
    # split the queue id and locate the running yaml file
    group, run_file = qid.split('/', 1)
    queue_path = get_queue_path(params)
    run_path = os.path.join(queue_path, QUEUE_RUNNING_DIR, group, run_file)
    if not os.path.exists(run_path):
        return 0, 0, 'Queue: {0} not found in running'.format(qid)
    sargs = [params, queue_path, group, run_file, to_state]
    stopped, moved = _stop_running_entry(*sargs)
    if moved:
        msg = 'Queue: {0} stopped -> {1}'
        return stopped, 1, msg.format(qid, to_state)
    return stopped, 0, 'Queue: could not stop {0}'.format(qid)


def _stop_running_entry(params: ParamDict, queue_path: str, group: str,
                        run_file: str, to_state: str) -> Tuple[int, int]:
    """
    Move one running task to to_state and then kill its process

    The process is stopped and the entry moved while holding the queue lock.

    :param params: ParamDict, the parameter dictionary of constants
    :param queue_path: str, absolute path to the queue directory
    :param group: str, the group directory name
    :param run_file: str, the run yaml file name
    :param to_state: str, the destination state

    :return: tuple, stopped count (0/1) and moved count (0/1)
    """
    run_path = os.path.join(queue_path, QUEUE_RUNNING_DIR, group, run_file)
    with QueueLock(params):
        try:
            run_dict = base.load_yaml(run_path, default=dict())
            pid = run_dict.get('pid')
            pid_host = run_dict.get('pid_host')
        except Exception:
            return 0, 0
        if pid_host not in [None, socket.gethostname()]:
            return 0, 0
        stopped = 0
        if pid is not None and not drs_text.null_text(pid, ['', 'None']):
            try:
                killed = _kill_pid(int(pid))
            except (TypeError, ValueError):
                killed = False
            if not killed:
                return 0, 0
            stopped = 1
        moved = move_run_file(queue_path, group, run_file,
                              QUEUE_RUNNING_DIR, to_state)
    return stopped, int(moved)


def _set_task_pid(task: Dict[str, str], pid: Optional[int]) -> None:
    """
    Store/remove a running process pid in the task yaml file

    :param task: dictionary, queue task dictionary
    :param pid: int or None, pid to store (None removes pid key)

    :return: None
    """
    claim = task.get('progress_claim')
    queue_path = task.get('queue_path')
    if claim and queue_path:
        lock_params = ParamDict()
        lock_params['QUEUE.PATH'] = queue_path
        lock_params['PATH.OTHER'] = ''
        try:
            with QueueLock(lock_params):
                _update_task_pid(task, pid)
        except (OSError, QueueLockError):
            return
    else:
        _update_task_pid(task, pid)


def _update_task_pid(task: Dict[str, str], pid: Optional[int]) -> None:
    """Update a task PID only while its recorded claim still matches.

    :param task: Queue task dictionary.
    :param pid: PID to store, or None to remove it.
    :return: None.
    """
    run_path = task.get('run_path')
    if run_path is None:
        return
    if not os.path.exists(run_path):
        return
    try:
        run_dict = base.load_yaml(run_path, default=dict())
        claim = task.get('progress_claim')
        if claim and run_dict.get('progress_claim') != claim:
            return
        if pid is None:
            if 'pid' in run_dict:
                del run_dict['pid']
            if 'pid_host' in run_dict:
                del run_dict['pid_host']
        else:
            run_dict['pid'] = int(pid)
            run_dict['pid_host'] = socket.gethostname()
        base.write_yaml(run_dict, run_path + '.tmp', width=float('inf'))
        os.replace(run_path + '.tmp', run_path)
    except Exception:
        return


def _kill_pid(pid: int) -> bool:
    """
    Try to terminate one pid cleanly then force kill if needed

    Tasks are started in their own session, so when the pid leads a
    process group the whole group is signalled (the shell, the recipe
    and any multiprocessing children it started)

    :param pid: int, process id

    :return: bool, True if process is gone after kill attempts
    """
    # process already gone counts as success
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    # signal the whole process group if the pid leads one
    try:
        group = os.getpgid(pid) == pid
    except ProcessLookupError:
        return True

    def _signal(sig: int) -> Optional[bool]:
        """Signal the process or its group and report immediate status."""
        try:
            if group:
                os.killpg(pid, sig)
            else:
                os.kill(pid, sig)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        return None

    def _wait_gone(n_checks: int) -> Optional[bool]:
        """Check whether a process exits within a bounded number of polls."""
        for _ in range(n_checks):
            time.sleep(0.1)
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            except PermissionError:
                return False
        return None

    # send TERM first and allow a short grace period
    # escalate to KILL if the process ignores SIGTERM
    for sig, n_checks in [(signal.SIGTERM, 20), (signal.SIGKILL, 20)]:
        result = _signal(sig)
        if result is not None:
            return result
        result = _wait_gone(n_checks)
        if result is not None:
            return result
    return False


def _stop_all_running(params: ParamDict) -> Tuple[int, int, int]:
    """
    Stop all running tasks and move them back to pending

    :param params: ParamDict, the parameter dictionary of constants

    :return: tuple, stopped count, moved count, failed count
    """
    queue_path = get_queue_path(params)
    entries = list_queue_entries(params, states=[QUEUE_RUNNING_DIR])
    stopped, moved, failed = 0, 0, 0
    # Stop and account for each snapshot entry independently.
    for entry in entries:
        sargs = [params, queue_path, entry['group'], entry['run'],
                 QUEUE_PENDING_DIR]
        n_stopped, n_moved = _stop_running_entry(*sargs)
        stopped += n_stopped
        moved += n_moved
        failed += 1 - n_moved
    return stopped, moved, failed


# =============================================================================
# Define worker functions
# =============================================================================
def _run_item_to_dict(run_item: Any, group_dirname: str,
                      drs_group: Optional[str] = None) -> Dict[str, Any]:
    """
    Convert a Run instance into a plain dictionary for the queue yaml file

    :param run_item: Run instance, the run item to convert
    :param group_dirname: str, the name of the group directory this run
                          item belongs to
    :param drs_group: str or None, the apero_processing group (DRS.GROUP)

    :return: dictionary, the queue yaml dictionary
    """
    # construct the queue dictionary (order here is the order in the yaml)
    queue_dict = dict()
    queue_dict['recipe'] = str(run_item.recipename)
    queue_dict['shortname'] = str(run_item.shortname)
    queue_dict['obs_dir'] = str(run_item.obs_dir)
    queue_dict['args'] = _sanitize_value(run_item.kwargs)
    queue_dict['runstring'] = str(run_item.runstring)
    queue_dict['is_reference'] = bool(run_item.reference)
    queue_dict['group'] = str(group_dirname)
    queue_dict['drs_group'] = drs_group
    queue_dict['state'] = QUEUE_STATE_PENDING
    queue_dict['priority'] = int(run_item.priority)
    # return the queue dictionary
    return queue_dict


def _sanitize_value(value: Any) -> Any:
    """
    Sanitize a value so it can be written to a yaml file

    Basic python types (str, int, float, bool, None) are kept as they are,
    dictionaries / lists / tuples are sanitized recursively and any other
    type is converted to its string representation

    :param value: Any, the value to sanitize

    :return: Any, the sanitized value (yaml safe)
    """
    # basic types are yaml safe as they are
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    # sanitize dictionaries recursively
    if isinstance(value, dict):
        return {str(key): _sanitize_value(value[key]) for key in value}
    # sanitize lists/tuples/sets recursively (always return a list)
    if isinstance(value, (list, tuple, set)):
        return [_sanitize_value(item) for item in value]
    # any other type is converted to its string representation
    return str(value)


def _get_state_filter(params: ParamDict) -> List[str]:
    """
    Get the queue state filter from user inputs (--qstate argument)

    :param params: ParamDict, the parameter dictionary of constants

    :return: list of strings, the queue states to act on (defaults to
             all states if --qstate is not set or set to 'all')
    """
    # default to all states
    states = list(QUEUE_SUB_DIRS)
    # check for the qstate user input
    if 'INPUTS' in params:
        if 'QSTATE' in params['INPUTS']:
            value = params['INPUTS']['QSTATE']
            # only use non-null and non-'all' values
            if not drs_text.null_text(value, ['', 'None', 'All']):
                value = str(value).lower()
                # only accept valid states
                if value in QUEUE_SUB_DIRS:
                    states = [value]
    # return the state filter
    return states


def _get_status_rows(params: ParamDict, default: int) -> int:
    """
    Get the number of rows per page for status mode (from the --rows
    command line argument if set, otherwise the given default)

    :param params: ParamDict, the parameter dictionary of constants
    :param default: int, the default number of rows per page

    :return: int, the number of rows per page (always >= 1)
    """
    # start with the default
    rows = default
    # check for the rows user input
    if 'INPUTS' in params:
        if 'ROWS' in params['INPUTS']:
            value = params['INPUTS']['ROWS']
            # only use non-null values
            if not drs_text.null_text(value, ['', 'None']):
                try:
                    rows = int(value)
                except (TypeError, ValueError):
                    wargs = [value, default]
                    # warning: Queue: Invalid --rows value "{0}" - using default
                    #     ({1})
                    WLOG(params, 'warning',
                         textentry('10-513-00008', args=wargs), sublevel=1)
    # rows must be at least 1
    return max(rows, 1)


def _ask(question: str) -> str:
    """
    Ask the user a question and return their (string) answer

    :param question: str, the question to ask

    :return: str, the user's answer ('' if input is not possible)
    """
    # deal with input not being possible (e.g. non-interactive)
    try:
        return input(question)
    except (EOFError, KeyboardInterrupt):
        return ''


def _ask_int(question: str, default: int, minimum: int = 1) -> int:
    """
    Ask the user for an integer (with a default and a minimum value)

    :param question: str, the question to ask
    :param default: int, the value used if the user just presses enter
    :param minimum: int, the minimum allowed value

    :return: int, the user's answer (or the default)
    """
    # loop until we get a valid answer
    while True:
        # ask the question
        user_input = _ask(question).strip()
        # blank input means use the default
        if len(user_input) == 0:
            return max(default, minimum)
        # try to convert the answer to an integer
        try:
            value = int(user_input)
        except ValueError:
            # log: Invalid integer - please try again
            print(textentry('40-513-00019'))
            continue
        # enforce the minimum value
        if value < minimum:
            wargs = [minimum]
            # log: Value must be >= {0} - please try again
            print(textentry('40-513-00018', args=wargs))
            continue
        # return the valid value
        return value


def _print_status_page(entries: List[Dict[str, str]], position: int,
                       page: int, state_colors: Dict[str, str],
                       colors: Any) -> None:
    """
    Print one page of the queue status pager

    :param entries: list of dictionaries, the queue entries (from
                    list_queue_entries)
    :param position: int, the index of the first entry to show
    :param page: int, the number of entries to show per page
    :param state_colors: dictionary, mapping state name to colour code
    :param colors: Colors instance, for header/end colour codes

    :return: None, prints to standard output
    """
    # work out the end of the page
    end = min(position + page, len(entries))
    # print the page header (shows where we are in the list)
    header = '\nN={0}-{1} of {2} entries'
    print(colors.header + header.format(position, end - 1, len(entries))
          + colors.endc)
    # keep track of the current group (to separate groups nicely)
    current_group = None
    # loop around the entries in this page
    for it in range(position, end):
        # get this entry
        entry = entries[it]
        # print a group separator when the group changes
        if entry['group'] != current_group:
            current_group = entry['group']
            print(colors.bold + '  ' + current_group + colors.endc)
        # get the colour for this state
        color = state_colors.get(entry['state'], '')
        # print the entry (index, state, run file name)
        eargs = [color, it, entry['state'].upper(), entry['run'],
                 colors.endc]
        print('{0}    [{1}] {2:<9} {3}{4}'.format(*eargs))


def _progress(
    progress: Optional[Callable[[str], None]], message: str
) -> None:
    """
    Send a progress message to an optional callback

    :param progress: callable or None, the progress callback
    :param message: str, the message to send

    :return: None
    """
    if progress is not None:
        progress(message)


def _task_label(run_file: str, shortname: Optional[str] = None) -> str:
    """
    Short human readable label for a queue task (e.g. "EXT #12")

    :param run_file: str, the run yaml file name
    :param shortname: str or None, the recipe shortname

    :return: str, the label
    """
    number = run_file.replace('APERO-QUEUE-RUN-', '').replace('.yaml', '')
    try:
        number = str(int(number))
    except ValueError:
        pass
    if shortname:
        return '{0} #{1}'.format(shortname, number)
    return '#{0}'.format(number)


def _run_task(task: Dict[str, Any]) -> Tuple[str, bool, str]:
    """
    Run a single queue task (executes the runstring in a shell)

    Success requires both a zero exit code and the absence of the apero
    "has NOT been successfully completed" log signature in the output

    :param task: dictionary, the task with keys 'group', 'run_file',
                 'run_path', 'log_path', 'runstring' and 'shortname'

    :return: tuple, 1. the run file name, 2. bool True if the task was
             successful, 3. str the tail of the task output (for
             reporting failures)
    """
    # run the queue command in a shell (all output goes to the task log
    #   so the queue gui can stream it while the task runs)
    command = _build_task_command(task)
    log_path = task['log_path']
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    # unbuffered python output so the log is written line by line
    qid = '{0}/{1}'.format(task['group'], task['run_file'])
    with contextlib.ExitStack() as stack:
        claim = task.get('progress_claim')
        if claim and task.get('queue_path'):
            lock = drs_queue_stats.queue_lock(task['queue_path'])
        else:
            lock = contextlib.nullcontext()
        with lock:
            if claim:
                current = _load_run_yaml(task['run_path'])
                if current is None or current.get('progress_claim') != claim:
                    return task['run_file'], False, ''
            env = drs_queue_stats.progress_environment(
                task.get('stats_dir'), qid, claim,
                stream_progress=task.get('stream_progress'),
                stream_plots=task.get('stream_plots'))
            env['PYTHONUNBUFFERED'] = '1'
            env.pop(apero_base.DRS_GROUP_ENV, None)
            if not drs_text.null_text(task.get('drs_group'), ['', 'None']):
                env[apero_base.DRS_GROUP_ENV] = str(task['drs_group'])
            logfile = stack.enter_context(open(log_path, 'w'))
            process = subprocess.Popen(command, shell=True, stdout=logfile,
                                       stderr=subprocess.STDOUT, env=env,
                                       start_new_session=True)
            drs_queue_stats.publish_progress(env, qid)
            if claim:
                _update_task_pid(task, process.pid)
            else:
                _set_task_pid(task, process.pid)
        monitor = drs_queue_stats.TaskMonitor(
            task.get('stats_dir'), qid, task.get('shortname', ''),
            recipe=task.get('recipe', ''), mode='run', claim=claim)
        monitor.begin(process.pid)
        try:
            process.wait()
        except KeyboardInterrupt:
            # tasks are in their own session so Ctrl+C does not reach them
            _kill_pid(process.pid)
            monitor.finish(-2, success=False)
            raise
    # the pid is left in the yaml: rewriting it here could race a stop
    #   action that has just moved the file out of running
    # success requires a zero return code
    success = process.returncode == 0
    # scan the log for the apero failure signature (keeping the tail)
    tail_lines = collections.deque(maxlen=10)
    with open(log_path, 'r', errors='replace') as logfile:
        for line in logfile:
            tail_lines.append(line.rstrip('\n'))
            if QUEUE_FAIL_SIGNATURE in line:
                success = False
    tail = '\n'.join(tail_lines)
    monitor.finish(process.returncode, success=success)
    # return the run file name, success flag and output tail
    return task['run_file'], success, tail


def _execute_tasks(params: ParamDict, tasks: List[Dict[str, Any]],
                   cores: int, mpmode: str,
                   progress: Optional[Callable[[str], None]] = None,
                   cancel: Optional[threading.Event] = None
                   ) -> Dict[str, bool]:
    """
    Execute a list of queue tasks (linear or in parallel based on mpmode)

    :param params: ParamDict, the parameter dictionary of constants
    :param tasks: list of dictionaries, the tasks to run (each with keys
                  'group', 'run_file', 'runstring' and 'shortname')
    :param cores: int, the number of cores to use (for pool/process)
    :param mpmode: str, the multiprocessing mode ('process', 'pool' or
                   'linear')
    :param progress: callable or None, receives a message as each task
                     starts and finishes
    :param cancel: threading.Event or None, when set no further tasks are
                   started (linear mode)

    :return: dictionary, mapping run file name to success (bool)
    """
    # storage of results (run file name -> success)
    results = dict()
    labels = {task['run_file']: _task_label(task['run_file'],
                                            task['shortname'])
              for task in tasks}
    run_paths = {task['run_file']: task['run_path'] for task in tasks}
    starts = dict()
    halted = threading.Event()
    protected = {task['run_file']: _stops_on_failure(task)
                 for task in tasks}

    def _started(task: Dict[str, str]) -> None:
        """Record a task start and notify the optional progress callback."""
        starts[task['run_file']] = time.time()
        _progress(progress, 'START {0}'.format(labels[task['run_file']]))

    def _finished(run_file: str, success: bool, tail: str) -> None:
        """Record task completion and report failures with log context."""
        results[run_file] = success
        # Protected failures stop later starts in linear mode.
        if not success and protected[run_file]:
            halted.set()
        duration = time.time() - starts.get(run_file, time.time())
        status = 'DONE  ' if success else 'FAILED'
        # a stop action moves the task out of running before killing it
        if not success and not os.path.exists(run_paths[run_file]):
            status = 'STOPPED'
        msg = '{0} {1} ({2:.0f} s) [{3}/{4} finished]'
        _progress(progress, msg.format(status, labels[run_file], duration,
                                       len(results), len(tasks)))
        # report failures (with the output tail)
        if status == 'FAILED':
            wargs = [run_file, tail]
            # warning: Queue: Task {0} FAILED: \n {1}
            WLOG(params, 'warning', textentry('10-513-00007', args=wargs),
                 sublevel=2)
    # -------------------------------------------------------------------------
    # linear mode: run tasks one after the other
    if mpmode == 'linear' or cores == 1 or len(tasks) == 1:
        # loop around tasks
        for t_it, task in enumerate(tasks):
            if halted.is_set():
                break
            if cancel is not None and cancel.is_set():
                break
            # a stop action moved the remaining claimed tasks out of running
            if not os.path.exists(task['run_path']):
                _progress(progress, 'SKIP  {0} (stopped before start)'.format(
                    labels[task['run_file']]))
                continue
            command = _build_task_command(task)
            # log which task we are running
            margs = [task['shortname'], t_it + 1, len(tasks)]
            # log: Queue: Running {0} [{1}/{2}]
            WLOG(params, '', textentry('40-513-00037', args=margs))
            WLOG(params, '', '\t{0}'.format(command), wrap=False)
            # run the task
            _started(task)
            _finished(*_run_task(task))
        if halted.is_set():
            unstarted = [task['group'] + '/' + task['run_file']
                         for task in tasks
                         if task['run_file'] not in results]
            release_running(params, unstarted)
        # return the results
        return results
    # all claimed tasks start at once (never more claimed than cores)
    for task in tasks:
        _started(task)
    # -------------------------------------------------------------------------
    # pool mode: use a multiprocessing pool
    if mpmode == 'pool':
        # deferred import (only needed for parallel modes)
        from multiprocessing import get_context
        # use fork-based pool (same as drs_processing pool mode)
        with get_context('fork').Pool(cores) as pool:
            for output in pool.imap_unordered(_run_task, tasks):
                _finished(*output)
    # -------------------------------------------------------------------------
    # process mode: use individual processes (chunked by cores)
    else:
        # deferred imports (only needed for parallel modes)
        from multiprocessing import Process, Manager
        # shared storage for the process results
        manager = Manager()
        shared = manager.list()

        # small wrapper to push results into the shared list
        def _process_target(_task: Dict[str, str], _shared: Any) -> None:
            """Run one task in a child process and store its result."""
            _shared.append(_run_task(_task))
        # run the tasks in chunks of size cores
        n_reported = 0
        for c_it in range(0, len(tasks), cores):
            # storage of processes in this chunk
            procs = []
            # start a process for each task in this chunk
            for task in tasks[c_it:c_it + cores]:
                proc = Process(target=_process_target,
                               args=(task, shared))
                proc.start()
                procs.append(proc)
            # report tasks as they finish until the chunk is done
            while True:
                alive = any(proc.is_alive() for proc in procs)
                outputs = list(shared)
                for output in outputs[n_reported:]:
                    _finished(*output)
                n_reported = len(outputs)
                if not alive:
                    break
                time.sleep(0.5)
            for proc in procs:
                proc.join()
        # catch results appended after the last poll
        for output in list(shared)[n_reported:]:
            _finished(*output)
    # return the results
    return results


def _build_task_command(task: Dict[str, str]) -> str:
    """
    Construct the shell command used to execute one queue task

    Queue task runstrings are wrapped with apero_execute.py in v0.8.

    :param task: dictionary, the task with key 'runstring'

    :return: str, command to execute in a shell
    """
    # normalize the stored runstring
    runstring = str(task['runstring']).strip()
    # avoid double-prefixing already wrapped commands
    if runstring.startswith('apero_execute.py '):
        return runstring
    # wrap all queue recipe calls with apero_execute.py
    return 'apero_execute.py {0}'.format(runstring)


def _write_batch_script(params: ParamDict, template: Dict[str, Any],
                        group: str, batch_runs: List[str], batch_it: int,
                        out_dirs: Dict[str, str],
                        dry_run: bool = False,
                        run_records: Optional[Dict[str, Any]] = None,
                        stream_progress: Optional[bool] = None,
                        stream_plots: Optional[bool] = None) -> str:
    """
    Write a single sbatch script for a set of queue tasks

    Each runstring is followed by a call to "apero_queue.py system" which
    moves the task from running to complete/failed as soon as the task
    finishes (this is how batch mode knows when tasks are done)

    :param params: ParamDict, the parameter dictionary of constants
    :param template: dictionary, the batch template (from init mode)
    :param group: str, the group directory name these tasks belong to
    :param batch_runs: list of strings, the run yaml file names to put in
                       this batch script
    :param batch_it: int, the index of this batch script (used in the
                     script/job name)
    :param out_dirs: dictionary, the output directory paths (from
                     setup_output_directories)
    :param dry_run: bool, if True print commands and do not execute
    :param run_records: Task records captured while holding the queue lock.
    :param stream_progress: Override progress recording, or env default.
    :param stream_plots: Override plot streaming, or env default.

    :return: str, the absolute path to the written batch script
    """
    # get the queue path
    queue_path = get_queue_path(params)
    # construct the job name (template prefix + group + batch number)
    job_name = '{0}_{1}_B{2:04d}'.format(template['job_name'], group,
                                         batch_it)
    # construct the script file name and path
    script_name = '{0}-BATCH-{1:04d}-{2}.sbatch'.format(
        group, batch_it, uuid.uuid4().hex)
    script_path = os.path.join(out_dirs['scripts'], script_name)
    # -------------------------------------------------------------------------
    # build the sbatch header lines
    lines = ['#!/bin/bash']
    lines.append('#SBATCH --time={0}'.format(template['time']))
    lines.append('#SBATCH --nodes={0}'.format(template['nodes']))
    lines.append('#SBATCH --cpus-per-task={0}'
                 ''.format(template['cpus_per_task']))
    lines.append('#SBATCH --mem={0}'.format(template['mem']))
    # only add the account if one was given
    if len(str(template['account'])) > 0:
        lines.append('#SBATCH --account={0}'.format(template['account']))
    lines.append('#SBATCH --job-name={0}'.format(job_name))
    lines.append('#SBATCH --output={0}'
                 ''.format(os.path.join(out_dirs['logs'], '%j_%x.out')))
    lines.append('#SBATCH --error={0}'
                 ''.format(os.path.join(out_dirs['errors'], '%j_%x.err')))
    # only add the email settings if an email address was given
    if len(str(template['mail_user'])) > 0:
        lines.append('#SBATCH --mail-user={0}'
                     ''.format(template['mail_user']))
        lines.append('#SBATCH --mail-type={0}'
                     ''.format(template['mail_type']))
    lines.append('')
    # -------------------------------------------------------------------------
    # add the activation script lines (environment setup)
    lines.append('echo "RUNNING: activation scripts"')
    for act_line in template['activation']:
        lines.append('echo "{0}"'.format(act_line.replace('"', '\\"')))
        lines.append(act_line)
    lines.append('')
    # -------------------------------------------------------------------------
    # add the runstrings (or dry-run echoes)
    # unbuffered python output lets the queue gui stream task logs live
    lines.append('export PYTHONUNBUFFERED=1')
    # Dry-run reads pending entries; claimed batch tasks live in running.
    state_dir = QUEUE_PENDING_DIR if dry_run else QUEUE_RUNNING_DIR
    if run_records is None:
        run_records = dict()
        for run_file in batch_runs:
            run_path = os.path.join(queue_path, state_dir, group, run_file)
            run_records[run_file] = base.load_yaml(run_path)
    for r_it, run_file in enumerate(batch_runs):
        # read the queue yaml to get the runstring and shortname
        run_dict = run_records[run_file]
        # construct the queue id for this task (group/run_file)
        qid = '{0}/{1}'.format(group, run_file)
        # add the echo line (shows progress in the batch log)
        eargs = [run_dict['shortname'], r_it + 1, len(batch_runs)]
        message = 'Running: {0} [{1}/{2}]'.format(*eargs)
        lines.append('echo ' + shlex.quote(message))
        # in dry-run mode we only show what command would be executed
        if dry_run:
            command = _build_task_command(run_dict)
            message = 'Would have run: {0}'.format(command)
            lines.append('echo ' + shlex.quote(message))
        else:
            claim = str(run_dict['progress_claim'])
            start = _system_command(queue_path, qid, 'start', claim)
            lines.append('if ! {0}; then exit 1; fi'.format(
                shlex.join(start)))
            # add the runstring itself (output also teed to the task log)
            log_path = get_task_log_path(queue_path, group, run_file)
            task_command = _build_task_command(run_dict)
            command = _with_drs_group(task_command,
                                      run_dict.get('drs_group'))
            command = _monitored_command(command, queue_path, qid,
                                         str(run_dict['shortname']),
                                         str(run_dict.get('recipe', '')),
                                         'batch', claim,
                                         stream_progress=stream_progress,
                                         stream_plots=stream_plots)
            lines.extend(_shell_logged_command(command, log_path))
            # add the apero_queue system call (moves the task to
            #   complete/failed based on the exit code of the runstring)
            lines.append('if [ $task_status -eq 0 ]; then')
            result = _system_command(queue_path, qid, 'success', claim)
            lines.append('    ' + shlex.join(result))
            lines.append('else')
            result = _system_command(queue_path, qid, 'failed', claim)
            lines.append('    ' + shlex.join(result))
            lines.append('fi')
            if _stops_on_failure(run_dict):
                # Return the rest of a protected batch to pending on failure.
                remaining = dict()
                for name in batch_runs[r_it + 1:]:
                    record = run_records[name]
                    remaining[group + '/' + name] = record['progress_claim']
                lines.extend(_failure_script_lines(queue_path, remaining))
        lines.append('')
    # -------------------------------------------------------------------------
    # write the batch script to disk
    with open(script_path, 'w') as sfile:
        sfile.write('\n'.join(lines))
    # make the script executable
    os.chmod(script_path, 0o755)
    # return the script path
    return script_path


# =============================================================================
# Start of code
# =============================================================================
# Main code here
if __name__ == "__main__":
    # ----------------------------------------------------------------------
    # print 'Hello World!'
    print("Hello World!")

# =============================================================================
# End of code
# =============================================================================


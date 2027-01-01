#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO processing queue GUI functionality

Provides a browser based dashboard for the APERO processing queue
(apero_queue.py gui). The dashboard shows the queue status (coloured by
state, filterable, sortable, paginated) and has action buttons to run
the next task(s), create/submit batch scripts, reset the queue and edit
the batch template settings.

The module is split into three layers so it can be reused elsewhere
(e.g. pushed through flask in apero_ri in the future):

    1. content functions: return plain (JSON-able) dictionaries or html
       strings (get_status_data, get_template_data, set_template_data,
       render_dashboard)
    2. action functions: perform queue actions and return plain
       dictionaries (action_run, action_batch, action_reset)
    3. server layer: a thin stdlib http.server wrapper that maps routes
       to the content/action functions (queue_gui) - flask can replace
       this layer without touching layers 1 and 2

Created on 2026-08-31

@author: cook
"""
import ast
import contextlib
import datetime
import getpass
import hashlib
import html as html_mod
import importlib.util
import json
import os
import pickle
import re
import shlex
import shutil
import socket
import stat
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional, Tuple, Type
from urllib.parse import parse_qs, urlparse

import yaml

from aperocore.base import base
from aperocore.constants import param_functions
from aperocore.core import drs_log
from aperocore.core import drs_text
from aperocore import drs_lang
from aperocore.gui import files as gui_files
from aperocore.gui import progress_tree as gui_progress_tree
from aperocore.gui import webapp as gui_webapp
from apero.base import base as apero_base
from apero.tools.module.processing import drs_queue
from apero.tools.module.processing import drs_queue_diagnostics
from apero.tools.module.processing import drs_queue_procs
from apero.tools.module.processing import drs_queue_progress_plan
from apero.tools.module.processing import drs_queue_server
from apero.tools.module.processing import drs_queue_stats

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.processing.drs_queue_gui.py'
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
# get the parameter dictionary
ParamDict = param_functions.ParamDict
# define the default host for the gui server (localhost only for safety)
GUI_DEFAULT_HOST = '127.0.0.1'
# apero_processing options the gui never exposes (queue mode is forced)
GUI_GENERATE_HIDDEN = ['queue_mode']
# the parts apero_reset.py can reset on their own (--only_{part})
GUI_RESET_PARTS = ['assets', 'tmp', 'red', 'calib', 'tellu', 'log', 'plot',
                   'run', 'lbl', 'out', 'other', 'queue']
# directory (inside PATH.OTHER) for generate/reset command output - kept
#    outside the queue and log directories as a reset removes those
GUI_JOB_DIR = 'queue_gui_jobs'
# number of trailing lines of command output sent to the gui
GUI_JOB_TAIL = 400
# regular expression for ANSI colour codes (stripped from activity log text)
ANSI_ESCAPE = re.compile(r'\x1B[@-_][0-?]*[ -/]*[@-~]')
# define the default port for the gui server
GUI_DEFAULT_PORT = 8090
# seconds between squeue checks while a slurm-only generate/reset job runs
GUI_SLURM_POLL = 10
# seconds a finished Slurm job may lack its exit code file (shared fs lag)
GUI_SLURM_GONE_GRACE = 60
# Slurm job log names: %A_%a_%x (chain arrays) or %j_%x (batch)
JOB_LOG_NAME = re.compile(r'^(\d+)(?:_(\d+))?_(.*)$')
# leading apero log time stamp (first/last give a job's start/end)
JOB_LOG_TIME = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)')
# result line printed by "apero_queue.py system" in batch/chain scripts
JOB_LOG_RESULT = re.compile(r'^QUEUE: (\S+/\S+) --> (\w+)')
# lines in a Slurm .err file worth flagging (time limit, oom, crashes)
JOB_ERR_PROBLEM = re.compile(r'error|traceback|killed|cancelled|denied',
                             re.IGNORECASE)
# parsed job log summaries keyed by (path, parser) -> ((size, mtime), value)
JOB_LOG_CACHE: Dict[Any, Any] = dict()
# define the number of ports to try if the default port is taken
GUI_PORT_ATTEMPTS = 50
# define the default number of rows per page in the status table
GUI_DEFAULT_ROWS = 100
# define the maximum number of entries for which we read the yaml files
#    to add detail columns (priority/recipe/runstring) to the table
#    (above this limit reading every yaml would be too slow - 600K+)
GUI_DETAIL_LIMIT = 10000
# define the maximum number of activity log messages kept in memory
GUI_MAX_MESSAGES = 200
# define the maximum number of task log bytes sent in one response (the
#    first request for a large log only gets the tail)
GUI_LOG_MAX_BYTES = 5 * 1024 * 1024
GUI_PROGRESS_MAX_BYTES = 256 * 1024
GUI_PROGRESS_POINTER_BYTES = 4096
GUI_PROGRESS_ATTEMPT = re.compile(r'^[0-9a-f]{32}\.jsonl$')
GUI_PLOT_ATTEMPT = re.compile(r'[0-9a-f]{32}')
GUI_PLOT_FILENAME = re.compile(r'[A-Za-z0-9_+-][A-Za-z0-9_.+-]{0,127}\.png')
GUI_PLOT_INDEX_NAME = 'index.jsonl'
GUI_PLOT_INDEX_BYTES = 1024 * 1024
GUI_PLOT_MAX_COUNT = 500
GUI_PLOT_INVENTORY_MAX = 10000
GUI_PLOT_MAX_BYTES = 10 * 1024 * 1024
GUI_PLOT_FIGURE_MAX_BYTES = 20 * 1024 * 1024
GUI_PLOT_RUN_BYTES = 1024 * 1024
GUI_SOURCE_MAX_BYTES = 2 * 1024 * 1024
APERO_SOURCE_ROOT = os.path.realpath(os.path.dirname(
    os.path.dirname(apero_base.__file__)))
CORE_SOURCE_ROOT = os.path.realpath(os.path.dirname(
    os.path.dirname(base.__file__)))
# define the fields of the batch template shown in the settings panel
GUI_TEMPLATE_FIELDS = ['time', 'nodes', 'cpus_per_task', 'mem',
                       'account', 'job_name', 'mail_user', 'mail_type']
# define the directory that stores the queue gui static templates
GUI_DIR = os.path.join(os.path.dirname(__file__), 'gui')
# define the dashboard html template path
GUI_TEMPLATE_PATH = os.path.join(GUI_DIR, 'queue_template.html')
# define the Info tab markdown (also included in the ARI apero_queue docs)
GUI_INFO_PATH = os.path.join(GUI_DIR, 'queue_info.md')
# define the icon shown in the top right corner (and the browser tab)
GUI_ICON_PATH = os.path.join(GUI_DIR, 'static', 'apero_icon.ico')
# define the route the icon is served at
GUI_ICON_ROUTE = '/static/apero_icon.ico'
# shared aperocore gui assets this page loads (served at /static/core/)
CORE_ASSET_ROUTE = '/static/core/'
# content types of the shared assets (by file extension)
CORE_ASSET_TYPES = {'.css': 'text/css', '.js': 'application/javascript'}
# queue id -> detail columns (priority/recipe/runstring) read from yaml
_DETAIL_CACHE: Dict[str, Dict[str, Any]] = dict()
_DETAIL_LOCK = threading.Lock()
# incremental reader + last aggregation of the task statistics
_STATS_READER = drs_queue_stats.StatsReader()
_STATS_CACHE: Dict[str, Any] = dict()
_STATS_LOCK = threading.Lock()
# number of time bins for the performance graphs
GUI_STATS_BINS = 400


def _load_gui_html_template() -> str:
    """
    Load the queue dashboard html template from disk

    :return: str, the html template text
    """
    try:
        with open(GUI_TEMPLATE_PATH, 'r', encoding='utf-8') as hfile:
            return hfile.read()
    except OSError:
        # provide a minimal fallback page if the template is missing
        lines = ['<!DOCTYPE html>', '<html><body>',
                 '<h1>APERO Queue</h1>',
                 '<p>Missing GUI template file:</p>',
                 '<pre>{0}</pre>'.format(GUI_TEMPLATE_PATH),
                 '</body></html>']
        return '\n'.join(lines)


def render_info_html(path: str = GUI_INFO_PATH) -> str:
    """
    Render the Info tab markdown (headings, bullet lists, paragraphs,
    inline code and bold) to html - see aperocore.gui.webapp

    :param path: str, the markdown file to render

    :return: str, the html for the Info tab
    """
    return gui_webapp.render_markdown_file(path)


# =============================================================================
# Define classes
# =============================================================================
class GuiState:
    """
    Shared state for the queue gui server

    Holds the busy flag (only one action runs at a time), the activity
    log messages and the worker thread for the current action
    """
    def __init__(self) -> None:
        """Initialize shared action, message, and cancellation state."""
        # whether an action is currently running
        self.busy = False
        self.active_action: Optional[str] = None
        # the activity log messages (most recent last)
        self.messages: List[str] = []
        self.activity_messages: Dict[str, List[str]] = dict(
            generate=[], run=[], actions=[])
        self.jobs: Dict[str, Dict[str, Any]] = dict()
        # the worker thread for the current action
        self.worker: Optional[threading.Thread] = None
        # set by "stop all running" so an active queue run starts nothing new
        self.cancel = threading.Event()
        # the current/last generate or reset command (see _start_job)
        self.job: Optional[Dict[str, Any]] = None
        # bumped whenever a command may have changed queue/run files so
        #   the browser knows to reload everything
        self.data_version = 0
        # lock protecting the state
        self._lock = threading.Lock()

    def add_message(self, message: str, channel: str = 'run') -> None:
        """
        Add a timestamped message to the activity log

        :param message: str, the message to add
        :param channel: str, the owning page: generate, run or actions
        :return: None.
        """
        with self._lock:
            # timestamp the message
            stamp = time.strftime('%H:%M:%S')
            self.messages.append('[{0}] {1}'.format(stamp, message))
            history = self.activity_messages[channel]
            history.append(self.messages[-1])
            del history[:-GUI_MAX_MESSAGES]
            # keep the log bounded
            if len(self.messages) > GUI_MAX_MESSAGES:
                self.messages = self.messages[-GUI_MAX_MESSAGES:]

    def start_action(self, name: str, target: Callable[..., Any],
                     args: tuple) -> bool:
        """
        Start an action in a background worker thread (if not busy)

        :param name: str, the name of the action (for the log)
        :param target: callable, the function to run
        :param args: tuple, the arguments to pass to the function

        :return: bool, True if the action was started (False if busy)
        """
        with self._lock:
            # refuse to start if an action is already running
            if self.busy:
                return False
            # mark as busy
            self.busy = True
            self.active_action = name
            self.cancel.clear()

        # define the worker wrapper (clears busy when done)
        def _worker() -> None:
            """Run one background action and release the busy state.

            :return: None. Records failures and clears the busy flag on exit.
            """
            try:
                target(*args)
            except Exception as gui_error:
                emsg = '{0} FAILED: {1}'
                channel = 'run'
                if name == 'Generate':
                    channel = 'generate'
                elif name in ['Reset', 'Batch', 'Chain']:
                    channel = 'actions'
                self.add_message(emsg.format(name, gui_error), channel)
            finally:
                with self._lock:
                    self.busy = False
                    self.active_action = None
        # start the worker thread
        self.worker = threading.Thread(target=_worker, daemon=True)
        self.worker.start()
        return True


# =============================================================================
# Define content functions (reusable by flask / apero_ri)
# =============================================================================
def get_status_data(params: ParamDict,
                    states: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Get the queue status as a plain (JSON-able) dictionary

    Detail columns (priority/recipe/runstring) are only added when the
    number of entries is below GUI_DETAIL_LIMIT (reading every yaml file
    would be too slow for very large queues)

    :param params: ParamDict, the parameter dictionary of constants
    :param states: list of strings or None, only include entries in
                   these states (None means all states)

    :return: dictionary with keys 'queue_path', 'generated', 'counts'
             (state -> count) and 'entries' (list of row dictionaries)
    """
    # gather the queue entries (fast - only lists files)
    entries = drs_queue.list_queue_entries(params, states=states)
    # work out whether we can afford to read the yaml files for details
    details = len(entries) <= GUI_DETAIL_LIMIT
    # -------------------------------------------------------------------------
    # build the table data (list of row dictionaries)
    data = []
    with _DETAIL_LOCK:
        cache = dict(_DETAIL_CACHE)
    for it, entry in enumerate(entries):
        # basic (listing only) information - always present
        row = dict()
        row['idx'] = it
        row['state'] = entry['state']
        row['group'] = entry['group']
        row['run'] = entry['run']
        row['qid'] = '{0}/{1}'.format(entry['group'], entry['run'])
        # detail information (yaml read once per qid - these fields do not
        #   change when a run file moves between states)
        if details:
            if row['qid'] not in cache:
                try:
                    run_dict = base.load_yaml(entry['path'])
                    cache[row['qid']] = dict(
                        priority=run_dict.get('priority', ''),
                        recipe=run_dict.get('recipe', ''),
                        runstring=run_dict.get('runstring', ''))
                except Exception as _:
                    # unreadable (or just moved) yaml - retry next refresh
                    cache[row['qid']] = None
            if cache[row['qid']] is not None:
                row.update(cache[row['qid']])
        # add the row to the table data
        data.append(row)
    # keep the cache bounded to the current queue (failed reads are retried)
    if details:
        current = {row['qid'] for row in data}
        with _DETAIL_LOCK:
            if states is None:
                _DETAIL_CACHE.clear()
            _DETAIL_CACHE.update({qid: value for qid, value in cache.items()
                                  if qid in current and value is not None})
    # -------------------------------------------------------------------------
    # build the counts per state
    counts = dict()
    for state in drs_queue.QUEUE_SUB_DIRS:
        counts[state] = sum(1 for ent in entries
                            if ent['state'] == state)
    # -------------------------------------------------------------------------
    # construct and return the status dictionary
    status = dict()
    status['queue_path'] = drs_queue.get_queue_path(params)
    status['generated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    status['counts'] = counts
    status['entries'] = data
    status['details'] = details
    status['now'] = time.time()
    groups = dict()
    for row in data:
        groups.setdefault(row['group'], set()).add(row['state'])
    finished = dict()
    for group, group_states in groups.items():
        if group_states.intersection(['pending', 'running']):
            continue
        timestamps = []
        for state in ['complete', 'failed']:
            directory = os.path.join(status['queue_path'], state, group)
            try:
                timestamps.append(os.path.getmtime(directory))
            except OSError:
                pass
        if timestamps:
            finished[group] = max(timestamps)
    status['group_finished'] = finished
    status['group_started'] = _group_starts(status['queue_path'], groups,
                                            finished)
    return status


def _group_starts(queue_path: str, groups: Dict[str, set],
                  finished: Dict[str, float]) -> Dict[str, float]:
    """Find when each started group claimed its first item.

    Groups without a start marker (queued before markers existed) use the
    finish time of the previous group, because groups run in order.

    :param queue_path: Queue root directory.
    :param groups: Item states keyed by group directory name.
    :param finished: Finish times keyed by finished group name.
    :return: Start times (unix seconds) keyed by started group name.
    """
    starts = dict()
    previous = None
    for group in sorted(groups):
        if groups[group] - {'pending'}:
            path = drs_queue.get_group_start_path(queue_path, group)
            try:
                starts[group] = os.path.getmtime(path)
            except OSError:
                if previous in finished:
                    starts[group] = finished[previous]
        previous = group
    return starts


def get_status_timings(params: ParamDict,
                       qids: List[str]) -> Dict[str, Dict[str, Any]]:
    """Read timestamps only for the visible status items.

    :param params: Current queue profile parameters.
    :param qids: Bounded list of queue item identifiers.
    :return: Item state, start time and finish time keyed by queue ID.
    """
    queue_path = drs_queue.get_queue_path(params)
    timings = dict()
    for qid in qids[:GUI_DETAIL_LIMIT]:
        parts = _split_qid(qid)
        if parts is None:
            continue
        for state in drs_queue.QUEUE_SUB_DIRS:
            path = os.path.join(queue_path, state, *parts)
            try:
                record = base.load_yaml(path)
                modified = os.path.getmtime(path)
            except (OSError, ValueError):
                continue
            if not isinstance(record, dict):
                continue
            started = record.get('queue_started')
            ended = record.get('queue_finished')
            if state == 'pending':
                started, ended = None, None
            elif state == 'running':
                started = started or modified
                ended = None
            else:
                ended = ended or modified
            timings[qid] = dict(state=state, started=started, finished=ended)
            break
    return timings


def _split_qid(qid: str) -> Optional[List[str]]:
    """
    Split and validate a queue id "{group}/{run_file}"

    :param qid: str, the queue id from the client

    :return: list [group, run_file] or None if the qid is not valid (we
             only accept plain queue names so no path can escape the
             queue directory)
    """
    parts = str(qid).split('/')
    if len(parts) != 2:
        return None
    group, run_file = parts
    if not group.startswith('APERO-QUEUE-GROUP-'):
        return None
    if not run_file.startswith('APERO-QUEUE-RUN-'):
        return None
    if not run_file.endswith('.yaml'):
        return None
    for part in parts:
        if '..' in part or '\\' in part or '\x00' in part:
            return None
    return [group, run_file]


def _pid_alive(pid: Any) -> bool:
    """
    Check whether a process id is still alive

    :param pid: Any, the pid (from the run yaml file)

    :return: bool, True if the process exists
    """
    try:
        os.kill(int(pid), 0)
    except (TypeError, ValueError, ProcessLookupError):
        return False
    except PermissionError:
        return True
    return True


def get_task_log(params: ParamDict, qid: str,
                 offset: int = -1) -> Dict[str, Any]:
    """
    Get (part of) the log of one queue task as a plain dictionary

    The log is read from byte "offset" onward. offset < 0 means a first
    read (only the last GUI_LOG_MAX_BYTES are sent for large logs). While
    a task is running only complete lines are sent so the client never
    receives half a line (or half an ANSI colour code).

    :param params: ParamDict, the parameter dictionary of constants
    :param qid: str, the queue id "{group}/{run_file}"
    :param offset: int, the byte offset to read from (-1 = first read)

    :return: dictionary with keys 'qid', 'state', 'pid', 'pid_host',
             'local', 'alive', 'exists', 'path', 'size', 'start',
             'offset', 'text', 'truncated', 'reset' and 'error'
    """
    out = dict(qid=qid, state=None, pid=None, pid_host=None, local=True,
               alive=False, exists=False, path='', size=0, start=0,
               offset=0, text='', truncated=False, reset=False,
               error=None)
    parts = _split_qid(qid)
    if parts is None:
        out['error'] = 'invalid queue id'
        return out
    group, run_file = parts
    queue_path = drs_queue.get_queue_path(params)
    # -------------------------------------------------------------------------
    # find the current state of the task (and its pid if running)
    for qstate in drs_queue.QUEUE_SUB_DIRS:
        run_path = os.path.join(queue_path, qstate, group, run_file)
        if os.path.exists(run_path):
            out['state'] = qstate
            break
    if out['state'] == drs_queue.QUEUE_RUNNING_DIR:
        try:
            run_dict = base.load_yaml(run_path, default=dict())
            out['pid'] = run_dict.get('pid')
            out['pid_host'] = run_dict.get('pid_host')
        except Exception as _:
            out['pid'] = None
        # a pid from another machine cannot be checked from here
        out['local'] = out['pid_host'] in [None, socket.gethostname()]
        if out['pid'] is not None and out['local']:
            out['alive'] = _pid_alive(out['pid'])
    # -------------------------------------------------------------------------
    # read the requested part of the log
    log_path = drs_queue.get_task_log_path(queue_path, group, run_file)
    growing = out['state'] == drs_queue.QUEUE_RUNNING_DIR
    return _read_log(out, log_path, offset, growing)


def _read_log(out: Dict[str, Any], log_path: str, offset: int,
              growing: bool) -> Dict[str, Any]:
    """
    Read (part of) a log file into a get_task_log style dictionary (the
    shared gui log reader - see aperocore.gui.webapp.read_log)

    :param out: dict, the response dictionary to fill
    :param log_path: str, the log file path
    :param offset: int, the byte offset to read from (-1 = first read)
    :param growing: bool, True while the log is still being written (only
                    complete lines are sent)

    :return: dict, the filled response dictionary
    """
    rargs = [out, log_path, offset, growing, GUI_LOG_MAX_BYTES]
    return gui_webapp.read_log(*rargs)


def _read_progress_file(directory: int, name: str, limit: int,
                        tail: bool = False) -> Tuple[bytes, bool]:
    """Read a bounded regular file without following a symlink.

    :param directory: Open parent directory descriptor.
    :param name: Plain filename relative to the parent.
    :param limit: Maximum number of bytes to read.
    :param tail: Read the tail instead of the beginning.
    :return: File bytes and whether the file exceeded the limit.
    """
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    descriptor = os.open(name, flags, dir_fd=directory)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise OSError('not a regular file')
        truncated = info.st_size > limit
        if tail and truncated:
            stream.seek(info.st_size - limit)
        return stream.read(limit), truncated


def get_project_roots(params: ParamDict) -> Dict[str, str]:
    """Return existing configured profile data roots for read-only browsing.

    :param params: current profile parameters
    :return: mapping of root labels to absolute directories
    """
    roots = dict()
    for label in ['RAW', 'PP', 'RED', 'CALIB', 'TELLU', 'OUT', 'LOG',
                  'PLOT', 'LBL', 'OTHER', 'RUN', 'ASSETS']:
        value = params.get('PATH.' + label)
        if isinstance(value, str) and os.path.isdir(value):
            roots[label] = os.path.realpath(value)
    return roots


def get_project_file(params: ParamDict, root: str, path: str,
                     text: bool = False) -> Dict[str, Any]:
    """List a profile directory or read a bounded text file within one root.

    :param params: current profile parameters
    :param root: configured root label
    :param path: requested path, empty for the selected root
    :param text: read a recognized text file instead of listing a directory
    :return: bounded file-helper result or an error
    """
    roots = get_project_roots(params)
    if root not in roots:
        return dict(error='invalid root')
    try:
        selected = gui_files.check_path(path or roots[root], [roots[root]])
        if text:
            if gui_files.file_kind(selected) != 'text':
                return dict(error='not a text file')
            return gui_files.read_text(selected, [roots[root]])
        if not os.path.isdir(selected):
            return dict(error='not a directory')
        return gui_files.list_directory(selected, [roots[root]])
    except (gui_files.FileAccessError, OSError, ValueError):
        return dict(error='file unavailable')


def get_project_image(params: ParamDict, root: str, path: str
                      ) -> Tuple[Optional[bytes], Optional[str]]:
    """Read a bounded raster image within a configured profile root.

    :param params: Queue profile parameters.
    :param root: Configured root name.
    :param path: Requested image path.
    :return: Image bytes and MIME type, or two None values if unavailable.
    """
    roots = get_project_roots(params)
    if root not in roots:
        return None, None
    mime_types = dict(png='image/png', jpg='image/jpeg', jpeg='image/jpeg',
                      gif='image/gif', webp='image/webp')
    try:
        selected = gui_files.check_path(path, [roots[root]])
        extension = os.path.splitext(selected)[1].lower().lstrip('.')
        content_type = mime_types.get(extension)
        if content_type is None:
            return None, None
        descriptor = os.open(selected, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, 'rb') as image:
            info = os.fstat(image.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 20 * 1024**2:
                return None, None
            data = image.read(20 * 1024**2 + 1)
        if len(data) > 20 * 1024**2:
            return None, None
        return data, content_type
    except (gui_files.FileAccessError, OSError, ValueError):
        return None, None


def get_task_progress(params: ParamDict, qid: str,
                      attempt: Optional[str] = None) -> Dict[str, Any]:
    """Return a bounded snapshot of a recorded attempt's complete events.

    Claim-specific pointers are checked against the queue record. Legacy
    pointers without a claim and attempts awaiting retry are marked stale.
    The optional previous attempt identifies changes or removal.

    :param params: Queue profile parameters.
    :param qid: Queue task identifier.
    :param attempt: Previously observed attempt ID, or None.
    :return: QID, recipe, attempt ID, events, plan, state and error details.
    """
    out: Dict[str, Any] = dict(qid=qid, attempt=None, events=[], state=None,
                               stale=False, reset=bool(attempt),
                               truncated=False, error=None, plan=[], recipe='')
    parts = _split_qid(qid)
    if parts is None:
        out['error'] = 'invalid queue id'
        return out
    queue_path = drs_queue.get_queue_path(params)
    for qstate in drs_queue.QUEUE_SUB_DIRS:
        run_path = os.path.join(queue_path, qstate, *parts)
        if os.path.exists(run_path):
            out['state'] = qstate
            break
    claim = None
    recipe_name = ''
    recipe_path = None
    declarations = ()
    if out['state'] is not None:
        try:
            run_dict = base.load_yaml(run_path, default=dict())
            recipe_name = str(run_dict.get('recipe', ''))
            out['recipe'] = recipe_name
            recipe_path, declarations = (
                drs_queue_progress_plan.recipe_declarations(
                    recipe_name, APERO_SOURCE_ROOT))
            if recipe_name.startswith('apero_preprocess_'):
                from apero.science.preprocessing import gen_pp

                instrument = params['OBS.INSTRUMENT']
                out['plan'] = gen_pp.preprocessing_plan(
                    instrument,
                    base=params.get('OBS.INSTRUMENT_BASE', None))
            elif recipe_name.startswith('apero_loc_'):
                from apero.science.calib import localisation

                out['plan'] = localisation.localisation_plan()
            else:
                out['plan'] = drs_queue_progress_plan.pending_plan(
                    declarations, textentry)
            candidate = run_dict.get('progress_claim')
            if isinstance(candidate, str):
                if re.fullmatch(r'[0-9a-f]{32}', candidate):
                    claim = candidate
        except Exception:
            pass
    pointer_name = 'current.json'
    if claim:
        pointer_name = 'claim-' + claim + '.json'
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        with contextlib.ExitStack() as stack:
            root = os.open(queue_path, os.O_RDONLY | os.O_DIRECTORY)
            stack.callback(os.close, root)
            directory = root
            for name in [drs_queue.QUEUE_OUTPUT_DIR, 'progress', task_hash]:
                directory = os.open(name, dir_flags, dir_fd=directory)
                stack.callback(os.close, directory)
            pointer, too_large = _read_progress_file(
                directory, pointer_name, GUI_PROGRESS_POINTER_BYTES)
            if too_large:
                return out
            record = json.loads(pointer.decode('utf-8'))
            if not isinstance(record, dict) or record.get('qid') != qid:
                return out
            filename = record.get('file')
            if not isinstance(filename, str):
                return out
            if not GUI_PROGRESS_ATTEMPT.fullmatch(filename):
                return out
            current = filename[:-6]
            out['attempt'] = current
            out['reset'] = bool(attempt and attempt != current)
            try:
                content, truncated = _read_progress_file(
                    directory, filename, GUI_PROGRESS_MAX_BYTES, tail=True)
            except FileNotFoundError:
                content, truncated = b'', False
            try:
                check, too_large = _read_progress_file(
                    directory, pointer_name, GUI_PROGRESS_POINTER_BYTES)
            except OSError:
                out.update(attempt=None, reset=True)
                return out
            if too_large or check != pointer:
                out.update(attempt=None, reset=True)
                return out
            if claim:
                try:
                    current_run = base.load_yaml(run_path, default=dict())
                    if current_run.get('progress_claim') != claim:
                        out.update(attempt=None, reset=True)
                        return out
                except Exception:
                    out.update(attempt=None, reset=True)
                    return out
            out['stale'] = (not claim or
                            out['state'] == drs_queue.QUEUE_PENDING_DIR)
            out['truncated'] = truncated
            if truncated:
                content = content.partition(b'\n')[2]
            lines = content.split(b'\n')[:-1]
            for line in lines:
                try:
                    event = json.loads(line.decode('utf-8'))
                except (ValueError, UnicodeError, RecursionError):
                    continue
                if isinstance(event, dict):
                    out['events'].append(event)
    except (OSError, ValueError, UnicodeError, RecursionError):
        out.update(attempt=None, events=[], reset=bool(attempt))
    # Recorded events carry a convenient function name, but only the literal
    # declaration at that line of the selected recipe authorizes its use.
    for event in out['events']:
        if event.get('event') == 'step_start' and 'func' in event:
            function = drs_queue_progress_plan.event_function(
                event, recipe_path, declarations)
            if function is None:
                event.pop('func', None)
        if (recipe_name and event.get('event') == 'plan' and
                not recipe_name.startswith(('apero_preprocess_',
                                            'apero_loc_'))):
            event.pop('plan', None)
    if recipe_name.startswith('apero_loc_'):
        for event in out['events']:
            if event.get('event') != 'plan':
                continue
            fibers = event.get('fiber_groups')
            valid = isinstance(fibers, list) and len(fibers) <= 256
            if valid:
                valid = all(isinstance(fiber, str) and 0 < len(fiber) <= 128
                            for fiber in fibers)
            if valid:
                valid = fibers == sorted(set(fibers))
            if valid:
                from apero.science.calib import localisation

                out['plan'] = localisation.localisation_plan(fibers)
                event['plan'] = out['plan']
            else:
                event.pop('plan', None)
    return out


def get_task_function(params: ParamDict, qid: str, attempt: Optional[str],
                      function: str) -> Dict[str, Any]:
    """Read an explicitly declared task function without importing it.

    :param params: current queue profile parameters
    :param qid: queue task identifier
    :param attempt: current attempt identifier, or None before execution
    :param function: dotted function path declared in the task plan
    :return: bounded source, docstring and error information
    """
    result: Dict[str, Any] = dict(file=None, line=None, lines=[],
                                  function=function, doc=None, error=None)
    snapshot = get_task_progress(params, qid, attempt)
    if snapshot.get('error') or snapshot.get('reset'):
        result['error'] = 'attempt changed'
        return result
    if attempt and snapshot.get('attempt') != attempt:
        result['error'] = 'attempt changed'
        return result
    pending = list(snapshot.get('plan') or [])
    declared = set()
    while pending:
        item = pending.pop()
        if not isinstance(item, dict):
            continue
        if isinstance(item.get('func'), str):
            declared.add(item['func'])
        if isinstance(item.get('children'), list):
            pending.extend(item['children'])
    # Dynamic labels may not exist in the pending plan.  Their function is
    # still authorized when explicitly declared in this task's recipe.
    recipe_name = str(snapshot.get('recipe', ''))
    _, declarations = drs_queue_progress_plan.recipe_declarations(
        recipe_name, APERO_SOURCE_ROOT)
    declared.update(item['func'] for item in declarations if item['func'])
    if function not in declared:
        result['error'] = 'function is not in this task plan'
        return result
    parts = function.split('.')
    roots = dict(apero=APERO_SOURCE_ROOT, aperocore=CORE_SOURCE_ROOT)
    if parts[0] == 'lbl':
        # LBL is optional: inspect its installed package location without
        # importing recipe modules or expanding access to other packages.
        try:
            spec = importlib.util.find_spec('lbl')
            locations = []
            if spec is not None:
                locations = list(spec.submodule_search_locations or [])
        except (ImportError, ValueError, AttributeError):
            locations = []
        if len(locations) == 1:
            roots['lbl'] = os.path.realpath(locations[0])
    root = roots.get(parts[0])
    if root is None or any(not part.isidentifier() for part in parts):
        result['error'] = 'invalid function'
        return result
    for boundary in range(len(parts) - 1, 0, -1):
        module = os.path.join(root, *parts[1:boundary])
        candidates = [module + '.py', os.path.join(module, '__init__.py')]
        for candidate in candidates:
            resolved = os.path.realpath(candidate)
            if os.path.commonpath([root, resolved]) != root:
                continue
            if not os.path.isfile(resolved):
                continue
            try:
                if os.path.getsize(resolved) > GUI_SOURCE_MAX_BYTES:
                    raise ValueError('source too large')
                with open(resolved, 'r', encoding='utf-8') as stream:
                    source = stream.read(GUI_SOURCE_MAX_BYTES + 1)
                if len(source.encode('utf-8')) > GUI_SOURCE_MAX_BYTES:
                    raise ValueError('source too large')
                tree = ast.parse(source)
            except (OSError, UnicodeError, SyntaxError, ValueError):
                result['error'] = 'source file is unavailable'
                return result
            current = tree
            for name in parts[boundary:]:
                definitions = [child for child in getattr(current, 'body', [])
                               if isinstance(child, (ast.FunctionDef,
                                                     ast.AsyncFunctionDef,
                                                     ast.ClassDef))
                               and child.name == name]
                if not definitions:
                    result['error'] = 'function not found'
                    return result
                current = definitions[-1]
            if not isinstance(current, (ast.FunctionDef,
                                        ast.AsyncFunctionDef, ast.ClassDef)):
                result['error'] = 'function not found'
                return result
            lines = source.splitlines()
            start = current.lineno
            end = min(getattr(current, 'end_lineno', start) or start,
                      start + 399, len(lines))
            result.update(file=os.path.basename(resolved), line=start,
                          lines=[[number, lines[number - 1]]
                                 for number in range(start, end + 1)],
                          doc=ast.get_docstring(current))
            return result
    result['error'] = 'function not found'
    return result


def get_task_source(params: ParamDict, qid: str, attempt: str,
                    source_file: str, line: int) -> Dict[str, Any]:
    """Return source and the enclosing function doc for a recorded mark.

    The file and line must occur in the selected attempt's progress events.
    Only Python files under the APERO and aperocore package roots are read.

    :param params: Queue profile parameters.
    :param qid: Queue task identifier.
    :param attempt: Requested attempt UUID in hexadecimal.
    :param source_file: Source path recorded by aperocore.progress.
    :param line: Recorded source line.
    :return: Source lines, function docstring, and error state.
    """
    out: Dict[str, Any] = dict(qid=qid, attempt=attempt, file=None,
                               line=line, lines=[], function=None, doc=None,
                               error=None)
    progress_data = get_task_progress(params, qid, attempt)
    if progress_data.get('attempt') != attempt or progress_data.get('reset'):
        out['error'] = 'attempt changed'
        return out
    found = any(event.get('src_file') == source_file and
                event.get('src_line') == line
                for event in progress_data.get('events', []))
    if not found:
        out['error'] = 'source location is not in this attempt'
        return out
    resolved = os.path.realpath(source_file)
    allowed = False
    for root in [APERO_SOURCE_ROOT, CORE_SOURCE_ROOT]:
        try:
            allowed = os.path.commonpath([root, resolved]) == root
        except ValueError:
            allowed = False
        if allowed:
            break
    if not allowed or not resolved.endswith('.py'):
        out['error'] = 'source file is outside APERO packages'
        return out
    try:
        info = os.stat(resolved, follow_symlinks=False)
        invalid_file = not stat.S_ISREG(info.st_mode)
        too_large = info.st_size > GUI_SOURCE_MAX_BYTES
        if invalid_file or too_large:
            out['error'] = 'source file is unavailable'
            return out
        with open(resolved, 'r', encoding='utf-8') as stream:
            source = stream.read(GUI_SOURCE_MAX_BYTES + 1)
    except (OSError, UnicodeError):
        out['error'] = 'source file is unavailable'
        return out
    if len(source.encode('utf-8')) > GUI_SOURCE_MAX_BYTES:
        out['error'] = 'source file is too large'
        return out
    source_lines = source.splitlines()
    if line < 1 or line > len(source_lines):
        out['error'] = 'source line is unavailable'
        return out
    last_line = min(len(source_lines), line + 10)
    excerpt = [[number, source_lines[number - 1]]
               for number in range(line, last_line + 1)]
    try:
        tree = ast.parse(source)
    except SyntaxError:
        tree = None
    function = None
    doc = None
    if tree is not None:
        definitions: List[Tuple[int, ast.AST]] = []
        for candidate in ast.walk(tree):
            if not isinstance(candidate, (ast.FunctionDef,
                                          ast.AsyncFunctionDef,
                                          ast.ClassDef)):
                continue
            definition_end = getattr(candidate, 'end_lineno', None)
            if not isinstance(definition_end, int):
                continue
            if candidate.lineno <= line <= definition_end:
                span = definition_end - candidate.lineno
                definitions.append((span, candidate))
        if definitions:
            definition = min(definitions, key=lambda item: item[0])[1]
            if isinstance(definition, (ast.FunctionDef,
                                        ast.AsyncFunctionDef,
                                        ast.ClassDef)):
                function = definition.name
                doc = ast.get_docstring(definition)
            out.update(file=os.path.basename(resolved), lines=excerpt,
                    function=function, doc=doc)
    return out


# =============================================================================
# Define plot functions (reusable by flask / apero_ri)
# =============================================================================
def _plot_root(stack: contextlib.ExitStack, path: str) -> int:
    """Open every queue root component without following symlinks.

    :param stack: Stack closing all opened descriptors.
    :param path: Configured queue root.
    :return: Queue root descriptor.
    """
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open('/', flags)
    stack.callback(os.close, directory)
    for component in os.path.abspath(path).split('/'):
        if component:
            directory = os.open(component, flags, dir_fd=directory)
            stack.callback(os.close, directory)
    return directory


def _read_plot_file(directory: int, name: str, limit: int) -> bytes:
    """Read a bounded regular file without following a symlink.

    :param directory: Open parent directory descriptor.
    :param name: Filename relative to the parent.
    :param limit: Maximum permitted number of bytes.
    :return: Complete file bytes.
    """
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    descriptor = os.open(name, flags, dir_fd=directory)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_size > limit
            or info.st_nlink != 1):
            raise ValueError('invalid file')
        content = stream.read(limit + 1)
        if len(content) > limit:
            raise ValueError('file too large')
        return content


def _read_plot_index(directory: int) -> Tuple[bytes, bool]:
    """Read the bounded tail of a regular index without following links.

    :param directory: Open plot directory descriptor.
    :return: Complete-line tail bytes and whether older bytes were omitted.
    """
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    descriptor = os.open(GUI_PLOT_INDEX_NAME, flags, dir_fd=directory)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('invalid file')
        truncated = info.st_size > GUI_PLOT_INDEX_BYTES
        if truncated:
            stream.seek(info.st_size - GUI_PLOT_INDEX_BYTES - 1)
            preceding = stream.read(1)
        else:
            preceding = b'\n'
        content = stream.read(GUI_PLOT_INDEX_BYTES)
        if preceding != b'\n':
            content = content.partition(b'\n')[2]
        return content, truncated


def _plot_pointer_name(root: int, parts: List[str]) -> str:
    """Select the same pointer as the progress reader, without symlinks.

    :param root: Open queue root descriptor.
    :param parts: Validated group and run file names.
    :return: Current pointer basename.
    """
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    for qstate in drs_queue.QUEUE_SUB_DIRS:
        try:
            with contextlib.ExitStack() as stack:
                directory = root
                for name in [qstate, parts[0]]:
                    directory = os.open(name, flags, dir_fd=directory)
                    stack.callback(os.close, directory)
                content = _read_plot_file(directory, parts[1],
                                          GUI_PLOT_RUN_BYTES)
        except FileNotFoundError:
            continue
        try:
            record = yaml.safe_load(content)
        except (yaml.YAMLError, UnicodeError, RecursionError):
            record = None
        if isinstance(record, dict):
            claim = record.get('progress_claim')
            if isinstance(claim, str) and GUI_PLOT_ATTEMPT.fullmatch(claim):
                return 'claim-' + claim + '.json'
        break
    return 'current.json'


def _plot_index(content: bytes) -> Tuple[List[Dict[str, Any]], bool]:
    """Parse complete index lines into bounded, supported plot metadata.

    :param content: Bounded index bytes.
    :return: Newest valid plot records and whether older records were omitted.
    """
    plots = []
    for line in content.split(b'\n')[:-1]:
        try:
            entry = json.loads(line.decode('utf-8'))
        except (ValueError, UnicodeError, RecursionError):
            continue
        if not isinstance(entry, dict):
            continue
        filename = entry.get('file')
        if not isinstance(filename, str):
            continue
        if not GUI_PLOT_FILENAME.fullmatch(filename):
            continue
        plot: Dict[str, Any] = dict(file=filename)
        for field in ['title', 'name', 'description']:
            value = entry.get(field)
            plot[field] = value[:1024] if isinstance(value, str) else ''
        if entry.get('figure') == filename[:-4] + '.mplfig':
            plot['interactive'] = True
        step = entry.get('step')
        path = step.get('path') if isinstance(step, dict) else None
        if isinstance(path, list):
            path = [item[:256] for item in path[:32]
                    if isinstance(item, str)]
        else:
            path = []
        plot['step'] = dict(path=path)
        plots.append(plot)
    return plots[-GUI_PLOT_MAX_COUNT:], len(plots) > GUI_PLOT_MAX_COUNT


def get_plot_inventory(params: ParamDict) -> Dict[str, Any]:
    """Count current-attempt plots by queue group and task.

    :param params: current queue profile parameters
    :return: queue groups with bounded task and plot counts
    """
    rows = get_status_data(params)['entries']
    groups: Dict[str, Any] = dict()
    try:
        with contextlib.ExitStack() as stack:
            directory = _plot_root(stack, drs_queue.get_queue_path(params))
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            for name in [drs_queue.QUEUE_OUTPUT_DIR, 'progress']:
                directory = os.open(name, flags, dir_fd=directory)
                stack.callback(os.close, directory)
            stored = set(os.listdir(directory))
    except OSError:
        stored = set()
    for row in rows[:GUI_PLOT_INVENTORY_MAX]:
        qid = row['qid']
        group = row['group']
        if group not in groups:
            groups[group] = dict(name=group, count=0, tasks=[])
        count = 0
        attempt = None
        task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
        if task_hash in stored:
            progress_data = get_task_progress(params, qid)
            attempt = progress_data.get('attempt')
            if attempt:
                data = get_task_plots(params, qid, attempt)
                if not data['error']:
                    count = len(data['plots'])
        task = dict(qid=qid, run=row['run'], state=row['state'],
                    recipe=row.get('recipe', ''), count=count,
                    attempt=attempt)
        groups[group]['tasks'].append(task)
        groups[group]['count'] += count
    return dict(groups=list(groups.values()),
                truncated=len(rows) > GUI_PLOT_INVENTORY_MAX)


def open_task_figure(params: ParamDict, qid: str, attempt: str,
                     filename: str) -> Dict[str, Any]:
    """Open an indexed figure from a private, owner-controlled attempt.

    :param params: queue profile parameters
    :param qid: queue task identifier
    :param attempt: current attempt identifier
    :param filename: indexed PNG filename corresponding to the figure
    :return: Matplotlib session metadata or an error
    """
    plots = get_task_plots(params, qid, attempt)
    selected = [plot for plot in plots['plots']
                if plot['file'] == filename and plot.get('interactive')]
    if plots['error'] or len(selected) != 1:
        return dict(error='interactive figure unavailable')
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        with contextlib.ExitStack() as stack:
            directory = _plot_root(stack, drs_queue.get_queue_path(params))
            for name in [drs_queue.QUEUE_OUTPUT_DIR, 'progress', task_hash,
                         attempt]:
                directory = os.open(name, flags, dir_fd=directory)
                stack.callback(os.close, directory)
            info = os.fstat(directory)
            if info.st_uid != os.geteuid() or info.st_mode & 0o077:
                raise ValueError('unprotected attempt')
            figure_name = filename[:-4] + '.mplfig'
            file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            descriptor = os.open(figure_name, file_flags, dir_fd=directory)
            with os.fdopen(descriptor, 'rb') as stream:
                info = os.fstat(stream.fileno())
                invalid = (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                           or info.st_uid != os.geteuid()
                           or info.st_mode & 0o022
                           or info.st_size > GUI_PLOT_FIGURE_MAX_BYTES)
                if invalid:
                    raise ValueError('unprotected figure')
                content = stream.read(GUI_PLOT_FIGURE_MAX_BYTES + 1)
                if len(content) > GUI_PLOT_FIGURE_MAX_BYTES:
                    raise ValueError('figure too large')
        current = get_task_plots(params, qid, attempt)
        if current['error'] or not any(
                plot['file'] == filename and plot.get('interactive')
                for plot in current['plots']):
            raise ValueError('attempt changed')
        from aperocore.gui import mpl_view
        figure = pickle.loads(content)
        return mpl_view.open_figure_object(figure)
    except Exception:
        return dict(error='interactive figure unavailable')


def get_task_plots(params: ParamDict, qid: str, attempt: str,
                   filename: Optional[str] = None) -> Dict[str, Any]:
    """Read an unverified current attempt's index or indexed PNG.

    Only the newest complete records within the byte and count limits are
    available; ``truncated`` reports when older index data was omitted.

    :param params: Queue profile parameters.
    :param qid: Queue task identifier.
    :param attempt: Requested attempt UUID in hexadecimal.
    :param filename: Indexed PNG basename, or None for metadata.
    :return: Snapshot metadata, truncation flag and optional PNG bytes.
    """
    out: Dict[str, Any] = dict(qid=qid, attempt=attempt, plots=[], reset=False,
                               truncated=False, error=None)
    parts = _split_qid(qid)
    if parts is None:
        out['error'] = 'invalid queue id'
        return out
    if not isinstance(attempt, str) or not GUI_PLOT_ATTEMPT.fullmatch(attempt):
        out['error'] = 'invalid attempt'
        return out
    if filename is not None:
        if not GUI_PLOT_FILENAME.fullmatch(filename):
            out['error'] = 'invalid plot file'
            return out
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    task_hash = hashlib.sha256(qid.encode('utf-8')).hexdigest()
    try:
        with contextlib.ExitStack() as stack:
            root = _plot_root(stack, drs_queue.get_queue_path(params))
            selected = _plot_pointer_name(root, parts)
            pointer_name = selected
            directory = root
            for name in [drs_queue.QUEUE_OUTPUT_DIR, 'progress', task_hash]:
                directory = os.open(name, flags, dir_fd=directory)
                stack.callback(os.close, directory)
            pointer = _read_plot_file(directory, pointer_name,
                                      GUI_PROGRESS_POINTER_BYTES)
            record = json.loads(pointer.decode('utf-8'))
            if not isinstance(record, dict) or record.get('qid') != qid:
                raise ValueError('invalid pointer')
            if record.get('file') != attempt + '.jsonl':
                out.update(reset=True, error='obsolete attempt')
                return out
            plot_dir = os.open(attempt, flags, dir_fd=directory)
            stack.callback(os.close, plot_dir)
            try:
                content, truncated = _read_plot_index(plot_dir)
            except FileNotFoundError:
                content, truncated = b'', False
            plots, count_truncated = _plot_index(content)
            image = None
            if filename is not None:
                if filename not in [plot['file'] for plot in plots]:
                    raise ValueError('plot not indexed')
                image = _read_plot_file(plot_dir, filename, GUI_PLOT_MAX_BYTES)
                if not image.startswith(b'\x89PNG\r\n\x1a\n'):
                    raise ValueError('invalid PNG')
            check_root = _plot_root(stack, drs_queue.get_queue_path(params))
            root_info = os.fstat(root)
            check_info = os.fstat(check_root)
            if (root_info.st_dev, root_info.st_ino) != (
                check_info.st_dev, check_info.st_ino):
                raise ValueError('queue root changed')
            if _plot_pointer_name(check_root, parts) != selected:
                raise ValueError('pointer changed')
            check_dir = check_root
            for name in [drs_queue.QUEUE_OUTPUT_DIR, 'progress', task_hash]:
                check_dir = os.open(name, flags, dir_fd=check_dir)
                stack.callback(os.close, check_dir)
            dir_info = os.fstat(directory)
            check_info = os.fstat(check_dir)
            if (dir_info.st_dev, dir_info.st_ino) != (
                check_info.st_dev, check_info.st_ino):
                raise ValueError('pointer directory changed')
            check = _read_plot_file(check_dir, pointer_name,
                                    GUI_PROGRESS_POINTER_BYTES)
            if check != pointer:
                raise ValueError('pointer changed')
            out['plots'] = plots
            out['truncated'] = truncated or count_truncated
            if image is not None:
                out['image'] = image
    except (OSError, ValueError, UnicodeError, RecursionError):
        out.update(plots=[], reset=True, error='plots unavailable')
    return out


# =============================================================================
# Define statistics functions (reusable by flask / apero_ri)
# =============================================================================
def _bin_samples(samples: List[Dict[str, Any]], t0: float,
                 width: float, nbins: int) -> Dict[str, Any]:
    """
    Bin resource samples onto a common time grid

    Each task contributes its mean value per bin, so the per-type series
    are totals over the tasks running in that bin (they can be summed
    across types).

    :param samples: list of dict, the samples (drs_queue_stats)
    :param t0: float, the unix time of the first bin
    :param width: float, the bin width in seconds
    :param nbins: int, the number of bins

    :return: dict(types=type -> metric -> list, hosts=host -> metric -> list)
    """
    metrics = ['rss_mb', 'cpu', 'read_mb_s', 'write_mb_s']
    # (bin, qid) -> [shortname, count, sums...]
    per_task = dict()
    # (bin, host) -> [count, load sum, load n, mem sum, mem n]
    per_host = dict()
    for sample in samples:
        b_it = int((sample['t'] - t0) // width)
        if not 0 <= b_it < nbins:
            continue
        key = (b_it, sample['qid'])
        if key not in per_task:
            per_task[key] = [sample['shortname'], 0] + [0.0] * len(metrics)
        acc = per_task[key]
        acc[1] += 1
        for m_it, metric in enumerate(metrics):
            acc[2 + m_it] += sample.get(metric) or 0.0
        hkey = (b_it, sample.get('host', ''))
        hacc = per_host.setdefault(hkey, [0.0, 0, 0.0, 0])
        if sample.get('load1') is not None:
            hacc[0] += sample['load1']
            hacc[1] += 1
        if sample.get('mem_avail_mb') is not None:
            hacc[2] += sample['mem_avail_mb']
            hacc[3] += 1
    types = dict()
    for (b_it, _), acc in per_task.items():
        series = types.setdefault(acc[0], dict(
            ntasks=[0] * nbins, **{m: [0.0] * nbins for m in metrics}))
        series['ntasks'][b_it] += 1
        for m_it, metric in enumerate(metrics):
            series[metric][b_it] += acc[2 + m_it] / acc[1]
    for series in types.values():
        for metric in metrics:
            series[metric] = [round(value, 2) for value in series[metric]]
    hosts = dict()
    for (b_it, host), hacc in per_host.items():
        series = hosts.setdefault(host, dict(load1=[None] * nbins,
                                             mem_avail_mb=[None] * nbins))
        if hacc[1] > 0:
            series['load1'][b_it] = round(hacc[0] / hacc[1], 2)
        if hacc[3] > 0:
            series['mem_avail_mb'][b_it] = round(hacc[2] / hacc[3])
    return dict(types=types, hosts=hosts)


def get_stats_data(params: ParamDict) -> Dict[str, Any]:
    """
    Get the queue task statistics (timing per task + binned RAM/CPU/IO
    series) as a plain (JSON-able) dictionary

    :param params: ParamDict, the parameter dictionary of constants

    :return: dict(tasks=column dict, perf=binned series, ...)
    """
    stats_dir = drs_queue.get_stats_dir(drs_queue.get_queue_path(params))
    _STATS_READER.update(stats_dir)
    with _STATS_READER.lock:
        tasks = list(_STATS_READER.tasks)
        samples = list(_STATS_READER.samples)
        revision = _STATS_READER.revision
    key = (stats_dir, revision, len(tasks), len(samples))
    with _STATS_LOCK:
        if _STATS_CACHE.get('key') == key:
            return _STATS_CACHE['value']
    columns = ['qid', 'shortname', 'recipe', 'mode', 'host', 'start', 'end',
               'duration', 'success', 'peak_rss_mb', 'cpu_s', 'read_mb',
               'write_mb']
    out = dict(stats_dir=stats_dir, n_tasks=len(tasks),
               n_samples=len(samples),
               interval=drs_queue_stats.SAMPLE_INTERVAL,
               tasks={col: [task.get(col) for task in tasks]
                      for col in columns},
               perf=None)
    times = [task['start'] for task in tasks] + [task['end']
                                                  for task in tasks]
    times += [sample['t'] for sample in samples]
    if len(samples) > 0:
        t0, t1 = min(times), max(times)
        width = max(drs_queue_stats.SAMPLE_INTERVAL,
                    (t1 - t0) / GUI_STATS_BINS)
        nbins = int((t1 - t0) // width) + 1
        perf = _bin_samples(samples, t0, width, nbins)
        perf.update(t0=t0, width=width, nbins=nbins)
        out['perf'] = perf
    with _STATS_LOCK:
        _STATS_CACHE.update(key=key, value=out)
    return out


# =============================================================================
# Define process functions (reusable by flask / apero_ri)
# =============================================================================
def get_process_data(params: ParamDict) -> Dict[str, Any]:
    """
    Get the registered processes (generate/reset/run/batch/chain) with
    their live status as a plain (JSON-able) dictionary

    :param params: ParamDict, the parameter dictionary of constants

    :return: dict(processes=list of dicts, slurm=bool)
    """
    records = drs_queue_procs.load_all(drs_queue.get_proc_dir(params))
    jobs = [job for rec in records if not rec.get('finished')
            for job in rec.get('slurm_jobs') or []]
    slurm = drs_queue_procs.slurm_states(jobs)
    queue_path = drs_queue.get_queue_path(params)
    rows = []
    for record in records:
        row = dict(record)
        row['status'] = drs_queue_procs.proc_status(record, slurm)
        row['logs'] = [os.path.basename(path)
                       for path in drs_queue_procs.log_files(record)]
        qids = record.get('qids') or []
        # only the tasks still running are interesting (open their logs)
        running_dir = os.path.join(queue_path, drs_queue.QUEUE_RUNNING_DIR)
        row['running_qids'] = []
        for qid in qids:
            if _split_qid(qid) is None:
                continue
            if os.path.exists(os.path.join(running_dir, qid)):
                row['running_qids'].append(qid)
        row['n_qids'] = len(qids)
        del row['qids']
        rows.append(row)
    return dict(processes=rows, slurm=slurm is not None,
                host=socket.gethostname())


def get_process_log(params: ParamDict, proc_id: str, index: int = 0,
                    offset: int = -1) -> Dict[str, Any]:
    """
    Get (part of) one log file of a registered process (same format as
    get_task_log so the log viewer can follow it)

    :param params: ParamDict, the parameter dictionary of constants
    :param proc_id: str, the process id
    :param index: int, which of the process log files to read
    :param offset: int, the byte offset to read from (-1 = first read)

    :return: dict, see get_task_log
    """
    out = dict(qid=proc_id, state=None, pid=None, pid_host=None,
               local=True, alive=False, exists=False, path='', size=0,
               start=0, offset=0, text='', truncated=False, reset=False,
               error=None)
    record = drs_queue_procs.load(drs_queue.get_proc_dir(params), proc_id)
    if record is None:
        out['error'] = 'unknown process'
        return out
    jobs = record.get('slurm_jobs') or []
    status = drs_queue_procs.proc_status(
        record, drs_queue_procs.slurm_states(jobs))
    growing = status in ['running', 'pending', 'unknown']
    # map onto the log viewer states (running keeps it polling)
    out['state'] = 'running' if growing else (
        'complete' if status in ['complete', 'finished'] else 'failed')
    out['pid'] = record.get('pid')
    out['pid_host'] = record.get('host')
    out['local'] = record.get('host') == socket.gethostname()
    out['alive'] = status == 'running'
    paths = drs_queue_procs.log_files(record)
    if not 0 <= index < len(paths):
        out['path'] = '(no log file yet)'
        return out
    return _read_log(out, paths[index], offset, growing)


def _parse_job_out(path: str) -> Dict[str, Any]:
    """
    Summarise one Slurm batch/chain .out file: first/last log time and
    the queue tasks it ran (from the "Running:" and "QUEUE: qid --> x"
    lines written by the generated scripts)

    :param path: str, the .out file path

    :return: dict(start, end, tasks=list of dicts, open=bool)
    """
    start, end = None, None
    tasks: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    with open(path, 'r', errors='replace') as logfile:
        for line in logfile:
            stamp = JOB_LOG_TIME.match(line)
            if stamp is not None:
                start = start or stamp.group(1)
                end = stamp.group(1)
            if line.startswith('Running: '):
                shortname = line[len('Running: '):].split(' [')[0].strip()
                current = dict(qid='', shortname=shortname,
                               signature=False)
                continue
            if current is not None and drs_queue.QUEUE_FAIL_SIGNATURE in line:
                current['signature'] = True
            result = JOB_LOG_RESULT.match(line)
            if result is None:
                continue
            qid, reported = result.group(1), result.group(2)
            if reported == 'running':
                continue
            # pending = released unstarted task after a protected failure
            if current is None:
                tasks.append(dict(qid=qid, shortname='', result=reported,
                                  reported=reported))
                continue
            # the recipe may fail while its wrapper still exits with 0
            failed = reported != 'success' or current['signature']
            tasks.append(dict(qid=qid, shortname=current['shortname'],
                              result='failed' if failed else 'success',
                              reported=reported))
            current = None
    if current is not None:
        tasks.append(dict(qid='', shortname=current['shortname'],
                          result='unfinished', reported=''))
    return dict(start=start, end=end, tasks=tasks,
                open=current is not None)


def _parse_job_err(path: str) -> Optional[str]:
    """
    Find the first line of a Slurm .err file that looks like a problem

    :param path: str, the .err file path

    :return: str or None, the first problem line (truncated)
    """
    with open(path, 'r', errors='replace') as logfile:
        for line in logfile:
            if JOB_ERR_PROBLEM.search(line):
                return line.strip()[:200]
    return None


def _cached_job_file(path: str, parser: Callable[[str], Any]) -> Any:
    """Parse a job log file once per (size, mtime) - logs can be large."""
    try:
        stat = os.stat(path)
    except OSError:
        return None
    key = (path, parser.__name__)
    stamp = (stat.st_size, stat.st_mtime)
    cached = JOB_LOG_CACHE.get(key)
    if cached is not None and cached[0] == stamp:
        return cached[1]
    value = parser(path)
    JOB_LOG_CACHE[key] = (stamp, value)
    return value


def _job_seconds(start: Optional[str], end: Optional[str]) -> Optional[float]:
    """Seconds between two job log time stamps (None if unknown)."""
    if start is None or end is None:
        return None
    fmt = '%Y-%m-%d %H:%M:%S'
    delta = (datetime.datetime.strptime(end, fmt)
             - datetime.datetime.strptime(start, fmt))
    return delta.total_seconds()


def get_process_jobs(params: ParamDict, proc_id: str) -> Dict[str, Any]:
    """
    Get one row per Slurm job (array task) of a batch/chain process with
    its .out/.err files, start/end time, status and the queue tasks it ran

    :param params: ParamDict, the parameter dictionary of constants
    :param proc_id: str, the process id

    :return: dict(jobs=list of dicts, kind, label, error)
    """
    record = drs_queue_procs.load(drs_queue.get_proc_dir(params), proc_id)
    if record is None:
        return dict(jobs=[], error='unknown process')
    slurm = drs_queue_procs.slurm_states(record.get('slurm_jobs') or [])
    active = drs_queue_procs.proc_status(record, slurm) in ['running',
                                                            'pending',
                                                            'unknown']
    # the out/err of one job share the file stem (%A_%a_%x or %j_%x)
    jobs: Dict[str, Dict[str, Any]] = dict()
    for index, path in enumerate(drs_queue_procs.log_files(record)):
        stem, ext = os.path.splitext(os.path.basename(path))
        if ext not in ['.out', '.err']:
            continue
        parts = JOB_LOG_NAME.match(stem)
        job_id, array, name = parts.groups('') if parts else ('', '', stem)
        job = jobs.setdefault(stem, dict(
            key=stem, job=job_id, array=array, name=name, out=None,
            err=None, out_size=0, err_size=0, start=None, end=None,
            duration=None, tasks=[], err_problem=None))
        job[ext[1:]] = index
        job[ext[1:] + '_size'] = os.path.getsize(path)
        if ext == '.err':
            job['err_problem'] = _cached_job_file(path, _parse_job_err)
            continue
        summary = _cached_job_file(path, _parse_job_out)
        if summary is None:
            continue
        job['start'], job['end'] = summary['start'], summary['end']
        job['tasks'] = summary['tasks']
        job['open'] = summary['open']
    rows = []
    for job in jobs.values():
        results = [task['result'] for task in job['tasks']]
        job['n_ok'] = results.count('success')
        job['n_failed'] = results.count('failed')
        job['n_pending'] = results.count('pending')
        # failed in the log but moved to complete by an old wrapper
        job['n_misreported'] = sum(
            1 for task in job['tasks']
            if task['result'] == 'failed' and task['reported'] == 'success')
        job['duration'] = _job_seconds(job['start'], job['end'])
        if job.get('open') and active:
            job['status'] = 'running'
        elif job['n_failed'] > 0 or 'unfinished' in results:
            job['status'] = 'failed'
        elif job['err_problem'] is not None:
            job['status'] = 'failed'
        elif job['n_ok'] > 0:
            job['status'] = 'complete'
        else:
            job['status'] = 'pending' if active else 'unknown'
        job.pop('open', None)
        rows.append(job)
    # job id then array index (numeric) = submission/run order
    rows.sort(key=lambda row: (int(row['job'] or 0),
                               int(row['array'] or 0), row['key']))
    return dict(jobs=rows, kind=record.get('kind'),
                label=record.get('label'), error=None)


def action_process(params: ParamDict, state: GuiState, op: str,
                   ids: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Stop processes or tidy the process list

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state (cancel event/log)
    :param op: str, 'stop' (ids), 'remove' (ids), 'clear_finished' or
               'clear_all' (inactive records and owned orphan artifacts)
    :param ids: list of str or None, the process ids

    :return: dict(success, message)
    """
    proc_dir = drs_queue.get_proc_dir(params)
    ids = [str(proc_id) for proc_id in (ids or [])]
    if op == 'stop':
        messages, success = [], True
        for proc_id in ids:
            record = drs_queue_procs.load(proc_dir, proc_id)
            if record is None:
                messages.append('unknown process {0}'.format(proc_id))
                success = False
                continue
            result = drs_queue.stop_process(params, record,
                                            cancel=state.cancel)
            success = success and result['success']
            messages.append(result['message'])
            state.add_message(result['message'])
        state.data_version += 1
        return dict(success=success, message='\n'.join(messages))
    if op in ['remove', 'clear_finished', 'clear_all']:
        if op == 'remove':
            targets = ids
        else:
            data = get_process_data(params)['processes']
            active = ['running', 'pending', 'unknown']
            targets = [row['id'] for row in data
                       if op == 'clear_all' or row['status'] not in active]
        os.makedirs(drs_queue.get_queue_path(params), exist_ok=True)
        with drs_queue.QueueLock(params):
            records = [record for record in drs_queue_procs.load_all(proc_dir)
                       if record['id'] in targets]
            roots = drs_queue.process_artifact_roots(params)
            queued = ['{group}/{run}'.format(**entry)
                      for entry in drs_queue.list_queue_entries(params)]
            removed = drs_queue_procs.remove(proc_dir, targets, roots, queued)
            retained = drs_queue_procs.load_all(proc_dir)
            kept_ids = {record['id'] for record in retained}
            qids = [qid for record in records if record['id'] not in kept_ids
                    for qid in record.get('qids') or []]
            held = [qid for record in retained
                    for qid in record.get('qids') or []]
            drs_queue.cleanup_task_artifacts(params, qids, held)
        margs = [removed, len(set(targets)) - removed]
        message = textentry('40-513-00042', args=margs)
        for channel, job in list(state.jobs.items()):
            if not job.get('running') and not os.path.exists(job['path']):
                del state.jobs[channel]
                if state.job is job:
                    state.job = None
        state.data_version += 1
        state.add_message(message)
        return dict(success=removed == len(set(targets)), message=message)
    return dict(success=False, message='unknown process action: ' + str(op))


def list_template_names(params: ParamDict) -> List[str]:
    """
    List the names of all saved batch templates

    :param params: ParamDict, the parameter dictionary of constants

    :return: list of strings, the available template names
    """
    return drs_queue.list_templates(params)


def get_template_data(params: ParamDict,
                     name: Optional[str] = None) -> Dict[str, Any]:
    """
    Get a named batch template as a plain (JSON-able) dictionary

    :param params: ParamDict, the parameter dictionary of constants
    :param name: str or None, the template name (default template used
                if None/blank)

    :return: dictionary, the batch template values (defaults if no
             template file exists yet)
    """
    template = drs_queue.load_template(params, name)
    return dict(template)


def set_template_data(params: ParamDict, form: Dict[str, Any],
                     name: Optional[str] = None) -> Dict[str, Any]:
    """
    Save a named batch template from a plain dictionary (e.g. a
    gui/flask form)

    :param params: ParamDict, the parameter dictionary of constants
    :param form: dictionary, the template values to save (only known
                 template keys are used)
    :param name: str or None, the template name (default template used
                if None/blank)

    :return: dictionary with keys 'template' (the saved values) and
             'path' (the absolute path it was saved to)
    """
    # make sure the queue directories exist
    drs_queue.setup_queue_directories(params)
    drs_queue.setup_output_directories(params)
    # start from the current named template (or defaults)
    template = get_template_data(params, name)
    # update the simple fields from the form
    for key in GUI_TEMPLATE_FIELDS:
        if key in form:
            template[key] = str(form[key])
    # update the activation lines from the form
    if 'activation' in form:
        activation = form['activation']
        # accept both a list of lines and a newline separated string
        if isinstance(activation, str):
            activation = activation.splitlines()
        template['activation'] = [str(line).strip()
                                  for line in activation
                                  if str(line).strip() != '']
    # save the named template
    template_path = drs_queue.save_template(params, template, name)
    # return the saved template and where it was saved
    return dict(template=template, path=template_path)


def render_dashboard(params: ParamDict,
                     rows: int = GUI_DEFAULT_ROWS) -> str:
    """
    Render the queue dashboard html page

    :param params: ParamDict, the parameter dictionary of constants
    :param rows: int, the number of rows per page in the status table

    :return: str, the dashboard html
    """
    # fill the html template (tokens instead of format - css/js braces)
    #   re-read so a page reload picks up template edits
    html = _load_gui_html_template()
    html = html.replace('XX_SHARED_LIGHTBOX_XX', gui_webapp.lightbox_html())
    # the icon in the top right corner (shared aperocore gui markup)
    icon = dict(head='', body='')
    if os.path.isfile(GUI_ICON_PATH):
        icon = gui_webapp.app_icon_html(GUI_ICON_ROUTE.lstrip('/'),
                                        'APERO Queue')
    html = html.replace('XX_APP_ICON_HEAD_XX', icon['head'])
    html = html.replace('XX_APP_ICON_BODY_XX', icon['body'])
    html = html.replace('XX_QPATH_XX',
                        drs_queue.get_queue_path(params))
    config = os.environ.get('DRS_UCONFIG', '')
    html = html.replace('XX_UCONFIG_XX', html_mod.escape(config, quote=True))
    enabled = os.environ.get('APERO_QUEUE_ALL_PROFILES') == '1'
    html = html.replace('XX_PROFILE_DISABLED_XX', '' if enabled else 'disabled')
    html = html.replace('XX_PROFILE_HIDE_XX', '' if enabled else 'hidden')
    html = html.replace('XX_PROFILE_SELECT_XX',
                        html_mod.escape(textentry('40-513-00061')))
    html = html.replace('XX_PROFILE_LIST_XX',
                        html_mod.escape(textentry('40-513-00062')))
    html = html.replace('XX_PROFILE_GUIDE_XX',
                        html_mod.escape(textentry('40-513-00063')))
    html = html.replace('XX_PROFILE_EMPTY_XX',
                        json.dumps(textentry('40-513-00064')))
    html = html.replace('XX_PROFILE_LIST_ERROR_XX',
                        json.dumps(textentry('40-513-00065')))
    html = html.replace('XX_PROFILE_LABEL_XX',
                        html_mod.escape(textentry('40-513-00055')))
    html = html.replace('XX_PROFILE_ERROR_XX',
                        json.dumps(textentry('40-513-00056')))
    html = html.replace('XX_ROWS_XX', str(rows))
    html = html.replace('XX_TPLFIELDS_XX',
                        json.dumps(GUI_TEMPLATE_FIELDS))
    html = html.replace('XX_MPMODE_XX',
                        json.dumps(drs_queue.get_queue_mpmode(params)))
    html = html.replace('XX_INFO_XX', render_info_html())
    html = html.replace('XX_RESTART_LABEL_XX', textentry('40-513-00045'))
    html = html.replace('XX_RESTART_PROMPT_XX',
                        json.dumps(textentry('40-513-00046')))
    html = html.replace('XX_SINGLE_RUN_LABEL_XX',
                        json.dumps(textentry('40-513-00049')))
    html = html.replace('XX_SINGLE_RUN_PROMPT_XX',
                        json.dumps(textentry('40-513-00050')))
    html = html.replace('XX_RUNTIME_ERROR_XX',
                        json.dumps(textentry('40-513-00051')))
    html = html.replace('XX_CHAIN_PER_LABEL_XX',
                        html_mod.escape(textentry('40-513-00052')))
    html = html.replace('XX_CHAIN_PER_HELP_XX',
                        html_mod.escape(textentry('40-513-00053')))
    html = html.replace('XX_CHAIN_PER_EXAMPLE_XX',
                        html_mod.escape(textentry('40-513-00054')))
    viewer_keys = dict(loadingProgress='00069', heading='00070',
                       progressLog='00071', progressNone='00072',
                       attempt='00073', stale='00074', truncated='00075',
                       noSteps='00076', started='00077', ended='00078',
                       progress='00079', source='00080', error='00081',
                       otherPlots='00082', plotsLog='00083',
                       plotsUnavailable='00084', retryPlots='00085',
                       plotsNoAttempt='00086', loadingPlots='00087',
                       noPlots='00088', selectPlot='00089',
                       plotsAttempt='00090', retryImage='00091',
                       imageUnavailable='00092', progressUnavailable='00093',
                       running='00094', complete='00095', failed='00096',
                       pending='00097', unknown='00098',
                       viewSource='00099', sourceDocumentation='00100',
                       sourceUnavailable='00101', loadingSource='00102',
                       streamProgress='00103', streamPlots='00104',
                       streamPlotsHelp='00105', reportSelect='00106',
                       reportRefresh='00107', reportLog='00108',
                       reportCode='00109', reportDoc='00110',
                       reportPlots='00111', reportNoSteps='00112',
                       duration='00113', queueState='00114',
                       reportStep='00115', reportStarted='00116',
                       reportDuration='00117', reportStatus='00118',
                       reportProgress='00119', reportActions='00120',
                       reportClose='00121',
                       reportTabDescription='00122', logWaitingLine='00151',
                       statusTimeTaken='00152', statusStarted='00153')
    viewer_text = dict()
    for name, suffix in viewer_keys.items():
        viewer_text[name] = str(textentry('40-513-' + suffix))
    html = html.replace('XX_VIEWER_HEADING_XX',
                        html_mod.escape(viewer_text['heading']))
    html = html.replace('XX_STATUS_TIME_TAKEN_XX',
                        html_mod.escape(viewer_text['statusTimeTaken']))
    html = html.replace('XX_STATUS_STARTED_XX',
                        html_mod.escape(viewer_text['statusStarted']))
    viewer_json = json.dumps(viewer_text)
    viewer_json = viewer_json.replace('<', '\\u003c')
    viewer_json = viewer_json.replace('>', '\\u003e')
    viewer_json = viewer_json.replace('&', '\\u0026')
    html = html.replace('XX_VIEWER_TEXT_XX', viewer_json)
    root_keys = dict(RAW='00137', PP='00138', RED='00139', CALIB='00140',
                     TELLU='00141', OUT='00142', LOG='00143', PLOT='00144',
                     LBL='00145', OTHER='00146', RUN='00147', ASSETS='00148')
    root_text = {key: str(textentry('40-513-' + suffix))
                 for key, suffix in root_keys.items()}
    root_json = json.dumps(root_text).replace('<', '\\u003c')
    root_json = root_json.replace('>', '\\u003e').replace('&', '\\u0026')
    html = html.replace('XX_PROJECT_ROOTS_TEXT_XX', root_json)
    html = html.replace('XX_STREAM_PROGRESS_LABEL_XX',
                        html_mod.escape(viewer_text['streamProgress']))
    html = html.replace('XX_STREAM_PLOTS_LABEL_XX',
                        html_mod.escape(viewer_text['streamPlots']))
    for token, key in [('XX_PLOT_GROUP_XX', '00123'),
                       ('XX_PLOT_TASK_XX', '00124'),
                       ('XX_PLOT_SELECT_XX', '00125'),
                       ('XX_PLOT_GALLERY_XX', '00126'),
                       ('XX_PLOT_CLOSE_XX', '00127'),
                       ('XX_PROJECT_TAB_XX', '00128'),
                       ('XX_PROJECT_ROOT_XX', '00129'),
                       ('XX_PROJECT_UP_XX', '00130'),
                       ('XX_PROJECT_NAME_XX', '00131'),
                       ('XX_PROJECT_SIZE_XX', '00132'),
                       ('XX_PROJECT_MODIFIED_XX', '00133'),
                       ('XX_PROJECT_SCOPE_XX', '00134'),
                       ('XX_PLOT_BACK_XX', '00135'),
                       ('XX_PLOT_FILTER_XX', '00136'),
                       ('XX_STEPS_EXPAND_XX', '00149'),
                       ('XX_STEPS_COLLAPSE_XX', '00150')]:
        value = textentry('40-513-' + key)
        html = html.replace(token, html_mod.escape(value, quote=True))
    html = html.replace('XX_REPORT_REFRESH_XX',
                        html_mod.escape(viewer_text['reportRefresh']))
    html = html.replace('XX_REPORT_LOG_XX',
                        html_mod.escape(viewer_text['reportLog']))
    html = html.replace('XX_STATUS_TAB_DESC_XX',
                        html_mod.escape(
                            viewer_text['reportTabDescription']))
    html = html.replace('XX_STREAM_PLOTS_HELP_XX',
                        html_mod.escape(viewer_text['streamPlotsHelp'],
                                         quote=True))
    for token, key in [
            ('XX_REPORT_STEP_XX', 'reportStep'),
            ('XX_REPORT_STARTED_XX', 'reportStarted'),
            ('XX_REPORT_DURATION_XX', 'reportDuration'),
            ('XX_REPORT_STATUS_XX', 'reportStatus'),
            ('XX_REPORT_PROGRESS_XX', 'reportProgress'),
            ('XX_REPORT_ACTIONS_XX', 'reportActions'),
            ('XX_REPORT_CLOSE_XX', 'reportClose')]:
        html = html.replace(token, html_mod.escape(viewer_text[key]))
    progress_default = os.environ.get('APERO_QUEUE_PROGRESS') == '1'
    plots_default = (progress_default
                     and os.environ.get('APERO_QUEUE_PLOTS') == '1')
    for mode in ['RUN', 'BATCH', 'CHAIN']:
        progress_token = 'XX_{0}_STREAM_PROGRESS_CHECKED_XX'.format(mode)
        plots_token = 'XX_{0}_STREAM_PLOTS_CHECKED_XX'.format(mode)
        html = html.replace(progress_token,
                            'checked' if progress_default else '')
        html = html.replace(plots_token, 'checked' if plots_default else '')
    # return the rendered html
    return html


# =============================================================================
# Define action functions (reusable by flask / apero_ri)
# =============================================================================
def _stream_option(value: Any) -> Optional[bool]:
    """Parse a checkbox value without treating the string 'False' as true.

    :param value: JSON boolean or a recognized text boolean.
    :return: Parsed boolean, or None when unset/invalid.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        value = value.strip().lower()
        if value in ('true', '1', 'yes', 'on'):
            return True
        if value in ('false', '0', 'no', 'off'):
            return False
    return None


def action_run(params: ParamDict, state: GuiState,
               cores: Optional[Any] = None,
               mpmode: Optional[str] = None,
               ntasks: Optional[Any] = None,
               qid: Optional[str] = None,
               stream_progress: Optional[bool] = None,
               stream_plots: Optional[bool] = None) -> Dict[str, Any]:
    """
    Start a queue run action in the background (run the next task(s) in
    the queue - see drs_queue.queue_run)

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state (busy flag/log)
    :param cores: int/str or None, the number of tasks to run at once
    :param mpmode: str or None, the multiprocessing mode
    :param ntasks: int/str or None, total number of tasks to run in this
                   action (or "all")
    :param qid: Pending queue ID to run with one core and linear execution.
    :param stream_progress: Per-run progress setting; None uses defaults.
    :param stream_plots: Per-run plot setting; None uses defaults.

    :return: dictionary with keys 'started' (bool) and 'message' (str)
    """
    if drs_queue.local_runs_blocked(params):
        return dict(started=False, message=textentry('10-513-00012'))
    stream_progress = _stream_option(stream_progress)
    stream_plots = _stream_option(stream_plots)
    # sanitize the cores value
    try:
        cores = max(1, int(cores))
    except (TypeError, ValueError):
        cores = 1
    # sanitize the mpmode value (default from TOOLS.REPROCESS.MP_TYPE)
    if mpmode not in drs_queue.QUEUE_MP_MODES:
        mpmode = drs_queue.get_queue_mpmode(params)
    # sanitize ntasks text from the form
    if ntasks is None:
        ntasks = ''
    ntasks = str(ntasks).strip()
    if len(ntasks) == 0:
        ntasks = None
    if qid is not None:
        if _split_qid(qid) is None:
            return dict(started=False, message=textentry('40-513-00060'))
        cores, mpmode, ntasks = 1, 'linear', '1'

    # define the run action (executed in the worker thread)
    def _do_run() -> None:
        """Run queue tasks and report the resulting status to the GUI."""
        state.add_message('Run started (cores={0}, mpmode={1}, '
                          'ntasks={2})'.format(cores, mpmode, ntasks))
        summary = drs_queue.queue_run(params, cores=cores,
                                      mpmode=mpmode,
                                      ntasks=ntasks,
                                      progress=state.add_message,
                                      cancel=state.cancel, owner='gui',
                                      qid=qid,
                                      stream_progress=stream_progress,
                                      stream_plots=stream_plots)
        state.add_message('Run: {0}'.format(summary['message']))
    # start the action in the background (if not busy)
    started = state.start_action('Run', _do_run, tuple())
    # construct the response
    if started:
        return dict(started=True, message='run started')
    return dict(started=False, message='busy - action already running')


def action_batch(params: ParamDict, state: GuiState,
                 per_batch: Optional[Any] = None,
                 n_batches: Optional[Any] = None,
                 submit: bool = False,
                 dry_run: bool = False,
                 template_name: Optional[str] = None,
                 stream_progress: Optional[bool] = None,
                 stream_plots: Optional[bool] = None) -> Dict[str, Any]:
    """
    Start a queue batch action in the background (create and optionally
    submit sbatch scripts - see drs_queue.batch_queue)

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state (busy flag/log)
    :param per_batch: int/str or None, the number of tasks per batch
                      script (None uses the template cpus_per_task)
    :param n_batches: int/str or None, the number of batch scripts
                      (None means as many as needed)
    :param submit: bool, if True submit the scripts via sbatch
    :param dry_run: bool, if True print commands instead of executing
    :param template_name: str or None, the named batch template to use
                          (default template used if None/blank)
    :param stream_progress: Per-task progress setting; None uses defaults.
    :param stream_plots: Per-task plot setting; None uses defaults.

    :return: dictionary with keys 'started' (bool) and 'message' (str)
    """
    # work out the template name up front (used for the cpus fallback
    #   below and passed through to batch_queue)
    template_name = drs_queue.sanitize_template_name(template_name)
    # sanitize the per_batch value (fall back to template cpus)
    try:
        per_batch = max(1, int(per_batch))
    except (TypeError, ValueError):
        template = get_template_data(params, template_name)
        try:
            per_batch = max(1, int(template['cpus_per_task']))
        except (TypeError, ValueError):
            per_batch = 1
    # sanitize the n_batches value (None means as many as needed)
    try:
        n_batches = max(1, int(n_batches))
    except (TypeError, ValueError):
        n_batches = None
    # sanitize the submit value
    submit = bool(submit)
    # sanitize the dry-run value
    dry_run = bool(dry_run)
    stream_progress = _stream_option(stream_progress)
    stream_plots = _stream_option(stream_plots)

    # define the batch action (executed in the worker thread)
    def _do_batch() -> None:
        """Generate and optionally submit batch scripts in the background."""
        state.add_message('Batch started (template={0}, per_batch={1}, '
                          'n_batches={2}, submit={3}, dry_run={4})'
                          ''.format(template_name, per_batch,
                                    n_batches, submit, dry_run))
        summary = drs_queue.batch_queue(params, per_batch, n_batches,
                                        submit, template_name,
                                        dry_run=dry_run,
                                        stream_progress=stream_progress,
                                        stream_plots=stream_plots)
        state.add_message('Batch: {0}'.format(summary['message']))
        scripts = summary.get('scripts', [])
        if len(scripts) > 0:
            out_dir = os.path.dirname(str(scripts[0]))
            state.add_message('Batch scripts path:\n{0}'.format(out_dir))
    # start the action in the background (if not busy)
    started = state.start_action('Batch', _do_batch, tuple())
    # construct the response
    if started:
        return dict(started=True, message='batch started')
    return dict(started=False, message='busy - action already running')


def action_chain(params: ParamDict, state: GuiState,
                 per_batch: Optional[Any] = None,
                 submit: bool = False,
                 dry_run: bool = False,
                 template_name: Optional[str] = None,
                 stream_progress: Optional[bool] = None,
                 stream_plots: Optional[bool] = None) -> Dict[str, Any]:
    """
    Start a queue chain action in the background

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state (busy flag/log)
    :param per_batch: int/str or None, queue runs per array task
    :param submit: bool, if True submit generated chain script
    :param dry_run: bool, if True print commands instead of executing
    :param template_name: str or None, named batch template to use
    :param stream_progress: Per-task progress setting; None uses defaults.
    :param stream_plots: Per-task plot setting; None uses defaults.

    :return: dictionary with keys 'started' (bool) and 'message' (str)
    """
    template_name = drs_queue.sanitize_template_name(template_name)
    try:
        per_batch = max(1, int(per_batch))
    except (TypeError, ValueError):
        per_batch = None
    submit = bool(submit)
    dry_run = bool(dry_run)
    stream_progress = _stream_option(stream_progress)
    stream_plots = _stream_option(stream_plots)

    def _do_chain() -> None:
        """Generate and optionally submit chained queue jobs."""
        state.add_message('Chain started (template={0}, per_batch={1}, '
                          'submit={2}, dry_run={3})'.format(
                              template_name, per_batch, submit, dry_run),
                          'actions')
        try:
            summary = drs_queue.chain_queue(
                params, template_name, submit=submit,
                per_batch=per_batch, dry_run=dry_run, owner='gui',
                stream_progress=stream_progress,
                stream_plots=stream_plots)
        except Exception:
            proc_dir = drs_queue.get_proc_dir(params)
            for record in drs_queue_procs.load_all(proc_dir):
                if (record.get('kind') != 'chain'
                        or record.get('owner') != 'gui'
                        or not record.get('submitting')):
                    continue
                drs_queue_procs.update(
                    proc_dir, record['id'], submitting=False, pid=None)
                if not record.get('slurm_jobs'):
                    drs_queue_procs.finish(proc_dir, record['id'], 1)
            raise
        state.add_message('Chain: {0}'.format(summary['message']), 'actions')
        chain_dir = summary.get('chain_dir')
        if chain_dir is not None:
            state.add_message('Chain output path:\n{0}'.format(chain_dir),
                              'actions')
        submit_script = summary.get('submit_script')
        if submit_script is not None:
            state.add_message('Chain submit script:\n{0}'
                              ''.format(submit_script), 'actions')

    started = state.start_action('Chain', _do_chain, tuple())
    if started:
        return dict(started=True, message='chain started')
    return dict(started=False, message='busy - action already running')


def action_reset(params: ParamDict, state: GuiState,
                 qstate: str = 'all',
                 dry_run: bool = False) -> Dict[str, Any]:
    """
    Reset the queue (synchronous - reset is fast). Confirmation must be
    done by the caller (e.g. a browser confirm dialog)

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state (busy flag/log)
    :param qstate: str, the queue state to reset ('all' or one of
                   pending/running/complete/failed)
    :param dry_run: bool, if True only report what would be removed

    :return: dictionary with keys 'removed' (int) and 'message' (str)
    """
    with state._lock:
        if state.busy:
            return dict(removed=0,
                        message='busy - action already running')
        state.busy = True
        state.active_action = 'Reset'
    try:
        if qstate in drs_queue.QUEUE_SUB_DIRS:
            states = [qstate]
        else:
            states = list(drs_queue.QUEUE_SUB_DIRS)
        n_removed = drs_queue.reset_queue(params, states, dry_run=dry_run)
        if not dry_run:
            state.data_version += 1
            with _DETAIL_LOCK:
                _DETAIL_CACHE.clear()
        if dry_run:
            message = 'Reset dry-run: would remove {0} entries from {1}'
        else:
            message = 'Reset: removed {0} entries from {1}'
        message = message.format(n_removed, ', '.join(states))
        state.add_message(message, 'actions')
        return dict(removed=n_removed, message=message)
    finally:
        with state._lock:
            state.busy = False
            state.active_action = None


def action_queue(params: ParamDict, state: GuiState,
                 qaction: Optional[str] = None,
                 qid: Optional[str] = None) -> Dict[str, Any]:
    """
    Run a queue action (move/retry/stop/clear) synchronously

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state (busy flag/log)
    :param qaction: str or None, queue action name
    :param qid: str or None, optional queue id (group/run file)

    :return: dictionary, action result summary
    """
    # normalize inputs
    qaction = str(qaction or '').strip().lower()
    qid = str(qid or '').strip()
    if len(qid) == 0:
        qid = None
    if qid is not None and _split_qid(qid) is None:
        return dict(success=False, moved=0, stopped=0, failed=0,
                    message=textentry('40-513-00060'))
    # do not mix with a running background action except stop requests
    stop_actions = ['stop_all_running', 'stop_to_pending',
                    'stop_to_complete', 'stop_to_failed',
                    'fail_stale_running']
    if state.busy and (state.active_action == 'Reset'
                       or qaction not in stop_actions):
        return dict(success=False, moved=0, stopped=0, failed=0,
                    message='busy - action already running')
    # stop the active queue run first so it cannot claim new tasks
    if qaction == 'stop_all_running':
        state.cancel.set()
    # run action core
    result = drs_queue.queue_action_core(params, qaction, qid)
    # log it for the activity panel
    state.add_message(result['message'], 'actions')
    # return action result
    return result


# =============================================================================
# Define generate / reset functions (reusable by flask / apero_ri)
# =============================================================================
def _script_path(module: str) -> str:
    """
    Get the file path of an apero tool recipe (without importing it)

    :param module: str, the recipe module name e.g. 'apero_processing'

    :return: str, the absolute path to the recipe script
    """
    spec = importlib.util.find_spec('apero.tools.recipes.bin.' + module)
    return str(spec.origin)


def list_runfiles(params: ParamDict) -> List[str]:
    """
    List the yaml run files in the run directory (PATH.RUN)

    :param params: ParamDict, the parameter dictionary of constants

    :return: list of strings, the run file names (sorted)
    """
    run_dir = str(params['PATH.RUN'])
    if not os.path.isdir(run_dir):
        return []
    return sorted(name for name in os.listdir(run_dir)
                  if name.endswith('.yaml') and not name.startswith('.'))


def _parse_runfile_text(lines: List[str],
                        values: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Split a run yaml file into its commented sections for display

    Sections are the "# ----- / # Title / # -----" blocks of the run file
    templates; the comment lines just above a key describe that key and
    the comments of nested keys (e.g. RUN_RECIPES) are kept per entry

    :param lines: list of strings, the raw run file lines
    :param values: dict, the loaded yaml values

    :return: list of sections, each dict(name, items) where every item is
             dict(key, value, comment, children)
    """
    separator = re.compile(r'^#\s*[-=]{5,}\s*$')
    top_key = re.compile(r'^([A-Za-z_]\w*)\s*:')
    sub_key = re.compile(r'^\s+([A-Za-z_]\w*)\s*:[^#]*(?:#\s*(.*))?$')
    sections = []
    current = dict(name='General', items=[], description='')
    header, pending = [], []
    in_header = False
    item = None
    sub_group = ''
    for line in lines:
        text = line.strip()
        if separator.match(text):
            if in_header:
                if len(current['items']) > 0:
                    sections.append(current)
                name = header[0] if len(header) > 0 else 'General'
                current = dict(name=name, items=[],
                               description=' '.join(header[1:]))
            in_header = not in_header
            header, pending, item = [], [], None
            continue
        if in_header and (text.startswith('#') or text == ''):
            if text.lstrip('#').strip():
                header.append(text.lstrip('#').strip())
            continue
        in_header = False
        # indented lines belong to the last top level key (e.g. RUN_RECIPES)
        if line[:1] in [' ', '\t'] and item is not None:
            if text.startswith('#'):
                sub_group = text.lstrip('#').strip()
                continue
            match = sub_key.match(line)
            if match and isinstance(item['value'], dict):
                key = match.group(1)
                item['children'].append(dict(
                    key=key, value=item['value'].get(key),
                    comment=(match.group(2) or '').strip(),
                    group=sub_group))
            continue
        if text.startswith('#'):
            pending.append(text.lstrip('#').strip())
            continue
        if text == '':
            pending = []
            continue
        match = top_key.match(line)
        if match:
            key = match.group(1)
            item = dict(key=key, value=values.get(key),
                        comment=' '.join(pending), children=[])
            current['items'].append(item)
            pending, sub_group = [], ''
    if len(current['items']) > 0:
        sections.append(current)
    return sections


def get_runfile_data(params: ParamDict, name: str) -> Dict[str, Any]:
    """
    Load one run file (for display in the generate panel)

    :param params: ParamDict, the parameter dictionary of constants
    :param name: str, the run file name (must be in list_runfiles)

    :return: dict(name, path, sections, raw) or dict(error)
    """
    # only names listed in the run directory are accepted (no paths)
    if name not in list_runfiles(params):
        return dict(error='unknown run file: {0}'.format(name))
    path = os.path.join(str(params['PATH.RUN']), name)
    with open(path, 'r') as rfile:
        raw = rfile.read()
    try:
        values = base.load_yaml(path) or dict()
    except Exception as yaml_error:
        return dict(name=name, path=path, raw=raw, sections=[],
                    error='could not parse yaml: {0}'.format(yaml_error))
    sections = _parse_runfile_text(raw.splitlines(), values)
    return dict(name=name, path=path, raw=raw, sections=sections)


def get_processing_options(params: ParamDict) -> List[Dict[str, Any]]:
    """
    Get the apero_processing optional arguments (from its recipe
    definition) that the generate panel exposes

    :param params: ParamDict, the parameter dictionary of constants

    :return: list of dict(name, dtype, default, options, help)
    """
    _ = params
    # deferred imports (only needed by the generate panel)
    from aperocore.constants import load_functions
    from apero.instruments import select
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    recipes = pconst.RECIPEMOD().rd.recipes
    recipe = [rec for rec in recipes if rec.name == 'apero_processing.py'][0]
    options = []
    for name, kwarg in recipe.kwargs.items():
        if name in GUI_GENERATE_HIDDEN:
            continue
        dtype = kwarg.dtype
        dtype = dtype.__name__ if isinstance(dtype, type) else str(dtype)
        # 'options' on plain arguments only holds the metavar name
        choices = None
        if dtype == 'options' and kwarg.options is not None:
            choices = [str(opt) for opt in kwarg.options]
        options.append(dict(name=name, dtype=dtype,
                            default=str(kwarg.default),
                            options=choices,
                            help=str(kwarg.helpstr)))
    return options


def build_generate_command(params: ParamDict, runfile: str,
                           options: Dict[str, Any]) -> List[str]:
    """
    Build the apero_processing command (always in queue mode)

    :param params: ParamDict, the parameter dictionary of constants
    :param runfile: str, the run file name (must be in list_runfiles)
    :param options: dict, option name -> value from the gui form

    :raises ValueError: for an unknown run file, option or option value

    :return: list of strings, the command (no shell)
    """
    if runfile not in list_runfiles(params):
        raise ValueError('unknown run file: {0}'.format(runfile))
    allowed = {opt['name']: opt for opt in get_processing_options(params)}
    cmd = [sys.executable, _script_path('apero_processing'), runfile,
           '--queue_mode']
    for key, value in (options or dict()).items():
        if key not in allowed:
            raise ValueError('unknown apero_processing option: ' + key)
        opt = allowed[key]
        if opt['dtype'] == 'switch':
            if str(value).lower() in ['true', '1', 'yes', 'on']:
                cmd.append('--' + key)
            continue
        value = str(value).strip()
        if value == '':
            continue
        if opt['options'] is not None and value not in opt['options']:
            raise ValueError('invalid value for --{0}: {1}'.format(key,
                                                                  value))
        cmd.append('--{0}={1}'.format(key, value))
    return cmd


def build_reset_command(part: Optional[str]) -> List[str]:
    """
    Build the (non-interactive) apero_reset command

    :param part: str or None, one of GUI_RESET_PARTS or 'all'/None

    :raises ValueError: for an unknown part

    :return: list of strings, the command (no shell)
    """
    cmd = [sys.executable, _script_path('apero_reset'), '--nowarn']
    if part in [None, '', 'all']:
        return cmd
    if part not in GUI_RESET_PARTS:
        raise ValueError('unknown reset part: {0}'.format(part))
    return cmd + ['--only_{0}'.format(part)]


def _display_command(cmd: List[str]) -> str:
    """
    Shell-style string of a command, with the python interpreter and
    script path replaced by the recipe name

    :param cmd: list of strings, the command

    :return: str, the display command
    """
    return shlex.join([os.path.basename(cmd[1])] + cmd[2:])


def _job_pythonpath() -> str:
    """
    PYTHONPATH making the apero packages this gui imported findable
    whatever the (possibly relative) PYTHONPATH and working directory

    :return: str, the PYTHONPATH value
    """
    pkg_roots = []
    for pkg in ['apero', 'aperocore']:
        spec = importlib.util.find_spec(pkg)
        if spec is not None and spec.origin is not None:
            pkg_roots.append(os.path.dirname(
                os.path.dirname(os.path.abspath(spec.origin))))
    if os.environ.get('PYTHONPATH'):
        pkg_roots.append(os.environ['PYTHONPATH'])
    return os.pathsep.join(pkg_roots)


def get_settings_data(params: ParamDict) -> Dict[str, Any]:
    """
    Get the queue execution settings plus the batch templates to pick from

    :param params: ParamDict, the parameter dictionary of constants

    :return: dict(slurm_only, slurm_template, templates, sbatch)
    """
    data = drs_queue.load_queue_settings(params)
    data['templates'] = list_template_names(params)
    data['sbatch'] = shutil.which('sbatch') is not None
    return data


def action_settings(params: ParamDict, state: GuiState,
                    form: Dict[str, Any]) -> Dict[str, Any]:
    """
    Save the queue execution settings

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state
    :param form: dict, slurm_only (bool) and slurm_template (str)

    :return: dict, the saved settings and a message
    """
    slurm_only = drs_text.true_text(form.get('slurm_only', False))
    settings = drs_queue.save_queue_settings(params, slurm_only,
                                             form.get('slurm_template'))
    if settings['slurm_only']:
        message = ('Settings: all APERO jobs run through Slurm (template '
                   '"{0}")'.format(settings['slurm_template']))
    else:
        message = 'Settings: APERO jobs may run on this machine'
    state.add_message(message, 'actions')
    state.data_version += 1
    return dict(settings, message=message)


def _wait_slurm_job(params: ParamDict, proc_id: Optional[str], job_id: str,
                    rc_path: str) -> int:
    """
    Wait for a submitted single-command Slurm job to finish

    :param params: ParamDict, the parameter dictionary of constants
    :param proc_id: str or None, the registered process id
    :param job_id: str, the Slurm job id
    :param rc_path: str, the exit code file written by the job

    :return: int, the exit code (-1 if the job died without one, e.g.
             time limit, out of memory or scancel)
    """
    proc_dir = drs_queue.get_proc_dir(params)
    gone_since = None
    while True:
        if os.path.exists(rc_path):
            with open(rc_path) as rc_file:
                text = rc_file.read().strip()
            return int(text) if text.lstrip('-').isdigit() else 1
        record = drs_queue_procs.load(proc_dir, proc_id) if proc_id else None
        # stopped from the Processes tab (scancel)
        if record is not None and record.get('finished'):
            return int(record.get('returncode') or -15)
        states = drs_queue_procs.slurm_states([job_id])
        if states is not None and job_id not in states:
            gone_since = gone_since or time.time()
            if time.time() - gone_since > GUI_SLURM_GONE_GRACE:
                return -1
        time.sleep(GUI_SLURM_POLL)


def _run_slurm_job(params: ParamDict, state: GuiState, kind: str,
                   cmd: List[str], display: str, log_path: str,
                   stdin_text: Optional[str], channel: str
                   ) -> Tuple[int, Optional[str]]:
    """
    Run a generate/reset command as a Slurm job (slurm-only queues) and
    wait for it - the job output goes to the same log the console shows

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state
    :param kind: str, the job name (e.g. 'Generate')
    :param cmd: list of strings, the command (no shell)
    :param display: str, the display command
    :param log_path: str, the job output file
    :param stdin_text: str or None, text sent to the command's stdin
    :param channel: str, the gui page owning the job

    :return: tuple, 1. exit code, 2. registered process id (or None)
    """
    settings = drs_queue.load_queue_settings(params)
    template = drs_queue.load_template(params, settings['slurm_template'])
    command = 'PYTHONPATH={0} {1}'.format(shlex.quote(_job_pythonpath()),
                                          shlex.join(cmd))
    if stdin_text:
        command = 'printf %s {0} | {1}'.format(shlex.quote(stdin_text),
                                               command)
    stem = os.path.splitext(log_path)[0]
    script_path, rc_path = stem + '.sbatch', stem + '.rc'
    job_name = '{0}_{1}'.format(template.get('job_name', 'apero_queue'),
                                kind.lower())
    sargs = [script_path, template, job_name, command, log_path, rc_path]
    drs_queue.write_single_job_script(*sargs)
    if shutil.which('sbatch') is None:
        output_text, returncode = '"sbatch" not found on this machine', 1
    else:
        output = subprocess.run(['sbatch', '--parsable', script_path],
                                capture_output=True, text=True, timeout=120)
        output_text = (output.stderr or output.stdout).strip()
        returncode = output.returncode
    if returncode != 0:
        with open(log_path, 'w') as logfile:
            logfile.write('sbatch failed: {0}\n'.format(output_text))
        return returncode, None
    job_id = output.stdout.strip().split(';')[0]
    rkwargs: Dict[str, Any] = dict(cmd=display, owner='gui',
                                   log_paths=[log_path],
                                   slurm_jobs=[job_id],
                                   artifact_paths=[script_path, rc_path])
    label = '{0} [slurm {1}]'.format(display, job_id)
    proc_id = drs_queue_procs.register(drs_queue.get_proc_dir(params),
                                       kind.lower(), label, **rkwargs)
    state.add_message('{0} submitted as Slurm job {1} - waiting for it to '
                      'finish'.format(kind, job_id), channel)
    return _wait_slurm_job(params, proc_id, job_id, rc_path), proc_id


def _start_job(params: ParamDict, state: GuiState, kind: str,
               cmd: List[str], stdin_text: Optional[str] = None,
               on_done: Optional[Callable[[int], None]] = None
               ) -> Dict[str, Any]:
    """
    Run a command (generate/reset) as the gui background action, with its
    output written to a log file the browser can follow

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state
    :param kind: str, the job name (e.g. 'Generate')
    :param cmd: list of strings, the command (no shell)
    :param stdin_text: str or None, text sent to the command's stdin
    :param on_done: callable or None, called with the return code

    :return: dict(started, message)
    """
    log_dir = os.path.join(str(params['PATH.OTHER']), GUI_JOB_DIR)
    os.makedirs(log_dir, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    log_path = os.path.join(log_dir, '{0}-{1}.log'.format(kind.lower(),
                                                          stamp))
    display = _display_command(cmd)
    channel = 'generate' if kind == 'Generate' else 'actions'
    slurm_only = drs_queue.load_queue_settings(params)['slurm_only']

    def _run() -> None:
        """Execute the command, update job state, and record its result."""
        state.job = dict(kind=kind, cmd=display, path=log_path,
                         running=True, returncode=None,
                         started=time.strftime('%H:%M:%S'))
        state.jobs[channel] = state.job
        state.add_message('{0} started: {1}'.format(kind, display), channel)
        env = dict(os.environ)
        env['PYTHONUNBUFFERED'] = '1'
        env['PYTHONPATH'] = _job_pythonpath()
        stdin = subprocess.PIPE if stdin_text else subprocess.DEVNULL
        returncode = -1
        proc_id = None
        try:
            if slurm_only:
                jargs = [params, state, kind, cmd, display, log_path,
                         stdin_text, channel]
                returncode, proc_id = _run_slurm_job(*jargs)
            else:
                # run from home: apero_reset refuses to run inside a
                #   directory it would reset; own session so a stop also
                #   reaches the children (e.g. multiprocessing workers)
                popen_kwargs = dict(stderr=subprocess.STDOUT, stdin=stdin,
                                    env=env, cwd=os.path.expanduser('~'),
                                    start_new_session=True)
                with open(log_path, 'w') as logfile:
                    process = subprocess.Popen(cmd, stdout=logfile,
                                               **popen_kwargs)
                    rkwargs: Dict[str, Any] = dict(cmd=display,
                                                   pid=process.pid,
                                                   owner='gui',
                                                   log_paths=[log_path])
                    proc_id = drs_queue_procs.register(
                        drs_queue.get_proc_dir(params), kind.lower(),
                        display, **rkwargs)
                    if stdin_text:
                        process.stdin.write(stdin_text.encode())
                        process.stdin.close()
                    returncode = process.wait()
        finally:
            state.job['running'] = False
            state.job['returncode'] = returncode
        proc_dir = drs_queue.get_proc_dir(params)
        record = drs_queue_procs.load(proc_dir, proc_id) if proc_id else None
        # a stop from the Processes tab already finished the record
        if record is None or not record.get('finished'):
            drs_queue_procs.finish(proc_dir, proc_id, returncode)
        if returncode == 0:
            state.add_message('{0} finished'.format(kind), channel)
        else:
            tail = '\n'.join(_job_tail(log_path, 10))
            state.add_message('{0} FAILED (exit code {1}):\n{2}'.format(
                kind, returncode, tail), channel)
        if on_done is not None:
            on_done(returncode)
        # anything that changed on disk must be reloaded by the browser
        state.data_version += 1

    started = state.start_action(kind, _run, tuple())
    if started:
        return dict(started=True, message='{0} started'.format(kind))
    return dict(started=False, message='busy - action already running')


def _job_tail(path: str, nlines: int, keep_ansi: bool = False) -> List[str]:
    """
    Get the last lines of a job log (see aperocore.gui.webapp.job_tail)

    :param path: str, the job log path
    :param nlines: int, the number of lines to return
    :param keep_ansi: bool, if True keep ANSI colour codes (for the browser
                      to colour), otherwise strip them

    :return: list of strings, the lines
    """
    return gui_webapp.job_tail(path, nlines, keep_ansi=keep_ansi)


def get_job_data(state: GuiState,
                 channel: Optional[str] = None) -> Dict[str, Any]:
    """
    Get the current/last generate or reset job (with its output tail)

    :param state: GuiState, the shared gui state
    :param channel: str or None, page owning the job, or latest job

    :return: dict, the job (empty if no job has run yet)
    """
    source = state.job if channel is None else state.jobs.get(channel)
    if source is None:
        return dict()
    job = dict(source)
    job['lines'] = _job_tail(job['path'], GUI_JOB_TAIL, keep_ansi=True)
    return job


def action_generate(params: ParamDict, state: GuiState,
                    runfile: Optional[str] = None,
                    options: Optional[Dict[str, Any]] = None,
                    mode: str = 'static') -> Dict[str, Any]:
    """
    Start apero_processing in queue mode (fills the pending queue)

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state
    :param runfile: str, the run file name
    :param options: dict, apero_processing option name -> value
    :param mode: str, 'static' (run file) - 'dynamic' is not available yet

    :return: dict(started, message)
    """
    if mode != 'static':
        return dict(started=False, message='dynamic mode: coming soon')
    try:
        cmd = build_generate_command(params, str(runfile or ''), options)
    except ValueError as value_error:
        return dict(started=False, message=str(value_error))

    def _report(returncode: int) -> None:
        """Report the pending queue size after generation completes."""
        pending = drs_queue.list_queue_entries(
            params, states=[drs_queue.QUEUE_PENDING_DIR])
        state.add_message('Queue now has {0} pending task(s)'.format(
            len(pending)), 'generate')

    return _start_job(params, state, 'Generate', cmd, on_done=_report)


def action_reset_data(params: ParamDict, state: GuiState,
                      part: Optional[str] = None) -> Dict[str, Any]:
    """
    Start apero_reset.py (no confirmation prompts - the browser confirms)

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state
    :param part: str or None, 'all' (default) or one of GUI_RESET_PARTS

    :return: dict(started, message)
    """
    try:
        cmd = build_reset_command(part)
    except ValueError as value_error:
        return dict(started=False, message=str(value_error))
    # answers "create missing directory?" questions apero_reset may ask
    return _start_job(params, state, 'Reset', cmd, stdin_text='Y\n' * 100,
                      on_done=lambda _: drs_queue.setup_queue_directories(
                          params))


# =============================================================================
# Define server functions
# =============================================================================
def get_runtime_info() -> Dict[str, Any]:
    """Capture dashboard worker and checkout information at startup.

    The Git details describe the files on disk at capture time, not
    necessarily code loaded by previously started processes.

    :return: JSON-serializable worker and checkout information.
    """
    queue_source = os.path.realpath(drs_queue.__file__)
    gui_source = os.path.realpath(__file__)
    info: Dict[str, Any] = dict()
    info['version'] = __version__
    info['user'] = getpass.getuser()
    info['hostname'] = socket.gethostname()
    info['pid'] = os.getpid()
    info['started'] = datetime.datetime.now(
        datetime.timezone.utc).isoformat()
    info['python'] = sys.version.split()[0]
    info['python_executable'] = sys.executable
    info['queue_source'] = queue_source
    info['config'] = os.environ.get('DRS_UCONFIG')
    info['git'] = dict()

    # Refuse to identify a surrounding checkout unless it tracks this module.
    git_dir = os.path.dirname(queue_source)
    prefix = ['git', '-C', git_dir]
    try:
        subprocess.run(prefix + ['ls-files', '--error-unmatch', '--',
                                 queue_source],
                       check=True, capture_output=True, text=True, timeout=5)
        commit = subprocess.run(
            prefix + ['show', '-s', '--format=%H%n%cI', 'HEAD'],
            check=True, capture_output=True, text=True, timeout=5)
        branch = subprocess.run(
            prefix + ['rev-parse', '--abbrev-ref', 'HEAD'],
            check=True, capture_output=True, text=True, timeout=5)
        status = subprocess.run(
            prefix + ['status', '--porcelain', '--untracked-files=no',
                      '--', queue_source, gui_source],
            check=True, capture_output=True, text=True, timeout=5)
        commit_hash, commit_date = commit.stdout.strip().split('\n', 1)
        info['git'] = dict(commit=commit_hash, commit_date=commit_date,
                           branch=branch.stdout.strip(),
                           queue_sources_modified=bool(status.stdout.strip()))
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        detail = getattr(error, 'stderr', None)
        if isinstance(detail, bytes):
            detail = detail.decode('utf-8', errors='replace')
        info['git'] = dict(error=(detail or str(error)).strip())
    return info


def _plot_proxy_handler(
    handler: Type[BaseHTTPRequestHandler]
    ) -> Type[BaseHTTPRequestHandler]:
    """Add plot security headers to responses from the queue supervisor.

    :param handler: Existing queue supervisor request handler.
    :return: Handler preserving its behavior with plot security headers.
    """
    class PlotProxyHandler(handler):
        """Preserve the security header on proxied plot responses."""

        def end_headers(self) -> None:
            """Add nosniff before completing plot response headers.

            :return: None.
            """
            if urlparse(self.path).path in ['/api/plots', '/api/plot_png']:
                self.send_header('X-Content-Type-Options', 'nosniff')
            super().end_headers()

    return PlotProxyHandler


def _make_handler(
    params: ParamDict, state: GuiState, rows: int
    ) -> Type[BaseHTTPRequestHandler]:
    """
    Create the http request handler class for the queue gui server

    The handler routes requests to the content/action functions (which
    are the flask-reusable layer)

    :param params: ParamDict, the parameter dictionary of constants
    :param state: GuiState, the shared gui state (busy flag/log)
    :param rows: int, the number of rows per page in the status table

    :return: Generated request handler class for the queue GUI server.
    """
    runtime_info = get_runtime_info()

    class QueueSharedView(gui_webapp.GuiApp):
        """Adapt shared read-only viewers to this queue's profile roots."""

        def file_roots(self) -> List[str]:
            """Return existing configured APERO data directories.

            :return: allowed absolute directories
            """
            return list(get_project_roots(params).values())

    shared_view = QueueSharedView()

    class QueueGuiHandler(BaseHTTPRequestHandler):
        """Request handler for the queue gui server"""

        def _send(self, content: str, ctype: str = 'application/json',
              code: int = 200) -> None:
            """Send a response and tolerate a client closing the connection.

            :param content: Response body before UTF-8 encoding.
            :param ctype: MIME content type, without a charset suffix.
            :param code: HTTP response status code.
            :return: None. Writes the response to the client socket.
            """
            body = content.encode('utf-8')
            # the browser may abandon a request (reload, closed tab)
            try:
                self.send_response(code)
                self.send_header('Content-Type',
                                 '{0}; charset=utf-8'.format(ctype))
                self.send_header('X-Content-Type-Options', 'nosniff')
                if urlparse(self.path).path in ['/api/plots', '/api/plot_png']:
                    self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _read_json(self) -> Dict[str, Any]:
            """Read the request body as a json dictionary"""
            try:
                length = int(self.headers.get('Content-Length', 0))
                if length == 0:
                    return dict()
                return json.loads(self.rfile.read(length))
            except (ValueError, TypeError):
                return dict()

        def log_message(self, fmt: str, *args: Any) -> None:
            """Suppress the default BaseHTTPRequestHandler log output.

            :param fmt: Format string supplied by the HTTP server.
            :param args: Values that would be interpolated into the message.
            :return: None. Request messages are logged by the queue GUI.
            """
            _ = fmt, args

        # pylint: disable=invalid-name
        def do_GET(self) -> None:
            """Handle GET requests (dashboard + read-only api)"""
            self._safe(self._get)

        # pylint: disable=invalid-name
        def do_POST(self) -> None:
            """Handle POST requests (actions)"""
            self._safe(self._post)

        def _safe(self, handler: Callable[[], None]) -> None:
            """Run a handler, returning a json error instead of dropping
            the connection if it raises"""
            try:
                handler()
            except Exception as gui_error:
                emsg = '{0}: {1}'.format(type(gui_error).__name__,
                                         gui_error)
                wargs = [self.path, emsg]
                # warning: Queue GUI request {0} failed: {1}
                WLOG(params, 'warning', textentry('10-513-00003', args=wargs),
                     sublevel=2)
                self._send(json.dumps(dict(error=emsg)), code=500)

        def _send_bytes(self, body: bytes, ctype: str) -> None:
            """Send a binary response (e.g. the icon).

            :param body: Response body.
            :param ctype: MIME content type.
            :return: None. Writes the response to the client socket.
            """
            try:
                self.send_response(200)
                self.send_header('Content-Type', ctype)
                self.send_header('X-Content-Type-Options', 'nosniff')
                if ctype.startswith('image/'):
                    self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _send_shared(self, response: gui_webapp.Response) -> None:
            """Send a shared viewer response with its original status.

            :param response: shared GUI response
            :return: None
            """
            try:
                self.send_response(response.code)
                self.send_header('Content-Type', response.ctype)
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(response.body)))
                self.end_headers()
                self.wfile.write(response.body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _get(self) -> None:
            """Route GET requests"""
            parsed = urlparse(self.path)
            route = parsed.path
            shared_get = {'/api/fits/info': shared_view.api_fits_info,
                          '/api/fits/image': shared_view.api_fits_image,
                          '/api/fits/table': shared_view.api_fits_table,
                          '/api/figure/poll': shared_view.api_figure_poll,
                          '/api/figure/mpl.js': shared_view.api_figure_asset,
                          '/api/figure/mpl.css': shared_view.api_figure_asset}
            if route in shared_get:
                request = gui_webapp.Request('GET', self.path, None,
                                             self.client_address[0])
                self._send_shared(shared_get[route](request))
                return
            if route.startswith('/_images/'):
                from aperocore.gui import mpl_view
                image = mpl_view.toolbar_image(route[len('/_images/'):])
                if image is None:
                    self._send('not found', ctype='text/plain', code=404)
                else:
                    self._send_bytes(image, 'image/png')
                return
            # the icon (top right corner and browser tab)
            if route == GUI_ICON_ROUTE and os.path.isfile(GUI_ICON_PATH):
                with open(GUI_ICON_PATH, 'rb') as ifile:
                    self._send_bytes(ifile.read(),
                                     'image/vnd.microsoft.icon')
                return
            # shared aperocore assets (only the standalone ones)
            if route.startswith(CORE_ASSET_ROUTE):
                # the requested asset file name
                name = route[len(CORE_ASSET_ROUTE):]
                # refuse anything not on the shared standalone list
                if name not in gui_webapp.STANDALONE_ASSETS:
                    self._send('not found', ctype='text/plain', code=404)
                    return
                # the asset path inside aperocore's static directory
                asset_path = os.path.join(gui_webapp.CORE_STATIC_DIR, name)
                # its content type from the file extension
                ctype = CORE_ASSET_TYPES[os.path.splitext(name)[1]]
                with open(asset_path, 'rb') as afile:
                    self._send_bytes(afile.read(), ctype)
                return
            # the dashboard page
            if route in ['/', '/index.html']:
                self._send(render_dashboard(params, rows),
                           ctype='text/html')
            # the queue status (entries + counts)
            elif route == '/api/status':
                query = parse_qs(parsed.query)
                qstate = query.get('qstate', ['all'])[0]
                if qstate in drs_queue.QUEUE_SUB_DIRS:
                    states = [qstate]
                else:
                    states = None
                data = get_status_data(params, states=states)
                self._send(json.dumps(data))
            # the (incremental) log of one queue task
            elif route == '/api/log':
                query = parse_qs(parsed.query)
                qid = query.get('qid', [''])[0]
                try:
                    offset = int(query.get('offset', ['-1'])[0])
                except (TypeError, ValueError):
                    offset = -1
                data = get_task_log(params, qid, offset)
                self._send(json.dumps(data))
            elif route == '/api/progress':
                query = parse_qs(parsed.query)
                qid = query.get('qid', [''])[0]
                attempt = query.get('attempt', [None])[0]
                data = get_task_progress(params, qid, attempt)
                data['tree'] = gui_progress_tree.from_events(
                    data['plan'], data['events'])
                self._send(json.dumps(data))
            elif route == '/api/plot_inventory':
                self._send(json.dumps(get_plot_inventory(params)))
            elif route == '/api/project_roots':
                self._send(json.dumps(dict(roots=get_project_roots(params))))
            elif route == '/api/project_image':
                query = parse_qs(parsed.query)
                root = query.get('root', [''])[0]
                path = query.get('path', [''])[0]
                image, content_type = get_project_image(params, root, path)
                if image is None or content_type is None:
                    self._send(json.dumps(dict(error='file unavailable')),
                               code=404)
                else:
                    self._send_bytes(image, content_type)
            elif route in ['/api/project_list', '/api/project_text']:
                query = parse_qs(parsed.query)
                root = query.get('root', [''])[0]
                path = query.get('path', [''])[0]
                data = get_project_file(params, root, path,
                                        text=route == '/api/project_text')
                self._send(json.dumps(data),
                           code=403 if data.get('error') else 200)
            elif route == '/api/source':
                query = parse_qs(parsed.query)
                qid = query.get('qid', [''])[0]
                attempt = query.get('attempt', [''])[0]
                source_file = query.get('file', [''])[0]
                try:
                    line = int(query.get('line', ['0'])[0])
                except (TypeError, ValueError):
                    line = 0
                data = get_task_source(params, qid, attempt,
                                        source_file, line)
                self._send(json.dumps(data),
                           code=404 if data['error'] else 200)
            elif route == '/api/step_function':
                query = parse_qs(parsed.query)
                qid = query.get('qid', [''])[0]
                attempt = query.get('attempt', [None])[0]
                function = query.get('function', [''])[0]
                data = get_task_function(params, qid, attempt, function)
                self._send(json.dumps(data),
                           code=404 if data['error'] else 200)
            elif route in ['/api/plots', '/api/plot_png']:
                query = parse_qs(parsed.query)
                qid = query.get('qid', [''])[0]
                attempt = query.get('attempt', [''])[0]
                filename = None
                if route == '/api/plot_png':
                    filename = query.get('file', [''])[0]
                data = get_task_plots(params, qid, attempt, filename)
                if filename is not None:
                    if data['error'] is not None:
                        self._send(json.dumps(data), code=404)
                    else:
                        self._send_bytes(data['image'], 'image/png')
                else:
                    self._send(json.dumps(data))
            # the registered processes (generate/reset/run/batch/chain)
            # task timing + binned performance statistics
            elif route == '/api/stats':
                self._send(json.dumps(get_stats_data(params)))
            elif route == '/api/processes':
                self._send(json.dumps(get_process_data(params),
                                      default=str))
            # current user's live Slurm jobs (only available on Slurm hosts)
            elif route == '/api/slurm':
                self._send(json.dumps(
                    drs_queue_procs.slurm_job_details(),
                    default=str,
                ))
            # the (incremental) log of one registered process
            elif route == '/api/process_log':
                query = parse_qs(parsed.query)
                proc_id = query.get('id', [''])[0]
                try:
                    index = int(query.get('file', ['0'])[0])
                    offset = int(query.get('offset', ['-1'])[0])
                except (TypeError, ValueError):
                    index, offset = 0, -1
                data = get_process_log(params, proc_id, index, offset)
                self._send(json.dumps(data))
            # one row per Slurm job of a batch/chain process
            elif route == '/api/process_jobs':
                query = parse_qs(parsed.query)
                proc_id = query.get('id', [''])[0]
                self._send(json.dumps(get_process_jobs(params, proc_id)))
            # the gui state (busy flag + activity log)
            elif route == '/api/state':
                job = state.job or dict()
                data = dict(busy=state.busy, messages=state.messages,
                            activity_messages=state.activity_messages,
                            data_version=state.data_version,
                            active_action=state.active_action,
                            slurm_only=drs_queue.load_queue_settings(
                                params)['slurm_only'],
                            job_running=bool(job.get('running')),
                            job_kind=job.get('kind'))
                self._send(json.dumps(data))
            elif route == '/api/runtime_info':
                self._send(json.dumps(runtime_info))
            elif route == '/api/profile_identity':
                config = os.environ.get('DRS_UCONFIG', '')
                profile_id = os.path.basename(os.path.normpath(config))
                identity = dict(instrument=params['OBS.INSTRUMENT'],
                                profile_id=profile_id, config=config)
                self._send(json.dumps(identity))
            elif route == '/api/diagnostics':
                if not drs_queue_diagnostics.loopback_allowed(
                        self.client_address[0]):
                    message = textentry('ARI_DIAGNOSTICS_ERROR',
                                        args=['queue_loopback_required'])
                    self._send(json.dumps(dict(error=str(message))), code=403)
                else:
                    data = drs_queue_diagnostics.collect(params)
                    self._send(json.dumps(data, allow_nan=False))
            # the current/last generate or reset command output
            elif route == '/api/job':
                query = parse_qs(parsed.query)
                channel = query.get('channel', [None])[0]
                self._send(json.dumps(get_job_data(state, channel)))
            # the run files that generate can use
            elif route == '/api/runfiles':
                self._send(json.dumps(dict(names=list_runfiles(params))))
            # one run file (sections + raw text)
            elif route == '/api/runfile':
                query = parse_qs(parsed.query)
                name = query.get('name', [''])[0]
                self._send(json.dumps(get_runfile_data(params, name),
                                      default=str))
            # the apero_processing options shown by generate
            elif route == '/api/processing_options':
                data = dict(options=get_processing_options(params),
                            reset_parts=GUI_RESET_PARTS)
                self._send(json.dumps(data))
            # the list of saved batch template names
            elif route == '/api/templates':
                data = dict(names=list_template_names(params))
                self._send(json.dumps(data))
            # the queue execution settings (slurm-only mode)
            elif route == '/api/settings':
                self._send(json.dumps(get_settings_data(params)))
            # the batch template values (optional ?name= query param)
            elif route == '/api/template':
                query = parse_qs(parsed.query)
                name = query.get('name', [None])[0]
                self._send(json.dumps(get_template_data(params, name)))
            # unknown route
            else:
                self._send(json.dumps(dict(error='not found')),
                           code=404)

        def _post(self) -> None:
            """Route POST requests"""
            parsed = urlparse(self.path)
            route = parsed.path
            form = self._read_json()
            if route == '/api/status_timings':
                qids = form.get('qids', [])
                if not isinstance(qids, list):
                    qids = []
                qids = [qid for qid in qids if isinstance(qid, str)]
                self._send(json.dumps(get_status_timings(params, qids)))
                return
            if route == '/api/figure/open':
                result = open_task_figure(params, str(form.get('qid', '')),
                                          str(form.get('attempt', '')),
                                          str(form.get('file', '')))
                self._send(json.dumps(result),
                           code=403 if result.get('error') else 200)
                return
            shared_post = {'/api/fits/plot': shared_view.api_fits_plot,
                           '/api/figure/send': shared_view.api_figure_send,
                           '/api/figure/close': shared_view.api_figure_close}
            if route in shared_post:
                request = gui_webapp.Request('POST', self.path, form,
                                             self.client_address[0])
                self._send_shared(shared_post[route](request))
                return
            # run the next task(s)
            if route == '/api/run':
                response = action_run(params, state,
                                      cores=form.get('cores'),
                                      mpmode=form.get('mpmode'),
                                      ntasks=form.get('ntasks'),
                                      qid=form.get('qid'),
                                      stream_progress=form.get(
                                          'stream_progress'),
                                      stream_plots=form.get('stream_plots'))
                self._send(json.dumps(response))
            # create (and optionally submit) batch scripts
            elif route == '/api/batch':
                response = action_batch(
                    params, state, per_batch=form.get('per_batch'),
                    n_batches=form.get('n_batches'),
                    submit=form.get('submit', False),
                    dry_run=form.get('dry_run', False),
                    template_name=form.get('template'),
                    stream_progress=form.get('stream_progress'),
                    stream_plots=form.get('stream_plots'))
                self._send(json.dumps(response))
            # create (and optionally submit) dependency-chained arrays
            elif route == '/api/chain':
                response = action_chain(
                    params, state, per_batch=form.get('per_batch'),
                    submit=form.get('submit', False),
                    dry_run=form.get('dry_run', False),
                    template_name=form.get('template'),
                    stream_progress=form.get('stream_progress'),
                    stream_plots=form.get('stream_plots'))
                self._send(json.dumps(response))
            # reset the queue
            elif route == '/api/reset':
                response = action_reset(params, state,
                                        qstate=form.get('qstate',
                                                        'all'),
                                        dry_run=form.get('dry_run',
                                                         False))
                self._send(json.dumps(response))
            # run queue action(s) from the status page
            elif route == '/api/action':
                response = action_queue(params, state,
                                        qaction=form.get('qaction'),
                                        qid=form.get('qid'))
                self._send(json.dumps(response))
            # stop processes / tidy the process list
            elif route == '/api/process':
                ids = form.get('ids') or []
                if not isinstance(ids, list):
                    ids = []
                response = action_process(params, state,
                                          str(form.get('op', '')), ids)
                self._send(json.dumps(response))
            # save the batch template (name defaults to "default")
            elif route == '/api/template':
                name = form.get('name')
                result = set_template_data(params, form, name)
                msg = 'Batch template "{0}" saved to {1}'
                msg = msg.format(drs_queue.sanitize_template_name(name),
                                 result['path'])
                state.add_message(msg)
                response = dict(template=result['template'],
                                path=result['path'], message=msg)
                self._send(json.dumps(response))
            # fill the queue with apero_processing (queue mode)
            elif route == '/api/generate':
                response = action_generate(
                    params, state, runfile=form.get('runfile'),
                    options=form.get('options'),
                    mode=form.get('mode', 'static'))
                self._send(json.dumps(response))
            # reset apero data with apero_reset.py
            elif route == '/api/reset_data':
                response = action_reset_data(params, state,
                                             part=form.get('part'))
                self._send(json.dumps(response))
            # save the queue execution settings (slurm-only mode)
            elif route == '/api/settings':
                self._send(json.dumps(action_settings(params, state, form)))
            # shut down the gui server
            elif route == '/api/shutdown':
                self._send(json.dumps(dict(message='shutting down')))
                # shutdown must run in another thread (shutdown blocks
                #   until the current request is finished)
                threading.Thread(target=self.server.shutdown,
                                 daemon=True).start()
            # unknown route
            else:
                self._send(json.dumps(dict(error='not found')),
                           code=404)

    # return the handler class
    return QueueGuiHandler


def log_headless_profiles(params: ParamDict) -> None:
    """Log registered profile names and paths on the queue host.

    :param params: APERO parameters for logging.
    :return: None.
    """
    from apero.setup.gui import commands

    try:
        profiles = commands.read_profiles()
    except (OSError, UnicodeError) as error:
        wargs = [commands.PROFILE_FILE, str(error)]
        WLOG(params, 'warning', textentry('40-513-00067', args=wargs))
        return
    margs = [commands.PROFILE_FILE]
    lines = [str(textentry('40-513-00066', args=margs))]
    if profiles:
        lines.extend('  {0} = {1}'.format(name, path)
                     for name, path in profiles.items())
    else:
        lines.append('  ' + str(textentry('40-513-00064')))
    lines.append(str(textentry('40-513-00063')))
    WLOG(params, '', '\n'.join(lines), wrap=False)


def queue_gui(params: ParamDict) -> None:
    """
    Gui mode: start the queue dashboard web server and optionally open it
    in a browser.

    The dashboard shows the queue status (coloured by state, filterable,
    sortable, paginated) and has action buttons to run the next task(s),
    create/submit batch scripts, reset the queue and edit the batch
    template settings. Stop the server with Ctrl+C or the Shutdown
    button in the dashboard. The --headless option disables automatic
    browser launching.

    The --host and --port arguments control where the server listens
    (default 127.0.0.1:8090 - localhost only for safety) and --rows sets
    the status table page size.

    :param params: ParamDict, the parameter dictionary of constants

    :return: None
    """
    # make sure the queue directories exist
    drs_queue.setup_queue_directories(params)
    # -------------------------------------------------------------------------
    # get the host from user inputs (default localhost)
    host = GUI_DEFAULT_HOST
    if 'HOST' in params['INPUTS']:
        value = params['INPUTS']['HOST']
        if not drs_text.null_text(value, ['', 'None']):
            host = str(value)
    # get the port from user inputs (default 8090)
    port = GUI_DEFAULT_PORT
    if 'PORT' in params['INPUTS']:
        value = params['INPUTS']['PORT']
        try:
            port = int(value)
        except (TypeError, ValueError):
            port = GUI_DEFAULT_PORT
    # get the rows per page from user inputs (default 100)
    rows = GUI_DEFAULT_ROWS
    if 'ROWS' in params['INPUTS']:
        value = params['INPUTS']['ROWS']
        try:
            rows = max(1, int(value))
        except (TypeError, ValueError):
            rows = GUI_DEFAULT_ROWS
    # -------------------------------------------------------------------------
    worker_port = os.environ.get(drs_queue_server.WORKER_PORT_ENV)
    if worker_port is not None:
        host, port = GUI_DEFAULT_HOST, int(worker_port)
    supervised = worker_port is None
    # create the shared gui state
    state = GuiState()
    state.add_message('Queue GUI started')
    # create the request handler class
    handler = _make_handler(params, state, rows)
    # -------------------------------------------------------------------------
    # start the server (try the next ports if the default is taken)
    server = None
    port_attempts = GUI_PORT_ATTEMPTS if supervised else 1
    for p_it in range(port_attempts):
        try:
            address = (host, port + p_it)
            if supervised:
                command = [sys.executable] + sys.orig_argv[1:]
                if params['INPUTS'].get('ALLPROFILES', False):
                    config = os.environ.get('DRS_UCONFIG', '')
                    server = drs_queue_server.MultiProfileServer(
                        address, command, config)
                else:
                    server = drs_queue_server.QueueServer(address, command)
                proxy_handler = getattr(server, 'RequestHandlerClass', None)
                if proxy_handler is not None:
                    server.RequestHandlerClass = _plot_proxy_handler(
                        proxy_handler)
            else:
                server = ThreadingHTTPServer(address, handler)
            port = port + p_it
            break
        except OSError:
            continue
    # deal with no free port found
    if server is None:
        eargs = [port, port + GUI_PORT_ATTEMPTS]
        # error: Queue: Could not find a free port (tried {0}-{1})
        WLOG(params, 'error', textentry('09-513-00003', args=eargs))
        return
    headless = params['INPUTS'].get('HEADLESS', False)
    allprofiles = params['INPUTS'].get('ALLPROFILES', False)
    if supervised and headless:
        def log_connection(host: str, config: str) -> None:
            """Log one client and configuration pair.

            :param host: Client IP address observed by the listener.
            :param config: Worker DRS_UCONFIG directory.
            :return: None.
            """
            margs = [host, config]
            WLOG(params, '', textentry('40-513-00068', args=margs),
                 wrap=False)

        tracker = getattr(server, 'connection_tracker', None)
        if tracker is not None:
            tracker.callback = log_connection
    if supervised and headless and allprofiles:
        log_headless_profiles(params)
    if supervised:
        server.start_worker()
    # -------------------------------------------------------------------------
    # log where the dashboard is
    url = 'http://{0}:{1}/'.format(host, port)
    margs = [url]
    message_key = '40-513-00028' if supervised else '40-513-00047'
    WLOG(params, 'info', textentry(message_key, args=margs))
    # try to open the dashboard in a browser (ignore failures - e.g. on
    #   a headless machine the user can open the url manually)
    if supervised and not headless:
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception as _:
            pass
    # -------------------------------------------------------------------------
    # serve until shutdown (Ctrl+C or the dashboard shutdown button)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        if supervised:
            try:
                state.busy = server.worker_request('/api/state')['busy']
            except Exception:
                state.busy = False
        # optional interactive stop when Ctrl+C is used from terminal
        if state.busy:
            prompt = ('Queue: Action is running. Stop running tasks and '
                      'move them back to pending? [y/N]: ')
            try:
                user_input = input(prompt).strip().lower()
            except (EOFError, KeyboardInterrupt):
                user_input = ''
            if user_input.startswith('y'):
                state.cancel.set()
                if supervised:
                    stop_form = dict(qaction='stop_all_running')
                    result = server.worker_request('/api/action', stop_form)
                else:
                    result = drs_queue.queue_action_core(
                        params, 'stop_all_running')
                if result['success']:
                    WLOG(params, 'info', result['message'])
                else:
                    WLOG(params, 'warning', result['message'],
                         sublevel=2)
            else:
                # log: Queue: Leaving running tasks active
                WLOG(params, '', textentry('40-513-00023'))
    finally:
        server.server_close()
        if supervised:
            server.finish_worker()
    # if action still running, keep process alive until worker completes
    if state.busy and state.worker is not None:
        # log: Queue: Waiting for active action to finish
        WLOG(params, '', textentry('40-513-00022'))
        state.worker.join()
    # log that the server has stopped
    # log: Queue: Dashboard stopped
    WLOG(params, '', textentry('40-513-00021'))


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




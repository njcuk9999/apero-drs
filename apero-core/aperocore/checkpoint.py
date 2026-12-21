#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Step checkpoints: stop a program between steps, change its parameters,
re-run later steps, and go back to an earlier step

A program declares its work as an ordered list of Step objects. Each step
takes the state dictionary (named values handed from step to step) and
returns the values it adds or replaces. run() executes the steps, records
each as a progress step, and (when a checkpoint directory is given) saves
the state after every step:

    <save_dir>/<step key>/values.json   non-array values (JSON types only)
    <save_dir>/<step key>/meta.json     provenance and array references
                                        (written last)
    <store_dir>/<sha256>.npy            numpy arrays (no pickle), stored
                                        once per content and shared by
                                        every checkpoint referencing them

Arrays are stored by content hash because each checkpoint holds the whole
state so far: unchanged arrays (and the arrays of a resumed checkpoint)
are written once, not once per step. The store defaults to
<save_dir>/objects; give several save directories one store to share
arrays between runs.

Only the work done so far is saved. Program objects (parameters, recipes,
loggers, database connections) are rebuilt by a normal start of the
program; a resumed run then loads the state of a checkpoint and continues
with the step after it.

Each checkpoint records, for every step completed so far:

    settings   the explicit step inputs declared on the Step
    params     every parameter the step read (detected through the
               params.used read counter) with its value
    code       a hash of the source of the step's work functions

Resuming compares these with the rebuilt program: a changed setting or
parameter that an already completed step used makes the checkpoint stale
(CheckpointError), because its saved results no longer match the inputs.
Changed code is reported as a warning. Parameters read only by later
steps may change freely - that is what re-running from a checkpoint is
for.

Environment variables (read with from_environment):

    APERO_CHECKPOINT_DIR     save a checkpoint after every step here
    APERO_CHECKPOINT_STORE   shared array store (default <dir>/objects)
    APERO_CHECKPOINT_RESUME  checkpoint directory to resume from
    APERO_CHECKPOINT_STOP    step key to stop after

Created on 2026-12-19

@author: cook
"""
import hashlib
import inspect
import json
import os
import shutil
import time
from typing import Any, Callable, Dict, List, Optional

import numpy as np

from aperocore import progress

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'aperocore.checkpoint.py'
# environment variable: directory to save checkpoints into
ENV_DIR = 'APERO_CHECKPOINT_DIR'
# environment variable: shared array store directory
ENV_STORE = 'APERO_CHECKPOINT_STORE'
# environment variable: checkpoint directory to resume from
ENV_RESUME = 'APERO_CHECKPOINT_RESUME'
# environment variable: step key to stop after
ENV_STOP = 'APERO_CHECKPOINT_STOP'
# the checkpoint format version (bump when the layout changes)
FORMAT_VERSION = 1
# checkpoint file names
STORE_NAME = 'objects'
VALUES_FILE = 'values.json'
META_FILE = 'meta.json'
# the progress status of a step whose results came from a checkpoint
RESTORED = 'restored'


# =============================================================================
# Define classes
# =============================================================================
class CheckpointError(Exception):
    """A checkpoint could not be saved or resumed.

    :param reason: Stable machine-readable reason (e.g. stale).
    :param details: JSON-friendly details for the caller's message.
    """

    def __init__(self, reason: str, details: Optional[Dict[str, Any]] = None
                 ) -> None:
        """Store the reason and details of a checkpoint failure.

        :param reason: Stable reason identifier.
        :param details: JSON-friendly values describing the failure.
        :return: None.
        """
        self.reason = str(reason)
        self.details = dict(details or dict())
        super().__init__('{0}: {1}'.format(self.reason,
                                           json.dumps(self.details,
                                                      default=str)))


class Step:
    """One checkpointable step of a program.

    :param key: Stable identifier (used for directories and stop points).
    :param label: Step name shown in progress (must match the plan).
    :param func: Callable(state) returning a dict of new state values.
    :param work: Dotted path of the function doing the work, or None.
    :param settings: Explicit inputs the step uses (JSON-friendly).
    :param code: Callables whose source identifies the step's code.
    """

    def __init__(self, key: str, label: str,
                 func: Callable[[Dict[str, Any]], Optional[Dict[str, Any]]],
                 work: Optional[str] = None,
                 settings: Optional[Dict[str, Any]] = None,
                 code: Optional[List[Callable[..., Any]]] = None) -> None:
        """Define a step.

        :param key: Stable step identifier.
        :param label: Progress step name.
        :param func: Step function taking and extending the state.
        :param work: Dotted path of the work function for progress views.
        :param settings: Explicit step inputs compared on resume.
        :param code: Functions whose source is hashed (default: func).
        :return: None.
        """
        self.key = str(key)
        self.label = str(label)
        self.func = func
        self.work = work
        self.settings = dict(settings or dict())
        self.code = list(code) if code else [func]


# =============================================================================
# Define functions
# =============================================================================
def from_environment() -> Dict[str, Optional[str]]:
    """Read the checkpoint controls from the environment.

    :return: dict(save_dir, store_dir, resume, stop); unset values are
             None.
    """
    return dict(save_dir=os.environ.get(ENV_DIR) or None,
                store_dir=os.environ.get(ENV_STORE) or None,
                resume=os.environ.get(ENV_RESUME) or None,
                stop=os.environ.get(ENV_STOP) or None)


def run(steps: List[Step], state: Optional[Dict[str, Any]] = None,
        params: Any = None, save_dir: Optional[str] = None,
        store_dir: Optional[str] = None, resume: Optional[str] = None,
        stop: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        track: Optional[Callable[[str], bool]] = None,
        on_resume: Optional[Callable[[Dict[str, Any], List[Dict[str, Any]]],
                                     None]] = None) -> Dict[str, Any]:
    """Run steps in order with optional checkpoints, resume and stop.

    :param steps: Ordered steps of the program.
    :param state: Initial state values (ignored when resuming).
    :param params: Parameter mapping with a ``used`` read counter, or None.
    :param save_dir: Directory to save a checkpoint after every step.
    :param store_dir: Shared array store (default <save_dir>/objects).
    :param resume: Checkpoint directory to continue from, or None.
    :param stop: Step key to stop after, or None to run every step.
    :param context: JSON-friendly provenance stored with each checkpoint.
    :param track: Callable(key) deciding which parameters are step inputs
                  (None: every parameter read; logging or run-time values
                  such as a process id should be excluded).
    :param on_resume: Callable(meta, warnings) called after a checkpoint
                      was accepted and before any step runs.
    :return: dict(state, ran, stopped_after, resumed_from, warnings).
    :raises CheckpointError: For invalid controls or a stale checkpoint.
    """
    keys = [step.key for step in steps]
    if len(set(keys)) != len(keys):
        raise CheckpointError('duplicate_step', dict(steps=keys))
    if stop is not None and stop not in keys:
        raise CheckpointError('unknown_stop', dict(stop=stop, steps=keys))
    context = _jsonable(dict(context or dict()))
    # the records of completed steps (carried into every checkpoint)
    history: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    start_index = 0
    state = dict(state or dict())
    resumed_from = None
    if resume is not None:
        loaded = load(resume)
        meta = loaded['meta']
        if meta.get('steps') != keys:
            raise CheckpointError('plan_changed',
                                  dict(saved=meta.get('steps'), steps=keys))
        start_index = keys.index(meta['step']) + 1
        if stop is not None and keys.index(stop) < start_index:
            raise CheckpointError('stop_before_resume',
                                  dict(stop=stop, resume=meta['step']))
        warnings = compare(steps, meta, params, context)
        if on_resume is not None:
            on_resume(meta, warnings)
        state = loaded['state']
        history = list(meta['history'])
        resumed_from = os.path.realpath(resume)
        progress.record('checkpoint_resume', checkpoint=resumed_from,
                        step=meta['step'], warnings=warnings)
        # show the steps whose results were restored as done
        for step in steps[:start_index]:
            progress.restored(step.label, func=step.work)
    ran = []
    stopped_after = None
    for step in steps[start_index:]:
        used_before = _used_counts(params)
        with progress.step(step.label, func=step.work):
            update = step.func(state)
        if update:
            state.update(update)
        ran.append(step.key)
        history.append(dict(key=step.key, label=step.label,
                            settings=_jsonable(step.settings),
                            params=_read_params(params, used_before,
                                                track),
                            code=_code_hash(step.code)))
        if save_dir is not None:
            save_args = [save_dir, step.key, state, history, keys, context,
                         resumed_from, store_dir]
            path = save(*save_args)
            progress.record('checkpoint_saved', step=step.key,
                            checkpoint=path)
        if step.key == stop:
            stopped_after = step.key
            progress.record('checkpoint_stop', step=step.key)
            break
    return dict(state=state, ran=ran, stopped_after=stopped_after,
                resumed_from=resumed_from, warnings=warnings)


def save(save_dir: str, key: str, state: Dict[str, Any],
         history: List[Dict[str, Any]], steps: List[str],
         context: Dict[str, Any], resumed_from: Optional[str] = None,
         store_dir: Optional[str] = None) -> str:
    """Save the state after one step.

    The checkpoint is written to a temporary directory and renamed into
    place, so a partly written checkpoint is never found.

    :param save_dir: Directory holding one checkpoint per step.
    :param key: Key of the step that just completed.
    :param state: State after the step.
    :param history: Records of every completed step (including this one).
    :param steps: Ordered keys of every step in the program.
    :param context: JSON-friendly provenance.
    :param resumed_from: Checkpoint this run continued from, or None.
    :param store_dir: Shared array store (default <save_dir>/objects).
    :return: Absolute path of the saved checkpoint.
    :raises CheckpointError: When a state value cannot be saved.
    """
    arrays, values = split_state(state)
    os.makedirs(save_dir, exist_ok=True)
    if store_dir is None:
        store_dir = os.path.join(save_dir, STORE_NAME)
    store_dir = os.path.realpath(store_dir)
    # store each array once per content
    references = dict()
    for name, array in arrays.items():
        references[name] = _store_array(store_dir, array)
    final = os.path.realpath(os.path.join(save_dir, key))
    temporary = '{0}.tmp-{1}'.format(final, os.getpid())
    if os.path.exists(temporary):
        shutil.rmtree(temporary)
    os.makedirs(temporary)
    _write_json(os.path.join(temporary, VALUES_FILE), values)
    meta = dict(format=FORMAT_VERSION, step=key, steps=list(steps),
                history=history, context=context, created=time.time(),
                resumed_from=resumed_from, store=store_dir,
                arrays=references, values=sorted(values))
    # meta is written last: its presence marks a complete checkpoint
    _write_json(os.path.join(temporary, META_FILE), meta)
    if os.path.exists(final):
        shutil.rmtree(final)
    os.replace(temporary, final)
    return final


def load(path: str) -> Dict[str, Any]:
    """Load a checkpoint without executing any stored code.

    :param path: Checkpoint directory.
    :return: dict(state, meta).
    :raises CheckpointError: When the checkpoint is missing or invalid.
    """
    meta_path = os.path.join(path, META_FILE)
    if not os.path.isfile(meta_path):
        raise CheckpointError('missing', dict(checkpoint=path))
    try:
        with open(meta_path, 'r', encoding='utf-8') as handle:
            meta = json.load(handle)
        with open(os.path.join(path, VALUES_FILE), 'r',
                  encoding='utf-8') as handle:
            values = json.load(handle)
        state = dict()
        for name, digest in dict(meta.get('arrays') or dict()).items():
            state[name] = _load_array(str(meta.get('store')), digest)
    except (OSError, ValueError, TypeError, AttributeError) as error:
        raise CheckpointError('invalid', dict(checkpoint=path,
                                              error=str(error)))
    if meta.get('format') != FORMAT_VERSION:
        raise CheckpointError('format', dict(checkpoint=path,
                                             format=meta.get('format')))
    if (not isinstance(meta.get('steps'), list)
            or meta.get('step') not in meta['steps']
            or not isinstance(meta.get('history'), list)):
        raise CheckpointError('invalid', dict(checkpoint=path))
    state.update(values)
    return dict(state=state, meta=meta)


def compare(steps: List[Step], meta: Dict[str, Any], params: Any,
            context: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Check that a checkpoint still matches the rebuilt program.

    :param steps: Current step definitions.
    :param meta: Loaded checkpoint metadata.
    :param params: Current parameter mapping, or None.
    :param context: Current JSON-friendly provenance.
    :return: Warnings (changed code or context) that do not block resume.
    :raises CheckpointError: When a completed step's inputs changed.
    """
    by_key = {step.key: step for step in steps}
    changes = []
    warnings = []
    for record in meta['history']:
        step = by_key.get(record.get('key'))
        if step is None:
            raise CheckpointError('plan_changed', dict(step=record.get('key')))
        # explicit step inputs
        settings = _jsonable(step.settings)
        for name in sorted(set(settings) | set(record.get('settings', {}))):
            old = record.get('settings', {}).get(name)
            new = settings.get(name)
            if old != new:
                changes.append(dict(step=step.key, kind='setting',
                                    name=name, saved=old, current=new))
        # parameters the step read when it ran
        if params is not None:
            for name, old in sorted(record.get('params', {}).items()):
                new = _param_value(params, name)
                if old != new:
                    changes.append(dict(step=step.key, kind='param',
                                        name=name, saved=old, current=new))
        if record.get('code') != _code_hash(step.code):
            warnings.append(dict(step=step.key, kind='code'))
    if changes:
        raise CheckpointError('stale', dict(step=meta['step'],
                                            changes=changes))
    for name in sorted(set(context) | set(meta.get('context', {}))):
        old = meta.get('context', {}).get(name)
        if old != context.get(name):
            warnings.append(dict(kind='context', name=name, saved=old,
                                 current=context.get(name)))
    return warnings


def split_state(state: Dict[str, Any]) -> tuple:
    """Split state into numpy arrays and JSON values.

    :param state: State values.
    :return: tuple(dict of arrays, dict of JSON values).
    :raises CheckpointError: When a value cannot be saved without pickle.
    """
    arrays, values = dict(), dict()
    for name, value in state.items():
        if not str(name).isidentifier():
            raise CheckpointError('unsupported', dict(name=str(name),
                                                      type='name'))
        if isinstance(value, np.ndarray):
            if value.dtype.hasobject:
                raise CheckpointError('unsupported',
                                      dict(name=name, type='object array'))
            arrays[name] = value
            continue
        converted = _jsonable(value, strict=True)
        if converted is _UNSUPPORTED:
            raise CheckpointError('unsupported',
                                  dict(name=name, type=type(value).__name__))
        values[name] = converted
    return arrays, values


def list_checkpoints(save_dir: str) -> List[Dict[str, Any]]:
    """List the complete checkpoints of one save directory.

    :param save_dir: Directory holding one checkpoint per step.
    :return: dict(step, path, created, resumed_from) in step order.
    """
    found = []
    if not os.path.isdir(save_dir):
        return found
    for name in sorted(os.listdir(save_dir)):
        path = os.path.join(save_dir, name)
        meta_path = os.path.join(path, META_FILE)
        if '.tmp-' in name or not os.path.isfile(meta_path):
            continue
        try:
            with open(meta_path, 'r', encoding='utf-8') as handle:
                meta = json.load(handle)
            order = meta['steps'].index(meta['step'])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        found.append(dict(step=meta['step'], path=os.path.realpath(path),
                          created=meta.get('created'), order=order,
                          resumed_from=meta.get('resumed_from')))
    found.sort(key=lambda item: item['order'])
    return found


# =============================================================================
# Define worker functions
# =============================================================================
# marker for values that cannot be stored as JSON
_UNSUPPORTED = object()


def _jsonable(value: Any, strict: bool = False) -> Any:
    """Convert a value to JSON types.

    :param value: Any value.
    :param strict: True: return _UNSUPPORTED for unknown types; False:
                   use repr() so the value can still be compared.
    :return: JSON-friendly value (or _UNSUPPORTED when strict).
    """
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, (list, tuple)):
        items = [_jsonable(item, strict) for item in value]
        if any(item is _UNSUPPORTED for item in items):
            return _UNSUPPORTED
        return items
    if isinstance(value, dict):
        result = dict()
        for name, item in value.items():
            converted = _jsonable(item, strict)
            if converted is _UNSUPPORTED:
                return _UNSUPPORTED
            result[str(name)] = converted
        return result
    if strict:
        return _UNSUPPORTED
    if isinstance(value, np.ndarray):
        # hash arrays so large parameter arrays stay small in the record
        return 'ndarray:' + hashlib.sha256(
            np.array(value).tobytes()).hexdigest()
    return repr(value)


def _used_counts(params: Any) -> Dict[str, int]:
    """Copy the parameter read counter.

    :param params: Parameter mapping with a ``used`` counter, or None.
    :return: Key to read count.
    """
    used = getattr(params, 'used', None)
    if used is None:
        return dict()
    return {str(key): count for key, count in dict(used).items()}


def _read_params(params: Any, before: Dict[str, int],
                 track: Optional[Callable[[str], bool]] = None
                 ) -> Dict[str, Any]:
    """Get the parameters read since a counter snapshot, with values.

    :param params: Parameter mapping with a ``used`` counter, or None.
    :param before: Counter snapshot taken before the step.
    :param track: Callable(key) selecting step inputs, or None for all.
    :return: Parameter name to JSON-friendly value.
    """
    after = _used_counts(params)
    result = dict()
    for key, count in after.items():
        if track is not None and not track(key):
            continue
        if key not in before or count != before[key]:
            result[key] = _param_value(params, key)
    return result


def _param_value(params: Any, key: str) -> Any:
    """Read a parameter value without counting the read.

    :param params: Parameter mapping.
    :param key: Parameter name.
    :return: JSON-friendly value, or None when the parameter is missing.
    """
    data = getattr(params, 'data', params)
    try:
        if key in data:
            return _jsonable(data[key])
        # case-insensitive mappings store upper-case keys
        if key.upper() in data:
            return _jsonable(data[key.upper()])
    except TypeError:
        return None
    return None


def _code_hash(funcs: List[Callable[..., Any]]) -> Optional[str]:
    """Hash the source of the step's work functions.

    :param funcs: Functions identifying the step's code.
    :return: Hex digest, or None when the source is unavailable.
    """
    digest = hashlib.sha256()
    for func in funcs:
        try:
            digest.update(inspect.getsource(inspect.unwrap(func))
                          .encode('utf-8'))
        except (OSError, TypeError):
            return None
    return digest.hexdigest()


def _store_array(store_dir: str, array: np.ndarray) -> str:
    """Write an array to the store unless the same content is there.

    :param store_dir: Array store directory.
    :param array: Array to store.
    :return: Content reference (hex digest including dtype and shape).
    """
    contiguous = np.array(array, order='C')
    digest = hashlib.sha256()
    digest.update('{0}|{1}|'.format(contiguous.dtype.str,
                                    contiguous.shape).encode('utf-8'))
    digest.update(contiguous.tobytes())
    reference = digest.hexdigest()
    path = os.path.join(store_dir, reference + '.npy')
    if not os.path.isfile(path):
        os.makedirs(store_dir, exist_ok=True)
        temporary = '{0}.tmp-{1}.npy'.format(path[:-4], os.getpid())
        np.save(temporary, contiguous, allow_pickle=False)
        os.replace(temporary, path)
    return reference


def _load_array(store_dir: str, reference: str) -> np.ndarray:
    """Load one stored array without allowing pickled objects.

    :param store_dir: Array store directory.
    :param reference: Content reference returned by _store_array.
    :return: The array.
    :raises ValueError: For an invalid reference.
    """
    if (not isinstance(reference, str) or len(reference) != 64
            or any(char not in '0123456789abcdef' for char in reference)):
        raise ValueError('invalid array reference')
    path = os.path.join(store_dir, reference + '.npy')
    # allow_pickle=False: loading never runs stored code
    return np.array(np.load(path, allow_pickle=False))


def _write_json(path: str, value: Any) -> None:
    """Write a JSON file.

    :param path: Output file path.
    :param value: JSON-friendly value.
    :return: None.
    """
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(value, handle, indent=1, sort_keys=True)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================

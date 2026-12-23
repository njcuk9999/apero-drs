#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Manage a profile-independent, versioned onboarding workspace."""

import contextlib
import json
import math
import os
import re
import stat
import uuid
from pathlib import Path
from typing import Any, Iterator, List, Optional, Set, Union

try:
    import fcntl
except ImportError:
    fcntl = None

import apero as base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.workspace'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__

PathValue = Union[str, os.PathLike]
MANIFEST = 'workspace.json'
LOCK = '.workspace.lock'
TEMP_PREFIX = '.workspace-tmp-'
CURRENT_VERSION = 2
SUPPORTED_VERSIONS = (1, CURRENT_VERSION)
DATA_KEYS = ('steps', 'decisions', 'inputs', 'outputs')
# a new instrument name (it becomes the module apero.instruments.<name>)
INSTRUMENT_NAME = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,31}$')
# names never allowed for a new instrument (besides the existing ones)
RESERVED_INSTRUMENTS = {'NONE', 'DEFAULT', 'SELECT', 'BASE'}
MANIFEST_KEYS = set(DATA_KEYS) | {'version', 'workspace_id', 'revision',
                                  'instrument', 'base_instrument'}

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def _require_posix() -> None:
    """Require the primitives needed to avoid unlocked or following access.

    :return: None.
    :raises RuntimeError: If the required POSIX operations are unavailable.
    """
    required = ('O_DIRECTORY', 'O_NOFOLLOW', 'O_NONBLOCK')
    if os.name != 'posix' or fcntl is None:
        raise RuntimeError('POSIX file locking is required')
    if any(not hasattr(os, flag) for flag in required):
        raise RuntimeError('Secure directory operations are unavailable')
    operations = (os.open, os.mkdir, os.stat, os.unlink, os.link)
    if any(operation not in os.supports_dir_fd for operation in operations):
        raise RuntimeError('Descriptor-relative operations are unavailable')
    if os.stat not in os.supports_follow_symlinks:
        raise RuntimeError('No-follow file inspection is unavailable')


def _paths(path: PathValue, protected_roots: List[PathValue]) -> str:
    """Validate the selected path against every existing protected root.

    :param path: Explicitly selected workspace path.
    :param protected_roots: Nonempty list of all protected existing roots.
    :return: Absolute, normalized workspace path.
    :raises ValueError: If paths are missing, ambiguous, or overlap.
    :raises OSError: If a protected root cannot be resolved.
    """
    _require_posix()
    if not isinstance(protected_roots, list) or not protected_roots:
        raise ValueError('A nonempty protected roots list is required')
    selected = os.fsdecode(os.fspath(path))
    if not selected or any(part in ('.', '..')
                           for part in selected.split(os.sep)):
        raise ValueError('An unambiguous workspace path is required')
    selected = os.path.abspath(selected)
    if selected == os.path.sep:
        raise ValueError('The filesystem root cannot be a workspace')
    for root in protected_roots:
        root_path = Path(root).resolve(strict=True)
        if not root_path.is_dir():
            raise ValueError('Protected roots must be existing directories')
        common = os.path.commonpath((selected, str(root_path)))
        if common in (selected, str(root_path)):
            raise ValueError('Workspace overlaps a protected root')
    return selected


def _open_directory(parent: int, name: str) -> int:
    """Open a directory component only after inspecting its directory entry.

    :param parent: Open parent directory descriptor.
    :param name: Single child component.
    :return: Open directory descriptor owned by the caller.
    :raises ValueError: If the component is a symbolic link.
    :raises OSError: If the directory cannot be opened safely.
    """
    info = os.stat(name, dir_fd=parent, follow_symlinks=False)
    if stat.S_ISLNK(info.st_mode):
        raise ValueError('Workspace paths cannot contain symbolic links')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    return os.open(name, flags, dir_fd=parent)


@contextlib.contextmanager
def _workspace_dir(path: str, create: bool) -> Iterator[int]:
    """Walk from root with no-follow descriptors and optionally create a leaf.

    :param path: Validated absolute workspace path.
    :param create: Whether an absent final directory may be created.
    :return: Context yielding the open workspace directory descriptor.
    :raises OSError: If a component cannot be opened or created safely.
    :raises ValueError: If a component is a symbolic link.
    """
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    components = path.split(os.sep)[1:]
    with contextlib.ExitStack() as stack:
        directory = os.open(os.path.sep, flags)
        stack.callback(os.close, directory)
        for component in components[:-1]:
            directory = _open_directory(directory, component)
            stack.callback(os.close, directory)
        leaf = components[-1]
        if create:
            try:
                os.stat(leaf, dir_fd=directory, follow_symlinks=False)
            except FileNotFoundError:
                os.mkdir(leaf, mode=0o700, dir_fd=directory)
                os.fsync(directory)
        directory = _open_directory(directory, leaf)
        stack.callback(os.close, directory)
        yield directory


def _regular_entry(directory: int, name: str) -> os.stat_result:
    """Inspect an unlinked-or-private regular file without following links.

    :param directory: Open workspace directory descriptor.
    :param name: Single workspace file name.
    :return: File metadata.
    :raises ValueError: If the entry is a link or not a private regular file.
    :raises OSError: If the entry cannot be inspected.
    """
    info = os.stat(name, dir_fd=directory, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('Workspace files must be private regular files')
    return info


def _same_entry(directory: int, name: str, descriptor: int) -> None:
    """Require an open file and its current directory entry to be identical.

    :param directory: Open workspace directory descriptor.
    :param name: Single workspace file name.
    :param descriptor: Descriptor previously opened for that entry.
    :return: None.
    :raises ValueError: If the entry has been replaced or linked.
    :raises OSError: If the entry cannot be inspected.
    """
    entry = _regular_entry(directory, name)
    opened = os.fstat(descriptor)
    if (entry.st_dev, entry.st_ino) != (opened.st_dev, opened.st_ino):
        raise ValueError('Workspace file changed while open')


@contextlib.contextmanager
def _lock(directory: int, create: bool) -> Iterator[int]:
    """Hold the persistent exclusive sidecar lock for a whole transaction.

    :param directory: Open workspace directory descriptor.
    :param create: Exclusively create the sidecar for a new workspace.
    :return: Context yielding the locked file descriptor.
    :raises ValueError: If the lock is not a private, stable regular file.
    :raises OSError: If opening or locking the sidecar fails.
    """
    # Refuse to operate without the locking primitive even if this helper is
    # called independently of the public path-validation functions.
    locking = fcntl
    if locking is None:
        raise RuntimeError('POSIX file locking is required')
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    if create:
        flags |= os.O_CREAT | os.O_EXCL
    descriptor = os.open(LOCK, flags, 0o600, dir_fd=directory)
    try:
        _same_entry(directory, LOCK, descriptor)
        locking.flock(descriptor, locking.LOCK_EX)
        try:
            # Never lock a replacement inode after waiting on an old one.
            _same_entry(directory, LOCK, descriptor)
            yield descriptor
        finally:
            locking.flock(descriptor, locking.LOCK_UN)
    finally:
        os.close(descriptor)


def _json_value(value: Any) -> None:
    """Validate strict JSON data without implicit key or tuple conversion.

    :param value: Value to validate recursively.
    :return: None.
    :raises ValueError: If the value is not finite, plain JSON data.
    """
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) is list:
        for item in value:
            _json_value(item)
        return
    if type(value) is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError('JSON object keys must be strings')
            _json_value(item)
        return
    raise ValueError('Expected finite, plain JSON data')


def _pairs(pairs: list) -> dict:
    """Reject duplicate JSON object keys rather than silently discarding data.

    :param pairs: Ordered decoded object members.
    :return: Dictionary containing the unique members.
    :raises ValueError: If a key occurs more than once.
    """
    result = dict()
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate manifest key')
        result[key] = value
    return result


def _validate(manifest: Any) -> None:
    """Require exactly the supported manifest schema and plain JSON data.

    :param manifest: Decoded manifest to validate.
    :return: None.
    :raises ValueError: If the version, identity, or schema is inconsistent.
    """
    _json_value(manifest)
    if type(manifest) is not dict or set(manifest) != MANIFEST_KEYS:
        raise ValueError('Invalid workspace manifest keys')
    if (type(manifest['version']) is not int or
            manifest['version'] not in SUPPORTED_VERSIONS):
        raise ValueError('Unsupported workspace manifest version')
    revision = manifest['revision']
    if type(revision) is not int or revision < 0:
        raise ValueError('Invalid workspace revision')
    identifier = manifest['workspace_id']
    if type(identifier) is not str or len(identifier) != 32:
        raise ValueError('Invalid workspace identity')
    if any(char not in '0123456789abcdef' for char in identifier):
        raise ValueError('Invalid workspace identity')
    for key in ('instrument', 'base_instrument'):
        if type(manifest[key]) is not str or not manifest[key].strip():
            raise ValueError('Instrument names must be nonempty strings')
    if any(type(manifest[key]) is not dict for key in DATA_KEYS):
        raise ValueError('Workspace data containers must be objects')


def _read(directory: int) -> tuple:
    """Read and validate the manifest without following or opening links.

    :param directory: Open workspace directory descriptor.
    :return: Validated manifest data and its opened file identity.
    :raises ValueError: If the file or manifest is invalid.
    :raises OSError: If the manifest cannot be opened.
    """
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    descriptor = os.open(MANIFEST, flags, dir_fd=directory)
    with os.fdopen(descriptor, 'r', encoding='utf-8') as stream:
        _same_entry(directory, MANIFEST, stream.fileno())
        info = os.fstat(stream.fileno())
        manifest = json.load(stream, object_pairs_hook=_pairs)
    _validate(manifest)
    return manifest, (info.st_dev, info.st_ino)


def _write(directory: int, lock: int, manifest: dict, create: bool,
           original: Any = None) -> None:
    """Durably publish a manifest using a private, exclusive temporary file.

    :param directory: Open workspace directory descriptor.
    :param lock: Descriptor of the held sidecar lock.
    :param manifest: Validated new manifest.
    :param create: Publish without replacing an existing initial manifest.
    :param original: Device and inode of the manifest read for an update.
    :return: None.
    :raises ValueError: If the lock or destination is unsafe.
    :raises OSError: If writing, publishing, or syncing fails.
    """
    content = json.dumps(manifest, allow_nan=False, sort_keys=True, indent=2)
    temporary = TEMP_PREFIX + uuid.uuid4().hex
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    descriptor = os.open(temporary, flags, 0o600, dir_fd=directory)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8',
                       closefd=False) as stream:
            stream.write(content + '\n')
            stream.flush()
            os.fsync(stream.fileno())
            _same_entry(directory, temporary, stream.fileno())
        _same_entry(directory, LOCK, lock)
        _same_entry(directory, temporary, descriptor)
        if create:
            # Linking publishes only if the destination does not exist.
            os.link(temporary, MANIFEST, src_dir_fd=directory,
                    dst_dir_fd=directory, follow_symlinks=False)
            os.unlink(temporary, dir_fd=directory)
        else:
            current = _regular_entry(directory, MANIFEST)
            if (current.st_dev, current.st_ino) != original:
                raise ValueError('Workspace manifest changed during update')
            os.replace(temporary, MANIFEST, src_dir_fd=directory,
                       dst_dir_fd=directory)
        os.fsync(directory)
    finally:
        # A replaced temp name belongs to someone else and must be preserved.
        try:
            _same_entry(directory, temporary, descriptor)
            os.unlink(temporary, dir_fd=directory)
        except (FileNotFoundError, ValueError):
            pass
        finally:
            os.close(descriptor)


def _clear(directory: int) -> None:
    """Remove workspace contents without following symbolic links.

    :param directory: Open workspace directory descriptor holding its lock.
    :return: None.
    :raises OSError: If an entry cannot be safely removed.
    """
    for name in os.listdir(directory):
        if name == LOCK:
            continue
        info = os.stat(name, dir_fd=directory, follow_symlinks=False)
        if stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode):
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
            child = os.open(name, flags, dir_fd=directory)
            try:
                _clear(child)
            finally:
                os.close(child)
            os.rmdir(name, dir_fd=directory)
        else:
            os.unlink(name, dir_fd=directory)
    os.fsync(directory)


def reset_workspace(path: PathValue, protected_roots: List[PathValue],
                    expected_id: str, instrument: str, base_instrument: str,
                    inputs: dict, steps: dict) -> dict:
    """Reset only a validated onboarding workspace and publish a fresh one.

    :param path: Existing validated onboarding workspace.
    :param protected_roots: Roots that prevent workspace placement overlap.
    :param expected_id: Workspace identity shown to the confirming user.
    :param instrument: New explicit instrument name.
    :param base_instrument: New supported base instrument name.
    :param inputs: Fresh strict JSON input provenance.
    :param steps: Fresh initial stage state.
    :return: Newly published revision-zero manifest.
    :raises ValueError: If identity, inputs or workspace state are invalid.
    """
    check_new_instrument(instrument)
    selected = _paths(path, protected_roots)
    with _workspace_dir(selected, create=False) as directory:
        with _lock(directory, create=False) as lock:
            existing, identity = _read(directory)
            if expected_id != existing['workspace_id']:
                raise ValueError('Workspace identity changed')
            manifest: dict[str, Any] = dict(
                version=CURRENT_VERSION, workspace_id=uuid.uuid4().hex,
                revision=0,
                instrument=instrument, base_instrument=base_instrument)
            for key in DATA_KEYS:
                manifest[key] = dict()
            manifest['inputs'] = inputs
            manifest['steps'] = steps
            _validate(manifest)
            _clear(directory)
            _same_entry(directory, LOCK, lock)
            _write(directory, lock, manifest, create=True)
    return manifest


def existing_instruments() -> Set[str]:
    """The instruments APERO already has (upper case).

    From the APERO info.yaml (DRS.INSTRUMENTS) and the instrument packages
    (apero/instruments/<name>/), plus the reserved names.

    :return: set of upper-case instrument names.
    """
    package = Path(base.__file__).resolve().parent
    names = set(RESERVED_INSTRUMENTS)
    names |= {str(name).upper() for name in
              (base.__YAML__.get('DRS.INSTRUMENTS') or [])}
    folder = package / 'instruments'
    if folder.is_dir():
        names |= {item.name.upper() for item in folder.iterdir()
                  if item.is_dir() and not item.name.startswith('_')}
    return names


def check_new_instrument(instrument: Any) -> None:
    """Refuse an invalid new instrument name or an existing instrument.

    :param instrument: The new instrument name.
    :raises ValueError: 'Invalid instrument name' or 'Instrument name is
                        an existing APERO instrument'.
    """
    if type(instrument) is not str or not INSTRUMENT_NAME.match(instrument):
        raise ValueError('Invalid instrument name')
    if instrument.upper() in existing_instruments():
        raise ValueError('Instrument name is an existing APERO instrument')


def create_workspace(path: PathValue, protected_roots: List[PathValue],
                     instrument: str, base_instrument: str,
                     inputs: Optional[dict] = None,
                     steps: Optional[dict] = None) -> dict:
    """Create a workspace in a selected new or existing empty directory.

    :param path: Explicit workspace leaf; its parent must already exist.
    :param protected_roots: All protected existing roots, in a nonempty list.
    :param instrument: Explicit instrument name.
    :param base_instrument: Explicit base instrument name.
    :param inputs: Optional strict JSON input provenance object.
    :param steps: Optional strict JSON initial stage records.
    :return: Initial version-one manifest at revision zero.
    :raises ValueError: If paths, instrument names, or directory are unsafe.
    :raises OSError: If secure creation or durable publication fails.
    :raises RuntimeError: If required POSIX primitives are unavailable.
    """
    check_new_instrument(instrument)
    selected = _paths(path, protected_roots)
    manifest: dict[str, Any] = dict(
        version=CURRENT_VERSION, workspace_id=uuid.uuid4().hex, revision=0,
        instrument=instrument, base_instrument=base_instrument)
    for key in DATA_KEYS:
        manifest[key] = dict()
    manifest['inputs'] = dict() if inputs is None else inputs
    manifest['steps'] = dict() if steps is None else steps
    # Validate all initial provenance before creating a directory or lock.
    _validate(manifest)
    with _workspace_dir(selected, create=True) as directory:
        entries = set(os.listdir(directory))
        if entries not in (set(), {LOCK}):
            raise ValueError('Workspace directory must be empty')
        recover_lock = entries == {LOCK}
        with _lock(directory, create=not recover_lock) as lock:
            if set(os.listdir(directory)) != {LOCK}:
                raise ValueError('Workspace directory must be empty')
            # Publish the complete initial state in one locked transaction.
            _write(directory, lock, manifest, create=True)
    return manifest


def load_manifest(path: PathValue, protected_roots: List[PathValue]) -> dict:
    """Load a validated workspace manifest while holding its sidecar lock.

    :param path: Explicit workspace directory.
    :param protected_roots: All protected existing roots, in a nonempty list.
    :return: Version-one manifest data.
    :raises ValueError: If the path, lock, or manifest is invalid.
    :raises OSError: If secure opening or reading fails.
    :raises RuntimeError: If required POSIX primitives are unavailable.
    """
    selected = _paths(path, protected_roots)
    with _workspace_dir(selected, create=False) as directory:
        with _lock(directory, create=False):
            manifest, identity = _read(directory)
            return manifest


def update_manifest(path: PathValue, protected_roots: List[PathValue],
                    expected_revision: int, changes: dict) -> dict:
    """Replace selected data containers using revision compare-and-swap.

    The API stores step data verbatim and never infers completion from an
    unknown or unclassified step. Empty and unchanged updates are rejected.

    :param path: Explicit workspace directory.
    :param protected_roots: All protected existing roots, in a nonempty list.
    :param expected_revision: Nonnegative revision observed by the caller.
    :param changes: Nonempty mapping of data-container names to JSON objects.
    :return: Newly published manifest with the revision incremented once.
    :raises ValueError: If changes are invalid, unchanged, or stale.
    :raises OSError: If secure access or durable publication fails.
    :raises RuntimeError: If required POSIX primitives are unavailable.
    """
    selected = _paths(path, protected_roots)
    if type(expected_revision) is not int or expected_revision < 0:
        raise ValueError('Expected revision must be a nonnegative integer')
    if type(changes) is not dict or not changes:
        raise ValueError('Changes must be a nonempty object')
    if any(key not in DATA_KEYS for key in changes):
        raise ValueError('Only workspace data containers can be changed')
    _json_value(changes)
    if any(type(value) is not dict for value in changes.values()):
        raise ValueError('Workspace data containers must be objects')
    with _workspace_dir(selected, create=False) as directory:
        with _lock(directory, create=False) as lock:
            manifest, identity = _read(directory)
            if manifest['revision'] != expected_revision:
                raise ValueError('Stale workspace revision')
            # JSON distinguishes booleans and numbers even when Python does not.
            old_data = {key: manifest[key] for key in changes}
            old_json = json.dumps(old_data, sort_keys=True, allow_nan=False)
            new_json = json.dumps(changes, sort_keys=True, allow_nan=False)
            if old_json == new_json:
                raise ValueError('Workspace update has no changes')
            manifest.update(changes)
            manifest['revision'] += 1
            _validate(manifest)
            _write(directory, lock, manifest, create=False, original=identity)
    return manifest

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
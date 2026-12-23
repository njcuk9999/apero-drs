#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the isolated onboarding workspace manifest."""

import concurrent.futures
import json
import os
from pathlib import Path
from typing import Any

import pytest

from apero.base import base
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_workspace'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
@pytest.fixture
def workspace_paths(tmp_path: Path, spirou_params: Any) -> tuple:
    """Provide separate workspace and protected roots without a profile.

    :param tmp_path: Isolated temporary directory.
    :param spirou_params: Profile-free APERO development parameters.
    :return: Workspace path and protected root list.
    """
    assert spirou_params is not None
    protected = tmp_path / 'protected'
    protected.mkdir()
    return tmp_path / 'workspace', [protected]


@pytest.mark.parametrize('name', ['SPIROU', 'spirou', 'Nirps_He', 'NIRPS_HA',
                                  'none', 'default'])
def test_existing_instruments_cannot_be_onboarded(workspace_paths: tuple,
                                                  name: str) -> None:
    """A new instrument never takes the name of an existing one.

    :param workspace_paths: Workspace path and protected roots.
    :param name: An existing (or reserved) instrument name.
    :return: None.
    """
    path, roots = workspace_paths
    with pytest.raises(ValueError, match='existing APERO instrument'):
        workspace.create_workspace(path, roots, name, 'SPIROU')
    assert not path.exists()


@pytest.mark.parametrize('name', ['', '1st', 'new inst', 'a/b', 'x' * 40])
def test_invalid_instrument_names_are_refused(workspace_paths: tuple,
                                              name: str) -> None:
    """A new instrument name must be a module name.

    :param workspace_paths: Workspace path and protected roots.
    :param name: An invalid name.
    :return: None.
    """
    path, roots = workspace_paths
    with pytest.raises(ValueError, match='Invalid instrument name'):
        workspace.create_workspace(path, roots, name, 'SPIROU')


def test_create_load_and_update(workspace_paths: tuple) -> None:
    """Round-trip plain data and advance exactly one revision per change.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    initial = workspace.create_workspace(path, roots, 'NEW_INST', 'NIRPS')
    assert initial['revision'] == 0
    assert initial['version'] == workspace.CURRENT_VERSION
    assert initial['instrument'] == 'NEW_INST'
    assert initial['base_instrument'] == 'NIRPS'
    assert all(initial[key] == {} for key in workspace.DATA_KEYS)
    assert workspace.load_manifest(path, roots) == initial
    steps = dict(unknown=dict(status='unclassified'))
    updated = workspace.update_manifest(path, roots, 0, dict(steps=steps))
    assert updated['revision'] == 1
    assert updated['steps'] == steps
    assert workspace.load_manifest(path, roots) == updated


def test_create_recovers_lock_only_directory(workspace_paths: tuple) -> None:
    """Recover an interrupted first transaction with only its lock present.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    path.mkdir()
    lock = path / workspace.LOCK
    descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(descriptor)
    created = workspace.create_workspace(path, roots, 'TEST', 'SPIROU')
    assert created['revision'] == 0
    assert workspace.load_manifest(path, roots) == created


def test_reset_workspace_unlinks_symlinks_without_following(
        workspace_paths: tuple, tmp_path: Path) -> None:
    """Reset validated workspace contents without touching external targets.

    :param workspace_paths: Workspace path and protected roots.
    :param tmp_path: Isolated external target directory.
    :return: None.
    """
    path, roots = workspace_paths
    created = workspace.create_workspace(path, roots, 'TEST', 'SPIROU')
    outside = tmp_path / 'outside'
    outside.mkdir()
    sentinel = outside / 'keep'
    sentinel.write_text('keep')
    (path / 'link').symlink_to(outside, target_is_directory=True)
    inputs = dict(raw_root='/raw', protected_roots=['/raw'])
    record = dict(status='completed', decision=dict(created=True))
    steps = dict(workspace=record)
    reset = workspace.reset_workspace(path, roots, created['workspace_id'],
                                      'NEXT', 'SPIROU', inputs, steps)
    assert reset['workspace_id'] != created['workspace_id']
    assert sentinel.read_text() == 'keep'
    assert not (path / 'link').exists()
    assert workspace.load_manifest(path, roots) == reset


def test_create_with_initial_inputs(workspace_paths: tuple) -> None:
    """Publish input provenance with the initial revision.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    inputs = dict(raw_root='/raw', protected_roots=['/raw'])
    initial = workspace.create_workspace(path, roots, 'A', 'A', inputs)
    assert initial['revision'] == 0
    assert initial['inputs'] == inputs
    assert workspace.load_manifest(path, roots) == initial


def test_create_with_initial_steps(workspace_paths: tuple) -> None:
    """Publish supplied step data as part of the revision-zero manifest.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    record = dict(status='completed', decision=dict(created=True))
    steps = dict(workspace=record)
    initial = workspace.create_workspace(path, roots, 'A', 'A', None, steps)
    assert initial['revision'] == 0
    assert initial['steps'] == steps
    assert workspace.load_manifest(path, roots) == initial


@pytest.mark.parametrize('steps', [[], {'bad': float('nan')},
                                   {'bad': (1, 2)}, {1: 'bad'}])
def test_invalid_initial_steps_do_not_write(workspace_paths: tuple,
                                            steps: Any) -> None:
    """Reject non-JSON stage data before creating a directory or lock.

    :param workspace_paths: Workspace path and protected roots.
    :param steps: Invalid initial stage data.
    :return: None.
    """
    path, roots = workspace_paths
    with pytest.raises(ValueError):
        workspace.create_workspace(path, roots, 'A', 'A', steps=steps)
    assert not path.exists()


@pytest.mark.parametrize('inputs', [[], {'bad': float('nan')},
                                    {'bad': (1, 2)}, {1: 'bad'}])
def test_invalid_initial_inputs_do_not_write(workspace_paths: tuple,
                                             inputs: Any) -> None:
    """Reject non-object and non-JSON inputs before making any workspace.

    :param workspace_paths: Workspace path and protected roots.
    :param inputs: Invalid initial provenance.
    :return: None.
    """
    path, roots = workspace_paths
    with pytest.raises(ValueError):
        workspace.create_workspace(path, roots, 'A', 'A', inputs)
    assert not path.exists()


@pytest.mark.parametrize('which', ['equal', 'inside', 'ancestor'])
def test_protected_overlap(workspace_paths: tuple, which: str) -> None:
    """Reject each direction of overlap with a protected root.

    :param workspace_paths: Workspace path and protected roots.
    :param which: Overlap relationship to exercise.
    :return: None.
    """
    path, roots = workspace_paths
    selected = dict(equal=roots[0], inside=roots[0] / 'child',
                    ancestor=roots[0].parent)[which]
    with pytest.raises(ValueError):
        workspace.create_workspace(selected, roots, 'SPIROU', 'SPIROU')
    assert not path.exists()


@pytest.mark.parametrize('roots', [None, [], 'not-a-list'])
def test_protection_required(tmp_path: Path, spirou_params: Any,
                             roots: Any) -> None:
    """Fail closed when the caller does not supply protected roots.

    :param tmp_path: Isolated temporary directory.
    :param spirou_params: Profile-free APERO development parameters.
    :param roots: Invalid protected roots argument.
    :return: None.
    """
    assert spirou_params is not None
    with pytest.raises(ValueError):
        workspace.create_workspace(tmp_path / 'work', roots, 'A', 'A')
    assert not (tmp_path / 'work').exists()


@pytest.mark.parametrize('final', [False, True])
def test_symlink_components(workspace_paths: tuple, final: bool) -> None:
    """Reject both symlinked parents and symlinked workspace leaves.

    :param workspace_paths: Workspace path and protected roots.
    :param final: Whether the symbolic link is the final path component.
    :return: None.
    """
    path, roots = workspace_paths
    link = path.parent / 'link'
    link.symlink_to(roots[0], target_is_directory=True)
    selected = link if final else link / 'child'
    with pytest.raises((ValueError, OSError)):
        workspace.create_workspace(selected, roots, 'A', 'A')
    assert list(roots[0].iterdir()) == []


def test_nonempty_and_missing_parent(workspace_paths: tuple) -> None:
    """Preserve existing data and never create workspace ancestors.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    path.mkdir()
    existing = path / 'existing'
    existing.write_text('keep', encoding='utf-8')
    with pytest.raises(ValueError):
        workspace.create_workspace(path, roots, 'A', 'A')
    assert existing.read_text(encoding='utf-8') == 'keep'
    missing = path.parent / 'missing' / 'workspace'
    with pytest.raises(FileNotFoundError):
        workspace.create_workspace(missing, roots, 'A', 'A')
    assert not missing.parent.exists()


def test_existing_empty_directory(workspace_paths: tuple) -> None:
    """Allow an explicitly selected existing empty directory.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    path.mkdir()
    assert workspace.create_workspace(path, roots, 'A', 'A')['revision'] == 0


@pytest.mark.parametrize('name', [workspace.MANIFEST, workspace.LOCK])
def test_symlink_manifest_and_lock(workspace_paths: tuple, name: str) -> None:
    """Never read or write through a replaced manifest or lock link.

    :param workspace_paths: Workspace path and protected roots.
    :param name: Workspace entry to replace with a symbolic link.
    :return: None.
    """
    path, roots = workspace_paths
    workspace.create_workspace(path, roots, 'A', 'A')
    external = roots[0] / 'external'
    external.write_text('keep', encoding='utf-8')
    (path / name).unlink()
    (path / name).symlink_to(external)
    with pytest.raises((ValueError, OSError)):
        workspace.load_manifest(path, roots)
    with pytest.raises((ValueError, OSError)):
        workspace.update_manifest(path, roots, 0, dict(inputs=dict(x=1)))
    assert external.read_text(encoding='utf-8') == 'keep'


def test_stale_and_invalid_changes(workspace_paths: tuple) -> None:
    """Reject stale, empty, unchanged, restricted, and non-JSON updates.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    initial = workspace.create_workspace(path, roots, 'A', 'A')
    invalid = [{}, dict(steps={}), dict(version=2), dict(steps=[]),
               dict(steps=dict(value=float('nan'))),
               dict(steps={1: 'not a string'}),
               dict(steps=dict(value=(1, 2)))]
    for changes in invalid:
        with pytest.raises(ValueError):
            workspace.update_manifest(path, roots, 0, changes)
    workspace.update_manifest(path, roots, 0, dict(inputs=dict(x=1)))
    with pytest.raises(ValueError, match='Stale'):
        workspace.update_manifest(path, roots, 0, dict(inputs=dict(x=2)))
    assert workspace.load_manifest(path, roots)['workspace_id'] == (
        initial['workspace_id'])
    assert workspace.load_manifest(path, roots)['inputs'] == dict(x=1)


def test_json_types_are_distinct(workspace_paths: tuple) -> None:
    """Treat a boolean-to-integer change as a real JSON update.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    workspace.create_workspace(path, roots, 'A', 'A')
    workspace.update_manifest(path, roots, 0, dict(inputs=dict(value=True)))
    result = workspace.update_manifest(path, roots, 1,
                                       dict(inputs=dict(value=1)))
    assert result['revision'] == 2
    assert type(result['inputs']['value']) is int


def test_atomic_replace_failure(workspace_paths: tuple,
                                monkeypatch: Any) -> None:
    """Keep the old manifest and remove only our temp if publication fails.

    :param workspace_paths: Workspace path and protected roots.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, roots = workspace_paths
    initial = workspace.create_workspace(path, roots, 'A', 'A')

    def fail_replace(*args: Any, **kwargs: Any) -> None:
        """Simulate a failure before an atomic replacement is published.

        :param args: Positional replacement arguments.
        :param kwargs: Keyword replacement arguments.
        :return: None.
        :raises OSError: Always, to simulate publication failure.
        """
        raise OSError('simulated replacement failure')

    monkeypatch.setattr(workspace.os, 'replace', fail_replace)
    with pytest.raises(OSError):
        workspace.update_manifest(path, roots, 0, dict(inputs=dict(x=1)))
    assert workspace.load_manifest(path, roots) == initial
    assert sorted(item.name for item in path.iterdir()) == [
        workspace.LOCK, workspace.MANIFEST]


def test_temporary_symlink_collision(workspace_paths: tuple,
                                     monkeypatch: Any) -> None:
    """Leave a preexisting temporary symlink and its target untouched.

    :param workspace_paths: Workspace path and protected roots.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, roots = workspace_paths
    initial = workspace.create_workspace(path, roots, 'A', 'A')
    identifier = workspace.uuid.UUID(int=1)
    temporary = path / (workspace.TEMP_PREFIX + identifier.hex)
    external = roots[0] / 'external'
    external.write_text('keep', encoding='utf-8')
    temporary.symlink_to(external)
    monkeypatch.setattr(workspace.uuid, 'uuid4', lambda: identifier)
    with pytest.raises(FileExistsError):
        workspace.update_manifest(path, roots, 0, dict(inputs=dict(x=1)))
    assert temporary.is_symlink()
    assert external.read_text(encoding='utf-8') == 'keep'
    assert workspace.load_manifest(path, roots) == initial


def test_replaced_temporary_is_not_deleted(workspace_paths: tuple,
                                           monkeypatch: Any) -> None:
    """Preserve an unrelated entry substituted before cleanup.

    :param workspace_paths: Workspace path and protected roots.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, roots = workspace_paths
    initial = workspace.create_workspace(path, roots, 'A', 'A')
    identifier = workspace.uuid.UUID(int=2)
    temporary = path / (workspace.TEMP_PREFIX + identifier.hex)
    moved = path / 'moved-original'
    monkeypatch.setattr(workspace.uuid, 'uuid4', lambda: identifier)

    def replace_with_other(*args: Any, **kwargs: Any) -> None:
        """Replace the temporary entry, then simulate a publication error.

        :param args: Positional replacement arguments.
        :param kwargs: Keyword replacement arguments.
        :return: None.
        :raises OSError: Always, after substituting another file.
        """
        os.rename(temporary, moved)
        temporary.write_text('other data', encoding='utf-8')
        raise OSError('simulated replacement failure')

    monkeypatch.setattr(workspace.os, 'replace', replace_with_other)
    with pytest.raises(OSError):
        workspace.update_manifest(path, roots, 0, dict(inputs=dict(x=1)))
    assert temporary.read_text(encoding='utf-8') == 'other data'
    assert moved.exists()
    assert workspace.load_manifest(path, roots) == initial


@pytest.mark.parametrize('name', [workspace.MANIFEST, workspace.LOCK])
def test_hardlinked_files_rejected(workspace_paths: tuple, name: str) -> None:
    """Reject workspace files with another hard link.

    :param workspace_paths: Workspace path and protected roots.
    :param name: Workspace entry to link elsewhere.
    :return: None.
    """
    path, roots = workspace_paths
    workspace.create_workspace(path, roots, 'A', 'A')
    os.link(path / name, roots[0] / 'linked')
    with pytest.raises(ValueError):
        workspace.load_manifest(path, roots)


def test_existing_workspace_needs_protection(workspace_paths: tuple) -> None:
    """Apply overlap and nonempty-protection checks to every access path.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    initial = workspace.create_workspace(path, roots, 'A', 'A')
    for rejected_roots in ([], [path], [path.parent]):
        with pytest.raises(ValueError):
            workspace.load_manifest(path, rejected_roots)
        with pytest.raises(ValueError):
            workspace.update_manifest(path, rejected_roots, 0,
                                      dict(inputs=dict(x=1)))
    assert workspace.load_manifest(path, roots) == initial


def test_no_locking_support_fails_closed(workspace_paths: tuple,
                                         monkeypatch: Any) -> None:
    """Never create a workspace when POSIX file locking is unavailable.

    :param workspace_paths: Workspace path and protected roots.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, roots = workspace_paths
    monkeypatch.setattr(workspace, 'fcntl', None)
    with pytest.raises(RuntimeError):
        workspace.create_workspace(path, roots, 'A', 'A')
    assert not path.exists()


def test_concurrent_revision_contention(workspace_paths: tuple) -> None:
    """Serialize concurrent writers so exactly one revision-zero CAS wins.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    workspace.create_workspace(path, roots, 'A', 'A')

    def attempt(value: int) -> bool:
        """Attempt one update from the shared starting revision.

        :param value: Candidate input value.
        :return: True only for the successful writer.
        """
        try:
            workspace.update_manifest(path, roots, 0,
                                      dict(inputs=dict(value=value)))
            return True
        except ValueError:
            return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(attempt, range(8)))
    assert sum(results) == 1
    assert workspace.load_manifest(path, roots)['revision'] == 1


def test_existing_version_one_workspace(workspace_paths: tuple) -> None:
    """Preserve a compatible version-one workspace and its decisions.

    :param workspace_paths: Workspace path and protected roots.
    :return: None.
    """
    path, roots = workspace_paths
    manifest = workspace.create_workspace(path, roots, 'A', 'A')
    manifest['version'] = 1
    manifest['decisions'] = dict(configuration='reviewed')
    (path / workspace.MANIFEST).write_text(json.dumps(manifest),
                                           encoding='utf-8')
    loaded = workspace.load_manifest(path, roots)
    assert loaded['decisions'] == manifest['decisions']
    updated = workspace.update_manifest(path, roots, 0, dict(inputs=dict(x=1)))
    assert updated['version'] == 1
    assert updated['decisions'] == manifest['decisions']


@pytest.mark.parametrize('version', [0, 3, '2', True, None])
def test_invalid_manifest_version(workspace_paths: tuple,
                                  version: Any) -> None:
    """Reject unsupported and malformed versions on both access paths.

    :param workspace_paths: Workspace path and protected roots.
    :param version: Unsupported manifest version.
    :return: None.
    """
    path, roots = workspace_paths
    manifest = workspace.create_workspace(path, roots, 'A', 'A')
    manifest['version'] = version
    (path / workspace.MANIFEST).write_text(json.dumps(manifest),
                                           encoding='utf-8')
    with pytest.raises(ValueError):
        workspace.load_manifest(path, roots)
    with pytest.raises(ValueError):
        workspace.update_manifest(path, roots, 0, dict(inputs=dict(x=1)))

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
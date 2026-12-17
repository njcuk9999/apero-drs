#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test isolated onboarding decisions and navigation."""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import controller, workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_controller'

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
@pytest.fixture
def isolated(tmp_path: Path, spirou_params: Any) -> tuple:
    """Create a workspace separate from a protected, populated root.

    :param tmp_path: Isolated temporary directory.
    :param spirou_params: Profile-free APERO development parameters.
    :return: Workspace path, protected root list, and sentinel path.
    """
    assert spirou_params is not None
    protected = tmp_path / 'protected'
    protected.mkdir()
    sentinel = protected / 'sentinel'
    sentinel.write_text('unchanged', encoding='utf-8')
    path = tmp_path / 'workspace'
    roots = [protected]
    workspace.create_workspace(path, roots, 'NEW', 'SPIROU')
    return path, roots, sentinel


def _set(isolated: tuple, stage: str, status: str, decision: dict) -> dict:
    """Apply a transition using the currently persisted revision.

    :param isolated: Workspace, protected roots, and sentinel.
    :param stage: Stage identifier.
    :param status: New stage state.
    :param decision: Explicit decision object.
    :return: Updated manifest.
    """
    path, roots, sentinel = isolated
    revision = workspace.load_manifest(path, roots)['revision']
    return controller.transition(path, roots, revision, stage, status, decision)


def test_initial_progress_and_sequential_gating(isolated: tuple) -> None:
    """Expose only the next stage and require explicit completion evidence.

    :param isolated: Workspace, protected roots, and sentinel.
    :return: None.
    """
    path, roots, sentinel = isolated
    initial = controller.progress(path, roots)
    assert initial['revision'] == 0
    assert [item['id'] for item in initial['steps']] == ['workspace']
    assert initial['steps'][0]['can_complete']
    with pytest.raises(ValueError):
        _set(isolated, 'raw', 'completed', dict(evidence='raw'))
    with pytest.raises(ValueError):
        _set(isolated, 'workspace', 'completed', {})
    _set(isolated, 'workspace', 'completed', dict(selected=True))
    result = controller.progress(path, roots)
    assert [item['id'] for item in result['steps']] == ['workspace', 'raw']
    assert result['steps'][-1]['blocked_by'] == []
    assert result['steps'][-1]['can_complete']
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_initialize_records_only_created_workspace(tmp_path: Path,
                                                   spirou_params: Any,
                                                   monkeypatch: Any) -> None:
    """Publish real workspace evidence without inventing later progress.

    :param tmp_path: Isolated temporary directory.
    :param spirou_params: Profile-free development parameters.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    assert spirou_params is not None
    raw = tmp_path / 'raw'
    raw.mkdir()
    path = tmp_path / 'work'
    roots = [str(raw)]
    writes = []
    original = workspace._write

    def record_write(*args: Any, **kwargs: Any) -> None:
        """Record each publication while preserving the real transaction.

        :param args: Positional publication arguments.
        :param kwargs: Keyword publication arguments.
        :return: None.
        """
        writes.append((args, kwargs))
        original(*args, **kwargs)

    monkeypatch.setattr(workspace, '_write', record_write)
    manifest = controller.initialize(path, roots, str(raw), 'NEW', 'SPIROU')
    assert len(writes) == 1
    assert manifest['revision'] == 0
    assert manifest['steps'] == dict(workspace=dict(
        status='completed', decision=dict(created=True)))
    assert workspace.load_manifest(path, roots) == manifest
    result = controller.progress(path, roots)
    assert [step['id'] for step in result['steps']] == ['workspace', 'raw']
    assert result['steps'][1]['status'] == 'pending'


@pytest.mark.parametrize('bad', ['raw', 'protect', 'instrument', 'base'])
def test_initialize_rejects_missing_selections(tmp_path: Path,
                                               spirou_params: Any,
                                               bad: str) -> None:
    """Reject incomplete selections before creating a workspace.

    :param tmp_path: Isolated temporary directory.
    :param spirou_params: Profile-free development parameters.
    :param bad: Selection to invalidate.
    :return: None.
    """
    assert spirou_params is not None
    raw = tmp_path / 'raw'
    raw.mkdir()
    values = dict(path=tmp_path / 'work', protected_roots=[str(raw)],
                  raw_root=str(raw), instrument='NEW', base_instrument='SPIROU')
    invalid = dict(raw=dict(raw_root=str(tmp_path)),
                   protect=dict(protected_roots=[]),
                   instrument=dict(instrument=' '),
                   base=dict(base_instrument='OTHER'))
    values.update(invalid[bad])
    with pytest.raises(ValueError):
        controller.initialize(**values)
    assert not values['path'].exists()


def test_skip_navigation_and_required_gate(isolated: tuple) -> None:
    """A skip opens navigation but does not satisfy any prerequisite.

    :param isolated: Workspace, protected roots, and sentinel.
    :return: None.
    """
    path, roots, sentinel = isolated
    with pytest.raises(ValueError):
        _set(isolated, 'workspace', 'skipped', dict(reason='  '))
    _set(isolated, 'workspace', 'skipped', dict(reason='deferred'))
    result = controller.progress(path, roots)
    assert [item['id'] for item in result['steps']] == ['workspace', 'raw']
    assert result['steps'][-1]['blocked_by'] == ['workspace']
    assert not result['steps'][-1]['can_complete']
    with pytest.raises(ValueError):
        _set(isolated, 'raw', 'completed', dict(evidence='classified'))
    _set(isolated, 'raw', 'skipped', dict(reason='not ready'))
    result = controller.progress(path, roots)
    assert result['steps'][-1]['id'] == 'scaffold'
    assert result['steps'][-1]['blocked_by'] == ['workspace', 'raw']
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_review_remains_available_after_skips(isolated: tuple) -> None:
    """Allow reviewing incomplete work without allowing its publication.

    :param isolated: Workspace, protected roots, and sentinel.
    :return: None.
    """
    path, roots, sentinel = isolated
    for stage in controller.STAGES[:-2]:
        _set(isolated, stage, 'skipped', dict(reason='not ready'))
    result = controller.progress(path, roots)
    assert result['steps'][-1]['id'] == 'review'
    assert result['steps'][-1]['can_complete']
    _set(isolated, 'review', 'completed', dict(reviewed=True))
    result = controller.progress(path, roots)
    assert result['steps'][-1]['id'] == 'publish'
    assert not result['steps'][-1]['can_complete']
    assert 'raw' in result['steps'][-1]['blocked_by']
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_revision_and_transitive_invalidation(isolated: tuple) -> None:
    """Invalidate later completed and skipped decisions without losing them.

    :param isolated: Workspace, protected roots, and sentinel.
    :return: None.
    """
    path, roots, sentinel = isolated
    for stage in controller.STAGES[:3]:
        _set(isolated, stage, 'completed', dict(evidence=stage))
    _set(isolated, 'configuration', 'skipped', dict(reason='later'))
    revision = controller.progress(path, roots)['revision']
    with pytest.raises(ValueError, match='Stale'):
        controller.transition(path, roots, revision - 1, 'workspace',
                              'completed', dict(evidence='new'))
    result = _set(isolated, 'workspace', 'completed', dict(evidence='new'))
    for stage in ('raw', 'scaffold', 'configuration'):
        assert result['steps'][stage]['status'] == 'stale'
    assert result['steps']['raw']['decision'] == dict(evidence='raw')
    assert result['steps']['configuration']['decision'] == dict(reason='later')
    resumed = controller.progress(path, roots)
    assert [item['id'] for item in resumed['steps']] == ['workspace', 'raw']
    _set(isolated, 'raw', 'completed', dict(evidence='rechecked'))
    assert controller.progress(path, roots)['steps'][-1]['id'] == 'scaffold'
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


@pytest.mark.parametrize('bad_steps', [
    dict(mystery=dict(status='pending', decision={})),
    dict(workspace=dict(status='unclassified', decision={})),
    dict(workspace=dict(status='completed', decision={})),
    dict(workspace=dict(status='skipped', decision=dict(reason=''))),
    dict(workspace=dict(status='pending')),
    dict(raw=dict(status='completed', decision=dict(evidence=True))),
    dict(raw=dict(status='skipped', decision=dict(reason='unreachable'))),
])
def test_reject_malformed_persisted_state(isolated: tuple,
                                          bad_steps: dict) -> None:
    """Fail closed on unknown or inconsistent persisted stage records.

    :param isolated: Workspace, protected roots, and sentinel.
    :param bad_steps: Invalid data written through the workspace API.
    :return: None.
    """
    path, roots, sentinel = isolated
    workspace.update_manifest(path, roots, 0, dict(steps=bad_steps))
    with pytest.raises(ValueError):
        controller.progress(path, roots)
    with pytest.raises(ValueError):
        controller.transition(path, roots, 1, 'workspace', 'pending', {})
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_json_type_change_invalidates_dependents(isolated: tuple) -> None:
    """Treat boolean and numeric evidence as distinct manifest decisions.

    :param isolated: Workspace, protected roots, and sentinel.
    :return: None.
    """
    _set(isolated, 'workspace', 'completed', dict(evidence=True))
    _set(isolated, 'raw', 'completed', dict(evidence='classified'))
    result = _set(isolated, 'workspace', 'completed', dict(evidence=1))
    assert result['steps']['raw']['status'] == 'stale'


def test_revision_race_is_atomic(isolated: tuple, monkeypatch: Any) -> None:
    """Reject a concurrent update after the controller reads its revision.

    :param isolated: Workspace, protected roots, and sentinel.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, roots, sentinel = isolated
    original = workspace.update_manifest

    def race_update(path_value: workspace.PathValue, root_values: list,
                    revision: int, changes: dict) -> dict:
        """Commit a competing update immediately before the controller CAS.

        :param path_value: Workspace path.
        :param root_values: Protected roots.
        :param revision: Expected revision.
        :param changes: Controller's proposed update.
        :return: Updated manifest if the controller CAS unexpectedly succeeds.
        """
        original(path_value, root_values, revision, dict(inputs=dict(race=1)))
        return original(path_value, root_values, revision, changes)

    monkeypatch.setattr(workspace, 'update_manifest', race_update)
    with pytest.raises(ValueError, match='Stale'):
        controller.transition(path, roots, 0, 'workspace', 'completed',
                              dict(evidence=True))
    saved = workspace.load_manifest(path, roots)
    assert saved['steps'] == {}
    assert saved['inputs'] == dict(race=1)
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_invalid_decisions_and_graph(isolated: tuple, monkeypatch: Any) -> None:
    """Reject non-JSON decisions, unknown states, and missing graph entries.

    :param isolated: Workspace, protected roots, and sentinel.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, roots, sentinel = isolated
    for status, decision in [('completed', dict(value=(1, 2))),
                             ('completed', dict(value=float('nan'))),
                             ('unknown', dict(value=True)),
                             ('pending', dict(value=True)),
                             ('stale', {})]:
        with pytest.raises(ValueError):
            _set(isolated, 'workspace', status, decision)
    monkeypatch.delitem(controller.PREREQUISITES, 'raw')
    with pytest.raises(ValueError):
        controller.progress(path, roots)
    monkeypatch.setitem(controller.PREREQUISITES, 'raw', ())
    with pytest.raises(ValueError):
        controller.progress(path, roots)
    assert workspace.load_manifest(path, roots)['revision'] == 0
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_publish_is_only_a_persisted_decision(isolated: tuple,
                                               monkeypatch: Any) -> None:
    """Complete the chain without network access or external modifications.

    :param isolated: Workspace, protected roots, and sentinel.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    import socket

    def deny_network(*args: Any, **kwargs: Any) -> None:
        """Reject network creation during the controller workflow.

        :param args: Socket arguments.
        :param kwargs: Socket keyword arguments.
        :return: None.
        :raises AssertionError: Always.
        """
        raise AssertionError('Network access attempted')

    monkeypatch.setattr(socket, 'socket', deny_network)
    path, roots, sentinel = isolated
    for stage in controller.STAGES[:-1]:
        _set(isolated, stage, 'completed', dict(approved=stage))
    before = controller.progress(path, roots)
    assert before['steps'][-1]['id'] == 'publish'
    assert before['steps'][-1]['status'] == 'pending'
    _set(isolated, 'publish', 'completed', dict(approved=False))
    resumed = controller.progress(path, roots)
    assert resumed['steps'][-1]['decision'] == dict(approved=False)
    json.dumps(resumed, allow_nan=False)
    assert sorted(item.name for item in path.iterdir()) == [
        workspace.LOCK, workspace.MANIFEST]
    assert sorted(item.name for item in roots[0].iterdir()) == ['sentinel']
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_import_without_profile(isolated: tuple) -> None:
    """Import the controller in a fresh process without DRS_UCONFIG.

    :param isolated: Workspace, protected roots, and sentinel.
    :return: None.
    """
    environment = dict(os.environ)
    environment.pop('DRS_UCONFIG', None)
    command = [sys.executable, '-c',
               'from apero.tools.module.new_install import controller']
    result = subprocess.run(command, env=environment, capture_output=True,
                            text=True, check=False)
    assert result.returncode == 0, result.stderr

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
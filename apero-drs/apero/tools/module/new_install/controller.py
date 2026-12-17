#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Profile-free state and navigation for guided instrument onboarding.

Processing stages have a conservative prerequisite chain. Review is available
after every earlier stage has been completed or explicitly skipped, while the
separate publish decision requires all earlier stages to be completed.
Instrument-specific optionality is not yet classified, so a skip opens the
next navigation page but never satisfies a prerequisite. This module records
decisions only; it performs no calibration, publication, or network activity.
"""

import json
import math
from pathlib import Path
from typing import Any, List

from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.controller'

STAGES = ('workspace', 'raw', 'scaffold', 'configuration',
          'detector_static', 'preprocess', 'ref_pre_wave', 'night_pre_wave',
          'extract_lamps', 'static_wave', 'ref_post_wave', 'night_post_wave',
          'review', 'publish')
STATUSES = ('pending', 'completed', 'skipped', 'stale')
PREREQUISITES = dict()
PREREQUISITES['workspace'] = ()
PREREQUISITES['raw'] = ('workspace',)
PREREQUISITES['scaffold'] = ('raw',)
PREREQUISITES['configuration'] = ('scaffold',)
PREREQUISITES['detector_static'] = ('configuration',)
PREREQUISITES['preprocess'] = ('detector_static',)
PREREQUISITES['ref_pre_wave'] = ('preprocess',)
PREREQUISITES['night_pre_wave'] = ('ref_pre_wave',)
PREREQUISITES['extract_lamps'] = ('night_pre_wave',)
PREREQUISITES['static_wave'] = ('extract_lamps',)
PREREQUISITES['ref_post_wave'] = ('static_wave',)
PREREQUISITES['night_post_wave'] = ('ref_post_wave',)
PREREQUISITES['review'] = ()
PREREQUISITES['publish'] = STAGES[:-1]

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def _plain_json(value: Any) -> bool:
    """Check that a value is finite JSON without implicit conversions.

    :param value: Value to check recursively.
    :return: Whether the value is composed of plain JSON types.
    """
    if value is None or type(value) in (str, bool, int):
        return True
    if type(value) is float:
        return math.isfinite(value)
    if type(value) is list:
        return all(_plain_json(item) for item in value)
    if type(value) is dict:
        return all(type(key) is str and _plain_json(item)
                   for key, item in value.items())
    return False


def _validate_graph() -> None:
    """Reject missing, unknown, or out-of-order prerequisite classifications.

    :return: None.
    :raises ValueError: If the supported graph is incomplete or inconsistent.
    """
    if set(PREREQUISITES) != set(STAGES) or len(set(STAGES)) != len(STAGES):
        raise ValueError('Invalid prerequisite classification')
    for index, stage in enumerate(STAGES):
        required = PREREQUISITES[stage]
        if type(required) is not tuple:
            raise ValueError('Invalid prerequisite classification')
        if len(set(required)) != len(required):
            raise ValueError('Invalid prerequisite classification')
        if any(item not in STAGES[:index] for item in required):
            raise ValueError('Invalid prerequisite classification')
        if stage not in ('workspace', 'review') and not required:
            raise ValueError('Invalid prerequisite classification')
        if stage == 'publish' and set(required) != set(STAGES[:-1]):
            raise ValueError('Invalid prerequisite classification')


def _validate_steps(steps: dict) -> None:
    """Validate persisted stage records without guessing unknown states.

    :param steps: Manifest step records, with absent stages initially pending.
    :return: None.
    :raises ValueError: If a stage, status, or decision is malformed.
    """
    _validate_graph()
    if type(steps) is not dict or not _plain_json(steps):
        raise ValueError('Invalid stage records')
    for stage, record in steps.items():
        if stage not in STAGES or type(record) is not dict:
            raise ValueError('Unknown or invalid stage')
        if set(record) != {'status', 'decision'}:
            raise ValueError('Invalid stage record')
        status = record['status']
        decision = record['decision']
        if type(status) is not str or status not in STATUSES:
            raise ValueError('Unknown stage status')
        if type(decision) is not dict:
            raise ValueError('Invalid stage decision')
        if status == 'pending' and decision:
            raise ValueError('Pending stages cannot have decisions')
        if status in ('completed', 'stale') and not decision:
            raise ValueError('Stage requires a decision')
        if status == 'skipped':
            reason = decision.get('reason')
            if type(reason) is not str or not reason.strip():
                raise ValueError('Skipped stage requires a reason')
    # A completed record cannot be trusted if any prerequisite is unresolved.
    for stage in STAGES:
        if _status(steps, stage) == 'completed' and _blocked(steps, stage):
            raise ValueError('Completed stage has unresolved prerequisites')
        if _status(steps, stage) in ('completed', 'skipped'):
            earlier = STAGES[:STAGES.index(stage)]
            if any(_status(steps, item) not in ('completed', 'skipped')
                   for item in earlier):
              raise ValueError('Stage was not reachable')


def _status(steps: dict, stage: str) -> str:
    """Get a known stage status, treating an absent record as pending.

    :param steps: Validated manifest step records.
    :param stage: Known stage identifier.
    :return: Recorded status or pending for an absent record.
    """
    return steps.get(stage, dict(status='pending'))['status']


def _blocked(steps: dict, stage: str) -> list:
    """Find every unresolved transitive prerequisite in stage order.

    :param steps: Validated manifest step records.
    :param stage: Known stage identifier.
    :return: Ordered identifiers that are not completed.
    """
    # Resolve prerequisites transitively, independently of navigation order.
    required = set()
    pending = list(PREREQUISITES[stage])
    while pending:
        item = pending.pop()
        if item not in required:
            required.add(item)
            pending.extend(PREREQUISITES[item])
    return [item for item in STAGES if item in required
            and _status(steps, item) != 'completed']


def _visible(steps: dict) -> list:
    """Find the prefix exposed by completed or explicitly skipped stages.

    :param steps: Validated manifest step records.
    :return: Ordered visible stage identifiers.
    """
    visible = []
    for stage in STAGES:
        visible.append(stage)
        if _status(steps, stage) not in ('completed', 'skipped'):
            break
    return visible


def initialize(path: workspace.PathValue,
               protected_roots: List[workspace.PathValue], raw_root: str,
               instrument: str, base_instrument: str) -> dict:
    """Create a workspace with evidence of its validated initial selection.

    :param path: Explicit isolated workspace path.
    :param protected_roots: Canonical existing protected directories.
    :param raw_root: Canonical existing raw directory among the roots.
    :param instrument: Explicit nonempty instrument name.
    :param base_instrument: Supported base instrument name.
    :return: Initial manifest, published at revision zero.
    :raises ValueError: If a selection or protection root is invalid.
    :raises OSError: If a root or workspace cannot be accessed safely.
    """
    if type(raw_root) is not str or not raw_root:
        raise ValueError('Invalid raw root')
    if type(protected_roots) is not list or not protected_roots:
        raise ValueError('Invalid protected roots')
    for root in protected_roots:
        if type(root) is not str or not root:
            raise ValueError('Invalid protected root')
        resolved = Path(root).resolve(strict=True)
        if str(resolved) != root or not resolved.is_dir():
            raise ValueError('Invalid protected root')
    if raw_root not in protected_roots:
        raise ValueError('Raw root must be protected')
    if type(instrument) is not str or not instrument.strip():
        raise ValueError('Invalid instrument')
    if base_instrument not in ('SPIROU', 'NIRPS_HA', 'NIRPS_HE'):
        raise ValueError('Invalid base instrument')
    # Record only the selected workspace, not unperformed later stages.
    steps = dict(workspace=dict(status='completed',
                                decision=dict(created=True)))
    _validate_steps(steps)
    inputs = dict(raw_root=raw_root, protected_roots=protected_roots)
    init_args = [path, protected_roots, instrument, base_instrument]
    return workspace.create_workspace(*init_args, inputs=inputs, steps=steps)


def reset(path: workspace.PathValue,
          protected_roots: List[workspace.PathValue], expected_id: str,
          raw_root: str, instrument: str, base_instrument: str) -> dict:
    """Reset a validated onboarding workspace after explicit confirmation.

    :param path: Existing onboarding workspace.
    :param protected_roots: Canonical roots protecting workspace placement.
    :param expected_id: Workspace identity displayed before confirmation.
    :param raw_root: New canonical raw-data directory.
    :param instrument: New explicit instrument name.
    :param base_instrument: New supported base instrument name.
    :return: Fresh revision-zero manifest and completed workspace step.
    """
    if type(expected_id) is not str or len(expected_id) != 32:
        raise ValueError('Invalid workspace identity')
    if base_instrument not in ('SPIROU', 'NIRPS_HA', 'NIRPS_HE'):
        raise ValueError('Invalid base instrument')
    inputs = dict(raw_root=raw_root, protected_roots=protected_roots)
    record = dict(status='completed', decision=dict(created=True))
    steps = dict(workspace=record)
    _validate_steps(steps)
    return workspace.reset_workspace(path, protected_roots, expected_id,
                                     instrument, base_instrument, inputs, steps)


def progress(path: workspace.PathValue,
             protected_roots: List[workspace.PathValue]) -> dict:
    """Read structured navigation and prerequisite state without changing it.

    Only the visible prefix is returned. Each item contains its identifier,
    status, decision, blocking prerequisite identifiers, and completion gate.
    The publish stage records a decision and never publishes anything.

    :param path: Existing isolated workspace path.
    :param protected_roots: Existing roots that must not overlap the workspace.
    :return: Plain JSON object with workspace identity, revision and steps.
    :raises ValueError: If the manifest or its stage state is invalid.
    :raises OSError: If the workspace cannot be read safely.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    steps = manifest['steps']
    _validate_steps(steps)
    result = dict(workspace_id=manifest['workspace_id'],
                  revision=manifest['revision'], steps=[])
    for stage in _visible(steps):
        record = steps.get(stage, dict(status='pending', decision={}))
        blocked = _blocked(steps, stage)
        item = dict(id=stage, status=record['status'],
                    decision=record['decision'], blocked_by=blocked,
                    can_complete=not blocked)
        result['steps'].append(item)
    return result


def transition(path: workspace.PathValue,
               protected_roots: List[workspace.PathValue],
               expected_revision: int, stage: str, status: str,
               decision: dict) -> dict:
    """Record a stage decision and invalidate its dependent results atomically.

    Completion requires a nonempty plain JSON evidence or decision object;
    skipping requires a nonempty string in its ``reason`` field. Pending uses
    an empty object, and an explicit stale transition requires a decision.
    Only visible stages may be changed. All completed and skipped downstream
    decisions become stale when an earlier recorded result changes. A publish
    completion is solely a stored decision, not an instruction to publish.

    :param path: Existing isolated workspace path.
    :param protected_roots: Existing roots that must not overlap the workspace.
    :param expected_revision: Revision previously observed by the caller.
    :param stage: Stable identifier of a currently visible stage.
    :param status: One of pending, completed, skipped, or stale.
    :param decision: Plain JSON decision, evidence, or explicit skip reason.
    :return: Newly persisted manifest, including the incremented revision.
    :raises ValueError: If the revision, state, decision, or gate is invalid.
    :raises OSError: If the workspace cannot be updated safely.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    steps = manifest['steps']
    _validate_steps(steps)
    # Check before computing changes, then rely on the atomic CAS at write time.
    if type(expected_revision) is not int or expected_revision < 0:
        raise ValueError('Invalid expected revision')
    if manifest['revision'] != expected_revision:
        raise ValueError('Stale workspace revision')
    if type(stage) is not str or stage not in STAGES:
        raise ValueError('Unknown stage')
    if stage not in _visible(steps):
        raise ValueError('Stage is not visible')
    if type(status) is not str or status not in STATUSES:
        raise ValueError('Unknown stage status')
    if type(decision) is not dict or not _plain_json(decision):
        raise ValueError('Decision must be a plain JSON object')
    if status == 'completed' and _blocked(steps, stage):
        raise ValueError('Stage has unresolved prerequisites')

    new_record = dict(status=status, decision=decision)
    previous = steps.get(stage, dict(status='pending', decision={}))
    steps[stage] = new_record
    # Preserve the old decisions as stale evidence for later review or retry.
    old_json = json.dumps(previous, sort_keys=True, allow_nan=False)
    new_json = json.dumps(new_record, sort_keys=True, allow_nan=False)
    if old_json != new_json:
        for dependent in STAGES[STAGES.index(stage) + 1:]:
            if _status(steps, dependent) in ('completed', 'skipped'):
                steps[dependent]['status'] = 'stale'
    _validate_steps(steps)
    changes = dict(steps=steps)
    return workspace.update_manifest(path, protected_roots,
                                     expected_revision, changes)

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
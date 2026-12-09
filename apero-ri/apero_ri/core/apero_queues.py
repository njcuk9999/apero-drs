#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO RI - APERO queue dashboard definitions.

An APERO queue definition describes how ARI reaches one running
``apero_queue.py gui`` dashboard: an SSH local forward (same mechanism as
the DB SSH tunnels) plus the APERO profile the queue belongs to (used to
decide which monitors can see it).

Created on 2026-10-28

@author: cook
"""
from __future__ import annotations

import base64
import posixpath
import re
from pathlib import Path
from typing import Any, Dict, List

import yaml

from aperocore.drs_lang import textentry
from apero_ri.core import auth

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.core.apero_queues'
# file (inside the admin general directory) storing the definitions
QUEUES_FILENAME = 'apero_queues.yaml'
# tunnel state sub-directory (kept apart from db_tunnels so the single DB
#   tunnel policy never closes a queue tunnel)
TUNNEL_STATE_SUBDIR = 'queue_tunnels'
# valid definition names
NAME_PATTERN = re.compile(r'^[A-Za-z0-9_\-]+$')
# valid ssh modes (see database setup)
SSH_MODES = ('apero', 'simple')
# valid SSH network modes
NETWORK_MODES = ('standard', 'alliance')
# queue gui POST routes (api/<action>) that can be restricted for monitors
#   value = (label, css selectors hidden in the embedded dashboard)
QUEUE_ACTIONS: Dict[str, tuple] = dict(
    generate=('Generate (apero_processing)', '#btn-generate'),
    run=('Run tasks', '#btn-run'),
    batch=('Batch (sbatch)', '#btn-batch'),
    chain=('Chain (Slurm arrays)', '#btn-chain'),
    action=('Queue actions (retry/stop/clear)',
            '#action-table .action-cell-run button, .row-actions'),
    reset=('Reset queue state(s)', '#act-row-reset'),
    template=('Save batch templates', '#btn-save-template'),
    process=('Stop processes / edit the process list',
             '.proc-actions, .proc-stop'),
    reset_data=('Reset all data (apero_reset)', '#act-row-reset-data'),
    shutdown=('Shutdown queue GUI', '#btn-shutdown'),
)
# actions monitors cannot use unless an admin allows them
DEFAULT_BLOCKED_ACTIONS = ['reset_data', 'shutdown']
# queue gui POST routes only admins may ever use (not configurable)
ADMIN_ONLY_ACTIONS: Dict[str, tuple] = dict(
    settings=('Queue execution settings (Slurm only)', '#settings-card'),
)
# the default queue gui port (drs_queue_gui.GUI_DEFAULT_PORT)
DEFAULT_REMOTE_PORT = '8090'


# =============================================================================
# Define functions
# =============================================================================
def _queues_file() -> Path:
    """Return the definitions file path selected by ``auth.set_ari_dir``.

    :return: Path to the queue definitions YAML file.
    """
    return auth.ADMIN_GENERAL_DIR / QUEUES_FILENAME


def load_queues() -> Dict[str, dict]:
    """
    Load all APERO queue definitions.

    :return: dict, definition name -> definition dict
    """
    auth.ensure_ari_directory()
    path = _queues_file()
    if not path.exists():
        return dict()
    with open(path, 'r', encoding='utf-8') as qfile:
        data = yaml.safe_load(qfile)
    queues = data.get('queues', dict()) if isinstance(data, dict) else None
    if not isinstance(queues, dict):
        return dict()
    result = {str(name): normalize_queue(qdef)
              for name, qdef in queues.items() if isinstance(qdef, dict)}
    if result:
        profiles = auth.load_apero_profiles(hydrate=True)
        for qdef in result.values():
            profile = profiles.get(qdef['instrument'], {}).get(
                qdef['profile_id'], {})
            if not isinstance(profile, dict):
                profile = dict()
            if qdef['use_profile_uconfig']:
                value = profile.get('queue_drs_uconfig', '')
                qdef['drs_uconfig'] = str(value or '').strip()
            preset = profile.get('APERO_INSTRUMENT_PROFILE_DATA', {})
            if isinstance(preset, dict):
                general = preset.get('general', {})
                if isinstance(general, dict):
                    qdef['apero_instrument'] = str(
                        general.get('instrument') or '').strip().upper()
    return result


def save_queues(queues: Dict[str, dict]) -> None:
    """
    Save all APERO queue definitions.

    :param queues: dict, definition name -> definition dict

    :return: None
    """
    auth.ensure_ari_directory()
    stored = {name: dict(qdef) for name, qdef in queues.items()}
    for qdef in stored.values():
        qdef.pop('apero_instrument', None)
        if qdef.get('use_profile_uconfig'):
            qdef['drs_uconfig'] = ''
    with open(_queues_file(), 'w', encoding='utf-8') as qfile:
        yaml.safe_dump(dict(queues=stored), qfile, default_flow_style=False,
                       sort_keys=True)


def normalize_queue(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return a definition with every field present and cleaned.

    :param raw: dict, the raw definition (from yaml or a request body)

    :return: dict, the normalized definition
    """
    def _str(key: str, default: str = '') -> str:
        """Read and trim one string field from the raw definition.

        :param key: Definition field to read.
        :param default: Value used when the field is empty or missing.
        :return: Trimmed field value or its default.
        """
        return str(raw.get(key, default) or default).strip()

    blocked = raw.get('blocked_actions', DEFAULT_BLOCKED_ACTIONS)
    if not isinstance(blocked, list):
        blocked = list(DEFAULT_BLOCKED_ACTIONS)
    blocked = sorted({str(item) for item in blocked
                      if str(item) in QUEUE_ACTIONS})
    ssh_mode = _str('ssh_mode', 'apero')
    network_mode = _str('network_mode', 'standard')
    pre_commands = raw.get('pre_gui_commands', [])
    if isinstance(pre_commands, str):
        pre_commands = pre_commands.splitlines()
    if not isinstance(pre_commands, list):
        pre_commands = []
    pre_gui_commands = [
        str(command).strip()
        for command in pre_commands
        if str(command).strip()
    ]
    if network_mode not in NETWORK_MODES:
        network_mode = 'standard'
    if network_mode == 'alliance':
        ssh_mode = 'simple'
    return dict(
        label=_str('label'),
        ssh_config_host=_str('ssh_config_host'),
        remote_host=_str('remote_host', 'localhost'),
        remote_port=_str('remote_port', DEFAULT_REMOTE_PORT),
        local_port=_str('local_port'),
        drs_uconfig=_str('drs_uconfig'),
        use_profile_uconfig=bool(raw.get('use_profile_uconfig', False)),
        ssh_mode=ssh_mode if ssh_mode in SSH_MODES else 'apero',
        network_mode=network_mode,
        pre_gui_commands=pre_gui_commands,
        instrument=_str('instrument').upper(),
        profile_id=_str('profile_id'),
        enabled=bool(raw.get('enabled', True)),
        blocked_actions=blocked,
        notes=_str('notes'),
    )


def profile_queue_name(instrument: str, profile_id: str) -> str:
    """Build the stable queue key from its linked APERO profile.

    :param instrument: Instrument name.
    :param profile_id: APERO profile identifier.
    :return: Safe queue name based on both profile fields.
    """
    raw_name = '{0}_{1}'.format(instrument, profile_id)
    return re.sub(r'[^A-Za-z0-9_-]', '_', raw_name).strip('_')


def validate_queue(name: str, qdef: Dict[str, Any],
                   queues: Dict[str, dict]) -> str:
    """
    Validate one definition before saving.

    :param name: str, the definition name
    :param qdef: dict, the normalized definition
    :param queues: dict, the existing definitions (for port clashes)

    :return: str, an error message ('' when valid)
    """
    if not NAME_PATTERN.match(name or ''):
        return 'name must be alphanumeric, dash, or underscore'
    for key in ('ssh_config_host', 'remote_host', 'local_port',
                'instrument', 'profile_id'):
        if not qdef.get(key):
            return '{0} is required'.format(key)
    for key in ('local_port', 'remote_port'):
        value = qdef.get(key, '')
        if not value.isdigit() or not 0 < int(value) < 65536:
            return '{0} must be a port number'.format(key)
    if '/' in qdef['remote_host'] or ':' in qdef['remote_host']:
        return 'remote_host must be a host name only'
    config = qdef.get('drs_uconfig', '')
    invalid_config = not posixpath.isabs(config) or '\x00' in config
    if (config or qdef.get('use_profile_uconfig')) and invalid_config:
        return str(textentry('40-513-00059'))
    for other, odef in queues.items():
        if other != name and odef.get('local_port') == qdef['local_port']:
            fields = ('ssh_config_host', 'remote_host', 'remote_port',
                      'ssh_mode', 'network_mode')
            same_tunnel = all(odef.get(key) == qdef.get(key)
                              for key in fields)
            shared = config or qdef.get('use_profile_uconfig')
            other_shared = (odef.get('drs_uconfig')
                            or odef.get('use_profile_uconfig'))
            if shared and other_shared and same_tunnel:
                continue
            return 'local_port {0} is already used by "{1}"'.format(
                qdef['local_port'], other)
    return ''


def profile_prefix(qdef: Dict[str, Any]) -> str:
    """Return the fixed remote profile URL prefix for a queue definition.

    :param qdef: Administrator-configured queue definition.
    :return: Profile prefix, or an empty string for a legacy dashboard.
    """
    config = qdef.get('drs_uconfig', '')
    if config or qdef.get('use_profile_uconfig'):
        if not posixpath.isabs(config) or '\x00' in config:
            raise ValueError(str(textentry('40-513-00059')))
    if not config:
        return ''
    token = base64.urlsafe_b64encode(config.encode('utf-8')).decode()
    return '/profiles/' + token.rstrip('=')


def matches_profile_identity(qdef: Dict[str, Any], instrument: Any,
                             config: Any, profile_id: Any) -> bool:
    """Verify a worker against its configured remote path and instrument.

    :param qdef: Administrator-linked queue definition.
    :param instrument: Instrument reported by the queue worker.
    :param config: DRS_UCONFIG directory reported by the worker.
    :param profile_id: Worker profile name, used for legacy queues only.
    :return: Whether the worker identity matches the queue definition.
    """
    expected_instrument = qdef.get('apero_instrument') or qdef['instrument']
    if instrument != expected_instrument:
        return False
    expected = qdef.get('drs_uconfig', '')
    if expected:
        if not isinstance(config, str) or not posixpath.isabs(config):
            return False
        return posixpath.normpath(config) == posixpath.normpath(expected)
    if qdef.get('use_profile_uconfig'):
        return False
    return profile_id == qdef['profile_id']


def tunnel_params(qdef: Dict[str, Any], local_data_dir: str) -> dict:
    """
    Build apero_async tunnel parameters for one definition.

    :param qdef: dict, the normalized definition
    :param local_data_dir: str, the ARI data directory (tunnel state)

    :return: dict, parameters for apero_async tunnel functions
    """
    return {
        'DATABASE_HOST': qdef['remote_host'],
        'DATABASE_PORT': qdef['local_port'],
        'DATABASE_SSH_CONFIG_HOST': qdef['ssh_config_host'],
        'DATABASE_SSH_LOCAL_PORT': qdef['local_port'],
        'DATABASE_SSH_REMOTE_PORT': qdef['remote_port'],
        'DATABASE_SSH_SIMPLE_MODE': (
            qdef['ssh_mode'] == 'simple'
            or qdef['network_mode'] == 'alliance'
        ),
        'DATABASE_SSH_ALLOW_MULTIPLE': True,
        'TUNNEL_STATE_SUBDIR': TUNNEL_STATE_SUBDIR,
        'LOCAL_DATA_DIR': str(local_data_dir),
    }


def hidden_selectors(blocked: List[str]) -> List[str]:
    """
    Return the dashboard css selectors to hide for blocked actions.

    :param blocked: list of str, the blocked action names

    :return: list of str, css selectors
    """
    actions = dict(QUEUE_ACTIONS, **ADMIN_ONLY_ACTIONS)
    return [actions[action][1] for action in blocked if action in actions]


# =============================================================================
# End of code
# =============================================================================

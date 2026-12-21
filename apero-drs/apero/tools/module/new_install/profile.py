#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Create a workspace-owned APERO profile without network activity."""

import json
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Tuple

import yaml

from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.profile'
PROFILE_NAME = 'onboarding_profile'
PROFILE_SUBDIR = 'profile'
DATA_SUBDIR = 'profile_data'
# the user configuration values replaced by tuned stage parameters
STAGE_LEDGER = 'stage_parameters.json'

# =============================================================================
# Define functions
# =============================================================================
def create_profile(path: workspace.PathValue,
                   protected_roots: List[workspace.PathValue]) -> dict:
    """Create an isolated APERO profile and data tree in the workspace.

    Existing development setup builders are reused, but asset download and
    remote synchronization are deliberately excluded. The original raw root
    is read-only and is mirrored into the workspace raw directory by APERO.

    :param path: Existing isolated onboarding workspace.
    :param protected_roots: Roots protecting profile and workspace access.
    :return: Strict JSON profile identity, config/data paths and created files.
    :raises ValueError: If the instrument or workspace is invalid, or a profile
        already exists.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    if manifest['outputs'].get('profile') is not None:
        raise ValueError('Workspace profile already exists')
    root = Path(path).resolve(strict=True)
    config_root = root / PROFILE_SUBDIR
    data_root = root / DATA_SUBDIR
    expected = ('install.yaml', 'database.yaml', 'user_config.yaml',
                'user_constants.yaml', 'user_keywords.yaml')
    expected_config = config_root / PROFILE_NAME
    if config_root.exists() or data_root.exists():
        complete = (config_root.is_dir() and data_root.is_dir() and
                    expected_config.is_dir() and all(
                        (expected_config / name).is_file()
                        for name in expected))
        if not complete:
            raise ValueError('Profile target is incomplete or not owned')
        result = dict(name=PROFILE_NAME, instrument=manifest['base_instrument'],
                      config=str(expected_config), data=str(data_root),
                      raw=manifest['inputs']['raw_root'], files=list(expected))
        outputs = dict(manifest['outputs'])
        outputs['profile'] = result
        workspace.update_manifest(path, protected_roots, manifest['revision'],
                                  dict(outputs=outputs))
        return result
    config_root.mkdir(parents=True)
    data_root.mkdir(parents=True)

    # The developer builder is the canonical no-prompt setup parameter source.
    # It creates local YAML only; this wrapper never invokes asset downloads.
    from apero.dev import core as dev_core
    from apero.setup.core import drs_setup

    instrument = manifest['base_instrument']
    params, sargs = dev_core._build_setup_params(
        instrument, str(config_root), str(data_root))
    params.set('name', PROFILE_NAME, source=__NAME__)
    params.set('config_path', str(config_root), source=__NAME__)
    raw_root = Path(manifest['inputs']['raw_root']).resolve(strict=True)
    params.set('EXTERNAL_RAW', str(raw_root.parent), source=__NAME__)
    params.set('USE_EXTERNAL_RAW', True, source=__NAME__)
    params.set('DATABASE_MODE', 'sqlite', source=__NAME__)
    database = data_root / 'database' / 'apero.sqlite3'
    params.set('DATABASE_NAME', str(database), source=__NAME__)
    database.parent.mkdir(parents=True, exist_ok=True)
    params = drs_setup.fix_config_path(params)

    for argument in sargs.values():
        apero_name = argument.apero_name
        if apero_name is not None:
            params[apero_name] = params[argument.name]

    old_uconfig = os.environ.get('DRS_UCONFIG')
    try:
        os.environ['DRS_UCONFIG'] = str(params['CONFIG_PATH'])
        drs_setup.create_paths(params, sargs)
        drs_setup.create_yamls(params)
        drs_setup.create_user_configs(params, sargs)
        dev_core._copy_assets(str(params['ASSETSDIR']))
        packaged = (Path(__file__).resolve().parents[3] / 'apero-assets' /
                    instrument.lower())
        if packaged.is_dir():
            shutil.copytree(packaged, Path(params['ASSETSDIR']),
                            dirs_exist_ok=True)
    finally:
        if old_uconfig is None:
            os.environ.pop('DRS_UCONFIG', None)
        else:
            os.environ['DRS_UCONFIG'] = old_uconfig

    config_path = Path(params['CONFIG_PATH']).resolve(strict=True)
    missing = [name for name in expected if not (config_path / name).is_file()]
    if missing:
        raise ValueError('Profile creation did not write required files')

    result = dict(name=PROFILE_NAME, instrument=instrument,
                  config=str(config_path), data=str(data_root),
                  raw=manifest['inputs']['raw_root'], files=list(expected))
    outputs = dict(manifest['outputs'])
    outputs['profile'] = result
    workspace.update_manifest(path, protected_roots, manifest['revision'],
                              dict(outputs=outputs))
    return result


def _normalize_profile_raw(profile: dict, raw_root: str) -> dict:
    """Point an existing onboarding profile at the raw parent directory.

    APERO mirrors one observation directory below PATH.RAW. Remove only direct
    symlinks that point into the selected raw directory from older flat layouts.

    :param profile: Persisted onboarding profile description.
    :param raw_root: Selected existing observation directory.
    :return: Unchanged profile description after local configuration repair.
    """
    selected = Path(raw_root).resolve(strict=True)
    config = Path(profile['config']) / 'user_config.yaml'
    document = yaml.safe_load(config.read_text(encoding='utf-8'))
    paths = document.get('PATH', {})
    paths['EXTERNAL_RAW'] = str(selected.parent)
    document['PATH'] = paths
    config.write_text(yaml.safe_dump(document, sort_keys=False),
                      encoding='utf-8')
    database_config = Path(profile['config']) / 'database.yaml'
    database = yaml.safe_load(database_config.read_text(encoding='utf-8'))
    sqlite_path = Path(profile['data']) / 'database' / 'apero.sqlite3'
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    database['TYPE'] = 'sqlite'
    database['HOST'] = None
    database['USER'] = None
    database['PASSWD'] = None
    database['DATABASE'] = str(sqlite_path)
    database_config.write_text(yaml.safe_dump(database, sort_keys=False),
                               encoding='utf-8')
    mirror = Path(profile['data']) / 'raw'
    if mirror.is_dir():
        for child in mirror.iterdir():
            matches_raw = child.resolve(strict=False).parent == selected
            if child.is_symlink() and matches_raw:
                child.unlink()
    return profile


def _get_nested(config: dict, name: str) -> Tuple[bool, Any]:
    """Get one dotted constant from a nested user configuration.

    :param config: Parsed user_config.yaml.
    :param name: Dotted constant name (e.g. CAL.LOC.BINSIZE).
    :return: (whether it is set, its value or None).
    """
    target: Any = config
    for part in name.split('.'):
        if type(target) is not dict or part not in target:
            return False, None
        target = target[part]
    return True, target


def _set_nested(config: dict, name: str, value: Any) -> None:
    """Set one dotted constant in a nested user configuration.

    :param config: Parsed user_config.yaml (changed in place).
    :param name: Dotted constant name.
    :param value: Value to set.
    :return: None.
    """
    parts = name.split('.')
    target = config
    for part in parts[:-1]:
        if type(target.get(part)) is not dict:
            target[part] = dict()
        target = target[part]
    target[parts[-1]] = value


def _pop_nested(config: dict, name: str) -> None:
    """Remove one dotted constant (and the sections it leaves empty).

    :param config: Parsed user_config.yaml (changed in place).
    :param name: Dotted constant name.
    :return: None.
    """
    parts = name.split('.')
    chain = [config]
    for part in parts[:-1]:
        child = chain[-1].get(part)
        if type(child) is not dict:
            return
        chain.append(child)
    chain[-1].pop(parts[-1], None)
    for depth in range(len(parts) - 1, 0, -1):
        if chain[depth]:
            break
        chain[depth - 1].pop(parts[depth - 1], None)


def ensure_profile(path: workspace.PathValue,
                   protected_roots: List[workspace.PathValue]) -> dict:
    """Return the existing isolated profile or create it once.

    :param path: Existing onboarding workspace.
    :param protected_roots: Protected roots for workspace access.
    :return: Persisted isolated profile description.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    profile = manifest['outputs'].get('profile')
    if type(profile) is dict:
        profile = _normalize_profile_raw(profile,
                                         manifest['inputs']['raw_root'])
    else:
        profile = create_profile(path, protected_roots)
    root = Path(path).resolve(strict=True)
    config_root = Path(profile['config']).resolve(strict=True)
    if root not in config_root.parents:
        raise ValueError('Profile target is outside the workspace')
    items = manifest.get('steps', {}).get('configuration', {}).get(
        'decision', {}).get('items', {})
    discovered = manifest.get('outputs', {}).get('discovery', {})
    known = {str(item.get('name')) for item in discovered.get(
        'default_keywords', [])}
    known_constants = {
        '{0}.{1}'.format(item['group'], item['name'])
        if item.get('group') else item['name']
        for item in discovered.get('default_constants', [])}
    config_file = config_root / 'user_config.yaml'
    config = yaml.safe_load(config_file.read_text(encoding='utf-8')) or {}
    # put back what the stage parameters of the previous run replaced
    ledger_file = config_root / STAGE_LEDGER
    ledger = dict()
    if ledger_file.is_file() and not ledger_file.is_symlink():
        ledger = json.loads(ledger_file.read_text(encoding='utf-8'))
    for name, original in ledger.items():
        if original.get('present'):
            _set_nested(config, name, original.get('value'))
        else:
            _pop_nested(config, name)
    for item in items.get('constants', []):
        if item.get('included') is False or item.get('value') is None:
            continue
        if item['name'] not in known_constants:
            continue
        _set_nested(config, item['name'], item['value'])
    # constants tuned on the stage pages (recorded so a reset restores them)
    ledger = dict()
    tuned = manifest['outputs'].get('stage_parameters') or dict()
    for name, value in sorted(tuned.items()):
        if name not in known_constants:
            continue
        present, original = _get_nested(config, name)
        ledger[name] = dict(present=present, value=original)
        _set_nested(config, name, value)
    config_file.write_text(yaml.safe_dump(config, sort_keys=False),
                           encoding='utf-8')
    ledger_file.write_text(json.dumps(ledger, indent=1, default=str),
                           encoding='utf-8')
    keyword_file = config_root / 'user_keywords.yaml'
    keywords = yaml.safe_load(keyword_file.read_text(encoding='utf-8')) or {}
    for item in items.get('keywords', []):
        if item.get('included') is False or item['name'] not in known:
            continue
        if item.get('value') is None:
            continue
        keywords[item['name']] = [item['value'], None, item.get('comment', '')]
    keyword_file.write_text(yaml.safe_dump(keywords, sort_keys=False),
                            encoding='utf-8')
    return profile


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================

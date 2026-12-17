#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for isolated profile creation and APERO stage execution plans."""

from pathlib import Path
import sys
from typing import Any

import pytest
import sqlalchemy
import yaml

from aperocore.core import drs_db
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import profile
from apero.tools.module.new_install import runner
from apero.tools.module.new_install import scaffold
from apero.tools.module.new_install import discovery
from apero.tools.module.new_install import workflow
from apero.tools.module.new_install import workspace
from astropy.io import fits

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_runner'

# =============================================================================
# Define functions
# =============================================================================
@pytest.fixture
def guided(tmp_path: Path, spirou_params: Any) -> tuple:
    """Create an approved scaffold/configuration workspace.

    :param tmp_path: Isolated temporary directory.
    :param spirou_params: Profile-free APERO development parameters.
    :return: Workspace path, raw root and protected roots.
    """
    assert spirou_params is not None
    raw = tmp_path / 'raw'
    raw.mkdir()
    path = tmp_path / 'workspace'
    protected = tmp_path / 'protected'
    protected.mkdir()
    roots = [str(raw), str(protected)]
    controller.initialize(path, roots, str(raw), 'TEST', 'SPIROU')

    dprtypes = ['DARK_DARK_INT', 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT',
                'FP_FP', 'HCONE_HCONE']
    classifications = dict()
    for index, dprtype in enumerate(dprtypes):
        name = 'raw_{0}.fits'.format(index)
        image = fits.PrimaryHDU()
        image.header['DPRTYPE'] = dprtype
        image.writeto(raw / name)
        classifications[name] = dprtype
    scanned = workflow.raw_review(path, roots, ['DPRTYPE'])
    workflow.complete_raw(path, roots, scanned['revision'], dict(
        approved=True, classifications=classifications))

    checkout = Path(__file__).resolve().parents[2]
    workflow.prepare_stage(path, roots, 'scaffold',
                           dict(checkout=str(checkout)))
    discovered = workflow.prepare_stage(path, roots, 'configuration',
                                        dict(checkout=str(checkout)))
    reviewed = ['constants', 'keywords', 'files', 'sequences', 'recipes']
    workflow.complete_configuration(path, roots, discovered['revision'],
                                    dict(approved=True, reviewed=reviewed))
    return path, raw, roots


def test_added_definitions_are_staged_and_disabled(guided: tuple) -> None:
    """Create every definition kind without enabling unfinished recipes.

    :param guided: Approved isolated workspace and protection roots.
    :return: None.
    """
    path, raw, roots = guided
    definitions = dict(
        constants=dict(name='CUSTOM_VALUE', group='IMAGE', dtype='int',
                       value=4, minimum=0, description='Custom value'),
        keywords=dict(name='KW_CUSTOM_CARD', group='raw', value='CUSTOM',
                      comment='Custom card', description='Custom header'),
        files=dict(name='RAW_CUSTOM', hkeys=[dict(
                   keyword='KW_OBSTYPE', header_key='OBSTYPE',
                       value=['CUSTOM', 'CALIB'])],
                   description='Custom raw input'),
        recipes=dict(name='apero_custom', shortname='CUSTOM',
                     description='Custom recipe'),
        sequences=dict(name='custom_seq', recipes=['apero_custom'],
                       description='Custom sequence'))
    for group, values in definitions.items():
        scaffold.add_definition(path, roots, group, values)
    checkout = Path(__file__).resolve().parents[2]
    manifest = workspace.load_manifest(path, roots)
    result = discovery.discover(path, roots, str(checkout))
    review = discovery.configuration_review(result, manifest)
    assert any(row['name'] == 'IMAGE.CUSTOM_VALUE'
               for row in review['constants'])
    assert any(row['name'] == 'KW_CUSTOM_CARD' for row in review['keywords'])
    raw_definition = next(row for row in review['files']
                          if row['name'] == 'RAW_CUSTOM')
    assert raw_definition['hkeys'][0]['value'] == ['CUSTOM', 'CALIB']
    recipe = next(row for row in review['recipes']
                  if row['name'] == 'apero_custom.py')
    assert recipe['disabled'] is True
    sequence = next(row for row in review['sequences']
                    if row['name'] == 'custom_seq')
    assert sequence['disabled'] is True
    assert sequence['recipes'] == ['CUSTOM']
    assert (path / 'recipes' / 'test' / 'apero_custom.py').is_file()
    with pytest.raises(ValueError, match='KW_'):
        scaffold.add_definition(path, roots, 'keywords',
                                dict(name='BAD_CARD', value='CUSTOM'))


def test_review_values_reach_profile_without_resetting_assets(
        guided: tuple, monkeypatch: Any) -> None:
    """Apply reviewed values and preserve generated assets on profile reopen.

    :param guided: Approved isolated workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    from apero.dev import core as dev_core

    path, raw, roots = guided
    monkeypatch.setattr(dev_core, '_copy_assets', lambda target: None)
    manifest = workspace.load_manifest(path, roots)
    steps = dict(manifest['steps'])
    configuration = dict(steps['configuration'])
    decision = dict(configuration['decision'])
    items = dict(decision['items'])
    items['constants'] = [dict(row, value=4.5)
                         if row['name'] == 'IMAGE.EFFGAIN' else row
                         for row in items['constants']]
    items['keywords'] = [dict(row, value='CUSTOM_ID')
                        if row['name'] == 'KW_IDENTIFIER' else row
                        for row in items['keywords']]
    decision['items'] = items
    configuration['decision'] = decision
    steps['configuration'] = configuration
    workspace.update_manifest(path, roots, manifest['revision'],
                              dict(steps=steps))
    result = profile.ensure_profile(path, roots)
    config = yaml.safe_load((Path(result['config']) / 'user_config.yaml')
                            .read_text(encoding='utf-8'))
    assert config['IMAGE']['EFFGAIN'] == 4.5
    keywords = yaml.safe_load((Path(result['config']) / 'user_keywords.yaml')
                              .read_text(encoding='utf-8'))
    assert keywords['KW_IDENTIFIER'][0] == 'CUSTOM_ID'
    asset = Path(result['data']) / 'assets' / 'engineering' / 'test.fits'
    asset.parent.mkdir(parents=True, exist_ok=True)
    asset.write_bytes(b'generated-detector-asset')
    profile.ensure_profile(path, roots)
    assert asset.read_bytes() == b'generated-detector-asset'


def test_profile_is_created_inside_workspace(guided: tuple,
                                            monkeypatch: Any) -> None:
    """Create profile config and data paths only inside the workspace.

    :param guided: Approved onboarding workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    from apero.dev import core as dev_core

    monkeypatch.setattr(dev_core, '_copy_assets', lambda target: None)
    result = profile.create_profile(path, roots)
    root = Path(path).resolve()
    config = Path(result['config'])
    data = Path(result['data'])
    assert root in config.parents and root in data.parents
    for name in result['files']:
        assert (config / name).is_file()
    user_config = yaml.safe_load(
        (config / 'user_config.yaml').read_text(encoding='utf-8'))

    def values(item: Any) -> list:
        """Flatten plain YAML values for path containment checks.

        :param item: Nested YAML value.
        :return: Flattened scalar values.
        """
        if isinstance(item, dict):
            return [value for nested in item.values()
                    for value in values(nested)]
        if isinstance(item, list):
            return [value for nested in item for value in values(nested)]
        return [item]

    assert any(str(item).startswith(str(data))
               for item in values(user_config))
    database = yaml.safe_load(
        (config / 'database.yaml').read_text(encoding='utf-8'))
    assert database['TYPE'] == 'sqlite'
    assert Path(database['DATABASE']).parent == data / 'database'
    assert profile.ensure_profile(path, roots) == result


def test_sqlite_database_roundtrips_apero_rows(tmp_path: Path) -> None:
    """Persist rows across engines with MySQL-like APERO text matching.

    :param tmp_path: Isolated temporary directory.
    :return: None.
    """
    path = tmp_path / 'apero.sqlite3'
    url = sqlalchemy.engine.URL.create('sqlite', database=str(path))
    database = drs_db.AperoDatabase(url, 'first')
    columns = [sqlalchemy.Column('BLOCK_KIND', sqlalchemy.String(20)),
               sqlalchemy.Column('OBS_DIR', sqlalchemy.String(80))]
    index = sqlalchemy.Index('idx_BLOCK_KIND', 'BLOCK_KIND')
    database.add_table('first', columns, [index])
    database.add_rows([{'BLOCK_KIND': 'raw', 'OBS_DIR': 'night'}])
    database.set_rows([{'BLOCK_KIND': 'raw',
                        'condition': 'BLOCK_KIND="RAW"'}])
    assert database.count(condition='BLOCK_KIND="RAW"') == 1
    database.engine.dispose()

    database = drs_db.AperoDatabase(url, 'second')
    database.add_table('second', columns, [index])
    reopened = drs_db.AperoDatabase(url, 'first')
    assert reopened.unique('OBS_DIR').tolist() == ['night']
    database.engine.dispose()
    reopened.engine.dispose()


def test_profile_recovers_completed_interrupted_creation(
        guided: tuple, monkeypatch: Any) -> None:
    """Adopt complete workspace-owned YAML left before manifest publication.

    :param guided: Approved onboarding workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    from apero.dev import core as dev_core

    monkeypatch.setattr(dev_core, '_copy_assets', lambda target: None)
    manifest = workspace.load_manifest(path, roots)
    config = Path(path) / profile.PROFILE_SUBDIR / profile.PROFILE_NAME
    data = Path(path) / profile.DATA_SUBDIR
    config.mkdir(parents=True)
    data.mkdir(parents=True)
    for filename in ('install.yaml', 'database.yaml', 'user_config.yaml',
                     'user_constants.yaml', 'user_keywords.yaml'):
        (config / filename).write_text('{}\n')
    recovered = profile.create_profile(path, roots)
    assert recovered['config'] == str(config)
    persisted = workspace.load_manifest(path, roots)
    assert persisted['outputs']['profile'] == recovered
    assert persisted['revision'] == manifest['revision'] + 1


def test_prepare_reference_run_uses_classified_recipe_keys(
        guided: tuple, monkeypatch: Any) -> None:
    """Enable only pre-wave reference recipe keys in a reset template.

    :param guided: Approved onboarding workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    profile_result = dict(name='profile', instrument='SPIROU',
                          config=str(path / 'profile'), data=str(path / 'data'),
                          raw=str(raw), files=[])
    monkeypatch.setattr(profile, 'ensure_profile', lambda *args: profile_result)
    manifest = workspace.load_manifest(path, roots)
    for stage in ('detector_static', 'preprocess'):
        manifest = controller.transition(
            path, roots, manifest['revision'], stage, 'completed',
            dict(evidence=stage))
    prepared = runner.prepare(path, roots, 'ref_pre_wave',
                              ['THERM_REFI', 'LEAKREF'])
    document = yaml.safe_load(Path(prepared['runfile']).read_text())
    selected = [key for key, enabled in document['RUN_RECIPES'].items()
                if enabled]
    assert selected == ['DARKREF', 'BADREF', 'LOCREF', 'SHAPEREF',
                        'SHAPELREF', 'FLATREF', 'THERM_REFI', 'LEAKREF']
    assert document['IDS'] == ['ref_seq']
    assert document['QUEUE_MODE'] is False
    assert prepared['environment']['DRS_UCONFIG'] == profile_result['config']
    assert prepared['environment']['APERO_QUEUE_PROGRESS'] == '1'
    assert all('/' not in value for value in prepared['plan']['recipes'][0]
               ['keywords'])


def test_prepare_lamp_stage_uses_selected_observation(guided: tuple,
                                                     monkeypatch: Any) -> None:
    """Replace the static template night for independent lamp extraction.

    :param guided: Approved onboarding workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    profile_result = dict(name='profile', instrument='SPIROU',
                          config=str(path / 'profile'),
                          data=str(path / 'data'), raw=str(raw), files=[])
    monkeypatch.setattr(profile, 'ensure_profile', lambda *args: profile_result)
    manifest = workspace.load_manifest(path, roots)
    completed = ('detector_static', 'preprocess', 'ref_pre_wave',
                 'night_pre_wave')
    for stage in completed:
        manifest = controller.transition(
            path, roots, manifest['revision'], stage, 'completed',
            dict(evidence=stage))
    prepared = runner.prepare(path, roots, 'extract_lamps')
    document = yaml.safe_load(Path(prepared['runfile']).read_text())
    assert document['RUN_OBS_DIR'] == raw.name
    assert document['REF_OBS_DIR'] == raw.name
    selected = [key for key, value in document['RUN_RECIPES'].items()
                if value]
    assert selected == ['PP_HC1HC1', 'PP_FPFP', 'EXTQUICK_HC',
                        'EXTQUICK_FP']


def test_prepare_static_stage_uses_reviewed_files(guided: tuple,
                                                   monkeypatch: Any) -> None:
    """Populate detector statics from reviewed DPRTYPE classifications.

    :param guided: Approved onboarding workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    profile_result = dict(name='profile', instrument='SPIROU',
                          config=str(path / 'profile'), data=str(path / 'data'),
                          raw=str(raw), files=[])
    monkeypatch.setattr(profile, 'ensure_profile', lambda *args: profile_result)
    prepared = runner.prepare(path, roots, 'detector_static')
    document = yaml.safe_load(Path(prepared['runfile']).read_text())
    assert document['mode'] == 'detector'
    assert document['files']['raw_dark_files'] == ['raw_0.fits']
    assert document['files']['raw_led_files'] == []
    assert prepared['stdin_text']
    assert Path(prepared['command'][1]).name == 'apero_static.py'
    assert prepared['environment']['APERO_ONBOARDING'] == '1'


def test_run_sync_uses_private_log_without_shell(tmp_path: Path,
                                                monkeypatch: Any) -> None:
    """Run the prepared argument list and capture output in a private log.

    :param tmp_path: Isolated temporary directory.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    runfile = tmp_path / 'runs' / 'stage.yaml'
    log_dir = tmp_path / 'jobs'
    runfile.parent.mkdir()
    log_dir.mkdir()
    runfile.write_text('IDS: []\n')
    prepared = dict(stage='preprocess', command=['/usr/bin/printf', 'ok'],
                    display='/usr/bin/printf ok', runfile=str(runfile),
                    environment=dict(), log_dir=str(log_dir),
                    stdin_text=None)
    result = runner.run_sync(prepared)
    assert result['returncode'] == 0
    assert Path(result['log']).read_text() == 'ok'


def test_run_sync_accepts_stdin_text(tmp_path: Path) -> None:
    """Pass scripted detector answers without also setting stdin.

    :param tmp_path: Isolated temporary directory.
    :return: None.
    """
    runfile = tmp_path / 'runs' / 'stage.yaml'
    log_dir = tmp_path / 'jobs'
    runfile.parent.mkdir()
    log_dir.mkdir()
    runfile.write_text('IDS: []\n')
    prepared = dict(stage='detector_static',
                    command=[sys.executable, '-c', 'input(); print("ok")'],
                    display='python -c', runfile=str(runfile),
                    environment=dict(), log_dir=str(log_dir),
                    stdin_text='n\n')
    result = runner.run_sync(prepared)
    assert result['returncode'] == 0
    assert Path(result['log']).read_text() == 'ok\n'


def test_runner_rejects_unapproved_stage_and_arbitrary_command(
        guided: tuple) -> None:
    """Accept only registered guided stages and derived APERO scripts.

    :param guided: Approved onboarding workspace.
    :return: None.
    """
    path, raw, roots = guided
    with pytest.raises(ValueError, match='not ready'):
        runner.prepare(path, roots, '/bin/sh')

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================

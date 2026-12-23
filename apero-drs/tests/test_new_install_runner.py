#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for isolated profile creation and APERO stage execution plans."""

import json
import os
from pathlib import Path
import sys
from typing import Any

import pytest
import sqlalchemy
import yaml

from aperocore import checkpoint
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
    # sibling directories of the night (e.g. an engineering flat) are
    #    never treated as observation directories
    assert document['INCLUDE_OBS_DIRS'] == [raw.name]
    assert prepared['environment']['DRS_UCONFIG'] == profile_result['config']
    assert prepared['environment']['APERO_QUEUE_PROGRESS'] == '1'
    # every debug plot is streamed too (one order per looped plot)
    assert prepared['environment']['APERO_PLOT_STREAM_DEBUG'] == '1'
    assert all('/' not in value for value in prepared['plan']['recipes'][0]
               ['keywords'])
    # one optional step with its own run name, run on its own (Run this
    #    step): THERM_REFI is not named by its recipe (apero_thermal)
    for keys in (['THERM_REFI'], ['FLATREF', 'THERM_REFI', 'LEAKREF']):
        prepared = runner.prepare(path, roots, 'ref_pre_wave', keys,
                                  dict(run_keys=keys))
        document = yaml.safe_load(Path(prepared['runfile']).read_text())
        assert [key for key, enabled in document['RUN_RECIPES'].items()
                if enabled] == keys


def test_prepare_lamp_stage_combines_each_lamp(guided: tuple,
                                               monkeypatch: Any) -> None:
    """Extract all the HC exposures combined, and all the FP exposures.

    :param guided: Approved onboarding workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    data = path / 'data'
    profile_result = dict(name='profile', instrument='SPIROU',
                          config=str(path / 'profile'),
                          data=str(data), raw=str(raw), files=[])
    monkeypatch.setattr(profile, 'ensure_profile', lambda *args: profile_result)
    manifest = workspace.load_manifest(path, roots)
    completed = ('detector_static', 'preprocess', 'ref_pre_wave',
                 'night_pre_wave')
    for stage in completed:
        manifest = controller.transition(
            path, roots, manifest['revision'], stage, 'completed',
            dict(evidence=stage))
    steps = runner.processing_steps(manifest, 'extract_lamps')
    assert [(step['key'], step['recipe'], step['files']) for step in steps] \
        == [('HC_COMBINED', 'apero_extract', 1),
            ('FP_COMBINED', 'apero_extract', 1)]
    # nothing preprocessed yet
    with pytest.raises(ValueError, match='preprocessed'):
        runner.prepare(path, roots, 'extract_lamps')
    night = data / 'tmp' / raw.name
    night.mkdir(parents=True)
    for name in ('raw_4', 'raw_5'):
        (night / (name + '_pp.fits')).touch()
    prepared = runner.prepare(path, roots, 'extract_lamps')
    spec = json.loads(Path(prepared['runfile']).read_text())
    assert spec['obs_dir'] == raw.name
    assert spec['red'] == str(data / 'red')
    assert spec['instrument'] == 'SPIROU'
    assert spec['arguments'] == dict(quicklook=True)
    assert spec['steps'] == [dict(key='HC_COMBINED', files=['raw_5_pp.fits']),
                             dict(key='FP_COMBINED', files=['raw_4_pp.fits'])]
    assert prepared['command'][1:4] == [
        '-P', '-m', 'apero.tools.module.new_install.lamp_extract']
    assert prepared['run_keys'] == ['HC_COMBINED', 'FP_COMBINED']
    assert prepared['environment']['APERO_PLOT_STREAM_DEBUG'] == '1'
    # one step on its own
    prepared = runner.prepare(path, roots, 'extract_lamps',
                              stage_options=dict(run_keys=['FP_COMBINED']))
    assert prepared['run_keys'] == ['FP_COMBINED']
    with pytest.raises(ValueError, match='unavailable'):
        runner.prepare(path, roots, 'extract_lamps',
                       stage_options=dict(run_keys=['EXTQUICK_FP']))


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
    # the static stages draw their own summary plots
    assert 'APERO_PLOT_STREAM_DEBUG' not in prepared['environment']


def test_prepare_static_stage_checkpoint_controls(guided: tuple,
                                                  monkeypatch: Any) -> None:
    """Detector statics save checkpoints per attempt and validate controls.

    :param guided: Approved onboarding workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    profile_result = dict(name='profile', instrument='SPIROU',
                          config=str(path / 'profile'), data=str(path / 'data'),
                          raw=str(raw), files=[])
    monkeypatch.setattr(profile, 'ensure_profile', lambda *args: profile_result)
    keys = [step['key'] for step in runner.stage_steps('detector_static')]
    assert keys[0] == 'median_dark' and keys[-1] == 'update_repo'
    controls = dict(resume=None, stop='high_pass_flat')
    prepared = runner.prepare(path, roots, 'detector_static',
                              stage_options=dict(checkpoint=controls))
    environment = prepared['environment']
    base = Path(path).resolve() / 'checkpoints' / 'detector_static'
    assert environment[checkpoint.ENV_DIR] == str(base / '1')
    assert environment[checkpoint.ENV_STORE] == str(base / 'objects')
    assert environment[checkpoint.ENV_STOP] == 'high_pass_flat'
    assert checkpoint.ENV_RESUME not in environment
    manifest = workspace.load_manifest(path, roots)
    assert runner.attempt_is_partial(manifest, 'detector_static')
    # save a checkpoint as the stopped run would have done
    checkpoint.save(str(base / '1'), 'median_dark', dict(), [], keys, dict())
    listed = runner.list_stage_checkpoints(Path(path).resolve(),
                                           'detector_static')
    assert [item['id'] for item in listed] == ['1/median_dark']
    controls = dict(resume='1/median_dark', stop=None)
    prepared = runner.prepare(path, roots, 'detector_static',
                              stage_options=dict(checkpoint=controls))
    environment = prepared['environment']
    assert environment[checkpoint.ENV_RESUME] == str(base / '1' /
                                                      'median_dark')
    assert environment[checkpoint.ENV_DIR] == str(base / '2')
    manifest = workspace.load_manifest(path, roots)
    assert not runner.attempt_is_partial(manifest, 'detector_static')
    invalid = [dict(stop='unknown'), dict(resume='1/high_pass_flat'),
               dict(resume='../1/median_dark'),
               dict(resume='1/median_dark', stop='median_dark'), 'resume']
    for controls in invalid:
        with pytest.raises(ValueError, match='(?i)checkpoint'):
            runner.prepare(path, roots, 'detector_static',
                           stage_options=dict(checkpoint=controls))


def test_prepare_static_wave_uses_extracted_lamps(guided: tuple,
                                                  monkeypatch: Any) -> None:
    """Static wavelength reads the extracted lamps and validates settings.

    :param guided: Approved onboarding workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    data = path / 'data'
    profile_result = dict(name='profile', instrument='SPIROU',
                          config=str(path / 'profile'), data=str(data),
                          raw=str(raw), files=[])
    monkeypatch.setattr(profile, 'ensure_profile', lambda *args: profile_result)
    manifest = workspace.load_manifest(path, roots)
    for stage in ('detector_static', 'preprocess', 'ref_pre_wave',
                  'night_pre_wave', 'extract_lamps'):
        manifest = controller.transition(
            path, roots, manifest['revision'], stage, 'completed',
            dict(evidence=stage))
    # nothing extracted yet
    with pytest.raises(ValueError, match='extracted HC and FP'):
        runner.prepare(path, roots, 'static_wave')
    night = data / 'red' / raw.name
    night.mkdir(parents=True)
    for fiber in ('AB', 'C'):
        for name in ('raw_5', 'raw_4'):
            (night / '{0}_pp_q2dsff_{1}.fits'.format(name, fiber)).touch()
    # an HC without its FP is not a fiber
    (night / 'raw_5_pp_q2dsff_A.fits').touch()
    prepared = runner.prepare(path, roots, 'static_wave')
    document = yaml.safe_load(Path(prepared['runfile']).read_text())
    assert document['mode'] == 'wavelength'
    assert document['files']['raw_hc_file'] == 'raw_5.fits'
    assert document['files']['raw_fp_file'] == 'raw_4.fits'
    wave = document['wavelength']
    assert wave['night_dir'] == raw.name
    assert wave['fibers'] == ['AB', 'C'] and wave['wave_fiber'] == 'AB'
    assert not wave['run_generate_night']
    assert not wave['run_generate_hc_catalogue']
    assert (data / 'assets' / 'calib' / runner.HC_CATALOGUE).is_file()
    assert prepared['command'][-3:] == ['wavelength', '--plot', '1']
    config = prepared['static_config']
    assert config['candidates']['fibers'] == ['AB', 'C']
    # the settings: TOOLS.STATIC.WAVE constants with the yaml values
    rows = {row['key']: row for group in config['groups']
            for row in group['rows']}
    assert [group['group'] for group in config['groups']] == [
        'fibers', 'range', 'solver']
    assert rows['resolution']['name'] == 'TOOLS.STATIC.WAVE.RESOLUTION'
    assert rows['resolution']['description']
    assert rows['wave_fiber']['options'] == ['AB', 'C']
    assert rows['fibers']['value'] == ['AB', 'C']
    assert rows['wave_domain']['value'] == rows['wave_domain']['default']
    assert rows['sign']['options'] == [-1, 0, 1]
    keys = [step['key'] for step in runner.stage_steps('static_wave')]
    assert keys[2] == 'ref_cavity'
    # settings and fixes from the browser
    options = dict(wavelength=dict(
        fibers=['C'], coarse=dict(n_probes=4, cavity_mm=[24.0, 25.0]),
        fixes=dict(C=dict(excluded=[3, 1], forced_m={'10': 4000},
                          forced_offset=2, cavity_override=None))))
    prepared = runner.prepare(path, roots, 'static_wave',
                              stage_options=dict(static_config=options))
    wave = yaml.safe_load(Path(prepared['runfile']).read_text())['wavelength']
    assert wave['fibers'] == ['C'] and wave['wave_fiber'] == 'C'
    assert wave['coarse']['n_probes'] == 4
    # the wavelength domain (checked: two increasing wavelengths)
    options['wavelength']['wave_domain'] = [960.0, 2400.0]
    prepared = runner.prepare(path, roots, 'static_wave',
                              stage_options=dict(static_config=options))
    wave = yaml.safe_load(Path(prepared['runfile']).read_text())['wavelength']
    assert wave['wave_domain'] == [960.0, 2400.0]
    options['wavelength']['wave_domain'] = [2400.0, 960.0]
    with pytest.raises(ValueError, match='domain'):
        runner.prepare(path, roots, 'static_wave',
                       stage_options=dict(static_config=options))
    del options['wavelength']['wave_domain']
    assert wave['fixes']['C']['excluded'] == [1, 3]
    # the combined extractions of extract_lamps are the default pair
    for fiber in ('AB', 'C'):
        for stem in ('abcdec', 'fghija'):
            (night / '{0}_pp_q2dsff_{1}.fits'.format(stem, fiber)).touch()
    runner.lamp_outputs_file(path).write_text(json.dumps(dict(steps=[
        dict(key='HC_COMBINED', files=['raw_5_pp.fits'], success=True,
             outputs=[str(night / 'abcdec_pp_q2dsff_AB.fits')]),
        dict(key='FP_COMBINED', files=['raw_4_pp.fits'], success=True,
             outputs=[str(night / 'fghija_pp_q2dsff_AB.fits')])])))
    prepared = runner.prepare(path, roots, 'static_wave')
    document = yaml.safe_load(Path(prepared['runfile']).read_text())
    assert document['files']['raw_hc_file'] == 'abcdec.fits'
    assert document['files']['raw_fp_file'] == 'fghija.fits'
    candidates = prepared['static_config']['candidates']
    assert candidates['raw_hc_file'][0] == 'abcdec.fits'
    assert candidates['combined'] == {'abcdec.fits': 1, 'fghija.fits': 1}
    invalid = [dict(files=dict(raw_hc_file='raw_0.fits')),
               dict(wavelength=dict(fibers=['A'])),
               dict(wavelength=dict(wave_fiber='C', fibers=['AB'])),
               dict(wavelength=dict(coarse=dict(unknown=1))),
               dict(wavelength=dict(coarse=dict(n_probes=2.5))),
               dict(wavelength=dict(coarse=dict(cavity_mm=[25, 24]))),
               dict(wavelength=dict(fixes=dict(AB=dict(forced_m={'x': 1})))),
               dict(wavelength=dict(fixes=dict(A=dict()))),
               dict(wavelength=dict(other=1))]
    for options in invalid:
        with pytest.raises(ValueError, match='Static wavelength'):
            runner.prepare(path, roots, 'static_wave',
                           stage_options=dict(static_config=options))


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


def test_launch_records_failure_from_progress(tmp_path: Path,
                                              monkeypatch: Any) -> None:
    """A run exiting 0 whose progress ended failed is recorded as failed.

    apero_processing exits with 0 when it fails; only its progress says so.

    :param tmp_path: Pytest temporary path.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    import json
    import time
    progress_file = tmp_path / 'stage.jsonl'
    old = dict(event='run_end', time=time.time() - 100, status='failed')
    progress_file.write_text(json.dumps(old) + '\n')
    recorded = []
    monkeypatch.setattr(runner, 'record_attempt',
                        lambda path, roots, stage, status, returncode=None:
                        recorded.append((status, returncode)))

    class Jobs:
        """Fake job manager writing progress before calling on_done."""

        def __init__(self, status: str) -> None:
            self.status = status

        def start(self, *args: Any, on_done: Any = None, **kwargs: Any
                  ) -> dict:
            with progress_file.open('a') as handle:
                handle.write(json.dumps(dict(event='run_end',
                                             time=time.time(),
                                             status=self.status)) + '\n')
            on_done(0)
            return dict(started=False)

    prepared = dict(stage='preprocess', command=['x'],
                    runfile=str(tmp_path / 'runs' / 'run.yaml'),
                    environment={}, progress_file=str(progress_file))
    runner.launch(Jobs('failed'), prepared, tmp_path, [tmp_path])
    runner.launch(Jobs('complete'), prepared, tmp_path, [tmp_path])
    assert recorded == [('failed', 0), ('finished', 0)]
    # an older failed run does not count against a new one without progress
    progress_file.write_text(json.dumps(old) + '\n')
    assert not runner._progress_failed(str(progress_file), time.time())


def test_stage_parameters_reach_profile_scaffold_and_runfile(
        guided: tuple, monkeypatch: Any) -> None:
    """Tuned constants are used by the next run and kept for the instrument.

    Only the chosen recipe steps run; a reset puts the profile back; a step
    that ran before its constants changed is reported stale.

    :param guided: Approved isolated workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    from apero.dev import core as dev_core
    from apero.tools.module.new_install import stage_parameters

    path, raw, roots = guided
    monkeypatch.setattr(dev_core, '_copy_assets', lambda target: None)
    manifest = workspace.load_manifest(path, roots)
    for stage in ('detector_static', 'preprocess'):
        manifest = controller.transition(
            path, roots, manifest['revision'], stage, 'completed',
            dict(evidence=stage))
    steps = runner.processing_steps(manifest, 'ref_pre_wave')
    keys = [step['key'] for step in steps]
    assert keys[:3] == ['DARKREF', 'BADREF', 'LOCREF']
    groups = stage_parameters.review(manifest, steps)['groups']
    assert groups[0]['group'] == 'CAL.DARK'
    loc = next(group for group in groups if group['group'] == 'CAL.LOC')
    assert loc['steps'] == ['LOCREF'] and loc['title'].startswith(
        'Calibration')
    row = next(item for item in loc['rows'] if item['dtype'] == 'int'
               and type(item['default']) is int)
    name, default = row['name'], row['default']
    # invalid values and names are refused
    for values in ({name: 'text'}, {'CAL.LOC.NOT_A_CONSTANT': 1}):
        with pytest.raises(ValueError):
            runner.save_stage_parameters(path, roots, 'ref_pre_wave', values)
    with pytest.raises(ValueError):
        runner.prepare(path, roots, 'ref_pre_wave', [],
                       dict(run_keys=['NOT_A_STEP']))
    prepared = runner.prepare(path, roots, 'ref_pre_wave', [], dict(
        parameters={name: default + 1}, run_keys=['LOCREF']))
    document = yaml.safe_load(Path(prepared['runfile']).read_text())
    assert [key for key, value in document['RUN_RECIPES'].items()
            if value] == ['LOCREF']
    assert prepared['run_keys'] == ['LOCREF']
    assert prepared['parameters'] == {name: default + 1}
    config_file = Path(prepared['profile']['config']) / 'user_config.yaml'
    config = yaml.safe_load(config_file.read_text())
    parts = name.split('.')
    assert config[parts[0]][parts[1]][parts[2]] == default + 1
    manifest = workspace.load_manifest(path, roots)
    scaffold_file = (Path(manifest['outputs']['scaffold']['directory']) /
                     'constants.py')

    def scaffold_values() -> list:
        """Values set for the tuned constant in the scaffold constants.py.

        :return: Literal values of its CDict.set calls, in file order.
        """
        import ast
        values = []
        for node in ast.walk(ast.parse(scaffold_file.read_text())):
            if (isinstance(node, ast.Call) and getattr(node.func, 'attr', '')
                    == 'set' and node.args and
                    isinstance(node.args[0], ast.Constant) and
                    node.args[0].value == parts[-1]):
                for keyword in node.keywords:
                    if keyword.arg == 'value':
                        values.append(ast.literal_eval(keyword.value))
        return values

    assert scaffold_values()[-1] == default + 1
    # the run finished: the step is complete until its constants change
    runner.record_attempt(path, roots, 'ref_pre_wave', 'running')
    runner.record_attempt(path, roots, 'ref_pre_wave', 'finished', 0)
    states = {step['key']: step['status'] for step in
              runner.processing_step_states(
                  workspace.load_manifest(path, roots), 'ref_pre_wave')}
    assert states['LOCREF'] == 'complete' and states['DARKREF'] == 'pending'
    runner.save_stage_parameters(path, roots, 'ref_pre_wave',
                                 {name: default + 2})
    states = {step['key']: step['status'] for step in
              runner.processing_step_states(
                  workspace.load_manifest(path, roots), 'ref_pre_wave')}
    assert states['LOCREF'] == 'stale'
    # back to the default: nothing saved, the profile value is restored
    saved = runner.save_stage_parameters(path, roots, 'ref_pre_wave',
                                         {name: default})
    assert saved == {}
    profile.ensure_profile(path, roots)
    config = yaml.safe_load(config_file.read_text())
    assert parts[-1] not in config.get(parts[0], {}).get(parts[1], {})
    assert scaffold_values()[-1] == default


def test_preprocess_runs_chosen_files(guided: tuple, monkeypatch: Any) -> None:
    """Preprocessing runs one raw file, the files not done yet, or all.

    One file uses apero_processing's --filename; several (not all) skip the
    files a previous run made; a file made by the running attempt is
    complete and the others are queued until it ends.

    :param guided: Approved isolated workspace.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    from apero.dev import core as dev_core

    path, raw, roots = guided
    monkeypatch.setattr(dev_core, '_copy_assets', lambda target: None)
    manifest = workspace.load_manifest(path, roots)
    controller.transition(path, roots, manifest['revision'],
                          'detector_static', 'completed',
                          dict(evidence='detector'))
    files = runner.preprocess_files(workspace.load_manifest(path, roots))
    assert files == ['raw_{0}.fits'.format(index) for index in range(6)]

    def runfile_skip(prepared: dict) -> bool:
        document = yaml.safe_load(Path(prepared['runfile']).read_text())
        return document['SKIP_RECIPES']['PP_EVERY']

    for chosen in (['missing.fits'], [], 'raw_1.fits'):
        with pytest.raises(ValueError):
            runner.prepare(path, roots, 'preprocess', [],
                           dict(files=chosen))
    every = runner.prepare(path, roots, 'preprocess', [],
                           dict(files=list(files)))
    assert every['files'] is None and not runfile_skip(every)
    assert not any(item.startswith('--filename') for item in every['command'])
    several = runner.prepare(path, roots, 'preprocess', [],
                             dict(files=['raw_3.fits', 'raw_2.fits']))
    assert several['files'] == ['raw_2.fits', 'raw_3.fits']
    assert runfile_skip(several)
    one = runner.prepare(path, roots, 'preprocess', [],
                         dict(files=['raw_1.fits']))
    assert one['files'] == ['raw_1.fits'] and not runfile_skip(one)
    assert one['command'][-1] == '--filename=raw_1'

    data_root = Path(one['profile']['data'])
    runner.record_attempt(path, roots, 'preprocess', 'running')
    output = data_root / 'tmp' / raw.name / 'raw_1_pp.fits'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(b'')
    states = {step['file']: step for step in runner.preprocess_file_states(
        workspace.load_manifest(path, roots), data_root)}
    assert states['raw_1.fits']['status'] == 'complete'
    assert states['raw_1.fits']['kind'] == 'DARK_FLAT'
    # the other files are not in this attempt
    assert states['raw_0.fits']['status'] == 'pending'
    runner.record_attempt(path, roots, 'preprocess', 'finished', 0)
    states = {step['file']: step['status'] for step in
              runner.preprocess_file_states(
                  workspace.load_manifest(path, roots), data_root)}
    assert states['raw_1.fits'] == 'complete'
    assert states['raw_2.fits'] == 'pending'


def test_preprocess_file_log_finds_the_newest_run(tmp_path: Path) -> None:
    """Find the newest recipe log whose arguments name the raw file.

    :param tmp_path: Temporary profile data directory.
    :return: None.
    """
    night = tmp_path / 'log' / 'processing' / 'group' / '2020-08-31'
    night.mkdir(parents=True)
    paths = []
    for number, name in enumerate(('a.fits', 'a.fits', 'ab.fits')):
        path = night / 'run{0}.log'.format(number)
        path.write_text('header\n2026|**|PP[00001]|  --FILES[0]: '
                        '[DRS_RAW] {0}\nbody\n'.format(name),
                        encoding='utf-8')
        os.utime(path, (100 + number, 100 + number))
        paths.append(path)
    assert runner.preprocess_file_log(tmp_path, 'a.fits') == paths[1]
    assert runner.preprocess_file_log(tmp_path, 'ab.fits') == paths[2]
    assert runner.preprocess_file_log(tmp_path, 'b.fits') is None

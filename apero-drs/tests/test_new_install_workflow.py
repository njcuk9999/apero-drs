#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for guided instrument-onboarding workflow stages."""

from pathlib import Path
from typing import Any

import pytest
from astropy.io import fits

from apero.tools.module.new_install import controller
from apero.tools.module.new_install import discovery
from apero.tools.module.new_install import execution
from apero.tools.module.new_install import scaffold
from apero.tools.module.new_install import snapshot
from apero.tools.module.new_install import workflow
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_workflow'

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
@pytest.fixture
def guided(tmp_path: Path, spirou_params: Any) -> tuple:
    """Create an isolated workspace and retain its protected raw root.

    :param tmp_path: Isolated temporary directory.
    :param spirou_params: Profile-free APERO parameters.
    :return: Workspace, raw root and protected roots.
    """
    assert spirou_params is not None
    raw = tmp_path / 'raw'
    raw.mkdir()
    protected = tmp_path / 'protected'
    protected.mkdir()
    path = tmp_path / 'workspace'
    roots = [str(raw), str(protected)]
    controller.initialize(path, roots, str(raw), 'TEST', 'SPIROU')
    return path, raw, roots


def test_stage_plan_is_plain_and_deterministic(guided: tuple) -> None:
    """Describe stages without changing or executing the workspace.

    :param guided: Isolated workspace fixture.
    :return: None.
    """
    path, raw, roots = guided
    manifest = workspace.load_manifest(path, roots)
    before = manifest.copy()
    plan = workflow.stage_plan(manifest, 'static_wave')
    assert plan['stage'] == 'static_wave'
    assert plan['instrument'] == 'TEST'
    assert plan['base_instrument'] == 'SPIROU'
    assert 'per-fiber wavelength solution' in plan['evidence']
    assert workspace.load_manifest(path, roots) == before


def test_raw_snapshot_revalidation(guided: tuple) -> None:
    """Persist and revalidate exact reviewed raw observations.

    :param guided: Isolated workspace fixture.
    :return: None.
    """
    path, raw, roots = guided
    image = fits.PrimaryHDU()
    image.header['OBJECT'] = 'TARGET'
    image.header['DPRTYPE'] = 'HCONE_HCONE'
    image.writeto(raw / 'lamp.fits')

    result = workflow.raw_review(path, roots, ['OBJECT', 'DPRTYPE'])
    manifest = workspace.load_manifest(path, roots)
    assert 'raw' not in manifest['steps']
    assert result['snapshot']['cards'] == ['OBJECT', 'DPRTYPE']
    with pytest.raises(ValueError, match='required inputs'):
        workflow.complete_raw(path, roots, result['revision'], dict(
            approved=True,
            classifications={'lamp.fits': 'HCONE_HCONE'}))

    revalidated = workflow.revalidate_raw(path, roots)
    assert revalidated['equal']

    image = fits.PrimaryHDU()
    image.header['OBJECT'] = 'CHANGED'
    image.header['DPRTYPE'] = 'HCONE_HCONE'
    image.writeto(raw / 'lamp.fits', overwrite=True)
    revalidated = workflow.revalidate_raw(path, roots)
    assert not revalidated['equal']
    with pytest.raises(ValueError, match='changed'):
        workflow.complete_raw(path, roots, result['revision'], dict(
            approved=True,
            classifications={'lamp.fits': 'HCONE_HCONE'}))


def _classify_required_raw(path: Path, roots: list) -> dict:
    """Create and classify one reviewed file for every required raw type.

    :param path: Isolated onboarding workspace.
    :param roots: Protected roots for the workspace.
    :return: Persisted raw-review result with the current revision.
    """
    manifest = workspace.load_manifest(path, roots)
    raw = Path(manifest['inputs']['raw_root'])
    dprtypes = ['DARK_DARK_INT', 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT',
                'FP_FP', 'HCONE_HCONE']
    for index, dprtype in enumerate(dprtypes):
        image = fits.PrimaryHDU()
        image.header['OBJECT'] = dprtype
        image.header['DPRTYPE'] = dprtype
        image.writeto(raw / ('raw_{0}.fits'.format(index)))
    result = workflow.raw_review(path, roots, ['OBJECT', 'DPRTYPE'])
    classifications = {'raw_{0}.fits'.format(index): dprtype
                       for index, dprtype in enumerate(dprtypes)}
    completed = workflow.complete_raw(path, roots, result['revision'], dict(
        approved=True, classifications=classifications))
    return dict(result=result, completed=completed,
                revision=completed['revision'])


def test_scaffold_copies_base_instrument(guided: tuple) -> None:
    """Copy real base-instrument files into the isolated workspace only.

    :param guided: Isolated workspace fixture.
    :return: None.
    """
    path, raw, roots = guided
    checkout = Path(__file__).resolve().parents[2]
    _classify_required_raw(path, roots)
    result = scaffold.scaffold_instrument(path, roots, 'TEST', 'SPIROU',
                                          str(checkout))
    target = Path(result['directory'])
    assert target.is_dir()
    for filename in scaffold.INSTRUMENT_FILES:
        assert (target / filename).is_file()
    assert (target / 'ONBOARDING.md').is_file()
    manifest = workspace.load_manifest(path, roots)
    assert manifest['outputs']['scaffold']['instrument'] == 'TEST'


def test_scaffold_rejects_external_destination(guided: tuple,
                                               tmp_path: Path) -> None:
    """Reject a scaffold directory redirected outside the workspace.

    :param guided: Isolated workspace fixture.
    :param tmp_path: Temporary test directory.
    :return: None.
    """
    path, raw, roots = guided
    outside = tmp_path / 'outside'
    outside.mkdir()
    (path / 'instruments').symlink_to(outside, target_is_directory=True)
    checkout = Path(__file__).resolve().parents[2]
    with pytest.raises(ValueError, match='inside workspace'):
        scaffold.scaffold_instrument(path, roots, 'TEST', 'SPIROU',
                                     str(checkout))
    assert not list(outside.iterdir())


@pytest.mark.parametrize('instrument', ['..', '../outside', '/tmp/outside'])
def test_scaffold_rejects_instrument_paths(guided: tuple,
                                           instrument: str) -> None:
    """Reject instrument names that could redirect scaffold writes.

    :param guided: Isolated workspace fixture.
    :param instrument: Invalid instrument path.
    :return: None.
    """
    path, raw, roots = guided
    checkout = Path(__file__).resolve().parents[2]
    with pytest.raises(ValueError, match='Invalid instrument name'):
        scaffold.scaffold_instrument(path, roots, instrument, 'SPIROU',
                                     str(checkout))


def test_prepare_scaffold_updates_revision_and_stage(guided: tuple) -> None:
    """Complete scaffolding after copying and use the new manifest revision.

    :param guided: Isolated workspace fixture.
    :return: None.
    """
    path, raw, roots = guided
    checkout = Path(__file__).resolve().parents[2]
    classified = _classify_required_raw(path, roots)
    revision = classified['revision']
    prepared = workflow.prepare_stage(
        path, roots, 'scaffold', dict(checkout=str(checkout)))
    assert prepared['revision'] == revision + 2
    manifest = workspace.load_manifest(path, roots)
    assert manifest['steps']['scaffold']['status'] == 'completed'
    assert manifest['outputs']['scaffold']['instrument'] == 'TEST'


def test_configuration_discovery_requires_explicit_review(guided: tuple
                                                           ) -> None:
    """Inventory source-only configuration and require review evidence.

    :param guided: Isolated workspace fixture.
    :return: None.
    """
    path, raw, roots = guided
    checkout = Path(__file__).resolve().parents[2]
    _classify_required_raw(path, roots)
    scaffolded = workflow.prepare_stage(
        path, roots, 'scaffold', dict(checkout=str(checkout)))
    prepared = workflow.prepare_stage(
        path, roots, 'configuration', dict(checkout=str(checkout)))
    assert prepared['result']['instrument'] == 'TEST'
    assert prepared['result']['recipes']
    sequences = prepared['result']['sequences']
    assert sequences['ref_seq'] or sequences['calib_seq']
    assert 'configuration' not in workspace.load_manifest(path, roots)['steps']
    with pytest.raises(ValueError, match='review'):
        workflow.complete_configuration(path, roots, prepared['revision'],
                                        dict(approved=True, reviewed=['files']))
    reviewed = ['constants', 'keywords', 'files', 'sequences', 'recipes']
    completed = workflow.complete_configuration(
        path, roots, prepared['revision'],
        dict(approved=True, reviewed=reviewed))
    assert completed['steps']['configuration']['status'] == 'completed'


def test_discovery_avoids_importing_isolated_code(guided: tuple,
                                                 monkeypatch: Any) -> None:
    """Read scaffold source directly instead of importing instrument code.

    :param guided: Isolated workspace fixture.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, raw, roots = guided
    checkout = Path(__file__).resolve().parents[2]
    _classify_required_raw(path, roots)
    workflow.prepare_stage(path, roots, 'scaffold',
                           dict(checkout=str(checkout)))

    def deny(*args: Any, **kwargs: Any) -> None:
        """Reject any attempted source-module import.

        :param args: Positional import arguments.
        :param kwargs: Keyword import arguments.
        :return: None.
        :raises AssertionError: Always.
        """
        raise AssertionError('source discovery must not import code')

    monkeypatch.setattr('importlib.import_module', deny)
    result = discovery.discover(path, roots, str(checkout))
    assert result['instrument'] == 'TEST'


def test_execution_plans_follow_sequence_metadata(guided: tuple) -> None:
    """Build detector, preprocessing and classified sequence run plans.

    :param guided: Isolated workspace fixture.
    :return: None.
    """
    path, raw, roots = guided
    checkout = Path(__file__).resolve().parents[2]
    _classify_required_raw(path, roots)
    workflow.prepare_stage(path, roots, 'scaffold',
                           dict(checkout=str(checkout)))
    discovery_result = workflow.prepare_stage(
        path, roots, 'configuration', dict(checkout=str(checkout)))
    manifest = workspace.load_manifest(path, roots)

    detector = execution.plan(manifest, 'detector_static')
    assert detector['recipes'][0]['recipe'] == 'apero_static_spirou'
    assert detector['stream_progress'] and detector['stream_plots']

    wave = execution.plan(manifest, 'static_wave')
    assert wave['recipes'][0]['recipe'] == 'apero_static_spirou'
    assert wave['recipes'][0]['keywords'] == dict(mode='wavelength')

    ref = execution.plan(manifest, 'ref_pre_wave')
    assert ref['recipes'][0]['recipe'] == 'apero_dark_ref'
    assert all(item['phase'] == 'pre_wave' for item in ref['recipes'])
    assert any(item['optional'] for item in ref['recipes'])

    post = execution.plan(manifest, 'ref_post_wave')
    assert [item['recipe'] for item in post['recipes']] == [
        'apero_wave_ref', 'apero_thermal']

    with pytest.raises(ValueError, match='outputs'):
        execution.complete(path, roots, discovery_result['revision'],
                           'detector_static', dict(approved=True))


def test_prepare_requires_evidence_for_real_calibration(guided: tuple) -> None:
    """Do not pretend nominal calibration stages ran without evidence.

    :param guided: Isolated workspace fixture.
    :return: None.
    """
    path, raw, roots = guided
    with pytest.raises(ValueError, match='not ready'):
        workflow.prepare_stage(path, roots, 'detector_static', dict())


def test_review_descriptions_are_plain_text() -> None:
    """Show recipe, sequence and file descriptions as readable text.

    :return: None.
    """
    root = Path(__file__).resolve().parents[2]
    source = (root / 'apero-drs' / 'apero' / 'instruments' / 'spirou' /
              'recipe_definitions.py').read_text(encoding='utf-8')
    recipes = {row['shortname']: row for row in
               discovery._recipe_rows(source, root, 'SPIROU')}
    # help text entries need the instrument tables: the page heading is used
    assert recipes['BAD']['description'] == 'Bad pixel calibration'
    assert not any(row['description'].startswith('#')
                   for row in recipes.values())
    edited = source + "\napero_badpix.description = 'Edited'\n"
    rows = {row['shortname']: row for row in
            discovery._recipe_rows(edited, root, 'SPIROU')}
    assert rows['BAD']['description'] == 'Edited'
    sequences = {row['name']: row for row in
                 discovery._sequence_rows(source, root, 'SPIROU')}
    assert not any(row['description'].startswith('!!!')
                   for row in sequences.values())
    files = dict(constructions=[dict(
        variable='raw_test', line=1, positional=["'RAW_TEST'"],
        keywords=[dict(name='hkeys', value="dict(KW_DPRTYPE='TEST')"),
                  dict(name='description',
                       value="'Raw test, '\n            'second part'")])])
    rows = discovery._raw_file_rows(files, '', set())
    assert rows[0]['description'] == 'Raw test, second part'


def test_snapshot_rejects_unknown_card_context() -> None:
    """Reject snapshots that lack exact review cards.

    :return: None.
    """
    with pytest.raises(ValueError):
        snapshot.create_raw_snapshot('/tmp', [], 10, 2, 2880)

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================

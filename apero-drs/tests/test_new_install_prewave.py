#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for pre-wave reference and night calibration onboarding."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from astropy.io import fits

from apero.tools.module.new_install import controller
from apero.tools.module.new_install import profile
from apero.tools.module.new_install import runner
from apero.tools.module.new_install import workflow
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_prewave'
INSTRUMENTS = ('SPIROU', 'NIRPS_HA', 'NIRPS_HE')

# =============================================================================
# Define functions
# =============================================================================
def _workspace(tmp_path: Path, instrument: str, spirou_params: Any) -> tuple:
    """Create and approve a workspace through isolated configuration discovery.

    :param tmp_path: Isolated temporary directory.
    :param instrument: APERO base instrument name.
    :param spirou_params: Profile-free APERO development parameters.
    :return: Workspace path and protected roots.
    """
    assert spirou_params is not None
    raw = tmp_path / 'raw'
    protected = tmp_path / 'protected'
    path = tmp_path / 'workspace'
    raw.mkdir()
    protected.mkdir()
    roots = [str(raw), str(protected)]
    controller.initialize(path, roots, str(raw), 'TEST_' + instrument,
                          instrument)
    dark_type = 'DARK_DARK_INT' if instrument == 'SPIROU' else 'DARK_DARK'
    dprtypes = [dark_type, 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT',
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
    manifest = workflow.complete_configuration(
        path, roots, discovered['revision'],
        dict(approved=True, reviewed=reviewed))
    for stage in ('detector_static', 'preprocess'):
        manifest = controller.transition(
            path, roots, manifest['revision'], stage, 'completed',
            dict(evidence=stage))
    return path, roots


@pytest.mark.parametrize('instrument', INSTRUMENTS)
def test_reference_and_night_runfiles_follow_sequences(
        tmp_path: Path, instrument: str, spirou_params: Any,
        monkeypatch: Any) -> None:
    """Generate exact pre-wave reference and night run keys per instrument.

    :param tmp_path: Isolated temporary directory.
    :param instrument: APERO base instrument.
    :param spirou_params: Profile-free APERO development parameters.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path, roots = _workspace(tmp_path, instrument, spirou_params)
    profile_result = dict(name='profile', instrument=instrument,
                          config=str(path / 'profile'), data=str(path / 'data'),
                          raw=workspace.load_manifest(path, roots)['inputs'][
                              'raw_root'], files=[])
    monkeypatch.setattr(profile, 'ensure_profile', lambda *args: profile_result)

    optional = ['THERM_REFI', 'LEAKREF'] if instrument == 'SPIROU' else [
        'LEAKREF']
    reference = runner.prepare(path, roots, 'ref_pre_wave', optional)
    ref_run = yaml.safe_load(Path(reference['runfile']).read_text())
    ref_keys = [key for key, value in ref_run['RUN_RECIPES'].items() if value]
    assert ref_keys[:6] == ['DARKREF', 'BADREF', 'LOCREF', 'SHAPEREF',
                            'SHAPELREF', 'FLATREF']
    assert 'LEAKREF' in ref_keys
    assert ('THERM_REFI' in ref_keys) is (instrument == 'SPIROU')
    runner.prepare(path, roots, 'ref_pre_wave', optional)
    repeated = workspace.load_manifest(path, roots)
    history = repeated['outputs']['attempts']['ref_pre_wave']['history']
    assert [item['attempt_id'] for item in history] == ['1', '2']

    manifest = workspace.load_manifest(path, roots)
    controller.transition(path, roots, manifest['revision'], 'ref_pre_wave',
                          'completed', dict(evidence='reference'))
    night = runner.prepare(path, roots, 'night_pre_wave',
                           ['THERM_I'] if instrument == 'SPIROU' else [])
    night_run = yaml.safe_load(Path(night['runfile']).read_text())
    night_keys = [key for key, value in night_run['RUN_RECIPES'].items()
                  if value]
    assert night_keys[:4] == ['BAD', 'LOC', 'SHAPE', 'FF']
    assert ('THERM_I' in night_keys) is (instrument == 'SPIROU')
    assert night_run['IDS'] == ['calib_seq']


def test_attempt_history_survives_rerun(tmp_path: Path,
                                        spirou_params: Any) -> None:
    """Retain prepared, running and failed evidence across reruns.

    :param tmp_path: Isolated temporary directory.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    raw = tmp_path / 'raw'
    path = tmp_path / 'workspace'
    raw.mkdir()
    roots = [str(raw)]
    controller.initialize(path, roots, str(raw), 'TEST', 'SPIROU')
    manifest = workspace.load_manifest(path, roots)
    outputs = dict(manifest['outputs'])
    attempts = dict(outputs.get('attempts') or dict())
    attempts['detector_static'] = dict(history=[])
    history = [dict(status='prepared', attempt_id='1', prepared=dict(),
                    started=None, finished=None, returncode=None)]
    attempts['detector_static'] = dict(attempts['detector_static'],
                                       status='prepared', attempt_id='1',
                                       history=history, prepared=dict())
    outputs['attempts'] = attempts
    workspace.update_manifest(path, roots, manifest['revision'],
                              dict(outputs=outputs))
    runner.record_attempt(path, roots, 'detector_static', 'running')
    first = runner.record_attempt(path, roots, 'detector_static', 'failed', 7)
    assert first['history'][-1]['status'] == 'failed'
    assert first['history'][-1]['returncode'] == 7


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================

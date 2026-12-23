#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests of the combined lamp extraction driver (extract_lamps stage)."""
import json
import types
from pathlib import Path
from typing import Any

from aperocore.gui import progress_tree
from apero.tools.module.new_install import lamp_extract
from apero.utils import drs_startup


def _fake_modules(calls: list, red: Path, fail: str = '') -> Any:
    """Stand-ins for the apero_extract recipe and the recipe definitions.

    :param calls: Receives the keyword arguments of each recipe call.
    :param red: Reduced-data directory the fake recipe writes into.
    :param fail: Key whose call fails ('' none).
    :return: Replacement for importlib.import_module.
    """
    import numpy as np
    from astropy.io import fits
    from aperocore import progress

    def main(**kwargs: Any) -> dict:
        calls.append(dict(kwargs, item=drs_startup.PROGRESS_RUN_ITEM))
        # a recipe step inside the run item
        progress.start('Extract spectra')
        progress.end()
        stem = 'comb{0}'.format(len(calls))
        success = not (fail and fail in kwargs['files'][0])
        if success:
            folder = red / kwargs['obs_dir']
            folder.mkdir(parents=True, exist_ok=True)
            for fiber in ('AB', 'C'):
                fits.writeto(folder / '{0}_pp_q2dsff_{1}.fits'.format(
                    stem, fiber), np.arange(48.0).reshape(4, 12))
        # (the recipe returned by main() has no output files)
        return dict(success=success, recipe=types.SimpleNamespace(),
                    params={'PATH.RED': str(red)})

    modules = {'apero.recipes.spirou.apero_extract_spirou':
               types.SimpleNamespace(main=main),
               'apero.instruments.spirou.recipe_definitions':
               types.SimpleNamespace(ref_fiber='AB')}
    return lambda name: modules[name]


def _spec(tmp_path: Path) -> Path:
    """Write a two-step specification.

    :param tmp_path: Temporary directory.
    :return: Specification path.
    """
    spec = tmp_path / 'spec.json'
    spec.write_text(json.dumps(dict(
        instrument='SPIROU', obs_dir='night', red=str(tmp_path / 'red'),
        arguments=dict(quicklook=True),
        outputs=str(tmp_path / 'outputs.json'),
        steps=[dict(key='HC_COMBINED', files=['hc1_pp.fits', 'hc2_pp.fits']),
               dict(key='FP_COMBINED', files=['fp1_pp.fits'])])))
    return spec


def test_lamp_extract_combines_and_records(tmp_path: Path,
                                           monkeypatch: Any) -> None:
    """Each lamp is one combined run-list item; its outputs are recorded."""
    calls = []
    red = tmp_path / 'red'
    monkeypatch.setattr(lamp_extract, '_import',
                        _fake_modules(calls, red))
    progress_file = tmp_path / 'progress.jsonl'
    monkeypatch.setenv('APERO_PROGRESS_FILE', str(progress_file))
    assert lamp_extract.main([str(_spec(tmp_path))]) == 0
    assert [call['files'] for call in calls] == [
        ['hc1_pp.fits', 'hc2_pp.fits'], ['fp1_pp.fits']]
    assert all(call['combine'] is True and call['quicklook'] is True
               and call['fiber'] == 'AB' and call['obs_dir'] == 'night'
               and call['item'] is True for call in calls)
    assert drs_startup.PROGRESS_RUN_ITEM is False
    record = json.loads((tmp_path / 'outputs.json').read_text())
    assert [[Path(name).name for name in step['outputs']]
            for step in record['steps']] == [
        ['comb1_pp_q2dsff_AB.fits', 'comb1_pp_q2dsff_C.fits'],
        ['comb2_pp_q2dsff_AB.fits', 'comb2_pp_q2dsff_C.fits']]
    # the tree apero_processing would show: Recipe / Process run list /
    #    one item per lamp with the recipe steps inside
    events = [json.loads(line) for line in
              progress_file.read_text().splitlines()]
    tree = progress_tree.from_events([], events)
    items = tree[0]['children'][0]['children']
    assert [item['name'] for item in items] == [
        'ID00000 HC_COMBINED hc1_pp.fits hc2_pp.fits',
        'ID00001 FP_COMBINED fp1_pp.fits']
    assert all(item['status'] == 'complete' for item in items)
    assert items[0]['children'][0]['name'] == 'Extract spectra'
    assert events[-1]['event'] == 'run_end'


def test_lamp_extract_stops_at_a_failure(tmp_path: Path,
                                         monkeypatch: Any) -> None:
    """A failed lamp ends the run (exit code 1), recorded as failed."""
    calls = []
    monkeypatch.setattr(lamp_extract, '_import',
                        _fake_modules(calls, tmp_path / 'red', fail='hc1'))
    monkeypatch.delenv('APERO_PROGRESS_FILE', raising=False)
    assert lamp_extract.main([str(_spec(tmp_path))]) == 1
    assert len(calls) == 1
    record = json.loads((tmp_path / 'outputs.json').read_text())
    assert [step['success'] for step in record['steps']] == [False]


def test_lamp_extract_keeps_the_other_step(tmp_path: Path,
                                           monkeypatch: Any) -> None:
    """Running one step keeps the recorded outputs of the other one."""
    calls = []
    monkeypatch.setattr(lamp_extract, '_import',
                        _fake_modules(calls, tmp_path / 'red'))
    monkeypatch.delenv('APERO_PROGRESS_FILE', raising=False)
    spec_file = _spec(tmp_path)
    assert lamp_extract.main([str(spec_file)]) == 0
    spec = json.loads(spec_file.read_text())
    spec['steps'] = spec['steps'][1:]
    spec_file.write_text(json.dumps(spec))
    assert lamp_extract.main([str(spec_file)]) == 0
    record = json.loads((tmp_path / 'outputs.json').read_text())
    assert [step['key'] for step in record['steps']] == ['HC_COMBINED',
                                                         'FP_COMBINED']
    assert all(step['outputs'] for step in record['steps'])

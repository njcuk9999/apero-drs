#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test which constants a processing stage shows and tracks."""

from apero.tools.module.new_install import docs
from apero.tools.module.new_install import inventory
from apero.tools.module.new_install import stage_parameters


def _manifest() -> dict:
    """A minimal manifest whose discovery is the default constants.

    :return: Manifest with base_instrument, outputs and steps.
    """
    records = inventory.inventory_registries(
        docs.CONSTANTS_FILE.read_text(encoding='utf-8'), 'CDict')
    discovery = dict(default_constants=records, constants=[],
                     evaluated_constants=dict())
    return dict(base_instrument='SPIROU', steps=dict(),
                outputs=dict(discovery=discovery))


def test_wave_recipes_read_single_constants() -> None:
    """Wave recipes read some constants of groups they do not own."""
    assert stage_parameters.reads('apero_wave_night_spirou', 'SPIROU',
                                  'OBJ.CCF.BLAZE_THRES')
    assert stage_parameters.reads('apero_wave_ref_spirou', 'SPIROU',
                                  'CAL.WAVE.FP.DPRLIST')
    # not the rest of those groups
    assert not stage_parameters.reads('apero_wave_ref_spirou', 'SPIROU',
                                      'OBJ.CCF.N_ORD_MAX')
    assert not stage_parameters.reads('apero_loc_spirou', 'SPIROU',
                                      'OBJ.CCF.BLAZE_THRES')
    chosen = stage_parameters.selection(['apero_flat', 'apero_wave_ref'])
    # a whole group wins over single constants of it
    assert chosen['CAL.EXT'] is None
    assert 'OBJ.CCF.BLAZE_THRES' in chosen['OBJ.CCF']


def test_review_lists_single_constants() -> None:
    """The wave stage shows the CCF constants its FP CCF reads."""
    steps = [dict(key='WAVEREF', recipe='apero_wave_ref_spirou')]
    groups = {group['group']: group for group in
              stage_parameters.review(_manifest(), steps)['groups']}
    names = {row['name'] for row in groups['OBJ.CCF']['rows']}
    assert 'OBJ.CCF.BLAZE_THRES' in names
    assert names <= set(stage_parameters.WAVE_CONSTANTS)
    assert groups['OBJ.CCF']['steps'] == ['WAVEREF']
    assert 'CAL.WAVE.NIGHT' not in groups
    # every constant listed for a recipe is declared
    declared = {row['name'] for group in groups.values()
                for row in group['rows']}
    for name in stage_parameters.WAVE_CONSTANTS:
        assert name in declared, name

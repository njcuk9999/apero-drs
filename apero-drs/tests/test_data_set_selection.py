#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for APERO compact raw-data set selection."""
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

from aperocore.base import base
from aperocore.constants import param_functions
from apero.tools.module.processing import drs_data_set
from apero.tools.module.processing import drs_precheck

# =============================================================================
# Define variables
# =============================================================================
Time = base.AstropyTime


# =============================================================================
# Define functions
# =============================================================================
def make_table(rows: List[Dict[str, Any]]):
    """Build a metadata table from compact test records."""
    return drs_data_set.make_metadata_table(rows)


def test_force_single_core_supplies_processing_directory_defaults():
    """Dataset startup must satisfy the shared processing parameter contract."""
    params = param_functions.ParamDict()
    params['INPUTS'] = param_functions.ParamDict()
    drs_data_set._force_single_core(params)
    assert params['INCLUDE_OBS_DIRS'] == 'All'
    assert params['EXCLUDE_OBS_DIRS'] == 'All'
    assert params['USE_REJECTLIST'] is True
    assert params['UPDATE_REJECT_DATABASE'] is True
    assert params['RECAL_TEMPLATE_IF_EXISTS'] is True
    params.set('INCLUDE_OBS_DIRS', ['night-a'], source='test')
    drs_data_set._force_single_core(params)
    assert params['INCLUDE_OBS_DIRS'] == ['night-a']


def test_precheck_uses_current_template_keyword():
    """Precheck must match the run-sequence process_adds signature."""
    class Sequence:
        def __init__(self):
            self.sequence = []
            self.current_tstars = None

        def process_adds(self, params, tstars, ostars, current_tstars,
                         logmsg):
            self.current_tstars = current_tstars

    sequence = Sequence()
    recipe = SimpleNamespace(recipemod=SimpleNamespace(test_seq=sequence))
    params = param_functions.ParamDict()
    params.set('RECAL_TEMPLATE_IF_EXISTS', True, source='test')
    output = drs_precheck.get_raw_seq_files(
        params, recipe, ['HOT'], ['SCI'], 'test_seq', log=False
    )
    assert output == (dict(), dict(), dict())
    assert sequence.current_tstars == []


def test_recipe_is_discovered_as_an_installable_script():
    """The dataset recipe must retain the executable packaging contract."""
    package_dir = Path(__file__).parents[1]
    recipe_path = package_dir / 'apero' / 'tools' / 'recipes' / 'dev'
    recipe_path /= 'apero_dataset.py'
    assert os.access(recipe_path, os.X_OK)
    setup_path = package_dir / 'setup.py'
    spec = importlib.util.spec_from_file_location('apero_setup', setup_path)
    setup_module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(setup_module)
    installed = [Path(script).name for script in setup_module.load_scripts()]
    assert 'apero_dataset.py' in installed


def test_selects_highest_ranked_berv_feasible_set():
    """Prefer more unique hot stars after satisfying BERV and counts."""
    rows = []
    for obsdir, bervs, hot_stars in [
        ('night-a', [0.0, 1.0], ['H1']),
        ('night-b', [10.0, 11.0], ['H1', 'H2']),
        ('night-c', [20.0, 21.0], ['H1', 'H2', 'H3']),
    ]:
        for index, berv in enumerate(bervs):
            rows.append(dict(FILENAME=f'{obsdir}-s{index}.fits',
                             OBSDIR=obsdir, MJD=59000.0 + index,
                             DPRTYPE='SCIENCE', BERV=berv,
                             TYPE='RAW_OBJECT', OBJNAME='SCI'))
        for index, hot_star in enumerate(hot_stars):
            rows.append(dict(FILENAME=f'{obsdir}-h{index}.fits',
                             OBSDIR=obsdir, MJD=59000.0,
                             DPRTYPE='SCIENCE', BERV=float(index),
                             TYPE='RAW_OBJECT', OBJNAME=hot_star))
    table = make_table(rows)
    criteria = dict(ndir=2, objnames=['SCI'], bervcov=10.0,
                    minsci=4, minhot=1, uniquehot=2)
    selected = drs_data_set.select_observation_directories(
        table, criteria, ['H1', 'H2', 'H3']
    )
    assert selected['obsdirs'] == ['night-b', 'night-c']
    assert selected['hot_stars'] == ['H1', 'H2', 'H3']
    assert selected['score'][:3] == (3, 5, 4)


def test_date_and_rejection_filters_remove_whole_nights():
    """Apply inclusive dates first and remove entire rejected nights."""
    rows = [
        dict(OBS_DIR='early', FILENAME='early.fits', KW_MID_OBS_TIME=1.0),
        dict(OBS_DIR='keep', FILENAME='keep.fits', KW_MID_OBS_TIME=10.5),
        dict(OBS_DIR='reject', FILENAME='reject.fits',
             KW_MID_OBS_TIME=10.75),
        dict(OBS_DIR='late', FILENAME='late.fits', KW_MID_OBS_TIME=12.0),
    ]
    criteria = dict(start=10.0, end=11.0)
    kept, removed = drs_data_set.filter_rows(
        object(), rows, {'reject'}, criteria
    )
    assert [row['OBS_DIR'] for row in kept] == ['keep']
    assert removed == [2, 1]

    no_dates = dict(start=None, end=None)
    all_rows, no_date_removed = drs_data_set.filter_rows(
        object(), rows, set(), no_dates
    )
    assert len(all_rows) == 4
    assert no_date_removed == [0, 0]


def test_missing_calibrations_can_use_a_nearby_night():
    """Keep the standard precheck allowance for nearby calibrations."""
    calib_times = dict(night_a=[59000.0], night_b=[])
    sci_times = dict(night_a=[59000.1], night_b=[59000.2])
    bad = drs_data_set.resolve_bad_calibration_nights(
        calib_times, sci_times, ['night_b'], max_days=1.0
    )
    assert bad == []


def test_copy_keeps_only_calibrations_and_selected_objects(tmp_path,
                                                           monkeypatch):
    """Copy calibrations, requested science, and qualifying hot stars."""
    raw_root = tmp_path / 'raw'
    rows = []
    for filename, dprtype, objname in [
        ('cal.fits', 'DARK', 'DARK'),
        ('sci.fits', 'OBJECT', 'SCI'),
        ('hot.fits', 'OBJECT', 'H1'),
        ('other.fits', 'OBJECT', 'OTHER'),
    ]:
        night_dir = raw_root / 'night-a'
        night_dir.mkdir(parents=True, exist_ok=True)
        (night_dir / filename).write_bytes(filename.encode('ascii'))
        rows.append(dict(FILENAME=filename, OBSDIR='night-a',
                         MJD=59000.0, DPRTYPE=dprtype, BERV=0.0,
                         TYPE='RAW', OBJNAME=objname))
    table = make_table(rows)
    monkeypatch.setattr(
        drs_data_set.drs_file.DrsPath,
        'get_abs_paths',
        lambda params, block, obsdir, filename: raw_root / obsdir / filename,
    )
    monkeypatch.setattr(drs_data_set, 'WLOG', lambda *args, **kwargs: None)
    params = {'PP.OBJ_DPRTYPES': ['OBJECT']}
    output = tmp_path / 'mini'
    copied = drs_data_set.copy_selected_files(
        params, table, ['night-a'], ['H1'], str(output), ['SCI']
    )
    copied_names = [Path(path).name for path in copied]
    assert copied_names == ['cal.fits', 'sci.fits', 'hot.fits']
    assert not (output / 'night-a' / 'other.fits').exists()
    assert all(not Path(path).is_symlink() for path in copied)

    links = tmp_path / 'links'
    linked = drs_data_set.copy_selected_files(
        params, table, ['night-a'], ['H1'], str(links), ['SCI'], 'symlink'
    )
    assert all(Path(path).is_symlink() for path in linked)
    assert [Path(path).name for path in linked] == copied_names


def test_report_selection_uses_unwrapped_full_rows(monkeypatch):
    """Report rows must retain MJD/BERV and never be wrapped by logging."""
    rows = [dict(FILENAME='science.fits', OBSDIR='night-a',
                 MJD=60000.12345, DPRTYPE='SCIENCE', BERV=12.34567,
                 TYPE='RAW_OBJECT', OBJNAME='SCI')]
    table = make_table(rows)
    logged = []

    def capture(params, level, message, **kwargs):
        logged.append((str(message), kwargs))

    monkeypatch.setattr(drs_data_set, 'WLOG', capture)
    params = {'LOG.HEADER': 'header'}
    criteria = dict(objnames=['SCI'])
    drs_data_set.report_selection(params, table, ['night-a'], [], criteria)
    row = [item for item in logged if 'science.fits' in item[0]][0]
    assert '60000.12345' in row[0]
    assert '12.3457' in row[0]
    assert row[1]['wrap'] is False

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the onboarding review data and its approval rules."""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits

from apero.base import base as apero_base
from apero.tools.module.new_install import review
from apero.tools.module.new_install import review_report
from apero.tools.module.static import static_wavelength

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tests.test_new_install_review'
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__


# =============================================================================
# Define functions
# =============================================================================
def _review(blocking: dict) -> dict:
    """A minimal review with the given blocking stages.

    :param blocking: dict(hard, overridable)
    :return: Review data accepted by review.validate.
    """
    return dict(summary=dict(blocking=blocking, flags=dict(error=0)),
                header=dict(generated=1.0))


def _marks(mark: str = 'ok') -> dict:
    """The same mark for every review stage.

    :param mark: ok or attention.
    :return: {stage: mark}
    """
    return {stage: mark for stage in review.REVIEW_STAGES}


def test_plot_rules_come_from_the_plot_definitions() -> None:
    """Every review stage has tagged plots, best first."""
    for stage in review.REVIEW_STAGES:
        rules = review.plot_rules(stage)
        assert rules, stage
        assert [rule['rank'] for rule in rules] == sorted(
            rule['rank'] for rule in rules)
        assert all(rule['check'] for rule in rules)
    names = [rule['name'] for rule in review.plot_rules('static_wave')]
    assert names[0] == 'SUM_STATIC_WAVE'


def test_select_plots_keeps_the_latest_copies() -> None:
    """A tagged plot shows at most its number of latest copies."""
    entries = [dict(name='SUM_STATIC_WAVE', file='{0}.png'.format(number),
                    title='fiber {0}'.format(number), time=number)
               for number in range(10)]
    entries.append(dict(name='OTHER', file='x.png', time=20))
    plots = review.select_plots('static_wave', entries)
    assert [plot['file'] for plot in plots] == [
        '{0}.png'.format(number) for number in range(2, 10)]
    assert plots[0]['check']


def test_series_keeps_the_last_iteration_of_each_fiber() -> None:
    """Iterations of one series collapse to the latest copy."""
    titles = ['Iteration 1', 'Iteration 2', 'Iteration 3',
              'Iteration 1 fiber A', 'Iteration 1 fiber C']
    entries = [dict(name='WAVE_WL_CAV', file='{0}.png'.format(number),
                    title=title, time=number,
                    step=dict(path=['Recipe', 'ID00000 WAVEREF a.fits']))
               for number, title in enumerate(titles)]
    plots = review.select_plots('ref_post_wave', entries)
    assert [plot['title'] for plot in plots] == titles[2:]
    assert {plot['run'] for plot in plots} == {'WAVEREF'}


def test_latest_run_follows_resumed_attempts() -> None:
    """Plots of older runs are left out; resumed parts are kept."""
    def attempt(number, start, resume=None, keys=None):
        prepared = dict(checkpoint=dict(resume=resume))
        if keys:
            prepared['run_keys'] = keys
        return dict(attempt_id=str(number), started=start,
                    finished=start + 10, status='finished',
                    prepared=prepared)
    history = [attempt(1, 100), attempt(2, 200), attempt(3, 300, '2/ref'),
               attempt(4, 400, '3/other')]
    manifest = dict(outputs=dict(attempts=dict(static_wave=dict(
        history=history))))
    entries = [dict(name='X', time=when) for when in (105, 205, 305, 405)]
    kept = review.latest_run_entries(manifest, 'static_wave', entries)
    assert [entry['time'] for entry in kept] == [205, 305, 405]
    history = [attempt(1, 100, keys=['HC', 'FP']), attempt(2, 200,
                                                           keys=['FP'])]
    manifest['outputs']['attempts']['extract_lamps'] = dict(history=history)
    entries = [dict(name='X', time=when) for when in (105, 205)]
    kept = review.latest_run_entries(manifest, 'extract_lamps', entries)
    assert [entry['time'] for entry in kept] == [105, 205]


def test_log_qc_reads_the_latest_run(tmp_path: Path) -> None:
    """QC rows of a step come from its run window (duplicates once)."""
    path = review.database_file(tmp_path)
    path.parent.mkdir(parents=True)
    connection = sqlite3.connect(path)
    connection.execute('CREATE TABLE log (SHORTNAME TEXT, UNIXTIME REAL, '
                       'LEVELCRIT TEXT, QC_NAMES TEXT, QC_VALUES TEXT, '
                       'QC_LOGIC TEXT, QC_PASS TEXT)')
    rows = [('LOCREF', 5.0, 'num=0 ', 'rms||nbo||', '0.5||49||',
             'rms > 1||nbo < 49||', '1||0||'),
            ('LOCREF', 5.0, 'num=0 ', 'rms||nbo||', '0.5||49||',
             'rms > 1||nbo < 49||', '1||0||'),
            # an older run (outside the window)
            ('LOCREF', 1.0, 'num=0 ', 'rms||', '9||', 'rms > 1||', '0||'),
            ('LOCREF', 5.0, None, None, None, None, None)]
    connection.executemany('INSERT INTO log VALUES (?, ?, ?, ?, ?, ?, ?)',
                           rows)
    connection.commit()
    connection.close()
    found = review.log_qc(tmp_path, [dict(key='LOCREF', started=4.0,
                                          finished=6.0)])
    assert found['LOCREF'] == [
        dict(level='num=0', name='rms', value=0.5, logic='rms > 1',
             passed=True),
        dict(level='num=0', name='nbo', value=49, logic='nbo < 49',
             passed=False)]


def test_product_values_read_qc_cards_and_numbers(tmp_path: Path) -> None:
    """Product headers give QC cards and the stage's key values."""
    header = fits.Header()
    header['QCC001N'] = 'XRES'
    header['QCC001V'] = 0.2
    header['QCC001L'] = 'XRES > 0.1'
    header['QCC001P'] = 0
    header['BHOT'] = (0.03, 'Frac of hot px [%]')
    path = tmp_path / 'red' / 'a_pp_badpixel.fits'
    path.parent.mkdir()
    fits.PrimaryHDU(header=header).writeto(path)
    outside = tmp_path.parent / 'outside_badpixel.fits'
    values = review.product_values(tmp_path.resolve(), 'ref_pre_wave',
                                   [str(path), str(outside), 'x.txt'])
    assert values['qc'] == [dict(name='XRES', value=0.2, logic='XRES > 0.1',
                                 passed=False, file=path.name)]
    assert values['numbers'] == [dict(file=path.name, key='BHOT',
                                      label='Frac of hot px [%]',
                                      value=0.03)]


def test_static_wave_flags_missing_orders_and_copied_fibers() -> None:
    """Static wavelength QC cards warn about unsolved orders."""
    qc = [dict(file='static_wave_ref_C.fits', name='ORDERS SOLVED',
               value=45),
          dict(file='static_wave_ref_C.fits', name='ORDERS TOTAL', value=49),
          dict(file='static_wave_ref_C.fits', name='SOLUTION FIBER',
               value='C'),
          dict(file='static_wave_ref_B.fits', name='SOLUTION FIBER',
               value='AB')]
    flags = review._static_wave_flags(qc)
    assert [flag['code'] for flag in flags] == ['fiber_copied',
                                                'orders_missing']


def test_solution_qc_is_informational() -> None:
    """The static solution statistics never fail."""
    values = dict(norders=49, summary=dict(n_orders=47, n_lines=2000,
                                           rms=80.5, median=1.0))
    names, qc_values, logic, passed = static_wavelength.solution_qc(values,
                                                                    'AB')
    assert names[:3] == ['ORDERS SOLVED', 'ORDERS TOTAL', 'HC LINES']
    assert qc_values[:3] == [47, 49, 2000]
    assert set(logic) == {'None'} and set(passed) == {1}
    assert np.isclose(qc_values[3], 80.5)


def test_validate_requires_every_mark_and_notes() -> None:
    """Every stage needs a mark; attention needs a note."""
    data = _review(dict(hard=[], overridable=[]))
    marks = _marks()
    marks.pop('static_wave')
    with pytest.raises(ValueError, match='Mark every stage'):
        review.validate(data, dict(marks=marks))
    with pytest.raises(ValueError, match='note'):
        review.validate(data, dict(marks=_marks('attention')))
    notes = {stage: 'Checked.' for stage in review.REVIEW_STAGES}
    cleaned = review.validate(data, dict(marks=_marks('attention'),
                                         notes=notes))
    assert cleaned['approved'] is True and cleaned['override'] is False


def test_validate_blocks_failures_unless_overridden() -> None:
    """QC failures need an override with a note; incomplete stages block."""
    with pytest.raises(ValueError, match='Complete every stage'):
        review.validate(_review(dict(hard=['preprocess'], overridable=[])),
                        dict(marks=_marks()))
    data = _review(dict(hard=[], overridable=['ref_post_wave']))
    with pytest.raises(ValueError, match='override'):
        review.validate(data, dict(marks=_marks()))
    with pytest.raises(ValueError, match='Explain'):
        review.validate(data, dict(marks=_marks(), override=True))
    cleaned = review.validate(data, dict(marks=_marks(), override=True,
                                         override_note='Known issue.'))
    assert cleaned['override'] is True
    assert cleaned['overridden'] == ['ref_post_wave']


def test_draft_keeps_only_valid_marks() -> None:
    """The report's draft marks never raise and drop invalid entries."""
    assert review.draft(None) == dict(marks={}, notes={}, override=False,
                                      override_note='')
    cleaned = review.draft(dict(marks=dict(preprocess='ok', bogus='ok',
                                           static_wave='maybe'),
                                notes=dict(preprocess=' fine ', other='x'),
                                override='yes', override_note=3))
    assert cleaned == dict(marks=dict(preprocess='ok'),
                           notes=dict(preprocess='fine'), override=False,
                           override_note='')


def test_report_writes_pdf_and_json_without_paths(tmp_path: Path) -> None:
    """The report has every stage, its plots and no workspace path."""
    from matplotlib.figure import Figure
    plots = tmp_path / 'plots' / 'preprocess'
    plots.mkdir(parents=True)
    figure = Figure(figsize=(3, 2))
    figure.add_subplot().plot([0, 1], [1, 0])
    figure.savefig(plots / 'pp.png')
    stages = [dict(stage=stage, status='completed',
                   attempts=dict(count=1, failed=0), steps=[], qc=[],
                   numbers=[], plots=[], missing_plots=[], flags=[])
              for stage in review.REVIEW_STAGES]
    stages[1]['plots'] = [dict(name='PP_QC', file='pp.png', title='PP',
                               check='Look.'),
                          dict(name='X', file='../escape.png', title='X',
                               check='')]
    stages[1]['qc'] = [dict(step='PP', name='snr', value=1.5,
                            logic='snr < 2', passed=False)]
    stages[1]['flags'] = [dict(level='error', code='qc_failed', count=1,
                               names=['snr'])]
    data = dict(header=dict(instrument='new inst', base_instrument='SPIROU',
                            apero_version='0.8', generated=1.0,
                            raw=dict(total=2, dprtypes=dict(FP_FP=2))),
                stages=stages, revision=4,
                parameters=dict(constants=[], configuration=[], static=[]))
    decision = dict(marks=dict(preprocess='attention'),
                    notes=dict(preprocess='low snr'), override=False,
                    override_note='')
    pdf, saved = review_report.write(tmp_path, data, decision, False)
    assert pdf == tmp_path / 'review' / 'new_inst_onboarding_review.pdf'
    assert pdf.read_bytes()[:5] == b'%PDF-'
    # the table of contents is also the PDF outline
    assert b'/Outlines' in pdf.read_bytes()
    copy = json.loads(saved.read_text(encoding='utf-8'))
    assert copy['approved'] is False and 'revision' not in copy
    assert copy['decision']['notes']['preprocess'] == 'low snr'
    assert str(tmp_path) not in saved.read_text(encoding='utf-8')
    assert not list((tmp_path / 'review').glob('*.tmp'))


# =============================================================================
# End of code
# =============================================================================

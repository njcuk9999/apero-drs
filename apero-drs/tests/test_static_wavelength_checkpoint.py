#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the static wavelength steps, solver and checkpoints.

The solver runs on a small synthetic echelle (FP Airy comb of a chromatic
cavity, HC lines of a synthetic line list); APERO file input and output
are replaced by stand-ins.
"""
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pytest

from aperocore import checkpoint
from aperocore import progress
from aperocore.core import drs_log
from apero.dev import get_base_params
from apero.tools.module.static import drs_static
from apero.tools.module.static import static_coarse_features as features
from apero.tools.module.static import static_coarse_solver as coarse
from apero.tools.module.static import static_steps
from apero.tools.module.static import static_wavelength

# =============================================================================
# Define variables
# =============================================================================
# synthetic instrument
NORDERS = 10
NPIX = 2048
P0 = 70
GRATING = 88000.0
CAVITY = 2.4e7


# =============================================================================
# Define classes
# =============================================================================
class FakeRecipe:
    """Recipe stand-in recording plot calls."""

    def __init__(self) -> None:
        """Create the plot call record.

        :return: None.
        """
        self.plots: List[str] = []

    def plot(self, name: str, **kwargs: Any) -> None:
        """Record a plot request.

        :param name: Plot name.
        :param kwargs: Plot values.
        :return: None.
        """
        fiber = kwargs.get('fiber')
        self.plots.append(name if fiber is None else name + ':' + fiber)


class FakeFile:
    """Extracted file stand-in (filename and mid-exposure time)."""

    def __init__(self, filename: str) -> None:
        """Store the filename.

        :param filename: File name.
        """
        self.filename = filename

    def hdulist_load(self, params: Any, name: str) -> None:
        """Nothing to load.

        :param params: Parameters (unused).
        :param name: Extension (unused).
        :return: None.
        """
        return None

    def get_hkey(self, key: str, dtype: Any = None) -> float:
        """The mid-exposure time.

        :param key: Keyword (unused).
        :param dtype: Type (unused).
        :return: MJD.
        """
        return 60000.0


# =============================================================================
# Define functions
# =============================================================================
def synthetic_lines(seed: int = 1) -> coarse.LineList:
    """A synthetic HC line list.

    :param seed: Random seed.
    :return: Line list (species UI).
    """
    rng = np.random.default_rng(seed)
    wave = np.sort(rng.uniform(1150.0, 1450.0, 2500))
    flux = rng.lognormal(3.0, 1.0, len(wave))
    return coarse.LineList.from_arrays(wave, flux, ['UI'] * len(wave))


def synthetic_fiber(lines: coarse.LineList, seed: int
                    ) -> Dict[str, np.ndarray]:
    """FP and HC spectra of a synthetic echelle.

    :param lines: Line list (the HC holds its lines).
    :param seed: Random seed (noise, line intensities).
    :return: dict(fp, hc, wave).
    """
    rng = np.random.default_rng(seed)
    xpix = np.arange(NPIX)
    unorm = (xpix - NPIX / 2) / (NPIX / 2)
    waves = np.zeros((NORDERS, NPIX))
    for order_num in range(NORDERS):
        pnum = P0 - order_num
        lam_c = GRATING / pnum
        disp = 0.4 / pnum
        waves[order_num] = lam_c * (1 + disp * unorm - 0.065 * disp
                                    * unorm ** 2)
    sig = 2.5 / 2.3548
    sub = 5
    xsub = (np.arange(NPIX * sub) + 0.5) / sub - 0.5
    kern_x = np.arange(-int(5 * sig * sub), int(5 * sig * sub) + 1) / sub
    kern = np.exp(-0.5 * (kern_x / sig) ** 2)
    kern /= kern.sum()
    fp = np.zeros((NORDERS, NPIX))
    hc = np.zeros((NORDERS, NPIX))
    for order_num in range(NORDERS):
        lam_f = np.interp(xsub, xpix, waves[order_num])
        dval = CAVITY * (1 + 2e-5 * ((lam_f - 1300) / 300) ** 2)
        airy = 1 / (1 + 4.0 * np.sin(np.pi * dval / lam_f) ** 2)
        conv = np.convolve(airy, kern, mode='same')
        fp[order_num] = 1e4 * (0.05 + conv.reshape(NPIX, sub).mean(axis=1))
        sel = ((lines.wave > waves[order_num].min())
               & (lines.wave < waves[order_num].max()))
        xline = np.interp(lines.wave[sel], waves[order_num], xpix)
        amp = lines.flux[sel] * rng.lognormal(0, 0.3, sel.sum())
        spec = np.zeros(NPIX)
        for xval, aval in zip(xline, amp):
            spec += aval * np.exp(-0.5 * ((xpix - xval) / sig) ** 2)
        hc[order_num] = 100.0 + 50 * spec
    fp += rng.normal(0, 30.0, fp.shape)
    hc += rng.normal(0, 3.0, hc.shape)
    return dict(fp=fp, hc=hc, wave=waves)


@pytest.fixture(name='synth', scope='module')
def fixture_synth() -> Dict[str, Any]:
    """Synthetic line list and two fibers.

    :return: dict(lines, AB, C).
    """
    lines = synthetic_lines()
    return dict(lines=lines, AB=synthetic_fiber(lines, 2),
                C=synthetic_fiber(lines, 3))


def settings(**kwargs: Any) -> coarse.Settings:
    """Solver settings of the synthetic instrument.

    :param kwargs: Settings to change.
    :return: Settings.
    """
    values = dict(wave_first=GRATING / P0,
                  wave_last=GRATING / (P0 - NORDERS + 1), wave_tol=0.05,
                  resolution=70000.0, cavity_mm=(23.9, 24.1), workers=1)
    values.update(kwargs)
    return coarse.Settings(**values)


@pytest.fixture(name='wave')
def fixture_wave(tmp_path: Path, monkeypatch: Any,
                 synth: Dict[str, Any]) -> Dict[str, Any]:
    """Static wavelength main with stand-ins for APERO input and output.

    :param tmp_path: Temporary directory supplied by pytest.
    :param monkeypatch: pytest monkeypatch fixture.
    :param synth: Synthetic data.
    :return: dict(params, sparams, calls, products).
    """
    calls: List[str] = []
    products: List[Dict[str, Any]] = []

    def hc_cat(params, recipe, sparams, cal_path, ofiles):
        calls.append('hc_catalogue')
        ofiles['STATIC_HC_CAT'] = FakeFile('hc_cat.fits')
        return ofiles

    def q2ds(params, recipe, sparams, cal_path, ofiles, fibers=None):
        calls.append('night_reduction')
        ofiles['STATIC_Q2DS'] = {
            fiber: (FakeFile('hc_' + fiber), FakeFile('fp_' + fiber))
            for fiber in fibers}
        return ofiles

    def extracted(params, filename):
        kind, fiber = filename.split('_')
        return synth[fiber][kind]

    def package(params, recipe, cal_path, state, ref_fiber):
        calls.append('products')
        products.append(static_wavelength.fiber_solutions(state))
        return ['wave_ref.fits']

    original_search = coarse.Solver.search_cavity

    def search(self):
        calls.append('search_cavity')
        return original_search(self)

    monkeypatch.setattr(drs_static, 'get_hc_cat_file', hc_cat)
    monkeypatch.setattr(drs_static, 'get_q2ds_files', q2ds)
    monkeypatch.setattr(static_wavelength, 'load_extracted', extracted)
    monkeypatch.setattr(static_wavelength, 'load_lines',
                        lambda params, recipe, cal_path: synth['lines'])
    monkeypatch.setattr(static_wavelength, 'package_wavesol', package)
    monkeypatch.setattr(coarse.Solver, 'search_cavity', search)
    for name in (checkpoint.ENV_DIR, checkpoint.ENV_RESUME,
                 checkpoint.ENV_STOP, checkpoint.ENV_STORE):
        monkeypatch.delenv(name, raising=False)
    coarse_settings = dict(wave_first=GRATING / P0,
                           wave_last=GRATING / (P0 - NORDERS + 1),
                           wave_tol=0.05, resolution=70000,
                           cavity_mm=[23.9, 24.1], workers=1)
    wavelength = dict(run_generate_hc_catalogue=False,
                      run_generate_night=False, night_dir='NIGHT',
                      wave_fiber='AB', fibers=['AB', 'C'],
                      independent=False, remove_processed=False,
                      input_hc_cat=dict(species_keep=['UI']),
                      wave_domain=[1100, 1500], wave_approx=0.2,
                      coarse=coarse_settings, fixes=dict())
    sparams = dict(inpath=str(tmp_path), outpath=str(tmp_path / 'out'),
                   files=dict(raw_hc_file='hc.fits', raw_fp_file='fp.fits'),
                   wavelength=wavelength)
    return dict(params=get_base_params('SPIROU'), sparams=sparams,
                calls=calls, products=products)


def _run(wave: Dict[str, Any], monkeypatch: Any, **env: str) -> FakeRecipe:
    """Run the static wavelength main with checkpoint controls.

    :param wave: Fixture values.
    :param monkeypatch: pytest monkeypatch fixture.
    :param env: Checkpoint environment variables to set.
    :return: The recipe stand-in.
    """
    for name in (checkpoint.ENV_RESUME, checkpoint.ENV_STOP):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    recipe = FakeRecipe()
    wave['calls'].clear()
    static_wavelength.main(wave['params'], recipe, wave['sparams'])
    return recipe


# =============================================================================
# Define tests
# =============================================================================
def test_features_count_the_comb(synth: Dict[str, Any]) -> None:
    """FP peaks are counted along the comb and HC lines are found."""
    comb = features.find_fp_peaks(synth['AB']['fp'][3])
    lines = features.find_hc_lines(synth['AB']['hc'][3])
    assert comb.ok and comb.n > 100
    assert np.all(np.diff(comb.k) >= 1)
    assert lines.ok and lines.n > 10
    empty = features.find_fp_peaks(np.full(NPIX, np.nan))
    assert not empty.ok and empty.note


def test_solver_recovers_wavelengths(synth: Dict[str, Any]) -> None:
    """The blind solution matches the synthetic wavelengths."""
    messages: List[str] = []
    sol = coarse.Solver(synth['AB']['fp'], synth['AB']['hc'], settings(),
                        synth['lines'], label='AB',
                        log=lambda level, code, args: messages.append(code))
    sol.run()
    values = coarse.solution_values(sol)
    solved = np.all(np.isfinite(values['wave']), axis=1)
    assert solved.sum() >= NORDERS - 1
    truth = synth['AB']['wave'][solved]
    dv = coarse.velocity(values['wave'][solved] / truth)
    assert np.median(np.abs(dv)) < 300
    assert '40-518-01034' in messages
    # split in parts (as checkpoints do) gives the same solution
    split = coarse.Solver(synth['AB']['fp'], synth['AB']['hc'], settings(),
                          synth['lines'], label='AB',
                          log=lambda *args: None)
    split.prepare()
    split.restore_search(coarse.search_from_values(
        coarse.search_values(sol)))
    split.solve()
    assert np.array_equal(coarse.solution_values(split)['wave'],
                          values['wave'], equal_nan=True)


def test_reference_cavity_and_forced_integer(synth: Dict[str, Any]) -> None:
    """Another fiber uses the reference cavity; a forced integer holds."""
    quiet = dict(log=lambda *args: None)
    ref = coarse.Solver(synth['AB']['fp'], synth['AB']['hc'], settings(),
                        synth['lines'], label='AB', **quiet)
    ref.run()
    ref_values = coarse.solution_values(ref)
    other = coarse.Solver(synth['C']['fp'], synth['C']['hc'], settings(),
                          synth['lines'], label='C', **quiet)
    other.run_with_reference(coarse.reference_from_values(ref_values))
    other_values = coarse.solution_values(other)
    offsets = coarse.compare_fibers(dict(AB=ref_values, C=other_values),
                                    'AB', log=lambda *args: None)
    assert abs(offsets['C']) < 100
    # force one order one integer away (in the published numbering)
    order_num = 4
    forced = int(ref_values['order_m'][order_num]) + 1
    raw = forced - ref_values['offset_applied']
    forced_sol = coarse.Solver(synth['AB']['fp'], synth['AB']['hc'],
                               settings(forced_m={order_num: raw}),
                               synth['lines'], label='AB', **quiet)
    forced_sol.prepare()
    forced_sol.restore_search(coarse.search_from_values(
        coarse.search_values(ref)))
    forced_sol.solve()
    forced_values = coarse.solution_values(forced_sol)
    assert forced_values['source'][order_num] == 'manual'
    shift = forced_values['offset_applied'] - ref_values['offset_applied']
    assert forced_values['order_m'][order_num] == forced + shift


def test_plan_matches_progress_marks(wave: Dict[str, Any],
                                     monkeypatch: Any) -> None:
    """The published plan and the recorded steps use the same names."""
    events: List[Dict[str, Any]] = []
    progress.set_writer(lambda event, **fields: events.append(
        dict(event=event, **fields)))
    try:
        progress.start('Recipe')
        recipe = _run(wave, monkeypatch)
        progress.end()
    finally:
        progress.set_writer(None)
    labels = [label for _, label, _ in
              static_steps.wavelength_step_info()]
    plan = [item for item in events if item['event'] == 'plan'][0]['plan']
    assert plan[0]['name'] == 'Recipe'
    planned = [node['name'] for node in plan[0]['children']]
    started = [item['path'][1] for item in events
               if item['event'] == 'step_start' and len(item['path']) == 2]
    assert planned == labels
    assert started == planned
    assert all(node['func'] for node in plan[0]['children'])
    # one summary plot per fiber, drawn by the step that solved it (so it
    #    can be checked before the next step), then the debug plot
    assert recipe.plots == ['SUM_STATIC_WAVE:AB', 'SUM_STATIC_WAVE:C',
                            'STATIC_WAVE']
    assert list(wave['products'][0]) == ['AB', 'C']
    assert 'search' in wave['products'][0]['AB']


def test_resume_after_cavity_search_with_new_fixes(
        wave: Dict[str, Any], monkeypatch: Any, tmp_path: Path) -> None:
    """A fix applies without searching the cavity again; search settings
    make the cavity search checkpoint stale."""
    save_dir = tmp_path / 'checkpoints'
    _run(wave, monkeypatch, **{checkpoint.ENV_DIR: str(save_dir / '1'),
                               checkpoint.ENV_STORE: str(save_dir / 'obj'),
                               checkpoint.ENV_STOP: 'ref_cavity'})
    assert wave['calls'] == ['hc_catalogue', 'night_reduction',
                             'search_cavity']
    assert not wave['products']
    resume = str(save_dir / '1' / 'ref_cavity')
    wave['sparams']['wavelength']['fixes'] = dict(AB=dict(excluded=[9]))
    _run(wave, monkeypatch, **{checkpoint.ENV_DIR: str(save_dir / '2'),
                               checkpoint.ENV_RESUME: resume})
    assert wave['calls'] == ['products']
    ref = wave['products'][0]['AB']
    assert ref['status'][9] == 'excluded'
    assert ref['excluded'] == [9]
    # a search setting changed: the cavity search must run again
    wave['sparams']['wavelength']['coarse']['n_probes'] = 4
    with pytest.raises(drs_log.AperoCodedException):
        _run(wave, monkeypatch, **{checkpoint.ENV_DIR: str(save_dir / '3'),
                                   checkpoint.ENV_RESUME: resume})


def test_invalid_fixes_are_refused(wave: Dict[str, Any],
                                   monkeypatch: Any) -> None:
    """Fixes must name known keys with numeric values."""
    wave['sparams']['wavelength']['fixes'] = dict(AB=dict(forced_m='x'))
    with pytest.raises(drs_log.AperoCodedException):
        _run(wave, monkeypatch)
    wave['sparams']['wavelength']['fixes'] = dict(AB=dict(colour=1))
    with pytest.raises(drs_log.AperoCodedException):
        _run(wave, monkeypatch)

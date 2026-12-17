#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Profile-free tests for preprocessing diagnostics."""
import importlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import matplotlib
from matplotlib.backends.backend_agg import FigureCanvasAgg
import numpy as np
import pytest
import yaml

from apero import dev
from apero.plotting import plot_functions
from apero.science.preprocessing import gen_pp


# =============================================================================
# Define functions
# =============================================================================
def _recipe(mode: int = 1) -> Any:
    """Build a recording recipe for diagnostic wrapper tests.

    :param mode: existing APERO plot mode
    :return: recipe with a callable recording plotter
    """
    plotter = Mock()
    plotter.plotoption = mode
    return SimpleNamespace(plot=plotter)


def test_diagnostic_snapshot_is_bounded_and_independent() -> None:
    """Keep diagnostic samples bounded and independent of detector mutations.

    :return: None
    """
    _ = dev
    image = np.arange(1025 * 1537, dtype=float).reshape(1025, 1537)
    snapshot = gen_pp.diagnostic_snapshot(image)
    assert max(snapshot.shape) <= 512
    np.testing.assert_array_equal(snapshot, image[::3, ::4])
    assert not np.shares_memory(snapshot, image)
    image[:] = np.nan
    assert np.isfinite(snapshot).all()


def test_mode_zero_skips_capture_and_plotting(monkeypatch: Any,
                                             spirou_params: Any) -> None:
    """Use only the standard mode-zero switch to disable all diagnostics.

    :param monkeypatch: pytest patch helper
    :param spirou_params: profile-free development parameters
    :return: None
    """
    recipe = _recipe(mode=0)
    image = np.ones((8, 8))
    snapshot = Mock(side_effect=AssertionError('unexpected capture'))
    monkeypatch.setattr(gen_pp, 'diagnostic_snapshot', snapshot)
    assert gen_pp.capture_diagnostics(recipe, image) is None
    ramp_args = [recipe, image, image, image, image, 'raw.fits']
    gen_pp.plot_ramp_diagnostics(*ramp_args)
    correction_args = [None, recipe, 'SUM_PP_DETECTOR', (image, 0), image,
                       'raw.fits']
    gen_pp.plot_correction_diagnostics(*correction_args)
    gen_pp.plot_led_diagnostics(recipe, (image, 0), image, image, 'raw.fits')
    qc_args = [spirou_params, recipe, (), [], (0, 0), 'raw.fits']
    gen_pp.plot_qc_diagnostics(*qc_args)
    recipe.plot.assert_not_called()
    snapshot.assert_not_called()


def test_correction_capture_counts_all_pixels(spirou_params: Any) -> None:
    """Count defects across the full image without mutating scientific data.

    :param spirou_params: profile-free development parameters
    :return: None
    """
    recipe = _recipe()
    image = np.ones((1025, 1025))
    image[1, 1] = np.nan
    before = gen_pp.capture_diagnostics(recipe, image)
    assert before is not None
    assert before[1] == 1
    image[:] = 2
    image[2, 2] = np.inf
    image[3, 3] = np.nan
    original = np.array(image)
    correction_args = [spirou_params, recipe, 'SUM_PP_DETECTOR', before,
                       image, 'raw.fits']
    gen_pp.plot_correction_diagnostics(*correction_args)
    name = recipe.plot.call_args.args[0]
    plot_kwargs = recipe.plot.call_args.kwargs
    assert name == 'SUM_PP_DETECTOR'
    assert plot_kwargs['invalid'] == [1, 2]
    assert np.all(plot_kwargs['before'] == 1)
    assert not np.shares_memory(plot_kwargs['after'], image)
    np.testing.assert_array_equal(image, original)


def test_led_coverage_keeps_unsampled_bad_pixels() -> None:
    """A defect between stride samples must still appear in LED coverage.

    :return: None
    """
    recipe = _recipe()
    image = np.ones((1025, 1025))
    before = gen_pp.capture_diagnostics(recipe, image)
    led_flat = np.ones_like(image)
    led_flat[1, 1] = 0
    led_flat[10, 10] = np.nan
    led_original = np.array(led_flat)
    gen_pp.plot_led_diagnostics(recipe, before, led_flat, image, 'raw.fits')
    plot_kwargs = recipe.plot.call_args.kwargs
    invalid = plot_kwargs['images'][3]
    assert invalid[0, 0] == 1
    assert invalid[3, 3] == 1
    assert invalid.sum() == 2
    assert invalid.shape == plot_kwargs['images'][1].shape
    np.testing.assert_array_equal(led_flat, led_original)


@pytest.mark.parametrize('instrument', ['spirou', 'nirps_ha', 'nirps_he'])
def test_preprocessing_plots_enabled(instrument: str) -> None:
    """Register both diagnostic plot lists on every active instrument.

    :param instrument: instrument module name
    :return: None
    """
    module_name = 'apero.instruments.' + instrument + '.recipe_definitions'
    definitions = importlib.import_module(module_name)
    recipe = definitions.apero_preprocess
    plots = recipe.summary_plots
    assert {'SUM_PP_RAMP', 'SUM_PP_DETECTOR', 'SUM_PP_QC'} <= set(plots)
    assert set(recipe.debug_plots) == {name[4:] for name in plots}
    assert 'plot' in recipe.kwargs
    constant_module = importlib.import_module(
        'apero.instruments.' + instrument + '.constants')
    for name in recipe.debug_plots:
        assert constant_module.CDict.storage['DEBUG.PLOT.' + name].value
    if instrument == 'spirou':
        assert {'SUM_PP_REFERENCE', 'SUM_PP_COSMICS'} <= set(plots)
        assert 'SUM_PP_LED' not in plots
    else:
        assert 'SUM_PP_LED' in plots
        assert 'SUM_PP_COSMICS' not in plots


@pytest.mark.parametrize('fill', [0.0, np.nan, np.inf])
def test_display_limits_handle_empty_or_constant_maps(fill: float) -> None:
    """Keep limits finite and distinct for degenerate detector images.

    :param fill: synthetic detector image value
    :return: None
    """
    limits = plot_functions._preprocessing_limits(np.full((4, 4), fill))
    assert np.isfinite(limits).all()
    assert limits[1] > limits[0]


@pytest.mark.parametrize('kind', ['ramp', 'detector', 'reference', 'cosmics',
                                  'led', 'qc', 'all_nan', 'failed_qc'])
@pytest.mark.parametrize('variant', ['debug', 'summary'])
def test_diagnostics_render_nonblank_pngs(kind: str, variant: str,
                                         spirou_params: Any,
                                         tmp_path: Path) -> None:
    """Render each registered diagnostic with synthetic data and real axes.

    :param kind: diagnostic or edge-case variant
    :param variant: standard debug or summary graph registration
    :param spirou_params: profile-free development parameters
    :param tmp_path: isolated plot output directory
    :return: None
    """
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    recipe = _recipe()
    image = np.arange(32 * 64, dtype=float).reshape(32, 64) / 100
    if kind == 'all_nan':
        image[:] = np.nan
    before = gen_pp.capture_diagnostics(recipe, image)
    intercept = np.ones_like(image)
    if kind == 'ramp':
        ramp_args = [recipe, image, intercept, intercept, intercept,
                     'raw.fits']
        gen_pp.plot_ramp_diagnostics(*ramp_args)
    elif kind == 'led':
        flat = np.ones_like(image)
        flat[2, 3] = 0
        gen_pp.plot_led_diagnostics(recipe, before, flat, image, 'raw.fits')
    elif kind in ['qc', 'failed_qc']:
        qc = [['snr_hotpix', 'max(rms_list)', 'EXPTIME'],
              [10, 0.1, 30], ['snr < 5', 'rms > 0.2', 'time < 10'],
              [1, 1, 1]]
        if kind == 'failed_qc':
            qc = [['Full image'], [True], ['Full image == NaN'], [0]]
        qc_args = [spirou_params, recipe, (0.1, 0.2, 0.3, 0.4), qc,
                   (1, -2), 'raw.fits']
        gen_pp.plot_qc_diagnostics(*qc_args)
    else:
        graph_kind = 'detector' if kind == 'all_nan' else kind
        graph_name = 'SUM_PP_' + graph_kind.upper()
        correction_args = [spirou_params, recipe, graph_name, before,
                           image - 0.2, 'raw.fits']
        gen_pp.plot_correction_diagnostics(*correction_args)

    calls = recipe.plot.call_args_list
    assert len(calls) == 2
    assert calls[1].args[0] == 'SUM_' + calls[0].args[0]
    plot_call = calls[0] if variant == 'debug' else calls[1]
    graph_name = plot_call.args[0]
    plot_kwargs = plot_call.kwargs
    with open(plot_functions.definitions, encoding='utf-8') as yaml_file:
        definitions = yaml.safe_load(yaml_file)
    entry = definitions[graph_name]
    assert entry['kind'] == variant
    function_name = entry['func'].split('.')[-1]
    function = getattr(plot_functions, function_name)
    graph = plot_functions.Graph.from_yaml(graph_name, function, definitions)
    rendered = []

    def finish(local_graph: plot_functions.Graph) -> None:
        """Draw and save a diagnostic through the plotend boundary.

        :param local_graph: graph containing the unique per-file output path
        :return: None
        """
        figure = plt.gcf()
        canvas = FigureCanvasAgg(figure)
        canvas.draw()
        pixels = np.array(canvas.buffer_rgba())
        assert pixels[:, :, :3].std() > 5
        assert local_graph.filename is not None
        output = Path(local_graph.filename + '.png')
        figure.savefig(output, dpi=80)
        assert output.read_bytes().startswith(b'\x89PNG')
        assert output.stat().st_size > 10000
        image_axes = [axis for axis in figure.axes if axis.images]
        if kind in ['ramp', 'led']:
            assert len(image_axes) == 4
        elif kind not in ['qc', 'failed_qc']:
            assert len(image_axes) == 3
            profile_axis = figure.axes[3]
            assert not image_axes[0].get_shared_x_axes().joined(
                image_axes[0], profile_axis)
            assert not image_axes[0].get_shared_y_axes().joined(
                image_axes[0], profile_axis)
        if image_axes:
            image_axes[0].set_xlim(4, 20)
            image_axes[0].set_ylim(3, 18)
            for axis in image_axes[1:]:
                assert axis.get_xlim() == (4, 20)
                assert axis.get_ylim() == (3, 18)
        rendered.append(output)
        plt.close(figure)

    plot_params = spirou_params.copy()
    plot_params['PID'] = 'diagnostics-test'
    plotter = SimpleNamespace(params=plot_params, location=str(tmp_path),
                              plt=plt, plotstart=lambda graph: True,
                              plotend=finish)
    function(plotter, graph, plot_kwargs)
    assert len(rendered) == 1
    assert 'raw_fits' in rendered[0].name
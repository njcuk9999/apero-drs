#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for forced APERO plotter overrides."""

import json
import re
from pathlib import Path

import matplotlib
import pytest
import yaml

from aperocore import progress
from aperocore.gui import mpl_stream
from apero.instruments.default import config as default_config
from apero.plotting import plot_functions
from apero.plotting import plotter as plotter_module
from apero.setup.core import setup_constants


class _FakePlt:
    """Minimal pyplot stub that records display operations."""

    def __init__(self):
        """Initialize the pyplot call counters."""
        self.show_calls = []
        self.close_calls = 0

    def show(self, block: bool = True) -> None:
        """Record a show call."""
        self.show_calls.append(block)

    def close(self, *args, **kwargs) -> None:
        """Record a close call."""
        _ = args, kwargs
        self.close_calls += 1

    def ion(self) -> None:
        """Provide the interactive-on API used by the plotter."""

    def ioff(self) -> None:
        """Provide the interactive-off API used by the plotter."""

    def isinteractive(self) -> bool:
        """Report a non-interactive pyplot state for tests."""
        return False


class _FakeGraph:
    """Minimal graph object used to exercise Plotter.__call__."""

    def __init__(self, func, kind: str = 'debug',
                 name: str = 'THERMAL_BACKGROUND'):
        """Store the graph metadata used by the plotter."""
        self.func = func
        self.kind = kind
        self.name = name
        self.filename = 'fake-graph'
        self.dpi = 100
        self.description = 'fake graph'

    def copy(self):
        """Return a shallow copy that keeps the plotting callback."""
        new_graph = _FakeGraph(self.func, kind=self.kind, name=self.name)
        new_graph.filename = self.filename
        new_graph.dpi = self.dpi
        new_graph.description = self.description
        return new_graph

    def set_filename(self, params, location, fiber=None, suffix=None) -> None:
        """Accept the filename update used during plot execution."""
        _ = params, location, fiber
        if suffix is not None:
            self.filename = suffix


# =============================================================================
# Define functions
# =============================================================================
def test_graph_onboarding_defaults_to_unclassified(spirou_params) -> None:
    """Absent metadata stays unclassified without changing graph defaults."""
    assert spirou_params is not None
    graph = plot_functions.Graph('TEST')
    yaml_graph = plot_functions.Graph.from_yaml('TEST', None, dict(TEST={}))

    assert graph.onboarding is None
    assert yaml_graph.onboarding is None
    assert graph.kind == yaml_graph.kind == 'debug'
    assert graph.description == yaml_graph.description == 'TEST'
    assert graph.figsize == yaml_graph.figsize == (6.4, 4.8)
    assert graph.dpi == yaml_graph.dpi == 100


def test_graph_onboarding_is_independent_of_constructor_input(
        spirou_params) -> None:
    """Nested checkpoint metadata is detached from constructor input."""
    assert spirou_params is not None
    metadata = dict(checkpoint=dict(parameters=['EXAMPLE']))
    graph = plot_functions.Graph('TEST', onboarding=metadata)
    metadata['checkpoint']['parameters'].append('CHANGED')

    assert graph.onboarding == dict(checkpoint=dict(parameters=['EXAMPLE']))


def test_graph_yaml_and_copy_preserve_independent_onboarding(
        spirou_params) -> None:
    """YAML and copied graphs retain independent nested metadata."""
    assert spirou_params is not None
    definitions = yaml.safe_load('''
TEST:
  kind: summary
  onboarding:
    checkpoint:
      parameters: [EXAMPLE]
''')
    graph = plot_functions.Graph.from_yaml('TEST', None, definitions)
    graph_copy = graph.copy()
    definitions['TEST']['onboarding']['checkpoint']['parameters'].append(
        'YAML_CHANGE')
    graph_copy.onboarding['checkpoint']['parameters'].append('COPY_CHANGE')

    assert graph.kind == graph_copy.kind == 'summary'
    assert graph.onboarding == dict(checkpoint=dict(parameters=['EXAMPLE']))
    assert graph_copy.onboarding == dict(
        checkpoint=dict(parameters=['EXAMPLE', 'COPY_CHANGE']))


def test_plot_definitions_have_descriptive_captions(spirou_params) -> None:
    """Every plot definition supplies a caption, not an identifier."""
    assert spirou_params is not None
    definitions = Path(plotter_module.__file__).with_name('definitions.yaml')
    with definitions.open(encoding='utf-8') as stream:
        plots = yaml.safe_load(stream)
    for name, plot in plots.items():
        description = plot.get('description')
        assert isinstance(description, str), name
        assert len(description.split()) >= 4, name
        assert re.fullmatch(r'[A-Z0-9_]+', description.strip()) is None, name


def test_plot_mode_descriptions_match_setup(spirou_params) -> None:
    """Document existing plot modes and independent streaming in setup."""
    assert spirou_params is not None
    setting = default_config.CDict.storage['GLOBAL.PLOT_MODE']
    assert setting.options == [0, 1, 2, 3, 4]
    assert setting.long_description is not None
    assert 'APEROCORE_PLOT_STREAM_DIR' in setting.long_description
    assert setup_constants.PLOT_MODES == [0, 1, 2, 3, 4]
    assert setup_constants.PLOT_DESCS == [
        'No plots', 'Summary plots only',
        'Debug plots at the end of the recipe', 'Debug plots at creation',
        'Select debug plots at recipe startup']


def _patch_plotter_backend(monkeypatch, plotter_obj, fake_plt,
                           backend_calls) -> None:
    """Patch backend helpers so tests never open a real matplotlib GUI.

    :param monkeypatch: pytest monkeypatch fixture
    :param plotter_obj: Plotter instance under test
    :param fake_plt: fake pyplot object to attach to the plotter
    :param backend_calls: list used to record force flags

    :return: None
    """
    def _fake_get_plot_switches() -> None:
        """Provide a deterministic plot switch table for the fake plot."""
        plotter_obj.plot_switches['THERMAL_BACKGROUND'] = False

    def _fake_get_matplotlib(force: bool = False) -> None:
        """Attach the fake pyplot backend to the plotter."""
        backend_calls.append(force)
        plotter_obj.plt = fake_plt
        plotter_obj.matplotlib = object()
        plotter_obj.axes_grid1 = object()
        plotter_obj.backend = 'Qt5Agg'

    monkeypatch.setattr(plotter_obj, '_get_plot_switches',
                        _fake_get_plot_switches)
    monkeypatch.setattr(plotter_obj, '_get_matplotlib',
                        _fake_get_matplotlib)
    monkeypatch.setattr(plotter_obj, '_backend_can_show', lambda: True)


def test_plotter_returns_zero_in_mode_zero_without_force(
        spirou_params, monkeypatch) -> None:
    """Mode zero should still suppress plots when no force override is set."""
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=0)
    fake_plt = _FakePlt()
    backend_calls = []
    get_func_called = dict(value=False)

    def _unexpected_get_func(name: str):
        """Record an unexpected graph lookup during suppressed plotting."""
        _ = name
        get_func_called['value'] = True
        return None

    _patch_plotter_backend(monkeypatch, plotter_obj, fake_plt,
                           backend_calls)
    monkeypatch.setattr(plotter_obj, '_get_func', _unexpected_get_func)

    result = plotter_obj('THERMAL_BACKGROUND')

    assert result == 0
    assert backend_calls == [False]
    assert get_func_called['value'] is False


def test_force_plot_overrides_mode_zero_for_debug_plot(
        spirou_params, monkeypatch) -> None:
    """Forced debug plots should execute and display even in plot mode zero."""
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=0)
    fake_plt = _FakePlt()
    backend_calls = []
    state = dict(plot_started=False, force_seen=False)

    def _fake_plot(local_plotter, graph, kwargs) -> None:
        """Exercise the real plotstart/plotend methods under force mode."""
        _ = kwargs
        state['plot_started'] = local_plotter.plotstart(graph)
        state['force_seen'] = local_plotter.force_plot_active
        local_plotter.plotend(graph)

    _patch_plotter_backend(monkeypatch, plotter_obj, fake_plt,
                           backend_calls)
    monkeypatch.setattr(plotter_obj, '_get_func',
                        lambda name: _FakeGraph(_fake_plot, name=name))

    result = plotter_obj('THERMAL_BACKGROUND', force_plot=True)

    assert result == 1
    assert state['plot_started'] is True
    assert state['force_seen'] is True
    assert backend_calls == [True, True]
    assert fake_plt.show_calls == [True]
    assert fake_plt.close_calls == 1
    assert plotter_obj.force_plot_active is False


@pytest.mark.parametrize('kind,mode,forced', [
    ('debug', 2, False),
    ('debug', 3, False),
    ('debug', 0, True),
    ('summary', 1, False),
    ('show', 1, False),
])
def test_plotend_streams_current_figure(
        spirou_params, monkeypatch, tmp_path, kind, mode, forced) -> None:
    """Stream a completed plot with its identity and active progress path."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path / 'stream'))
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, '0')
    monkeypatch.setenv('DISPLAY', ':99')
    params = spirou_params.copy()
    params.set('PLOT.CORE.PLOT_EXT', ['.png'])
    plotter_obj = plotter_module.Plotter(params, None, mode=mode)
    plotter_obj.plt = plt
    plotter_obj.matplotlib = matplotlib
    plotter_obj.backend = 'Agg'
    plotter_obj.force_plot_active = forced
    graph = _FakeGraph(test_plotend_streams_current_figure, kind=kind)
    graph.filename = str(tmp_path / 'summary')
    figure, axis = plt.subplots()
    axis.plot([0, 1], [1, 2])
    original_info = dict(title='Existing title')
    figure.gui_info = original_info
    progress.set_writer(lambda event, **fields: None)
    progress.set_tags(recipe='example')
    try:
        with progress.step('Exposure'):
            with progress.step('Extract'):
                plotter_obj.plotend(graph)
        retained = plt.fignum_exists(figure.number)
    finally:
        progress.set_writer(None)
        progress.set_tags()
        plt.close('all')

    index = tmp_path / 'stream' / mpl_stream.INDEX_NAME
    entries = [json.loads(line) for line in index.read_text().splitlines()]
    assert len(entries) == 1
    entry = entries[0]
    assert entry['name'] == graph.name
    assert entry['description'] == graph.description
    assert entry['func'].endswith('.test_plotend_streams_current_figure')
    assert entry['title'] == 'Existing title'
    assert entry['step'] == dict(recipe='example', path=['Exposure', 'Extract'])
    assert (index.parent / entry['file']).is_file()
    assert figure.gui_info is original_info
    assert retained == (kind == 'debug' and mode == 2)
    if kind == 'summary':
        assert (tmp_path / 'summary.png').is_file()
        assert graph.filename in plotter_obj.summary_graphs
    if kind == 'debug' and mode == 2:
        assert plotter_obj.plots_active


def test_headless_stream_mode_two_releases_repeated_figures(
        spirou_params, monkeypatch, tmp_path) -> None:
    """Repeated streamed debug plots do not retain their real figures."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, '0')
    monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=2)
    plotter_obj.plt = plt
    plotter_obj.matplotlib = matplotlib
    plotter_obj.backend = 'Agg'
    graph = _FakeGraph(None)
    plt.close('all')
    try:
        for order in range(5):
            figure, axis = plt.subplots()
            axis.plot([0, 1], [order, order + 1])
            plotter_obj.plotend(graph)
            assert not plt.fignum_exists(figure.number)
        assert not plt.get_fignums()
        assert not plotter_obj.plots_active
        assert not plotter_obj.debug_graphs
        index = tmp_path / mpl_stream.INDEX_NAME
        assert len(index.read_text().splitlines()) == 5
    finally:
        plt.close('all')


def test_plotend_without_streaming_does_not_call_streamer(
        spirou_params, monkeypatch, tmp_path) -> None:
    """The disabled hook must not call the streamer or change closure."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.delenv(mpl_stream.STREAM_ENV, raising=False)
    calls = []
    monkeypatch.setattr(mpl_stream, 'stream_figure', calls.append)
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=3)
    plotter_obj.plt = plt
    plotter_obj.matplotlib = matplotlib
    plotter_obj.backend = 'Agg'
    graph = _FakeGraph(None)
    figure = plt.figure()
    plotter_obj.plotend(graph)
    assert not calls
    assert not plt.fignum_exists(figure.number)
    assert not list(tmp_path.iterdir())


def test_nonstreaming_mode_two_retains_debug_figures(
        spirou_params, monkeypatch) -> None:
    """Ordinary mode two continues to retain real debug figures."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.delenv(mpl_stream.STREAM_ENV, raising=False)
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=2)
    plotter_obj.plt = plt
    plotter_obj.matplotlib = matplotlib
    graph = _FakeGraph(None)
    try:
        figure = plt.figure()
        plotter_obj.plotend(graph)
        assert plt.fignum_exists(figure.number)
        assert plotter_obj.plots_active
        assert graph.name in plotter_obj.debug_graphs
    finally:
        plt.close('all')


def test_stream_failure_does_not_interrupt_plot_closure(
        spirou_params, monkeypatch, tmp_path) -> None:
    """An optional stream failure must not stop ordinary plot handling."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))

    def fail_stream(figure) -> None:
        """Simulate a failure in the optional streamer."""
        raise RuntimeError('stream failure')

    monkeypatch.setattr(mpl_stream, 'stream_figure', fail_stream)
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=3)
    plotter_obj.plt = plt
    plotter_obj.matplotlib = matplotlib
    plotter_obj.backend = 'Agg'
    figure = plt.figure()
    plotter_obj.plotend(_FakeGraph(None))
    assert not hasattr(figure, 'gui_info')
    assert not plt.fignum_exists(figure.number)


def test_headless_stream_does_not_select_interactive_backend(
        spirou_params, monkeypatch, tmp_path) -> None:
    """Streaming in a headless Linux session uses Agg even when forced."""
    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=3)
    monkeypatch.setattr(plotter_obj, 'set_interactive', pytest.fail)
    plotter_obj._get_matplotlib(force=True)
    assert plotter_obj.backend.lower() == 'agg'


@pytest.mark.parametrize('streaming', [False, True])
def test_display_plot_keeps_interactive_backend_selection(
        spirou_params, monkeypatch, tmp_path, streaming) -> None:
    """A display keeps the usual backend selection, with or without stream."""
    if streaming:
        monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    else:
        monkeypatch.delenv(mpl_stream.STREAM_ENV, raising=False)
    monkeypatch.setenv('DISPLAY', ':99')
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=3)
    calls = []

    def select_interactive() -> None:
        """Record the existing interactive backend selection path."""
        calls.append(True)
        plotter_obj.matplotlib = matplotlib

    monkeypatch.setattr(plotter_obj, 'set_interactive', select_interactive)
    plotter_obj._get_matplotlib(force=True)
    assert calls == [True]


def test_streaming_does_not_enable_suppressed_plots(
        spirou_params, monkeypatch, tmp_path) -> None:
    """The stream directory must not override plot mode zero."""
    directory = tmp_path / 'stream'
    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(directory))
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=0)
    fake_plt = _FakePlt()
    _patch_plotter_backend(monkeypatch, plotter_obj, fake_plt, [])
    monkeypatch.setattr(plotter_obj, '_get_func', pytest.fail)
    assert plotter_obj('THERMAL_BACKGROUND') == 0
    assert not directory.exists()


def test_plot_call_streams_from_headless_lifecycle(
        spirou_params, monkeypatch, tmp_path) -> None:
    """A normal enabled plot call reaches the stream without a GUI."""
    directory = tmp_path / 'stream'
    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(directory))
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, '0')
    monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=3)
    monkeypatch.setattr(plotter_obj, '_get_plot_switches', lambda: None)
    monkeypatch.setattr(plotter_obj, 'set_interactive', pytest.fail)

    def make_plot(local_plotter, graph, kwargs) -> None:
        """Render a figure through the standard plot lifecycle."""
        assert local_plotter.plotstart(graph)
        figure, axis = local_plotter.plt.subplots()
        axis.plot([0, 1], [1, 2])
        local_plotter.plotend(graph)

    graph = _FakeGraph(make_plot)
    monkeypatch.setattr(plotter_obj, '_get_func', lambda name: graph)
    progress.set_writer(lambda event, **fields: None)
    try:
        with progress.step('Science'):
            assert plotter_obj(graph.name) == 1
    finally:
        progress.set_writer(None)
        plotter_obj.plt.close('all')
    entry = json.loads((directory / mpl_stream.INDEX_NAME).read_text())
    assert entry['name'] == graph.name
    assert entry['step']['path'] == ['Science']
    assert (directory / entry['file']).is_file()


@pytest.mark.parametrize('mode', [2, 3])
def test_headless_stream_loop_does_not_prompt(
        spirou_params, monkeypatch, tmp_path, mode) -> None:
    """Stream every loop iteration without changing the configured mode."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    monkeypatch.setattr('builtins.input', pytest.fail)
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=mode)
    plotter_obj.plots_active = True
    monkeypatch.setattr(plotter_obj, '_get_plot_switches', lambda: None)
    streamed = []
    monkeypatch.setattr(mpl_stream, 'stream_figure', streamed.append)

    def make_loop(local_plotter, graph, kwargs) -> None:
        """Use the production loop and its normal close-plots guard."""
        assert local_plotter.plotstart(graph)
        generator = local_plotter.plotloop([0, 1, 2])
        local_plotter.close_plots(loop=True)
        for value in generator:
            figure = local_plotter.plt.figure()
            figure.suptitle(str(value))
            local_plotter.plotend(graph)
            assert not local_plotter.plt.fignum_exists(figure.number)

    monkeypatch.setattr(plotter_obj, '_get_func',
                        lambda name: _FakeGraph(make_loop, name=name))
    try:
        assert plotter_obj('THERMAL_BACKGROUND') == 1
        assert [fig._suptitle.get_text() for fig in streamed] == [
            '0', '1', '2']
        assert plotter_obj.plotoption == mode
    finally:
        plt.close('all')


def test_streams_new_and_reused_figures_only(
        spirou_params, monkeypatch, tmp_path) -> None:
    """Stream each figure used by a plot, not unrelated retained figures."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=2)
    monkeypatch.setattr(plotter_obj, '_get_plot_switches', lambda: None)
    streamed = []
    monkeypatch.setattr(mpl_stream, 'stream_figure', streamed.append)
    unrelated = plt.figure()
    reused = plt.figure()
    created = []

    def make_plot(local_plotter, graph, kwargs) -> None:
        """Modify a retained figure and create two more before plotend."""
        assert local_plotter.plotstart(graph)
        plt.figure(reused.number).suptitle('reused')
        created.append(plt.figure())
        created.append(plt.figure())
        local_plotter.plotend(graph)

    monkeypatch.setattr(plotter_obj, '_get_func',
                        lambda name: _FakeGraph(make_plot, name=name))
    try:
        assert plotter_obj('THERMAL_BACKGROUND') == 1
        assert set(streamed) == {reused, *created}
        assert unrelated not in streamed
    finally:
        plt.close('all')


@pytest.mark.parametrize('selection', ['figure', 'gcf'])
def test_stream_tracks_selection_and_figure_number_reuse(
    spirou_params, monkeypatch, tmp_path, selection) -> None:
    """Track selected and replaced figures by object, not figure number."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=2)
    monkeypatch.setattr(plotter_obj, '_get_plot_switches', lambda: None)
    streamed = []
    monkeypatch.setattr(mpl_stream, 'stream_figure', streamed.append)
    unrelated = plt.figure()
    reused = plt.figure()
    original_callback = reused.stale_callback
    original_figure = plt.figure
    original_gcf = plt.gcf
    created = []

    def make_plot(local_plotter, graph, kwargs) -> None:
        """Select an unchanged figure, then replace it with the same ID."""
        assert local_plotter.plotstart(graph)
        if selection == 'figure':
            plt.figure(reused.number)
        else:
            assert plt.gcf() is reused
        plt.close(reused)
        created.append(plt.figure(reused.number))
        local_plotter.plotend(graph)

    monkeypatch.setattr(plotter_obj, '_get_func',
                        lambda name: _FakeGraph(make_plot, name=name))
    try:
        assert plotter_obj('THERMAL_BACKGROUND') == 1
        assert streamed == [reused, created[0]]
        assert unrelated not in streamed
        assert reused.stale_callback is original_callback
        assert plt.figure is original_figure
        assert plt.gcf is original_gcf
    finally:
        plt.close('all')


def test_stream_tracking_restored_when_plot_raises(
        spirou_params, monkeypatch, tmp_path) -> None:
    """Restore pyplot and figure callbacks even after a plot failure."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=3)
    monkeypatch.setattr(plotter_obj, '_get_plot_switches', lambda: None)
    retained = plt.figure()
    original_callback = retained.stale_callback
    original_figure = plt.figure
    original_gcf = plt.gcf

    def fail_plot(local_plotter, graph, kwargs) -> None:
        """Abort while streaming tracking is installed."""
        raise RuntimeError('plot failed')

    monkeypatch.setattr(plotter_obj, '_get_func',
                        lambda name: _FakeGraph(fail_plot, name=name))
    try:
        with pytest.raises(RuntimeError, match='plot failed'):
            plotter_obj('THERMAL_BACKGROUND')
        assert plt.figure is original_figure
        assert plt.gcf is original_gcf
        assert retained.stale_callback is original_callback
        assert plotter_obj._stream_baseline is None
    finally:
        plt.close('all')


@pytest.mark.parametrize('streaming,display', [
    (False, False),
    (True, True),
])
def test_plotloop_still_prompts_outside_headless_stream(
        spirou_params, monkeypatch, tmp_path, streaming, display) -> None:
    """Ordinary and display-backed streaming retain interactive navigation."""
    if streaming:
        monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    else:
        monkeypatch.delenv(mpl_stream.STREAM_ENV, raising=False)
    if display:
        monkeypatch.setenv('DISPLAY', ':99')
    else:
        monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    prompts = []

    def end_loop(message: str) -> str:
        """Record the navigation prompt and end the loop."""
        prompts.append(message)
        return 'e'

    monkeypatch.setattr('builtins.input', end_loop)
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=3)
    assert list(plotter_obj.plotloop([1, 2, 3])) == [1]
    assert len(prompts) == 1


def test_stream_writes_multiple_figure_entries(
        spirou_params, monkeypatch, tmp_path) -> None:
    """Write each produced figure, including direct retained-figure edits."""
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, '0')
    monkeypatch.delenv('DISPLAY', raising=False)
    monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    monkeypatch.setattr(plotter_module.platform, 'system', lambda: 'Linux')
    plotter_obj = plotter_module.Plotter(spirou_params, None, mode=2)
    monkeypatch.setattr(plotter_obj, '_get_plot_switches', lambda: None)
    unrelated = plt.figure()
    unrelated.suptitle('unrelated')
    reused = plt.figure()

    def make_plot(local_plotter, graph, kwargs) -> None:
        """Modify a retained figure and create two independently titled ones."""
        assert local_plotter.plotstart(graph)
        reused.suptitle('reused')
        plt.figure().suptitle('first')
        plt.figure().suptitle('second')
        local_plotter.plotend(graph)

    monkeypatch.setattr(plotter_obj, '_get_func',
                        lambda name: _FakeGraph(make_plot, name=name))
    try:
        assert plotter_obj('THERMAL_BACKGROUND') == 1
        index = tmp_path / mpl_stream.INDEX_NAME
        entries = [json.loads(line) for line in index.read_text().splitlines()]
        assert {entry['title'] for entry in entries} == {
            'reused', 'first', 'second'}
        assert len(entries) == 3
        assert all((tmp_path / entry['file']).is_file() for entry in entries)
    finally:
        plt.close('all')


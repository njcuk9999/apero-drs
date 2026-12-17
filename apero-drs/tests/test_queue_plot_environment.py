#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Focused tests for queue plot stream environment isolation."""
import os
from pathlib import Path

import pytest

from aperocore.gui import mpl_stream
from apero.base import base as apero_base
from apero.tools.module.processing import drs_queue_stats as stats


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tests.test_queue_plot_environment'
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__


# =============================================================================
# Define classes
# =============================================================================


# =============================================================================
# Define functions
# =============================================================================
@pytest.mark.parametrize('progress,plots', [('0', '0'), ('0', '1'),
                                            ('1', '0'), ('1', '1')])
def test_plot_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                          progress: str, plots: str) -> None:
    """Only opted-in progress attempts receive private bounded streams.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Environment overrides.
    :param progress: Progress opt-in value.
    :param plots: Plot opt-in value.
    :return: None.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', progress)
    monkeypatch.setenv('APERO_QUEUE_PLOTS', plots)
    monkeypatch.setenv('APEROCORE_PLOT_STREAM_DIR', '/inherited')
    monkeypatch.setenv('APEROCORE_PLOT_STREAM_MAX_MB', '50')
    stats_dir = str(tmp_path / 'output' / 'stats')
    first = stats.progress_environment(stats_dir, 'group/run')
    second = stats.progress_environment(stats_dir, 'group/run')
    if progress == '1' and plots == '1':
        assert first['APEROCORE_PLOT_STREAM_MAX_MB'] == '20'
        assert first['APEROCORE_PLOT_STREAM_MAX_FILES'] == '200'
        assert first['APEROCORE_PLOT_STREAM_MAX_TOTAL_MB'] == '250'
        plot_dir = Path(first['APEROCORE_PLOT_STREAM_DIR'])
        assert plot_dir.is_dir()
        assert plot_dir.stat().st_mode & 0o777 == 0o700
        assert plot_dir.name == Path(first['APERO_PROGRESS_FILE']).stem
        assert first['APEROCORE_PLOT_STREAM_DIR'] != (
            second['APEROCORE_PLOT_STREAM_DIR'])
    else:
        assert 'APEROCORE_PLOT_STREAM_DIR' not in first
        assert first['APEROCORE_PLOT_STREAM_MAX_MB'] == '50'
    assert os.environ['APEROCORE_PLOT_STREAM_DIR'] == '/inherited'


def test_per_run_stream_options_override_environment(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Explicit queue options override the GUI process defaults."""
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    monkeypatch.setenv('APERO_QUEUE_PLOTS', '1')
    stats_dir = str(tmp_path / 'output' / 'stats')

    disabled = stats.progress_environment(
        stats_dir, 'group/off', stream_progress=False, stream_plots=False)
    assert disabled['APERO_QUEUE_PROGRESS'] == '0'
    assert disabled['APERO_QUEUE_PLOTS'] == '0'
    assert 'APERO_PROGRESS_FILE' not in disabled
    assert 'APEROCORE_PLOT_STREAM_DIR' not in disabled

    progress_only = stats.progress_environment(
        stats_dir, 'group/progress', stream_progress=True,
        stream_plots=False)
    assert 'APERO_PROGRESS_FILE' in progress_only
    assert 'APEROCORE_PLOT_STREAM_DIR' not in progress_only

    both = stats.progress_environment(
        stats_dir, 'group/both', stream_progress=True, stream_plots=True)
    assert 'APERO_PROGRESS_FILE' in both
    assert Path(both['APEROCORE_PLOT_STREAM_DIR']).is_dir()


def test_plot_storage_failure_preserves_progress_claim(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed plot directory does not disable claimed progress.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Environment and storage overrides.
    :return: None.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    monkeypatch.setenv('APERO_QUEUE_PLOTS', '1')
    makedirs = os.makedirs

    def fail_plot_directory(path: str, **kwargs: object) -> None:
        """Fail creation of the attempt directory only."""
        if len(os.path.basename(path)) == 32:
            raise OSError('unavailable')
        makedirs(path, **kwargs)

    monkeypatch.setattr(stats.os, 'makedirs', fail_plot_directory)
    stats_dir = str(tmp_path / 'output' / 'stats')
    env = stats.progress_environment(stats_dir, 'group/run', 'a' * 32)
    assert env['APERO_PROGRESS_CLAIM'] == 'a' * 32
    assert 'APERO_PROGRESS_FILE' in env
    assert 'APEROCORE_PLOT_STREAM_DIR' not in env


def test_stream_saves_private_interactive_figure(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A configured stream writes a PNG and a private interactive figure.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Environment and pickle overrides.
    :return: None.
    """
    from matplotlib.figure import Figure

    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    monkeypatch.setenv('APERO_QUEUE_PLOTS', '1')
    stats_dir = str(tmp_path / 'output' / 'stats')
    env = stats.progress_environment(stats_dir, 'group/run')
    monkeypatch.setenv(mpl_stream.STREAM_ENV, env[mpl_stream.STREAM_ENV])
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, env[mpl_stream.MAX_MB_ENV])
    entry = mpl_stream.stream_figure(Figure())
    assert entry is not None
    assert entry['file'].endswith('.png')
    assert entry['figure'].endswith('.mplfig')
    directory = Path(env[mpl_stream.STREAM_ENV])
    assert (directory / entry['file']).is_file()
    figure = directory / entry['figure']
    assert figure.is_file()
    assert figure.stat().st_mode & 0o777 == 0o600


def test_stream_limits_cap_count_and_total_bytes(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Stop adding PNGs at the configured per-attempt limit."""
    from matplotlib.figure import Figure

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(tmp_path))
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, '0')
    monkeypatch.setenv(mpl_stream.MAX_FILES_ENV, '1')
    monkeypatch.setenv(mpl_stream.MAX_TOTAL_MB_ENV, '0')
    first = mpl_stream.stream_figure(Figure())
    second = mpl_stream.stream_figure(Figure())
    assert first is not None
    assert second is None
    assert len(list(tmp_path.glob('*.png'))) == 1
    assert len((tmp_path / mpl_stream.INDEX_NAME).read_text().splitlines()) == 1

    total_limited = tmp_path / 'total-limited'
    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(total_limited))
    monkeypatch.setenv(mpl_stream.MAX_FILES_ENV, '0')
    monkeypatch.setenv(mpl_stream.MAX_TOTAL_MB_ENV, '0.000001')
    assert mpl_stream.stream_figure(Figure()) is None
    assert not list(total_limited.glob('*.png'))


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
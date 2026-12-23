#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
A matplotlib backend that streams figures to a browser gui

Use it for programs started from a gui instead of opening plot windows:

    MPLBACKEND=module://aperocore.gui.mpl_stream
    APEROCORE_PLOT_STREAM_DIR=/path/to/stream/folder

Every plt.show() (or fig.show()) saves each open figure as a png in the
stream folder, appends one json line describing it to index.jsonl and
closes the figure - nothing ever blocks or pops up. A program can describe
a figure for the gui by setting a dict on it before showing it:

    figure.gui_info = dict(title='...', description='...', name='...',
                           func='...')

(title replaces the automatic title; every key is optional; a 'loop'
dict - the loops of a looped plot - is copied into the index unchanged,
see apero.plotting.loop_replay). Without a stream
folder figures are simply closed (like a non interactive backend). The
gui reads index.jsonl to show the figures while the program runs.

Interactive figures: next to the png the figure itself is pickled
({name}.mplfig) so the gui can redraw it with other axis limits (zoom /
pan, see aperocore.gui.mpl_view) - also after the program ended. Figures
that cannot be pickled, or whose pickle is bigger than
APEROCORE_PLOT_STREAM_MAX_MB (default 50, 0 = never pickle), are pickled
again smaller: large images binned (at most PICKLE_IMAGE_PIX per side, pixel
coordinates kept) and line drawing caches dropped, then line points far from
each view removed. They are png only if still too big. The figure itself is
always restored.

Every entry records where the program was when the figure was shown
(step = aperocore.progress.context(): its tags and the step path) so a
gui can show the figures of one step.

Drawing is done by the Agg backend.

Created on 2026-11-26

@author: cook
"""
import gc
import json
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional

import pickle

import numpy as np

from matplotlib import _pylab_helpers
from matplotlib.backend_bases import FigureManagerBase
from matplotlib.backends.backend_agg import FigureCanvasAgg

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'aperocore.gui.mpl_stream.py'
# environment variable naming the stream folder
STREAM_ENV = 'APEROCORE_PLOT_STREAM_DIR'
# the index of streamed figures (one json object per line)
INDEX_NAME = 'index.jsonl'
# environment variable: the largest figure pickle kept (MB, 0 = none)
MAX_MB_ENV = 'APEROCORE_PLOT_STREAM_MAX_MB'
DEFAULT_MAX_MB = 50.0
# optional limits for streamed PNGs (0 = unlimited)
MAX_FILES_ENV = 'APEROCORE_PLOT_STREAM_MAX_FILES'
MAX_TOTAL_MB_ENV = 'APEROCORE_PLOT_STREAM_MAX_TOTAL_MB'
# the extension of pickled (interactive) figures
FIGURE_EXT = '.mplfig'
# resolution of the streamed pngs
STREAM_DPI = 100
# longest side (pixels) of images kept in a figure pickle that would
#    otherwise be too large (the png keeps the full resolution)
PICKLE_IMAGE_PIX = 1024
# characters allowed in figure file names
SAFE_RE = re.compile(r'[^A-Za-z0-9_.+-]+')
# counter of streamed figures (file name prefix) and its lock
_COUNT = dict(n=0)
_LOCK = threading.Lock()


# =============================================================================
# Define functions
# =============================================================================
def stream_dir() -> Optional[str]:
    """
    Get (and create) the stream folder

    :return: str or None, the folder (None = streaming is off)
    """
    path = os.environ.get(STREAM_ENV)
    if not path:
        return None
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        return None
    return path


def figure_title(figure: Any) -> str:
    """
    Get a readable title of a figure (suptitle, window label or the title
    of its first titled axes)

    :param figure: matplotlib Figure, the figure

    :return: str, the title ('' if none)
    """
    suptitle = getattr(figure, '_suptitle', None)
    if suptitle is not None and suptitle.get_text():
        return suptitle.get_text()
    if figure.get_label():
        return figure.get_label()
    for axis in figure.get_axes():
        if axis.get_title():
            return axis.get_title()
    return ''


def max_pickle_bytes() -> int:
    """
    Get the largest figure pickle kept (APEROCORE_PLOT_STREAM_MAX_MB)

    :return: int, the size in bytes (0 = never pickle)
    """
    try:
        value = float(os.environ.get(MAX_MB_ENV, DEFAULT_MAX_MB))
    except ValueError:
        value = DEFAULT_MAX_MB
    return max(0, int(value * 1024 * 1024))


def stream_limits_reached(directory: str, after_write: bool = False) -> bool:
    """Check optional PNG count and total-size limits for this stream.

    :param directory: Stream output directory.
    :param after_write: Compare limits after including the newest file.
    :return: True when another figure would exceed a configured limit.
    """
    try:
        max_files = max(0, int(os.environ.get(MAX_FILES_ENV, '0')))
    except ValueError:
        max_files = 0
    try:
        max_total_bytes = max(
            0, int(float(os.environ.get(MAX_TOTAL_MB_ENV, '0')) * 1024 * 1024))
    except ValueError:
        max_total_bytes = 0
    if max_files == 0 and max_total_bytes == 0:
        return False
    nfiles = 0
    total_bytes = 0
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                is_png = entry.name.endswith('.png')
                is_figure = entry.name.endswith(FIGURE_EXT)
                if not is_png and not is_figure:
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
                if is_png:
                    nfiles += 1
                total_bytes += entry.stat(follow_symlinks=False).st_size
    except OSError:
        return True
    if after_write:
        file_limit = max_files and nfiles > max_files
        size_limit = max_total_bytes and total_bytes > max_total_bytes
    else:
        file_limit = max_files and nfiles >= max_files
        size_limit = max_total_bytes and total_bytes >= max_total_bytes
    return bool(file_limit or size_limit)


def _bin_image(array: Any) -> np.ndarray:
    """
    Bin a 2D image to at most PICKLE_IMAGE_PIX pixels per side

    Masks and integer maps keep their largest value per block (flagged
    pixels stay visible), other images their mean (non-finite ignored).

    :param array: 2D array (masked arrays: masked values become NaN)

    :return: np.ndarray, the binned float32 image
    """
    keep_max = np.array(array).dtype.kind in 'biu'
    image = np.ma.filled(np.ma.array(array, dtype=float), np.nan)
    nbin = int(np.ceil(max(image.shape) / PICKLE_IMAGE_PIX))
    ny = int(np.ceil(image.shape[0] / nbin)) * nbin
    nx = int(np.ceil(image.shape[1] / nbin)) * nbin
    padded = np.full((ny, nx), np.nan)
    padded[:image.shape[0], :image.shape[1]] = image
    blocks = padded.reshape(ny // nbin, nbin, nx // nbin, nbin)
    finite = np.isfinite(blocks)
    if keep_max:
        binned = np.max(np.where(finite, blocks, -np.inf), axis=(1, 3))
    else:
        total = np.sum(np.where(finite, blocks, 0.0), axis=(1, 3))
        count = np.sum(finite, axis=(1, 3))
        binned = total / np.maximum(count, 1)
    binned[np.sum(finite, axis=(1, 3)) == 0] = np.nan
    return binned.astype(np.float32)


def _bin_large_images(figure: Any) -> List[tuple]:
    """
    Replace the large 2D images of a figure by binned copies

    The image keeps its extent, so axes still show original pixel
    coordinates. Restore the figure with _restore_images.

    :param figure: matplotlib Figure, the figure

    :return: list of (image, original array, original extent setting)
    """
    swapped = []
    for axis in figure.get_axes():
        for image in axis.get_images():
            array = image.get_array()
            if array is None or np.ndim(array) != 2:
                continue
            if max(np.shape(array)) <= PICKLE_IMAGE_PIX:
                continue
            extent = image.get_extent()
            original = getattr(image, '_extent', None)
            image.set_data(_bin_image(array))
            image.set_extent(extent)
            swapped.append((image, array, original))
    return swapped


def _restore_images(swapped: List[tuple]) -> None:
    """
    Put back the images replaced by _bin_large_images

    :param swapped: list of (image, original array, original extent setting)

    :return: None
    """
    for image, array, original in swapped:
        image.set_data(array)
        image._extent = original
        image.stale = True


# line attributes matplotlib rebuilds from the original data when drawing
LINE_CACHES = ('_x', '_y', '_xy', '_x_filled', '_path', '_transformed_path')


def _slim_lines(figure: Any, clip: bool) -> List[tuple]:
    """
    Drop the drawing caches of every line and optionally keep only the
    points near the visible area of each axis

    The caches are rebuilt from the original data on the next draw (they
    are not restored: kept alive, the transforms would pickle them).
    Clipping keeps the points within one view width / height of the axis
    limits (the trace is broken where points were removed), so zooming and
    panning around the view still show the data.

    :param figure: matplotlib Figure, the figure
    :param clip: bool, if True also remove points far from the view

    :return: list of (line, original x data, original y data) of the
             clipped lines (for _restore_lines)
    """
    saved = []
    for axis in figure.get_axes():
        x0, x1 = sorted(axis.get_xlim())
        y0, y1 = sorted(axis.get_ylim())
        dx, dy = x1 - x0, y1 - y0
        for line in axis.get_lines():
            for key in LINE_CACHES:
                if hasattr(line, key):
                    setattr(line, key, None)
            line._invalidx = True
            line._invalidy = True
            if not clip:
                continue
            try:
                xdata = np.array(line.get_xdata(orig=True), dtype=float)
                ydata = np.array(line.get_ydata(orig=True), dtype=float)
            except (TypeError, ValueError):
                continue
            if xdata.shape != ydata.shape or xdata.ndim != 1:
                continue
            near = ((xdata >= x0 - dx) & (xdata <= x1 + dx) &
                    (ydata >= y0 - dy) & (ydata <= y1 + dy))
            if np.all(near):
                continue
            saved.append((line, line._xorig, line._yorig))
            # keep near points and one NaN per removed run (breaks the trace)
            starts = ~near & np.concatenate([[True], near[:-1]])
            keep = near | starts
            line._xorig = np.where(near, xdata, np.nan)[keep]
            line._yorig = np.where(near, ydata, np.nan)[keep]
    # free the dropped caches now (the transforms only hold weak references)
    gc.collect()
    return saved


def _restore_lines(saved: List[tuple]) -> None:
    """
    Put back the line data clipped by _slim_lines

    :param saved: list of (line, original x data, original y data)

    :return: None
    """
    for line, xorig, yorig in saved:
        line._xorig = xorig
        line._yorig = yorig
        line._invalidx = True
        line._invalidy = True
        line.stale = True


def _shrunk_pickle(figure: Any, limit: int, data: bytes) -> bytes:
    """
    Pickle a figure again in smaller forms until it fits the limit

    Steps: bin the large images and drop line drawing caches, then also
    remove line points far from each view. The figure itself is restored
    (the png and later saves are unchanged).

    :param figure: matplotlib Figure, the figure
    :param limit: int, the largest pickle kept (bytes)
    :param data: bytes, the full pickle

    :return: bytes, the smallest pickle made (may still exceed the limit)
    """
    swapped = _bin_large_images(figure)
    try:
        for clip in (False, True):
            saved = _slim_lines(figure, clip)
            try:
                data = pickle.dumps(figure,
                                    protocol=pickle.HIGHEST_PROTOCOL)
            finally:
                _restore_lines(saved)
            if len(data) <= limit:
                break
    finally:
        _restore_images(swapped)
    return data


def pickle_figure(figure: Any, path: str) -> Optional[str]:
    """
    Pickle a figure (detached from pyplot so loading it never creates a
    plot window) if it is not too big

    :param figure: matplotlib Figure, the figure
    :param path: str, the pickle file

    :return: str or None, the reason it was not pickled (None = saved)
    """
    limit = max_pickle_bytes()
    if limit == 0:
        return 'interactive figures are off'
    canvas = figure.canvas
    manager = getattr(canvas, 'manager', None)
    try:
        # without its manager the figure does not restore itself to pyplot
        canvas.manager = None
        data = pickle.dumps(figure, protocol=pickle.HIGHEST_PROTOCOL)
        # full-resolution detector images and thousands of long traces make
        #    huge pickles: shrink step by step (the figure is restored after)
        if len(data) > limit:
            data = _shrunk_pickle(figure, limit, data)
    except Exception as error:
        return 'cannot pickle the figure ({0})'.format(
            type(error).__name__)
    finally:
        canvas.manager = manager
    if len(data) > limit:
        return 'figure too large to keep interactive ({0:.0f} MB)'.format(
            len(data) / 1024 / 1024)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                             0o600)
        with os.fdopen(descriptor, 'wb') as pfile:
            pfile.write(data)
    except OSError as error:
        return str(error)
    return None


def step_context() -> Dict[str, Any]:
    """
    Get where the program is now (aperocore.progress tags and step path)

    :return: dict, the context ({} if unknown)
    """
    try:
        from aperocore import progress
        return progress.context()
    except Exception:
        return dict()


def stream_figure(figure: Any) -> Optional[Dict[str, Any]]:
    """
    Save one figure into the stream folder and record it in the index

    :param figure: matplotlib Figure, the figure

    :return: dict or None, the index entry (None if streaming is off or
             saving failed)
    """
    directory = stream_dir()
    if directory is None:
        return None
    if stream_limits_reached(directory):
        return None
    # optional description set by the program (figure.gui_info)
    info = getattr(figure, 'gui_info', None)
    info = info if isinstance(info, dict) else dict()
    title = str(info.get('title') or '') or figure_title(figure)
    extra = {key: str(info[key]) for key in ['description', 'name', 'func']
             if info.get(key)}
    # the loops of a looped plot (the gui can redraw another element)
    if isinstance(info.get('loop'), dict):
        extra['loop'] = info['loop']
    with _LOCK:
        _COUNT['n'] += 1
        number = _COUNT['n']
    stem = SAFE_RE.sub('_', title.strip())[:60].strip('_') or 'figure'
    name = '{0:04d}-{1}-{2}.png'.format(number, os.getpid(), stem)
    path = os.path.join(directory, name)
    try:
        figure.savefig(path, dpi=STREAM_DPI)
    except Exception as error:
        entry = dict(file=None, title=title, time=time.time(),
                     error=str(error), pid=os.getpid())
    else:
        if stream_limits_reached(directory, after_write=True):
            try:
                os.remove(path)
            except OSError:
                pass
            return None
        entry = dict(file=name, title=title, time=time.time(),
                     pid=os.getpid(), number=number)
        # the figure itself (interactive zoom / pan in the gui)
        fig_name = name[:-len('.png')] + FIGURE_EXT
        reason = pickle_figure(figure, os.path.join(directory, fig_name))
        if reason is None and stream_limits_reached(directory, after_write=True):
            try:
                os.remove(os.path.join(directory, fig_name))
            except OSError:
                pass
            reason = 'interactive figure exceeds stream storage limit'
        if reason is None:
            entry['figure'] = fig_name
        else:
            entry['static_reason'] = reason
    entry.update(extra)
    # where the program was (e.g. the pogos stage and step)
    context = step_context()
    if context:
        entry['step'] = context
    try:
        with _LOCK:
            with open(os.path.join(directory, INDEX_NAME), 'a') as ifile:
                ifile.write(json.dumps(entry, default=str) + '\n')
    except OSError:
        return None
    return entry


def _stream_and_close(manager: Any) -> None:
    """
    Stream the figure of a figure manager and close it

    :param manager: FigureManagerBase, the manager

    :return: None
    """
    stream_figure(manager.canvas.figure)
    _pylab_helpers.Gcf.destroy(manager)


# =============================================================================
# Define classes
# =============================================================================
class FigureManagerStream(FigureManagerBase):
    """Figure manager whose show() streams the figure to the gui"""

    def show(self) -> None:
        """
        Stream this figure (fig.show())

        :return: None
        """
        stream_figure(self.canvas.figure)

    @classmethod
    def pyplot_show(cls, *, block: Optional[bool] = None) -> None:
        """
        Stream (and close) every open figure (plt.show()) - never blocks

        :param block: ignored (nothing is ever shown on screen)

        :return: None
        """
        _ = block
        for manager in list(_pylab_helpers.Gcf.get_all_fig_managers()):
            _stream_and_close(manager)


class FigureCanvasStream(FigureCanvasAgg):
    """Agg canvas using the streaming figure manager"""
    manager_class = FigureManagerStream


# the names matplotlib looks for in a backend module
FigureCanvas = FigureCanvasStream
FigureManager = FigureManagerStream


# =============================================================================
# End of code
# =============================================================================

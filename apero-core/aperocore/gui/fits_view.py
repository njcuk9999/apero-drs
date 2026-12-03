#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
FITS viewing helpers for browser guis

    - fits_info: the HDU list (name, type, shape, columns) and the headers
    - image_png: a png preview of an image HDU (2D, or one plane of a
      cube) with zscale / percentile / minmax scaling
    - table_rows: a page of rows of a table HDU
    - plot_figure: an interactive-ready matplotlib figure of a table
      (column vs column) or an image (a cut along x or y)

astropy and matplotlib are imported lazily (only when a FITS file is
viewed) so importing the gui stays fast.

Created on 2026-11-26

@author: cook
"""
import io
import math
import os
from typing import Any, Dict, List, Optional

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'aperocore.gui.fits_view.py'
# maximum preview size (pixels) along either axis (larger images binned)
PREVIEW_MAX = 1024
# maximum number of table rows per request
TABLE_MAX_ROWS = 1000
# allowed colour maps
CMAPS = ['gray', 'viridis', 'magma', 'inferno', 'plasma', 'cividis']
# allowed scalings
SCALES = ['zscale', 'p99', 'p95', 'minmax', 'log']
# the pseudo column meaning "the row number" (table plots)
ROW_COLUMN = '#row'
# allowed plot modes
PLOT_MODES = ['table', 'image']
# allowed image cut axes
CUT_AXES = ['x', 'y']
# allowed line styles: name -> (matplotlib format, marker size)
PLOT_STYLES = {'points': ('.', 3), 'line': ('-', 0), 'both': ('.-', 3)}


# =============================================================================
# Define classes
# =============================================================================
class FitsViewError(Exception):
    """Raised when a FITS preview cannot be produced"""


# =============================================================================
# Define functions
# =============================================================================
def _card_value(value: Any) -> Any:
    """
    Convert a header value to something json can hold

    :param value: Any, the header value

    :return: Any, a bool/int/float/str value
    """
    if isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    return str(value)


def fits_info(path: str) -> Dict[str, Any]:
    """
    Get the HDU list and headers of a FITS file

    :param path: str, the FITS file

    :return: dict(path, hdus=list, error) - each hdu is dict(index, name,
             type, shape, dtype, columns, header=list of [key, value,
             comment], image=bool, table=bool)
    """
    out: Dict[str, Any] = dict(path=path, hdus=[], error=None)
    try:
        from astropy.io import fits
    except ImportError as error:
        out['error'] = 'astropy is not available: {0}'.format(error)
        return out
    try:
        with fits.open(path, memmap=True, lazy_load_hdus=False) as hdulist:
            for index, hdu in enumerate(hdulist):
                header = [[card.keyword, _card_value(card.value),
                           str(card.comment)] for card in hdu.header.cards]
                is_table = isinstance(hdu, (fits.BinTableHDU,
                                            fits.TableHDU))
                shape = None
                dtype = None
                columns: List[Dict[str, Any]] = []
                if is_table:
                    shape = [int(hdu.header.get('NAXIS2', 0))]
                    columns = [dict(name=col.name, format=str(col.format),
                                    unit=str(col.unit or ''))
                               for col in hdu.columns]
                elif hdu.header.get('NAXIS', 0) > 0:
                    # shape from the header (no data read)
                    naxis = int(hdu.header['NAXIS'])
                    shape = [int(hdu.header.get('NAXIS{0}'.format(it), 0))
                             for it in range(naxis, 0, -1)]
                    dtype = 'BITPIX={0}'.format(hdu.header.get('BITPIX'))
                is_image = (not is_table and shape is not None
                            and len(shape) >= 2)
                out['hdus'].append(dict(index=index, name=hdu.name,
                                        type=type(hdu).__name__,
                                        shape=shape, dtype=dtype,
                                        columns=columns, header=header,
                                        image=is_image, table=is_table))
    except Exception as error:
        out['error'] = '{0}: {1}'.format(type(error).__name__, error)
    return out


def _limits(data: Any, scale: str) -> List[float]:
    """
    Get the display limits of an image

    :param data: numpy array, the finite pixel values (1D)
    :param scale: str, one of SCALES

    :return: list, [vmin, vmax]
    """
    # deferred import (only needed when an image is viewed)
    from aperocore import math as mp
    if scale == 'zscale':
        try:
            from astropy.visualization import ZScaleInterval
            vmin, vmax = ZScaleInterval().get_limits(data)
            return [float(vmin), float(vmax)]
        except Exception as _:
            scale = 'p99'
    if scale == 'p95':
        return [float(v) for v in mp.nanpercentile(data, [2.5, 97.5])]
    if scale == 'minmax':
        return [float(mp.nanmin(data)), float(mp.nanmax(data))]
    # p99 and log
    return [float(v) for v in mp.nanpercentile(data, [0.5, 99.5])]


def image_png(path: str, hdu: int = 0, plane: int = 0,
              scale: str = 'zscale', cmap: str = 'gray') -> bytes:
    """
    Render a png preview of an image HDU

    :param path: str, the FITS file
    :param hdu: int, the HDU index
    :param plane: int, the plane of a cube (first axes beyond 2D are
                  flattened into planes)
    :param scale: str, one of SCALES
    :param cmap: str, one of CMAPS

    :raises FitsViewError: if the HDU is not an image or cannot be read

    :return: bytes, the png image
    """
    # deferred imports (only needed when an image is viewed)
    import numpy as np
    from astropy.io import fits
    import matplotlib
    from aperocore import math as mp
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    if scale not in SCALES:
        scale = 'zscale'
    if cmap not in CMAPS:
        cmap = 'gray'
    try:
        with fits.open(path, memmap=True) as hdulist:
            if not 0 <= hdu < len(hdulist):
                raise FitsViewError('no HDU {0}'.format(hdu))
            data = hdulist[hdu].data
            if data is None or getattr(data, 'ndim', 0) < 2:
                raise FitsViewError('HDU {0} is not an image'.format(hdu))
            if isinstance(hdulist[hdu], (fits.BinTableHDU, fits.TableHDU)):
                raise FitsViewError('HDU {0} is a table'.format(hdu))
            # cubes: flatten leading axes into planes
            if data.ndim > 2:
                cube = data.reshape((-1,) + data.shape[-2:])
                plane = min(max(0, plane), cube.shape[0] - 1)
                image = np.array(cube[plane], dtype=float)
                nplanes = cube.shape[0]
            else:
                image = np.array(data, dtype=float)
                nplanes = 1
    except FitsViewError:
        raise
    except Exception as error:
        raise FitsViewError('{0}: {1}'.format(type(error).__name__, error))
    # bin large images down (block mean, each axis on its own) so the
    #   preview stays small
    fy = int(math.ceil(image.shape[0] / PREVIEW_MAX))
    fx = int(math.ceil(image.shape[1] / PREVIEW_MAX))
    factor = max(fy, fx)
    if factor > 1:
        ny = (image.shape[0] // fy) * fy
        nx = (image.shape[1] // fx) * fx
        block = image[:ny, :nx].reshape(ny // fy, fy, nx // fx, fx)
        with np.errstate(invalid='ignore'):
            image = mp.nanmean(mp.nanmean(block, axis=3), axis=1)
    finite = image[np.isfinite(image)]
    if finite.size == 0:
        raise FitsViewError('image has no finite values')
    if scale == 'log':
        # shift to positive values before the log
        offset = mp.nanmin(finite)
        image = np.log10(image - offset + 1.0)
        finite = image[np.isfinite(image)]
    vmin, vmax = _limits(finite, scale)
    # draw the image with a colour bar
    height, width = image.shape
    aspect = height / max(width, 1)
    fig_width = 8.0
    fig_height = min(max(2.5, fig_width * aspect * 0.9), 12.0)
    fig = plt.figure(figsize=(fig_width, fig_height), dpi=100)
    try:
        frame = fig.add_subplot(111)
        shown = frame.imshow(image, origin='lower', cmap=cmap, vmin=vmin,
                             vmax=vmax, aspect='auto',
                             interpolation='nearest')
        fig.colorbar(shown, ax=frame, fraction=0.04, pad=0.02)
        title = 'HDU {0}'.format(hdu)
        if nplanes > 1:
            title += '  plane {0}/{1}'.format(plane + 1, nplanes)
        if factor > 1:
            title += '  (binned {0}x{1})'.format(fx, fy)
        frame.set_title(title + '  [{0}]'.format(scale), fontsize=10)
        fig.tight_layout()
        buffer = io.BytesIO()
        fig.savefig(buffer, format='png')
    finally:
        plt.close(fig)
    return buffer.getvalue()


def table_rows(path: str, hdu: int = 1, start: int = 0,
               nrows: int = 100) -> Dict[str, Any]:
    """
    Get a page of rows of a table HDU

    :param path: str, the FITS file
    :param hdu: int, the HDU index
    :param start: int, the first row
    :param nrows: int, the number of rows (at most TABLE_MAX_ROWS)

    :raises FitsViewError: if the HDU is not a table

    :return: dict(columns, rows, start, total)
    """
    import numpy as np
    from astropy.io import fits
    nrows = min(max(1, nrows), TABLE_MAX_ROWS)
    try:
        with fits.open(path, memmap=True) as hdulist:
            if not 0 <= hdu < len(hdulist):
                raise FitsViewError('no HDU {0}'.format(hdu))
            table = hdulist[hdu]
            if not isinstance(table, (fits.BinTableHDU, fits.TableHDU)):
                raise FitsViewError('HDU {0} is not a table'.format(hdu))
            total = len(table.data)
            start = min(max(0, start), max(0, total - 1))
            chunk = table.data[start:start + nrows]
            columns = list(table.columns.names)
            rows = []
            for record in chunk:
                row = []
                for value in record:
                    # arrays in a cell are summarised
                    if isinstance(value, np.ndarray):
                        row.append('array{0}'.format(list(value.shape)))
                    elif isinstance(value, (bytes, np.bytes_)):
                        row.append(value.decode(errors='replace'))
                    elif isinstance(value, (np.floating, float)):
                        fvalue = float(value)
                        row.append(fvalue if math.isfinite(fvalue)
                                   else str(fvalue))
                    elif isinstance(value, (np.integer, int)):
                        row.append(int(value))
                    else:
                        row.append(str(value))
                rows.append(row)
    except FitsViewError:
        raise
    except Exception as error:
        raise FitsViewError('{0}: {1}'.format(type(error).__name__, error))
    return dict(columns=columns, rows=rows, start=start, total=total)


def _table_column(table: Any, name: str) -> Any:
    """
    Get the values of one table column (or the row numbers) as floats

    :param table: astropy BinTableHDU / TableHDU, the table
    :param name: str, the column name (case-insensitive) or ROW_COLUMN

    :raises FitsViewError: if the column is unknown or not numeric

    :return: tuple(numpy array of floats, str = the axis label)
    """
    import numpy as np
    # the row number (0-based, like the table index)
    if name == ROW_COLUMN:
        return np.arange(len(table.data), dtype=float), 'row'
    # exact name first, then case-insensitive
    names = list(table.columns.names)
    if name not in names:
        lower = [cname.lower() for cname in names]
        if str(name).lower() not in lower:
            raise FitsViewError('no column {0}'.format(name))
        name = names[lower.index(str(name).lower())]
    try:
        values = np.array(table.data[name], dtype=float)
    except (TypeError, ValueError):
        raise FitsViewError('column {0} is not numeric'.format(name))
    # label with the unit when the column has one
    unit = table.columns[name].unit
    label = '{0} [{1}]'.format(name, unit) if unit else name
    return values, label


def _table_xy(table: Any, xname: str, yname: str) -> Any:
    """
    Get matching x / y values of two table columns (array cells and
    scalar columns are broadcast together, then flattened)

    :param table: astropy BinTableHDU / TableHDU, the table
    :param xname: str, the x column (or ROW_COLUMN)
    :param yname: str, the y column (or ROW_COLUMN)

    :raises FitsViewError: if the columns cannot be paired

    :return: tuple(x, y, xlabel, ylabel) - x / y 1D numpy arrays
    """
    import numpy as np
    xvalues, xlabel = _table_column(table, xname)
    yvalues, ylabel = _table_column(table, yname)
    # a scalar column against an array column: repeat the scalar per cell
    while xvalues.ndim < yvalues.ndim:
        xvalues = xvalues[..., np.newaxis]
    while yvalues.ndim < xvalues.ndim:
        yvalues = yvalues[..., np.newaxis]
    try:
        xvalues, yvalues = np.broadcast_arrays(xvalues, yvalues)
    except ValueError:
        raise FitsViewError('columns {0} and {1} do not have matching '
                            'shapes'.format(xname, yname))
    return xvalues.ravel(), yvalues.ravel(), xlabel, ylabel


def _image_cut(data: Any, axis: str, index: int,
               plane: int) -> Any:
    """
    Get a cut through an image (all y at one x, or all x at one y)

    :param data: numpy array, the image data (1D, 2D, or a cube)
    :param axis: str, 'x' (a column: all y at x=index) or 'y' (a row:
                 all x at y=index)
    :param index: int, the 0-based pixel position of the cut
    :param plane: int, the plane of a cube (leading axes flattened)

    :raises FitsViewError: if the cut is outside the image

    :return: tuple(x, y, xlabel, ylabel, title) - the cut to plot
    """
    import numpy as np
    # 1D data (e.g. a spectrum): plot it as it is
    if data.ndim == 1:
        values = np.array(data, dtype=float)
        pixels = np.arange(values.size, dtype=float)
        return pixels, values, 'pixel', 'value', ''
    title = ''
    # cubes: flatten leading axes into planes (as image_png)
    if data.ndim > 2:
        cube = data.reshape((-1,) + data.shape[-2:])
        plane = min(max(0, plane), cube.shape[0] - 1)
        image = cube[plane]
        title = 'plane {0}/{1}  '.format(plane + 1, cube.shape[0])
    else:
        image = data
    # numpy order is [y, x]
    ny, nx = image.shape
    size = nx if axis == 'x' else ny
    if not 0 <= index < size:
        raise FitsViewError('{0}={1} is outside the image (0-{2})'.format(
            axis, index, size - 1))
    if axis == 'x':
        # a column: every y at this x
        values = np.array(image[:, index], dtype=float)
        xlabel = 'y [pixel]'
    else:
        # a row: every x at this y
        values = np.array(image[index, :], dtype=float)
        xlabel = 'x [pixel]'
    pixels = np.arange(values.size, dtype=float)
    title += '{0} = {1}'.format(axis, index)
    return pixels, values, xlabel, 'value', title


def plot_figure(path: str, hdu: int, mode: str,
                xname: Optional[str] = None, yname: Optional[str] = None,
                axis: str = 'x', index: int = 0, plane: int = 0,
                style: str = 'points') -> Any:
    """
    Make a figure of a table (column vs column) or of an image (a cut
    along x or y) for matplotlib's interactive browser backend

    pyplot is not used: the figure is a plain matplotlib Figure (no
    window, no global figure list).

    :param path: str, the FITS file
    :param hdu: int, the HDU index
    :param mode: str, 'table' or 'image' (see PLOT_MODES)
    :param xname: str or None, table mode: the x column (or ROW_COLUMN)
    :param yname: str or None, table mode: the y column (or ROW_COLUMN)
    :param axis: str, image mode: 'x' (all y at x=index) or 'y' (all x
                 at y=index)
    :param index: int, image mode: the 0-based pixel of the cut
    :param plane: int, image mode: the plane of a cube
    :param style: str, 'points', 'line' or 'both' (see PLOT_STYLES)

    :raises FitsViewError: if the plot cannot be made

    :return: matplotlib Figure, the figure
    """
    # deferred imports (only needed when a plot is made)
    from astropy.io import fits
    from matplotlib.figure import Figure
    if mode not in PLOT_MODES:
        raise FitsViewError('unknown plot mode {0}'.format(mode))
    if axis not in CUT_AXES:
        raise FitsViewError('unknown cut axis {0}'.format(axis))
    fmt, msize = PLOT_STYLES.get(style, PLOT_STYLES['points'])
    try:
        with fits.open(path, memmap=True) as hdulist:
            if not 0 <= hdu < len(hdulist):
                raise FitsViewError('no HDU {0}'.format(hdu))
            ext = hdulist[hdu]
            is_table = isinstance(ext, (fits.BinTableHDU, fits.TableHDU))
            if mode == 'table':
                if not is_table:
                    raise FitsViewError('HDU {0} is not a table'.format(hdu))
                if not xname or not yname:
                    raise FitsViewError('choose an x and a y column')
                outs = _table_xy(ext, str(xname), str(yname))
                xvalues, yvalues, xlabel, ylabel = outs
                title = '{0} vs {1}'.format(ylabel, xlabel)
            else:
                data = None if is_table else ext.data
                if data is None or getattr(data, 'ndim', 0) < 1:
                    raise FitsViewError('HDU {0} is not an image'.format(
                        hdu))
                outs = _image_cut(data, axis, int(index), int(plane))
                xvalues, yvalues, xlabel, ylabel, title = outs
            name = ext.name
    except FitsViewError:
        raise
    except Exception as error:
        raise FitsViewError('{0}: {1}'.format(type(error).__name__, error))
    # draw the plot (sized by the browser later)
    figure = Figure(figsize=(9, 5), dpi=100)
    frame = figure.add_subplot(111)
    frame.plot(xvalues, yvalues, fmt, ms=msize, lw=1)
    frame.set_xlabel(xlabel)
    frame.set_ylabel(ylabel)
    frame.grid(alpha=0.3)
    # file / extension as the figure title, the plot as the axes title
    figure.suptitle('{0}  HDU {1} ({2})'.format(os.path.basename(path), hdu,
                                                name), fontsize=10)
    frame.set_title(title, fontsize=10)
    figure.tight_layout()
    return figure


# =============================================================================
# End of code
# =============================================================================

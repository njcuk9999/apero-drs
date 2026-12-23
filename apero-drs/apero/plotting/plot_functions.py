#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO plotting definitions

All plots come are linked to here via Graph and Plot classes

Created on 2019-10-03 at 10:51

@author: cook
"""
import copy
import os
import warnings
from collections.abc import Iterable
from typing import Any, Dict, Generator, Optional, Tuple, Union

import numpy as np
from astropy import constants as cc
from astropy import units as uu
from scipy import signal

from aperocore.base import base
from aperocore.constants import param_functions
from aperocore import math as mp
from aperocore import drs_lang
from apero.utils import drs_recipe
from apero.base import base as apero_base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'core.plotting.plot_functions.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# Get the text types
textentry = drs_lang.textentry
# Get parameter dictionary class
ParamDict = param_functions.ParamDict
DrsRecipe = drs_recipe.DrsRecipe
# get astropy time module
Time = base.Time
# set up definition storage
definitions = os.path.join(os.path.dirname(__file__), 'definitions.yaml')
# Speed of light
# noinspection PyUnresolvedReferences
speed_of_light_ms = cc.c.to(uu.m / uu.s).value
# noinspection PyUnresolvedReferences
speed_of_light = cc.c.to(uu.km / uu.s).value
# -----------------------------------------------------------------------------


# =============================================================================
# Define plotting class
# =============================================================================
class Graph:
    def __init__(self, name: str, kind: str = 'debug',
                 func: Any = None, filename: Union[str, None] = None,
                 description: Union[str, None] = None,
                 figsize: Union[Tuple[float, float], None] = None,
                 dpi: Union[int, None] = None,
                 onboarding: Optional[Dict[str, Any]] = None) -> None:
        """
        Construct a graph instance (there should be one of these instances for
        each type of graph) these graphs a linked to a plotting function:
            Function(plotter, graph, kwarg)

        :param name: str, the name of the graph (this is how we link to this
                     graph using recipe.plot(name) so must be unique
        :param kind: str, either 'debug' or 'summary'
        :param func: Function, this is the actual plotting function
                     the function must have the following arguments and only the
                     following arguments:
                     Function(plotter, graph, kwarg)
        :param filename: str or None, this overrides the default filename given
                         if set (this includes the aboslute path to the plot)
        :param description: str, for kind=='summary' this is the figure caption
                            that is used
        :param figsize: tuple[int, int], this is the figsize to use for the
                        summary plot saved to disk (kind=='summary')
        :param dpi: int, this is the dots per inch (resolution) for the summary
                    plot save to disk (kind=='summary')
        :param onboarding: optional open-ended metadata for future onboarding
                   inspection or parameter checkpoints; None means
                   unclassified, not irrelevant
        """
        self.name = name
        # set kind
        if kind in ['debug', 'summary', 'show']:
            self.kind = kind
        else:
            self.kind = None
        # set function
        self.func = func
        # storage of filename
        self.filename = filename
        # set the description
        if description is None:
            self.description = self.name
        else:
            self.description = str(description)
        # set the figsize
        if figsize is None:
            self.figsize = (6.4, 4.8)
        else:
            self.figsize = figsize
        # set the dots per inch
        if dpi is None:
            self.dpi = 100
        else:
            self.dpi = dpi
        # Isolate checkpoint metadata from the caller and other graph copies.
        self.onboarding = copy.deepcopy(onboarding)

    @staticmethod
    def from_yaml(name: str, func: Any, yaml_dict: Dict[str, Any]
                  ) -> Union['Graph', None]:
        """
        Create a graph instance from a YAML dictionary
        """
        # deal with no name in yaml dict
        if name not in yaml_dict:
            return None
        # get the yaml entry for this name
        yaml_entry = yaml_dict[name]
        # create a graph instances from the yaml dict
        graph = Graph(name=name,
                      kind=yaml_entry.get('kind', 'debug'),
                      func=func,
                      filename=yaml_entry.get('filename', None),
                      description=yaml_entry.get('description', None),
                      figsize=yaml_entry.get('figsize', None),
                      dpi=yaml_entry.get('dpi', None),
                      onboarding=yaml_entry.get('onboarding'))
        # return the graph instance
        return graph

    def copy(self) -> 'Graph':
        """
        Make a copy of the Graph instance (don't ever want to set values to
        the default ones defined below)

        :return: Graph instance - the copy of this Graph instance
        """
        name = copy.deepcopy(self.name)
        # deep copy other parameters (deep copy as could be string or None)
        kwargs = dict()
        kwargs['kind'] = copy.deepcopy(self.kind)
        kwargs['func'] = self.func
        kwargs['filename'] = copy.deepcopy(self.filename)
        kwargs['description'] = copy.deepcopy(self.description)
        kwargs['figsize'] = copy.deepcopy(self.figsize)
        kwargs['dpi'] = copy.deepcopy(self.dpi)
        kwargs['onboarding'] = self.onboarding
        # return new instance
        return Graph(name, **kwargs)

    def set_filename(self, params: ParamDict, location: str,
                     suffix: Union[str, None] = None) -> None:
        """
        Set the file name for this Graph instance

        :param params: ParamDict, the parameter dictionary of constants
                       (used to get "PID") for the filename
        :param location: str, the aboslute path to the directory where plot
                         should be saved
        :param suffix: str or None, if set adds an additional suffix to the
                       filename

        :return: None, updates self.filename
        """
        # get pid
        pid = params['PID']
        # construct filename
        filename = 'plot_{0}_{1}'.format(self.name, pid)
        # make filename all lowercase
        filename = filename.lower()
        # deal with fiber
        if suffix is not None:
            filename += '_{0}'.format(suffix)
        # construct absolute filename
        self.filename = os.path.join(location, filename)

    def set_figure(self, plotter: 'Plotter',
                   figsize: Union[Tuple[int, int], None] = None,
                   **kwargs: Any) -> Tuple[Any, Any]:
        """
        Set up the figure (should be done before plotting)

        :param plotter: Plotter, the plotting.core.Plotter instance
        :param figsize: tuple or None, if set this is the size of the figure
        :param kwargs: keyword arguments passed to
                       matplotlib.pyplot.plt.subplots

        :return: matplotlib figure and axes (return of plt.subplots)
        """
        # get plt from plotter (for matplotlib set up)
        plt = plotter.plt
        # get figure and frame
        fig, frames = plt.subplots(**kwargs)
        # set figure parameters
        if figsize is None:
            fig.set_size_inches(self.figsize)
        else:
            fig.set_size_inches(figsize)
        # return figure and frames
        return fig, frames

    def set_grid(self, plotter: 'Plotter',
                 figsize: Union[Tuple[int, int], None] = None,
                 **kwargs: Any) -> Tuple[Any, Any]:
        """
        Set up the figure grid (should be done before plotting)

        :param plotter: Plotter, the plotting.core.Plotter instance
        :param figsize: tuple or None, if set this is the size of the figure
        :param kwargs: keyword arguments passed to
                       matplotlib.pyplot.plt.figure().add_gridspec

        :return: matplotlib figure and return of plt.figure.().add_gridspec
        """
        # get plt from plotter (for matplotlib set up)
        plt = plotter.plt
        # get figure and frame
        fig = plt.figure()
        # get grid
        gs = fig.add_gridspec(**kwargs)
        # set figure parameters
        if figsize is None:
            fig.set_size_inches(self.figsize)
        else:
            fig.set_size_inches(figsize)
        # return figure and frames
        return fig, gs


class Plotter:
    """
    Proxy for plotting.core that cannot be imported here as it requires
    this module itself
    """
    params: ParamDict
    recipe: Union[DrsRecipe, None]
    mode: Union[int, None]
    recipename: str
    used_command: str
    plotoption: int
    location: Union[str, None]
    backend: Any
    plt: Any
    matplotlib: Any
    axes_grid1: Any

    def plotstart(self, graph: Graph) -> bool:
        """
        Proxy for plotting.core.Plotter.plotstart

        Find out whether we should start this plot (or skip).

        Bases this on graph.kind and self.plotoption

        :param graph: Graph instances, has atrribute "kind"
        :return: Whether plotting should start.
        """
        _ = self.plt, graph
        return True

    def plotend(self, graph: Graph) -> None:
        """
        Proxy for plotting.core.Plotter.plotend

        Perform the final plotting tasks before properly closing all plots

        :param graph: Graph instance

        :return: None - saves / closes plots
        """
        _ = self.plt, graph

    def plotloop(self,
                 looplist: Union[list, np.ndarray, Iterable]) -> Generator:
        """
        Proxy for core.plotting.Plotter.plotloop
        A generator to loop around plotting instants and ask the user
        whether they want the previous, next, or a specific element in a
        list of iterables

        :param looplist: list, np.array or iterable - the 'list' to generate
                         the asked parameters from

        :return: Generator - yield the value in the list asked for by the user
                 or ends loop if user wishes
        """
        _ = self.plt, looplist
        yield None

    def close_plots(self, loop: bool = False) -> None:
        """
        Proxy for core.plotting.Plotter.close_plots

        Asks the user whether they want to close plots (used in specific
        plot modes where many graphs may need to be closed)

        :param loop: bool, if True this is inside a loop

        :return: None, closes all plots if user selected "Y"
        """
        _ = self.plt, loop

    def _get_matplotlib(self, force: bool = False) -> Any:
        """
        Proxy for core.plotting.Plotter._get_matplotlib
        """
        _ = force
        return self.matplotlib


class CrossCursor(object):
    def __init__(self, frame: Any, color: str = 'r',
                 alpha: float = 0.5) -> None:
        """
        Construct a matplotlib object that updates some text on the plot when
        the cursor is moved (via event "mouse_move") - sets self.txt to blank
        until mouse is moved

        :param frame: matplotlib axis
        :param color: str, the colour of the text
        :param alpha: float, the transparency of the text
                      (0 = clear, 1 = opaque)
        """
        self.frame = frame
        # the horizontal line
        self.lx = frame.axhline(color=color, alpha=alpha)
        # the vertical line
        self.ly = frame.axvline(color=color, alpha=alpha)
        # set up the text box
        bbox = dict(facecolor='white', edgecolor='blue', pad=5.0)
        # text location in axes coords
        self.txt = frame.text(0.8, 0.9, '', horizontalalignment='center',
                              verticalalignment='center', color='blue',
                              transform=frame.transAxes, bbox=bbox)
        # start off the text without values
        self.txt.set_text('x=NaN, y=NaN')

    def mouse_move(self, event: Any) -> None:
        """
        The event for matplotlib to catch (on mouse movement this function is
        called)

        :param event: matplotlib event

        :return: None, updates self.txt
        """
        if not event.inaxes:
            return
        # get the new x and y locations
        x, y = event.xdata, event.ydata
        # update the line positions
        self.lx.set_ydata(y)
        self.ly.set_xdata(x)
        # set the text
        self.txt.set_text('x={0:.2f}, y={1:.2f}'.format(x, y))
        # update canvas
        self.frame.figure.canvas.draw()


class ClickCursor(object):
    def __init__(self, fig: Any, frame: Any) -> None:
        """
        Construct an object that prints to screen when the cursor
        is clicked (via event "mouse_click") - sets self.txt to blank until
        mouse is moved

        :param fig: matplotlib figure
        :param frame: matplotlib frame
        """
        self.fig = fig
        self.frame = frame

    def mouse_click(self, event: Any) -> None:
        """
        The event for matplotlib to catch (on mouse click this function is
        called)

        :param event: matplotlib event

        :return: None, prints text to screen
        """
        # noinspection PyProtectedMember
        if self.fig.canvas.manager.toolbar._active:
            return
        if not event.inaxes:
            return
        # get the new x and y locations
        x, y = event.xdata, event.ydata
        # print the position of the cursor
        margs = [x, y]
        # log: PLOT x={0:.2f}, y={1:.2f}
        print(textentry('40-003-00007', args=margs))


class YesNoButtonGraph:
    def __init__(self, fig: Any, matplotlib: Any) -> None:
        """Initialize a yes/no question prompt attached to a figure.

        :param fig: Matplotlib figure hosting the prompt controls.
        :param matplotlib: Matplotlib module providing pyplot and widgets.
        """
        self.matplotlib = matplotlib
        self.plt = matplotlib.pyplot
        self.fig = fig
        self.response = 'n'
        self.question = ''
        self.yes_button = None
        self.no_button = None

    def add(self, question: str,
            adjust: Union[Dict[str, float], None] = None) -> None:
        """Add the prompt text and response buttons to the figure.

        :param question: Text shown above the response buttons.
        :param adjust: Optional button-layout adjustments.
        """

        # get the button widget
        Button = self.matplotlib.widgets.Button
        # copy the question
        self.question = str(question)
        # Add question text centered above the buttons
        self.fig.text(0.4, 0.08, question, ha='right', va='center',
                      fontsize=12)
        # Move subplots up to leave room for buttons/text
        if adjust is None:
            self.plt.subplots_adjust(bottom=0.4)
        else:
            self.plt.subplots_adjust(**adjust)
        # Define button positions (x, y, width, height)
        yes_ax = self.fig.add_axes([0.42, 0.08, 0.08, 0.05])
        no_ax = self.fig.add_axes([0.52, 0.08, 0.08, 0.05])
        # Create buttons
        self.yes_button = Button(yes_ax, 'Yes', color='lightgreen',  
                                 hovercolor='green')
        self.no_button = Button(no_ax, 'No', color='lightcoral', 
                                hovercolor='red')
        self.yes_button.on_clicked(self.on_yes)
        self.no_button.on_clicked(self.on_no)

    def on_yes(self, event: Any) -> None:
        """Record an affirmative response and close the prompt figure."""
        margs = [self.question]
        # log: {0}: yes
        print(textentry('40-003-00008', args=margs))
        self.response = 'y'
        self.plt.close(self.fig)

    def on_no(self, event: Any) -> None:
        """Record a negative response and close the prompt figure."""
        margs = [self.question]
        # log: {0}: no
        print(textentry('40-003-00009', args=margs))
        self.response = 'n'
        self.plt.close(self.fig)


# =============================================================================
# Define user graph functions
# =============================================================================
def ulegend(frame: Any = None,
            plotter: Union[Plotter, None] = None,
            **kwargs: Any) -> None:
    """
    Filter a legend so we only have unique legend elements that have unique
    text

    :param frame: matplotlib axis
    :param plotter: Plotter instance (from plotting.core)
    :param kwargs: keyword arguments passed to frame.legend

    :return: None, updates the frame.legend
    """
    # deal with no frame set
    if frame is None:
        frame = plotter.plt.gca()
    # get current legends labels and handles
    all_h, all_l = frame.get_legend_handles_labels()
    # storage
    unique_h, unique_l = [], []
    # loop around labels and only keep unique labels
    for it, label in enumerate(all_l):
        if label not in unique_l:
            unique_l.append(label)
            unique_h.append(all_h[it])
    # plot legend
    frame.legend(unique_h, unique_l, **kwargs)


def mc_line(frame: Any, plt: Any, line: Any, x: np.ndarray, y: np.ndarray,
            z: np.ndarray, norm: Union[Any, None] = None,
            cmap: Union[str, None] = None) -> Any:
    """
    Create a line coloured by vector "z"
    From here:
        https://matplotlib.org/3.1.1/gallery/lines_bars_and_markers/
            multicolored_line.html

    :param frame: matplotlib axis
    :param plt: matplotlib.pyplot
    :param line: matplotlib.collections.LineCollection
    :param x: the x data
    :param y: the y data
    :param z: the z data (colour axis)
    :param norm: matplotlib.Normalize 
    :param cmap: str, the colour map to use (from matplotlib)
    
    :return: the update frame (with correctly coloured line collection)
    """
    # deal with no colormap
    if cmap is None:
        cmap = 'viridis'
    # Create a continuous norm to map from data points to colors
    if norm is None:
        norm = plt.Normalize(mp.nanmin(z), mp.nanmax(z))
    # Create a set of line segments so that we can color them individually
    # This creates the points as a N x 1 x 2 array so that we can stack points
    # together easily to get the segments. The segments array for line
    # collection needs to be (numlines) x (points per line) x 2 (for x and y)
    points = np.array([x, y]).T.reshape(-1, 1, 2)
    segments = np.concatenate([points[:-1], points[1:]], axis=1)
    # plot the segments
    lc = line(segments, cmap=cmap, norm=norm)
    # Set the values used for colormapping
    lc.set_array(z)
    # return the line
    return frame.add_collection(lc)


def remove_first_last_ticks(frame: Any, axis: str = 'x') -> Any:
    """
    Remove the first and last axis tick labels from the x axis, y axis or
    both axes 
    
    :param frame: matplotlib axis 
    :param axis: str, the axis to remove the ticks from, must be 'x', 'y', or 
                 'both'
    
    :return: the updated frame
    """

    if axis == 'x' or axis == 'both':
        xticks = frame.get_xticks()
        xticklabels = xticks.astype(str)
        xticklabels[0], xticklabels[-1] = '', ''
        frame.set_xticks(xticks)
        frame.set_xticklabels(xticklabels)
    if axis == 'y' or axis == 'both':
        yticks = frame.get_xticks()
        yticklabels = yticks.astype(str)
        yticklabels[0], yticklabels[-1] = '', ''
        frame.set_xticks(yticks)
        frame.set_xticklabels(yticklabels)
    return frame


def legend_no_alpha(legend: Any) -> None:
    """
    Remove an transparency from the legend lines
    
    :param legend: matplotlib legend instance (or similar)

    :return: None, updates legend instance
    """
    # Guard: nothing to do
    if legend is None:
        return

    # Try several ways to get legend handles in a robust way
    handles = None
    # Common attribute used in some matplotlib versions/examples
    if hasattr(legend, 'legendHandles'):
        try:
            handles = legend.legendHandles
        except Exception:
            handles = None
    # Alternative attribute name
    if handles is None and hasattr(legend, 'legend_handles'):
        try:
            handles = legend.legend_handles
        except Exception:
            handles = None
    # Try using public getter methods
    if handles is None:
        got = []
        try:
            if hasattr(legend, 'get_patches'):
                got.extend(list(legend.get_patches()))
        except Exception:
            pass
        try:
            if hasattr(legend, 'get_lines'):
                got.extend(list(legend.get_lines()))
        except Exception:
            pass
        if got:
            handles = got
    # Fallback: inspect children and select those that look like artists
    if handles is None:
        try:
            children = getattr(legend, 'get_children', lambda: [])()
            handles = [c for c in children if hasattr(c, 'set_alpha')]
        except Exception:
            handles = None

    # If still nothing, give up silently
    if not handles:
        return

    # Ensure handles is iterable
    if not isinstance(handles, (list, tuple)):
        try:
            handles = list(handles)
        except Exception:
            handles = [handles]

    # Set alpha to fully opaque where possible
    for handle in handles:
        try:
            if hasattr(handle, 'set_alpha'):
                handle.set_alpha(1)
        except Exception:
            # ignore any artist that fails
            pass
        # Some legend handles have an associated marker stored in _legmarker
        try:
            if hasattr(handle, '_legmarker'):
                legmarker = getattr(handle, '_legmarker')
                if hasattr(legmarker, 'set_alpha'):
                    legmarker.set_alpha(1)
        except Exception:
            pass


def add_grid(frame: Any) -> None:
    """
    Add grid lines to a frame
    
    :param frame: matplotlib axis
     
    :return: None, updates frame 
    """
    # turn on minor ticks
    frame.minorticks_on()
    # Don't allow the axis to be on top of your data
    frame.grid(which='major', linestyle='-', linewidth='0.5', color='black',
               alpha=0.75, zorder=1)
    frame.grid(which='minor', linestyle=':', linewidth='0.5', color='black',
               alpha=0.5, zorder=0)


def get_arr_limits(*arrays: np.ndarray, plow: float = 1,
                   phigh: float = 99) -> Tuple[float, float]:
    """
    Get the percentile limits of a set of arrays

    :param arrays: list of np.ndarrays
    :param plow: float, the lower perenctile
    :param phigh: float, the upper percentile

    :return: tuple, 1. the lower bound, 2. the upper bound
    """
    low = np.inf
    high = -np.inf

    for array in arrays:

        alow, ahigh = mp.nanpercentile(array, [plow, phigh])

        if alow < low:
            low = alow
        if ahigh > high:
            high = ahigh

    return low, high


# =============================================================================
# After this point all plotting functions
# =============================================================================
# Should have form:
#     def func_name(plotter: Plotter, graph: Graph, kwargs: Dict[str, Any]):
#
#         # ------------------------------------------------------------------
#         # start the plotting process
#         if not plotter.plotstart(graph):
#             return
#         # get variable / data from kwargs
#         x = kwargs.get('x', 'default')
#         # ------------------------------------------------------------------
#         # plot
#         fig, frame = graph.set_figure(plotter)
#         # plot code
#         # ...
#         # ------------------------------------------------------------------
#         # wrap up using plotter
#         plotter.plotend(graph)

# =============================================================================
# Define test plotting functions
# =============================================================================
def graph_test_plot_1(plotter: Plotter, graph: Graph,
                      kwargs: Dict[str, Any]) -> None:
    """
    Graph: Test Plot 1

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    x = kwargs['x']
    y = kwargs['y']
    colour = kwargs['colour']
    # ------------------------------------------------------------------
    # plot
    fig, frame = graph.set_figure(plotter)
    frame.plot(x, y, color=colour, label='test')
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def graph_test_plot_2(plotter: Plotter, graph: Graph,
                      kwargs: Dict[str, Any]) -> None:
    """
    Graph: Test Plot 2

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    orders = kwargs['ord']
    x_arr = kwargs['x']
    y_arr = kwargs['y']
    colour = kwargs.get('colour', 'k')
    # ------------------------------------------------------------------
    # get the plot generator
    generator = plotter.plotloop(orders)
    # prompt to start looper
    plotter.close_plots(loop=True)
    # loop aroun the orders
    for ord_num in generator:
        fig, frame = graph.set_figure(plotter)
        frame.plot(x_arr[ord_num], y_arr[ord_num], color=colour)
        frame.set_title('Order {0}'.format(ord_num))
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(ord_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


# =============================================================================
# Define preprocessing plotting functions
# =============================================================================
def _preprocessing_limits(image: np.ndarray) -> Tuple[float, float]:
    """Find finite robust display limits, including empty and constant maps.

    :param image: diagnostic image sample
    :return: distinct lower and upper display limits
    """
    finite = image[np.isfinite(image)]
    if finite.size == 0:
        return 0.0, 1.0
    lower, upper = mp.nanpercentile(finite, [1, 99])
    if lower == upper:
        upper = lower + max(1.0, abs(lower) * 0.01)
    return float(lower), float(upper)


def plot_preprocessing_maps(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """Render bounded ramp or LED diagnostic maps in detector coordinates.

    :param plotter: owning APERO plotter
    :param graph: registered diagnostic graph
    :param kwargs: images, label keys, detector shape and input basename
    :return: None
    """
    if not plotter.plotstart(graph):
        return
    graph.set_filename(plotter.params, plotter.location,
                       suffix=kwargs['filename'].replace('.', '_'))
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=2,
                                   sharex=True, sharey=True)
    height, width = kwargs['shape']
    extent = (-0.5, width - 0.5, -0.5, height - 0.5)
    for frame, image, label in zip(frames.ravel(), kwargs['images'],
                                    kwargs['labels']):
        lower, upper = _preprocessing_limits(image)
        artist = frame.imshow(image, origin='lower', extent=extent,
                               vmin=lower, vmax=upper, aspect='auto')
        frame.set_title(str(textentry(label)), fontsize=10)
        frame.set_xlabel(str(textentry('40-010-00110')))
        frame.set_ylabel(str(textentry('40-010-00111')))
        fig.colorbar(artist, ax=frame, shrink=0.8)
    title = str(textentry(kwargs['title'])) + '\n' + kwargs['filename']
    fig.suptitle(title, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    plotter.plotend(graph)


def plot_preprocessing_comparison(plotter: Plotter, graph: Graph,
                                  kwargs: Dict[str, Any]) -> None:
    """Compare sampled images across one preprocessing correction stage.

    :param plotter: owning APERO plotter
    :param graph: registered diagnostic graph
    :param kwargs: before/after samples, detector shape and input basename
    :return: None
    """
    if not plotter.plotstart(graph):
        return
    graph.set_filename(plotter.params, plotter.location,
                       suffix=kwargs['filename'].replace('.', '_'))
    before, after = kwargs['before'], kwargs['after']
    difference = after - before
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=2)
    height, width = kwargs['shape']
    extent = (-0.5, width - 0.5, -0.5, height - 0.5)
    combined = np.concatenate([before.ravel(), after.ravel()])
    lower, upper = _preprocessing_limits(combined)
    maps = [before, after, difference]
    labels = ['40-010-00106', '40-010-00107', '40-010-00108']
    for index, (image, label) in enumerate(zip(maps, labels)):
        frame = frames.ravel()[index]
        if index:
            frame.sharex(frames[0, 0])
            frame.sharey(frames[0, 0])
        image_kwargs = dict(origin='lower', extent=extent, aspect='auto')
        if index < 2:
            image_kwargs.update(vmin=lower, vmax=upper)
        else:
            finite = np.abs(difference[np.isfinite(difference)])
            limit = float(mp.nanpercentile(finite, 99)) if finite.size else 1
            limit = max(limit, np.finfo(float).eps)
            image_kwargs.update(vmin=-limit, vmax=limit, cmap='RdBu_r')
        artist = frame.imshow(image, **image_kwargs)
        frame.set_title(str(textentry(label)), fontsize=10)
        frame.set_xlabel(str(textentry('40-010-00110')))
        frame.set_ylabel(str(textentry('40-010-00111')))
        for boundary in range(1, kwargs['amplifiers']):
            position = boundary * width / kwargs['amplifiers'] - 0.5
            frame.axvline(position, color='white', alpha=0.2, lw=0.4)
        fig.colorbar(artist, ax=frame, shrink=0.8)
    frame = frames[1, 1]
    row_step = max(1, (height + 511) // 512)
    rows = np.arange(before.shape[0]) * row_step
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        before_profile = mp.nanmedian(before, axis=1)
        after_profile = mp.nanmedian(after, axis=1)
    frame.plot(rows, before_profile, label=str(textentry(labels[0])))
    frame.plot(rows, after_profile, label=str(textentry(labels[1])))
    frame.set_title(str(textentry('40-010-00109')), fontsize=10)
    frame.set_xlabel(str(textentry('40-010-00111')))
    frame.set_ylabel('ADU/s')
    frame.legend(fontsize=8)
    title_args = [str(textentry(kwargs['title'])), kwargs['filename']]
    title_args.extend(kwargs['invalid'])
    fig.suptitle(str(textentry('40-010-00112', args=title_args)),
                 fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    plotter.plotend(graph)


def plot_preprocessing_qc(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """Display corruption metrics and the actual per-file QC decisions.

    :param plotter: owning APERO plotter
    :param graph: registered diagnostic graph
    :param kwargs: RMS values, threshold, QC columns, shifts and basename
    :return: None
    """
    if not plotter.plotstart(graph):
        return
    graph.set_filename(plotter.params, plotter.location,
                       suffix=kwargs['filename'].replace('.', '_'))
    fig, frames = graph.set_figure(plotter, nrows=1, ncols=2)
    frames[0].bar(np.arange(4), kwargs['rms'])
    frames[0].axhline(kwargs['threshold'], color='crimson', ls='--')
    frames[0].set_xticks(np.arange(4))
    labels = [str(textentry('40-010-00114', args=[index]))
              for index in range(4)]
    frames[0].set_xticklabels(labels)
    frames[0].set_ylabel(str(textentry('40-010-00113')))
    frames[0].set_title(str(textentry('40-010-00115')), fontsize=10)
    frames[1].axis('off')
    names, values, logic, passed = kwargs['qc']
    rows = []
    for name, value, rule, flag in zip(names, values, logic, passed):
        status_key = '40-010-00116' if flag else '40-010-00117'
        rows.append([name, str(value), rule, str(textentry(status_key))])
    header_keys = ['40-010-00124', '40-010-00125', '40-010-00126',
                   '40-010-00127']
    headers = [str(textentry(key)) for key in header_keys]
    table = frames[1].table(cellText=rows, colLabels=headers, loc='center',
                            cellLoc='left')
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.auto_set_column_width([0, 1, 2, 3])
    table.scale(1, 1.8)
    title_args = [kwargs['filename'], *kwargs['shift']]
    fig.suptitle(str(textentry('40-010-00118', args=title_args)),
                 fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    plotter.plotend(graph)


# =============================================================================
# Define dark plotting functions
# =============================================================================
def plot_dark_image_regions(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """
    Graph: Dark image region plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # get matplotlib rectange
    rectangle = plotter.matplotlib.patches.Rectangle
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    image = kwargs['image']
    # get parameters from params
    bxlow = params['CAL.DARK.X_BLUE_LOW']
    bxhigh = params['CAL.DARK.X_BLUE_HIGH']
    bylow = params['CAL.DARK.Y_BLUE_LOW']
    byhigh = params['CAL.DARK.Y_BLUE_HIGH']
    rxlow = params['CAL.DARK.X_RED_LOW']
    rxhigh = params['CAL.DARK.X_RED_HIGH']
    rylow = params['CAL.DARK.Y_RED_LOW']
    ryhigh = params['CAL.DARK.Y_RED_HIGH']
    med = kwargs['med']
    # ------------------------------------------------------------------
    # adjust for backwards limits
    if bxlow > bxhigh:
        bxlow, bxhigh = bxhigh - 1, bxlow - 1
    if bylow > byhigh:
        bylow, byhigh = byhigh - 1, bylow - 1
    # adjust for backwards limits
    if rxlow > rxhigh:
        rxlow, rxhigh = rxhigh - 1, rxlow - 1
    if rylow > ryhigh:
        rylow, ryhigh = ryhigh - 1, rylow - 1
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # plot the image
    clim = (0., 10 * med)
    im = frame.imshow(image, origin='lower', clim=clim, cmap='viridis')
    # plot blue rectangle
    brec = rectangle((bxlow, bylow), bxhigh - bxlow, byhigh - bylow,
                     edgecolor='b', facecolor='None')
    frame.add_patch(brec)
    # plot blue rectangle
    rrec = rectangle((rxlow, rylow), rxhigh - rxlow, ryhigh - rylow,
                     edgecolor='r', facecolor='None')
    frame.add_patch(rrec)
    # add colorbar
    plt.colorbar(im)
    # set title
    frame.set_title('Dark image with red and blue regions')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_dark_histogram(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: Dark Histogram plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    histo_f, edge_f = kwargs['histograms'][0]
    histo_b, edge_b = kwargs['histograms'][1]
    histo_r, edge_r = kwargs['histograms'][2]
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # plot the main histogram
    xf = np.repeat(edge_f, 2)
    #    yf = [0] + list(np.repeat(histo_f*100/np.max(histo_f), 2)) + [0]
    yf = [0] + list(np.repeat(histo_f, 2)) + [0]
    frame.plot(xf, yf, color='green', label='Whole det')
    # plot the blue histogram
    xb = np.repeat(edge_b, 2)
    #    yb = [0] + list(np.repeat(histo_b*100/np.max(histo_b), 2)) + [0]
    yb = [0] + list(np.repeat(histo_b, 2)) + [0]
    frame.plot(xb, yb, color='blue', label='Blue part')
    # plot the red histogram
    xr = np.repeat(edge_r, 2)
    #    yr = [0] + list(np.repeat(histo_r*100/np.max(histo_r), 2)) + [0]
    yr = [0] + list(np.repeat(histo_r, 2)) + [0]
    frame.plot(xr, yr, color='red', label='Red part')
    frame.set_xlabel('ADU/s')
    frame.set_ylabel('Normalised frequency')
    frame.legend()
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_dark_ref_files(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: the dark files used for the reference dark (time, exposure time
    and the time group each file was combined in)

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    table = kwargs['dark_table']
    mjd = np.array(table['MJDATE'], dtype=float)
    exptime = np.array(table['EXPTIME'], dtype=float)
    groups = np.array(table['GROUP'])
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # hours from the first file
    hours = (mjd - np.min(mjd)) * 24.0
    # one colour per time group (each group is median combined first)
    for group in np.unique(groups):
        mask = groups == group
        frame.plot(hours[mask], exptime[mask], marker='o', ls='None',
                   label='group {0} ({1} files)'.format(group,
                                                        np.sum(mask)))
    frame.set_xlabel('Hours since the first dark (MJD {0:.4f})'.format(
        np.min(mjd)))
    frame.set_ylabel('Exposure time [s]')
    frame.set_title('{0} dark files in {1} time groups'.format(
        len(mjd), len(np.unique(groups))))
    if len(np.unique(groups)) <= 12:
        frame.legend(loc=0, fontsize='small')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_dark_ref_image(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: the reference dark (large-scale structure removed) and the
    distribution of its pixel values

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs (single precision keeps the streamed
    #   figure small)
    image = np.array(kwargs['image'], dtype=np.float32)
    # ------------------------------------------------------------------
    # robust colour scale (the median is ~0 once the low-frequency
    #    structure is removed)
    finite = image[np.isfinite(image)]
    if finite.size:
        low, med, high = np.percentile(finite, [1, 50, 99])
    else:
        low, med, high = -1.0, 0.0, 1.0
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=1, ncols=2)
    im = frames[0].imshow(image, origin='lower', cmap='magma', vmin=low,
                          vmax=high, interpolation='nearest')
    plt.colorbar(im, ax=frames[0], fraction=0.046, pad=0.04)
    frames[0].set_title('Reference dark (1st-99th percentile scale)')
    frames[0].set_xlabel('x [pix]')
    frames[0].set_ylabel('y [pix]')
    # histogram of the pixel values (log counts shows the hot-pixel tail)
    if finite.size:
        span = max(high - low, 1e-6)
        bins = np.linspace(low - 2 * span, high + 4 * span, 200)
        frames[1].hist(np.clip(finite, bins[0], bins[-1]), bins=bins,
                       histtype='step', color='k')
    frames[1].set_yscale('log')
    frames[1].axvline(med, color='b', ls='--',
                      label='median {0:.4g}'.format(med))
    frames[1].axvline(high, color='r', ls=':',
                      label='99th percentile {0:.4g}'.format(high))
    frames[1].set_xlabel('Pixel value (as in the reference dark)')
    frames[1].set_ylabel('Number of pixels')
    frames[1].set_title('{0} non-finite pixels'.format(
        int(image.size - finite.size)))
    frames[1].legend(loc=0, fontsize='small')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define badpix plotting functions
# =============================================================================
def plot_badpix_stats(plotter: Plotter, graph: Graph,
                      kwargs: Dict[str, Any]) -> None:
    """
    Graph: the fraction of pixels flagged by each bad-pixel criterion and
    the distribution of the flat-to-smoothed-flat ratio with its cut

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    stats_a = list(kwargs['stats_dark_flat'])
    stats_b = list(kwargs['stats_full'])
    total = float(kwargs['total'])
    flat = np.array(kwargs['flat_image'], dtype=float)
    flat_med = np.array(kwargs['flat_med'], dtype=float)
    cut_ratio = kwargs['cut_ratio']
    illum_cut = kwargs['illum_cut']
    # ------------------------------------------------------------------
    # the criteria (same order as badpix_core.locate_bad_pixels stats)
    labels = ['Hot in dark', 'Flat deviation', 'Non-finite dark',
              'Non-finite flat', 'Dark + flat (any)', 'Full-detector mask',
              'Total']
    values = stats_a + stats_b + [total]
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=1, ncols=2)
    ypos = np.arange(len(values))[::-1]
    frames[0].barh(ypos, values, color='C0')
    for y_it, value in zip(ypos, values):
        frames[0].text(value, y_it, ' {0:.4f} %'.format(value),
                       va='center', fontsize='small')
    frames[0].set_yticks(ypos)
    frames[0].set_yticklabels(labels)
    frames[0].set_xlabel('Fraction of detector pixels [%]')
    frames[0].set_title('Bad pixels by criterion')
    frames[0].set_xlim(0, max(max(values) * 1.35, 1e-3))
    # flat / median-filtered flat for the illuminated pixels (the flat
    #    deviation criterion: |ratio - 1| > cut)
    with warnings.catch_warnings(record=True) as _:
        illum = np.isfinite(flat) & np.isfinite(flat_med) & \
                (flat_med >= illum_cut) & (flat_med != 0)
        ratio = flat[illum] / flat_med[illum]
    if ratio.size:
        bins = np.linspace(1 - 4 * cut_ratio, 1 + 4 * cut_ratio, 200)
        frames[1].hist(np.clip(ratio, bins[0], bins[-1]), bins=bins,
                       histtype='step', color='k')
    frames[1].set_yscale('log')
    for edge in (1 - cut_ratio, 1 + cut_ratio):
        frames[1].axvline(edge, color='r', ls='--')
    frames[1].set_xlabel('Flat / median-filtered flat (illuminated pixels)')
    frames[1].set_ylabel('Number of pixels')
    frames[1].set_title('Flat deviation cut: |ratio - 1| > {0}'.format(
        cut_ratio))
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_badpix_map(plotter: Plotter, graph: Graph,
                    kwargs: Dict[str, Any]) -> None:
    """
    Graph: Bad pixel map plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    badmap = kwargs['badmap']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # plot the map (one byte per pixel keeps the streamed figure small)
    im = frame.imshow(np.array(badmap).astype(np.uint8), origin='lower',
                      cmap='gray_r', vmin=0, vmax=1, interpolation='nearest')
    # add colorbar
    plt.colorbar(im, ax=frame, ticks=[0, 1])
    # set title
    frame.set_title('Bad pixel map (1 = bad, {0:.3f} % of pixels)'.format(
        100 * np.mean(np.array(badmap).astype(bool))))
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define localisation plotting functions
# =============================================================================
def plot_loc_width_regions(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Localisation width regions

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get the arguments from kwargs
    coeffs1 = np.array(kwargs['coeffs1'])
    coeffs2 = np.array(kwargs['coeffs2'])
    # -------------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, ncols=coeffs1.shape[1], nrows=1)
    # -------------------------------------------------------------------------
    str_coeffs = []
    # plot coefficients
    for coeff in range(coeffs1.shape[1]):
        # get string version of coeff
        scoeff = str(coeff)
        # plot this coefficient
        frames[coeff].plot(coeffs1[:, coeff], 'b.', label='first fit')
        frames[coeff].plot(coeffs2[:, coeff], 'r.', label='final fit')
        # add axis labels
        frames[coeff].set(xlabel='Order Number',
                          ylabel='Coefficient $T_{{{' + scoeff + '}}}$')
        frames[coeff].legend(loc=0)
        # construct coefficient string
        str_coeffs += ['$T_{{{' + scoeff + '}}}$']
    # set global title
    title = 'Localisation width calculation per order: {0}'
    plt.suptitle(title.format(' + '.join(str_coeffs)))
    # -------------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_loc_fiber_doublet_parity(plotter: Plotter, graph: Graph,
                                  kwargs: Dict[str, Any]) -> None:
    """
    Graph: Localisation fiber doublet parity plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    index = kwargs['index']
    centers = kwargs['centers']
    residuals = kwargs['residuals']
    cfit = kwargs['fit']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1, sharex='all')
    # ------------------------------------------------------------------
    # plot the centers and the fit
    frames[0].plot(index, centers, 'g.')
    frames[0].plot(index, np.polyval(cfit, index), ls='--', color='red')
    # plot the residuals
    frames[1].plot(index, residuals, 'g.')
    frames[1].axhline(y=0, ls='--', color='red')
    # set axis labels and title
    frames[0].set(xlabel='Nth order', ylabel='y pixel order center',
                  title='Localisation fiber doublet plot')
    frames[1].set(xlabel='Nth order', ylabel='residual to order fit')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_loc_gap_orders(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: Localisation gap between consecutive orders

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    centers = kwargs['centers']
    mask = kwargs['mask']
    fit = kwargs['fit']
    # get difference between the centers
    cdiff = centers[1:] - centers[:-1]
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # ------------------------------------------------------------------
    # plot the orders
    frame.plot(centers[1:], cdiff, 'r.')
    frame.plot(centers[1:][mask], cdiff[mask], 'g.')
    frame.plot(centers[1:], np.polyval(fit, centers[1:]))
    frame.set(xlabel='y position of order',
              ylabel='order-to-order gap in pixels')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_loc_image_fit(plotter: Plotter, graph: Graph,
                       kwargs: Dict[str, Any]) -> None:
    """
    Graph: Localisation image saturation threshold plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    axes_grid1 = plotter.axes_grid1
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    image = kwargs['image']
    coeffs = kwargs['coeffs']
    coeffs_old = kwargs.get('coeffs_old', None)
    threshold = kwargs.get('threshold', None)
    reverse = kwargs.get('reverse', True)
    plot_kind = kwargs['kind']
    offset = kwargs.get('offset', 0.0)
    xlines = kwargs.get('xlines', None)
    ylines = kwargs.get('ylines', None)
    width_coeffs = kwargs.get('width_coeffs', None)
    # get shape
    nbypix, nbxpix = image.shape
    # get x array
    xpix = np.arange(nbxpix)
    # deal with no threshold
    if threshold is None:
        threshold = mp.nanpercentile(image, 95)
    # ------------------------------------------------------------------
    title = 'Localisation for fibers={0}'.format(plot_kind)
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # ------------------------------------------------------------------
    # plot image
    im = frame.imshow(image, origin='lower', clim=(1.0, threshold),
                      cmap='gist_gray', zorder=0, aspect='auto')
    # ------------------------------------------------------------------
    # plot old coeffs
    if coeffs_old is not None:
        for order_num in range(coeffs_old.shape[0]):
            # deal with reverse coefficients
            if reverse:
                cfit = mp.val_cheby(coeffs_old[order_num], xpix + offset,
                                    domain=[0, image.shape[1]])
            # else just fit
            else:
                cfit = mp.val_cheby(coeffs_old[order_num], xpix + offset,
                                    domain=[0, image.shape[1]])
            # plot this orders coefficients
            oldlabel = 'old fit (Norders={0})'.format(coeffs_old.shape[0])
            frame.plot(xpix, cfit, ls='-', color='blue', lw=1,
                       label=oldlabel)
        # if we have old points label the new points "new fit"
        newlabel = 'new fit (Norders={0})'.format(coeffs.shape[0])
    else:
        newlabel = 'fit (Norders={0})'.format(coeffs.shape[0])
    # ------------------------------------------------------------------
    # plot coeffs
    for order_num in range(coeffs.shape[0]):
        # deal with reverse coefficients
        if reverse:
            cfit = mp.val_cheby(coeffs[order_num], xpix + offset,
                                domain=[0, image.shape[1]])
        # else just fit
        else:
            cfit = mp.val_cheby(coeffs[order_num], xpix + offset,
                                domain=[0, image.shape[1]])
        # plot this orders coefficients
        frame.plot(xpix, cfit, ls='--', color='red', lw=1, label=newlabel)
        # plot widths
        if width_coeffs is not None:
            # get the width fit per pixel
            if reverse:
                wfit = mp.val_cheby(width_coeffs[order_num], xpix,
                                    domain=[0, nbxpix])
            else:
                wfit = mp.val_cheby(width_coeffs[order_num], xpix,
                                    domain=[0, nbxpix])
            # plot these on the edge
            frame.plot(xpix, cfit + wfit / 2, ls=':', color='m', lw=1,
                       alpha=0.75, label=newlabel)
            frame.plot(xpix, cfit - wfit / 2, ls=':', color='m', lw=1,
                       alpha=0.75, label=newlabel)
    # ------------------------------------------------------------------
    # plot guide lines
    if xlines is not None:
        for xline in xlines:
            frame.axvline(xline, color='orange', ls=':')
    if ylines is not None:
        for yline in ylines:
            frame.axhline(yline, color='orange', ls=':')
    # set the title
    frame.set(xlim=[0, nbxpix], ylim=[0, nbypix], title=title)
    # ------------------------------------------------------------------
    # only keep unique labels
    ulegend(frame, loc=10, ncol=2)
    # create an axes on the right side of ax. The width of cax will be 5%
    # of ax and the padding between cax and ax will be fixed at 0.05 inch.
    divider = axes_grid1.make_axes_locatable(frame)
    cax = divider.append_axes("right", size="5%", pad=0.05)
    plt.colorbar(im, cax=cax)
    # adjust plot
    plt.subplots_adjust(top=0.95, bottom=0.05, left=0.075, right=0.925)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_loc_im_corner(plotter: Plotter, graph: Graph,
                      kwargs: Dict[str, Any]) -> None:
    """
    Graph: Localisation image "corners" plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    axes_grid1 = plotter.axes_grid1
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    image = kwargs['image']
    coeffs = kwargs['coeffs']
    width_coeffs = kwargs.get('width_coeffs', None)
    fiber = kwargs.get('kind', None)
    # get xpix
    xpix = np.arange(image.shape[1])
    # get zoom values
    xzoom1 = params['CAL.LOC.PLOT_CX_ZOOM1']
    xzoom2 = params['CAL.LOC.PLOT_CX_ZOOM2']
    yzoom1 = params['CAL.LOC.PLOT_CY_ZOOM1']
    yzoom2 = params['CAL.LOC.PLOT_CY_ZOOM2']
    # get number of zooms required
    length = len(xzoom1)
    # get the number of columns
    ncols = int(np.ceil(np.sqrt(length)))
    nrows = int(np.ceil(length / ncols))
    # set up plot
    fig, frames = graph.set_figure(plotter, ncols=ncols, nrows=nrows)
    # loop around col_vals
    for row in range(np.prod(frames.shape)):
        # get the correct frame
        jt, it = row % ncols, row // ncols
        frame = frames[it, jt]
        # deal with out of bounds frames
        if row >= length:
            frame.axis('off')
            continue
        # get limits for zooms
        xmin, xmax = xzoom1[row], xzoom2[row]
        ymin, ymax = yzoom1[row], yzoom2[row]
        # get image zoom
        image_zoom = image[ymin:ymax, xmin:xmax]
        # threshold = percentile
        threshold = mp.nanpercentile(image_zoom, 95)
        # ------------------------------------------------------------------
        # plot image
        im = frame.imshow(image_zoom, origin='lower', vmin=0.0, vmax=threshold,
                          cmap='gist_gray', aspect='auto',
                          extent=[xmin, xmax, ymin, ymax])
        # loop around xarr and yarr and plot
        for order_num in range(coeffs.shape[0]):
            # get ypix
            ypix = mp.val_cheby(coeffs[order_num], xpix,
                                domain=[0, image.shape[1]])
            # plot full fit
            frame.plot(xpix, ypix, linewidth=1, color='red', ls='--', zorder=1)
            # add the width poly + ypix if widths are given
            if width_coeffs is not None:
                # get the width fit
                wfit = mp.val_cheby(width_coeffs[order_num], xpix,
                                    domain=[0, image.shape[1]])
                # plot these on the edge
                frame.plot(xpix, ypix + wfit / 2, ls=':', color='m', lw=1,
                           alpha=0.75)
                frame.plot(xpix, ypix - wfit / 2, ls=':', color='m', lw=1,
                           alpha=0.75)

        # set the limits
        frame.set(xlim=(xmin, xmax), ylim=(ymin, ymax))
        # create an axes on the right side of ax. The width of cax will be 5%
        # of ax and the padding between cax and ax will be fixed at 0.05 inch.
        divider = axes_grid1.make_axes_locatable(frame)
        cax = divider.append_axes("top", size="5%", pad=0.05)
        cb = plt.colorbar(im, cax=cax, orientation='horizontal')
        cb.ax.xaxis.set_ticks_position('top')
    # title (names the fibers, so each fiber group is its own figure)
    title = 'Localisation corners'
    if fiber is not None:
        title += ' for fibers={0}'.format(fiber)
    plt.suptitle(title)
    # adjust plot
    plt.subplots_adjust(top=0.90, bottom=0.05, left=0.075, right=0.925)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_loc_im_regions(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: Localisation image regions plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    mask0 = kwargs['mask0']
    mask1 = kwargs['mask1']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, ncols=1, nrows=1)
    # ------------------------------------------------------------------
    # plot the images
    frame.imshow(mask0, aspect='auto', origin='lower')
    frame.imshow(mask1, alpha=0.5, aspect='auto', origin='lower')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define shape plotting functions
# =============================================================================
def plot_shape_dx(plotter: Plotter, graph: Graph,
                  kwargs: Dict[str, Any]) -> None:
    """
    Graph: Shape dx plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    axes_grid1 = plotter.axes_grid1
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    dx = kwargs['dx']
    dx2 = kwargs['dx2']
    bnum = kwargs['bnum']
    nbanana = kwargs['nbanana']
    fiber = kwargs['fiber']
    # set the zeropoint
    zeropoint = mp.nanmedian(dx)
    # get the sig of dx
    sig_dx = mp.nanmedian(np.abs(dx - zeropoint))
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, ncols=3, nrows=1)
    # set up axis
    frame1, frame2, frame3 = frames
    # ----------------------------------------------------------------------
    # plot dx
    vmin = (-2 * sig_dx) + zeropoint
    vmax = (2 * sig_dx) + zeropoint
    im1 = frame1.imshow(dx, vmin=vmin, vmax=vmax, cmap='viridis',
                        aspect='auto', origin='lower')
    # add colour bar
    divider1 = axes_grid1.make_axes_locatable(frame1)
    cax1 = divider1.append_axes("top", size="10%", pad=0.05)
    cb1 = plt.colorbar(im1, cax=cax1, orientation='horizontal')
    # set colorbar tick positions and label
    cb1.ax.xaxis.set_ticks_position('top')
    cb1.ax.xaxis.set_label_position('top')
    cb1.set_label('dx')
    # set labels and title
    frame1.set(xlabel='width [pix]', ylabel='order number', title='dx')
    # ----------------------------------------------------------------------
    # plot dx2
    vmin = (-2 * sig_dx) + zeropoint
    vmax = (2 * sig_dx) + zeropoint
    im2 = frame2.imshow(dx2, vmin=vmin, vmax=vmax, cmap='viridis',
                        aspect='auto', origin='lower')
    # add colour bar
    divider2 = axes_grid1.make_axes_locatable(frame2)
    cax2 = divider2.append_axes("top", size="10%", pad=0.05)
    cb2 = plt.colorbar(im2, cax=cax2, orientation='horizontal')
    # set colorbar tick positions and label
    cb2.ax.xaxis.set_ticks_position('top')
    cb2.ax.xaxis.set_label_position('top')
    cb2.set_label('dx2')
    # set labels and title
    frame2.set(xlabel='width [pix]', ylabel='order number', title='dx2')
    # ----------------------------------------------------------------------
    # plot diff
    vmin = (-0.5 * sig_dx) + zeropoint
    vmax = (0.5 * sig_dx) + zeropoint
    im3 = frame3.imshow(dx - dx2, vmin=vmin, vmax=vmax, cmap='viridis',
                        aspect='auto', origin='lower')
    # add colour bar
    divider3 = axes_grid1.make_axes_locatable(frame3)
    cax3 = divider3.append_axes("top", size="10%", pad=0.05)
    cb3 = plt.colorbar(im3, cax=cax3, orientation='horizontal')
    # set colorbar tick positions and label
    cb3.ax.xaxis.set_ticks_position('top')
    cb3.ax.xaxis.set_label_position('top')
    cb3.set_label('dx - dx2')
    # set labels and title
    frame3.set(xlabel='width [pix]', ylabel='order number', title='dx - dx2')
    # ----------------------------------------------------------------------
    # title
    # ----------------------------------------------------------------------
    targs = [bnum + 1, nbanana, fiber]
    plt.suptitle('Iteration {0} / {1}  Fiber {2}'.format(*targs))
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_shape_linear_tparams(plotter: Plotter, graph: Graph,
                              kwargs: Dict[str, Any]) -> None:
    """
    Graph: Shape linear transform plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    image = kwargs['image']
    x1 = kwargs['x1']
    x2 = kwargs['x2']
    y1 = kwargs['y1']
    y2 = kwargs['y2']
    # ------------------------------------------------------------------
    # get image shape
    dim1, dim2 = image.shape
    # get calculated parameters
    diffx = x1 - x2
    diffy = y1 - y2
    xrange1 = [0, dim2]
    xrange2 = [0, dim1]
    ylim = np.max([mp.nanmedian(np.abs(diffx)), mp.nanmedian(np.abs(diffy))])
    yrange = [-10 * ylim, 10 * ylim]
    nbins = 50
    pstep = 100
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, ncols=2, nrows=2)
    # set up mean points plot
    mkwargs = dict(color='w', linestyle='None', marker='.')
    # ----------------------------------------------------------------------
    # plot[0,0] x1 vs x1 - x2
    # ----------------------------------------------------------------------
    frames[0, 0].hist2d(x1, diffx, bins=nbins, range=[xrange1, yrange])
    frames[0, 0].set(xlabel='x1', ylabel='x1 - x2')
    # calculate bin mean
    for pbin in range(0, dim2, pstep):
        with warnings.catch_warnings(record=True) as _:
            keep = np.abs(x1 - pbin < nbins)
            nanmed = mp.nanmedian(diffx[keep])
        if np.sum(keep) > 100:
            frames[0, 0].plot([pbin], nanmed, **mkwargs)
    # ----------------------------------------------------------------------
    # plot[0,1] y1 vs x1 - x2
    # ----------------------------------------------------------------------
    frames[0, 1].hist2d(y1, diffx, bins=nbins, range=[xrange2, yrange])
    frames[0, 1].set(xlabel='y1', ylabel='x1 - x2')
    # calculate bin mean
    for pbin in range(0, dim2, pstep):
        with warnings.catch_warnings(record=True) as _:
            keep = np.abs(y1 - pbin < nbins)
            nanmed = mp.nanmedian(diffx[keep])
        if np.sum(keep) > 100:
            frames[0, 0].plot([pbin], nanmed, **mkwargs)
    # ----------------------------------------------------------------------
    # plot[1,0] x1 vs y1 - y2
    # ----------------------------------------------------------------------
    frames[1, 0].hist2d(x1, diffy, bins=nbins, range=[xrange1, yrange])
    frames[1, 0].set(xlabel='x1', ylabel='y1 - y2')
    # calculate bin mean
    for pbin in range(0, dim2, pstep):
        with warnings.catch_warnings(record=True) as _:
            keep = np.abs(x1 - pbin < nbins)
            nanmed = mp.nanmedian(diffy[keep])
        if np.sum(keep) > 100:
            frames[0, 0].plot([pbin], nanmed, **mkwargs)
    # ----------------------------------------------------------------------
    # plot[1,1] y1 vs y1 - y2
    # ----------------------------------------------------------------------
    frames[1, 1].hist2d(y1, diffy, bins=nbins, range=[xrange2, yrange])
    frames[1, 1].set(xlabel='y1', ylabel='y1 - y2')
    # calculate bin mean
    for pbin in range(0, dim2, pstep):
        with warnings.catch_warnings(record=True) as _:
            keep = np.abs(y1 - pbin < nbins)
            nanmed = mp.nanmedian(diffy[keep])
        if np.sum(keep) > 100:
            frames[0, 0].plot([pbin], nanmed, **mkwargs)
    # ----------------------------------------------------------------------
    # title
    # ----------------------------------------------------------------------
    plt.suptitle('Linear transform parameters')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_shape_angle_offset(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """
    Graph: Shape angle offset plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    bnum = kwargs.get('bnum', None)
    nbo = kwargs['nbo']
    nbpix = kwargs['nbpix']
    # get data for plots 1 and 2
    slope_deg_arr = kwargs['slope_deg']
    slope_arr = kwargs['slope']
    skeep_arr = kwargs['skeep']
    xsection_arr = kwargs['xsection']
    ccor_arr = kwargs['ccor']
    ddx_arr = kwargs['ddx']
    dx_arr = kwargs['dx']
    dypix_arr = kwargs['dypix']
    ckeep_arr = kwargs['ckeep']
    fiber = kwargs['fiber']
    width = kwargs['width']
    # get parameters from params
    sorder = params['CAL.SHAPE.PLOT_SORDER']
    nbanana = params['CAL.SHAPE.NUM_ITER']
    # ------------------------------------------------------------------
    # if we have a bnum set get the plot loop generator (around orders)
    if bnum is not None:
        order_gen = plotter.plotloop(np.arange(nbo).astype(int))
        banana_gen = [0]
        banana_numbers = [bnum]
        # prompt to start looper
        plotter.close_plots(loop=True)
    # else we are loop around bnums for a selected order
    else:
        order_gen = [sorder]
        banana_numbers = np.arange(nbanana).astype(int)
        banana_gen = plotter.plotloop(banana_numbers)
        # prompt to start looper
        plotter.close_plots(loop=True)
    # ------------------------------------------------------------------
    # loop around orders
    for order_num in order_gen:
        # iterating the correction, from coarser to finer
        for banana_num in banana_gen:
            # get this iterations banana_numbers
            bnum_it = banana_numbers[banana_num]
            # --------------------------------------------------------------
            # get this iterations parameters
            slope_deg = slope_deg_arr[banana_num][order_num]
            slope = slope_arr[banana_num][order_num]
            s_keep = skeep_arr[banana_num][order_num]
            xsection = xsection_arr[banana_num][order_num]
            ccor = ccor_arr[banana_num][order_num]
            ddx = ddx_arr[banana_num][order_num]
            dx = dx_arr[banana_num][order_num]
            dypix = dypix_arr[banana_num][order_num]
            c_keep = ckeep_arr[banana_num][order_num]
            # --------------------------------------------------------------
            # set up plot
            fig, frames = graph.set_figure(plotter, ncols=2, nrows=1)
            frame1, frame2 = frames
            # title
            title = 'Iteration {0}/{1} - Order {2} Fiber {3}'
            plt.suptitle(title.format(bnum_it + 1, nbanana, order_num, fiber))
            # --------------------------------------------------------------
            # frame 1
            # --------------------------------------------------------------
            frame1.plot(xsection[s_keep], slope_deg[s_keep], color='g',
                        marker='o', ls='None')
            frame1.plot(np.arange(nbpix), slope)
            frame1.set(xlabel='x pixel', ylabel='slope [deg]')
            # --------------------------------------------------------------
            # frame 2
            # --------------------------------------------------------------
            frame2.imshow(ccor, aspect='auto', origin='lower', cmap='viridis')
            frame2.plot(dx - np.min(ddx), dypix, color='r', marker='o',
                        ls='None')
            frame2.plot(dx[c_keep] - np.min(ddx), dypix[c_keep], color='g',
                        marker='o', ls='None')
            frame2.set(ylim=[0.0, width - 1], xlim=[0, len(ddx) - 1])
            # ------------------------------------------------------------------
            # update filename (adding order_num to end)
            sname = 'bnum{0}_order{1}_fiber{2}'
            suffix = sname.format(bnum_it, order_num, fiber)
            graph.set_filename(plotter.params, plotter.location, suffix=suffix)
            # --------------------------------------------------------------
            # wrap up using plotter
            plotter.plotend(graph)


def plot_shape_local_zoom_shift(plotter: Plotter, graph: Graph,
                                kwargs: Dict[str, Any]) -> None:
    """
    Graph: Shape local zoom shift plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    image = kwargs['image']
    simage = kwargs['simage']
    # get zoom values
    zoom1 = params['CAL.SHAPE.LOCAL_PZOOM1']
    zoom2 = params['CAL.SHAPE.LOCAL_PZOOM2']
    # ------------------------------------------------------------------
    # get limits for zooms
    xmin1, xmax1, ymin1, ymax1 = zoom1
    xmin2, xmax2, ymin2, ymax2 = zoom2
    # get the image zoom ins
    image1 = image[ymin1:ymax1, xmin1:xmax1]
    simage1 = simage[ymin1:ymax1, xmin1:xmax1]
    image2 = image[ymin2:ymax2, xmin2:xmax2]
    simage2 = simage[ymin2:ymax2, xmin2:xmax2]
    # threshold = percentile
    threshold1 = mp.nanpercentile(image1, 95)
    threshold2 = mp.nanpercentile(image2, 95)
    # ------------------------------------------------------------------
    skwargs1 = dict(origin='lower', aspect='auto', vmin=0.0, vmax=threshold1,
                    extent=[xmin1, xmax1, ymin1, ymax1])
    skwargs2 = dict(origin='lower', aspect='auto', vmin=0.0, vmax=threshold2,
                    extent=[xmin2, xmax2, ymin2, ymax2])
    # ------------------------------------------------------------------
    # set up plot
    fig1, frames1 = graph.set_figure(plotter, ncols=2, nrows=1,
                                     sharex=True, sharey=True)
    fig2, frames2 = graph.set_figure(plotter, ncols=2, nrows=1,
                                     sharex=True, sharey=True)
    # plot the image zooms
    frames1[0].imshow(image1, **skwargs1)
    frames1[1].imshow(simage1, **skwargs1)
    frames2[0].imshow(image2, **skwargs2)
    frames2[1].imshow(simage2, **skwargs2)
    # set the limits
    frames1[0].set(xlim=(xmin1, xmax1), ylim=(ymin1, ymax1))
    frames1[1].set(xlim=(xmin1, xmax1), ylim=(ymin1, ymax1))
    frames2[0].set(xlim=(xmin2, xmax2), ylim=(ymin2, ymax2))
    frames2[1].set(xlim=(xmin2, xmax2), ylim=(ymin2, ymax2))
    # move y axis
    frames1[1].yaxis.set_ticks_position('right')
    frames2[1].yaxis.set_ticks_position('right')
    # add some titles
    fig1.suptitle('Zoom ({2},{2} to {1},{3})'.format(*zoom1))
    fig2.suptitle('Zoom ({0},{2} to {1},{3})'.format(*zoom2))
    # adjust plot
    fig1.subplots_adjust(top=0.925, bottom=0.05, left=0.1, right=0.9,
                         hspace=0, wspace=0)
    fig2.subplots_adjust(top=0.925, bottom=0.05, left=0.1, right=0.9,
                         hspace=0, wspace=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define flat plotting functions
# =============================================================================
def plot_flat_order_fit_edges(plotter: Plotter, graph: Graph,
                              kwargs: Dict[str, Any]) -> None:
    """
    Graph: Flat order fit edges plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    axes_grid1 = plotter.axes_grid1
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    image1 = kwargs['image1']
    image2 = kwargs['image2']
    order = kwargs.get('order', None)
    coeffs1 = kwargs['coeffs1']
    coeffs2 = kwargs['coeffs2']
    fiber = kwargs['fiber']
    # get dimensions from coeffs
    nbo = coeffs1.shape[0]
    # get parameters from params
    range1_dict = params['CAL.EXT.RANGE1']
    range2_dict = params['CAL.EXT.RANGE2']
    range1 = float(range1_dict[fiber])
    range2 = float(range2_dict[fiber])
    # ------------------------------------------------------------------
    # get order generator
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo).astype(int))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # deal with kind
    xfit1 = np.arange(image1.shape[1])
    xfit2 = np.repeat([image2.shape[1] // 2], image2.shape[1])
    # ------------------------------------------------------------------
    # loop around orders
    for order_num in order_gen:
        # get order coefficients
        ocoeffs1 = coeffs1[order_num]
        ocoeffs2 = coeffs2[order_num]
        # get fit and edge fits (for raw image)
        domain = [0, image1.shape[1]]
        yfit1 = mp.val_cheby(ocoeffs1, xfit1, domain=domain)
        yfitlow1 = mp.val_cheby(ocoeffs1, xfit1, domain=domain) - range1
        yfithigh1 = mp.val_cheby(ocoeffs1, xfit1, domain=domain) + range2
        ylower1 = mp.val_cheby(ocoeffs1, xfit1, domain=domain) - 2 * range1
        yupper1 = mp.val_cheby(ocoeffs1, xfit1, domain=domain) + 2 * range2
        # get fit and edge fits (for straight image)
        yfit2 = mp.val_cheby(ocoeffs2, xfit2, domain=domain)
        yfitlow2 = mp.val_cheby(ocoeffs2, xfit2, domain=domain) - range1
        yfithigh2 = mp.val_cheby(ocoeffs2, xfit2, domain=domain) + range2
        ylower2 = mp.val_cheby(ocoeffs2, xfit2, domain=domain) - 6 * range1
        yupper2 = mp.val_cheby(ocoeffs2, xfit2, domain=domain) + 6 * range2
        # get image bounds
        ymin1 = np.max([np.min(ylower1), 0])
        ymax1 = np.min([np.max(yupper1), image1.shape[0]])
        ymin2 = np.max([np.min(ylower2), 0])
        ymax2 = np.min([np.max(yupper2), image1.shape[0]])

        # need to round these values to integers (to cut image)
        xmin, xmax = 0, image1.shape[1]
        ymin1, ymax1 = int(np.floor(ymin1)), int(np.ceil(ymax1))
        ymin2, ymax2 = int(np.floor(ymin2)), int(np.ceil(ymax2))
        # zoom in on image in this region
        imagezoom1 = image1[ymin1:ymax1]
        imagezoom2 = image2[ymin2:ymax2]
        # set threshold
        threshold1 = mp.nanpercentile(imagezoom1, 95)
        threshold2 = mp.nanpercentile(imagezoom2, 95)
        # ------------------------------------------------------------------
        # set up plot
        fig, frames = graph.set_figure(plotter, ncols=1, nrows=2, sharex=True)
        frame1, frame2 = frames
        # ------------------------------------------------------------------
        # plot image
        im1 = frame1.imshow(imagezoom1, origin='lower', clim=(1.0, threshold1),
                            cmap='gist_gray', zorder=0, aspect='auto',
                            extent=[xmin, xmax, ymin1, ymax1])
        im2 = frame2.imshow(imagezoom2, origin='lower', clim=(1.0, threshold2),
                            cmap='gist_gray', zorder=0, aspect='auto',
                            extent=[xmin, xmax, ymin2, ymax2])
        # ------------------------------------------------------------------
        # plot the fits and fit edges
        frame1.plot(xfit1, yfit1, color='orange', label='fit')
        frame1.plot(xfit1, yfitlow1, ls='--', color='orange', label='fit edge')
        frame1.plot(xfit1, yfithigh1, ls='--', color='orange', label='fit edge')
        frame2.plot(xfit1, yfit2, color='orange', label='fit')
        frame2.plot(xfit1, yfitlow2, ls='--', color='orange', label='fit edge')
        frame2.plot(xfit1, yfithigh2, ls='--', color='orange', label='fit edge')
        # ------------------------------------------------------------------
        # construct title
        title = ('Image fit (before and after straightening) for '
                 'order = {0} fiber = {1}'.format(order_num, fiber))
        # set the limits
        frame1.set(xlim=(0, imagezoom1.shape[1]), ylim=(ymin1, ymax1),
                   title=title)
        frame2.set(xlim=(0, imagezoom2.shape[1]), ylim=(ymin2, ymax2))
        # ------------------------------------------------------------------
        # add legend
        ulegend(frame1, loc=0)
        ulegend(frame2, loc=0)
        # ------------------------------------------------------------------
        # create an axes on the right side of ax. The width of cax will be 5%
        # of ax and the padding between cax and ax will be fixed at 0.05 inch.
        divider1 = axes_grid1.make_axes_locatable(frame1)
        cax1 = divider1.append_axes("right", size="5%", pad=0.05)
        plt.colorbar(im1, cax=cax1)
        divider2 = axes_grid1.make_axes_locatable(frame2)
        cax2 = divider2.append_axes("right", size="5%", pad=0.05)
        plt.colorbar(im2, cax=cax2)
        # adjust plot
        plt.subplots_adjust(top=0.95, bottom=0.05, left=0.075, right=0.925,
                            hspace=0.05)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}_{1}'.format(order_num, fiber)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_flat_blaze_order(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """
    Graph: Flat blaze order plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    e2ds = kwargs['eprops']['E2DSFF']
    blaze = kwargs['eprops']['BLAZE']
    flat = kwargs['eprops']['FLAT']
    fiber = kwargs['fiber']
    nbo = e2ds.shape[0]
    order = kwargs.get('order', None)

    # get order generator
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo).astype(int))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        order_gen = [order]

    # loop around orders
    for order_num in order_gen:
        # get this iterations values
        oe2ds = e2ds[order_num]
        oblaze = blaze[order_num]
        oflat = flat[order_num]
        # get xpix values
        xpix = np.arange(len(oe2ds))
        # ------------------------------------------------------------------
        # set up plot
        gs = dict(height_ratios=[2, 1])
        fig, frames = graph.set_figure(plotter, ncols=1, nrows=2, sharex=True,
                                       gridspec_kw=gs)
        # ------------------------------------------------------------------
        # plot blaze and e2ds
        frames[0].plot(xpix, oe2ds, label='E2DS')
        frames[0].plot(xpix, oblaze, label='Blaze')
        # plot flat
        frames[1].plot(xpix, oflat, label='Flat')
        frames[1].hlines(1, 0, len(oe2ds), color='red', linestyle='--')
        # set title
        title = 'Blaze and Flat (Order {0} Fiber {1})'
        fig.suptitle(title.format(order_num, fiber))
        # set labels
        frames[1].set(xlabel='x pixel position', ylabel='flux',
                      xlim=[-10, len(oe2ds) + 10])
        # add legends
        frames[0].legend(loc=0)
        frames[1].legend(loc=0)
        # ------------------------------------------------------------------
        # adjust plot
        plt.subplots_adjust(top=0.9, bottom=0.1, left=0.05, right=0.95,
                            wspace=0, hspace=0)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}_{1}'.format(order_num, fiber)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_flat_response_order(plotter: Plotter, graph: Graph,
                             kwargs: Dict[str, Any]) -> None:
    """
    Graph: Flat-field response profile per order.

    When ``order`` is None the function loops over every order and draws
    a single panel (d): the full normalised profile with 1-sigma error
    shading.  When ``order`` is an integer two panels are drawn: (d) the
    full profile and (e) a 120-column zoom centred on the order midpoint
    with the 1-sigma envelope shaded more prominently.

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

      - ``flat_response`` (np.ndarray): 2-D array (norders x ncols)
        of flat-response values per order and detector column.
      - ``flat_response_err`` (np.ndarray): 2-D array (norders x ncols)
        of propagated 1-sigma uncertainties matching ``flat_response``.
      - ``fiber`` (str): fiber identifier, used in the plot title.
      - ``order`` (int or None): order index to plot; None loops over
        all orders (single-panel loop), integer gives the two-panel view.

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    flat_response = kwargs['flat_response']
    flat_response_err = kwargs['flat_response_err']
    fiber = kwargs['fiber']
    nbo = flat_response.shape[0]
    ncols = flat_response.shape[1]
    order = kwargs.get('order', None)
    # x axis: detector column positions
    xpix = np.arange(ncols)
    # half-width of the zoom window in panel (e)
    zoom_half = 60

    # get order generator: None means loop over all orders
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo).astype(int))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        order_gen = [order]

    # loop around orders
    for order_num in order_gen:
        # get response and error for this order
        y = flat_response[order_num]
        err = flat_response_err[order_num]
        # normalise by median, ignoring NaNs
        med = mp.nanmedian(y)
        if med == 0 or not np.isfinite(med):
            med = 1.0
        y_norm = y / med
        err_norm = err / med
        # ------------------------------------------------------------------
        if order is None:
            # panel (d) only: full profile, single panel (loop mode)
            fig, frame = graph.set_figure(plotter, ncols=1, nrows=1)
            _plot_response_profile(frame, xpix, y_norm, err_norm,
                                   ncols, panel='d')
            title = 'Flat Response Profile (Order {0} Fiber {1})'
            fig.suptitle(title.format(order_num, fiber))
            plt.subplots_adjust(top=0.9, bottom=0.12,
                                left=0.08, right=0.97)
        else:
            # panels (d) + (e): full + zoom, two rows
            gs = dict(height_ratios=[1, 1])
            fig, frames = graph.set_figure(plotter, ncols=1, nrows=2,
                                           sharex=False,
                                           gridspec_kw=gs)
            # (d) full profile
            _plot_response_profile(frames[0], xpix, y_norm, err_norm,
                                   ncols, panel='d')
            # (e) 120-column zoom centred on the order midpoint
            mid = int(mp.nanmedian(xpix[np.isfinite(y_norm)]))
            lo = max(mid - zoom_half, 0)
            hi = min(mid + zoom_half, ncols)
            zoom = slice(lo, hi)
            _plot_response_zoom(frames[1], xpix[zoom],
                                y_norm[zoom], err_norm[zoom],
                                panel='e')
            title = 'Flat Response Profile (Order {0} Fiber {1})'
            fig.suptitle(title.format(order_num, fiber))
            plt.subplots_adjust(top=0.92, bottom=0.09,
                                left=0.08, right=0.97,
                                hspace=0.35)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}_{1}'.format(order_num, fiber)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def _plot_response_profile(frame: Any, xpix: np.ndarray,
                           y_norm: np.ndarray,
                           err_norm: np.ndarray,
                           ncols: int, panel: str = 'd') -> None:
    """
    Draw the full normalised flat-response profile (order_profile panel d).

    :param frame: matplotlib Axes to draw on
    :param xpix: 1-D array, detector column positions
    :param y_norm: 1-D array, normalised flat response (y / median)
    :param err_norm: 1-D array, normalised 1-sigma error
    :param ncols: int, number of detector columns (sets x-axis limits)
    :param panel: str, panel label used in the title string

    :return: None
    """
    # shade the 1-sigma error envelope
    frame.fill_between(xpix, y_norm - err_norm, y_norm + err_norm,
                       alpha=0.25, label='1-sigma envelope')
    # profile curve
    frame.plot(xpix, y_norm, lw=1.2, label='flat response / median')
    # reference line at unity
    frame.axhline(1.0, color='red', lw=0.8, ls='--')
    # axis limits: clip y to a sensible range around 1
    yfinite = y_norm[np.isfinite(y_norm)]
    if yfinite.size:
        ylo = max(0, mp.nanpercentile(yfinite, 0.5) - 0.05)
        yhi = mp.nanpercentile(yfinite, 99.5) + 0.05
    else:
        ylo, yhi = 0.0, 1.5
    frame.set(xlabel='detector column', ylabel='response / median',
              xlim=[-10, ncols + 10], ylim=[ylo, yhi],
              title='({0}) Profile along the order'.format(panel))
    frame.legend(loc='upper right', fontsize=8)


def _plot_response_zoom(frame: Any, xpix_zoom: np.ndarray,
                        y_zoom: np.ndarray,
                        err_zoom: np.ndarray,
                        panel: str = 'e') -> None:
    """
    Draw the 120-column zoom with propagated error envelope
    (order_profile panel e).

    :param frame: matplotlib Axes to draw on
    :param xpix_zoom: 1-D array, detector column positions for the zoom
    :param y_zoom: 1-D array, normalised flat response in the zoom window
    :param err_zoom: 1-D array, normalised 1-sigma error in the zoom window
    :param panel: str, panel label used in the title string

    :return: None
    """
    # prominently shaded 1-sigma envelope
    frame.fill_between(xpix_zoom,
                       y_zoom - err_zoom,
                       y_zoom + err_zoom,
                       alpha=0.35, label='1-sigma envelope')
    # profile curve on top
    frame.plot(xpix_zoom, y_zoom, lw=1.4,
               label='flat response / median')
    # reference line at unity
    frame.axhline(1.0, color='red', lw=0.8, ls='--')
    frame.set(xlabel='detector column', ylabel='response / median',
              title='({0}) Zoom — 120 columns with 1-sigma '
                    'envelope'.format(panel))
    frame.legend(loc='upper right', fontsize=8)


def plot_flat_edge_orders(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """
    Graph: Plot for the flat edge of orders (qc) plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get the arguments from kwargs
    med = kwargs['med']
    flux_edge = kwargs['flux_edge']
    flux_left = kwargs['flux_left']
    flux_right = kwargs['flux_right']
    norders = kwargs['norders']
    flux_edge_limit = kwargs['flux_edge_limit']
    fiber = kwargs['fiber']
    # -------------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, ncols=2, nrows=1)
    # -------------------------------------------------------------------------
    # plot median
    frames[0].imshow(med.T, aspect='auto', cmap='inferno',
                     interpolation='nearest', origin='lower',
                     extent=[0, norders, 0, med.shape[1]])
    # -------------------------------------------------------------------------
    # add title and labels (frame 1)
    frames[0].set(title='Line list image', xlabel='Order number',
                  ylabel='Pixel position')
    # -------------------------------------------------------------------------
    # plot the flux limits
    frames[1].plot(flux_edge, label='Total edge flux')
    frames[1].plot(flux_left, label='Left edge flux', alpha=0.5)
    frames[1].plot(flux_right, label='Right edge flux', alpha=0.5)
    # -------------------------------------------------------------------------
    # add the limit for QC
    frames[1].axhline(y=flux_edge_limit, linestyle='--', color='r',
                      label='{0}% QC limit'.format(flux_edge_limit * 100))
    # -------------------------------------------------------------------------
    # add title and labels (frame 2)
    frames[1].set(title='Edge flux of each order in the line list',
                  xlabel='Order Number', ylabel='Edge flux')
    frames[1].grid()
    frames[1].legend(loc=0)
    # -------------------------------------------------------------------------
    # full plot changes
    plt.suptitle('Edge flux for fiber = {0}'.format(fiber))
    plt.tight_layout()
    # -------------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = '_{0}'.format(fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define thermal plotting functions
# =============================================================================
def plot_thermal_background(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """
    Graph: Thermal background plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    wavemap = kwargs['wavemap']
    image = kwargs['image']
    thermal = kwargs['thermal']
    torder = kwargs['torder']
    tmask = kwargs['tmask']
    fiber = kwargs['fiber']
    kind = kwargs['kind']
    # get properties from params
    startorder = params['CAL.THERM.PLOT_START_ORDER']
    # correct data for graph
    rwave = np.ravel(wavemap[startorder:])
    rimage = np.ravel(image[startorder:])
    rthermal = np.ravel(thermal[startorder:])
    swave = wavemap[torder, tmask]
    sthermal = thermal[torder][tmask]
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # plot data
    frame.plot(rwave, rimage, color='k', label='input spectrum')
    frame.plot(rwave, rthermal, color='r', label='scaled thermal')
    frame.plot(swave, sthermal, color='b', marker='o', ls='None',
               label='background sample region')
    # set graph properties
    frame.legend(loc=0)
    title = 'Thermal scaled background ({0}Fiber {1})'.format(kind, fiber)
    frame.set(xlabel='Wavelength [nm]', ylabel='Flux', title=title)
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = '{0}'.format(fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define extraction plotting functions
# =============================================================================
def plot_extract_model_background(plotter: Plotter, graph: Graph,
                                  kwargs: Dict[str, Any]) -> None:
    """
    Plot the new science-frame model/background extraction products.

    :param plotter: core plotting instance
    :param graph: plot graph definition
    :param kwargs: plot inputs containing model/background properties

    :return: None, writes the debug plot
    """
    if not plotter.plotstart(graph):
        return
    model_props = kwargs['model_props']
    images = [model_props['SCIENCE_MODEL'],
              model_props['SCI_BKGSUB'],
              model_props['RESIDUAL_NOSHAPE'],
              model_props['MASK_NOSHAPE']]
    titles = ['Science-frame model', 'Background-subtracted science',
              'Science-frame residual', 'Hysteresis mask']
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=2)
    for frame, image, title in zip(frames.flat, images, titles):
        frame.imshow(image, aspect='auto', origin='lower', cmap='viridis')
        frame.set_title(title)
    graph.set_filename(plotter.params, plotter.location,
                       suffix='_model_background')
    plotter.plotend(graph)


def plot_extract_spectral_order(plotter: Plotter, graph: Graph,
                                kwargs: Dict[str, Any]) -> None:
    """
    Graph: extract spectral order plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    e2ds = kwargs['eprops']['E2DSFF']
    blaze = kwargs['eprops']['BLAZE']
    wavemap = kwargs['wave']
    fiber = kwargs['fiber']
    # get optional arguments
    order = kwargs.get('order', None)
    # get size from image
    nbo = e2ds.shape[0]
    # no wavelength solution (quick-look extraction): plot against pixels
    if wavemap is None:
        wavemap = np.tile(np.arange(e2ds.shape[1], dtype=float), (nbo, 1))
        xlabel = 'Pixel'
    else:
        xlabel = 'Wavelength [nm]'
    # get blaze corrected values
    with warnings.catch_warnings(record=True) as _:
        e2dsb = e2ds / blaze
    # ------------------------------------------------------------------
    # get order generator
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo).astype(int))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # loop around order
    for order_num in order_gen:
        # set up plot
        fig, frames = graph.set_figure(plotter, ncols=1, nrows=2, sharex=True)
        # get normalised values
        # e2dsn = e2ds[order_num] / mp.nanmedian(e2ds[order_num])
        e2dsn = e2ds[order_num] / mp.nanmedian(e2ds[order_num])
        blazen = blaze[order_num] / mp.nanmedian(blaze[order_num])
        # plot fits
        # frames[0].plot(wavemap[order_num], e2dsn, label='e2ds')
        frames[0].plot(wavemap[order_num], e2dsn, label='e2dsff')
        frames[0].plot(wavemap[order_num], blazen, label='blaze')
        # plot blaze corrected
        frames[1].plot(wavemap[order_num], e2dsb[order_num], label='e2ds')
        frames[1].plot(wavemap[order_num], e2ds[order_num], label='e2ds')
        # add legends
        frames[0].legend(loc=0)
        frames[1].legend(loc=0)
        # set title labels limits
        title = 'Spectral order {0} fiber {1}'
        frames[0].set(title=title.format(order_num, fiber), ylabel='flux')
        frames[1].set(xlabel=xlabel, ylabel='flux')
        # ------------------------------------------------------------------
        # adjust plot
        plt.subplots_adjust(top=0.9, bottom=0.1, left=0.075, right=0.95,
                            wspace=0, hspace=0)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}_{1}'.format(order_num, fiber)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_extract_s1d(plotter: Plotter, graph: Graph,
                     kwargs: Dict[str, Any]) -> None:
    """
    Graph: extract 1D plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    linecollection = plotter.matplotlib.collections.LineCollection
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    stable = kwargs['props']['S1DTABLE']
    fiber = kwargs['fiber']
    kind = kwargs.get('kind', None)
    # get zoom in parameters from params
    zoom1 = params['CAL.EXT.S1D_PLOT_ZOOM1']
    zoom2 = params['CAL.EXT.S1D_PLOT_ZOOM2']
    # get data from s1d table
    wavemap = stable['wavelength']
    flux = stable['flux']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, ncols=1, nrows=len(zoom1))
    # get the normalised colours based on the full wavelength range
    norm = plt.Normalize(mp.nanmin(wavemap), mp.nanmax(wavemap))
    # loop around frames
    for row in range(len(zoom1)):
        # get bounds
        lowerbound = zoom1[row]
        upperbound = zoom2[row]
        # get frame
        frame = frames[row]
        # mask data between bounds
        mask = (wavemap >= lowerbound) & (wavemap <= upperbound)
        # if first figure add title
        if row == 0:
            if kind is not None:
                title = 'Spectrum {0} (1D) fiber {1}'
            else:
                title = 'Spectrum (1D) fiber {1}'
            frame.set_title(title.format(kind, fiber))
        # plot 1d spectrum
        mc_line(frame, plt, linecollection, wavemap[mask], flux[mask],
                z=wavemap[mask], norm=norm, cmap='jet')
        frame.set_xlim(lowerbound, upperbound)
        # set the y limits to 5 and 95 percentiles (to avoid outliers)
        with warnings.catch_warnings(record=True) as _:
            ylow, yhigh = mp.nanpercentile(flux[mask], [2, 98])
        # only set ylimit if whole region is not NaN
        if np.isfinite(ylow) and np.isfinite(yhigh):
            frame.set_ylim(ylow, yhigh)
        # set the ylabel
        frame.set_ylabel('Flux')
        # if last row then plot x label
        if row == len(zoom1) - 1:
            frame.set_xlabel('Wavelength [nm]')
    # update filename (adding order_num to end)
    if kind is not None:
        suffix = '{0}_{1}'.format(kind.lower(), fiber)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # adjust plot
    plt.subplots_adjust(top=0.9, bottom=0.1, left=0.05, right=0.95)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_extract_s1d_weights(plotter: Plotter, graph: Graph,
                             kwargs: Dict[str, Any]) -> None:
    """
    Graph: extract 1D weights plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    wavemap = kwargs['wave']
    flux = kwargs['flux']
    weight = kwargs['weight']
    kind = kwargs['kind']
    fiber = kwargs.get('fiber', None)
    stype = kwargs['stype']
    # get zoom in parameters from params
    zoom1 = params['CAL.EXT.S1D_PLOT_ZOOM1']
    zoom2 = params['CAL.EXT.S1D_PLOT_ZOOM2']
    # ------------------------------------------------------------------
    # correct data for plotting
    with warnings.catch_warnings(record=True) as _:
        flux1 = flux / mp.nanmedian(flux)
        weight = weight / mp.nanmedian(weight)
        flux2 = (flux / weight) / mp.nanmedian(flux / weight)
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, ncols=1, nrows=len(zoom1))
    # loop around frames
    for row in range(len(zoom1)):
        # get bounds
        lowerbound = zoom1[row]
        upperbound = zoom2[row]
        # get frame
        frame = frames[row]
        # mask data between bounds
        mask = (wavemap >= lowerbound) & (wavemap <= upperbound)
        # plot 1d spectrum
        frame.plot(wavemap[mask], weight[mask], label='weight vector')
        frame.plot(wavemap[mask], flux1[mask], label='prior to division')
        frame.plot(wavemap[mask], flux2[mask], label='after division')
        # add legend (only for first row)
        if row == 0:
            frame.legend(loc=0, ncol=3)
        # set lower bound
        frame.set_xlim(lowerbound, upperbound)
        # set the ylabel
        frame.set_ylabel('Flux')
        # deal with fiber string
        if fiber is None:
            fiberstr = ''
        else:
            fiberstr = 'fiber={0} '.format(fiber)
        # if first row plot title
        if row == 0:
            if stype is not None:
                title = ('Producing the 1D spectrum for {0} '
                         '(before and after with weights) {1}grid={2}')
            else:
                title = ('Producing the 1D spectrum '
                         '(before and after with weights) {1}grid={2}')
            frame.set_title(title.format(stype, fiberstr, kind))
        # if last row then plot x label
        if row == len(zoom1) - 1:
            frame.set_xlabel('Wavelength [nm]')
    # update filename (adding order_num to end)
    suffix = '{0}_{1}'.format(stype.lower(), fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # adjust plot
    plt.subplots_adjust(top=0.9, bottom=0.1, left=0.05, right=0.95)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define wave ea plotting functions
# =============================================================================
def plot_wave_wl_vs_cavity(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wavelength vs cavity length plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    cavity = kwargs['cavity']
    # get vectors from tables
    fp_wave_meas1 = kwargs['fp_wave_meas1']
    fp_wave_meas2 = kwargs['fp_wave_meas2']
    fp_cavity1 = fp_wave_meas1 * kwargs['fp_peak_num_1']
    fp_cavity2 = fp_wave_meas2 * kwargs['fp_peak_num_2']
    orders = kwargs['orders']
    iteration = kwargs.get('iteration', 0)
    # get values from params
    # define the bulk offset to be added to the cavity length
    cavity_pedestal = params['CAL.WAVE.FP.DOPD0']
    # define the wavelength bounds of the instrument
    inst_wavestart = params['CAL.EXT.S1D_WAVESTART']
    inst_waveend = params['CAL.EXT.S1D_WAVEEND']
    # work out residuals (when compared to the model)
    tmp_cavity = mp.val_cheby(cavity, kwargs['fp_wave_ref_2'],
                              domain=[inst_wavestart, inst_waveend])
    res = fp_cavity2 - (tmp_cavity + cavity_pedestal)
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1, sharex=True)
    # ------------------------------------------------------------------
    # plot the fp vs cavity (before)
    frames[0].plot(fp_wave_meas1, fp_cavity1, color='r', marker='.',
                   linestyle='None', alpha=0.4, label='before')
    # plot the fp vs cavity (after)
    frames[0].plot(fp_wave_meas2, fp_cavity2, color='g', marker='.',
                   linestyle='None', alpha=0.4, label='after')
    # plot the residuals
    for order_num in set(orders):
        # get mask for this order
        order_mask = orders == order_num
        # get colour for this order
        if order_num % 2 == 0:
            color = 'purple'
        else:
            color = 'orange'
        # plot
        frames[1].plot(fp_wave_meas2[order_mask], res[order_mask], color=color,
                       marker='.', linestyle='None', alpha=0.5, ms=2)
    # -----------------------------------------------------------------
    # add legend
    frames[0].legend(loc=0)
    # add labels
    frames[0].set(xlabel='Wavelength [nm]', ylabel='Cavity length [nm]')
    frames[1].set(xlabel='Wavelength [nm]',
                  ylabel='Model - Obs Cavity length [nm]')
    # set title
    plt.suptitle('Comparison between guess and final cavity length fit. '
                 'Iteration {0}'.format(iteration))
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_hc_diff_hist(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wavelength HC difference histogram

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    diff_hc = np.array(kwargs['diff_hc'])
    error = np.array(kwargs['error'])
    iteration = kwargs.get('iteration', 0)
    # filter by 5 and 95 percentiles
    low, high = np.percentile(diff_hc, [5, 95])
    mask = (diff_hc > low) & (diff_hc < high)
    # update diff hc and error
    diff_hc = diff_hc[mask]
    error = error[mask]
    # set number of bins
    nbins = 100
    # get nsig
    nsig = diff_hc / error
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=1, ncols=2)
    # ------------------------------------------------------------------
    # plot histogram for hc diff
    frames[0].hist(diff_hc[np.abs(diff_hc) < 500], bins=nbins)
    # add axis labels + title
    frames[0].set(xlabel='Velocity [m/s]', ylabel='Number', title='HC diff')
    # plot histogram for nsig
    frames[1].hist(nsig[np.abs(nsig) < 5], bins=nbins)
    # add axis labels + title
    frames[1].set(xlabel='Sigma', ylabel='Number', title='HC diff / error')
    # plot super title
    plt.suptitle('Iteration {0}'.format(iteration))
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fiber_comparison(plotter: Plotter, graph: Graph,
                               kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution fiber comparison plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    ref_fiber = kwargs['reffiber']
    solutions = kwargs['solutions']
    reference = kwargs['ref']
    order = kwargs.get('order', None)
    # get number of orders and fibers
    nbo = reference['NBO']
    fibers = list(solutions.keys())
    # get the reference fit
    m_wavegrid = reference['WAVEMAP']
    nbxpix = reference['NBPIX']
    xpix = np.arange(nbxpix)
    # ------------------------------------------------------------------
    # get order generator
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo).astype(int))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # loop around orders
    for order_num in order_gen:
        # get the reference spline for this order
        spline1 = mp.iuv_spline(xpix, m_wavegrid[order_num], k=3)
        # ------------------------------------------------------------------
        # set up plot
        fig, frames = graph.set_figure(plotter, nrows=1, ncols=len(fibers))
        # ------------------------------------------------------------------
        for it, fiber in enumerate(fibers):
            # get this fibers lines
            rfpl = solutions[fiber]['FPLINES']
            r_waveref = rfpl['WAVE_REF']
            r_pixel = rfpl['PIXEL_MEAS']
            r_order = rfpl['ORDER']
            r_wavegrid = solutions[fiber]['WAVEMAP']
            # get the spline for this fiber
            spline2 = mp.iuv_spline(xpix, r_wavegrid[order_num], k=3)
            # get the order mask
            good = (r_order == order_num) & np.isfinite(r_pixel)
            # get the x values for the graph
            xvals = r_waveref[good]
            # get the line fit values
            fit1 = spline1(r_pixel[good])
            fit2 = spline2(r_pixel[good])
            # get the y values
            y1vals = speed_of_light * (1 - r_waveref[good] / fit1)
            y2vals = speed_of_light * (1 - r_waveref[good] / fit2)
            # plot
            frames[it].scatter(xvals, y1vals, color='r', s=5,
                               label='Fiber {0}'.format(ref_fiber))
            frames[it].scatter(xvals, y2vals, color='g', s=5,
                               label='Fiber {0}'.format(fiber))
            frames[it].set(title='Order {0} Fiber {1}'.format(order_num, fiber),
                           xlabel='wavelength [nm]',
                           ylabel='dv [km/s]')
            frames[it].legend(loc=0)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_wave_slinky_ew_cov(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:

    """
    Graph: Wave solution fiber comparison plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    gridx = kwargs['gridx']
    gridy = kwargs['gridy']
    coeffs = kwargs['coeffs']
    ew_cov = kwargs['ew_cov']
    fiber = kwargs['fiber']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # Plot covariance and fitted Gaussian
    frame.plot(gridx, gridy, '.', label='Covariance')
    frame.plot(gridx, mp.gauss_floor(gridx, *coeffs), '-', label='Gaussian Fit')
    frame.set_xlabel('Wavelength Distance (nm)')
    frame.set_ylabel('Covariance of Delta V (m/s)^2')
    frame.set_title('Covariance of Delta V vs Wavelength Distance. '
                    'EW Scale Length = {0:.2f} Fiber {1}'
                    ''.format(ew_cov, fiber))
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = 'fiber{0}'.format(fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_slinky_fit(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """Plot the wavelength solution fit for a slinky sequence."""
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    wavegrid = kwargs['wavegrid']
    dv = kwargs['dv']
    orders = kwargs['orders']
    slinky = kwargs['slinky']
    fiber = kwargs['fiber']
    # Fit splines to smoothed data for fine structure extraction
    wave_spline = mp.iuv_spline(slinky[0], slinky[1], k=1, ext=0)
    # Extract fine structure by subtracting smoothed component
    dv_slinky = dv - wave_spline(wavegrid)
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=2, ncols=1,
                                  sharex='all', sharey='all')
    # Plot covariance and fitted Gaussian
    for order_num in np.unique(orders):
        # select just this order
        sel = orders == order_num
        # get colour based on order parity
        if order_num % 2 == 0:
            color = 'orange'
        else:
            color = 'purple'
        # Panel 1: Original data with smoothing curves
        frame[0].plot(wavegrid[sel], dv[sel], '.', color=color)
        frame[0].plot(slinky[0], slinky[1], '-', color='grey', alpha=0.5)
        # Panel 2: Fine structure from original data
        frame[1].plot(wavegrid[sel], dv_slinky[sel], '.', color=color)
    # ------------------------------------------------------------------
    # set labels and titles
    frame[0].set(ylabel='Delta V (m/s)',
                 title='Delta V vs Wavelength. Fiber {0}'.format(fiber))
    frame[1].set(xlabel='Wavelength [nm]', ylabel='Delta V - Slinky (m/s)')
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = 'fiber{0}'.format(fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)

# =============================================================================
# Define wave plotting functions
# =============================================================================
def plot_wave_hc_guess(plotter: Plotter, graph: Graph,
                       kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution HC guess plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    wavemap = kwargs['wave']
    spec = kwargs['spec']
    llprops = kwargs['llprops']
    nbo = kwargs['nbo']
    order = kwargs.get('order', None)
    # ------------------------------------------------------------------
    # get data from llprops
    xfit = llprops['XPIX_INI']
    gfit = llprops['GFIT_INI']
    ofit = llprops['ORD_INI']
    # ------------------------------------------------------------------
    # deal with plot style
    if 'dark' in params['PLOT.CORE.PLOT_STYLE']:
        black = 'white'
    else:
        black = 'black'
    # ------------------------------------------------------------------
    # define spectral order colours
    col1 = [black, 'grey']
    label1 = ['Even order data', 'Odd order data']
    col2 = ['green', 'purple']
    label2 = ['Even order fit', 'Odd order fit']
    # ------------------------------------------------------------------
    # get order generator
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo).astype(int))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, ncols=1, nrows=1)
    # ------------------------------------------------------------------
    # loop around orders
    for order_num in order_gen:
        # set up mask for the order
        ordermask = ofit == order_num
        # keep only lines for this order
        oxfit = xfit[ordermask]
        ogfit = gfit[ordermask]
        # get colours from order parity
        col1_1 = col1[np.mod(order_num, 2)]
        col2_1 = col2[np.mod(order_num, 2)]
        label1_1 = label1[np.mod(order_num, 2)]
        label2_1 = label2[np.mod(order_num, 2)]
        # plot spectrum for order
        frame.plot(wavemap[order_num, :], spec[order_num, :], color=col1_1,
                   label=label1_1)
        # over plot all fits
        for line_it in range(len(oxfit)):
            xpix = oxfit[line_it]
            g2 = ogfit[line_it]
            frame.plot(wavemap[order_num, xpix], g2, color=col2_1,
                       label=label2_1)
        # plot unique legend
        ulegend(frame, plotter, loc=0, fontsize=12)
        # set title and labels
        title = 'Fitted gaussians on spectrum (Order {0})'
        frame.set(title=title.format(order_num),
                  xlabel='Wavelength [nm]', ylabel='Normalized flux')
        # ------------------------------------------------------------------
        # adjust plot
        plt.subplots_adjust(top=0.9, bottom=0.1, left=0.05, right=0.95)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_wave_hc_brightest_lines(plotter: Plotter, graph: Graph,
                                 kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution HC brightest lines plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get the arguments from kwargs
    wavemap = kwargs['wave']
    dv = kwargs['dv']
    mask = kwargs['mask']
    iteration = kwargs['iteration']
    niters = kwargs['niters']
    # -------------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, ncols=1, nrows=1)
    # -------------------------------------------------------------------------
    # plot all lines
    frame.scatter(wavemap[~mask], dv[~mask], color='g', s=5, label='All lines')
    # plot brightest lines
    frame.scatter(wavemap[mask], dv[mask], color='r', s=5, label='Brightest lines')
    # plot legend
    frame.legend(loc=0)
    # plot title and labels
    # plot title and labels
    title = 'Delta-v error for matched lines (Iteration {0} of {1})'
    frame.set(title=title.format(iteration + 1, niters),
              xlabel='Wavelength [nm]', ylabel='dv [m/s]')
    # ------------------------------------------------------------------
    # adjust plot
    plt.subplots_adjust(top=0.9, bottom=0.1, left=0.05, right=0.95)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_hc_tfit_grid(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution HC t-fit grid

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    orders = kwargs['orders']
    wavemap = kwargs['wave']
    recon = kwargs['recon']
    rms = kwargs['rms']
    xgau = kwargs['xgau']
    ew = kwargs['ew']
    iteration = kwargs['iteration']
    niters = kwargs['niters']
    # ------------------------------------------------------------------
    # get all orders
    all_orders = np.unique(orders)
    # calculate dv values
    dv = ((wavemap / recon) - 1) * speed_of_light
    # ------------------------------------------------------------------
    # get colours
    colours = plt.rcParams['axes.prop_cycle'].by_key()['color']
    # repeat colours to match all_orders
    colours = np.tile(colours, len(all_orders))
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, ncols=2, nrows=2)
    # ------------------------------------------------------------------
    # set up axis
    frame1, frame2 = frames[0]
    frame3, frame4 = frames[1]
    # loop around orders
    for order_num in all_orders:
        # identify this orders good values
        good = orders == order_num
        # get colour for this order
        colour = colours[order_num]
        # plot frame1
        frame1.scatter(wavemap[good], dv[good], s=5, color=colour)
        # plot frame2
        frame2.scatter(np.log10(1.0 / rms[good]), dv[good], s=5, color=colour)
        # plot frame3
        frame3.scatter(xgau[good] % 1, dv[good], s=5, color=colour)
        # plot frame4
        frame4.scatter(ew[good], dv[good], s=5, color=colour)
    # set up labels
    frame1.set(xlabel='Wavelength [nm]', ylabel='dv [km/s]')
    frame2.set(xlabel='log_{10}(Line SNR estimate)', ylabel='dv [km/s]')
    frame3.set(xlabel='Modulo pixel position', ylabel='dv [km/s]')
    frame4.set(xlabel='e-width of fitted line', ylabel='dv [km/s]')
    # add title
    plt.suptitle('Iteration {0} of {1}'.format(iteration + 1, niters))
    # ------------------------------------------------------------------
    # adjust plot
    plt.subplots_adjust(top=0.9, bottom=0.1, left=0.05, right=0.95)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_hc_resmap(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution resolution map plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    # get matplotlib rectange
    rectangle = plotter.matplotlib.patches.Rectangle
    # ------------------------------------------------------------------
    n_order_bin = kwargs['n_order_bin']
    n_spatial_bin = kwargs['n_spatial_bin']
    map_dvs = kwargs['map_dvs']
    map_fluxes = kwargs['map_fluxes']
    map_fits = kwargs['map_fits']
    map_res_eff = kwargs['map_res_eff']
    map_lower_ords = kwargs['map_lower_ords']
    map_high_ords = kwargs['map_high_ords']
    map_lower_pix = kwargs['map_lower_pix']
    map_high_pix = kwargs['map_high_pix']
    xlim, ylim = kwargs['xlim'], kwargs['ylim']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=n_order_bin,
                                   ncols=n_spatial_bin, sharex='all',
                                   sharey='all')
    # ------------------------------------------------------------------
    # loop over number of bins in order direction
    for i_order_bin in range(n_order_bin):
        # loop over number of bins in spatial direction
        for i_spatial_bin in range(n_spatial_bin):
            # get the correct frame
            frame = frames[i_order_bin, i_spatial_bin]
            # key for this iteration (order bin + spatial bin)
            mapkey = (i_order_bin, i_spatial_bin)
            # get the correct data
            all_dvs = map_dvs[mapkey]
            all_fluxes = map_fluxes[mapkey]
            fit_fluxes = map_fits[mapkey]
            resolution = map_res_eff[mapkey]

            first_order = map_lower_ords[mapkey]
            last_order = map_high_ords[mapkey]
            first_x = map_lower_pix[mapkey]
            last_x = map_high_pix[mapkey]

            # get labels
            if i_order_bin == 0 and i_spatial_bin == 0:
                label1 = 'residual'
                label2 = 'data'
                label3 = 'fit'
            else:
                label1, label2, label3 = None, None, None

            # plot data
            frame.plot(all_dvs, all_fluxes - fit_fluxes, color='b', marker='.',
                       ms=3, ls='None', alpha=0.1, label=label1)
            frame.plot(all_dvs, all_fluxes, color='g', ms=3, marker='.',
                       ls='None', alpha=0.5, label=label2)
            frame.plot(all_dvs, fit_fluxes, color='r', ls='-', label=label3)
            # set frame limits
            frame.set(xlim=xlim, ylim=ylim)
            # add label in legend (for sticky position)
            largs = [first_order, last_order, first_x, last_x, resolution]
            handle = rectangle((0, 0), 1, 1, fc="w", fill=False,
                               edgecolor='none', linewidth=0)
            label = 'Orders {0}-{1} region={2}-{3} R={4:.0f}'.format(*largs)
            frame.legend([handle], [label], loc=9, fontsize=10)
            # remove white space and some axis ticks
            frame = remove_first_last_ticks(frame, axis='both')
            if i_order_bin == n_order_bin - 1:
                frame.set_xlabel('dv [km/s]')
            if i_spatial_bin == 0:
                frame.set_ylabel('Amp')
    # finally add a figure legend
    legend = fig.legend(loc=8, bbox_to_anchor=(0.5, 0), ncol=3)
    legend_no_alpha(legend)
    # add titles
    plt.suptitle('Line Profiles for resolution grid')
    # adjust spaces between plots
    plt.subplots_adjust(hspace=0, wspace=0, bottom=0.075)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_hc_resmap_old(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution resolution map plot (old)

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    plt = plotter.plt
    # get matplotlib rectange
    rectangle = plotter.matplotlib.patches.Rectangle
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    resmap_size = kwargs['resmap_size']
    map_dvs = kwargs['map_dvs']
    map_lines = kwargs['map_lines']
    map_params = kwargs['map_params']
    res_map = kwargs['res_map']
    nbo = kwargs['nbo']
    nbpix = kwargs['nbpix']
    # get parameters from params
    fit_span = params['CAL.WAVE.HC.RESMAP_DVSPAN']
    xlim = params['CAL.WAVE.HC.RESMAP_XLIM']
    ylim = params['CAL.WAVE.HC.RESMAP_YLIM']
    # ------------------------------------------------------------------
    # bin size in order direction
    bin_order = int(np.ceil(nbo / resmap_size[0]))
    bin_x = int(np.ceil(nbpix / resmap_size[1]))
    # get order and bin range
    order_range = np.arange(0, nbo, bin_order)
    x_range = np.arange(0, nbpix // bin_x)
    # ------------------------------------------------------------------
    # deal with plot style
    if 'dark' in params['PLOT.CORE.PLOT_STYLE']:
        black = 'white'
    else:
        black = 'black'
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=resmap_size[0],
                                   ncols=resmap_size[1], sharex=True,
                                   sharey=True)
    # ------------------------------------------------------------------
    # loop around the order bins
    for order_num in order_range:
        # loop around the x position
        for xpos in x_range:
            # get the correct frame
            frame = frames[order_num // bin_order, xpos]
            # get the correct data
            all_dvs = map_dvs[order_num // bin_order][xpos]
            all_lines = map_lines[order_num // bin_order][xpos]
            params = map_params[order_num // bin_order][xpos]
            resolution = res_map[order_num // bin_order][xpos]
            # get fit data
            xfit = np.linspace(fit_span[0], fit_span[1], 100)
            yfit = mp.gauss_fit_s(xfit, *params)
            # plot data
            frame.scatter(all_dvs, all_lines, color='g', s=5, marker='x')
            frame.plot(xfit, yfit, color=black, ls='--')
            # set frame limits
            frame.set(xlim=xlim, ylim=ylim)
            # add label in legend (for sticky position)
            largs = [order_num, order_num + bin_order - 1, xpos, resolution]
            handle = rectangle((0, 0), 1, 1, fc="w", fill=False,
                               edgecolor='none', linewidth=0)
            label = 'Orders {0}-{1} region={2} R={3:.0f}'.format(*largs)
            frame.legend([handle], [label], loc=9, fontsize=10)
            # remove white space and some axis ticks
            if order_num == 0:
                frame = remove_first_last_ticks(frame, axis='x')
                frame.xaxis.tick_top()
                frame.xaxis.set_label_position('top')
                frame.set_xlabel('dv [km/s]')
            elif order_num == np.max(order_range):
                frame = remove_first_last_ticks(frame, axis='x')
                frame.set_xlabel('dv [km/s]')
            else:
                frame.set_xticklabels([])
            if xpos == 0:
                frame = remove_first_last_ticks(frame, axis='y')
                frame.set_ylabel('Amp')
            elif xpos == np.max(x_range):
                frame = remove_first_last_ticks(frame, axis='y')
                frame.yaxis.tick_right()
                frame.yaxis.set_label_position('right')
                frame.set_ylabel('Amp')
            else:
                frame.set_yticklabels([])
    # add titles
    plt.suptitle('Line Profiles for resolution grid')
    # adjust spaces between plots
    plt.subplots_adjust(hspace=0, wspace=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_littrow_check(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution Littrow check plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get matplotlib imports
    cm = plotter.matplotlib.cm
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    llprops = kwargs['llprops']
    iteration = kwargs['iteration']
    fiber = kwargs['fiber']
    # get values from params
    ylower = -params['CAL.WAVE.LIT.QC_DEV_MAX']
    yupper = params['CAL.WAVE.LIT.QC_DEV_MAX']
    # ------------------------------------------------------------------
    # get data from llprops
    x_cut_points = llprops['X_CUT_POINTS_{0}'.format(iteration)]
    littrow_xx = llprops['LITTROW_XX_{0}'.format(iteration)]
    littrow_yy = llprops['LITTROW_YY_{0}'.format(iteration)]
    # ------------------------------------------------------------------
    # noinspection PyUnresolvedReferences
    colors = cm.rainbow(np.linspace(0, 1, len(x_cut_points)))
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    for it in range(len(x_cut_points)):
        # get x and y data
        xx = littrow_xx[it]
        yy = littrow_yy[it]
        # plot graph
        frame.plot(xx, yy, label='x = {0}'.format(x_cut_points[it]),
                   color=colors[it])
        # get y limits
        if np.min(yy) < ylower:
            ylower = np.min(yy)
        if np.max(yy) > yupper:
            yupper = np.max(yy)
    # set axis labels and title
    title = 'Wavelength Solution Littrow Check {0} fiber {1}'
    frame.set(xlabel='Order number', ylabel='Diff/Littrow [km/s]',
              title=title.format(iteration, fiber))
    # set frame limits
    frame.set(ylim=(ylower, yupper))
    # add legend
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = 'L{0}_{1}'.format(iteration, fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_littrow_extrap(plotter: Plotter, graph: Graph,
                             kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution Littrow extrapolation plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    llprops = kwargs['llprops']
    iteration = kwargs['iteration']
    fiber = kwargs['fiber']
    ydim, xdim = kwargs['image'].shape
    # get data from llprops
    x_cut_points = llprops['X_CUT_POINTS_{0}'.format(iteration)]
    x_points = np.arange(xdim)
    yfit_x_cut = llprops['LITTROW_EXTRAP_{0}'.format(iteration)]
    yfit = llprops['LITTROW_EXTRAP_SOL_{0}'.format(iteration)]
    # ------------------------------------------------------------------
    # deal with plot style
    if 'dark' in params['PLOT.CORE.PLOT_STYLE']:
        black = 'white'
    else:
        black = 'black'
    # colours
    colours = np.tile(['r', 'b', 'g', 'y', 'm', black, 'c'], ydim)
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # loop around the orders and plot each line
    for order_num in range(ydim):
        # plot the solution for all x points
        frame.plot(x_points, yfit[order_num],
                   color=colours[order_num])
        # custom marker
        marker = '$' + str(order_num) + '$'
        # plot the solution at the chosen cut points
        frame.scatter(x_cut_points, yfit_x_cut[order_num],
                      marker=marker, s=75, color=colours[order_num])
    # set title
    title = 'Wavelength Solution Littrow Extrapolation {0} fiber {1}'
    # set axis labels
    frame.set(xlabel='Pixel number', ylabel='Wavelength [nm]',
              title=title.format(iteration, fiber))
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = 'L{0}_{1}'.format(iteration, fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_final_order(plotter: Plotter, graph: Graph,
                             kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP final order plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    llprops = kwargs['llprops']
    fiber = kwargs['fiber']
    iteration = kwargs['iteration']
    selected_order = kwargs['end']
    fpdata = kwargs['fpdata']

    # get data from llprops
    wavemap = llprops['LITTROW_EXTRAP_SOL_{0}'.format(iteration)][selected_order]
    fp_data = fpdata[selected_order]
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # plot
    frame.plot(wavemap, fp_data)
    # set title labels limits
    title = 'spectral order {0} fiber {1} (iteration = {2})'
    frame.set(xlabel='Wavelength [nm]', ylabel='flux',
              title=title.format(selected_order, fiber, iteration))
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = 'order{0}_L{1}_{2}'.format(selected_order, iteration, fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_lwid_offset(plotter: Plotter, graph: Graph,
                             kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP l-width offset plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    llprops = kwargs['llprops']
    # get data from llprops
    fp_m = llprops['FP_M']
    fp_dopd = llprops['FP_DOPD_OFFSET']
    fp_dopd_coeff = llprops['FP_DOPD_OFFSET_COEFF']
    # get fit values
    fp_dopd_fit = np.polyval(fp_dopd_coeff, np.sort(fp_m))
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # plot fits
    frame.scatter(fp_m, fp_dopd, label='Measured')
    frame.plot(np.sort(fp_m), fp_dopd_fit, label='fit', color='red')
    # set title labels limits
    title = 'FP cavity width offset'
    frame.set(xlabel='FP peak number',
              ylabel='Local cavity width offset [micron]',
              title=title)
    # Add legend
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_wave_res(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP wave resolution plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    llprops = kwargs['llprops']
    # get data from llprops
    fp_ll = llprops['FP_LL_POS']
    fp_ll_new = llprops['FP_LL_POS_NEW']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # plot fits
    frame.scatter(fp_ll, fp_ll - fp_ll_new)
    # set title labels limits
    title = 'FP lines wavelength residuals'
    frame.set(xlabel='Initial wavelength [nm]',
              ylabel='New - Initial wavelength [nm]', title=title)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_m_x_res(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP M vs x-res plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    fp_order = kwargs['fp_order']
    fp_xx = kwargs['fp_xx']
    m_vec = kwargs['m_vec']
    xm_mask = kwargs['xm_mask']
    coeff_xm_all = kwargs['coeff_xm_all']
    n_init = kwargs['n_init']
    n_fin = kwargs['n_fin']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    for ord_num in range(n_fin - n_init):
        # create order mask
        ind_ord = np.where(np.concatenate(fp_order).ravel() == ord_num + n_init)
        # get FP line pixel positions for the order
        fp_x_ord = fp_xx[ord_num]
        # get FP line numbers for the order
        m_ord = m_vec[ind_ord]
        # get m(x) mask for the order
        mask = xm_mask[ord_num]
        # get coefficients for the order
        coeff_xm = coeff_xm_all[ord_num]
        # plot residuals
        frame.plot(fp_x_ord[mask], m_ord[mask] -
                   np.polyval(coeff_xm, fp_x_ord[mask]) + 0.01 * ord_num, '.')
    frame.set(xlabel='FP pixel position',
              ylabel='m(x) residuals (shifted +0.01*Order)')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_ipt_cwid_1mhc(plotter: Plotter, graph: Graph,
                               kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP IPT c-width 1/m plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    one_m_d = kwargs['one_m_d']
    d_arr = kwargs['d_arr']
    m_init = kwargs['m_init']
    fit_1m_d_func = kwargs['fit_1m_d_func']
    res_d_final = kwargs['res_d_final']
    dopd0 = kwargs['dopd0']
    # ------------------------------------------------------------------
    # set up plot
    gs = dict(height_ratios=[2, 1])
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1,
                                   gridspec_kw=gs, sharex=True)
    frame1, frame2 = frames
    # ------------------------------------------------------------------
    # plot values
    frame1.plot(one_m_d, d_arr, marker='.')
    # plot initial cavity width value
    frame1.hlines(dopd0 / 2., min(one_m_d), max(one_m_d), label='original d')
    # plot reference peak of reddest order
    frame1.plot(1. / m_init, dopd0 / 2., 'D')
    # plot fit
    frame1.plot(one_m_d, fit_1m_d_func(one_m_d), label='polynomial fit')
    # plot residuals - separate subplot
    frame2.plot(one_m_d, res_d_final, '.')
    # set labels
    frame1.set(ylabel='cavity width d')
    frame2.set(xlabel='1/m', ylabel='residuals [nm]')
    # plot legend
    frame1.legend(loc='best')
    # add title
    fig.suptitle('Interpolated cavity width vs 1/m for HC lines')
    # ------------------------------------------------------------------
    # adjust plot
    fig.subplots_adjust(top=0.9, bottom=0.1, left=0.05, right=0.95,
                        hspace=0, wspace=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_ipt_cwid_llhc(plotter: Plotter, graph: Graph,
                               kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP IPT c-width ll plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    hc_ll = kwargs['hc_ll']
    fp_ll = kwargs['fp_ll']
    fitval = kwargs['fitval']
    d_arr = kwargs['d_arr']
    dopd0 = kwargs['dopd0']
    fiber = kwargs['fiber']
    # ------------------------------------------------------------------
    # set up plot
    gs = dict(height_ratios=[2, 1])
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1,
                                   gridspec_kw=gs, sharex=True)
    frame1, frame2 = frames
    # ------------------------------------------------------------------
    frame1.plot(hc_ll, d_arr, '.')
    # plot initial cavity width value
    frame1.hlines(dopd0 / 2., min(hc_ll), max(hc_ll), label='original d')
    # plot reference peak of reddest order
    frame1.plot(fp_ll[-1][-1], dopd0 / 2., 'D')
    # plot fit
    frame1.plot(hc_ll, fitval, label='polynomial fit')
    # plot residuals - separate subplot
    frame2.plot(hc_ll, d_arr - fitval, '.')
    # set labels
    frame1.set(ylabel='cavity width d')
    frame2.set(xlabel='wavelength', ylabel='residuals [nm]')
    # plot legend
    frame1.legend(loc='best')
    # add title
    fig.suptitle('Interpolated cavity width vs wavelength for HC lines. '
                 'Fiber={0}'.format(fiber))
    # ------------------------------------------------------------------
    # adjust plot
    fig.subplots_adjust(top=0.9, bottom=0.1, left=0.05, right=0.95,
                        hspace=0, wspace=0)
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = fiber
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_ll_diff(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP ll difference plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    cm = plotter.matplotlib.cm
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    llprops = kwargs['llprops']
    n_init = kwargs['n_init']
    n_fin = kwargs['n_fin']
    # get data from llprops
    poly_wave_sol = llprops['POLY_WAVE_SOL']
    fp_ord_new = llprops['FP_ORD_NEW']
    fp_xx_new = llprops['FP_XX_NEW']
    fp_ll_new = llprops['FP_LL_NEW']
    nbxpix = llprops['NBPIX']
    # ------------------------------------------------------------------
    # get colours
    # noinspection PyUnresolvedReferences
    col = cm.rainbow(np.linspace(0, 1, n_fin))
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # loop through the orders
    for ind_ord in range(n_fin - n_init):
        # get parameters for initial wavelength solution
        # order mask
        ord_mask = np.where(fp_ord_new == ind_ord + n_init)
        # get FP line pixel positions for the order
        fp_x_ord = fp_xx_new[ord_mask]
        # derive FP line wavelengths using initial solution
        fp_ll_orig = mp.val_cheby(poly_wave_sol[ind_ord + n_init], fp_x_ord,
                                  domain=[0, nbxpix])
        # get new FP line wavelengths for the order
        fp_ll_new_ord = fp_ll_new[ord_mask]
        # plot old-new wavelengths
        frame.plot(fp_x_ord, fp_ll_orig - fp_ll_new_ord + 0.001 * ind_ord,
                   marker='.', color=col[ind_ord],
                   label='order ' + str(ind_ord))
    # define labels
    ylabel = ('FP old-new wavelength difference [nm] '
              '(shifted +0.001 per order)')
    frame.set(xlabel='FP peak position [pix]', ylabel=ylabel)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_multi_order(plotter: Plotter, graph: Graph,
                             kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP multi-order plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    hc_ll = kwargs['hc_ll']
    hc_ord = kwargs['hc_ord']
    hcdata = kwargs['hcdata']
    wave_map = kwargs['wave']
    n_plot_init = kwargs['init']
    n_fin = kwargs['fin']
    nbo = kwargs['nbo']
    # compute final plotting order
    n_plot_fin = np.min([n_plot_init + nbo, n_fin])
    # ------------------------------------------------------------------
    # deal with plot style
    if 'dark' in params['PLOT.CORE.PLOT_STYLE']:
        black = 'white'
    else:
        black = 'black'
    # define colours and line types for alternate order fitted lines
    col = [black, 'grey']
    lty = ['--', ':']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    for order_num in range(n_plot_init, n_plot_fin):
        # select lines for the order
        hc_ll_plot = hc_ll[hc_ord == order_num]
        # get colour and style from order parity
        col_plot = col[np.mod(order_num, 2)]
        lty_plot = lty[np.mod(order_num, 2)]

        # log hc data
        with warnings.catch_warnings(record=True) as _:
            loghcdata = np.log10(hcdata[order_num])
        # plot hc spectra
        frame.plot(wave_map[order_num], loghcdata)
        # plot used HC lines
        frame.vlines(hc_ll_plot, 0, mp.nanmax(loghcdata),
                     color=col_plot, linestyles=lty_plot)
        # set axis labels
    frame.set(xlabel='Wavelength [nm]', ylabel='log_{10}(Normalised flux)',
              title='HC spectra + used HC lines')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_fp_single_order(plotter: Plotter, graph: Graph,
                              kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution FP single-order plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    llprops = kwargs['llprops']
    order = kwargs.get('order', None)
    hcdata = kwargs['hcdata']
    # get data from llprops
    all_lines = llprops['ALL_LINES_1']
    wavemap = llprops['LL_OUT_2']
    # get number of orders
    nbo = llprops['LL_OUT_2'].shape[0]
    # ------------------------------------------------------------------
    # get order generator
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo).astype(int))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # loop around orders
    for order_num in order_gen:
        # ------------------------------------------------------------------
        # set up plot
        fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
        # ------------------------------------------------------------------
        # get the maximum point for this order
        maxpoint = mp.nanmax(hcdata[order_num])
        # plot order and flux
        frame.plot(wavemap[order_num], hcdata[order_num], label='HC Spectrum')
        # loop around lines in order
        for it in range(0, len(all_lines[order_num])):
            # get x and y
            x = all_lines[order_num][it][0] + all_lines[order_num][it][3]
            ymaxi = all_lines[order_num][it][2]
            # log ydata
            with warnings.catch_warnings(record=True) as _:
                logydata = np.log10(ymaxi)
            # plot lines to their corresponding amplitude
            frame.vlines(x, 0, logydata, color='m', label='fitted lines')
            # plot lines to the top of the figure
            frame.vlines(x, 0, np.log10(maxpoint), color='gray',
                         linestyles='dotted')
        # plot
        ulegend(frame, plotter, loc=0)
        # set limits and title
        title = 'Order {0}'.format(order_num)
        frame.set(xlabel='Wavelength', ylabel='Flux', title=title)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_waveref_expected(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution reference expected plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    orders = kwargs['orders']
    wavemap = kwargs['wavemap']
    diff = kwargs['diff']
    fiber = kwargs['fiber']
    fibtype = kwargs['fibtype']
    nbo = kwargs['nbo']
    iteration = kwargs.get('iteration', None)
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    for order_num in range(nbo):
        # get order mask
        omask = order_num == orders
        # do not continue if we have no lines in order
        if np.sum(omask) == 0:
            continue
        # ------------------------------------------------------------------
        # do not plot outliers in diff
        low, high = mp.nanpercentile(diff[omask], [1, 99])
        pmask = (diff[omask] > low) & (diff[omask] < high)
        # ------------------------------------------------------------------
        # plot points
        frame.scatter(wavemap[omask][pmask], diff[omask][pmask], s=5)
    # add title (with or without iteration)
    if iteration is not None:
        if isinstance(iteration, int) or isinstance(iteration, float):
            title = 'Velocity difference Fiber {0} Type {1} (Iteration = {2})'
        else:
            title = 'Velocity difference Fiber {0} Type {1} ({2})'
    else:
        title = 'Velocity difference Fiber {0} Type {1}'
    # set labels
    frame.set(xlabel='Wavelength [nm]', ylabel='Velocity difference [m/s]',
              title=title.format(fiber, fibtype, iteration))
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = 'mode{0}_fiber{1}'.format(fibtype, fiber)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wave_ord_bad(plotter: Plotter, graph: Graph,
                      kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave solution reference "what went wrong" peak-fitting plot.

    Loops around the orders where fewer than frac_min of the expected
    lines were accepted by the peak fitting and shows (one order per
    figure) the spectrum, every guess and every fit attempted, and the
    position / width / significance criteria used to accept a line.

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from
                   - ord_fit_dict: dict, per-order fit history keyed by
                     order number (flux, wave, lines, valid_lines,
                     n_expected)
                   - fiber: str, the fiber name
                   - fibtype: str, the fiber DPRTYPE
                   - is_hc: bool, True for HC (gaussian) fits, False for
                     FP (airy) fits
                   - hc_ewid: float, the HC guess FWHM [pixels]
                   - nsig_min: float, the minimum line significance
                   - iteration: int/str/None, the iteration identifier
                   - frac_min: float, fraction of expected lines below
                     which an order is plotted (default 0.5)
                   - order: int/None, plot a single order if set
                   - fit_params: dict/None, input parameter name -> value
                     shown as a table below the legend (only the HC or
                     FP parameters relevant to this fiber type)

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    ord_fit_dict = kwargs['ord_fit_dict']
    fiber = kwargs['fiber']
    fibtype = kwargs['fibtype']
    is_hc = kwargs['is_hc']
    hc_ewid = kwargs['hc_ewid']
    nsig_min = kwargs['nsig_min']
    iteration = kwargs.get('iteration', None)
    frac_min = kwargs.get('frac_min', 0.5)
    order = kwargs.get('order', None)
    fit_params = kwargs.get('fit_params', None)
    # ------------------------------------------------------------------
    # colour / label for every line status (order sets legend order)
    status_props = dict(valid=('g', 'valid'),
                        fail_pos=('r', 'fail: position (cond1)'),
                        fail_width=('m', 'fail: width (cond2)'),
                        fail_pos_width=('darkred',
                                        'fail: position + width'),
                        fit_nan=('orange', 'fail: fit NaN'),
                        fit_error=('brown', 'fail: fit did not converge'),
                        non_finite=('c', 'skip: NaN flux'),
                        too_few_points=('y', 'skip: too few points'),
                        out_of_bounds=('k', 'skip: off order edge'),
                        unknown=('gray', 'unknown'))
    # select the model used for the guess / fit
    if is_hc:
        model_func = mp.gauss_fit_s
    else:
        model_func = mp.ea_airy_function
    # width limits applied by the cond2 criteria (as a ratio)
    if is_hc:
        width_lims = [0.5, 2.0]
        wlabel = 'FWHM / guess FWHM'
    else:
        width_lims = [0.5, 1.5]
        wlabel = 'period / wfit'
    # ------------------------------------------------------------------
    # find the orders with fewer than frac_min of the expected lines
    bad_orders = []
    for order_num in sorted(ord_fit_dict.keys()):
        oprops = ord_fit_dict[order_num]
        # orders with no expected lines cannot be "bad"
        if oprops['n_expected'] == 0:
            continue
        # flag orders with too few valid lines
        if oprops['valid_lines'] < frac_min * oprops['n_expected']:
            bad_orders.append(order_num)
    # deal with a specific order requested
    if order is not None:
        bad_orders = [order]
    # nothing to plot (all orders are fine)
    if len(bad_orders) == 0:
        return
    # ------------------------------------------------------------------
    # get order generator
    if order is None:
        order_gen = plotter.plotloop(np.array(bad_orders).astype(int))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # loop around the bad orders
    for order_num in order_gen:
        # get this orders fit history
        oprops = ord_fit_dict[order_num]
        flux = oprops['flux']
        owave = oprops['wave']
        lines = oprops['lines']
        xpix = np.arange(len(flux))

        # map (fractional) pixel positions onto the input wavemap [nm]
        def to_wave(xvals: Any) -> Any:
            """
            Convert pixel position(s) to wavelength using the input
            wavemap of this order.

            :param xvals: float or numpy array, pixel position(s)

            :return: float or numpy array, wavelength(s) [nm]
            """
            return np.interp(xvals, xpix, owave)
        # ------------------------------------------------------------------
        # set up plot (spectrum + position, width and nsig panels)
        gkwargs = dict(height_ratios=[3, 1, 1, 1])
        fig, frames = graph.set_figure(plotter, nrows=4, ncols=1,
                                       sharex=True, gridspec_kw=gkwargs)
        frame0, frame1, frame2, frame3 = frames
        # transform: x in data units, y in axes units (for marker rugs)
        xtrans0 = frame0.get_xaxis_transform()
        # ------------------------------------------------------------------
        # panel 0: spectrum with all guesses and fits
        # ------------------------------------------------------------------
        frame0.plot(owave, flux, color='0.3', lw=0.8, ds='steps-mid',
                    label='spectrum', zorder=1)
        # legend proxies for the line styles / shading used below
        frame0.plot([], [], color='tab:blue', ls='--', lw=0.7,
                    label='guess (v = guess centre)')
        frame0.plot([], [], color='k', lw=1.0,
                    label='fit (o = fit centre, colour = outcome)')
        frame0.fill_between([], [], color='0.5', alpha=0.25,
                            label='fit window of rejected line '
                                  '(colour = reason)')
        frame0.plot([], [], color='k', marker='.', ls='None', ms=4,
                    label='window data of rejected line')
        # counter for each status (for the summary text)
        counts = dict()
        # storage for the diagnostic panels (lines with a finite fit)
        dxs, dys, wys, nys, cols = [], [], [], [], []
        # storage for lines without a finite fit (rug in lower panels)
        nofit_x, nofit_cols = [], []
        # loop around every expected line
        for line in lines:
            # get the colour and label for this status
            status = line['status']
            counts[status] = counts.get(status, 0) + 1
            colour, slabel = status_props.get(status, status_props['unknown'])
            # mark every expected line at the top (colour = outcome)
            frame0.plot(to_wave(line['xref']), 0.97, marker='v', ms=6,
                        color=colour, ls='None', transform=xtrans0,
                        label=slabel, zorder=6)
            # mark the expected position of the line
            frame0.axvline(to_wave(line['xref']), color=colour, ls=':', lw=0.5,
                           alpha=0.5, zorder=0)
            # get the fit parameters (None if never fit)
            popt = line['popt']
            has_fit = popt is not None and np.all(np.isfinite(popt))
            # lines without a usable fit go to the lower-panel rugs
            if not has_fit:
                nofit_x.append(to_wave(line['xref']))
                nofit_cols.append(colour)
            # skip lines that never had a fit window
            if line['index'] is None:
                continue
            # rejected lines: shade window and show the data fitted
            if status != 'valid':
                frame0.axvspan(to_wave(line['index'][0]),
                               to_wave(line['index'][-1]), color=colour,
                               alpha=0.12, zorder=0)
                frame0.plot(to_wave(line['index']), line['ypix'],
                            marker='.', ms=4, color=colour, ls='None',
                            zorder=3)
            # fine grid for the guess / fit models
            xfine = np.linspace(line['index'][0], line['index'][-1],
                                10 * len(line['index']))
            # plot the initial guess
            if line['guess'] is not None:
                gmodel = model_func(xfine, *line['guess'])
                frame0.plot(to_wave(xfine), gmodel, color='tab:blue', ls='--',
                            lw=0.7, alpha=0.8, zorder=2)
                # mark the guess centre at the guess peak height
                gx0 = np.array([line['guess'][1]])
                frame0.plot(to_wave(gx0), model_func(gx0, *line['guess']),
                            marker='v', ms=4, color='tab:blue', ls='None',
                            zorder=3)
            # plot the fit (if it produced finite parameters)
            if has_fit:
                fmodel = model_func(xfine, *popt)
                frame0.plot(to_wave(xfine), fmodel, color=colour, lw=1.0,
                            zorder=4)
                # fitted centre (at the fitted peak height)
                fx0 = np.array([popt[1]])
                frame0.plot(to_wave(fx0), model_func(fx0, *popt), marker='o',
                            ms=4, mfc='none', color=colour, ls='None',
                            zorder=5)
                # store the diagnostics
                dxs.append(to_wave(line['xref']))
                dys.append(popt[1] - line['xref'])
                if is_hc:
                    wys.append(popt[2] / hc_ewid)
                else:
                    wys.append(popt[2] / line['wfit'])
                nys.append(line['nsig'])
                cols.append(colour)
        # ------------------------------------------------------------------
        # find peaks in the spectrum that are not in the line list
        upeaks = _ord_bad_unassigned_peaks(flux, lines)
        frame0.plot(to_wave(upeaks), flux[upeaks], marker='x', ms=6, color='k',
                    ls='None', zorder=7,
                    label='peak not in line list ({0})'.format(len(upeaks)))
        # ------------------------------------------------------------------
        # panel 1: fitted centre - expected centre (cond1 = |dx| < wfit)
        # ------------------------------------------------------------------
        xref_all = np.array([line['xref'] for line in lines])
        wfit_all = np.array([line['wfit'] for line in lines])
        sort = np.argsort(xref_all)
        frame1.fill_between(to_wave(xref_all[sort]), -wfit_all[sort],
                            wfit_all[sort],
                            color='g', alpha=0.15, step='mid',
                            label='cond1 pass region (+/- wfit)')
        frame1.axhline(0, color='k', lw=0.5)
        # keep the y range sensible (failed fits can be very large)
        ylim1 = 3 * np.max(wfit_all) if len(wfit_all) else 1
        _ord_bad_scatter(frame1, dxs, dys, cols, [-ylim1, ylim1],
                         nofit_x, nofit_cols)
        frame1.set(ylabel='x$_{fit}$ - x$_{ref}$ [pix]')
        frame1.legend(loc=1, fontsize='small', ncol=3)
        # ------------------------------------------------------------------
        # panel 2: width ratio (cond2)
        # ------------------------------------------------------------------
        frame2.axhspan(width_lims[0], width_lims[1], color='g', alpha=0.15,
                       label='cond2 pass region')
        frame2.axhline(1, color='k', lw=0.5)
        _ord_bad_scatter(frame2, dxs, wys, cols, [0, 2 * width_lims[1]],
                         nofit_x, nofit_cols)
        frame2.set(ylabel=wlabel)
        frame2.legend(loc=1, fontsize='small', ncol=3)
        # ------------------------------------------------------------------
        # panel 3: significance of fitted lines (nsig > nsig_min kept)
        # ------------------------------------------------------------------
        frame3.axhline(nsig_min, color='r', ls='--',
                       label='nsig min = {0}'.format(nsig_min))
        # log y range spanning the threshold and all finite nsig values
        nsig_arr = np.array(nys, dtype=float)
        nsig_pos = nsig_arr[np.isfinite(nsig_arr) & (nsig_arr > 0)]
        ylow3 = 0.3 * min([nsig_min] + list(nsig_pos))
        yhigh3 = 3 * max([nsig_min] + list(nsig_pos))
        frame3.set_yscale('log')
        _ord_bad_scatter(frame3, dxs, nys, cols, [ylow3, yhigh3],
                         nofit_x, nofit_cols)
        frame3.set(xlabel='Wavelength [nm]', ylabel='nsig')
        frame3.legend(loc=1, fontsize='small', ncol=3)
        # ------------------------------------------------------------------
        # summary text of the line statuses
        ctext = ['valid (cond1 & cond2) {0}/{1} (need {2:.0f})'
                 ''.format(oprops['valid_lines'], oprops['n_expected'],
                           frac_min * oprops['n_expected'])]
        for status in status_props:
            if status in counts and status != 'valid':
                ctext.append('{0}: {1}'.format(status_props[status][1],
                                               counts[status]))
        ctext.append('peaks not in line list: {0}'.format(len(upeaks)))
        frame0.text(0.01, 0.92, '\n'.join(ctext), transform=frame0.transAxes,
                    va='top', ha='left', fontsize='small',
                    bbox=dict(facecolor='w', alpha=0.8))
        ulegend(frame0, plotter, loc='upper left', fontsize='small',
                bbox_to_anchor=(1.01, 1.0), borderaxespad=0)
        frame0.set(ylabel='Flux')
        # ------------------------------------------------------------------
        # set title (order_num is the e2ds extraction order index)
        title = ('Extraction order {0} (bad order {1}/{2})  Fiber {3}  '
                 'Type {4}  [{5:.2f}-{6:.2f} nm]'
                 ''.format(order_num, bad_orders.index(order_num) + 1,
                           len(bad_orders), fiber, fibtype,
                           mp.nanmin(owave), mp.nanmax(owave)))
        if iteration is not None:
            title += '  (Iteration {0})'.format(iteration)
        frame0.set_title(title)
        # leave room on the right for the spectrum legend
        fig.subplots_adjust(left=0.06, right=0.78, top=0.95, bottom=0.06,
                            hspace=0.08)
        # table of the input parameters (bottom right, next to frame3)
        if fit_params is not None:
            _ord_bad_param_table(fig, frame3, fit_params, frac_min,
                                 legend_frame=frame0)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'mode{0}_fiber{1}_order{2}'.format(fibtype, fiber,
                                                     order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def _ord_bad_param_table(fig: Any, frame: Any, fit_params: Dict[str, Any],
                         frac_min: float, legend_frame: Any = None,
                         maxlen: int = 22) -> None:
    """
    Draw a small monospace table of input parameters to the right of the
    bottom panel, bottom-aligned with it (used by plot_wave_ord_bad).

    :param fig: matplotlib figure
    :param frame: matplotlib axis (bottom panel) to align the table with
    :param fit_params: dict, parameter name -> value
    :param frac_min: float, fraction of expected lines needed (added as a
                     row so the "bad order" threshold is visible)
    :param legend_frame: matplotlib axis owning the main legend (the table
                         left edge is aligned with that legend) or None
    :param maxlen: int, maximum number of characters for a value

    :return: None, adds the table text to frame
    """
    # copy so we do not modify the caller's dictionary
    rows = dict(fit_params)
    rows['bad order threshold'] = '< {0:.0%} valid'.format(frac_min)
    # format the values (truncate long values e.g. lists)
    names, values = [], []
    for name, value in rows.items():
        if isinstance(value, float):
            svalue = '{0:.6g}'.format(value)
        else:
            svalue = str(value)
        if len(svalue) > maxlen:
            svalue = svalue[:maxlen - 3] + '...'
        names.append(str(name))
        values.append(svalue)
    # build the fixed-width table text
    width = max(len(name) for name in names)
    header = '{0:<{1}}  {2}'.format('Parameter', width, 'Value')
    lines = [header, '-' * len(header)]
    for name, svalue in zip(names, values):
        lines.append('{0:<{1}}  {2}'.format(name, width, svalue))
    # box padding (in units of the font size)
    box_pad = 0.4
    # create the table text (position refined below in display coords)
    text = frame.text(1.01, 0.0, '\n'.join(lines),
                      transform=frame.transAxes, va='bottom', ha='left',
                      family='monospace', fontsize='x-small', clip_on=False,
                      bbox=dict(boxstyle='square,pad={0}'.format(box_pad),
                                facecolor='w', edgecolor='0.6', alpha=0.9))
    # noinspection PyBroadException
    try:
        renderer = fig.canvas.get_renderer()
        # bottom panel box in display (pixel) coordinates
        fbox = frame.get_window_extent(renderer=renderer)
        # points -> pixels
        pt2px = fig.dpi / 72.0
        # the text box extends pad beyond the text on every side
        pad_px = box_pad * text.get_fontsize() * pt2px
        # left edge: same gap from the frames as the legend (if present)
        xdisp = fbox.x0 + 1.01 * fbox.width + pad_px
        if legend_frame is not None and legend_frame.get_legend():
            legend = legend_frame.get_legend()
            lbox = legend.get_window_extent(renderer=renderer)
            xdisp = lbox.x0 + pad_px
        # bottom edge of the box == bottom edge of the bottom panel
        ydisp = fbox.y0 + pad_px
        # convert display coordinates to axes coordinates
        xpos, ypos = frame.transAxes.inverted().transform((xdisp, ydisp))
        text.set_position((xpos, ypos))
    except Exception as _:
        pass


def _ord_bad_unassigned_peaks(flux: np.ndarray, lines: list,
                              nsig_peak: float = 5.0,
                              match_frac: float = 0.35) -> np.ndarray:
    """
    Find significant peaks in an order spectrum that are not close to any
    expected line-list position (used by plot_wave_ord_bad).

    :param flux: numpy array (1D), the order spectrum
    :param lines: list of dicts, the line records (need 'xref' and 'wfit')
    :param nsig_peak: float, minimum peak prominence in units of the robust
                      pixel-to-pixel noise
    :param match_frac: float, a peak is matched to an expected line if it
                       is within match_frac * wfit of it (min 1.5 pixels)

    :return: numpy array (1D) of int, pixel positions of unassigned peaks
    """
    # replace NaNs so find_peaks can run (they can never be peaks)
    finite = np.isfinite(flux)
    if np.sum(finite) < 3:
        return np.array([], dtype=int)
    fflux = np.where(finite, flux, mp.nanmedian(flux[finite]))
    # robust per-pixel noise from the first difference
    noise = mp.robust_nanstd(np.diff(fflux)) / np.sqrt(2)
    # deal with a flat spectrum
    if not np.isfinite(noise) or noise <= 0:
        return np.array([], dtype=int)
    # find peaks that stand out from the noise
    peaks, _ = signal.find_peaks(fflux, prominence=nsig_peak * noise)
    # no expected lines: every peak is unassigned
    if len(lines) == 0 or len(peaks) == 0:
        return peaks
    # expected positions and their match tolerances
    xrefs = np.array([line['xref'] for line in lines], dtype=float)
    tols = np.array([line['wfit'] for line in lines], dtype=float)
    tols = np.maximum(match_frac * tols, 1.5)
    # distance from every peak to every expected line
    dist = np.abs(peaks[:, None] - xrefs[None, :])
    # keep peaks that do not match any expected line
    unassigned = ~np.any(dist < tols[None, :], axis=1)
    return peaks[unassigned]


def _ord_bad_scatter(frame: Any, xvals: list, yvals: list, cols: list,
                     ylim: list, nofit_x: list, nofit_cols: list) -> None:
    """
    Scatter diagnostic values for plot_wave_ord_bad, clipping off-scale
    values to the panel edges (as triangles) and showing lines without a
    usable fit as crosses along the bottom of the panel.

    :param frame: matplotlib axis to plot on
    :param xvals: list of float, expected line positions [nm]
    :param yvals: list of float, diagnostic values to plot
    :param cols: list of str, colour of each point (line outcome)
    :param ylim: list of 2 floats, the y range of the panel
    :param nofit_x: list of float, positions of lines without a fit [nm]
    :param nofit_cols: list of str, colours of lines without a fit

    :return: None, plots onto frame
    """
    xvals = np.array(xvals, dtype=float)
    yvals = np.array(yvals, dtype=float)
    cols = np.array(cols, dtype=object)
    # NaN diagnostics (e.g. nsig undefined) are shown with the no-fit rug
    finite = np.isfinite(yvals)
    # points inside, above and below the panel range
    inside = finite & (yvals >= ylim[0]) & (yvals <= ylim[1])
    above = finite & (yvals > ylim[1])
    below = finite & (yvals < ylim[0])
    # plot in-range points
    if np.any(inside):
        frame.scatter(xvals[inside], yvals[inside], c=list(cols[inside]),
                      s=12, zorder=3)
    # transform: x in data units, y in axes units
    xtrans = frame.get_xaxis_transform()
    # off-scale high / low values pinned to the panel edge
    if np.any(above):
        frame.scatter(xvals[above], np.full(np.sum(above), 0.95),
                      c=list(cols[above]), marker='^', s=25,
                      transform=xtrans, zorder=3, label='off scale')
    if np.any(below):
        frame.scatter(xvals[below], np.full(np.sum(below), 0.05),
                      c=list(cols[below]), marker='v', s=25,
                      transform=xtrans, zorder=3, label='off scale')
    # lines without a usable fit / value as crosses on the bottom edge
    rug_x = list(nofit_x) + list(xvals[~finite])
    rug_c = list(nofit_cols) + list(cols[~finite])
    if len(rug_x) > 0:
        frame.scatter(rug_x, np.full(len(rug_x), 0.15), c=rug_c,
                      marker='x', s=25, transform=xtrans, zorder=3,
                      label='no fit / value (colour = reason)')
    # set the panel range
    frame.set_ylim(ylim[0], ylim[1])


def plot_wave_fp_count_corr(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """
    Graph: FP peak-number correction residual history.

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the plotting inputs
    resdict = kwargs['resdict']
    fiber = kwargs.get('fiber', 'None')
    iteration = kwargs.get('iteration', None)
    # extract the residual history and metadata
    order_num = np.array(resdict.get('order_num', []))
    residuals = list(resdict.get('residuals', []))
    accepted = list(resdict.get('accepted', []))
    corrections = np.array(resdict.get('order_corrections', []))
    stop_reason = resdict.get('stop_reason', 'unknown')
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # deal with the case where there is nothing to plot
    if len(order_num) == 0 or len(residuals) == 0:
        frame.text(0.5, 0.5,
                   'No FP peak-number corrections attempted',
                   ha='center', va='center', transform=frame.transAxes)
    else:
        # plot each attempted residual vector separately
        for it, res in enumerate(residuals):
            label = 'Correction loop {0}'.format(it)
            if it < len(accepted) and accepted[it]:
                label += ' [accepted]'
            else:
                label += ' [stopped]'
            frame.plot(order_num, res, marker='o', linestyle='-',
                       label=label)
        # mark orders that received a net correction
        for order_it in np.where(corrections != 0)[0]:
            frame.axvline(order_it, color='r', linestyle='--', alpha=0.3)
        # add a legend when we have plotted at least one iteration
        frame.legend(loc=0)
    # ------------------------------------------------------------------
    # construct the title, including the stop reason for debugging
    title = 'FP peak-count residuals Fiber {0}'
    if iteration is not None:
        title += ' Calc iteration {1}'
    title += ' [stopped after  {2}]'
    # set labels and title
    frame.set(xlabel='Order number', ylabel='Residual [FP peaks]',
              title=title.format(fiber, iteration, stop_reason))
    # ------------------------------------------------------------------
    # update filename using the fiber and iteration when available
    suffix = 'fiber{0}'.format(fiber)
    if iteration is not None:
        itr_str = str(iteration).replace(' ', '_')
        suffix += '_{0}'.format(itr_str)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wavenight_iterplot(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave night iteration plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    waverefs = kwargs['waverefs']
    pixdiffs = kwargs['pixdiffs']
    fiber = kwargs['fiber']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    for it in range(len(pixdiffs)):
        frame.plot(waverefs[it], pixdiffs[it], label='Iteration {0}'.format(it),
                   marker='.', linestyle='None')
    frame.legend(loc=0)
    frame.set(xlabel='Reference wavelength', ylabel='Pixel difference')
    # ------------------------------------------------------------------
    # update filename (adding fiber to the end)
    graph.set_filename(plotter.params, plotter.location, suffix=fiber)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_wavenight_histplot(plotter: Plotter, graph: Graph,
                            kwargs: Dict[str, Any]) -> None:
    """
    Graph: Wave night histogram plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    rhcl = kwargs['rhcl']
    rhcl_prev = kwargs['rhcl_prev']
    rfpl = kwargs['rfpl']
    dcavity = kwargs['dcavity']
    rms = kwargs['rms']
    binl = kwargs['binl']
    binu = kwargs['binu']
    nbins = kwargs['nbins']
    fiber = kwargs['fiber']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1)
    # hist setup
    hkwargs = dict(bins=nbins, range=[binl * rms, binu * rms], alpha=0.5)
    # ------------------------------------------------------------------
    # plot 1
    # ------------------------------------------------------------------
    # calculate data for binning
    y1 = (1 - (rfpl['WAVE_REF'] / rfpl['WAVE_MEAS']))
    y2 = (1 - (rfpl['WAVE_REF'] * (1 + dcavity) / rfpl['WAVE_MEAS']))
    y1 = y1 * speed_of_light_ms
    y2 = y2 * speed_of_light_ms
    # plot hist
    frames[0].hist(y1, label='FP before', **hkwargs)
    frames[0].hist(y2, label='FP after', **hkwargs)
    frames[0].axvline(0)
    frames[0].legend(loc=0)
    frames[0].set(xlabel='dv [m/s]', ylabel='Number of lines')
    # ------------------------------------------------------------------
    # plot 2
    # ------------------------------------------------------------------
    # calculate data for binning
    y3 = (1 - (rhcl_prev['WAVE_REF'] / rhcl_prev['WAVE_MEAS']))
    y4 = (1 - (rhcl['WAVE_REF'] / rhcl['WAVE_MEAS']))
    y3 = y3 * speed_of_light_ms
    y4 = y4 * speed_of_light_ms
    # plot hist
    frames[1].hist(y3, label='HC before', **hkwargs)
    frames[1].hist(y4, label='HC after', **hkwargs)
    frames[1].axvline(0)
    frames[1].legend(loc=0)
    frames[1].set(xlabel='dv [m/s]', ylabel='Number of lines')
    # ------------------------------------------------------------------
    # update filename (adding fiber to the end)
    graph.set_filename(plotter.params, plotter.location, suffix=fiber)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define telluric plotting functions
# =============================================================================
def plot_regions_sky_model(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Sky model region plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    sky_props = kwargs['sky_props']
    regions = kwargs['regions']

    waveref = sky_props['WAVEMAP']
    waverefr = sky_props['WAVEMAPR']
    med = sky_props['MED']
    med_e2ds = med.reshape(waveref.shape)
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # plot science fiber
    for order_num in range(waveref.shape[0]):
        if order_num % 2 == 0:
            color = 'r'
        else:
            color = 'b'
        frame.plot(waveref[order_num], med_e2ds[order_num], alpha=0.5,
                       color=color)

    frame.plot(waverefr[regions != 0], med[regions != 0], color='g',
                   marker='o', ls='None', alpha=0.3)

    frame.set(xlabel='Wavelength [nm]', ylabel='Median flux')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_sky_model_med(plotter: Plotter, graph: Graph,
                       kwargs: Dict[str, Any]) -> None:
    """
    Graph: Sky model median plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # -------------------------------------------------------------------------
    # get the arguments from kwargs
    sky_props = kwargs['sky_props']

    all_sci = sky_props['ALL_SCI']
    all_cal = sky_props['ALL_CAL']
    waveref = sky_props['WAVEMAP'].ravel()
    regions = sky_props['REGION_ID'].ravel()
    model_sci = sky_props['SKYMODEL_SCI'].ravel()
    model_cal = sky_props['SKYMODEL_CAL'].ravel()
    # get unique regions
    unique_regions = set(regions)
    unique_regions.remove(0)
    # -------------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1)
    # loop around regions
    for region in unique_regions:
        # find pixels in this region
        region_mask = regions == region
        # get number of binned files
        nbins = len(all_sci[region])
        # plot all the binned files
        for bin in range(nbins):
            frames[0].plot(waveref[region_mask], all_sci[region][bin],
                           color='orange', alpha=0.5,
                           label='Individual binned files')
            frames[1].plot(waveref[region_mask], all_cal[region][bin],
                           color='orange', alpha=0.5,
                           label='Individual binned files')
        # plot the median
        frames[0].plot(waveref[region_mask], model_sci[region_mask],
                       color='blue', label='Median')
        frames[1].plot(waveref[region_mask], model_cal[region_mask],
                       color='blue', label='Median')
    # -------------------------------------------------------------------------
    # only keep unique labels
    rhandles, rlabels = frames[0].get_legend_handles_labels()
    handles, labels = [], []
    for r_it, rlabel in enumerate(rlabels):
        if rlabel not in labels:
            handles.append(rhandles[r_it])
            labels.append(rlabel)
    # -------------------------------------------------------------------------
    # set legend and labels
    frames[0].legend(handles, labels, loc=0)
    frames[1].legend(handles, labels, loc=0)
    frames[0].set(xlabel='Wavelength [nm]', ylabel='Flux')
    # -------------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_sky_model_line_fits(plotter: Plotter, graph: Graph,
                             kwargs: Dict[str, Any]) -> None:
    """
    Graph: Sky model line fits

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    sky_props = kwargs['sky_props']
    xpix_all = sky_props['XPIX_ALL']
    fwhm_all = sky_props['FWHM_ALL']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    frame.plot(xpix_all, fwhm_all, color='green', marker='o', ls='None',
               alpha=0.5)
    frame.set(xlabel='X pixel position', ylabel='FWHM')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_tellu_sky_corr(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: Sky Correction plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    sci_fiber = kwargs['props']['SCI_FIBER']
    ref_fiber = kwargs['props']['REF_FIBER']
    # get sci vectors
    wave_sci = kwargs['props']['WAVE_SCI']
    sp_sci = kwargs['props'][f'UNCORR_EXT_{sci_fiber}']
    sp_sci_corr = kwargs['props'][f'CORR_EXT_{sci_fiber}']
    # get ref vectors
    wave_ref = kwargs['props']['WAVE_REF']
    sp_ref = kwargs['props'][f'UNCORR_EXT_{ref_fiber}']
    sp_ref_corr = kwargs['props'][f'CORR_EXT_{ref_fiber}']
    # get objname and dprtype
    objname = kwargs['objname']
    dprtype = kwargs['dprtype']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1, sharex='all')
    # plot science fiber
    frames[0].plot(wave_sci.ravel(), sp_sci.ravel(), alpha=0.5, color='b',
                   label='Original [sci fiber]')
    frames[0].plot(wave_sci.ravel(), sp_sci_corr.ravel(), color='r',
                   label='Corrected [sci fiber]')
    # plot calib (ref) fiber
    if sp_ref is not None:
        frames[1].plot(wave_ref.ravel(), sp_ref.ravel(), alpha=0.5, color='b',
                       label='Original [calib fiber]')
        frames[1].plot(wave_ref.ravel(), sp_ref_corr.ravel(), color='r',
                       label='Corrected [calib fiber]')
    else:
        frames[1].plot(wave_sci.ravel(), sp_sci_corr.ravel(), color='r',
                       label='Corrected [sci fiber]')

    frames[0].set(ylabel='Flux')
    frames[1].set(xlabel='Wavelength [nm]', ylabel='Flux')
    frames[0].legend(loc=0)
    frames[1].legend(loc=0)

    plt.suptitle(f'{objname} [{dprtype}]')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_tellup_mean_res(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """
    Graph: Telluric wave transmission plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    log_water = kwargs['log_water']
    log_others = kwargs['log_others']
    log_spec_tmp_lowpass = kwargs['log_spec_tmp_lowpass']
    running_sigma = kwargs['running_sigma']
    emask_water = kwargs['emask_water']
    emask_others = kwargs['emask_others']
    objname = kwargs['objname']
    dprtype = kwargs['dprtype']
    n_iterations = kwargs['n_iterations']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1, sharex='all',
                                  sharey='all')
    # construct the title
    targs = [objname, dprtype, n_iterations]
    titlesup = 'Optical depth residuals [{0}, {1}] nitr={2}'.format(*targs)
    # plot the water
    frames[0].errorbar(log_water[emask_water],
                       log_spec_tmp_lowpass[emask_water],
                       yerr=running_sigma[emask_water],
                       marker='.', ls='None', alpha=0.5)
    frames[0].set(ylabel='Water residual')
    # plot the others
    frames[1].errorbar(log_others[emask_others],
                       log_spec_tmp_lowpass[emask_others],
                       yerr=running_sigma[emask_others],
                       marker='.', ls='None', alpha=0.5)
    frames[1].set(ylabel='Dry residual')
    # add the
    for frame in frames:
        # set the x and y limits
        frame.set(xlim=[-1, 0], ylim=[-0.5, 0.5], xlabel='Optical depth')
        # add a grid
        add_grid(frame)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_tellup_clean_oh(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """
    Graph: Telluric clean OH lines plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    wave = kwargs['wave'].ravel()
    image = kwargs['image'].ravel()
    skymodel0 = kwargs['skymodel0'].ravel()
    skymodel = kwargs['skymodel'].ravel()
    mask_limits = kwargs['mask_limits']
    # ------------------------------------------------------------------
    wave_limits = []
    for mask_limit in mask_limits:
        wave_limits.append([wave[mask_limit[0]], wave[mask_limit[1]]])
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # plot the image, image - skymodel (before), image - skymodel (after)
    frame.plot(wave, image, label='input', color='orange',
               alpha=0.3)
    frame.plot(wave, image - skymodel0, label='PCA sky model', color='red',
               alpha=0.9)
    frame.plot(wave, image - skymodel, label='PCA+per-line', color='green',
               alpha=0.9)
    # ------------------------------------------------------------------
    # get graph bounds
    xmin, xmax, ymin, ymax = frame.axis()
    # loop around mask limits and plot
    for wave_limit in wave_limits:
        frame.fill_between(wave_limit, ymin, ymax, color='0.5', alpha=0.05)
    # add a square for the mask limits
    mpatches = plotter.matplotlib.patches
    # draw a rectangle representing the mask limits
    lmask = mpatches.Patch(color='0.5', alpha=0.5, label='Mask limits')
    # get handles and labels
    handles, labels = frame.get_legend_handles_labels()
    # add lmask to handles and labels
    handles.append(lmask)
    labels.append('Mask limits')
    # add legend
    frame.legend(handles, labels, loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_tellup_abso_spec(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """
    Graph: Telluric absorption spectrum plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    trans = kwargs['trans']
    wavemap = kwargs['wave']
    thres = kwargs['thres']
    spectrum = kwargs['spectrum']
    spectrum_ini = kwargs['spectrum_ini']
    objname = kwargs['objname']
    dprtype = kwargs['dprtype']
    clean_ohlines = kwargs['clean_ohlines']
    # ------------------------------------------------------------------
    # calculate normalisation
    median = mp.nanmedian(spectrum)
    spectrum = spectrum / median
    spectrum_ini = spectrum_ini / median
    # calculate mask for transmissiong
    mask = np.ones_like(trans)
    # set lower tranmission to NaNs in mask
    mask[trans < np.exp(thres)] = np.nan
    # set NaN values in spectrum to NaNs in mask
    mask[~np.isfinite(spectrum)] = np.nan
    # work out a scaling
    scale = mp.nanpercentile(spectrum / trans * mask, 99.5)
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # plot input spectrum
    frame.plot(wavemap, spectrum / scale, color='red', label='input')
    # plot oh lines
    if clean_ohlines:
        frame.plot(wavemap, spectrum_ini / (trans * mask) / scale,
                   color='magenta', alpha=0.5, label='prior to OH')
    # plot input/derived_trans
    frame.plot(wavemap, spectrum / trans * mask / scale, color='green',
               label='input/derived_trans')
    # plot abso
    frame.plot(wavemap, trans, color='orange', label='abso', alpha=0.3)
    # add legend
    frame.legend(loc=0)
    # get ymax value
    ymax = mp.nanmax(spectrum_ini / (trans * mask) / scale) * 1.05
    # set limits
    frame.set(xlabel='Wavelength [nm]', ylabel='Normalized flux\n transmission',
              title='OBJECT = {0} [{1}]'.format(objname, dprtype),
              ylim=[0, ymax])
    # make figure tight
    fig.tight_layout()
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_mktellu_wave_flux(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Make Telluric wave flux plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    wavemap = kwargs['wavemap']
    sp = kwargs['sp']
    sed = kwargs['sed']
    oimage = kwargs['oimage']
    order = kwargs.get('order', None)
    has_template = kwargs.get('has_template', False)
    template = kwargs.get('template', None)
    # ------------------------------------------------------------------
    if order is None:
        order_gen = plotter.plotloop(np.arange(len(wavemap)))
        # prompt to start looper
        plotter.close_plots(loop=True)
    # else we just deal with the order specified
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # loop around orders
    for order_num in order_gen:
        # get this orders values
        x = wavemap[order_num]
        y2 = sp[order_num]
        y3 = (sp[order_num] / template[order_num]) / sed[order_num]
        y4 = oimage[order_num] * template[order_num]
        y5 = sed[order_num] * template[order_num]

        # normalise to match for plotting
        corr_norm = mp.nanmedian(y2 / y4)
        y3 = y3 / corr_norm
        y2 = y2 / corr_norm

        # ------------------------------------------------------------------
        # set up plot
        fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
        # ------------------------------------------------------------------
        # plot data
        frame.plot(x, y2, color='k', label='input spectrum')
        frame.plot(x, y3, color='b', label='measured transmission')

        # deal with labels with and without template
        if has_template:
            label4 = 'Update to SED (with Template)'
        else:
            label4 = 'SED calculation value (No template)'

        frame.plot(x, y4, color='r', marker='.', linestyle='None',
                   label='SED calculation value')
        frame.plot(x, y5, color='g', linestyle='--', label=label4)

        # get max / min y
        values = list(y2) + list(y3) + list(y4) + list(y5)
        mins = 0.95 * mp.nanmin([0, mp.nanmin(values)])
        maxs = 1.05 * mp.nanmax(values)

        # plot legend and set up labels / limits / title
        frame.legend(loc=0)
        frame.set(xlim=(np.min(x), np.max(x)), ylim=(mins, maxs),
                  xlabel='Wavelength [nm]', ylabel='Normalised flux',
                  title='Order: {0}'.format(order_num))
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_mktellu_model(plotter: Plotter, graph: Graph,
                       kwargs: Dict[str, Any]) -> None:
    """
    Graph: Make Telluric Model plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    zero_res = kwargs['tprops']['ZERO_RES']
    water_res = kwargs['tprops']['WATER_RES']
    others_res = kwargs['tprops']['OTHERS_RES']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # plot vectors flat
    frame.plot(zero_res.ravel(), label='DC component')
    frame.plot(water_res.ravel(), label='Water component')
    frame.plot(others_res.ravel(), label='Dry component')
    # set the limit
    frame.set(xlabel='Pixel number', ylabel='Residual value',
              ylim=[-5, 5])
    # set the legend
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_ftellu_pca_comp(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """
    Graph: Fit telluric PCA components plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    image = kwargs['image']
    wavemap = kwargs['wavemap']
    pc = kwargs['pc']
    add_deriv_pc = kwargs['add_deriv_pc']
    npc = kwargs['npc']
    order = kwargs.get('order', None)
    # get shape from image
    nbo, nbpix = image.shape
    # ------------------------------------------------------------------
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo))
        # prompt to start looper
        plotter.close_plots(loop=True)
    # else we just deal with the order specified
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # loop around orders in order generator
    for order_num in order_gen:
        # get wave map for this order
        swave = wavemap[order_num]
        # get start and end points
        start, end = order_num * nbpix, order_num * nbpix + nbpix
        # ------------------------------------------------------------------
        # set up plot
        fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
        # ------------------------------------------------------------------
        # plot principle components
        for it in range(npc):
            # define the label for the component
            if add_deriv_pc:
                if it == npc - 2:
                    label = 'd[pc1]'
                elif it == npc - 1:
                    label = 'd[pc2]'
                else:
                    label = 'pc {0}'.format(it + 1)
            else:
                label = 'pc {0}'.format(it + 1)
            # plot the component with correct label
            frame.plot(swave, pc[start:end, it], label=label)
        # add legend
        frame.legend(loc=0)
        # add labels
        title = 'Principle component plot. Order = {0}'.format(order_num)
        frame.set(title=title, xlabel='Wavelength [nm]',
                  ylabel='Principle component power')
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_ftellu_recon_spline(plotter: Plotter, graph: Graph,
                             kwargs: Dict[str, Any]) -> None:
    """
    Graph: Fit telluric recon spline plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    image = kwargs['image']
    wavemap = kwargs['wavemap']
    template = kwargs['template']
    order = kwargs.get('order', None)
    # get shape from image
    nbo, nbpix = image.shape
    # ------------------------------------------------------------------
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo))
        # prompt to start looper
        plotter.close_plots(loop=True)
    # else we just deal with the order specified
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # loop around orders in order generator
    for order_num in order_gen:
        # get selected order wave lengths
        swave = wavemap[order_num, :]
        # get selected order for sp
        simage = image[order_num, :]
        # get template2 at selected order
        start, end = order_num * nbpix, order_num * nbpix + nbpix
        stemp = np.array(template[start: end])
        # recovered absorption
        srecov = simage / stemp
        # ------------------------------------------------------------------
        # set up plot
        fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
        # ------------------------------------------------------------------
        # plot spectra for selected order
        frame.plot(swave, simage / mp.nanmedian(simage), label='Observed SP')
        frame.plot(swave, stemp / mp.nanmedian(stemp), label='Template SP')
        frame.plot(swave, srecov / mp.nanmedian(srecov),
                   label='Recov abso SP (Observed/Template)')
        # add legend
        frame.legend(loc=0)
        # add labels
        title = 'Reconstructed Spline Plot (Order = {0})'
        frame.set(title=title.format(order_num),
                  xlabel='Wavelength [nm]', ylabel='Normalised flux')
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_ftellu_wave_shift(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Fit telluric wave shift plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    image = kwargs['image']
    tapas_before = kwargs['tapas0'][0]
    tapas_after = kwargs['tapas1'][0]
    pc_before = kwargs['pc0'][:, 0]
    pc_after = kwargs['pc1'][:, 0]
    order = kwargs.get('order', None)
    # get shape from image
    nbo, nbpix = image.shape
    # ------------------------------------------------------------------
    if order is None:
        order_gen = plotter.plotloop(np.arange(nbo))
        # prompt to start looper
        plotter.close_plots(loop=True)
    # else we just deal with the order specified
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # loop around orders in order generator
    for order_num in order_gen:
        # get start and end points
        start, end = order_num * nbpix, order_num * nbpix + nbpix
        # get this orders data
        tdata_s = image[order_num, :] / mp.nanmedian(image[order_num, :])
        tapas_before_s = tapas_before[start:end]
        tapas_after_s = tapas_after[start:end]
        pc1_before_s = pc_before[start:end]
        pc1_after_s = pc_after[start:end]
        # ------------------------------------------------------------------
        # set up plot
        fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
        # ------------------------------------------------------------------
        # plot the data vs pixel number
        frame.plot(tdata_s, color='k', label='Spectrum')
        frame.plot(pc1_before_s, color='g', marker='x', label='PC (before)')
        frame.plot(tapas_before_s, color='0.5', marker='o',
                   label='TAPAS (before)')
        frame.plot(pc1_after_s, color='r', label='PC (After)')
        frame.plot(tapas_after_s, color='b', label='TAPAS (After)')

        frame.legend(loc=0)
        title = ('Wavelength shift (Before and after) compared to the data '
                 '(Order {0})')
        frame.set(title=title.format(order_num), xlabel='Pixel number',
                  ylabel='Normalised flux')
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_ftellu_recon_abso(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Fit telluric recon absorption plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    image = kwargs['image']
    wavemap = kwargs['wavemap']
    sp2 = kwargs['sp2']
    template = kwargs['template']
    recon = kwargs['recon']
    orders = kwargs.get('orders', None)
    order = kwargs.get('order', None)
    # get shape from image
    nbo, nbpix = image.shape
    # ------------------------------------------------------------------
    if order is None and orders is None:
        order_gen = plotter.plotloop(np.arange(nbo))
        # prompt to start looper
        plotter.close_plots(loop=True)
    # else we check whether orders is set
    elif orders is not None:
        order_gen = list(orders)
    # else we just deal with the order specified
    elif order is not None:
        order_gen = [order]
    else:
        order_gen = [0]
    # ------------------------------------------------------------------
    # deal with plot style
    if 'dark' in params['PLOT.CORE.PLOT_STYLE']:
        black = 'white'
    else:
        black = 'black'
    # ------------------------------------------------------------------
    # loop around orders in order generator
    for order_num in order_gen:
        # get selected order wave lengths
        swave = wavemap[order_num, :]
        # get the data for order
        start, end = order_num * nbpix, order_num * nbpix + nbpix
        ssp = np.array(image[order_num, :])
        ssp2 = np.array(sp2[start:end])
        stemp2 = np.array(template[start:end])
        srecon_abso = np.array(recon[start:end])
        # ------------------------------------------------------------------
        # set up plot
        fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
        # ------------------------------------------------------------------
        # plot spectra for selected order
        frame.plot(swave, ssp / mp.nanmedian(ssp), color=black,
                   label='input SP')
        frame.plot(swave, ssp2 / mp.nanmedian(ssp2) / srecon_abso, color='g',
                   label='Cleaned SP')
        frame.plot(swave, stemp2 / mp.nanmedian(stemp2), color='c',
                   label='Template')
        frame.plot(swave, srecon_abso, color='r', label='recon abso')
        # add legend
        frame.legend(loc=0)
        # add labels
        title = 'Reconstructed Absorption (Order = {0})'
        frame.set(title=title.format(order_num),
                  xlabel='Wavelength [nm]', ylabel='Normalised flux')
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_ftellu_res_model(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """
    Graph: Fit telluric recon absorption plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt from plotter (for matplotlib set up)
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get the arguments from kwargs
    wprops = kwargs['wprops']
    image = kwargs['image']
    image1 = kwargs['image1']
    sp_out = kwargs['sp_out']
    res_model2 = kwargs['res_model2']
    tpreprops = kwargs['tpreprops']
    recon_abso = kwargs['recon_abso']
    objname = kwargs['objname']
    dprtype =  kwargs['dprtype']

    # -------------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1, sharex='all')
    frame1, frame2 = frames[0], frames[1]

    # get limits
    ylim1 = get_arr_limits(image / mp.nanmedian(image),
                           image1 / mp.nanmedian(image),
                           sp_out / mp.nanmedian(image),  plow=0.1, phigh=99.9)
    ylim2 = get_arr_limits(tpreprops['ABSO_E2DS'], res_model2, recon_abso,
                           plow=0.1, phigh=99.9)
    # -------------------------------------------------------------------------
    # loop around order and plot
    for order_num in range(image.shape[0]):
        # get wave solution for this order
        wavemap = wprops['WAVEMAP'][order_num]
        # get original uncorrected image for this order
        flat_image = image[order_num] / mp.nanmedian(image)
        # get pre-cleaned image for this order
        flat_image1 = image1[order_num] / mp.nanmedian(image)
        # get output image (completely corrected) for this order
        flat_sp_out = sp_out[order_num] / mp.nanmedian(image)
        # get the pre-cleaned absorption
        flat_abso = tpreprops['ABSO_E2DS'][order_num]
        # get the residual model
        flat_res_model = res_model2[order_num]
        # remove residual model where absorption is NaN
        flat_res_model[np.isnan(flat_abso)] = np.nan
        # get the recon (res_model * abso) for this order
        flat_recon = recon_abso[order_num]
        # plot the original uncorrected image
        frame1.plot(wavemap, flat_image, color='k', label='e2ds image',
                    alpha=0.25)
        # plot the pre-cleaned image
        frame1.plot(wavemap, flat_image1, color='r',
                    label='precleaned_image')
        # plot the output image (completely corrected)
        frame1.plot(wavemap, flat_sp_out, color='g',
                    label='precleaned_image/res_model')
        # plot the residual model
        frame2.plot(wavemap, flat_res_model, color='orange', label='res_model',
                    alpha=0.5)
        # plot the pre-cleaned absorption model
        frame2.plot(wavemap, flat_abso, color='b', label='abso_e2ds',
                    alpha=0.5)
        # plot the recon (res_model * abso)
        frame2.plot(wavemap, flat_recon, color='c',
                    label='recon=res_model*abso_e2ds', alpha=0.5)
    # -------------------------------------------------------------------------
    # loop around and fix the labels
    for frame in frames:
        # get the input handles
        rawh, rawl = frame.get_legend_handles_labels()
        labels, handles = [], []
        # only add unique labels
        for it in range(len(rawl)):
            if rawl[it] not in labels:
                labels.append(rawl[it])
                handles.append(rawh[it])
        # plot the legend
        frame.legend(handles, labels, loc=0)
    # -------------------------------------------------------------------------
    # set the labels
    frame1.set(ylabel='Normalized flux', ylim=ylim1)
    frame2.set(xlabel='Wavelength [nm]', ylabel='Tranmission', ylim=ylim2)

    # add title
    plt.suptitle('OBJECT = {0} [{1}]'.format(objname, dprtype))
    # -------------------------------------------------------------------------
    plt.subplots_adjust(hspace=0.01)
    # wrap up using plotter
    plotter.plotend(graph)


def plot_mktemp_berv_cov(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """
    Graph: Make telluric template BERV coverage plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    berv = kwargs['berv']
    coverage = kwargs['coverage']
    objname = kwargs['objname']
    total = kwargs['total']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # plot
    frame.plot(berv, coverage * 100)
    title = 'BERV Coverage for {0} ({1:.2f} km/s)'.format(objname, total)
    frame.set(xlabel='BERV [km/s]', ylabel='Coverage [%]', title=title)
    # ------------------------------------------------------------------
    # update filename (adding order_num to end)
    suffix = 'objname{0}'.format(objname)
    graph.set_filename(plotter.params, plotter.location, suffix=suffix)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_mktemp_deconv(plotter: Plotter, graph: Graph,
                       kwargs: Dict[str, Any]) -> None:
    """
    Graph: Make telluric template deconvolution plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    wavemap = kwargs['wavemap']
    flux = kwargs['flux']
    mask = kwargs['mask']
    deconv = kwargs['deconv']
    reconv = kwargs['reconv']
    res = kwargs['res']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1,
                                   sharex='all')
    # plot
    frames[0].plot(wavemap, flux * mask, color='red', label='input')
    frames[0].plot(wavemap, reconv * mask, color='blue', label='reconvolved',
               ls='--', alpha=0.6)
    frames[1].plot(wavemap, res * mask, color='green', alpha=0.9)
    frames[0].plot(wavemap, deconv * mask, color='black', label='deconvolved',
               alpha=0.6)
    # add legends
    frames[0].legend(loc=0)
    frames[0].set(xlabel='Wavelength [nm]', ylabel='Normalized flux')
    frames[1].set(xlabel='Wavelength [nm]', ylabel='Measured - reconvolved')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_tellu_finite_res_corr(plotter: Plotter, graph: Graph,
                               kwargs: Dict[str, Any]) -> None:
    """
    Graph: Make telluric template deconvolution plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    wavemap = kwargs['wavemap']
    e2ds0 = kwargs['e2ds0']
    e2ds1 = kwargs['e2ds1']
    corr = kwargs['corr']
    abso_e2ds = kwargs['abso_e2ds']
    # get sample order from parameters
    sample_order = params['OBJ.TELL.PCLEAN.FINITE_RES_ORDER']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=3, ncols=1,
                                   sharex='all')
    # plot
    frames[0].plot(wavemap[sample_order], e2ds0[sample_order], color='k',
                   label='prior to correction')
    frames[0].plot(wavemap[sample_order], e2ds1[sample_order], color='orange',
                   label='after correction')
    frames[1].plot(wavemap[sample_order], corr[sample_order], color='r',
                   label='Finite resolution effect')
    frames[2].plot(wavemap[sample_order], abso_e2ds[sample_order], color='b',
                   label='Transmission')
    # add legends, labels and titles
    frames[0].legend(loc=0)
    frames[1].legend(loc=0)
    frames[2].legend(loc=0)
    title = 'Before/after correction [Order {0}]'.format(sample_order)
    frames[0].set(title=title, ylabel='Normalized flux', xlabel='Wavelength [nm]')
    frames[1].set(ylabel='Residual',  xlabel='Wavelength [nm]')
    frames[2].set(ylabel='Transmission', xlabel='Wavelength [nm]')
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define velocity plotting functions
# =============================================================================
def plot_ccf_rv_fit(plotter: Plotter, graph: Graph,
                    kwargs: Dict[str, Any]) -> None:
    """
    Graph: CCF RV fit plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    params = kwargs['params']
    x = kwargs['x']
    y = kwargs['y']
    yfit = kwargs['yfit']
    kind = kwargs['kind']
    found_rv = kwargs['rv']
    ccf_mask = kwargs['ccfmask']
    order = kwargs.get('order', None)
    orders = kwargs.get('orders', None)
    # ------------------------------------------------------------------
    # if orders is None we assume x, y and yfit are just one vector
    if orders is None and order is None:
        # set y, yfit to length-1 lists of themselves
        y, yfit = [y], [yfit]
        found_rv = [found_rv]
        # order gen is just set to a list containing the first
        #     (and only) element
        order_gen = [0]
    # else if orders is None we get all orders
    elif order is None:
        order_gen = plotter.plotloop(orders)
        # prompt to start looper
        plotter.close_plots(loop=True)
    # else we just deal with the order specified
    else:
        order_gen = [order]
    # ------------------------------------------------------------------
    # deal with plot style
    if 'dark' in params['PLOT.CORE.PLOT_STYLE']:
        black = 'white'
    else:
        black = 'black'
    # ------------------------------------------------------------------
    # loop around orders
    for order_num in order_gen:
        # get this orders values
        y_i = y[order_num]
        yfit_i = yfit[order_num]
        # work out the residuals
        res = y_i - yfit_i
        # ------------------------------------------------------------------
        # set up plot
        gs = dict(height_ratios=[2, 1])
        fig, frames = graph.set_figure(plotter, nrows=2, ncols=1, sharex=True,
                                       gridspec_kw=gs)
        # ------------------------------------------------------------------
        # plot x vs y and yfit
        frames[0].plot(x, y_i, label='data', marker='x', ls='None',
                       color=black)
        frames[0].plot(x, yfit_i, label='fit')
        # plot residuals
        frames[1].plot(x, res, label='residuals')
        # plot legends
        frames[0].legend(loc=0)
        frames[1].legend(loc=0)
        # set labels and title
        targs = ['({0})'.format(kind), found_rv[order_num], ccf_mask]
        title = 'CCF plot {0}\n RV={1:.5f} km/s Mask={2}'.format(*targs)
        if orders is not None:
            title = 'RV Fit plot. Order {0}'.format(order_num)
        frames[0].set(ylabel='CCF', title=title)
        frames[1].set(xlabel='RV [km/s]', ylabel='CCF')
        # ------------------------------------------------------------------
        # adjust size
        fig.subplots_adjust(hspace=0, wspace=0)
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}'.format(order_num)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_ccf_swave_ref(plotter: Plotter, graph: Graph,
                       kwargs: Dict[str, Any]) -> None:
    """
    Graph: CCF spectral wave reference plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    wavemap = kwargs['wavemap']
    image = kwargs['image']
    fiber = kwargs['fiber']
    nbo = kwargs['nbo']
    # optional arguments
    order = kwargs.get('order', None)
    orders = kwargs.get('orders', None)
    # ------------------------------------------------------------------
    if order is None and orders is None:
        order_gen = plotter.plotloop(np.arange(nbo))
        # prompt to start looper
        plotter.close_plots(loop=True)
    # else we check whether orders is set
    elif orders is not None:
        order_gen = list(orders)
    # else we just deal with the order specified
    elif order is not None:
        order_gen = [order]
    else:
        order_gen = [0]
    # ------------------------------------------------------------------
    # loop around orders
    for order_num in order_gen:
        # ------------------------------------------------------------------
        # set up plot
        fig, frame = graph.set_figure(plotter)
        # ------------------------------------------------------------------
        # plot fits
        frame.plot(wavemap[order_num], image[order_num])
        # set title labels limits
        title = 'spectral order {0} fiber {1}'
        frame.set(xlabel='Wavelength [nm]', ylabel='flux',
                  title=title.format(order_num, fiber))
        # ------------------------------------------------------------------
        # update filename (adding order_num to end)
        suffix = 'order{0}_{1}'.format(order_num, fiber)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_ccf_photon_uncert(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: CCF photon uncertainty plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    x = kwargs.get('x')
    y_sp = kwargs.get('y_sp')
    y_ccf = kwargs.get('y_cc')
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # ------------------------------------------------------------------
    # plot fits
    frame.plot(x, y_sp, label='DVRMS Spectrum', marker='x', linestyle='None')
    # plot ccf noise (unless all NaNs)
    if np.sum(np.isnan(y_ccf)) != len(y_ccf):
        frame.plot(x, y_ccf, label='DVRMS CCF', marker='o', linestyle='None')
    # set title labels limits
    title = 'Photon noise uncertainty versus spectral order'
    frame.set(xlabel='Order number', ylabel='Photon noise uncertainty [m/s]',
              title=title)
    # log the y axis
    frame.set_yscale('log')
    # plot a legend
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)



# =============================================================================
# Define polarisation plotting functions
# =============================================================================
def plot_polar_fit_cont(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: Polar fit continuum plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    wavemap = kwargs['wavemap']
    mask = ~kwargs['mask']
    spec = kwargs['spec']
    fspec = kwargs['fspec']
    med_filt = kwargs['med_filt']
    cont = kwargs['cont']
    niter = kwargs['niter']
    rej_low = kwargs['rej_low']
    rej_high = kwargs['rej_high']
    sigm = kwargs['sigm']
    res = kwargs['res']
    ores = kwargs['ores']
    kind = kwargs['kind']
    # ------------------------------------------------------------------
    # set up plot
    if niter > 0:
        fig, frames = graph.set_figure(plotter, ncols=1, nrows=2)
        frame0 = frames[0]
        frame1 = frames[1]
    else:
        fig, frames = graph.set_figure(plotter, ncols=1, nrows=1)
        frame0 = frames[0]
        frame1 = None
    # ------------------------------------------------------------------
    # frame 0
    # ------------------------------------------------------------------
    # plot the valid points of the original data
    frame0.plot(wavemap[~mask], spec[~mask], color='tab:blue', lw=1.0,
                label='Data used')
    # plot the median filtered points
    if med_filt > 0:
        frame0.plot(wavemap[~mask], fspec[~mask],
                    c='tab:cyan', lw=1.0, label='median filter')

    frame0.scatter(wavemap[mask], spec[mask], s=20., marker='d',
                   edgecolors='tab:gray', facecolors='none', lw=0.5,
                   label='Data not used')
    # plot the continuum
    frame0.plot(wavemap, cont, ls='--', color='tab:orange',
                label='Continnum fit')
    # ---------------------------------------------------------------------
    # set up title and labels
    title = '{0}: Fit continuum. Iteration {1}'.format(kind, niter)
    xlabel = 'wavelength [nm]'
    ylabel = 'Spectrum'
    frame0.set(title=title, xlabel=xlabel, ylabel=ylabel)
    frame0.legend(loc=0)
    # ------------------------------------------------------------------
    # frame 2 - only plot for nit > 0
    # ------------------------------------------------------------------
    if niter > 0:
        # plot some horizontal lines at limits
        frame1.axhline(0.0, ls='--', color='tab:orange', lw=1.0)
        frame1.axhline(-rej_low * sigm, ls=':', label='Rejection threshold')
        frame1.axhline(rej_high * sigm, ls=':')
        # plot the points
        frame1.scatter(wavemap[mask], res[mask], s=10.0, marker='d',
                       edgecolors='tab:gray', facecolors='None', lw=0.5,
                       label='Data not used')
        frame1.scatter(wavemap[~mask], ores[~mask], s=10.0, marker='o',
                       edgecolors='tab:blue', facecolors='None', lw=0.5,
                       label='Data used')
        # overplot median filtered spectrum
        if med_filt > 0:
            frame1.scatter(wavemap[~mask], res[~mask], s=5.0, marker='s',
                           edgecolors='tab:cyan', facecolors='None', lw=0.2,
                           label='median filtered data used')
        # ---------------------------------------------------------------------
        # set up labels
        xlabel = 'wavelength [nm]'
        ylabel = 'Residuals'
        frame1.set(xlabel=xlabel, ylabel=ylabel)
        frame1.legend(loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_polar_continuum(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """
    Graph: Polar continuum spectrum plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    props = kwargs['props']
    # get data from props
    wl = props['FLAT_WLDATA']
    pol = 100 * props['FLAT_POL']
    contpol = 100.0 * props['CONT_POL']
    contxbin = props['CONT_POL_XBIN']
    stokes = props['STOKES']['A_1']
    method = props['OBJ.POL.GEN.METHOD']
    nexp = props['N_EXPOSURES']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # set up title
    title = 'Polarimetry: Stokes {0}, Method={1}, for {2} exposures'
    titleargs = [stokes, method, nexp]
    # ------------------------------------------------------------------
    # plot polarimetry data
    frame.plot(wl, pol, linestyle='None', marker='.',
               label='Degree of Polarization', alpha=0.3)
    # plot continuum sample points
    if contxbin is not None:
        # get values
        contxbin = np.array(contxbin)
        contybin = 100. * np.array(props['CONT_POL_YBIN'])
        # plot continuum sampling
        frame.plot(contxbin, contybin, linestyle='None', marker='o',
                   label='Continuum Sampling')
    # plot continuum fit
    frame.plot(wl, contpol, label='Continuum Polarization')
    # ---------------------------------------------------------------------
    # set title and labels
    xlabel = 'wavelength [nm]'
    ylabel = 'Degree of polarization for Stokes {0} [%]'.format(stokes)
    frame.set(title=title.format(*titleargs), xlabel=xlabel, ylabel=ylabel)
    # ---------------------------------------------------------------------
    # plot legend
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_polar_results(plotter: Plotter, graph: Graph,
                       kwargs: Dict[str, Any]) -> None:
    """
    Graph: Polar results plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    props = kwargs['props']
    # get data from props
    wl = props['FLAT_WLDATA']
    pol = 100 * props['FLAT_POL']
    null1 = 100.0 * props['FLAT_NULL1']
    null2 = 100.0 * props['FLAT_NULL2']
    stokes = props['STOKES']['A_1']
    method = props['OBJ.POL.GEN.METHOD']
    nexp = props['N_EXPOSURES']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # set up title
    title = 'Polarimetry: Stokes {0}, Method={1}, for {2} exposures'
    titleargs = [stokes, method, nexp]
    # ---------------------------------------------------------------------
    # plot polarimetry data
    frame.plot(wl, pol, label='Degree of Polarization')
    # plot null1 data
    frame.plot(wl, null1, label='Null Polarization 1', linewidth=0.5, alpha=0.6)
    # plot null2 data
    frame.plot(wl, null2, label='Null Polarization 2', linewidth=0.5, alpha=0.6)
    # ---------------------------------------------------------------------
    # set title and labels
    xlabel = 'wavelength [nm]'
    ylabel = 'Degree of polarization for Stokes {0} [%]'.format(stokes)
    frame.set(title=title.format(*titleargs), xlabel=xlabel, ylabel=ylabel)
    # ---------------------------------------------------------------------
    # plot legend
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_polar_stoke_i(plotter: Plotter, graph: Graph,
                       kwargs: Dict[str, Any]) -> None:
    """
    Graph: Polar Stokes I plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    props = kwargs['props']
    # get data from props
    wl = props['FLAT_WLDATA']
    stokes_i = props['FLAT_STOKESI'] * props['CONT_FLUX']
    stokes_ierr = props['FLAT_STOKESIERR'] * props['CONT_FLUX']
    contxbin = props['CONT_FLUX_XBIN']
    stokes = props['STOKES']['A_1']
    method = props['OBJ.POL.GEN.METHOD']
    nexp = props['N_EXPOSURES']
    cont_flux = props['CONT_FLUX']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter, nrows=1, ncols=1)
    # ------------------------------------------------------------------
    # set up title
    title = 'Polarimetry: Stokes {0}, Method={1}, for {2} exposures'
    titleargs = [stokes, method, nexp]
    # ---------------------------------------------------------------------
    # plot polarimetry data
    frame.errorbar(wl, stokes_i, yerr=stokes_ierr, fmt='.', linestyle='None',
                   label='Stokes I', alpha=0.3, zorder=1)
    # plot continuum sample points
    if contxbin is not None:
        # get values
        contxbin = np.array(contxbin)
        contybin = 100. * np.array(props['CONT_FLUX_YBIN'])
        # plot continuum sampling
        frame.plot(contxbin, contybin, linestyle='None', marker='o',
                   label='Continuum Samples')

    # plot continuum flux
    frame.plot(wl, cont_flux, label='Continuum Flux for Normalization',
               zorder=2)
    # ---------------------------------------------------------------------
    # set title and labels
    xlabel = 'wavelength [nm]'
    ylabel = 'Stokes {0} total flux (ADU)'.format(stokes)
    frame.set(title=title.format(*titleargs), xlabel=xlabel, ylabel=ylabel)
    # ---------------------------------------------------------------------
    # plot legend
    frame.legend(loc=0)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_polar_lsd(plotter: Plotter, graph: Graph,
                   kwargs: Dict[str, Any]) -> None:
    """
    Graph: Polar LSD plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    props = kwargs['props']
    # get data from props
    vels = props['LSD_VELOCITIES']
    zz = props['LSD_STOKESI']
    zz_err = props['LSD_STOKESI_ERR']
    zgauss = props['LSD_STOKESI_MODEL']
    z_p = props['LSD_STOKESVQU']
    z_p_err = props['LSD_STOKESVQU_ERR']
    z_np = props['LSD_NULL']
    z_np_err = props['LSD_NULL_ERR']
    stokes = props['STOKES']['A_1']
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=3, ncols=1)
    # ------------------------------------------------------------------
    frame = frames[0]
    frame.errorbar(vels, zz, yerr=zz_err, fmt='.', color='red')
    frame.plot(vels, zz, '-', linewidth=0.3, color='red')
    frame.plot(vels, zgauss, '-', color='green')
    title = 'LSD Analysis'
    ylabel = 'Stokes I profile'
    xlabel = ''
    # set title and labels
    frame.set(title=title, xlabel=xlabel, ylabel=ylabel)
    # ---------------------------------------------------------------------
    frame = frames[1]
    title = ''
    frame.errorbar(vels, z_p, yerr=z_p_err, fmt='.', color='blue')
    frame.plot(vels, z_p, '-', linewidth=0.5, color='blue')
    ylabel = 'Stokes {0} profile'.format(stokes)
    xlabel = ''
    # set title and labels
    frame.set(title=title, xlabel=xlabel, ylabel=ylabel)
    # ---------------------------------------------------------------------
    frame = frames[2]
    frame.errorbar(vels, z_np, yerr=z_np_err, fmt='.', color='orange')
    frame.plot(vels, z_np, '-', linewidth=0.5, color='orange')
    xlabel = 'velocity (km/s)'
    ylabel = 'Null profile'
    # set title and labels
    frame.set(title=title, xlabel=xlabel, ylabel=ylabel)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define tool plotting functions
# =============================================================================
def plot_logstats_bar(plotter: Plotter, graph: Graph,
                      kwargs: Dict[str, Any]) -> None:
    """
    Graph: Log stats bar plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    started = kwargs['started']
    passed = kwargs['passed']
    ended = kwargs['ended']
    urecipes = kwargs['urecipes']
    # make arrays
    x = np.arange(0, len(urecipes))
    # ------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=1, ncols=2)
    # ------------------------------------------------------------------
    width = 0.3
    frames[0].bar(x - width, started, color='b', label='started',
                  align='center', width=width, zorder=5, alpha=0.875)
    frames[0].bar(x, passed, color='r', label='passed QC',
                  align='center', width=width, zorder=5, alpha=0.875)
    frames[0].bar(x + width, ended, color='g', label='finished',
                  align='center', width=width, zorder=5, alpha=0.875)
    frames[0].set_xticks(x, minor=False)
    frames[0].set_xticklabels(urecipes, rotation=90)
    frames[0].legend(loc=0)
    frames[0].set_ylabel('Number of recipes')
    add_grid(frames[0])
    # ------------------------------------------------------------------
    width = 0.4
    frames[1].bar(x - width / 2, 100 * (started - passed) / started,
                  color='r', label='failed QC', align='center',
                  width=width, zorder=5, alpha=0.875)
    frames[1].bar(x + width / 2, 100 * (started - ended) / started,
                  color='g', label='unfinished (error)', align='center',
                  width=width, zorder=5, alpha=0.875)
    frames[1].set_xticks(x)
    frames[1].set_xticklabels(urecipes, rotation=90)
    frames[1].legend(loc=0)
    frames[1].set_ylabel('Percent of total recipes [%]')
    add_grid(frames[1])
    # adjust size
    fig.subplots_adjust(hspace=0, wspace=0.05, bottom=0.3, top=0.98,
                        left=0.05, right=0.99)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_stats_timing_plot(plotter: Plotter, graph: Graph,
                           kwargs: Dict[str, Any]) -> None:
    """
    Graph: Log stats bar plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get the arguments from kwargs
    logs = kwargs['logs']
    pstats = kwargs['pstats']
    # -------------------------------------------------------------------------
    # get data from logs
    durations = np.array(list(map(lambda x: x.duration, logs)))
    recipes = np.array(list(map(lambda x: x.shortname, logs)))
    start_times = np.array(list(map(lambda x: x.start_time, logs)))
    # filter out NaNs
    nanmask = np.isfinite(durations)
    durations = durations[nanmask]
    recipes = recipes[nanmask]
    start_times = start_times[nanmask]
    # sort by start_times
    sortmask = np.argsort(start_times)
    durations = durations[sortmask]
    recipes = recipes[sortmask]
    # get durations
    durationdict = dict()
    startdict = dict()
    # loop around recipes
    for recipe in recipes:
        if recipe in durationdict:
            continue
        # mask the recipe
        rmask = (recipes == recipe)
        # only add if we have more than 10 recipes
        if len(durations[rmask]) > 10:
            durationdict[recipe] = durations[rmask]
            startdict[recipe] = Time(start_times[rmask], format='unix')
    # re-get recipe names
    rnames = list(durationdict.keys())
    # -------------------------------------------------------------------------
    # plot graphs
    # -------------------------------------------------------------------------
    # force plot settings
    plotter.loop_allowed = True
    # get the plot generator
    generator = plotter.plotloop(rnames)

    indices = dict(zip(rnames, range(len(rnames))))
    # prompt to start looper
    plotter.close_plots(loop=True)
    # loop around recipes
    for recipe in generator:
        # get this recipes values
        durations = durationdict[recipe]
        starts = startdict[recipe]
        # ---------------------------------------------------------------------
        # do not plot less than 10 entries
        if len(durations) < 10:
            continue
        # ---------------------------------------------------------------------
        # set up plot
        fig, gs = graph.set_grid(plotter, nrows=2, ncols=2,
                                 figsize=(12, 12))
        # ---------------------------------------------------------------------
        # first frame: histogram
        frame = fig.add_subplot(gs[0, 0])
        # work out the number of bins
        nbins = np.max([len(durations) // 10, 10])
        # plot the histogram
        frame.hist(durations, bins=nbins)
        # set labels
        frame.set(xlabel='Duration [seconds]',
                  ylabel='Number of recipes')
        # ---------------------------------------------------------------------
        # table
        frame = fig.add_subplot(gs[0, 1])
        # just add the text
        frame.text(0.5, 0.5, pstats[recipe], ha='center', va='center',
                   fontsize=12, style='oblique')
        # turn off this axis
        frame.axis('off')
        # ---------------------------------------------------------------------
        # large frame: dt
        frame = fig.add_subplot(gs[1, :])
        # get time since first
        start0 = (starts - np.min(starts)).to(uu.hr)
        # plot the start vs duration
        frame.plot(start0, durations, ls='None', marker='.')
        frame.set(xlabel='Time since first call [hours]',
                  ylabel='Duration [seconds]')
        plt.suptitle('{0}: {1}'.format(indices[recipe], recipe))
        # ---------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)


def plot_stats_qc_recipe_plot(plotter: Plotter, graph: Graph,
                              kwargs: Dict[str, Any]) -> None:
    """
    Graph: Log stats bar plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get values from kwargs
    xvalues = kwargs['xvalues']
    yvalues = kwargs['yvalues']
    lvalues = kwargs['lvalues']
    llabels = kwargs['llabels']
    recipe_name = kwargs['recipe_name']
    # -------------------------------------------------------------------------
    num_plots = len(xvalues)
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=num_plots, ncols=1,
                                   sharex='all', figsize=(num_plots * 10, 16))
    # deal with only one plot
    if num_plots == 1:
        frames = [frames]
    # -------------------------------------------------------------------------
    for fnum, name in enumerate(xvalues):
        xvalues_i, yvalues_i = xvalues[name], yvalues[name]
        labels_i, lvalues_i = llabels[name], lvalues[name]

        if name == 'Condition':
            # -----------------------------------------------------------------
            # plot passed/running/ended
            frames[fnum].plot(xvalues_i[0], yvalues_i[0], label=labels_i[0],
                              marker='.')
            frames[fnum].plot(xvalues_i[1], yvalues_i[1], label=labels_i[1],
                              marker='.')
            frames[fnum].plot(xvalues_i[2], yvalues_i[2], label=labels_i[2],
                              marker='.')
            # -----------------------------------------------------------------
        else:
            # -----------------------------------------------------------------
            # plot the points as a function of time
            frames[fnum].plot(xvalues_i[0], yvalues_i[0], marker='.', color='b',
                              label=labels_i[0], linestyle='None')
            # plot limits
            for l_it, lvalue in enumerate(lvalues_i[0]):
                if len(lvalue) == 0:
                    continue
                if l_it == 0:
                    frames[fnum].plot(xvalues_i[0], lvalue, linestyle='--',
                                      color='r', label='limit')
                else:
                    frames[fnum].plot(xvalues_i[0], lvalue, linestyle='--',
                                      color='r')
        # plot legend
        frames[fnum].legend(loc=0)
        # add xlabel only on last plot
        if fnum == len(frames) - 1:
            frames[fnum].set(xlabel='MJD')
        # -----------------------------------------------------------------
    # adjust plot
    plt.subplots_adjust(hspace=0, wspace=0, bottom=0.05, top=0.95,
                        right=0.975, left=0.05)
    # add title
    plt.suptitle(recipe_name)
    # -------------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_stats_ram_plot(plotter: Plotter, graph: Graph,
                        kwargs: Dict[str, Any]) -> None:
    """
    Graph: Log stats bar plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    mlines = plotter.matplotlib.lines
    # -------------------------------------------------------------------------
    # get values from kwargs
    time0 = kwargs['time0']
    ram_start = kwargs['ram_start']
    ram_end = kwargs['ram_end']
    rmax_start = kwargs['rmax_start']
    rmax_end = kwargs['rmax_end']
    rmin_start = kwargs['rmin_start']
    rmin_end = kwargs['rmin_end']
    shortnames = kwargs['shortnames']
    shortname_values = kwargs['shortname_values']
    # -------------------------------------------------------------------------
    # set up plot
    fig, frames = graph.set_figure(plotter, nrows=2, ncols=1,
                                   sharex='all', figsize=(16, 16))
    # -------------------------------------------------------------------------
    # plot ram usage
    frames[0].fill_between(time0,
                           np.max([rmax_start, rmax_end], axis=0),
                           np.min([rmin_start, rmin_end], axis=0),
                           color='k', alpha=0.2)

    y = np.mean([ram_start, ram_end], axis=0)
    # eyl = y - np.min([ram_start, ram_end], axis=0)
    # eyu = np.max([ram_start, ram_end], axis=0) - y

    frames[0].plot(time0, y, color='k', marker='None', ls=':')
    # frames[0].errorbar(time0, y, yerr=[eyl, eyu], color='r',
    #                    marker='o', ls='None', alpha=0.25, capsize=5)
    # -------------------------------------------------------------------------
    # add error bars for recipes
    colors = ['r', 'g', 'b', 'm', 'c', 'orange', 'purple'] * 50
    counter = 0
    # flip the list of shortnames
    shortnames = list(shortnames)[::-1]

    for counter, shortname in enumerate(shortnames):

        if 'EXT' in shortname:
            linestyle = '--'
            linewidth = 2
        else:
            linestyle = '-'
            linewidth = 1

        _, _, _, s_start, s_end, r_start, r_end = shortname_values[shortname]

        pargs = [shortname, len(s_start)]
        # log: Adding recipe {0} [{1} entries]
        print(textentry('40-003-00010', args=pargs))

        smed = mp.median([s_start, s_end], axis=0)
        # smin = smed - s_start
        # smax = s_end - smed
        counts = counter + np.linspace(0, 1, len(smed) + 2)[1:-1] - 0.5

        for row in range(len(s_start)):
            frames[1].plot([s_start[row], s_end[row]],
                           [counts[row], counts[row]], color=colors[counter],
                           alpha=0.3, ls=linestyle, linewidth=linewidth)
        frames[1].plot(s_start, counts, marker='+', ms=7,
                       color=colors[counter], ls='None')
        frames[1].plot(s_end, counts, marker='x', ms=7,
                       color=colors[counter], ls='None')

        # plot rise in ram from start to end
        for row in range(len(s_start)):
            frames[0].plot([s_start[row], s_end[row]],
                           [r_start[row], r_end[row]], color=colors[counter],
                           alpha=0.3, ls=linestyle, linewidth=linewidth)
        frames[0].plot(s_start, r_start, marker='+', ms=7,
                       color=colors[counter], ls='None', alpha=0.3)
        frames[0].plot(s_end, r_end, marker='x', ms=7,
                       color=colors[counter], ls='None', alpha=0.3)

    # add a fill between to separate coloured bands
    for counter, shortname in enumerate(shortnames):
        frames[1].fill_between(time0, counter - 0.5, counter + 0.5,
                               color=colors[counter], alpha=0.25)

    # -------------------------------------------------------------------------
    frames[1].set_yticks(range(0, counter + 1))
    frames[1].set_yticklabels(shortnames)
    # set the ytick colours
    for it, tick in enumerate(frames[1].yaxis.get_ticklabels()):
        tick.set_color(colors[it])
    # -------------------------------------------------------------------------
    # set labels
    frames[0].set(ylabel='Mean RAM usuage [GB]')
    frames[1].set(ylabel='Recipe shortname', xlabel='Time since start [hr]')
    plt.suptitle('Memory usuage as a function of time')

    # set limits
    frames[1].set(xlim=[0, np.max(time0)],
                  ylim=[-0.5, len(shortnames) - 0.5])

    # custom legend
    start = mlines.Line2D([], [], color='k', marker='+', ls='None',
                          label='Start of recipe', ms=7)
    end = mlines.Line2D([], [], color='k', marker='x', ls='None',
                        label='End of recipe', ms=7)
    mean = mlines.Line2D([], [], label='Running mean', color='r',
                         marker='None')
    frames[0].legend(handles=[mean, start, end], loc=0)
    frames[1].legend(handles=[start, end], loc=0)

    # -------------------------------------------------------------------------
    # adjust plot
    plt.subplots_adjust(hspace=0, left=0.05, right=0.99, top=0.95,
                        bottom=0.05)

    # -------------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define static file plotting functions
# =============================================================================
def plot_static_det_plot(plotter: Plotter, graph: Graph,
                         kwargs: Dict[str, Any]) -> None:
    """Plot static detector diagnostic data."""
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get values from kwargs
    dark0 = kwargs['dark0']
    recon_amp = kwargs['recon_amp']
    n_amp = kwargs['n_amp']
    amp = kwargs.get('amp', None)
    # work out values
    amps = np.arange(n_amp).astype(int)
    size = dark0.shape
    # plotting kwargs
    pkwargs = dict(origin='lower', cmap='gray', vmin=-0.1, vmax=0.1,
                   aspect='auto')
    # ------------------------------------------------------------------
    # get the plot generator
    if amp is None:
        generator = plotter.plotloop(amps)
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        # just plot this one
        generator = [amp]
    # loop aroun the orders
    for amp in generator:
        fig, frames = graph.set_figure(plotter, nrows=1, ncols=3,
                                       sharex='all', sharey='all')
        # Plot the amplifier region, reconstructed amp, and their
        # difference for visual inspection
        start = amp * (size[1] // n_amp)
        end = (amp + 1) * (size[1] // n_amp)
        # plot the dark, the reconstructed amps and the residual
        frames[0].imshow(dark0[:, start:end], **pkwargs)
        frames[1].imshow(recon_amp, **pkwargs)
        frames[2].imshow(dark0[:, start:end] - recon_amp, **pkwargs)
        # add titles
        frames[0].set(title='Original dark amp {0}'.format(amp))
        frames[1].set(title='Reconstructed amp {0}'.format(amp))
        frames[2].set(title='Corrected dark amp {0}'.format(amp))
        # force a tight layout
        plt.tight_layout()
        # update filename (adding order_num to end)
        suffix = 'amp{0}'.format(amp)
        graph.set_filename(plotter.params, plotter.location, suffix=suffix)
        # ------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)
    # -------------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# largest number of pixels shown along each axis of a detector image
STATIC_DET_DISPLAY_PIX = 1024


def plot_static_det_image(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """Plot one static detector product: the image and its histogram.

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: image (2D), title, units (histogram axis label),
                   vrange (display percentiles, default 1 and 99) and
                   optionally xpix, ypix, nsig (marked pixels, e.g. the hot
                   pixels, coloured by significance)
    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get values from kwargs
    image = np.array(kwargs['image'], dtype=float)
    title = kwargs['title']
    units = kwargs.get('units', 'value')
    vrange = kwargs.get('vrange', [1, 99])
    xpix = kwargs.get('xpix')
    # display range and histogram from the finite pixels (subsampled: a
    #    detector has millions of pixels)
    finite = image[np.isfinite(image)]
    if finite.size > 1_000_000:
        finite = finite[::finite.size // 1_000_000]
    if finite.size:
        vmin, vmax = mp.nanpercentile(finite, vrange)
    else:
        vmin, vmax = 0.0, 1.0
    # bin the image to screen resolution (median of each block): the full
    #    detector would make the figure too large to stay interactive
    nbin = int(np.ceil(max(image.shape) / STATIC_DET_DISPLAY_PIX))
    ny, nx = image.shape[0] // nbin, image.shape[1] // nbin
    shown = image[:ny * nbin, :nx * nbin].reshape(ny, nbin, nx, nbin)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        shown = np.nanmedian(shown, axis=(1, 3)).astype(np.float32)
    # -------------------------------------------------------------------------
    fig, frames = graph.set_figure(plotter, nrows=1, ncols=2,
                                   gridspec_kw=dict(width_ratios=[1.4, 1]))
    frames[0].imshow(shown, origin='lower', cmap='gray', vmin=vmin,
                     vmax=vmax, aspect='auto', interpolation='nearest',
                     extent=(-0.5, nx * nbin - 0.5, -0.5, ny * nbin - 0.5))
    if xpix is not None and len(xpix):
        points = frames[0].scatter(xpix, kwargs['ypix'], c=kwargs['nsig'],
                                   s=4, cmap='plasma')
        plt.colorbar(points, ax=frames[0], label='significance')
    frames[0].set(title=title, xlabel='x [pix]', ylabel='y [pix]')
    if finite.size:
        bins = np.linspace(vmin, vmax, 200)
        frames[1].hist(finite, bins=bins, color='k', histtype='step')
        frames[1].set_yscale('log')
    nbad = int(np.sum(~np.isfinite(image)))
    frames[1].set(xlabel=units, ylabel='pixels',
                  title='{0:.3f}% not finite'.format(
                      100 * nbad / max(1, image.size)))
    plt.tight_layout()
    # -------------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def _static_wave_velocity(ratio: np.ndarray) -> np.ndarray:
    """Relativistic velocity (m/s) of a wavelength ratio.

    :param ratio: Wavelength ratio(s).
    :return: Velocity (m/s).
    """
    ratio2 = np.array(ratio, float) ** 2
    return speed_of_light_ms * (ratio2 - 1) / (ratio2 + 1)


def plot_static_wave_plot(plotter: Plotter, graph: Graph,
                          kwargs: Dict[str, Any]) -> None:
    """Plot the static wavelength solution of each fiber.

    Four panels per fiber: the cavity search (summed significance against
    the cavity D = 2nd), the residuals of the cavity curve D(lambda), the
    residuals of the matched HC lines and the HC rms of each order.

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: solutions (fiber -> solution values of
                   static_coarse_solver.solution_values, with the cavity
                   search values under 'search' for the reference fiber)
                   and optionally fiber (plot only this one)
    :return: None, plots this plot
    """
    # -------------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # get plt
    plt = plotter.plt
    # -------------------------------------------------------------------------
    # get values from kwargs
    solutions = kwargs['solutions']
    fiber = kwargs.get('fiber', None)
    # get the plot generator
    if fiber is None:
        generator = plotter.plotloop(list(solutions.keys()))
        # prompt to start looper
        plotter.close_plots(loop=True)
    else:
        # just plot this one
        generator = [fiber]
    # loop around the fibers
    for fiber in generator:
        values = solutions[fiber]
        fig, frames = graph.set_figure(plotter, nrows=2, ncols=2)
        # ---------------------------------------------------------------------
        # cavity search
        search = values.get('search')
        if search is not None and search.get('has_profile'):
            dmm = np.exp(np.array(search['lnD'])) / 1e6
            for zprof in search['per']:
                frames[0, 0].plot(dmm, zprof, lw=0.5, alpha=0.4)
            frames[0, 0].plot(dmm, search['total'], color='k', lw=1)
            frames[0, 0].axvline(search['peak'] / 1e6, color='r', lw=0.8)
            frames[0, 0].set_xscale('log')
            frames[0, 0].set(xlabel='cavity D = 2nd [mm]',
                             ylabel='summed significance',
                             title='cavity search')
        else:
            text = 'cavity from fiber {0}'.format(values['ref_label'])
            frames[0, 0].text(0.5, 0.5, text, ha='center',
                              transform=frames[0, 0].transAxes)
        # ---------------------------------------------------------------------
        # cavity curve residuals
        keep = np.array(values['cav_keep'], bool)
        if keep.any():
            lam = np.array(values['cav_lam'])[keep]
            cav_l0, cav_ls = values['cav_scale']
            cav_fit = np.polyval(values['cav_fit'], (lam - cav_l0) / cav_ls)
            res = _static_wave_velocity(np.array(values['cav_d'])[keep]
                                        / cav_fit)
            cav_order = np.array(values['cav_order'])[keep]
            points = frames[0, 1].scatter(lam, res, s=3, cmap='viridis',
                                          c=cav_order)
            frames[0, 1].set_ylim(np.nanpercentile(res, [1, 99]) * 1.5)
            fig.colorbar(points, ax=frames[0, 1], label='order')
        frames[0, 1].set(xlabel='wavelength [nm]',
                         ylabel='cavity residual [m/s]',
                         title='D(lambda), degree {0}'.format(
                             values['cav_degree']))
        # ---------------------------------------------------------------------
        # HC residuals
        frames[1, 0].scatter(values['hc_cat'], values['hc_res'], s=2,
                             c=values['hc_order'], cmap='viridis')
        frames[1, 0].set(xlabel='wavelength [nm]',
                         ylabel='HC residual [m/s]')
        # ---------------------------------------------------------------------
        # rms per order (solved in black, filled in orange)
        orders = np.arange(values['norders'])
        colors = ['k' if status == 'solved' else 'orange'
                  for status in values['status']]
        frames[1, 1].bar(orders, np.nan_to_num(values['rms']), color=colors)
        frames[1, 1].set(xlabel='order', ylabel='HC rms [m/s]')
        # ---------------------------------------------------------------------
        summary = values['summary']
        title = 'fiber {0}: {1}/{2} orders, {3} HC lines, rms {4:.0f} m/s'
        plt.suptitle(title.format(fiber, summary.get('n_orders', 0),
                                  values['norders'],
                                  summary.get('n_lines', 0),
                                  summary.get('rms', np.nan)))
        # force a tight layout
        plt.tight_layout()
        # update filename (adding the fiber to the end)
        graph.set_filename(plotter.params, plotter.location, suffix=fiber)
        # ---------------------------------------------------------------------
        # wrap up using plotter
        plotter.plotend(graph)
    # -------------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Define other plotting functions
# =============================================================================
def plot_image(plotter: Plotter, graph: Graph,
               kwargs: Dict[str, Any]) -> None:
    """
    Generic image plotter

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    image = kwargs['image']
    origin = kwargs.get('origin', 'lower')
    aspect = kwargs.get('aspect', 'auto')
    vmin = kwargs.get('vmin', None)
    vmax = kwargs.get('vmax', None)
    xlabel = kwargs.get('xlabel', None)
    ylabel = kwargs.get('ylabel', None)
    title = kwargs.get('title', None)
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # ------------------------------------------------------------------
    # add cursor
    cursor = ClickCursor(fig, frame)
    fig.canvas.mpl_connect('button_press_event', cursor.mouse_click)
    # ------------------------------------------------------------------
    # plot image
    frame.imshow(image, origin=origin, aspect=aspect, vmin=vmin,
                 vmax=vmax)
    # ------------------------------------------------------------------
    # adjust axes
    if xlabel is not None:
        frame.set_xlabel(xlabel)
    if ylabel is not None:
        frame.set_ylabel(ylabel)
    if title is not None:
        frame.set_title(title)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


def plot_plot(plotter: Plotter, graph: Graph,
              kwargs: Dict[str, Any]) -> None:
    """
    Generic print position on click plot

    :param plotter: core.plotting.Plotter instance
    :param graph: Graph instance
    :param kwargs: keyword arguments to get plotting parameters from

    :return: None, plots this plot
    """
    # ------------------------------------------------------------------
    # start the plotting process
    if not plotter.plotstart(graph):
        return
    # copy kwargs
    kwargs = dict(kwargs)
    # ------------------------------------------------------------------
    # get the arguments from kwargs
    x = np.array(kwargs['x'])
    del kwargs['x']
    y = np.array(kwargs['y'])
    del kwargs['y']
    # ------------------------------------------------------------------
    # we don't want fiber in kwargs
    if 'fiber' in kwargs:
        del kwargs['fiber']
    # ------------------------------------------------------------------
    # get the xlabel and clean from keyword args
    xlabel = kwargs.get('xlabel', None)
    if 'xlabel' in kwargs:
        del kwargs['xlabel']
    # get the ylabel and clean from keyword args
    ylabel = kwargs.get('ylabel', None)
    if 'ylabel' in kwargs:
        del kwargs['ylabel']
    # get the title (and clean from keyword args)
    title = kwargs.get('title', None)
    if 'title' in kwargs:
        del kwargs['title']
    # ------------------------------------------------------------------
    # set up plot
    fig, frame = graph.set_figure(plotter)
    # ------------------------------------------------------------------
    # add cursor
    cursor = ClickCursor(fig, frame)
    fig.canvas.mpl_connect('button_press_event', cursor.mouse_click)
    # ------------------------------------------------------------------
    # plot image
    frame.plot(x, y, **kwargs)
    # ------------------------------------------------------------------
    # adjust axes
    if xlabel is not None:
        frame.set_xlabel(xlabel)
    if ylabel is not None:
        frame.set_ylabel(ylabel)
    if title is not None:
        frame.set_title(title)
    # ------------------------------------------------------------------
    # wrap up using plotter
    plotter.plotend(graph)


# =============================================================================
# Start of code
# =============================================================================
# Main code here
if __name__ == "__main__":
    # ----------------------------------------------------------------------
    # print 'Hello World!'
    print("Hello World!")

# =============================================================================
# End of code
# =============================================================================

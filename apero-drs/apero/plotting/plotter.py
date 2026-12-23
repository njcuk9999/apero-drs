#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Core plotting orchestration and summary-document generation for APERO.

Created on 2019-01-19 at 13:45

@author: cook
"""
import os
import importlib
import platform
from collections import OrderedDict
from collections.abc import Iterable
from typing import Any, Generator, List, Tuple, Union

import matplotlib
import numpy as np
from astropy.table import Table
from matplotlib import _pylab_helpers

from aperocore.base import base
from aperocore import drs_lang
from aperocore import math as mp
from aperocore.core import drs_log
from aperocore.core import drs_misc
from aperocore.constants import load_functions
from aperocore.constants import param_functions
from apero.utils import drs_recipe
from apero.io import drs_path
from apero.plotting import drs_html
from apero.plotting import latex
from apero.plotting import loop_replay
from apero.plotting import plot_functions
from apero.instruments import select
from apero.base import base as apero_base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'plotting.core.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# Get function string
display_func = drs_misc.display_func
# Get Logging function
WLOG = drs_log.wlog
# get exceptions
AperoCodedException = drs_log.AperoCodedException
# get ParamDict
ParamDict = param_functions.ParamDict
DrsRecipe = drs_recipe.DrsRecipe
# Get the text types
textentry = drs_lang.textentry
# alias pcheck
pcheck = param_functions.PCheck(wlog=WLOG)
# get plotting definitions
definitions = plot_functions.definitions
# get Graph function
Graph = plot_functions.Graph
# -----------------------------------------------------------------------------
# storage of modules (so we only load them once)
PLT_MOD = None
MPL_MOD = None
# -----------------------------------------------------------------------------
# get latex string cleaning function
clean = latex.clean


# =============================================================================
# Define plotting class
# =============================================================================
class Plotter:
    def __init__(self, params: ParamDict, recipe: Union[DrsRecipe, None] = None,
                 mode: Union[int, None] = None) -> None:
        """
        Constructor for the plotter class

        :param params: ParamDict, parameter dictionary of constants
        :param recipe: DrsRecipe or None, the recipe that called this plotter
        :param mode: int or None, this is the plot mode, if None uses
                     'GLOBAL.PLOT_MODE' from params
        """
        # set params and recipe
        self.params = params
        self.recipe = recipe
        # deal with no recipe set
        if recipe is None:
            self.recipename = 'Unknown'
            self.used_command = 'None'
        # else get recipe name and used command from recipe instance
        else:
            self.recipename = '{0} ({1})'.format(recipe.name, recipe.shortname)
            self.used_command = self.recipe.used_command
        # deal with plot mode
        if mode is None:
            self.plotoption = params['GLOBAL.PLOT_MODE']
        else:
            self.plotoption = mode
        if self.plotoption == 0 and self.streaming:
            self.plotoption = 1
        # a streamed run may stream its debug plots too (onboarding: one
        #    element per plot loop, see loop_replay)
        if self.stream_debug and self.plotoption < 2:
            self.plotoption = 2
        # yaml and names are not to start with
        self.yaml = None
        self.names = []
        # flag to run get plot switches
        self.has_plot_switches = False
        # set up the plot switches
        self.plot_switches = OrderedDict()
        # flag whether we have debug plots
        self.has_debugs = False
        # save stats to here
        self.stat_dict = OrderedDict()
        # set stats unset (will be filled with a astropy.Table if used)
        self.stats = None
        # storage for qc parameters
        self.qc_params = OrderedDict()
        # storage for warnings (will be filled with a list when used)
        self.warnings = None
        # storage for the pid directory
        self.pid_dir = ''
        # ------------------------------------------------------------------
        # storage of debug plots
        self.debug_graphs = OrderedDict()
        # flag for open plots
        self.plots_active = False
        # flag for allowing loops in plotting (not allowed for summary)
        self.loop_allowed = True
        # ------------------------------------------------------------------
        # summary file location
        self.location = None
        self.summary_filename = None
        # storage of summary plots
        self.summary_graphs = OrderedDict()
        # ------------------------------------------------------------------
        # matplotlib modules
        self.backend = None
        self.plt: Any = None
        self.matplotlib = None
        self.axes_grid1 = None
        # track whether the current plot call is forced
        self.force_plot_active = False
        self._stream_baseline = None
        self._stream_touched = set()
        self._stream_selected = []
        # the plot call whose loops draw one element (see loop_replay)
        self._loop_call = None
        self._loop_count = 0

    @property
    def streaming(self) -> bool:
        """
        Whether figures are streamed to a GUI (an apero_queue or onboarding
        run with APERO_QUEUE_PLOTS=1 and a stream folder)

        :return: bool, True when figures are streamed
        """
        return (os.environ.get('APERO_QUEUE_PLOTS') == '1'
                and bool(os.environ.get('APEROCORE_PLOT_STREAM_DIR')))

    @property
    def stream_debug(self) -> bool:
        """
        Whether debug plots are streamed too, each plot loop drawing one
        element (APERO_PLOT_STREAM_DEBUG=1 on a streamed run; the GUI
        redraws the other elements, see loop_replay)

        :return: bool, True when debug plots are streamed
        """
        return self.streaming and loop_replay.stream_debug()

    def set_location(self, iteration: int = 0) -> None:
        """
        Set the plot directory path

        Sets:
        - self.pid_dir - plot directory name
        - self.location - full path to plot directory
        - self.summary_filename - full path to summary file

        :param iteration: int, the iteration number (used when we have
                          multiple plots of the same type)
        :return: None, updates attributes pid_dir, location and summary_filename
        """
        # get name and location
        if self.recipe is None:
            rname = 'None'
        else:
            rname = self.recipe.name
        # get directory
        pid = self.params['PID'].lower()
        self.pid_dir = '{0}_{1}_{2}'.format(pid, rname, iteration + 1)
        # get root plot path
        plot_path = self.params['PATH.PLOT']
        # get night name (and deal with unset/other)
        obs_dir = self.params.get('OBS_DIR', None)
        if obs_dir is None or obs_dir == '':
            obs_dir = 'other'
        # construct summary pdf
        path = str(os.path.join(plot_path, obs_dir, self.pid_dir))
        # create folder it if doesn't exist
        drs_path.makedirs(path)
        # create the summary plot name
        filename = 'summary_{0}_{1}'.format(pid, rname)
        # make filename all lower case
        filename = filename.lower()
        # update these values
        self.location = path
        self.summary_filename = os.path.join(path, filename)
        # update location for logging
        if self.recipe.log is not None:
            self.recipe.log.set_plot_dir(self.params, self.location)

    def __call__(self, name: str, func: Union[Any, None] = None,
                 fiber: Union[str, None] = None,
                 _force: bool = False,
                 force_plot: bool = False,
                 **kwargs: Any) -> int:
        """
        Function used to plot a specific graph (name needs to be defined in
        plot functions), keyword arguments are passed to plotting function

        :param name: string, the name of the graph to plot
        :param func: if defined this is the function kwargs are passed to
        :param fiber: str or None, fiber name (added to kwargs)
        :param _force: bool, internal force flag; bypasses all plot-switch
                       and plotoption guards and forces an interactive
                       matplotlib backend
        :param force_plot: bool, public alias for _force; set True from call
                           sites to force the plot regardless of DEBUG.PLOT.*
                           switches or the global plot mode
        :param kwargs: keyword arguments passed to graph function

        :type name: str
        :type func: function
        :type fiber: str or None
        :type _force: bool
        :type force_plot: bool

        :return: Returns 1 if plot or 0 elsewise
        :rtype: int
        """
        # force_plot is the public alias; either flag activates forced mode
        _force = _force or force_plot
        # ------------------------------------------------------------------
        # set self.plot_switches via _get_plot_switches()
        self._get_plot_switches()
        # set matplotlib via _get_matplotlib()
        self._get_matplotlib(force=_force)
        # ------------------------------------------------------------------
        # deal with location not set
        if self.recipe is None:
            self.location = './'
        elif self.location is None:
            # error: Plotter error: must set file location before any plotting
            #     is called with plot(). \n Please set with plot.set_location()
            #     \n Function = {0}
            raise AperoCodedException(self.params, '00-100-00003',
                                      targs=[str(func)])
        # ------------------------------------------------------------------
        # deal with no plot needed
        if self.plotoption == 0 and not _force:
            # debug: Plotting: plotting skipped (DRS_PLOT = 0)
            WLOG(self.params, 'debug', textentry('90-100-00002'))
            return 0
        # ------------------------------------------------------------------
        # deal with no plot needed
        cond_debug_done = ((self.plotoption == 1)
                           and (name in self.debug_graphs)
                           and not _force)
        if cond_debug_done:
            # debug: Plotting: plotting skipped (DRS_PLOT = 0)
            WLOG(self.params, 'debug', textentry('90-100-00002'))
            return 0
        # ------------------------------------------------------------------
        # add fiber to keyword arguments
        kwargs['fiber'] = fiber
        # ------------------------------------------------------------------
        # deal with func being set
        if func is not None:
            func(self, None, kwargs)
        # ------------------------------------------------------------------
        # get the function to pass
        plot_obj = self._get_func(name)
        # ------------------------------------------------------------------
        # deal with debug plots (that should be skipped if PLOT_{NAME} is False)
        if _force:
            pass
        # a run streaming every debug plot ignores the switches
        elif self.stream_debug:
            pass
        elif name in self.plot_switches:
            # do not need to turn off/on summary plots
            if plot_obj.kind in ['summary', 'show']:
                pass
            # if it is check whether it is set to False
            elif not self.plot_switches[name]:
                # text: Plotting: plotting skipped (DEBUG.PLOT.{0} = False)
                dmsg = textentry('40-100-01013', args=[name.upper()])
                WLOG(self.params, '', dmsg)
                # if it is check whether it is set to False
                return 0
        # do not plot if we are in debug mode and plot = 0 or 1
        if plot_obj.kind == 'debug':
            if self.plotoption in [0, 1] and not _force:
                return 0

        # deal with show graphs
        if plot_obj.kind == 'show' or _force:
            self._get_matplotlib(force=True)

        # ------------------------------------------------------------------
        # must be in plot lists (unless recipe is not defined)
        if _force:
            pass
        elif self.recipe is None:
            # log: plotting debug plot
            # log: Plotting plot: {0}
            WLOG(self.params, '', textentry('40-100-00007', args=[name]))
        elif name in self.recipe.debug_plots:
            # log: plotting debug plot
            # log: Plotting debug plot: {0}
            WLOG(self.params, '', textentry('40-100-00002', args=[name]))
        elif name in self.recipe.summary_plots:
            # log: plotting summary plot
            # log: Plotting summary plot: {0}
            WLOG(self.params, '', textentry('40-100-00003', args=[name]))
        elif self.stream_debug:
            # a run streaming every debug plot also draws the plots of the
            #    functions it shares with other recipes
            # log: Plotting plot: {0}
            WLOG(self.params, '', textentry('40-100-00007', args=[name]))
        else:
            # else log an error
            eargs = [name, self.recipe.name]
            # error: Plotter error: graph name = '{0}' was not defined for
            #     recipe {1}. \n Please check recipe definitions
            #     ('set_debug_plots' and 'set_summary_plots')
            raise AperoCodedException(self.params, '00-100-00002', targs=eargs)
        # ------------------------------------------------------------------
        # new instance of the plot object
        plot_inst = plot_obj.copy()
        # set output file name
        plot_inst.set_filename(self.params, self.location, fiber)
        # record whether this call is running in forced plotting mode
        prev_force = self.force_plot_active
        self.force_plot_active = _force
        previous_baseline = self._stream_baseline
        previous_touched = self._stream_touched
        previous_selected = self._stream_selected
        original_figure = None
        original_gcf = None
        if os.environ.get('APEROCORE_PLOT_STREAM_DIR'):
            self._stream_baseline = dict()
            self._stream_touched = set()
            self._stream_selected = []
            self._reset_stream_baseline()
            original_figure = self.plt.figure
            original_gcf = self.plt.gcf

            def select_figure(*args: Any, **kwargs: Any) -> Any:
                """Record explicit figure selection during this plot call."""
                figure = original_figure(*args, **kwargs)
                if figure not in self._stream_selected:
                    self._stream_selected.append(figure)
                return figure

            def current_figure() -> Any:
                """Record access to the current figure during this plot."""
                figure = original_gcf()
                if figure not in self._stream_selected:
                    self._stream_selected.append(figure)
                return figure

            self.plt.figure = select_figure
            self.plt.gcf = current_figure
        previous_loop = self._loop_call
        if self.stream_debug:
            self._loop_call = dict(name=name, kwargs=kwargs, loops=[],
                                   saved=None)
        try:
            # execute the plotting function
            plot_inst.func(self, plot_inst, kwargs)
        except Exception as error:
            # a debug plot streamed by onboarding must not stop the recipe
            if not (self.stream_debug and plot_obj.kind == 'debug'):
                raise
            # warning: Debug plot {0} failed and was skipped: {1}
            wargs = [name, '{0}: {1}'.format(type(error).__name__, error)]
            WLOG(self.params, 'warning', textentry('10-100-01005',
                                                   args=wargs))
            self.plt.close('all')
            return 0
        finally:
            self._loop_call = previous_loop
            if self._stream_baseline is not previous_baseline:
                self.plt.figure = original_figure
                self.plt.gcf = original_gcf
                self._restore_stream_callbacks()
                self._stream_baseline = previous_baseline
                self._stream_touched = previous_touched
                self._stream_selected = previous_selected
            # restore the previous forced plotting state after this plot
            self.force_plot_active = prev_force
        # ------------------------------------------------------------------
        # if successful return 1
        return 1

    def plotstart(self, graph: Graph) -> bool:
        """
        Find out whether we should start this plot (or skip).

        Bases this on graph.kind and self.plotoption

        :param graph: Graph instances, has atrribute "kind"
        :return:
        """
        if graph.kind == 'debug':
            # must make sure we are not asking user to see plot in
            #   summary mode
            self.loop_allowed = True
            # a forced plot bypasses the global plot mode guard entirely
            if self.force_plot_active:
                return True
            # if we are in interactive mode turn it on
            if self.plotoption == 2 and not self._headless_stream():
                self.interactive(True)
            # if we are in any mode that is non-zero turn plotting on
            if self.plotoption > 1:
                return True
            # else turn plotting off
            else:
                return False
        # if we are dealing with a summary plot return true
        elif graph.kind == 'summary':
            # must make sure we are not asking user to see plot in
            #   summary mode
            self.loop_allowed = False
            return True

        elif graph.kind == 'show':
            self.loop_allowed = False
            return True
        else:
            # must make sure we are not asking user to see plot in
            #   summary mode
            self.loop_allowed = True
            # return False --> plot not allowed
            return False

    def plotend(self, graph: Graph) -> None:
        """
        Perform the final plotting tasks before properly closing all
        plots

        :param graph: Graph instance

        :return: None - saves / closes plots
        """
        self._stream_plot(graph)
        # deal with debug plots
        if graph.kind == 'debug':
            # a forced debug plot must always be shown immediately
            if self.force_plot_active:
                # only show if backend is interactive
                if self._backend_can_show():
                    self.plt.show(block=True)
                self.plt.close()
            # we shouldn't have got here but if plot=0 do not plot
            elif self.plotoption == 1:
                pass
            # if plot = 1 we are in interactive mode
            elif self.plotoption == 2:
                self.interactive(False)
                if not self._headless_stream():
                    # add debug plots
                    self.debug_graphs[graph.name] = graph.copy()
                    # mark that we have plots active
                    self.plots_active = True
            # if plot = 2 we need to show the plot
            elif self.plotoption == 3:
                # only show if backend is interactive
                if self._backend_can_show():
                    self.plt.show(block=True)
                self.plt.close()
        # deal with summary plots
        elif graph.kind == 'summary':
            # 1. save to file
            self.interactive(False, show=False)
            # loop around extensions
            for ext in self.params['PLOT.CORE.PLOT_EXT']:
                self.plt.savefig(graph.filename + ext, dpi=graph.dpi)
            # close graph
            self.plt.close()
            # 2. add graph to summary plots
            self.summary_graphs[graph.filename] = graph.copy()
        # deal with show plots
        elif graph.kind == 'show':
            # only show if backend is interactive
            if self._backend_can_show():
                self.plt.show(block=True)
            self.plt.close()
        else:
            pass
        if self._stream_baseline is not None:
            self._reset_stream_baseline()

    def _headless_stream(self) -> bool:
        """Return whether streaming is enabled in a headless Linux session."""
        enabled = bool(os.environ.get('APEROCORE_PLOT_STREAM_DIR'))
        linux = platform.system().lower() == 'linux'
        display = os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')
        # a run streaming its debug plots never asks (onboarding)
        if enabled and loop_replay.stream_debug():
            return True
        return enabled and linux and not display

    def _restore_stream_callbacks(self) -> None:
        """Restore retained figures' original matplotlib stale callbacks."""
        if self._stream_baseline is not None:
            for figure, callback in self._stream_baseline.items():
                figure.stale_callback = callback

    def _reset_stream_baseline(self) -> None:
        """Track open figure identities and subsequent changes to them."""
        self._restore_stream_callbacks()
        self._stream_baseline = dict()
        self._stream_touched = set()
        self._stream_selected = []
        managers = _pylab_helpers.Gcf.get_all_fig_managers()
        for manager in managers:
            figure = manager.canvas.figure
            previous = figure.stale_callback
            self._stream_baseline[figure] = previous

            def track_stale(artist: Any, stale: bool,
                            callback: Any = previous) -> None:
                """Record changes while preserving the original callback."""
                if stale:
                    self._stream_touched.add(artist)
                if callback is not None:
                    callback(artist, stale)

            figure.stale_callback = track_stale

    def _stream_plot(self, graph: Graph) -> None:
        """
        Stream figures created or modified since the previous plot boundary.

        :param graph: Graph, the plot identity and description
        :return: None
        """
        if not os.environ.get('APEROCORE_PLOT_STREAM_DIR'):
            return
        if self._stream_baseline is None:
            figures = [self.plt.gcf()] if self.plt.get_fignums() else []
        else:
            managers = _pylab_helpers.Gcf.get_all_fig_managers()
            figures = [manager.canvas.figure for manager in managers]
            figures = [figure for figure in figures
                       if figure not in self._stream_baseline
                       or figure in self._stream_touched]
            figures = self._stream_selected + [
                figure for figure in figures
                if figure not in self._stream_selected]
            self._restore_stream_callbacks()
        for figure in figures:
            self._stream_figure(graph, figure)
            if (graph.kind == 'debug' and self.plotoption == 2
                and self._headless_stream()):
                self.plt.close(figure)

    def _stream_figure(self, graph: Graph, figure: Any) -> None:
        """Stream one figure, restoring its original GUI metadata afterward.

        :param graph: Graph, the plot identity and description
        :param figure: matplotlib Figure to stream
        :return: None
        """
        try:
            from aperocore.gui import mpl_stream
            missing = object()
            previous = getattr(figure, 'gui_info', missing)
            info = dict(previous) if isinstance(previous, dict) else dict()
            info['name'] = graph.name
            info['description'] = graph.description
            loop = self._loop_info()
            if loop is not None:
                info['loop'] = loop
            func = graph.func
            if func is not None:
                func_type = type(func)
                module = getattr(func, '__module__', func_type.__module__)
                name = getattr(func, '__qualname__', func_type.__qualname__)
                info['func'] = '{0}.{1}'.format(module, name)
            figure.gui_info = info
            try:
                mpl_stream.stream_figure(figure)
            finally:
                if previous is missing:
                    del figure.gui_info
                else:
                    figure.gui_info = previous
        except Exception:
            return

    def _backend_can_show(self) -> bool:
        """Return True when the current matplotlib backend supports GUI."""
        if self.matplotlib is None:
            return False
        if self.backend is None:
            self.backend = str(self.matplotlib.get_backend())
        try:
            interactive_bk = self.matplotlib.rcsetup.interactive_bk
        except Exception:
            interactive_bk = ['Qt5Agg', 'GTKAgg', 'TKAgg', 'WXAgg',
                              'MacOSX', 'QtAgg', 'TkAgg', 'nbAgg',
                              'WebAgg']
        backend = str(self.backend).lower()
        interactive = list(map(lambda x: str(x).lower(), interactive_bk))
        return backend in interactive

    def plotloop(self, 
                 looplist: Union[list, np.ndarray, Iterable]) -> Generator:
        """
        A generator to loop around plotting instants and ask the user
        whether they want the previous, next, or a specific element in a
        list of iterables

        :param looplist: list, np.array or iterable - the 'list' to generate
                         the asked parameters from

        :return: Generator - yield the value in the list asked for by the user
                 or ends loop if user wishes
        """
        if self._headless_stream():
            try:
                values = list(looplist)
            except Exception:
                raise AperoCodedException(self.params, '00-003-00038')
            # onboarding: one element (the GUI redraws the others)
            if self._loop_call is not None and len(values) > 0:
                yield values[self._loop_element(values)]
                return
            yield from values
            return
        # must run in plot mode 2
        if self.plotoption == 2:
            current_mode = 1
            self.plotoption = 3
            self.interactive(False)
        else:
            current_mode = None
        # check that looplist is a valid list
        if not isinstance(looplist, list):
            # noinspection PyBroadException
            try:
                looplist = list(looplist)
            except Exception as _:
                # error: Must be a list
                raise AperoCodedException(self.params, '00-003-00038')

        # test for string list
        if len(looplist) > 0:
            strlist = isinstance(looplist[0], str)
        else:
            strlist = False
        # ---------------------------------------------------------------------
        # define message to give to user
        if strlist:
            # text: Plot loop navigation: \n [L]ist options \n Go to \n
            #     [P]revious plot \n [N]ext plot \n [E]nd plotting \n Number
            #     from [0 to {0}]:
            message = textentry('40-100-00009', args=[len(looplist) - 1])
        else:
            # text: Plot loop navigation: Go to \n [P]revious plot \n [N]ext
            #     plot \n [E]nd plotting \n Number from [0 to {0}]:
            message = textentry('40-100-00001', args=[len(looplist) - 1])
        # ---------------------------------------------------------------------
        # start the iterator at zero
        it = 0
        first = True
        # loop around until we hit the length of the loop list
        while it < len(looplist):
            # deal with end of looplist
            if it == len(looplist):
                # must set the mode back to original (if changed)
                if current_mode is not None:
                    self.plotoption = current_mode
                    self.interactive(True)
                # break out of while
                break
            # if this is the first iteration do not print message
            if first:
                # yield the first iteration value
                yield looplist[it]
                # increase the iterator value
                it += 1
                first = False
            # deal with loops not being allowed to have user input
            #    (for summary plots)
            elif not self.loop_allowed:
                yield looplist[it]
                # increase the iterator value
                it += 1
            # else we need to ask to go to previous, next or end
            else:
                # get user input
                userinput = input(message)
                # deal with no input
                if len(userinput) == 0:
                    # must set the mode back to original (if changed)
                    if current_mode is not None:
                        self.plotoption = current_mode
                        self.plt.ion()
                    # break out of while
                    break
                # try to cast into a integer
                # noinspection PyBroadException
                try:
                    userinput = int(userinput)
                except Exception as _:
                    userinput = str(userinput)
                # if 'l' in user input we assume they want to list options
                if strlist and 'L' in str(userinput).upper():
                    # log: Options are:
                    print(textentry('40-003-00013'))
                    for jt in range(len(looplist)):
                        print('\t{0}: {1}'.format(jt, looplist[jt]))
                    continue
                # if 'p' in user input we assume they want to go to previous
                elif 'P' in str(userinput).upper():
                    yield looplist[it - 1]
                    it -= 1
                # if 'n' in user input we assume they want to go to next
                elif 'N' in str(userinput).upper():
                    yield looplist[it + 1]
                    it += 1
                elif isinstance(userinput, int):
                    it = userinput
                    # deal with it too low
                    if it < 0:
                        it = 0
                    # deal with it too large
                    elif it >= len(looplist):
                        it = len(looplist) - 1
                    # yield the value of it
                    yield looplist[it]
                # else we assume the loop is over and we want to exit
                else:
                    # must set the mode back to original (if changed)
                    if current_mode is not None:
                        self.plotoption = current_mode
                        self.plt.ion()
                    # break out of while
                    break

    def _loop_element(self, values: list) -> int:
        """
        Choose the element a plot loop draws on a run streaming its debug
        plots, and save the plot call's inputs the first time (so the GUI
        can redraw any other element, see loop_replay)

        :param values: list, the loop elements

        :return: int, the position of the element to draw
        """
        call = self._loop_call
        position = len(call['loops'])
        indices = loop_replay.replay_indices()
        if indices is not None and position < len(indices):
            index = min(max(indices[position], 0), len(values) - 1)
        else:
            index = loop_replay.default_index(values)
        call['loops'].append(dict(labels=loop_replay.loop_labels(values),
                                  index=index))
        if call['saved'] is None:
            call['saved'] = dict()
            directory = os.environ.get('APEROCORE_PLOT_STREAM_DIR')
            if indices is None and directory:
                self._loop_count += 1
                stem = '{0}-{1:04d}'.format(os.getpid(), self._loop_count)
                call['saved'] = loop_replay.write_replay(
                    directory, stem, call['name'], call['kwargs'],
                    self.params)
        return index

    def _loop_info(self) -> Union[dict, None]:
        """
        The loops of the current plot call (streamed with its figures)

        :return: dict(loops, replay or reason) or None without loops
        """
        call = self._loop_call
        if call is None or not call['loops']:
            return None
        info = dict(loops=[dict(labels=list(loop['labels']),
                                index=loop['index'])
                           for loop in call['loops']])
        info.update(call['saved'] or dict())
        return info

    def closeall(self) -> None:
        """Close all active matplotlib figures managed by this plotter."""
        """
        Close all matplotlib plots currently open

        :return None:
        """
        # mark that we have plots active
        self.plots_active = False
        # close all plots
        self.plt.close('all')

    def close_plots(self, loop: bool = False) -> None:
        """
        Asks the user whether they want to close plots (used in specific
        plot modes where many graphs may need to be closed)

        :param loop: bool, if True this is inside a loop

        :return: None, closes all plots if user selected "Y"
        """
        if self._headless_stream():
            return
        # make sure we have plots open
        if not self.plots_active:
            return
        # deal with closing loop plots
        if loop:
            # log: Plotting: Must close other plots before a loop debug plot.
            WLOG(self.params, 'info', textentry('40-100-00006'), printonly=True)
        # log message asking to close plots
        # log: Close plots? [Y]es or [N]o
        WLOG(self.params, 'info', textentry('40-003-00003'), printonly=True)
        # deal with input method
        uinput = str(input('[Y]es or [N]o:\t'))
        # if yes close all plots
        if 'Y' in uinput.upper():
            # close any open plots properly
            self.closeall()

    def interactive(self, switch: bool = False,
                    show: bool = True) -> None:
        """
        plt.ion()/plt.ioff() sometimes does not work in debug mode
        therefore we must catch it.

        :param switch: bool, if True turn on interactive mode else turn it off
        :param show: bool, if True show and close
        :type switch: bool

        :return: None
        """
        # if switch is True turn on interactive mode
        if switch:
            # noinspection PyBroadException
            try:
                self.plt.ion()
            except Exception as _:
                pass
        # else we assume switch is False and turn off interactive mode
        #    note here we show and close plots in case anything was opened
        #    in interactive mode and is now stuck open
        else:
            # noinspection PyBroadException
            try:
                self.plt.ioff()
            except Exception as _:
                if show:
                    # only show if backend is interactive
                    if self.plt.isinteractive():
                        self.plt.show()
                    self.plt.close()
                else:
                    pass

    # ------------------------------------------------------------------
    # summary methods
    # ------------------------------------------------------------------
    def summary_document(self, iteration: Union[int, None] = None,
                         qc_params: Union[List[Any], None] = None,
                         stats: Union[Table, None] = None,
                         warnings: bool = True) -> None:
        """
        Produce the summary document(s) using all parameters saved in the
        plot class so far, this may include:

        1. adds any summary plots
        2. stats (i.e. header keys)
        3. quality control

        to html and / or latex depending on setup

        :param iteration: int or None, if set this document has iterations
                          and thus the location/path/filename may need to change
        :param qc_params: list or None, add the qc_params at this point
                          they can also be added prior to this point
        :param stats: Table or None, add the stats at this point, they can
                      also be added prior to this point
        :param warnings: bool, if True adds the warnings to the summary

        :return: None writes html / latex files
        """
        func_name = display_func('summary_document', __NAME__,
                                 'Plotter')
        # deal with iteration set
        if iteration is not None:
            self.set_location(iteration)
        # deal with no stats
        if stats is None:
            # process stats
            self.summary_stats()
            # set stats to internal stats
            stats = self.stats
        # ------------------------------------------------------------------
        # summary plot in latex
        # ------------------------------------------------------------------
        # set latex doc to None
        latexdoc = None
        # only do this is user requires it
        if 'TOOLS.GEN.SUMMARY_LATEX_PDF' in self.params:
            if self.params['TOOLS.GEN.SUMMARY_LATEX_PDF']:
                try:
                    # log progress
                    # log: Creating summary latex document
                    WLOG(self.params, 'info', textentry('40-100-00004'))
                    # latex document
                    latexdoc = self.summary_latex(qc_params, stats, warnings)
                except Exception as e:
                    # do not skip if in debug mode
                    if self.params['GLOBAL.DEBUG']:
                        raise e
                    # log error as warning
                    wargs = [type(e), e, func_name]
                    # warning: Latex document construction failed. \n Error {0}:
                    #     {1} \n Function = {2}
                    WLOG(self.params, 'warning', textentry('10-100-01001',
                                                           args=wargs))
        # ------------------------------------------------------------------
        # summary html
        # ------------------------------------------------------------------
        try:
            # log progress
            # log: Creating summary html document
            WLOG(self.params, 'info', textentry('40-100-00005'))
            # latex document
            htmldoc = self.summary_html(qc_params, stats, warnings)
        except Exception as e:
            # do not skip if in debug mode
            if self.params['GLOBAL.DEBUG']:
                raise e
            # log error as warning
            wargs = [type(e), e, func_name]
            # warning: HTML document construction failed. \n Error {0}: {1} \n
            #     Function = {2}
            WLOG(self.params, 'warning', textentry('10-100-01002', args=wargs))
            # set latex doc to None
            htmldoc = None
        # ------------------------------------------------------------------
        # clean up
        if latexdoc is not None:
            latexdoc.cleanup()
        if htmldoc is not None:
            htmldoc.cleanup()

    def summary_latex(self, qc_params: Union[List[Any], None] = None,
                      stats: Union[Table, None] = None,
                      warnings: bool = True) -> latex.LatexDocument:
        """
        Write the summary document as a latex file (can be compiled externally
        using pdflatex)

        :param qc_params: list or None, add the qc_params to add
        :param stats: Table or None, the stats to add
        :param warnings: bool, if True adds the warnings to the summary

        :return: The constructed LaTeX summary document.
        """
        # set up the latex document
        doc = latex.LatexDocument(self.params, self.summary_filename)
        # get recipe short name
        shortname = clean(self.recipename)
        pid = self.params['PID'].lower()
        # summary info
        sargs = [shortname, pid]
        # text: Summary for {0}: {1}
        summary_title = textentry('40-100-01006', args=sargs)
        summary_authors = ' '.join(__authors__)
        # add start
        doc.preamble()
        doc.begin()
        # add title
        doc.add_title(summary_title, summary_authors)
        # display the arguments used
        doc.newline()
        argv = ' '.join(clean(self.used_command))
        # text: Command used: {0}
        doc.add_text(textentry('40-100-01002', args=argv))
        doc.newline()
        # add graph section
        doc.section(textentry('40-100-01000'))
        # add graph section text
        # text: This section contains the summary graphs for recipe {0}
        doc.add_text(textentry('40-100-01001', args=[shortname]))
        doc.newline()
        # display all graphs
        for g_it, key in enumerate(self.summary_graphs):
            # get graph instance for gname
            sgraph = self.summary_graphs[key]
            # get cleaned name
            cgname = clean(sgraph.name)
            # reference graph
            # text: Figure {0}: {1}
            doc.add_text(textentry('40-100-01007', args=[g_it + 1, cgname]))
            doc.newline()
        # display all graphs
        for key in self.summary_graphs:
            # get graph instance for gname
            sgraph = self.summary_graphs[key]
            # get graph basename with correct file extension
            sbasename = os.path.basename(sgraph.filename) + '.pdf'
            # add graph
            doc.figure(filename=sbasename, caption=clean(sgraph.description),
                       width=16)
        # clear page after graphs
        latex.cmd('clearpage')
        # add qc params section
        self.summary_latex_qc_params(doc, qc_params)
        # clear page after graphs
        latex.cmd('clearpage')
        # add stats section
        self.summary_latex_stats(doc, stats)
        # add warnings sections
        if warnings:
            # get warnings
            self.add_warnings()
            # populate latex document with warnings
            self.summary_latex_warnings(doc)
        # end the document properly
        doc.end()
        # write and compile latex file
        doc.write_latex()
        # check that latex file was created
        if not os.path.exists(doc.latexfilename):
            wargs = [doc.latexfilename]
            # warning: Latex could not compile pdf document (File = {0})
            WLOG(self.params, 'warning', textentry('10-100-01003', args=wargs))
        # return the doc
        return doc

    def summary_latex_qc_params(self, doc: latex.LatexDocument,
                                qc_params: Union[List[Any], None] = None) -> None:
        """
        Compile the qc params  table for the latex document

        :param doc: LatexDocument class
        :param qc_params: list or None, add the qc_params to add

        :return: None - updates the LatexDocument instance 'doc'
        """
        if qc_params is None and self.qc_params is None:
            return
        # get recipe short name
        shortname = clean(self.recipename)
        # add qc_param section
        # text: Quality Control
        doc.section(textentry('40-100-01003'))
        # add qc_param table
        qc_table, qc_mask = qc_param_table(qc_params, self.qc_params)
        # deal with no qc_table
        if qc_table is None:
            # text: No quality control parameters defined.
            doc.add_text(textentry('40-100-01012'))
            return
        # else add qc section text
        else:
            # add qc_param text
            # text: This section contains a summary of the quality control for
            #     recipe {0}. In the table green elements passed the quality
            #     control and red failed.
            doc.add_text(textentry('40-100-01004', args=[shortname]))
            # get qc_caption
            # text: Quality control criteria for {0}. Green = PASS, Red =
            #     Failed.
            qc_caption = textentry('40-100-01005', args=[shortname])
        # deal with have fiber
        if 'Fiber' in qc_table.colnames:
            # get unique fiber values
            _, fmask = np.unique(qc_table['Fiber'], return_index=True)
            fibers = qc_table['Fiber'][fmask]
            # loop around fibers
            for fiber in fibers:
                # define a table mask
                fiber_mask = qc_table['Fiber'] == fiber
                # insert table
                doc.insert_table(qc_table[fiber_mask], caption=qc_caption,
                                 colormask=qc_mask[fiber_mask])
        else:
            # insert table
            doc.insert_table(qc_table, caption=qc_caption, colormask=qc_mask)

    def summary_latex_stats(self, doc: latex.LatexDocument,
                            stats: Union[Table, None] = None) -> None:
        """
        Add the stats table to the latex document

        :param doc: LatexDocument class
        :param stats: Table or None, the stats to add

        :return: None - updates the LatexDocument instance 'doc'
        """
        if stats is None:
            return
        # get recipe short name
        shortname = clean(self.recipename)
        # add qc_param section
        # text: Statistics and Numbers
        doc.section(textentry('40-100-01008'))
        # add qc_param text
        # text: This section contains any important statistics and numbers for
        #     recipe {0}.
        doc.add_text(textentry('40-100-01009', args=[shortname]))
        # get qc_caption
        # text: Statistics and numbers for {0}
        caption = textentry('40-100-01010', args=[shortname])
        # copy table
        stats_latex = Table(stats)
        # deal with have fiber
        if 'FIBER' in stats_latex.colnames:
            # get unique fiber values
            _, fmask = np.unique(stats_latex['FIBER'], return_index=True)
            fibers = stats_latex['FIBER'][fmask]
            # loop around fibers
            for fiber in fibers:
                # define a table mask
                fiber_mask = stats_latex['FIBER'] == fiber
                # insert table
                # insert table
                doc.insert_table(stats_latex[fiber_mask], caption=caption)
        else:
            # insert table
            doc.insert_table(stats_latex, caption=caption)

    def summary_latex_warnings(self,
                               doc: latex.LatexDocument) -> latex.LatexDocument:
        """
        Add the warnings table to the latex document

        :param doc: LatexDocument class

        :return: doc, the update LatexDocument instance
        """
        # deal with warnings unset
        if self.warnings is None:
            return doc
        # set up section
        # text: Warnings
        doc.section(textentry('40-100-01011'))
        doc.newline()
        # deal with no warnings
        if len(self.warnings) == 0:
            doc.add_text('None')
            doc.newline()
        else:
            # add warnings
            for it, warning in enumerate(self.warnings):
                # get time and message
                wtime, wmsg = warning
                # clean message
                message = clean(wmsg)
                # add text
                doc.add_text('{0}: {1}'.format(wtime, message))
                doc.newline()
        # return the doc
        return doc

    def summary_html(self, qc_params: Union[List[Any], None] = None,
                     stats: Union[Table, None] = None,
                     warnings: bool = True) -> drs_html.HtmlDocument:
        """
        Write the summary document as a html file

        :param qc_params: list or None, add the qc_params to add
        :param stats: Table or None, the stats to add
        :param warnings: bool, if True adds the warnings to the summary

        :return: The constructed HTML summary document.
        """
        summary_filename = self.summary_filename
        # set up the latex document
        doc = drs_html.HtmlDocument(self.params, summary_filename)
        # get recipe short name
        shortname = self.recipename
        pid = self.params['PID'].lower()
        # summary info
        sargs = [shortname, pid]
        # text: Summary for {0}: {1}
        summary_title = textentry('40-100-01006', args=sargs)
        summary_authors = ' '.join(__authors__)
        # add start
        doc.preamble()
        # add title
        doc.add_title(summary_title, summary_authors)
        # display the arguments used
        doc.newline()
        argv = ' '.join(self.used_command)
        # text: Command used: {0}
        doc.add_text(textentry('40-100-01002', args=[argv]))
        doc.newline()
        # add graph section
        doc.section(textentry('40-100-01000'))
        # add graph section text
        # text: This section contains the summary graphs for recipe {0}
        doc.add_text(textentry('40-100-01001', args=[shortname]))
        doc.newline()
        # display all graphs
        for g_it, key in enumerate(self.summary_graphs):
            # get graph instance for gname
            sgraph = self.summary_graphs[key]
            # reference graph
            targs = [g_it + 1, sgraph.description]
            # text: Figure {0}: {1}
            doc.add_text(textentry('40-100-01007', args=targs))
            doc.newline()
            # add graph with correct extension
            sbasename = os.path.basename(sgraph.filename) + '.png'
            doc.figure(filename=sbasename, width=1024)
        # add qc params section
        self.summary_html_qc_params(doc, qc_params)
        # add stats section
        self.summary_html_stats(doc, stats)
        # add warnings sections
        if warnings:
            # get warnings
            self.add_warnings()
            # populate latex document with warnings
            self.summary_html_warnings(doc)
        # end the document properly
        doc.end()
        # write and compile latex file
        doc.write_html()
        # return doc
        return doc

    def summary_html_qc_params(self, doc: drs_html.HtmlDocument,
                               qc_params: Union[List[Any], None] = None) -> None:
        """
        Compile the qc params  table for the html document

        :param doc: HtmlDocument class
        :param qc_params: list or None, add the qc_params to add

        :return: None - updates the HtmlDocument instance 'doc'
        """
        if qc_params is None and self.qc_params is None:
            return
        # add qc_param table
        qc_table, qc_mask = qc_param_table(qc_params, self.qc_params)
        # get recipe short name
        shortname = self.recipename
        # add qc_param section
        # text: Quality Control
        doc.section(textentry('40-100-01003'))
        # deal with no qc_table
        if qc_table is None:
            # text: No quality control parameters defined.
            doc.add_text(textentry('40-100-01012'))
            return
        # else add qc section text
        else:
            # add qc_param text
            # text: This section contains a summary of the quality control for
            #     recipe {0}. In the table green elements passed the quality
            #     control and red failed.
            doc.add_text(textentry('40-100-01004', args=[shortname]))
            # get qc_caption
            # text: Quality control criteria for {0}. Green = PASS, Red =
            #     Failed.
            qc_caption = textentry('40-100-01005', args=[shortname])
        # deal with have fiber
        if 'Fiber' in qc_table.colnames:
            # get unique fiber values
            _, fmask = np.unique(qc_table['Fiber'], return_index=True)
            fibers = qc_table['Fiber'][fmask]
            # loop around fibers
            for fiber in fibers:
                # define a table mask
                fiber_mask = qc_table['Fiber'] == fiber
                # insert table
                doc.insert_table(qc_table[fiber_mask], caption=qc_caption,
                                 colormask=qc_mask[fiber_mask])
        else:
            # insert table
            doc.insert_table(qc_table, caption=qc_caption, colormask=qc_mask)

    def summary_html_stats(self, doc: drs_html.HtmlDocument,
                           stats: Union[Table, None] = None) -> None:
        """
        Add the stats table to the html document

        :param doc: HtmlDocument class
        :param stats: Table or None, the stats to add

        :return: None - updates the HtmlDocument instance 'doc'
        """
        if stats is None:
            return
        # get recipe short name
        shortname = self.recipename
        # add qc_param section
        # text: Statistics and Numbers
        doc.section(textentry('40-100-01008'))
        # add qc_param text
        # text: This section contains any important statistics and numbers for
        #     recipe {0}.
        doc.add_text(textentry('40-100-01009', args=[shortname]))
        # get qc_caption
        # text: Statistics and numbers for {0}
        caption = textentry('40-100-01010', args=[shortname])
        # copy table
        stats_html = Table(stats)
        # deal with have fiber
        if 'FIBER' in stats_html.colnames:
            # get unique fiber values
            _, fmask = np.unique(stats_html['FIBER'], return_index=True)
            fibers = stats_html['FIBER'][fmask]
            # loop around fibers
            for fiber in fibers:
                # define a table mask
                fiber_mask = stats_html['FIBER'] == fiber
                # insert table
                doc.insert_table(stats_html[fiber_mask], caption=caption)
        else:
            # insert table
            doc.insert_table(stats_html, caption=caption)

    def summary_html_warnings(self, doc: drs_html.HtmlDocument
                              ) -> drs_html.HtmlDocument:
        """
        Add the warnings table to the html document

        :param doc: HtmlDocument class

        :return: doc, the update HtmlDocument instance
        """
        # deal with warnings unset
        if self.warnings is None:
            return doc
        # set up section
        # text: Warnings
        doc.section(textentry('40-100-01011'))
        doc.newline()
        # deal with no warnings
        if len(self.warnings) == 0:
            doc.add_text('None')
            doc.newline()
        else:
            warn_lines = []
            # add warnings
            for it, warning in enumerate(self.warnings):
                # get time and message
                wtime, wmsg = warning
                # append lines
                warn_lines.append('{0}: {1}'.format(wtime, wmsg))
            # add text
            doc.add_text(warn_lines)
        # return the doc
        return doc

    # -------------------------------------------------------------------------
    # summary worker functions
    def summary_stats(self) -> None:
        """
        Update attribute 'stats' from attribute 'stat_dict'

        stats is a dictionary containing:
        - NAME, VALUE, COMMENTS (optional), FIBER (optional)

        :return: None, update self.stats with self.stat_dict data
        """
        # storage of table columns
        names, values, comments, fibers = [], [], [], []
        # switch for knowing whether we have found comments
        has_comments = False
        has_fibers = False
        # loop around statistics dictionary
        for kwarg in self.stat_dict:
            # get value and comment
            name, value, comment, fiber = self.stat_dict[kwarg]
            # append to lists
            names.append(name)
            values.append(str(value))
            if comment is not None:
                comments.append(comment)
                has_comments = True
            else:
                comments.append('')
            if fiber is not None:
                fibers.append(fiber)
                has_fibers = True
            else:
                fibers.append('')
        # push into table
        self.stats = Table()
        self.stats['NAMES'] = names
        self.stats['VALUES'] = values
        if has_comments:
            self.stats['COMMENTS'] = comments
        if has_fibers:
            self.stats['FIBER'] = fibers

    def add_stat(self, key: str, value: Any, comment: Union[str, None] = None,
                 fiber: Union[str, None] = None) -> None:
        """
        Add an individual stat to the stats dictionary (self.stat_dict)

        :param key: str, the key (name) of the stat - can be a key within
                    parameters to get the value and comment if it is a header
                    key (i.e. KW_XXX)
        :param value: Any, the value for the key (name)
        :param comment: str or None, if set this is the comment that goes with
                        the key (name)
        :param fiber: str or None, if set this is the fiber that goes with the
                      key (name)

        :return: None, updates self.stat_dict
        """
        if fiber is None:
            fkey = key
        else:
            fkey = '{0}_{1}'.format(key, fiber)
        # if key is in parameter dictionary then assume we have a
        #    drs key word store ([key, value, comment])
        if key in self.params:
            # get key
            dkey = self.params[key][0]
            # get comment
            dcomment = self.params[key][2]
            # check if value is float and round if needed
            value = _sigfig(value, digits=5)
            # add to stat dictionary
            self.stat_dict[fkey] = [dkey, str(value), str(dcomment), fiber]

        else:
            # check if value is float and round if needed
            value = _sigfig(value, digits=5)
            # get key in capitals
            dkey = str(key).upper()
            # add to stat dictionary
            self.stat_dict[fkey] = [dkey, str(value), comment, fiber]

    def add_qc_params(self, qc_params: list, fiber: str) -> None:
        """
        Add a list of qc parameters to the qc params dictionary (assuming
        the self.qc_params is a dictionary

        :param qc_params: list of list, the qc parameters
                          [qc_names, qc_values, qc_logic, qc_pass]
        :param fiber: str, the fiber associated with this set of qc_params

        :return: None, updates self.qc_params
        """
        # add qc_params for this fiber
        self.qc_params[fiber] = qc_params

    def add_warnings(self, params: Union[ParamDict, None] = None) -> None:
        """
        Add any warnings logged up to this point from params['LOGGER_WARNING']

        :param params: ParamDict or None, if set this is the parameter
                       dictionary of constants, if None uses self.params

        :return: None, updates self.warning
        """
        # deal with unset params
        if params is None:
            self.warnings = []
        else:
            # add the logger messages to params
            storage = WLOG.output_param_dict(params)
            # set warnings
            self.warnings = storage['LOGGER_WARNING']

    def set_interactive(self) -> None:
        """
        Set matplotlib in an iteractive session (excluding MacOSX backend)

        Order attempted: Qt5Agg, Qt4Agg, GTKAgg, TKAgg, WXAgg, Agg

        :return: None
        """
        out = import_matplotlib()
        if out is not None:
            self.plt = out[0]
            self.matplotlib = out[1]
            self.axes_grid1 = out[2]

    # ------------------------------------------------------------------
    # internal methods
    # ------------------------------------------------------------------
    def _get_names(self) -> None:
        """Load plot names from the plotting definitions file."""
        # load yaml
        self.yaml = base.load_yaml(definitions)
        # set up names of the plots that have been used
        self.names = list(self.yaml.keys())

    def _get_func(self, name: str) -> Graph:
        """
        Internal function to return the plot object defined by "name"
        :param name: string, the name of the graph to plot
        :type name: str

        :return: Graph object for the "name" or raises error
        :rtype: Graph
        """
        # set function name
        func_name = display_func('_get_func', __NAME__, 'Plotter')
        # get names
        if self.yaml is None:
            self._get_names()
        # check if name is in plot names
        if name.upper() in self.names:
            # get the function name
            yaml_func = self.yaml[name]['func']
            # get the module path (within apero.plotting)
            mod_path = 'apero.plotting.' + '.'.join(yaml_func.split('.')[:-1])
            mod_file = yaml_func.split('.')[-1]
            # try to load the plotting module
            try:
                # load module
                module = importlib.import_module(mod_path)
            except Exception as e:
                eargs = [mod_path, str(e)]
                # error: Error importing module {0}: {1}
                raise AperoCodedException(self.params, '00-003-00039',
                                          targs=eargs)
            try:
                func = getattr(module, mod_file)
            except Exception as e:
                eargs = [yaml_func]
                # error: No plotting function named {0}
                raise AperoCodedException(self.params, '00-003-00040',
                                          targs=eargs)
            # if we get here we have a graph class - use it
            graph = Graph.from_yaml(name, func, self.yaml)
            if graph is None:
                # TODO: Add to lan
                eargs = [yaml_func]
                # error: Unable to create Graph for {0}
                raise AperoCodedException(self.params, '00-003-00037',
                                          targs=eargs)
            # return the graph instance
            return graph
        # else return an error
        else:
            # log error: Plotter error: graph name was not found in plotting
            #            definitions
            eargs = [name, func_name]
            # error: Plotter error: graph name = '{0}' was not found in plotting
            #     definitions. \n Function = {1}
            raise AperoCodedException(self.params, '00-100-00001', targs=eargs)

    def _get_plot_switches(self) -> None:
        """
        Find all currently defined plot switches in params and checks
        to see if we have any debug plots

        :return: None, updates self.plot_switches and self.has_debugs
        """
        # we only run this bit once
        if self.has_plot_switches:
            return
        else:
            self.has_plot_switches = True
        # get names
        if self.yaml is None:
            self._get_names()
        # deal with no recipe
        if self.recipe is None:
            debug_plots = []
        else:
            debug_plots = self.recipe.debug_plots
        # get the plot parameters
        plot_params = self.params.get('DEBUG.PLOT')
        # loop around keys in parameter dictionary
        for name in self.names:
            # get kind
            kind = self.yaml[name]['kind']
            # only deal with keys that start with 'PLOT_'
            key = name.upper()
            # check if in params
            if key in plot_params:
                # load into switch dictionary
                self.plot_switches[name] = plot_params[key]
            else:
                self.plot_switches[name] = False
            # if recipe is allowed to use plot (in recipe.set_plots)
            if name in debug_plots and kind == 'debug':
                self.has_debugs = True
            elif kind == 'show':
                self.has_debugs = True

    def _get_matplotlib(self, force: bool = False) -> None:
        """
        Deal with the difference plotting modes and get the correct backend
        This sets self.plt, self.matplotlib and self.mpl_toolkits

        :return: None, updates self.plt, self.axes_grid1, self.matplotlib
        """
        global PLT_MOD
        global MPL_MOD
        # ------------------------------------------------------------------
        # if matplotlib modules set then just use these
        if PLT_MOD is not None:
            self.plt = PLT_MOD
            self.axes_grid1 = MPL_MOD
        # ------------------------------------------------------------------
        # if we do not have debug plots or we are in plotoption = 1
        #    (save plots only), then we do not need interactive backend
        #    and can just use Agg. However if plotoption >= 2 (show
        #    plots), we need an interactive backend regardless of
        #    has_debugs
        cond0 = self.plotoption == 0 and not force
        cond1 = (not self.has_debugs or self.plotoption == 1) and (
                 self.plotoption < 2)
        cond2 = not force
        headless_stream = self._headless_stream()
        # mode 0 is now no plotting whatsoever
        if cond0:
            self.plt = None
            self.matplotlib = None
            self.axes_grid1 = None
            PLT_MOD = None
            MPL_MOD = None
            return
        # ------------------------------------------------------------------
        # both conditions are met set to Agg (no plotting)
        if (cond1 and cond2) or headless_stream:
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            from mpl_toolkits import axes_grid1
            self.plt = plt
            self.matplotlib = matplotlib
            self.axes_grid1 = axes_grid1
            PLT_MOD = plt
            MPL_MOD = axes_grid1
        # else we may have to plot graphs to the screen so we need to use
        #    a more fancy backend (but not MacOSX)
        else:
            self.set_interactive()
        # ------------------------------------------------------------------
        # get backend
        self.backend = matplotlib.get_backend()
        # debug log which backend used
        dargs = [self.backend]
        # debug: Plotting: maplotlib backend used = {0}
        WLOG(self.params, 'debug', textentry('90-100-00001', args=dargs))
        # ------------------------------------------------------------------
        # deal with still having MacOSX backend
        if self.backend == 'MacOSX':
            # error: Plotting: maplotlib backend used = {0}
            raise AperoCodedException(self.params, '90-100-00001',
                                      targs=[self.backend])


# =============================================================================
# Define  functions
# =============================================================================
def import_matplotlib() -> Union[Tuple[Any, Any, Any], None]:
    """
    Try to import matplotlib with the first available backend that actually
    works - we recommend Qt5Agg - but most things should work with all of theses
    (other than Agg which should be the last case and will not allow GUI plots)

    :return: either the imports 'plt', 'matplotlib', and 'axes_grid1'  or
             return None
    """
    global PLT_MOD
    global MPL_MOD
    # fix for MacOSX plots freezing

    current_backend = str(matplotlib.get_backend())
    # Try interactive backends first. Keep Agg as a final fallback only.
    gui_env = ['Qt5Agg', 'GTKAgg', 'TKAgg', 'WXAgg']
    # If a non-Agg backend is already set, prefer trying it first.
    current_lower = current_backend.lower()
    if current_lower not in ['agg', 'macosx']:
        if current_backend not in gui_env:
            gui_env = [current_backend] + gui_env
    # Avoid MacOSX backend because it can freeze in this code path.
    if platform.system().lower() == 'darwin':
        gui_env = [gui for gui in gui_env if gui != 'MacOSX']
    gui_env.append('Agg')

    for gui in gui_env:
        # noinspection PyBroadException
        try:
            matplotlib.use(gui, force=True)
            import matplotlib.pyplot as plt
            from mpl_toolkits import axes_grid1
            PLT_MOD = plt
            MPL_MOD = axes_grid1
            return plt, matplotlib, axes_grid1
        except Exception as _:
            continue
    return None


def qc_param_table(qc_params: Union[List[Any], None],
                   qc_param_dict: OrderedDict
                   ) -> Union[Tuple[Table, np.ndarray], Tuple[None, None]]:
    """
    Create the quality control parameter table from qc_params and / or the
    qc_param_dict
    
    :param qc_params: list of quality control variables
                      [qc_names, qc_values, qc_logic, qc_pass]
    :param qc_param_dict: OrderedDict, the quality control dictionary (for
                          when we have multiple fibers)

    :return: tuple 1. either the qc param table or None,
             2. either a np.array of bools (passed/fail) or None
    """
    # deal with no qc_params
    if qc_params is None:
        # flag that we do have fibers
        has_fiber = True
    else:
        # set up a one key dictionary
        qc_param_dict = OrderedDict(none=qc_params)
        # flag that we do not have fibers
        has_fiber = False
    # define storage to pipe into table
    conditions = []
    values = []
    passed = []
    fibers = []
    # loop around keys in dicitonary of quality control params
    for key in qc_param_dict:
        # get qc_params for this key
        qc_params = qc_param_dict[key]
        # get qc_param vectors
        qc_names, qc_values, qc_logic, qc_pass = qc_params
        # loop around length of vectors and extract values
        for it in range(len(qc_names)):
            # if value is None then ignore this row
            if qc_names[it] == 'None':
                continue
            # else extract conditions values and passed criteria
            else:
                conditions.append(qc_logic[it])
                # get value
                value = qc_values[it]
                # deal with no value
                if value == 'None':
                    values.append(qc_names[it])
                    passed.append(qc_pass[it] == 1)
                    fibers.append(key)
                    continue
                # check if value is float and round if needed
                value = _sigfig(value, digits=5)
                vargs = [qc_names[it], value]
                # append to list
                values.append('{0} = {1}'.format(*vargs))
                passed.append(qc_pass[it] == 1)
                fibers.append(key)
    # deal with no qc defined
    if len(conditions) == 0:
        return None, None
    else:
        qc_table = Table()
        qc_table['Condition'] = conditions
        qc_table['Value'] = values
        if has_fiber:
            qc_table['Fiber'] = fibers
        return qc_table, np.array(passed)


def _sigfig(value: Union[float, str], digits: int = 5) -> Union[float, Any]:
    """
    Tries to get value with a certain number of significant figures

    :param value: float or str, the decimal number to convert
    :param digits: int, the number of significant figure to pint

    :return: float if it was successful, otherwise just the value itself
    """
    # deal with float values
    try:
        if '.' in str(value) and len(str(value).split('.')) == 1:
            value = np.round(float(value), digits)
            return mp.sigfig(value, digits)
    except ValueError:
        pass
    return value


def main(params: ParamDict, graph_name: str,
         mode: Union[int, None] = 2, **kwargs: Any) -> None:
    """
    Call the plotter without a class instance already loaded

    :param params: ParamDict, the parameter dictionary of constants
    :param graph_name: str, the name of the graph to plot
    :param mode: int or None, this is the plot mode, if None uses
                 'GLOBAL.PLOT_MODE' from params
    :param kwargs: keywords passed to the plot function

    :return: None, plots using Plotter instance
    """
    # get plotter
    plotter = Plotter(params, None, mode=mode)
    # use plotter to plot
    plotter(graph_name, **kwargs)


def plot_selection(params: ParamDict,
                   recipe: DrsRecipe) -> tuple[ParamDict, DrsRecipe]:
    """
    Present user with a list of plots to plot

    :param params: ParamDict, the parameter dictionary of constants
    :param recipe: DrsRecipe, the recipe instance that called this function

    :return: 1. the updated parameter dictionary, 2. the updated Recipe
    """
    # set function name
    func_name = display_func('plot_selection', __NAME__)
    # get a list of plots for this recipe
    plots = recipe.debug_plots
    # print options
    # log: Select from the following plots to plot:
    print(textentry('40-003-00011'))
    # loop around plots to give user the options
    for it in range(len(plots)):
        # TODO: We may need a description here
        print('\t{0}: {1}'.format(it + 1, plots[it]))
    # ask user for options
    uinput = input('\n\t Select numbers separated by a whitespace:\t')
    # split numbers by spaces
    plot_nums = uinput.split()
    # storage for chosen plot names
    plot_names = []
    # loop around plot numbers and get plot names
    for plot_num in plot_nums:
        # noinspection PyBroadException
        try:
            plot_names.append(plots[int(plot_num) - 1])
        except Exception as _:
            margs = [plot_num]
            # log: Entry "{0} invalid. Skipping
            print(textentry('40-003-00012', args=margs))
            continue
    # loop around plots
    for plot in plots:
        # get key name
        keyname = f'PLOT_{plot}'
        # skip if we don't have this key (shouldn't happen)
        if keyname not in params:
            continue
        # if plot name has been selected we set it to true
        if plot in plot_names:
            params.set(keyname, value=True, source=func_name)
        # otherwise we set it to False
        else:
            params.set(keyname, value=True, source=func_name)
    # finally set DRS_PLOT to mode = 3
    params.set(key='GLOBAL.PLOT_MODE', value=3, source=func_name)
    # update recipe params
    recipe.params = params
    # return update params and recipe
    return params, recipe


# =============================================================================
# Start of code
# =============================================================================
# Main code here
if __name__ == "__main__":
    # ----------------------------------------------------------------------
    _params = load_functions.load_config(select.INSTRUMENTS)
    _recipe = DrsRecipe(instrument=_params['OBS.INSTRUMENT'],
                        params=_params, name='test')

    _recipe.debug_plots.append('TEST1')
    _recipe.debug_plots.append('TEST2')
    _recipe.summary_plots.append('TEST3')

    _params.set('PID', 'Unknown')
    _params.set('GLOBAL.DEBUG', value=1)
    _params.set('GLOBAL.PLOT_MODE', value=2)
    _params.set('PLOT.CORE.PLOT_EXT', ['.png', '.pdf'])
    _params.set('PLOT_TEST1', value=True)
    _params.set('PLOT_TEST2', value=True)
    _params.set('PLOT_TEST3', value=True)
    _plotter = Plotter(_params, _recipe)
    _plotter.set_location()

    x = np.arange(-10, 10)
    y = x ** 2
    _plotter('TEST1', x=x, y=y, colour='red')
    _plotter('TEST2', x=x, y=y, colour='blue')

    orders = np.arange(10)
    xarr, yarr = [], []
    for order_num in range(len(orders)):
        yarr.append(x ** order_num)
        xarr.append(x + 10 ** order_num)
    _plotter('TEST3', ord=orders, x=xarr, y=yarr)

    _qc_params = [['DARKAMP', 'LIGHTAMP'], [4, 10],
                  ['DARKAMP < 5', 'LIGHTAMP < 5'], [1, 0]]

    _stats = Table()
    _stats['Name'] = ['TEST_VALUE_1', 'V2', 'VALUE3', 'TEST4']
    _stats['Value'] = [1, 0.1, 0.2, 100]

    _plotter.summary_document(None, _qc_params, _stats)

# =============================================================================
# End of code
# =============================================================================
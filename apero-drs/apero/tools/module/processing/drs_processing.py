#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
# CODE NAME HERE

# CODE DESCRIPTION HERE

Created on 2019-08-06 at 11:57

@author: cook



"""
import hashlib
import itertools
import json
import os
import shutil
import time
import sys
import warnings
from collections import OrderedDict
from copy import deepcopy
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from astropy.table import Table

from aperocore.base import base
from aperocore.constants import param_functions
from aperocore.constants import load_functions
from aperocore import drs_lang
from aperocore import progress
from aperocore.core.drs_base_classes import Printer
from apero.core import drs_argument
from apero.core import drs_database
from apero.core import drs_astrometrics
from aperocore.core import drs_exceptions
from aperocore.core import drs_base_classes as base_class
from aperocore.core import drs_misc
from aperocore.core import drs_text
from apero.core import drs_file
from aperocore.core import drs_log
from apero.utils import drs_recipe
from apero.utils import drs_startup
from apero.utils import drs_utils
from apero.io import drs_lock
from apero.io import drs_table
from apero.science import preprocessing as prep
from apero.science import telluric
from apero.tools.module.setup import drs_reset
from apero.instruments import select
from apero.base import base as apero_base
from apero.io import drs_pickle


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.processing.drs_processing.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# Get Logging function
WLOG = drs_log.wlog
# get exceptions
AperoCodedException = drs_log.AperoCodedException
# Get function string
display_func = drs_misc.display_func
# get the parameter dictionary
ParamDict = param_functions.ParamDict
# get drs recipe
DrsRecipe = drs_recipe.DrsRecipe
DrsRecipeException = drs_exceptions.DrsRecipeException
# get drs argument
DrsArgument = drs_argument.DrsArgument
DrsInputFile = drs_file.DrsInputFile
# Get the text types
textentry = drs_lang.textentry
# alias pcheck
pcheck = param_functions.PCheck(wlog=WLOG)
# get tqdm
tqdm = base.tqdm_module()
# get database
FileIndexDatabase = drs_database.FileIndexDatabase
# storage for reporting removed engineering directories
REMOVE_ENG_DIRS = []
# get special list from recipes
SPECIAL_LIST_KEYS = drs_recipe.SPECIAL_LIST_KEYS
# get list of obj name cols
OBJNAMECOL = 'KW_OBJNAME'
# list of arguments to remove from skip check
SKIP_REMOVE_ARGS = ['--skip', '--program', '--prog', '--debug',
                    '--verbose' '--plot', '--shortname', '--short',
                    '--rkind', '--recipe_kind', '--parallel',
                    '--crunfile', '--nosave']
# keep a global copy of plt
PLT_MOD = None
# juut for verification we use all keys that start with RUN_ except
#   the following:
RUN_NAME_EXCEPTIONS = ['RUN_NAME', 'RUN_OBS_DIR', 'RUN_RECIPES']
# cache for previous found list
FOUND_SPECIAL_DICT = dict()


# =============================================================================
# Define classes
# =============================================================================
class Run:
    def __init__(self, params: ParamDict, indexdb: FileIndexDatabase,
                 runstring: str,
                 mod: Union[base_class.ImportModule, None] = None,
                 priority: int = 0,
                 inrecipe: Union[DrsRecipe, None] = None) -> None:
        """Set up one recipe run from its command string and context."""
        self.params = params
        self.indexdb = indexdb
        self.runstring = runstring
        self.priority = priority
        self.args = []
        self.recipename = ''
        self.shortname = 'PROC-RUN'
        self.recipe = inrecipe
        self.reference = False
        self.recipemod = mod
        self.recipe_main = None
        self.kwargs = dict()
        self.fileargs = dict()
        self.required_args = []
        self.reprocess_args = []
        # get number of cores and set parallelisation
        self.parallel = True
        # set parameters
        self.block_kind = None
        self.obs_dir = None
        # update parameters given runstring
        self.update()
        # pickle recipe name (only used for pickling)
        self.pickle_recipe_name = None

    def filename_args(self) -> None:
        """
        Normalize file arguments returned by ``recipe_setup`` in place.

        File values contain filenames and file instances; this keeps the
        filename component and removes absent optional file arguments.

        :return: None; updates ``self.kwargs``.
        """
        # loop around positional arguments
        for argname in self.recipe.args:
            # get arg instance
            arg = self.recipe.args[argname]
            # only do this for arguments with filetype 'files' or 'file'
            if arg.dtype in ['files', 'file']:
                self.kwargs[argname] = self.kwargs[argname][0]
        # loop around optional arguments
        for kwargname in self.recipe.kwargs:
            # get arg instance
            kwarg = self.recipe.kwargs[kwargname]
            # only do this for arguments with filetype 'files' or 'file'
            if kwarg.dtype in ['files', 'file']:
                # deal with arguments that are required:
                #   - always = kwarg.required
                #   - for reprocessing = kwarg.reprocessing
                if kwarg.required or kwarg.reprocess:
                    # if we have no arguments then as they are required we
                    #   need to give a blank list (this will then have to be
                    #   handled by recipes where this is the case -
                    #   for kwargs.required this will be an error
                    #   for kwargs.reprocess the recipe must deal with a blank
                    #   set of files for this argument
                    if len(self.kwargs[kwargname]) == 0:
                        self.kwargs[kwargname] = []
                    # else we have arguments (user does not enter the
                    #     DrsFitsFile instance therefore we just keep the
                    #     string filename
                    else:
                        self.kwargs[kwargname] = self.kwargs[kwargname][0]
                # else we do not require the files options thus we need to sort
                #   through possible options
                else:
                    # option 1: the argument is None --> del argument
                    if drs_text.null_text(self.kwargs[kwargname], ['None']):
                        del self.kwargs[kwargname]
                    # option 2: the argument is empty --> del argument
                    elif len(self.kwargs[kwargname]) == 0:
                        del self.kwargs[kwargname]
                    # option 3: we have an arugment --> use argument (but
                    #           remove DrsFitsFile instance - we only need the
                    #           string filename
                    else:
                        self.kwargs[kwargname] = self.kwargs[kwargname][0]

    FindRecipeReturn = Tuple[drs_recipe.DrsRecipe, base_class.ImportModule]

    def find_recipe(self, mod: Optional[base_class.ImportModule] = None
                    ) -> FindRecipeReturn:
        """Resolve this run's recipe definition and its owning module.

        :param mod: Optional recipe module to search before loading one.
        :return: Recipe definition and the module containing it.
        """
        # find the recipe definition
        recipe, mod = drs_startup.find_recipe(self.recipename,
                                              self.params['OBS.INSTRUMENT'],
                                              mod=mod)
        # deal with an empty recipe return
        if recipe.name == 'Empty':
            eargs = [self.recipename]
            # error: No recipe named '{0}'
            raise AperoCodedException(None, '00-007-00001', targs=eargs)
        # else return
        return recipe, mod

    def get_recipe_kind(self) -> None:
        """Set the input block kind from the associated recipe definition."""
        # the first argument must be the recipe name
        self.recipename = self.args[0]
        # make sure recipe does not have .py on the end
        self.recipename = _remove_py(self.recipename)
        # get a drs path instance
        path_inst = drs_file.DrsPath(self.params, _update=False)
        blocks = path_inst.block_names()
        # get recipe type (raw/tmp/reduced)
        if self.recipe.in_block_str in blocks:
            self.block_kind = str(self.recipe.in_block_str)
        else:
            emsg1 = ('RunList Error: Recipe = "{0}" invalid'
                     ''.format(self.recipename))
            emsg2 = '\t Line: {0} {1}'.format(self.priority, self.runstring)
            WLOG(self.params, 'error', [emsg1, emsg2])

    def get_obs_dir(self) -> None:
        """Set the observation directory from the recipe arguments."""
        if 'obs_dir' in self.recipe.args:
            # get directory position
            pos = int(self.recipe.args['obs_dir'].pos) + 1
            # set
            self.obs_dir = self.args[pos]
        else:
            self.obs_dir = ''

    def update(self, update_runstring: bool = False) -> None:
        """Parse the run command and refresh its recipe-derived state.

        :param update_runstring: Append generated control options to runstring.
        """
        # get args
        self.args = self.runstring.split(' ')
        # the first argument must be the recipe name
        self.recipename = self.args[0]
        # find the recipe
        if self.recipe is None:
            self.recipe, self.recipemod = self.find_recipe(self.recipemod)
        # import the recipe module
        self.recipe_main = self.recipe.main
        # turn off the input validation
        self.recipe.input_validation = False
        # get the reference setting
        self.reference = self.recipe.reference
        # run parser with arguments
        self.kwargs = self.recipe.recipe_setup(self.indexdb, inargs=self.args)
        # ---------------------------------------------------------------------
        # deal with arguments that should be user defined only
        for kwarg in self.recipe.kwargs:
            # argument must be in kwargs (after recipe setup)
            if kwarg in self.kwargs:
                # if dtype in these dtypes it is user only
                if self.recipe.kwargs[kwarg].dtype in ['switch']:
                    # remove keyword
                    del self.kwargs[kwarg]
        # add argument to set program name
        pargs = [self.recipe.shortname, int(self.priority)]
        # ---------------------------------------------------------------------
        # add argument --program
        prog = '{0}[{1:05d}]'.format(*pargs)
        self.kwargs['program'] = prog
        if update_runstring:
            self.runstring += ' --program={0}'.format(prog)
        # ---------------------------------------------------------------------
        # add argument --recipe_kind
        rkind = str(self.recipe.recipe_kind)
        self.kwargs['recipe_kind'] = rkind
        if update_runstring:
            self.runstring += ' --recipe_kind={0}'.format(rkind)
        # ---------------------------------------------------------------------
        # add argument --shortname
        sname = str(self.recipe.shortname)
        self.kwargs['shortname'] = sname
        if update_runstring:
            self.runstring += ' --shortname={0}'.format(sname)
        # ---------------------------------------------------------------------
        # add argument --parallel
        self.kwargs['parallel'] = bool(self.parallel)
        if update_runstring:
            self.runstring += ' --parallel={0}'.format(self.parallel)
        # ---------------------------------------------------------------------
        # deal with file arguments in kwargs (returned from recipe_setup as
        #    [filenames, file instances]
        self.filename_args()
        # turn on the input validation
        self.recipe.input_validation = True
        # ---------------------------------------------------------------------
        # sort out names
        self.shortname = self.recipe.shortname
        # get properties
        self.get_recipe_kind()
        self.get_obs_dir()
        # ---------------------------------------------------------------------
        # populate a list of reciped arguments
        for kwarg in self.recipe.kwargs:
            # only add required arguments
            if self.recipe.kwargs[kwarg].required:
                self.required_args.append(kwarg)
            # add check reprocess arguments
            if self.recipe.kwargs[kwarg].reprocess:
                self.reprocess_args.append(kwarg)

    def prerun_test(self):
        """Check that the run's input directory and required files exist.

        :return: True when all checked paths exist, otherwise False.
        """
        # get params and recipe
        params, recipe = self.params, self.recipe
        # ------------------------------------------------------------------
        # get the input directory
        path_inst = drs_file.DrsPath(params, block_kind=recipe.in_block_str)
        input_dir = path_inst.abspath
        # check whether input directory exists
        if not os.path.exists(input_dir):
            wargs = [input_dir]
            # warning: Input directory for recipe not found. Pre-run check
            #     failed. \n Directory = {0}
            WLOG(params, 'warning', textentry('10-503-00008', args=wargs),
                 sublevel=4)
            return False
        # ------------------------------------------------------------------
        # if we have a directory add it to the input dir
        if 'obs_dir' in self.kwargs:
            input_dir = os.path.join(input_dir, self.kwargs['obs_dir'])
            # check whether directory exists (if present)
            if not os.path.exists(input_dir):
                wargs = [self.kwargs['obs_dir'], input_dir]
                # warning: Night name 'directory' inputted not found. Pre-run
                #     check failed. \n Night name = {0} \n Directory = {1}
                WLOG(params, 'warning', textentry('10-503-00009', args=wargs),
                     sublevel=4)
                return False
        # ------------------------------------------------------------------
        # loop around positional arguments
        for argname in recipe.args:
            # skip if not present in kwargs
            if argname not in self.kwargs:
                continue
            # get arg instance
            arg = recipe.args[argname]
            # only do this for arguments with filetype 'files' or 'file'
            if arg.dtype in ['files', 'file']:
                files = self.kwargs[argname]
                # make sure we have a list of files
                if not isinstance(files, list):
                    files = [files]
                # loop around files
                for filename in files:
                    # construct path
                    abspath = os.path.join(input_dir, filename)
                    # check if path exists
                    if not os.path.exists(abspath):
                        # log warning
                        wargs = [argname, abspath]
                        # text: File not found on disk for argument: {0} \n Path
                        #     = {1}
                        wmsg = textentry('10-503-00010', args=wargs)
                        WLOG(params, 'warning', wmsg, sublevel=4)
                        return False
        # ------------------------------------------------------------------
        # loop around optional arguments
        for kwargname in self.recipe.kwargs:
            # skip if not present in kwargs
            if kwargname not in self.kwargs:
                continue
            # get arg instance
            kwarg = self.recipe.kwargs[kwargname]
            # only do this for arguments with filetype 'files' or 'file'
            if kwarg.dtype in ['files', 'file']:
                files = self.kwargs[kwargname]
                # make sure we have a list of files
                if not isinstance(files, list):
                    files = [files]
                # loop around files
                for filename in files:
                    # construct path
                    abspath = os.path.join(input_dir, filename)
                    # check if path exists
                    if not os.path.exists(abspath):
                        # log warning
                        wargs = [kwargname, abspath]
                        # text: File not found on disk for argument: {0} \n Path
                        #     = {1}
                        wmsg = textentry('10-503-00010', args=wargs)
                        WLOG(params, 'warning', wmsg, sublevel=4)
                        return False
        # ------------------------------------------------------------------
        # if all have passed we return True
        return True

    def __str__(self) -> str:
        """Return this run's compact representation."""
        return self.__repr__()

    def __repr__(self) -> str:
        """Return the run label containing its command string."""
        return 'Run[{0}]'.format(self.runstring)

    def __getstate__(self) -> dict:
        """
        For when we have to pickle the class
        :return:
        """
        # add a new constant for getting recipe and recipemod
        if self.recipe is not None:
            self.pickle_recipe_name = self.recipe.name
        # what to exclude from state (may not be pickle-able)
        exclude = ['indexdb', 'recipe', 'recipemod']
        # need a dictionary for pickle
        state = dict()
        for key, item in self.__dict__.items():
            if key not in exclude:
                state[key] = item
        # return dictionary state
        return state

    def __setstate__(self, state):
        """
        For when we have to unpickle the class

        :param state: dictionary from pickle
        :return:
        """
        # update dict with state
        self.__dict__.update(state)
        # reload excluded attributes
        self.indexdb = FileIndexDatabase(self.params, self.shortname)
        # need to re-find and set recipe and recipe modd
        self.reload_recipe()

    def reload_recipe(self) -> None:
        """Restore the recipe references omitted from serialized run state."""
        # deal with no pickable recipe name
        if self.pickle_recipe_name is None:
            return
        # get instrument class
        pconst = load_functions.load_pconfig(select.INSTRUMENTS)
        # get recipe
        recipemod = pconst.RECIPEMOD()
        self.recipe = recipemod.RECIPE_DICT[self.pickle_recipe_name]
        # recipe mod in this sense is the recipe.main
        self.recipe_main = self.recipe.main


# =============================================================================
# Define pickle functions
# =============================================================================
def reload_recipe(params: ParamDict, recipename: str) -> DrsRecipe:
    """Reload and return a named recipe for the active instrument."""
    # reload excluded attributes
    pconst = load_functions.load_pconfig(select.INSTRUMENTS,
                                         params['OBS.INSTRUMENT'])
    # load the recipe mod
    rmod = pconst.RECIPEMOD()
    # set up the arguments to find the recipe
    fkwargs = dict(name=recipename, instrument=params['OBS.INSTRUMENT'],
                   mod=rmod)
    # set recipe
    recipe, _ = drs_startup.find_recipe(**fkwargs)
    # return recipe and index database
    return recipe


# =============================================================================
# Define user functions
# =============================================================================
def run_process(params: ParamDict, recipe: DrsRecipe,
                findexdbm: FileIndexDatabase, module: Any, *gargs: Any,
                terminate: bool = False,
                **gkwargs: Any) -> Dict[Any, Any]:
    """Build and execute a recipe run list, returning per-run results."""
    # generate run table (dictionary from reprocessing)
    runtable = generate_run_table(params, module, *gargs, **gkwargs)
    # Generate run list
    rlist = generate_run_list(params, recipe, findexdbm, runtable, None)
    # Process run list
    outlist, has_errors, _ = process_run_list(params, recipe.shortname, rlist)
    # display errors
    if has_errors:
        # terminate here
        if terminate:
            display_errors(params, outlist)
            eargs = [module.name, recipe.name]
            # error: Internal error in recipe {0}. Controller recipe ({1})
            #     cannot continue
            raise AperoCodedException(params, '00-001-00043', targs=eargs)
        else:
            eargs = [module.name, recipe.name]
            # warning: Internal error in recipe {0}. Controller recipe ({1})
            #     cannot continue
            WLOG(params, 'warning', textentry('00-001-00043', args=eargs),
                 sublevel=6)
    # return outlist
    return outlist


def combine_outlist(name: str, goutlist: Dict[Any, Any],
                    outlist: Dict[Any, Any]) -> Dict[Any, Any]:
    """Merge run results into the shared output mapping with prefixed keys."""
    # loop around keys in outlist
    for key in outlist:
        # construct new unique key using name
        newkey = '{0}_{1}'.format(name, key)
        # add to global outlist
        goutlist[newkey] = outlist[key]
    # return global outlist
    return goutlist


def generate_skip_table(params: ParamDict, recipe: DrsRecipe):
    """
    Uses the log.fits files to generate a list of previous run recipes
    skips will occur when arguments are identical

    :param params:
    :return:
    """
    # log process
    # log: Generating skip table
    WLOG(params, '', textentry('90-503-00017'))
    # load log database
    logdbm = drs_database.LogDatabase(params, recipe.shortname)
    logdbm.load_db()
    # deal with white list for directories
    if drs_text.null_text(params['INCLUDE_OBS_DIRS'], ['', 'All', 'None']):
        include_list = None
    else:
        include_list = params['INCLUDE_OBS_DIRS']
    # deal with black list for directories
    if drs_text.null_text(params['EXCLUDE_OBS_DIRS'], ['', 'All', 'None']):
        exclude_list = None
    else:
        exclude_list = params['EXCLUDE_OBS_DIRS']
    # deal with obs_dir set (take precedences over white list)
    if not drs_text.null_text(params['RUN_OBS_DIR'], ['', 'None', 'All']):
        include_list = [params['RUN_OBS_DIR']]
    # need to remove those that didn't end
    condition = 'ENDED = 1'
    # get runstrings
    table = logdbm.get_entries('RECIPE, RUNSTRING, PASSED_ALL_QC',
                               include_obs_dirs=include_list,
                               exclude_obs_dirs=exclude_list,
                               condition=condition)
    recipes = np.array(table['RECIPE'])
    runstrings = np.array(table['RUNSTRING'])
    passed_qc = np.array(table['PASSED_ALL_QC'])
    arguments, qc_passed = [], []
    # loop around runstrings
    for row, runstring in enumerate(runstrings):
        # clean run string
        clean_runstring = skip_clean_arguments(runstring)
        # append only clean arguments
        arguments.append(clean_runstring.strip())
        # append qcs
        if str(passed_qc[row]).upper() in ['1', 'TRUE']:
            qc_passed.append(True)
        else:
            qc_passed.append(False)
    # deal with nothing to skip
    if len(recipes) == 0:
        return None
    # push into skip table
    skip_table = Table()
    skip_table['RECIPE'] = recipes
    skip_table['RUNSTRING'] = arguments
    skip_table['PASSED_QC'] = qc_passed
    # log number of runs found
    # log: Found {0} previous recipe runs
    WLOG(params, '', textentry('90-503-00018', args=[len(skip_table)]))
    # return skip table
    return skip_table


def skip_clean_arguments(runstring: str,
                         additional_args: Optional[List[str]] = None) -> str:
    """
    Clean arguments for skip check - these are arguments that may change
    between otherwise identical runs

    i.e. --prog depends on what is run
         --plot and --debug do not change run
         --skip should not determine same run

    :param runstring: str, the run string for this recipe run
    :param additional_args: list of strings, if present adds to the string

    :return:
    """
    # add any additional arguments required
    if additional_args is not None:
        skip_remove_args = SKIP_REMOVE_ARGS + list(additional_args)
    else:
        skip_remove_args = list(SKIP_REMOVE_ARGS)
    # split arguments
    args = np.array(runstring.split(' '))
    # mask for arguments to keep
    mask = np.ones(len(args)).astype(bool)
    # loop around arguments and figure out whether to keep them
    for it, arg in enumerate(args):
        for remove_arg in skip_remove_args:
            if arg.startswith(remove_arg):
                mask[it] = False
    # join arguments
    clean_runstring = ' '.join(args[mask])
    # remove = from runstring (should be space)
    clean_runstring = clean_runstring.replace('=', ' ')
    # return clean runstring
    return clean_runstring


def skip_remove_non_required_args(runstrings, runobj):
    """
    remove any non-required arguments from runstrings (for skip comparison)

    :param runstrings:
    :param runobj:
    :return:
    """
    # get list of required args
    req_args = runobj.required_args
    reprocess_args = runobj.reprocess_args
    # deasl with runstrings as a string
    if isinstance(runstrings, str):
        runstrings = [runstrings]
    # new runstrings
    new_runstrings = []
    # loop around run strings
    for runstring in runstrings:
        # make prev_arg a list
        args = np.array(runstring.split(' '))
        # mask for arguments to keep
        mask = np.ones(len(args)).astype(bool)
        # set keep to False
        keep = True
        # loop around arguments and figure out whether to keep them
        for it, arg in enumerate(args):
            # only deal with optional arguments
            if arg.startswith('--'):
                keep = False
                # loop around keep arguments
                for keep_arg in req_args:
                    if arg.startswith('--{0}'.format(keep_arg)):
                        keep = True
                # loop around reprocess arguments
                for keep_arg in reprocess_args:
                    if arg.startswith('--{0}'.format(keep_arg)):
                        keep = True
            mask[it] = keep
        # append to new_runstrings
        new_runstrings.append(' '.join(args[mask]))
    # return new runstrings
    return np.unique(new_runstrings)


def processing_email(params: ParamDict, position: str, name: str,
                     tb: Union[str, None] = None):
    """
    Generate the email subject and contents for

    :param params: ParamDict, the parameter dictionary of constants
    :param position: str, either 'start' or 'end'
    :param name: str, name of the code that called this function
    :param tb: str or None, if set this is a traceback of the last error
               recorded

    :return:  None - send the email
    """
    # ----------------------------------------------------------------------
    # check whether send email
    if 'SEND_EMAIL' not in params:
        return 0
    if not params['SEND_EMAIL']:
        return 0
    # ----------------------------------------------------------------------
    # log sending email
    margs = [position, params['EMAIL_ADDRESS']]
    # log: Sending {0} mail to {1}
    WLOG(params, 'info', textentry('40-503-00041', args=margs))
    # ----------------------------------------------------------------------
    # deal with no PID
    if 'PID' not in params:
        pid = 'Unknown'
    else:
        pid = params['PID']
    # get instrument
    if 'OBS.INSTRUMENT' in params:
        instrument = params['OBS.INSTRUMENT']
    else:
        instrument = base.IPARAMS['OBS.INSTRUMENT']
    # ----------------------------------------------------------------------
    # deal with log file
    logfile = drs_log.get_logfilepath(params)
    # read log file
    with open(logfile, 'r') as lfile:
        lines = lfile.readlines()
    # ----------------------------------------------------------------------
    # deal with kind = start
    if position == 'start':
        iname = 'APERO-{0}'.format(instrument)
        sargs = [iname, name, pid]
        # text: [{0}] {1} has started (PID = {2})
        subject = str(textentry('40-503-00001', args=sargs))
        messages = list(lines)
    # ----------------------------------------------------------------------
    # deal with kind = end
    elif position == 'end':
        iname = 'APERO-{0}'.format(instrument)
        sargs = [iname, name, pid]
        # text: [{0}] {1} has finished (PID = {2})
        subject = str(textentry('40-503-00002', args=sargs))
        messages = list(lines)
    # ----------------------------------------------------------------------
    else:
        return None, ''
    # ----------------------------------------------------------------------
    # deal with traceback
    if tb is not None:
        messages += ['', '', '', 'TRACEBACK', '']
        messages += tb.split('\n')
    # ----------------------------------------------------------------------
    # send the email
    drs_misc.send_email(params, subject, messages)


def write_to_file(params: ParamDict, outlist: Dict[int, dict]):
    """
    Write a file to disk with the runs given in test mode

    :param params: ParamDict, the parameter dictionary of constants
    :param outlist: dictionary, the run dictionary

    :return: None, writes to --to_file file or if not specified writes to
             {pid}_apero_processing_ids.txt
    """
    # storage for output lines
    lines = []
    # generate msg dir
    message_dir = os.path.join(params['PATH.LOG'], 'report', 'processing')
    if not os.path.exists(message_dir):
        os.makedirs(message_dir)
    # -------------------------------------------------------------------------
    # if we don't have a file just use the pid
    if params['INPUTS']['TO_FILE'] is None:
        basename = params['PID'] + '_apero_processing_ids.txt'
        filename = os.path.join(message_dir, basename)
    else:
        filename = params['INPUTS']['TO_FILE']

    if len(outlist) > 0:
        # get the max value
        maxval = max(list(outlist.keys()))
        nzero = max([4, len(str(maxval)) + 1])
        # sort keys
        keys = list(outlist.keys())
        keys = np.sort(keys)

        prev_groupnum = None
        # loop around full outlist
        for key in outlist:
            # get parameters out of outlist
            runstring = outlist[key]['RUNSTRING']
            priority = outlist[key]['PNUM']
            groupnum = outlist[key]['PGROUP']
            groupname = outlist[key]['PGROUPNAME']
            # add a comment to split up groups
            if groupnum != prev_groupnum:
                lines.append(f'# Group {groupnum} | {groupname}')
                prev_groupnum = groupnum
            # get the zero-filled string
            strkey = str(priority).zfill(nzero)
            # push into lines
            lines.append(f'id{strkey} = {runstring}')
        # -------------------------------------------------------------------------
        # print that we are writing file
        margs = [os.path.abspath(filename)]
        # log: Writing run strings to file {0}
        WLOG(params, 'info', textentry('40-502-00044', args=margs))
    else:
        # print that we are writing file
        margs = [os.path.abspath(filename)]
        # log: Writing no run strings to file {0}
        WLOG(params, 'info', textentry('40-502-00045', args=margs))
        # push a comment saying no runs processed
        lines.append('# No runs processed')

    # write to disk
    with open(filename, 'w') as fout:
        fout.write('\n'.join(lines))


def reset_files(params: ParamDict, recipe: DrsRecipe):
    """
    Resets based on reset parameters

    :param params: ParamDict, the parameter dictionary

    :type params: ParamDict

    :returns: None
    """
    if not params['RESET_ALLOWED']:
        return 0
    # ----------------------------------------------------------------------
    # progress
    drs_reset.reset_title(params, 'Working')
    # check if we need to reset directory
    if params['RESET_TMP']:
        reset = drs_reset.reset_confirmation(params, 'Working',
                                             params['PATH.PP'])
        # reset directory using reset module
        if reset:
            drs_reset.reset_tmp_folders(params, recipe, log=True)
        # print that we are not resetting directory
        else:
            # log: Not resetting {0} directory.
            WLOG(params, '', textentry('40-502-00013', args=['Tmp']))
    # ----------------------------------------------------------------------
    # progress
    drs_reset.reset_title(params, 'Reduced')
    # check if we need to reset directory
    if params['RESET_REDUCED']:
        reset = drs_reset.reset_confirmation(params, 'Reduced',
                                             params['PATH.RED'])
        # reset directory using reset module
        if reset:
            drs_reset.reset_reduced_folders(params, log=True)
        # print that we are not resetting directory
        else:
            # log: Not resetting {0} directory.
            WLOG(params, '', textentry('40-502-00013', args=['Reduced']))
    # ----------------------------------------------------------------------
    # progress
    drs_reset.reset_title(params, 'Calibration')
    # check if we need to reset directory
    if params['RESET_CALIB']:
        reset = drs_reset.reset_confirmation(params, 'Calibration',
                                             params['PATH.CALIB'])
        # reset directory using reset module
        if reset:
            drs_reset.reset_calibdb(params, recipe, log=True)
        # print that we are not resetting directory
        else:
            # log: Not resetting {0} directory.
            WLOG(params, '', textentry('40-502-00013', args=['Calibration']))
    # ----------------------------------------------------------------------
    # progress
    drs_reset.reset_title(params, 'Telluric')
    # check if we need to reset directory
    if params['RESET_TELLU']:
        reset = drs_reset.reset_confirmation(params, 'Telluric',
                                             params['PATH.TELLU'])
        # reset directory using reset module
        if reset:
            drs_reset.reset_telludb(params, recipe, log=True)
        # print that we are not resetting directory
        else:
            # log: Not resetting {0} directory.
            WLOG(params, '', textentry('40-502-00013', args=['Telluric']))
    # ----------------------------------------------------------------------
    # progress
    drs_reset.reset_title(params, 'Log')
    # check if we need to reset directory
    if params['RESET_LOG']:
        # deal with files to skip
        exclude_files = [drs_log.get_logfilepath(params)]
        reset = drs_reset.reset_confirmation(params, 'Log',
                                             params['PATH.LOG'])
        # reset directory using reset module
        if reset:
            drs_reset.reset_log(params, exclude_files)
        # print that we are not resetting directory
        else:
            # log: Not resetting {0} directory.
            WLOG(params, '', textentry('40-502-00013', args=['Log']))
    # ----------------------------------------------------------------------
    # progress
    drs_reset.reset_title(params, 'Plot')
    # check if we need to reset directory
    if params['RESET_PLOT']:
        reset = drs_reset.reset_confirmation(params, 'Plotting',
                                             params['PATH.PLOT'])
        # reset directory using reset module
        if reset:
            drs_reset.reset_plot(params)
        # print that we are not resetting directory
        else:
            # log: Not resetting {0} directory.
            WLOG(params, '', textentry('40-502-00013', args=['Plot']))


def sync_external_raw(params: ParamDict) -> None:
    """
    Mirror PATH.EXTERNAL_RAW into PATH.RAW. Sub-directories are created
    as real directories and each file is linked individually using
    IPATH.EXTERNAL_RAW_TYPE ('symlink' or 'hardlink', hard links fall
    back to a copy across filesystems). Files that are already up to date
    are skipped. Skipped quietly if PATH.EXTERNAL_RAW is unset or missing.

    :param params: ParamDict, the parameter dictionary of constants

    :return: None, links/copies files into PATH.RAW
    """
    # get the external raw directory (skip quietly if not set / missing)
    external_raw = params['PATH.EXTERNAL_RAW']
    if drs_text.null_text(external_raw, ['None', 'Null', '']):
        return
    external_raw = os.path.abspath(os.path.expanduser(str(external_raw)))
    if not os.path.isdir(external_raw):
        return
    # get the raw directory and link type
    raw_dir = os.path.abspath(params['PATH.RAW'])
    link_type = str(params['IPATH.EXTERNAL_RAW_TYPE']).lower()
    # nothing to do if both point at the same place
    real_raw = os.path.realpath(raw_dir)
    if os.path.realpath(external_raw) == real_raw:
        return
    # load prior ownership state before any mirror changes
    manifest_path = _external_raw_manifest_path(params, raw_dir)
    manifest = _read_external_raw_manifest(manifest_path)
    previous_files = manifest.get('files', dict())
    previous_dirs = manifest.get('dirs', [])
    # -------------------------------------------------------------------------
    WLOG(params, '', textentry('40-510-00050',
                               args=[external_raw, raw_dir, link_type]))
    # collect files and directories without following ancestor loops
    jobs = dict()
    current_dirs = set()
    owned_dirs = set(previous_dirs)
    skipped_loops = []
    root_real = os.path.realpath(external_raw)
    stack = [(external_raw, '', frozenset([root_real]))]
    while stack:
        source_dir, rel_dir, ancestors = stack.pop()
        output_dir = _external_raw_destination(raw_dir, rel_dir)
        was_created = _ensure_external_raw_directory(output_dir)
        current_dirs.add(rel_dir)
        if was_created and rel_dir not in ['', '.']:
            owned_dirs.add(rel_dir)
        try:
            entries = list(os.scandir(source_dir))
        except OSError:
            raise
        for entry in entries:
            src = entry.path
            relpath = os.path.normpath(os.path.join(rel_dir, entry.name))
            if entry.is_dir(follow_symlinks=True):
                real_path = os.path.realpath(src)
                if _path_within(real_path, real_raw):
                    continue
                if real_path in ancestors:
                    skipped_loops.append(src)
                    continue
                stack.append((src, relpath,
                              ancestors.union([real_path])))
            elif entry.is_file(follow_symlinks=True):
                dst = _external_raw_destination(raw_dir, relpath)
                jobs[relpath] = (src, dst)
    # log and skip cyclic directory links
    for loop_path in skipped_loops:
        WLOG(params, 'warning', textentry('40-510-00053',
                                          args=[loop_path]))
    # remove stale files that this sync previously managed
    stale_files = set(previous_files) - set(jobs)
    removed_count = 0
    for relpath in stale_files:
        record = previous_files[relpath]
        dst = _external_raw_destination(raw_dir, relpath)
        if _external_raw_owned(dst, record):
            os.remove(dst)
            removed_count += 1
    # remove stale empty directories, deepest paths first
    for relpath in sorted(set(previous_dirs) - current_dirs,
                          key=lambda value: value.count(os.sep), reverse=True):
        if relpath in ['', '.']:
            continue
        dst = _external_raw_destination(raw_dir, relpath)
        if os.path.isdir(dst) and not os.path.islink(dst):
            try:
                os.rmdir(dst)
                owned_dirs.discard(relpath)
            except OSError:
                pass
        elif not os.path.lexists(dst):
            owned_dirs.discard(relpath)
    if removed_count:
        WLOG(params, '', textentry('40-510-00054',
                                   args=[removed_count]))
    # link changed/new files and build the next ownership manifest
    current_files = dict()
    pending = []
    for relpath, (src, dst) in jobs.items():
        if _external_raw_up_to_date(src, dst, link_type):
            mode = _external_raw_mode(src, dst, link_type)
        else:
            pending.append((relpath, src, dst))
    if pending:
        WLOG(params, '', textentry('40-510-00052',
                                   args=[len(pending), link_type]))
    progress_desc = textentry('40-510-00055')
    for relpath, src, dst in tqdm(pending, desc=progress_desc):
        mode = _external_raw_link(src, dst, link_type)
        current_files[relpath] = _external_raw_record(src, dst, mode)
    # record existing files too, including unchanged managed paths
    for relpath, (src, dst) in jobs.items():
        if relpath not in current_files:
            current_files[relpath] = _external_raw_record(
                src, dst, _external_raw_mode(src, dst, link_type))
    _write_external_raw_manifest(manifest_path, current_files, owned_dirs)
    if not pending and not removed_count:
        WLOG(params, '', textentry('40-510-00051'))


def _external_raw_manifest_path(params: ParamDict, raw_dir: str) -> str:
    """Return a manifest path unique to the configured PATH.RAW."""
    other_dir = os.path.abspath(params['PATH.OTHER'])
    raw_hash = hashlib.sha256(raw_dir.encode('utf-8')).hexdigest()[:16]
    filename = '.apero_external_raw_{0}.json'.format(raw_hash)
    return os.path.join(other_dir, filename)


def _read_external_raw_manifest(path: str) -> dict:
    """Read the ownership manifest, returning an empty state if absent."""
    if not os.path.exists(path):
        return dict(files=dict(), dirs=[])
    with open(path, 'r', encoding='utf-8') as manifest_file:
        manifest = json.load(manifest_file)
    if not isinstance(manifest.get('files'), dict):
        raise AperoCodedException(None, '00-510-00009', targs=[path])
    if not isinstance(manifest.get('dirs'), list):
        raise AperoCodedException(None, '00-510-00009', targs=[path])
    return manifest


def _write_external_raw_manifest(path: str, files: dict,
                                 directories: set) -> None:
    """Atomically write file ownership and mirrored directories."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary_path = path + '.tmp'
    manifest = dict(files=files, dirs=sorted(directories))
    with open(temporary_path, 'w', encoding='utf-8') as manifest_file:
        json.dump(manifest, manifest_file, sort_keys=True)
    os.replace(temporary_path, path)


def _external_raw_destination(raw_dir: str, relpath: str) -> str:
    """Resolve a manifest/tree relative path without allowing traversal."""
    destination = os.path.abspath(os.path.join(raw_dir, relpath))
    if not _path_within(destination, raw_dir):
        raise ValueError('Invalid external raw relative path: {0}'.format(
            relpath))
    return destination


def _path_within(path: str, root: str) -> bool:
    """Return whether path is equal to or nested under root."""
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:
        return False


def _ensure_external_raw_directory(path: str) -> bool:
    """Ensure mirrored directories are real directories, not symlinks."""
    created = not os.path.lexists(path)
    if os.path.islink(path):
        os.remove(path)
        created = True
    elif os.path.lexists(path) and not os.path.isdir(path):
        os.remove(path)
        created = True
    os.makedirs(path, exist_ok=True)
    return created


def _external_raw_record(src: str, dst: str, mode: str) -> dict:
    """Record enough file identity to safely remove stale managed files."""
    stat_result = os.stat(dst)
    record = dict(source=src, mode=mode, size=stat_result.st_size,
                  mtime_ns=stat_result.st_mtime_ns,
                  ctime_ns=stat_result.st_ctime_ns,
                  device=stat_result.st_dev, inode=stat_result.st_ino)
    return record


def _external_raw_owned(dst: str, record: dict) -> bool:
    """Check that dst still matches its recorded managed-file identity."""
    if not os.path.lexists(dst):
        return False
    if record.get('mode') == 'symlink':
        return (os.path.islink(dst) and
                os.readlink(dst) == record.get('source'))
    if os.path.islink(dst) or not os.path.isfile(dst):
        return False
    stat_result = os.stat(dst)
    if record.get('mode') == 'hardlink':
        return (stat_result.st_dev == record.get('device') and
                stat_result.st_ino == record.get('inode'))
    matches_stat = (stat_result.st_size == record.get('size') and
                    stat_result.st_mtime_ns == record.get('mtime_ns'))
    if record.get('mode') == 'copy':
        same_inode = stat_result.st_ino == record.get('inode')
        same_device = stat_result.st_dev == record.get('device')
        same_change_time = stat_result.st_ctime_ns == record.get('ctime_ns')
        return (matches_stat and same_inode and same_device and
                same_change_time)
    return matches_stat


def _external_raw_mode(src: str, dst: str, link_type: str) -> str:
    """Return the actual stored mode for an up-to-date destination."""
    if link_type == 'symlink':
        return 'symlink'
    src_stat, dst_stat = os.stat(src), os.stat(dst)
    same_device = src_stat.st_dev == dst_stat.st_dev
    same_inode = src_stat.st_ino == dst_stat.st_ino
    if same_device and same_inode:
        return 'hardlink'
    return 'copy'


def _external_raw_up_to_date(src: str, dst: str, link_type: str) -> bool:
    """
    Check whether dst already mirrors src for the given link type

    :param src: str, the external raw file
    :param dst: str, the file in PATH.RAW
    :param link_type: str, 'symlink' or 'hardlink'

    :return: bool, True if dst does not need to be (re)created
    """
    if link_type == 'symlink':
        return os.path.islink(dst) and os.readlink(dst) == src
    # hardlink (or copy fallback): must be a real file
    if os.path.islink(dst) or not os.path.isfile(dst):
        return False
    src_stat, dst_stat = os.stat(src), os.stat(dst)
    # same inode means it is already a hard link
    same_ino = src_stat.st_ino == dst_stat.st_ino
    if same_ino and src_stat.st_dev == dst_stat.st_dev:
        return True
    # a copy is up to date if size and modified time match
    same_size = src_stat.st_size == dst_stat.st_size
    same_mtime = abs(src_stat.st_mtime - dst_stat.st_mtime) < 1
    return same_size and same_mtime


def _external_raw_link(src: str, dst: str, link_type: str) -> str:
    """
    Link (or copy) src to dst, replacing any stale dst

    :param src: str, the external raw file
    :param dst: str, the file in PATH.RAW
    :param link_type: str, 'symlink' or 'hardlink'

    :return: str, the resulting mode ('symlink', 'hardlink', or 'copy')
    """
    # remove stale file / link (lexists catches broken symlinks)
    if os.path.lexists(dst):
        os.remove(dst)
    if link_type == 'symlink':
        os.symlink(src, dst)
        return 'symlink'
    try:
        os.link(src, dst)
        return 'hardlink'
    except OSError:
        # hard links cannot cross filesystems - copy (keeping mtime)
        shutil.copy2(src, dst)
        return 'copy'


def update_index_db(params: ParamDict, shortname: str):
    """
    Update the index database

    :param params: ParamDict, the parameter dictionary of constants
    :param findexdbm: IndexDatabase instance, avoids loading this twice if
                     already present

    :return: None, updates index database
    """
    # get include list
    includelist = params['INCLUDE_OBS_DIRS']
    # get exclude list
    excludelist = params['EXCLUDE_OBS_DIRS']
    # get re-index list
    reindexlist = params['TOOLS.REPROCESS.REINDEX_BLOCKS']
    # -------------------------------------------------------------------------
    # get the user defined databases to update
    if 'UPDATE_IDATABASE_NAMES' in params:
        ureindexlist = params['UPDATE_IDATABASE_NAMES']
        if drs_text.null_text(ureindexlist, ['All', 'None', 'Null', 'None']):
            ureindexlist = list(reindexlist)
        else:
            ureindexlist = params['UPDATE_IDATABASE_NAMES']
    else:
        ureindexlist = list(reindexlist)
    # -------------------------------------------------------------------------
    # get all block kinds
    block_kinds = drs_file.DrsPath.get_block_names(params=params,
                                                   block_filter='indexing')
    # -------------------------------------------------------------------------
    # Get a list of all raw directories and account for include list and
    # exclude list
    raw_obs_dirs = get_raw_obs_dirs(params, includelist, excludelist)
    # -------------------------------------------------------------------------
    # get number of cores
    cores = drs_utils.get_cores(params)
    # get multiprocessing mode
    mp_mode = params['TOOLS.REPROCESS.MP_FINDEX'].lower()
    # this is really important as we have disabled updating for parallel
    #  runs to make it more efficient
    for block_kind in block_kinds:
        # deal with reindexing
        if block_kind not in ureindexlist:
            continue
        # use pathos to multiprocess
        if mp_mode == 'pathos' and cores > 1:
            _multi_process_findex_pathos(params, block_kind, shortname,
                                         raw_obs_dirs, cores)
        elif mp_mode == 'pool' and cores > 1:
            _multi_process_findex_pool(params, block_kind, shortname,
                                       raw_obs_dirs, cores)
        elif mp_mode == 'process' and cores > 1:
            _multi_process_findex_process(params, block_kind, shortname,
                                          raw_obs_dirs, cores)
        else:
            _linear_findex(params, block_kind, shortname, raw_obs_dirs)
    # -------------------------------------------------------------------------
    # We should update the database here
    drs_database.db_push(params)


def get_raw_obs_dirs(params, includelist: List[str] = None,
                     excludelist: List[str] = None) -> List[str]:
    """
    Get a list of all raw observation directories accounting for include
    and exclude lists

    :param params: ParamDict, parameter dictionary of constants
    :param includelist: list of strings, include only these directories
    :param excludelist: list of strings, exclude these directories

    :return: list of strings, the raw observation directories to use
    """
    # get raw data path
    raw_path = params['PATH.RAW']
    # list all directories in raw data path (may be sub-directories)
    base_dirs = []
    for root, dirs, files in os.walk(raw_path, followlinks=True):
        if not dirs:  # no sub-directories → leaf
            # save the relative path from raw_path
            rel_path = os.path.relpath(root, raw_path)
            base_dirs.append(rel_path)
    # -------------------------------------------------------------------------
    # deal with white list and black list
    # no include dirs
    if drs_text.null_text(includelist, ['None', 'All', '']):
        include_dirs = None
    elif includelist in [['All'], ['None'], ['']]:
        include_dirs = None
    # else use include list dirs
    else:
        include_dirs = list(includelist)
    # no exclude dirs
    if drs_text.null_text(excludelist, ['None', 'All', '']):
        exclude_dirs = None
    elif excludelist in [['All'], ['None'], ['']]:
        exclude_dirs = None
    # else exclude dirs
    else:
        exclude_dirs = list(excludelist)
    # -------------------------------------------------------------------------
    # filter by include list
    if include_dirs is not None and len(include_dirs) > 0:
        filtered_dirs = []
        for idir in include_dirs:
            for bdir in base_dirs:
                if idir in bdir:
                    filtered_dirs.append(bdir)
        base_dirs = list(np.unique(filtered_dirs))
    # filter by exclude list
    if exclude_dirs is not None and len(exclude_dirs) > 0:
        filtered_dirs = []
        for bdir in base_dirs:
            exclude = False
            for edir in exclude_dirs:
                if edir in bdir:
                    exclude = True
            if not exclude:
                filtered_dirs.append(bdir)
        base_dirs = list(np.unique(filtered_dirs))
    # -------------------------------------------------------------------------
    # log how many raw directories found
    margs = [len(base_dirs)]
    # log: Found {0} raw observation directories to process
    WLOG(params, '', textentry('40-502-00036', args=margs))
    # return base directories
    return base_dirs


def update_header_fix(params: ParamDict, shortname: str) -> None:
    """Update indexed header metadata for the selected observation set."""
    # get include list
    includelist = params['INCLUDE_OBS_DIRS']
    # get exclude list
    excludelist = params['EXCLUDE_OBS_DIRS']
    # -------------------------------------------------------------------------
    # Get a list of all raw directories and account for include list and
    # exclude list
    raw_obs_dirs = get_raw_obs_dirs(params, includelist, excludelist)
    # -------------------------------------------------------------------------
    # get number of cores
    cores = drs_utils.get_cores(params)
    # -------------------------------------------------------------------------
    # get the multiprocessing mode
    mp_mode = params['TOOLS.REPROCESS.MP_FINDEX'].lower()
    # -------------------------------------------------------------------------
    # use pathos to multiprocess
    if mp_mode == 'pathos' and cores > 1:
        _multi_process_headerfix_pathos(params, shortname, raw_obs_dirs, cores)
    elif mp_mode == 'pool' and cores > 1:
        _multi_process_headerfix_pool(params, shortname, raw_obs_dirs, cores)
    elif mp_mode == 'process' and cores > 1:
        _multi_process_headerfix_process(params, shortname, raw_obs_dirs, cores)
    else:
        _linear_headerfix(params, raw_obs_dirs, shortname)


def generate_run_list(params: ParamDict, recipe: DrsRecipe,
                      findexdbm: FileIndexDatabase, runtable: Dict[int, str],
                      skiptable: Optional[Table]) -> List[Run]:
    """
    Generate a list of runs for use in apero_processing

    :param params: ParamDict, parameter dictionary of constants
    :param findexdbm: FileIndexDatabase, the file index database instance
    :param runtable: dictionary, where keys are ids and values are the run
                     strings
    :param skiptable: astropy.Table, a table of recipes + cleaned runstrings,
                      if recipe + runstring in this list we skip it.

    :return: A list of validated Run instances
    """
    # set function name
    func_name = display_func(__NAME__, 'generate_run_list')
    # print progress: generating run list
    WLOG(params, 'info', textentry('40-503-00011'))
    # find out whether we are in verification mode
    verify = params['INPUTS']['VERIFY']
    # need to update table object names to match preprocessing
    #   table can be None if coming from e.g fit_tellu_db
    # -------------------------------------------------------------------------
    # get odometer reject list (if required)
    # -------------------------------------------------------------------------
    # get whether the user wants to use reject list
    _use_reject = params['USE_REJECTLIST']
    # get the odometer reject list
    reject_list = np.array([])
    if not drs_text.null_text(_use_reject, ['', 'None']):
        if drs_text.true_text(_use_reject):
            reject_list = prep.get_file_reject_list(params, recipe)
    # define the reference conditions (that affect all recipes)
    ref_condition, req_obs_dirs = gen_global_condition(params, findexdbm)
    # -------------------------------------------------------------------------
    # get telluric stars and non-telluric stars
    # -------------------------------------------------------------------------
    # get a list of all objects from the file index database
    all_objects = get_uobjs_from_findex(params, findexdbm, req_obs_dirs)
    # get all telluric stars
    tstars = telluric.get_tellu_include_list(params, recipe,
                                             all_objects=all_objects)
    # get all other stars
    ostars = get_non_telluric_stars(params, all_objects, tstars)
    # -------------------------------------------------------------------------
    # get template list (if required)
    # -------------------------------------------------------------------------
    # get whether to recalculate templates
    _recal_templates = params['RECAL_TEMPLATE_IF_EXISTS']
    recal_templates = True
    # get a list of object names currently with templates
    # (but only if we need to filter by them)
    current_tstars = []
    if not drs_text.null_text(_recal_templates, ['', 'None']):
        if not drs_text.true_text(_recal_templates):
            recal_templates = False
            lckwargs = dict(all_objects=all_objects)
            current_tstars = telluric.list_current_templates(params, recipe,
                                                             **lckwargs)
            # print statement that we have been told not to recalculate
            #   tempaltes and x many templates found
            if len(current_tstars) > 0:
                wargs = [len(current_tstars)]
                # warning: RECAL_TEMPLATES = False. Found {0} templates. Recipes
                #     requiring templates where templates were found will be
                #     skipped.
                WLOG(params, 'warning', textentry('10-503-00023', args=wargs),
                     sublevel=2)
    # need to make sure recal templates is set correctly
    params.set('RECAL_TEMPLATE_IF_EXISTS', recal_templates, source=func_name)
    # -------------------------------------------------------------------------
    # get recipe definitions module (for this instrument)
    recipemod = get_recipe_module(params)
    # get all values (upper case) using map function
    rvalues = get_rvalues(runtable)
    # check if rvalues has a run sequence
    sequencelist = check_for_sequences(rvalues, recipemod)
    # set rlist to None (for no sequences)
    rlist = None
    # storage for verification
    vdicts = dict()
    # if we have found sequences need to deal with them
    #   also table cannot be None at this point
    if (sequencelist is not None) and (FileIndexDatabase is not None):
        # loop around sequences
        for sequence in sequencelist:
            # log progress
            # log: Processing sequence '{0}'
            WLOG(params, 'info', textentry('40-503-00009', args=[sequence[0]]))
            # generate new runs for sequence
            newruns, vdict = gen_run_from_seq(params, sequence,
                                              findexdbm, tstars=tstars,
                                              ostars=ostars,
                                              current_tstars=current_tstars,
                                              reject_list=reject_list,
                                              ref_condition=ref_condition)
            # deal with verification mode
            if verify:
                vdicts[sequence[1].name] = vdict
                continue
            # update runtable with sequence generation
            runtable, rlist = update_run_table(sequence, runtable, newruns,
                                               rlist)
    # -------------------------------------------------------------------------
    # deal with verification
    if verify:
        # print out of verification
        process_verification(params, vdicts)
        # we don't return the run list in the verification case
        return []
    # -------------------------------------------------------------------------
    # all runtable elements should now be in recipe list
    _check_runtable(params, runtable, recipemod)
    # return Run instances for each runtable element
    run_list = generate_ids(params, findexdbm, runtable, skiptable, rlist)
    # return the run list
    return run_list


def process_verification(params: ParamDict, vdicts: Dict[str, dict]):
    """
    In validation mode (--verify) add a print out to display what was and
    wasn't used (in terms of RUN_XXXX

    :param params: ParamDict, parameter dictionary of constants
    :param vdicts: Dict[str, dict], dictionary of run-specific variables

    :return None: prints to screen
    """
    # get path of the run directory
    run_dir = params['PATH.RUN']
    run_file = params['INPUTS']['RUNFILE']
    # print progress
    margs = [os.path.abspath(os.path.join(run_dir, run_file))]
    WLOG(params, '', params['LOG.HEADER'], colour='magenta')
    # log: Verification of {0}
    WLOG(params, 'info', textentry('40-502-00042', args=margs),
         colour='magenta')
    WLOG(params, '', params['LOG.HEADER'], colour='magenta')
    # -------------------------------------------------------------------------
    # loop around sequences
    for sequence in vdicts.keys():
        # print sequence name
        margs = [sequence]
        # log: Sequence = {0}
        WLOG(params, '', textentry('40-502-00046', args=margs))
        WLOG(params, '', params['LOG.HEADER'])
        # print out the used/unused sequences
        for shortname in vdicts[sequence]['used']:
            # get the counts
            count = vdicts[sequence]['counts'][shortname]

            if not vdicts[sequence]['used'][shortname]:
                margs = [shortname]
                # warning: {0:30s} not used
                WLOG(params, 'warning', textentry('10-502-00014', args=margs))

            elif count == 0:
                margs = [shortname]
                # warning: {0:30s} used but no recipes found to be run
                WLOG(params, 'warning', textentry('10-502-00015', args=margs))
            else:
                margs = [shortname, count]
                # log: {0:30s} used (count = {1})
                WLOG(params, '', textentry('40-502-00058', args=margs))


def process_run_list(params: ParamDict, shortname: str, runlist: List[Run],
                     group: Optional[str] = None
                     ) -> Tuple[OrderedDict, bool, float]:
    """Execute runs and return ordered results, error status, and duration."""
    final_runs = [run for run in runlist if run.shortname == 'ARITASK']
    if final_runs and len(final_runs) < len(runlist):
        regular_runs = [run for run in runlist
                        if run.shortname != 'ARITASK']
        regular_out = process_run_list(
            params, shortname, regular_runs, group)
        final_out = process_run_list(params, shortname, final_runs, group)
        outlist = OrderedDict(regular_out[0])
        outlist.update(final_out[0])
        return (outlist, regular_out[1] or final_out[1],
                regular_out[2] + final_out[2])

    # start a timer
    process_start = time.time()
    # get number of cores
    cores = drs_utils.get_cores(params)
    # get parameters required for linear process
    stop_at_exception = params['STOP_AT_EXCEPTION']
    test_run = params['TEST_RUN']
    # pipe to correct module
    # do not use parallelization
    if cores == 1 or params['TOOLS.REPROCESS.MP_TYPE'].lower() == 'linear':
        # log process: Running with 1 core
        WLOG(params, 'info', textentry('40-503-00016'))
        # list every run in the progress tree before the first one starts
        if progress.active() and not test_run:
            progress.items([progress_label(run) for run in runlist])
        # run as linear process
        rdict = _linear_process(params, runlist, group=group,
                                stop_at_exception=stop_at_exception,
                                test_run=test_run)
    # use pathos to multiprocess
    elif params['TOOLS.REPROCESS.MP_TYPE'].lower() == 'pathos':
        # log process: Running with N cores
        # log: Running with {0} cores
        WLOG(params, 'info', textentry('40-503-00017', args=[cores]))
        # run as multiple processes
        rdict = _multi_process_pathos(params, shortname, runlist,
                                      cores=cores, groupname=group)
    # use pool to continue parallelization
    elif params['TOOLS.REPROCESS.MP_TYPE'].lower() == 'pool':
        # log process: Running with N cores
        # log: Running with {0} cores
        WLOG(params, 'info', textentry('40-503-00017', args=[cores]))
        # run as multiple processes
        rdict = _multi_process_pool(params, shortname, runlist, cores=cores,
                                    groupname=group)
    # use Process to continue parallelization
    elif params['TOOLS.REPROCESS.MP_TYPE'].lower() == 'process':
        # log process: Running with N cores
        # log: Running with {0} cores
        WLOG(params, 'info', textentry('40-503-00017', args=[cores]))
        # run as multiple processes
        rdict = _multi_process_process(params, shortname, runlist, cores=cores,
                                       groupname=group)
    else:
        # log process: Running with 1 core
        WLOG(params, 'info', textentry('40-503-00016'))
        # run as linear process
        rdict = _linear_process(params, runlist, group=group,
                                stop_at_exception=stop_at_exception,
                                test_run=test_run)
    # end a timer
    process_end = time.time()
    # remove lock files
    drs_lock.reset_lock_dir(params)
    # convert to dict
    odict = OrderedDict()
    keys = np.sort(np.array(list(rdict.keys())))
    for key in keys:
        odict[key] = dict(rdict[key])
    # see if we have any errors
    errors = False
    for key in keys:
        if len(odict[key]['ERROR']) != 0:
            errors = True

    # calculate process time
    process_time = process_end - process_start

    # return the output array (dictionary with priority as key)
    #    values is a parameter dictionary consisting of
    #        RECIPE, NIGHT_NAME, ARGS, ERROR, WARNING, OUTPUTS
    return odict, errors, process_time


def display_timing(params: ParamDict, outlist: Dict[Any, Any],
                   ptime: float) -> None:
    """Log per-run and aggregate timing information."""
    # get number of cores
    cores = drs_utils.get_cores(params)
    # display the timings
    WLOG(params, '', '')
    WLOG(params, '', params['LOG.HEADER'])
    # log: Timings:
    WLOG(params, '', textentry('40-502-00015'))
    WLOG(params, '', params['LOG.HEADER'])
    WLOG(params, '', '')
    # sort outlist ids
    keys = np.sort(list(outlist.keys()))
    # store times
    tot_time = 0
    # loop around timings (non-errors only)
    for key in keys:
        cond1 = len(outlist[key]['ERROR']) == 0
        cond2 = outlist[key]['TIMING'] is not None
        if cond1 and cond2:
            wargs = [key, outlist[key]['TIMING']]
            # log: ID = {0} Time = {1:.3f}
            WLOG(params, '', textentry('40-503-00020', args=wargs))
            WLOG(params, '', '\t\t{0}'.format(outlist[key]['RUNSTRING']),
                 wrap=False)
            WLOG(params, '', '')
            # add to total time
            tot_time += outlist[key]['TIMING']

    # calculate the speed up factor
    speed_up = tot_time / ptime
    # add total time
    WLOG(params, '', params['LOG.HEADER'])
    # log: Cumulative time taken = {0:.3f}
    WLOG(params, 'info', textentry('40-503-00025', args=[tot_time]))
    # log: Actual time taken = {0:.3f}
    WLOG(params, 'info', textentry('40-503-00033', args=[ptime]))
    # log: Speed up: {0:.3f} (Number of cores = {1})
    WLOG(params, 'info', textentry('40-503-00034', args=[speed_up, cores]))
    WLOG(params, '', params['LOG.HEADER'])
    WLOG(params, '', '')


def display_errors(params: ParamDict, outlist: Dict[Any, Any]) -> None:
    """Log errors and tracebacks stored in per-run results."""
    # log error title
    WLOG(params, '', '')
    WLOG(params, '', params['LOG.HEADER'])
    # log: Errors:
    WLOG(params, '', textentry('40-502-00016'))
    WLOG(params, '', params['LOG.HEADER'])
    WLOG(params, '', '')
    # sort outlist ids
    keys = np.sort(list(outlist.keys()))
    # loop around each entry of outlist and print any errors
    for key in keys:
        if len(outlist[key]['ERROR']) > 0:
            WLOG(params, '', '', colour='red')
            WLOG(params, '', params['LOG.HEADER'], colour='red')
            # error: Error found for ID='{0}'
            WLOG(params, 'error', textentry('40-503-00019', args=[key]),
                 raise_exception=False, wrap=False, no_timestamp=True)
            WLOG(params, 'error', '\t{0}'.format(outlist[key]['RUNSTRING']),
                 raise_exception=False, wrap=False, sublevel=8)
            WLOG(params, '', params['LOG.HEADER'], colour='red')
            WLOG(params, '', '', colour='red')
            # --------------------------------------------------------------
            # deal with list from out error
            for error in outlist[key]['ERROR']:
                if isinstance(error, list):
                    strerror = '{1}'.format(*error)
                else:
                    strerror = str(error)
                WLOG(params, 'error', strerror, raise_exception=False,
                     wrap=False, no_timestamp=True)
            WLOG(params, '', '', colour='red')
            # --------------------------------------------------------------
            # deal with list from out traceback
            if isinstance(outlist[key]['TRACEBACK'], str):
                tbacklist = [outlist[key]['TRACEBACK']]
            else:
                tbacklist = outlist[key]['TRACEBACK']
            # loop around trace back list
            for tback in tbacklist:
                if isinstance(tback, list):
                    strtback = '{1}'.format(*tback)
                else:
                    strtback = str(tback)
                WLOG(params, 'error', strtback, raise_exception=False,
                     wrap=False, no_timestamp=True)
            WLOG(params, '', '', colour='red')
            # --------------------------------------------------------------
            WLOG(params, '', params['LOG.HEADER'], colour='red')
    WLOG(params, '', '')


def save_stats(params: ParamDict, outlist: Dict[Any, Any]) -> None:
    """Write processing run statistics to the configured run directory."""
    # set function name
    func_name = __NAME__ + '.save_stats()'
    # get save directory
    save_dir = os.path.join(params['PATH.RUN'], 'stats')
    # deal with stats dir not existing
    if not os.path.exists(save_dir):
        try:
            os.mkdir(save_dir)
        except Exception as e:
            eargs = [save_dir, type(e), e, func_name]
            # warning: Processing stats: Could not create directory '{0}' \n
            #     Error {1}: {2} \n Function = {3}
            WLOG(params, 'warning', textentry('10-503-00011', args=eargs),
                 sublevel=4)
            return
    # get log file name
    log_abs_file = drs_log.get_logfilepath(params)
    log_file = os.path.basename(log_abs_file)
    # get fits file out path
    out_fitsfile = log_file.replace('.log', '_stats.fits')
    out_fits_path = os.path.join(save_dir, out_fitsfile)
    # get txt file out path
    out_txtfile = log_file.replace('.log', '_stats.txt')
    out_txt_path = os.path.join(save_dir, out_txtfile)
    # define storage
    priorities = []
    runlists = []
    recipenames = []
    obs_dirs = []
    coresused = []
    corestot = []
    groups = []
    # sort outlist ids
    keys = np.sort(list(outlist.keys()))
    # loop around each entry of outlist and print any errors
    for key in keys:
        # get rdict
        rdict = outlist[key]
        # append priorities
        priorities.append(key)
        # append runstring to run lists
        runlists.append(rdict['RUNSTRING'])
        # append recipes to list
        recipenames.append(rdict['RECIPE'])
        # append obs_dir to list
        obs_dirs.append(rdict['OBS_DIR'])
        # append cores used to list
        coresused.append(rdict['COREUSED'])
        # append cores total
        corestot.append(rdict['CORETOT'])
        # append group
        groups.append(rdict['GROUP'])
    # make into a table
    columns = ['ID', 'RECIPE', 'OBS_DIR', 'CORE_NUM', 'CORE_TOT', 'RUNSTRING']
    values = [priorities, recipenames, obs_dirs, coresused, corestot,
              runlists]
    out_fits_table = drs_table.make_table(columns, values)
    # write table
    try:
        drs_table.write_table(params, out_fits_table, out_fits_path)
    except Exception as e:
        eargs = [out_fits_path, type(e), e, func_name]
        # warning: Processing stats: Could not save fits file '{0}' \n Error
        #     {1}: {2} \n Function = {3}
        WLOG(params, 'warning', textentry('10-503-00012', args=eargs),
             sublevel=4)

    # make txt table
    try:
        with open(out_txt_path, 'w') as f:
            for value in runlists:
                f.write(value + '\n')
    except Exception as e:
        eargs = [out_txt_path, type(e), e, func_name]
        # warning: Processing stats: Could not save fits file '{0}' \n Error
        #     {1}: {2} \n Function = {3}
        WLOG(params, 'warning', textentry('10-503-00012', args=eargs),
             sublevel=4)


def generate_run_table(params: ParamDict, recipe: DrsRecipe,
                       *args: Any, **kwargs: Any) -> OrderedDict:
    """Expand positional and keyword inputs into indexed recipe commands."""
    func_name = __NAME__ + '.generate_run_table()'
    # set length initially to None
    length = None
    # loop around arguments and identify list of arguments
    for it, arg in enumerate(args):
        # if we have a list it needs to be the same length as all other list
        # arguments
        if isinstance(arg, list):
            if length is None:
                length = len(arg)
            elif len(arg) != length:
                eargs = ['Arg {0}'.format(it), length, func_name]
                # error: Run table generation error: argument '{0}' was a list
                #     but not the correct length (needs to be {1}) \n Function =
                #     {2}
                raise AperoCodedException(params, '00-503-00010', targs=eargs)
    # loop around keyword arguments and identify list of arguments
    for kwarg in kwargs:
        # if we have a list it needs to be the same length as all other list
        # arguments
        if isinstance(kwargs[kwarg], list):
            if length is None:
                length = len(kwargs[kwarg])
            elif len(kwargs[kwarg]) != length:
                # log error we need all lists to have the same number of
                #    elements
                eargs = [kwarg, length, func_name]
                # error: Run table generation error: argument '{0}' was a list
                #     but not the correct length (needs to be {1}) \n Function =
                #     {2}
                raise AperoCodedException(params, '00-503-00010', targs=eargs)
    # length could still be None should be 1
    if length is None:
        length = 1
    # now we have checked arguments can generate runs
    run_table = OrderedDict()
    # loop around rows up to length
    for row in range(length):
        # get base command
        command = '{0}'.format(recipe.name)
        # loop around args
        for arg in args:
            if isinstance(arg, list):
                command += ' {0}'.format(arg[row])
            else:
                command += ' {0}'.format(arg)
        # loop around kwargs
        for kwarg in kwargs:
            if isinstance(kwargs[kwarg], list):
                command += ' {0}={1}'.format(kwarg, kwargs[kwarg][row])
            else:
                command += ' {0}={1}'.format(kwarg, kwargs[kwarg])
        # add to run table
        run_table[row] = command
    # return run table
    return run_table


# =============================================================================
# Define "from id" functions
# =============================================================================
def get_validation_mpmode(params: ParamDict) -> str:
    """Resolve the per-run validation backend against the profile default.

    :param params: Processing parameters and optional command-line inputs.
    :return: Lowercase validation multiprocessing mode.
    """
    mp_mode = params.get('INPUTS', dict()).get('VALIDATION_MPMODE', 'None')
    if drs_text.null_text(mp_mode, ['None', '', None]):
        mp_mode = params['TOOLS.REPROCESS.MP_TYPE_VAL']
    return mp_mode.lower()


def log_processing_multiprocessing(params: ParamDict) -> None:
    """Report resolved worker counts and modes before processing starts.

    :param params: Processing parameters after loading the run file.
    :return: None.
    """
    cores = drs_utils.get_cores(params)
    index_mode = params['TOOLS.REPROCESS.MP_FINDEX'].lower()
    validation_mode = get_validation_mpmode(params)
    recipe_mode = params['TOOLS.REPROCESS.MP_TYPE'].lower()
    if cores == 1:
        index_mode = validation_mode = recipe_mode = 'linear'
    margs = [cores, index_mode, validation_mode, recipe_mode]
    WLOG(params, 'info', textentry('40-503-00080', args=margs))


def generate_ids(params: ParamDict, indexdb: FileIndexDatabase,
                 runtable: Dict[int, str], skiptable: Table,
                 rlist: Optional[Dict[str, DrsRecipe]] = None,
                 run_key: Optional[str] = None) -> List[Run]:
    """
    Generate the run ids and valid recipes (and remove those to skip)

    :param params: ParamDict, parameter dictionary of constants
    :param indexdb: FileIndexDatabase instance, the file index database
    :param runtable: dictionary of strings, the runs of each recipe
    :param skiptable: astropy.Table, a table of recipes + cleaned runstrings,
                      if recipe + runstring in this list we skip it.
    :param rlist: optional list of DrsRecipes, if present is a list of
                 DrsRecipes matching the entries in runtable
    :param run_key: optional str, if present overrides REPROCESS_RUN_KEY from
                    params

    :return: A list of validated Run instances
    """
    func_name = __NAME__ + '.generate_ids()'
    # get keys from params
    run_key = pcheck(params, 'TOOLS.REPROCESS.RUN_KEY', func_name, override=run_key)
    # get number of cores
    cores = drs_utils.get_cores(params)
    mp_mode = get_validation_mpmode(params)
    # should just need to sort these
    numbers = np.array(list(runtable.keys()))
    commands = np.array(list(runtable.values()))
    # deal with unset rlist (recipe list)
    if rlist is not None:
        inrecipes = np.array(list(rlist.values()))
    else:
        inrecipes = np.array([None] * len(numbers))
    # sort by number
    sortmask = np.argsort(numbers)
    # get sorted run list
    runlist = list(commands[sortmask])
    keylist = list(numbers[sortmask])
    inrecipelist = list(inrecipes[sortmask])
    # store skip previous runstrings (so it is not recalculated every time)
    skip_storage = dict()
    # -------------------------------------------------------------------------
    # log progress: Validating ids
    # log: Validating all runs ({0} run ids found)
    WLOG(params, 'info', textentry('40-503-00015', args=[len(runlist)]))
    # -------------------------------------------------------------------------
    # deal with a single core (no multiprocessing)
    if cores == 1 or mp_mode == 'linear':
        # get debug mode
        debug = params['GLOBAL.DEBUG']
        # get run file (if its given)
        if 'RUNFILE' in params['INPUTS']:
            runfile = params['INPUTS']['RUNFILE']
        else:
            runfile = None
        # iterate through and make run objects
        rdict = dict()
        if runlist:
            context = _load_validation_context(params, indexdb)
            validation_indexdb, recipemod = context
        for it, run_item in enumerate(runlist):
            # set up the arguments
            lkwargs = dict(params=params, it=it, run_key=run_key,
                           run_item=run_item, runlist=runlist, keylist=keylist,
                           input_recipe=inrecipelist[it], skiptable=skiptable,
                           skip_storage=skip_storage, cores=cores,
                           runfile=runfile, debug=debug, return_run=True,
                           indexdb=validation_indexdb, recipemod=recipemod)
            # run as a single process
            run_it = _linear_generate_id(**lkwargs)
            if run_it is not None:
                rdict[it] = run_it
    # -------------------------------------------------------------------------
    # otherwise multiprocess
    # -------------------------------------------------------------------------
    else:
        # group by recipe and split into N=cores per recipe
        groups = _group_gen_ids(keylist, inrecipelist, cores)
        # loop around groups (recipes)
        for group in groups:
            # use pathos to multiprocess
            if mp_mode == 'pathos':
                _multi_process_gen_ids_pathos(params, groups[group],
                                              run_key, runlist, cores,
                                              keylist, inrecipelist,
                                              skiptable)
            # use pool to continue parallelization
            elif mp_mode == 'pool':
                _multi_process_gen_ids_pool(params, groups[group],
                                            run_key, runlist, cores,
                                            keylist, inrecipelist,
                                            skiptable)
            # use Process to continue parallelization
            elif mp_mode == 'process':
                # run as multiple processes
                _multi_process_gen_ids_process(params, groups[group],
                                               run_key, runlist, cores,
                                               keylist, inrecipelist,
                                               skiptable)
            else:
                # TODO: Move to language database
                eargs = [mp_mode]
                # error: Unknown multiprocessing type: {0}
                WLOG(params, 'error', textentry('09-502-00002', args=eargs))
                continue
        # ---------------------------------------------------------------------
        # load pickle files of runs
        # log: Loading run objects from pickles
        WLOG(params, 'info', textentry('40-502-00047'))
        # add to pickle files
        prefix = 'RunObject_{0}'.format(params['PID'])
        rdict = drs_pickle.get_pickle(params, prefix, remove=True)
    # ---------------------------------------------------------------------
    # recreate the run objects list from the return dict
    #    sorted by key
    # print progress
    margs = [len(runlist), len(rdict), len(runlist) - len(rdict)]
    # log: Analyzed {0} runs. Validated {1} runs. Skipped {2} runs.
    WLOG(params, 'info', textentry('40-502-00043', args=margs))
    # sort the rdict into a run_object list
    sorted_run = np.argsort(list(rdict.keys()))
    run_values = list(rdict.values())
    run_objects = list(np.array(run_values)[sorted_run])
    # # sort keys into list
    # storage of run objects
    # run_objects = []
    # for it in tqdm(range(len(run_keys))):
    #     # get run object
    #     run_object = run_values[it]
    #     # append to run_objects
    #     run_objects.append(run_object)
    # -------------------------------------------------------------------------
    # return run objects
    return run_objects


def _group_gen_ids(inkeylist: List[int], inrecipelist: List[DrsRecipe],
                   cores=1) -> Dict[str, List[np.ndarray]]:
    """
    Group all ids in keylist by reipce and then in to N=cores groups

    :param inkeylist: List of integers, the keys to sort
    :param inrecipelist: List of DrsRecipe instances, the recipes to divide
                         groups by
    :param cores: int, the number of cores, each recipe has N=cores number of
                  groups (or less)

    :return: dictionary where each key is a recipe name and each value is a
             list of numpy arrays, where each numpy array contains the keys
             to process on a single core at a single time
    """
    # the group storage
    groups = dict()
    # force inkeylist to be an array
    inkeylist = np.array(inkeylist)
    # get a unique list of recipes (conserving order)
    urecipes = []
    for it in range(len(inrecipelist)):
        if inrecipelist[it].name not in urecipes:
            urecipes.append(inrecipelist[it].name)
    # loop around unique recipes (each recipe has to be its own group)
    for urecipe in urecipes:
        # find all keys where the recipe is this urecipe
        mask = np.array(list(map(lambda x: x.name == urecipe, inrecipelist)))
        # make each group a list (to send to each core)
        groups[urecipe] = []
        # sort into N=cores groups
        groupnum = inkeylist[mask] % cores
        # push each key into a group
        for group in np.unique(groupnum):
            groups[urecipe].append(inkeylist[mask][groupnum == group])
    # return the groups
    return groups


def skip_run_object(params: ParamDict, runobj: Run, skiptable: Any,
                    skip_storage: Dict[str, Any],
                    input_recipe: DrsRecipe
                    ) -> Tuple[bool, Union[str, None]]:
    """Decide whether a run can be skipped using settings and prior results.

    :param params: APERO parameters controlling the processing run.
    :param runobj: Run whose skip status is being checked.
    :param skiptable: Prior-run table, or None when no history is available.
    :param skip_storage: Cache of cleaned run strings keyed by recipe.
    :param input_recipe: Recipe definition controlling QC skip behavior.
    :return: Skip flag and an optional reason string.
    """
    # get recipe and runstring
    recipe = runobj.recipe
    # ----------------------------------------------------------------------
    # check if the user wants to run this runobj (in run list)
    if runobj.shortname in params['RUN_RECIPES']:
        # if user has set the runname to False then we want to skip
        if not params['RUN_RECIPES'][runobj.shortname]:
            # text: User set run to 'False'
            return True, textentry('40-503-00007')
    # ----------------------------------------------------------------------
    # deal with skip table being empty
    if skiptable is None or len(skiptable) == 0:
        return False, None
    # ----------------------------------------------------------------------
    # check if the user wants to skip
    if runobj.shortname in params['SKIP_RECIPES']:
        # if user wants to skip
        if params['SKIP_RECIPES'][runobj.shortname]:
            # clean run string
            clean_runstring = skip_clean_arguments(runobj.runstring)
            # check for recipe in skip storage
            if recipe.name.strip('.py') in skip_storage:
                # get the cleaned arguments directory from skip_storage
                #   (quicker than re-calculating)
                runstrings = skip_storage[recipe.name.strip('.py')]
            else:
                # mask skip table by recipe
                mask = skiptable['RECIPE'] == recipe.name.strip('.py')
                # get valid arguments to check
                runstrings = skiptable['RUNSTRING'][mask]
                # re-clean arguments this time using additional recipe
                #    requirements
                runstrings = skip_remove_non_required_args(runstrings, runobj)
                # update skip storage (so we don't do this again)
                skip_storage[recipe.name.strip('.py')] = runstrings
            # if the clean run string is in the arguments list then we skip
            # deal with no runstrings to check
            if len(runstrings) == 0:
                return False, None
            # else check for clean_runstring in runstrings
            elif clean_runstring in runstrings:
                # get the location of clean_runstring in runstrings
                pos = list(runstrings).index(clean_runstring)
                # deal with qc criteria
                qc_failed = not skiptable['PASSED_QC'][pos]
                dont_skip_on_qc_fail = input_recipe.dont_skip_on_qc_fail
                # we don't skip on qc failures in these recipes even if they
                #   were run before
                if qc_failed and dont_skip_on_qc_fail:
                    return False, None
                else:
                    # User set skip to 'True' and argument previously used
                    return True, textentry('40-503-00032')
            else:
                return False, None
        else:
            # debug log
            dargs = [f'SKIP_RECIPES[{runobj.shortname}]']
            # debug: Skip Check: not skipping as {0} = False
            WLOG(params, 'debug', textentry('90-503-00004', args=dargs))
            # return False and no reason
            return False, None
    # ----------------------------------------------------------------------
    else:
        skip_name = f'SKIP_RECIPES[{runobj.shortname}]'
        # debug log
        dargs = [skip_name]
        # log: Skip Check: not skipping as {0} not in params (unset)
        WLOG(params, '', textentry('90-503-00005', args=dargs))
        # return False and no reason
        return False, '{0} not present'.format(skip_name)


def _remove_py(innames: Union[str, List[str]]) -> Union[str, List[str]]:
    """Remove trailing ``.py`` suffixes from one or more recipe names.

    :param innames: A recipe name or list of recipe names.
    :return: A name or list matching the input form, without ``.py`` suffixes.
    """
    if isinstance(innames, str):
        names = [innames]
    else:
        names = innames
    outnames = []
    for name in names:
        while name.endswith('.py'):
            name = name[:-3]
        outnames.append(name)
    if isinstance(innames, str):
        return outnames[0]
    else:
        return outnames


# =============================================================================
# Define "from sequence" functions
# =============================================================================
def check_for_sequences(rvalues: List[str], mod: Any
                        ) -> Union[List[List[Any]], None]:
    """Find sequence definitions named in the normalized run values.

    :param rvalues: Uppercase recipe or sequence names from a run table.
    :param mod: Instrument recipe module providing sequence definitions.
    :return: Matching name/sequence pairs, or None when there are no matches.
    """
    # find sequences
    all_sequences = mod.sequences
    # get sequences names
    all_seqnames = list(map(lambda x: x.name, all_sequences))
    # convert to uppercase
    all_seqnames = list(map(lambda x: x.upper(), all_seqnames))
    # storage for found sequences
    sequencelist = []
    # loop around rvalues and add to sequence
    for rvalue in rvalues:
        if rvalue in all_seqnames:
            # find position of name
            pos = all_seqnames.index(rvalue)
            # append sequences
            sequencelist.append([rvalue, all_sequences[pos]])
    # deal with return of sequences (found/not found)
    if len(sequencelist) == 0:
        return None
    else:
        return sequencelist


RunSeqReturn = Union[Tuple[List[List[Union[str, DrsRecipe]]], Dict[str, dict]],
                     List[DrsRecipe]]


def gen_run_from_seq(params: ParamDict, sequence,
                     indexdb: FileIndexDatabase,
                     return_recipes: bool = False,
                     logmsg: bool = True,
                     tstars: Union[List[str], None] = None,
                     ostars: Union[List[str], None] = None,
                     current_tstars: Union[List[str], None] = None,
                     reject_list: Union[np.ndarray, List[str], None] = None,
                     ref_condition: str = '') -> RunSeqReturn:
    """Expand a configured sequence into recipe runs or its recipe list.

    :param params: APERO parameters used to generate and validate runs.
    :param sequence: Sequence name and sequence definition pair.
    :param indexdb: File index database used to check sequence inputs.
    :param return_recipes: Return the sequence's recipe list without runs.
    :param logmsg: Whether sequence processing should emit progress messages.
    :param tstars: Optional telluric-star names used by sequence conditions.
    :param ostars: Optional other-star names used by sequence conditions.
    :param current_tstars: Optional telluric-star list for the current run.
    :param reject_list: Optional observation list excluded from processing.
    :param ref_condition: Additional database condition for reference files.
    :return: Generated run/verification data or the sequence recipe list.
    """
    func_name = __NAME__ + '.gen_run_from_seq()'
    # -------------------------------------------------------------------------
    # deal with verification
    verify = params['INPUTS']['VERIFY']
    # don't log if we are verifying
    if verify:
        logmsg = False
    # generate sequence
    sequence[1].process_adds(params, tstars=list(tstars), ostars=list(ostars),
                             current_tstars=current_tstars,
                             logmsg=logmsg)
    # load the pseudo constants
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # get the sequence recipe list
    srecipelist = sequence[1].sequence
    # deal with returning recipes
    if return_recipes:
        return srecipelist
    # storage for new runs to add
    newruns = []
    # store verification dictionaries
    vdicts = dict(counts=dict(), used=dict())
    # ------------------------------------------------------------------
    # check we have rows left
    # ------------------------------------------------------------------
    # get length of database at this point
    idb_len = indexdb.database.count(condition=ref_condition)
    # need to deal with being a trigger run
    if 'TRIGGER_RUN' in params:
        trigger_cond = drs_text.true_text(params['TRIGGER_RUN'])
        # test whether we need to stop here
        if trigger_cond and idb_len == 0:
            # display message that we stopped here as no files were found
            # log: No files found for trigger run
            WLOG(params, 'info', textentry('40-502-00039'))
            # stop processing recipes
            return []
    # deal with empty database (after conditions)
    if idb_len == 0:
        wargs = [ref_condition, func_name]
        # warning: No rows in database (after reference conditions applied) \n
        #     Condition = {0} \n Function = {1}
        wmsg = textentry('00-503-00018', args=wargs)
        WLOG(params, 'warning', wmsg, sublevel=8)
        # get response for how to continue (skip or exit)
        response = prompt(params)
        if not response:
            # warning: User chose to exit
            WLOG(params, 'warning', textentry('10-502-00003'), sublevel=8)
            raise SystemExit()

    # log that we are processing recipes
    if logmsg:
        # log: processing recipes for {0} raw data entries
        WLOG(params, 'info', textentry('40-503-00037', args=[idb_len]))
    # ------------------------------------------------------------------
    # if in verification mode add all RUN
    if verify:
        run_from_params = params.startswith('RUN_')
        for runname in run_from_params:
            # don't add all keys that start with RUN_
            if runname in RUN_NAME_EXCEPTIONS:
                continue
            # set used/counts to the default value
            vdicts['used'][runname] = False
            vdicts['counts'][runname] = 0
    # -------------------------------------------------------------------------
    # get dataframe
    dataframe = indexdb.get_entries(columns='*', condition=ref_condition)
    # skip if table is empty
    if len(dataframe) == 0:
        return newruns, vdicts
    # -------------------------------------------------------------------------
    # Deal with rejecting stars (don't need to do this per recipe)
    # -------------------------------------------------------------------------
    rmask, creject_list = pconst.REJECTION(reject_list,
                                           dataframe['KW_IDENTIFIER'])
    # print how many files were rejected
    margs = [np.sum(rmask), len(dataframe), len(creject_list)]
    # log: Rejected {0}/{1} files [using rejection database len={2}]
    WLOG(params, 'info', textentry('40-502-00037', args=margs))
    # apply the rmask to dataframe - we don't want any of these files from this
    # point on
    dataframe = dataframe[~rmask]

    # skip if table is empty
    if len(dataframe) == 0:
        return newruns, vdicts
    # -------------------------------------------------------------------------
    # loop around recipes in new list
    for srecipe in srecipelist:
        # deal with skip
        runname = 'RUN_{0}'.format(srecipe.shortname)
        # copy the dataframe so we can re-use the original
        sdataframe = dataframe.copy()
        # skip if run name is not True
        if srecipe.shortname in params['RUN_RECIPES']:
            if not params['RUN_RECIPES'][srecipe.shortname]:

                if not verify:
                    wargs = [srecipe.name, srecipe.shortname]
                    # log: skipping recipe '{0}' (RUN_{1}=False)
                    WLOG(params, '', textentry('40-503-00021', args=wargs),
                         colour='yellow')
                # store that we are not using this runname
                vdicts['used'][runname] = False
                continue
            else:
                vdicts['used'][runname] = True
        # deal with run name not in params (means not selected)
        #   only if recipe_type is "recipe"
        if srecipe.recipe_type == 'recipe':
            if srecipe.shortname not in params['RUN_RECIPES']:
                wargs = [srecipe.name, srecipe.shortname]
                # log: skipping recipe '{0}' (RUN_{1} missing from ini file)
                WLOG(params, '', textentry('40-503-00045', args=wargs),
                     colour='yellow')
                continue
        # print progress
        wargs = [srecipe.name, srecipe.shortname]
        # log: processing recipe '{0}' ({1})
        WLOG(params, '', textentry('40-503-00012', args=wargs))
        # add params to srecipe
        srecipe.params = params
        # ------------------------------------------------------------------
        # Deal with recalculation of templates
        # ------------------------------------------------------------------
        # only do this for recipes with flag "template_required"
        if srecipe.template_required:
            # only continue if we have objects with templates
            if len(current_tstars) > 0:
                # get dataframe mask
                dmask = sdataframe['KW_OBJNAME'].isin(current_tstars)
                # cut down the dataframe
                sdataframe = sdataframe[~dmask]
                # print that this recipe is skipping templates
                wargs = [srecipe.shortname]
                # warning: recipe = {0} skipping runs with known templates.
                WLOG(params, 'warning', textentry('10-503-00024', args=wargs))
        # ------------------------------------------------------------------
        # deal with directory filters (reference observation directory and
        # obs_dir filter)
        # ------------------------------------------------------------------
        # reference observation directory
        # ------------------------------------------------------------------
        if srecipe.reference:
            # get reference observation directory
            obs_dir = params['REF_OBS_DIR']
            # get unique observation directories
            obs_dirs = sdataframe['OBS_DIR'].unique()
            # check if reference observation directory is valid (in table)
            if obs_dir not in obs_dirs:
                wargs = [obs_dir]
                # warning: Master nightname = ‘{0}’ invalid. Skipping.
                WLOG(params, 'warning', textentry('10-503-00004', args=wargs),
                     sublevel=8)
                # get response for how to continue (skip or exit)
                response = prompt(params)
                if response:
                    continue
                else:
                    # error: User chose to exit
                    WLOG(params, 'error', textentry('09-502-00001'),
                         raise_exception=False)
                    raise SystemExit()
            # get dataframe mask
            dmask = sdataframe['OBS_DIR'] == obs_dir
            # cut down the dataframe
            sdataframe = sdataframe[dmask]

        # ------------------------------------------------------------------
        # deal with setting 1 night
        # ------------------------------------------------------------------
        elif not drs_text.null_text(params['RUN_OBS_DIR'], ['', 'All', 'None']):
            # get observation directory
            obs_dir = params['RUN_OBS_DIR']
            # get dataframe mask
            dmask = sdataframe['OBS_DIR'] == obs_dir
            # cut down the dataframe
            sdataframe = sdataframe[dmask]
        else:
            obs_dir = 'all'
        # ------------------------------------------------------------------
        # get length of database at this point
        idb_len = len(sdataframe)
        # deal with empty database (after conditions)
        if idb_len == 0:
            wargs = [obs_dir]
            # warning: No files with nightname = {0}. Skipping.
            WLOG(params, 'warning', textentry('10-503-00003', args=wargs),
                 sublevel=8)
            # get response for how to continue (skip or exit)
            response = prompt(params)
            if response:
                continue
            else:
                # error: User chose to exit
                WLOG(params, 'error', textentry('09-502-00001'),
                     raise_exception=False)
                raise SystemExit()
        # ------------------------------------------------------------------
        # deal with filters defined in recipe
        # ------------------------------------------------------------------
        filters = _get_filters(params, srecipe)
        # get fiber filter
        allowedfibers = srecipe.allowedfibers
        # ------------------------------------------------------------------
        # get runs for this recipe
        # ------------------------------------------------------------------
        sruns = generate_runs(params, srecipe, sdataframe,
                              filters=filters, allowedfibers=allowedfibers)
        # ------------------------------------------------------------------
        # print how many runs we are adding
        # ------------------------------------------------------------------
        # Get the number of runs we are adding
        n_runs = len(sruns)
        # Log message: Added {0} runs
        WLOG(params, '', textentry('40-503-00042', args=[len(sruns)]))
        if not verify:
            # log: Added {0} runs
            WLOG(params, '', textentry('40-503-00042', args=[n_runs]))
        # store for verification
        vdicts['counts'][runname] = n_runs
        # ------------------------------------------------------------------
        # deal with trigger and no runs left to do
        # ------------------------------------------------------------------
        # if we are in trigger mode we need to stop when we have no
        #   sruns for recipe
        if 'TRIGGER_RUN' in params:
            trigger_cond = drs_text.true_text(params['TRIGGER_RUN'])
            # test whether we need to stop here
            if trigger_cond and len(sruns) == 0:
                # display message that we stopped here as no files were found
                wargs = [srecipe.name]
                # log: Trigger mode: Not enough files to continue. Stopping at
                #     recipe = {0}
                WLOG(params, 'info', textentry('40-503-00028', args=wargs))
                # stop processing recipes
                break
        # ------------------------------------------------------------------
        # append runs to output list
        # ------------------------------------------------------------------
        # append runs to new runs list
        for srun in sruns:
            newruns.append([srun, srecipe])
    # -------------------------------------------------------------------------
    # return all new runs
    return newruns, vdicts


def generate_runs(params: ParamDict, recipe: DrsRecipe,
                  sdataframe: pd.DataFrame,
                  filters: Union[Dict[str, Any], None] = None,
                  allowedfibers: Union[List[str], str, None] = None
                  ) -> List[str]:
    """
    Generate a list of run strings from a table of raw files given a set of
    filters for this DrsRecipe (i.e. use args/keywords from recipe
    definition)

    :param params: ParamDict, the parameter dictionary of constants
    :param recipe: DrsRecipe instance, the recipe this run is associated with
    :param sdataframe: Pandas Dataframe: the database table (cut down)
    :param filters: None or dict - dictionary of filters where keys are
                    KW_XXX names (in params) and values are the values to
                    test in the header(s)
    :param allowedfibers: list of strings, the list if fibers that are
                          allowed for this generation

    :return: list of strings, the runs (as if recipes run from the command
             line
    """
    # set function name
    # _ = display_func('generate_runs', __NAME__)
    # need to find files in index database that match each argument
    #    filedict is a dictionary of arguments each for
    #    each drsfile (if filelogic=exclusive)
    #       i.e. filedict[argname][drsfile]
    #    else all drsfiles go to 'all'
    #       i.e. filedict[argname]['all']
    argdict = find_run_files(params, recipe, sdataframe, recipe.args,
                             filters=filters, allowedfibers=allowedfibers)
    # same for keyword args but this time we need to check only if
    #   keyword is required, else skip (don't add optionals)
    kwargdict = find_run_files(params, recipe, sdataframe,
                               recipe.kwargs, filters=filters,
                               allowedfibers=allowedfibers,
                               check_required=True)
    # now we have the file lists we need to group files and match where
    #   there are more than one argument, we then add in the other
    #   arguments and construct the runs
    runargs = group_run_files2(params, recipe, argdict, kwargdict)
    # now we have to check whether we have the minimum number of files
    #   per run (only done if TRIGGER_RUN = True and recipe.set_min_nfiles used)
    runargs = check_minimum_number(params, recipe, runargs)
    # now we have the runargs we can convert to a runlist
    runlist = convert_to_command(recipe, runargs)
    # clear printer
    Printer(None, None, '')
    # return the runlist
    return runlist


def update_run_table(sequence: Any, runtable: Dict[Any, str],
                     newruns: List[Tuple[str, Any]],
                     rlist: Optional[Dict[Any, Any]] = None
                     ) -> Tuple[OrderedDict, OrderedDict]:
    """Replace a sequence row with generated runs and aligned recipe entries.

    :param sequence: Sequence identifier and the run-table name to replace.
    :param runtable: Existing indexed run strings.
    :param newruns: Generated command and recipe pairs for insertion.
    :param rlist: Optional recipe mapping aligned with the existing run table.
    :return: Updated run strings and their recipe mapping.
    """
    # define output runtable
    outruntable = OrderedDict()
    recipe_list = OrderedDict()
    # new id number
    idnumber = 0
    # loop around runtable until we get to sequence
    for idkey in runtable:
        # if we have not found the id key
        if runtable[idkey].upper() != sequence[0]:
            # add run table row to out run table
            outruntable[idnumber] = runtable[idkey]
            if rlist is None:
                recipe_list[idnumber] = None
            else:
                recipe_list[idnumber] = rlist[idkey]
            # update id number
            idnumber += 1
        # else we have found where we need to insert rows
        else:
            for newrun in newruns:
                # add run table row to out run table
                outruntable[idnumber] = newrun[0]
                recipe_list[idnumber] = newrun[1]
                # update id number
                idnumber += 1
    # return out run table
    return outruntable, recipe_list


def prompt(params: ParamDict, message: Optional[str] = None) -> int:
    """Ask for a yes/no response, returning zero in non-interactive mode.

    :param params: APERO parameters used to report the prompt status.
    :param message: Optional text-entry key for the prompt message.
    :return: One for yes and zero for no or a non-interactive session.
    """

    # deal with no message - use deafult message
    if message is None:
        # text: Continue? [Y]es or [N]o:
        msg = textentry('40-503-00022')
    else:
        msg = textentry(message)
    # if in non-interactive mode then return True
    if not sys.stdin.isatty():
        wargs = [msg]
        # warning: Non-interactive mode - cannot ask "{0}" \n \n Exiting (see
        #     warning above)
        WLOG(params, 'warning', textentry('10-502-00005', args=wargs),
             sublevel=8)
        return 0
    # prompt the user for response
    uinput = input(msg)
    # get the True/False responses
    # text: Y
    true = textentry('40-503-00023')
    # text: N
    false = textentry('40-503-00024')

    if true.upper() in uinput.upper():
        return 1
    elif false.upper() in uinput.upper():
        return 0
    else:
        return 1


def conditional_list(strlist: List[str], key: str, logic: str,
                     condition: Optional[str] = None) -> str:
    """
    Add a condition list to a condition (or create a condition if condition
    is not given)

    :param strlist: List of strings, the items to add
    :param key: str, the column name to check against
    :param logic: str, eitehr 'include' or 'exclude'
    :param condition: str or None, if set a previous condition to add to

    :return: str, the updated (or new) condition
    """
    # ---------------------------------------------------------------------
    # deal with no starting condition
    if condition is None:
        condition = ''
        add = ''
    else:
        add = ' AND '
    # ---------------------------------------------------------------------
    # deal with include logic
    if logic == 'include':
        # define a subcondition
        subconditions = []
        # loop around white listed nights and set them to False
        for item in strlist:
            # add subcondition
            subcondition = '{0}="{1}"'.format(key, item)
            subconditions.append(subcondition)
        # add to conditions
        condition += add + '({0})'.format(' OR '.join(subconditions))
    # ---------------------------------------------------------------------
    # else we have exclude logic
    else:
        # define a subcondition
        subconditions = []
        # loop around white listed nights and set them to False
        for item in strlist:
            # add subcondition
            subcondition = '{0}!="{1}"'.format(key, item)
            subconditions.append(subcondition)
        # add to conditions
        condition += add + '({0})'.format(' AND '.join(subconditions))
    # ---------------------------------------------------------------------
    return condition


def gen_global_condition(params: ParamDict, findexdbm: FileIndexDatabase,
                         log: bool = True
                         ) -> Tuple[str, List[str]]:
    """
    Generate the global conditions (based on run.ini) that will affect the
    sql conditions on all recipes i.e.:
    - filtering engineering nights
    - filtering rejected nights
    - filtering accepted nights
    - filtering pi names
    - filtering rejected odometer codes

    :param params: ParamDict, the parameter dictionary of constants
    :param findexdbm: IndexDatabase instance, the index database instance
    :param log: bool, whether to log progress

    :return: str, the sql global condition to apply to all recipes
    """
    # set up an sql condition that will get more complex as we go down
    raw_condition = 'BLOCK_KIND="raw"'
    # start condition off with the raw condition
    condition = str(raw_condition)
    # set up a list of obsdirs to keep (Empty = keep all)
    list_of_obsdirs = []
    # ------------------------------------------------------------------
    # filer out engineering directories
    # ------------------------------------------------------------------
    if not params['USE_ENGINEERING']:
        # log that we are checking engineering nights
        if log:
            # log: Calculating which nights have no object files
            WLOG(params, '', textentry('40-503-00035'))
        # get sub condition for engineering nights
        subcondition = _remove_engineering(params, findexdbm, condition)
        # add to conditions
        condition += subcondition
        # get length of database at this point
        idb_len = findexdbm.database.count(condition=condition)
        # deal with empty database (after conditions)
        if idb_len == 0:
            # warning: No files after removing engineering data. Skipping.
            WLOG(params, 'warning', textentry('10-503-00016'), sublevel=8)
            # get response for how to continue (skip or exit)
            response = prompt(params)
            if response:
                pass
            else:
                # error: User chose to exit
                WLOG(params, 'error', textentry('09-502-00001'),
                     raise_exception=False)
                raise SystemExit()
    # ------------------------------------------------------------------
    # deal with black lists
    # ------------------------------------------------------------------
    # black list
    if not drs_text.null_text(params['EXCLUDE_OBS_DIRS'], ['', 'All', 'None']):
        # get black list from params
        exclude_obs_dirs = params['EXCLUDE_OBS_DIRS']
        # add excluded obs dirs to condition
        condition = conditional_list(exclude_obs_dirs, 'OBS_DIR', 'exclude',
                                     condition)
        # log blacklist
        if log:
            wargs = [' ,'.join(exclude_obs_dirs)]
            # log: Black listing directories: {0}
            WLOG(params, '', textentry('40-503-00026', args=wargs))
        # get length of database at this point
        idb_len = findexdbm.database.count(condition=condition)
        # deal with empty database (after conditions)
        if idb_len == 0:
            # warning: No files after blacklisting. Skipping.
            WLOG(params, 'warning', textentry('10-503-00006'), sublevel=8)
            # get response for how to continue (skip or exit)
            response = prompt(params)
            if response:
                pass
            else:
                # error: User chose to exit
                WLOG(params, 'error', textentry('09-502-00001'),
                     raise_exception=False)
                raise SystemExit()
    # ------------------------------------------------------------------
    # deal with white list
    # ------------------------------------------------------------------
    if not drs_text.null_text(params['INCLUDE_OBS_DIRS'], ['', 'All', 'None']):
        # get white list from params
        include_obs_dirs = params['INCLUDE_OBS_DIRS']
        # add to the list of observation directories to keep
        list_of_obsdirs += include_obs_dirs
        # add included obs dirs to condition
        condition = conditional_list(include_obs_dirs, 'OBS_DIR', 'include',
                                     condition)
        # log whitelist
        if log:
            wargs = [', '.join(include_obs_dirs)]
            # log: White listing directories: {0}
            WLOG(params, '', textentry('40-503-00027', args=wargs))
        # get length of database at this point
        idb_len = findexdbm.database.count(condition=condition)
        # deal with empty database (after conditions)
        if idb_len == 0:
            # warning: No files after whitelisting. Skipping.
            WLOG(params, 'warning', textentry('10-503-00007'), sublevel=8)
            # get response for how to continue (skip or exit)
            response = prompt(params)
            if response:
                pass
            else:
                # error: User chose to exit
                WLOG(params, 'error', textentry('09-502-00001'),
                     raise_exception=False)
                raise SystemExit()
    # ------------------------------------------------------------------
    # deal with pi name filter
    # ------------------------------------------------------------------
    if not drs_text.null_text(params['PI_NAMES'], ['', 'All', 'None']):
        # get pi name list from params
        pi_names = params['PI_NAMES']
        # add included pi_names to condition
        condition = conditional_list(pi_names, 'KW_PI_NAME', 'include',
                                     condition)
        # log pi name
        if log:
            wargs = [' ,'.join(pi_names)]
            # log: PI Names kept: {0}
            WLOG(params, '', textentry('40-503-00029', args=wargs))
        # get length of database at this point
        idb_len = findexdbm.database.count(condition=condition)
        # deal with empty database (after conditions)
        if idb_len == 0:
            # warning: No files after pi name filter. Skipping.
            WLOG(params, 'warning', textentry('10-503-00015'), sublevel=8)
            # get response for how to continue (skip or exit)
            response = prompt(params)
            if response:
                pass
            else:
                # error: User chose to exit
                WLOG(params, 'error', textentry('09-502-00001'),
                     raise_exception=False)
                raise SystemExit()
    # ------------------------------------------------------------------
    # Deal with reject list
    # ------------------------------------------------------------------
    # # only continue if we have odocodes to reject
    # if len(reject_list) > 0:
    #     # get reject criteria
    #     reject_criteria = params['TOOLS.REPROCESS.REJECT_SQL']
    #
    #     if not drs_text.null_text(reject_criteria, ['None', '', 'Null']):
    #         # log progress
    #         if log:
    #             WLOG(params, '', textentry('40-503-00036'))
    #         # store sub-conditions
    #         subs = []
    #         # add to global conditions
    #         for identifier in reject_list:
    #             # remove path
    #             _identifier = os.path.basename(identifier)
    #             # remove .fits
    #             if _identifier.endswith('.fits'):
    #                 _identifier = _identifier[:-4]
    #             # get fkwargs
    #             fkwargs = dict(identifier=_identifier)
    #             # build sub-condition
    #             subs += [reject_criteria.format(**fkwargs)]
    #         # generate full subcondition
    #         subcondition = ' OR '.join(subs)
    #         # add to global condition (in reverse - we don't want these)
    #         condition += ' AND NOT ({0})'.format(subcondition)
    # ------------------------------------------------------------------
    # deal with RUN_OBS_DIR being set
    if not drs_text.null_text(params['RUN_OBS_DIR'], ['', 'All', 'None']):
        list_of_obsdirs += [params['RUN_OBS_DIR']]
    # ------------------------------------------------------------------
    # deal with empty list of observation directories (set to all obsdirs)
    if len(list_of_obsdirs) == 0:
        list_of_obsdirs = findexdbm.database.unique('OBS_DIR',
                                                    condition=raw_condition)
    # ------------------------------------------------------------------
    # deal with filename (limit condition to a single filename prefix)
    input_filename = params['INPUTS'].get('FILENAME', None)
    if not drs_text.null_text(input_filename, ['', 'None', 'Null']):
        # remove extension if it exists
        if input_filename.endswith('.fits'):
            input_filename = input_filename[:-5]
        # add to condition
        condition += ' AND FILENAME LIKE "{0}%"'.format(input_filename)
    # ------------------------------------------------------------------
    # Return global condition
    # ------------------------------------------------------------------
    # return the condition
    return condition, list_of_obsdirs


# =============================================================================
# Define multiprocessing of "recipe processing" functions
#
#  Normally this consists of:
#      - a linear function
#      - a multiprocessing using "process" function
#      - a multiprocessing using "pool" function
#      - a multiprocessing using "pathos" function
# =============================================================================
def progress_label(run_item: Run) -> str:
    """Name one run of a run list in the progress tree (unique per run).

    :param run_item: Run of a run list.
    :return: 'ID00001 SHORTNAME file1.fits file2.fits' (at most three files
        are named; the rest are counted).
    """
    names = [os.path.basename(arg) for arg in str(run_item.runstring).split()
             if arg.endswith('.fits')]
    if len(names) > 3:
        names = names[:3] + ['+{0}'.format(len(names) - 3)]
    return ' '.join(['ID{0:05d}'.format(run_item.priority),
                     str(run_item.shortname)] + names)


def _linear_process(params: ParamDict, runlist: List[Run],
                    number: int = 0, cores: int = 1, event: Any = None,
                    group: Any = None, return_dict: Any = None,
                    stop_at_exception: bool = False,
                    test_run: bool = False, groupnum: int = -1,
                    groupname: str = 'None') -> Dict[Any, Any]:
    """Execute a run group serially and collect results by run priority.

    :param params: APERO parameters used by the recipes and logger.
    :param runlist: Runs assigned to this worker.
    :param number: Worker number recorded in each run result.
    :param cores: Total worker count recorded in each run result.
    :param event: Optional multiprocessing event used to stop workers.
    :param group: Optional group label attached to recipe arguments.
    :param return_dict: Mutable result mapping shared with the caller.
    :param stop_at_exception: Whether recipe errors stop further processing.
    :param test_run: Whether to record simulated rather than executed results.
    :param groupnum: Index of this group in the processing sequence.
    :param groupname: Name associated with this group.
    :return: Per-run result records keyed by priority.
    """
    # deal with empty return_dict
    if return_dict is None:
        return_dict = dict()
    # loop around runlist
    for run_item in runlist:
        # if reference we should always stop at exception
        if run_item.reference:
            stop_at_exception = True
        # ------------------------------------------------------------------
        # get the module
        modulemain = run_item.recipe_main
        # get the kwargs
        kwargs = run_item.kwargs
        # get the priority
        priority = run_item.priority
        # parameters to save
        pp = dict()
        pp['RECIPE'] = str(run_item.recipename)
        pp['OBS_DIR'] = str(run_item.obs_dir)
        pp['ARGS'] = kwargs
        pp['RUNSTRING'] = str(run_item.runstring)
        pp['COREUSED'] = number
        pp['CORETOT'] = cores
        pp['GROUP'] = group
        pp['STATE'] = 'None'
        pp['PNUM'] = priority
        pp['PGROUP'] = groupnum
        pp['PGROUPNAME'] = groupname
        # ------------------------------------------------------------------
        # add drs group to keyword arguments
        pp['ARGS']['DRS.GROUP'] = group
        # ------------------------------------------------------------------
        # log what we are running
        if cores > 1:
            wargs = [priority, number, cores, run_item.runstring]
            wmsg = 'ID{0:05d}|C{1:02d}/{2:02d}| {3}'.format(*wargs)
        else:
            wmsg = 'ID{0:05d}| {1}'.format(priority, run_item.runstring)
        # deal with a test run
        if test_run:
            # log which core is being used
            WLOG(params, 'info', 'T' + wmsg, colour='magenta', wrap=False)
            # add default outputs
            pp['PID'] = None
            pp['ERROR'] = []
            pp['WARNING'] = []
            pp['OUTPUTS'] = dict()
            pp['TIMING'] = None
            pp['TRACEBACK'] = ''
            pp['SUCCESS'] = False
            pp['PASSED'] = False
            pp['STATE'] = 'TEST'
            # flag finished
            finished = True
        # --------------------------------------------------------------
        # deal with an event set -- skip
        # --------------------------------------------------------------
        elif event is not None and event.is_set():
            dargs = [priority]
            # debug: LINEAR PROCESS: Event set - skipping ID{0:05d}
            WLOG(params, 'debug', textentry('90-502-00002', args=dargs))
            # deal with returns
            pp = dict()
            pp['PID'] = None
            pp['ERROR'] = []
            pp['WARNING'] = []
            pp['OUTPUTS'] = dict()
            pp['TRACEBACK'] = ''
            pp['SUCCESS'] = False
            pp['PASSED'] = False
            pp['STATE'] = 'SKIPPED:EVENT'
            finished = False
        # --------------------------------------------------------------
        # deal with an event set -- skip
        # --------------------------------------------------------------
        else:
            # --------------------------------------------------------------
            # log message
            WLOG(params, 'info', wmsg, colour='magenta', wrap=False)
            # --------------------------------------------------------------
            # do a final test that files exist
            passed = run_item.prerun_test()
            # --------------------------------------------------------------
            # deal with pre run test failing (file(s) not found)
            if not passed:
                # deal with returns
                pp['ERROR'] = []
                pp['WARNING'] = []
                pp['OUTPUTS'] = dict()
                pp['TRACEBACK'] = ''
                pp['TIMING'] = 0
                pp['FINISHED'] = True
                pp['SUCCESS'] = False
                pp['PID'] = None
                pp['PASSED'] = False
                pp['STATE'] = 'SKIPPED:PRERUN'
                return_dict[priority] = pp
                # deal with a reference not passing
                #   we cannot idely skip reference files
                if not run_item.reference:
                    continue
            # --------------------------------------------------------------
            # record the run as one step of the progress tree (the recipe's
            #    own steps go inside it)
            item_depth = None
            if progress.active():
                item_depth = len(progress.current_path())
                progress.start_child(progress_label(run_item))
                drs_startup.PROGRESS_RUN_ITEM = True
            # start time
            starttime = time.time()
            # try to run the main function
            # noinspection PyBroadException
            try:
                # ----------------------------------------------------------
                # run main function of module
                ll_item = modulemain(**kwargs)
                # ----------------------------------------------------------
                # close all plotting
                # plotter = plotting.Plotter(params, recipe)
                # plotter.closeall()
                close_all_plots()
                # keep only some parameters
                llparams = ll_item['params']
                llrecipe = ll_item['recipe']
                pp['PID'] = deepcopy(llparams.get('PID', 'None'))
                pp['ERROR'] = deepcopy(llparams.get('LOGGER_ERROR', []))
                pp['WARNING'] = deepcopy(llparams.get('LOGGER_WARNING', []))
                pp['OUTPUTS'] = deepcopy(llrecipe.output_files)
                pp['TRACEBACK'] = []
                pp['SUCCESS'] = bool(ll_item.get('success', False))
                pp['PASSED'] = bool(ll_item.get('passed', False))
                pp['STATE'] = 'RETURN'
                # delete ll_item
                del llparams
                del ll_item
                # flag finished
                finished = pp['SUCCESS']
            # --------------------------------------------------------------
            # Manage debug exit interrupt errors
            except drs_exceptions.DebugExit as _:
                # deal with returns
                pp['PID'] = None
                pp['ERROR'] = []
                pp['WARNING'] = []
                pp['OUTPUTS'] = dict()
                pp['TRACEBACK'] = ''
                pp['SUCCESS'] = False
                pp['PASSED'] = False
                pp['STATE'] = 'EXCEPTION:DEBUG'
                # flag not finished
                finished = False
                # deal with setting event (if it is defined -- only defined
                #    for parallel sessions)
                if event is not None:
                    event.set()
            # --------------------------------------------------------------
            # Manage Keyboard interrupt errors
            except KeyboardInterrupt:
                # deal with returns
                pp['PID'] = None
                pp['ERROR'] = []
                pp['WARNING'] = []
                pp['OUTPUTS'] = dict()
                pp['TRACEBACK'] = ''
                pp['SUCCESS'] = False
                pp['PASSED'] = False
                pp['STATE'] = 'EXCEPTION:KeyboardInterrupt'
                # flag not finished
                finished = False
                # deal with setting event (if it is defined -- only defined
                #    for parallel sessions)
                if event is not None:
                    event.set()
            # --------------------------------------------------------------
            # Manage expected errors
            except drs_exceptions.LogExit as e:
                # text: Expected error occurred in run '{0}'
                emsgs = [textentry('00-503-00005', args=[priority])]
                for emsg in e.errormessage.split('\n'):
                    emsgs.append('\n' + emsg)
                WLOG(params, 'warning', emsgs, sublevel=8)
                pp['PID'] = None
                pp['ERROR'] = emsgs
                pp['WARNING'] = []
                pp['OUTPUTS'] = dict()
                pp['SUCCESS'] = False
                pp['PASSED'] = False
                pp['STATE'] = 'EXCEPTION:LogExit'
                # expected error does not need traceback
                pp['TRACEBACK'] = []
                # flag not finished
                finished = False
            # --------------------------------------------------------------
            # Manage unexpected errors
            except Exception as e:
                # noinspection PyBroadException
                try:
                    import traceback
                    string_traceback = traceback.format_exc()
                except Exception as _:
                    string_traceback = ''
                # text: Unexpected error occurred in run '{0}'
                emsgs = [textentry('00-503-00004', args=[priority])]
                for emsg in str(e).split('\n'):
                    emsgs.append('\n' + emsg)
                WLOG(params, 'warning', emsgs, sublevel=8)
                pp['PID'] = None
                pp['ERROR'] = emsgs
                pp['WARNING'] = []
                pp['OUTPUTS'] = dict()
                pp['SUCCESS'] = False
                pp['TRACEBACK'] = str(string_traceback)
                pp['PASSED'] = False
                pp['STATE'] = 'EXCEPTION:UNEXPECTED'
                # flag not finished
                finished = False
            # --------------------------------------------------------------
            # Manage unexpected errors
            except SystemExit as e:
                # noinspection PyBroadException
                try:
                    import traceback
                    string_traceback = traceback.format_exc()
                except Exception as _:
                    string_traceback = ''
                # text: System exit occurred in run '{0}'
                emsgs = [textentry('00-503-00015', args=[priority])]
                for emsg in str(e).split('\n'):
                    emsgs.append('\n' + emsg)
                WLOG(params, 'warning', emsgs, sublevel=8)
                pp['PID'] = None
                pp['ERROR'] = emsgs
                pp['WARNING'] = []
                pp['OUTPUTS'] = dict()
                pp['TRACEBACK'] = str(string_traceback)
                pp['SUCCESS'] = False
                pp['PASSED'] = False
                pp['STATE'] = 'EXCEPTION:SystemExit'
                # flag not finished
                finished = False
            # --------------------------------------------------------------
            # end time
            endtime = time.time()
            # add timing to pp
            pp['TIMING'] = endtime - starttime
            # close the run's progress step
            if item_depth is not None:
                drs_startup.PROGRESS_RUN_ITEM = False
                error = None
                if not finished and pp['ERROR']:
                    error = ' '.join(str(item).strip()
                                     for item in pp['ERROR'])
                while len(progress.current_path()) > item_depth:
                    progress.end(status='complete' if finished else 'failed',
                                 error=error)
        # ------------------------------------------------------------------
        # set finished flag
        pp['FINISHED'] = finished
        # ------------------------------------------------------------------
        # if STOP_AT_EXCEPTION and not finished stop here
        if stop_at_exception and not finished:
            if event is not None:
                wargs = [run_item.recipename]
                # debug: Stop at Exception triggered for recipe: {0}
                WLOG(params, 'debug', textentry('90-503-00008', args=wargs),
                     sublevel=6)
                event.set()
        # ------------------------------------------------------------------
        # append to return dict
        return_dict[priority] = pp
        # Make successful or failed recipe rows visible to the next dependent
        # recipe in a serial processing sequence.
        if not test_run:
            drs_database.db_push(params, groupname=group)
    # return the output array
    return return_dict


def _multi_process_process(params: ParamDict, shortname: str,
                           runlist: List[Run], cores: int,
                           groupname: Optional[str] = None) -> Dict[Any, Any]:
    """Execute recipe groups with individual multiprocessing processes.

    :param params: APERO parameters used by workers and the logger.
    :param shortname: Name used to open the recipe index database.
    :param runlist: Runs to distribute across processes.
    :param cores: Maximum number of worker processes.
    :param groupname: Optional group label recorded for each run.
    :return: Per-run result records keyed by priority.
    """
    # first try to group tasks
    grouplist, groupnames = _group_tasks1(runlist, cores)
    # import multiprocessing
    from multiprocessing import Process, Manager, Event
    # start process manager
    manager = Manager()
    event = Event()
    return_dict = manager.dict()
        # get parameters required for linear process
    stop_at_exception = params['STOP_AT_EXCEPTION']
    test_run = params['TEST_RUN']
    # loop around groups
    #   - each group is a unique recipe
    for g_it, group in enumerate(grouplist):
        # process storage
        jobs = []
        # log progress
        _group_progress(params, g_it, grouplist, groupnames[g_it])
        # skip groups if event is set
        if event.is_set():
            # Log warnings: Skipping group
            WLOG(params, 'warning', textentry('10-503-00017'), sublevel=6)
            continue
        # loop around sub groups
        #    - each sub group is a set of runs of the same recipe
        #    - there are "number of cores" number of these subgroups
        for r_it, runlist_group in enumerate(group):
            # get args
            args = (params, runlist_group, r_it + 1,
                    cores, event, groupname, return_dict,
                    stop_at_exception, test_run, g_it, groupnames[g_it])
            # get parallel process
            process = Process(target=_linear_process, args=args)
            process.start()
            jobs.append(process)
        # do not continue until finished
        for pit, proc in enumerate(jobs):
            # debug log: MULTIPROCESS - joining job {0}
            WLOG(params, 'debug', textentry('90-503-00021', args=[pit]))
            proc.join()
        # -----------------------------------------------------------------
        # push all pending db files to the database (after group is
        # finished) group recipes are assumed independent of each other
        # - so we can do this after only
        # this is really important as we have disabled updating for parallel
        #  runs to make it more efficient
        # -----------------------------------------------------------------
        # do not update if we are running a test
        if not params['TEST_RUN']:
            # -----------------------------------------------------------------
            # We should update the database here
            drs_database.db_push(params)
    # return return_dict
    return dict(return_dict)


def _multi_process_pool(params: ParamDict, shortname: str,
                        runlist: List[Run], cores: int,
                        groupname: Optional[str] = None) -> Dict[Any, Any]:
    """Execute recipe groups using a multiprocessing pool.

    :param params: APERO parameters used by workers and the logger.
    :param shortname: Name used to open the recipe index database.
    :param runlist: Runs to distribute across pool workers.
    :param cores: Maximum number of pool workers.
    :param groupname: Optional group label recorded for each run.
    :return: Per-run result records keyed by priority.
    """
    # first try to group tasks (now just by recipe)
    grouplist, groupnames = _group_tasks2(runlist)
    # deal with Pool specific imports
    from multiprocessing import Manager
    from multiprocessing import get_context
    from multiprocessing import set_start_method
    from functools import partial
    try:
        set_start_method("spawn")
    except RuntimeError:
        pass
    # start process manager
    manager = Manager()
    event = manager.Event()
    return_dict = dict()
    # get parameters required for linear process
    stop_at_exception = params['STOP_AT_EXCEPTION']
    test_run = params['TEST_RUN']
    # loop around groups
    #   - each group is a unique recipe
    for g_it, groupnum in enumerate(grouplist):
        # get this groups values
        group = grouplist[groupnum]
        # log progress
        _group_progress(params, g_it, grouplist, groupnames[groupnum])
        # skip groups if event is set
        if event is not None and event.is_set():
            # log that we are skipping group
            WLOG(params, 'warning', textentry('10-000-00001'), sublevel=6)
            continue
        # create partial function with fixed common arguments
        process_func = partial(_linear_process,
                              params=params,
                              cores=cores,
                              event=event,
                              group=group,
                              return_dict=None,
                              stop_at_exception=stop_at_exception,
                              test_run=test_run,
                              groupnum=g_it,
                              groupname=groupnames[g_it])
        # prepare argument tuples with only variable parameters
        args_list = [(r_it + 1, [group[r_it]]) for r_it in range(len(group))]
        # start parallel jobs with progress tracking
        #   note: workers are reused across recipes in a group. Every recipe
        #   already calls drs_startup.setup() which resets per-recipe state,
        #   so respawning a worker per task (maxtasksperchild=1) was pure
        #   overhead (fresh interpreter + full apero import + pip freeze).
        with get_context('spawn').Pool(cores) as pool:
            results = list(tqdm(
                pool.starmap(process_func, args_list),
                total=len(args_list),
                desc=f'Processing {groupnames[g_it]}'
            ))
        # fudge back into return dictionary
        for result in results:
            if result is not None:
                for key in result:
                    return_dict[key] = result[key]
        # -----------------------------------------------------------------
        # push all pending db files to the database (after group is
        # finished) group recipes are assumed independent of each other
        # - so we can do this after only
        # this is really important as we have disabled updating for parallel
        #  runs to make it more efficient
        # -----------------------------------------------------------------
        # do not update if we are running a test
        if not params['TEST_RUN']:
            # -----------------------------------------------------------------
            # We should update the database here
            drs_database.db_push(params)
    # return return_dict
    return dict(return_dict)


def _multi_process_pathos(params: ParamDict, shortname: str,
                          runlist: List[Run], cores: int,
                          groupname: Optional[str] = None
                          ) -> Dict[Any, Any]:
    """Execute recipe groups with pathos, falling back to a standard pool.

    :param params: APERO parameters used by workers and the logger.
    :param shortname: Name used to open the recipe index database.
    :param runlist: Runs to distribute across workers.
    :param cores: Maximum number of workers.
    :param groupname: Optional group label recorded for each run.
    :return: Per-run result records keyed by priority.
    """
    # first try to group tasks (now just by recipe)
    grouplist, groupnames = _group_tasks2(runlist)
    # set up the dictionary
    return_dict = dict()
    # get parameters required for linear process
    stop_at_exception = params['STOP_AT_EXCEPTION']
    test_run = params['TEST_RUN']
    # deal with Pool specific imports
    try:
        from pathos.multiprocessing import ProcessPool
        from functools import partial
        # loop around groups
        #   - each group is a unique recipe
        for g_it, groupnum in enumerate(grouplist):
            # get this groups values
            group = grouplist[groupnum]
            # log progress
            _group_progress(params, g_it, grouplist, groupnames[groupnum])
            # create partial function with fixed common arguments
            process_func = partial(_linear_process,
                                  params=params,
                                  cores=cores,
                                  event=None,
                                  group=group,
                                  return_dict=None,
                                  stop_at_exception=stop_at_exception,
                                  test_run=test_run,
                                  groupnum=g_it,
                                  groupname=groupnames[g_it])
            # prepare argument tuples with only variable parameters
            args_list = [(r_it + 1, [group[r_it]]) for r_it in range(len(group))]
            # start parallel jobs with progress tracking
            with ProcessPool(cores) as pool:
                results = list(tqdm(
                    pool.starmap(process_func, args_list),
                    total=len(args_list),
                    desc=f'Processing {groupnames[g_it]}'
                ))
            # fudge back into return dictionary
            for result in results:
                if result is not None:
                    for key in result:
                        return_dict[key] = result[key]
            # -----------------------------------------------------------------
            # push all pending db files to the database (after group is
            # finished) group recipes are assumed independent of each other
            # - so we can do this after only
            # this is really important as we have disabled updating for parallel
            #  runs to make it more efficient
            # -----------------------------------------------------------------
            # do not update if we are running a test
            if not params['TEST_RUN']:
                # -------------------------------------------------------------
                # We should update the database here
                drs_database.db_push(params)
        # return return_dict
        return dict(return_dict)
    except ImportError:
        # fallback to pool mode if pathos not available
        return _multi_process_pool(params, shortname, runlist, cores, groupname)


# =============================================================================
# Define multiprocessing of "id generation" functions
#
#  Normally this consists of:
#      - a linear function
#      - a multiprocessing using "process" function
#      - a multiprocessing using "pool" function
#      - a multiprocessing using "pathos" function
# =============================================================================
def _load_validation_context(
        params: ParamDict,
        indexdb: Optional[FileIndexDatabase] = None
        ) -> Tuple[FileIndexDatabase, Any]:
    """Load the database and recipe module once for a validation worker.

    :param params: Processing parameters for this worker.
    :param indexdb: Existing loaded index database, when available.
    :return: Loaded index database and instrument recipe module.
    """
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    recipemod = pconst.RECIPEMOD()
    if indexdb is None:
        indexdb = drs_database.FileIndexDatabase(params, 'PROC')
        indexdb.load_db()
    return indexdb, recipemod


def _linear_generate_id(params: ParamDict, it: int, run_key: str,
                        run_item: str, runlist: List[str], keylist: List[int],
                        input_recipe: DrsRecipe, skiptable: Table,
                        skip_storage: dict, cores: int = 1,
                        runfile: str = None, debug: bool = False,
                        return_run: bool = False,
                        indexdb: Optional[FileIndexDatabase] = None,
                        recipemod: Any = None) -> Optional[Run]:
    """
    Linear run of a single validation step

    :param params: Processing parameters.
    :param it: Position of this run in the run list.
    :param run_key: Prefix used to construct the run ID.
    :param run_item: Command string for this run.
    :param runlist: Complete ordered command list.
    :param keylist: Ordered run priorities.
    :param input_recipe: Recipe definition for this run.
    :param skiptable: Prior-run history, or None when unavailable.
    :param skip_storage: Worker-local cache of skip comparisons.
    :param cores: Selected validation worker count.
    :param runfile: Optional parent run-file path.
    :param debug: Debug level forwarded to the command.
    :param return_run: Return the validated run instead of pickling it.
    :param indexdb: Loaded worker-local index database, if available.
    :param recipemod: Worker-local recipe module, if available.
    :return: Validated run when requested, otherwise None.
    """
    if indexdb is None or recipemod is None:
        indexdb, recipemod = _load_validation_context(params, indexdb)
    # get runid
    runid = '{0}{1:05d}'.format(run_key, keylist[it])
    # deal with no return dict
    return_dict = dict()
    # log process: validating run
    wargs = [runid, it + 1, len(runlist)]
    log_progress = it == 0 or (it + 1) % 1000 == 0
    log_progress = log_progress or it + 1 == len(runlist)
    # print out is too heavy for multiprocessing
    if cores == 1 and log_progress:
        WLOG(params, '', params['LOG.HEADER'])
        # log: Validating run {0} ({1} of {2})
        WLOG(params, '', textentry('40-503-00004', args=wargs))
        WLOG(params, '', params['LOG.HEADER'])
        # log: {0}
        WLOG(params, '', textentry('40-503-00013', args=[run_item]))
    # create run object
    run_object = Run(params, indexdb, run_item, mod=recipemod,
                     priority=keylist[it], inrecipe=input_recipe)
    # deal with input recipe
    if input_recipe is None:
        input_recipe = run_object.recipe
    # deal with skip
    skip, reason = skip_run_object(params, run_object, skiptable,
                                   skip_storage, input_recipe)
    # some recipes should not be skipped even if they meet skip criteria
    if input_recipe.never_skip:
        skip = False
        margs = [runid, run_object.runstring]
        # warning: Run {0} not skipped as recipe set to never skip [{1}]
        WLOG(params, 'warning', textentry('10-502-00013', args=margs))
    # deal with RECAL_TEMPLATES = True (don't skip if template required)
    if skip:
        # run condition is based on 1. template flagged as required
        # 2. that user has flagged to recalculate template if it exists
        run_cond = run_object.recipe.template_required
        run_cond = run_cond and params['RECAL_TEMPLATE_IF_EXISTS']
        # warn user that we wont skip target
        if run_cond:
            skip = False
            margs = [runid, run_object.runstring]
            # log: Run {0} not skipped as RECAL_TEMPLATE_IF_EXISTS=True [{1}]
            WLOG(params, '', textentry('40-502-00048', args=margs))
    # ---------------------------------------------------------------------
    # deal with passing debug
    if params['GLOBAL.DEBUG'] > 0:
        dargs = [run_object.runstring, debug]
        run_object.runstring = '{0} --debug={1}'.format(*dargs)
    # ---------------------------------------------------------------------
    # deal with passing reference argument
    if input_recipe.reference:
        dargs = [run_object.runstring, 'True']
        run_object.runstring = '{0} --ref={1}'.format(*dargs)
    # ---------------------------------------------------------------------
    # add run file to argument
    if not drs_text.null_text(runfile):
        dargs = [run_object.runstring, runfile]
        run_object.runstring = '{0} --crunfile={1}'.format(*dargs)
    # ---------------------------------------------------------------------
    # update run object (runstring should only be updated once here
    #    otherwise we add arguments multiple times)
    run_object.update(update_runstring=True)
    # append to list
    if not skip:
        # log that we have validated run
        if cores == 1 and log_progress:
            wargs = [runid]
            # log: run {0} validated
            WLOG(params, '', textentry('40-503-00005', args=wargs))
        elif log_progress:
            margs = [runid, run_object.runstring]
            # log: Run {0} validated [{1}]
            WLOG(params, '', textentry('40-502-00049', args=margs))
        # add to pickle files
        if not return_run:
            prefix = 'RunObject_{0}'.format(params['PID'])
            drs_pickle.make_pickle(params, run_object, prefix=prefix,
                                   suffix=it, log=True)
        else:
            return run_object
    # else log that we are skipping
    else:
        # log that we have skipped run
        wargs = [runid, reason]
        if cores == 1:
            # log: Skipped run {0} \n {1}
            WLOG(params, '', textentry('40-503-00006', args=wargs),
                 colour='yellow')
        else:
            margs = [runid, run_object.runstring, reason]
            # log: Run {0} skipped [{1}] {2}
            WLOG(params, '', textentry('40-502-00050', args=margs),
                 colour='yellow')


def _multi_generate_id(params: ParamDict, subgroup: np.ndarray,
                       run_key: str, runlist: List[str], keylist: List[int],
                       inrecipelist: List[DrsRecipe], skiptable: Table,
                       cores: int) -> None:
    """

    :param params: ParamDict, parameter dictionary of constants
    :param subgroup: numpy array, contains a list of id keys, these ids must
                      be in keylist and correspond to the validations to be
                      done on a single core, the length of groupkeys should be
                      the number of cores given
    :param run_key: str, the run key prefix i.e. {run_key}{key}
                e.g. we get ID000001
    :param runlist: list of str, the runstring for each id (length must match
                    keylist)
    :param keylist: list of int, the full list of ids (same length as runlist)
    :param inrecipelist: list of DrsRecipe, one DrsRecipe class instance for
                         each id in keylist
    :param skiptable: astropy.Table, a table of recipes + cleaned runstrings,
                      if recipe + runstring in this list we skip it.
    :param cores: int, the number of cores to use

    :return: None. Validated runs are saved by the worker.
    """
    if len(subgroup) == 0:
        return
    indexdb, recipemod = _load_validation_context(params)
    # get debug mode
    debug = params['GLOBAL.DEBUG']
    # get run file (if its given)
    if 'RUNFILE' in params['INPUTS']:
        runfile = params['INPUTS']['RUNFILE']
    else:
        runfile = None
    # set up a skip storage (so we don't redo things we don't have to many
    #  times)
    skip_storage = dict()
    # loop around keys
    for it in subgroup:
        # generate results for this iteration
        _linear_generate_id(params=params, it=it, run_key=run_key,
                            run_item=runlist[it], runlist=runlist,
                            keylist=keylist, input_recipe=inrecipelist[it],
                            skiptable=skiptable, skip_storage=skip_storage,
                            cores=cores, runfile=runfile, debug=debug,
                            indexdb=indexdb, recipemod=recipemod)


def _multi_process_gen_ids_pathos(params: ParamDict,
                                  groupkeys: List[np.ndarray],
                                  run_key: str, runlist: List[str],
                                  cores: int, keylist: List[int],
                                  inrecipelist: List[DrsRecipe],
                                  skiptable: Table):
    """
    Takes all the groups of run files and validates them using
    pathos.Pool.map

    :param params: ParamDict, parameter dictionary of constants
    :param groupkeys: list of numpy arrays, each np.ndarray contains a list
                      of id keys, these ids must be in keylist and correspond
                      to the validations to be done on a single core, the
                      length of groupkeys should be the number of cores
                      given
    :param run_key: str, the run key prefix i.e. {run_key}{key}
                    e.g. we get ID000001
    :param runlist: list of str, the runstring for each id (length must match
                    keylist)
    :param cores: int, the number of cores to use
    :param keylist: list of int, the full list of ids (same length as runlist)
    :param inrecipelist: list of DrsRecipe, one DrsRecipe class instance for
                         each id in keylist
    :param skiptable: astropy.Table, a table of recipes + cleaned runstrings,
                      if recipe + runstring in this list we skip it.

    :return: Dict, where each key is an id and the value is the DrsRecipe
    """
    try:
        from pathos.multiprocessing import ProcessPool
        from functools import partial
        # create partial function with fixed common arguments
        process_func = partial(_multi_generate_id,
                              params=params, run_key=run_key, runlist=runlist,
                              keylist=keylist, inrecipelist=inrecipelist,
                              skiptable=skiptable, cores=cores)
        # start parallel jobs
        with ProcessPool(cores) as pool:
            pool.map(process_func, groupkeys)
    except ImportError:
        # fallback to pool mode if pathos not available
        return _multi_process_gen_ids_pool(params, groupkeys, run_key, runlist,
                                          cores, keylist, inrecipelist,
                                          skiptable)


def _multi_process_gen_ids_pool(params: ParamDict,
                                groupkeys: List[np.ndarray],
                                run_key: str, runlist: List[str],
                                cores: int, keylist: List[int],
                                inrecipelist: List[DrsRecipe],
                                skiptable: Table):
    """
    Takes all the groups of run files and validates them using
    multiprocessing.Pool.starmap

    :param params: ParamDict, parameter dictionary of constants
    :param groupkeys: list of numpy arrays, each np.ndarray contains a list
                      of id keys, these ids must be in keylist and correspond
                      to the validations to be done on a single core, the
                      length of groupkeys should be the number of cores
                      given
    :param run_key: str, the run key prefix i.e. {run_key}{key}
                    e.g. we get ID000001
    :param runlist: list of str, the runstring for each id (length must match
                    keylist)
    :param cores: int, the number of cores to use
    :param keylist: list of int, the full list of ids (same length as runlist)
    :param inrecipelist: list of DrsRecipe, one DrsRecipe class instance for
                         each id in keylist
    :param skiptable: astropy.Table, a table of recipes + cleaned runstrings,
                      if recipe + runstring in this list we skip it.

    :return: Dict, where each key is an id and the value is the DrsRecipe
    """
    # deal with Pool specific imports
    from multiprocessing import get_context
    from functools import partial
    # create partial function with fixed common arguments
    process_func = partial(_multi_generate_id,
                          params=params, run_key=run_key, runlist=runlist,
                          keylist=keylist, inrecipelist=inrecipelist,
                          skiptable=skiptable, cores=cores)
    # prepare argument tuples with only variable parameters
    args_list = [[groupkey] for groupkey in groupkeys]
    # start parallel jobs (workers are reused across tasks — per-task worker
    # respawn was pure interpreter/import overhead)
    with get_context('spawn').Pool(cores) as pool:
        pool.starmap(process_func, args_list)


def _multi_process_gen_ids_process(params: ParamDict,
                                   groupkeys: List[np.ndarray],
                                   run_key: str, runlist: List[str],
                                   cores: int, keylist: List[int],
                                   inrecipelist: List[DrsRecipe],
                                   skiptable: Table) -> None:
    """
    Takes all the groups of run files and validates them using
    multiprocessing.Process

    :param params: ParamDict, parameter dictionary of constants
    :param groupkeys: list of numpy arrays, each np.ndarray contains a list
                      of id keys, these ids must be in keylist and correspond
                      to the validations to be done on a single core, the
                      length of groupkeys should be the number of cores
                      given
    :param run_key: str, the run key prefix i.e. {run_key}{key}
                    e.g. we get ID000001
    :param runlist: list of str, the runstring for each id (length must match
                    keylist)
    :param cores: int, the number of cores to use
    :param keylist: list of int, the full list of ids (same length as runlist)
    :param inrecipelist: list of DrsRecipe, one DrsRecipe class instance for
                         each id in keylist
    :param skiptable: astropy.Table, a table of recipes + cleaned runstrings,
                      if recipe + runstring in this list we skip it.

    :return: None. Validated run objects are saved by the workers.
    """
    # import multiprocessing
    from multiprocessing import Process
    jobs = []
    # loop around each run
    for groupkey in groupkeys:
        # get the arguments for this group
        args = [params, groupkey, run_key, runlist, keylist,
                inrecipelist, skiptable, cores]
        # get parallel process
        process = Process(target=_multi_generate_id, args=args)
        process.start()
        jobs.append(process)
    # do not continue until finished
    for pit, proc in enumerate(jobs):
        # debug log: MULTIPROCESS - joining job {0}
        WLOG(params, 'debug', textentry('90-503-00021', args=[pit]))
        proc.join()


# =============================================================================
# Define multiprocessing of "file indexing" functions
#
#  Normally this consists of:
#      - a linear function
#      - a multiprocessing using "process" function
#      - a multiprocessing using "pool" function
#      - a multiprocessing using "pathos" function
# =============================================================================
def _linear_findex(params: ParamDict, block_kind: str, shortname: str,
                   raw_obs_dirs: List[str],
                   job: Optional[int] = None,
                   total_jobs: Optional[int] = None) -> None:
    """Update the file index for a subset of raw observation directories.

    :param params: APERO parameters used to configure the index database.
    :param block_kind: Data block to index.
    :param shortname: Name used to open the index database.
    :param raw_obs_dirs: Observation directories included in this update.
    :param job: Optional one-based worker number for progress messages.
    :param total_jobs: Optional total worker count for progress messages.
    :return: None. Pending entries are pushed by the processing parent.
    """
    # start a message if job and total_jobs given
    if (job is not None) and (total_jobs is not None):
        job_msg = ' [{0}/{1}] '.format(job, total_jobs)
    else:
        job_msg = ''
    # construct the index database instance
    findexdbm = FileIndexDatabase(params, shortname)
    findexdbm.load_db()
    # log block update
    # text: Updating index database with new {0} files
    WLOG(params, '', textentry('40-503-00044', args=[block_kind]) + job_msg)
    # update index database for block kind
    drs_utils.update_index_db(params, block_kind=block_kind,
                              includelist=raw_obs_dirs, findexdbm=findexdbm,
                              job=job, total_jobs=total_jobs,
                              push_pending=False)


def _multi_process_findex_pathos(params: ParamDict, block_kind:str,
                                 shortname: str,
                                 raw_obs_dirs: List[str], cores: int):
    """
    Takes all raw directories, finds files and read headers via
    pathos.Pool.map

    :param params: ParamDict, parameter dictionary of constants
    :param block_kind: str, the kind of block to look for
    :param raw_obs_dirs: List of str, the raw observation directories to
                         search for files
    :param cores: int, the number of cores to use
    """
    try:
        from pathos.multiprocessing import ProcessPool
        from functools import partial
        # split files into N=cores groups
        cores = min(cores, len(raw_obs_dirs))
        chunk_size = int(np.ceil(len(raw_obs_dirs) / cores))
        grouped_raw_obs_dirs = [raw_obs_dirs[i:i + chunk_size]
                                for i in range(0, len(raw_obs_dirs), chunk_size)]
        # create partial function with fixed common arguments
        total_jobs = len(grouped_raw_obs_dirs)
        process_func = partial(_linear_findex,
                              params=params, block_kind=block_kind, shortname=shortname,
                              total_jobs=total_jobs)
        # prepare argument tuples with only variable parameters
        args_list = [[grouped_raw_obs_dirs[i], i + 1]
                     for i in range(len(grouped_raw_obs_dirs))]
        # start parallel jobs
        with ProcessPool(cores) as pool:
            pool.starmap(process_func, args_list)
    except ImportError:
        # fallback to pool mode if pathos not available
        return _multi_process_findex_pool(params, block_kind, shortname,
                                         raw_obs_dirs, cores)



def _multi_process_findex_pool(params: ParamDict, block_kind:str,
                               shortname: str,
                               raw_obs_dirs: List[str], cores: int):
    """
    Takes all raw directories, finds files and read headers via
    multiprocessing.Pool.starmap

    :param params: ParamDict, parameter dictionary of constants
    :param block_kind: str, the kind of block to look for
    :param raw_obs_dirs: List of str, the raw observation directories to
                         search for files
    :param cores: int, the number of cores to use
    """
    # deal with Pool specific imports
    from multiprocessing import get_context
    from functools import partial
    # split files into N=cores groups
    cores = min(cores, len(raw_obs_dirs))
    chunk_size = int(np.ceil(len(raw_obs_dirs) / cores))
    grouped_raw_obs_dirs = [raw_obs_dirs[i:i + chunk_size]
                            for i in range(0, len(raw_obs_dirs), chunk_size)]
    # create partial function with fixed common arguments
    total_jobs = len(grouped_raw_obs_dirs)
    process_func = partial(_linear_findex,
                          params=params, block_kind=block_kind, shortname=shortname,
                          total_jobs=total_jobs)
    # prepare argument tuples with only variable parameters
    args_list = [[grouped_raw_obs_dirs[i], i + 1]
                 for i in range(len(grouped_raw_obs_dirs))]
    # start parallel jobs (workers are reused across tasks — per-task worker
    # respawn was pure interpreter/import overhead)
    with get_context('spawn').Pool(cores) as pool:
        pool.starmap(process_func, args_list)


def _multi_process_findex_process(params: ParamDict, block_kind:str,
                                  shortname: str,
                                  raw_obs_dirs: List[str], cores: int):
    """
    Takes all raw directories, finds files and read headers via
    multiprocessing.Process

    :param params: ParamDict, parameter dictionary of constants
    :param block_kind: str, the kind of block to look for
    :param raw_obs_dirs: List of str, the raw observation directories to
                         search for files
    :param cores: int, the number of cores to use
    """
    # import multiprocessing
    from multiprocessing import Process

    # split raw_obs_dirs into N=cores groups
    cores = min(cores, len(raw_obs_dirs))
    chunk_size = int(np.ceil(len(raw_obs_dirs) / cores))

    grouped_raw_obs_dirs = [raw_obs_dirs[i:i + chunk_size]
                            for i in range(0, len(raw_obs_dirs), chunk_size)]
    # process storage
    jobs = []
    # loop around each run
    for g_it, grouped_raw_obs_dir in enumerate(grouped_raw_obs_dirs):
        # get the arguments for this group
        args = [params, block_kind, shortname, grouped_raw_obs_dir, g_it + 1,
                len(grouped_raw_obs_dirs)]
        # get parallel process
        process = Process(target=_linear_findex, args=args)
        process.start()
        jobs.append(process)
    # do not continue until finished
    for pit, proc in enumerate(jobs):
        # debug log: MULTIPROCESS - joining job {0}
        WLOG(params, 'debug', textentry('90-503-00021', args=[pit]))
        proc.join()


# =============================================================================
# Define multiprocessing of "header fix" functions
#
#  Normally this consists of:
#      - a linear function
#      - a multiprocessing using "process" function
#      - a multiprocessing using "pool" function
#      - a multiprocessing using "pathos" function
# =============================================================================
def _linear_headerfix(params: ParamDict, obs_dirs: List[str],
                      shortname: str, job: Optional[int] = None,
                      total_jobs: Optional[int] = None) -> None:
    """Apply indexed header corrections for a subset of observations.

    :param params: APERO parameters used to load the databases.
    :param obs_dirs: Observation directories to update.
    :param shortname: Name used to open the relevant databases.
    :param job: Optional one-based worker number for progress messages.
    :param total_jobs: Optional total worker count for progress messages.
    """
    # start a message if job and total_jobs given
    if (job is not None) and (total_jobs is not None):
        job_msg = ' [{0}/{1}] '.format(job, total_jobs)
    else:
        job_msg = ''
    # load the object database (yaml-backed)
    objdbm = drs_astrometrics.AstrometricDatabase(params, shortname)
    objdbm.load_db()
    # warm_cache is now a no-op shim (yaml lookups are already in-memory);
    # kept here as a marker for the legacy fork-pool pre-load behaviour
    objdbm.warm_cache()
    # construct the index database instance
    findexdbm = drs_database.FileIndexDatabase(params, shortname)
    findexdbm.load_db()
    # fix the header data (object name, dprtype, mjdmid and
    #     trg_type etc)
    # text: Updating database with header fixes
    WLOG(params, '', textentry('40-503-00043') + job_msg)
    findexdbm.update_header_fix(objdbm=objdbm, obs_dirs=obs_dirs,
                                job_msg=job_msg)


def _multi_headerfix_process_worker(*args: Any, **kwargs: Any) -> None:
    """Backward-compatible header-fix worker for spawn pickling.

    Keep this symbol at module top-level so older references to
    ``_multi_headerfix_process_worker`` remain importable in child
    processes created via ``multiprocessing`` spawn.
    """
    # Older call sites may pass one tuple/list payload argument.
    if len(args) == 1 and isinstance(args[0], (list, tuple)) and not kwargs:
        _linear_headerfix(*args[0])
        return
    _linear_headerfix(*args, **kwargs)


def _multi_process_headerfix_pathos(params: ParamDict, shortname: str,
                                    raw_obs_dirs: List[str], cores: int):
    """
    Takes all raw directories, finds files and read headers via
    pathos.Pool.map

    :param params: ParamDict, parameter dictionary of constants
    :param block_kind: str, the kind of block to look for
    :param raw_obs_dirs: List of str, the raw observation directories to
                         search for files
    :param cores: int, the number of cores to use
    """
    try:
        from pathos.multiprocessing import ProcessPool
        from functools import partial
        # split files into N=cores groups
        cores = min(cores, len(raw_obs_dirs))
        chunk_size = int(np.ceil(len(raw_obs_dirs) / cores))
        grouped_raw_obs_dirs = [raw_obs_dirs[i:i + chunk_size]
                                for i in range(0, len(raw_obs_dirs), chunk_size)]
        # create partial function with fixed common arguments
        total_jobs = len(grouped_raw_obs_dirs)
        process_func = partial(_linear_headerfix,
                              params=params, shortname=shortname,
                              total_jobs=total_jobs)
        # prepare argument tuples with only variable parameters
        args_list = [[grouped_raw_obs_dirs[i], i + 1]
                     for i in range(len(grouped_raw_obs_dirs))]
        # start parallel jobs
        with ProcessPool(cores) as pool:
            pool.starmap(process_func, args_list)
    except ImportError:
        # fallback to pool mode if pathos not available
        return _multi_process_headerfix_pool(params, shortname, raw_obs_dirs, cores)


def _multi_process_headerfix_pool(params: ParamDict, shortname: str,
                                  raw_obs_dirs: List[str], cores: int):
    """
    Takes all raw directories, finds files and read headers via
    multiprocessing.Pool.starmap

    :param params: ParamDict, parameter dictionary of constants
    :param block_kind: str, the kind of block to look for
    :param raw_obs_dirs: List of str, the raw observation directories to
                         search for files
    :param cores: int, the number of cores to use
    """
    # deal with Pool specific imports
    from multiprocessing import get_context
    from functools import partial
    # split files into N=cores groups
    cores = min(cores, len(raw_obs_dirs))
    chunk_size = int(np.ceil(len(raw_obs_dirs) / cores))
    grouped_raw_obs_dirs = [raw_obs_dirs[i:i + chunk_size]
                            for i in range(0, len(raw_obs_dirs), chunk_size)]
    # create partial function with fixed common arguments
    total_jobs = len(grouped_raw_obs_dirs)
    process_func = partial(_linear_headerfix,
                          params=params, shortname=shortname,
                          total_jobs=total_jobs)
    # prepare argument tuples with only variable parameters
    args_list = [[grouped_raw_obs_dirs[i], i + 1]
                 for i in range(len(grouped_raw_obs_dirs))]
    # start parallel jobs (workers are reused across tasks — per-task worker
    # respawn was pure interpreter/import overhead)
    with get_context('spawn').Pool(cores) as pool:
        pool.starmap(process_func, args_list)


def _multi_process_headerfix_process(params: ParamDict, shortname: str,
                                     raw_obs_dirs: List[str], cores: int):
    """
    Takes all raw directories, finds files and read headers via
    multiprocessing.Process

    :param params: ParamDict, parameter dictionary of constants
    :param block_kind: str, the kind of block to look for
    :param raw_obs_dirs: List of str, the raw observation directories to
                         search for files
    :param cores: int, the number of cores to use
    """
    # import multiprocessing
    from multiprocessing import Process

    # split raw_obs_dirs into N=cores groups
    cores = min(cores, len(raw_obs_dirs))
    chunk_size = int(np.ceil(len(raw_obs_dirs) / cores))

    grouped_raw_obs_dirs = [raw_obs_dirs[i:i + chunk_size]
                            for i in range(0, len(raw_obs_dirs), chunk_size)]
    # process storage
    jobs = []
    # loop around each run
    for g_it, grouped_raw_obs_dir in enumerate(grouped_raw_obs_dirs):
        # get the arguments for this group
        args = [params, grouped_raw_obs_dir, shortname, g_it + 1,
                len(grouped_raw_obs_dirs)]
        # get parallel process
        process = Process(target=_multi_headerfix_process_worker, args=args)
        process.start()
        jobs.append(process)
    # do not continue until finished
    for pit, proc in enumerate(jobs):
        # debug log: MULTIPROCESS - joining job {0}
        WLOG(params, 'debug', textentry('90-503-00021', args=[pit]))
        proc.join()


# =============================================================================
# Define run making functions
# =============================================================================
# define complex type argdict
ArgDictType = Union[Dict[str, Table], OrderedDict, None]


def _log_run_file_progress(params: ParamDict, filetype: str, current: int,
                           total: int, validating: bool = False) -> None:
    """Report bounded timestamped progress during run-file generation.

    :param params: Processing parameters used by the info logger.
    :param filetype: File definition being processed.
    :param current: One-based file number being processed.
    :param total: Number of files in this generation phase.
    :param validating: Whether index-table entries are being checked.
    :return: None.
    """
    if current != 1 and current != total and current % 1000 != 0:
        return
    code = '40-503-00082' if validating else '40-503-00081'
    margs = [filetype, current, total]
    WLOG(params, 'info', textentry(code, args=margs))


def find_run_files(params: ParamDict, recipe: DrsRecipe,
                   sdataframe: pd.DataFrame,
                   args: Dict[str, DrsArgument],
                   filters: Union[Dict[str, Any], None] = None,
                   allowedfibers: Union[List[str], str, None] = None,
                   check_required: bool = False) -> Dict[str, ArgDictType]:
    """
    Given a specifc recipe and args (args or kwargs) use the other arguments
    to generate a set of astropy.table.Table for each arg (args or kwargs)
    - it does this via checking the full 'table' against all filters etc
    and returns (for each arg/kwargs)

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe, the recipe for which to find files (uses some
                   properties (i.e. extras and reference) already set previously
    :param sdataframe: Pandas Dataframe: the database table (cut down)
    :param args: dict, either args or kwargs - the DrsRecipe.args or
                 DrsRecipe.kwargs to use - produces a table for each key in
                 this dict
    :param filters: dict, the keys to check (should be KW_XXX) and should also
                    be columns in 'table'
    :param allowedfibers: str, the allowed fiber(s) (should be in KW_FIBER
                          column in 'table'
    :param check_required: bool, if True checks whether parameter is required
                           (set in argument definition - in recipe definition)

    :return: a dictionary for each 'arg' key, each dictionary has a
             sub-dictionary for each unique drsfile type found (the value of
             the sub-dictionary is an astropy.table - a sub-set of the full
             table matching this argument/drsfile combination
    """
    # set function name
    func_name = display_func('find_run_files', __NAME__)
    # storage for valid files for each argument
    filedict = OrderedDict()
    # debug log the number of files found
    idb_len = len(sdataframe)
    dargs = [func_name, idb_len]
    # debug: For {0} using {1} file(s)
    WLOG(params, 'debug', textentry('90-503-00011', args=dargs))
    # loop around arguments
    for argname in args:
        # get arg instance
        arg = args[argname]
        # see if we are over writing argument
        if argname in recipe.extras:
            filedict[argname] = recipe.extras[argname]
            continue
        # if check required see if parameter is required
        if check_required:
            if not arg.required and not arg.reprocess:
                continue
        # make sure we are only dealing with dtype=files
        if arg.dtype not in ['file', 'files']:
            # deal with any special non file arguments
            filedict = add_non_file_args(params, recipe, argname, arg,
                                         filedict)
            continue
        # add sub-dictionary for each drs file
        filedict[argname] = OrderedDict()
        # debug log: the argument being scanned
        # debug: Processing argument = {0}
        WLOG(params, 'debug', textentry('90-503-00012', args=[argname]))
        # get drs file instances
        drsfiles = arg.files
        # if files are None continue
        if drsfiles is None:
            continue
        # ------------------------------------------------------------------
        # create a mask to filter data
        amask = np.ones(len(sdataframe)).astype(bool)
        # loop around filters
        for tfilter in filters:
            # check if filter is valid
            if tfilter in sdataframe.columns:
                # -------------------------------------------------------------
                # deal with filter values being list/str
                if isinstance(filters[tfilter], str):
                    testvalues = [filters[tfilter]]
                elif isinstance(filters[tfilter], list):
                    testvalues = filters[tfilter]
                else:
                    continue
                # -------------------------------------------------------------
                # clean test values
                clean_test_values = []
                for testvalue in testvalues:
                    # check if value is string
                    if isinstance(testvalue, str):
                        testvalue = testvalue.strip().upper()
                    clean_test_values.append(testvalue)
                # add to mask
                amask &= sdataframe[tfilter].isin(clean_test_values)
        # ------------------------------------------------------------------
        # lets apply the filters here
        dataframe = sdataframe[amask]
        # get absolute filename args
        akwargs = dict(block_kinds=np.array(dataframe['BLOCK_KIND']),
                       obs_dirs=np.array(dataframe['OBS_DIR']),
                       basenames=np.array(dataframe['FILENAME']))
        # get absolute filenames
        absfilenames = drs_file.DrsPath.get_abs_paths(params, **akwargs)
        absfilenames = np.array(absfilenames).astype(str)

        # load pconst
        pconst = load_functions.load_pconfig(select.INSTRUMENTS)
        icols = pconst.FILEINDEX_DB_COLUMNS()

        # get index column data types
        index_coltypes = dict()
        for c_it, col in enumerate(icols.names):
            index_coltypes[col] = icols.get_datatype(col)

        # ------------------------------------------------------------------
        # Now we need to get the files and assign
        #     - infile
        #     - outfile
        #  and deal with exclusivity
        # ------------------------------------------------------------------
        # loop around drs files
        for drsfile in drsfiles:
            # copy dataframe into table
            ftable = Table.from_pandas(dataframe)
            # set params for drsfile
            drsfile.params = params
            # debug log: the file being tested
            dargs = [drsfile.name]
            # debug: DrsFile = {0}
            WLOG(params, 'debug', textentry('90-503-00013', args=dargs))
            # define storage (if not already defined)
            cond1 = drsfile.name not in filedict[argname]
            if cond1 and (arg.filelogic == 'exclusive'):
                filedict[argname][drsfile.name] = []
            elif 'all' not in filedict[argname]:
                filedict[argname]['all'] = []
            # list of valid files
            valid_infiles = []
            valid_outfiles = []
            valid_num = 0
            # loop around files
            for f_it, filename in enumerate(absfilenames):
                _log_run_file_progress(params, drsfile.name, f_it + 1,
                                        len(absfilenames))
                # get infile instance (i.e. raw or pp file) and assign the
                #   correct outfile (from filename)
                out = drsfile.get_infile_outfilename(recipe.name,
                                                     filename, allowedfibers)
                infile, valid, outfilename = out
                # if still valid add to list
                if valid:
                    valid_infiles.append(infile)
                    valid_outfiles.append(outfilename)
                    valid_num += 1
                else:
                    valid_infiles.append(None)
                    valid_outfiles.append(None)
            # debug log the number of valid files
            # debug: Number of valid files = {0}
            WLOG(params, 'debug', textentry('90-503-00014', args=[valid_num]))
            # add outfiles to table
            ftable['OUT'] = valid_outfiles
            # for the valid files we can now check infile headers
            for it in range(len(ftable)):
                _log_run_file_progress(params, drsfile.name, it + 1,
                                        len(ftable), validating=True)
                # get infile
                infile = valid_infiles[it]
                # skip those that were invalid
                if infile is None:
                    continue
                # else make sure params is set
                else:
                    infile.params = params
                # get table dictionary
                tabledict = _index_dict_from_table(ftable[it], index_coltypes)
                # check whether tabledict means that file is valid for this
                #   infile
                valid1 = infile.check_table_keys(tabledict)
                # do not continue if valid1 not True
                if not valid1:
                    continue
                # check whether filters are found
                valid2 = infile.check_table_keys(tabledict, rkeys=filters)
                # do not continue if valid2 not True
                if not valid2:
                    continue
                # if valid then add to filedict for this argnameand drs file
                if arg.filelogic == 'exclusive':
                    filedict[argname][drsfile.name].append(ftable[it])
                else:
                    filedict[argname]['all'].append(ftable[it])
    outfiledict = OrderedDict()
    # convert each appended table to a single table per file
    for argname in filedict:
        # deal with non-list arguments
        if not isinstance(filedict[argname], OrderedDict):
            outfiledict[argname] = filedict[argname]
            continue
        else:
            # add sub dictionary
            outfiledict[argname] = OrderedDict()
        # loop around drs files
        for name in filedict[argname]:
            # get table list
            tablelist = filedict[argname][name]
            margs = [name, len(tablelist)]
            WLOG(params, 'info', textentry('40-503-00083', args=margs))
            # deal with combining tablelist
            with warnings.catch_warnings(record=True) as _:
                outfiledict[argname][name] = vstack_cols(tablelist)
            WLOG(params, 'info', textentry('40-503-00084', args=margs))
    # return filedict
    return outfiledict


def _index_dict_from_table(ftable: Table.Row, dtypes: Dict[str, type]
                           ) -> Dict[str, Any]:
    """Convert one index-table row to plain values using requested dtypes.

    :param ftable: Row from the file-index table.
    :param dtypes: Column names and requested Python value types.
    :return: Column values with masked/null entries normalized.
    """
    # set up storage
    fdict = dict()
    # loop around column
    for col in ftable.colnames:
        # deal with types
        if col in dtypes:
            dtype = dtypes[col]
        else:
            dtype = str
        # get value
        value = ftable[col]
        # deal with floats and ints
        if dtype in [int, float]:
            if isinstance(value, np.ma.core.MaskedConstant):
                value = np.nan
            elif drs_text.null_text(value, ['None', '', 'Null']):
                value = np.nan
            else:
                value = float(value)
        # deal with everything else
        else:
            value = str(value)
            if drs_text.null_text(value, ['None', '', 'Null', '--']):
                value = ''
        # push into dictionary
        fdict[col] = value
    # return the dictionary
    return fdict


def add_non_file_args(params: ParamDict, recipe: DrsRecipe,
                      argname: str, arg: DrsArgument,
                      filedict: OrderedDict) -> OrderedDict:
    """
    deal with any non file arguments that have to be treated in a special way

    Currently this includes:

    - directory (when recipe is a reference) - muset set to reference observation
      directory
    - include_obs_dirs - must push through from processing
    - exclude_obs_dirs - must push through from processing
    - obs_dir - must push through from processing

    - all other arguments user their default value

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe, the input recipe this was called from
    :param argname: str, the name of the argument we are dealing with
    :param arg: DrsArgument, the argument instance we are dealing with
    :param filedict: OrderedDict, the dictionary for storing all args/kwargs
                     (table for files, constant otherwise)
    :return: OrderedDict, the updated filedict
    """
    # deal with directory (special argument) - if we have a
    #   reference observation directory use as the directory name
    if arg.dtype == 'obs_dir' and recipe.reference:
        filedict[argname] = params['REF_OBS_DIR']
    # need to add directory and set it to None
    elif arg.dtype == 'obs_dir':
        filedict[argname] = None
    # -------------------------------------------------------------------------
    # deal with include observation directory list
    if argname in ['include_obs_dirs']:
        if 'INCLUDE_OBS_DIRS' in params['INPUTS']:
            # get white night list as a string
            include_obs_dirs = params['INPUTS']['INCLUDE_OBS_DIRS']
            # test for null values
            if not drs_text.null_text(include_obs_dirs, ['None', 'All', '']):
                # get white night list as a list
                include_obs_dirs = params['INPUTS']['INCLUDE_OBS_DIRS']
                # add to file dict
                filedict[argname] = include_obs_dirs
    # -------------------------------------------------------------------------
    # deal with exclude observation directory list
    if argname in ['exclude_obs_dirs']:
        if 'EXCLUDE_OBS_DIRS' in params['INPUTS']:
            # get black night list as a string
            exclude_obs_dirs = params['INPUTS']['EXCLUDE_OBS_DIRS']
            # test for null values
            if not drs_text.null_text(exclude_obs_dirs, ['None', 'All', '']):
                # get white night list as a list
                exclude_obs_dirs = params['INPUTS']['EXCLUDE_OBS_DIRS']
                # add to file dict
                filedict[argname] = exclude_obs_dirs
    # -------------------------------------------------------------------------
    # deal with obs directory
    if argname in ['obs_dir']:
        if 'OBS_DIR' in params['INPUTS']:
            # get black night list as a string
            obs_dir = params['INPUTS']['OBS_DIR']
            # test for null values
            if not drs_text.null_text(obs_dir, ['None', 'All', '']):
                # get white night list as a list
                obs_dir = params['INPUTS']['OBS_DIR']
                # add to file dict
                filedict[argname] = obs_dir
    # -------------------------------------------------------------------------
    # else set the file dict value to the default value
    # TODO: Need a better option for this!!
    # TODO:   i.e. when we need values to be set from the header
    elif not drs_text.null_text(arg.default, ['None', 'All', '']):
        filedict[argname] = arg.default
    # return the file dictionary
    return filedict


# TODO: Not used?
def group_run_files(params: ParamDict, recipe: DrsRecipe,
                    argdict: Dict[str, ArgDictType],
                    kwargdict: Dict[str, ArgDictType],
                    obs_dir_col: Union[str, None] = None,
                    ) -> List[Dict[str, Any]]:
    """
    Take the arg and kwarg dictionary of tables (argdict and kwargdict) and
    force them into groups (based on sequence number and number in sequence)
    for each positional/optional argument. Then take these sets of files
    and push them into recipe runs (one set of files for each recipe run)
    return is a list of these runs where each 'run' is a dictionary of
    arguments each with the values that specific argument should have

    i.e. apero_extract should have at least ['directory', 'files']

    :param params: ParamDict, the parameter dictionary of constants
    :param recipe: DrsRecipe, the recipe these args/kwargs are associated with
    :param argdict: dict, a dictionary of dictionaries containing a table of
                    files each - top level key is a positional argument for this
                    recipe and sub-dict key is a DrsFitsFile instance i.e.:
                    argdict[argument][drsfile] = Table
    :param kwargdict: dict, a dictionary of dictionaries containing a table of
                    files each - top level key is an optional argument for this
                    recipe and sub-dict key is a DrsFitsFile instance i.e.:
                    kwargdict[argument][drsfile] = Table
    :param obs_dir_col: str or None, if set overrides
                         params['TOOLS.REPROCESS.OBSDIR_COL']

    :return: a list of dictionaries, each dictionary is a different run.
             each 'run' is a dictionary of arguments each with the values that
             specific argument should have
    """
    # set function name
    func_name = display_func('group_run_files', __NAME__)
    # get parameters from params
    obs_dir_col = pcheck(params, 'TOOLS.REPROCESS.OBSDIR_COL', func=func_name,
                         override=obs_dir_col)
    # flag for having no file arguments
    has_file_args = False
    # ----------------------------------------------------------------------
    # first loop around arguments
    for argname in argdict:
        # get this arg
        arg = argdict[argname]
        # deal with other parameters (not 'files' or 'file')
        if recipe.args[argname].dtype not in ['file', 'files']:
            continue
        # flag that we have found a file argument
        has_file_args = True
        # get file limit
        limit = recipe.args[argname].limit
        # deal with files (should be in drs groups)
        for name in argdict[argname]:
            # check for None
            if arg[name] is None:
                continue
            # copy row as table
            intable = Table(arg[name])
            # assign individual group numbers / mean group date
            gargs = [params, intable]
            argdict[argname][name] = _group_drs_files(*gargs, limit=limit)
    # ----------------------------------------------------------------------
    # second loop around keyword arguments
    for kwargname in kwargdict:
        # get this kwarg
        kwarg = kwargdict[kwargname]
        # deal with other parameters (not 'files' or 'file')
        if recipe.kwargs[kwargname].dtype not in ['file', 'files']:
            continue
        # flag that we have found a file argument
        has_file_args = True
        # get file limit
        limit = recipe.kwargs[kwargname].limit
        # deal with files (should be in drs groups)
        for name in kwargdict[kwargname]:
            # check for None
            if kwarg[name] is None:
                continue
            # copy row as table
            intable = Table(kwarg[name])
            # assign individual group numbers / mean group date
            gargs = [params, intable]
            kwargdict[kwargname][name] = _group_drs_files(*gargs, limit=limit)
    # ----------------------------------------------------------------------
    # figure out arg/kwarg order
    runorder, rundict = _get_argposorder(recipe, argdict, kwargdict)
    # ----------------------------------------------------------------------
    # brute force approach
    runs = []
    run_score = []
    # ----------------------------------------------------------------------
    # deal with no file found (only if we expect to have files)
    if has_file_args:
        all_none = False
        for runarg in runorder:
            # need to check required criteria
            if runarg in recipe.args:
                required = recipe.args[runarg].required
                dtype = recipe.args[runarg].dtype
            else:
                required = recipe.kwargs[runarg].required
                dtype = recipe.kwargs[runarg].dtype
            # only check if file is required and argument is a file type
            if required and dtype in ['file', 'files']:
                # if whole dict is None then all_none is True
                if rundict[runarg] is None:
                    all_none = True
                # if we have entries we have to check each of them
                else:
                    # test this run arg
                    entry_none = False
                    # loop around entries
                    for entry in rundict[runarg]:
                        # if entry is None --> entry None is True
                        if rundict[runarg][entry] is None:
                            entry_none |= True
                    # if entry_none is True then all_none is True
                    if entry_none:
                        all_none = True
        # if all none is True then return no runs
        if all_none:
            return []
    # ----------------------------------------------------------------------
    # find first file argument
    fout = _find_first_filearg(runorder, argdict, kwargdict)
    # if fout is None means we have no file arguments
    if fout is None:
        # get new run
        new_runs = _gen_run(params, rundict=rundict, runorder=runorder,
                            ref_obs_dir=recipe.reference)
        # finally add new_run to runs
        runs += new_runs
        run_score += [[0] * len(new_runs)]
    else:
        arg0, drsfiles0 = fout
        # ----------------------------------------------------------------------
        # loop around drs files in first file argument
        for drsfilekey in drsfiles0:
            # condition to stop trying to match files
            cond = True
            # set used groups
            usedgroups = dict()
            # get drs table
            drstable = rundict[arg0][drsfilekey]
            # get group column from drstable
            groups = np.array(drstable['GROUPS']).astype(int)
            # get unique groups from groups
            ugroups = np.sort(np.unique(groups))
            # keep matching until condition met
            while cond:
                # print statement
                pmsg = '\t\tProcessing run {0}'.format(len(runs))
                Printer(None, None, pmsg)
                # check for None
                if rundict[arg0][drsfilekey] is None:
                    break
                # get first group
                nargs = [arg0, drstable, usedgroups, groups, ugroups]
                gtable0, usedgroups = _find_next_group(*nargs)
                # check for grouptable unset --> skip
                if gtable0 is None:
                    break
                # get observation directory for group
                obs_dir = gtable0[obs_dir_col][0]
                # get mean time for group
                meantime = gtable0['MEANDATE'][0]
                # _match_groups raises exception when finished so need a
                #   try/except here to catch it
                try:
                    new_runs = _gen_run(params, rundict, runorder, obs_dir,
                                        meantime, arg0, gtable0,
                                        ref_obs_dir=recipe.reference)
                # catch exception
                except DrsRecipeException:
                    continue
                # finally add new_run to runs
                runs += new_runs
                # rank the importance by number of files (for reference run)
                new_run_score = []
                for new_run in new_runs:
                    new_run_score.append(len(new_run[arg0]))
                run_score += [new_run_score]
    # deal with reference (should only be 1)
    if recipe.reference:
        # find the group with the highest score
        pos, score = 0, 0
        # loop round and rank runs (score the position of the highest ranking)
        for r_it, rscore in enumerate(run_score):
            if sum(rscore) > score:
                pos, score = r_it, sum(rscore)
        # return highest ranking score
        return [runs[pos]]
    else:
        # return runs
        return runs


def group_run_files2(params: ParamDict, recipe: DrsRecipe,
                     argdict: Dict[str, ArgDictType],
                     kwargdict: Dict[str, ArgDictType]) -> List[Dict[str, Any]]:
    """
    Group run files (using group_function)

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe instance, the recipe this group is for
    :param argdict: the dictionary of tables raw files on disk that match the
                    criteria for positional arguments (one key per arg)
    :param kwargdict: the dictionary of tables raw files on disk that match the
                      criteria for optional arguments (one key per arg)

    :return:
    """
    # get number of cores
    cores = drs_utils.get_cores(params)
    # get hard upper limit for number of files in a group
    if recipe.limit is not None:
        limit = recipe.limit
    else:
        limit = params['CAL.GEN.GROUP_FILE_LIMIT']
    # get grouping function
    group_function = recipe.group_func
    # deal with reference
    if recipe.reference:
        ref = params['REF_OBS_DIR']
    else:
        ref = None
    # get grouping column
    group_column = recipe.group_column
    if group_column in params:
        group_column = params[group_column]
    # if we have a group function used it
    if group_function is not None:
        # use the group function to generate runs
        return group_function(recipe.args, recipe.kwargs,
                              argdict, kwargdict,
                              group_column=group_column,
                              ref=ref, limit=limit, params=params,
                              cores=cores)
    # if we don't have one give warning
    else:
        # Log warning: No runs produced for {0} - No group function given'
        wargs = [recipe.shortname]
        WLOG(params, 'warning', textentry('10-503-00018', args=wargs),
             sublevel=6)
        return []


def check_minimum_number(params: ParamDict, recipe: DrsRecipe,
                         runargs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Check the minimum number of files required for a recipe (only for file
    arguments) - this is set by the RECIPE.set_min_nfiles argument

    Note this is ONLY done if TRIGGER_RUN = True
    """
    # only check minimum number of files for trigger runs
    if not params['TRIGGER_RUN']:
        return runargs
    # get minimum number of files required
    minimum_files = recipe.minimum_files
    # deal with no requirements set
    if minimum_files is None or len(minimum_files) == 0:
        return runargs
    # storage for valid file args
    new_runargs = []
    # count skipped
    skipped = dict()
    # -------------------------------------------------------------------------
    # loop around runs and determine whether they pass minimum file requirements
    for r_it, runarg in enumerate(runargs):
        # assume runarg is good
        good = True
        # loop around minimum files (should be a dictionary)
        for filearg in minimum_files:
            # check this file arg
            if filearg in runarg:
                if len(runarg[filearg]) < minimum_files[filearg]:
                    good = False
                    # log debug message
                    dargs = [filearg, r_it, runarg[filearg],
                             minimum_files[filearg]]
                    # debug: Arg {0} Row [{1}]: Minimum number of files not met
                    #     \n Found {2}, require {3}
                    WLOG(params, 'debug', textentry('90-502-00001', args=dargs))
                    # add to skipped
                    if filearg in skipped:
                        skipped[filearg] += 1
                    else:
                        skipped[filearg] = 1
        # if still good keep argument
        if good:
            new_runargs.append(runarg)
    # -------------------------------------------------------------------------
    # tell the user some files were skipped due to minimum requirements
    if len(new_runargs) != len(runargs):
        # clear printer
        Printer(None, None, '')
        # print warning message
        wargs = [len(runargs) - len(new_runargs)]
        # warning: Skipped {0} runs due to minimum file requirements
        #     (TRIGGER_RUN=True)
        WLOG(params, 'warning', textentry('10-502-00006', args=wargs))
        # print number of file arguments skipped
        for filearg in skipped:
            wargs = [filearg, skipped[filearg]]
            WLOG(params, 'warning', '\t\t\t{0} = {1}'.format(*wargs))
    else:
        # clear printer
        Printer(None, None, '')
        # print none skipped
        # log: TRIGGER_RUN=True all files meet minimum file requirements
        WLOG(params, '', textentry('40-502-00038'))
    # -------------------------------------------------------------------------
    # return good runargs
    return new_runargs


def convert_to_command(recipe: DrsRecipe,
                       runargs: List[Dict[str, Any]]) -> List[str]:
    """
    Converts our list of dictionaries (for each run) to a list of strings,
    each string representing what would be entered on the command line

    :param recipe: DrsRecipe, the recipe instance this is for
    :param runargs: a list of dictionaries, each dictionary is a different run.
                    each 'run' is a dictionary of arguments each with the
                    values that specific argument should have
    :return: list of strings, each string representing what would be entered
             on the command line
    """
    # set function name
    # _ = display_func('convert_to_command', __NAME__)
    # get args/kwargs from recipe
    args = recipe.args
    kwargs = recipe.kwargs
    # define storage
    outputs = []
    # loop around arguement
    for runarg in runargs:
        # command first arg
        command = '{0} '.format(recipe.name)
        # get run order
        runorder, _ = _get_argposorder(recipe, runarg, runarg)
        # loop around run order
        for argname in runorder:
            # get raw value
            rawvalue = runarg[argname]
            # deal with lists (sort them)
            if isinstance(rawvalue, list):
                rawvalue = list(rawvalue)
                rawvalue.sort()
                value = ' '.join(rawvalue)
            else:
                value = str(rawvalue)
            # deal with arguments
            if argname in args:
                # add to command
                command += '{0} '.format(value)
            # deal with keyword arguments
            if argname in kwargs:
                # add to command
                command += '--{0} {1} '.format(argname, value)
        # append to out (removing trailing white spaces)
        outputs.append(command.strip())
    # return outputs
    return outputs


def vstack_cols(tablelist: List[Table]) -> Union[Table, None]:
    """
    Take a list of Astropy Tables and stack into single Astropy Table
    Note same as io.drs_table.vstack_cols

    :param tablelist: a list of astropy.table.Table to stack

    :return: the stacked astropy.table
    """
    # set function name
    # _ = display_func('vstack_cols', __NAME__)
    # deal with empty list
    if len(tablelist) == 0:
        # append a None
        return None
    elif len(tablelist) == 1:
        # append the single row
        return tablelist[0]
    else:
        # get column names
        columns = tablelist[0].colnames
        # get value dictionary
        valuedict = dict()
        for col in columns:
            valuedict[col] = []
        # loop around elements in tablelist
        for it, table_it in enumerate(tablelist):
            # loop around columns and add to valudict
            for col in columns:
                # must catch instances of astropy.table.row.Row as
                #   they are not a list
                if isinstance(table_it, Table.Row):
                    valuedict[col] += [table_it[col]]
                # else we assume they are astropy.table.Table
                else:
                    valuedict[col] += list(table_it[col])
        # push into new table
        newtable = Table()
        for col in columns:
            newtable[col] = valuedict[col]
        # vstack all rows
        return newtable


# =============================================================================
# Define working functions
# =============================================================================
# TODO: Remove or replace with _group_tasks
def _group_tasks1(runlist: List[Run], cores: int
                  ) -> Tuple[List[List[List[Run]]], List[str]]:
    """Group consecutive runs by recipe and split each group across workers.

    :param runlist: Ordered runs to group.
    :param cores: Maximum number of subgroups per recipe group.
    :return: Nested run groups and their corresponding recipe names.
    """
    # individual runs of the same recipe are independent of each other

    # get all recipe names
    recipenames = []
    for it, run_item in enumerate(runlist):
        recipenames.append(run_item.shortname)
    # storage of groups
    groups = dict()
    names = dict()
    group_number = 0
    # loop around runlist
    for it, run_item in enumerate(runlist):
        # get recipe name
        recipe = run_item.shortname
        # if it is the first item must have a new group
        if it == 0:
            groups[group_number] = [run_item]
        else:
            cond1 = recipe == recipenames[it - 1]
            cond2 = len(groups[group_number]) < cores

            if cond1 and cond2:
                groups[group_number].append(run_item)
            else:
                group_number += 1
                groups[group_number] = [run_item]
        # add the names
        names[group_number] = recipe
    # now we have the groups we can push into the core sub-groups
    out_groups = []
    out_names = []

    # loop around the different reipce groups
    for groupkey in groups:

        out_group = []
        group = groups[groupkey]
        out_name = names[groupkey]

        for it in range(cores):
            sub_group = group[it::cores]
            if len(sub_group) > 0:
                out_group.append(sub_group)

        out_groups.append(out_group)
        out_names.append(out_name)
    # return output groups
    return out_groups, out_names


# TODO: Remove or replace with _group_tasks
def _group_tasks2(runlist: List[Run]
                  ) -> Tuple[Dict[int, List[Run]], Dict[int, str]]:
    """Group consecutive runs by recipe shortname.

    :param runlist: Ordered runs to group.
    :return: Run groups and recipe names keyed by group number.
    """
    # individual runs of the same recipe are independent of each other

    # get all recipe names
    recipenames = []
    for it, run_item in enumerate(runlist):
        recipenames.append(run_item.shortname)
    # storage of groups
    groups = dict()
    names = dict()
    group_number = 0
    # loop around runlist
    for it, run_item in enumerate(runlist):
        # get recipe name
        recipe = run_item.shortname
        # if it is the first item must have a new group
        if it == 0:
            groups[group_number] = [run_item]
        else:
            if recipe == recipenames[it - 1]:
                groups[group_number].append(run_item)
            else:
                group_number += 1
                groups[group_number] = [run_item]
        # add the names
        names[group_number] = recipe

    # return output groups
    return groups, names


GroupTasksReturn = Tuple[Dict[int, List[Run]], Dict[int, str]]


def group_tasks2(runlist: List[Run]) -> GroupTasksReturn:
    """
    Group a run list by what can be run together (consecutive runs of the
    same recipe shortname are grouped together)

    :param runlist: list of Run instances, the run list to group

    :return: tuple, 1. dictionary of groups (group number: list of Run
             instances), 2. dictionary of names (group number: recipe
             shortname)
    """
    # public interface to _group_tasks2 (used by the queue functionality)
    return _group_tasks2(runlist)


def close_all_plots() -> None:
    """
    Close all plots, loading the plotting backend only when necessary.

    :return: None.
    """
    global PLT_MOD
    if PLT_MOD is not None:
        PLT_MOD.close('all')
        return
    else:
        from apero.plotting.plotter import import_matplotlib
        out = import_matplotlib()
        if out is not None:
            plt = out[0]
            plt.close('all')
            PLT_MOD = plt


def get_uobjs_from_findex(params: ParamDict, indexdb: FileIndexDatabase,
                          req_obs_dirs: Optional[List[str]] = None
                          ) -> List[str]:
    """Return unique object names matching the configured index criteria.

    :param params: APERO parameters defining object DPR types and conditions.
    :param indexdb: Loaded file-index database to query.
    :param req_obs_dirs: Optional observation-directory filter.
    :return: Unique raw object names found in the index.
    """
    # ----------------------------------------------------------------------
    # define the conditions for objects
    dprtypes = params['PP.OBJ_DPRTYPES']
    # get the dprtype condition
    subcond = []
    for dprtype in dprtypes:
        subcond.append('KW_DPRTYPE="{0}"'.format(dprtype))
    condition = '({0})'.format(' OR '.join(subcond))
    # deal with required observation directories
    if req_obs_dirs is not None and len(req_obs_dirs) > 0:
        # get a sub cond
        subcond = []
        # loop around required observation directories
        for req_obs_dir in req_obs_dirs:
            subcond.append(f'OBS_DIR="{req_obs_dir}"')
        # add to condition
        condition += f' AND ({(" OR ".join(subcond))}) '
    # ----------------------------------------------------------------------
    # obstype must be OBJECT
    condition += params['TOOLS.REPROCESS.OBJ_SCI_SQL']
    # get columns from index database
    raw_objects = indexdb.get_entries(OBJNAMECOL, block_kind='raw',
                                      condition=condition)
    # ----------------------------------------------------------------------
    return list(set(raw_objects))


def get_non_telluric_stars(params: ParamDict, all_objects: List[str],
                           tstars: List[str]) -> List[str]:
    """
    Takes a table and gets all objects (OBJ_DARK and OBJ_FP) that are not in
    tstars (telluric stars)

    :param params:
    :param all_objects:
    :param tstars:
    :return:
    """
    # set function name
    func_name = f'{__NAME__}.get_non_telluric_stars()'
    # add to debug log
    # debug: Finding all non-telluric star objects
    WLOG(params, 'debug', textentry('90-503-00015'))
    # deal with no tstars
    if drs_text.null_text(tstars, ['None', '']):
        tstars = []
    # ----------------------------------------------------------------------
    # deal with no table
    #    (can happen when coming from mk_tellu_db or fit_tellu_db etc)
    if len(all_objects) == 0:
        return []
    # ----------------------------------------------------------------------
    # lets narrow down our list
    # ----------------------------------------------------------------------
    # now find all those not in tstars
    other_objects = []
    # loop around all objects
    for objname in all_objects:
        # this should happen and should flag a warning with the user
        if not isinstance(objname, str):
            wargs = [func_name, objname]
            # warning: {0}: Object name not string: {1}
            WLOG(params, 'warning', textentry('10-502-00008', args=wargs),
                 sublevel=8)
            continue
        # do not add telluric stars
        if objname not in tstars:
            other_objects.append(objname)
    # add to debug log
    # debug: Found {0} objects
    WLOG(params, 'debug', textentry('90-503-00016', args=[len(other_objects)]))
    # return other objects
    return list(np.sort(other_objects))


def get_recipe_module(params: ParamDict, logmsg: bool = True,
                      **kwargs: Any) -> Any:
    """Load and return the active instrument's recipe module.

    :param params: APERO parameters used for optional progress logging.
    :param logmsg: Whether to log the module-loading message.
    :param kwargs: Accepted legacy keyword arguments; currently unused.
    :return: Instrument recipe module with the active recipe definitions.
    """
    # log progress: loading recipe module files
    if logmsg:
        # log: Loading recipe module files...
        WLOG(params, '', textentry('40-503-00014'))
    # need to update filemod and recipe mod
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # return module
    return pconst.RECIPEMOD()


def get_rvalues(runtable: Dict[Any, str]) -> List[str]:
    """Return uppercase run-table command strings in table order.

    :param runtable: Indexed mapping of run IDs to command strings.
    :return: Uppercase command strings.
    """
    return list(map(lambda x: x.upper(), runtable.values()))


def _check_runtable(params: ParamDict, runtable: Dict[Any, str],
                    recipemod: Any) -> None:
    """Validate that every run-table command starts with a known recipe.

    :param params: APERO parameters used to report invalid recipe names.
    :param runtable: Indexed mapping of run IDs to command strings.
    :param recipemod: Recipe module defining the available recipes.
    """
    func_name = __NAME__ + '._check_runtable()'
    # get recipe list
    recipelist = list(map(lambda x: x.name, recipemod.recipes))
    # remove .py
    recipelist = np.char.replace(recipelist, '.py', '')
    # check that all run items start with a recipe
    for runkey in runtable:
        # get this iterations run item
        run_item = runtable[runkey]
        # get the program (should be the first word in the run_item)
        program = run_item.split(' ')[0].replace('.py', '')
        # make sure it is in recipelist
        if program not in recipelist:
            # log error
            eargs = [program, params['OBS.INSTRUMENT'], func_name]
            # error: Run table generation error: recipe '{0}' is not valid for
            #     instrument '{1}'. \n Please check instruments: \n - recipe
            #     definitions \n - 'recipes' list \n - sequences definitions \n
            #     - 'sequences' list. \n Function = {2}
            raise AperoCodedException(params, '00-503-00011', targs=eargs)


def _find_special_targets(params: ParamDict, pconst,
                          object_list: List[str], special_name: str,
                          objdbm: drs_astrometrics.AstrometricDatabase,
                          ) -> List[str]:
    """
    Find special targets (i.e. telluric targets or science targets) in the
    astrometric database and deal with those missing (ask user)

    :param params: ParamDict, the parameter dictionary of constants
    :param pconst: PseudoConst, the pseudo constants
    :param object_list: list of strings, the list of objects
    :param special_name: the name of the special list (telluric targets or
                         science targets) or any other parameter name to
                         guide the user as to what needs fixing
    :param objdbm: AstrometricDatabase, the astrometric database manager

    :return: List[str], the list of objects that should be used (found + user
             added that were missing)
    """
    global FOUND_SPECIAL_DICT
    # note we need to update this list to match
    # the cleaning that is done in preprocessing
    if special_name in FOUND_SPECIAL_DICT:
        if len(FOUND_SPECIAL_DICT[special_name]) > 0:
            return FOUND_SPECIAL_DICT[special_name]
    # Other wise make found / missing list
    found_list, missing_list = objdbm.find_objnames(object_list,
                                                    allow_empty=False,
                                                    listname=special_name)
    # -------------------------------------------------------------------------
    # deal with different length than when we started
    if len(found_list) != len(object_list):
        # flag for stopping here
        stop_here = False
        # print warning
        wargs = [special_name]
        # warning: Could not find all objects from {0} in astrometric database.
        WLOG(params, 'warning', textentry('10-502-00007', args=wargs),
             sublevel=1)
        # Ask the user for each missing target whether they wish to use it
        for missing_obj in missing_list:
            # ask user whether they wish to use this object
            question = ('\nMissing object = "{0}"'
                        '\nDo you wish to use object? [Y]es or [N]o:\t')
            # get user input
            response = prompt(params, message=question.format(missing_obj))
            # deal with response --> if True then add missing object to
            # reject list
            if response:
                found_list.append(missing_obj)
            else:
                stop_here = True
        # if the user has decided to stop here generate a user error
        if stop_here:
            # TODO: Add to language db
            # generate a full error message
            emsg = ('Could not find all objects from '
                    '{0} in astrometric database. '
                    'Please check {0}, add missing objects to '
                    'astrometric database or remove objects from {0} '
                    'and try again. \nMissing objects:\n\t')
            # add missing objects
            for missing_obj in missing_list:
                emsg += '\n\t - {0}'.format(missing_obj)
            # log error
            eargs = [special_name]
            raise AperoCodedException(params, message=emsg.format(*eargs),
                                      targs=eargs)
    # -------------------------------------------------------------------------
    # update found list
    FOUND_SPECIAL_DICT[special_name] = found_list
    # return found list
    return found_list


def _get_filters(params: ParamDict, srecipe: DrsRecipe,
                 filter_kind: str = 'raw') -> Dict[str, Any]:
    """
    Using srecipe (the input recipe) create a list of filters to apply to the
    database
    1. looks in srecipe.filter (from sequences) and add these
    2. looks for file arguments and adds DPRTYPES for these

    :param params: ParamDict, the parameter dictionary of constants
    :param srecipe: DrsRecipe, the recipe instance to filter for

    :return: dictionary of filters to add (keys are strings)
    """
    # set up function name
    func_name = __NAME__ + '._get_filters()'
    # get pseudo constatns
    pconst = load_functions.load_pconfig(select.INSTRUMENTS)
    # need to load object database (yaml-backed)
    objdbm = drs_astrometrics.AstrometricDatabase(params, srecipe.shortname)
    objdbm.load_db()
    # set up filter storage
    filters = dict()
    # -------------------------------------------------------------------------
    # loop around recipe filters
    for key in srecipe.filters:
        # get value
        value = srecipe.filters[key]
        # deal with list
        if isinstance(value, list):
            filters[key] = value
        # if this is in params set this value - these are dealing with
        #  object names
        elif (value in params) and (value in SPECIAL_LIST_KEYS):
            # get user filter from parameters
            user_filter = params[value]
            # -----------------------------------------------------------------
            # work out whether the user has left this filter unset
            #   i.e. None / empty / "All" / "None"
            if user_filter is None or len(user_filter) == 0:
                unset_filter = True
            else:
                # convert to a character array
                char_filter = np.char.array(user_filter)
                unset_filter = ('ALL' in char_filter.upper()
                                or 'None' in char_filter)
            # -----------------------------------------------------------------
            # deal with an unset filter
            if unset_filter:
                # telluric targets must still be filtered by the telluric
                #   allow-list - without this filter every science file is
                #   treated as a hot star (and extracted as one)
                if value == 'TELLURIC_TARGETS':
                    # get a list of all telluric stars
                    tellu_include_list = telluric.get_tellu_include_list(
                        params, srecipe)
                    # find special targets and deal with those missing
                    clist = _find_special_targets(params, pconst,
                                                  tellu_include_list,
                                                  'TELLURIC_TARGETS', objdbm)
                    # add cleaned obj list to filters
                    filters[key] = list(np.unique(clist))
                # science targets unset means "all non-telluric" - no filter
                else:
                    continue
            # -----------------------------------------------------------------
            # else assume we have a special list that is a string list
            #   (i.e. SCIENCE_TARGETS = "target1, target2, target3"
            elif value == 'SCIENCE_TARGETS':
                # convert back to a list
                objlist = list(np.char.array(user_filter))
                # find special targets and deal with those missing
                clist = _find_special_targets(params, pconst, objlist,
                                              'SCIENCE_TARGETS', objdbm)
                # add cleaned obj list to filters
                filters[key] = list(np.unique(clist))
                # update science targets
                params.set('SCIENCE_TARGETS', value=','.join(clist))
            else:
                # convert back to a list
                objlist = list(np.char.array(user_filter))
                # note we need to update this list to match
                # the cleaning that is done in preprocessing
                clist, _ = objdbm.find_objnames(objlist, allow_empty=True)
                # add cleaned obj list to filters
                filters[key] = list(np.unique(clist))

        # else assume we have a straight string or list
        elif isinstance(value, (str, list)):
            filters[key] = value
        # if we don't have a valid string or list cause an error
        else:
            # log error
            eargs = [key, value, srecipe.name, func_name]
            # error: Filter error: Filter {0} = '{1}' not valid for recipe {2}
            #     \n Function = {3}
            raise AperoCodedException(params, '00-503-00017', targs=eargs)
    # -------------------------------------------------------------------------
    # add basic drprtpye filters (from args/kwargs with file arguments)
    # add these as "OR" statements - as we have multiple arguments that may
    # need to be filled

    # only do this if we don't have a current dprtype constraint
    if 'KW_DPRTYPE' not in filters:
        # storage for all dprtypes
        dprtype_allowed = []
        # loop around args
        for argname in srecipe.args:
            # get arg
            arg = srecipe.args[argname]
            # only consider required arguments
            if not arg.required:
                continue
            # only consider file arguments
            if arg.dtype in ['file', 'files']:
                dprtypes = _get_dprtype_from_drsfile(arg)
                if dprtypes is not None:
                    dprtype_allowed += dprtypes
        # loop around args
        for kwargname in srecipe.kwargs:
            # get arg
            kwarg = srecipe.kwargs[kwargname]
            # only consider required arguments
            if not kwarg.required:
                continue
            # only consider file arguments
            if kwarg.dtype in ['file', 'files']:
                dprtypes = _get_dprtype_from_drsfile(kwarg)
                if dprtypes is not None:
                    dprtype_allowed += dprtypes
        # add filter
        if len(dprtype_allowed) > 0:
            filters['KW_DPRTYPE'] = dprtype_allowed
    # -------------------------------------------------------------------------
    # filter out non-raw filters
    if filter_kind == 'raw':
        # get the keys (as the dictionary size will change)
        fkeys = list(filters.keys())
        # loop around the keys in filters
        for _filter in fkeys:
            # check any filter that is in filters and is a header key
            if _filter in params and _filter.startswith('KW_'):
                # if it doesn't have an instance skip
                if params.instances is None:
                    continue
                # if it does check the group
                elif params.instances[_filter].group not in ['raw', 'ppraw']:
                    # delete if not raw
                    del filters[_filter]
    # -------------------------------------------------------------------------
    # remove filters that are empty
    for _filter in filters:
        if len(filters[_filter]) == 0:
            del filters[_filter]
    # -------------------------------------------------------------------------
    # return filters
    return filters


def _get_dprtype_from_drsfile(arg: DrsArgument) -> Union[List[str], None]:
    """
    Take an argument (that is a file argument) and extract out any possible
    requires based on DPRTYPE - this may be from the file itself or files it
    inherits from

    :param arg: DrsArgument, the argument to check
    :return:
    """
    # make sure argument type is correct
    if arg.dtype not in ['file', 'files']:
        return None
    # make sure we have DrsFiles defined
    if arg.files is None:
        return None
    # make sure we have files (could be empty in weird situations)
    if len(arg.files) == 0:
        return None
    # -------------------------------------------------------------------------
    # get all DrsFile instances
    drsfiles = []
    # we must copy them to this list first (to avoid changing arg.files)
    for drsfile in arg.files:
        drsfiles.append(drsfile.newcopy())
    # counter around files
    count = 0
    # loop around drsfiles (note length of drsfiles will change during loop)
    while count < len(drsfiles):
        # get the current file
        drsfile = drsfiles[count]
        # get the intype for this drsfile
        intype = drsfile.intype
        # if its None continue to next file
        if intype is None:
            count += 1
            continue
        # if it is a list add the list
        if isinstance(intype, list):
            drsfiles += intype
        # else just add the file
        else:
            drsfiles.append(intype)
        # move to the next file
        count += 1
    # -------------------------------------------------------------------------
    # storage of output return dprtypes
    dprtypes = []
    # loop around files
    for drsfile in drsfiles:
        # we only care about fits files - these are the only files to have
        #   headers - i.e. the only ones that can have DPRTYPE
        if not isinstance(drsfile, DrsInputFile):
            continue
        # need to loop around intypes
        if drsfile is not None:
            # get required header keys
            rhkeys = drsfile.required_header_keys
            # deal with DPRTYPE in rkeys
            if 'KW_DPRTYPE' in rhkeys:
                # deal with string entry
                if isinstance(rhkeys['KW_DPRTYPE'], str):
                    dprtypes += [rhkeys['KW_DPRTYPE']]
                # else assume list
                elif isinstance(rhkeys['KW_DPRTYPE'], list):
                    dprtypes += rhkeys['KW_DPRTYPE']
    # -------------------------------------------------------------------------
    # only keep unique dprtypes
    dprtypes = list(np.unique(dprtypes))
    # -------------------------------------------------------------------------
    # return dprtypes
    return dprtypes


def _split_string_list(string: str, allow_whitespace: bool = True):
    """
    Split a string based on whether it has ";" or "," by default if a string
    has neither of these it will split based on space
    To stop this (and just return the string, set allow_whitespace = True)

    :param string: str, the string the split by ";" or "," or " "
    :param allow_whitespace: if True splits by white space (only if ";" and ","
                             not found)
    :return:
    """
    # split based on semi-colon
    if ';' in string:
        return string.split(';')
    # split based on comma
    elif ',' in string:
        return string.split(',')
    # do not split (if allow whitespace is True)
    elif allow_whitespace:
        return [string]
    # split based on white space (could be unwanted)
    else:
        return string.split(' ')


def _group_progress(params: ParamDict, g_it: int, grouplist: List[Any],
                    groupname: str) -> None:
    """Log progress for one processing group.

    :param params: APERO parameters providing log formatting and settings.
    :param g_it: Zero-based group index.
    :param grouplist: All groups in the current processing operation.
    :param groupname: Recipe or group label to display.
    """
    # get message
    wargs = [' * ', g_it + 1, len(grouplist), groupname]
    # log
    WLOG(params, 'info', '', colour='magenta')
    WLOG(params, 'info', params['LOG.HEADER'], colour='magenta')
    # log: {0} GROUP {1}/{2} ({3})
    WLOG(params, 'info', textentry('40-503-00018', args=wargs),
         colour='magenta')
    WLOG(params, 'info', params['LOG.HEADER'], colour='magenta')
    WLOG(params, 'info', '', colour='magenta')


def _group_tasks(runlist: List[Run], cores: int
                 ) -> Tuple[List[List[List[Run]]], List[str]]:
    """Group consecutive runs by recipe and split each group across workers.

    :param runlist: Ordered runs to group.
    :param cores: Maximum number of subgroups per recipe group.
    :return: Nested run groups and their corresponding recipe names.
    """
    # individual runs of the same recipe are independent of each other

    # get all recipe names
    recipenames = []
    for it, run_item in enumerate(runlist):
        recipenames.append(run_item.shortname)
    # storage of groups
    groups = dict()
    names = dict()
    group_number = 0
    # loop around runlist
    for it, run_item in enumerate(runlist):
        # get recipe name
        recipe = run_item.shortname
        # if it is the first item must have a new group
        if it == 0:
            groups[group_number] = [run_item]
        else:
            if recipe == recipenames[it - 1]:
                groups[group_number].append(run_item)
            else:
                group_number += 1
                groups[group_number] = [run_item]
        # add the names
        names[group_number] = recipe
    # now we have the groups we can push into the core sub-groups
    out_groups = []
    out_names = []

    # loop around the different reipce groups
    for groupkey in groups:

        out_group = []
        group = groups[groupkey]
        out_name = names[groupkey]

        for it in range(cores):
            sub_group = group[it::cores]
            if len(sub_group) > 0:
                out_group.append(sub_group)

        out_groups.append(out_group)
        out_names.append(out_name)
    # return output groups
    return out_groups, out_names


def _remove_engineering(params: ParamDict, indexdb: FileIndexDatabase,
                       condition: str) -> Union[List[str], str]:
    """Filter engineering observation directories from an index query.

    :param params: APERO parameters controlling trigger-run behavior.
    :param indexdb: Database queried for observation directories and types.
    :param condition: SQL condition applied to the database query.
    :return: Rejected observation directories, or an empty string on trigger.
    """
    global REMOVE_ENG_DIRS

    # if we are dealing with the trigger run do not do this -- user has
    #   specified a night
    if 'TRIGGER' in params['INPUTS']:
        if params['INPUTS']['TRIGGER']:
            return ''
    # get observation directory
    itable = indexdb.get_entries('OBS_DIR, KW_OBSTYPE', condition=condition)
    # get observation directory and observation types
    obs_dirs = np.array(itable['OBS_DIR'])
    obstypes = np.array(itable['KW_OBSTYPE'])
    # get unique nights
    u_obs_dirs = np.unique(obs_dirs)
    # get the object mask (i.e. we want to know that we have objects for this
    #   night
    allowed_objtypes = params['TOOLS.REPROCESS.OBJECT_TYPES']
    objmask = np.isin(obstypes, np.array(allowed_objtypes))
    # define empty keep mask
    reject_obs_dirs = ''
    rejected_dirs = []
    # loop around nights
    for obs_dir in u_obs_dirs:
        # get night mask
        nightmask = obs_dirs == obs_dir
        # joint mask
        nightobjmask = nightmask & objmask
        # if we find objects then keep all files from this night
        if np.sum(nightobjmask) == 0:
            # add to keep mask
            reject_obs_dirs += ' AND OBS_DIR != "{0}"'.format(obs_dir)
            # add to global variable
            if obs_dir not in REMOVE_ENG_DIRS:
                # add to remove eng nights (so log message not produced again)
                REMOVE_ENG_DIRS.append(obs_dir)
                # add to list for warning (first time)
                rejected_dirs.append(obs_dir)
    # log that we rejected directories
    if len(rejected_dirs) > 0:
        # log warning message about rejected directories
        # text: Remove Engineering Nights: Directory {0} was removed - no OBJECT
        #     type found. Set "ENGINEERING=True" to include this directory.
        wmsg = textentry('10-503-00014', args=[', '.join(rejected_dirs)])
        WLOG(params, 'warning', wmsg, sublevel=2)
    # return condition
    return reject_obs_dirs


def _group_drs_files(params: ParamDict, drstable: Table,
                     obs_dir_col: Union[str, None] = None,
                     seq_col: Union[str, None] = None,
                     time_col: Union[str, None] = None,
                     limit: Union[int, None] = None) -> Table:
    """
    Take a table (astropy.table.Table) "drstable" and sort them
    by observation time - such that if the sequence number increases
    (info stored in seq_col) files should be grouped together. If next entry
    has a sequence number lower than previous seqeunce number this is a new
    group of files.
    Note "drstable" must only contain rows with same (DrsFitsFile) type of files
    i.e. they are meant to be compared as part of the same group (if the follow
    sequentially)

    :param params: ParamDict, parameter dictionary of constants
    :param drstable: astropy.table.Table - the table of files where all
                     rows should be files of the same DrsFitsFile type
                     i.e. all FLAT_FLAT
    :param obs_dir_col: str or None, if set overrides
                      params['TOOLS.REPROCESS.OBSDIR_COL']
                      - which sets which column in drstable has the obs_dir
                      sub-directory information
    :param seq_col: str or None, if set overrides params['TOOLS.REPROCESS.SEQ_COL']
                    - which sets the sequence number column i.e.
                    1,2,3,4,1,2,3,1,2,3,4  is 3 groups of objects (4,3,4)
                    when sorted in time (by 'time_col')
    :param time_col: str or None, if set overrides params['TOOLS.REPROCESS.TIME_COL']
                    - which is the column to sort the drstable by (and thus
                    put sequences in time order) - must be a float time
                    (i.e. MJD) in order to be sortable
    :param limit: int or None, if set sets the number of files allowed to be
                  in a group - if group gets to more than this many files starts
                  a new group (i.e. may break-up sequences) however new
                  sequences should start a new group even if less than limit
                  number
    :return: astropy.table.Table - the same drstable input - but with two
             new columns 'GROUPS' - the group number for each object, and
             'MEANDATE' - the mean of time_col for that group (helps when
             trying to match groups of differing files
    """

    # set function name
    func_name = display_func('_group_drs_files', __NAME__)
    # get properties from params
    night_col = pcheck(params, 'TOOLS.REPROCESS.OBSDIR_COL', func=func_name,
                       override=obs_dir_col)
    seq_colname = pcheck(params, 'TOOLS.REPROCESS.SEQ_COL', func=func_name,
                         override=seq_col)
    time_colname = pcheck(params, 'TOOLS.REPROCESS.TIME_COL', func=func_name,
                          override=time_col)
    # deal with limit unset
    if limit is None:
        limit = np.inf
    # sort drstable by time column
    sortmask = np.argsort(drstable[time_colname])
    drstable = drstable[sortmask]
    # st up empty groups
    groups = np.zeros(len(drstable))
    # get the sequence column
    sequence_col = drstable[seq_colname]
    # start the group number at 1
    group_number = 0
    # set up night mask
    valid = np.zeros(len(drstable), dtype=bool)
    # by night name
    for night in np.unique(list(drstable[night_col])):
        # deal with just this night name
        nightmask = drstable[night_col] == night
        # deal with only one file in nightmask
        if np.sum(nightmask) == 1:
            group_number += 1
            groups[nightmask] = group_number
            valid |= nightmask
            continue
        # set invalid sequence numbers to 1
        sequence_mask = sequence_col.astype(str) == ''
        sequence_col[sequence_mask] = 1
        # get the sequence number
        sequences = sequence_col[nightmask].astype(int)
        indices = np.arange(len(sequences))
        # get the raw groups
        rawgroups = np.array(-(sequences - indices) + 1)
        # set up group mask
        nightgroup = np.zeros(np.sum(nightmask))
        # loop around the unique groups and assign group number
        for rgroup in np.unique(rawgroups):
            # new group
            group_number += 1
            # set up sub group parameters
            subgroupnumber, it = 0, 0
            # get group mask
            groupmask = rawgroups == rgroup
            # get positions
            positions = np.where(groupmask)[0]
            # deal with limit per group
            if np.sum(groupmask) > limit:
                # loop around all elements in group (using groupmask)
                while it < np.sum(groupmask):
                    # find how many are in this grup
                    subgroupnumber = np.sum(nightgroup == group_number)
                    # if we are above limit then start a new group
                    if subgroupnumber >= limit:
                        group_number += 1
                    nightgroup[positions[it]] = group_number
                    # iterate
                    it += 1
            else:
                # push the group number into night group
                nightgroup[groupmask] = group_number

        # add the night group to the full group
        groups[nightmask] = nightgroup
        # add to the valid mask
        valid |= nightmask

    # add groups and valid to dict
    drstable['GROUPS'] = groups
    # mask by the valid mask
    drstable = drstable[valid]

    # now work out mean time for each group
    # start of mean dates as zeros
    meandate = np.zeros(len(drstable))
    # get groups from table
    groups = drstable['GROUPS']
    # loop around each group and change the mean date for the files
    for g_it in range(1, int(max(groups)) + 1):
        # group mask
        groupmask = (groups == g_it)
        # group mean
        groupmean = np.mean(drstable[time_colname][groupmask])
        # save group mean
        meandate[groupmask] = groupmean
    # add meandate to drstable
    drstable['MEANDATE'] = meandate
    # return the group
    return drstable


def _get_argposorder(recipe: DrsRecipe, argdict: Dict[str, ArgDictType],
                     kwargdict: Dict[str, ArgDictType]
                     ) -> Tuple[List[str], Dict[str, ArgDictType]]:
    """
    Get the arguent position order

    Take the dictionaries of arguments and figure out which order these
    positional arguments and keyword arguments should be in for this recipe
    i.e. apero_extract  directory comes before files and before optional arguments

    for positional arguments this is defined by recipe.args[{arg}].pos,
    for optional arguments they are added to the end in whichever order they
    come

    :param recipe: DrsRecipe, the recipe instance these arguments belong to
    :param argdict: dictionary of values for each of the positional arguments
                   (each key is a positional argument name, each value is the
                    value that argument should have i.e.
                    directory should have value '2019-04-20'
                    --> dict(directory='2019-04-20', files=[file1, file2])
    :param kwargdict: dictionary of values for each of the optional arguments
                      (each key is an optional argument name, each value is the
                      value that argument should have i.e.
                      --{key}={value}    --plot=1
                      --> dict(plot=1)
    :return: tuple,
             1. runorder: list of strings of argument names, in the correct
                order - the value is the name of the argument
                (i.e. DrsArgument.name),
             2. rundict: a dictionary where the keys are the argument name and
                the value are a dictionary of DrsFitFile names and the values
                of these are astropy.table.Tables containing the
                files associated with this [argument][drsfile]
    """
    # set function name
    # _ = display_func('_get_argposorder', __NAME__)
    # set up storage
    runorder = OrderedDict()
    # get args/kwargs from recipe
    args = recipe.args
    kwargs = recipe.kwargs
    # iterator for non-positional variables
    it = 0
    # loop around args
    for argname in args.keys():
        # must be in rundict keys
        if argname not in argdict.keys():
            continue
        # get arg
        arg = args[argname]
        # deal with non-required arguments when argdict has no values
        #    these are allowed only if arg.reprocess is True
        #    we skip adding to runorder
        if hasattr(argdict[argname], '__len__'):
            arglen = len(argdict[argname])
            if arg.reprocess and not arg.required and (arglen == 0):
                continue
        # get position or set it using iterator
        if arg.pos is not None:
            runorder[arg.pos] = argname
        else:
            runorder[1000 + it] = argname
            it += 1
    # loop around args
    for kwargname in kwargs.keys():
        # must be in rundict keys
        if kwargname not in kwargdict.keys():
            continue
        # get arg
        kwarg = kwargs[kwargname]
        # deal with non-required arguments when argdict has no values
        #    these are allowed only if arg.reprocess is True
        #    we skip adding to runorder
        if hasattr(kwargdict[kwargname], '__len__'):
            kwarglen = len(kwargdict[kwargname])
            if kwarg.reprocess and not kwarg.required and (kwarglen == 0):
                continue
        # get position or set it using iterator
        if kwarg.pos is not None:
            runorder[kwarg.pos] = kwargname
        else:
            runorder[1000 + it] = kwargname
            it += 1
    # recast run order into a numpy array of strings
    sortrunorder = np.argsort(list(runorder.keys()))
    runorder = np.array(list(runorder.values()))[sortrunorder]
    # merge argdict and kwargdict
    rundict = dict()
    for rorder in runorder:
        if rorder in argdict:
            rundict[rorder] = argdict[rorder]
        else:
            rundict[rorder] = kwargdict[rorder]
    # return run order and run dictionary
    return list(runorder), rundict


def _gen_run(params: ParamDict, rundict: Dict[str, ArgDictType],
             runorder: List[str], obs_dir: Union[str, None] = None,
             meantime: Union[float, None] = None,
             arg0: Union[str, None] = None, gtable0: Union[Table, None] = None,
             ref_obs_dir: bool = False) -> List[Dict[str, Any]]:
    """
    Generate a recipe run dictionary of arguments based on the argument position
    order and if a secondary argument has a list of files match appriopriately
    with arg0 (using meantime) - returns a list of runs of this recipe
    where each entry is a dictionary where the key is the argument name and the
    value is the value(s) that argument can take

    :param params: ParamDict, parameter dictionary of constants
    :param rundict: a dictionary where the keys are the argument name and the
                    value are a dictionary of DrsFitFile names and the values
                    of these are astropy.table.Tables containing the
                    files associated with this [argument][drsfile]
    :param runorder: list of strings, the argument names in the correct order
    :param obs_dir: str or None, sets the night name (i.e. directory) for
                      this recipe run (if None set from params['OBS_DIR']
    :param meantime: float or None, sets the mean time (as MJD) for this
                     argument (associated to a set of files) - used when we have
                     a second set of files that need to be matched to the first
                     set of files, if not set meantime = 0.0
    :param arg0: str or None, if set this is the name of the first argument
                 that contains files (name comes from DrsArgument.name)
    :param gtable0: astropy.table.Table or None, if set this is the the case
                    where argname=arg0, and thus the file set should come from
                    a list of files
    :param ref_obs_dir: bool, if True this is a reference recipe, and therefore
                        the obs_dir should be the reference observation directory,
                        reference observation directory is obtained from
                        params['REF_OBS_DIR']

    :return: a list of runs of this recipe where each entry is a dictionary
             where the key is the argument name and the value is the value(s)
             that argument can take
    """
    # set function name
    # _ = display_func('_gen_run', __NAME__)
    # deal with unset values (not used)
    if arg0 is None:
        arg0 = ''
    if gtable0 is None:
        gtable0 = dict(filecol=None)
    if obs_dir is None:
        obs_dir = params['OBS_DIR']
    if ref_obs_dir:
        obs_dir = params['REF_OBS_DIR']
    if meantime is None:
        meantime = 0.0

    # need to find any argument that is not files but is a list
    pkeys, pvalues = [], []
    for argname in runorder:
        # only do this for numpy arrays and lists (not files)
        if isinstance(rundict[argname], (np.ndarray, list)):
            # append values to storage
            pvalues.append(list(rundict[argname]))
            pkeys.append(argname)
    # convert pkey to array
    pkeys = np.array(pkeys)
    # we assume we want every combination of arguments (otherwise it is
    #   more complicated)
    if len(pkeys) != 0:
        combinations = list(itertools.product(*pvalues))
    else:
        combinations = [None]
    # storage for new runs
    new_runs = []
    # loop around combinations
    for combination in combinations:
        # get dictionary storage
        new_run = dict()
        # loop around argnames
        for argname in runorder:
            # deal with having combinations
            if combination is not None and argname in pkeys:
                # find position in combinations
                pos = np.where(pkeys == argname)[0][0]
                # get value from combinations
                # noinspection PyUnresolvedReferences
                value = combination[pos]
            else:
                value = rundict[argname]
            # ------------------------------------------------------------------
            # if we are dealing with the first argument we have this
            #   groups files (gtable0)
            if argname == arg0:
                new_run[argname] = list(gtable0['OUT'])
            # if we are dealing with 'directory' set it from obs_dir
            elif argname == 'obs_dir':
                new_run[argname] = obs_dir
            # if we are not dealing with a list of files just set value
            elif not isinstance(value, OrderedDict):
                new_run[argname] = value
            # else we are dealing with another list and must find the
            #   best files (closest in time) to add that match this
            #   group
            else:
                margs = [params, argname, rundict, obs_dir, meantime]
                new_run[argname] = _match_group(*margs)
        # append new run to new runs
        new_runs.append(new_run)
    # return new_runs
    return new_runs


def _find_first_filearg(runorder: List[str],
                        argdict: Dict[str, Dict[str, Table]],
                        kwargdict: Dict[str, Dict[str, Table]]
                        ) -> Union[Tuple[str, Dict[str, Table]], None]:
    """
    Find the first file-type argument in a set of arguments
    If none exist return None, else return the argument name of the first
    file-type argument, and the values it can have (from argdict/kwargdict)

    :param runorder: list of strings, the argument names in the correct run
                     order
    :param argdict: dictionary of positional arguments (key = argument name,
                    value =  dictionary of Tables, where each sub-key is a
                    drsFitsFile type (str) and the values are astropy tables
    :param kwargdict: dictionary of optional arguments (key = argument name,
                    value =  dictionary of Tables, where each sub-key is a
                    drsFitsFile type (str) and the values are astropy tables
    :return: tuple, 1. the argument name of the first file argumnet,
             2. the dictionary of drs file tables for this argument
    """
    # set function name
    # _ = display_func('_find_first_filearg', __NAME__)
    # loop around the run order
    for argname in runorder:
        # if argument is a positional argument return the argdict dictionary
        # of tables
        if argname in argdict:
            # it could be None here (if None supplied) so check argdict is
            #   a dictionary as expected
            if isinstance(argdict[argname], OrderedDict):
                return argname, argdict[argname]
        # else if the argument is an optional argument
        elif argname in kwargdict:
            # it could be None here (if None supplied) so check kwargdict is
            #   a dictionary as expected
            if isinstance(kwargdict[argname], OrderedDict):
                return argname, kwargdict[argname]
    # if we get to here we don't have a file argument (or it had no files)
    #   therefore return None --> deal with a None call on return
    return None


def _find_next_group(argname: str, drstable: Table,
                     usedgroups: Dict[str, List[str]],
                     groups: np.ndarray, ugroups: np.ndarray
                     ) -> Tuple[Union[Table, None], Dict[str, List[str]]]:
    """
    Find the next file group in a set of arguments

    :param argname: str, the name of the argument containing the first set of
                    files
    :param drstable: Table, the astropy.table.Table containing same DrsFitsFiles
                     entries (valid for this argument)
    :param usedgroups: dictionary of lists of strings - the previously used
                       group names, where each key is an argument name, and
                       each value is a list of group names that belong to
                       that argument
    :param groups: numpy array (1D), the full list of group names (as strings)
    :param ugroups: numpy array (1D), the unique + sorted list of group names
                    (as strings)
    :return: tuple, 1. the Table corresponding to the next group of files,
             2, dictionary of lists of strings - the previously used group
             names - where each key is an argument name, and each value is a
             list of group names that belong to that argument
    """
    # set function name
    # _ = display_func('_find_next_group', __NAME__)
    # make sure argname is in usedgroups
    if argname not in usedgroups:
        usedgroups[argname] = []
    # get the arg group for this arg name
    arggroup = list(usedgroups[argname])
    # find all ugroups not in arggroup
    mask = np.isin(ugroups, arggroup)
    # deal with all groups already found
    if np.sum(~mask) == 0:
        return None, usedgroups
    # get the next group
    group = str(ugroups[~mask][0])
    # find rows in this group
    mask = groups == group
    # add group to used groups
    usedgroups[argname].append(group)
    # return masked table and usedgroups
    return Table(drstable[mask]), usedgroups


def _match_group(params: ParamDict, argname: str,
                 rundict: Dict[str, ArgDictType],
                 obs_dir: Union[str, None], meantime: float,
                 nightcol: Union[str, None] = None) -> List[str]:
    """
    Find the best group  of files from 'argname' (table of files taken from
    rundict) to a specific obs_dir + mean time (night name matched on
    column night_col or params['TOOLS.REPROCESS.OBSDIR_COL'], mean time matched on
    MEANDATE column)

    :param params: ParamDict, parameter dictionary of constnats
    :param argname: str, the argument name we are matching (not the one for
                    meantime) the one to get table in rundict[argname][drsfile]
    :param rundict: a dictionary where the keys are the argument name and the
                    value are a dictionary of DrsFitFile names and the values
                    of these are astropy.table.Tables containing the
                    files associated with this [argument][drsfile]
    :param obs_dir: str or None, if set the night name to match to
                     (do not consider any files not from the night name) -
                     obs_dir controlled by table in rundict[argname][*] column
                     'nightcol' or params['TOOLS.REPROCESS.OBSDIR_COL']
    :param meantime: float, the time to match (with time in column 'MEANDATE'
                     from table in rundict[argname][*])
    :param nightcol: str or None, if set the column name in rundict[argname][*]
                     table, if not set uses params['TOOLS.REPROCESS.OBSDIR_COL']
    :return: list of strings, the filenames that match the argument with
             obs_dir and meantime
    """
    # set function name
    func_name = display_func('_match_groups', __NAME__)
    # get parmaeters from params/kwargs
    night_col = pcheck(params, 'TOOLS.REPROCESS.OBSDIR_COL', func=func_name,
                       override=nightcol)
    # get drsfiles
    drsfiles1 = list(rundict[argname].keys())
    # storage of valid groups [group number, drsfile, meandate]
    valid_groups = []
    # loop around drs files in argname
    for drsfile in drsfiles1:
        # get table
        ftable1 = rundict[argname][drsfile]
        # mask by night name
        if obs_dir is not None:
            mask = ftable1[night_col] == obs_dir
        else:
            mask = np.ones(len(ftable1)).astype(bool)
        # check that we have some files with this obs_dir
        if np.sum(mask) == 0:
            continue
        # mask table
        table = Table(ftable1[mask])
        # get unique groups
        ugroups = np.unique(table['GROUPS']).astype(int)
        # loop around groups
        for group in ugroups:
            # mask group
            groupmask = table['GROUPS'] == group
            # get mean date
            groumeandate = table['MEANDATE'][groupmask][0]
            # store in valid_groups
            valid_groups.append([group, drsfile, groumeandate])
    # if we have no valid groups we cannot continue (time to stop)
    if len(valid_groups) == 0:
        raise DrsRecipeException('00-007-00003', 'error', targs=[func_name])
    # for all valid_groups find the one closest intime to meantime of first
    #   argument
    valid_groups = np.array(valid_groups)
    # get mean times
    meantimes1 = np.array(valid_groups[:, 2]).astype(float)
    # ----------------------------------------------------------------------
    # find position of closest in time
    min_pos = int(np.argmin(abs(meantimes1 - meantime)))
    # ----------------------------------------------------------------------
    # get group for minpos
    group_s = int(valid_groups[min_pos][0])
    # get drsfile for minpos
    drsfile_s = valid_groups[min_pos][1]
    # get table for minpos
    table_s = rundict[argname][drsfile_s]
    # deal with table still being None
    if table_s is None:
        raise DrsRecipeException('00-007-00003', 'error', targs=[func_name])
    # mask by group
    mask_s = np.array(table_s['GROUPS']).astype(int) == group_s
    # ----------------------------------------------------------------------
    # make sure mask has entries
    if np.sum(mask_s) == 0:
        raise DrsRecipeException('00-007-00003', 'error', targs=[func_name])
    # ----------------------------------------------------------------------
    # return files for min position
    return list(table_s['OUT'][mask_s])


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

